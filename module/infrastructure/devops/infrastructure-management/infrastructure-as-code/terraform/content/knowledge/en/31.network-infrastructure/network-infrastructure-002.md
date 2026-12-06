# Designing CIDR Inputs and Checking Relationships Between Network Ranges

## 1. Why Design CIDRs Before Creating Networks?

CIDR (Classless Inter-Domain Routing) describes an IP address range using a network address and a prefix length. In Terraform, CIDRs are commonly used to declare VPCs/VNets, subnets, routes, security rules, peering, and many other network resources.

CIDR design is not merely picking an unused IP range. Network ranges must have clear relationships so systems that need to communicate can route properly:

- Subnets must reside within the parent network range.
- Peer subnets at the same level must not overlap.
- VPCs/VNets connected via peering, VPN, or transit gateway must have compatible ranges.
- Kubernetes pod and service ranges must not conflict with node networks or corporate networks.
- Future address space must be reserved for growth without renumbering the entire layout.
- IPv4 and IPv6 ranges must be managed separately according to each protocol's rules.

If an inappropriate CIDR is chosen, the system may experience routing errors, fail to connect over peering/VPN, be unable to expand subnets, or have to migrate workloads to a new address range. Renumbering network addresses typically affects many resources and can cause service disruption.

Therefore, CIDRs should be treated as part of the architecture and the input contract of a Terraform module. Modules should validate format, prefixes, parent-child relationships, and allocation rules before creating resources.

## 2. Structure of a CIDR

A CIDR has the form:

~~~text
<network-address>/<prefix-length>
~~~

Examples:

~~~text
10.40.0.0/16
10.40.10.0/24
2001:db8:1200::/48
2001:db8:1200:1::/64
~~~

The prefix length indicates the number of bits dedicated to the network portion. The remaining bits represent host addresses within the range.

With 32-bit IPv4:

- `10.40.0.0/16`: 16 network bits, 16 host bits.
- `10.40.10.0/24`: 24 network bits, 8 host bits.
- `10.40.10.0/28`: 28 network bits, 4 host bits.

With 128-bit IPv6:

- `2001:db8:1200::/48`: 48 prefix bits, 80 remaining bits.
- `2001:db8:1200:1::/64`: 64 prefix bits, 64 interface identifier bits.

A larger prefix length means a smaller range. For example, `/24` has fewer addresses than `/16`; `/28` is smaller than `/24`.

## 3. Calculating Address Count from Prefix

For IPv4, the total number of addresses in a CIDR is:

$$
2^{32-p}
$$

Where p is the prefix length.

| CIDR | Total IPv4 addresses | Notes |
|---|---:|---|
| `10.40.0.0/16` | 65,536 | Large range, can be split into many subnets |
| `10.40.0.0/20` | 4,096 | Equivalent to 16 `/24` subnets |
| `10.40.0.0/24` | 256 | Commonly used for a workload subnet |
| `10.40.0.0/26` | 64 | Suitable for small subnets if provider allows |
| `10.40.0.0/28` | 16 | Small range, check service limits |

In traditional IPv4 networking, the network address and broadcast address are not assigned to regular hosts. Some cloud providers also reserve additional addresses for gateways, DNS, or internal purposes. Therefore, the actual usable address count depends on the platform.

Do not equate the total CIDR address count with the number of deployable workloads. Check address reservation rules, prefix limits, and service requirements on the cloud provider in use.

IPv6 does not use broadcast in the IPv4 manner. Calculation and allocation rules also differ; do not apply IPv4 network/broadcast subtraction to IPv6.

## 4. Distinguishing Parent CIDR and Child CIDR

A large network range can be divided into smaller ranges. For example:

~~~text
VPC:          10.40.0.0/16
Public AZ-a:  10.40.0.0/24
Public AZ-b:  10.40.1.0/24
Private AZ-a: 10.40.10.0/24
Private AZ-b: 10.40.11.0/24
Database:     10.40.20.0/24
~~~

Child subnets must sit completely inside the parent VPC range. A subnet `10.41.0.0/24` does not belong to `10.40.0.0/16`, even though its prefix length is larger (a smaller block).

For CIDRs with the same prefix length, subnets with distinct network addresses aligned on prefix boundaries are separate blocks. For different prefix lengths, check containment: `10.40.0.0/16` covers `10.40.10.0/24`, whereas `10.40.10.0/24` does not cover `10.40.0.0/16`.

Do not infer parent-child relationships merely by looking at the first few octets. Use CIDR math or IPAM/policy tools to verify.

## 5. Private IPv4 Ranges and Ranges Requiring Attention

Three common private IPv4 ranges per RFC 1918:

| Range | Prefix | Scope |
|---|---|---|
| `10.0.0.0 - 10.255.255.255` | `10.0.0.0/8` | Private |
| `172.16.0.0 - 172.31.255.255` | `172.16.0.0/12` | Private |
| `192.168.0.0 - 192.168.255.255` | `192.168.0.0/16` | Private |

A commonly confused range is `100.64.0.0/10`, the shared address space used for carrier-grade NAT per RFC 6598. It is not one of the three RFC 1918 ranges. Before using it, check for potential conflicts with ISPs, VPNs, or external connected systems.

Using a private range does not automatically guarantee uniqueness. Many organizations pick `10.0.0.0/16` for every VPC and later run into conflicts when connecting via VPN or transit networks.

Review the organization's entire address space—including data centers, branch offices, cloud accounts, clusters, partners, and user networks—before allocating new ranges.

## 6. IPv6 and Separate Allocation Rules

IPv6 has a very large address space but still requires hierarchical design and conflict avoidance.

Some address types:

- Global unicast typically falls within `2000::/3`.
- Unique local addresses fall within `fc00::/7`.
- Link-local falls within `fe80::/10`.
- Documentation prefix `2001:db8::/32` is reserved for documentation examples, not for production addresses.

An IPv6 subnet in many architectures typically uses a `/64` prefix, especially when SLAAC is required. However, specific requirements depend on the cloud provider, subnet type, and services.

Do not assume all CIDR functions, policies, or providers treat IPv4 and IPv6 identically. Define whether a module accepts one protocol or both, validate each type separately, and avoid using IPv4-only functions for IPv6.

Example IPv6 variable:

~~~hcl
variable "ipv6_subnet_cidr" {
  description = "IPv6 CIDR of the subnet"
  type        = string

  validation {
    condition = can(cidrhost(var.ipv6_subnet_cidr, 0)) &&
      can(regex(":", var.ipv6_subnet_cidr)) &&
      try(tonumber(split("/", var.ipv6_subnet_cidr)[1]) == 64, false)
    error_message = "ipv6_subnet_cidr must be a valid IPv6 CIDR with a /64 prefix."
  }
}
~~~

The example above checks that the CIDR can be parsed, shows IPv6 formatting, and uses a `/64` prefix as required by the illustrative module. If your provider or architecture requires a different prefix, replace the `/64` condition with the confirmed constraint. This check does not replace verifying the allocation against IPAM.

## 7. Hierarchical Address Planning

An operable addressing scheme typically allocates from largest to smallest:

1. Enterprise aggregate or IP ranges managed by IPAM.
2. Region, cloud account, or business unit.
3. Environment such as dev, staging, and production.
4. VPC/VNet or network domain.
5. Subnets by tier and availability zone.
6. Dedicated ranges for pods, services, VPNs, or endpoints.

Illustrative example:

~~~text
Enterprise allocation: 10.64.0.0/10
├── Production region-a: 10.64.0.0/16
│   ├── Network VPC: 10.64.0.0/20
│   ├── Application VPC: 10.64.16.0/20
│   └── Data VPC: 10.64.32.0/20
├── Staging region-a: 10.65.0.0/16
└── Development region-a: 10.66.0.0/16
~~~

This is an example of block partitioning, not a mandatory rule for every organization. Sizing each zone must be based on subnet count, workload count, zone count, growth, and provider limits.

Hierarchy helps teams tell which range belongs to which environment, makes route summarization easier, and reduces duplicate allocation risk.

## 8. Reserving Room for Growth

Do not allocate the entire parent range upfront. Leave unused blocks for:

- Adding availability zones.
- Isolating new workloads.
- Expanding clusters.
- Adding database or cache subnets.
- Connecting additional VPCs/VNets.
- Adding VPNs, transit gateways, or private endpoints.
- Expanding to other regions.

For example, a `10.64.0.0/16` VPC can initially use a subset of `/24` subnets and keep other `netnum` slots for the future. Record allocated and reserved blocks in IPAM or a source of truth.

Do not reuse a range reserved for another system without confirming ownership and routing status. A range "not seen in Terraform resources" does not mean it is unused by other systems.

## 9. CIDRs Must Be Compatible with Connected Networks

When designing a VPC/VNet, consider networks it may connect to in the future:

- On-premises via VPN or Direct Connect/ExpressRoute.
- Other VPCs/VNets via peering.
- Transit gateway or hub network.
- Kubernetes pod and service networks.
- Shared services and management networks.
- Partner networks or SaaS private connectivity.
- Container networks and developer environments.

Two networks with overlapping CIDRs generally cannot route directly to each other in the standard way. NAT or an address translation layer can address some cases, but it adds complexity and should not be the default approach.

Check for overlap before creating peering, VPN, or route propagation. Being able to create resources in Terraform does not mean the network path will work.

## 10. Relationships to Check Between Ranges

When accepting CIDR inputs, classify their relationships:

| Relationship | Meaning | Example |
|---|---|---|
| Containment | Child range lies inside parent range | `10.64.1.0/24` belongs to `10.64.0.0/16` |
| Disjoint | Two ranges share no addresses | `10.64.1.0/24` and `10.64.2.0/24` |
| Overlap | Two ranges share some addresses | `10.64.0.0/20` and `10.64.8.0/21` |
| Equal | Two CIDRs represent the same block | `10.64.0.0/24` and the same block in an equivalent representation |
| Adjacent | Two ranges are contiguous without overlapping | `10.64.0.0/24` and `10.64.1.0/24` |

A valid child range must satisfy containment and not overlap with other sibling subnets. Two adjacent ranges can be aggregated into a larger block if boundaries and prefixes align, though they should not be merged solely because they sit next to each other.

## 11. Why Overlap Is Dangerous

CIDR overlap can cause:

- Route ambiguity: routers cannot choose the intended path for all addresses.
- Peering failure: cloud providers reject connections between networks with overlapping ranges.
- VPN conflict: remote addresses collide with the local network.
- Kubernetes routing issues: pod/service CIDRs conflict with the VPC or corporate network.
- DNS confusion: the same address is interpreted as two different endpoints depending on access location.
- NAT complexity: address translation is required to bridge overlapping zones.
- Security boundary confusion: CIDR-based policies may apply to the wrong scope.

Overlap may not cause errors immediately when creating an isolated VPC. Problems surface when that network needs to connect to other systems. Therefore, checks must include all ranges allocated in IPAM, not just resources within a single Terraform state.

## 12. Terraform CIDR Functions

Terraform provides important functions for working with CIDRs:

| Function | Purpose |
|---|---|
| `cidrhost(prefix, hostnum)` | Calculates the host address at an index within a range |
| `cidrnetmask(prefix)` | Returns the IPv4 subnet mask in dotted-decimal notation |
| `cidrsubnet(prefix, newbits, netnum)` | Creates a fixed-size child subnet from a parent range |
| `cidrsubnets(prefix, newbits...)` | Sequentially allocates multiple child subnets of potentially varying sizes |

These functions help modules compute addresses consistently and reduce manual entry of individual subnets. They do not replace IPAM or global checks against networks outside Terraform.

Example subnet calculation:

~~~hcl
locals {
  vpc_cidr = "10.64.0.0/16"

  public_a  = cidrsubnet(local.vpc_cidr, 8, 0)
  public_b  = cidrsubnet(local.vpc_cidr, 8, 1)
  private_a = cidrsubnet(local.vpc_cidr, 8, 10)
  private_b = cidrsubnet(local.vpc_cidr, 8, 11)
}
~~~

With a `/16` parent, adding 8 subnet bits produces `/24`. `netnum` 0 and 1 create the first two blocks; `netnum` 10 and 11 create separate blocks. Blocks with the same prefix and different `netnum` values do not overlap.

## 13. Understanding cidrsubnet

Syntax:

~~~hcl
cidrsubnet(prefix, newbits, netnum)
~~~

- `prefix`: parent CIDR.
- `newbits`: number of bits added to the prefix to create a smaller subnet.
- `netnum`: subnet index within the space created by the new bits.

Examples:

~~~hcl
cidrsubnet("10.64.0.0/16", 8, 0)  # 10.64.0.0/24
cidrsubnet("10.64.0.0/16", 8, 1)  # 10.64.1.0/24
cidrsubnet("10.64.0.0/16", 8, 10) # 10.64.10.0/24
~~~

When the parent is `/16` and `newbits` is 8, there are (2^8 = 256) `/24` subnets. Valid `netnum` values range from 0 to 255.

If `netnum` is out of range or `newbits` produces an invalid prefix, Terraform raises an error during expression evaluation. Validate inputs beforehand so callers receive clearer error messages.

## 14. Understanding cidrsubnets

`cidrsubnets` allocates multiple contiguous blocks of requested sizes:

~~~hcl
locals {
  allocations = cidrsubnets(
    "10.64.0.0/16",
    4,
    4,
    8
  )
}
~~~

The result is two `/20` blocks and one `/24` block allocated sequentially from the parent range, aligned on CIDR boundaries. This function is convenient when allocating multiple blocks of varying sizes without manually computing `netnum`.

However, parameter order matters. Adding or changing a size in the middle of the list can shift the positions of subsequent allocated blocks. If subnets already exist and are managed by Terraform, changing allocations can trigger diffs or replacements.

For long-lived infrastructure, treat the allocation list as a stable contract. Do not insert items at the beginning of the list without evaluating the impact. When stable name-based addressing is needed, use `cidrsubnet` with explicitly managed `netnum` values.

## 15. Validating an Input IPv4 CIDR

A CIDR variable should check at least:

- The string parses as an IPv4 CIDR.
- The prefix falls within the range permitted by the module.
- The range has enough addresses for planned subnets.
- The CIDR belongs to an organization-allocated address space.
- It does not conflict with existing ranges.

Example:

~~~hcl
variable "vpc_cidr" {
  description = "IPv4 CIDR of the VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }

  validation {
    condition = try(
      tonumber(split("/", var.vpc_cidr)[1]) >= 16 &&
      tonumber(split("/", var.vpc_cidr)[1]) <= 20,
      false
    )
    error_message = "VPC CIDR in this module must have a prefix between /16 and /20."
  }
}
~~~

The `/16` to `/20` range is only an example constraint for this module. Do not copy that limit blindly to every cloud provider or every workload. Choose prefixes based on addressing needs, provider rules, and IPAM.

`can(cidrnetmask(...))` checks whether an IPv4 CIDR can be handled by the netmask function. The prefix expression uses `try` to turn parse errors into `false` instead of letting an expression error replace the validation message.

## 16. Validating Subnet netnum

If a module creates `/24` subnets from a VPC CIDR, it can accept a map from subnet name to `netnum`:

~~~hcl
variable "subnet_netnums" {
  description = "/24 netnum for each subnet"
  type        = map(number)

  validation {
    condition = length(var.subnet_netnums) > 0 &&
      length(distinct(values(var.subnet_netnums))) == length(var.subnet_netnums)

    error_message = "Each subnet must have a distinct netnum without duplicates."
  }

  validation {
    condition = alltrue([
      for n in values(var.subnet_netnums) :
      n >= 0 && floor(n) == n && n < 256
    ])

    error_message = "Netnum must be an integer from 0 to 255 when splitting a VPC into /24 subnets."
  }
}
~~~

Example input:

~~~hcl
subnet_netnums = {
  public_a  = 0
  public_b  = 1
  private_a = 10
  private_b = 11
  database  = 20
}
~~~

Generate CIDRs using:

~~~hcl
locals {
  subnet_cidrs = {
    for name, netnum in var.subnet_netnums :
    name => cidrsubnet(var.vpc_cidr, 8, netnum)
  }
}
~~~

With the same parent and same `newbits`, distinct `netnum` values produce non-overlapping subnets. Validation ensures no `netnum` is reused and none exceeds the 256 `/24` blocks.

If the VPC prefix or subnet bit split changes, update the `netnum` limit accordingly. Do not hardcode 256 when a new design uses a different `newbits` value.

## 17. Creating Subnets from an Allocation Map

Subnets can be modeled by tier and availability zone:

~~~hcl
variable "subnets" {
  description = "Subnet allocation by name"
  type = map(object({
    netnum = number
    tier   = string
    az     = string
  }))
}

locals {
  subnet_cidrs = {
    for name, subnet in var.subnets :
    name => cidrsubnet(var.vpc_cidr, 8, subnet.netnum)
  }

  subnet_metadata = {
    for name, subnet in var.subnets :
    name => {
      cidr = local.subnet_cidrs[name]
      tier = subnet.tier
      az   = subnet.az
    }
  }
}
~~~

Example input:

~~~hcl
subnets = {
  public_a = {
    netnum = 0
    tier   = "public"
    az     = "region-a"
  }
  private_a = {
    netnum = 10
    tier   = "private"
    az     = "region-a"
  }
  database_a = {
    netnum = 20
    tier   = "database"
    az     = "region-a"
  }
}
~~~

This structure decouples allocation from resource implementation. The module can use `for_each` over the map to create subnets, route tables, or associations based on metadata.

When using maps, keys should be stable and operationally meaningful. Do not use list indexes that shift with ordering if resource addresses must remain stable across edits.

## 18. Checking Duplicate netnum and Duplicate CIDR

If all subnets are generated from the same parent, same `newbits`, and distinct `netnum` values, the blocks will not overlap. This is a simple way to guarantee no overlap within module-managed allocations.

If accepting an arbitrary list of CIDRs directly, checking `distinct(var.subnet_cidrs)` alone is insufficient. Two different CIDRs can still overlap, for example:

~~~text
10.64.0.0/20
10.64.8.0/21
~~~

The two strings are not equal, yet the second range lies inside the first.

Do not use string comparison to check for overlap. IP addresses are bit-level numeric values with prefixes; text comparison can yield wrong results, especially for IPv6 or compressed notations.

For arbitrary allocations, use IPAM or a policy engine capable of CIDR overlap math. For example, OPA can use built-in CIDR overlap checks on range pairs extracted from a plan or normalized input.

## 19. Example Policy Checking Overlap with OPA

An illustrative Rego rule checking subnets in a list:

~~~rego
package terraform.network

deny[msg] {
  some i
  some j
  i < j

  cidr_a := input.subnet_cidrs[i]
  cidr_b := input.subnet_cidrs[j]

  net.cidr_overlap(cidr_a, cidr_b)

  msg := sprintf("Subnet CIDR %s overlaps %s", [cidr_a, cidr_b])
}
~~~

This policy checks every pair of CIDRs in the input and detects overlapping pairs. Verify Rego syntax and built-ins for your OPA version, and define the exact input schema.

The policy can run against normalized input data or a JSON plan exported from Terraform. JSON plans may contain sensitive information, so keep the file in a permission-restricted CI environment and delete it after completion.

An OPA policy does not automatically know about all on-premises networks or other accounts. To check overlap enterprise-wide, feed allocations from IPAM/source of truth into the policy or use the IPAM API as the allocation gate.

## 20. Checking That Subnets Reside in the Parent VPC

If a module generates subnets using `cidrsubnet`, containment is guaranteed by derivation from the parent prefix. This is a good way to reduce child CIDR input mistakes.

If a module receives child CIDRs directly from the caller, verify:

- The child CIDR is valid.
- The child CIDR uses the same protocol as the parent as required.
- The child prefix is longer than or equal to the parent prefix per rules.
- The entire range lies within the parent.
- The child CIDR does not overlap with siblings.
- The child CIDR meets provider limits.

Do not check only whether the first address of a subnet falls inside the VPC. A subnet whose start address is inside the VPC while its end extends beyond the VPC is still invalid.

Use IPAM or CIDR-aware policies to check containment and overlap for arbitrary CIDRs. If you want HCL to generate subnets automatically, use `cidrsubnet` or `cidrsubnets` and validate allocation parameters.

## 21. Using IPAM as the Source of Truth

When an organization has multiple VPCs/VNets, data centers, and partner connections, a single module lacks enough visibility to guarantee global non-overlap.

IP Address Management (IPAM) stores the source of truth for:

- Allocated aggregate ranges.
- Ranges assigned to accounts, projects, or environments.
- Used ranges and reserved ranges.
- Owner of each block.
- Allocation and reclamation timestamps.
- Relationships with regions, VPCs/VNets, and network domains.
- Connectivity status with on-premises, VPN, and transit.

Terraform can receive IPAM-allocated CIDRs via inputs, data sources, or pipeline workflows. When multiple teams create networks concurrently, establish an allocation workflow so two pipelines do not pick the same block.

Do not treat a single workspace's Terraform state as an organization-wide IPAM registry. One state reflects only the resources managed by that root module.

## 22. CIDR Relationships with VPC Peering and Transit

Before creating VPC peering or connecting through a transit gateway, check the CIDRs of the involved networks.

Example:

~~~text
VPC-A: 10.64.0.0/16
VPC-B: 10.65.0.0/16
On-prem: 10.80.0.0/16
~~~

The ranges above are disjoint and can route if route tables, attachments, security policies, and required permissions are properly configured.

Conflicting example:

~~~text
VPC-A: 10.64.0.0/16
VPC-B: 10.64.16.0/20
~~~

VPC-B lies inside VPC-A. Direct connectivity between these two networks will encounter routing issues due to overlap.

Peering and transit rules vary by cloud provider. Some platforms reject overlap immediately upon connection creation; some models may use NAT or route isolation for special cases. Check provider documentation and the overall network design.

## 23. Relationships with Kubernetes and Container Networks

CIDRs are not only for VPCs/VNets. A cluster can use multiple address spaces:

- Node subnet: addresses of VMs or nodes.
- Pod CIDR: addresses assigned to pods.
- Service CIDR: virtual addresses of services.
- CNI overlay network: internal address range of the network plugin.
- Container bridge network: range used on the host or runtime.

These ranges must be checked against the VPC, on-premises, and VPN. If a Pod CIDR overlaps with a network reachable from the cluster, traffic may be misrouted or unable to reach intended endpoints.

Do not assume all Kubernetes distributions allocate addresses the same way. Some CNIs assign pod IPs directly from VPC subnets; some use overlays; Service CIDRs may be configured separately. Identify the CNI and routing model before choosing ranges.

## 24. Subnets by Tier and Availability Zone

A common layout separates subnets by role:

| Tier | Purpose | Example name |
|---|---|---|
| Public | Load balancers or ingress needing public routes | `public-a` |
| Private application | Application servers not receiving public inbound traffic | `app-a` |
| Data | Databases or caches | `data-a` |
| Management | Bastions, administrative endpoints, or operations tools | `mgmt-a` |
| Endpoint | Private service endpoints per provider requirements | `endpoint-a` |

The tier name does not determine whether a subnet is public or private. Route tables, gateways, security groups/network ACLs, and provider-specific settings determine reachability.

Each AZ typically needs its own subnet if the workload requires distribution. During design, calculate the total subnet count and address count per subnet for each AZ.

## 25. Estimating Capacity Before Choosing a Prefix

To choose subnet sizes, estimate:

- Maximum number of instances or nodes.
- Number of IPs allocated to pods/ENIs.
- Number of provider-reserved addresses.
- Growth over the design horizon.
- Number of endpoints and services using private IPs.
- Blue/green or rolling deployment needs.
- Addresses reserved for failover or autoscaling.

For example, a `/24` subnet has 256 total addresses. If the provider reserves 5 addresses, fewer than 256 remain for other resources. If a cluster can grow to 180 nodes and each node consumes multiple secondary IPs, a `/24` may not suffice.

Do not pick `/28` just because there are few machines today. Account for peak capacity and expansion plans, while avoiding oversized subnets that rapidly exhaust the aggregate.

## 26. Terraform Module Interface for CIDRs

A network module should make clear what the caller must pass in and what the module calculates internally.

An interface might include:

~~~hcl
variable "vpc_cidr" {
  description = "IPv4 CIDR of the parent network"
  type        = string
}

variable "subnet_netnums" {
  description = "/24 netnum for each subnet"
  type        = map(number)
}

variable "availability_zones" {
  description = "List of AZs to use"
  type        = list(string)
}
~~~

Rules should be published in descriptions and validations:

- Whether parent CIDR is IPv4 or IPv6.
- Permitted prefixes.
- Child subnet sizes.
- `netnum` range.
- `netnum` must be unique.
- Map keys have stable meaning.
- Minimum/maximum subnet counts.
- Relationship of subnets to AZs and tiers.
- Which ranges are reserved.

Do not let the caller simultaneously pass both a child CIDR and a `netnum` that computes a different CIDR for the same subnet. Two sources of truth for the same value easily cause configuration drift and review errors.

## 27. Validating the Availability Zone List

CIDR allocation is often tied to AZs. The AZ list should not be empty or contain duplicate elements:

~~~hcl
variable "availability_zones" {
  description = "AZs used to create subnets"
  type        = list(string)

  validation {
    condition = length(var.availability_zones) > 0 &&
      length(distinct(var.availability_zones)) == length(var.availability_zones)

    error_message = "availability_zones must contain at least one AZ and no duplicates."
  }
}
~~~

Valid AZ names still depend on account, region, and provider. The validation above only checks that the list is non-empty and has no duplicates; it does not prove an AZ exists or has capacity.

If actual AZ verification is required, use a provider data source or an appropriate policy within the plan context.

## 28. Keeping CIDR Allocation Stable Across Applies

Subnet addresses are part of operational identity. Changing a `netnum` or allocation order may cause subnets to be replaced or dependent routes/resources to change.

Several principles:

- Assign fixed `netnum` values to existing subnets.
- Record allocations in the source of truth.
- Do not reuse the `netnum` of a deleted subnet before verifying network cleanup.
- Do not change the parent CIDR arbitrarily.
- Do not insert items at the beginning of a `cidrsubnets` list without assessing shifts to subsequent blocks.
- Use stable map keys to manage resource addresses.
- Review the plan to catch replacements before applying.

Changing a VPC or subnet CIDR is generally not like changing a tag. Many providers do not allow modifying a CIDR in place; you may have to create a new subnet or VPC and migrate workloads.

## 29. Checking CIDR Relationships Outside Terraform

A module can validate local inputs, but it does not know all ranges allocated across the organization. Therefore, coordinate:

- IPAM to allocate and store ownership.
- Policy-as-code to check overlap, containment, and allowlists.
- Pipelines to block non-compliant plans.
- Network inventory to reconcile against running systems.
- Architecture review before connecting network domains.

A policy can check ranges in a plan against a list of approved allocations. If the policy detects an overlap, the pipeline should fail before apply and surface both CIDRs and their owners for resolution.

Do not automatically "fix" a CIDR to another range in a pipeline. Changing addresses can alter resource identities, routes, and connectivity; it requires a decision by the network owner.

## 30. Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Choosing private ranges overlapping on-premises | VPN/peering does not route properly | Check organization-wide IPAM before allocating |
| Checking only string inequality of subnets | Misses CIDR overlaps | Use CIDR math or CIDR-aware policy |
| Checking only the starting address | Subnet may extend past the parent | Check full range/containment |
| Using wrong prefix length | IP exhaustion or wasted address space | Estimate capacity and provider reservations |
| Using IPv4 netmask for IPv6 | Wrong-protocol validation | Separate IPv4 and IPv6 logic |
| Creating subnets with duplicate netnum | Two logical subnets point to the same block | Validate unique `netnum` |
| Reordering cidrsubnets | Subsequent allocations may shift | Keep allocation lists stable |
| Reusing a recently deleted block | Old routes or resources may still exist | Verify cleanup and IPAM release |
| Ignoring Pod/Service CIDRs | Cluster cannot connect to other networks | Account for CNI and service networks |
| Assuming successful resource creation means the network works | Routes or firewalls may still be wrong | Run end-to-end checks and policies |
| Using documentation ranges in production | Addresses unsuitable for public routing | Use IPAM-allocated ranges |
| Choosing overly small subnets | Running out of IPs during autoscale | Calculate peak capacity and reservations |

## 31. CIDR Design and Review Workflow

A practical workflow:

**Step 1 — Inventory existing networks**

- Pull allocations from IPAM.
- List VPCs/VNets, on-premises, VPNs, peering, and transit.
- Gather pod/service/container CIDRs.
- Identify partner networks and shared services.

**Step 2 — Define requirements**

- Number of regions, accounts, and environments.
- Number of VPCs/VNets.
- Number of AZs and subnet tiers.
- Peak workload IP requirements.
- Expansion plans.

**Step 3 — Select the parent block**

- Choose an IPAM-allocated range.
- Verify appropriate private/global scope.
- Verify no overlap with connected networks.
- Reserve blocks for the future.

**Step 4 — Design subnet allocation**

- Select prefix per tier.
- Assign stable `netnum` values or use controlled sequential allocation.
- Record owner, AZ, and purpose.
- Identify reserved ranges.

**Step 5 — Add validation and policy**

- Check CIDR syntax and prefix.
- Check unique `netnum` or subnet keys.
- Check containment and overlap.
- Check provider-specific limits.
- Verify the IPAM allocation is still valid.

**Step 6 — Review plan**

- Check creates/updates/replaces/deletes.
- Verify subnet CIDRs do not shift unexpectedly.
- Check routes, peering, and security rules.
- Apply only after network owner approval.

## 32. CIDR Input Review Checklist

**Format and prefix**

- Does the CIDR match the module's expected IPv4/IPv6 family?
- Is the prefix within provider limits?
- Does the subnet have enough addresses for peak workloads?
- Are any documentation/test ranges used in production?

**Network relationships**

- Do child subnets reside completely inside the parent?
- Are sibling subnets disjoint?
- Does the CIDR overlap with on-premises, VPN, or peering?
- Have pod/service/container CIDRs been accounted for?
- Do reserved ranges have clear owners and reasons?

**Terraform interface**

- Are variable types and validations clear?
- Are `netnum` values unique and within range?
- Does the allocation map have stable keys?
- Has `cidrsubnets` order changed unintentionally?
- Does the module avoid two conflicting input sources for the same subnet?

**Operations**

- Is the allocation registered in IPAM?
- Are pre-apply policy checks in place?
- Does the plan show subnet replacements or route changes?
- Is there an owner responsible for approving the network design?
- Is there a plan for expansion and range reclamation?

## 33. Key Takeaways

CIDR describes an address block using a network prefix and the remaining host portion. Good design starts from an allocated aggregate range, splits by region/account/environment, and then divides into VPCs/VNets and subnets. Every child subnet must fit within its parent, sibling blocks must not overlap, and all ranges must be compatible with on-premises, VPN, peering, transit, Kubernetes, and other connectable network domains.

Terraform provides `cidrhost`, `cidrnetmask`, `cidrsubnet`, and `cidrsubnets` to analyze or generate subnets. Using a parent CIDR with fixed `netnum` values keeps allocations repeatable; validate unique `netnum` values so two subnets never share the same block. For arbitrary CIDRs, do not check overlap by string comparison; use IPAM or a policy engine with CIDR-aware math.

CIDR is an architectural input with long-term effects on routes, peering, VPNs, clusters, and resource identity. Verify capacity, provider-specific reserved addresses, prefix constraints, and the full network inventory before applying. Once an allocation is in use, CIDR changes should be reviewed as controlled infrastructure migrations.
