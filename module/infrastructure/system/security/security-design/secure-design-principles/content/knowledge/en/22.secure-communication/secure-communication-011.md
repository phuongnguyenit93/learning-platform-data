# Do Not Treat a Private Network as Sufficiently Trusted

## Learning objectives

After this lesson, you can:

1. Explain why **private IPs, VPCs/VNets, VPNs, subnets, cluster networks, and service discovery** provide only certain connectivity properties and **never automatically prove a caller is trustworthy or permitted to access data**.
2. Separate **network reachability**, **transport protection**, **peer authentication**, **workload identity**, **end-user identity**, **authorization**, and **data validation**.
3. Design service-to-service communication using TLS/mTLS or suitable authentication combined with **receiver-side policy** by action, resource, tenant, audience, and time.
4. Identify boundary-crossing paths via **SSRF, metadata endpoints, DNS, reverse proxies, forwarded headers, queues, caches, databases, private endpoints, east–west traffic**, and compromised workloads.
5. Implement defense in depth: network segmentation, ingress/egress restrictions, identity-based authorization, narrow credentials, auditing, rotation, and fail-secure behavior.
6. Write negative tests and architectural decisions proving a component on a private network **cannot gain privileges** solely from network location.

## 1. Scenario: an "internal" request reads another tenant's data

A multi-tenant document management application has the topology:

```text
Internet → API Gateway → Documents API → Documents Database
                          ↑
                    PDF Preview Worker
                     (private subnet)
```

Documents API accepts traffic only from the internal subnet. To cut latency, the development team skips service identity checks on that endpoint:

```http
GET /internal/documents/doc-901?tenantId=tenant-B HTTP/1.1
Host: documents.internal.example.invalid
X-User-Id: admin
X-Role: superuser
```

The handler assumes **any request arriving from an internal IP came through the Gateway**. In reality, the Preview Worker can also connect to that endpoint. When the worker parses an untrusted file and suffers remote code execution (RCE), an adversary uses the private network directly to call the API and swap `tenantId`.

Result: the connection is network-valid, yet the request **carries zero proof that any user or workload is authorized to read that document**. If the service also holds broad DB credentials, the adversary can bypass application paths too.

**Lesson:** A private network shrinks where connections can originate, yet never replaces authentication, authorization, or data ownership.

> **Design principle:** Every call crossing a trust boundary must be evaluated by **verified identity, purpose, action, and resource**. "Originated from an internal IP" is neither a role nor a grant.

## 2. What does a "private network" actually guarantee?

Networks labeled private apply controls such as non-publicly-routable addressing, routing tables, firewalls, security groups, VPCs/VNets, VPNs, or cloud private links. Those controls bring real benefits: limiting reachability, narrowing attack surface, and enforcing network-layer policy.

Yet **reachability does not equal authority**.

| Property | What a private network helps with | What a private network does not guarantee |
| --- | --- | --- |
| **Reachability** | Blocks many external sources from reaching endpoints | That every workload inside the network holds business rights |
| **Routing** | Constrains paths by routes/subnets | That routes aren't altered or subnet workloads aren't compromised |
| **Ingress filtering** | Reduces reachable ports and peers | That HTTP requests from allowed peers carry valid data |
| **Egress filtering** | Restricts some outbound targets | Zero exfiltration over already-permitted destinations |
| **Private channel** | Reduces direct Internet exposure | That data stays encrypted or unlogged by proxies/sidecars |
| **Private DNS** | Resolves service names internally | That returned names always match the right identity/authority |
| **VPN** | Authenticates/connects a device/network per config | That connected users/devices may read every resource |
| **Private endpoint** | Reaches cloud services over provider private paths | That target IAM/authorization is right or only one endpoint exists |

### 2.1. "Non-public" does not mean "only one caller"

A database exposed only inside a VPC can still be hit by every pod, job runner, build agent, or internal service if network policies and DB grants are broad. Those components have **different trust levels** despite sharing private address space.

IPs also shift over time across entities: recreated VMs, dynamic containers, NATs, proxies, load balancers, or node pools. IP allowlists help limit reachability, **yet are not stable identities for resource-permission decisions**.

### 2.2. Same network, different principals

A system may host:

- Internet-facing web APIs.
- PDF rendering workers parsing uploaded files prone to parser exploits.
- CI runners executing third-party build scripts and dependencies.
- Data pipelines ingesting partner feeds.
- Monitoring agents and service mesh sidecars.
- Control planes privileged to alter configs.

Never lump them into one "trusted internal" bucket. Each workload has distinct **purpose, data, and least privilege**.

### 2.3. Trust boundaries do not align purely with subnet boundaries

Two modules inside one pod/process can hold distinct responsibilities. Conversely, two workloads across peered VPCs can establish verified identities and scoped rights. Draw boundaries by **who owns decisions, identities, data, and actions**, not solely by CIDR blocks.

## 3. Separating six concepts commonly conflated into one

| Layer | Question answered | Example mechanisms | Not yet proven |
| --- | --- | --- | --- |
| **Network reachability** | Can packets reach the endpoint? | Firewalls, routes, security groups, NetworkPolicies | Who the caller is or what they may do |
| **Transport protection** | How is data protected on the hop? | TLS, properly configured IPsec | Resource permissions inside payloads |
| **Peer authentication** | Who is verified at the other end? | TLS server validation, mTLS client certificates | What the end user is permitted to do |
| **Workload identity** | Which process/service/job is calling? | SPIFFE-like identities, cloud workload identities, verified service account tokens | Data scope of a specific job or end user |
| **Application AuthN/AuthZ** | Which actions on which resources may the principal run? | Audience-scoped access tokens, policies/ACLs, job grants | Input safety for downstream parsers |
| **Input/output controls** | Is data well-formed, on-purpose, and for the right recipient? | Schemas, size bounds, DTO allowlists, encoding | That valid data grants caller permissions |

**Each layer addresses a slice of the threat model.** Never use network source, a header, or "mTLS is enabled" to replace the rest of the control chain.

### 3.1. Authentication is not authorization

If the Data API knows for certain the caller is `preview-worker-prod`, it knows only **which service is calling**. Returning `doc-901` still requires checking:

- Is the worker allowed to execute `document:read-for-preview`?
- Which job is this, and was it validly created and still active?
- Does the document belong to the grant's tenant/resource?
- Is this data type permitted to enter Preview Worker?
- Were permissions revoked or state changed since job creation?

A valid peer certificate can accompany an **unauthorized business request**.

### 3.2. Authenticated users still require checks at the data-owning service

Gateways normally check user sessions and rate limits. Documents API must still enforce **resource-level AuthZ**, especially when services have multiple entry points: Gateway, workers, queue handlers, admin tools, and other internal services.

"The Gateway already checked everything" breaks quickly when a new route appears or a caller connects directly over the private network.

## 4. Threat model: assume an internal workload is compromised

You need not assume an attacker owns the whole VPC. Compromising **one network-permitted component** via leaked credentials or RCE lets the adversary exercise that component's network reachability.

### 4.1. Exploitable entry points

1. File parsers/previewers or OCR workers handling user uploads.
2. Vulnerable webhook receivers or third-party integration services.
3. APIs with server-side request forgery (SSRF) fetching user-chosen URLs.
4. CI runners executing malicious dependency/install scripts.
5. Containers holding overly broad secret mounts, credentials, or runtime sockets.
6. Workload tokens or session credentials leaked in logs/traces.
7. Misconfigured proxies trusting `X-User-Id` headers from unprotected sources.
8. Compromised VPN accounts or internal corporate devices.
9. Firewall/NetworkPolicy drift away from approved baselines.

### 4.2. Lateral movement and blast radius

An RCE-compromised process typically tries to:

- Scan or connect to internal services unrelated to its job.
- Call admin endpoints protected solely by "internal-only."
- Abuse its workload IAM role or metadata service for credentials.
- Read databases/backups/object storage via shared credentials.
- Inject forged events or subscribe to sensitive topics on message brokers.
- Exfiltrate data via DNS/HTTPS or through already-allowlisted providers.
- Modify IAM/policies/service discovery if the runtime holds control-plane rights.

**A strong boundary ensures that even with the worker's network reachability, Data APIs, IAM, and storage still deny out-of-scope requests.**

### 4.3. Impact matrix

| Compromised component | Existing access to audit | Desired independent containment layers |
| --- | --- | --- |
| Preview Worker | Data API, object store, metadata/secret access | Per-job grants, narrow IAM, egress blocks, sandboxing |
| Notification Service | Email provider credentials, user lookup | Purpose-scoped gateway, quotas, recipient policy |
| CI Runner | Build artifacts, cloud federation, deploys | Workflow/ref conditions, split build/deploy, IAM, audit |
| Internal API | DB roles, queue publishing, KMS | Per-resource AuthZ, DB scoping, KMS key policies |
| VPN client | Reachability across subnets | User identity, device posture, resource authorization |
| Service mesh sidecar | mTLS keys/routing, traffic proxying | Control-plane hardening, identity policy, no shared privileges |

Never conclude **network segmentation is useless** just because it isn't sufficient alone. Segmentation blocks vast lateral movement paths; simply back it up with endpoint and data controls.

## 5. Sound data flow: demarcating where communication is protected

```mermaid
flowchart LR
    USER["External client<br/>untrusted payload"]
    EDGE["Ingress Gateway<br/>TLS + initial AuthN"]
    DOC["Documents API<br/>Resource-level AuthZ"]
    QUEUE["Broker<br/>producer/consumer ACL"]
    PREVIEW["Preview Worker<br/>dedicated identity"]
    DATA["Scoped Data API<br/>verifies job grant"]
    DB[("Documents DB<br/>scoped role")]
    STORAGE["Object Storage<br/>prefix/object policy"]
    KMS["Key/Secret Service<br/>purpose + IAM"]
    AUDIT[("Audit<br/>beyond app delete rights")]

    USER -->|"Boundary A: Internet"| EDGE
    EDGE -->|"B: verified gateway identity"| DOC
    DOC -->|"C: minimal event"| QUEUE
    QUEUE -->|"D: job reference"| PREVIEW
    PREVIEW -->|"E: mTLS/workload + job grant"| DATA
    DATA -->|"F: scoped query"| DB
    PREVIEW -->|"G: job-scoped write"| STORAGE
    DOC -->|"H: policy-bound key op"| KMS
    DOC -. "Minimal decision/outcome" .-> AUDIT
    DATA -. "Access result" .-> AUDIT
```

Edges inside the same private VPC **do not share the same trust level**. Queues check producer/consumer at broker level; Data API checks jobs and resources; databases enforce roles/query scopes; audits preserve tamper-resistant logs.

### 5.1. Per-edge policy table

| Edge | Required evidence | Check point | Bypasses to eliminate |
| --- | --- | --- | --- |
| Client → Gateway | Valid server TLS, user session/token | Gateway | Distrust self-asserted `X-Role` |
| Gateway → Documents | Gateway peer identity + tamper-resistant user context | Documents | Block direct paths trusting client headers |
| Documents → Broker | Producer identity and topic permissions | Broker | Never publish full entities/secrets |
| Broker → Worker | Consumer identity + job validity | Worker/Job Service | Distrust `tenantId` inside messages |
| Worker → Data API | Workload identity + matching audience/job grant | Data API | No raw DB admin credentials |
| Data API → DB | Narrow DB role + tenant/resource query | DB/repository | Never use DB superuser for routine calls |
| Worker → Storage | Object key/action matching job | Storage service/IAM | No bucket-wide access |
| API → KMS | Identity, key ID/purpose/action | KMS/Key Service | Never expose signing private keys |

### 5.2. Outbound data paths have boundaries too

**Ingress** governs who enters a service. **Egress** governs where a service can send data. A service listening only internally yet holding unrestricted Internet egress plus PII/credentials can still exfiltrate data if compromised.

When controlling egress, restrict **destinations, protocols, ports, workloads, purposes, and payloads** based on sensitivity. Pure IP allowlists struggle with cloud services using rotating IPs or proxies; rely on platform endpoint/policy mechanisms and verify recipient identities.

## 6. TLS for internal connections: private routes do not replace encryption and peer checks

A private link reduces exposure yet never guarantees traffic isn't observed or modified along the path. For sensitive data and service-to-service links, evaluate TLS per threat model, including **east–west** traffic.

### 6.1. TLS server authentication

When calling `https://documents.internal.example.invalid`, clients verify:

- Certificates trace to an approved trust store/CA.
- Certificate path/validity/usage match TLS policy.
- **Target hostname or identity** matches the SAN/certificate profile.
- TLS libraries enforce cryptographic checks and algorithm baselines.
- Clients never turn off certificate verification just to "call an internal IP."

A certificate signed by a trusted CA yet issued for **another host** is invalid. An open TCP connection proves nothing about the target server's identity.

### 6.2. mTLS: authenticating the client workload too

In mTLS, both sides present and verify certificates, making peer identity explicit:

```text
Notification Service                  Document Data API
    |                                      |
    |----- TLS handshake + client cert --->|
    |<---- Server certificate -------------|
    |                                      |
    | TLS verifies peer/key/identity       |
    |      (per trust policy)              |
    |                                      |
    |------ Request + scoped grant ------->|
    |                                      |
    |                    Policy checks:    |
    |                    workload ID       |
    |                    action + audience |
    |                    tenant + resource |
    |                    state + TTL       |
    |                                      |
    |<----- Minimal DTO or DENY -----------|
```

**mTLS proves peer identity as configured**, not end-user identity or permission to read a document. If all workloads share one client certificate or service identity, mTLS cannot separate compromised workloads from authorized ones.

### 6.3. Never authenticate merely by "valid cert under one CA"

A CA issues certs to hundreds of services. Data API must enforce **which exact workload** may invoke `document:read-for-preview`, not merely `certificateSignedByInternalCA == true`.

Identities carry attributes like service/workload ID, trust domain, namespace, or environment; policies bind those to **destinations and actions**. Never accept staging workloads in production simply because both share related trust anchors.

### 6.4. TLS termination is a boundary, not the disappearance of risk

```text
Client --TLS--> Gateway --mTLS or TLS--> Service --TLS--> DB
                   |
                TLS terminates;
                plaintext exists
```

Gateways, sidecars, proxies, and load balancers decrypt and re-encrypt traffic. At each point:

- Which components see plaintext and credentials?
- Who configures certs, policies, logs, and routes?
- How do downstream services receive proof of caller verification?
- Are any proxy-to-service network hops **unprotected** across a trust boundary?
- Can proxies alter or inject identity headers?

Never call a system "end-to-end encrypted" when intermediaries decrypt content and forward it elsewhere. Protecting each hop independently is valid design, provided **plaintext boundaries** are explicitly documented.

### 6.5. Disabling TLS checks is fail-open

Workarounds like `rejectUnauthorized: false`, `verify=False`, disabling hostname validation, or trusting all internal certs defeat TLS. When certificate rotations break things, fix trust chains, SANs, clocks, routing, or policies properly; never leave open-ended exemptions.

## 7. Identity-based authorization at the receiving service

After authenticating the peer, the service decides **whether to accept the concrete action**.

### 7.1. Separating caller workload from human actor

| Attribute | Suitable trusted source | Warning |
| --- | --- | --- |
| `workloadId` | Verified mTLS/client cert or workload token | Never read from external headers |
| `actorId` | Verified end-user token/session/delegation | Never take from JSON bodies or query params |
| `tenantId` | Verified membership/grant/resource ownership | Never trust caller-supplied tenants |
| `audience` | Access token/grant matching exact API and profile | Reject tokens minted for other services |
| `action` | Endpoint and use-case policy | Never let callers choose `admin` |
| `resourceId` | Validated input matched against DB/ACL | Valid ID syntax is not permission |
| `jobId` | Job record/grant from authoritative issuer | A bare job ID is not a bearer proof |

Receivers generally validate **both workload identity and end-user/job delegation** for user-initiated flows. Avoid passing full user session tokens to every worker when narrow job-specific grants suffice.

### 7.2. Example of missing authorization

```ts
// UNSAFE: any caller on the subnet can query anything.
async function internalGetDocument(req: Request) {
  const tenantId = String(req.query.tenantId);
  const documentId = String(req.params.documentId);
  return documentsRepository.findAny({ tenantId, documentId });
}
```

Even with a NetworkPolicy permitting only select pods, any compromised permitted pod can **assert arbitrary tenants** or misuse its own identity for ungranted actions.

### 7.3. Verified-authorization pattern

```ts
// Pseudocode: VerifiedCaller and VerifiedJobGrant MUST be produced by
// vetted middleware/issuers verifying crypto, profiles, and policies.
type VerifiedCaller = {
  workloadId: string;
  environment: "prod" | "staging";
};

type VerifiedJobGrant = {
  grantId: string;
  jobId: string;
  audience: "documents-data-api-prod";
  subject: string;
  action: "document:read-for-preview";
  tenantId: string;
  documentId: string;
  expiresAtMs: number;
};

async function readForPreview(
  caller: VerifiedCaller,
  rawGrant: string,
  requestedDocumentId: string
): Promise<PreviewDocumentDto> {
  if (caller.environment !== "prod" ||
      caller.workloadId !== "pdf-preview-worker-prod") {
    throw new ForbiddenError();
  }

  const grant: VerifiedJobGrant =
    await trustedGrantVerifier.verify(rawGrant, {
      issuer: "approved-job-grant-service",
      audience: "documents-data-api-prod",
      tokenType: "preview-job-grant"
    });

  if (grant.subject !== caller.workloadId ||
      grant.action !== "document:read-for-preview" ||
      grant.documentId !== requestedDocumentId ||
      !grant.tenantId ||
      Date.now() >= grant.expiresAtMs) {
    throw new ForbiddenError();
  }

  // Revocation/job state must be verified per policy.
  const active = await jobPolicy.isActiveForWorker(
    grant.grantId, grant.jobId, caller.workloadId
  );
  if (!active) {
    throw new ForbiddenError();
  }

  // Repository binds scope and state at read time.
  const doc = await scopedDocuments.readPreviewable({
    tenantId: grant.tenantId,
    documentId: grant.documentId
  });
  if (!doc) {
    throw new NotFoundOrForbiddenError();
  }
  return previewDtoMapper.allowlistedView(doc);
}
```

This snippet illustrates responsibilities, **not a complete verifier**. Use proven libraries/protocols to verify keys, signatures, issuers, audiences, token types, timestamps, and prevent token confusion. Types named `Verified...` prove nothing if constructed from unverified input.

### 7.4. Scoped queries at the data store

```sql
SELECT document_id, title, content_for_preview
FROM documents
WHERE tenant_id = :verified_grant_tenant_id
  AND document_id = :verified_grant_document_id
  AND status = 'previewable'
LIMIT 1;
```

If reads also depend on ACLs, owners, sensitivity labels, or revocation timestamps, enforce those conditions too. **Tenant predicates are necessary in many systems yet do not replace all resource policies.**

### 7.5. DB roles and service accounts independent of application code

Scoped queries catch logic bugs. Yet if Preview Worker holds database admin credentials, RCE bypasses Data API entirely. Assign restricted service accounts/DB roles; never mount high-privilege secrets or IAM onto a worker needing only `read-for-preview`.

If modules share one process and broad DB credentials, clean TypeScript interfaces create no **independent isolation against RCE**. Separate preventing code bugs from containing compromised components.

## 8. Gateways, reverse proxies, and forwarded headers

A common flaw: Gateway authenticates users and injects `X-User-Id`/`X-Tenant-Id`, while backend services blindly trust those headers assuming "only Gateway can call us."

### 8.1. Spoofed client headers

```http
GET /internal/documents/doc-901 HTTP/1.1
Host: documents.internal.example.invalid
X-User-Id: system-admin
X-Tenant-Id: tenant-B
X-Role: owner
X-Forwarded-For: 10.0.0.1
```

These headers **are mere strings** unless bound by an explicit provenance mechanism. Callers can send them from the Internet or from compromised internal workloads. `X-Forwarded-For` and "internal-looking IPs" are not AuthZ evidence.

### 8.2. When identity headers can be used safely

Gateways may pass verified identity context downstream only if:

1. Gateway **strips/overwrites** client-sent identity headers.
2. Backends accept calls solely from authenticated proxies/gateways under network policies.
3. No alternate ingress or route lets callers inject headers to reach backends.
4. Across multiple proxies, trusted hops/forwarded chains are explicitly configured and tested.
5. Backends still enforce **action, resource, tenant** per request rather than treating verified identity as limitless privilege.
6. Context resists tampering across boundaries; claims/tokens signed by a trusted issuer can help.
7. Audits record verified actors rather than logging client-asserted headers.

If workers call services directly, backends must verify worker identities/grants rather than trusting gateway-style headers.

### 8.3. Gateways do not replace endpoint protection

Topology shifts (service meshes, new load balancers, blue/green deployments) can expose paths bypassing gateways. Tests should issue **direct service requests** from unprivileged identities and confirm denial, even from VPC-internal source IPs.

## 9. Network segmentation: fewer paths, not a replacement for AuthZ

Firewalls, cloud security groups, Kubernetes NetworkPolicies, subnet ACLs, and mesh routing **reduce reachability**. They make it harder for compromised workers to reach databases, secret managers, or Admin APIs outside their mission.

### 9.1. Role-based workload policies

For example, Documents API may need:

- Ingress from approved Gateways on its application port.
- Egress to Data API, brokers, and contracted services.
- DNS resolution per cluster config.
- Zero direct paths to IAM admin APIs, metadata endpoints, backup storage, or open Internet.

Meanwhile, PDF Preview Worker needs Data API, Job Service, and scoped object storage; it **never needs Admin APIs or backup reads**.

| Workload | Needed ingress | Needed egress | Prohibited per task |
| --- | --- | --- | --- |
| Gateway | Clients via protected entry points | Approved public/backend APIs | DB, KMS admin, backups |
| Documents API | Policy-approved Gateway/service callers | Scoped DB/Data API, broker, required key ops | Unneeded control-plane IAM admin |
| Preview Worker | Approved job/broker or orchestrator flow | Job/Data API, output store | DB admin, raw signing keys, unrestricted egress |
| Notifications | Authorized Event/Job Service | Notification Data API, approved provider gateway | Documents DB, admin control plane |
| Analytics | Approved dataset/event projections | Analytics store | Raw Documents DB by default |
| CI build | Approved source/dependency/artifact repos | Build-scoped artifact publish | Production DB secrets/IAM modification |

### 9.2. Illustrative Kubernetes NetworkPolicy

This example selects **Documents API** in namespace `documents` and permits only **Gateway pods** from namespace `edge` on port 8443. Egress reaches only `data-api` in the same namespace on port 8443 plus cluster DNS. Adapt selectors, namespace labels, ports, and DNS for real clusters.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: documents-api-minimal-connectivity
  namespace: documents
spec:
  podSelector:
    matchLabels:
      app: documents-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: api-gateway
      ports:
        - protocol: TCP
          port: 8443
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: data-api
      ports:
        - protocol: TCP
          port: 8443
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Example limitations:**

- Policies take effect only when the **CNI/network policy engine supports and enforces them**. Never assume security just because YAML applied.
- DNS labels and traffic paths vary by cluster; NodeLocal DNSCache or alternative DNS setups require matching rules.
- This snippet omits egress to brokers/KMS/providers; if required, add **minimal approved destinations/ports** rather than opening everything.
- Traditional Kubernetes NetworkPolicies govern network peers/ports only; they **do not check HTTP actions, URL paths, users, tenants, TLS certificates, or token audiences**.
- Check special paths like `hostNetwork`, egress gateways, and CNI enforcement details; never assume node or metadata traffic is blocked identically to pod-to-pod traffic.
- Policies select pods inside a namespace; they do not block unchosen workloads or external direct paths.

### 9.3. Port 443 alone does not mean all HTTPS is permitted

An egress rule `0.0.0.0/0:443` can be described as "HTTPS only," yet an RCE-compromised worker can still connect out on port 443 to exfiltrate data.

When domain/URL/provider-level egress control is required, use egress gateways or cloud/CNI FQDN/identity policies alongside DNS, redirect, SNI/hostname, and proxy checks. Never confuse port filtering with **content or purpose filtering**.

### 9.4. Test both blocked and allowed connections

- Valid Gateway reaches Documents API over TLS.
- Unauthorized Pod in the same cluster calling Documents API fails at network **or** AuthN/AuthZ.
- Preview Worker attempting connections to Admin API/DB admin fails per policy.
- Documents API still resolves DNS and reaches needed Data API.
- Policy rollouts avoid outages that tempt operators into disabling controls.

A network deny proves protection on one path; **endpoints must still reject unauthorized requests whenever connections succeed or alternate paths exist**.

## 10. Private endpoints, peering, and VPNs: boundaries remain

Cloud private endpoints/PrivateLink, VPC peering, dedicated interconnects, and VPNs route traffic over private infrastructure. They never grant data permissions or verify **which application** may invoke an operation.

### 10.1. Three layers of a cloud private endpoint

1. **Network path:** from where do routes, endpoints, security groups, DNS, and gateways allow connections?
2. **Service identity:** does the client verify the **exact target service** via TLS, endpoint identity, or provider mechanisms?
3. **IAM/data authorization:** which principal may call APIs, use keys, read buckets/objects, or query databases?

An app able to reach an object-storage private endpoint must still fail `GetObject` if IAM/resource policies withhold access. If a bucket lets every role in the account read data, private endpoints do not fix it.

### 10.2. Peering does not merge into one "mega trust domain"

Two peered VPCs/VNets may belong to different teams, environments, or organizations. Never treat all addresses across peered networks as one identity.

Clarify:

- Which routes are permitted across peering?
- Source/destination and network policies on both sides?
- Where are TLS peer identities and workload principals verified?
- Do cloud IAM/cross-account roles enforce matching audience/external identity conditions?
- Can transitive reachability leak into unintended third networks?
- If peering persists after a partnership ends, how is access revoked?

### 10.3. VPNs are entry gates, not blanket authorization

VPNs authenticate users or devices and assign internal IPs. Once connected:

- Users still need authorization per application, repository, and database.
- Devices can be infected with malware post-VPN authentication.
- Users on the same VPN IP range must not auto-receive admin roles.
- Departing staff must be revoked at identity and resource layers, not just VPN configs.

**Private connectivity limits exposure** while resource servers still defend assets via application permissions.

## 11. DNS and service discovery: resolving a name proves no authority

Names like `payments.internal` or `db.svc.cluster.local` are **inputs for finding endpoints**, not proof an endpoint is trustworthy.

### 11.1. Failure modes

- Incorrect, stale, or modified DNS records by config-privileged actors.
- Service name pointing to a newly spun pod lacking proper identity.
- DNS search paths resolving unexpected targets.
- Containers using custom DNS configs bypassing intended resolvers/policies.
- TLS clients disabling hostname checks to call resolved IPs.
- Service discovery returning a staging endpoint to a production caller.
- Internal names used in AuthZ rules like `host.endsWith(".internal")`.

### 11.2. Verification at the connection layer

Sound sequence:

1. Service resolves target via discovery configured from trusted sources.
2. Client establishes a **protected channel** to the endpoint.
3. Verify **server name/identity** per trust policy, never trusting returned IPs alone.
4. Send credentials only with matching audience for the verified target.
5. Receiver authenticates caller and authorizes resource/action.
6. Monitor drift across endpoint/route changes and test wrong-identity cases.

Even with internal DNS and valid TLS, guard against **confused deputy** calls forcing a service to reach unintended destinations.

## 12. SSRF and metadata endpoints: bypassing the private network

**Server-Side Request Forgery (SSRF)** occurs when a network-privileged service calls destinations controlled by lower-trust input. Adversaries need not reach the private network directly; they pivot through a server **already sitting inside the private network**.

### 12.1. Arbitrary URL fetching example

```ts
// Anti-pattern: attacker controls destination.
async function importFromUrl(inputUrl: string) {
  const response = await httpClient.get(inputUrl);
  return documentParser.parse(response.body);
}
```

If the server can reach admin endpoints, DB HTTP gateways, or metadata services, client-sent URLs reach resources inaccessible from the Internet.

### 12.2. Controls to verify

| Component | Risk | Mitigations |
| --- | --- | --- |
| Scheme | `file:` or unexpected protocols | Permit approved schemes only |
| Hostname | Target swapped for internal service | Purpose-based destination allowlists, egress gateways |
| DNS | DNS rebinding or shifts between validate and connect | Enforce policy on actual connected IP, egress policies |
| IP | Loopback, private/link-local/metadata IPv4 or IPv6 | Enforce network/IP rules across both address families |
| Port | Hitting admin ports instead of provider APIs | Port/service allowlists |
| Redirect | Public URL redirects to forbidden internal target | Disable redirects or check **every hop** |
| Credentials/headers | Token for host A forwarded to host B | Attach credentials only after verifying exact audience/target |
| Response | Huge files, zip bombs, malicious parsers | Size/time caps, sandboxing, content validation |
| Proxy | HTTP proxy routing diverges from app checks | Enforce policy at real connection/egress layer |

Never trust simple prefix checks like `url.startsWith("https://trusted.example")`, because authority parsing, userinfo, encoding, redirects, and DNS alter real destinations.

### 12.3. Cloud metadata endpoints are not public data

Many platforms expose instance/workload metadata at special endpoints; some endpoints/flows yield identities or credentials per platform config. Ensure:

- Unneeded services cannot reach metadata endpoints.
- Use **provider-supported** metadata protections suited to your environment; never assume one IP rule fits all clouds.
- Constrain IAM roles attached to instances/workloads; leaked metadata credentials must hold least privilege.
- Enforce egress/network/isolation so SSRF cannot reach internal endpoints easily.
- Never run open URL fetchers returning arbitrary responses to users.

Switching metadata endpoints to token-required or hop-limited versions **does not replace** fixing SSRF and minimizing cloud roles.

### 12.4. Prefer resource IDs over URLs wherever possible

Instead of arbitrary `sourceUrl`, Document Service can accept an authorized `uploadId` or `documentId`, using **server-generated object keys** to read approved storage.

The worker then needs zero Internet egress or metadata access. When external URL fetching is truly required, isolate a narrow, sandboxed fetcher and strictly constrain destinations and outputs.

## 13. Egress and preventing exfiltration

If a compromised workload can read legitimate sensitive data and make arbitrary outbound HTTPS calls, private networks restrict **inbound paths only**, failing to stop exfiltration.

### 13.1. Scoping egress by task

```mermaid
flowchart LR
    PREVIEW["Preview Worker<br/>needs no Internet"]
    DATA["Scoped Data API"]
    OBJ["Approved Output Store"]
    GATE["Controlled Egress Gateway<br/>identity + destination policy"]
    PROVIDER["Approved Provider"]
    ATTACK["Unapproved external target"]

    PREVIEW -->|"job grant"| DATA
    PREVIEW -->|"write scoped object"| OBJ
    GATE -->|"approved payload"| PROVIDER
    PREVIEW -. "DENY" .-> ATTACK
    PREVIEW -. "Needs no direct provider access" .-> GATE
```

This is a target diagram; drawing DENY lines does not enforce them. Enforcement requires real IAM/egress policies/routes/proxies and negative tests.

### 13.2. Exfiltration paths even without arbitrary egress

A worker can still leak data via:

- Permitted providers if endpoints, recipients, or payloads are manipulated.
- Queues/event topics readable by broader consumers.
- Log/trace agents shipping telemetry externally.
- Object storage if able to write public objects/buckets.
- DNS queries or allowed protocols misused as tunnels.
- Internal services with broader egress acting as **confused deputies**.

Check **recipient authorization, payload allowlists, destinations, quotas, and audits**. Network denials add one layer without replacing application-level egress controls.

### 13.3. Egress gateways hold privilege too

An egress proxy may hold provider API keys, routing power, or plaintext visibility. Constrain it:

1. Verify caller identity.
2. Permit only approved methods/operations—never act as an open proxy.
3. Resolve destinations from trusted configs; govern redirects/DNS/IPs.
4. Enforce payload schemas/projections, stripping excess fields.
5. Enforce quotas, timeouts, retries/idempotency, and secret-free logging.
6. Prevent runtime workloads from altering proxy policies or target lists.

If a proxy checks only hostnames while letting callers pick arbitrary payloads and URL paths, it may fail to stop leaks through an arbitrary upload API on that provider.

## 14. Service meshes: identities and policies are not "auto-secure"

Service meshes aid mTLS, workload certs, traffic policies, and service telemetry. Yet **deploying a mesh never solves authorization automatically** if configs let every workload call every method.

### 14.1. Questions when running a mesh

- Which traffic actually **traverses proxies** and receives mesh protection? Are direct pod IPs/`hostNetwork`/bypasses possible?
- Which mTLS mode runs: strict or plaintext fallback?
- Under what identity are workload certs minted; do namespaces/service accounts match?
- Do peer policies constrain exact workloads, actions, and routes?
- Do authorization policies check service identities, JWT claims, or both?
- Does the data-owning service still enforce resource-level AuthZ?
- When sidecars crash, do Pods or services fail open?
- Who holds rights to edit mesh policies/control planes and issue certs?
- Are plaintext/logs/traces protected at proxies?

### 14.2. Common mistakes

A mesh enforces cluster-wide mTLS yet lets any service in the trust domain call `/admin/*`. Connections authenticate properly, yet **permissions remain overly broad**.

Another mistake: protecting Pod traffic via sidecars while leaving a bypass route where the app never checks callers; once mesh config drifts, the boundary vanishes.

Never rely **solely** on a proxy if sensitive data can be reached another way; Data APIs checking resources/grants on receipt remain essential.

### 14.3. Certificate automation means governing authority

Automated cert issuance/rotation helps, yet requires protecting **issuers, workload registration/attestation, trust domains, and issuance policies**. If a workload can enroll as Admin API's identity, it passes peer authentication under a stolen identity.

**Never treat a valid cert under an internal CA as blanket permission.** Certs authenticate identity within policy limits; business permissions remain the receiving endpoint's decision.

## 15. Queues and async communication also cross trust boundaries

A message on an internal-subnet broker is not authoritative merely because the network is internal. Messages can come from multiple producers, be redelivered, replayed, tampered with in buggy code, or consumed after permissions shift.

### 15.1. Broker ACLs differ from job permissions

A broker may authenticate producer `document-api-prod` to publish to `preview.requested`. That **does not prove** a given message requesting `doc-901` is a valid job.

```json
{
  "eventType": "document.preview.requested.v1",
  "eventId": "evt-2001",
  "jobId": "job-901"
}
```

Consumers should treat `jobId` as a **reference**, fetching authoritative job details with their own workload identity and validating tenant, resource, action, expiry, and status. A self-asserted job ID **is not an authorization token**.

### 15.2. Risks of treating queues as "internal systems"

| Situation | Issue | Required controls |
| --- | --- | --- |
| New consumer subscribes to all topics | Receives unneeded data | Topic ACLs, minimal schemas/payloads |
| Staging producer publishes to production | Forged production events | Identity/env isolation, broker policies |
| Message carries `role: admin` | Worker trusts self-asserted rights | Job/actor grant checks at consumer |
| Message replayed | Re-exports documents or duplicates effects | TTL/job state, idempotency, event IDs |
| DLQ stores full payloads | Copies sensitive data into another store | Redaction, ACLs, retention, audit |
| Producers share one secret | Cannot trace which producer sent | Per-workload credentials/identities |
| Broker unavailable | Consumer uses DB admin "temporarily" | Bounded retries/outbox, never fail-open |

### 15.3. Consumers enforce complete mediation

A schema-valid message from an authenticated producer can still target a revoked resource. Consumers must verify **current state** or approved snapshot/delegation policies before reading data.

Avoid sending full user access tokens over queues unless jobs truly require them. When using delegated tokens/grants, bind audience, resource, scope, expiry, and revocation. Securing the queue never replaces data authorization.

## 16. Databases, caches, and object storage on private networks

A database sitting in a private subnet **is not inherently safe** if multiple workloads share an account able to read or mutate everything.

### 16.1. Shared DB credentials erase boundaries

```text
Notification Service ---+
Preview Worker ---------+---- DB_USER=app_shared ----> Documents DB
Analytics ---------------+       SELECT all tenants
Document API ------------+       UPDATE all documents
```

Even when firewalls admit only internal services, every process holding `app_shared` holds identical DB power. An RCE in Notification Service can dump all contracts; an "internal" source IP shrinks zero SQL privileges.

Better approaches:

- **Data-owning APIs** enforce action/resource/tenant for consumers.
- Document Service's DB account holds only needed privileges, never superuser by default.
- Where workloads query DBs directly, provision **separate roles/schemas/views**, query limits, and audits.
- **Row-Level Security** can supplement where supported, watching bypass roles, connection contexts, and how tenant context is set.
- Never place tokens/DB passwords in queues or HTTP responses; govern secret mounts.

### 16.2. RLS still relies on assumptions to verify

If connection pools use a DB role able to set arbitrary `tenant_id` session variables and run arbitrary SQL, an RCE process can swap tenant context. Stronger isolation may need dedicated data services enforcing rights independently, per-tenant roles, or strict DB controls.

**RLS does not replace threat modeling credentials and contexts.** Test cross-tenant queries using the real runtime identity/DB role rather than just reading sample SQL.

### 16.3. Private-subnet caches can still serve wrong users

Cache key `document:<id>` fails when IDs or ACLs depend on tenants/users. A response authorized for user A can be served to user B if a shared cache lacks permission separation.

```ts
// Anti-pattern: cache key lacks permission scope.
const unsafeCacheKey = "document:" + documentId;

// Cuts cross-tenant leaks, yet still needs per-user ACL checks.
const scopedCacheKey =
  "tenant:" + verifiedPrincipal.tenantId +
  ":document:" + documentId;
```

With per-user ACLs, enforce authorization at response time or use cache segmentation, policy versions, and proper invalidation. An "internal" cache does not mean every consumer shares equal rights.

### 16.4. Private object storage does not replace object authorization

A private-endpoint bucket still leaks data if workers hold `GetObject` across all prefixes or can mint signed URLs for other tenants' objects.

Storage owners must verify **server-issued object keys/paths, actions, workload identities, job grants, expiries, and recipient rights**. Signed URLs are bearer capabilities; keep them out of broad logs/forwards. Upon permission revocation, know how long signed URLs linger and whether gateway rechecks are needed.

## 17. Identities and tokens crossing multiple hops

Typical chain:

```text
User → Gateway → Documents API → Job Service → Worker → Data API
```

Design bugs include forwarding raw user access tokens across every service, or letting middle services fabricate `X-User-Id` headers assuming downstream hops can deduce permissions.

### 17.1. Per-hop evidence

| Hop | What is authenticated? | What is authorized? |
| --- | --- | --- |
| User → Gateway | User session/access token for client/API | Allowed to call entry point |
| Gateway → Documents | Gateway/verified forwarded context | Resource-level policy at Documents |
| Documents → Job Service | Documents workload identity + actor context | Allowed to create job for that resource |
| Job Service → Worker | Workload receiving job/lease | Job active and task type permitted |
| Worker → Data API | Worker identity + delegated job grant | Action, tenant, document, expiry, revocation |
| Data API → DB | DB role/access policy | Query scope and matching data |

**Never share one token across all audiences** when services hold distinct privileges. An access token from the right issuer minted for Documents API is invalid at Admin API.

### 17.2. Never confuse ID tokens with access tokens

In OIDC, ID tokens prove authentication sessions to clients—they are not API tokens for every resource server. APIs need **use-case-appropriate token types and verification profiles**, checking issuer, audience, signatures/keys, timestamps, and scopes.

A validly signed token with `aud=web-client` or `aud=other-api` must be rejected at Data API when policy expects a different audience.

### 17.3. Delegation instead of "running as admin"

Rather than handing Document Service admin credentials to workers, Job Service can mint a **narrow grant**: `subject=pdf-preview-worker-prod`, `aud=document-data-api-prod`, `action=read-for-preview`, `resource=tenant-A/doc-901`, `expiresAt`, `jobId`.

Data API verifiers check grants against **trusted sources and state**. Never trust a self-asserted JSON object with matching fields; verify authentic proof and issuer policy.

### 17.4. Auditing actor and executor

Audits should distinguish:

- **Actor**: initiating user/process.
- **Executor**: executing workload.
- **Issuer**: grant or credential minter.
- **Resource/action**: document and operation.
- **Decision/outcome**: granted or denied, succeeded or failed.

If every DB query logs `user=app_shared`, teams lose end-actor accountability. Auditing never requires logging raw user tokens; record verified IDs and controlled correlations.

## 18. Certificates, credentials, and permissions require lifecycles

Secure communication demands sustained ops: automated key/cert rotation, policy updates, workload revocation, and issuer-compromise incident plans.

### 18.1. Changes that can weaken boundaries

| Change | Risk | Control |
| --- | --- | --- |
| New root/intermediate CA | Trusts unintended workloads | Review trust anchors, constraints, identity mappings |
| Service renamed/moved namespace | Policy permits old and new identities indefinitely | Migrate, deprecate, test blocking old identity |
| Certificate expired | Outage pushes ops to disable verify | Planned rotation, expiry alerts |
| Workload token leaked | Adversary abuses service privileges | Short credential TTLs, revoke, audit, blast-radius limits |
| Issuer JWKS rotated keys | New tokens fail validation if stale cache | Controlled refresh; never trust unknown keys blindly |
| Role/IAM broadened | Consumer gains new DB/KMS/metadata rights | Policy-as-code, reviews, drift detection |
| Proxy/mesh policy changed | Plaintext or bypass paths emerge | Live traffic tests and staged rollouts |
| User/job revoked | Unexpired tokens/grants keep working | Revocation semantics, TTLs, resource rechecks |

### 18.2. Rotation vs. revocation

- **Rotation** swaps keys/certs/credentials on schedule, often with overlap.
- **Revocation** stops verifiers/resource servers from accepting compromised credentials.
- **Trust removal** drops an issuer/CA/role from trust relationships, affecting wider scopes.

Deleting a secret from a vault does not stop stolen copies if targets keep accepting old credentials. Enforce revocation **at the permission decision points**.

### 18.3. Handling TLS when services error

On invalid certificates or hostname mismatches, systems must never:

```ts
// Anti-pattern: disabling certificate checks to work around an outage.
const unsafeTlsOptions = {
  rejectUnauthorized: false
};
```

Classify chain/SAN/clock/key/trust-store failures, fix issuers/registrations/rotation, or roll back properly. Rehearse fail-secure behavior in staging so ops never faces pressure to "turn off security to stay up."

### 18.4. Policy modification differs from service usage

Runtime workloads generally never need privileges to:

- Add issuers/root CAs to trust stores.
- Grant `admin` roles to service accounts.
- Disable mTLS/NetworkPolicies.
- Modify KMS key policies or export private keys.
- Delete audit logs or shorten retention.

Control-plane admin rights require **separation of duties**, approvals, and audits. If an RCE-compromised worker can edit the policies guarding itself, boundaries collapse.

## 19. Fail securely when networks, identities, or policies fail

| Error | Protective behavior | Fail-open anti-pattern |
| --- | --- | --- |
| Invalid TLS certificate | Refuse connection to unverified peer | Disable certificate verification |
| Service identity unverifiable | Deny sensitive data or actions | Allow because private IP |
| Wrong-audience or expired token | Reject per profile/token policy | Skip audience checks on internal APIs |
| Job grant/policy timeout | Grant no unverified reads | Run as `admin` or trust payload `tenantId` |
| Overly strict NetworkPolicy | Adjust policy via review to restore needed connectivity | Open all ingress/egress indefinitely |
| DNS/service discovery failure | Bounded retries or explicit error | Auto-call unauthenticated alternate hosts/IPs |
| Metadata/service credential error | Reject or use approved safe recovery | Use hardcoded cloud root keys |
| Broker unavailable | Use outbox/bounded retries if designed | Send raw docs to unauthenticated endpoint |
| Data API unavailable | Return error or defer job | Preview Worker reads DB directly with admin key |
| Required audit unavailable | Per policy: reject privileged ops or use approved durable buffer | Claim audited without writing |
| Stale cache | Recheck permissions or withhold sensitive responses | Serve global cached copy to all users |
| Egress gateway error | Never switch to unrestricted direct Internet egress | Open `0.0.0.0/0` and drop destination controls |

**Failing securely does not mean halting every feature.** Public flows or paths independent of the failed boundary can continue. Yet whenever an action demands authorization proof, missing proof **must never turn into ALLOW**.

### 19.1. Availability and retries remain important

Use timeouts, exponential backoff, circuit breakers, health checks, and idempotency. However:

- Never retry AuthZ denials with admin credentials.
- Never retry infinitely until workers/DBs choke.
- Never log raw user data across every retry.
- Never equate `timeout` with `permission granted`.
- When policy services fall back to caches, enforce approved TTLs, scoped keys, invalidation, and staleness limits.

### 19.2. Never drop permissions to "cut latency"

Teams sometimes skip resource-level authorization assuming internal checks add latency. Instead, optimize with **scoped indexes/queries, controlled short-lived policy caches, specific job grants, permission-aware batching, and placing enforcement close to data**.

Performance is legitimate, yet replacing resource checks with "anything inside the VPC is trusted" is invalid.

## 20. Observability for communication and trust boundaries

Monitoring must catch **off-mission connections, denied actions, and trust drift** without turning logs into credential/data stores.

### 20.1. High-value signals

| Signal | What it suggests |
| --- | --- |
| Workload calling out-of-allowlist endpoint | Lateral movement, misconfiguration, or unreviewed dependency |
| mTLS peer identity mismatch | Wrong cert, spoofing, or trust domain mismatch |
| Wrong issuer/audience/type tokens | Token confusion, replay, or escalation attempts |
| Burst of AuthZ denials across resources/tenants | Resource enumeration, job abuse, or bug |
| Worker requesting grants for unusually many docs | Abused privileges or overly broad job scope |
| Egress to new hosts or abnormal volume | Potential exfiltration or unreviewed integration |
| Unusual DNS lookups from workers | Investigate SSRF/exfiltration or misconfig |
| Relaxed NetworkPolicies/IAM | Drift from trust baseline |
| Retry/error spikes during cert rotation | Ops glitch risking pressure to fail open |
| Admin API called by unprecedented caller | Permission changes or lateral movement |

### 20.2. Auditing without raw secrets

```json
{
  "event": "data_api.authorization",
  "requestId": "req-123",
  "actorId": "verified-actor-if-present",
  "workloadId": "pdf-preview-worker-prod",
  "action": "document:read-for-preview",
  "tenantId": "tenant-A",
  "resourceId": "doc-901",
  "decision": "DENY",
  "reason": "GRANT_SCOPE_MISMATCH"
}
```

Even this metadata can be sensitive and requires protection: restrict fields, retention, masking, and read permissions per policy. Never dump access tokens, private keys, signed URLs, or raw document bodies into trace spans "for easier debugging."

### 20.3. Record both executor and decision

Proxies log incoming requests yet **know nothing of document permissions**. Data APIs log decisions yet miss the originating user unless delegation passes cleanly. Audits must link actor, workload, grant, action, resource, and outcome without trusting client-sent correlation IDs as authorization proof.

### 20.4. Checking trust drift against live reality

Compare:

1. **Approved baseline**: permitted callers, ports, issuers, audiences, mTLS identities, and AuthZ policies.
2. **Desired configuration**: manifests, IaC, mesh policies, DB roles, and service identities.
3. **Actual configuration**: effective paths and permissions enforced live in production.

A clean NetworkPolicy in Git proves neither that the CNI enforces it nor that every workload received it. A reviewed IAM manifest proves neither that old keys were revoked. **Combine config inspection with live request tests** within authorized scope.

## 21. Testing: private-network callers must still be denied when unauthorized

Tests must verify **two independent layers**:

1. Unneeded network paths fail to connect.
2. Requests **that do connect** yet lack identity, audience, grant, or resource rights are rejected by the endpoint.

Testing Gateway from the Internet is insufficient. Test from a pod/workload holding **network reachability equivalent** to a compromised Preview Worker in an authorized test environment.

### 21.1. Negative test matrix

| Test | Action in authorized environment | Expected outcome |
| --- | --- | --- |
| **Source IP** | Request from private IP lacking identity | Endpoint rejects private request |
| **Header spoofing** | Send `X-User-Id: admin`/`X-Tenant-Id` directly | Ignored as permission proof |
| **Gateway bypass** | Call backend directly bypassing Gateway from unprivileged workload | Network or AuthN/AuthZ rejects |
| **mTLS client** | Wrong-identity workload presents valid cert under shared CA | Policy denies action/resource |
| **TLS server** | Server cert has wrong SAN/hostname despite valid CA | TLS client aborts request |
| **TLS downgrade** | Plaintext connection to TLS-only route | Route rejects |
| **Token issuer** | Staging token sent to production Data API | Rejected |
| **Token audience** | `aud=documents-api` token sent to Admin API | Rejected |
| **Token type** | ID token used as access token | Rejected per resource server profile |
| **Tenant scope** | Tenant A worker requests tenant B's `doc-B` | Data API/DB returns no data |
| **Wrong action** | `preview:read` grant used to delete/edit document | Rejected |
| **Expired job** | Worker uses expired grant or canceled job | Rejected at receiver |
| **Replay** | Send identical message repeatedly | No extra exports or policy-violating effects |
| **Broker ACL** | Unknown producer publishes to sensitive topic | Broker rejects |
| **Direct DB bypass** | Preview Worker tries connecting/reading Documents DB directly | Network/DB role denies |
| **Storage scope** | Worker reads/writes outside job output prefix | Object policy denies |
| **KMS/secrets** | Worker calls `GetSecretValue` or key admin ops | IAM/Key Service denies |
| **Private endpoint** | Principal lacking IAM calls cloud API via private endpoint | Service rejects |
| **DNS redirect** | Fetched URL redirects to private/admin endpoint | Fetcher/egress policy blocks |
| **Metadata SSRF** | Fetched URL targets metadata service | Network/fetcher blocks destination and withholds creds |
| **Unexpected egress** | Worker sends traffic to unapproved external host on port 443 | Egress policy denies |
| **Proxy hop** | Client injects `X-Forwarded-For` and identity headers | Backend rejects as verified identity |
| **Mesh bypass** | Connect bypassing sidecar/proxy if topology permits | Endpoint/network policy still blocks |
| **Certificate rotation** | Use cert removed from trusted set | Rejected past policy window |
| **Policy outage** | Job Policy Service unreachable | Never produces `ALLOW` |
| **Audit tampering** | App runtime tries editing/deleting its own audit events | Audit store/IAM denies |
| **Trust drift** | Deploy workload with unapproved egress/role | CI/admission/monitoring catches |

### 21.2. Positive tests keep the business running

A system blocking every connection passes negative tests while failing users. Confirm:

1. Valid-identity Gateway reaches Documents API over TLS with a valid user grant and receives authorized data.
2. Production Preview Worker with valid cert/workload identity and job grant reads `doc-901` without DB admin credentials.
3. Broker accepts events from ACL-permitted producers; workers process once per idempotency.
4. Documents API reaches Data API and KMS on permitted keys/actions; NetworkPolicies do not break DNS.
5. Planned cert/role rotations neither turn off verification nor cause outages outside approved windows.
6. Egress gateway forwards provider calls to approved destinations with minimal payloads while blocking unauthorized ones.

### 21.3. Writing tests proving AuthZ at the receiver

TypeScript pseudocode example:

```ts
describe("Documents Data API boundary", () => {
  it("rejects private-network caller without job grant", async () => {
    const response = await testClientAs("preview-worker-prod")
      .get("/internal/preview/doc-901")
      .withoutJobGrant();

    expect(response.status).toBe(403);
    expect(response.body).not.toHaveProperty("content");
  });

  it("rejects cross-tenant resource despite valid mTLS", async () => {
    const grant = await fixtureGrant({
      tenantId: "tenant-A",
      documentId: "doc-901"
    });

    const response = await testClientAs("preview-worker-prod")
      .get("/internal/preview/doc-902")
      .withVerifiedFixtureGrant(grant);

    expect(response.status).toBe(403);
    expect(response.body).not.toHaveProperty("content");
  });
});
```

This illustrates test intent, not a standalone suite. Real suites must issue identities and grants via **controlled test issuers/mTLS setups** so mocking `VerifiedCaller` is never mistaken for real endpoint AuthN.

### 21.4. Test where enforcement lives, not only mocks

- **Unit tests:** parsers, claim mappings, policy logic, DTOs, failure modes.
- **Integration tests:** AuthN/mTLS middleware, service routes, real DB roles, broker ACLs, IAM/storage policies in sandboxes.
- **End-to-end tests:** User → Gateway → Document API → Queue → Worker → Data API → Object Store.
- **Runtime identity tests:** Use real or equivalently restricted test workload identities to probe allowed/disallowed calls.
- **Drift tests:** Diff desired configs against live effective policies and attempt out-of-scope calls post-deploy.

Mocking `policy.canRead()` to return `false` while another handler still hits the DB directly leaves the boundary unprotected.

### 21.5. Meaningful mutation tests

In authorized test environments, temporarily:

1. Remove token `aud` checking in the verifier.
2. Remove `tenant_id` filtering in the repository.
3. Widen NetworkPolicy so Preview Worker can reach Admin API.
4. Let the endpoint accept raw `X-User-Id` from clients.
5. Remove `grant.documentId` validation when reading Data API.
6. Allow HTTPS egress to unapproved hosts.

On each change, **tests or policy gates must fail**. If everything stays green, you lack proof that the control is enforced.

Never run probes or exploits on unauthorized environments; use sandboxes and synthetic data for adversarial tests.

## 22. Review workflow for a new communication path

Before adding an API call, queue subscription, network route, private endpoint, or VPC peering, answer:

1. **Purpose:** what must the caller do, on which data/resources?
2. **Identity:** how are user, workload, and endpoint authenticated?
3. **Audience:** are credentials/grants scoped strictly to this resource server?
4. **Authority:** who grants the action, who can delegate, and how are delegations bounded?
5. **Reachability:** which sources can open connections; are network policies overly wide?
6. **Transport:** on which hops is TLS/mTLS verified, and where does plaintext appear?
7. **Endpoint AuthZ:** which actions/resources/tenants are permitted, and where are conditions checked?
8. **Data:** do payloads carry excess fields/secrets requiring DTOs, schemas, size/quotas, or replay guards?
9. **Egress:** which other destinations can the workload reach if compromised?
10. **Failure:** if DNS/PKI/IdP/Policy Service fails, can fallbacks open privileges?
11. **Lifecycle:** how are certs/tokens/keys/routes rotated and revoked?
12. **Audit:** can you trace actor, workload, job, resource, decision, and outcome without logging tokens?
13. **Drift:** who alters policies, and do gates/alerts detect unapproved openings?
14. **Evidence:** have negative, positive, and runtime permission tests passed?

### 22.1. Sample reviewed trust edge

```yaml
# Policy description example, NOT a format for any specific product.
communicationEdge:
  caller: pdf-preview-worker-prod
  destination: documents-data-api-prod
  purpose: read-approved-document-for-preview
  transport:
    requireTLS: true
    requireMutualAuthentication: true
  authorization:
    requiredAction: document:read-for-preview
    requireJobGrant: true
    grantAudience: documents-data-api-prod
    bindToTenantAndDocument: true
  network:
    allowedDestinationPort: 8443
    denyUnapprovedEgress: true
  data:
    allowedOutput: preview-document-dto
    noRawDBCredential: true
  failure:
    denyIfGrantUnverifiable: true
  audit:
    recordCallerAndJob: true
    neverLogToken: true
  owners:
    - documents-team
    - platform-security
```

This file expresses **design intent**. Never treat YAML alone as live enforcement. Realize it through service authentication, Data API AuthZ, IAM, networks/firewalls, broker policies, and matching tests.

### 22.2. Separating connection permission from data permission

An approver may permit "Preview Worker connects to Data API on port 8443" without permitting "Preview Worker reads every document." Those are **two separate approvals** needing distinct policies and tests.

If a team requests a new connection without stating purpose, tenant/resource scope, and authentication method, the review lacks essential risk information.

## 23. Migrating from private-network allowlists to identity-based security

Legacy systems often depend on IP allowlists, shared service accounts, and internal-only endpoints. You need not rewrite everything in one big bang, yet transitions must never create broader temporary permissions.

### 23.1. Phases

**Step 1 — Inventory reachability.** Map the network graph: VPCs, VPNs, routes, firewalls/security groups, Kubernetes namespaces, ingress/egress, meshes, and private endpoints. Record which services actually talk.

**Step 2 — Map the trust graph.** On each edge, record caller identity, destination identity, user/delegation, token audience, resource AuthZ, and owner.

**Step 3 — Inventory credentials.** Audit shared DB passwords, client certs, signing keys, KMS roles, service accounts, and secret mounts. You need not read raw secrets to inventory privileges and usage.

**Step 4 — Prioritize high-blast-radius paths.** Such as Preview Workers, file parsers, CI runners, or Analytics holding broad DB/admin access; shrink runtime privileges before adding features.

**Step 5 — Add AuthN/AuthZ at receivers.** Deploy mTLS/workload identity or suitable token verifiers; require action/tenant/resource grants; block header spoofing.

**Step 6 — Split privileges and narrow networks.** Separate DB roles, broker ACLs, workload service accounts, and egress; open only needed ports/targets rather than whole-VPC allowlists.

**Step 7 — Migrate consumers.** Replace direct DB/admin access with data-owner APIs/job grants. Version contracts; run positive/negative tests before rollout.

**Step 8 — Remove legacy paths.** Revoke shared credentials, remove bypass routes, shut down IP-trusted endpoints, enforce strict mTLS where needed; never leave permanent exceptions.

**Step 9 — Verify post-deploy.** Test live IAM, mTLS, audience, network denials, service routes, and data/tenant policies using real identities.

**Step 10 — Operate and respond.** Monitor trust drift, cert rotation, egress anomalies, policy failures, grant revocations, and workload compromise drills.

### 23.2. Risk-based prioritization

| Item | Suggested priority | Rationale |
| --- | --- | --- |
| Worker parsing untrusted files with DB admin | Very high | Single RCE reads broad data |
| Internal Admin API trusting IP/subnet | Very high | Any reachable workload holds high privileges |
| Gateway vulnerable to header spoofing | Very high | Mixes client claims with verified principals |
| Broad Internet egress from PII worker | High | Easy exfiltration if compromised |
| Broker topics carrying full entities | High | Multiple consumers/replays see sensitive data |
| Internal TLS with manual cert rotation | By data sensitivity/risk | Outages tempt disabling verification |
| Internal API returning purely public info | Typically lower | Still needs abuse limits, lower data impact |

This is a **sample ranking**, not fixed priorities. Weigh data types, tenant counts, privileges, entry paths, and exploitability in your system.

### 23.3. Fallbacks while migration is incomplete

If a consumer does not yet support mTLS or new grants, never leave it on a shared admin credential indefinitely. Depending on context:

- Restrict caller sources and actions through an identity-verifying gateway.
- Issue narrow, expiring transition credentials.
- Build compatibility adapters that still enforce resource-level AuthZ.
- Assign owners, deadlines, monitoring, and negative tests to every exception.
- Pause sensitive operations if authorization proof cannot be supplied.

**Never enable a global `allowAnyInternalCaller` to "save migration time."** Broad exceptions routinely outlive the entire migration plan.

## 24. Practical exercise: compromised PDF Worker in a private subnet

### 24.1. Current architecture

```text
                      Internet
                         |
                    API Gateway
                         |
                 Documents API (VPC)
                  |              |
             Documents DB      Queue
                  ^              |
                  |              v
                  +--------- PDF Worker (private subnet)
                               |      |
                               |      +--> Object Storage
                               +----------> Public Internet 443

Current conditions:
  1. Documents API /internal/* filters only source IPs in 10.0.0.0/8.
  2. Gateway forwards X-User-Id/X-Tenant-Id without stripping inbound inputs.
  3. PDF Worker shares a service account with Documents API.
  4. Shared DB role holds SELECT/UPDATE across all tenants.
  5. Service mesh enables mTLS yet allows any valid workload cert
     to call both /internal/* and /admin/*.
  6. Worker parses user-entered URLs/files via a dependency-heavy parser.
  7. Worker has egress to 0.0.0.0/0 on port 443.
  8. Queue payloads include tenantId, documentId, role, outputPath.
  9. Signed URLs have 7-day TTLs and get logged into tracing.
 10. CI runners hold rights to alter NetworkPolicies and read production secrets.
 11. When tokens/JWKS fail verification, API allows access due to 'private IP'.
 12. Audits record only source IP and database username=app_shared.
```

### 24.2. Tasks

1. **Draw trust boundaries** and identify at least eight relationships trusted wrongly or too broadly.
2. **Separate network from identity:** explain why a private IP or mTLS cert does not authorize viewing tenant B.
3. **Design new APIs:** choose identities, token audiences, job grants, resource/tenant scoping, and enforcement points.
4. **Stop header spoofing:** address Gateway, direct routes, and trusted proxies.
5. **Design network restrictions:** ingress/egress for Worker, Documents API, DB, Key Service, and Admin API.
6. **Block SSRF:** constrain URLs/sources, DNS, redirects, metadata endpoints, and egress; prefer resource IDs.
7. **Split credentials:** eliminate shared DB roles, cloud secrets, CI privileges, and runtime policy-edit rights.
8. **Minimize sharing:** keep raw entities out of events/queues; workers fetch per job and write TTL-bounded outputs.
9. **Fail securely:** specify responses when TLS, JWKS, Job Policy, DNS, broker, or object store fails.
10. **Tests:** at least ten negative tests and five positive tests with real identities/trust policies.
11. **Blast radius:** assuming Worker RCE, describe what data remains reachable and which independent controls contain it.
12. **Write an ADR:** document chosen design, alternatives, availability/latency trade-offs, and acceptance criteria.

### 24.3. Solution hints

**Flaws:** trusting private IPs; unstripped identity headers; shared DB user; shared worker identity; mesh mTLS lacking AuthZ; URL/SSRF; unrestricted 443 egress; self-asserted queue roles/tenants; long-lived logged signed URLs; CI holding production secrets/policy writes; fail-open on JWKS failure; audits hiding actors.

**Target flow:** Gateway authenticates users, strips spoofed headers, passes trusted context. Documents API checks permissions to create jobs and enqueues only job IDs. Worker authenticates under its own identity and requests a narrow job grant. Data API enforces scope/tenant/resource at receipt and DB query. Worker writes only scoped output objects; Key Service holds private signing keys; egress is restricted alongside defense-in-depth SSRF guards.

**Tests:** Internal workload without grant cannot read documents; wrong-audience or wrong-issuer tokens rejected; gateway-bypass rejected; staging certs cannot call prod; worker cannot reach out-of-scope DB/admin/metadata/external hosts; DLQs/logs omit tokens; job replays do not duplicate exports; mTLS/identities/cert rotations preserve valid flows.

**Residual risks:** An RCE-compromised Worker executing **one valid job** can still read that job's data and corrupt output within granted scope; mitigate with sandboxing, quotas, output monitoring, network limits, and revocation. A compromised issuer or Job Service concentrates authority, requiring hardening and independent audits/approvals.

## 25. Sample Architecture Decision Record (ADR)

```text
ADR-094: Do not use private network location as proof of authorization

Context:
- Multi-tenant SaaS uses Gateway, Document API, Worker, queue, DB, and KMS.
- Services sit inside a VPC/private subnet yet differ in identities,
  missions, and exposure to untrusted inputs.
- Legacy internal endpoints relied solely on source IP or a shared mTLS CA;
  an RCE-compromised workload can call APIs and read out-of-job data.
- Worker/CI hold shared DB/secret credentials and overly broad egress.

Decision:
- Private IPs, VPC/VPN, service discovery, and allowlists are reachability
  reducers, not resource AuthN/AuthZ.
- Service-to-service communication requires TLS with server identity
  verification and proper workload auth (mTLS or verified tokens).
- Backends accept forwarded identity context only from gateways over
  authenticated channels; gateways strip/overwrite incoming headers; zero
  direct paths trust caller-asserted headers.
- Every receiving service verifies audience, subject, action, tenant,
  resource, state, TTL/revocation, and delegation per use case.
- Documents owns the data; workers use job grants/resource-scoped APIs,
  never shared DB admin credentials.
- Brokers authenticate producers/consumers and send minimal events;
  job IDs never act as authorization proof.
- Network segmentation limits ingress/egress by workload, protocol, and
  destination; CNI/mesh/cloud policies must be verified live.
- URL fetchers/parsers are isolated with SSRF defenses across URL/DNS/
  redirects/IPs, zero metadata access or arbitrary Internet egress.
- KMS/secret/storage policies separate by identity, purpose, and object;
  runtimes cannot modify IAM or security policies protecting themselves.
- Certs/issuers, tokens, and roles follow rotation/revocation lifecycles,
  monitored for drift, never failing open if verifiers fail.
- Security audits log actor, workload, job, resource, decision/outcome,
  never tokens/private keys/full documents.

Alternatives considered:
- Keep IP allowlists and private-subnet firewall rules only.
- Enable cluster-wide mesh mTLS without application-level AuthZ.
- Route all requests through one shared proxy/admin credential.
- Combine segmentation, peer identity, and per-resource authorization.

Rationale:
- Any private-network component can be compromised and pivot laterally.
- TLS proves channel/peer per policy, never end-user permissions.
- Data owners must enforce scope regardless of request origin.
- Independent network and credential limits shrink RCE blast radius.

Trade-offs:
- Adds cert/identity lifecycles, AuthZ checks, job grants, and policy code.
- Latency overhead, PKI/JWKS ops, revocation, and drift handling.
- Network restrictions must support DNS, availability, and recovery.
- Avoid brittle bindings to ephemeral pod IPs/identities.

Acceptance tests:
- Internal IPs and certs from unauthorized workloads cannot read documents.
- Wrong-issuer/audience/type/TTL tokens rejected by endpoints.
- Preview Worker lacks direct DB/admin/KMS/metadata access.
- Wrong tenant/resource/job blocked at Data API and storage.
- Egress reaches only approved targets; SSRF/redirects blocked.
- Spoofed headers cannot cross Gateway/trust boundaries.
- Scoped broker/queue/replay and storage objects operate properly.
- Policy/cert/JWKS outages never trigger fail-open behavior.
- Positive paths for users, workers, notifications, and rotation succeed.
- Live IAM/CNI/mesh/DB policies match baseline post-deploy.

Residual risks:
- Compromised worker can still abuse granted job data within TTL.
- Issuers, Job Service, KMS, and policy control planes concentrate
  authority, requiring hardening, audits, and separate incident response.
- Data leaving boundaries can persist in logs, providers, or devices;
  requires data minimization, retention, and revocation by design.
```

## 26. Pre-deployment communication security checklist

- [ ] Have sensitive assets, data flows, and trust boundaries been mapped by identity/privilege rather than subnets alone?
- [ ] Are workloads, callers, destinations, actions, tenants/resources, and owners inventoried per edge?
- [ ] Do zero endpoints treat source IPs, private subnets, or VPNs as admin proof or document rights?
- [ ] Does network segmentation block workers/parsers/CI from reaching DBs, Admin APIs, secrets, and metadata outside their mission?
- [ ] Are Kubernetes NetworkPolicies/cloud firewalls **actually enforced**, not merely committed as YAML manifests?
- [ ] Have ingress/egress, port 443, proxies, DNS, routes, mesh bypasses, and platform-specific node/host paths been checked?
- [ ] Do TLS verifiers check server certificate chains, SAN/hostnames, validity, usage, and policy?
- [ ] Are `rejectUnauthorized: false` or hostname-skip configs absent outside reviewed and retiring exceptions?
- [ ] Do service-to-service links authenticate callers via mTLS or profile-compliant workload tokens rather than a shared CA alone?
- [ ] Are workload identities split by service/environment without sharing service accounts needlessly?
- [ ] Do backends ignore client-sent `X-User-Id`, `X-Tenant-Id`, `X-Role`, and `X-Forwarded-For`?
- [ ] Do gateways/proxies strip/overwrite identity headers while backends restrict trusted hops/channels?
- [ ] Do direct backend routes and worker calls still pass full AuthN/AuthZ at receivers?
- [ ] Do token verifiers check issuer, audience, token type, key/signature, timestamps, and scopes per use case?
- [ ] Are OIDC ID tokens prevented from acting as access tokens across resource APIs?
- [ ] Are end-user identities and workload identities separated so job grants cannot escalate privileges?
- [ ] Do all data operations check action, tenant, resource, state, and TTL/revocation at the owning service?
- [ ] Are repository/DB roles scoped without shared admin credentials for routine services?
- [ ] Are broker producer/consumer ACLs separated, with messages carrying no raw credentials or self-asserted permissions?
- [ ] Do caches, search, object storage, signed URLs, and outputs enforce matching resource-level policies?
- [ ] Do workers ingesting untrusted URLs/files enforce SSRF controls: scheme, host, DNS, redirects, IPs, ports, sizes, timeouts?
- [ ] Are metadata/cloud credential endpoints restricted by workload and platform capabilities?
- [ ] Is egress scoped to approved destinations, callers, payloads, quotas, and logs—not merely "port 443"?
- [ ] Are provider endpoints and trust contexts sourced from trusted config rather than arbitrary client inputs?
- [ ] Are mesh mTLS/authorization enforcement points and bypass paths tested rather than treating the mesh as resource AuthZ?
- [ ] Are TLS termination points and plaintext/log/trace regions inventoried?
- [ ] Do credentials/certs/issuers/roles have rotation/revocation with owners, alerts, and recovery plans?
- [ ] Are runtimes prevented from altering IAM, NetworkPolicies, key policies, trust stores, or deleting audits out of scope?
- [ ] When DNS/IdP/JWKS/Job Service/TLS/KMS fail, are there zero fail-open privilege grants?
- [ ] Do retries/idempotency/circuit breakers avoid duplicate side effects or policy overrides?
- [ ] Do audits tie actors, executor workloads, jobs/grants, actions/resources, and decisions/outcomes from verified sources?
- [ ] Do logs/traces/metrics/DLQs omit raw tokens, private keys, bearer links, and excess sensitive bodies?
- [ ] Do negative tests cover private source IPs, header spoofing, bad issuers/audiences, mTLS identities, tenants, grants, and metadata SSRF?
- [ ] Do positive tests prove legitimate flows keep working under the new constraints?
- [ ] Are DB/IAM/broker/NetworkPolicies tested with real identities rather than mocked helpers alone?
- [ ] Are mutation tests or controlled policy-relaxation drills run to confirm tests/gates catch regressions?
- [ ] Have approved baselines, desired configs, and live effective permissions been reconciled post-deploy?
- [ ] Does the ADR record options, trade-offs, residual risks, owners, and timelines to retire legacy exceptions?

## 27. Self-assessment questions

1. Which connection properties does a private network help control, and what does it not guarantee?
2. Why can a service holding a private-subnet IP still be an untrusted request source?
3. How do network reachability, transport security, peer authentication, and resource authorization differ?
4. What does a successful mTLS connection prove about a workload, and what does it leave unproven about users/jobs?
5. Why is a valid certificate under a shared CA insufficient for `/admin/*`?
6. How can a validly signed JWT with the wrong `audience` or wrong token type be abused?
7. Why does Gateway authenticating users not allow Documents API to skip resource-level AuthZ?
8. Under what exact conditions can `X-User-Id` headers be trusted?
9. If direct backend calls bypass the Gateway, what must the design enforce?
10. Can a NetworkPolicy permitting port 8443 inspect HTTP paths, tenants, or tokens?
11. Why does an egress rule `0.0.0.0/0:443` still leave wide exfiltration risks?
12. Does a private endpoint to cloud object storage grant every workload read permissions on objects?
13. Does internal DNS returning the right address prove service identity or permission?
14. How can SSRF leverage a VPC-internal workload to reach metadata or admin services?
15. Why check redirects, DNS rebinding, IPv4/IPv6, and real connected endpoints when fetching URLs?
16. Does a message from an internal queue prove a user may export a document?
17. How do job IDs and signed grants differ? What checks do both still require at Data API?
18. If Preview Worker holds shared DB admin credentials, which security boundaries can be bypassed?
19. How can an internal cache serve another user/tenant's data?
20. What risks remain in a cluster-wide mTLS mesh if every workload can call every endpoint?
21. How does TLS termination at the Gateway affect protecting the Gateway-to-backend hop?
22. When a certificate expires, why is disabling verification a dangerous fail-open choice?
23. If the policy service stops responding, how do you guarantee no unintended privileges are granted?
24. Why is separating actor and executor in audits important for async workers?
25. Which test proves private IPs grant no permissions? Which test proves network segmentation actually works?
26. When migrating from IP allowlists to mTLS/grants, in what order should shared credentials and legacy endpoints be addressed?
27. After Worker RCE with proper privilege separation, which data and actions remain inside blast radius?
28. Why are live post-deploy permission tests still necessary even after every manifest passed review?

**Takeaway:** **Not treating a private network as sufficiently trusted** does not dismiss the value of VPCs, VPNs, or firewalls; it avoids turning **network location into access privilege**. Private networks limit where connections can originate, and TLS/mTLS verifies channels and peers per policy, yet **receiving services must still authenticate workloads/users/grants and authorize by action, tenant, resource, and time**. Constrain network ingress/egress, distrust self-asserted headers, block SSRF and lateral movement, split credentials, protect data stores, and never fail open on identity/policy errors. With negative tests using real workload identities and live deployment checks, compromising an internal-subnet component stays contained rather than turning network reachability into admin rights or system-wide data access.
