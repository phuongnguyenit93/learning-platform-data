# Handling IP Addresses, Domain Names, and Associations During Resource Replacement

When an infrastructure resource must be replaced, the new object typically receives a different ID, network address, or endpoint than the old object. If applications, DNS, firewalls, load balancers, or other resources still reference the old details, replacement can disrupt service even though Terraform created the new resource successfully.

In the **DEVOPS_IAC_FUNDAMENTALS** module, resource lifecycle management must account for both resource identity and the surrounding associations. In particular, IP addresses, domain names, and associations must be designed so they can transition to the new resource in a controlled sequence. The goal is to maintain a stable access point, minimize outage duration, and ensure state accurately reflects relationships after the change.

## Why Can Resource Replacement Change Endpoints?

Some infrastructure attributes can be updated in-place; others force the provider to delete the old object and create a new one. When replacement occurs, the following information may change:

- Resource ID or instance ID.
- Public or private IPv4/IPv6 addresses.
- Network interfaces, subnets, or dynamically assigned addresses.
- Platform-assigned DNS names.
- Endpoints, targets, or load balancer attachments.
- Associations between compute, IPs, volumes, routes, security groups, or target groups.

For example, a replaced virtual machine may receive a new instance ID and public IP. If clients connect directly to the old IP, clients may lose connectivity after the old machine is deleted. If the application accesses a stable DNS name pointing to a load balancer, replacing backend virtual machines might not change the endpoint clients use.

The key is distinguishing **the address of a specific resource** from **the service address consumed by users or applications**. Resource addresses may change over their lifecycle; service endpoints should remain stable when the architecture permits.

## Distinguishing Dynamic IPs, Static IPs, and Private IPs

### Dynamic IP Addresses

Dynamic IP addresses are assigned by the platform according to a resource's lifecycle or network configuration. When an instance is replaced, the address may change. Never assume public or private IPs will be preserved unless the platform guarantees it.

Dynamic IPs are suitable when:

- Clients do not connect directly via instance IP.
- The service is accessed through a load balancer, DNS, or service discovery.
- Systems can automatically update addresses via a registry or API.
- Changing addresses does not break the application's connection contract.

### Static or Independently Allocated IP Addresses

An IP address allocated as an independent resource can outlive an instance. When a server is replaced, the team can move that IP's association to the new instance or network interface, depending on platform capabilities.

On AWS, an Elastic IP is an example of a public IPv4 address that can be allocated independently and associated with eligible resources in the same region. The address and association can be modeled as two separate resources:

```hcl
resource "aws_eip" "service" {
  domain = "vpc"

  tags = {
    Name = "orders-api-public-ip"
  }
}

resource "aws_eip_association" "service" {
  allocation_id = aws_eip.service.id
  instance_id   = aws_instance.app.id
}
```

In this model, `aws_eip.service` owns the allocated address; `aws_eip_association.service` describes attaching the address to the instance. When the instance changes, the association can be updated to point to the new instance while the Elastic IP allocation remains intact. Verify service conditions, region, network interface type, and association transfer capabilities before applying.

Static IPs do not automatically solve every transition problem. During disassociate/associate, connections may be interrupted; the new instance must be ready to receive traffic; and firewalls, routes, and internal services must be properly configured. If near-zero disruption is required, a staged traffic-shifting workflow or a more stable endpoint layer is needed.

### Private IP Addresses and Network Interfaces

Private IPs are typically tied to a network interface or an instance's network configuration. If an application depends on a fixed private IP, determine whether the platform allows keeping the network interface or moving the interface to a new instance. For example on AWS, an Elastic Network Interface can be managed separately and attached to an instance under platform-supported conditions.

Do not try to preserve a private IP by manually assigning an address already allocated to another interface. Check subnets, availability zones, attachment limits, primary/secondary addresses, and security rules. In many architectures, using internal DNS or service discovery couples clients less tightly to server lifecycles than forcing clients to know private IPs.

## Using DNS as a Stable Identification Layer

DNS lets clients use a service name instead of having to know individual instance IPs. When backend resources are replaced, the team can update the DNS record or leave the record unchanged if that name points to a stable intermediate endpoint.

Common patterns:

- **DNS pointing directly to instance IP:** simple, but the record must be updated whenever the IP changes.
- **DNS pointing to static IP:** can preserve both name and IP across replacement if the association transfers successfully.
- **DNS pointing to load balancer:** client endpoint stays stable while backend instances or targets change.
- **Dynamic DNS/service discovery:** applications query a list of healthy endpoints rather than holding one fixed address.

### TTL and DNS Caching

TTL (Time to Live) specifies how long resolvers may cache a DNS record. When changing A/AAAA/CNAME or alias targets, clients may keep using the old result until caches expire. Not all clients obey TTL uniformly; some runtimes or proxies may cache longer.

Before an endpoint cutover:

1. Check the current TTL and related caching layers.
2. If convergence time needs to be shortened, lower the TTL ahead of the change and wait for the old TTL to expire as planned.
3. Create and verify the new endpoint before changing DNS.
4. Update the record or alias.
5. Monitor queries and connections from multiple locations.
6. Remove the old endpoint only after traffic has shifted and no legitimate clients remain on it.

Lowering TTL right before changing a record does not cause caches holding the old TTL to expire sooner. Therefore, make the adjustment far enough in advance and understand how the system's resolvers behave.

### Example Managing DNS Records on AWS

To point a domain name to a load balancer, a Route 53 alias record can be used:

```hcl
resource "aws_route53_record" "api" {
  zone_id = var.hosted_zone_id
  name    = "api.example.com"
  type    = "A"

  alias {
    name                   = aws_lb.api.dns_name
    zone_id                = aws_lb.api.zone_id
    evaluate_target_health = true
  }
}
```

The record references the load balancer's DNS name and zone ID. If instances behind the load balancer are replaced, the DNS record may not need to change. If the load balancer itself is replaced, Terraform can update the alias target to the new values. Check the order of creating the new load balancer, health checks, shifting traffic, and deleting the old load balancer.

This is an example for AWS Route 53 and the AWS provider; other DNS platforms have their own schemas and behaviors. For standard DNS records, check in-place update capability, TTL, record types, and zone limits. Not every DNS provider supports aliases in the same way.

## Maintaining Stable Endpoints with a Load Balancer

A common architectural pattern places a load balancer or reverse proxy in front of an instance group. Clients only know the service DNS name; backend instances can be created, replaced, or scaled without changing the client endpoint.

```mermaid
flowchart TD
    C[Client] --> D[api.example.com]
    D --> L[Load balancer]
    L --> T1[Target group]
    T1 --> A[New instance]
    T1 --> B[Existing instance]
```

An instance replacement workflow may include:

1. Create the new instance with the desired configuration and application version.
2. Register the new instance in the target group.
3. Wait for health checks to confirm the new target is healthy.
4. Shift or distribute traffic to the new target.
5. Monitor errors, latency, and business metrics.
6. Drain connections and deregister the old target.
7. Delete the old instance after confirming no traffic needs to remain.

Load balancers decouple the client endpoint from individual instance addresses, yet load balancers, listeners, target groups, and DNS themselves have lifecycles. If replacing the load balancer itself, a separate strategy is needed for preserving DNS/aliases, running in parallel, or shifting traffic in stages.

## Managing Associations as Part of the Lifecycle

A resource often has multiple external links:

- Elastic IP attached to an instance or network interface.
- Network interface attached to an instance and subnet.
- Volume attached to an instance.
- Instance registered in a target group.
- DNS record pointing to an IP or load balancer.
- Route table association attached to a subnet.
- Security group attached to a network interface.
- Certificate attached to a listener or endpoint.

If associations are overlooked, the new resource may exist without being properly wired into the system. With Terraform, model associations using dedicated resources or appropriate provider attributes and use direct references to create dependencies whenever possible.

For example, if a target group registers a new instance, the configuration must reference the new instance ID. Using a hardcoded ID or one stored in an outdated file can leave the association pointing at the replaced object.

Do not let two tools manage the same association. For instance, if Terraform creates an association while a manual script moves the IP to another instance, state and actual status can diverge. Establish a single owner for each association, or define a clear handoff and state update process when an external system performs transitions.

## Controlling Replacement Ordering in Terraform

Terraform provides lifecycle meta-arguments to control certain behaviors when replacing resources.

### `create_before_destroy`

By default, some replacements execute in destroy-then-create order. `create_before_destroy = true` instructs Terraform to create the replacement object before destroying the old object when supported by the resource/provider:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"

  lifecycle {
    create_before_destroy = true
  }
}
```

This can reduce the period with no instance running, but it does not automatically transfer IPs, DNS, volumes, or traffic. If resource names must be unique or quotas prohibit two copies from coexisting, create-before-destroy can fail. Examine related dependencies and associations before choosing it.

### `prevent_destroy`

`prevent_destroy = true` can block a plan from destroying a resource while the lifecycle rule remains in the configuration:

```hcl
resource "aws_db_instance" "primary" {
  identifier = "orders-primary"
  # Other database attributes

  lifecycle {
    prevent_destroy = true
  }
}
```

This is an extra safeguard for critical resources, not a backup plan or approval workflow. If the resource declaration is removed from the configuration, the lifecycle rule is no longer present to block deletion. Plan reviews, backups, and apply permission controls are still required.

### Direct References and `depends_on`

If an association references an attribute of the new resource, Terraform can infer ordering from the reference. Only use `depends_on` when a real dependency exists that cannot be expressed via input/output data. Both references and `depends_on` only order operations in the graph; they do not guarantee the service has reached readiness or traffic has transitioned successfully.

## Staged Replacement Strategies

For critical services, do not treat replacement as a single atomic operation. One of the following strategies can be chosen:

| Strategy | Execution | Suitable When | Risks to Control |
| --- | --- | --- | --- |
| Stop then create | Stop or delete old copy then create new copy | Resources cannot coexist and downtime is acceptable | Outage duration, recovery if creation fails |
| Create before destroy | Create new copy, verify, then delete old copy | Parallel run is possible and quotas allow | Name collisions, quotas, IPs, data, and associations |
| Blue/green | Maintain two environments, shift traffic after testing | Fast rollback needed and endpoint has a routing layer | Data synchronization, temporary cost, traffic shifting |
| Rolling replacement | Replace individual instances/small batches | Multiple replicas exist and app handles load distribution | Capacity, sessions, draining, and version compatibility |
| DNS cutover | Create new endpoint then switch DNS | Clients access via DNS and convergence time is acceptable | TTL, caching, clients holding old connections |

Select a strategy based on availability requirements, data, quotas, parallel coexistence capability, and recovery time. A change can combine multiple strategies, such as creating new targets, registering them in a load balancer, and then updating DNS after health checks pass.

## Pre-Replacement Checks

Before applying, list the identifiers and associations that will change:

| Item | Questions to Answer |
| --- | --- |
| Resource ID | What are the old ID and new ID? Which resources depend on that ID? |
| Public/private IP | Will the IP change? Does a static IP need to be kept or a network interface moved? |
| DNS | Which records need updating? How long will TTL and caches take to clear? |
| Load balancer | Is the new target healthy? When should the old target drain? |
| Association | How are EIPs, volumes, security groups, certificates, and target groups reattached? |
| Data | Is data retained, snapshotted, or replicated? |
| Access | Do permissions, firewalls, and routes allow the new resource to operate? |
| Rollback | Can traffic point back to the old IP/DNS/target? How long does the old resource stay around? |
| Ownership | Which tool or team manages each association and endpoint? |

After applying, verify both Terraform state and actual behavior: new addresses, DNS resolution, connectivity from relevant networks, health checks, logs, and service metrics. A successful plan only confirms management operations completed per the provider; it does not prove every client has moved to the new endpoint.

## Example: Replacing an Instance While Keeping the Service Endpoint

Suppose `orders-api` runs on an instance behind a load balancer. The old instance needs to be replaced with a new image.

**Disruption-prone design:** clients connect directly to the instance's public IP. When the instance is replaced, the IP may change and clients must update configurations. If DNS points straight to that IP, the record also needs updating and clients may keep using stale cached results.

**Decoupled endpoint design:** clients access `api.example.com`, DNS points to the load balancer, and the load balancer routes traffic to a target group. Terraform creates a new instance, registers the target, waits for health checks, and then removes the old instance. Client DNS does not change when only backend instances are replaced.

Before executing, the team checks target group health, capacity, session handling, database connectivity, and rollback capability. If the load balancer itself must be replaced, a separate plan is required for aliases/DNS and traffic-shifting duration.

## Common Mistakes

- **Assuming IPs remain unchanged after replacement.** Dynamic IPs can be reassigned; use stable endpoints or independently managed IP resources when genuinely needed.
- **Creating the new resource while forgetting associations.** The new instance may lack the proper EIP, volume, security group, or target group attachment.
- **Treating DNS updates as instantaneous.** Resolvers and clients may keep stale cache entries per TTL or custom policies.
- **Using `create_before_destroy` on every resource.** Some resources cannot coexist due to unique names, quotas, or platform constraints.
- **Treating `prevent_destroy` as data protection.** It does not replace backups, restore tests, and apply permission controls.
- **Switching IPs before the new endpoint is ready.** Clients may be routed to a resource not yet able to serve.
- **Letting scripts and Terraform co-manage associations.** State can cease to reflect actual bindings.
- **Not checking clients after DNS cutover.** Some clients may keep using old IPs or holding open existing connections.
- **Deleting old resources immediately after creating new ones.** Adequate verification, draining, and rollback capability windows are needed.

## Self-Check Exercise

An internal API currently runs on a virtual machine with a fixed private IP that several other systems have configured directly. The team needs to replace the virtual machine for an operating system update. Determine:

1. Can a stable DNS name be placed in front before replacement? Which clients need to migrate from IP to DNS?
2. If the IP must be kept, does the platform support managing a separate network interface or IP independently of the instance?
3. Can a new machine be created in parallel, health-checked, and then have the association transferred?
4. Which routes, security groups, certificates, volumes, and monitoring need reattaching?
5. If endpoint transition fails, how can traffic be routed back to the old machine?
6. After switching, which DNS checks, connections, logs, and metrics must be verified before deleting the old resource?

Hint: prioritize reducing client dependence on instance IPs using DNS or an intermediate endpoint. If keeping the IP is mandatory, check the platform's IP/network interface mechanisms and association transfer requirements. Shift traffic only after the new machine is ready, retain a rollback path for a defined period, and confirm actual clients have switched over.

When replacing resources, track **resource identity, IPs, DNS, and associations** together. Designing stable endpoints, transitioning links in order, checking readiness, and retaining a recovery plan enable controlled lifecycle changes without tying clients to an instance's temporary address.
