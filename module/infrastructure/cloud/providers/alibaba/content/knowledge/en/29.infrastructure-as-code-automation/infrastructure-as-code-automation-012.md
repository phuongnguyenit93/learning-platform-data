# Cleaning Up Sandbox Environments by Tag and Checking Dependencies

## 1. Why Is Sandbox Cleanup an Infrastructure Problem?

In the **CLOUD_PROVIDERS_ALIBABA** module, learners use Alibaba Cloud accounts, RAM, VPC, ECS, OSS, RDS, containers, serverless, and event services to build applications. Hands-on labs and CI/CD pipelines can spin up dozens of ephemeral resources for just hours or days: ECS instances, disks, EIPs, NAT Gateways, load balancers, ACK clusters, RDS instances, OSS buckets, logs, snapshots, and networking. Left forgotten, those resources keep generating charges long after the app stops running.

**Tag-based sandbox cleanup** is the process of finding resources verified to belong to a test batch, analyzing dependencies, identifying data that must be retained, and deleting or releasing assets via an auditable plan. Tags help locate and classify resources, yet **tags alone never prove a resource is safe to delete**. Shared VPCs, valuable backups, buckets holding retained data, or untagged child resources can easily cause an unsafe cleanup scope.

This lesson belongs to the **IaC and Automation** chapter, with the following objectives:

- Design a **tag contract** for temporary environments, distinguishing batch-owned resources from shared infrastructure.
- Inventory resources across **account, region, resource type, and resource ID** using Resource Center, the Tag API, and per-service APIs.
- Build a **dependency graph** to determine teardown order and identify resources that must stay intact.
- Implement **dry-run planning, frozen manifests, plan approval, and pre-delete revalidation**.
- Execute controlled teardown across ECS, ACK, OSS, RDS, VPC/vSwitch, NAT, EIP, load balancers, and lingering assets.
- Verify post-cleanup resources and billing, handling partial deletions or residual charges.

Throughout this lesson, all account names, regions, tags, and resource IDs are **hypothetical examples**. Never run deletions using example lists against real accounts.

## 2. Defining Scope: Which Resources Truly Belong to the Test Batch?

### 2.1. Tags Must Express Purpose and Lifecycle

Suppose a development team creates an ephemeral test environment for a Java/Spring Boot branch. Each spin-up carries a unique **environment ID**, such as `pr-248-20261129`. A clear tag contract might look like:

| Tag | Example value | Cleanup meaning |
| --- | --- | --- |
| `environment` | `sandbox` | Marks ephemeral environment, distinct from `production` |
| `cleanup-batch` | `pr-248-20261129` | **Unique** identifier for that provisioning batch |
| `owner` | `team-platform` | Team responsible for confirming whether assets remain needed |
| `managed-by` | `terraform`, `ros`, `manual` | Identifies which system owns lifecycle management |
| `expires-at` | `2026-12-01T12:00:00Z` | Earliest timestamp eligible for cleanup; parse strictly in UTC |
| `data-class` | `synthetic` | Distinguishes synthetic test data from data subject to retention |
| `cleanup-policy` | `review-required` | Documents agreed handling; never grants deletion authority by itself |
| `protect` | `true` | Blocks automated deletion even if every other tag matches |

This convention is **team-defined**, not a default Alibaba Cloud system tag set. Tag keys and values are **case-sensitive** strings (e.g., `Sandbox` differs from `sandbox`). Because tags can be altered or removed, combine them with RAM controls, tag policies, auditing, and owner verification.

Never select cleanup targets using overly broad filters like **`environment=sandbox` alone** or “name contains test.” Selection must simultaneously enforce **allowed account, allowed region, exact `cleanup-batch`, owner, expiration timestamp, and protection status**.

### 2.2. Distinguishing Ownership Scope from Dependencies

Ephemeral environments frequently attach to shared infrastructure:

| Resource | Owned by test batch? | Handling |
| --- | --- | --- |
| ECS created specifically for `pr-248` | Yes, once ID/account/tags are verified | Deletion candidate after checking disks, snapshots, EIPs, and dependencies |
| RDS with synthetic data created for batch | Yes, yet holds data | Check backups, replicas, retention, and confirm data is disposable |
| OSS bucket holding test files | Possibly | Check versioning, multipart uploads, WORM, and out-of-scope data |
| Shared lab VPC | No | **Retain**, even if ECS instances inside carry batch tags |
| Dedicated vSwitch inside shared VPC | Possibly | Delete only after proving zero ENIs, ECS, RDS, NAT, or external refs remain |
| EIP purchased solely for batch | Possibly | Check NAT/ALB/ECS bindings and disassociate before releasing |
| RAM role shared across pipelines | No | Never delete merely because one pipeline tagged it |
| Logstores, snapshots, backups kept for triage | Possibly created by batch, yet needed | Mark `protect=true` or move under retained plan with owner/retention |

**Ownership principle:** a batch resource **depending on** shared infrastructure never grants permission to delete that shared dependency—deleting an ECS inside a shared VPC never authorizes deleting the VPC. Conversely, a batch-owned resource referenced by an out-of-scope consumer must halt cleanup for investigation.

### 2.3. Minimum Criteria for a Cleanup Candidate

A resource enters the **candidate manifest**—not a deletion command—only when all of these hold:

1. `accountId` matches the allowlist and `regionId` falls within approved regions.
2. `cleanup-batch` matches the exact test batch and `environment` belongs to eligible sandbox tiers.
3. `owner` confirms the resource is no longer needed, and `expires-at` has passed when parsed in UTC.
4. No `protect=true`, legal hold, retention lock, production alert, or equivalent block exists.
5. **Who created it, who uses it, who references it**, and how to recover if needed are all known.
6. Potential cascading service effects have been reviewed per service.

Missing tags, incomplete metadata, or conflicting signals must mark the item **`REVIEW`/`BLOCKED`**, never eligible for deletion by default.

## 3. Inventorying Resources on Alibaba Cloud

### 3.1. Verifying Identity and Target Region

Before querying or modifying resources, confirm your CLI profile targets an authorized account:

~~~bash
# Read-only illustrative commands. Replace profile with your assigned profile.
aliyun configure list
aliyun configure get --profile lab-readonly profile mode region
aliyun sts get-caller-identity --profile lab-readonly
~~~

Cross-check **AccountId and Arn/role** from STS against your team's account inventory. Never trust a profile name like `lab-readonly` alone as proof of permissions. Repeat identity checks for every **credential path** when operating across multiple regions or accounts.

### 3.2. What Resource Center and the Tag API Provide

**Resource Center** lets you search across products and regions, filtering by **tags, region, resource type, resource group, and resource ID**, and export CSVs for inspection. Per current documentation, Resource Center **does not directly release or delete resources**—deletions happen inside the respective product or through the owning IaC tool.

For automation:

- **Resource Center `SearchResources`:** queries resources accessible in the current account, filtering by `Tag`, `RegionId`, `ResourceType`, and other conditions. Its `Tag` filter accepts **JSON strings** such as `{"key":"cleanup-batch","value":"pr-248-20261129"}` with `MatchType=Contains` per API spec. Results paginate via `NextToken` and default to at most **20 records** unless `MaxResults` is raised.
- **Tag API `ListTagResources`:** queries tagged resources across supported services with pagination, requiring region per resource type and often iteration across regions and types.
- **Per-service APIs:** `DescribeInstances` (ECS) plus RDS, OSS, VPC, ACK, and Load Balancer APIs retrieve live statuses and **actual dependencies**, catching child assets missed by centralized search.

Resource Center and the Tag API **see only permitted scopes and supported resource types**. Never conclude an empty result means zero resources remain. Check account/region, RAM policies, pagination, type coverage, and billing records.

### 3.3. Read-Only Query Example and Evidence Capture

Example querying ECS in one region (newer CLI plugins may rename parameters—check `--help` for your installed build):

~~~bash
# Inspect syntax without touching cloud resources.
aliyun ecs DescribeInstances --help

# Fetch ECS list via traditional OpenAPI syntax.
aliyun ecs DescribeInstances \
  --RegionId cn-hangzhou \
  --profile lab-readonly
~~~

Inventory scripts can call `SearchResources` via official SDK/APIs while exhausting pagination. For every discovered resource, record at minimum:

~~~json
{
  "inventoryVersion": 1,
  "batchId": "pr-248-20261129",
  "observedAt": "2026-12-02T09:00:00Z",
  "accountId": "1111222233334444",
  "regionId": "cn-hangzhou",
  "resourceType": "ALIYUN::ECS::Instance",
  "resourceId": "i-example-a",
  "resourceGroupId": "rg-example",
  "tags": {
    "environment": "sandbox",
    "cleanup-batch": "pr-248-20261129",
    "owner": "team-platform",
    "expires-at": "2026-12-01T12:00:00Z"
  },
  "lifecycleOwner": "terraform",
  "dependencies": ["vsw-shared-1", "sg-sandbox-1"],
  "externalDependents": [],
  "billingModel": "pay-as-you-go",
  "backupDecision": "review-required",
  "candidateDecision": "REVIEW"
}
~~~

All IDs here are **illustrative placeholders**. Inventories must record an **observation timestamp**, as dependencies can shift after scanning. Retain raw query metadata, method used, page counts, and processed `NextToken` values to audit completeness.

### 3.4. Commonly Missed Layers

- **Untagged assets:** node-created cloud disks, ENIs, IPs, endpoints, snapshots, backups, logs, and resource types without tag support.
- **Multiple regions/accounts:** Resource Center in one account may not expose cross-account views, and IAM policies can restrict visibility.
- **Auto-spawned child resources:** ACK creates nodes, load balancers, and storage; Auto Scaling spawns ECS; ROS/Terraform track resources in state/templates.
- **Resources still billed after compute stops:** EIPs, disks, snapshots, NATs, ALB/CLBs, OSS storage, RDS backups, log retention.
- **Global resources:** IAM/RAM, DNS, or components that should never be scoped for deletion by a single-region heuristic.

Inventories must merge **resource listings + dependency graphs + billing reports**, never relying on a single tag query.

## 4. Dependency Graph: Knowing What to Delete First

### 4.1. Dependency Direction

Resource **A depends on B** when A requires B to exist or function: ECS uses a vSwitch, an ACK Service creates a Load Balancer, or a NAT Gateway binds an EIP. To remove both A and B, normally **delete/detach A before B** while checking for any **out-of-scope references** pointing at B.

~~~mermaid
flowchart TB
  DNS["External DNS / consumer<br/>(if present: out of scope)"]
  SVC["Kubernetes Ingress/Service"]
  LB["Lab ALB / CLB"]
  ACK["ACK cluster & node pool"]
  ECS["Test ECS / ECI"]
  RDS["Test RDS"]
  NAT["Test NAT Gateway"]
  EIP["NAT's EIP"]
  DISK["Cloud disk / PV"]
  VSW["Lab vSwitch"]
  VPC["Lab VPC or shared VPC"]
  DNS -.->|"may reference"| LB
  SVC -->|"requires"| LB
  SVC -->|"runs on"| ACK
  ECS -->|"attaches"| DISK
  LB -->|"uses"| VSW
  ECS -->|"uses"| VSW
  RDS -->|"uses"| VSW
  NAT -->|"uses"| VSW
  NAT -->|"binds"| EIP
  VSW -->|"belongs to"| VPC
~~~

This diagram illustrates **operational/resource relationships** for planning. How ACK creates and manages ALBs, PVs, or nodes varies by add-on and configuration; verify actual bindings in your account. If external DNS or consumers still point to a load balancer, **never delete that load balancer merely because its tags match**.

### 4.2. Per-Service Dependency Checklist

| Resource to delete | What to verify beforehand | Risk of deleting prematurely |
| --- | --- | --- |
| ECS instance | Data/system disks, `release-with-instance`, ENIs, EIPs, snapshots, images, Auto Scaling, SSH keys, local disk data | Data loss; standalone disks/snapshots/EIPs keep billing |
| ACK cluster | Workloads/Services/Ingresses, node pools, subscription ECS, PV/PVCs, disks, ALB/CLBs, NATs, vSwitches, SGs, logs, ROS stacks | Cluster gone while storage/LB/nodes remain, or deleting nodes serving other workloads |
| OSS bucket | Current objects, prior versions, delete markers, incomplete multipart uploads, lifecycle, replication, WORM/retention, data ownership | Deletion blocked, or irreversible data loss |
| RDS instance | Primary/read replicas, backups, recycle bin, app endpoints, post-release backup retention, recovery needs | Data loss; retained backups incur fees; replicas impacted |
| ALB/CLB | Listeners, backend servers, K8s Services, DNS, active clients | Breaks live traffic |
| NAT Gateway / EIP | SNAT/DNAT rules, EIP bindings, routes, shared egress | Cuts Internet egress for out-of-scope resources |
| vSwitch / VPC | ENIs, ECS, RDS, NAT, LBs, route tables, network ACLs, CEN/peering, shared ownership | Deletion blocked or disrupts other environments |
| Security Group | Attached ECS/ENIs, cross-SG rule references | Dependency failures or broken protections |
| RAM role / secret / KMS key | Workloads, backups, encrypted data, other pipelines | Loses decryption keys or breaks unrelated systems |
| ROS stack / Terraform state | Stack ID, template state, `DeletionPolicy`, `RetainResources`, externally managed assets | IaC state drift, orphaned resources, or accidental deletion of retained items |

For **ECS**, Alibaba Cloud docs confirm releasing an instance can delete **local disks, system disks, and data disks marked delete-with-instance**, while **detached disks, EIPs, and remaining snapshots** continue incurring charges. For **ACK**, deleting a cluster may clean up some nodes while leaving subscription nodes, storage volumes, and network components intact. For **RDS**, post-release backup retention can continue billing. Always verify product and billing behavior before finalizing a plan.

### 4.3. Precedence Rules and Shared Components

Model **dependent → dependency** as directed graph edges. When deleting both, process **dependents before dependencies**. Topological order alone is **not enough**, however: also verify no **out-of-scope consumer** depends on that candidate.

Example:

~~~text
Verified candidates: {ECS-test, ENI-test, vSwitch-test}
Edges: ECS-test -> ENI-test -> vSwitch-test
External reference: RDS-shared -> vSwitch-test

Conclusion:
  ECS-test may be scheduled after backup/checks.
  ENI-test can be checked/detached after ECS-test.
  vSwitch-test must be BLOCKED: RDS-shared still depends on it.
~~~

Whenever relationships are unclear or scans are incomplete, mark **`UNKNOWN`/`BLOCKED`** and escalate to the owner. Never pass `force` flags to bypass dependency checks without understanding the blast radius.

## 5. Dry-Run Planning and Approval Before Deletion

### 5.1. Two-Phase Workflow

**Phase 1 — Plan (Read-Only):**

1. Verify STS identity, account allowlist, and region allowlist.
2. Gather tag-based inventory combined with per-service APIs to catch child and untagged resources.
3. Verify expiration, ownership, data/backups, `protect` flags, and billing models.
4. Analyze the dependency graph, flag external consumers, and reject cycles or incomplete data.
5. Produce an **immutable plan manifest**: resource ID, region, type, intended action, risk level, prerequisites, owner, status, and checksum/hash.
6. Route the plan to owners and authorized approvers; require independent sign-off for high-risk items.

**Phase 2 — Apply (Authorized Only):**

1. Load the exact **approved plan**, verifying hash, item count, and approval window expiration.
2. Revalidate every resource ID, AccountId, ARN/role, tag, protection flag, backup, and dependency **immediately before acting** to prevent drift/race conditions.
3. Execute only allowlisted actions; abort if new resources appear, tags changed, external consumers attached, or state mismatched.
4. Poll API/console until terminal completion, re-query state, and record results before proceeding down the dependency graph.
5. Reconcile post-cleanup inventory and billing, tracking any **`RETAINED`/`PENDING`/manual** items.

**Dry-run in this lesson** means the script **never calls delete APIs**. It only emits a plan; a custom `--dry-run` flag in your script does not prove the underlying cloud API supports native `DryRun` checks. Do not confuse the two.

### 5.2. Per-Resource Plan States

| State | Meaning | Decision |
| --- | --- | --- |
| `DISCOVERED` | Found, not yet analyzed | Do not delete |
| `REVIEW` | Awaiting owner, data, or quota confirmation | Do not delete |
| `BLOCKED` | External consumer, retention/protect flag, or unclear dependency | Do not delete |
| `READY` | Technically and policy-eligible for inclusion in plan | Awaiting approval |
| `APPROVED` | Resource ID and action approved inside frozen plan | Revalidate before delete |
| `DELETING` | API called; polling for terminal status | Do not re-send duplicate deletes |
| `DELETED` | API/console confirms gone within inspected scope | Continue billing/dependency checks |
| `RETAINED` | Intentionally kept with named owner and review date | Monitor cost and ownership |
| `FAILED` | Deletion failed or status uncertain | Halt dependent branch and investigate |

A resource marked `READY` or carrying an expired tag **is never automatically `APPROVED`**. This prevents automation from wiping resources due to a misapplied tag.

### 5.3. Sample Plan Manifest

~~~json
{
  "planId": "cleanup-pr-248-v1",
  "accountId": "1111222233334444",
  "regionAllowlist": ["cn-hangzhou"],
  "batchId": "pr-248-20261129",
  "generatedAt": "2026-12-02T09:05:00Z",
  "approval": {
    "status": "PENDING",
    "owner": "team-platform",
    "approvedBy": null,
    "planSha256": null
  },
  "actions": [
    {
      "resourceId": "i-example-a",
      "type": "ECS::Instance",
      "action": "RELEASE",
      "state": "REVIEW",
      "reason": "Verify attached disks and snapshots"
    },
    {
      "resourceId": "vpc-shared-example",
      "type": "VPC::VPC",
      "action": "RETAIN",
      "state": "BLOCKED",
      "reason": "VPC shared with another environment"
    }
  ]
}
~~~

Compute the hash over a canonical serialization of the frozen plan; never forge `approvedBy` to “rubber-stamp” a plan. Any change to the resource list, ordering, or parameters requires generating a **new plan** and re-approving it.

## 6. Python Example: Dependency-Checked Cleanup Planning

This **local practice script processes only a local JSON manifest**, never connects to Alibaba Cloud, and **deletes zero resources**. Its goal is demonstrating candidate selection, external-consumer blocking, and topological teardown ordering.

Suppose an inventory file was gathered via read-only APIs and verified by reviewers to include all relationships:

~~~json
{
  "scope": {
    "accountId": "1111222233334444",
    "regionId": "cn-hangzhou",
    "batchId": "pr-248-20261129",
    "nowUtc": "2026-12-02T09:00:00+00:00"
  },
  "resources": [
    {
      "id": "i-test-a",
      "accountId": "1111222233334444",
      "regionId": "cn-hangzhou",
      "tags": {
        "environment": "sandbox",
        "cleanup-batch": "pr-248-20261129",
        "owner": "team-platform",
        "expires-at": "2026-12-01T12:00:00+00:00"
      },
      "dependencies": ["vsw-test-a"],
      "reviewed": true
    },
    {
      "id": "vsw-test-a",
      "accountId": "1111222233334444",
      "regionId": "cn-hangzhou",
      "tags": {
        "environment": "sandbox",
        "cleanup-batch": "pr-248-20261129",
        "owner": "team-platform",
        "expires-at": "2026-12-01T12:00:00+00:00"
      },
      "dependencies": ["vpc-shared-a"],
      "reviewed": true
    },
    {
      "id": "vpc-shared-a",
      "accountId": "1111222233334444",
      "regionId": "cn-hangzhou",
      "tags": {"environment": "shared", "protect": "true"},
      "dependencies": [],
      "reviewed": true
    }
  ]
}
~~~

Note: `dependencies` lists which resources this resource **uses**; these links must be fetched from service APIs/consoles and verified completely rather than guessed from names or tags. Because `vpc-shared-a` falls outside the candidate set, both `i-test-a` and `vsw-test-a` are planned while the shared VPC is excluded.

The script reads JSON from stdin and either prints a plan or rejects it:

~~~python
import json
import sys
from datetime import datetime, timezone
from collections import defaultdict, deque


def parse_time(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return dt.astimezone(timezone.utc)


def candidate(resource, scope):
    tags = resource.get("tags", {})
    required = (
        resource.get("accountId") == scope["accountId"]
        and resource.get("regionId") == scope["regionId"]
        and tags.get("environment") == "sandbox"
        and tags.get("cleanup-batch") == scope["batchId"]
        and bool(tags.get("owner"))
        and tags.get("protect") != "true"
        and resource.get("reviewed") is True
    )
    if not required or not tags.get("expires-at"):
        return False
    return parse_time(tags["expires-at"]) <= parse_time(scope["nowUtc"])


def plan(document):
    scope = document["scope"]
    rows = document["resources"]
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate resource ID")

    by_id = {r["id"]: r for r in rows}
    selected = {r["id"] for r in rows if candidate(r, scope)}

    # Insufficient evidence if any reference points outside the inventory.
    for r in rows:
        for dependency_id in r.get("dependencies", []):
            if dependency_id not in by_id:
                raise ValueError(
                    "Missing dependency in inventory: " + dependency_id
                )

    # A non-selected resource depending on a candidate
    # means the candidate has an external dependent and must be blocked.
    blocked = []
    for r in rows:
        if r["id"] not in selected:
            for dependency_id in r.get("dependencies", []):
                if dependency_id in selected:
                    blocked.append((dependency_id, r["id"]))
    if blocked:
        raise ValueError("Candidate used outside scope: " + str(blocked))

    # Edge A -> B: A depends on B, so process A before B.
    next_ids = defaultdict(list)
    indegree = {rid: 0 for rid in selected}
    for rid in selected:
        for dependency_id in by_id[rid].get("dependencies", []):
            if dependency_id in selected:
                next_ids[rid].append(dependency_id)
                indegree[dependency_id] += 1

    queue = deque(sorted(rid for rid, deg in indegree.items() if deg == 0))
    order = []
    while queue:
        rid = queue.popleft()
        order.append(rid)
        for dependency_id in sorted(next_ids[rid]):
            indegree[dependency_id] -= 1
            if indegree[dependency_id] == 0:
                queue.append(dependency_id)

    if len(order) != len(selected):
        raise ValueError("Dependency cycle detected; manual review required")

    return {
        "mode": "PLAN_ONLY",
        "candidateIds": sorted(selected),
        "proposedOrder": order,
        "excludedIds": sorted(set(ids) - selected),
        "requiresManualApproval": True
    }


if __name__ == "__main__":
    inventory = json.load(sys.stdin)
    print(json.dumps(plan(inventory), ensure_ascii=False, indent=2))
~~~

Sample output:

~~~json
{
  "mode": "PLAN_ONLY",
  "candidateIds": ["i-test-a", "vsw-test-a"],
  "proposedOrder": ["i-test-a", "vsw-test-a"],
  "excludedIds": ["vpc-shared-a"],
  "requiresManualApproval": true
}
~~~

**Limitations of this example:** the code assumes the input `inventory` already captures **every relevant consumer and dependency**. It neither discovers unlisted cloud assets, queries live cloud states, handles full service-specific rules, nor performs deletions. In production, verify API coverage, owners, locks/retention, live status, and dependencies before advancing `PLAN_ONLY` to a separate, approval-gated apply workflow.

## 7. Teardown Procedure by Service Category

No single deletion sequence fits every architecture. Derive order from the **actual dependency graph** and whichever tool owns resource lifecycles. Reference sequence:

1. **Shut off creation sources:** disable or lock pipelines, Auto Scaling, or scheduled jobs that recreate resources; close test DNS/traffic after checking consumers.
2. **Handle workloads and data:** stop test workloads and verify needed data, snapshots/backups, and active endpoints.
3. **Delete application/cluster layers:** remove Ingress/Service/ACK/Function Compute/triggers per owner and managing tool, checking which child items the cloud keeps vs. deletes.
4. **Delete compute and standalone services:** release ECS/ECI, ALB/CLB, RDS, and eligible OSS buckets; wait for terminal states.
5. **Tear down networking:** detach EIPs, delete NATs, ENIs, Security Groups, vSwitches, and finally the VPC only if the **entire VPC** belongs to the test batch.
6. **Post-check:** inspect lingering disks, snapshots, logs, backups, DNS, roles, subscriptions, ongoing charges, and retained data.

### 7.1. ECS: Release Has Cascading Effects

Before releasing an ECS instance, check exactly **which disks release with the instance** and which disks, snapshots, or EIPs remain behind. On pay-as-you-go ECS, **release protection** blocks manual release; never disable protection automatically to force deletion—coordinate with owners and approvers first.

- **System and local disks:** can be wiped on release; take images or backups if needed.
- **Data disks:** check `DeleteWithInstance` / release-with-instance flags; standalone data disks survive and continue billing.
- **EIPs:** depending on binding type, may remain unassociated and continue incurring idle fees until released explicitly.
- **Snapshots:** live independently of the instance and incur storage charges.
- **Auto Scaling:** unless scaling policies/groups are stopped first, Auto Scaling immediately launches replacement instances.

Never count remaining ECS instances alone to conclude an environment costs zero.

### 7.2. ACK and Kubernetes-Provisioned Components

ACK clusters link to ECS nodes, ECI/ACS, NATs, VPC/vSwitches, Security Groups, ALB/CLBs, and persistent volumes. When deleting a cluster, the ACK console lists which associated resources will be deleted vs. retained. Node release depends on node pool type and billing model; **subscription nodes and storage volumes** frequently require manual follow-up.

Inspect:

- Running Deployments, StatefulSets, Jobs/CronJobs, Ingresses, and Services.
- PV/PVCs, disks, snapshots, and `StorageClass` reclaim policies (`Delete` vs. `Retain` behave differently).
- Load balancers provisioned by Kubernetes Services; after deleting a Service, confirm the LB itself was cleaned up.
- Node pools, subscription ECS, EIPs, NATs, and shared networks.
- Any lingering resources in **ACK-managed ROS stacks** if present.

**Never assume deleting an ACK cluster deletes every associated resource.** Verify leftovers in service consoles/APIs and billing dashboards.

### 7.3. RDS: Protecting Data Before Release

Before deleting RDS, confirm the database holds synthetic data or that the owner approved data loss. Check replicas, active connections, and backup policies beforehand. For **RDS for MySQL**, certain instance types move into the **Recycle Bin** upon release; recoverability depends on instance type and product terms, so never treat the Recycle Bin as a guaranteed backup.

For cloud-disk RDS for MySQL instances purchased on or after **2024-02-01**, current docs note post-release backup retention may default to retaining **the latest backup**, which can incur charges after any free grace period. Never delete backups merely to save money if recovery requirements remain; handle backup disposal under a separately approved plan.

### 7.4. OSS: Non-Empty Buckets and Retention Locks

An OSS bucket can hold current objects, **prior versions**, **delete markers**, incomplete multipart uploads, and objects locked by **WORM/retention policies**. In versioned buckets, calling `DeleteObject` without a `VersionId` inserts only a delete marker—**prior versions remain stored**.

Before deleting a bucket:

1. Confirm the bucket contains zero data belonging to other tenants or jobs; object prefixes are not strict ownership boundaries.
2. Check versioning, lifecycle rules, multipart uploads, replication, logging, retention locks, and legal holds.
3. If data deletion is genuinely approved, purge **every layer—versions, delete markers, and multipart parts** per OSS docs; a single pass will not empty a versioned bucket.
4. Under active WORM retention, **never attempt to bypass policies**; retain the bucket and schedule review after expiration.
5. Confirm the bucket is fully gone and no storage fees remain.

### 7.5. NAT, EIP, vSwitch, and VPC

Alibaba Cloud enforces dependency checks when deleting **vSwitches and VPCs**. Before deleting a vSwitch, verify it is unshared, empty of resources, and detached from custom route tables/network ACLs. Before deleting a VPC, clear all internal resources and detach interconnections such as **CEN**.

Example order when the entire network belongs to the lab: **delete workloads/ENIs → remove SNAT/DNAT and service bindings → release NAT Gateway/EIP → delete vSwitch → delete VPC**, adjusted for actual attachments. When the VPC is shared, remove only verified batch vSwitches/resources and **keep the VPC intact**.

## 8. When Resources Are Managed by ROS or Terraform

If the environment was provisioned via **Resource Orchestration Service (ROS)** or **Terraform**, clean up through **that originating IaC tool** so state/templates do not go out of sync with cloud deletions made via CLI.

### 8.1. With ROS Stacks

ROS supports deleting stacks while choosing **Retain Resources** or **Release Resources**, and each resource's `DeletionPolicy` also governs preservation during removals. Verify the stack is not mid-create/update, inspect live resources, confirm what must be retained, and then invoke deletion.

| Scenario | Handling |
| --- | --- |
| Stack holds only ephemeral batch resources with no external consumers | Review `DeleteStack` and the release list |
| Stack contains a DB to retain | Configure/select retain for the DB; verify state and ongoing ownership |
| Stack includes shared VPC/role | Prevent stack from deleting shared dependencies; audit policies and links first |
| Partial stack deletion failure | Read errors and stack events, wait for terminal state, plan cleanup for orphans |

### 8.2. With Terraform

Confirm the exact **workspace, state backend, provider/account/region, module, and resource addresses** before running `plan -destroy` or `destroy`. Never run `destroy` from an unfamiliar directory merely because one resource carries a cleanup tag.

Suggested steps:

1. Select the exact state/workspace for `cleanup-batch` with valid state locking, account, and region.
2. Generate a destroy plan and match every listed resource ID against your inventory, tags, and dependency graph.
3. Identify any shared resources to keep; adjust modules/state via approved procedures before applying.
4. Approve the plan only when zero out-of-scope resources appear and backups/rollbacks are verified.
5. Post-apply, inspect both state and live cloud consoles, tracking down manual or unmanaged orphans.

Matching tags alone do not authorize Terraform to destroy a resource; ownership rests on **state/resource addresses** and organizational policies.

## 9. Post-Check: Are Resources and Costs Truly Gone?

Confirming cleanup requires **evidence**, not merely an HTTP `200` from a delete API. A resource may still sit in `Deleting`, OSS object versions may linger, or an RDS backup may be intentionally retained.

| Post-check layer | Question | Evidence |
| --- | --- | --- |
| Identity | Deleted under the right account/role/region? | STS `AccountId`/`Arn`, audited requests |
| Core resources | Did ECS/ACK/RDS/OSS reach terminal deleted state? | Service API/console, IDs, timestamps |
| Dependencies | Are ENIs, NAT/EIPs, vSwitches, ALB/CLBs, PVs, or disks left? | Second-pass inventory, updated dependency graph |
| Retained items | Do kept backups/snapshots/logs have owners and review dates? | `RETAINED` records with reasons and cost estimates |
| IaC | Do ROS stacks/Terraform states reflect reality? | Stack events / clean state plan, zero unowned drift |
| Audit | Are plan author, approver, commands, and results logged? | ActionTrail events, redacted pipeline logs |
| Billing | Once billing metrics update, do any charges persist? | Billing/cost reports by account, tag, service |

**Dashboard charges do not always drop instantaneously.** Some products bill in cycles, reports lag, and retained backups, snapshots, or subscriptions keep accruing fees. If unexplained charges remain after billing updates, trace invoices by service and resource ID—never delete unapproved assets impulsively.

### 9.1. Handling Incomplete Cleanup

Suppose ECS instances were deleted, yet NAT/VPC deletion failed:

1. Halt the network teardown branch; record error codes, resource IDs, and timestamps.
2. Re-query NAT/SNAT/DNAT, EIPs, ENIs, routes, vSwitches, and external consumers.
3. If an external consumer is discovered, **preserve the shared component** and notify its owner—never “force” VPC removal just to finish a script.
4. For verified in-scope orphans, build an incremental plan, verify backups/dependencies, and request approval.
5. Re-run inventory and update the final report (`DELETED` / `RETAINED` / `FAILED` with owners and follow-up dates).

Make cleanup **idempotent**: re-running inventory/planning phases deletes nothing, while the apply phase checks live resource state before every call. Treat `NotFound` as “done” only after verifying account, region, resource ID, and zero lingering sub-resources—never treat every `NotFound` blindly as success.

## 10. Controlled Automated Cleanup

### 10.1. Proposed Pipeline Architecture

~~~mermaid
flowchart TB
  S["Scheduler / periodic pipeline"]
  I["Inventory by account/region/tag"]
  V["Revalidate ownership, TTL,<br/>backups, dependencies, and billing"]
  P["Generate dry-run plan + hash"]
  A{"Owner / approver confirmed?"}
  C["Apply allowlisted actions<br/>using separate role"]
  R["Re-inventory + audit + billing"]
  B["BLOCKED / REVIEW<br/>routed to triage queue"]
  S --> I --> V --> P --> A
  V -->|"ineligible"| B
  A -->|"No"| B
  A -->|"Yes"| C --> R
  R -->|"orphans/charges remain"| B
~~~

Separate the **read-only inventory role** from a tightly scoped **cleanup role** holding bounded delete permissions. Constrain account, region, and tags in both pipeline parameters and RAM policy conditions where APIs support resource/tag conditions. For APIs lacking resource-level IAM conditions, shrink blast radius via dedicated sandbox accounts, strict approvals, and runtime resource-ID validation.

Additional safeguards:

- **Rate limiting and batch sizing:** never delete hundreds of resources simultaneously; respect API throttling and retry states.
- **Frozen plans:** sign/hash the manifest before approval; adding new resources invalidates the hash and demands a new plan.
- **Apply-time revalidation:** inventory gathered at plan time can go stale if ownership, backups, or `protect` flags changed.
- **Owner notifications:** alert owners ahead of expiration so active sandboxes can be extended rather than destroyed.
- **Data hygiene:** keep AccessKeys, secrets, and RDS/OSS payloads out of logs; store only metadata, request IDs, and decisions.
- **Audit completeness:** log rejected plans, reasons, and resolvers; ActionTrail records supported cloud APIs while the pipeline logs business decisions.
- **Prefer isolated accounts:** cleaning up ephemeral labs in dedicated sandbox accounts is simpler and far safer than sharing production accounts.

### 10.2. Plan State Machine

~~~text
DISCOVERED
   |
   v
REVIEW ----- missing owner/dependency/retention ----> BLOCKED
   |
   v
READY ---> APPROVAL PENDING ---> APPROVED
                                      |
                                      v
                                REVALIDATION
                                 /          \
                              FAILED       PASS
                                |            |
                              BLOCKED      DELETING
                                           /     \
                                       FAILED  DELETED
                                                  |
                                             POST-CHECK
                                            /         \
                                         FOLLOW-UP   VERIFIED
~~~

Explicit state transitions keep operators from guessing whether an item was deleted, merely queued, or blocked by dependencies.

## 11. Lab: Tag-Based Cleanup for a Spring Boot Sandbox

**Hypothetical Scenario:** A CI pipeline provisioned environment `pr-248-20261129` in a lab account in `cn-hangzhou`. It contains 2 ECS instances, 1 RDS MySQL instance with synthetic data, 1 OSS bucket, 1 EIP, 1 NAT Gateway, 1 vSwitch, and 1 Security Group. **The VPC is shared** with another team. The `expires-at` timestamp has passed. Learners are authorized **only to plan and submit for approval**, never to delete live resources directly in this exercise.

### Task 1 — Build Inventory

1. Verify `aliyun sts get-caller-identity --profile lab-readonly` against expected `AccountId`/`Arn`.
2. In Resource Center, filter by `cleanup-batch=pr-248-20261129`, `environment=sandbox`, and region. Export inventory or query via API with full pagination.
3. Supplement untagged assets via ECS/ACK/OSS/RDS/VPC APIs and network diagrams—checking disks, snapshots, ENIs, load balancers, EIPs, and backups.
4. Record owner, tags, expiration, billing model, data class, dependencies, and protect/retention markers.

### Task 2 — Construct the Dependency Graph

Draw `dependent → dependency` edges. Check every resource for external consumers outside the batch, e.g.:

~~~text
ECS-test-1 -> vSwitch-test -> VPC-shared
ECS-test-2 -> vSwitch-test
RDS-test   -> vSwitch-test
NAT-test   -> vSwitch-test
NAT-test   -> EIP-test
~~~

Add real edges for disks, ENIs, and Security Groups; **do not delete `VPC-shared`**. If another team's workload binds `vSwitch-test`, mark it `BLOCKED`.

### Task 3 — Evaluate Data, Backups, and Retained Resources

- RDS: confirm synthetic data with owner, post-release backup retention policy, and recovery needs.
- OSS: check bucket contents, object versions, multipart parts, WORM locks, and non-batch data.
- ECS: check disks, snapshots, EIP bindings, release protection, and Auto Scaling.
- NAT/EIP: check SNAT/DNAT/routes and other network consumers.
- Shared VPC: record `RETAINED`, owner, and rationale.

### Task 4 — Generate a Dry-Run Plan

Using the `plan.json` schema from Section 5 or the `PLAN_ONLY` script from Section 6, generate the proposed order. Record **exact resource IDs** and actions, rejecting candidates missing dependency checks or marked `protect`. Attach approver fields and plan hash.

### Task 5 — Document the Post-Check Plan

Explain how to verify ECS/RDS/OSS termination, check leftover disks, backups, EIPs, NATs, and logs, and reconcile billing once updated. Assign clear owners for any `RETAINED` or `FAILED` items.

**Deliverables:** inventory table with account/region/ID/tags, dependency diagram, `PLAN_ONLY` manifest with statuses, blocker list, backup/retention matrix, and owner-assigned post-check checklist.

### 11.1. Evaluation Criteria

| Criterion | Passing standard |
| --- | --- |
| Accurate scope | Zero out-of-account/region/batch items; shared VPC preserved |
| Tags vs. authorization | Verifies owner, TTL, `protect`, consumers, and effective RAM rights |
| Dependency graph | Covers critical dependencies; valid teardown order; external refs blocked |
| Data protection | Clear owner-confirmed decisions on RDS/OSS/backups/retention |
| Dry-run | Zero delete API calls; includes plan ID/hash and review evidence |
| Post-check | Checklist covers resources, orphans, billing, auditing, and failure handling |

## 12. Self-Check Questions

1. Why are `environment=sandbox` and an expired `expires-at` tag still insufficient to authorize deletion?
2. Resource Center shows 30 matching items, yet `SearchResources` returns 20. Which pagination and permission settings must you check?
3. An ECS instance has a standalone data disk and an EIP. Does releasing the ECS guarantee billing stops for all three?
4. An RDS instance in the batch sits on the vSwitch scheduled for deletion. Why must RDS release finish completely before attempting vSwitch deletion?
5. In a versioned OSS bucket, you delete every current object via `DeleteObject`. Why might the bucket still fail to delete as non-empty?
6. If an out-of-batch workload routes through a NAT Gateway tagged with the batch ID, how must the planner react?
7. When a ROS stack specifies `DeletionPolicy: Retain` on RDS, how does deleting the stack affect DB inventory ownership and billing?
8. Post-cleanup, the billing dashboard still lists RDS backup fees. Can you conclude cleanup failed, or must you inspect retention policies and billing cycles?
9. Why is revalidating resource IDs, tags, and dependencies after approval still necessary even when the plan was generated minutes earlier?

## 13. Common Pitfalls

- **Filtering by a single tag:** easily sweeps up shared assets or mistagged resources.
- **Skipping inventory pagination:** misses candidates and falsely reports “fully cleaned.”
- **Ignoring account/region checks:** mistakes an empty query in the wrong scope for zero resources.
- **Assuming deleting ECS/ACK stops all charges:** standalone disks, EIPs, snapshots, PVs, load balancers, and backups persist.
- **Deleting VPCs before child resources:** hits dependency blocks or breaks shared environments.
- **Overlooking RDS backups and OSS versioning:** assumes data is gone while versions/backups remain—or wipes data that had to be kept.
- **Deleting Terraform/ROS-managed resources directly:** introduces state drift and messy rollback paths.
- **Skipping approvals or revalidation:** stale plans become dangerous when ownership or consumers shift.
- **Treating every `NotFound` error as success:** masks wrong accounts/regions or incomplete async operations.
- **Checking resources without checking invoices:** billing lag, subscriptions, or leftover storage still appear on bills.

## 14. Official References

Consult Alibaba Cloud docs for service- and version-specific behavior, verifying permissions, resource types, and regions before live execution:

1. [Resource Center overview — cross-product and multi-region resource search](https://www.alibabacloud.com/help/en/resource-management/resource-center/product-overview/resource-center-overview).
2. [Search for resources — filtering and exporting inventory in Resource Center](https://www.alibabacloud.com/help/en/resource-management/resource-center/user-guide/search-for-resources-3).
3. [SearchResources API — Filter, Tag, MaxResults, NextToken](https://www.alibabacloud.com/help/en/resource-management/resource-center/developer-reference/api-resourcecenter-2022-12-01-searchresources).
4. [Use tags to query cloud resources](https://www.alibabacloud.com/help/en/resource-management/tag/user-guide/use-tags-to-query-cloud-resources).
5. [Tag API ListTagResources](https://www.alibabacloud.com/help/en/resource-management/tag/developer-reference/api-tag-2018-08-28-listtagresources).
6. [ECS — Release an instance; disks, EIPs, snapshots, and release protection](https://www.alibabacloud.com/help/en/ecs/user-guide/release-an-instance).
7. [ACK — Delete a cluster and handle remaining resources](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/delete-a-cluster-1).
8. [RDS MySQL — Release or unsubscribe from an instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/release-or-unsubscribe-from-an-instance).
9. [RDS MySQL — Backup retention after instance release](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-backup-retention-policies-for-released-instances).
10. [OSS — Delete a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/delete-buckets).
11. [OSS — Versioning and deleting individual object versions](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket).
12. [OSS — WORM retention policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-retention-policies).
13. [VPC and vSwitch — deletion prerequisites](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch).
14. [ROS — Delete a stack and retain resources](https://www.alibabacloud.com/help/en/ros/user-guide/delete-a-stack).
15. [ROS — DeletionPolicy Retain/Delete](https://www.alibabacloud.com/help/en/ros/user-guide/remove-a-resource-from-a-stack).

**Key takeaway:** Reliable cleanup follows a disciplined sequence: **identify batch → complete inventory → verify ownership/data → analyze dependencies → dry-run plan → approval → revalidation → teardown → post-check resources and billing**. Tags help locate resources; deletion decisions rest on verified ownership, dependency safety, and data-loss checks.
