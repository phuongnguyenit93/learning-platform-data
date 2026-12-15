# Security Group Policy: Controlling Network Flows in the Cloud

## Lesson Objectives

In the **Cloud and Infrastructure** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson guides how to design, apply, and test **security group policies**: rules that restrict which network connections are permitted to or from a cloud resource. This is an infrastructure defense layer complementing authorization by **subject, action, resource, and context**; it does not replace RBAC, ABAC, object-level permissions, tenant-level permissions, authentication, or server-side decisions.

After this lesson, you will be able to:

- Distinguish **network security groups** from **IAM policies**, **application authorization policies**, application-layer firewalls, and network ACLs.
- Clearly specify the **source, destination, protocol, port, traffic direction, scope, justification, and expiration** of a rule.
- Design multi-tier networking (load balancer → API → database) with **least privilege**, egress controls, environment isolation, and restricted *lateral movement*.
- Understand key differences between **AWS Security Groups**, **Azure Network Security Groups**, and **Google Cloud VPC firewall rules**, avoiding copying semantics incorrectly.
- Write Infrastructure as Code (IaC) examples, review changes, spot risky configurations, and test allowed/blocked access paths.
- Explain why an open TCP connection **does not mean** the caller is authorized to read invoices, update roles, or access another tenant's resources.

## 1. What Is a Security Group Policy?

A **security group policy** is a set of rules filtering network connections attached to a workload or network enforcement point of a cloud platform. Each rule answers a question like:

> Is traffic allowed **from source S to destination D**, over **protocol P**, **port C**, **ingress/egress direction**, and within a specific scope?

For example, an invoicing service has:

- **Application Load Balancer (ALB)** receiving HTTPS from the Internet on port `443`.
- **Invoice API** serving internally on port `8443`, which should only be called by the ALB.
- **PostgreSQL** on port `5432`, which should only be connected to by the Invoice API.

When proper network policies are applied, an unrelated virtual machine cannot open a direct connection to the database simply by knowing its IP address. Yet even when the ALB can reach the Invoice API, the API **still must** check tokens/sessions, user, action, owner/ACL, and tenant before returning an invoice.

### Control Layers to Distinguish

| Layer | What Does It Control? | Example | Does Not Guarantee |
| --- | --- | --- | --- |
| **Security group / network firewall** | Connections to/from IP, subnet, workload group, port, and protocol | ALB SG can call API:8443 | Alice is allowed to read Bob's invoice |
| **IAM / cloud identity policy** | Which cloud services/resources a cloud principal may operate on | Workload can call a specific cloud management API | Invoice API endpoint checked per-record permissions |
| **Authentication** | Identity and credentials of caller | Verify JWT issuer, audience, expiry | User has `invoice:export` permission |
| **Application authorization** | Subject–action–resource–context per RBAC/ABAC | Alice reads only invoices in tenant A shared with her | DB port is not exposed to the Internet |
| **WAF / API protection** | Application-layer request patterns, rate limits, and traffic filtering | Block certain risky HTTP requests | Owner/tenant checks on every object |
| **Encryption / mTLS** | Secures transport stream and optionally authenticates peers | TLS between ALB and API; mTLS between services | Business permissions after peer authentication |

**Conclusion:** a security group is a **network enforcement point**, whereas the decision "user X may perform action Y on object Z in tenant T" requires an **application authorization enforcement point** at the service or data layer.

## 2. From Subject–Action–Resource–Context to Network Policy

The module's authorization model remains useful for framing questions, though the objects of a network policy differ from those of a business policy:

| Dimension | In Security Group Policy | In Application Authorization |
| --- | --- | --- |
| **Subject / source** | CIDR address, subnet, SG-referenced source, or platform-supported workload criteria | User, service principal, actor, and effective subject |
| **Action** | Ingress/egress network connection with TCP/UDP/ICMP, relevant ports | `invoice:read`, `invoice:update`, `role:assign` |
| **Resource / destination** | NIC/instance/workload group, subnet, destination address/port | Invoice, file, report, role assignment, tenant object |
| **Context** | VPC/VNet, direction, protocol, network scope, region/environment, deployment time | Tenant membership, owner, ACL, role, ABAC, delegation, policy revision |
| **Decision** | Permit or block network traffic | ALLOW/DENY business decision and data protection |

An SG rule referencing the **API's security group** does not mean the cloud has authenticated the **end user** calling the API. If an untrusted workload is attached to the allowed security group, it gains the same network path. Therefore, permissions to create, edit, and attach network policies are also assets that must be protected with IAM.

### Key Design Questions

When writing network policies, answer:

1. Which workloads **truly need** to talk to which workloads?
2. What are the minimal protocols/ports, and who initiates the connection direction?
3. Is source traffic identified by CIDR or by a trusted workload group?
4. Is the scope production/staging, VPC/VNet, subnet, cloud account, or project?
5. Do rules change when the system autoscales, uses NAT, proxies, private endpoints, or a service mesh?
6. Are there alternate paths via peering, VPN, public endpoints, IPv6, load balancers, or jobs/workers?
7. Who approves changes, and how is it proven that non-allowlisted ports are blocked?

## 3. Ingress, Egress, Stateful Behavior, and Defaults

**Ingress (inbound)** is traffic initiated from outside going **into** the protected resource. **Egress (outbound)** is traffic that the resource actively initiates **outward** to elsewhere.

Example:

```text
Internet --HTTPS:443--> ALB --TCP:8443--> Invoice API --TCP:5432--> DB
```

A good policy must describe **both directions along the path** along with legitimate access requirements. However, if the firewall is **stateful**, return traffic for an allowed connection is typically recognized automatically; you do not necessarily need to open the entire ephemeral port range for connections to work.

### Comparing Semantics Across Platforms

| Platform | Relevant Mechanism | Key Considerations |
| --- | --- | --- |
| **AWS** | Security Groups attached to ENIs/supported resources | SGs are **stateful**, **allow** rules only (no deny declarations inside an SG); new SGs often default to allow-all outbound until managed; inbound defaults closed |
| **Azure** | Network Security Group (NSG) applied to subnet or network interface | NSGs support **allow and deny** by **priority**, are stateful, and have **default rules**; subnet/NIC rules combine per platform semantics |
| **Google Cloud** | VPC firewall rules and firewall policy types | No direct 1:1 AWS Security Group equivalent; rules have direction, priority, allow/deny, and supported targets; VPCs have **implied** ingress/egress rules |

**Do not copy conclusions like "default deny all egress" across clouds.** For instance, on AWS, new security groups often permit broad outbound traffic until restricted; on Google Cloud VPCs, implied ingress-deny/egress-allow behaviors must be evaluated alongside applicable rules; on Azure, default NSG rules and priority ordering must be accounted for.

These semantics are high-level summaries. During implementation, verify exact capabilities of the service version, workload type, and provider documentation; additional network layers such as network ACLs, route tables, centralized firewalls, private endpoints, or Kubernetes network policies also affect outcomes.

### Network ACL vs. Security Group

In AWS, **Network ACLs (NACLs)** operate at the subnet boundary and have **stateless** semantics with ordered allow/deny rules, unlike stateful **Security Groups** attached to resources/NICs. Valid connections may require accounting for return ports across stateless layers; do not mechanically apply "outbound allowed means return traffic passes automatically" to every network control.

## 4. Three-Tier Architecture and Security Boundaries

### Network Flow Diagram

```mermaid
flowchart LR
    User[Browser / Mobile] -->|HTTPS 443| ALB[Public ALB]
    ALB -->|TLS 8443| API[Invoice API]
    API -->|TCP 5432| DB[(PostgreSQL)]
    API --> IAM[Identity / Policy Service]
    API --> LOG[Audit / Observability]
    Worker[Report Worker] -->|Authorized API| API
    Other[Unrelated Workload] -. Blocked .-> DB
    Internet[Internet] -. Blocked direct .-> API
```

Zones to examine:

- **Public edge:** only the ALB or designated public endpoints intended to accept Internet traffic. Having a public ALB is no reason to expose the API or DB directly to the Internet.
- **Application zone:** the API only accepts traffic from permitted sources, such as the ALB SG and internal services that genuinely require connectivity.
- **Data zone:** the database accepts traffic only from authorized API/batch workers, with unnecessary egress restricted.
- **Management zone:** operational access via secure, authenticated, audited management mechanisms; never open SSH/RDP to the entire Internet by default.
- **Outbound dependencies:** the API may need DNS, IAM, log collector, secrets manager, or specific endpoints; do not overlook them and then loosen egress to allow-all indefinitely.

### Illustrative Baseline Policy

| Target | Direction | Counterpart Source/Destination | Protocol/Port | Allowed? | Justification |
| --- | --- | --- | --- | --- | --- |
| ALB | Ingress | Internet or valid client ranges | TCP/443 | Yes, **if ALB is intentionally public** | HTTPS entry point |
| ALB | Egress | Invoice API SG | TCP/8443 | Yes | Forward requests to API |
| Invoice API | Ingress | ALB SG | TCP/8443 | Yes | Only load balancer calls this path |
| Invoice API | Ingress | Internet | TCP/8443 | No | Do not bypass ALB/WAF |
| Invoice API | Egress | PostgreSQL SG | TCP/5432 | Yes | Query DB |
| Invoice API | Egress | Defined IAM, logs endpoints | Required port/protocol | Yes, explicit scope | Auth, authz, and auditing |
| Invoice API | Egress | Arbitrary Internet | TCP/0–65535 | No per baseline | Limit exfiltration and arbitrary connections |
| PostgreSQL | Ingress | Invoice API SG | TCP/5432 | Yes | Only application may connect |
| PostgreSQL | Ingress | 0.0.0.0/0 and ::/0 | TCP/5432 | No | Never make DB public |
| PostgreSQL | Ingress | Unrelated Workload | TCP/5432 | No | Prevent lateral movement |

Baselines must be tailored to the actual system. For IPv6, **`::/0` is also an Internet-wide scope**; never audit only IPv4 and declare a resource private.

## 5. Threat Model: Which Paths Can Cross Boundaries?

### 5.1. Lateral Movement Within the Same VPC/VNet

Suppose `worker-A` and Invoice API reside in the same private network. If API ingress allows the entire VPC CIDR on an administrative port, an attacker compromising `worker-A` can attempt to reach the API through a path meant only for operations teams.

The risk does not require the attacker to become a cloud admin; a single foothold workload plus an **overly broad network policy** suffices. Defense means segmenting by function, allowing only valid workload groups on exact ports, restricting admin access to dedicated endpoints, and enforcing authentication/authorization in the application.

### 5.2. Cross-Tenant in Shared Infrastructure

If tenant A and tenant B share the Invoice Service/DB, the service's SG can be completely correct while the API still suffers from **BOLA/IDOR**: Alice has a valid connection to the API and swaps `invoiceId` to a tenant B invoice.

**Security groups do not read a tenant ID inside HTTP bodies/URLs to make business authorization decisions.** The service must verify subject, action, resource, and current tenant context; repositories/queries must filter by tenant/owner/ACL. Even in architectures with per-tenant resources, SGs help isolate networks between cells/tenants, yet **still do not replace** per-resource authorization checks.

### 5.3. Open Egress and Exfiltration

An API may suffer from SSRF or code execution. If egress is open to all IPs/ports, an exploited endpoint can exfiltrate data to an arbitrary address or call other internal services.

An egress allowlist shrinks exposure but does not replace input validation, SSRF defenses, metadata service protection, secret management, sandboxing, and workload identity. An attacker can still abuse **destinations on the allowlist** if the application lacks controls.

### 5.4. Rules Referencing Overly Broad Groups

On platforms supporting SG-based source/destination references, an SG reference reflects **network membership of resources**, not "only valid applications." If too many resources are attached to `trusted-services-sg`, the rule `allow from trusted-services-sg` becomes overly broad.

Review both **the rules** and **which workloads are permitted to attach to that group**, IAM permissions for attaching/modifying SGs, and workload lifecycle during autoscaling or environment moves.

### 5.5. Shadow Paths and Other Layers

An SG change appearing to block access may leave gaps through:

- A second public endpoint, direct IP, IPv6 listener, management port, or debug port.
- Kubernetes Service/Ingress, container port mappings, or inconsistent service mesh policies.
- Peering/VPN/private connectivity altering network paths or valid source sets.
- Load balancers/NAT/proxies causing the source IP seen at the enforcement layer to differ from the true client IP.
- Another rule in Azure NSG / GCP firewall policies with higher priority or broader allow scope.

Therefore, inspect **effective policy across the entire path**, not just a single isolated IaC rule.

## 6. Specifying a Security Group Policy Before Writing IaC

A rule should have a clear identifier, governance owner, source, and justification:

```yaml
policy_id: NET-INVOICE-API-INGRESS
version: 3
owner: platform-network
service: invoice-api
environment: production
scope:
  network: app-vpc
  workload_group: invoice-api
direction: ingress
source:
  kind: security_group
  reference: application-load-balancer-sg
destination:
  kind: workload
  reference: invoice-api
protocol: tcp
ports: [8443]
effect: allow
business_reason: "ALB forwards authenticated HTTPS traffic to API"
review:
  approver: security-reviewer
  change_reference: CHG-1234
  review_interval: quarterly
```

This is a **specification template**, not a cloud configuration schema. Values for `owner`, `approver`, and `change_reference` are illustrative. Temporary rules must include `expires_at`, emergency justification, and automatic revocation rather than leaving exceptions indefinitely.

### How to Interpret a Rule

**Rule:** "ALB SG → Invoice API on TCP/8443."

**Does not mean:** "Every user passing through the ALB is authorized to view every invoice." When a request reaches the API, the server must verify:

```text
authenticate(caller_credentials) -> verified_principal
authorize(
  subject = verified_principal,
  action = "invoice:read",
  resource = { id: "INV-42", tenant_id: "tenant-a" },
  context = { membership, owner, role, ACL, policy_revision }
) -> ALLOW or DENY
```

Decisions lacking sufficient data must **fail closed** rather than skipping authorization because network flow was allowed by the SG.

## 7. Terraform Example for an AWS Security Group

Assume a VPC already has an **ALB SG** and **database SG** managed separately. This example deploys only the **Invoice API SG**; variables are supplied via environment IaC. Configuration uses inline rules inside `aws_security_group` rather than mixing standalone rule resources on **the same SG**.

```hcl
variable "vpc_id" {
  type = string
}

variable "alb_security_group_id" {
  type = string
}

variable "postgres_security_group_id" {
  type = string
}

resource "aws_security_group" "invoice_api" {
  name_prefix = "invoice-api-"
  description = "Network policy for invoice API"
  vpc_id      = var.vpc_id

  ingress {
    description     = "Application traffic from ALB"
    from_port       = 8443
    to_port         = 8443
    protocol        = "tcp"
    security_groups = [var.alb_security_group_id]
  }

  egress {
    description     = "Database traffic to PostgreSQL SG"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [var.postgres_security_group_id]
  }

  tags = {
    Name        = "invoice-api"
    Environment = "production"
    ManagedBy   = "terraform"
    Owner       = "platform-network"
  }
}
```

### Example Analysis

- The API accepts TCP/8443 **from resources in the ALB SG** within valid SG reference scope, preventing direct Internet calls to that port.
- The API initiates TCP/5432 connections to resources in the DB SG. You also need an **ingress rule on the DB SG from the API SG** and an **egress rule on the ALB SG to the API SG** for the full path to work.
- The example intentionally grants API egress only to the DB. In real environments, the API may need **IAM, DNS, log collector, secrets manager, policy service, and health-checks**; declare these paths explicitly, preferring private endpoints/specific destinations rather than opening all egress.
- Stateful SGs permit return traffic for valid connections per AWS semantics. Still evaluate route tables, network ACLs, endpoint policies, and application configuration.
- An SG reference does not create a network route between two VPCs; network connectivity and applicable SG reference rules must be met.

**Implementation note:** this is an educational example illustrating least privilege, not a complete production Terraform module. Provider/resource syntax and default outbound lifecycle management must be confirmed against the active provider version. If migrating to standalone rule resources like `aws_vpc_security_group_ingress_rule` or `aws_vpc_security_group_egress_rule`, follow consistent management practices to avoid two mechanisms competing over one SG. Never apply production network changes without inspecting the plan, management paths, and rollback capability.

### Obvious Dangerous Configurations

```hcl
# Anti-example: never place this rule on a database.
ingress {
  from_port   = 5432
  to_port     = 5432
  protocol    = "tcp"
  cidr_blocks = ["0.0.0.0/0"]
}
```

This rule allows **every IPv4 address** as a source for TCP/5432 at the SG layer. It does not create a public route or make the service listen on the Internet on its own, yet creates a **very broad allow path** if other network conditions are also open. Also check `ipv6_cidr_blocks = ["::/0"]`; scanning only IPv4 cannot conclude a system is closed.

## 8. Managing Policies with IaC and Review Workflows

Security group policies need a lifecycle and evidence just like other authorization policies.

```mermaid
flowchart TD
    A[Request to open network flow] --> B[Specify source, destination, port, and justification]
    B --> C[Assess threats and tenant/environment scope]
    C --> D[Edit IaC and generate plan]
    D --> E{Platform + security review?}
    E -- Not approved --> B
    E -- Approved --> F[Deploy by environment]
    F --> G[Test actual allow and deny paths]
    G --> H[Monitor, detect drift, and periodically review]
    H --> I[Revoke rules no longer needed]
```

### Required Information in Pull Requests

- **Workload and environment** targeted; accountable owner.
- **Exact source/destination**: CIDR/SG/reference and rationale for choice.
- **Protocol/port**, ingress/egress, affected routes/subnets.
- **Business justification**, ticket/approval, effective duration.
- **Blast radius** if the source or destination is compromised.
- **Positive and negative tests**, including IPv4/IPv6 where applicable.
- **Rollback** and recovery plan if management, DNS, logging, or policy service traffic is inadvertently blocked.

### Policy Editing Permissions Must Also Be Authorized

A service should not be able to change its own SG to `0.0.0.0/0` simply because it holds cloud credentials. IAM must restrict who can create, modify, delete, and **attach** SGs, in which account/project/region/VPC; high-risk changes require approval or guardrails.

The authorization principle here remains **subject–action–resource–context**:

```text
subject  = platform-deployer-role
action   = modify-network-security-rule
resource = invoice-api-sg in production-account
context  = approved-change, environment, policy guardrails
```

Cloud IAM policies and organizational guardrails restrict who/what automation can change rules; **SG policies** then control workload connections once rules are applied. The two protection layers reinforce each other.

### Policy-as-Code and Drift Detection

Pre-merge/pre-deploy checks can detect:

- TCP/22, TCP/3389, or DB ports opened from `0.0.0.0/0` / `::/0` outside approved exceptions.
- Overly broad or unjustified all-ports/all-protocols rules.
- Opening an entire VPC CIDR instead of a specific workload group.
- Production SGs attached to other out-of-scope environments.
- Allow-all egress or new unallowlisted sources/destinations.
- Expired temporary rules or rules lacking an owner/approval.

Do not trust only IaC files in the repository: **compare desired state against deployed effective policies** to catch manual edits, out-of-band automation, rule drift, and rollout failures.

## 9. Testing Network Policies and Application Authorization

Security group policies should have **two tiers of evidence**:

1. **Network test:** permitted sources can connect to the exact service/port; forbidden sources cannot connect over the protected network path.
2. **Application authorization test:** a network-valid caller lacking permissions on the tenant/object/action must receive DENY with no data or side effects.

### Illustrative Testing Matrix

| Test | Source | Destination / Action | Expectation |
| --- | --- | --- | --- |
| N1 | Valid client | ALB HTTPS/443 | Connects, valid TLS |
| N2 | Internet | Invoice API direct TCP/8443 | No direct access path open |
| N3 | ALB SG | Invoice API TCP/8443 | Connects |
| N4 | Unrelated Workload | Invoice API TCP/8443 | Blocked |
| N5 | Invoice API SG | PostgreSQL TCP/5432 | Connects |
| N6 | Unrelated Workload | PostgreSQL TCP/5432 | Blocked |
| N7 | Internet IPv4 | PostgreSQL TCP/5432 | No direct path |
| N8 | Internet IPv6 | PostgreSQL TCP/5432 | No direct path |
| N9 | Invoice API | Arbitrary non-allowlisted Internet destination | Blocked per baseline |
| N10 | Invoice API | Approved IAM, DNS, audit endpoints | Operates per architecture |
| N11 | Non-production workload | Production DB | Blocked unless policy has explicit exception |
| N12 | Manually modified SG | Effective cloud policy | Drift detected and alerted |
| A1 | Alice (tenant A) via ALB | `invoice:read` on Alice's invoice | ALLOW per RBAC/ABAC |
| A2 | Alice (tenant A) via ALB | `invoice:read` on Bob's invoice in same tenant | DENY if not shared |
| A3 | Alice (tenant A) via ALB | `invoice:read` on tenant B invoice | DENY, no data leak |
| A4 | Viewer via ALB | `role:assign` or `invoice:export` | DENY if lacking permission |
| A5 | Report Worker allowed to reach API | Read on behalf of Alice outside Alice's scope | DENY, no confused deputy |
| A6 | Admin just revoked Alice's access | Alice's token still valid; stale ALLOW cache | Revocation takes effect within SLA |

Note that **a failed TCP probe does not by itself prove an SG blocked it**: bad DNS, missing routes, or a non-listening service can also cause failed connections. Use path info, drop logs/counters/flow logs, and cloud reachability analyzers to attribute blocks to the specific network layer.

### Pseudocode for Network and Application Tests

```typescript
describe("invoice network segmentation", () => {
  it("only ALB can call API port", async () => {
    const permitted = await probeTcpFrom("alb-test-source", "api", 8443);
    const blocked = await probeTcpFrom("unrelated-worker", "api", 8443);

    expect(permitted).toBe("CONNECTED");
    expect(blocked).toBe("BLOCKED_BY_NETWORK_POLICY");
  });

  it("passing ALB does not equate to reading another tenant's invoice", async () => {
    const result = await requestThroughAlb({
      token: await tokenFor("alice", "tenant-a"),
      method: "GET",
      path: "/tenants/tenant-b/invoices/INV-B1"
    });

    expect([403, 404]).toContain(result.status); // Per contract.
    expect(result.body).not.toHaveProperty("amount");
    expect(await adminDb.invoiceExists("tenant-b", "INV-B1"))
      .toBe(true);
  });
});
```

This is **pseudocode**: `probeTcpFrom` must combine connection results with tooling proving the blocking layer, rather than labeling every timeout `BLOCKED_BY_NETWORK_POLICY`. In production authorization tests, pick **one exact status code (`403` or `404`) per the approved contract**; the flexible assertion in the example simply shows two common design conventions.

### Useful Verification Tools

- **AWS:** inspect effective security group rules, VPC Flow Logs, and appropriate reachability/path analysis tools.
- **Azure:** effective NSG rules, IP flow verify, flow logs/diagnostics per supported services.
- **Google Cloud:** Connectivity Tests, effective VPC firewall policies/rules, and Firewall Rules Logging when configured.
- **CI/IaC:** policy-as-code checks, plan reviews, drift detection, and post-deploy end-to-end tests.

Tools have limitations and service-dependent behavior. For example, **flow logs do not prove the application enforced RBAC**, and connectivity tests do not replace real requests carrying tokens and business policies.

## 10. Availability, Rollout, and Incident Response

Shifting from allow-all to least privilege can break a service if a dependency is missed. Handle **security alongside availability**:

1. Measure current traffic within permitted logging bounds; classify truly needed paths vs. unidentified paths.
2. Define target policy, source/destination, and ports; include approved dependency endpoints.
3. Review in IaC, inspect the plan, and anticipate network path changes.
4. Test in a representative environment, including both allowed and denied flows.
5. Roll out with monitoring, alerts, rollback, and independent change-management permissions.
6. Verify effective rules, detect drift, and remove temporary transition exceptions.

### When an Overly Broad Rule Is Found

If a DB port is discovered open to the Internet:

- Verify **effective exposure** across the full path: SG, routes, public IPs, NACLs/firewalls, listeners, IPv6.
- Record rule ID, owner, affected resources, change timestamp, and change source for investigation.
- Restrict sources to authorized workloads via controlled remediation so recovery/administration is not disrupted.
- Check for unexpected connections or accesses, related IAM and credentials; rotate secrets and isolate suspected workloads if needed.
- Verify both **network deny** and **application deny**; do not declare safety solely because a current TCP probe fails.
- Update IaC rules/guardrails/tests so the mistake does not recur.

**Mind existing sessions:** updating a security group does not always mean already-established connections or application tokens/sessions immediately terminate. Check platform behavior and apply appropriate session/credential termination if the incident demands it.

### Metrics and Auditing

Track rule changes, broad wildcard/CIDR rules, SG attach/detach events, drift, dropped traffic, and anomalous traffic directions; combine IAM audits of who altered rules with app audits of RBAC/ABAC decisions.

A network change audit record should contain:

```json
{
  "event_type": "network_policy.rule_changed",
  "actor": { "kind": "workload", "id": "terraform-deployer" },
  "action": "security_group:update",
  "resource": { "type": "security_group", "id": "invoice-api-sg" },
  "environment": "production",
  "rule": {
    "direction": "ingress",
    "source_ref": "application-load-balancer-sg",
    "protocol": "tcp",
    "port": 8443
  },
  "reason_code": "APPROVED_CONNECTIVITY_CHANGE",
  "change_ref": "CHG-1234",
  "outcome": "APPLIED"
}
```

This is an **illustrative** audit structure, not a default AWS/Azure/GCP event. Real implementations must rely on trusted API/infrastructure events, avoid logging credentials or secrets, and authorize audit access.

## 11. Common Anti-Patterns

| Anti-Pattern | Why Risky | Fix |
| --- | --- | --- |
| Opening DB from `0.0.0.0/0` or `::/0` | Exposes overly broad network source if a route to DB exists | Allow only SGs/workloads that truly need to query |
| Using entire private VPC CIDR instead of narrow workload SG | Compromised machine in same VPC can move laterally | Segment by app role, control membership |
| Checking only ingress, leaving unlimited allow-all egress | Increases exfiltration paths and calls to unrelated services | Identify egress dependencies and allowlist properly |
| Attaching every instance to one "trusted SG" | Referenced group becomes overly broad network permission | Role-specific SGs, control SG attachment |
| Scanning only IPv4 | Misses public IPv6 | Audit both IPv4 and IPv6 on access paths |
| Reusing production SG in staging uncontrolled | Blurs environment boundaries | Separate namespaces and account/VPC policies |
| Temporary open rules without `expires_at` | Network access privilege creep | TTL, reviews, and automatic exception revocation |
| Assuming open port = user authorized | Ignores owner, tenant, role, and action | RBAC/ABAC PEP at API/data layer |
| Testing only network connectivity, not API directly | BOLA/IDOR and function-level flaws slip through | Negative authorization tests for user/tenant/object |
| Editing SGs only in console | IaC diverges from actual state, lacks review/audit | Change management, drift detection, and reconcilers |
| Opening egress due to unexplained app timeouts | Masks broken dependency, widens blast radius | Measure traffic, add narrow rules with evidence |
| Treating SG as sole tenant boundary in shared service | All tenants still hit the same endpoint | Verify membership, tenant, ACL, and repository scoping |

## 12. Applied Exercise

A SaaS platform has:

- **Tenants A and B** sharing the Invoice API.
- **Public ALB** handling HTTPS/443, forwarding to Invoice API on TCP/8443.
- **PostgreSQL** TCP/5432 in a private subnet; only Invoice API is allowed to connect.
- **Report Worker** sends report export requests through Invoice API; data export permissions depend on effective user and tenant.
- **Support VM** in the same VPC used only for health checks, needing no DB access.

Currently the team has rules: API accepts TCP/8443 from `0.0.0.0/0`; DB accepts TCP/5432 from the whole VPC CIDR; API egress all; IAM grants many engineers edit access on all production SGs.

Complete the following:

1. Redraw the flow **Internet → ALB → API → DB**, marking four trust boundaries and sensitive assets.
2. Build an ingress/egress table for ALB, API, DB, and Report Worker, specifying **source, destination, port, protocol, owner, justification, and environment scope**.
3. Explain at least **three risks** from the current rules: lateral movement, direct API exposure, exfiltration, or overly broad DB paths.
4. Write a policy-as-code/IaC rule for API ingress from **ALB SG** and egress to **DB SG**; list non-DB dependencies to investigate before locking down egress.
5. Propose IAM policies/guardrails preventing developers from widening production SGs without approval.
6. Create **six network negative tests**, including IPv6 and Support VM accessing DB, plus **four application authorization tests** for users A/B, different owner, viewer export, and worker on-behalf-of.
7. Outline a rollout plan, how to verify effective rules, and rollback mechanisms if connections to IAM or log collectors are mistakenly blocked.
8. Explain why merely creating "one security group per tenant" cannot replace `tenant_id`/ACL checks inside Invoice Service when tenants share the API.

**Self-assessment criteria:** a strong solution proves **which network paths are allowed, which are blocked, and who can modify policies**, while preserving the distinction between **network authorization** and **business authorization** for each user, action, resource, and tenant.

## Key Takeaways

A **security group policy** is the network-connection-limiting layer of cloud infrastructure. Secure design requires **least privilege, explicit ingress/egress, network zone/workload segmentation, control over who modifies rules, IaC management, both allow and deny testing, drift detection, and auditing**. Yet SGs only govern network paths: **every API must still authenticate and check RBAC/ABAC by subject–action–resource–context, object-level permissions, and tenant on the server**. Reachability to an API is never proof that the caller is authorized to read or modify data.
