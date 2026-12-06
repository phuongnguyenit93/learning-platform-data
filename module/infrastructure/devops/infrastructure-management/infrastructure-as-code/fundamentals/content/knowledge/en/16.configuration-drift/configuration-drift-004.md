# Distinguishing Real Drift from Computed Data or Volatile Attributes

When using Infrastructure as Code (IaC), operators often compare desired configuration against the state read by the tool from the platform. A difference in plan output is not necessarily configuration drift that needs fixing. Some values are computed by the provider or platform; some are known only after resource creation; others change naturally as the system operates. Treating every difference as drift can cause teams to trigger unnecessary updates or replacements.

To handle this properly, distinguish **configuration-managed attributes**, **computed attributes**, **operationally volatile attributes**, and **differences caused by how the provider/API represents data**. Only after identifying attribute ownership and meaning should you decide whether to restore state, update source code, or accept the change.

## 1. What Is Real Configuration Drift?

Configuration drift occurs when an attribute within IaC's management scope has an actual state that differs from the declared desired state. Drift typically appears when:

- An operator edits a resource directly in the cloud interface or via CLI.
- Another script or tool changes an attribute that IaC also manages.
- An automated process updates configuration without updating IaC source code.
- An out-of-band change removes, adds, or modifies a resource within management scope.

For example, source code declares a security group allowing HTTPS access only from a specific network range. An operator adds a rule opening SSH to all IP addresses in the cloud console. If the security group is under IaC management, this change is real drift: the running state differs from the declared policy.

Not every changing value is drift. If the platform assigns a dynamic IP address, an update to that address is not necessarily a change to the configuration the team requested. If an autoscaling controller increases replica count under load and the team has delegated replica ownership to that controller, the changing value may be expected operational behavior.

Therefore, drift must be evaluated by **attribute meaning and attribute ownership**, not merely by whether two values differ.

## 2. Classifying Attributes Before Evaluating a Plan

A resource typically has multiple types of attributes. They can be classified as follows:

| Attribute Type | Value Source | How to Interpret When Value Changes |
|---|---|---|
| Configuration attribute | Declared by user in IaC | If actual differs from desired, it may be drift needing attention |
| Read-only or computed attribute | Returned by provider or platform | Usually status information; a change does not automatically mean configuration drifted |
| Optional and computed attribute | User may declare, or provider/platform may pick a default | Determine who is supplying the value in this specific case |
| Volatile attribute | Updated over time by platform, workload, or controller | Changes may be normal operation or drift depending on ownership |
| Normalized attribute | API or provider transforms representation | Format differences may not change actual meaning |

In Terraform provider schemas, attributes are commonly defined under modes such as Required, Optional, Computed, or a combination of Optional and Computed. This declaration tells the tool whether the user can configure the field or the provider will compute/read the value.

- **Required:** the configuration must supply a value.
- **Optional:** the user may supply a value; if omitted, the provider or platform may apply a default depending on the schema.
- **Computed:** the value is supplied by the provider or platform; the user does not set it directly as a regular input.
- **Optional and Computed:** the user may supply a value; if omitted, the provider can select or read an appropriate value.

Schema details and change behavior depend on the provider and its version. When unsure which category an attribute belongs to, check the corresponding resource documentation and schema before drawing conclusions from a plan.

## 3. Computed Values Are Not Synonymous with Drift

A computed attribute is a value returned by the provider or platform when creating or reading a resource. Users do not necessarily declare this value in source code.

For example, when creating a virtual machine, a user might declare the image, machine type, and subnet. The platform may assign an ID, private IP address, public IP address, or creation timestamp. These values are read by the provider and saved into state so they can be used as inputs for other resources or displayed as information.

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name = "application-web"
  }
}

output "instance_details" {
  value = {
    instance_id = aws_instance.application.id
    private_ip  = aws_instance.application.private_ip
    public_ip   = aws_instance.application.public_ip
  }
}
~~~

In this example, `ami`, `instance_type`, and `subnet_id` are declared inputs. The ID and IP addresses are values the provider reads from the actual resource. If an IP address is reassigned after a server replacement, the output value may change. This is a status data change that consumers should know about, but it does not automatically mean an operator misconfigured something.

When a plan displays a value as **known after apply**, the tool cannot determine the final value at planning time. This unknown value often appears for attributes produced by another resource or assigned by the platform after the operation completes. It is not evidence of drift.

What needs checking is whether the input attributes are still correct and the proposed actions make sense. Avoid trying to pin a read-only value if the platform is designed to allocate or change that value automatically.

## 4. Attributes That Vary with System Activity

Some attributes can change frequently even when no one edits source code. They reflect operational activity, current capacity, or the output of controllers.

Examples:

- Workload replica counts changing via a Horizontal Pod Autoscaler.
- Desired capacity of an auto scaling group changing per scaling policy.
- Dynamic IP addresses changing when an instance or network interface is recreated.
- Service status transitioning between pending, running, degraded, or healthy.
- Update timestamps, monitoring metrics, and version info recorded by the platform changing over time.
- Node or endpoint lists changing as a cluster scales out, scales in, or replaces nodes.

A volatile attribute can fall into one of three cases:

1. **Observational data only:** the tool reads it to provide information; the team sets no fixed target for it.
2. **Owned by another controller:** an autoscaler or controller is permitted to change the value within an agreed range.
3. **Still managed by IaC:** the team wants to maintain a fixed desired value; external changes are drift to detect or reconcile.

For example, if Terraform manages the desired instance count of an Auto Scaling Group, someone changing `desired_capacity` out of band may be drift. But if operational policy delegates capacity adjustment to an autoscaler, Terraform should not keep pulling the value back to a fixed number. The team needs to clarify who owns that attribute.

## 5. Distinguishing Dynamic Data from Modified Configuration Attributes

Consider a server with a public IP address:

| Attribute | Declaration / Data Source | Is a Change Drift? |
|---|---|---|
| AMI ID | Declared via variable | Out-of-band change may be drift or require a code update if intentional |
| Instance type | Declared in configuration | Out-of-band change is usually drift |
| Subnet ID | Declared or received from another module | Unintended change is usually drift |
| Instance ID | Assigned by platform | New ID after replacement is a lifecycle outcome, not drift by itself |
| Dynamic Public IP | Assigned by platform or network policy | May change normally; verify allocation method and stability needs |
| Running/stopped state | Reflects operational status | May be an operational change; whether it is drift depends on management goals |

For IP addresses, the key question is whether the architecture requires a stable address. If the application needs a fixed endpoint, use a static address, load balancer, or DNS pointing to a stable name. Relying directly on a dynamic IP address and treating every change as an error creates unhelpful alerts.

For service status, if IaC or a configuration tool requires the service to always be running, a stopped state may need remediation. If the team intentionally stops a machine for maintenance and the workflow permits it, the change may be an acceptable temporary state. Management scope must be documented.

## 6. Differences Due to API Defaults and Normalization

Platform APIs can apply default values, normalize strings, sort lists, or return structures differing from input data. Providers can also transform data before writing to state.

Common cases include:

- The user omits an optional field and the platform applies a default.
- The API returns a normalized value, such as uppercase/lowercase or ARN formatting.
- A set of elements is returned in a different order than the input order.
- The provider omits default values or represents empty values in its own way.
- A field can only be read after the resource completes initialization.

These differences can produce visible changes in a plan if the provider does not handle them consistently. Distinguish representational differences from semantic changes. If the same set of rules is returned in a different order, that may not change the actual policy; if an element was actually added or removed, that may be drift.

Do not automatically ignore every difference returned by the API. Check the schema, provider documentation, actual API value, and the post-refresh plan. If the same configuration repeatedly generates meaningless changes, you may need to upgrade the provider, adjust expressions, or file a bug with the provider maintainers.

## 7. Unknown and Non-Converged States

There are times when the tool cannot yet read the final state:

- A resource is in provisioning status.
- The API returns incomplete information immediately after creation.
- The service updates asynchronously and needs time to propagate across regions.
- The provider reads state before the platform finishes the operation.
- An output depends on another resource determined only after apply.

This is a non-converged state or insufficient data, not necessarily drift. If the tool reads too early, the plan may reflect temporary values or missing attributes.

When encountering this case:

1. Check the operational status of the resource on the platform.
2. See whether the API or provider specifies timeouts and retries.
3. Wait for readiness conditions and re-read the state.
4. Re-compare against desired configuration once data stabilizes.
5. Only modify configuration or restore resources after confirming real drift.

Do not run apply repeatedly just to try to make a temporary value disappear. Uncontrolled retries can generate extra operations, overload APIs, or make the situation harder to investigate.

## 8. Reading a Plan to Identify Which Changes Need Handling

A Terraform plan typically combines refreshing state from the platform with comparing configuration and state. A difference can result in an in-place update, replacement, creation, or only a state update depending on attribute type and provider behavior.

When seeing a changed value, determine:

1. Is that attribute configured by the user or computed by the provider/platform?
2. Is it within the scope IaC is responsible for maintaining?
3. Is the new value a natural result of lifecycle, scaling, or operational activity?
4. Did the API normalize or apply a default different from the input?
5. Does the change alter actual behavior or security of the resource?
6. Does the plan propose updating, replacing, or merely recording the new state?

Several cases can be classified as follows:

| Observation in Plan | Initial Interpretation | Next Action |
|---|---|---|
| Computed value changed after resource recreation | May be a new ID or endpoint | Check dependencies and update needed consumers |
| Value shows known after apply | Undetermined at plan time | Evaluate inputs and dependencies; do not treat as drift |
| Configuration attribute modified outside IaC | Likely real drift | Verify change source and decide to restore or update code |
| Attribute controlled by autoscaler changed | Possibly intended operation | Check ownership and contract between IaC and autoscaler |
| Value normalized by API | Possibly a representational difference | Verify actual meaning and provider behavior |
| Status changing during provisioning | Possibly not yet converged | Wait for readiness and re-read |

## 9. Using Refresh-Only to Observe Actual Changes

Terraform has a refresh-only mode to view and record changes that occurred on actual resources into state without asking the tool to modify infrastructure to match configuration. Example:

~~~bash
terraform plan -refresh-only
~~~

This command creates a plan that only updates state according to information read from managed objects. After reviewing the result, refresh-only mode can be applied to record the new state:

~~~bash
terraform apply -refresh-only
~~~

Refresh-only is useful when the team wants to update state after an out-of-band change or identify which values changed on the platform. It does not automatically decide whether the change is valid, nor does it edit source code to reflect new intent.

After refresh-only, the team still needs to decide:

- If the out-of-band change is accepted, does source code need updating so the new desired state is recorded?
- If the change is unauthorized, does a normal plan propose bringing the resource back to the declared configuration?
- If only a computed attribute changed, do consumers need to receive the new output?
- If a volatile value belongs to another controller, do ownership boundaries or `ignore_changes` configurations need adjustment?

Refresh-only does not replace normal plan inspection and is not a mechanism for fixing drift. It is a way to synchronize state information with observations from the target system.

## 10. When to Use `ignore_changes`?

Terraform provides the `ignore_changes` lifecycle meta-argument to ignore certain attributes during update planning. This mechanism can be appropriate when an attribute is managed by another system by design.

For example, an autoscaler outside Terraform adjusts desired capacity:

~~~hcl
resource "aws_autoscaling_group" "application" {
  name                = "application-asg"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

In this example, Terraform still manages attributes such as `min_size`, `max_size`, and subnets; the autoscaler is permitted to adjust `desired_capacity`. The `ignore_changes` configuration expresses the attribute ownership boundary.

Use this approach only when there is a clear agreement on which tool or controller owns that attribute. Ignoring too many fields can prevent IaC from detecting critical security or configuration changes. `ignore_changes` also does not make all differences disappear from state; it adjusts how Terraform plans updates for the specified attributes.

If an attribute is computed-only, you normally do not need `ignore_changes` to hide it. Let the provider read and record that value per its schema.

## 11. Workflow for Classifying and Handling Differences

Use the following workflow when a plan shows an unexplained change:

~~~mermaid
flowchart TD
    A["Plan shows differences"] --> B["Identify attribute and schema"]
    B --> C{"Who owns the attribute?"}
    C -->|"IaC"| D["Compare desired and actual values"]
    C -->|"Provider / platform"| E["Check computed, default, and volatile data"]
    C -->|"Other controller"| F["Check ownership contract and scaling policy"]
    D --> G{"Is difference semantically meaningful?"}
    E --> G
    F --> G
    G -->|"Yes"| H["Verify change source and impact"]
    G -->|"No"| I["Record/refresh or adjust observation"]
    H --> J["Restore, update source code, or coordinate with controller"]
~~~

Execution steps:

1. **Identify the right environment:** verify workspace, backend, account/project, region, and execution identity to avoid reading the wrong resources.
2. **Identify the attribute:** record resource address, changed field, old value, and new value.
3. **Read schema and documentation:** determine whether the field is Required, Optional, Computed, or Optional+Computed; understand update/replace behavior.
4. **Cross-check data source:** check values via the API or platform UI to see if it is dynamic, default, or normalized.
5. **Identify the owner:** is IaC, operations, an autoscaler, or another controller responsible for maintaining that field?
6. **Assess impact:** does the change affect security, connectivity, data, cost, or availability?
7. **Choose how to handle:** restore declared state, update source code for an accepted change, leave it to the controller, or fix representation/provider version.
8. **Re-verify:** run plan after remediation and check that the result reflects intent.

## 12. Example: Autoscaler Changing Machine Counts

Suppose a team declares an Auto Scaling Group with three desired machines. When load increases, the autoscaler increases `desired_capacity` to six. The plan may show a difference between the value in source code and the current value.

Before concluding this is drift, examine the architecture:

- If Terraform is responsible for deciding machine counts, the value six is an out-of-band change and may need to be brought back to three or have the code updated.
- If the autoscaler is delegated the right to adjust counts between min and max, `desired_capacity` is an attribute operated by the controller. Terraform should manage limits and group structure, while the autoscaler manages instantaneous counts.
- If the team wants to change scaling limits, that remains a configuration change managed by IaC and needs review via plan.

This boundary must be clearly documented to prevent Terraform from continuously pulling machine counts back to the old value while the autoscaler scales machines up under load.

## 13. Signs of Real Drift

A difference is likely real drift when:

- A configuration attribute has a clear desired value, but the actual value was changed out of band.
- A security rule, access permission, route, or network configuration was added, modified, or deleted.
- A resource within IaC scope was deleted or replaced manually.
- A value managed by IaC was altered by another controller without an attribute ownership agreement.
- Configuration in the repository no longer reflects an approved change on the target system.

A difference is less likely to be drift needing repair when:

- A read-only attribute changes according to platform-assigned IDs or endpoints.
- A value is unknown until apply finishes.
- Status reflects provisioning progress or temporary health state.
- The API returns a default value or normalized representation with the same meaning.
- Another controller manages the attribute under an agreed contract.

These are guiding indicators, not substitutes for reading schemas and verifying actual state. A field may be computed in one provider yet directly configured in another; a volatile attribute may be observational data in one environment yet a required configuration in another.

## 14. Principles for Reducing False Alerts and Keeping Drift Meaningful

- Classify attributes by value source and ownership before evaluating differences.
- Do not treat computed or known-after-apply values as drift simply because they change or are undetermined.
- Separate desired configuration from volatile operational metrics and status.
- Assign ownership of each attribute to a clear tool or controller.
- Use outputs, stable endpoints, and IDs rather than depending unnecessarily on dynamic data.
- Check APIs, schemas, and provider versions when plans repeatedly produce meaningless differences.
- Use refresh-only to record observations when needed; then decide separately whether to update source code or restore configuration.
- Only use `ignore_changes` for attributes managed by another system by design and with clear documentation.
- Keep alerts for changes that genuinely impact security, data, connectivity, and availability.
- Verify plans after handling in the correct environment and backend.

Distinguishing real drift from computed data and volatile attributes keeps IaC focused on meaningful differences. When teams understand the value source, schema, and ownership of each attribute, they can avoid unnecessary fixes, reduce false alerts, and still promptly detect unintended changes in infrastructure.