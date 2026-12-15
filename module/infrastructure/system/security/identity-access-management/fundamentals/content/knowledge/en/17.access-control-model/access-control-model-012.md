# Network-level access — Controlling access at the network layer

## 1. What problem does network-level access solve?

An invoicing system has a public API, a private database, and an administrative interface. Customers need to call the API over the Internet; the API needs to connect to the database; operators occasionally need to open administrative sessions. These three needs create three distinct communication paths. If every machine can connect to every port on every other machine, careful application login permissions still leave unnecessary exposure.

**Network-level access** controls the ability to establish or maintain communication with a network destination according to policy. Destinations can be hosts, service ports, workload groups, network segments, or resources exposed through an access gateway. Policies typically evaluate source address, destination address, protocol, port, traffic direction, and connection state. Some solutions also bind decisions to verified user, device, or workload identities.

In an IAM platform, the network layer limits **who or which component has an opportunity to reach a service endpoint**. Afterward, service-level authentication and authorization decide which actions a subject may perform on specific resources.

Examples:

- Customer devices may connect over HTTPS to the API, but have no direct path to PostgreSQL.
- The API may connect to the database port, while the API’s database account holds only needed data privileges.
- An employee signed into a VPN still needs administrative rights and compliant access conditions to open a session to production hosts.
- A notification workload may call an approved email service without needing arbitrary outbound connectivity across all internal networks.

In this article, the term refers to network access control in general. It does not refer specifically to the Remote Desktop feature named Network Level Authentication.

## 2. Network reachability and resource authorization are separate decisions

Split an invoice-read request into distinct questions:

| Control layer | Question to answer | Example condition |
|---|---|---|
| Network routing | Does traffic have a path to the service? | Route exists to the API address |
| Network policy | May this source connect to this destination and port? | Gateway allowed to call API on TCP 8443 |
| Channel protection | Can both ends establish a compliant channel? | Server certificate verification |
| Authentication | Which subject does the request represent? | Token verified, session active |
| Application authorization | May the subject perform this action on this object? | Holds read permission for invoice in matching tenant |
| Data authorization | What may the data-access account execute? | API DB account cannot run database administration |

Having a route does not mean the firewall allows it. A firewall permitting traffic does not mean the service is listening. Completing a TCP handshake does not mean TLS verification succeeded. A `200 OK` from a health check does not prove the caller may read business data.

For an operation designed to traverse every layer above, success can be modeled as:

```text
Operation succeeds
  = network path exists and service is running
    AND network policy permits
    AND channel protection requirements met
    AND authentication valid
    AND authorization matches action and resource
```

This is an analytical model for the path under review, not a rigid rule for every product. For instance, a public service may permit anonymous access to marketing pages while invoice data requires an authenticated identity.

Operations must distinguish two failure classes:

1. The user holds valid application rights yet cannot connect due to network blocks. Inspect routing and network policy—do not grant extra business roles.
2. The user connects successfully yet lacks permission to read the object. Inspect authorization decisions—do not punch firewall holes to fix the error.

## 3. Components of a network policy

A useful policy expresses concrete communication requirements rather than merely stating “allow internal systems”.

| Component | Meaning | Example in invoicing system |
|---|---|---|
| Source | Initiator of connection | `invoice-api` workload group |
| Destination | Protected service or endpoint group | `invoice-db` host group |
| Protocol | Permitted traffic protocol | TCP |
| Destination port | Service port required | 5432 |
| Direction | Relative to which enforcement point | Egress from API, ingress to DB |
| Additional conditions | Conditions actually enforced by the tool | Managed device group, workload identity |
| Lifecycle | Why it exists and when to review | Owner, justification, exception expiration |

The same connection from API to DB is **egress** from the API’s perspective and **ingress** from the DB’s perspective. Both ends may enforce different policy sets. Permitting ingress at the DB is insufficient if API egress is blocked.

Clients also use ephemeral source ports chosen by the operating system. Do not confuse ephemeral source ports with service destination ports. When writing rules for stateless filters, account for return traffic and protocol mechanics rather than opening only one direction blindly.

Metadata fields like approver, expiration date, or ticket ID may be purely administrative notes. Writing `expiresAt` into a description does not automatically make a firewall revoke access. Enforcing expiration requires tooling support or an automated workflow that removes the rule and verifies removal.

### 3.1. Where must policy inputs come from?

Addresses and labels help only when the system governs what entities receive them. For a policy permitting the `invoice-api` group, ask:

- Who can place hosts or workloads into that group?
- Who can modify labels matched by selectors?
- When workloads terminate and respawn, which bindings update?
- Can someone with policy-edit rights grant themselves access paths?

If every developer team can assign a label equivalent to “production DB client”, label-based policy grants indirect access to whoever edits labels. In IAM, permission to mutate decision inputs is itself a privilege to govern.

## 4. IP addresses are network signals, not complete identity proof

A firewall observes a connection from `10.40.8.21`. That describes the source address at the observation point; it does not prove the caller is user Lan, the accounting app, or an approved process.

Addresses and subjects diverge for many reasons:

- Multiple devices share one address behind NAT.
- Proxies or load balancers become the source IP seen by backends.
- Workload IPs change on restart.
- An allowed machine can be compromised.
- Separate private environments can reuse overlapping private IP ranges.

For example, allowlisting an office egress IP limits sources reaching an admin portal. That rule does not distinguish an operator from another client sharing the same office gateway. The admin service still must authenticate each person and check permissions.

### 4.1. CIDR ranges must be read accurately

CIDR notation denotes an address block. Wide ranges cover far more sources than a single host address. When evaluating rules, consider peered networks, VPNs, private links, and transit hubs.

`0.0.0.0/0` covers all IPv4 addresses; `::/0` covers all IPv6 addresses. They do not create routes or start services, yet rules permitting those blocks stop restricting sources by IP within that IP family.

Dual-stack systems using IPv4 and IPv6 must verify both paths. Tightening IPv4 while leaving IPv6 open fails to enforce source restrictions.

### 4.2. Forwarded headers do not create trustworthy identity

Suppose a backend receives:

```http
X-Forwarded-For: 10.40.8.21
X-User-Id: administrator
```

Header contents alone do not prove the request came from the admin network or an administrator. If external clients can supply these values and the backend trusts them verbatim, security rests on caller assertions.

When using authenticating proxies, establish trust boundaries: the backend accepts connections only from approved proxy paths, proxies sanitize client-supplied headers per explicit config, and identity propagates through verifiable mechanisms. Distinguish forwarding metadata kept for tracing from trustworthy security inputs.

## 5. Enforcement locations and properties to check

Controls can live at perimeter/inter-network firewalls, host firewalls, cloud resource policies, or container platform networking layers. Each location observes different context. Know where along the path policies enforce, especially across proxies or NAT.

NIST describes firewalls as devices or software controlling traffic flows between networks or hosts of differing security posture, placing policy authoring, testing, and management inside an operational lifecycle. [NIST SP 800-41 Rev. 1](https://csrc.nist.gov/pubs/sp/800/41/r1/final)

### 5.1. State tracking and return traffic

Stateful filters recognize return packets belonging to permitted connections. Stateless filters evaluate every direction against explicit rules. Never copy one rule set blindly between stateful and stateless systems assuming identical behavior.

Specifically on AWS: security groups are stateful; return traffic for permitted connections is handled automatically. [AWS — Security groups](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html)

By contrast, AWS network ACLs filter subnet traffic statelessly; return traffic requires matching rules. That is a property of that specific service, not a universal definition for everything named “ACL”. [AWS — Network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html)

### 5.2. Rule combination semantics decide effective access

Never assume adding a “strict” policy automatically tightens overall access.

In AWS security groups, allow rules from multiple groups attached to a resource are aggregated (unioned). Security groups lack explicit deny rules. An existing group permitting broad sources prevents adding a narrower group from restricting sources as intended. [AWS — Security group rules](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html)

Questions to check when choosing tools:

| Question to check | Why |
|---|---|
| Are rules ordered by priority? | Outcomes may depend on rule position |
| Do explicit denies exist? | Some models list only permitted flows |
| Do multiple policies union or intersect? | Attaching another policy may widen access |
| What are ingress and egress defaults? | Restricting one direction does not restrict the other |
| Which resources does the policy bind to? | A valid rule attached to the wrong target leaves gaps |
| Does traffic actually traverse the enforcement point? | Secondary endpoints can create bypasses |
| How do policy changes affect active sessions? | Existing connections may follow distinct rules |

Read semantics for the exact product and policy type. Shared terms like “network policy”, “security policy”, or “ACL” do not guarantee shared evaluation algorithms.

## 6. Network segmentation and least privilege

Segmentation divides systems into zones with distinct sensitivity and communication needs. The goal is minimizing unnecessary connectivity, especially lateral paths from a compromised component to other components.

An invoicing system design might use four zones:

1. Ingress zone: gateways or reverse proxies accepting external requests.
2. Application zone: business APIs.
3. Data zone: databases and sensitive datastores.
4. Management zone: separately controlled operational access paths.

```mermaid
flowchart LR
    U["Customer"] -->|"HTTPS"| G["Gateway"]
    G -->|"Allowed API port"| A["Invoice API"]
    A -->|"Allowed DB port"| D["Invoice DB"]
    O["Operator"] -->|"AuthN and AuthZ"| P["Admin gateway"]
    P -->|"Approved target session"| M["Admin endpoint"]
```

Arrows depict intentional designed flows for the example. The diagram omits DNS, time sync, monitoring, backups, and other dependencies; required supporting flows must also be identified before deployment.

Least privilege at the network layer means each component reaches only the destinations and services required for its function:

- Gateways reach APIs, never directly to DBs.
- APIs reach DBs and needed dependencies, never admin endpoints on arbitrary hosts.
- Test systems do not implicitly connect to production data.
- Support teams do not reach all infrastructure merely by belonging to the same company.

### 6.1. North-south vs. east-west

Traffic entering or leaving an environment is commonly called north-south. Traffic between internal components is commonly called east-west.

Strong perimeter firewalls paired with a flat internal network still allow wide lateral movement if one workload is compromised. Dividing application tiers and governing workload-to-workload flows narrows that blast radius.

**Microsegmentation** targets finer units like workload groups or individual services. It helps when IPs churn frequently, though effectiveness still depends on workload identity, who edits labels, and policy enforcement quality.

### 6.2. Egress is access too

Ingress controls limit which sources can touch a service. Egress controls limit which destinations a service can initiate contact with.

In the example, the API may need to call a payment provider; that does not mean the API needs outbound access to every Internet IP or every internal port. If the API is exploited, well-scoped egress restricts some follow-on access paths.

However, port 443 does not mean all HTTPS traffic over it is legitimate. An IP-and-port policy cannot inspect HTTPS application semantics. When requirements demand restricting to specific services or operations, examine gateway or application-layer controls and policies as well.

## 7. VPNs, identity-aware access, and Zero Trust

A VPN establishes connectivity to a network or configured routes. Depending on product, VPN establishment may bind to identity and device posture. Once connected, effective reachability still depends on routes, network policies, and authorization at target services.

Overly broad designs grant every VPN user reachability across entire production networks. Tighter designs route operators only to an admin gateway, which then authorizes sessions per specific target.

Example incident-response access flow:

```text
Operator signs in
  -> verify identity and session conditions
  -> check access permissions for target host
  -> open scoped path or session
  -> log activity per policy
  -> expire, revoke, and check live sessions
```

At every step, know which component enforces what. An “MFA succeeded” marker at login does not prove the user may administer every resource.

NIST SP 800-207 emphasizes never granting implicit trust based solely on network location or device ownership. This explains why “being on the corporate network” cannot replace authentication and authorization. [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final)

In the invoicing example, you can preserve segmentation while adding identity-aware access:

- Staff are authorized per specific application or target host.
- Devices are evaluated using posture signals the system actually collects and verifies.
- Temporary privileges carry expirations and accountable owners.
- Broad network paths are replaced by task-scoped paths.

Labeling a gateway “Zero Trust” does not prove these controls are in effect. Observe actual enforcement decisions and verify no paths bypass the gateway.

## 8. What do workload identity and mTLS add?

Address-based rules answer part of the network-source question. Workload identity represents principals like `invoice-api` or `report-service` via verifiable credentials rather than relying purely on where workloads run.

In certificate-based setups, mTLS authenticates both ends of a connection. Yet valid certificates do not automatically grant the caller every API. Services or proxies still must map verified identities to policies. TLS also does not provide business-object authorization. [IETF — TLS 1.3, RFC 8446](https://datatracker.ietf.org/doc/html/rfc8446)

Service authorization example:

```text
Verified service identity: report-service
Target service: invoice-api
Proposed operation: read data for reporting
Service permission: allowed only on approved reporting interface

End-user identity: requires separate mechanism if business rules demand it
Tenant and data scope: still enforced in the application
```

When `report-service` calls an API on behalf of an employee, the receiver must distinguish direct calling-service identity from represented end-user identity. Passing user IDs in unverified headers does not establish delegation.

NIST SP 800-207A addresses combining application, service, and user identities with network parameters for fine-grained access in cloud-native environments. [NIST SP 800-207A](https://csrc.nist.gov/pubs/sp/800/207/a/final)

In real deployments, govern the workload identity lifecycle too: who mints credentials, which services receive them, rotation mechanics, and how revocation takes effect. Identity-based policies still fail if permission to obtain that identity is too broad.

## 9. Design example: multi-tenant invoicing system

Suppose the system serves multiple organizations. Each organization is a tenant; customers must never read another tenant’s invoices. The system comprises a gateway, API, DB, and reporting service.

The table below states design intent for the example, not drop-in rules for every firewall:

| Source | Destination | Required flow | Controls at destination |
|---|---|---|---|
| Customer | Gateway | Public HTTPS | Login and function-level access control |
| Gateway | Invoice API | API service port | Request validation and gateway-channel protection |
| Invoice API | Invoice DB | TCP 5432 | DB account with required data privileges |
| Report service | Invoice API | Reporting interface | Service permission and report scope |
| Operator | Admin gateway | Approved admin path | AuthN, session checks, target access rights |
| Admin gateway | Admin endpoint | Time-limited session | OS or service-level privileges |
| Customer | Invoice DB | No direct need | Deny path |
| Test workload | Production Invoice DB | No default need | Only separately approved exceptions |

Never collapse this table into “app network can reach data network”, which grants connectivity to unrelated workloads too.

### 9.1. A valid request

A tenant A user reads invoice `A-105`:

1. Device connects to the gateway via permitted public path.
2. Gateway forwards the request to the API over the designed backend path.
3. API verifies identity or receives it through established trust boundaries.
4. API checks read permission and invoice tenant alignment.
5. API uses its granted DB account to fetch scoped data.
6. Each layer logs outcomes aligned with its role.

Network-level access contributes along communication paths; tenant decisions live where data semantics exist.

### 9.2. A cross-tenant request

A tenant A user changes the ID in the request to invoice `B-208`. Connections travel the exact same network path and API port.

Ordinary firewalls cannot tell `B-208` belongs to tenant B. The API must deny it under business rules. Even with flawless network segmentation, object-authorization bugs still leak data.

### 9.3. A compromised workload

Suppose the email-sending workload is exploited. When only `invoice-api` may reach the DB, the email workload holds no default DB path.

That is the benefit of narrowing network paths. It does not stop every incident: attackers may still probe APIs that workload can call or abuse leaked credentials. Service permissions, secrets, and application actions still require governance.

## 10. Kubernetes `NetworkPolicy` illustration

This example targets a learning environment with two namespaces:

- `billing-app`: contains Pods labeled `app: invoice-api`.
- `billing-data`: contains Pods labeled `app: invoice-db`.

The goal is restricting DB ingress to the API source while restricting API egress in this illustration to the DB. Kubernetes requires a network plugin supporting `NetworkPolicy` enforcement; creating policy objects alone does not prove traffic is filtered. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

### 10.1. Allow DB connections strictly from the right source

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-db-from-api
  namespace: billing-data
spec:
  podSelector:
    matchLabels:
      app: invoice-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: billing-app
          podSelector:
            matchLabels:
              app: invoice-api
      ports:
        - protocol: TCP
          port: 5432
```

Two selectors inside one `from` item express logical AND: Pods with matching labels inside the matching namespace. Splitting them into two list items changes the permitted source set to OR. [Kubernetes — NetworkPolicy API](https://kubernetes.io/docs/reference/kubernetes-api/networking/network-policy-v1/)

### 10.2. Restrict API egress along the sample path

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-api-to-db
  namespace: billing-app
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: billing-data
          podSelector:
            matchLabels:
              app: invoice-db
      ports:
        - protocol: TCP
          port: 5432
```

These are two learning policy snippets. They omit DNS and other API dependencies. Using service names requires paths to real DNS resolvers; never deploy samples verbatim and assume the app broke due to missing DB rights. DNS, telemetry, and external dependency flows must be added per test environment.

Allowed flows across `NetworkPolicy` objects are additive. Another policy can open extra flows; inspect both source egress and destination ingress alongside platform limits such as node-level traffic. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

Never use these two YAML snippets to claim tenants are isolated at the data layer. Pods must carry accurate labels, workload-editing rights must be governed, and DB accounts still need appropriate privileges. This is one connectivity control inside a broader design.

## 11. Administering network policies belongs to IAM too

Separate two planes:

- **Data plane**: connections traversing the system.
- **Control plane**: operations creating, editing, or removing policies governing those connections.

An employee lacking data-read rights can still create exposure if allowed to open firewall rules freely, place their workload into a trusted group, or expose an internal data network publicly.

Example indirect privilege escalation chain:

```text
Holds permission to edit allowed source group
  -> adds own machine to the group
  -> machine gains path to DB
  -> with suitable credentials, accesses data
```

Network reachability is not full data permission, yet authority to alter network paths modifies a critical prerequisite for access.

One organization for the invoicing example:

| Role | Needed scope | Needed limits |
|---|---|---|
| Application team | Propose flows needed by features | Cannot self-open arbitrary production destinations |
| Platform team | Apply approved configs | Audit trail and module scope |
| On-call operator | Temporary admin privileges | Exact host, exact task, time-bounded |
| Audit viewer | Read configs and history | Cannot also edit merely because observation is needed |
| Deployment account | Apply policies within assigned scope | Never one credential holding rights across all environments |

Privilege separation must fit organizational scale. The core invariant is including policy-modification rights when evaluating privileges and escalation paths.

## 12. Lifecycle of a network access permission

A rule standing for years may no longer fit current architecture. Manage it through a lifecycle like any other permission.

### 12.1. Request and grant

Requesters specify source, destination, protocol, port, business justification, and expiration for exceptions. Destination owners confirm necessity; authorized deployers evaluate scope and impact.

“The app doesn’t work” is a symptom, not a permission specification. Identify which exact flow is missing before widening policies.

### 12.2. Usage and observation

Compare live connections against approved intent. Unused rules may reflect retired dependencies, or missing logs/misplaced observation points.

Usage telemetry informs access reviews, yet never delete rules based solely on a brief quiet window. Valid flows may run monthly, during backups, or during failover.

### 12.3. Modification and revocation

When migrating services, decommissioning environments, or rotating staff off duties, remove corresponding paths. Do not delete only a documentation row while enforcement configs remain live.

Notably, rule updates can affect new connections and established connections differently. Urgent revocation requires verifying session handling, connection-tracking state, and policy replicas at enforcement points.

In an operational example granting 30-minute temporary access, effective expiration must answer both questions:

1. Can new sessions open after expiration?
2. How are already-open sessions handled per policy?

Base answers on actual tool behavior; never assume permission expiration automatically terminates every active connection.

## 13. Test both allowed and blocked paths

A test showing the API connects to the DB proves only one positive path. It does not prove other workloads are blocked.

For the invoicing example, build a verification matrix:

| Test | Expected design outcome | Evidence to observe |
|---|---|---|
| API calls DB on right port | Connects when DB is healthy | Connection result and relevant logs |
| Email workload calls DB | Fails to establish DB path | Source result, filter decision if logged |
| API calls unpermitted DB port | Disallowed per policy | Exact port and target, not just ping results |
| Customer calls API unauthenticated | Network connects, protected operation denied | Application auth outcome |
| Tenant A user reads tenant B invoice | Denied by object permissions | Resource-bound authorization decision |
| Expired admin account opens new session | Denied | Permission state and admin gateway logs |
| Client uses IPv6 path | Achieves identical source-restriction intent | IPv6 routes, endpoints, and policies |
| Client calls backend directly bypassing gateway | Cannot cross trust boundary | Direct-path outcome and backend config |

Verify target services are genuinely up when testing blocked paths. If the DB is down, failures from every source prove nothing about policy discrimination.

Strong test suites use paired controls: identical healthy target, protocol, and port, comparing one authorized source against one unauthorized source. For revocation tests, test new connections and established sessions separately against stated goals.

Sample policies and expectation matrices are test designs. Record verified compliance only when executed in a live environment with observed evidence; reading config files alone does not prove the data plane obeys them.

## 14. Layered troubleshooting

A timeout has more than one possible cause: routing, firewalls, non-listening services, or path issues. An immediate rejection also lacks full context on where the block occurred.

| Observation | Investigation direction | Unsupported conclusion |
|---|---|---|
| Name fails to resolve | Resolver, DNS config, path to DNS | “Missing IAM role” |
| Has IP yet TCP fails | Route, policy, listener, target health | “Definitely firewall block” |
| TCP connects yet TLS fails | Target identity, trust chain, channel config | “Already holds business permission” |
| App reports authentication error | Token, session, verification logic | “Need to open more firewall ports” |
| App rejects action | Roles, attributes, tenant, object rights | “Network is broken” |
| Only some sources connect | Source differences, NAT, proxies, policies | “All blocked sources lack valid identity” |
| New connections fail while old ones keep working | Session state and revocation mechanism | “New rule was never applied” |

HTTP status codes originate from HTTP components; ordinary packet filters do not generate HTTP `401` or `403`. A gateway may emit HTTP status codes on denial, whereas a firewall drops packets or resets transport connections. Identify which component actually produced the response.

### 14.1. Correlating network evidence with identity evidence

A useful connection record captures timestamp, source, destination, protocol, port, observation point, and allow/block decision. An IAM record captures subject, session, resource, action, decision, and policy version.

Correlating both datasets requires:

- Mapping IPs back to workloads at the exact timestamp, not solely current state.
- Identifying how proxies or NAT translated addresses.
- Propagating system-managed correlation IDs across layers.
- Synchronizing clocks and controlling log read access.
- Keeping raw tokens, passwords, and secrets out of logs.

Flow logs proving a network connection rarely identify the end user. Successful login logs do not prove a user executed a database operation either.

## 15. Access paths commonly missed

### 15.1. Internal endpoints can still be abused

Services bound solely to private addresses remain reachable by other systems with paths to them. Employee laptops, compromised workloads, or overly permissive proxies can act as intermediaries.

“Not exposed on the public Internet” describes one path category. It does not replace identifying every source that can actually reach the endpoint.

### 15.2. SSRF can borrow the application’s network reachability

If an API fetches user-supplied URLs and input handling is flawed, an attacker can coerce the API into requesting unintended targets. Those targets see the API as the source, carrying network permissions unavailable to external users.

Therefore, govern both allowed outbound destinations and URL-handling logic. Egress rules reduce some paths, yet targets remaining on allowlists can still be abused. Platform-special endpoints such as instance metadata or node services must be checked via actual platform protections; never assume all firewalls block them automatically.

### 15.3. Admin paths and application paths have different requirements

Serving customers does not require exposing administrative endpoints publicly. Mounting admin endpoints alongside application traffic may force application-tier policies when the network sees identical IPs and ports.

Separating ports or addresses enables stricter network policies. Admin endpoints still require strong authentication and authorization.

### 15.4. Health checks do not represent business permissions

A load balancer reaching a health-check endpoint proves a liveness path works, not that every API is properly exposed or end users are authorized.

When granting exceptions for monitoring, open strictly what supports monitoring. Never expose all admin endpoints merely because a monitor checks one status endpoint.

## 16. Common mistakes and mental corrections

| Mistake | Consequence | Question to reframe |
|---|---|---|
| Trusting all internal-network sources | Single compromise unlocks wide reachability | Which targets does each source truly need? |
| Using IP as sole user identifier | Confuses NAT, proxies, or shared hosts with individuals | Where is identity evidence actually verified? |
| Opening all ports to fix a connectivity error | Creates excess reachability | Which exact protocol and port does the service need? |
| Restricting ingress only | Leaves unnecessary outbound paths open | Which destinations can this workload initiate connections to? |
| Adding narrow policies while keeping broad ones | Effective access stays wide | How do all attached policies combine? |
| Reviewing YAML or configs alone | Unverified whether enforcement actually runs | Have paired control tests run on the data plane? |
| Using networking for all tenant permissions | Fails per-object checks | Which layer knows resource ownership? |
| Revoking accounts while forgetting live sessions | Granted access persists via existing sessions | Which sessions and credentials must be revoked? |

These mistakes surface when teams treat one easily observed signal as the whole access decision. Sound designs keep each layer’s responsibilities clear and govern how they connect.

## 17. Analysis exercises

### Scenario 1: VPN connects yet DB remains unreachable

An engineer signs into the VPN successfully and reports being unable to connect to the production DB. Support suggests granting DB admin roles to fix it.

**Analysis:** No evidence shows DB authorization failed. Check which routes the VPN assigns, which source IP the DB observes, network policies between both ends, and whether the DB is listening. Only if connections reach the service and the DB rejects authentication or privileges should DB permissions be examined. Never use admin roles as a generic debugging tool.

### Scenario 2: Any service with the trusted label connects

DB policy allows Pods labeled `role: trusted-client`. Yet any developer can create Pods carrying that label inside the policy-selected scope.

**Analysis:** Workload-creation or editing rights let callers place themselves into the granted source group. Review label controls, namespace governance, and workload identity issuance; selectors in policies do not guarantee trustworthy sources.

### Scenario 3: Network isolation still fails tenant isolation

Only the API can connect to the DB. A validly logged-in customer still reads another company’s invoice by changing the invoice ID in the URL.

**Analysis:** Network traffic traversed only permitted components, yet object authorization failed. The API must bind subjects to tenants and objects. You cannot infer invoice-reading rights merely because traffic crossed the gateway and the API holds DB access.

### Scenario 4: Temporary privilege removed yet session remains open

Staff received 30-minute incident-response access. After expiration, new sessions are blocked while already-open sessions continue working.

**Analysis:** Compare against stated revocation goals. If expiration must halt all active access, add session-termination and continuous-validation mechanisms. Removing permission to open new sessions alone does not meet that goal.

## 18. Capabilities learners should master

After this lesson, learners should be able to specify connectivity requirements by source, destination, protocol, port, direction, and lifecycle—and identify who may modify those policies.

When examining any access path, answer three questions separately: is the network path permitted, how is identity verified, and which actions on which resources is the subject authorized to perform? For each answer, pinpoint the enforcement point and observable evidence.

In an IAM system, network-level access shrinks reachable paths and incident blast radius. Its value is clearest when combined with user identity, workload identity, application authorization, administrative privileges, and verifiable revocation mechanisms.
