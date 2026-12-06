# Managing Firewalls and Security Groups by the Principle of Least Privilege

Firewalls and security groups control which network flows are allowed to enter or leave a workload. The principle of least privilege requires opening only the exact sources, destinations, protocols, and ports needed for a specific function. Each rule should have a clear owner, justification, and scope so it can be reviewed, audited, and narrowed as the architecture evolves.

When managed with Terraform, rule configurations must reflect the application's actual traffic. An overly broad security group can undermine tighter rules, because many platforms combine allow rules using a union operation. You should therefore design a traffic matrix first, deliberately manage ingress and egress, account for both IPv4 and IPv6, and inspect the plan before applying.

## 1. Learning Objectives

After this lesson, learners can:

- Explain the principle of least privilege for firewalls and security groups.
- Distinguish stateful security groups from stateless network ACLs.
- Build a traffic matrix by source, destination, protocol, port, and direction.
- Design ingress/egress for load balancer, application, and database tiers.
- Choose between CIDRs, prefix lists, and security-group references as rule sources/destinations.
- Identify risks from `0.0.0.0/0`, `::/0`, all protocols, and broad port ranges.
- Manage rules in Terraform with clear ownership and lifecycle models.
- Understand default egress rules and how to control outbound traffic.
- Read plans to spot widened network permissions or unexpected rule deletions.
- Test, monitor drift, and maintain rules as the architecture changes.

## 2. Principle of Least Privilege for Network Traffic

### 2.1. Allow Only Necessary Traffic

Every rule should answer:

- Who or which workload initiates the connection?
- Which workload or service is the connection targeting?
- Which protocol is used?
- Which port or port range is needed?
- Is the connection required inbound or outbound?
- What function does the rule serve and who owns it?
- When should the rule be reviewed or revoked?

Do not open a rule simply because an application "might need it" in the future. Start from confirmed flows, logs, or operational requirements, then open the minimum necessary scope.

### 2.2. Default Deny

In an allow-list model, traffic not matching an allow rule is denied. This is the foundation of least privilege: add only justified allow rules rather than opening everything and trying to write deny rules to close specific ports.

AWS security groups only support allow rules, with no explicit deny rules. When multiple security groups are attached to the same network interface, their allow rules are combined; a narrow rule in one group cannot negate a broad rule in another group.

### 2.3. Least Privilege Applies to Both Ingress and Egress

Inbound rules are usually reviewed carefully because they can expose access from the Internet or untrusted networks. Outbound rules also need control: a compromised workload can use broad egress to contact command-and-control servers, download payloads, or access internal services.

Do not assume by default that egress should be all traffic. Identify actual dependencies such as databases, DNS resolvers, package registries, telemetry endpoints, object storage, or external APIs and create appropriate rules.

### 2.4. Every Rule Needs a Justification and Owner

Examples of good descriptions:

- `HTTPS from public clients to internet-facing load balancer`.
- `Application service to PostgreSQL database`.
- `Health checks from load balancer to application targets`.
- `Administrative access from corporate VPN CIDR`.

Descriptions do not replace technical controls, but they help reviewers judge whether a rule is still necessary.

## 3. Security Groups, Firewalls, and Network ACLs

### 3.1. Security Groups

In AWS, security groups attach to network interfaces or supported resources. Security groups are stateful: when a connection is allowed, return traffic for that connection is automatically permitted, even without a symmetric rule for the reverse direction.

Security groups typically have these characteristics:

- Allow rules for inbound and outbound traffic.
- No explicit deny rules.
- Can use CIDRs, prefix lists, or other security groups as sources/destinations depending on service capabilities.
- Multiple security groups attached to the same interface merge their allow permissions.
- Rules apply at the network interface/resource level rather than as a stateless subnet-wide ACL.

### 3.2. Network ACLs

AWS Network ACLs (NACLs) apply at the subnet level and are stateless. Inbound and outbound are evaluated independently; if one direction is allowed, an appropriate rule is needed for return traffic. NACLs support both allow and deny, ordered by rule number.

Because NACLs are stateless, designs may require ephemeral port ranges for return traffic. Do not copy this pattern mechanically to stateful security groups.

### 3.3. Other Firewall Services

Azure Network Security Groups, Google Cloud firewall rules, cloud network firewalls, and firewall appliances have different semantics, scopes, priorities, and deny support. Do not apply the AWS security group model verbatim to every provider.

Before writing Terraform, confirm the firewall type, attachment point, how multiple policies combine, and rule evaluation order on the target platform.

### 3.4. Quick Comparison

| Property | AWS Security Group | AWS Network ACL |
|---|---|---|
| Scope | Network interface/supported resource | Subnet |
| Stateful | Yes | No |
| Rules | Allow | Allow and deny |
| Rule ordering | No NACL-style priority | Rule numbers |
| Combination | Multiple SGs merge allow rules | Evaluated in rule order |
| Connection responses | Allowed by connection state | Requires reverse-direction rule |

## 4. Building a Traffic Matrix Before Writing HCL

Suppose an application has three tiers: internet-facing load balancer, application instances, and database. A simple matrix might look like:

| Source | Destination | Protocol/port | Direction to allow | Reason |
|---|---|---|---|---|
| Public clients | Load balancer | TCP 443 | Ingress at load balancer | Public HTTPS |
| Load balancer | Application | TCP 8080 | LB egress and app ingress | Request forwarding and health checks |
| Application | Database | TCP 5432 | App egress and DB ingress | PostgreSQL queries |
| Admin VPN | Bastion/management endpoint | TCP 22 or 3389 if needed | Ingress at management endpoint | Controlled administration |
| Workload | Designated DNS resolver | UDP/TCP 53 | Workload egress | Name resolution |

The matrix must reflect the actual architecture. If the load balancer and application use a different connection mechanism, adjust ports/protocols to match service and health check settings.

### 4.1. Specifying Specific Sources

Prioritize in an order appropriate for the platform:

- Security group of the permitted connecting workload.
- Organization-managed prefix list for a group of network ranges.
- Subnet CIDR or approved VPN range.
- Public CIDR only when the service truly requires public access.

Do not use a broad CIDR just to avoid updating rules when subnets change. Use modules/outputs or owner-managed prefix lists to manage network ranges.

### 4.2. IPv4 and IPv6 CIDRs

`0.0.0.0/0` represents all IPv4; `::/0` represents all IPv6. If a workload has IPv6, restricting only IPv4 while overlooking IPv6 can leave a wide-open access path.

Manage both families according to actual need. For a single IPv4 host, `/32` typically represents one address; for a single IPv6 host, `/128` represents one address. Verify that the address source is stable and governed.

### 4.3. Ports and Protocols

Open only the ports the service actually listens on. Avoid `0-65535`, all protocols, or broad ephemeral port ranges on security groups unless there is a clear requirement.

For TCP/UDP, declare exact `from`/`to` ports. For ICMP, verify provider semantics for type/code. For all protocols, AWS APIs typically use protocol `-1`; do not specify a port range as if it were TCP.

## 5. Designing Security Groups by Tier

### 5.1. Load Balancer

The load balancer is the public entry point in this architecture. It can accept HTTPS from clients and forward only to application targets on the internal port.

Do not open administrative ports of the application or database on the load balancer's security group.

### 5.2. Application

The application receives traffic only from the load balancer or approved internal sources. Outbound traffic goes only to databases, DNS, telemetry, or APIs the application requires.

Do not allow public clients to connect directly to application instances if the design requires all requests to pass through the load balancer.

### 5.3. Database

The database receives connections only from the application security group or controlled application subnet ranges. Do not open database ports to the Internet, the entire VPC, or every private subnet merely because they are on the internal network.

Database outbound traffic can usually be very restricted. However, verify backup, monitoring, replication, directory, or managed service dependencies before locking down egress.

### 5.4. Administrative Access

SSH/RDP should go through a bastion, VPN, SSM Session Manager, or an audited administrative mechanism. If a CIDR must be used, allow only approved VPN/corporate IP ranges and avoid `0.0.0.0/0` or `::/0`.

Do not create temporary broad admin rules and forget to revoke them. If break-glass access is needed, set an expiration, ticket, approver, and verification step confirming the rule is closed.

## 6. Managing Rules with Terraform

### 6.1. Separating Security Groups and Rules

With modern AWS providers, you can manage the security group and individual rules using separate resources such as `aws_vpc_security_group_ingress_rule` and `aws_vpc_security_group_egress_rule`. Each rule has its own lifecycle, description, and Terraform address, making reviews easier.

Do not mix inline `ingress`/`egress` blocks on `aws_security_group` with standalone rule resources for the same security group. Pick one consistent management model to avoid two resources competing for ownership of rules.

### 6.2. Declaring Provider and Variables

Example module inputs:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

variable "vpc_id" {
  description = "VPC containing the security groups"
  type        = string
}

variable "load_balancer_subnet_cidrs" {
  description = "CIDRs of subnets dedicated to the load balancer"
  type        = set(string)
}

variable "application_subnet_cidrs" {
  description = "CIDRs of application subnets"
  type        = set(string)
}

variable "database_subnet_cidrs" {
  description = "CIDRs of database subnets"
  type        = set(string)
}
```

Pin provider versions and commit `.terraform.lock.hcl` in the root module so CI and developer machines use the same schema. The example only illustrates a version range; select specific versions according to your repository's upgrade process.

### 6.3. Creating Security Groups

```hcl
resource "aws_security_group" "application" {
  name        = "orders-application"
  description = "Traffic rules for orders application"
  vpc_id      = var.vpc_id

  tags = {
    Name        = "orders-application"
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}

resource "aws_security_group" "database" {
  name        = "orders-database"
  description = "Traffic rules for orders database"
  vpc_id      = var.vpc_id

  tags = {
    Name        = "orders-database"
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}
```

These resources create the groups. Rules are declared in separate subsequent resources so reviewers see each network permission as an independent unit.

### 6.4. Ingress Rule from Load Balancer

```hcl
resource "aws_vpc_security_group_ingress_rule" "application_from_lb" {
  security_group_id = aws_security_group.application.id
  cidr_ipv4         = "10.20.10.0/24"
  ip_protocol       = "tcp"
  from_port         = 8080
  to_port           = 8080
  description       = "Application traffic from dedicated load balancer subnet"
}
```

The CIDR in the example must be replaced with the actual subnet range dedicated to the load balancer. If the subnet hosts unrelated workloads, a CIDR may allow more sources than intended.

### 6.5. Ingress Rule from Application to Database

```hcl
resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id = aws_security_group.database.id
  cidr_ipv4         = "10.20.20.0/24"
  ip_protocol       = "tcp"
  from_port         = 5432
  to_port           = 5432
  description       = "PostgreSQL from application subnet"
}
```

In environments with multiple application subnets, use a managed set of CIDRs from inputs or use a security group reference if the architecture and provider allow it.

### 6.6. Security Group References

When appropriate, reference the security group of the permitted connecting workload instead of using a CIDR. For example, a rule can use `referenced_security_group_id` to allow traffic only from the application security group.

```hcl
resource "aws_vpc_security_group_ingress_rule" "database_from_app_group" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "PostgreSQL from application security group"
}
```

Separate rule resources let Terraform create the security groups first and then create cross-referencing rules between them, reducing the risk of dependency cycles caused by inline rules referencing one another.

### 6.7. Managing Egress and Default Outbound

Egress must be managed as explicitly as ingress. Example outbound rule from application to database:

```hcl
resource "aws_vpc_security_group_egress_rule" "application_to_database" {
  security_group_id            = aws_security_group.application.id
  referenced_security_group_id = aws_security_group.database.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "PostgreSQL to database security group"
}
```

In AWS, new security groups typically have a default allow-all egress rule. Do not assume that declaring a narrow egress rule automatically removes the default rule. When using standalone rule resources, configure removal of default outbound according to the documentation of your pinned AWS provider version and verify the actual rules in plan/state. Do not mix inline egress blocks with standalone rules to handle the same group.

### 6.8. Inline Rules Example

Inline `ingress`/`egress` blocks are an alternative pattern. If choosing this pattern, declare all rules inside `aws_security_group` and do not simultaneously manage the same group with standalone rule resources.

```hcl
resource "aws_security_group" "database_inline" {
  name        = "orders-database"
  description = "Database access from application subnet"
  vpc_id      = var.vpc_id

  ingress {
    description = "PostgreSQL from application subnet"
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = ["10.20.20.0/24"]
  }

  egress = []

  tags = {
    Name = "orders-database"
  }
}
```

The example illustrates restricting ingress and removing the default outbound rule with `egress = []` in the inline model. The CIDR should be replaced with the actual subnet. Do not add `aws_vpc_security_group_egress_rule` or ingress rule resources for the same group while using inline rules.

## 7. CIDRs, Prefix Lists, and Security Group References

### 7.1. CIDR

CIDRs fit when the source is a stable IP range with clear ownership, such as a corporate VPN, dedicated subnet, or approved public client range.

Do not copy a CIDR from a temporary log and treat it as a long-term allowlist. Record the data source and the update process when network ranges change.

### 7.2. Prefix Lists

Prefix lists group CIDRs into a single object that multiple rules can use. They work well when an organization manages a service's or network group's address set and needs to update it in one place.

Check entry limits, quotas, and provider prefix list versioning. An overly broad prefix list still grants broad access even though the rule references a single ID.

### 7.3. Security Group References

Security group references express workload-to-workload relationships rather than hardcoding IP addresses. When instances change IPs while remaining in the permitted group, the rule continues to match its intent.

A reference does not mean allowing every resource in the VPC. It allows traffic from network interfaces attached to the referenced group, within the scope and limits of the cloud service.

### 7.4. Choosing a Source by Intent

| Source | When appropriate | Considerations |
|---|---|---|
| Host CIDR `/32` or `/128` | A fixed administrative address | IP may change; requires lifecycle management |
| Subnet CIDR | A workload tier with a dedicated subnet | Other resources in the subnet may also be permitted |
| Prefix list | Centrally managed group of CIDRs | Prefix list scope and entries |
| Security group ID | A specific workload group | Group lifecycle and cross-VPC/account limits |
| Public CIDR `0.0.0.0/0` or `::/0` | Truly required public entry point | Open only public service ports, not admin/data ports |

## 8. Least-Privilege Ingress and Egress

### 8.1. Ingress

For every ingress rule:

- Choose an accurate source.
- Restrict port/protocol.
- Open only the service that needs to receive connections.
- Write a description stating source and purpose.
- Verify both IPv4 and IPv6.
- Check all security groups attached to the same interface.

### 8.2. Egress

For every egress rule:

- Identify the destination and target service.
- Open only needed protocols/ports.
- Avoid all-traffic egress without justification.
- Check DNS, telemetry, package updates, backups, and API dependencies.
- Verify the platform's default egress has been handled.

### 8.3. Stateful Response Traffic

Stateful security groups permit response traffic for allowed connections. If the application opens a TCP connection to the database on 5432 and database ingress allows it, database responses are permitted via connection state.

You do not need to open inbound ephemeral ports on the application merely to receive responses for initiated connections. This differs from stateless NACLs.

### 8.4. DNS and Platform Services

When restricting egress, do not overlook infrastructure dependencies:

- DNS resolver configured for the VPC or network.
- Metadata endpoints required by the runtime.
- Logging, metrics, and tracing endpoints.
- Secret/configuration services.
- Package/image registries.
- Backup, replication, or managed service endpoints.

Open only necessary destinations. If using managed prefix lists or service endpoints, confirm the exact region/account and scope.

## 9. Dangerous Rules Requiring Careful Review

| Rule | Risk | Remediation |
|---|---|---|
| SSH `22` from `0.0.0.0/0` | Public administrative exposure | Use VPN/bastion/SSM or specific admin CIDRs |
| RDP `3389` from `::/0` | Open administration over IPv6 | Restrict to approved IPv6 sources |
| Database `5432` from entire VPC | Any workload in the VPC can attempt connections | Allow only specific application group/subnet |
| All protocols from Internet | Very large attack surface | Open only required public protocols/ports |
| Egress all traffic | Workload can connect arbitrarily | Identify dependencies and restrict destinations |
| Port range `0-65535` | Widens access beyond need | Declare specific service ports |
| Shared subnet CIDR | Allows unrelated workloads too | Separate subnets or use SG references |
| IPv4 restricted but IPv6 left open | Broad access path may remain | Review both address families |

Security groups have no deny rules. If another group attached to the same interface opens SSH from the Internet, adding a narrow allow rule in the current group cannot close that access. Review all attached groups and related firewall layers.

## 10. Managing Multiple Rules with for_each

### 10.1. Using Structured Data

When managing multiple similar rules, declaring a map/set with stable keys reduces HCL duplication and makes review easier.

```hcl
variable "application_ingress_rules" {
  description = "Sources permitted to call the application service"
  type = map(object({
    cidr        = string
    from_port   = number
    to_port     = number
    description = string
  }))
}

resource "aws_vpc_security_group_ingress_rule" "application" {
  for_each = var.application_ingress_rules

  security_group_id = aws_security_group.application.id
  cidr_ipv4         = each.value.cidr
  ip_protocol       = "tcp"
  from_port         = each.value.from_port
  to_port           = each.value.to_port
  description       = each.value.description
}
```

Keys such as `from-load-balancer` or `from-monitoring` give Terraform stable addresses and tell reviewers the purpose of each rule.

### 10.2. Validating Inputs

CIDRs and port ranges can be checked in the variable contract:

```hcl
variable "application_ingress_rules" {
  type = map(object({
    cidr        = string
    from_port   = number
    to_port     = number
    description = string
  }))

  validation {
    condition = alltrue([
      for rule in values(var.application_ingress_rules) :
      can(cidrhost(rule.cidr, 0)) &&
      rule.from_port >= 1 && rule.from_port <= 65535 &&
      rule.to_port >= rule.from_port && rule.to_port <= 65535
    ])
    error_message = "Each rule must have a valid CIDR and a port range from 1 to 65535."
  }
}
```

The validation above checks syntax and numeric bounds. It does not prove a CIDR is approved or a port is safe; policy review must examine network sources and business purpose.

### 10.3. Avoiding Unstable Keys

Do not use list indexes as rule identities if ordering can change. Inserting an item at the beginning of a list can shift the Terraform addresses of many rules.

Prefer meaningful map keys, and do not reuse a key for a rule with a different purpose. When renaming keys, evaluate state address migration to avoid Terraform unexpectedly deleting old rules and creating new ones.

## 11. Avoiding Duplicate or Overlapping Rules

### 11.1. Duplicate Rules

Two rules with the same group, protocol, port, and source can cause conflicts or duplicate-rule errors depending on the API/provider. Avoid having two Terraform resources manage the same permission.

### 11.2. Overlapping Rules

A rule for `10.20.0.0/16` can make a rule for `10.20.10.0/24` redundant if they share the same port/protocol. Review overall scope, not just individual lines.

### 11.3. Merged Security Groups

When multiple SGs attach to an interface, total allow permissions are the union of their rules. Reviews must inspect all SGs attached to the workload as well as subnet/network firewall policies, not just the module being edited.

### 11.4. One Owner per Rule

Clearly assign which module or team owns each rule. Avoid having the same SG modified via the console, another root module, and a manual pipeline without a handoff process.

## 12. Reviewing the Plan Before Applying

### 12.1. Creating the Plan

```bash
terraform fmt -check
terraform validate
terraform plan -out=network.tfplan
terraform show network.tfplan
```

Plan files may contain sensitive data; store them in protected artifacts and do not commit them to Git.

### 12.2. Changes to Watch Closely

- New rules opening administrative or database ports.
- Source CIDR changing from a narrow subnet to `0.0.0.0/0` or `::/0`.
- Protocol changing to `-1`.
- Expanded port ranges.
- Allow-all egress appearing or becoming unmanaged.
- Deleted rules that could break health checks, replication, or the application.
- New security groups attached to interfaces that broaden combined permissions.

### 12.3. Assessing Replacement and Disruption

Rule changes usually update permissions on a security group, but replacing a security group or network interface can impact workloads. Read the entire plan, dependency graph, and resource/provider behavior before applying.

### 12.4. Post-Apply Verification

Verify rules on the platform, traffic logs, and health checks. Ensure workloads can still reach required dependencies and no unintended external sources can connect.

## 13. Drift and Out-of-Band Changes

### 13.1. Drift Can Widen or Narrow Permissions

Operators may add rules directly in the cloud console, change CIDRs, or delete rules. If Terraform still manages those rules, a normal plan may propose bringing the remote configuration back to HCL.

### 13.2. Do Not Ignore Security Rules Just for a Clean Plan

Do not use `ignore_changes` for all ingress/egress merely because another controller also updates the security group. That can mask unauthorized changes.

If an external system genuinely owns part of the rules, define ownership, scope, and auditing clearly. Separating security groups or separating rule ownership is usually easier to govern than multiple systems writing to the same group.

### 13.3. Drift Handling Procedure

1. Identify the workspace, backend, and resource address.
2. Read the plan to see which rules differ from HCL/state.
3. Cross-check cloud audit logs to find the source of the change.
4. Classify the change as valid, misconfiguration, or security incident.
5. If Terraform is the owner, fix HCL or apply to restore with approval.
6. If the change is approved, update HCL and review the plan.
7. Verify actual rules and retain an audit record.

Do not refresh or accept drift simply to clear warnings without knowing who opened the access and why.

## 14. Testing Security Group Rules

### 14.1. Contract Tests

Tests should verify invariants promised by the module:

- Database accepts only the database port from the application tier.
- Management ports are not open to public CIDRs.
- Public ingress exists only at designated entry points.
- Egress does not exceed declared dependencies.
- Every rule has a description and owner per convention.

### 14.2. Negative Tests

Verify that invalid or dangerous inputs are rejected:

- Malformed CIDRs.
- Negative ports or ports greater than 65535.
- `from_port` greater than `to_port`.
- Administrative rules using public CIDRs outside policy.
- All-protocol rules without an approved exception.

### 14.3. Plan-Based Tests

Terraform tests or policy tests can check planned values without provisioning cloud resources. For security rules, assert key attributes and resource actions rather than just counting rule blocks.

### 14.4. Integration Checks

In a sandbox, verify that traffic from permitted sources succeeds and out-of-scope traffic is blocked. Actual network testing requires a runner in an appropriate network location; a test from a laptop does not prove all subnets are controlled.

## 15. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| App cannot connect to DB | Missing DB ingress or app egress | Cross-check source/destination/port matrix |
| Load balancer health checks fail | App SG does not allow LB health-check source/port | Check health-check port and LB source |
| Public rule persists despite narrow rule added | Another SG still has a broad allow rule | Check all SGs attached to the interface |
| Terraform plan deletes unintended rules | Overlapping ownership or inline/standalone conflict | Pick one management model and inspect state |
| Egress remains wide open | Default outbound rule was not removed | Check actual rules and provider management model |
| IPv6 still reachable | Only IPv4 was restricted | Review both `cidr_ipv4` and `cidr_ipv6` |
| Duplicate rule error | Multiple resources manage the same permission | Locate duplicate source/port/protocol and assign owner |
| Rule change causes downtime | Dependency/health check or interface changed | Review replacements and rollout strategy |
| Return traffic blocked | Confusing stateful security group with stateless NACL | Check the right firewall layer and connection state |

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Opening SSH/RDP from Internet | Expands administrative attack surface | VPN, bastion, SSM, or specific admin CIDRs |
| Opening DB port to entire VPC | Unrelated workloads can attempt connections | Security group reference or dedicated subnet |
| Restricting only ingress | Workloads have arbitrary egress | Manage outbound by dependencies |
| Forgetting IPv6 | Unexpected access paths remain | Review both address families |
| Using all protocols | Grants broader access than service needs | Restrict protocol/port |
| Mixing inline and standalone rules | Drift or conflict between resource owners | Choose one management model |
| Not handling default egress | Outbound remains allow-all | Verify and manage default rules |
| Multiple owners for the same rule | Console and Terraform overwrite each other | Assign owner and handoff process |
| Using broad CIDRs for convenience | Allows unrelated sources | SG reference, prefix list, or dedicated subnet |
| Inspecting only one security group | Misses allow permissions from other groups | Audit all groups attached to the interface |

## 17. Review Checklist

- [ ] Each rule clearly specifies source/destination, protocol, port, and direction.
- [ ] Business purpose, description, and owner are documented.
- [ ] Ingress opens only approved sources.
- [ ] Egress opens only needed dependencies.
- [ ] No public SSH/RDP or database exposure outside approved requirements.
- [ ] Both IPv4 and IPv6 have been reviewed.
- [ ] All protocols or full port ranges are not used without justification.
- [ ] Default egress behavior has been verified.
- [ ] Inline rules and standalone rules are not mixed on the same security group.
- [ ] No unintended duplicate or overlapping rules exist.
- [ ] All security groups attached to the interface have been checked.
- [ ] SG references are preferred when representing workload identity accurately.
- [ ] Rule keys are stable when using `for_each`.
- [ ] Plan does not widen permissions or delete rules unexpectedly.
- [ ] Drift and out-of-band changes have an audit trail.
- [ ] Tests exist for security invariants and negative cases.
- [ ] Post-apply traffic verification is performed in an appropriate environment.

## 18. Self-Assessment Questions

1. How does least privilege apply to ingress and egress?
2. How do stateful security groups differ from stateless NACLs?
3. Why can attaching multiple security groups to the same interface widen overall permissions?
4. When should you use a security group reference instead of a CIDR?
5. What scopes do `0.0.0.0/0` and `::/0` represent?
6. Why must both IPv4 and IPv6 be reviewed?
7. Why do stateful security groups not require opening inbound ephemeral ports for response traffic?
8. What default egress behavior on new AWS security groups needs to be checked?
9. Why should inline rules not be mixed with standalone rule resources?
10. How do you avoid dependency cycles when rules reference other security groups?
11. Which changes in a plan require special review?
12. How do you detect rule drift created outside Terraform?

Learners are ready to manage firewalls and security groups by least privilege when they can describe traffic with a clear matrix, scope each rule to the exact workload, control both ingress and egress, and prove through plans, tests, and audits that no broad network permissions exist beyond approved purposes.
