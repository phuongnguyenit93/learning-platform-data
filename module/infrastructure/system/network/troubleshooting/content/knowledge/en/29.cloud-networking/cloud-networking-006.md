# Checking Private Endpoints, Private DNS, and Managed Service Connectivity

A cloud-hosted service fails to reach object storage via `https://storeexample.blob.core.windows.net` after the enterprise deploys a **private endpoint**. DNS from the operator's laptop returns a public IP; DNS from the VM returns `10.42.7.12`; `Test-NetConnection` from the VM to that private IP times out. The application team insists "DNS is right so storage is broken," while the network team says "TCP/443 is open so it must be a certificate error." Both conclusions lack evidence: the private endpoint may still lack **approval**, a subnet network policy or firewall may be blocking, the VNet/VPC may lack a proper route, DNS may be forwarding incorrectly by source, or TCP/TLS may already work while **service identity/resource authorization** denies the API call.

This lesson belongs to the **Cloud Networking** chapter, `NETWORK_TROUBLESHOOTING` module: practicing the diagnostic sequence from symptoms and blast radius through DNS → IP/routing → TCP → TLS → HTTP/API using measurements and logs rather than guesswork. Concepts apply broadly across **AWS PrivateLink/interface VPC endpoints**, **Azure Private Endpoint/Private Link**, and **Google Cloud Private Service Connect (PSC)**, while distinguishing similar-sounding services with **different semantics** like gateway endpoints, service endpoints, and Private Google Access. Hostnames, IPs, resource IDs, and responses are illustrative; confirm tools, permissions, and features for your exact cloud, service, region, and edition/version before acting.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish a **private endpoint** from a **private network path**, **private DNS**, the **managed target service**, **gateway/service endpoints**, and **public endpoint access**.
- Explain how an application calls a **familiar public service hostname** while private resolvers return the **endpoint's private-network IP**; understand CNAMEs, A/AAAA, TTL, and split-horizon DNS.
- Verify **provisioning/approval state**, attachments/NICs/ENIs, endpoint/subresource/service associations, region/zone, and exact IPs.
- Check routing from VMs, Pods, and VPN/on-premises across VPCs/VNets/subnets/peering/transit/hubs to the endpoint and return path; recognize CIDR overlaps.
- Distinguish security groups, NSGs, NACLs, cloud firewalls, proxies/secure web gateways, service firewalls/resource policies, and IAM/Entra ID/service-account authorization.
- Use **read-only commands or bounded probes** on Windows/Linux and cloud CLIs to separate DNS, TCP, and TLS/HTTP from API authorization.
- Interpret **NXDOMAIN/SERVFAIL**, timeouts, TCP RSTs, TLS SAN/issuer failures, HTTP 403/401, cloud service error codes, and request correlation IDs.
- Collect evidence matching **exact source machine, resolver, FQDN, IP family, timestamp, private endpoint resource, and service subresource**, then propose narrow approved changes with rollback.

## 2. What Is a Private Endpoint, Actually?

In many cloud designs, managed services such as object storage, databases, key management, or messaging operate inside a **provider-side service**. A private endpoint/PrivateLink/PSC creates an **entry point with a private IP address** or forwarding target inside the customer's network to steer traffic to the service **without traversing the service's public address over standard public paths**.

However, a private endpoint **does not mean the entire path is automatically private in every architecture**, nor does it place a VM running the service into your VPC/VNet. Under the hood, the **provider manages the forwarding/data plane**; you must verify service support, endpoint association, routing, DNS, and access controls.

### 2.1. Overview Diagram

~~~mermaid
flowchart LR
  APP["Source workload<br/>VM / Pod / on-prem"] --> DNS["Source-specific DNS resolver<br/>split-horizon"]
  DNS -. "A/AAAA or alias to private endpoint" .-> APP
  APP --> ROUTE["Route / VPN / peering / hub<br/>to private endpoint IP"]
  ROUTE --> EP["Private endpoint/forwarding target<br/>10.42.7.12:443"]
  EP --> SERVICE["Managed service provider data plane<br/>storage / DB / KMS"]
  SERVICE --> AUTH["Service authz / resource policy<br/>identity, action, resource"]
~~~

**Key point:** Three **independent** conditions must be verified:

1. **Name → IP:** Did the client's actual resolver resolve the FQDN to the intended target?
2. **IP → connection:** Does the client have a valid TCP/UDP path to the private endpoint IP through the right ACLs/firewalls/routes?
3. **Connection → service:** Is the endpoint association ready, are TLS hostname/SNI right, and do API auth/resource policies permit the call?

A DNS A record returning `10.42.7.12` only supports condition 1; TCP/443 PASS does not prove condition 3; HTTP 403 can mean networking and TLS already work while service policy denies access.

## 3. Services Called "Private" That Behave Differently

| Platform | Common term | Addressing/path mechanism | Do not assume |
| --- | --- | --- | --- |
| **AWS** | **Interface VPC Endpoint / AWS PrivateLink** | Endpoint network interfaces (ENIs) with private IPs in VPC subnets; DNS may integrate per service | Not all endpoints get automatic private DNS or share the same SG |
| **AWS** | **Gateway endpoint** (for supported services) | Route table target and associated prefix list; not an ENI interface endpoint like PrivateLink | Cannot debug as an SG attached to an endpoint ENI |
| **Azure** | **Private Endpoint** | NIC/private IP in a VNet subnet connecting to a **resource and subresource/group ID** | Creating the private endpoint does not automatically configure/link DNS zones |
| **Azure** | **Service Endpoint** | Optimizes/secures VNet paths to the service's public endpoint per service | Not a private endpoint with a private subnet IP |
| **Google Cloud** | **Private Service Connect endpoint** | Consumer-side private IP/forwarding rule targeting a service or service attachment | DNS is not identically auto-configured across every service |
| **Google Cloud** | **Private Google Access** | Allows VMs without external IPs to reach Google APIs/services via its own mechanism | Not equivalent to a PSC endpoint/producer service attachment |
| **Other / multi-cloud** | PrivateLink, private ingress, service attachment | Depends on product/region/VPC capabilities | Never swap AWS CLI/semantics onto Azure/GCP |

**Capabilities vary by service and version.** Some managed databases use **integrated private access via peering/network attachment** instead of an endpoint NIC; some services require **separate endpoints per subresource**. Always ask first: **"Which exact type of private connectivity does this service use?"**

### 3.1. Endpoint, NIC/ENI, Resource, and DNS Zone Are Four Distinct Objects

~~~text
Managed service resource:  storage account / DB instance / KMS endpoint
Private endpoint object:   consumer connection/endpoint to resource/subresource
Private endpoint NIC/ENI:  private IP receiving traffic in customer network
Private DNS zone/record:   directs service hostname to resolve to that private IP
~~~

Deleting a DNS record **can leave the endpoint object intact**. Rejecting/disconnecting an endpoint **can leave the DNS record pointing to a stale private IP**. Replacing a resource's endpoint can leave clients hitting old A records due to TTL/cache or unsynchronized changes. Inspect each object separately.

## 4. Example HTTPS Journey to Storage via Private Endpoint

Suppose in Azure an application calls:

~~~text
Request URL:      https://storeexample.blob.core.windows.net/container/blob
Private DNS view: storeexample.blob.core.windows.net → alias → 10.42.7.12
Private endpoint: subnet app-pe 10.42.7.0/24, NIC 10.42.7.12
Service backend:  storage account storeexample / blob subresource
Client VM:        10.42.3.20 in VNet with valid route to endpoint
TCP:              10.42.3.20:ephemeral → 10.42.7.12:443
TLS SNI:          storeexample.blob.core.windows.net
HTTP Host:        storeexample.blob.core.windows.net
~~~

This is a **conceptual example**; the DNS alias may appear as CNAME `storeexample.privatelink.blob.core.windows.net` followed by an A record from the private zone, depending on resolver/zone design and service. Never substitute an assumed DNS chain for actual **`nslookup`/`Resolve-DnsName`** output.

### 4.1. Do Not Rewrite the URL to a `privatelink` Hostname

A standard operational rule is that the app continues calling the **official canonical hostname** such as `storeexample.blob.core.windows.net`; private DNS directs it to the endpoint IP. Calling `https://10.42.7.12` directly or rewriting URLs to private alias names can cause:

- **TLS certificate SAN/hostname mismatch** or wrong SNI.
- Wrong **Host/authority**, causing service routing to miss the right tenant/resource.
- Broken cloud SDK request signing (SigV4, service canonical host, token audience).
- Different proxy/bypass handling compared to the real app.

To isolate DNS from TCP/TLS, **keep the canonical URL hostname** and pin the IP in lab tests with `curl --resolve host:443:IP` (where tool/protocol support it) instead of disabling TLS verification.

## 5. Split-Horizon DNS: Same FQDN, Different Answers by Source

**Split-horizon DNS** returns different answers for the same hostname depending on resolver, view, or network. With private endpoints, workloads inside a VPC/VNet may receive a private IP, while an external machine not using private resolvers continues seeing the public chain/IP.

~~~mermaid
flowchart TD
  C1["VM in VNet/VPC A"] --> R1["Private view resolver A"]
  C2["On-prem via VPN"] --> FWD["Internal DNS<br/>conditional forwarder"]
  FWD --> RIN["Cloud inbound resolver<br/>if designed"]
  RIN --> R1
  C3["Laptop outside VPN"] --> PUB["Public recursive DNS"]
  R1 --> PA["FQDN → private endpoint IP<br/>10.42.7.12"]
  PUB --> PB["FQDN → public answer/chain<br/>per service"]
~~~

Saying "DNS is right" means nothing unless paired with **query source, actual DNS server queried, record type (A/AAAA/CNAME), final answer, TTL/cache, network context, and timestamp**.

### 5.1. Three DNS Patterns That Cause Mismatches

1. **Missing private view:** VPC/VNet has an endpoint but lacks a private zone record, lacks zone-network linkage, or the app queries an external resolver → receives public IP.
2. **Overly broad private zone blocking the rest:** Creating a private zone too high in the hierarchy or misconfiguring conditional forwarding causes hostnames absent from the zone to return **NXDOMAIN** instead of forwarding to public resolvers; never assume resolvers automatically "fall back to public."
3. **Split view between networks:** Client VM in VNet resolves private, while a Pod in another VNet or an on-prem resolver hits another DNS and resolves public or an **unreachable** private IP.

### 5.2. Private DNS Alone Does Not Route Packets Privately

A resolver may return `10.42.7.12` to an on-prem client while the VPN/hub/firewall lacks a route to `10.42.7.0/24`. Here **private DNS works**, yet TCP still times out. Conversely, if routing to the private endpoint works while the hostname resolves to a public IP, traffic may take public egress or be rejected by the public endpoint's firewall.

## 6. DNS Inspection Commands from the Exact Source: Windows and Linux

### 6.1. Windows: Verify Resolver, A, AAAA, and CNAME

~~~powershell
# Run on the exact Windows source machine; read-only.
Get-DnsClientServerAddress
Get-NetIPConfiguration

# Canonical hostname the app calls; use the real authorized FQDN.
Resolve-DnsName -Name storeexample.blob.core.windows.net -Type A
Resolve-DnsName -Name storeexample.blob.core.windows.net -Type AAAA
Resolve-DnsName -Name storeexample.blob.core.windows.net -Type CNAME

# Query a specific DNS server when authorized to compare views.
Resolve-DnsName -Name storeexample.blob.core.windows.net -Server 10.42.0.4 -Type A
~~~

**Note:** Many APIs publish A-only or AAAA depending on service/endpoint; "no AAAA" is not an error if the architecture is IPv4-only. `Resolve-DnsName -Server` tests the **specified resolver**, without proving the app SDK/OS process uses that resolver. Clients may have DNS caches, custom resolvers, DoH, proxy DNS, or container DNS.

### 6.2. Linux: Inspect Actual DNS and Records

~~~bash
# Only if tools are present; do not install packages in production just to debug.
cat /etc/resolv.conf
resolvectl status
getent ahosts storeexample.blob.core.windows.net

# dig shows the ANSWER chain, TTL, and responding server.
dig storeexample.blob.core.windows.net A
dig storeexample.blob.core.windows.net AAAA
dig storeexample.blob.core.windows.net CNAME

# Probe a specific resolver when policy permits.
dig @10.42.0.4 storeexample.blob.core.windows.net A
~~~

`getent` follows the **NSS resolution path** (`/etc/nsswitch.conf`, caches, hosts file); `dig` sends direct DNS queries per config or `@server`. Differing results do not mean one tool is "broken." In Kubernetes, query **from inside the exact Pod** or check Pod DNS logs, since NodeLocal DNSCache/CoreDNS/sidecars can differ from the VM host.

### 6.3. Dual-Vantage DNS Log

| Vantage | Resolver | FQDN | Example result | Interpretation |
| --- | --- | --- | --- | --- |
| VNet A VM | Cloud/custom private resolver | Service FQDN | A=10.42.7.12 | Private record used; network not yet proven |
| On-prem server | Enterprise DNS | Same FQDN | A=198.51.100.42 | Conditional forwarder/private view may be missing |
| VNet B Pod | CoreDNS → custom resolver | Same FQDN | NXDOMAIN | Missing private zone/link/forwarder or record |
| Laptop outside VPN | Public DNS | Same FQDN | Public answer | May be intended outside private DNS scope |
| VNet A VM post-change | DNS cache | Same FQDN | A=10.42.7.99 (old) | TTL/cache/stale record; compare against endpoint NIC |

`198.51.100.42` is in a **documentation TEST-NET range**, not a live endpoint to probe. In real incident logs, mask public/internal IPs per data policy.

## 7. CNAME, A/AAAA, TTL, and the Resolution Chain

Suppose private endpoint DNS resolves as:

~~~text
Client queries: storeexample.blob.core.windows.net A
  CNAME → storeexample.privatelink.blob.core.windows.net
  A     → 10.42.7.12          (from private zone view)

TLS and HTTP still use:
  SNI  = storeexample.blob.core.windows.net
  Host = storeexample.blob.core.windows.net
~~~

**A CNAME creates no route.** It merely redirects the query to a canonical name for the next lookup; a private DNS resolver must supply the private record. The final IP must match the created **endpoint NIC/ENI/forwarding rule** and exact subresource. TTL varies by zone/provider and caches; if an endpoint NIC IP changes while the private record lags, failures may hit only clients holding cached answers.

### 7.1. Do Not Lower TTLs or Flush Caches as a First Step

Changing TTLs, flushing DNS caches, editing private zones, or overriding `/etc/hosts` are **impactful actions** affecting other clients and masking misconfigurations. First:

1. Record the **DNS server** the client queries, timestamp, and observed TTL.
2. Compare the **private resolver's answer**, the **client cache's answer**, and the **current NIC/ENI IP**.
3. Check the private zone for **exact record name, type, IP, and VPC/VNet association**.
4. Check whether conditional forwarding / hybrid DNS **reaches the right private-view resolver**.
5. If changes are needed, obtain change approval and rollback, accounting for TTL during verification.

### 7.2. An Overly Broad Private DNS Zone Causes NXDOMAIN

If an enterprise creates a private zone covering all of `blob.core.windows.net` with only a record for `storeexample`, other storage accounts may **fail to resolve** through a resolver authoritative for that zone (depending on forwarding/delegation design). Use private zone naming/forwarding **recommended by the specific service** rather than shadowing the entire parent zone. For AWS/GCP, DNS models and names differ completely; **never impose Azure `privatelink` suffixes across all clouds**.

## 8. Hybrid DNS: On-Premises to Private Endpoints over VPN/Leased Lines

Private circuits or tunnels (VPN, AWS Direct Connect, Azure ExpressRoute, Google Cloud Interconnect) **do not automatically carry private DNS zone resolution** to on-prem resolvers. **Conditional forwarding** through an appropriate DNS resolver is usually required, e.g.:

- **AWS:** Route 53 Resolver **inbound endpoint** in the relevant VPC so on-prem DNS can query private zones/VPC DNS view per configuration; outbound endpoints + Resolver rules handle VPC→on-prem—the two do not replace each other.
- **Azure:** Azure DNS Private Resolver **inbound endpoint** or a managed DNS forwarder inside a VNet linked to the zones; on-prem DNS forwards the exact required zones/canonical names to the designed resolver.
- **Google Cloud:** Cloud DNS inbound server policies/forwarding/peering or a supported hybrid DNS solution; Private Service Connect DNS records/zones must attach to the right network.

These are **architectural patterns**, not one-size-fits-all recipes: each provider has specific regional scope, network associations, resolver IPs, forwarding limits, pricing, HA, and firewall port/protocol requirements. Check the exact product before configuring.

### 8.1. Hybrid DNS Verification Chain

~~~mermaid
flowchart TD
  ON["On-prem app uses enterprise DNS"] --> Q["Enterprise resolver"]
  Q --> RULE{"Conditional forwarding<br/>for needed suffix?"}
  RULE -->|"No"| PUB["May go public DNS / NXDOMAIN"]
  RULE -->|"Yes"| CLOUD["Cloud inbound resolver<br/>IP reachable over hybrid path"]
  CLOUD --> VIEW["Private zone/VPC DNS view<br/>network link/association"]
  VIEW --> REC["Private A/AAAA record<br/>pointing to active endpoint"]
  REC --> ANSW["Returns private IP to on-prem"]
  PUB --> VERIFY["Compare same FQDN on right resolver"]
  ANSW --> VERIFY
~~~

When DNS is intermittent, check **redundant inbound resolver endpoint pairs**, routing to resolver IPs, UDP/TCP 53 (TCP is required for large responses/zone behaviors), forwarding loops, and timeouts. Never assume DNS is healthy just because you can `ping` the resolver (ICMP may be blocked). A misconfigured forwarder can create **forwarding loops**, cache `SERVFAIL`, or fall back to public unexpectedly; inspect query logs with exact TTLs and transactions.

## 9. Endpoint Provisioning and Connection State: Valid DNS Does Not Mean Ready Endpoint

A private endpoint typically has **at least two critical states**:

1. **Is endpoint infrastructure provisioned and ready?** E.g., consumer-side NIC/ENI/forwarding rule has an IP address, subnet/zone, and healthy provisioning state.
2. **Has the consumer→service connection been approved?** Some private service providers or cross-account/cross-subscription links require **manual approval**; "endpoint object created" does not mean the service connection is usable.

| State / situation | Signs | How to check |
| --- | --- | --- |
| Provisioning in progress/failed | Pending/failed resource, incomplete interface | Resource state, control-plane events, quotas |
| Connection pending manual approval | DNS may exist, producer hasn't approved | Private endpoint connection status on **consumer and provider** |
| Rejected/disconnected | Old endpoint IP may linger in DNS | Connection status, resource lifecycle, DNS record |
| Approved, NIC/ENI in wrong subnet or IP | DNS points to IP unrouted from source | Endpoint NIC/ENI, IP association, subnet/route tables |
| Endpoint points to wrong service/subresource | TCP/443 reaches a target, yet API resource mismatches | Service ID, resource ID, group ID/service name, hostname |
| Endpoint in unexpected zone/region | Only certain sources/zones fail | Endpoint AZ/zone, DNS answers, reachable paths, service support |

**Responsibility boundary:** An **approved** connection proves control-plane acceptance by the provider, **not** that DNS, routes, SGs/NSGs, or IAM policies are right. Conversely, TCP timeouts alone cannot prove the provider is pending approval.

### 9.1. Endpoint Identifiers to Record in the Report

~~~text
Cloud account/subscription/project, region:
Managed resource ID and service/subresource/group:
Private endpoint ID and consumer VPC/VNet:
NIC/ENI/forwarding rule ID, subnet and private IP:
Connection status (pending/approved/rejected/...), provisioning state:
Attached SG/NSG/policy/route table, endpoint policy if supported:
Private DNS zone, record, VPC association/VNet link:
On-prem/peered clients and required FQDN/port/protocol:
~~~

Do not paste full resource IDs, keys, tokens, or connection strings into public tickets; redact per policy. **Never read secrets** to debug networking; rely on metadata and redacted verification results.

## 10. AWS: Interface VPC Endpoints and PrivateLink

With an **interface VPC endpoint**, AWS creates **endpoint network interfaces** in chosen VPC subnets with private IPs. When **private DNS** is enabled and supported by the service, standard/public DNS names for certain **AWS services** resolve to the endpoint's private IP inside that VPC's DNS context. For **customer/provider endpoint services**, DNS verification, private DNS names, acceptance, and routing semantics can differ; never assume "every PrivateLink overrides all service hostnames automatically."

### 10.1. AWS Check Diagram

~~~text
EC2 / EKS Pod / On-prem client
  ↓ DNS: Route 53 Resolver (private view/VPC associations)
  ↓ resolves AWS service hostname or endpoint-specific DNS
Endpoint ENI private IP:443
  ↓ Security Group attached to endpoint ENI
  ↓ PrivateLink service association + endpoint policy (if supported)
AWS managed service / endpoint service provider
  ↓ IAM / resource-based policy / API authorization
HTTP/API response
~~~

**Security Groups are stateful**: usually the endpoint ENI security group needs **inbound** TCP/443 from the client IP/SG, and the source SG/host firewall needs outbound. Replies are allowed by stateful tracking per SG semantics; **NACLs are stateless**, requiring explicit forward and return rules with proper ephemeral ports. Endpoints may span multiple AZs/subnets; DNS returns corresponding IPs, and clients/routes must handle them as designed.

### 10.2. AWS Read-Only Metadata Commands

~~~bash
# Example CLI authenticated to right account/region; makes no resource changes.
aws sts get-caller-identity

# Endpoint ID must come from exact account inventory; read-only.
aws ec2 describe-vpc-endpoints \
  --vpc-endpoint-ids vpce-0123456789abcdef0 \
  --region us-east-1

# Query specific ENIs from VpcEndpoints.NetworkInterfaceIds.
aws ec2 describe-network-interfaces \
  --network-interface-ids eni-0123456789abcdef0 \
  --region us-east-1

# If authorized to view Route 53 private hosted zones / Resolver:
aws route53 list-hosted-zones-by-vpc \
  --vpc-id vpc-0123456789abcdef0 --vpc-region us-east-1
~~~

IDs and region are **syntactically valid placeholders** that must be replaced from authorized sources. `describe-vpc-endpoints` reports `VpcEndpointType`, `State`, `ServiceName`, `VpcId`, `SubnetIds`, `NetworkInterfaceIds`, `Groups`, `PrivateDnsEnabled`, `DnsEntries`, and `PolicyDocument` (when present). Avoid pasting full `PolicyDocument` blocks exposing internal details into wide tickets.

### 10.3. AWS Gateway Endpoints Differ from Interface Endpoints

**Gateway endpoints** for supported AWS services route via **prefix-list destinations** and route table entries rather than creating an interface ENI+SG like PrivateLink. If `VpcEndpointType=Gateway`, inspect:

- Do route tables bound to source subnets contain the right **gateway endpoint target**?
- Do IAM/service policies/endpoint policies block the action?
- Is the client VPC/hybrid path supported by gateway endpoints (gateway endpoints normally cannot be accessed the same way from on-prem/peered VPCs as interface endpoints)?
- Service DNS and security controls follow gateway semantics—do not treat `PrivateDnsEnabled` as you would for an interface endpoint.

**Never use a PrivateLink interface diagram to draw conclusions about a gateway endpoint.**

### 10.4. Easily Confused AWS Scenarios

| Symptom | Priority question |
| --- | --- |
| EC2 in VPC A resolves private, VPC B resolves public | Does VPC B have the endpoint/private DNS association or Resolver rule? |
| On-prem resolves public while Direct Connect/VPN works | Does on-prem DNS forward to a Route 53 Resolver inbound endpoint in the right VPC? |
| Private DNS right, TCP/443 times out | Endpoint ENI SG inbound, source SG egress, NACL, route, peering/Transit Gateway? |
| Endpoint `pendingAcceptance` | Has the provider approved `AcceptanceRequired`/connection? |
| TLS/API succeeds, HTTP returns `AccessDenied` | Endpoint policy, IAM identity, resource policy, action/resource scope? |
| One endpoint IP/AZ times out, another IP PASSes | ENI subnet/SG/NACL/path and per-AZ DNS answers? |

## 11. Azure: Private Endpoint, Private DNS Zone, and Group ID

With **Azure Private Endpoint**, a managed resource such as a Storage account, SQL database, or Key Vault supports private connectivity per **subresource/group ID**. Azure creates a private endpoint NIC with a private IP in the subnet. **DNS must still be configured and linked properly**: a private endpoint in VNet A does not automatically propagate private DNS views to every VNet B or on-prem.

### 11.1. Azure Storage Example: `blob` Differs from `dfs`/`file`/`queue`/`table`

A Storage account exposes multiple endpoints/subresources such as `blob`, `dfs`, `file`, `queue`, and `table` depending on services used. If an app calls both `account.blob.core.windows.net` and `account.dfs.core.windows.net`, creating a private endpoint only for **`blob`** does not automatically cover **`dfs`** behavior. Check **which exact hostnames the SDK/API calls** and which subresources the private endpoint covers; some ADLS Gen2 operations require connecting to both `blob` and `dfs`.

| Illustrative resource/subresource | Service hostname | Common Private DNS zone |
| --- | --- | --- |
| Storage blob | `storeexample.blob.core.windows.net` | `privatelink.blob.core.windows.net` |
| Storage dfs | `storeexample.dfs.core.windows.net` | `privatelink.dfs.core.windows.net` |
| Azure Key Vault | `myvault.vault.azure.net` | `privatelink.vaultcore.azure.net` |
| Azure SQL Database | `mydb.database.windows.net` | `privatelink.database.windows.net` |

**Note:** These are common Azure public-cloud examples, **not a complete catalog**. Suffixes can differ in sovereign clouds, service providers, or across products; verify official private endpoint DNS documentation for the **exact service**.

### 11.2. Azure Read-Only CLI

~~~bash
# Confirm exact tenant/subscription (read-only).
az account show --query "{id:id,tenantId:tenantId,name:name}" -o json

# View endpoint metadata and connection state by resource group.
az network private-endpoint show \
  --resource-group rg-network --name pe-storage-blob -o json

# List authorized private DNS zones in resource group.
az network private-dns zone list \
  --resource-group rg-dns -o table

# List A records and VNet links in the zone.
az network private-dns record-set a list \
  --resource-group rg-dns --zone-name privatelink.blob.core.windows.net -o table
az network private-dns link vnet list \
  --resource-group rg-dns --zone-name privatelink.blob.core.windows.net -o table
~~~

Names are **hypothetical**, not production targets. Inspect `provisioningState`, `privateLinkServiceConnections[].privateLinkServiceConnectionState.status` or **`manualPrivateLinkServiceConnections`**, `groupIds`, `networkInterfaces`, `subnet.id`, and `customDnsConfigs` if present. Approval state may also need checking **on the managed service resource/provider side**, depending on product and permissions.

### 11.3. Finding the Exact Endpoint NIC IP

After retrieving `networkInterfaces[].id` from the endpoint output:

~~~bash
# NIC_ID is a placeholder: substitute the NIC resource ID retrieved above.
az network nic show --ids "$NIC_ID" \
  --query "ipConfigurations[].{privateIp:privateIPAddress,subnet:subnet.id}" -o json
~~~

Compare the **private NIC IP** against `Resolve-DnsName` on the client. If DNS returns `10.42.7.99` while the NIC holds `10.42.7.12`, prioritize checking **records/links/TTL/caches** instead of opening firewalls for the stale IP.

### 11.4. Network Security Policies for Azure Private Endpoints: Do Not Guess from Portal NSG Blades

Whether **NSGs and User Defined Routes (UDRs)** apply to private endpoints depends on the **subnet's private endpoint network policies setting**, VNet topology, route specificity, and feature/version. Do not assume every NSG or UDR in the endpoint subnet enforces identically to a VM NIC, nor assume they have zero effect. Check:

- Subnet `privateEndpointNetworkPolicies` and actual network policy/route-table associations.
- Which NSG inbound/outbound rules take effect in that design, plus Azure Firewall/NVA if traversed.
- Routing/peering/ExpressRoute/hub design and the return path.
- Network Watcher/flow logs/Connection Monitor within authorized scope, if enabled by the organization.

**Do not toggle subnet policies on/off just to test**: that can alter paths for many endpoints and affect security. Inspect effective rules and test traffic before modifying anything.

## 12. Google Cloud: Private Service Connect and Consumer-Side DNS

**Private Service Connect (PSC)** lets a consumer network use an **endpoint/forwarding rule with an internal IP** to reach supported **Google APIs/services** or another provider's **published service attachment**. Depending on target type (Google APIs, published service, Google-managed services), DNS and connection states **differ**:

- For **published services**, the producer owns a service attachment and can restrict/allow consumer projects/connections; the consumer endpoint holds a forwarding rule target and reserved private IP.
- For **Google APIs**, PSC endpoints and DNS have specific requirements around bundles/API domains and network reachability; creating a forwarding rule alone does not automatically redirect all `*.googleapis.com` to the new IP.
- **Private Google Access** and **Private Service Connect** are distinct features; a VM without a public IP can reach certain Google APIs via Private Google Access **without passing through the PSC endpoint you are inspecting**.
- Shared VPC, service networking, managed service producer networks, and VPC peering carry distinct constraints and routing; identify the **producer/service attachment/consumer network**.

### 12.1. Read-Only `gcloud` Commands

~~~bash
# Check project/account and VPC routing context, read-only.
gcloud config list
gcloud compute networks list --project=example-project
gcloud compute networks subnets list --project=example-project

# PSC endpoints may appear as forwarding rules; filter by exact region.
gcloud compute forwarding-rules list \
  --project=example-project \
  --regions=us-central1

# Inspect a specific forwarding rule by name/region.
gcloud compute forwarding-rules describe psc-endpoint-example \
  --project=example-project \
  --region=us-central1

# Inspect Cloud DNS managed zones / private visibility as authorized.
gcloud dns managed-zones list --project=example-project
~~~

`example-project`, `us-central1`, and `psc-endpoint-example` are placeholders. For a PSC published service, check `target` (service attachment), consumer accept/reject state on the producer side if authorized, endpoint IP, network/subnetwork, region, and DNS records in the **exact Cloud DNS private zone**. For Google APIs, check the **PSC endpoint target/bundle** rather than assuming a producer-owned service attachment.

### 12.2. PSC DNS Considerations

Suppose a service provider publishes a custom name `db.internal.example` that the consumer points via CNAME/A record to the PSC IP. If a query from a consumer VM returns a public IP or a private IP in another VPC, check:

1. **Private DNS zone visibility**: is the zone attached to the right VPC or using proper DNS peering/forwarding?
2. **Record**: exact hostname, A/AAAA, CNAME/alias chain, and TTL.
3. **Target**: actual PSC forwarding rule private IP, connection state, and region/network.
4. **Source routing**: VPC subnet, egress firewall, hybrid path, and peering/hub limits.
5. **TLS/hostname**: consumer custom domains must align with the producer's certificate/SNI/Host.

Never replace `googleapis.com` or managed service domains with arbitrary custom hostnames; SDKs may require the **canonical service hostname**, OAuth audience, and matching certificate.

## 13. Private Endpoint Routing: Same VPC/VNet, Peering, and Hub-and-Spoke

A private endpoint uses an internal IP, yet **does not automatically create end-to-end routes from every network**. Check **where the source lives**, whether a route reaches the endpoint subnet, and whether peering/transit/hybrid links propagate and accept routes.

~~~mermaid
flowchart LR
  A["VM/Pod in spoke A<br/>10.20.2.15"] --> HUB["Hub firewall/router<br/>10.40.0.0/16"]
  HUB --> B["Spoke B hosting private endpoint<br/>10.42.7.12"]
  ON["On-prem via VPN/ER/DX/Interconnect<br/>172.25.3.20"] --> HUB
  B --> S["Managed service"]
  DNS["Private DNS resolver/view"] -. "returns 10.42.7.12" .-> A
  DNS -. "forwarding per topology" .-> ON
~~~

### 13.1. Bidirectional Routing Checklist

1. **Source address:** actual VM/Pod IP, subnet, NIC, default gateway, source SNAT if any.
2. **Destination private IP:** **current** endpoint IP, not an old hostname/VIP.
3. **Source route lookup:** does the route for the endpoint IP pick local VPC/VNet, peering, transit/hub, or VPN?
4. **Intermediate networks:** VPC peering/Transit Gateway/VNet peering/Virtual WAN/NVA routes, attachment states, policies/firewalls, propagation.
5. **Forwarding/next hop:** NVAs/hub firewalls may suffer route asymmetry or missing UDRs.
6. **Return traffic:** stateful SGs/firewalls, SNAT, asymmetric return paths, provider endpoint implementation.
7. **DNS resolver IP:** in hybrid setups, **DNS query paths** and **application TCP paths** may follow different routes.

**Never assume peering is transitive.** Many platforms do not allow VPC A to transit VPC B to reach VPC C solely because A↔B and B↔C are peered; a supported transit/gateway topology is required. Similarly, DNS zone links/Resolver associations **cannot be inferred** from network peering.

### 13.2. Checking Routes on Linux and Windows

~~~bash
# Actual Linux source, read-only:
ip -br address
ip -4 route
ip -4 rule
ip -4 route get 10.42.7.12
ip -6 route
~~~

~~~powershell
# Actual Windows source, read-only:
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric
Get-NetRoute -AddressFamily IPv6

# TCP to the resolved private IP, within authorized scope.
Test-NetConnection -ComputerName 10.42.7.12 -Port 443 -InformationLevel Detailed
~~~

**Limitations:** `ip route get` on a VM reflects only guest OS routing; cloud virtual network route tables, VPC/VNet fabrics, and NVA policies sit outside it. `Test-NetConnection` proves TCP reachability to that **IP/port**, not that the managed resource, TLS, or API works.

### 13.3. CIDR Overlap with On-Prem/VPN

Example:

~~~text
Private endpoint subnet:  10.42.7.0/24
On-prem LAN:              10.42.0.0/16
Endpoint private IP:      10.42.7.12
On-prem source:           10.42.13.25/16

On-prem route lookup may treat 10.42.7.12 as on-link LAN
  → ARPs directly on local network
  → fails to send TCP SYN over VPN/ER to the endpoint.
~~~

A **more specific `/24` route through the tunnel** in the right table may alter selection, yet policy routing, source VRFs, connected routes, and route filtering must be checked in reality. Never edit routes haphazardly; durable solutions typically require **non-overlapping addresses** or engineered translation/segmentation, because neither DNS nor network fabrics can disambiguate colliding addresses automatically.

## 14. SG/NSG/NACL/Firewall: Distinguishing Stateful and Stateless

| Protection layer | Cloud examples | Key traits/limits |
| --- | --- | --- |
| **Source-side security** | EC2/VM SG, Azure NSG, GCP VPC firewall egress | Does it allow traffic from source to endpoint IP:port? |
| **Endpoint-side security** | AWS endpoint ENI SG; Azure PE subnet NSG when policy enabled | Does it allow inbound to endpoint from the right source IP/SG? |
| **Subnet stateless ACL** | AWS VPC NACL | Requires both inbound and outbound rules, plus ephemeral return ports |
| **VNet/VPC routing/firewall** | Azure Firewall/NVA, AWS Network Firewall, GCP Cloud NGFW | Depends on whether routes traverse inspection and policy matches NAT/source |
| **Service firewall** | Azure Storage public network rules, AWS resource policy, service ACL | Controls public/private access per product; do not equate with TCP firewall |
| **IAM/resource/endpoint policy** | AWS IAM, Azure RBAC/data-plane roles, GCP IAM | Denies API calls even after network and TLS succeed |

**Stateful:** AWS Security Groups track permitted flows; you do not need symmetric outbound return rules as in stateless NACLs. **Stateless:** AWS NACLs require explicit return rules covering the **client's ephemeral destination port** in the right direction for each subnet. GCP/Azure rule semantics differ—never apply one ACL model across all three clouds.

### 14.1. Example TCP Directions Through an AWS Interface Endpoint

~~~text
Client EC2 10.20.2.15:52938 → Endpoint ENI 10.42.7.12:443

Source outbound:
  TCP dst 10.42.7.12:443 permitted?

Endpoint ENI security group inbound:
  TCP/443 source 10.20.2.15 or matching SG/source range?

NACLs on source/endpoint subnets:
  Client→endpoint TCP dst 443 permitted?
  Endpoint→client TCP dst 52938 (ephemeral) permitted?

Managed service IAM / resource policies:
  Does authenticated principal have permission for operation/resource?
~~~

`10.42.7.12` belongs to an example subnet; when verifying NACLs, check **the actual subnets and both directions**. Never recommend "opening ports 1024–65535 for all sources" before confirming actual client ephemeral ranges and network policy.

### 14.2. Cloud Security Rules Are Not Proven by One "Allow" Button

Seeing TCP/443 allowed in a security group/NSG **does not prove**:

- The rule is attached to the right ENI/NIC/subnet.
- NACLs/UDRs/NVAs/routes do not drop traffic before or after.
- The private endpoint connection is approved.
- The service hostname resolves to that private IP.
- The managed service accepts the operation and identity.
- A proxy/security agent isn't redirecting requests to another IP/port.

Collect **effective rules and flow logs** at the exact scope when permitted; never toggle rules in production just to "see if it works."

## 15. Measuring TCP Without Confusing It with TLS and HTTP

### 15.1. Same Source, Two Different Targets

~~~powershell
# TCP/443 by name: depends on DNS and routing on the Windows host.
Test-NetConnection -ComputerName storeexample.blob.core.windows.net -Port 443 -InformationLevel Detailed

# TCP/443 directly to the private endpoint IP verified from NIC/ENI.
Test-NetConnection -ComputerName 10.42.7.12 -Port 443 -InformationLevel Detailed
~~~

If the FQDN resolves to a public IP and TCP PASSes, you **have not proven the private endpoint is used**. Conversely, TCP PASS to the private IP proves only a listener/forwarding path on TCP/443—**not** certificates, service resources, or API authorization.

### 15.2. Linux TCP

~~~bash
# Send a single bounded test connection to an authorized endpoint.
nc -vz -w 3 10.42.7.12 443

# TCP to hostname via the container/VM's resolver.
nc -vz -w 3 storeexample.blob.core.windows.net 443
~~~

`nc` flags vary across netcat flavors; note the version and use installed tools. An RST shows rejection by a service/proxy/router rather than proving the endpoint is pending; a timeout can come from routing/firewalls or no listener. **TCP SYN/SYN-ACK/ACK** separates destination reachability from TLS negotiation.

## 16. TLS/SNI and Cloud SDKs: Why Not Call the IP Directly?

Managed services typically rely on **canonical hostname, SNI, HTTP Host/authority, and credentials** to route and authenticate to the right resource. Once private DNS returns `10.42.7.12`, the application **still needs to call** `storeexample.blob.core.windows.net` as designed.

### 16.1. Checking TLS While Preserving Hostname

~~~bash
# Test HTTPS from the authorized VM/Pod without disabling TLS validation.
# --resolve forces curl to connect to the private IP while preserving URL hostname/SNI.
curl --noproxy '*' \
  --resolve storeexample.blob.core.windows.net:443:10.42.7.12 \
  --connect-timeout 5 --max-time 15 \
  -sS -v -o /dev/null \
  https://storeexample.blob.core.windows.net/
~~~

Use `--noproxy '*'` only in **authorized direct tests**; if policy mandates an HTTP proxy/egress gateway, do not bypass it. `curl -v` can print headers and sensitive info; avoid real tokens or pasting raw output into tickets. With storage APIs, an unauthenticated `GET /` can return **HTTP 400/403** even when DNS/TCP/TLS all work—that may be the **expected result** of an unauthenticated probe.

### 16.2. Inspecting Certificates Separately Does Not Replace API Auth

~~~bash
# TLS handshake and certificate chain metadata for exact hostname,
# in an authorized lab environment with an appropriate trust store.
openssl s_client -connect 10.42.7.12:443 \
  -servername storeexample.blob.core.windows.net \
  -verify_hostname storeexample.blob.core.windows.net \
  -brief
~~~

Depending on OpenSSL version, `-verify_hostname` and `-brief` may differ; check `openssl version`/help. Passing certificate verification proves **TLS identity/chain against the active trust store**, not that the user/service principal is authorized to read blobs or call API operations.

### 16.3. Distinguishing TLS Failures

| Signal | Direction to check |
| --- | --- |
| TCP established, TLS `unknown ca` | Client trust store, enterprise inspection CA, server chain |
| Certificate SAN mismatch | App URL/SNI/Host uses raw IP or wrong private alias, or custom domain lacks SAN |
| TLS alert right after ClientHello | TLS version/ciphers/SNI, proxy interception, managed service policy |
| Certificate valid, HTTP 403 | Identity/RBAC/resource policy/endpoint policy/public access rules, not the certificate |
| HTTP 200/206 from properly authed API | Proves only that specific operation; doesn't guarantee all subresources |

**Never use** `curl -k`, `--insecure`, `openssl -verify 0`, or disable certificate checking in SDKs to "solve" an error. That opens MITM exposure and hides root causes, especially when private endpoints pass through proxies/inspection.

## 17. HTTP/API Authorization: Private Does Not Mean Trusted

A private endpoint only alters the **network ingress path** to the service. Managed services still enforce **authentication and authorization**:

- **AWS:** Does the principal have the IAM action on the resource? Is there a **VPC endpoint policy** for that service? Does the resource-based policy enforce `aws:SourceVpce` or network-identity conditions? Are credentials, region, and service endpoint SigV4 signatures right?
- **Azure:** Does the service have public network access settings/firewall rules, data-plane RBAC/ACLs/SAS/keys/OAuth? Are the **Storage subresource (`blob`/`dfs`)** and resource ID right? Network access via PE does not grant Azure data roles.
- **Google Cloud:** Are service account/IAM permissions, PSC consumer authorization, producer service attachment access, API endpoint/audience, and service ACLs valid? An approved endpoint does not grant Google Cloud IAM roles.

### 17.1. HTTP Status: How Far Did the Network Get?

| Outcome | What usually succeeded | Inference limits |
| --- | --- | --- |
| DNS NXDOMAIN/SERVFAIL | Destination IP not resolved | Do not blame IAM or managed service outage |
| TCP timeout | DNS may have returned IP, transport stalled | Could be route/firewall/endpoint state; check packet/flow logs |
| TCP established, TLS fails | Network to a TLS endpoint likely works | Certificate/trust/SNI or middlebox still failing |
| HTTP **401** | HTTP responder returned status | Likely auth scheme/token error, not DNS |
| HTTP **403** / cloud `AccessDenied` | TCP/TLS/HTTP responder handled the request | Likely IAM/resource/endpoint policy, public network rule, or proxy 403; verify sender |
| HTTP **404** | Server/proxy parsed host/path | Wrong resource/container/path or gateway route |
| HTTP **429** | Request reached throttling point | Quota/rate limit; do not raise TCP timeouts |
| HTTP **5xx** | Responder hit upstream/backend error | Distinguish cloud-managed 5xx from app/proxy upstream 5xx |
| HTTP 2xx | Specific operation succeeded | Does not prove all regions, identities, actions, and private paths |

**Error-code source matters greatly.** Azure Storage uses response headers like `x-ms-request-id` and XML/JSON error codes; AWS S3 uses `x-amz-request-id` or `x-amz-id-2` depending on API; Google APIs return service-specific correlation metadata. Record **request ID + timestamp + operation** for server logs/support—never automatically blame HTTP 403 on a subnet firewall.

### 17.2. API Permissions Can Be Bound to Endpoints

An IAM/resource policy condition saying "allow only from private endpoint/VPC" is a **service-layer control**, distinct from SGs/NSGs. For example, with AWS IAM `aws:SourceVpce` (where service and request context support it), a request arriving over the public path even with valid credentials receives `AccessDenied`, while traffic through the allowed endpoint PASSes. Never fix 403 by opening public access or stripping policies before inspecting conditions.

### 17.3. Safe Verification Workflow

1. Use the **real application identity** or an authorized test role—never admin credentials just to prove network connectivity.
2. Pick a **low-impact read-only operation** such as List/Read/metadata where permitted; avoid DELETE/PUT in production.
3. Record FQDN, endpoint ID/private IP, HTTP status, **cloud service error code**, request ID, and client SDK version/region.
4. On 403, inspect **authorization policy, endpoint policy, and public/private access settings** for the exact resource and request context.
5. Never capture or paste access tokens, private keys, SAS tokens, connection strings, or signed URLs into tickets.

## 18. Proxies, Egress Firewalls, and SDK Endpoint Overrides

An application may use `HTTPS_PROXY`/PAC/secure web gateway while you run `Test-NetConnection` directly to the endpoint IP. When HTTPS goes through an **HTTP proxy CONNECT**, the client's TCP peer is the **proxy**, and the proxy may resolve the hostname using a different DNS view.

~~~text
App → HTTP proxy.corp.example:8080 → CONNECT storage-host:443
    → Proxy DNS view (public/private?) → managed service IP

By contrast:
App → private DNS → endpoint IP:443 → managed service
~~~

Check proxy sources:

- Env vars `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY` per process/service.
- Windows WinHTTP/WinINet proxy, PAC, browser vs. Windows Service identity.
- Java JVM properties, `.NET HttpClient`, Python `requests`, Node/Go SDK proxy settings.
- Kubernetes sidecars/egress gateways, cloud NAT/firewall proxies, and explicit SDK endpoint overrides.

**Never paste raw proxy environment variables into tickets:** they may hold `user:password` secrets. Reaching `proxy:8080` over TCP does not prove the private endpoint is reachable from the VM; getting HTTP 200 via a proxy does not prove the direct private network path works. To verify a "private data path," confirm the **actual peer, destination IP, DNS view, and proxy routing**.

### 18.1. Common Divergence Example

~~~text
Windows VM direct DNS:
  storeexample.blob.core.windows.net → 10.42.7.12

Actual application:
  HTTPS_PROXY=http://egress.proxy.corp:8080
  HTTP CONNECT storeexample.blob.core.windows.net:443

Proxy DNS:
  hostname → public service address

Outcome:
  VM Resolve-DnsName = private
  Actual app traverses proxy→public, hitting 403 from resource firewall.
~~~

**Diagnostic direction:** Check application proxy config, proxy access logs, and service error codes. Do not conclude the private endpoint is broken simply because the app sees HTTP 403; nor conclude egress meets private policy simply because the VM resolves a private IP.

## 19. Kubernetes, Containers, and Serverless: Test in the Exact Network Context

A test succeeding on a **cloud VM/node** does not guarantee a **Pod/container** or managed runtime takes the same path:

- Pods use **CoreDNS/NodeLocal DNSCache** or stub resolvers distinct from the host, which may forward `privatelink` zones to the wrong resolver.
- Pod IP/CNI egress undergoes **SNAT** to the node or egress gateway; SG-for-Pods, Kubernetes egress NetworkPolicies, and service meshes can block traffic before the cloud endpoint.
- Containers may have different proxy variables, trust stores, or custom SDK endpoint overrides than the host VM.
- A Kubernetes cluster may have the **private DNS zone linked** to the VPC/VNet properly while CoreDNS forwarding is misconfigured; compare Pod `/etc/resolv.conf`, CoreDNS config (read per permissions), and NodeLocal.
- Managed Kubernetes has **workload identities**, plus dedicated VPC endpoints for image pulls, API servers, or secret managers; do not assume identical hosts/ports across products.
- Serverless/private functions/cloud runtimes have **VPC/VNet attachments/connectors** separate from VMs; DNS and egress follow runtime configuration rather than laptop tests.

### 19.1. Inspect Pod Context First

~~~bash
# Read-only metadata and DNS for the exact source Pod; Kubernetes example.
kubectl config current-context
kubectl get pod api-abc123 -n app -o wide
kubectl get pod api-abc123 -n app -o yaml

# If exec is authorized and image contains cat:
kubectl exec -n app api-abc123 -- cat /etc/resolv.conf

# If image already has getent/curl; never install packages onto production.
kubectl exec -n app api-abc123 -- \
  getent ahostsv4 storeexample.blob.core.windows.net
~~~

`kubectl get pod -o yaml` can contain environment references, service-account names, and sensitive metadata; redact before sharing. `kubectl exec` spawns a process inside the container—use only when authorized against the right target with bounded load. For distroless images lacking tools, rely on observability logs or an approved test harness—**never escalate privileges to launch a privileged debug Pod**.

### 19.2. Relationship Between Kubernetes NetworkPolicy and Cloud Endpoints

~~~text
Source Pod → Kubernetes egress NetworkPolicy / CNI
  → Node/egress gateway, SNAT or SG for Pods
  → VPC/VNet route/firewall/NACL
  → Private endpoint NIC/ENI/forwarding target
  → Managed service authorization
~~~

For instance, a NetworkPolicy permits Pods only to `10.96.0.10:53` (DNS) and one internal DB IP. When DNS returns `10.42.7.12` for object storage, the Pod is **egress-isolated** and disallowed from sending TCP/443 to that IP. An endpoint cloud SG allowing TCP/443 **is not enough** for the Pod to emit SYN. Conversely, a NetworkPolicy allowing TCP/443 does not replace peering/VPN routes or service IAM.

### 19.3. When a Service Mesh / Egress Gateway Is Present

Requests to cloud storage may originate from a sidecar/waypoint/egress gateway, changing where DNS resolves, source identity, and outgoing IP. Split **application → proxy → endpoint** into distinct hops and collect access logs at the proper hop. Calling the private endpoint IP directly from a debug Pod bypassing the proxy will not reproduce the real app's auth, TLS, or routing.

## 20. Packet Captures and Flow Logs: Proving Where Packets Drop

When DNS and guest routes look right yet TCP times out, distinguish:

1. **Client sends no SYN**: wrong app proxy config, wrong on-link route, local firewall/NetworkPolicy, or DNS/SDK never reached TCP.
2. **Client sends SYN, no SYN-ACK arrives at client**: blocked on cloud/hybrid path, endpoint didn't receive it, provider/SG/NACL, or return path.
3. **Client receives RST**: a device/service actively rejected the connection; check RST origin and listener/policy.
4. **TCP handshake completes, TLS fails**: pivot to SNI/cert/trust/inspection rather than widening SG ports.
5. **TLS and HTTP succeed, 401/403/5xx returns**: inspect API identity/resource policy/backend instead of claiming "private route is broken" from status alone.

### 20.1. Bounded Capture on a Linux Client

~~~bash
# Only when authorized; substitute exact interface and IP.
# Limit packet count and snaplen to avoid capturing sensitive payloads.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 120 \
  'host 10.42.7.12 and tcp port 443'

# To inspect DNS queries/responses, filter on the actual resolver.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 100 \
  'host 10.42.0.4 and (udp port 53 or tcp port 53)'
~~~

A capture on the VM showing SYN leaving the guest **does not prove** the cloud virtual network forwarded it to the endpoint ENI. Pair with cloud **VPC Flow Logs, Azure flow logs/Network Watcher/Connection Monitor, or GCP VPC Flow Logs/Connectivity Tests** per product and permissions. Flow-log sampling/aggregation, managed NIC/endpoint visibility, and allow/deny semantics vary by cloud; **a missing log entry does not prove no packet existed**.

### 20.2. Two-Vantage Matrix

| Client capture | Network/security telemetry | Tentative conclusion | Insufficient to prove |
| --- | --- | --- | --- |
| No SYN | No relevant flow | App may not be dialing directly | Check proxy/runtime/route/filter/time window |
| SYN present, no SYN-ACK | Cloud flow DENY if logged | Security policy or route drop likely | Exact SG/NSG/NACL or provider without checking rules |
| SYN, SYN-ACK, ACK | Corresponding ACCEPT/allow | TCP reachability to peer proven | TLS and service IAM still unverified |
| TCP handshake + TLS alert | Flow allow | TLS SNI/issuer/version or inspection | Right service resource not yet proven |
| TCP/TLS OK, HTTP 403 | Flow allow and HTTP responder | Service auth/network restriction or proxy status | Culprit unknown from 403 alone |
| RST before TLS | Device rejected | Listener/forwarder/host/network device | Does not automatically mean "managed resource down" |

**Packet capture pitfalls:** NAT rewrites source/destination pre-/post-capture, VPN outer tunnels encrypt inner IPs, TX offload produces fake bad checksums, `-i any` duplicates frames across interfaces, and capture filters can miss target packets. Record snaplen, filter, timestamps/clock offsets, and packet-drop counters before concluding.

### 20.3. Observation Should Not Introduce Impact

Enabling cloud flow logs or Connection Monitor can **provision features or probes**, incurring cost and changing environment state. Read **already enabled telemetry** unless authorized otherwise. Never enable VPC-wide full captures or log plaintext TLS payloads/credentials indiscriminately.

## 21. Decision Flowchart When a Managed Service Fails to Connect

~~~mermaid
flowchart TD
  A["App fails to call managed service"] --> B["Lock source, FQDN, endpoint ID, UTC, cloud/region"]
  B --> DNS{"Actual DNS from source<br/>returns expected private IP?"}
  DNS -->|"No / NXDOMAIN"| D["Private zone record/link, CNAME, conditional forwarder, cache"]
  DNS -->|"Yes"| ST{"Endpoint provisioned<br/>and connection approved?"}
  ST -->|"No"| E["Resource/service/subresource/approval/ENI/PSC state"]
  ST -->|"Yes"| TCP{"TCP to exact private IP/port?"}
  TCP -->|"Timeout"| R["Source route, peering/hybrid, SG/NSG/NACL/CNI, return path"]
  TCP -->|"RST"| L["Endpoint listener/service association, RST origin"]
  TCP -->|"PASS"| TLS{"TLS verification & SNI/hostname right?"}
  TLS -->|"No"| T["Certificate/SAN/CA, proxy inspection, SDK hostname"]
  TLS -->|"Yes"| API{"HTTP/API outcome?"}
  API -->|"401/403"| P["Identity, endpoint/resource policy, service firewall, exact API error"]
  API -->|"5xx/429"| Q["Provider/service error, quota, region, backend, retry policy"]
  API -->|"2xx"| OK["Record positive evidence, test other sources/branches"]
  D --> EVID["Correlate evidence by request/time"]
  E --> EVID
  R --> EVID
  L --> EVID
  T --> EVID
  P --> EVID
  Q --> EVID
  OK --> EVID
  EVID --> CHANGE["Narrow scoped change with approval, rollback and negative tests"]
~~~

Never jump directly from "DNS returns private" to "service is down." **TCP path**, **endpoint approval**, and **service-level authorization** remain independent checkpoints.

## 22. Nine Real-World Diagnostic Scenarios

### A. Azure Private Endpoint Approved, On-Prem Still Resolves Public

**Symptom:** VMs in the VNet reach Blob via private endpoint (PASS); an on-prem app over ExpressRoute gets HTTP 403 from public-access policy, with DNS returning the public record.

**Evidence:** VMs in the VNet use a resolver linked to private zone `privatelink.blob.core.windows.net`, returning `10.42.7.12`; on-prem DNS queries forward to public resolvers instead of Azure DNS Private Resolver inbound. On-prem TCP to the private IP works only if hybrid routes/links also exist.

**Conclusion:** **Hybrid DNS forwarding/view mismatch**, no evidence of a broken endpoint NIC. **Next steps:** work with DNS/network teams to set conditional forwarding to the right zone/resolver and verify the TCP path; never enable public network access just to cure 403.

### B. Azure Storage `blob` PASSes, `dfs` FAILs

**Symptom:** SDK reads blobs successfully, yet ADLS Gen2 operations on `storeexample.dfs.core.windows.net` fail.

**Evidence:** Private endpoint has only group `blob` and DNS zone `privatelink.blob.core.windows.net`; DNS for `dfs` returns public answers or a private alias missing an IP; the service restricts public access.

**Conclusion:** **Missing private endpoint/DNS coverage for subresource `dfs`** in the design. **Next steps:** check required APIs and service support matrix, add the separate group/zone under change approval, and test both `blob` and `dfs` from the source.

### C. AWS Interface Endpoint SG Inbound Missing Source

**Symptom:** EC2 A in the same VPC resolves the service endpoint to the private ENI IP yet times out on TCP/443; EC2 B in the same subnet with a different SG succeeds.

**Evidence:** Endpoint ENI SG allows inbound TCP/443 only from EC2 B's SG; A's SG allows outbound and routing is valid; flow logs (if enabled) show matching denies.

**Conclusion:** **Endpoint-side SG inbound scope** is the strongest hypothesis. **Next steps:** request a least-privilege rule update for the exact source SG/port; avoid opening `0.0.0.0/0` or widening NACLs unnecessarily.

### D. AWS Endpoint Approved, IAM Endpoint/Resource Policy Denies

**Symptom:** Private DNS, TCP, and TLS PASS; AWS API returns `AccessDenied`/HTTP 403 for one specific role or operation.

**Evidence:** Endpoint state is `available`; ENI SG/routing OK; IAM or VPC endpoint/resource policy disallows the request's `Action`/`Resource`, potentially restricting `SourceVpce`.

**Conclusion:** **Service authorization failure**, not network reachability. **Next steps:** coordinate with IAM/security to inspect policy evaluation/CloudTrail per permissions and grant only the needed action/resource if justified; never disable the entire endpoint policy.

### E. GCP PSC Consumer Endpoint Pending Acceptance

**Symptom:** Consumer DNS returns the PSC forwarding rule's private IP; VPC routing exists, yet requests never reach the producer backend as expected.

**Evidence:** The PSC endpoint / producer service attachment requires connection acceptance; the consumer project is not yet allowed by the producer, or quota/region associations mismatch.

**Conclusion:** **Control-plane connection acceptance** is the primary suspect—do not rush to edit DNS or change IPs. **Next steps:** verify producer allowlist/approval, service attachment, IP/region, and permissions; test TCP/TLS/HTTP only once approved.

### F. VPN Subnet Overlap Makes Endpoint IP Appear On-Link

**Symptom:** Cloud VNet VMs reach endpoint `10.42.7.12`, on-prem does not; on-prem routing for that IP selects the local LAN `10.42.0.0/16`.

**Evidence:** On-prem source sends ARP for the endpoint IP on the LAN instead of sending TCP over VPN; private DNS returned `10.42.7.12` properly, yet route lookup skipped VPN.

**Conclusion:** **CIDR overlap** on-prem. **Next steps:** have the network team design approved IPAM/routing/translation; never switch DNS to public to dodge overlap when private-only is required.

### G. Endpoint NIC IP Changes, DNS A Record Stays Stale

**Symptom:** After recreating a PE, some clients time out while others still PASS.

**Evidence:** Current NIC IP is `10.42.7.12`, yet a private DNS record/cache in one zone/view still holds `10.42.7.99`; clients differ in resolvers/TTLs.

**Conclusion:** **Stale private DNS record/view.** **Next steps:** verify record owner/integration/zone links and update the source of truth under change control; never hack `/etc/hosts` onto individual hosts.

### H. VM Direct PASSes, Kubernetes Pod Blocked by Egress Policy

**Symptom:** The cluster node VM reaches the endpoint on TCP/443; Pod workloads time out.

**Evidence:** Pod private DNS is right; Kubernetes egress NetworkPolicy or CNI policy omits the private endpoint IP/TCP 443; flow verdicts log drops. The app may also have a separate sidecar/proxy.

**Conclusion:** **Pod network/identity egress restriction**, not a cloud endpoint outage. **Next steps:** open the exact Pod selector/destination/port or egress gateway per policy and verify negative tests.

### I. Proxy Routes Publicly Even Though VM DNS Returns Private

**Symptom:** Application SDK receives 403 because public network access is disabled; an operator on the same VM runs `Resolve-DnsName`, sees the private IP, and blames the cloud.

**Evidence:** App environment sets `HTTPS_PROXY`; the proxy uses a public DNS view and `CONNECT`s to the public service IP; direct VM TCP to the private endpoint still PASSes. Proxy logs confirm the actual route.

**Conclusion:** **Application proxy path mismatch.** **Next steps:** coordinate with security/proxy teams to configure proper egress/private DNS views or an approved bypass—never strip proxy settings indiscriminately to "open the network."

## 23. Simulated Lab: Correlating DNS, Routing, and Service Auth

### 23.1. Simulated Data

~~~text
Cloud: Azure, VNet app-vnet 10.42.0.0/16
Private endpoint pe-storage-blob:
  Managed resource: storeexample, group=blob
  Connection status: Approved
  Provisioning: Succeeded
  NIC IP: 10.42.7.12, subnet 10.42.7.0/24

Private DNS zone: privatelink.blob.core.windows.net
  record storeexample A=10.42.7.12
  VNet link: app-vnet

VM app source 10.42.3.20 in app-vnet:
  storeexample.blob.core.windows.net -> CNAME privatelink -> 10.42.7.12
  route to 10.42.7.12: VNet local
  Test-NetConnection 10.42.7.12:443 = PASS
  TLS SNI storeexample.blob.core.windows.net = verified
  Anonymous HTTP GET / = 403
  SDK authorized Blob GET by designated identity = 200

On-prem source 172.25.3.20, connected through ExpressRoute:
  enterprise DNS 172.25.0.53 -> public address
  TCP direct 10.42.7.12:443 = timeout
  no private-zone conditional forwarder
  no usable route to 10.42.7.0/24 over hybrid path
~~~

### 23.2. Self-Check Questions with Answers

**Q1.** Why does an anonymous HTTP 403 on the VM not prove the private endpoint is broken?

*Answer:* DNS returned the private IP, TCP connected, and TLS verified. HTTP 403 is the API response to an **unauthenticated/unauthorized** request; an SDK operation using a valid identity returned HTTP 200.

**Q2.** Does the DNS record match the endpoint NIC IP in the lab?

*Answer:* Yes, both are `10.42.7.12`. However, this proves name→IP resolution only inside `app-vnet`; clients elsewhere still need their own DNS and routing.

**Q3.** Does one source returning public and another returning private mean DNS is completely broken?

*Answer:* No; split-horizon produces different answers by design. However, if on-prem is required to be private-only, the public DNS view is a **mismatch against on-prem requirements**.

**Q4.** Will adding only a DNS conditional forwarder fix the on-prem TCP timeout?

*Answer:* Not yet. The route to `10.42.7.0/24` is also missing; resolving the private IP without a route still times out.

**Q5.** What happens if you add only the route while on-prem DNS still returns the public IP?

*Answer:* The app keeps connecting to the public IP, leaving the new private route **unused**. Both DNS and network routing must align.

**Q6.** Once DNS returns the private IP, what should TLS SNI/Host use?

*Answer:* The canonical service hostname `storeexample.blob.core.windows.net`, not an arbitrary IP or private alias.

**Q7.** What role does `curl --resolve` play in the lab?

*Answer:* Pins an IP to isolate DNS while preserving the URL hostname/SNI for TLS; it does not fix DNS or justify bypassing policies/proxies.

**Q8.** Does `Test-NetConnection IP -Port 443` PASS prove the role has permission to read storage?

*Answer:* No. TCP sends no API operation and does not check authorization.

**Q9.** If endpoint state is Pending, what do you check first?

*Answer:* Connection acceptance/provider approval, service target/subresource, and provisioning/ENI before editing DNS or firewalls.

**Q10.** Why doesn't a Blob endpoint automatically cover DFS?

*Answer:* `blob` and `dfs` are separate subresource groups/hostnames where supported; check which subresources and DNS zones the SDK uses.

**Q11.** For an AWS interface endpoint, where must SGs be checked?

*Answer:* Endpoint ENI SG inbound for source/port and source SG egress; AWS gateway endpoints use route-table/prefix-list target semantics instead.

**Q12.** Why can an AWS NACL cause timeouts even when SGs allow?

*Answer:* NACLs are **stateless**, requiring return traffic to the **client ephemeral port** in addition to TCP/443.

**Q13.** An AWS API returns `AccessDenied` only for role B; what do you investigate?

*Answer:* IAM actions/resources, endpoint policies, resource policies, and endpoint/VPC identity conditions—do not widen routes/SGs once TCP/TLS work.

**Q14.** A GCP PSC endpoint has a private IP yet connection is pending; is fixing DNS enough?

*Answer:* No. Consumer/producer connection acceptance is required for target types that mandate it, along with the right service attachment, project, and region.

**Q15.** Host VM reaches the endpoint, Kubernetes Pod times out; where do you inspect?

*Answer:* Pod DNS, CNI NetworkPolicy/egress, proxies/sidecars, SNAT/SG-for-Pods, and actual routing—never substitute a node test for a Pod.

**Q16.** The VM resolver returns the private IP, yet the app uses `HTTPS_PROXY`; does the app definitely traverse private?

*Answer:* No. The app may TCP-connect to the proxy, which then resolves the hostname to a public IP. Check proxy logs and the actual peer.

**Q17.** On-prem CIDR overlaps the endpoint subnet; what is the symptom?

*Answer:* On-prem route lookup picks LAN/on-link and ARPs for the endpoint IP instead of sending TCP through the tunnel. Capture routes + packets as evidence.

**Q18.** A DNS A record cache is stale; should you flush DNS enterprise-wide immediately?

*Answer:* No. Check the source of truth, NIC IP, record, TTL, and affected resolvers; apply approved changes and monitor propagation.

**Q19.** Is an HTTP 403 from a proxy the same as an HTTP 403 from a managed service?

*Answer:* No. Separate them via response origin, proxy logs, cloud service error codes, and request IDs.

**Q20.** Does a single passing positive test prove private endpoint HA is sufficient?

*Answer:* No. Test across designed sources/AZs/regions, DNS answers/TTLs, IP families, authenticated operations, failovers, and negative tests.

**Q21.** Why not change the app URL to `https://10.42.7.12`?

*Answer:* It breaks certificate SAN/SNI, HTTP Host/resource routing, and SDK signing/audiences.

**Q22.** Which negative tests matter after fixing?

*Answer:* Unauthorized sources and identities remain denied, public access stays blocked if private-only, proxy policies remain enforced, and TLS verification stays enabled.

## 24. Matrix Separating DNS, Networking, and API Auth

| DNS at source | TCP private IP | TLS verify | HTTP/API | Diagnostic direction |
| --- | --- | --- | --- | --- |
| NXDOMAIN | No IP yet | — | — | Zone/forwarder/record; do not edit IAM |
| Returns public | Private IP test PASS | Yes | Public path 403 | App isn't using expected private DNS/proxy path |
| Returns private | Timeout | — | — | Endpoint approval, route/SG/NSG/NACL/VPN/return path |
| Returns private | TCP PASS | FAIL | — | TLS SNI/CA/certificate/inspection |
| Returns private | TCP PASS | PASS | 401/403 | IAM/resource/endpoint policy or HTTP proxy |
| Returns private | TCP PASS | PASS | 404 | Wrong resource/URL/API route |
| Returns private | TCP PASS | PASS | 429 | Quota/rate limit |
| Returns private | TCP PASS | PASS | 5xx | Upstream/provider/backend/SDK; trace request ID |
| Returns private | TCP PASS | PASS | 2xx | Specific operation succeeded; still run negative tests |

`traceroute`/`tracert` stopping inside a cloud fabric does not prove lost connectivity: ICMP TTL exceeded may be unsupported or filtered. Prioritize route metadata, flow logs, and TCP probes to the exact endpoint/port.

## 25. 15-Step Diagnostic Runbook

1. **Lock down the incident:** source workload, account/subscription/project, region, URL/FQDN, method/port, UTC window, error/request ID, and blast radius.
2. **Classify private connectivity:** AWS interface/gateway, Azure Private Endpoint/service endpoint, GCP PSC/Private Google Access, or peering-based managed service.
3. **Lock down managed resource:** resource ID, group/subresource, canonical hostname, and actual API operation.
4. **Inspect endpoint metadata:** connection approval, provisioning, NIC/ENI/forwarding rule, IP, subnet, AZ/region, control-plane errors.
5. **Inspect DNS from exact source:** resolver, A/AAAA/CNAME chain, TTL, record IP vs. NIC/ENI; check proxy DNS view.
6. **Inspect private zones/links:** VPC association, Azure VNet link, Cloud DNS visibility/PSC records.
7. **If hybrid:** conditional forwarding/inbound resolvers, UDP/TCP 53, DNS loops, split-horizon.
8. **Identify actual app peer:** endpoint IP, public IP, or corporate proxy; does Pod/VM/service differ from environment?
9. **Inspect routing:** guest routes, VPC/VNet peering/transit/hub/UDR, VPN/ER/DX/Interconnect, CIDR overlap/return path.
10. **Inspect security:** source egress, endpoint SG/NSG, bidirectional NACL, firewall/NVA, Kubernetes CNI/NetworkPolicy.
11. **Measure TCP on exact `IP:port`:** SYN/SYN-ACK/ACK, timeout vs. RST; correlate packet/flow logs as authorized.
12. **Measure TLS keeping hostname/SNI:** SAN/issuer/chain/trust/proxy interception; never disable TLS verification.
13. **Measure API with exact identity:** safe operation, IAM/resource/endpoint policies, and service request ID.
14. **Conclude by evidence:** pinpoint the first hop diverging from design and list uneliminated competing hypotheses.
15. **Edit only after approval:** narrowest scope, owner, rollback, positive/negative tests, and monitoring.

### 25.1. Eight Questions Before Changing Any Rule

~~~text
1. Does the app actually use this private endpoint IP or a proxy/public path?
2. Are the exact process's resolver and DNS view confirmed?
3. Is the endpoint approved with the right resource/subresource?
4. Is there packet/flow evidence of a block at a specific rule or route?
5. Do proxy, VPN, NVA, CNI, or SNAT alter the source?
6. Have service error codes/IAM been checked if HTTP 403 returned?
7. Does the new rule open unintended public egress/ingress?
8. Are baseline, change approval, and rollback in place?
~~~

Never run `az network private-endpoint delete`, `aws ec2 delete-vpc-endpoints`, `gcloud compute forwarding-rules delete`, or open SG `0.0.0.0/0` just "to test." Unapproved changes can trigger outages and erode security boundaries.

## 26. Safe Changes and Layered Acceptance Testing

| Clear evidence | Change to consider after approval | Verification |
| --- | --- | --- |
| Private zone points to old NIC/ENI IP | Update DNS record/integration at source of truth | FQDN→current private IP, TTL/cache across resolvers |
| VNet/VPC lacks private DNS view | Attach zone association/link to right network | Only authorized sources receive private answers |
| On-prem DNS forwarding wrong | Scoped conditional forwarding/inbound resolver | On-prem FQDN→private, UDP/TCP 53 over tunnel |
| Endpoint approval pending | Service owner/producer approves right connection | Status approved, then DNS, TCP/TLS/API |
| AWS endpoint ENI SG blocks client | Inbound TCP from exact SG/CIDR/port | Needed clients PASS, unauthorized sources remain blocked |
| NACL lacks return rule | Balance stateless ingress/egress for exact ports | SYN/SYN-ACK/ACK succeeds without over-opening |
| Hybrid route missing | Add prefix/next hop to right route table | Private IP reachable without breaking other routes |
| App routes via public proxy | Fix proxy DNS/egress design or approved bypass | Actual peer right, public access remains restricted |
| Service `AccessDenied` | IAM/resource/endpoint policy for exact action/resource | Valid operation PASSes, other roles still denied |
| TLS SAN/issuer wrong | Fix URL/SNI/trust/chain per security review | TLS verified without insecure flag, valid hostname |

### 26.1. Positive Tests

- **Canonical** service hostname resolves via the real resolver to the **current** endpoint IP inside the exact VPC/VNet/VPN.
- Actual client TCP peer is the intended private endpoint or private egress gateway, not an unintended public proxy.
- TCP/TLS connects on the right port; hostname/SNI/certificate verification **remains enabled**.
- API executes with the exact identity and least privilege, returning a valid operation result.
- Request IDs and telemetry prove the transaction hit the intended endpoint/resource rather than a cache or another resource.

### 26.2. Negative Tests

- Source SGs/subnets/VPCs/Pods outside the allowlist remain denied unauthorized access.
- Public endpoints remain restricted when private-only is mandated; DNS fallback causes no fail-open.
- Unauthorized identities still receive `AccessDenied`.
- Proxy/egress gateway policies stay enforced without out-of-scope bypasses.
- Out-of-scope FQDNs/ports/subresources were not opened by overly broad rules.

If negative tests are not authorized in production, use a lab/test tenant or existing allow/deny logs. Never generate policy-violating traffic without authorization.

### 26.3. Regression, Fresh Connections, and HA

Endpoints can span multiple ENIs/IPs/zones or resolver endpoints. After changes:

- Test across multiple designed source subnets/AZs/regions, not just one host.
- Check multiple DNS answers and TTLs; a single unreachable IP can create seemingly random failures.
- Account for connection pools, retries, TLS session reuse, and DNS caches; use **fresh connections** when verifying route changes.
- Compare error rate and p95/p99 against baseline.
- Ensure public fallbacks and failovers introduce no out-of-policy data exfiltration paths.

## 27. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Private endpoint exists so DNS returns private in every network." | Private zones/views/associations and hybrid forwarding vary by source |
| "DNS returning private means the private route works." | Routes, SGs/NSGs/NACLs, VPNs, endpoint state, and TCP can still fail |
| "TCP/443 PASS proves the role has storage API rights." | TLS and IAM/resource authorization still need checking |
| "HTTP 403 means a firewall dropped packets." | An HTTP responder replied: IAM/resource/endpoint policy or proxy |
| "AWS gateway endpoints have ENI SGs like interface endpoints." | Gateway endpoints use route-table/prefix-list targets with different semantics |
| "Azure Service Endpoint and Private Endpoint are the same." | Service Endpoint is not a Private Link NIC private-IP endpoint |
| "PSC always auto-creates private DNS for every managed API." | PSC DNS depends on target/service/zone/consumer config |
| "Approved endpoint proves the app uses it." | The app may use public DNS, an HTTP proxy, or another route |
| "If a VM works, a Kubernetes Pod will also work." | Pods have distinct CoreDNS, CNI NetworkPolicies, proxies, and identities |
| "Peering routes mean DNS automatically knows private zones." | DNS forwarding/zone association is a separate step |
| "Changing the app URL to the private IP is cleaner." | Can break TLS SAN/SNI, Host, API signatures, and resource routing |
| "Turning on public access to test is harmless." | Opens ingress/egress and breaks private-only security posture |
| "Ping not replying means the endpoint is down." | ICMP may not be supported by the endpoint or network fabric |
| "Two peered VPCs/VNets grant transit to all spokes." | Peering/transit limits depend on provider and architecture |
| "Stateful SG means NACL doesn't need return rules." | AWS NACLs are stateless; inspect both directions |
| "A private CNAME alias is the endpoint IP." | CNAME only redirects names; private A/AAAA and real NIC/ENI IP are still required |

## 28. Multi-Team Investigation Report Template

~~~text
Incident ID, owner, UTC window, timezone/clock offset:
Cloud provider, account/subscription/project, region/zone:
Managed service, resource ID, subresource/group ID, endpoint FQDN:
Private connectivity type: AWS Interface/Gateway, Azure PE, GCP PSC...
Endpoint object ID, provisioning/approval/connection state:
Endpoint NIC/ENI/forwarding rule, private IP, subnet/AZ:
Client workload (VM/Pod/serverless/on-prem), source IP/NIC/identity:
App URL/Host/SNI, SDK version, method/action, proxy environment:
Actual DNS resolver, A/AAAA/CNAME, TTL, server/view/private zone:
Zone association/VNet link/conditional forwarder/Resolver:
Answer IP vs. NIC IP; DNS caches/views differing by source:
Source route lookup, peering/TGW/hub/NVA/UDR/VPN/DX/ER/Interconnect:
SG/NSG/NACL effective rules, cloud firewall/CNI, return path:
TCP SYN/SYN-ACK/ACK/RST/timeout, actual destination IP:port:
TLS issuer/SAN/chain/SNI/trust, verify result:
HTTP status, API error code, cloud request/correlation ID:
IAM/resource/endpoint policy, managed service network restrictions:
PCAP/flow logs source/interface/time/filter/sample limitations:
Source-by-source positive/negative comparison, IPv4/IPv6:
Supporting/falsifying hypotheses and evidence gaps:
Proposed minimal change, blast radius, security review:
Approval, backup/GitOps, rollback plan and owner:
Validation fresh requests, DNS TTL, TCP/TLS/API, negative tests:
Error rate/latency monitoring and acceptor:
~~~

### 28.1. Evidence-Based Conclusion Example

> **Symptom:** VMs in the VNet access Storage Blob via private endpoint successfully; an on-prem application over ExpressRoute receives HTTP 403. Company policy mandates private-only network access.
>
> **Evidence:** Endpoint connection is `Approved` and provisioning `Succeeded`, NIC `10.42.7.12`; private DNS zone holds the exact record linked to the app VNet. VMs resolve the canonical hostname to `10.42.7.12`, TCP/443/TLS PASS, and authorized Blob GET returns 200. The on-prem resolver returns a **public IP**, lacking conditional forwarding to the private view. Proxy/access logs show on-prem requests taking the public path and hitting service network-policy denials; no hybrid route to `10.42.7.0/24` exists yet.
>
> **Conclusion:** Two issues are isolated to on-prem **hybrid DNS forwarding** and **private TCP routing**. The VNet private endpoint already works for VMs; there is no basis to open public access or modify service IAM.
>
> **Remediation direction:** Network/DNS teams configure conditional forwarding to the private resolver for the right VNet/zone and add hybrid routing/firewall rules for `10.42.7.12:443` within approved scope. After approval, validate DNS→private IP, TCP/TLS/SNI, and Blob API 2xx with the valid identity, while confirming public paths and unauthorized identities stay denied.

## 29. Synthesis Reasoning Check

Suppose an AWS workload in VPC B calls a managed service via an **interface endpoint in VPC A** (with VPC connectivity designed between them). DNS in VPC B returns the **public service hostname answer**, while the app requires private-only access. In VPC A, the endpoint state is `available`, and the ENI security group inbound allows only the SG of a workload group in VPC A. Consider three hypotheses:

1. **VPC B DNS** does not use the private endpoint DNS view/Resolver routing properly.
2. **VPC network path/security** from VPC B to the endpoint ENI is not permitted yet.
3. **IAM/resource policy** denies the app's role/operation.

**Check sequence:** (a) from the app in VPC B, confirm the DNS resolver, actual IP answer, and proxy; (b) inspect VPC associations/Resolver and actual destination; (c) verify peering/transit/SG/routing/NACL and endpoint ENI reachability; (d) test TCP/TLS keeping hostname from the exact source; (e) only if an API response returns `AccessDenied` should IAM/endpoint policy be used as the hypothesis **for that response**. **Multiple layers can fail simultaneously**; fixing DNS will not automatically fix the SG.

**Final question:** Once DNS and SG are fixed and API requests over the private endpoint PASS, why are negative tests still required? Because overly broad rules could expose out-of-scope VPCs or identities. You must verify **unauthorized sources remain blocked, public paths do not act as automatic fallbacks**, and TLS verification remains enabled.

## 30. Key Takeaways

**A private endpoint is a private network entry point to a managed service—it does not guarantee every workload takes that path or has API permission.** Private-only connectivity requires **source-accurate private DNS views**, **valid endpoint/resource/connection state**, **routing and SGs/NSGs/NACLs/CNI for the protocol/port**, **valid TLS hostname/SNI/certificates**, and **proper service identity/resource authorization** all at once. AWS interface endpoints, Azure Private Endpoints, and Google Cloud PSC share the diagnostic mindset, yet **DNS, approval, network controls, and endpoint types are not identical**.

Remember the order: **lock source/identity/FQDN/subresource → compare DNS A/AAAA/CNAME with endpoint NIC/ENI IP → inspect private zone links/conditional forwarding in VPC/VNet/on-prem → read endpoint approval/provisioning → inspect routes/peering/VPN and SG/NSG/NACL/CNI/proxy → verify TCP handshake → TLS preserving hostname/SNI → HTTP/API auth and request ID → change only proven faulty boundaries with narrow scope, approval/rollback, and positive/negative tests**. Layer-by-layer evidence beats guessing changes to DNS, firewalls, or service policies.
