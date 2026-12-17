# SSRF Risks and Cloud Metadata Service Access

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Container Networking  
> **Focus:** Trust boundaries of server-side HTTP requests, credentials from cloud metadata, container/Kubernetes network protection, workload identity, and verifying defensive controls.

## 1. Learning Objectives and Real-World Scenario

After this lesson, learners can:

1. Explain **Server-Side Request Forgery (SSRF)** and why an external URL can cause a container process to access internal-only resources.
2. Identify **instance metadata services (IMDS)** and credential-issuing paths on AWS, Azure, and Google Cloud reachable by workloads in certain configurations.
3. Distinguish node identity, workload identity, and Kubernetes ServiceAccounts; assess risks of overly broad IAM permissions.
4. Design multi-layer defenses: URL parsers, allowlists, redirect/DNS controls, HTTP clients, egress proxies, CNI/NetworkPolicy, cloud metadata settings, and IAM.
5. Explain why Kubernetes NetworkPolicy is insufficient proof that all paths to metadata/node/link-local addresses are blocked.
6. Practice **mock metadata** on localhost, test egress policies between lab Pods, run an investigation tabletop, and write a secure deployment checklist.

**Scenario:** The `invoice-preview` application running on Kubernetes accepts a customer-supplied document URL and fetches its contents to render a preview image. External users cannot directly reach the management network, yet the application process can make HTTP requests to certain internal cloud endpoints. If the fetch flow fails to constrain destinations, it can be steered toward a metadata service or identity-issuing agent. In insecure setups, retrieved metadata or credentials can escalate a URL-handling flaw into a cloud IAM incident.

**Principle:** SSRF is a vulnerability at the **server's** trust boundary. Actual impact depends on network paths, permissions of the server's identity, endpoint responses, and controls across layers. An anomalous outbound alert alone does not prove credentials were stolen.

This lesson sits within the container security module spanning builds, registries, SBOMs, secrets, Pod/Kubernetes controls, runtime monitoring, and incident response. Defending against SSRF requires connecting application, network, and cloud identity controls—not merely patching a regex.

## 2. How Does SSRF Occur?

### 2.1. Untrusted Data Flow

```mermaid
flowchart LR
    U["Client: provides URL"] --> A["Container API / image renderer"]
    A --> B{"Destination restricted?"}
    B -- "Insufficiently" --> F["Server-side HTTP client"]
    F --> P["Internet"]
    F --> I["Internal Pod/Service/localhost"]
    F --> M["Cloud metadata / credential agent"]
    M --> C["Metadata or temporary identity"]
    B -- "Yes + egress enforcement" --> G["Approved proxy/destination"]
```

Users simply invoke normal features: link previews, avatar fetches, webhook tests, or data imports. Yet **the application** sits inside a different network than the user and holds broader access. If users control absolute URLs, redirects, DNS, or subresources, the server can issue requests outside business intent.

| Input Source | How SSRF Can Form | Surface Reduction |
| --- | --- | --- |
| Preview / link unfurl URL | Fetcher retrieves arbitrary URL | Allow only approved partners/origins or use an isolated fetch service |
| Image / avatar URL | Backend fetches image from client-chosen hostname | Approved media store, block internal access |
| Webhook / callback test | API actively probes user-supplied address | Network allowlist, endpoint review, privilege separation |
| PDF / screenshot renderer | HTML loads fonts/images/styles/scripts from subresources | Sandbox, block internal targets at egress and browser network policy |
| Git / feed importer | Importer fetches files, follows redirects, or runs helpers | Allow only trusted sources, block unexpected schemes/targets |
| Internal HTTP proxy | Request path/header steers upstream | Gateway with fixed route list and authentication |

### 2.2. Impacts Beyond Information Disclosure

- Reaching admin UIs/endpoints or Services exposed only inside the VPC/cluster.
- Disclosing infrastructure identifiers, hostnames, instance configs, or network topology.
- If a metadata/credential endpoint returns credentials, abusing the node's or workload's cloud permissions.
- Triggering side-effecting actions on internal services lacking proper authentication checks.
- Using the application for network scanning, generating heavy outbound traffic, or causing DoS against target services.
- Leaking info through errors, responses, logs, or callbacks even when clients receive no raw response body.

**SSRF does not equal RCE**, and not every request to link-local returns credentials. Investigate evidence rather than guessing impact.

### 2.3. Why Containers Do Not Block SSRF Automatically

- Network namespaces do not block all outbound traffic; Docker bridges/CNIs normally provide routes for apps.
- Pod DNS resolves internal Services; node IPs may be reachable from Pods depending on CNI.
- Kubernetes `ServiceAccount`, cloud IAM roles, and network policies are independent layers.
- Non-root UIDs, read-only filesystems, seccomp, and dropped capabilities reduce certain runtime risks, yet legitimate HTTP requests still succeed.
- Pods with `hostNetwork: true` have different access paths from regular Pods and require separate assessment.

## 3. Cloud Metadata Services and Environment-Bound Identities

### 3.1. What Is IMDS For?

The **Instance Metadata Service (IMDS)** is typically a cloud-provided endpoint for VMs/instances or workloads to query environment attributes. Depending on platform/configuration, data may include instance IDs, network interfaces, regions/projects, role identities, and temporary credentials. Not every endpoint returns credentials; permissions and access methods vary.

Some metadata services use the **IPv4 link-local** address `169.254.169.254`. That does not mean Pods are automatically blocked: clouds/nodes/CNIs can establish routes or special proxy mechanisms. Additionally, separate workload-identity agents/token endpoints may exist.

### 3.2. Provider Comparison

| Platform | Metadata / Credential Paths to Recognize | Protections and Limitations |
| --- | --- | --- |
| **AWS EC2** | IMDS IPv4 link-local `169.254.169.254`; optional IPv6 on supported platforms | IMDSv2: session token via initial HTTP PUT; options to require IMDSv2, hop limit, and disable endpoint |
| **AWS ECS/EKS** | Beyond EC2 IMDS, ECS task credentials and EKS Pod Identity/IRSA have dedicated identity paths | Least-privilege task/Pod IAM roles, strict trust policies; never extrapolate from EC2 IMDS to every credential endpoint |
| **Azure VM** | IMDS commonly uses `169.254.169.254` | Requires `Metadata: true` header; insufficient alone if SSRF can set custom headers |
| **Google Compute Engine** | Metadata hostname/link-local address, usually `169.254.169.254` | `Metadata-Flavor: Google` header; risk also depends on workload outbound capabilities |
| **GKE/AKS** | Dedicated metadata agents / workload identity mechanisms | Audit workload identity config, CNI, and IAM; do not blindly block legitimate agents |

**Important:** IPv6 addresses, task/Pod endpoints, and auth methods depend on cloud version and configuration. Consult official documentation for your live environment rather than inferring risk scope from a single IP. Labs do not require querying real cloud metadata.

### 3.3. AWS IMDSv2 Is Not an Absolute SSRF Cure

IMDSv2 requires obtaining a **session token** via HTTP PUT and sending that token on subsequent metadata requests. Requiring custom methods/headers blocks many GET-only SSRF patterns or open proxies. However:

1. IMDSv2 does not guarantee protection against all SSRF bugs if an app allows controlling HTTP methods, headers, or broad connection flows.
2. On supported EC2 instances, setting `HttpTokens=required` prevents fallback to IMDSv1 once migrated.
3. `HttpPutResponseHopLimit` caps IP hops for token responses; containerized setups may require a different hop limit than native hosts. Choose **the lowest value actually compatible** after testing agents/workloads—never apply one number blindly across clusters.
4. If nodes do not need metadata, consider disabling the IMDS endpoint after checking bootstrap, autoscaling, CNI, and agents.
5. Dedicated credential endpoints for ECS tasks / EKS Pod Identity are not automatically protected solely by EC2 IMDS options.

### 3.4. Metadata Headers on Azure and GCP

Azure IMDS requires `Metadata: true` on valid requests. GCP metadata services require a header such as `Metadata-Flavor: Google`. These are helpful protocol guardrails, yet if SSRF allows injecting custom headers, they cannot act as a firewall.

**Lesson:** never treat "requires a header" as an excuse to skip destination allowlists, egress blocking, narrow IAM scoping, or auditing.

## 4. Node Roles, Workload Identity, and Kubernetes ServiceAccounts

### 4.1. Do Not Mix Up Three Distinct Identities

| Identity | Attached To | If Over-Privileged |
| --- | --- | --- |
| **Node/instance cloud role** | VM or node running containers | A Pod able to reach the node credential service risks escalating past app privileges |
| **Workload cloud identity** | IAM role/service identity bound to Pod/task via cloud mechanism | A compromised app can still abuse its own cloud permissions |
| **Kubernetes ServiceAccount token** | Kubernetes API, RBAC | Reading the token grants the ServiceAccount's Kubernetes API permissions |

`automountServiceAccountToken: false` is a useful control when a workload does not call the Kubernetes API, yet it **does not directly disable cloud metadata**. Workload identity decouples cloud permissions from the node, yet does not make the app immune to SSRF or neutralize IAM abuse.

### 4.2. Identity Mechanisms to Evaluate

- AWS ECS: assign per-workload **task roles**.
- AWS EKS: **IAM Roles for Service Accounts (IRSA)** or **EKS Pod Identity**; trust policies bind the exact namespace/ServiceAccount/project.
- GKE: **Workload Identity Federation for GKE**; review GKE metadata servers and IAM bindings.
- AKS: **Microsoft Entra Workload ID** with federated credentials matching the ServiceAccount.
- Other platforms: dedicated identities, short-lived sessions, least-privilege resource/action permissions, separating node system identities from business workloads.

**Never claim workload identity stops all credential theft.** If an app is compromised/steered, an attacker can exercise the app's own valid IAM permissions even when the node role is locked down. Keep roles narrow, log API calls, and design access paths around business needs.

### 4.3. Least-Privilege Cloud Permission Example

A thumbnail service only needs to **read** objects from an input bucket and **write** to one prefix in an output bucket. Its workload role must never hold IAM admin rights, access all secrets, or read the entire object storage account.

| Action | Decision |
| --- | --- |
| Read objects in approved input prefix | Allow |
| Write objects to approved output prefix | Allow |
| List all buckets, read other customers' buckets | Deny |
| Modify IAM roles/policies, manage networking, delete audit logs | Deny |
| Read account-wide secrets | Deny unless separately justified and approved |

Narrow permissions shrink the **blast radius** even if an unauthorized request reaches a metadata/credential agent.

## 5. Bypass Techniques to Defend Against (At Principle Level)

### 5.1. String-Based Hostname Checks Are Error-Prone

Checking only hostname strings or URL prefixes misses parser/canonicalization discrepancies, alternate IPv4/IPv6 representations, DNS aliases, `userinfo`, encoding tricks, and redirects. **Parse URLs with standard libraries**, resolve all records, and enforce policy at **actual connection time**, never relying purely on raw input strings.

### 5.2. Redirects, DNS Rebinding, and Time-of-Check/Time-of-Use

| Scenario | Design Flaw | Control |
| --- | --- | --- |
| Redirect to another origin | Validating only the initial URL | Disable redirects, or revalidate/enforce on **every hop** |
| DNS returns multiple IPs | Checking only the first A record | Validate all A/AAAA records that could be selected |
| DNS rebinding | Checking IP at time A, HTTP client re-resolving at time B | Connector pins verified IP for the connection; egress proxy/firewall |
| IPv6 / v4-mapped | Blocking only literal private IPv4 | Canonicalize via IP libraries; check IPv6 and mapped addresses |
| Header forwarding | Passing `Authorization`/Cookie to another target | Strip secret headers, origin-bind credentials |
| Protocol confusion | HTTP client opens unintended schemes | Allow only required HTTPS/HTTP; never fetch `file://` or other schemes |
| Internal hostnames | External DNS resolves to internal IPs | Deny private/link-local/Pod/Service CIDRs per policy |

### 5.3. Address Ranges Typically Requiring Scrutiny When Fetching Public Resources

- Loopback: `127.0.0.0/8` and `::1/128`.
- RFC 1918 private: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`.
- Link-local IPv4: `169.254.0.0/16`; IPv6: `fe80::/10`.
- IPv6 ULA `fc00::/7` and other non-global scopes per policy.
- Node CIDRs, Pod CIDRs, Service CIDRs, peered subnets, runtime localhost, and cloud credential endpoints.
- Any destination outside the **business allowlist**, including unapproved public IPs.

This is **not a complete copy-paste firewall ruleset**. IP handling must recognize IPv4/IPv6 mappings and network namespaces; clouds may use specialized endpoints, NAT, DNS proxies, or agents. Prefer **default-deny/connection allowlists** over long, fragile IP blocklists.

## 6. Safer Application Design

### 6.1. Insecure Pattern

```python
# FOR REVIEW ONLY — DO NOT DEPLOY TO PRODUCTION.
def fetch_anything(url_from_user, http_client):
    return http_client.get(url_from_user)
```

If the server can reach internal networks, user input steers server-side requests. Even adding `startswith("https://")` is insufficient: a valid hostname can resolve to a private IP or redirect there.

### 6.2. When Arbitrary URLs Are Unneeded: Accept Resource IDs Only

```python
# Better design schematic: fixed server-managed origin.
# .invalid domain is illustrative only, not a reachable API.
import re
from urllib.request import urlopen

BASE_URL = "https://api.partner.example.invalid/v1/invoices/"

def fetch_invoice(invoice_id: str) -> bytes:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", invoice_id):
        raise ValueError("Invalid invoice ID")
    url = BASE_URL + invoice_id
    with urlopen(url, timeout=3) as resp:
        return resp.read(1024 * 1024 + 1)
```

This snippet shows that the user **cannot pick scheme/hostname/port**, yet it is **not a complete production HTTP client**: `urlopen` can follow redirects, response size limits must be enforced, DNS requires egress policies, and TLS verification must be intact. In production, choose an HTTP client with **strict redirect policies**, size/timeout caps, and outbound networking restricted to authorized origins.

### 6.3. If the Product Must Fetch Third-Party URLs

Isolate fetching into a **low-privilege fetcher/egress proxy** and apply simultaneously:

1. Parse URLs strictly; constrain schemes, hosts, ports, and forbid `userinfo` and unexpected targets.
2. Allowlist specific business hostnames/origins wherever possible.
3. Resolve all A/AAAA IPs; validate IP scopes before connecting.
4. Guarantee **the validated IP is the exact IP connected to**, preserving proper TLS hostname verification.
5. Disable redirects or re-verify URL/IP/policy on every hop.
6. Never forward `Authorization`/Cookie/secret headers to other origins.
7. Cap methods, timeouts, response sizes, concurrency, rate limits, and MIME types.
8. Block unauthorized destinations at a **network/egress proxy** independent of app code.
9. Log access verdicts, request IDs, and redacted metadata; never log tokens/metadata responses.

**TOCTOU warning:** "resolve first to check, then call a normal HTTP client by hostname" can remain vulnerable because the client re-resolves upon connecting. A DNS-pinning connector or proxy is required for arbitrary URLs.

### 6.4. Restricting Fetcher Container Privileges

- Run non-root, with a read-only root filesystem where supported, minimal dropped capabilities, and a seccomp profile.
- Never mount the Docker socket, sensitive `hostPath`s, or unneeded ServiceAccount tokens.
- Never attach broad node/cloud roles to a fetcher pulling only public data.
- Constrain egress strictly to the proxy or approved domains/destinations.
- Separate the fetcher's namespace/service account from apps holding critical cloud/DB permissions.

These runtime controls **do not replace egress firewalls**, yet contain damage if an SSRF bug slips through.

## 7. Kubernetes NetworkPolicy: Purpose and Limitations

### 7.1. How NetworkPolicy Isolates Egress

Kubernetes `NetworkPolicy` specifies allowed L3/L4 flows for selected Pods **when supported and enforced by the CNI/network plugin**. By default, a Pod not selected for egress isolation can send outbound traffic per network routing/policies outside Kubernetes. Once an `Egress` policy selects a Pod, outbound traffic is restricted to **the union of egress allow rules** across policies selecting it.

Example denying egress solely for Pods labeled `app: requester` in the lab namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-client-egress
  namespace: ssrf-lab
spec:
  podSelector:
    matchLabels:
      app: requester
  policyTypes:
    - Egress
  egress: []
```

**This deny does not isolate all Pods in the namespace automatically.** It selects only matching Pods; another policy selecting the same Pod with allow rules adds permitted flows. Namespace DNS, egress proxies, or system traffic need explicit allow rules where required.

### 7.2. Allowing `requester` to Connect Only to a Mock Pod on Port 8080

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-mock
  namespace: ssrf-lab
spec:
  podSelector:
    matchLabels:
      app: requester
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: mock-metadata
      ports:
        - protocol: TCP
          port: 8080
```

Combined with the deny above, the valid outcome is **allowing only the mock Pod on port 8080** provided no other policy grants egress and the CNI enforces.

### 7.3. Why This Policy Does Not Prove Cloud IMDS Is Blocked

- A Pod-to-Pod deny test does not fully represent **node-local/link-local** traffic.
- Some CNIs, NAT paths, metadata proxies, or cloud datapaths have built-in exceptions.
- Do not assume `hostNetwork: true` Pods receive the same enforcement as standard Pods.
- NetworkPolicy does not inspect HTTP URLs/redirects or govern cloud IAM.
- Some metadata/credential agents **must be reachable by legitimate workloads**; blocking all link-local blindly can cause outages.
- Hostname-based rules are not a native standard NetworkPolicy feature; egress gateway/FQDN policies depend on plugins.

**Proper verification:** identify your real node/cloud/CNI stack, choose appropriate host/eBPF/egress policies, review provider metadata settings, and verify via telemetry and approved mock/diagnostic endpoints. Never query real cloud credentials.

### 7.4. Notes on DNS and NAT

If clients use Service names, default-deny egress may block DNS too. To test **pure PodIP** policy enforcement, use Pod IPs directly in Lab B. For Service IPs, DNAT/SNAT handling and whether `ipBlock` matches pre- or post-translation vary by CNI. Never infer traffic paths from YAML alone—test live application flows.

## 8. Docker, Host Networking, and Node Access Paths

| Model | Characteristics | SSRF Assessment |
| --- | --- | --- |
| Docker bridge / user-defined bridge | Container has namespace, Docker routing/NAT, and DNS | Bridge does not automatically forbid host/internal/metadata access |
| Docker host network | Shares host network stack on supporting platforms | Increases access to host loopback and node endpoints; avoid unless needed |
| Kubernetes Pod network | CNI supplies IPs/routes/Services | Must test NetworkPolicy and specific metadata paths |
| Egress proxy | Proxy governs destinations, auth, and logging | Must block direct bypasses; review `NO_PROXY` and TLS |
| No outbound needed | Can disable/isolate network per runtime or policy | Verify the app truly needs no DNS/APIs |

Non-root UIDs, `readOnlyRootFilesystem`, and `capabilities.drop: ["ALL"]` **do not automatically block** outbound HTTP sockets. Keep them as supporting hardening layers, not proof that cloud metadata access is denied.

## 9. Provider-Specific Risk Reduction Configurations

### 9.1. AWS

- [ ] On eligible EC2 instances, enforce IMDSv2-only per policy; consider disabling the endpoint when nodes do not need it.
- [ ] Set the lowest hop limit **compatible with legitimate agents and runtimes**; test in staging before updating node pools.
- [ ] Never let apps borrow broad node roles; use workload-scoped IRSA/EKS Pod Identity or ECS task roles.
- [ ] IAM trust policies scope tightly to the exact ServiceAccount/namespace and source conditions.
- [ ] Audit dedicated task/Pod credential endpoints rather than assuming only EC2 IMDS.
- [ ] Monitor CloudTrail/audit logs and baseline node/workload API calls; test agents/CNIs when blocking metadata.

### 9.2. Azure / AKS

- [ ] Determine who genuinely needs VM metadata.
- [ ] Never treat the `Metadata: true` header as a standalone SSRF defense.
- [ ] Use Microsoft Entra Workload ID with federated credentials per Pod/ServiceAccount.
- [ ] Apply least-privilege cloud RBAC to managed identities/workloads; review resource scopes.
- [ ] Inspect CNI/network policies, `hostNetwork`, and agents; monitor API audits.

### 9.3. Google Cloud / GKE

- [ ] Distinguish Compute Engine metadata from the GKE metadata server.
- [ ] Use Workload Identity Federation for GKE where appropriate, avoiding broad node service accounts for Pods.
- [ ] Never treat `Metadata-Flavor: Google` as proof SSRF cannot occur.
- [ ] Test how egress restrictions affect legitimate SDK/agent credential fetching.
- [ ] Review Cloud Audit Logs, IAM bindings, egress policies, and per-node-pool/version configs.

### 9.4. One Cloud Setting Does Not Cover Every Route

Blocking EC2 IMDS while a workload still obtains credentials via a dedicated agent leaves IAM risk intact according to workload permissions. Using workload identity while granting an overly broad role still lets an exploited process abuse those permissions. Control **both reachable endpoints** and **permissions those endpoints grant**.

## 10. Anomaly Detection, Triage, and Incident Handling

### 10.1. Signal Sources

| Source | What It Reveals | Limitations |
| --- | --- | --- |
| Application/API logs | User, input category, request ID, URL policy verdict | Never log credentials, metadata contents, or tokens |
| Egress proxy | Host/IP/port, allow/deny, bytes, timestamp | Can be bypassed if direct routes remain open |
| CNI/eBPF/host firewall | Pod/namespace/node, connections, and verdicts | Confirm whether link-local/hostNetwork are observed |
| DNS telemetry | Internal hostnames, private IP resolutions | IP literals or cached DNS will not appear |
| Cloud audit | IAM identity and out-of-baseline API calls | Reading metadata does not always appear as an admin API call |
| Kubernetes audit | Pod configs, ServiceAccounts, policy changes | Does not log individual outbound HTTP requests |
| Runtime monitoring | Connection/process anomalies | Must correlate against legitimate traffic |

### 10.2. Example Alert Rules

| Rule | Signal | What to Check |
| --- | --- | --- |
| S01 | Fetcher needing no cloud identity calls link-local/node service | Legitimate agent or SSRF attempt? |
| S02 | URL target denied for private/service CIDR | User input, parser, redirect, or DNS |
| S03 | Public hostname DNS returns private IP on connect | Approved split-horizon DNS? |
| S04 | HTTP redirect switches to off-allowlist origin | Does the client revalidate every hop? |
| S05 | Pod/node IAM role calls out-of-baseline cloud APIs after alert | Role, session, source, and resource |
| S06 | Workload uses `hostNetwork`/ServiceAccount token out of policy | Was deployment change approved? |
| S07 | Proxy/CNI telemetry drops while traffic continues | Collector outage or bypass? |

Never declare credentials leaked solely from a denied connection; equally, never ignore alerts when cloud audit shows a role acting out of scope.

### 10.3. Runbook When Metadata Credential Compromise Is Suspected

1. **Open incident:** record Pod UID, namespace, node, image digest, alert source, and timestamp.
2. **Scope:** correlate user requests, app logs, redirects/DNS, egress/CNI, and cloud audits.
3. **Controlled isolation:** pause URL fetching or block egress from the suspect workload without disrupting critical node agents.
4. **Assess identity:** list node role/workload role permissions and potentially exposed sessions.
5. **Mitigate credential risk:** narrow IAM permissions, revoke sessions/credentials per provider mechanism as needed; never merely restart containers.
6. **Preserve evidence:** redacted logs, IAM policies, metadata settings, Pod specs, timeline, and decisions.
7. **Remediate:** fix fetch code, add egress/proxy controls, shrink IAM, and harden cloud metadata.
8. **Roll out and verify:** build/test/scan/sign new image, deploy by digest, verify Pod `imageID`, and monitor post-fix.

**Severity classification:** `blocked SSRF attempt` differs from `metadata access plausible` and `credential misuse confirmed`. Base decisions on outcomes, real network paths, response behavior (never copy secrets), IAM, and cloud audits.

## 11. Lab A — Demonstrating SSRF Against Mock Metadata on Localhost

**Goal:** observe clearly that the client calls the application on one port while **the server-side application** fetches an internal resource from another port. This lab permits strictly **one fixed mock endpoint** on `127.0.0.1` and cannot query real cloud IMDS.

**Prerequisites:** Python 3.10+ on Linux/macOS/WSL or equivalent lab host. No cloud account, secrets, registry, or tokens needed.

### 11.1. Start Two Mock HTTP Servers

In the first terminal:

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"
echo "LAB_DIR=$lab_dir"

cat > "$lab_dir/mock_ssrf.py" <<'PY'
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit, parse_qs
from urllib.request import urlopen

# Local loopback only, single fixed mock URL.
MOCK_URL = "http://127.0.0.1:18081/demo"
FAKE_BODY = b'{"identity":"lab-only","credential":"NOT_A_SECRET"}'

class MockMetadata(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/demo":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(FAKE_BODY)

class DemoFetcher(BaseHTTPRequestHandler):
    def do_GET(self):
        req = urlsplit(self.path)
        if req.path != "/fetch":
            self.send_error(404)
            return
        url = parse_qs(req.query).get("url", [""])[0]

        # SAFETY GUARD FOR LAB: reject any other URL.
        if url != MOCK_URL:
            self.send_error(400, "Only the local mock URL is allowed")
            return

        with urlopen(url, timeout=2) as upstream:
            data = upstream.read(1024)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

metadata = ThreadingHTTPServer(("127.0.0.1", 18081), MockMetadata)
Thread(target=metadata.serve_forever, daemon=True).start()

print("Mock 127.0.0.1:18081, fetcher 127.0.0.1:18080")
ThreadingHTTPServer(("127.0.0.1", 18080), DemoFetcher).serve_forever()
PY

python3 "$lab_dir/mock_ssrf.py"
```

The mock metadata server returns `NOT_A_SECRET`; it is **not a real credential**. Both servers bind strictly to loopback. The fetcher enforces an exact URL check as a lab guardrail; real programs become vulnerable to SSRF when destination checks are loose or absent.

### 11.2. Call the Fetcher from a Second Terminal

```bash
curl --get \
  --data-urlencode 'url=http://127.0.0.1:18081/demo' \
  'http://127.0.0.1:18080/fetch'
```

Expected:

```json
{"identity":"lab-only","credential":"NOT_A_SECRET"}
```

Even though the client only called `127.0.0.1:18080`, the application there issued a **second request** to `127.0.0.1:18081`. This illustrates SSRF mechanics using a purely local mock target.

### 11.3. Test Rejecting Non-Lab Targets

```bash
curl -i --get \
  --data-urlencode 'url=http://127.0.0.1:18082/not-allowed' \
  'http://127.0.0.1:18080/fetch'
```

Expect HTTP **400** with no outbound request to port 18082. This demonstrates **pre-fetch destination blocking**. It does not prove DNS/redirect/IPv6 bypasses are solved since the lab simulates only one exact URL.

### 11.4. Post-Lab Questions

1. Which request was initiated by the client and which by the server?
2. If the server has a route to an internal network the client lacks, whose network privileges are abused?
3. Can you conclude real cloud metadata is exposed from this lab? **No.**
4. When adding redirects or DNS to a real HTTP client, what must be rechecked?
5. Why are egress proxies/firewalls still needed even when code has an allowlist?

### 11.5. Cleanup

Stop the first terminal with `Ctrl+C`. The temporary directory was created in the first terminal; `lab_dir` will not exist automatically in the second terminal. Use the variable in the creating terminal or the printed path, then delete **only the lab directory**:

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Never substitute root paths like `/tmp` or shared directories.

## 12. Lab B — Verifying Egress NetworkPolicy on Kubernetes

**Goal:** prove Pod-to-Pod flows are permitted/denied per policy. Use **mock metadata strictly inside a lab namespace**; **never access real cloud IMDS**.

**Prerequisites:** test cluster with a CNI supporting NetworkPolicy, permissions to create namespaces/Pods/NetworkPolicies, `kubectl`, and permission to pull approved public images. If the environment lacks CNI NetworkPolicy support, record the result as **ineligible for lab**, never claiming deny is enforced.

### 12.1. Create a Dedicated Namespace

```bash
kubectl create namespace ssrf-lab
```

If the namespace already exists, verify ownership or pick another name; never delete or overwrite others' resources.

### 12.2. Two Pods: Mock Metadata and Client

Save the following as `ssrf-lab-pods.yaml` in your test directory:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: mock-metadata
  namespace: ssrf-lab
  labels:
    app: mock-metadata
spec:
  containers:
    - name: mock
      image: python:3.12-alpine
      command: ["/bin/sh", "-c"]
      args:
        - |
          mkdir -p /tmp/mock
          printf '%s\n' '{"role":"lab-demo","credential":"FAKE_ONLY"}' > /tmp/mock/info.json
          exec python3 -m http.server 8080 --bind 0.0.0.0 --directory /tmp/mock
      ports:
        - containerPort: 8080
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: requester
  namespace: ssrf-lab
  labels:
    app: requester
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
```

**Note:** This lab manifest may be rejected by production policies requiring non-root, image signatures/digests, or read-only filesystems. Where required, use approved lab images and add matching `securityContext`; **never relax production admission policies just to run a lesson**.

Apply and wait for Pods:

```bash
kubectl apply --dry-run=client -f ssrf-lab-pods.yaml
kubectl apply -f ssrf-lab-pods.yaml

kubectl -n ssrf-lab wait \
  --for=condition=Ready pod/mock-metadata --timeout=120s
kubectl -n ssrf-lab wait \
  --for=condition=Ready pod/requester --timeout=120s
```

### 12.3. Establish Connectivity Baseline

Use **Pod IP** to decouple results from cluster DNS:

```bash
target_ip="$(kubectl -n ssrf-lab get pod mock-metadata \
  -o jsonpath='{.status.podIP}')"

test -n "$target_ip"

kubectl -n ssrf-lab exec requester -c client -- \
  wget -qO- -T 3 "http://$target_ip:8080/info.json"
```

**Expected:** JSON containing `FAKE_ONLY`. If the baseline fails, check CNI, images, networking, Pod logs, and other policies before applying deny. Only after baseline PASSes do subsequent block tests hold meaning.

### 12.4. Apply `deny-egress`

Save as `ssrf-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-client-egress
  namespace: ssrf-lab
spec:
  podSelector:
    matchLabels:
      app: requester
  policyTypes:
    - Egress
  egress: []
```

```bash
kubectl apply -f ssrf-deny.yaml
kubectl -n ssrf-lab get networkpolicy
```

Wait for the CNI to enforce the policy, then retest:

```bash
kubectl -n ssrf-lab exec requester -c client -- \
  wget -qO- -T 3 "http://$target_ip:8080/info.json"
```

Expect **timeout or refusal** if the CNI enforces and no other NetworkPolicy grants egress. If JSON is still fetched, investigate selectors/namespaces, CNI enforcement, other policies, Pod networking, and existing rules. **The Kubernetes API accepting the object does not prove packets were blocked.**

### 12.5. Allow Only the Mock Target and Retest

Save as `ssrf-allow-mock.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-mock
  namespace: ssrf-lab
spec:
  podSelector:
    matchLabels:
      app: requester
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: mock-metadata
      ports:
        - protocol: TCP
          port: 8080
```

```bash
kubectl apply -f ssrf-allow-mock.yaml

kubectl -n ssrf-lab exec requester -c client -- \
  wget -qO- -T 3 "http://$target_ip:8080/info.json"
```

Expect the request to **succeed again**. This demonstrates additive policies: the allow rule permits one destination/port even with an empty egress policy also selecting `client`.

### 12.6. Accurate Conclusions from the Lab

| Question | Can We Conclude This? |
| --- | --- |
| Mock PodIP was blocked after deny? | Yes, if measurements confirm |
| Flow to mock was restored after allow? | Yes, if measurements confirm |
| CNI enforced Pod-to-Pod NetworkPolicy in the namespace? | Reasonable when both negative and positive tests pass |
| Node/cloud IMDS link-local is definitely blocked? | **No.** Node/link-local paths may differ |
| Cloud credentials cannot leak from the Pod? | **No.** IAM, routes, and agents still require evaluation |
| All namespaces/containers are protected? | **No.** Only Pods selected by policy and paths controlled by the CNI |

### 12.7. Clean Up Exact Scope Resources

```bash
kubectl -n ssrf-lab delete networkpolicy \
  deny-client-egress allow-client-to-mock --ignore-not-found

kubectl -n ssrf-lab delete pod \
  mock-metadata requester --ignore-not-found

# Delete the namespace only if you created it and are certain it holds
# no others' resources.
# kubectl delete namespace ssrf-lab
```

## 13. Lab C — Designing Fetcher Policies and Negative Tests

**Context:** Service `invoice-preview` needs only to fetch data from a server-configured partner API at `https://api.partner.example.invalid`, port 443, path `/v1/invoices/`. Users provide an **invoice ID** instead of a URL. The service needs neither the Kubernetes API nor cloud SDKs.

### 13.1. Accept/Deny Matrix

| Case | Desired Outcome | Reason |
| --- | --- | --- |
| ID matching approved character format | Allow | URL origin managed by server |
| User sends an absolute URL | Deny | Violates data contract |
| URL returns redirect to another origin | Deny or revalidate each hop | Prevents forwarding requests to internal networks |
| Public hostname resolves to private/link-local IP | Deny at connector/proxy | Do not rely solely on domain name |
| HTTP client attempts to send Cookie/Authorization to new origin | Deny, strip headers | Prevents leaking app credentials |
| Scheme other than approved HTTPS | Deny | Disallow expanded protocols |
| Connected IP differs from validated IP | Deny and log | Defends against DNS rebinding/TOCTOU |
| Oversized response or timeout | Abort | Mitigates DoS/cost |
| Pod tries to bypass proxy directly | Deny via CNI/host control | Defense in depth |
| DNS/egress telemetry lost | Alert and investigate | Never assume blind controls are active |

### 13.2. Writing the Test Suite

Minimum test set:

1. Positive: valid resource ID builds exact fixed-origin URL.
2. Negative: strictly prevent users from altering scheme/host/port.
3. Redirect: mock returns 302 to another origin; client refuses to follow automatically.
4. DNS: mock resolver returns private/link-local or swaps IP after check; connection is denied.
5. IPv6: IPv6 ULA, loopback, link-local, and IPv4-mapped addresses handled properly.
6. Headers: `Authorization`/Cookie not forwarded to other origins.
7. Runtime: fetcher holds no node role permissions, Kubernetes API access, or out-of-policy egress.
8. Audit: logs verdicts and request IDs without recording tokens/metadata responses.

**Assessment:** unit tests for URL parsers alone are insufficient to claim egress is protected. Run integration tests in staging with matching CNI, proxy, DNS, and cloud identities, using mock endpoints rather than fetching real cloud credentials.

## 14. Lab D — Tabletop Response When SSRF Risks Touching Node IMDS

**Simulated scenario:** `pdf-renderer` in namespace `reports` converts HTML to preview images. The node cloud role holds object-storage read permissions beyond the renderer's needs. SIEM logs a connection flow from the renderer to a link-local address; simultaneously, cloud audit shows unusual API calls by the node role, yet there is no proof metadata responses or tokens were retrieved. Some system agents legitimately use metadata.

### 14.1. Role Assignments

| Role | Responsibilities | Evidence to Collect |
| --- | --- | --- |
| Incident commander | Opens and coordinates incident; prioritizes by impact | Timeline, decisions, owners |
| Application engineer | Identifies HTML/URL inputs, redirects/subresources, and fetch code | Request IDs, code paths, build digest |
| Platform/CNI owner | Inspects Pod IP/`hostNetwork`, routes, CNI enforcement, and node policies | Pod UID, node, CNI/host verdict |
| Cloud IAM owner | Identifies node/workload role, scope, and session revocation options | Policies, cloud audit, identity mapping |
| Security analyst | Correlates flow timelines and cloud APIs | Redacted logs, correlation |
| Release/SRE | Remediates, canaries, rolls out, and verifies runtime | CI evidence, image digest, Pod `imageID` |

### 14.2. Tough Decisions

**Question 1:** Can we conclude credentials were stolen?  
**Answer:** Not yet; the suspicious connection and out-of-baseline API calls warrant urgent investigation into response paths, roles/sessions, cloud audits, and additional evidence.

**Question 2:** Does simply setting `automountServiceAccountToken: false` solve it?  
**Answer:** Not directly: Kubernetes API tokens are distinct from node/cloud workload credentials.

**Question 3:** What problems can blocking all metadata immediately cause?  
**Answer:** It can break node bootstrapping, CNI, autoscalers, SDKs, or legitimate workload identity agents fetching credentials. Design narrow exceptions and test them.

**Question 4:** Why is rolling back the image insufficient?  
**Answer:** Roles/sessions may already be compromised and metadata exposure persists at the node/CNI layer; IAM and egress controls must be addressed.

**Question 5:** Which fields link cloud audits and Pods?  
**Answer:** Pod UID, namespace, node, image digest, deployment revision, timeline, cloud role/session identity, and egress request metadata.

### 14.3. Response Plan

1. Isolate untrusted fetch/subresource flows and restrict renderer egress.
2. Preserve logs safely; identify node role and workload identity; narrow/revoke at-risk permissions/sessions.
3. Inspect CNI/host routes and cloud metadata config without requesting real credentials yourself.
4. Fix URL fetcher and sandbox PDF renderer; reduce cloud permissions and block proxy bypasses.
5. Build/test/scan/sign new image, deploy by digest, and verify Kubernetes Pod `imageID`.
6. Monitor cloud API calls and outbound anomalies, and document residual risk.

## 15. End-to-End DevSecOps Controls

### 15.1. Before and During Build

- Threat-model URL-accepting APIs, webhook callbacks, image/PDF renderers, and Git importers.
- Prefer resource IDs and fixed origins over arbitrary URLs.
- Include negative tests for redirects, DNS rebinding, IPv6, credentials, and response sizes.
- Scan dependencies; maintain SBOMs and audit URL parser/HTTP client libraries.
- Never bake secrets or cloud credentials into images; never build images expecting default Docker socket mounts.
- Use non-root, minimal capabilities, seccomp, and read-only root filesystems where supported.

### 15.2. In CI/CD and Deployment

- Assign least-privilege cloud IAM roles per ServiceAccount/task; never rely on broad node roles for apps.
- Apply default-deny egress for fetchers, allowlisting required proxies/destinations per CNI support.
- Forbid `hostNetwork`, `hostPath`, and `privileged` for workloads without genuine need.
- Verify cloud metadata settings and agent dependencies before blocking.
- Separate untrusted-data fetching workers/nodes from workloads holding sensitive DB/cloud IAM privileges.
- Sign images/provenance and deploy by digest; verify admission and `imageID`.
- Never treat signatures/SBOMs as proof that code is free of SSRF.

### 15.3. In Runtime and Response

- Log request IDs, actors, chosen origins, destination verdicts, and Pod UIDs (redacted).
- Monitor egress/CNI/host flows, DNS, and IAM role API calls against baselines.
- Drill distinguishing blocked SSRF attempts vs. plausible credential access vs. confirmed compromise.
- Revoke/reduce IAM permissions when exposed rather than only restarting Pods.
- Periodically review new namespaces/node pools and changes to CNI, proxies, or metadata modes.

## 16. Production Verification Checklist

- [ ] All server-side URL fetch/render features have an SSRF threat model.
- [ ] Clients supply only resource IDs where business logic permits; server controls origins.
- [ ] Scheme/host/port parsed strictly; `userinfo` and unneeded protocols blocked.
- [ ] Redirects disabled or revalidated/enforced per hop.
- [ ] DNS A/AAAA, IPv6, mapped IPs, and DNS rebinding/TOCTOU checked at connector/proxy.
- [ ] HTTP clients never forward `Authorization`/Cookie headers to unapproved origins.
- [ ] Timeouts, size limits, rate limits, concurrency caps, and MIME validation enforced.
- [ ] Egress proxy/firewall/CNI enforcement operates independently of input validation.
- [ ] Active CNI enforces NetworkPolicy, verified with positive/negative network tests.
- [ ] Limitations regarding link-local, node traffic, `hostNetwork`, and NAT are documented.
- [ ] Never claim IMDS is blocked solely because a Pod-to-Pod test passed.
- [ ] Cloud metadata mode hardened and tested without breaking legitimate agents.
- [ ] Dedicated task/Pod metadata/credential agent endpoints inventoried.
- [ ] Node/workload IAM separated, with least-privilege trust policies and resource/action permissions.
- [ ] Kubernetes ServiceAccount tokens disabled from auto-mounting when unused.
- [ ] Fetchers run without `privileged`, sensitive `hostPath`, or Docker socket mounts.
- [ ] Logs exclude credential/metadata secrets while retaining request IDs and policy verdicts.
- [ ] Alerts fire on anomalous cloud API calls following suspicious outbound traffic.
- [ ] Playbooks exist for isolation, IAM containment, evidence preservation, and rebuild/rollout.
- [ ] Periodic drills use mock endpoints without touching real cloud credentials.

## 17. Common Misconceptions

**"A non-root container cannot call cloud metadata."** False. UID/GID govern process/file permissions; HTTP egress is a separate networking/identity matter.

**"IMDSv2 eliminates all SSRF."** False. It mitigates many scenarios via tokens/methods without replacing input validation, network controls, and least privilege.

**"Azure/GCP metadata headers automatically block SSRF."** Not guaranteed. Any HTTP client allowing custom headers can craft a compliant request.

**"Default-deny egress NetworkPolicy definitely blocks node metadata."** Cannot be asserted without understanding your CNI, `hostNetwork`, NAT, link-local, and agent paths.

**"Workload identity makes credentials unabusable."** No. It separates node/workload roles and shrinks permissions; an exploited app can still exercise its granted permissions.

**"Disabling `automountServiceAccountToken` removes all cloud credential risk."** No. Kubernetes API tokens are separate from cloud IAM mechanisms.

**"No cloud metadata logs means no connection occurred."** No. IMDS requests may not appear in Cloud Audit Logs like cloud API actions.

**"One connection to metadata proves credentials leaked."** Insufficient: evaluate responses, access scope, token usage, and other sources.

**"With TLS, image signatures, and SBOMs, SSRF cannot happen."** Those controls solve other problems; a signed image can still ship vulnerable URL-fetching code.

## 18. Self-Check Questions and Answers

1. Why can SSRF reach targets an external client cannot call?
2. How do a node role and a workload role differ?
3. Why is IMDSv2 helpful yet insufficient to stop every SSRF?
4. Why is string comparison on URLs or blocking one single IP insufficient?
5. What risks do redirects and DNS rebinding create?
6. When no NetworkPolicy selects a Pod, what is default egress behavior?
7. How do multiple NetworkPolicies selecting the same Pod combine rules?
8. Does a PodIP deny test prove node IMDS is blocked?
9. Why does `automountServiceAccountToken: false` not replace cloud IAM least privilege?
10. If the CNI does not enforce NetworkPolicy, what should be done?
11. If a Pod's role makes unusual cloud API calls after an SSRF alert, is restarting the Pod enough?
12. Why can blocking all metadata cause an outage?
13. When can credential compromise be concluded as confirmed?
14. What negative tests should a fetcher have?
15. What evidence should be saved when closing an incident?

**Answers:** (1) requests originate with the server's network identity/routes; (2) node roles belong to the node while workload roles belong to the Pod/task; (3) tokens/methods raise the bar, yet client-controlled methods/headers remain a risk; (4) multiple IP/URL encodings, DNS, redirects, and alternate endpoints exist; (5) actual destination differs from initial validated target; (6) typically not egress-isolated by NetworkPolicy; (7) union of allow rules; (8) no; (9) Kubernetes tokens differ from cloud credentials; (10) adopt enforcing CNI/egress proxy/host enforcement and test; (11) no, must contain IAM/sessions and investigate; (12) agents/SDKs depend on it; (13) when evidence confirms credentials were exfiltrated/abused; (14) rogue schemes/URLs, redirects, DNS/private IPs, header leaks, timeouts, proxy bypasses; (15) timeline, Pod UID/image digest, IAM mapping, redacted egress/cloud logs, remediation, and verification.

## 19. References

The official documentation below helps select exact controls for your **live cloud/CNI/SDK versions**:

- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — input and network defenses against SSRF.
- [AWS EC2 Instance Metadata Service](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html) — IMDSv2 and instance metadata settings.
- [AWS EKS IAM Roles for Service Accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html) — IAM scoped to Kubernetes ServiceAccounts.
- [AWS EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-association.html) — binding roles to Pods.
- [Azure Instance Metadata Service](https://learn.microsoft.com/en-us/azure/virtual-machines/instance-metadata-service) — metadata endpoint and HTTP headers.
- [AKS Microsoft Entra Workload ID](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview) — federated credentials for workloads.
- [Google Cloud VM Metadata](https://cloud.google.com/compute/docs/metadata/overview) — metadata and access requirements.
- [GKE Workload Identity Federation](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity) — per-workload IAM on GKE.
- [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — policy semantics, ingress/egress.
- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — runtime privilege hardening.
- [Docker Networking](https://docs.docker.com/engine/network/) — bridge, host networking, and container network paths.

**Key takeaway:** SSRF turns an application into a **request proxy** acting on behalf of untrusted users. In the cloud, metadata or credential agents amplify consequences if node/workload roles hold broad permissions. Reduce risk with **allowlisted fetcher design, enforced egress, metadata hardening, least-privilege IAM/workload identity, auditing, and drills**. Never rely on a single Pod-to-Pod check, header, or flag to conclude all paths to cloud metadata are safe.
