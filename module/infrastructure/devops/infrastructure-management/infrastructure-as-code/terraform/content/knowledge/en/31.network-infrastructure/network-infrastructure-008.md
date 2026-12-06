# Practicing Connectivity Rule Changes with Plans and Verification Evidence

Connectivity rules determine which workloads are permitted to exchange data, over which protocols and ports, and from which source to which destination. A small change—such as opening an administrative port, allowing a new subnet to reach a database, or modifying a route—can break service connectivity or widen the attack surface. Therefore, changing network infrastructure with Terraform requires a clear scope, a reviewed plan, and post-deployment verification evidence.

Terraform lets you express connectivity rules as code, compare configuration against state, and produce a plan showing intended actions. A plan shows which resources Terraform intends to modify; it does not prove actual network flows will work or be blocked as expected. After applying, verify both control-plane configuration and data-plane behavior from source to destination, recording results so others can review and audit them.

After this lesson, learners can:

- Identify the source, destination, protocol, port, and direction of a connectivity flow.
- Distinguish security groups, network ACLs, firewall rules, and route rules.
- Translate a connectivity requirement into a least-privilege Terraform configuration.
- Read plans to spot rules being added, modified, deleted, or replaced.
- Recognize changes that could cause outages or widen access permissions.
- Roll out changes following review, approval, and saved-plan workflows.
- Verify configuration after apply and test connectivity from the right source.
- Collect before/after evidence, troubleshoot failures, and prepare rollback plans.
- Distinguish plan evidence, control-plane evidence, and data-plane evidence.

## 1. Modeling a Connectivity Request

Before editing HCL, describe the network flow using concrete attributes. A request like "let the application access the database" is insufficient for safe implementation. You must know the source workload, target endpoint, protocol, port, environment, business justification, and expiration if the access is temporary.

A flow specification should include:

| Attribute | Question to answer | Example |
| --- | --- | --- |
| Source | Which workload or network initiates the connection? | Application security group. |
| Destination | Which service or network does the connection target? | Database security group. |
| Direction | Ingress or egress at the layer being configured? | Ingress at database. |
| Protocol | TCP, UDP, ICMP, or another protocol? | TCP. |
| Port | Which port or port range is needed? | TCP/5432. |
| Environment | Does the flow belong to dev, staging, or production? | Production. |
| Purpose | Why does this flow need to exist? | Application reads/writes PostgreSQL. |
| Owner | Who is responsible for the flow? | Orders service team. |
| Duration | Long-term or temporary permission? | Until migration completion date. |
| Verification | How do we prove the flow is right? | Connection test from application subnet. |

### Concrete Request Example

```text
Flow ID: NET-042
Source: orders application workload
Destination: orders PostgreSQL database
Direction: ingress at database boundary
Protocol: TCP
Destination port: 5432
Source identity: application security group
Environment: production
Purpose: application database access
Owner: orders platform team
Verification: TCP connection test from application runtime
Negative check: unrelated workload cannot connect to database
```

This specification lets reviewers confirm the rule grants access only to the intended workload. If a request only states `0.0.0.0/0` or "open port 5432," there is not enough information to know which sources will be permitted.

## 2. Distinguishing Network Control Layers

A connectivity flow may pass through multiple layers. Allowing traffic at one layer does not mean every other layer permits it.

| Component | Scope | Characteristics | Review question |
| --- | --- | --- | --- |
| Security group | Attached to network interface/resource per cloud provider. | Usually stateful; rules describe permitted traffic. | Which workloads can enter/leave the resource? |
| Network ACL | Attached to a subnet in some clouds. | In AWS, NACL rules are stateless and evaluated in order. | Are both outbound and return directions allowed? |
| Firewall policy | Network boundary or firewall service. | May support stateful/stateless, rule priorities, and logging. | Is the rule in the right zone, policy, and order? |
| Route table | Determines the next hop for traffic. | Does not replace firewall controls. | Does the destination have a route to the right gateway/network? |
| DNS | Maps names to addresses. | Does not grant connectivity permissions itself. | Do clients resolve the right endpoint? |
| Cluster network policy | Pod/workload boundary. | Depends on CNI and platform. | Do selectors and namespaces match the workload? |

### Security Groups and Network ACLs

AWS security groups are stateful: if a connection is allowed, return traffic for that connection is handled by connection state. AWS Network ACLs are stateless: inspect both inbound and outbound rules, including ephemeral ports for return traffic if the architecture requires them.

Do not apply stateful/stateless assumptions blindly across all firewall products. Read the behavior of the specific service and check both directions of the flow.

### Routes and Firewalls Solve Different Problems

Route tables determine where traffic is forwarded. Security groups/firewalls determine whether traffic is allowed. An existing route does not mean the firewall allows traffic; an allowing firewall rule does not create a missing route.

When connectivity fails, inspect DNS, routes, network policies, firewalls, security groups, NACLs, endpoint listeners, and applications along the actual path.

## 3. Choosing Rules by the Principle of Least Privilege

A secure rule should permit only the required source, destination, protocol, and port. Avoid broad CIDRs or opening all ports when an application needs a specific flow.

Prioritize in order:

1. Reference the source workload identity or security group when supported by the platform.
2. Use a verified narrow subnet/CIDR if identity cannot be referenced.
3. Open only the required protocol and port.
4. Provide a description with purpose and owner.
5. Set an expiration or removal plan for temporary rules.
6. Verify no broader existing rule neutralizes the protection of the new rule.

For example, a database only needs TCP/5432 connections from the application security group. Referencing a security group is usually more resilient than hardcoding individual instance IPs, because workloads can scale or change IPs.

### Configurations Requiring Special Review

- `0.0.0.0/0` or `::/0` for ingress.
- Opening SSH/RDP or administrative ports from the Internet.
- Opening all ports (`-1`, `0-65535`) without clear justification.
- Unrestricted egress on sensitive workloads.
- Rules for overlapping CIDRs or covering many unrelated networks.
- Modifying rules shared across multiple applications.
- Deleting rules serving health checks, replication, or the management plane.

Not every `0.0.0.0/0` egress rule is automatically wrong; some systems need outbound Internet through NAT or a proxy. However, you must understand actual destinations, control the path, and restrict via firewall/proxy/DNS policies as needed.

## 4. Managing Security Groups with Terraform

The examples below use the AWS provider for illustration. Separating security group resources from rule resources gives each connectivity flow its own address and lifecycle, making change reviews easier.

```hcl
resource "aws_security_group" "application" {
  name        = "orders-application"
  description = "Network boundary for orders application"
  vpc_id      = var.vpc_id

  tags = {
    Environment = var.environment
    Application = "orders"
    Owner       = "orders-platform"
  }
}

resource "aws_security_group" "database" {
  name        = "orders-database"
  description = "Network boundary for orders database"
  vpc_id      = var.vpc_id

  tags = {
    Environment = var.environment
    Application = "orders"
    Owner       = "orders-platform"
  }
}

resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "NET-042: PostgreSQL from orders application"
}
```

This rule permits sources belonging to the application security group to connect to the database security group on TCP/5432. Resource references build dependencies in the Terraform graph: security groups must exist before the rule is created.

### Using CIDRs When Needed

If the source is not a referenceable security group, use a verified CIDR:

```hcl
resource "aws_vpc_security_group_ingress_rule" "database_from_reporting_subnet" {
  security_group_id = aws_security_group.database.id
  cidr_ipv4         = var.reporting_subnet_cidr
  ip_protocol       = "tcp"
  from_port         = 5432
  to_port           = 5432
  description       = "NET-057: PostgreSQL from approved reporting subnet"
}
```

The `reporting_subnet_cidr` variable should have appropriate types/validations and come from a trusted configuration source. Avoid switching a CIDR to `0.0.0.0/0` merely to work around connection failures.

### Egress Rules

If a security group uses an explicit egress allow-list, you can describe the database destination:

```hcl
resource "aws_vpc_security_group_egress_rule" "application_to_database" {
  security_group_id            = aws_security_group.application.id
  referenced_security_group_id = aws_security_group.database.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "NET-042: Application to PostgreSQL"
}
```

Inspect both existing ingress and egress on the security group. A new ingress rule has no effect if the source security group or another network control blocks traffic; conversely, unrestricted egress can mean a narrow ingress rule does not reflect the full policy.

Note: AWS security groups have default egress behavior depending on how resources are created and managed. When migrating from inline rules or upgrading provider versions, read the plan carefully to avoid creating two managers for the same rule or inadvertently deleting default rules.

## 5. Managing Network ACLs and Firewall Rules

AWS Network ACLs are stateless and rules are evaluated by rule number. When modifying a NACL, model both inbound and outbound directions.

Illustrative example of an inbound rule permitting TCP/443 from an internal CIDR:

```hcl
resource "aws_network_acl_rule" "allow_https_from_internal" {
  network_acl_id = var.network_acl_id
  egress         = false
  rule_number    = 120
  protocol       = "tcp"
  rule_action    = "allow"
  cidr_block     = var.internal_client_cidr
  from_port      = 443
  to_port        = 443
}
```

With stateless NACLs, check outbound rules for return traffic and ephemeral ports according to client/server behavior. A single inbound rule for port 443 may not suffice for connectivity to work.

For other firewall policies, attributes to review may include priority, source/destination zones, address groups, service objects, actions, logging, and default policies. Do not use AWS HCL examples to assume the schema of Azure Firewall, Google Cloud firewalls, or third-party network appliances.

## 6. Preparing Before Making Changes

Before modifying Terraform, establish a baseline and assess the impact on existing flows.

Baseline checklist:

- Right workspace, account/project, region, and VPC/VNet.
- Source and destination identities verified.
- Current security group/firewall policy recorded.
- Port, protocol, and direction confirmed with the application owner.
- Routes, DNS, endpoints, and related network layers identified.
- Evidence of current connectivity or current failure captured.
- Change request, owner, and deployment window in place.
- Rollback plan and stop criteria defined.

### Before-State Table

| Rule ID/Address | Source | Destination | Protocol/port | Action | Owner |
| --- | --- | --- | --- | --- | --- |
| `db-from-app` | `sg-orders-app` | `sg-orders-db` | TCP/5432 | Allow | Orders platform |
| `db-from-reporting` | `10.40.8.0/24` | `sg-orders-db` | TCP/5432 | Allow | Data platform |

This is illustrative data. Real evidence must use the actual resource IDs, rule IDs, or addresses from the deployment environment.

## 7. Making Small, Purposeful Changes

A pull request should describe one primary connectivity goal or a tightly related set of changes. Avoid mixing opening a database port, changing Internet routes, and refactoring all security groups in the same change unless necessary.

Each rule should have:

- A stable Terraform address.
- Clear source/destination.
- Exact protocol/port.
- A description linking to a change/request ID.
- An owner or application tag if supported by the platform.
- A test plan and expected verification evidence.

Example parameterizing configuration by environment:

```hcl
variable "database_port" {
  description = "Database TCP port"
  type        = number
  default     = 5432

  validation {
    condition     = var.database_port >= 1 && var.database_port <= 65535
    error_message = "database_port must be within the valid TCP port range."
  }
}

resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = var.database_port
  to_port                      = var.database_port
  description                  = "Approved application database access"
}
```

If a port is a fixed part of the service contract, you do not have to turn it into a customizable input. Parameterization is useful only when consumers genuinely need to choose values and appropriate validations exist.

## 8. Generating and Reading the Terraform Plan

The plan is the pre-apply checkpoint. It shows what Terraform intends to add, update, replace, or destroy based on configuration, state, and refreshed data.

Example local/CI workflow:

```bash
terraform fmt -check
terraform validate
terraform plan -out=network-change.tfplan
terraform show -no-color network-change.tfplan
```

These commands are documentation examples, not actions executed on this workspace. In HCP Terraform/Enterprise, plans can also be generated and reviewed in the run UI/API according to workspace workflows.

### What to Read in the Plan?

- Which resource addresses are added?
- Which rules are deleted or replaced?
- Are the security group ID or network ACL ID correct?
- Are the source CIDR/security group reference correct?
- Are `protocol`, `from_port`, and `to_port` right?
- Is any rule widened from a narrow CIDR to a broad CIDR?
- Are there out-of-scope changes to routes, subnet associations, or network gateways?
- Are there replacements that could disrupt connectivity?
- Are there unintended changes due to provider/schema behavior or inline rule migration?

### Distinguishing Update vs. Replacement

A rule change may be represented by the provider as separate add/delete actions or a replacement depending on resource type and attributes. If the plan shows a security group or network resource being replaced, assess downtime, creation/deletion order, and workload dependencies. Do not rely solely on `~` or `-/+` symbols; inspect the changed attributes and dependent resources.

### Saved Plans and Review

If your workflow requires applying the exact reviewed plan, store the saved plan in a private artifact store and apply that artifact. Plan files and JSON plans can contain sensitive data; restrict access, set retention limits, and never post raw plans publicly.

If source code, variables, provider context, or state change after the plan was generated, create a new plan and review it again. Never apply a stale plan solely because it had prior approval.

## 9. Reading the Plan from the Connectivity Flow Perspective

Do not check only the `add/change/destroy` resource counts. Translate the diff into answers for the network request.

Example review table:

| Item | Before | After | Assessment |
| --- | --- | --- | --- |
| Source | `sg-orders-app` | `sg-orders-app` | Keeps intended source workload. |
| Destination | `sg-orders-db` | `sg-orders-db` | Right database boundary. |
| Protocol | TCP | TCP | Unchanged. |
| Port | No rule for 5432 | TCP/5432 | Adds exact service port. |
| CIDR | Not applicable | No Internet CIDR opened | Does not widen sources. |
| Rule description | None | `NET-042...` | Includes change reference. |

The plan must show these exact values. If the plan displays a different CIDR or a rule with a broader port range, stop and investigate before applying.

### Red Flags Requiring a Stop

- `0.0.0.0/0` or `::/0` appearing without explicit approval.
- `protocol = "-1"` or broad port ranges without justification.
- Resources being replaced without a maintenance plan.
- Rules being deleted that may serve health checks or live traffic.
- Changes targeting the wrong workspace/account/region.
- Plan containing many changes unrelated to the network request.
- Plan unable to determine source/destination due to unknown values.

## 10. Performing a Controlled Apply

Apply only when the plan has been reviewed, targets the right workspace/state, and has received required approvals.

Procedure:

1. Confirm commit and workspace.
2. Confirm provider account/region and backend state.
3. Confirm the plan artifact is not stale.
4. Verify review/approval and policy checks.
5. Confirm no other run is applying to the same state.
6. Apply the saved plan or confirm the reviewed run.
7. Monitor diagnostics and final status.
8. Record run ID, commit, actor, and timestamp.

Do not routinely use `-target` to roll out part of a network change without evaluating the dependency graph and impact. Targeted operations can skip other necessary changes or leave the system in an intermediate state. If forced to use it for recovery, document the reason, scope, and steps to bring configuration back to consistency.

Do not disable state locking to bypass lock contention. Stop and inspect the run holding the lock before proceeding.

## 11. Post-Apply Verification: Control Plane and Data Plane

A successful apply proves Terraform/the provider completed the run's operations; it does not prove applications actually connect or unintended flows are blocked.

### Control-Plane Verification

Verify the configuration recorded by the cloud/provider:

- The security group or firewall rule exists.
- Rule ID and resource ID are right.
- Source/destination references are right.
- Protocol and ports are right.
- Rule priority/action matches ordered firewalls.
- Routes and subnet associations are right if related changes occurred.
- No duplicate rules or stale overly broad rules remain.
- A subsequent Terraform plan proposes no unexpected changes.

### Data-Plane Verification

Test connectivity from the right source to the right destination:

- DNS resolves the expected endpoint.
- TCP handshake to the expected port succeeds.
- Application health checks or business requests succeed.
- Unpermitted flows are rejected per policy.
- Firewall/flow logs capture the expected source, destination, action, and timestamp.

Data-plane checks must run from a network location representative of real workloads. A check from a laptop or a runner outside the VPC does not prove the application subnet shares the same path or permissions.

### Positive and Negative Tests

| Test | Expected result | Meaning |
| --- | --- | --- |
| Application workload connects to database TCP/5432 | Succeeds | Permitted flow works. |
| Workload outside application security group connects to database | Denied | Rule does not expose access to out-of-scope workloads. |
| Application connects to an unpermitted port | Denied | Only required ports are permitted. |
| Health check from load balancer | Succeeds | Health-check flow was not broken. |

Negative tests must be conducted safely without generating heavy load or scanning outside authorized scope. Use approved test workloads and log the test source.

## 12. Collecting Verification Evidence

Evidence should show reviewers the original request, the approved plan, the actual change, and verification results—not just a screenshot saying "apply complete."

A minimal evidence package:

1. Change request ID, purpose, and owner.
2. Commit SHA or configuration version.
3. Workspace, account/project, region, and resource addresses.
4. Before and after rule table.
5. Plan summary and plan artifact reference.
6. Reviewer/approver and approval timestamp.
7. Apply run ID and final status.
8. Control-plane evidence: rule ID, source, destination, protocol, port, and action.
9. Data-plane evidence: positive test and negative test results.
10. Log/flow evidence with timestamps and correlation references if available.
11. Post-apply plan or drift check result.
12. Rollback procedure and responsible owner.

### Sample Evidence Record

```text
Change ID: NET-042
Workspace: network-production
Commit: 8a1b2c3d...
Resource: aws_vpc_security_group_ingress_rule.database_from_application
Source: sg-orders-app
Destination: sg-orders-db
Protocol/port: TCP/5432
Plan: 1 add, 0 change, 0 destroy
Approval: platform-network-owner / approved at 10:30 UTC
Apply run: run-12345 / applied
Control-plane: rule-abc123 confirmed
Positive test: application-to-db TCP connect passed
Negative test: unrelated workload denied
Logs: flow-log reference FL-2026-042
Follow-up: no unexpected diff in post-apply plan
```

This is sample illustrative data. In practice, do not record secrets, tokens, sensitive private IPs, or details exposing internal topology in public tickets. Use an evidence repository with appropriate access controls.

### Evidence Must Be Traceable

Screenshots can help, but they should accompany structured data: run ID, timestamp, resource ID, test source, destination, and result. Evidence must point to the exact environment and exact configuration version applied.

## 13. Troubleshooting When Connectivity Fails After a Change

If apply succeeds yet connectivity fails, do not immediately widen CIDRs or ports. Identify which layer is blocking traffic.

Investigation steps:

1. Confirm the client runs in the right subnet/network and uses the right identity.
2. Check DNS and endpoint address.
3. Check route tables, gateways, peering, transit gateways, or VPN paths.
4. Check security group ingress/egress on both source and destination.
5. Check NACL inbound/outbound if used.
6. Check firewall policies, priorities, and default actions.
7. Check endpoint listener, process, and application health.
8. Inspect flow logs or firewall logs for accepted/rejected traffic.
9. Cross-check rule IDs and the applied plan.
10. Create a subsequent small change if needed, with a new plan and approval.

### Failure Classification Examples

| Symptom | Potentially involved layer | Evidence to inspect |
| --- | --- | --- |
| DNS name fails to resolve | DNS/private hosted zone/resolver | DNS query output and resolver logs. |
| TCP timeout | Route, firewall, SG, NACL, or endpoint | Route path, flow logs, and connection tests. |
| Connection refused | Endpoint listener or service process | Listener/health status and application logs. |
| Works one way, fails the other | Stateless ACL/firewall or asymmetric routing | Inbound/outbound rules and bidirectional routes. |
| Only one subnet fails | Subnet association, route table, or NACL | Subnet-to-route/NACL associations. |
| Post-apply plan wants to modify rule again | Drift, provider normalization, or duplicate ownership | State, remote rules, and provider diagnostics. |

## 14. Rollback and Recovery Plans

Network rollbacks should be prepared before apply, especially when rules affect databases, the management plane, VPNs, or shared networks.

A rollback plan should include:

- Prior Terraform commit or prepared revert commit.
- Rule addresses and pre-change values.
- Dependent resources and recovery order.
- Rollback trigger conditions.
- Who has authority to decide and execute.
- How to verify connectivity returns to a safe state.
- Evidence and timestamp of rollback.

If the change only added a new rule, rollback may simply remove that rule via HCL and generate a new plan. If the change replaced resources or shifted rule ownership, inspect state mapping and remote configuration before reverting.

Do not edit the cloud console directly and ignore Terraform afterward. If emergency out-of-band console actions are needed to restore service, record the change, reconcile HCL/state, and run a plan to restore a consistent source of truth.

### Do Not Use State Restore as a Default Rollback

Restoring a state backup does not restore remote firewalls/security groups. Stale state can mislead Terraform about actual remote objects. Prefer reverting configuration or crafting a controlled migration, then review the plan before applying.

## 15. Detecting Drift and Handling Out-of-Band Changes

Network rules can be modified outside Terraform via the console, other automation, or security systems. When that happens, configuration, state, and remote infrastructure diverge.

When drift is detected:

1. Identify which rule changed and who performed it if audit logs hold records.
2. Assess whether the change is valid, an emergency fix, or a policy violation.
3. Evaluate the impact on connectivity and security posture.
4. If the change is valid, update HCL through the change process.
5. If the change violates policy, create a reviewed recovery plan.
6. Run a plan to inspect how Terraform will modify remote rules.
7. Store evidence and record the decision owner.

Do not automatically apply over all drift without verifying. A rule added outside Terraform might be a valid hotfix or a vulnerability; understand the context before reconciling.

## 16. Organizing Terraform Code for Network Rules

As rule counts grow, organize configurations so owners and changes are easy to review.

Illustrative layout:

```text
network/
├── main.tf
├── variables.tf
├── outputs.tf
├── security-groups.tf
├── security-group-rules.tf
├── network-acls.tf
├── route-tables.tf
└── tests/
    └── network-rules.tftest.hcl
```

Modules can be split by application boundary or network domain. Avoid creating a single overly generic module for all rules if it obscures owner context and flow intent.

### Naming Conventions

- Use names indicating source and destination.
- Include application/environment in resource names or tags.
- Reference change IDs or service purposes in descriptions.
- Use strongly typed variables for CIDRs, ports, and protocols.
- Never let multiple resource blocks manage the same remote rule.

Example addresses:

```text
aws_vpc_security_group_ingress_rule.database_from_application
aws_vpc_security_group_ingress_rule.database_from_reporting_subnet
aws_vpc_security_group_egress_rule.application_to_database
```

## 17. Testing Rules Before Deployment

Terraform Test can verify that a module generates the right rules from inputs. Tests do not replace real network checks, but they catch wrong sources, ports, or protocols before apply.

Example assertion in `.tftest.hcl`:

```hcl
run "database_rule_uses_application_source" {
  command = plan

  variables {
    database_port = 5432
  }

  assert {
    condition     = aws_vpc_security_group_ingress_rule.database_from_application.from_port == 5432
    error_message = "Database ingress must use TCP/5432."
  }

  assert {
    condition     = aws_vpc_security_group_ingress_rule.database_from_application.to_port == 5432
    error_message = "Database ingress must not widen the port range."
  }
}
```

To check the source, assert that `referenced_security_group_id` matches the application security group. When using mock providers, supply deterministic values for resource IDs.

### Distinguishing Logic Tests from Connectivity Tests

| Test type | What it proves | What it does not prove |
| --- | --- | --- |
| Terraform Test/plan assertion | HCL generates expected source, port, protocol, and rule address from inputs. | Cloud applied the rule or the network path works. |
| Control-plane query | Remote rule exists with expected values. | Application can actually connect across the full path. |
| Data-plane connection test | Flow from the actual test location works or is blocked. | Other workloads/subnets behave identically. |
| Flow/firewall logs | Evidence exists that traffic was accepted/denied at the observation point. | Unlogged network points share the same outcome. |

## 18. Safety When Changing Production Networks

Network changes can affect multiple workloads sharing a security group, route table, or firewall policy. Before deploying to production:

- Identify all consumers of shared resources.
- Confirm a maintenance window if disruption is possible.
- Check health checks, monitoring, replication, and management traffic.
- Have application/network/security owners co-review when needed.
- Prefer adding new rules and verifying before removing old rules if the transition strategy allows.
- Use staged rollouts by environment or subnet.
- Define clear rollback criteria.
- Monitor logs and service metrics after apply.

Not every change should use add-before-remove. An old rule may be overly broad and need immediate tightening under security policy; in that case, assess risk and coordinate with the owner before deploying.

## 19. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Plan opens wider port than requested | Wrong `from_port`/`to_port` or protocol. | Cross-check flow request and fix HCL before apply. |
| Ingress rule is right yet app times out | Route, egress, NACL, firewall, or endpoint blocks it. | Inspect full network path and flow logs. |
| Works from laptop but fails from workload | Test source does not represent workload's subnet/security identity. | Run tests from the workload or corresponding network location. |
| NACL allows outbound but not return | Stateless NACL or ephemeral ports not allowed. | Check both inbound/outbound and client port behavior. |
| Plan deletes unintended rules | Inline and standalone rules both manage group, or provider normalization. | Pick one ownership model and reconcile state/HCL. |
| Rule change replaces security group | Attribute/resource behavior requires replacement. | Assess downtime and dependencies; create migration plan. |
| New rule has no effect | Another layer denies or source/destination reference is wrong. | Inspect control plane at every layer and data-plane evidence. |
| Apply succeeds without connectivity evidence | Checked only Terraform run status. | Add positive/negative connectivity tests and log references. |
| After console hotfix, Terraform wants to revert | Remote drift not reflected in HCL/state. | Confirm hotfix, update code, or plan reviewed restoration. |
| Rollback via state backup breaks mapping | Confusing state restore with remote config restore. | Reconcile HCL with current remote state and create a new plan. |

## 20. End-to-End Practice Workflow

1. **Receive request:** identify change ID, owner, purpose, and duration.
2. **Describe flow:** source, destination, direction, protocol, port, and environment.
3. **Identify control points:** security groups, NACLs, firewalls, routes, DNS, and network policies.
4. **Gather baseline:** current rules, resource IDs, and pre-change connectivity results.
5. **Edit HCL:** small change, clear addresses, and description with change reference.
6. **Run static checks/tests:** format, validate, and assertions for critical rules.
7. **Generate plan:** confirm workspace, account, region, source/destination, and actions.
8. **Review:** check CIDRs, protocols, port ranges, replacements, destroys, and out-of-scope resources.
9. **Approve:** network/security/application owners confirm per policy.
10. **Apply:** apply the reviewed plan and monitor the run.
11. **Control-plane check:** confirm remote rules/routes/firewall policies.
12. **Data-plane check:** run positive and negative tests from the right network locations.
13. **Store evidence:** plan, approval, run ID, rule ID, logs, and test results.
14. **Post-apply plan:** confirm no unexpected diff remains.
15. **Monitor and close change:** record variances, drift, or follow-ups if any.

## 21. Pre- and Post-Change Review Checklist

**Request and scope**

- Do source/destination have clear owners and identities?
- Are protocol, port, and direction confirmed?
- Is the rule restricted to the right CIDR or workload identity?
- Are environment/workspace/account/region accurate?
- Are shared resources or consumers affected?

**Terraform plan**

- Does the plan show the expected rule addresses and actions?
- Are any port ranges or CIDRs broader than requested?
- Are any rules/resources unexpectedly deleted or replaced?
- Are there out-of-scope route/NACL/firewall changes?
- Is the plan artifact protected and not stale?

**Deployment and verification**

- Have approvals and the change window been met?
- Does the apply run match the right commit and workspace?
- Do remote rules match the expected source, destination, protocol, and port?
- Did positive tests succeed from real workloads?
- Did negative tests prove out-of-scope flows are blocked?
- Do flow/firewall logs include timestamps and correlation references?
- Is the post-apply plan stable?

**Evidence and recovery**

- Is there a before/after rule table?
- Are plan, approver, run ID, and commit references recorded?
- Are test results and log evidence saved?
- Are rollback procedure and owner defined?
- Is any drift or out-of-band change documented?

## Conclusion

Changing connectivity rules with Terraform must start from a clearly specified flow, then translate into rules with concrete sources, destinations, protocols, ports, and owners. The plan helps reviewers see which components Terraform will add, modify, delete, or replace; it does not prove real network flows operate properly. After applying, verify both the control plane and data plane using positive/negative tests from the actual workload location, and store the plan, approval, run ID, rule ID, and log evidence. A workflow built on baselines, plan reviews, approvals, verification, and rollback keeps network changes traceable, reduces outage risk, and avoids granting broader network permissions than needed.
