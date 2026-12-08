# Attaching vSwitch, Security Group, and RAM Role to ECS on Alibaba Cloud

## 1. Context and Objectives

A Spring Boot application running on **Elastic Compute Service (ECS)** requires at least three critical decisions: which network to place the VM in, which connections to allow, and which permissions the application uses when calling Alibaba Cloud APIs. On Alibaba Cloud, these three decisions typically correspond to:

- **vSwitch:** defines the subnet within a VPC and availability zone where the ECS network interface receives a private IP address.
- **Security Group:** controls inbound/outbound traffic to the ECS or elastic network interface (ENI) at the network layer.
- **RAM role:** allows applications on ECS to obtain Alibaba Cloud permissions via temporary credentials, avoiding hardcoded long-term AccessKeys.

In the **ECS Virtual Machines** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this is a foundational skill for deploying applications onto secure, scalable, monitorable, and cost-controlled infrastructure. It connects directly with VPC, OSS, databases, containers, serverless, and event services.

After this lesson, learners can select an appropriate vSwitch before creating an ECS; design Security Groups under the principle of least privilege; create, attach, and verify an instance RAM role; distinguish network errors from API authorization errors; and safely handle configuration changes on running ECS instances.

### 1.1. Three Independent Questions

| Question | Component | Example |
| --- | --- | --- |
| Which subnet and zone is the ECS in, and what is its private IP? | VPC + vSwitch + primary ENI | API runs in the application vSwitch, receiving IP 10.20.10.15 |
| Are TCP/UDP connections to/from the ECS permitted? | Security Group, Network ACL, and routing | Only allow ALB to call TCP 8080 on the API |
| Is the application authorized to read objects from OSS? | RAM role + permission policy + target resource | Allow `oss:GetObject` on a specific prefix |

**One component cannot substitute for another.** A RAM role with OSS read permissions does not create a network route to OSS. A Security Group allowing TCP 443 does not grant OSS authorization. Placing an ECS in a private vSwitch does not automatically block all traffic within it.

## 2. How the Three Components Work Together on ECS

~~~mermaid
flowchart LR
    USER["HTTPS Users"] --> LB["Load Balancer"]
    subgraph VPC["Alibaba Cloud VPC - 10.20.0.0/16"]
      subgraph SUBNET["App vSwitch - Zone A<br/>10.20.10.0/24"]
        ECS["ECS: Spring Boot<br/>Primary ENI / Private IP"]
      end
      LB -->|"TCP 8080 allowed"| ECS
      SG["Security Group<br/>Ingress / Egress"] -. "Filter ENI traffic" .-> ECS
    end
    ECS -->|"Temporary credentials"| STS["Instance RAM role / IMDS / STS"]
    ECS -->|"HTTPS, GetObject permission"| OSS["OSS bucket"]
    STS -. "IAM authorization" .-> OSS
    MON["CloudMonitor / ActionTrail / Logs"] -. "Observability" .-> ECS
~~~

*This diagram is a logical model. Network paths to OSS, load balancing modes, and private endpoint availability depend on the region, VPC configuration, and services; actual connectivity must be tested.*

Distinguish two paths:

1. **Data plane:** HTTPS requests travel from users to the load balancer, then to the ECS private IP. VPC, route tables, security groups, and subnet policies govern connectivity.
2. **Control plane / cloud API:** the application needs to call OSS or other Alibaba Cloud APIs. IAM/RAM evaluates principal, action, and resource; if using an instance RAM role, the app retrieves short-lived credentials via the mechanism provided by ECS.

Both are required, yet they operate at different layers.

## 3. Attaching a vSwitch: Placing ECS in the Right Network and Zone

### 3.1. VPC, vSwitch, Zone, and ENI

A **VPC (Virtual Private Cloud)** is a virtual network with its own address space, routing, and policies. A **vSwitch** is a subnet belonging to one VPC and one availability zone. When creating a VPC-type ECS, the administrator selects the region, zone (directly or via creation choices), and a compatible vSwitch.

An ECS has a **primary ENI** attached to its main network. The ENI receives a private IP within the vSwitch CIDR along with supported network settings. The private IP is how resources with valid connectivity communicate with the ECS.

| Concept | Scope | Key Decisions |
| --- | --- | --- |
| Region | Geographic region | Overall ECS location, product/pricing limits, and data residency |
| Availability zone | Fault-isolated zone within a region | Instance placement; related to HA and vSwitch location |
| VPC | Region-scoped virtual network | CIDR, route tables, interconnections with other networks |
| vSwitch | Subnet within one zone | IP range allocated for ECS ENIs |
| Primary ENI | Main network interface of ECS | Private IP, subnet, and bound Security Groups |
| Secondary ENI (if supported) | Additional network interface | Separating traffic by application, security zone, IP, and Security Group |
| Security Group | Connection control per ENI/ECS | Filtering inbound/outbound traffic; does not replace VPC/vSwitch |

A **vSwitch is not a Security Group**: the same vSwitch can host multiple ECS instances belonging to different Security Groups. Conversely, a Security Group in a VPC can apply to ECS instances across different vSwitches in that same VPC when configuration permits.

### 3.2. CIDR and IP Planning

Example learning infrastructure layout:

| Component | Illustrative CIDR | Zone / Purpose |
| --- | --- | --- |
| VPC `vpc-learning-prod` | 10.20.0.0/16 | Production network |
| `vsw-app-a` | 10.20.10.0/24 | Zone A, application ECS |
| `vsw-app-b` | 10.20.20.0/24 | Zone B, application ECS |
| `vsw-data-a` | 10.20.30.0/24 | Zone A, data layer or corresponding connectivity |
| `vsw-data-b` | 10.20.40.0/24 | Zone B, data layer or corresponding connectivity |

These ranges are examples and must be adjusted to fit existing VPCs. When choosing CIDRs:

- Ensure subnets fall inside the VPC address space and **do not overlap** with other vSwitches.
- Reserve sufficient IP addresses for **ECS instances, secondary ENIs, scaling headroom, and platform-reserved IPs**; do not assume all addresses in a `/24` can be assigned to ECS.
- Account for on-premises networks, peered VPCs, CEN, VPNs, and container network CIDRs to prevent expansion conflicts.
- Choose zones where required instance types, disks, load balancers, and related services are available.
- Distribute the application across two zones for zone-level fault tolerance, while designing load balancers/backends and databases accordingly.

**There is no absolute "public vSwitch" solely by name.** An ECS in a vSwitch may or may not have a public IP/EIP and Internet routing depending on network/route/NAT settings. Never infer behavior solely from names like `vsw-public` or `vsw-private`.

### 3.3. Selecting a vSwitch During ECS Creation

In the ECS console, the typical workflow is:

1. Select the **region**, ECS type, image, and disk configuration.
2. Under **Network and Security Group**, select the target VPC.
3. Select a compatible **zone and vSwitch**, verifying CIDR and available IP count.
4. Select a Security Group in the same VPC, or create one per design.
5. Consider omitting direct public IPs for internal application ECS instances; use a load balancer, NAT, or approved admin path when needed.
6. Select the **instance RAM role** under Advanced Options / Instance Settings if displayed.
7. Complete configuration, create the machine, and verify private IP, vSwitch ID, SG, and role on the instance details page.

Console navigation paths may change across UI updates; verify resource names, regions/zones, accounts, and permissions at operation time. Do not use the main Alibaba Cloud root account for routine operations.

### 3.4. Changing the vSwitch of an Existing ECS

This is a network-impacting change. According to Alibaba Cloud documentation updated in 2026, a mechanism exists to **switch the primary ENI to another vSwitch within the same VPC and same zone** when instance prerequisites are met. This **requires stopping the ECS** and may change the private IP.

Operational workflow:

1. Record instance ID, zone, VPC, old vSwitch, primary private IP, EIP/public IP, SG, dependent routes, and DNS.
2. Check support conditions for the current ECS type/image/state; confirm the target vSwitch is in the **same VPC, same zone**, and has available IPs.
3. Prepare backup/snapshot, maintenance window, health checks, and rollback plan.
4. Gracefully stop the application, then **stop the ECS** as required by the tool.
5. Perform **Change vSwitch** or the corresponding API; choose the target vSwitch and new IP if needed.
6. Start the ECS; verify private IP, default gateway, routes, SG, DNS, load balancer targets, and database connectivity.
7. Update systems depending on the old IP: allowlists, application configs, internal DNS, monitoring, firewalls, and scripts.
8. Run end-to-end tests; mark complete only after verifying all dependencies.

If the machine uses a **manually configured static IP inside the OS**, network settings may become invalid after changing subnets. Do not assume changing a vSwitch is an online, zero-downtime operation.

**Moving to a different zone or region** is an ECS and data migration/recovery problem with distinct requirements; it cannot be treated as a simple vSwitch change. Changing VPCs has even stricter limitations and also requires stopping the instance in supported scenarios.

## 4. Attaching a Security Group: Controlling ECS Traffic

### 4.1. How Does a Security Group Work?

A **Security Group** is a virtual firewall controlling **inbound** and **outbound** connections for an ECS/ENI, covering both VPC-internal traffic and traffic over public paths. A rule typically defines:

- **Direction:** Inbound or Outbound.
- **Protocol:** TCP, UDP, ICMP, or service-supported protocols.
- **Port range:** e.g., TCP 443 or TCP 8080.
- **Source / Destination:** CIDR or supported authorization object.
- **Action:** Allow or Deny.
- **Priority:** evaluation order of rules, depending on SG type.

Security Groups are **stateful**: when a flow is permitted, return traffic belonging to that session is normally allowed without writing reverse rules for every packet. This differs from a vSwitch-level **Network ACL**, which is **stateless** and requires explicit rules for both outbound and return directions.

| Characteristic | Security Group | Network ACL |
| --- | --- | --- |
| Attachment point | ECS/ENI | Associated vSwitch |
| Connection tracking | Stateful | Stateless |
| Purpose | Workload-role network permissions | Coarse subnet-level filter |
| Return traffic on valid sessions | Handled automatically by session state | Requires explicit rules for return direction |
| Replaces RAM policy? | No | No |

**Security Groups do not replace OS firewalls, application authentication, TLS, or data access policies.**

### 4.2. Basic and Enterprise Security Groups

Alibaba Cloud provides **Basic Security Groups** and **Enterprise Security Groups** with different default rules and capabilities. Confirm which type you are using during design:

- Basic SGs have internal intra-group communication policies and certain convenience defaults; left unchanged, permissions may be broader than intended.
- Enterprise SGs lean toward stricter isolation with different default rules; do not assume all outbound traffic is allowed.
- When attaching multiple Security Groups to the same resource/ENI, the groups must be **type-compatible**; Basic and Enterprise groups cannot be mixed arbitrarily.
- Evaluation of multiple rules and Deny/Allow precedence must follow official priority rules; **do not intuitively sum Allow rules and overlook Deny rules**.
- Limits on SGs per ENI, rules per SG, and quotas depend on product limits. Check **Quota Center** before large-scale designs.

An ECS must belong to **at least one Security Group**; you cannot launch an ECS completely outside any SG to "test quickly."

### 4.3. Designing Groups for the Learning System

Suppose a Java/Spring Boot service uses internal HTTP **8080** behind a load balancer, with RDS as the database and documents stored in OSS.

| SG / Component | Required Inbound | Required Outbound | Meaning |
| --- | --- | --- | --- |
| ALB/LB SG if model supports SG binding | HTTPS 443 from permitted clients | Call backend TCP 8080 | Application entry point |
| `sg-learning-app` for ECS | TCP 8080 from identified LB sources | HTTPS 443 to OSS/API endpoints, DB TCP to RDS if needed | Do not expose 8080 directly to the Internet |
| Admin/bastion SG if present | SSH 22 only from approved admin sources | SSH to permitted ECS targets | Separates management plane |
| RDS | Apply appropriate **RDS IP whitelist/access control** | Per product | RDS is not necessarily governed like an ECS SG |

**Technical note:** how "LB sources" are identified depends on the load balancer product, mode, and network design. With Basic SGs, SG-referencing rules may be used where supported; some Enterprise SG types do not support SGs as authorization objects. When using CIDRs, identify the **actual source addresses** of traffic reaching the ECS rather than assuming it is always the end-user IP or a single load balancer IP.

### 4.4. Example Minimal Network Rules

Suppose application nodes must accept TCP 8080 only from the subnet containing appropriate LB source addresses, with CIDR **10.20.1.0/24** (illustrative). Logical policy:

~~~text
SG sg-learning-app
  INBOUND:
    ALLOW TCP 8080 from 10.20.1.0/24    # Only if this is the real LB source CIDR
    ALLOW TCP 22   from 10.20.99.10/32  # Only if SSH admin access is genuinely required
  OUTBOUND:
    ALLOW TCP 443  to required OSS/service endpoints
    ALLOW TCP 3306 to RDS private address (if app uses MySQL)
  DEFAULT / OTHER:
    Deny or baseline as configured by SG type; verify explicitly
~~~

This is a **policy intent table**, not CLI syntax or JSON rules to submit directly to Alibaba Cloud. Port 3306 is just a MySQL example; the actual database port may differ.

Be cautious with `0.0.0.0/0` inbound for SSH 22, RDP 3389, Redis 6379, or databases. If a web API must be public, place an ALB or appropriate entry point in front; consider TLS, WAF, and rate limiting based on risk.

### 4.5. Attaching a Security Group in the Console

**During ECS creation:** choose an existing SG in the same VPC or create a new one under **Network and Security Group**. Review console-suggested rules before confirming; "quick enable ports" may be broader than required.

**For an existing ECS:**

1. Open **ECS → Instances**, select the right region/resource group and instance.
2. Open the instance's Security Groups/Networking tab or the SG management page.
3. Add an SG or update the SG list within VPC and quota limits.
4. Confirm **management access** still works before removing the old SG.
5. Test valid requests and unauthorized requests; check logs and network reachability.
6. Record the change for auditing and rollback.

When replacing an SG on a live instance, the safe order is usually **add the new group, test, then remove the old group**, if conditions allow. Changing SGs/rules can interrupt active sessions and management access; evaluate beforehand.

### 4.6. Traffic Routing Must Be Designed Beyond the SG

Suppose an ECS allows outbound TCP 443 to OSS, yet lacks a private endpoint, NAT/EIP, or proper network route. The connection will still fail. Accessing a service requires all of the following simultaneously:

- **Route** to the destination (within VPC, via NAT, private endpoint, or supported network path).
- **Security Group/NACL** permitting the flow.
- **DNS** resolving the endpoint to an address matching that network path.
- **TLS** and compatible protocol.
- **RAM policy** and resource policy authorizing the OSS API call.

Conversely, an instance having an EIP does not mean every public port is open; security groups and OS firewalls still control connectivity.

## 5. Attaching a RAM Role: Granting Permissions to the ECS Application

### 5.1. A RAM Role Is Not a Security Group

**Resource Access Management (RAM)** manages identities and permissions for Alibaba Cloud API calls. On ECS, an **instance RAM role** enables programs running inside the machine to obtain **temporary Security Token Service (STS) credentials** via the **Instance Metadata Service (IMDS)**.

Instead of storing long-term AccessKey IDs/Secrets in `application.yml`, environment files, or Git, the application uses the Alibaba Cloud SDK's credential provider to fetch credentials from the attached role. Credentials are automatically refreshed before expiration by an appropriate provider.

| Concept | Role |
| --- | --- |
| Role **Trust policy** | Specifies which service principal may assume the role; for an ECS instance RAM role, the trusted service is ECS |
| Role **Permission policy** | Allows/denies actions on Alibaba Cloud resources, such as OSS GetObject |
| **Attach role to ECS** | Binds the role to the instance so workloads on ECS can use its credentials |
| **IMDS** | Serves instance metadata/credentials under supported protection modes |
| **STS credentials** | Temporary AccessKey ID/Secret and Security Token with an expiration time |
| **SDK credential provider** | Automatically requests/refreshes credentials, avoiding hardcoded keys in code |

An ECS can only have **one instance RAM role** attached at a time per current documentation. If an instance has multiple API requirements, design appropriate permission policies on that role; if multiple workloads need vastly different permissions, consider separating instances or using a platform-supported workload identity mechanism.

### 5.2. Trust Policy for ECS

A role trusting the Alibaba Cloud **ECS** service can use a trust policy like:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": ["ecs.aliyuncs.com"]
      },
      "Action": ["sts:AssumeRole"]
    }
  ]
}
~~~

This is a **trust policy**. It answers **who may assume the role**, not whether OSS reads are permitted. To allow the service to act on OSS, attach a separate permission policy to the role.

### 5.3. Permission Policy: Read-Only Access to One OSS Prefix

Suppose private OSS bucket `learning-files-prod` stores public course materials for the backend under prefix `lessons/`. The application role only needs to retrieve objects:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:learning-files-prod/lessons/*"
      ]
    }
  ]
}
~~~

With this policy, the role **does not** gain permissions to delete objects, write objects, or manage the bucket. If the application needs `ListObjects` or other actions, identify the exact API and grant only the required permissions/resources. In real deployments, verify bucket/prefix ARNs, bucket policies, KMS encryption, and related conditions.

**This example does not grant URL access to learners at the business layer.** Spring Boot must still verify whether a student is authorized for a document before returning the file or issuing a protected link.

### 5.4. Workflow to Create and Attach an Instance RAM Role

**Step 1 — Create the role.** Open **RAM console → Identities → Roles → Create Role**. Choose **Alibaba Cloud Service** as trusted principal, select **ECS**, and give a clear name such as `LearningApiEcsRole`.

**Step 2 — Attach the policy.** Create a custom policy for reading the OSS prefix and attach it to the role. Avoid `AdministratorAccess` or `AliyunOSSFullAccess` when only `GetObject` is needed.

**Step 3 — Authorize the operator.** An administrator attaching a role to ECS needs appropriate ECS permissions (such as `ecs:AttachInstanceRamRole`) and **`ram:PassRole`** where applicable. Permissions to create/edit roles/policies must also be separately restricted; do not grant wildcards without need.

**Step 4 — Attach the role to ECS.** In the ECS console, select the instance → **Instance Settings → Attach/Detach RAM Role**, select the role, and confirm. When creating a new ECS, the instance RAM role can be selected under advanced settings.

**Step 5 — Verify.** Confirm ECS details show the expected role. Inside ECS, use a supported SDK/CLI to verify the program obtains temporary credentials and can call `oss:GetObject` on an authorized object.

**Step 6 — Test denial.** Try reading an object outside the prefix or performing an unauthorized action in a test environment. The expected outcome is `AccessDenied`. Never use real student resources to test object deletion.

**Step 7 — Monitor and review.** Audit ActionTrail/API logs, application error codes/request IDs, metadata access, and role permissions periodically.

### 5.5. Security Hardening Mode for Instance Metadata

Although IMDS issues temporary credentials, **SSRF** or application bugs can allow attackers to query metadata from inside the ECS environment. Alibaba Cloud supports **Security Hardening Mode** for IMDS, requiring a metadata token before reading sensitive data.

For new ECS instances, select **Metadata Access Mode → Security Hardening Mode** when supported by the image and runtime. For running ECS instances, confirm SDK/agent/cloud-init compatibility before switching modes; older scripts using tokenless metadata requests may break after switching.

When calling APIs, prefer **credential providers supporting hardened metadata mode**. Never dump metadata responses to stdout or logs. STS credentials remain valid secrets until expiration; protect them and keep them out of dashboards and tickets.

### 5.6. Using ECS Role Credentials in Java/Spring Boot

In Alibaba Cloud Java SDK documentation, the **Credentials library** supports type `ecs_ram_role` to fetch credentials from IMDS. Abbreviated provider configuration example:

~~~java
import com.aliyun.credentials.Client;
import com.aliyun.credentials.models.Config;

// Illustrates credentials configuration; requires a library version supporting
// the chosen metadata mode, and the target SDK API must accept a compatible provider.
Config credentialsConfig = new Config();
credentialsConfig.setType("ecs_ram_role");
credentialsConfig.setRoleName("LearningApiEcsRole");
credentialsConfig.setDisableIMDSv1(true);

Client credentialsClient = new Client(credentialsConfig);

// Pass provider/credentialsClient via an adapter supported by the active OSS/OpenAPI SDK.
// Never call getAccessKeySecret() to log it.
~~~

This snippet **illustrates creating a credentials client** and is not a standalone compilable/deployable OSS download program. Dependencies, versions, and how the credentials provider integrates with the OSS SDK vary across SDK generations. Consult official documentation and integrate the provider matching your actual version.

With the **Alibaba Cloud CLI** running inside an ECS, one way to configure role-based auth instead of long-term AccessKeys (per supported CLI version) is:

~~~bash
# Run inside an ECS with an attached RAM role and compatible CLI installed.
aliyun configure --profile learning-ecs-role --mode EcsRamRole

# Select the profile when calling authorized read APIs.
# Never pass AccessKeys or STS tokens on the command line or in logs.
~~~

Do not run `EcsRamRole` on a laptop lacking ECS metadata and conclude the role is broken. Local development machines require an appropriate local authentication method, such as SSO/STS per organizational policy.

### 5.7. Do Not Confuse Workload Roles with Administrator Roles

A role attached to an ECS is for **applications inside the ECS calling Alibaba Cloud APIs**. An engineer's permission to access the console, create ECS instances, edit SGs, or SSH into machines is **a separate identity/permission mechanism**. Attaching a role to an ECS does not grant console rights to engineers, nor does it open SSH into the server.

## 6. Integrated Practice: Deploying a Spring Boot API with OSS

### 6.1. Problem Statement

A team builds an API serving learning content:

- The application runs on two ECS instances in **Zone A** and **Zone B** of the same region.
- Users connect over HTTPS through a load balancer; the backend listens on TCP 8080.
- The API needs to read files in **OSS prefix `lessons/`** and connect to a managed database at a private address.
- ECS instances must not expose SSH, RDP, or the Spring Boot port directly to the entire Internet.
- The application uses a **RAM role** instead of AccessKeys saved in files.
- Connectivity, permissions, and resources are monitored to control scaling costs.

### 6.2. Target Architecture Diagram

~~~mermaid
flowchart TB
    USER["Learners"] -->|"HTTPS 443"| ALB["ALB / HTTPS Entry"]
    subgraph VPC["VPC 10.20.0.0/16"]
      subgraph A["Zone A / vsw-app-a 10.20.10.0/24"]
        ECS1["ECS app-a<br/>SG sg-learning-app"]
      end
      subgraph B["Zone B / vsw-app-b 10.20.20.0/24"]
        ECS2["ECS app-b<br/>SG sg-learning-app"]
      end
      ALB -->|"HTTP 8080, authorized source"| ECS1
      ALB -->|"HTTP 8080, authorized source"| ECS2
      ECS1 -->|"Private DB traffic"| DB[("RDS private address")]
      ECS2 -->|"Private DB traffic"| DB
    end
    ECS1 -->|"HTTPS / SDK"| OSS[("OSS lessons/*")]
    ECS2 -->|"HTTPS / SDK"| OSS
    ROLE["RAM role: LearningApiEcsRole<br/>oss:GetObject lessons/*"] -. "Attach to each ECS" .-> ECS1
    ROLE -. "Attach to each ECS" .-> ECS2
    AUDIT["Monitoring / audit"] -.-> ECS1
    AUDIT -.-> ECS2
~~~

**Two ECS instances sharing the same role** makes sense only when they perform the same type of work and need the exact same permission set. If one ECS serves web traffic while another processes sensitive data, consider separate roles and isolate workloads/instances along security boundaries.

### 6.3. Sample Configuration Table

| Attribute | Example Value | Verification |
| --- | --- | --- |
| Region | A region matching users and services | ECS/OSS/RDS supported in the region |
| VPC | `10.20.0.0/16` | Non-overlapping with connected networks |
| ECS A | Zone A, `vsw-app-a` | Receives IP `10.20.10.x` |
| ECS B | Zone B, `vsw-app-b` | Receives IP `10.20.20.x` |
| ECS SG | `sg-learning-app` | Same VPC; rules do not expose admin ports |
| Inbound API | TCP 8080 from valid LB source | Do not open `0.0.0.0/0` |
| Outbound OSS | TCP 443 to valid endpoint | Valid network path, DNS, and RAM permissions |
| Outbound DB | DB port only to private endpoint | RDS whitelist and TLS when needed |
| RAM role | `LearningApiEcsRole` | Trusts ECS with `GetObject` policy |
| Metadata mode | Security Hardening Mode when compatible | SDK accepts tokens/credentials |
| Observability | CloudMonitor, application logs, ActionTrail | Track latency, errors, and policy changes |

All resource names, addresses, and targets are **practice data**, not existing live resources.

### 6.4. Step-by-Step Execution

**Step 1 — Create or select VPC/vSwitches.** Create the VPC per planned CIDR if not yet present. Create `vsw-app-a` and `vsw-app-b` in two zones with sufficient IPs and supported services.

**Step 2 — Create the Security Group.** Create the SG in the same VPC with owner/environment tags. Add inbound TCP 8080 from the actual LB source addresses and required outbound rules. If SSH is required, allow only from Bastion/VPN/Workbench per approved model, never from the entire Internet.

**Step 3 — Create the RAM role.** In RAM console, create a role trusting ECS; attach a custom policy allowing reads only on the required OSS prefix. The deployer requires corresponding `ram:PassRole` permission.

**Step 4 — Create two ECS instances.** Select zone-appropriate vSwitches, VPC-matched Security Group, and attach the role. Enable metadata protection mode when compatible. Choose image, CPU/RAM, and disks per load; omit EIPs if instances only serve internal traffic and have required paths for updates/OSS.

**Step 5 — Deploy Spring Boot.** Bind the service on `0.0.0.0:8080` or an appropriate interface, protected behind the designed SG/OS firewall and LB path. Restrict readiness/health endpoints to authorized probes. Do not embed Alibaba Cloud AccessKeys in `application.yml`.

**Step 6 — Connect database/OSS.** Use the RDS private endpoint and matching whitelist; for OSS, use the SDK with the RAM role credentials provider. Without an EIP, ensure proper network paths to needed endpoints (such as routes, NAT, or private endpoints).

**Step 7 — Register ECS in the load balancer.** Select server group, backend port, and health checks. Test request routing through the LB across both zones, terminating HTTPS at the appropriate TLS endpoint.

**Step 8 — Verify Allow/Deny behavior.** Test valid requests to ECS via LB, attempt backend access from an unauthorized source, test `oss:GetObject` on the permitted prefix, and test an out-of-scope OSS action.

**Step 9 — Observe and control costs.** Collect ECS CPU/memory/disk/network metrics, Spring Boot logs, LB 4xx/5xx/health, audit SG/role edits, and review ECS/disk/EIP/NAT/data transfer/monitoring bills.

### 6.5. Example Check from a Test ECS

From an **authorized test machine inside the VPC** once the service is running:

~~~bash
# Use the actual backend ECS private IP from your lab environment.
# This test is only valid from a source allowed by the SG.
curl --fail --silent --show-error --connect-timeout 3 --max-time 10 \
  http://10.20.10.15:8080/actuator/health/readiness

# Check DNS resolution for the target endpoint.
# The name below is an example; replace with your provisioned endpoint.
nslookup oss-endpoint.example.com
~~~

**Note:** `/actuator/health/readiness` must be enabled and access-controlled in Spring Boot. A `200` result proves the app responds over the test path, not that every security layer is correct.

From an ECS **not permitted by the SG**, test the same port in the test environment. Do not rely on a timeout alone to conclude the SG blocked it, because routing, NACLs, OS firewalls, or a stopped service can produce similar symptoms.

## 7. Systematic Permission and Connectivity Testing

### 7.1. Test Matrix

| Scenario | Condition | Expected Result | Layer Verified |
| --- | --- | --- | --- |
| Client calls API via LB | HTTPS 443, valid token | Succeeds | TLS, LB, app |
| LB calls ECS app-a/app-b | Port 8080 from valid LB source | Backend healthy | SG, OS, app |
| Unknown host calls backend directly | Source outside SG scope | Blocked | SG/NACL/OS |
| ECS reads OSS `lessons/chapter-01.pdf` | Valid role and policy | Succeeds | Network + RAM + OSS |
| ECS reads OSS outside prefix | Role has only example policy | `AccessDenied` | RAM/resource policy |
| ECS attempts object deletion | Role lacks `DeleteObject` | `AccessDenied` | RAM |
| ECS connects to private RDS | Route, SG egress, RDS whitelist valid | Succeeds | Network + DB |
| ECS lacks route to OSS | Role still has `GetObject` | Network timeout/unreachable | Network |
| Role unattached or provider fails token | Network path still works | Credentials/authentication error | IMDS/STS |
| Change vSwitch while stopped | Private IP may change | Re-verify connectivity after startup | Network/config |
| Remove old SG without keeping admin path | SSH/health may break | Must have rollback/recovery | Operations |

Every test should log **source, destination, port, protocol, timestamp, resource, action, and result**. Never log tokens or AccessKey Secrets during API tests.

### 7.2. Isolating Errors by Layer

**Symptom: HTTP requests to Spring Boot time out.**

Check in order: instance Running, correct private IP, app listening on port 8080, health checks, routes, security group ingress/egress, NACLs, OS firewall, and finally load balancer target health.

**Symptom: Spring Boot calls to OSS return `AccessDenied`.**

The network path is likely open. Check whether the role is attached, which principal the SDK uses, whether the `oss:GetObject` policy specifies the right resource, bucket policies, and conditions. Do not attach admin permissions just to troubleshoot.

**Symptom: SDK reports missing credentials.**

Check instance role, metadata access mode, Credentials library/SDK compatibility with IMDS hardening, and whether environment variables or other configs take precedence with an old AccessKey. Never print STS tokens in logs to "debug."

**Symptom: Cannot connect to RDS.**

Check private endpoint, port, DNS, SG outbound, NACLs, RDS whitelist, and DB health. **A RAM role for OSS does not open database ports.**

### 7.3. Using Network Path Analysis Tools

If **Alibaba Cloud Network Intelligence Service (NIS) Reachability Analyzer** is supported in your configuration, it can analyze routes, SGs, and NACLs to locate blocking components. This is a configuration analysis tool, **not a data-plane measurement**. You still need to send real TCP/HTTPS requests and inspect service logs.

With CloudMonitor, the Java app can track p95/p99 HTTP latency, error rate, CPU, disk, network throughput, and failed OSS call counts. Use ActionTrail to track changes to SGs, roles, and supported administrative actions.

## 8. Changing Configuration on a Running ECS and Rollback

### 8.1. Impact Matrix of Changes

| Operation | What Changes? | Impact to Anticipate |
| --- | --- | --- |
| Add/modify Security Group rule | Inbound/outbound traffic rules | Takes effect on the network path; mistakes can sever connections |
| Attach/detach Security Group | Set of rules applied to ECS/ENI | Risk of blocking active flows, especially SSH and health checks |
| Attach/replace instance RAM role | Cloud API identity of workload | Credential provider and active token sessions may be affected |
| Edit role permission policy | API action permissions | APIs may be denied; check propagation and credential/session behavior |
| Change vSwitch (same VPC/zone) | Primary ENI and private IP | Requires stop, causes downtime, and breaks IP dependencies |
| Change VPC | Network boundary of ECS | Requires stop and strict limitations; requires migration planning |
| Change Security Hardening Mode | How IMDS is accessed | Legacy SDKs/scripts may fail metadata calls if incompatible |

### 8.2. Example Safe Security Group Replacement Workflow

An instance currently uses `sg-old` and needs to move to `sg-learning-app`:

1. Inventory all currently permitted traffic, including SSH/Workbench/VPN, LB health checks, RDS, OSS, and monitoring agents.
2. Author the new SG rules; verify type, VPC, priority, Deny rules, and baseline defaults.
3. **Add the new SG first**, if group count and type compatibility allow; observe required connections.
4. Test from both permitted and blocked sources; confirm no unintended public access exists.
5. Detach the old SG after confirming main traffic flows and management paths remain intact.
6. Monitor for new errors, record audit logs, and roll back by re-attaching the prior SG if possible.

Note that existing open session states may linger briefly; to prove a new rule works, test a **new connection**, not just a previously open TCP session.

### 8.3. Example Revoking RAM Role Permissions

If an application no longer needs to read OSS, remove or narrow `oss:GetObject` on the role after identifying consumers and testing. When switching roles, detach/replace per ECS workflow, update/refresh the credential provider, and monitor for errors.

**Do not assume** modifying a trust policy or detaching a role immediately invalidates every previously issued temporary credential. Account for session lifetimes, lingering permissions, and additional service-level controls.

### 8.4. Example vSwitch Migration and Dependency Checklist

Before changing the vSwitch of a running ECS, record a checklist:

~~~yaml
migrationPlan:
  instance: "ecs-learning-app-a"
  oldVpc: "vpc-learning-prod"
  oldVSwitch: "vsw-app-a"
  newVSwitch: "vsw-app-a2"
  sameZone: true
  plannedDowntime: "approved-maintenance-window"
  privateIpMayChange: true
  dependencies:
    - "load-balancer backend registration / health check"
    - "DNS records and service discovery"
    - "RDS whitelist and firewall rules"
    - "application static IP configuration"
    - "monitoring alerts and runbooks"
    - "backup/snapshot and rollback path"
  checks:
    - "ECS running after change"
    - "new private IP confirmed"
    - "LB health check healthy"
    - "RDS and OSS access successful"
    - "API SLO within target"
~~~

This is a **change-control plan template**, not a directly executable ECS API input. During migration, verify product conditions regarding primary ENI, public IP, and constraints with load balancers/other services.

## 9. Scaling, Security, and Long-Term Operations

### 9.1. Dual-Zone Works Only When All Layers Are Covered

Two ECS instances in two vSwitches across two zones reduce single-zone dependency, yet the system can still fail if:

- The load balancer sends traffic to only one backend.
- The database depends on a single non-HA instance/zone.
- Both ECS instances share a misconfiguration, broken image, or under-privileged RAM role.
- DNS, certificates, or paths to OSS fail.
- Auto Scaling lacks sufficient vSwitch IPs or ECS quota at peak traffic.

Design the **Auto Scaling group** or scaling workflow with the exact list of vSwitches, Security Groups, and instance RAM role in the launch template/scaling configuration. Verify IP quotas, instance families, disks, and zone capacity before relying on scale-out.

### 9.2. Least Privilege Across Every Layer

- **ECS operator:** allowed to view/modify only scoped instances, vSwitches, SGs, or roles. Role attachment permissions must be tightly controlled since they can become privilege escalation paths.
- **ECS workload:** role holds only required API permissions, e.g., reading a single OSS prefix; uses STS credentials.
- **Network security:** SGs/NACLs and LB paths scoped per service; no unnecessary public SSH or backend APIs.
- **Application security:** TLS and business authentication/authorization; being in the same VPC does not entitle a machine to read student data.
- **Data security:** RDS private access, whitelists, data encryption, backups/restores, and DB authorization policies.
- **Audit:** monitor network/role change events, admin logins, and retain logs per access policy.

### 9.3. Monitoring and Cost

| Component | Related Metrics / Costs | Goal |
| --- | --- | --- |
| ECS | CPU, RAM, disk IOPS, network, instance hours | Avoid oversized instances or capacity shortfalls |
| vSwitch | Remaining IPs, zone availability | Prevent scale-out failures due to IP exhaustion |
| Security Group | Rule change audits, blocked connections, health failures | Catch misconfigurations and unexpected edits |
| RAM role | STS credential errors, AccessDenied, policy edits | Detect overly broad or missing permissions |
| OSS | API requests, storage, transfer, error rate | Track document read demand |
| RDS | Connections, latency, CPU, data transfer | Maintain data tier stability |
| EIP/NAT/LB | Bandwidth, traffic, operating hours | Control network fees and load capacity |
| Logs/metrics | Storage volume, retention, queries | Balance observability with cost |

**Security Groups and RAM roles are not two "security servers" requiring dedicated CPUs**, yet configuration changes strongly impact access, operations, and risk. Total cost of a multi-zone design must add ECS, disks, load balancers, databases, cross-zone/Internet traffic per billing policy, and telemetry.

## 10. Common Misconceptions

**"VPC and vSwitch are the same."** A VPC is a regional virtual network; a vSwitch is a subnet inside one zone of that VPC.

**"A Security Group only applies to the vSwitch where it lives."** Security Groups bind to ECS/ENIs and are VPC/region-scoped resources, not ACLs tied to a single vSwitch.

**"Attaching a RAM role automatically lets ECS reach OSS."** Not enough: you also need a network path, DNS, TLS, and permitting OSS/RAM policies.

**"Opening outbound 443 in SG lets you connect to every endpoint."** Routes, NAT/endpoints, NACLs, OS firewalls, and service policies can still block traffic.

**"Security Groups are stateless."** SGs are stateful; vSwitch NACLs are stateless.

**"A role lets administrators log in over SSH."** An ECS-attached role gives cloud API identity to workloads; it does not replace SSH keys, Workbench, OS users, or console permissions.

**"Being in the same Basic SG always means isolated."** Basic SGs have specific intra-group communication/baseline rules; check internal policies and inter-instance permissions.

**"With two Security Groups, all Allow rules simply combine freely."** Rules are evaluated by priority, SG type, Deny rules, and defaults; conclusions must rest on effective policy.

**"Changing an ECS vSwitch anytime never affects IPs."** Changing the primary vSwitch may require stopping the instance and changing its private IP, causing downtime and requiring dependency updates.

**"STS tokens are not secret because they expire."** STS credentials can still be abused while valid and must be protected against exposure via IMDS/SSRF.

**"Give one Admin role to all ECS instances to avoid AccessDenied."** Broad permissions increase the blast radius if an app is exploited; separate workloads or narrow permissions.

## 11. Deployment Checklist and Exercises

### 11.1. Pre-Production ECS Checklist

- [ ] Region/zones selected for latency, HA needs, instance families, and product support.
- [ ] VPC and vSwitch CIDRs do not overlap and have sufficient IPs for scale-out.
- [ ] Primary ENI/private IPs match design; avoid hardcoding IPs in DNS/service discovery when possible.
- [ ] Application ECS instances have no public IP/EIP unless genuinely required.
- [ ] Security Group is in the right VPC, right type, with least-privilege inbound/outbound rules.
- [ ] Management ports SSH/RDP are not open to `0.0.0.0/0`; approved admin path exists.
- [ ] Reviewed Basic/Enterprise SG defaults, intra-group traffic, and rule priorities.
- [ ] Checked NACLs, route tables, and OS firewalls alongside SGs.
- [ ] Dedicated workload RAM role exists, trusting ECS with exact Action/Resource permissions.
- [ ] Role is attached to the target ECS; SDK uses temporary credentials instead of long-term AccessKeys.
- [ ] IMDS Security Hardening Mode configured where compatible and validated with SDK/agents.
- [ ] Tested one permitted OSS operation and one operation expected to be denied.
- [ ] Verified LB → ECS → RDS/OSS path and return traffic.
- [ ] Health checks, logs, CloudMonitor, ActionTrail, and alert owners are configured.
- [ ] Dual-zone design includes backend/database redundancy, not merely two vSwitches.
- [ ] Backup, rollback, and maintenance plans exist for vSwitch or network changes.
- [ ] Total cost estimated for ECS, disks, NAT/EIP, LB, OSS, database, and observability.

### 11.2. Configuration Choice Exercises

You have three requirements:

**A.** A Spring Boot backend receives TCP 8080 only from the LB, with no public SSH; it reads PDFs from OSS prefix `lessons/`.

**B.** A payment-processing job has permissions to write data to OSS prefix `reports/`, but must not read lesson materials.

**C.** An administrator engineer needs to replace the Security Group of a production ECS during a maintenance window and verify results.

Answer the following:

1. Should A and B share the same instance RAM role? Why or why not?
2. Which inbound rules does A's Security Group need? Which other network controls should be checked?
3. If ECS A has no EIP, is it guaranteed unable to call OSS? What should be checked?
4. When C wants to attach a role to ECS, why must `ram:PassRole` be reviewed separately?
5. If C moves ECS A to another vSwitch in the same VPC but a different zone, can the standard "Change vSwitch" operation be used?
6. When the Spring Boot API on ECS times out, why shouldn't you immediately blame a wrong RAM role?
7. When OSS returns `AccessDenied`, why shouldn't you immediately blame a wrong Security Group?
8. What test proves an unknown source cannot reach the backend API?
9. If ECS B is placed in the same Security Group as A, is it automatically permitted to connect to all ports on A?
10. When scaling out additional ECS instances in Zone B, which attributes must be replicated so new nodes have identical functionality and security boundaries?

**Hints:** (1) Separate roles and/or instances when permission needs differ sharply. (2) Only TCP 8080 from real LB sources; check outbound, NACLs, OS firewall, routes. (3) No; it may use private endpoints or NAT/valid paths—check DNS and IAM. (4) Attaching a privileged role can grant the workload broader permissions, requiring separate governance. (5) No; standard vSwitch changes require the same zone per product rules. (6) Timeouts usually stem from networking, OS, LB, or the app; IAM only affects cloud APIs. (7) `AccessDenied` is typically authorization or bucket policy/role; networking may be fine. (8) A fresh connection from an unauthorized test host, recording route/policy and response. (9) Depends on SG type, intra-group policy, and active rules. (10) Appropriate vSwitch/zone, SG, RAM role, image, user data, bootstrap, disks, health checks, monitoring, autoscaling, and policies.

## 12. Official Documentation for Deployment Reference

Operations, product limits, and console layouts may change over time. Verify documentation for your exact region and ECS type:

- [ECS: Create an instance by using the wizard](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-instance-by-using-the-wizard) — selecting VPC, vSwitch, Security Group, and Advanced Options.
- [ECS: Change the vSwitch of an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/replace-the-switch-of-an-ecs-instance) — same-VPC/zone constraints, stopping the instance, and private IP change risks.
- [ECS: Change the VPC for an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-vpc-of-an-ecs-instance) — limits and impact of network migration.
- [ECS: Security Group overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-44) — traffic filtering principles, Basic/Enterprise SGs.
- [ECS: Security Group rules](https://www.alibabacloud.com/help/en/ecs/user-guide/security-group-rules) — stateful behavior, priorities, baselines, and group swap order.
- [VPC: Access control](https://www.alibabacloud.com/help/en/vpc/access-control) — comparing Security Groups with Network ACLs.
- [ECS: Attach an instance RAM role](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance) — trust/permission policies, attaching roles, and temporary credentials.
- [ECS: Enforce security hardening mode for metadata](https://www.alibabacloud.com/help/en/ecs/user-guide/access-instance-metadata-using-hardened-only-mode) — protecting IMDS with metadata tokens.
- [ECS: Limits and quotas](https://www.alibabacloud.com/help/en/ecs/user-guide/limitations) — checking SG, ENI, instance type, and zone quotas.
- [Alibaba Cloud CLI: ECS RAM role credentials](https://www.alibabacloud.com/help/en/cli/ecs-ram-role) — configuring CLI to use an instance role.

**Properly binding vSwitch, Security Group, and RAM role** gives an ECS the right address and network paths while ensuring the application receives only the Alibaba Cloud permissions it genuinely needs. Combined with multi-zone design, monitoring, permission testing, and network change planning, teams can deploy Spring Boot and data services on Alibaba Cloud securely, scalably, and cost-effectively.
