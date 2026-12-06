# Distinguishing In-Place Updatable Attributes from Replacement-Forcing Attributes

When modifying Infrastructure as Code (IaC), changing a resource attribute may either update the existing object directly or force the tool to delete the old resource and create a new one. These two behaviors have vastly different impacts on deployment time, resource identity, data, dependent components, and recovery capability.

Understanding which attributes can be updated in place and which require replacement is an essential skill when reading change plans. Modifying a single value on one configuration line can still trigger replacement of an entire server, disk, or network resource. Therefore, operators must understand the behavior of the specific resource type and provider in use before applying changes.

## 1. Resource Attributes and Resource Lifecycles

A resource in IaC is a logical representation of an infrastructure object on a target platform. A resource can be a virtual machine, network, subnet, disk, database, storage bucket, firewall rule, or DNS record.

A resource typically has several kinds of attributes, such as:

- **Identifying attributes:** name, ID, or values used to identify the object.
- **Configuration attributes:** machine size, image, deployment region, network ports, labels, backup policies.
- **Relationship attributes:** the subnet, network, security group, volume, or resource it references.
- **Platform-generated attributes:** actual ID, assigned IP address, creation timestamp, or operational state.
- **Sensitive attributes:** passwords, tokens, or credentials passed to the resource.

Not all attributes are handled the same way. Some attributes can be changed by the platform while the resource exists. Some can only be set at creation time. Some are strictly returned by the platform and cannot be set directly. Nor is an attribute containing a secret inherently immutable; sensitivity and mutability are two separate properties.

When an IaC tool computes a plan, it determines which changes can be executed via update APIs, which require recreating the object, and which attributes are read-only from the platform.

## 2. Three Attribute Groups to Distinguish

### In-Place Updatable Attributes

These are attributes that the platform and provider allow changing on an existing resource. The object's identity is usually preserved, though the operation may still cause a restart, brief interruption, or performance impact.

Common examples:

- Changing labels or tags used for classification and cost allocation.
- Updating descriptions or metadata.
- Modifying certain access rules where the platform supports live updates.
- Adjusting an operational parameter or resource limit that can change at runtime.

"Update in-place" does not mean zero disruption. A platform might allow changing machine size while requiring a stop and start. A network policy change might apply immediately while dropping existing connections. Plan reviewers must look at both the tool's action and the API's operational effect.

### Replacement-Forcing Attributes

These are attributes that the platform API or provider implementation does not allow modifying on an existing object. When the desired value changes, the tool must create a new resource with the new value and remove the old resource in a defined sequence.

Examples you may encounter depending on resource type and platform:

- Boot image of a virtual machine if the provider does not support swapping images on an existing machine.
- Region or deployment location fixed at creation time.
- Encryption mode or a security option set only at initialization.
- Network bindings or identifying attributes that the API cannot change post-creation.
- A configuration field explicitly marked by the provider as requiring replacement.

When a resource is replaced, its platform ID usually changes. The logical address in IaC code may stay the same, but the tool must update state so that address points to the new object.

### Read-Only or Platform-Computed Attributes

Some attributes are returned by the platform after creating a resource—such as IDs, dynamic IP addresses, creation times, or statuses. Authors cannot arbitrarily assign values to them like regular configuration attributes.

These attributes are often used as inputs for other resources. For example, a server's IP address may be referenced in a DNS record or monitoring system configuration. If the resource is replaced, output values can change and dependent components must receive the new values.

Read-only does not mean replacement-forcing. It describes the origin and control over the value, whereas replacement behavior describes how changes to desired configuration are handled.

| Attribute group | Who determines the value? | Behavior on change |
|---|---|---|
| Updatable | Operator declares; API/provider supports updates | Updates the existing resource |
| Replacement-forcing | Operator declares; API/provider requires recreation | Creates a new resource and retires the old one |
| Read-only / computed | Target platform returns it | Tool observes value; usually cannot be set directly |

## 3. Why Does an Attribute Force Resource Recreation?

Several common technical reasons explain this:

**Platform API limitations.** The target service only accepts an attribute during object creation. Once the resource exists, the API provides no operation to alter that attribute.

**Identity constraints.** An attribute may form part of the resource's identity or placement. Changing it inherently means requesting a different object.

**Architectural constraints.** A resource may be bound to a zone, network, hardware class, or storage mode that the platform cannot safely convert in place.

**Provider limitations.** A provider may choose to replace a resource because an update API is unreliable, unsupported, or cannot guarantee consistent results. Thus, replacement behavior can depend on provider version even when the platform offers a similar update capability elsewhere.

**Consistency guarantees.** Some attributes are tied to initialization. Creating a new resource from the full configuration may be the only way to guarantee the object starts in the exact desired state.

Never infer behavior from attribute names alone. The same attribute name—such as machine size, subnet, or encryption mode—can behave differently across resource types, cloud vendors, and provider versions. Actual behavior must be verified against resource documentation, the pinned provider version, and the plan generated by the tool.

## 4. In-Place Update vs. Replace in Change Plans

A plan shows what operations the tool expects to perform. When reading a plan, distinguish at least three actions:

- **Create:** create a new resource.
- **Update in-place:** modify attributes on an existing resource.
- **Replace:** create a replacement resource and retire the old one; create/delete ordering depends on strategy and platform constraints.

In Terraform, plan output typically uses these symbols:

| Symbol | Meaning |
|---|---|
| `+` | Create resource |
| `~` | Update in-place |
| `-` | Destroy resource |
| `-/+` | Destroy first, then recreate |
| `+/-` | Create new first, then destroy old resource |

Symbols can appear at both the resource and attribute levels. When you see `-/+` or `+/-`, read the explanation showing which attribute forces replacement. Never look solely at the resource-level summary symbol, because one small change can recreate the entire object.

Illustrative plan example:

~~~text
# compute_instance.web will be updated in-place
~ resource "compute_instance" "web" {
    ~ labels = {
        "team" = "platform"
      }
  }

# compute_instance.worker must be replaced
-/+ resource "compute_instance" "worker" {
    ~ image_id = "image-v1" -> "image-v2" # forces replacement
  }
~~~

This is simulated output to illustrate the concept. Exact formatting depends on the tool and provider. In the example, updating `labels` preserves the server, whereas changing `image_id` forces creating a new server.

A single plan can contain multiple action types simultaneously. For instance, one change might update network tags, replace a server, add rules, and update DNS because the server's address changed. Review the entire change graph and dependent resources, not just the resource you edited.

## 5. Consequences When a Resource Is Replaced

Replacing a resource can affect the entire system around it.

### Changed Identities and Addresses

The new resource usually has a different ID. Dynamic IP addresses, default hostnames, or platform-assigned endpoints may also change. Other components directly referencing old values must be updated.

If an application needs a stable endpoint, place a stable routing or naming layer in front—such as a load balancer, DNS alias, or service discovery. When replacing servers, the team updates targets behind the stable layer instead of requiring every client to learn the new machine address.

### Impact on Dependencies

One resource can serve as input to many others. For example, an application server is referenced by load balancer target groups, DNS records, monitoring rules, and access policies.

When the server is replaced, the tool must update those references along the dependency graph. If an external component stores the old ID outside IaC's scope, the team must update it manually or redesign the integration to pull from a stable output.

### Data and Storage

If a resource holds local data, deleting it can cause data loss. Clarify whether volumes have an independent lifecycle or are deleted alongside the server, how long snapshots are retained, and who is responsible for recovery.

Never assume replacing a server automatically preserves disks. Behavior depends on resource configuration, APIs, and platform deletion policies.

### Cost and Quota

A create-before-destroy strategy temporarily doubles resource usage. This requires sufficient quota and can incur extra cost. Some resources with unique names or fixed addresses cannot coexist, making this strategy unfeasible.

### Service Disruption

Replacement does not imply zero downtime. If the old resource must be deleted before creating the new one, service interruption can occur. Even when creating the new resource first, you still need health checks, traffic shifting, connection draining, and compatibility verification.

## 6. Create First or Destroy First?

When a resource must be replaced, the tool or platform can follow two primary sequences.

### Destroy Then Create

Sequence:

1. Stop or delete the old resource.
2. Create the new resource with the desired configuration.
3. Update references and verify the result.

This approach fits when the platform does not permit two resources to coexist, resource names must be unique, or quota is insufficient for both. The drawback is potential downtime while the new resource is not yet ready.

### Create Before Destroy

Sequence:

1. Create the new resource while the old resource remains active.
2. Verify the new resource and its dependencies.
3. Shift traffic or consumers over to the new resource.
4. Delete the old resource after confirming nothing still depends on it.

This approach can reduce downtime and preserve rollback capability during transition. However, it is only feasible when the platform allows coexistence, sufficient quota exists, names or addresses do not conflict, and data is handled properly.

In Terraform, you can request create-before-destroy behavior using the `lifecycle` meta-argument:

~~~hcl
resource "compute_instance" "web" {
  name     = "web-app"
  image_id = var.image_id

  lifecycle {
    create_before_destroy = true
  }
}
~~~

This example illustrates Terraform syntax; the specific resource and provider must satisfy the required conditions. `create_before_destroy` does not automatically migrate data, run application checks, shift traffic, or guarantee zero downtime. If the platform forbids two resources with the same name, creating the new one first will fail. In that case, design versioned names or use a stable routing layer.

## 7. Protecting Critical Resources from Deletion

Some resources hold high operational or data value, such as production databases, buckets containing customer data, or critical storage volumes. Teams can use protection mechanisms to prevent a plan from accidentally deleting them.

In Terraform, `prevent_destroy` can block a plan that proposes destroying a resource while this lifecycle rule remains active:

~~~hcl
resource "managed_database" "primary" {
  name = "orders-production"

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Protection mechanisms help catch unintended destructive actions. They do not replace backups, proper permissions, plan reviews, or recovery procedures. They can also block a legitimate change that requires replacement; the team must follow a controlled change process and understand the consequences before adjusting the guard.

Distinguish the following mechanisms:

- **Backup/snapshot:** enables restoring saved data or state.
- **Deletion protection / `prevent_destroy`:** prevents or blocks certain deletion actions.
- **Retention policy:** defines how long resources or backups are kept.
- **Access control:** restricts who can modify or delete resources.

Each mechanism addresses a different risk. Having deletion protection without backups still leaves you vulnerable to data incidents; having backups with overly broad delete permissions can result in losing resources before recovery is possible.

## 8. Process for Evaluating a Potentially Replacement-Forcing Change

Before applying, follow a repeatable process:

1. **Identify resource and provider.** Note the exact resource type, provider version, and target environment.
2. **Locate changed attributes.** Check resource docs to see whether each attribute supports updates or forces replacement.
3. **Generate a fresh plan.** Recalculate once code and inputs are finalized.
4. **Read resource-level actions.** Identify which resources update, create, delete, or replace; inspect the replacement reason per attribute.
5. **Assess dependencies.** Find which resources reference IDs, IPs, endpoints, or outputs of replaced resources.
6. **Check data impact.** Identify volumes, snapshots, databases, and local data that could be affected; verify backups are restorable.
7. **Choose replacement sequence.** Decide create-before-destroy or destroy-before-create based on name constraints, quota, addresses, and availability targets.
8. **Test in an appropriate environment.** Validate the procedure and disruption window in test or staging.
9. **Review and approve.** Responsible reviewers verify impact scope and rollback plan.
10. **Apply and verify.** Inspect new resources, outputs, dependencies, logs, metrics, and state after execution.

If a plan unexpectedly switches from update to replace after upgrading a provider, investigate schema or provider behavior changes before applying. Do not accept a replacement solely because the plan succeeds technically.

## 9. Example: Changing Application Server Configuration

Suppose a team manages a web server via IaC. The hypothetical provider in this example allows updating `labels` in place but requires replacement when `image_id` changes.

Illustrative configuration:

~~~hcl
resource "compute_instance" "web" {
  name     = "web-production"
  image_id = "image-v1"
  size     = "small"

  labels = {
    team        = "platform"
    environment = "production"
  }
}
~~~

### Case A: Changing Labels

The team updates:

~~~hcl
labels = {
  team        = "platform"
  environment = "production"
  cost_center = "CC-042"
}
~~~

The provider supports updating `labels` on the existing resource. The plan indicates one attribute will be updated in place. The server ID stays the same, dependencies generally do not need recreation, though the team should still verify the change appears on the platform.

### Case B: Changing Image

The team updates:

~~~hcl
image_id = "image-v2"
~~~

By assumption in this example, the provider marks `image_id` as replacement-forcing. The plan shows the server will be recreated. The team must check:

- Can the new server boot from `image-v2` and reach required services?
- Does the server hold local data?
- Is the server's IP address or ID directly referenced by other systems?
- Can the load balancer accept the new server before draining the old one?
- Is there enough quota to keep two servers during transition?
- Can we roll back to `image-v1` if health checks fail?

If the server is stateless, data lives in a database, and endpoints sit behind a load balancer, replacement is usually easier to control. If the server stores data or is directly referenced via fixed addresses, the team needs a more detailed transition plan.

### Case C: Changing Machine Size

Changing `size` may update in place, require stopping/restarting, or force replacement depending on the platform and provider. You cannot conclude this from the attribute name alone. Check the documentation and plan for the exact resource in use.

This example shows that a single resource can have multiple attributes with different lifecycle behaviors.

## 10. Common Pitfalls

**Assuming every small change is an in-place update.** An attribute taking up one line of code can still be creation-only and force replacing the entire resource.

**Looking only at before/after values.** Read the resource action in the plan and the reason the provider requires replacement.

**Assuming replacement is always safe because IaC recreates the resource.** The tool can recreate a server, but it cannot automatically figure out how to migrate business data, update out-of-scope systems, or preserve endpoints.

**Enabling create-before-destroy without checking constraints.** Unique names, IP addresses, quotas, attachments, and dependencies can cause pre-creating the new resource to fail.

**Confusing logical IDs with platform IDs.** A resource address in code can stay identical after replacement while the real object ID changes. State must reflect the new binding.

**Treating `prevent_destroy` as a backup mechanism.** It only blocks certain delete operations; it does not protect data against all failures.

**Ignoring behavior changes after provider upgrades.** New provider versions can alter attribute classification or update execution. Always review plans after upgrading.

## 11. Self-Check Questions

When reviewing an IaC plan, try answering:

- Which attributes in the change are updated in place?
- Which attributes force resource recreation, and why?
- Are any attributes read-only or platform-computed?
- Which IDs, IPs, endpoints, or outputs might change after replacement?
- Which resources depend on the resource being replaced?
- Is any persistent data affected by the delete operation?
- Does the platform allow creating the new resource before deleting the old one?
- Are quota and names/addresses sufficient for two resources to coexist?
- At which steps are backups, snapshots, health checks, or traffic shifts needed?
- Did a recently upgraded provider alter plan behavior?
- After apply, which state entries and dependencies must be verified?

Being able to clearly explain each attribute's behavior lets learners read plans accurately and predict the impact of changes. This is the basis for organizing safe IaC: knowing when an existing resource can be updated, when a new one must be created, what data needs protection, and how dependent components must transition.
