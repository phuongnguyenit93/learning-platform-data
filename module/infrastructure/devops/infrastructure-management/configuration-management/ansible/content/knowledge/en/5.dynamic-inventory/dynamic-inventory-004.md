# Authenticating to Dynamic Inventory Sources with Necessary Read-Only Permissions

In infrastructure where virtual machines and containers are frequently created, deleted, or re-addressed, **dynamic inventory** lets Ansible query a data source such as AWS, Azure, Google Cloud, VMware, or a CMDB to obtain the machine list and groups before running a playbook. To do this, the Ansible process needs an identity authorized to access the inventory source's API.

A common mistake is granting the inventory query account full administrative permissions over the entire infrastructure because Ansible will eventually modify servers. These two permission sets serve **two different stages**: API permission to read the resource list, and permission to connect and execute tasks on the selected machines. When only fetching the host list, the inventory query identity should have **least-privilege read-only access**; permissions to modify infrastructure must be granted separately for operations that genuinely require them.

## Learning Objectives

After this lesson, you will be able to:

- Explain why dynamic inventory must authenticate to the source API and distinguish the API identity from SSH or `become` accounts.
- Identify the read operations needed to query hosts, tags, groups, and connection addresses, while removing unrelated create, modify, and delete permissions.
- Choose an appropriate identity delivery method: role/managed identity/workload identity, short-lived tokens, or protected profiles.
- Configure a dynamic inventory example with `amazon.aws.aws_ec2` without placing secret keys in the inventory file.
- Verify the active identity, returned data scope, and authentication or authorization errors before running a playbook.
- Recognize the limits of inventory filters: filtering hosts **is not equivalent** to restricting read permissions at the API layer.

## 1. Which Identities Participate When Using Dynamic Inventory?

Consider a task updating configuration on EC2 instances tagged `Environment=lab`. Before connecting via SSH, the dynamic inventory plugin must call the EC2 API to query the instance list. This is the **resource discovery** step.

```text
Control node / CI runner
  |
  | (1) API identity: read-only role/service identity
  v
AWS EC2 / Azure / CMDB / infrastructure management platform
  |
  | (2) Return metadata: instance ID, IP/DNS, tags, groups...
  v
In-memory inventory built by Ansible
  |
  | (3) hosts: ... and --limit select target host set
  v
Managed nodes
  |
  | (4) Connect via SSH/WinRM using target host account
  | (5) Depending on task, become switches to execution account
  v
Modules/roles run to check or change configuration
```

| Role | What is the identity used for? | Example | Permission scope |
| --- | --- | --- | --- |
| **Inventory query identity** | Reads machine list, addresses, labels, and grouping info from the source API. | IAM role `ansible-inventory-reader` | Only the `List`/`Describe`/`Get` actions actually needed on authorized data sources. |
| **Connection account** | Logs into machines listed in the inventory. | `ansible_user=deploy`, SSH key | Login permissions on target machines. |
| **Task execution account** | Runs modules under a normal or privileged identity. | `become: true`, `become_user: root` | OS-level permissions on target machines. |

An IAM role with only `ec2:DescribeInstances` may be enough for basic discovery, yet it **does not grant SSH or sudo access**. Conversely, an SSH key for the `deploy` account **does not allow** querying the EC2 API without a valid API identity.

A key principle in Ansible security is separating these three permission groups by responsibility. For example, a pipeline can read EC2 using a read-only role, then use an independently controlled target-host authentication mechanism to run the playbook. A job that only inspects inventory does not even need target host connection permissions.

## 2. Designing Least-Privilege Read Permissions for Inventory Sources

*Least privilege* means an identity holds only the permissions required to finish its assigned task, within the appropriate resources, projects, or accounts, and for the required duration. For dynamic inventory, start with these questions:

1. **Which APIs** must the plugin call to find machines and determine state, region, and tags?
2. **Which accounts, subscriptions, projects, regions, or resource groups** need to be queried?
3. Is it strictly necessary to read additional DNS records, configuration management systems, or metadata from other services?
4. **Who** runs the plugin, **from which environment**, and **for how long**?
5. Can the read-only inventory identity be separated from the deployment identity that modifies infrastructure?

### 2.1. Classifying Permissions

| Permission/API type | Example work | Needed for basic inventory queries? |
| --- | --- | --- |
| `List` / `Describe` / `Get` | List instances, read IPs, tags, state. | Usually yes, depending on plugin and source. |
| Reading auxiliary services | Query DNS records, SSM metadata, network details. | Only when enabling features that actually use those sources. |
| `Create` / `Run` / `Update` / `Modify` | Create machines, change tags, or edit cloud resource settings. | **Not** needed for read-only inventory steps. |
| `Delete` / `Terminate` / `Stop` | Delete, stop, or terminate machines. | **Not** needed for read-only inventory steps. |
| Managing IAM/roles or granting access | Create or modify access policies. | **Not** needed for read-only inventory steps. |

**Do not equate "read-only" with "completely harmless."** Read APIs can expose internal IPs, hostnames, labels describing applications, network topology, or sensitive metadata. An account that can read an entire organization may expose more information than necessary even though it cannot create or delete resources.

### 2.2. Scoping Access at the Authorization System

Prefer scoping by account/subscription/project, region, resource group, organization, or IAM/RBAC conditions supported by the provider. Access control **at the API** is what determines which resources an identity can read.

For example, setting `filters: tag:Environment: lab` in plugin configuration only asks inventory to return hosts matching the label. That filter **does not necessarily prevent** the same API identity from issuing another query to view production instances. Therefore, do not treat inventory filters as a substitute for IAM/RBAC.

Some listing APIs, such as many AWS `ec2:Describe*` actions, **do not support resource-level ARN restrictions per instance**. When forced to use `Resource: "*"` for those actions, examine additional controls: account boundaries, region conditions where supported, organization policies, separate identities per environment, and restricting who can use the credentials. A `*` in a read policy does not grant write access, yet it can still allow very broad reading.

### 2.3. Avoiding Overly Broad Permissions Just to "Make It Work"

When a plugin reports `AccessDenied`, do not immediately grant `AdministratorAccess`, `ec2:*`, or equivalent admin permissions. Identify the exact denied API call and compare it against enabled plugin features. If that feature is unnecessary, disable it instead of expanding permissions. If genuinely needed, add **only the missing read action**, verify the target resources, and limit its duration.

Similarly, a provider-managed policy named "ReadOnlyAccess" may grant read permissions to **far more services** than inventory needs. Prefer a custom policy narrowed to the actual APIs and query scope.

## 3. Choosing an Authentication Method Without Exposing Secrets

Inventory plugins typically run on the **control node** or inside an **execution environment/CI runner**. The identity is loaded from that execution environment, not from undiscovered hosts.

| Authentication method | Suitable scenario | What to control |
| --- | --- | --- |
| Role / instance profile / managed identity | Runner or control node running inside the cloud platform. | Attach an exact read-only role; restrict trust policy and usage scope. |
| Workload identity / OIDC / federation | CI/CD receiving temporary credentials per job. | Bind identity to repository, branch, environment, and trusted subjects; use short lifetimes. |
| Local profile | Engineer testing on an authorized workstation. | Restrict read permissions and protect profile; avoid committing credential files to Git. |
| Dedicated CMDB API token | Inventory source is an asset management system or other service. | Pick `inventory:read` scope or equivalent, expiration date, and revocation method. |
| Long-lived API key | Only when the source lacks a better mechanism. | Store in a secret manager, rotate periodically, never put in source code, logs, or CI output. |

**Practical preference order:** prioritize workload/role identities with short-lived, automatically issued credentials; use managed profiles or tokens when integrated identity options are unavailable.

Never put plaintext `access_key`, `secret_key`, `password`, or `token` in an inventory file and commit it alongside playbooks. Ansible Vault can help store encrypted secrets when truly needed, but **not every inventory plugin automatically reads Vault variables for credentials**. Follow the credential mechanism of your plugin and runtime environment; Vault only protects secrets at rest, and once decrypted for use you must still control access and logs.

### Distinguishing Source Authentication from Target Host Authentication

For example, in Ansible:

```ini
# These are host connection variables, NOT cloud API credentials.
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy
```

Meanwhile, the AWS API identity may come from the runner's IAM role or a profile. **`ansible_user` is not used to log into the cloud API**, and the AWS role reading instances does not determine `become_user` when running modules. Clear separation keeps SSH passwords and cloud API tokens out of shared files that might be exposed too broadly.

## 4. Example: Dynamic EC2 Inventory with a Read-Only IAM Role

Suppose an operations team wants to list running EC2 instances tagged `Environment=lab` in region `ap-southeast-1`. The team wants to query inventory and inspect the host set before deploying, but the querying identity must not be able to launch, stop, terminate, or modify instances.

### 4.1. Preparing the Control Node

You need `ansible-core`, the `amazon.aws` collection, and controller-side Python libraries required by the plugin (commonly `boto3`/`botocore`). This collection is not always included when installing `ansible-core` alone.

```bash
# Check Ansible environment and inventory plugin.
ansible --version
ansible-galaxy collection list amazon.aws
ansible-doc -t inventory amazon.aws.aws_ec2
```

If the collection or libraries are missing, install them according to your Ansible version and the plugin's requirements inside a managed environment. Ensure the Python libraries are installed **in the exact environment running the plugin**.

Create `inventory/lab.aws_ec2.yml`:

```yaml
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
filters:
  "tag:Environment": lab
  instance-state-name: running
hostnames:
  - instance-id
compose:
  ansible_host: private_ip_address
strict_permissions: true
```

Explanation of each field:

- `plugin` selects the inventory implementation from the `amazon.aws` collection. The source filename **must end with `aws_ec2.yml` or `aws_ec2.yaml`**, such as `lab.aws_ec2.yml`.
- `regions` limits the region to query for this example. Do not query all regions when managing a specific region.
- `filters` selects running instances tagged `Environment=lab`. This is an inventory data filter, **not an authorization policy**.
- `hostnames` uses the instance ID as the inventory name; `compose` assigns the private IP to `ansible_host` for connections when that private network is routable.
- `strict_permissions: true` keeps permission denials as failures instead of ignoring certain `403` errors. Do not swallow `AccessDenied` errors because that can silently omit hosts without the operator noticing.

There is no access key or secret key in this YAML. The plugin uses the AWS SDK credential search chain or authentication options configured in the control node's environment.

### 4.2. Initial Read-Only Policy Example

An illustrative IAM policy for discovering EC2 instances in a designated region:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadInstancesForInventory",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ec2:DescribeRegions"
      ],
      "Resource": "*"
    }
  ]
}
```

This policy lists only **read actions** and is a **starting point**, not a guaranteed minimal permission set for every plugin version or feature. When enabling features such as querying DNS or metadata from other services, the plugin may require additional read actions. Verify actual requirements, add only necessary permissions, and review when upgrading collections.

**Why `Resource: "*"`?** EC2 `Describe*` actions generally do not support per-instance ARN restrictions. Protect access by placing the role in the right environment account, restricting regions or conditions where supported, and limiting where the role can be assumed. Simply filtering `Environment=lab` in the plugin **will not** restrict the policy above to viewing only `lab`-tagged instances.

Furthermore, if the role inherits additional permissions through other policies, its effective permissions may be **broader** than the example policy. To verify an identity is truly read-only, evaluate its **effective permissions**, including all attached policies, permission boundaries, and relevant organization policies.

### 4.3. Providing Identity to the Query Process

**Option A — Runtime with IAM role:** Attach a read-only role, such as `ansible-inventory-reader`, to the appropriate runner or service identity. Do not embed static keys in the repository. The plugin obtains short-lived credentials through the execution environment's mechanism.

**Option B — Profile on the control node:** If granted a profile `inventory-reader-lab` with read permissions:

```bash
# The AWS CLI command below is optional and requires AWS CLI installed.
aws sts get-caller-identity --profile inventory-reader-lab

# Specify the profile when querying inventory in a single run.
AWS_PROFILE=inventory-reader-lab ansible-inventory -i inventory/lab.aws_ec2.yml --graph
```

The `get-caller-identity` output shows the actual AWS account and identity, helping prevent confusing a production account with lab. If `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, or another session token is already exported in the environment, check which credential source the AWS SDK prioritizes; setting `AWS_PROFILE` alone does not guarantee overriding all existing environment credentials.

Another approach is using a temporary role issued by CI via federation. The critical step is verifying **the intended identity** before reading inventory and never sharing admin credentials for the discovery step.

### 4.4. Confirming Results Without SSH Connections

```bash
AWS_PROFILE=inventory-reader-lab ansible-inventory -i inventory/lab.aws_ec2.yml --graph

AWS_PROFILE=inventory-reader-lab ansible-inventory -i inventory/lab.aws_ec2.yml --list
```

Both commands call the API to query metadata, without **running any playbook against the EC2 instances**. `--list` may print IPs, tags, and sensitive host vars; inspect it in a protected environment and do not paste it verbatim into tickets or public CI logs.

After reviewing returned groups and hosts, you can check:

```bash
AWS_PROFILE=inventory-reader-lab ansible -i inventory/lab.aws_ec2.yml all --list-hosts
```

`--list-hosts` checks logical scope. Only when actually deploying should you run a playbook with appropriate `hosts:` and `--limit`, using separately provisioned **target host connection credentials**.

If you do not have an AWS account or appropriate lab access, you can still read and analyze the example; there is no need to provision new cloud credentials solely to complete this conceptual material.

## 5. Similar Principles for Azure, Google Cloud, and CMDBs

Credential formats vary, but authentication and authorization requirements at the source API remain the same.

| Inventory source | Typical identity | How to restrict permissions |
| --- | --- | --- |
| AWS EC2 | Runtime IAM role, OIDC-assumed role, or local profile | Only needed `Describe`/`List` APIs; appropriate account, region, and trust policy boundaries. |
| Azure | Managed identity, workload identity, or service principal | Read role at the right subscription/resource group; consider custom roles if `Reader` is too broad. |
| Google Cloud | Service account / workload identity | Required Compute API read permissions at the right project/folder; avoid VM modification roles. |
| VMware/vCenter | Dedicated inventory-reading service account | Minimal permissions to view VMs, folders, hosts, and networks on authorized objects. |
| CMDB or internal asset API | Read-only scoped service token | `GET` endpoints/asset-read scopes, appropriate tenant and group filtering; minimize sensitive fields in responses. |

There is no universal role name across platforms. A built-in `Reader` role may cover far more resource types than inventory requires. When selecting built-in roles, compare the APIs the plugin actually calls against what the role grants and its effective scope.

## 6. Verifying Effective Permissions and Inventory Reliability

A verification process should have **three independent layers**:

1. **Authentication:** The inventory process is using the intended identity, account/project/tenant, and credential lifetime; it does not fall back to another admin credential.
2. **Authorization:** The identity holds the required read actions and has no unintended write actions or extra IAM privileges. Inspect effective IAM/RBAC and use a policy simulator or audit tool. Never test by executing an actual resource create or delete command.
3. **Result scope:** The inventory returns only authorized hosts, groups, and metadata; it does not accidentally include production during a lab run. Compare the host count from `ansible-inventory --graph` against the management source.

Successful read access does not prove the inventory is **complete**. It can still miss hosts due to wrong tag filters, mismatched regions, credentials pointing to the wrong account, API throttling, plugin errors, or stale caches.

### Distinguishing Read-Only APIs from Playbook Execution Scope

Suppose an IAM policy grants `ec2:DescribeInstances` on the lab account and the plugin returns three hosts. If the playbook specifies `hosts: all`, all three hosts may be targeted; `--limit env_lab` narrows execution to a real group. However, **read-only API permissions** do not stop someone who holds SSH/sudo access from executing modifying tasks on those selected hosts.

A secure model needs both: read-only inventory access on the right source **and** connection/execution permissions scoped to the right hosts and tasks. Along with this, use `ansible-playbook --list-hosts` and inspect changes before running per deployment procedures.

### Protecting Metadata, Logs, and Cache Data

- Never place passwords, tokens, private keys, or other secrets in cloud **tags** or CMDB attributes that could become host vars.
- Do not dump `ansible-inventory --list` output freely into public logs. Use access controls and secret masking on logs.
- If inventory caching is enabled, set refresh intervals matching infrastructure churn; protect the cache directory/backend since it can store network details and internal metadata.
- Restrict which users or jobs can assume the inventory role; revoke credentials when tasks end, monitor anomalous queries, and rotate long-lived tokens when their use is unavoidable.
- For periodic queries, monitor API quotas and handle pagination/throttling according to plugin capabilities. Avoid silently turning permission errors into an empty inventory.

## 7. Troubleshooting Inventory Source Queries

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| `Unable to parse ... as an inventory source` | Filename does not match pattern, missing collection, invalid YAML, or plugin not enabled. | Confirm `aws_ec2.yml` suffix, `plugin: amazon.aws.aws_ec2`, `ansible-doc -t inventory`, and collection version. |
| `NoCredentialsError` or missing token error | Runner lacks credentials, wrong profile name, or expired credentials. | Check credential sources on the **control node**, attached role, and token expiration. |
| `AccessDenied`, `UnauthorizedOperation`, or `403` | Valid identity but missing required read API or blocked by org policy. | Confirm identity and denied API action; audit effective policies before changing permissions. |
| Empty inventory without API error | Wrong region/account, tag filter mismatches actual values, no running instances, or stale cache. | Use `--graph`/`--list`, compare with management source and filter conditions. |
| Production hosts appear when expecting lab | Pointing to wrong account, missing filter, wrong tags, or multi-env account. | Check `get-caller-identity`, `regions`, `filters`, account boundaries, and `--list-hosts`. |
| Command unexpectedly runs with an admin role | Another credential takes precedence over the intended profile/role. | Inspect AWS SDK config, environment variables, profiles, and actual process identity. |
| Plugin returns hosts but SSH fails | Cloud credentials only read metadata, granting no target host access; unroutable private IP. | Check `ansible_host`, network, SSH/WinRM, `ansible_user`, and keys; separate API errors from host errors. |
| Occasionally missing hosts or slow failures | Cloud API eventual consistency, throttling, pagination/caching, or plugin version. | Inspect query logs, timeouts, rate limits, cloud data, and cache policy. |

To investigate plugin errors, use an appropriate verbosity level on the control node:

```bash
AWS_PROFILE=inventory-reader-lab ansible-inventory -i inventory/lab.aws_ec2.yml --graph -v
```

Increase verbosity only when needed and avoid sharing raw logs if they contain account IDs, infrastructure metadata, or auth details.

## 8. Practice Exercise: Reviewing a Read-Only Permission Design

**Context:** A pipeline fetches lab EC2 inventory before each deployment. The team currently proposes sharing a single role with `ec2:DescribeInstances`, `ec2:RunInstances`, `ec2:TerminateInstances`, and IAM management permissions. Redesign it for read-only inventory.

**Step 1 — Identify requirements:** The pipeline only needs instance ID, private IP, `running` state, and the `Environment` tag. From there, determine the read APIs required for the plugin version, and restrict to the lab region and account.

**Step 2 — Review permissions:** Separate the `inventory-reader-lab` role from the deployment role. Remove create, stop, delete, and IAM management actions from the inventory identity. Check whether other attached policies accidentally broaden the role's access.

**Step 3 — Choose authentication:** Use a temporary role/credentials on the CI runner; for local testing, use a profile with equivalent permissions. Do not store secret keys in `lab.aws_ec2.yml`.

**Step 4 — Verify with read operations:** If you have a lab account and granted permissions, run `aws sts get-caller-identity`, then `ansible-inventory --graph` as in sections 4.3–4.4. Confirm the right account and host set. Never call a write API solely to prove a role lacks write permissions; inspect effective policies or use an appropriate policy evaluation tool.

**Step 5 — Evaluate change scenarios:** If the plugin later needs DNS data to build hostnames, consider adding the corresponding DNS read permissions only after confirming the feature is enabled, the DNS source scope, and metadata sensitivity.

**Expected evidence:** Description of API identity, credential source, and lifetime; list of granted read permissions; allowed regions/accounts; host-count check results; and rationale for removing write APIs. In environments with permission change governance, policy approval records should also be retained.

## 9. Knowledge Self-Check

1. Why can an EC2 read-only IAM role still serve Ansible in a playbook that ultimately configures Linux machines?
2. Does declaring `filters: tag:Environment: lab` make the API identity only able to see lab hosts?
3. Why might `Resource: "*"` appear in a policy containing only `ec2:DescribeInstances`, and what additional controls are needed?
4. If `ansible-inventory --graph` reports `AccessDenied`, why should you not immediately grant `AdministratorAccess`?
5. Why can `ansible-inventory --list` expose sensitive information even when using only read APIs?
6. If inventory querying succeeds but `ansible.builtin.ping` reports an SSH error, which credential group should you investigate first?
7. Is a role with an attached policy containing only `DescribeInstances` guaranteed to be read-only if other policies exist?

**Suggested answers:** (1) Read APIs only perform discovery, while connection and execution use separate identities/permissions; (2) no, it is a result filter; (3) because many EC2 Describe actions lack per-instance permissions, so you must scope accounts/regions and control who can use the role; (4) identify the missing API and grant only the required read permission; (5) metadata can contain hostnames, IPs, tags, and sensitive host vars; (6) SSH/WinRM and target host accounts; (7) no, you must check all effective permissions.

## References

- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html)
- [Ansible — `amazon.aws.aws_ec2` inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html)
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html)
- [AWS — Identity-based policies for Amazon EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-policies-for-amazon-ec2.html)
- [AWS — Actions, resources, and condition keys for Amazon EC2](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ec2.html)
