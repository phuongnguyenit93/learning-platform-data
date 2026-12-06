# How Resource Replacement Affects Identity and Dependent Components

In Infrastructure as Code (IaC), a configuration change does not always just update an attribute of a running resource. There are attributes that the platform or provider does not allow modifying in-place. When those attributes change, the tool must destroy the old resource and create a new one. This process is called **resource replacement**.

Replacement can change the physical identifier, network address, endpoint, reference key, or state of components using that resource. Without examining dependency relationships, a seemingly small change can cause service outages, data loss, or leave external systems continuing to call the old resource.

This article uses Terraform to illustrate how to recognize replacement, understand its impact on identity and the dependency graph, choose create/destroy ordering, protect data-bearing resources, and control the transition process.

## 1. In-Place Update and Resource Replacement

When an attribute changes, the provider decides whether the existing resource can be updated or needs to be replaced. This decision depends on the platform API and the provider's schema.

There are three common scenarios:

- **In-place update:** the resource keeps its physical identifier; one or more attributes are updated.
- **Replacement:** the old resource is destroyed and a new resource is created. The physical identifier usually changes.
- **No changes:** configuration values and actual state already match.

For example, changing a tag can usually be updated in-place. Changing an image attribute or a network attribute that cannot be modified after creation may require replacement, depending on the resource type and provider.

Terraform's plan displays the expected operation type:

| Common Symbol | Meaning |
|---|---|
| ~ update in-place | Update the existing resource |
| -/+ destroy and then create replacement | Destroy the old resource first, then create the new resource |
| +/- create replacement and then destroy | Create the new resource first, then destroy the old resource |
| + create | Create a new resource |
| - destroy | Destroy a resource |

Do not guess which attributes cause replacement purely from the attribute name. Read the plan and the provider documentation for the resource in use. An attribute may update in-place in one provider version or resource type while forcing replacement in another.

## 2. Logical Address and Physical Identifier

Terraform distinguishes a resource's address in the configuration from the object's identifier on the platform.

For example, a logical address might be:

~~~text
aws_instance.application
~~~

After creation, the provider returns a physical ID such as an instance ID. When the resource is replaced, the logical address may remain `aws_instance.application`, but the physical ID will switch to a new value.

This means:

- The source code still references the same Terraform address.
- The actual object on the cloud has changed.
- Outputs such as instance ID or private IP may change.
- Resources referencing the new attribute may need to be updated or replaced.
- External systems outside Terraform may still store the old ID or endpoint.

This can be visualized as:

~~~mermaid
flowchart LR
    ADDR["Logical address: aws_instance.application"] --> OLD["Old ID: i-old"]
    ADDR --> NEW["New ID: i-new"]
    OLD -. "after replacement" .-> NEW
    NEW --> DEP["Components consuming the new ID"]
~~~

The logical address helps Terraform maintain mappings in state. It does not guarantee that the physical object will forever exist with the same ID.

### Resource Identity in `for_each` and `count`

When using `for_each`, each instance's key is part of its logical address. For example:

~~~hcl
resource "aws_instance" "service" {
  for_each = var.services

  ami           = each.value.ami_id
  instance_type = each.value.instance_type
}
~~~

An instance has an address like `aws_instance.service["catalog"]`. If the key `catalog` is renamed to `catalog-api`, Terraform may treat it as a different address and propose deleting the old instance and creating a new one, unless an appropriate address move mapping is provided.

With `count`, addresses use indices like `aws_instance.service[0]`. When a list changes order, indices can point to different elements and lead to unexpected changes. For objects with stable names or identities, `for_each` with stable keys is generally easier to manage.

If you only change the address in the configuration while wanting to keep managing the same physical object, consider a `moved` block or a state move. That is a state address change operation, which differs from replacement that creates a new physical object.

## 3. Causes That Force Terraform to Replace

Replacement usually appears when an attribute cannot be changed after the resource is created or when the design requires creating a new object.

Some common causes:

- Image ID or boot configuration changes.
- Network attributes that are determined only at creation time.
- A unique identifier name must change.
- Resource type or structure does not support in-place conversion.
- A referenced resource acts as a trigger requiring another resource to be recreated.
- An operator intentionally requests replacement to restore a clean state.

For example:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name = "application"
  }
}
~~~

If the provider determines that changing `approved_ami_id` requires replacing the instance, the plan will highlight the attribute forcing replacement. Changing `instance_type` may update in-place or replace depending on the provider and instance type. Rely on the actual plan rather than assumptions.

To request an intentional replacement, Terraform supports:

~~~bash
terraform plan -replace="aws_instance.application"
~~~

This command requests planning a replacement for the specified resource. It does not automatically guarantee low downtime or data preservation. Inspect the full plan, dependencies, and parallel creation capabilities before applying.

## 4. Dependency Graph and Cascading Impact

Resources can depend on one another via attribute references or `depends_on`. Terraform uses these relationships to build a dependency graph and determine the order of creation, update, replacement, and destruction.

For example:

~~~hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = var.vpc_id
}

resource "aws_instance" "application" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [aws_security_group.application.id]
}

resource "aws_lb_target_group_attachment" "application" {
  target_group_arn = aws_lb_target_group.application.arn
  target_id        = aws_instance.application.id
  port             = 8080
}
~~~

The instance depends on the security group because it references the security group ID. The target group attachment depends on the instance ID. If the instance is replaced and the new ID differs from the old ID, the attachment must be updated to point to the new instance. The provider may update the attachment in-place or replace it depending on the schema.

Reference relationships tell Terraform what data needs to pass and the execution order. However, dependency ordering does not mean every dependent resource will always be replaced.

### `depends_on` Only Establishes Ordering

`depends_on` declares an explicit dependency when Terraform cannot infer the relationship via attribute references:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
~~~

This relationship requires Terraform to process the policy attachment before completing the dependent operation according to the graph. `depends_on` itself does not tell Terraform that the instance must be replaced when the policy attachment changes. If you need to force replacement when another resource changes, use `replace_triggered_by` appropriately.

When destroying resources, the dependency order is usually reversed: consuming components are processed before the resources they depend on. This helps avoid deleting a network or security group while resources still need it.

## 5. When Does Replacement Propagate to Dependent Resources?

A replacement can affect other resources in several ways:

**Referenced attribute changes.** Resource B uses the ID of resource A. When A is replaced, the new ID may change B's configuration. The provider decides whether B can be updated in-place or must be replaced.

**`replace_triggered_by` is present.** Resource B is configured to be replaced when resource A or a referenced attribute has a matching change action per lifecycle conditions.

**Ordering dependency without identity dependency.** B only needs A to exist before creation, without storing A's ID or attributes. Replacing A may require Terraform to sequence operations without necessarily replacing B.

**Dependencies outside Terraform.** An application, DNS record, secret, monitoring agent, or manual system storing the old ID may not be known to Terraform. The dependency graph cannot automatically update references located outside the configuration.

Example table:

| Relationship | Possible Impact |
|---|---|
| Instance uses security group ID | ID change may cause the instance to update or replace per schema |
| Load balancer attachment uses instance ID | Attachment needs to point to the new instance |
| DNS record uses new IP | Record needs updating and may be affected by DNS caching |
| Application stores endpoint in config | Configuration or secret/parameter needs updating |
| `depends_on` without using resource attributes | Mainly controls ordering; does not automatically force replacement |
| `replace_triggered_by` references a resource | Can force the declared resource to replace when the trigger changes |

Before applying, look for both in-code dependencies and external dependencies such as DNS, firewalls, secret stores, monitoring, backups, API consumers, and operational procedures.

## 6. Controlling Order with `create_before_destroy`

By default, when replacement needs destroy and create, Terraform may execute destroy before create. This is suitable when two objects cannot coexist or when a name, address, or quota limit must be freed before creating the new object.

If the new object can be created in parallel with the old object, `create_before_destroy` can be used:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
~~~

When replacement occurs, Terraform attempts to create the new instance first and then destroy the old instance. This can reduce downtime, though it does not guarantee zero-downtime service.

Check:

- Can two instances coexist in the same subnet and within quotas?
- Does the resource name require uniqueness?
- Are IPs or endpoints assigned dynamically?
- Can the new instance be registered with the load balancer before deregistering the old instance?
- Does the service have health checks to confirm the new instance is ready?
- Is data synchronized or stored outside the instance lifecycle?

Terraform can propagate `create_before_destroy` behavior across dependencies when needed to maintain graph ordering. Therefore, enabling this lifecycle on one resource can affect how its dependencies are handled. Read the plan to understand the scope of impact.

### Limitations of `create_before_destroy`

Not every resource can be created in parallel. For example, a service with a unique name or a database with a fixed identifier may not allow creating a second copy with the same name. In that case, `create_before_destroy` may fail.

Even when the new resource is created first, consumers may continue using the old endpoint until configuration transition completes. A cutover step, health verification, and handling of open connections are still required.

## 7. Important Lifecycle Meta-Arguments

Terraform provides the `lifecycle` block to adjust resource management behavior.

### `create_before_destroy`

Creates the new resource before destroying the old resource during replacement if allowed by the graph and provider. Suitable for resources that can coexist in parallel and have a clear traffic transition strategy.

### `prevent_destroy`

Prevents a plan from executing a destroy on a resource while the lifecycle rule remains applied:

~~~hcl
resource "aws_db_instance" "application" {
  identifier = "application-db"

  lifecycle {
    prevent_destroy = true
  }
}
~~~

This is a useful guardrail for critical resources, but it does not replace backups, platform deletion protection, or review workflows. If the resource block is removed from the configuration, the lifecycle rule is also no longer there to block the operation as the operator might expect. Therefore, do not treat `prevent_destroy` as an absolute data protection mechanism.

### `ignore_changes`

Ignores differences in specific attributes during subsequent plans after creation:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [
      tags["LastPatched"]
    ]
  }
}
~~~

Use this when an attribute is intentionally managed by another system. Do not use `ignore_changes` to hide important drift or avoid investigating a confusing plan. It does not prevent a resource from being replaced due to other attributes and does not protect the resource from destroy.

### `replace_triggered_by`

Forces a resource to be replaced when a referenced resource or attribute undergoes an appropriate change action:

~~~hcl
resource "aws_launch_template" "application" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = var.instance_type
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [
      aws_launch_template.application
    ]
  }
}
~~~

This example illustrates the concept: changing the launch template can require recreating the instance. In real implementations, verify resource references and provider behavior to avoid unnecessary replacements.

`replace_triggered_by` accepts resource references or resource attributes. If you need to trigger replacement from a pure input value such as a release version, `terraform_data` can be used to represent that value as a resource with a lifecycle.

~~~hcl
resource "terraform_data" "release" {
  triggers_replace = var.release_version
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [
      terraform_data.release
    ]
  }
}
~~~

`terraform_data` is available in Terraform starting from version 1.4. Confirm the project's CLI version before using it.

Lifecycle meta-arguments are processed early during graph construction and generally require static declarative values. Do not design them as arbitrary switches that can be toggled via runtime variables.

## 8. Replacement and Stateful Resources

For stateless servers, a new instance can be created and traffic shifted. For databases, volumes, queues, or data storage systems, replacement requires a dedicated data protection plan.

Before replacing a stateful resource, answer:

- Does data reside on the resource or is it stored in another service?
- Are there consistent backups or snapshots?
- Can a replica or replacement copy be created to synchronize data?
- Are schema or data format migrations needed?
- Can consumers connect to both old and new simultaneously?
- How long are the transition window and rollback capability?
- When is it permissible to delete the old copy?

Do not rely on `create_before_destroy` to protect data. This lifecycle only controls resource ordering in the graph; it does not copy data, verify backups, or ensure applications can switch connections.

### Database Strategy Example

A database replacement workflow might include:

1. Create a snapshot or backup and test recoverability.
2. Create a new database with the desired configuration and version.
3. Restore data or set up replication.
4. Synchronize changes generated during the preparation window.
5. Verify schema, data, permissions, and performance.
6. Switch the application to the new endpoint within a controlled window.
7. Monitor errors and latency.
8. Keep the old database for a defined rollback window.
9. Delete the old database only after confirming no consumers remain.

Depending on the platform, snapshot restore, replica promotion, database migration services, or a blue-green database workflow may be used. Details must follow the capabilities and limitations of the service in use.

## 9. Blue-Green and Cutover to Reduce Downtime

When replacement impacts the service, a commonly used strategy is blue-green. Instead of immediately replacing the serving resource, the team creates a new version in parallel, verifies it, and then shifts traffic.

~~~mermaid
flowchart TD
    BLUE["Blue: serving version"] --> LB["Load balancer / DNS"]
    GREEN["Green: new version"] --> CHECK["Health check and smoke test"]
    CHECK --> CUT["Shift traffic to Green"]
    CUT --> LB
    LB --> VERIFY["Monitor errors and latency"]
    VERIFY --> KEEP["Keep Blue for rollback window"]
    KEEP --> CLEAN["Remove Blue after stabilization"]
~~~

A blue-green workflow typically includes:

- Creating green with the new configuration and artifacts.
- Provisioning required permissions, networking, and secrets.
- Registering green in the load balancer in a state receiving no traffic or partial traffic.
- Running health checks, smoke tests, and verifying dependency connectivity.
- Shifting traffic gradually or via a single cutover.
- Monitoring error rate, latency, saturation, and logs.
- Rolling back to blue if acceptance criteria are not met.
- Removing blue after the retention window expires.

DNS cutover can be affected by TTL and resolver caching. Load balancers or service discovery generally allow better transition control, though connection draining and session affinity still need to be handled if required by the application.

## 10. Dependencies Outside the Dependency Graph

Terraform can only build a dependency graph from relationships expressed in the configuration and providers. Some dependencies sit outside the graph:

- Users or applications storing the old IP or endpoint.
- DNS resolvers caching records.
- Secret managers storing old connection strings.
- External firewalls or allowlists using old IDs/addresses.
- Monitoring and alerts tied to old resource IDs.
- Backup policies, snapshot schedules, or CMDBs referencing old resources.
- Manual jobs or partner systems calling the old endpoint.

When replacing, compile a list of consumers outside Terraform. You may need to update DNS, secrets, config maps, firewalls, monitoring, inventory, or operational runbooks.

A changed Terraform output does not automatically update every system that previously read that output. Pipelines need a step to propagate new outputs to consumers, or consumers need to use a separately managed stable endpoint.

## 11. Controlled Replacement Planning

Before applying a replacement, there should be a clear plan for both technical operations and service behavior.

### Before Generating a Plan

- Confirm which change forces replacement and why.
- Identify the resource being replaced and all dependent resources.
- Identify IDs, IPs, endpoints, or outputs that may change.
- Check quotas, unique names, and parallel creation capabilities.
- Check backups, snapshots, and data if the resource is stateful.
- Identify consumers outside Terraform.
- Choose a destroy-create, create-destroy, rolling, or blue-green strategy.

### When Reviewing the Plan

You can save the plan for review:

~~~bash
terraform plan -out=tfplan
terraform show tfplan
~~~

In the plan, inspect:

- Which resources have `-/+` or `+/-` markers.
- Which attributes force replacement.
- Which dependent resources will be updated or replaced.
- Creation and destruction order.
- Which outputs will change.
- Whether any destroy operations exceed the expected scope.

Plan files may contain sensitive data. Restrict access permissions and do not attach them in public places. Once approved, apply the exact reviewed plan file:

~~~bash
terraform apply tfplan
~~~

If state or inputs change making the old plan invalid, generate a new plan and review it again.

### After Applying

- Verify the new resource is in a healthy state.
- Check new IDs and outputs.
- Verify dependent resources are referencing the new IDs properly.
- Test the application and endpoints from the consumer perspective.
- Monitor logs, metrics, and alerts.
- Confirm old resources are removed at the right time.
- Run a subsequent plan to detect drift or leftover changes.

## 12. Rollback and Recovery

Rollback is not always just "reverting to the old variable". If the old resource has been destroyed or data has been migrated one-way, recovery may require recreating from a backup or snapshot.

A rollback plan must determine:

- The configuration version and artifacts prior to the change.
- Whether the old resource is still retained or has been deleted.
- Recoverable backups/snapshots and their point-in-time consistency.
- How quickly endpoints or DNS can be switched back.
- Whether any data migrations are irreversible.
- Who decides to roll back and which criteria trigger it.

With blue-green, keeping blue for a window long enough to confirm green stability simplifies rollback. With database migrations, check backward compatibility of schema and data; there are migrations that cannot be reversed simply by pointing the application back to the old database.

Do not delete old resources immediately after creating new ones before completing consumer checks and the rollback window.

## 13. Investigative Commands and Tools

Some useful Terraform commands:

~~~bash
terraform plan
terraform plan -replace="aws_instance.application"
terraform show tfplan
terraform state list
terraform state show aws_instance.application
terraform graph
~~~

- `terraform plan` previews planned changes.
- `terraform plan -replace` requests replacing a specific resource.
- `terraform show` displays the contents of a saved plan.
- `terraform state list` and `state show` help confirm addresses and attributes managed by state.
- `terraform graph` outputs the dependency graph viewable with Graphviz-compatible tools.

When a plan has cascading replacements, combine inspecting the detailed plan, dependency graph, and provider schema/documentation. Do not rely solely on the graph diagram to conclude which resources will be replaced; the graph shows ordering relationships, while replacement behavior depends on attribute changes and lifecycle rules.

## 14. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating Terraform address as physical ID | Consumers are not updated when the new ID changes | Distinguish resource address from provider ID |
| Not reading replacement reasons in the plan | Unexpected replacements | Identify the attribute forcing replacement |
| Assuming `depends_on` automatically forces dependent replacement | Misdesigned behavior when upstream resource changes | Use attribute references or `replace_triggered_by` when required |
| Enabling `create_before_destroy` on unique-name resources | Creation fails due to duplicate name | Verify parallel coexistence capability and use another cutover |
| Assuming `create_before_destroy` guarantees zero downtime | Service can still drop during traffic switching | Use health checks, load balancers, and rollout strategies |
| Using `prevent_destroy` as a backup | Data can still be lost via out-of-band actions or removing the block | Use backups, snapshots, and deletion protection |
| Using `ignore_changes` to hide all drift | Critical drift goes undetected | Only ignore attributes managed by another system |
| Replacing a database without a data plan | Data loss or extended downtime | Backups, replicas, migrations, and rollback plans |
| Ignoring DNS, secrets, and external consumers | Systems continue calling the old endpoint | Inventory dependencies and update consumers |
| Changing `for_each` keys or `count` order uncontrollably | Resource addresses change and may cause destroy/create | Use stable keys and `moved` blocks when changing addresses |
| Applying a stale plan after state changed | Operations no longer match current state | Generate a new plan when state or inputs change |

## Pre-Replacement Checklist

- [ ] Identified the attribute and reason why the provider requires replacement.
- [ ] Distinguished logical address in Terraform from physical ID on the platform.
- [ ] Listed directly and indirectly dependent resources.
- [ ] Distinguished dependency ordering from replacement triggers.
- [ ] Checked external consumers outside Terraform such as DNS, secrets, firewalls, and applications.
- [ ] Evaluated capability to create the new resource in parallel.
- [ ] Selected an appropriate lifecycle rule and understood its limitations.
- [ ] For stateful resources, prepared backups, snapshots, and a data plan.
- [ ] Selected a cutover, health check, and rollback strategy.
- [ ] Fully reviewed the plan, including all creates, updates, replaces, and destroys.
- [ ] Applied using the exact approved plan.
- [ ] Verified new IDs, dependencies, endpoints, and health after apply.
- [ ] Deleted the old resource only after completing checks and the rollback window.

Resource replacement is a change in physical identity and can impact the entire dependency chain. By reading plans accurately, distinguishing logical addresses from actual IDs, understanding the role of the dependency graph, and choosing the right cutover strategy, teams can replace infrastructure under control while protecting data and service continuity.
