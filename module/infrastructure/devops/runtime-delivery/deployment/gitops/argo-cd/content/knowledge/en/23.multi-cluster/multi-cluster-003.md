# Verifying Network Paths and Certificates to the Kubernetes API

A cluster already registered in Argo CD may still be unreachable from `application-controller`. A personal workstation has a different VPN, DNS, or trust store than a Pod; the endpoint in kubeconfig may be localhost, an internal address, or a hostname that does not match the certificate. Therefore, multi-cluster verification needs to start from the exact origin sending the request and proceed in order through DNS, TCP, proxy, TLS, and only then authentication/authorization.

This lesson builds a workflow to collect evidence without printing tokens or private keys. The hands-on section uses one management cluster and one target lab cluster; initial network/TLS probes send no credentials.

## 1. Identifying the exact flow to verify

```mermaid
flowchart LR
    Laptop[Operator workstation] -->|CLI or UI| Argo[Argo CD API server]
    Controller[Application controller in management cluster] --> DNS[DNS and routing]
    DNS --> Egress[Egress, NAT, firewall, or proxy]
    Egress --> LB[API endpoint or load balancer]
    LB --> API[Target cluster Kubernetes API]
```

The application controller observes live state and reconciles target cluster resources. The Argo CD server also has operations requiring cluster connections, but the path from a personal machine to the UI does not substitute for testing from the controller actually responsible for the cluster. [Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

If using HA/sharding, note which controller Pod/shard handles the cluster. Results from a Pod on node A can differ from a Pod on node B due to routes, NAT, DNS, or policies. Do not test only one Pod and claim every replica has connectivity.

Distinguish the TLS connections:

| Connection | Certificate/CA involved |
| --- | --- |
| CLI/browser → Argo CD server | Argo CD endpoint certificate |
| Repo-server → Git/Helm repository | Repository source trust |
| Argo CD → Target Kubernetes API | CA and TLS settings in cluster configuration |
| Controller → HTTPS proxy, if present | Separate trust for the proxy per client and configuration |

Fixing Git's CA or using `--insecure` when logging in to the Argo CD server is not how you fix the target Kubernetes API certificate.

## 2. Layer-by-layer testing instead of rotating tokens prematurely

| Layer | Question | Appropriate evidence |
| --- | --- | --- |
| Endpoint | Calling the right server URL, port, and base path? | Verified cluster registration and control plane info |
| DNS | What address does the hostname resolve to from the Pod? | A/AAAA records, resolver, query timestamp |
| TCP/route | Can you connect to the target port over the designed path? | TCP connection and timeout/reset/refused |
| Proxy | Does the request go direct or through a proxy? | Proxy config and CONNECT response if applicable |
| TLS | Are CA, hostname, SNI, and validity period valid? | Chain/hostname verification and certificate metadata |
| HTTP/API | Does the remote side return a Kubernetes response? | HTTP status, content type, and expected body |
| Authentication/RBAC | Is the identity accepted and authorized? | 401/403 errors, discovery/list/watch with the right identity |

A TCP timeout error will not be fixed by replacing a bearer token. An `x509` unknown authority error is not an RBAC issue. Conversely, an HTTP 403 after TLS verification succeeds should not be lumped under "no network connectivity".

Successful ping is not required for the Kubernetes API to work: ICMP may be blocked while TCP to the API is allowed. Nor should a single successful TCP connect be used to conclude that the certificate and API are valid.

## 3. Choosing an endpoint reachable by the controller

The cluster server URL must be valid from Argo CD's location, not only from the registrant's kubeconfig:

```text
https://api.lab-b.example:6443
```

Cases to recognize:

- `https://127.0.0.1:<port>` is typically a local proxy/tunnel on the user's workstation; inside a Pod it points to the Pod itself, not the personal machine.
- A private IP only works if the management cluster has matching routes, DNS, and network policies.
- A public endpoint may restrict source IPs; whitelist the actual NAT/egress addresses, not an assumed Pod IP or laptop IP.
- `https://kubernetes.default.svc` is the API of the cluster where the Pod runs; it does not represent every remote cluster.
- An endpoint with a base path through a gateway must preserve that path in configuration and probes.

The cluster registration command offers endpoint options such as kubeconfig, kube-public, or internal depending on context. Choosing internal does not create a route or tunnel between two clusters. Review the actual URL after registration. [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

For a private control plane, coordinate with the infrastructure team on peering/VPN/transit, bidirectional routing, firewall/security groups, and private DNS paths. Record the actual source after NAT; do not adjust API ingress for a guessed address.

## 4. Understanding Argo CD cluster TLS configuration

Cluster registration has a JSON transport configuration. The illustration below shows only network/TLS fields:

```json
{
  "proxyUrl": "",
  "tlsClientConfig": {
    "insecure": false,
    "caData": "BASE64_OF_THE_APPROVED_TARGET_CA_BUNDLE",
    "serverName": "api.lab-b.example"
  }
}
```

Do not use this JSON to overwrite the entire existing config; real config may contain a bearer token, client certificate/key, or exec/cloud authentication that must be preserved.

Meaning:

| Field | Role |
| --- | --- |
| `caData` | Base64-encoded PEM CA bundle in the JSON configuration |
| `serverName` | Name used for SNI and certificate verification; if empty, uses the endpoint hostname |
| `insecure=false` | Keeps server certificate verification enabled |
| `proxyUrl` | Proxy used by the Kubernetes client to reach the API server |
| `certData/keyData` | Client certificate/key if using TLS client authentication |

`caData` is CA certificate data, not a bearer token and not a private key. Do not confuse the base64 layer of the field inside JSON with the base64 encoding of `data.config` in a Kubernetes Secret; two separate encoding layers can appear when reading from the Secret API. [Declarative cluster configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

`serverName` does not change DNS or the TCP target. It helps the client verify an intentionally designed TLS identity with an appropriate certificate; it is not an arbitrary value to mask calling the wrong cluster.

### 4.1. What must be valid on the certificate

- The chain must build up to the right trusted CA for the target endpoint.
- The verification name must match a Subject Alternative Name of the certificate; for an IP endpoint, an IP SAN or an officially designed `serverName` is required.
- The current time must fall within the certificate validity period; check the environment clock as well.
- The load balancer/proxy must route to the right certificate/endpoint, including when SNI is used.
- If the server requires mTLS, the client certificate/key must also be valid and issued for the right purpose.

Do not take a certificate just received from an untrusted connection and add it to the trust store simply to make the test pass. The CA must be verified through cluster administration or trusted PKI sources. [Kubernetes certificate guidance](https://kubernetes.io/docs/tasks/administer-cluster/certificates/).

## 5. Collecting inventory without leaking cluster credentials

Start with contexts and controller Pods:

```bash
export MGMT_CONTEXT='management-lab'
export TARGET_CONTEXT='target-lab-b'
export ARGO_CONTEXT='argocd-lab'
export ARGO_NAMESPACE='argocd'
set -o pipefail

kubectl config get-contexts
argocd context
kubectl --context "$MGMT_CONTEXT" -n "$ARGO_NAMESPACE" get pods \
  -l app.kubernetes.io/name=argocd-application-controller -o wide
```

Labels may vary depending on installation method; choose the confirmed workload. Record Pod name, UID, node, Pod IP, and timestamp. With sharding, identify the controller responsible for the cluster using your operational tooling.

Inspect cluster inventory with granted Argo CD permissions; do not dump full credential data into tickets. If reading the registration Secret is necessary, only authorized administrators should do so, extracting only needed fields.

For example, given a known Secret name, view a redacted summary of the configuration:

```bash
export CLUSTER_SECRET='cluster-lab-b-registration'

kubectl --context "$MGMT_CONTEXT" -n "$ARGO_NAMESPACE" \
  get secret "$CLUSTER_SECRET" -o jsonpath='{.data.config}' \
  | base64 --decode \
  | jq '{
      tls: {insecure: .tlsClientConfig.insecure,
            serverName: .tlsClientConfig.serverName,
            hasCAData: ((.tlsClientConfig.caData // "") | length > 0),
            hasClientCert: ((.tlsClientConfig.certData // "") | length > 0)},
      proxyConfigured: ((.proxyUrl // "") | length > 0),
      auth: {hasBearerToken: ((.bearerToken // "") | length > 0),
             hasExecProvider: (.execProviderConfig != null),
             hasCloudAuth: (.awsAuthConfig != null)}
    }'
```

The command prints only selected values/booleans, not the bearer token or `keyData`. `proxyUrl` can also contain credentials, so the example prints only whether it is configured. Do not insert `tee` before `jq` or dump the entire Secret when sharing evidence.

If the CA is issued through an internal PKI source, use the CA bundle from that source. If you need to inspect the exact CA stored in the registration, extract only `caData` to a file outside Git in a protected environment:

```bash
umask 077
kubectl --context "$MGMT_CONTEXT" -n "$ARGO_NAMESPACE" \
  get secret "$CLUSTER_SECRET" -o jsonpath='{.data.config}' \
  | base64 --decode \
  | jq -er '.tlsClientConfig.caData | select(type == "string" and length > 0)' \
  | base64 --decode > target-ca.pem

openssl x509 -in target-ca.pem -noout -subject -issuer -dates -fingerprint -sha256
```

If `caData` is empty, skip using this file and determine which trust store the client relies on. Do not create an empty CA file and pass `-k` to bypass errors. The `x509` command above displays the first certificate if the bundle has multiple certificates; inspect the full bundle with PKI tools when needed.

A CA certificate contains no private key, yet can still reveal internal names. Share only necessary metadata. Do not extract `certData/keyData` for server TLS tests that do not require client authentication.

## 6. Choosing a representative diagnostic environment for the controller

Ideal results come from the network namespace/path of the failing controller Pod. If the controller image already includes suitable tools, `exec` may be used read-only for inspection. Do not assume the image has `sh`, `curl`, `openssl`, or `nc`.

When tools are missing, administrators choose an approved diagnostic approach such as an ephemeral debug container or a dedicated utility Pod. Do not install packages or modify production images live just to run probes. [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/).

Utility Pod attributes to match:

| Attribute | Why it matters |
| --- | --- |
| Namespace, labels, and NetworkPolicy | May be matched by different egress policies than the controller |
| Node/subnet/egress NAT | Source IP and routing may differ |
| DNS policy/config | Resolver and private DNS results may differ |
| Proxy/sidecar/service mesh | Requests may traverse a different path |
| Trust bundle | Which CA tools use to verify TLS |
| Cloud identity/ServiceAccount | Affects the auth stage if used, not needed for initial TLS probes |

Being in the same namespace does not prove two Pods share identical network policies. Do not blindly copy every label/ServiceAccount from the controller onto a debug Pod; configure diagnostics per runbook and note remaining differences.

In the lab, assume the administrator has prepared the `api-network-probe` Pod with `curl`, OpenSSL, `getent` or `nslookup`, `nc`, and `timeout`; the right cluster's public CA is mounted read-only at `/diagnostics/target-ca.pem`. The Pod needs no target cluster token for DNS/TCP/TLS steps.

```bash
export PROBE_POD='api-network-probe'
export PROBE_CONTAINER='tools'
kubectl --context "$MGMT_CONTEXT" -n "$ARGO_NAMESPACE" \
  exec -it "$PROBE_POD" -c "$PROBE_CONTAINER" -- sh
```

Select the actual prepared Pod/container name rather than running placeholders against an arbitrary Pod. Subsequent commands run inside that probe environment. Example URLs/IPs must be replaced with the confirmed target endpoint.

## 7. Lab: walking through DNS and TCP first

### 7.1. Declaring a consistent set of values

```bash
export API_HOST='api.lab-b.example'
export API_PORT='6443'
export API_URL='https://api.lab-b.example:6443'
export API_TLS_NAME='api.lab-b.example'
export API_CA='/diagnostics/target-ca.pem'
```

`API_URL` comes from the server URL Argo CD actually uses. `API_TLS_NAME` comes from `serverName` if the config overrides it, otherwise the hostname of the URL. The lab uses a DNS hostname with no base path; if the real endpoint has a gateway path or IPv6, adjust the commands accordingly without breaking URL structure.

Read CA metadata before connecting:

```bash
openssl x509 -in "$API_CA" -noout -subject -issuer -dates -fingerprint -sha256
```

Cross-check the fingerprint/issuer against the target cluster; do not deduce that two clusters from the same provider share the same CA.

### 7.2. Testing name resolution

```bash
getent ahosts "$API_HOST"
```

If the image lacks `getent`, use `nslookup/dig` per your prepared tools. Record A/AAAA records and the resolver. Compare against control plane/LB addresses confirmed by administration, not solely against laptop results.

If lookup fails, check typos, private DNS zones, forwarding, CoreDNS/upstream, DNS policies, and Pod DNS configuration. If multiple addresses are returned, check whether all point to the right endpoint and are reachable; one bad address can cause intermittent failures.

### 7.3. Testing the port over the designed direct path

```bash
nc -vz -w 5 "$API_HOST" "$API_PORT"
```

`nc` syntax varies by implementation; use the equivalent timeout flag of your confirmed tool. If the system is designed to require a proxy, this direct TCP probe does not represent a proxied client request; move to the proxy section to test the right path.

Classify the result:

| Result | Next direction to inspect |
| --- | --- |
| Timeout | Routing, egress policy, firewall/drop, private endpoint, or return path |
| Connection refused | Target reachable but no listener or actively rejected |
| Early Reset/EOF | LB/proxy/backend or protocol; check logs and timestamps |
| TCP connected | Proceed to TLS; do not conclude API is right or credentials are valid |

NetworkPolicy depends on the enforcing CNI plugin and actual target selectors/sources. Check controller egress to the API along with required DNS egress, rather than opening all egress just to make the probe pass. [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

## 8. Testing TLS with real verification

### 8.1. Handshake, chain, and hostname

In the prepared probe environment, test the lab's direct path:

```bash
timeout 15s openssl s_client \
  -connect "${API_HOST}:${API_PORT}" \
  -servername "$API_TLS_NAME" \
  -verify_hostname "$API_TLS_NAME" \
  -CAfile "$API_CA" \
  -verify_return_error \
  -brief < /dev/null
```

Require a successful verification result, the right verification name, and no chain/time/hostname errors. `timeout` is an external time-limiting utility; if missing in the image, use a confirmed equivalent timeout mechanism.

`-servername` sends SNI, while `-verify_hostname` enforces hostname checking. `-verify_return_error` causes verification errors to fail the command rather than merely printing them and continuing as `s_client`'s default debug behavior does. Seeing `CONNECTED` alone is insufficient to consider TLS valid. [OpenSSL s_client](https://docs.openssl.org/3.5/man1/openssl-s_client/).

This OpenSSL command does not automatically apply Kubernetes client `proxyUrl` or `HTTP_PROXY`. If Argo CD goes through a proxy, run the right proxy probe and use actual Argo CD client status as final evidence.

### 8.2. Inspecting server certificate metadata

After verifying the endpoint, capture the public certificate chain to inspect SANs/validity:

```bash
timeout 15s openssl s_client \
  -connect "${API_HOST}:${API_PORT}" \
  -servername "$API_TLS_NAME" \
  -verify_hostname "$API_TLS_NAME" \
  -CAfile "$API_CA" \
  -verify_return_error -showcerts \
  < /dev/null > api-handshake.txt 2> api-tls-errors.txt

openssl x509 -in api-handshake.txt -noout \
  -subject -issuer -dates -ext subjectAltName -fingerprint -sha256
```

Check the handshake exit code before interpreting the artifact as verified evidence. `x509` reads the first certificate in the file; inspect the full chain with PKI tools if looking for missing intermediates or an LB returning a different chain.

You can check whether the leaf certificate expires within the next seven days:

```bash
openssl x509 -in api-handshake.txt -noout -checkend 604800
```

`checkend` checks expiration only; it does not replace verifying the chain, hostname, or trust anchor. [OpenSSL x509](https://docs.openssl.org/3.5/man1/openssl-x509/).

Record the current UTC time of the probe environment when `not yet valid/expired` errors occur. Check node/client clocks and control plane rotation schedules; do not spoof extended validity or disable verification to skip time errors.

### 8.3. Hostnames and IP addresses are not arbitrarily interchangeable

If calling the URL by IP while the certificate only has DNS SANs, a client verifying the IP may reject it. Intentional fixes are using the proper DNS endpoint, issuing a certificate with matching SANs, or using a `serverName` designed for that endpoint's identity.

Do not arbitrarily set `serverName` to whatever SAN you see just to make an error vanish. Confirm the certificate genuinely belongs to the target API, routing/LB is right, and the TLS identity is approved by administration.

In the lab, `API_HOST` and `API_TLS_NAME` are identical. When a registration has a `serverName` different from the URL hostname, standard `curl` checks the URL hostname and does not read Argo CD's `serverName` field. Use OpenSSL to test the overridden name properly and cross-check the actual Argo CD client; do not confuse a `curl` probe against another name with controller behavior.

## 9. Unauthenticated HTTP probe

For the lab's direct connection where the URL hostname is the TLS name to verify:

```bash
curl --noproxy '*' \
  --cacert "$API_CA" \
  --connect-timeout 5 --max-time 15 \
  --silent --show-error \
  --dump-header api-response-headers.txt \
  --output api-response-body.txt \
  --write-out 'http_code=%{http_code} remote_ip=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  "${API_URL}/version"
```

There is no Authorization header, client key, or bearer token in this probe. `--noproxy '*'` is only for the lab's designed direct path; if the system uses a proxy, use the proxy probe in the next section. Timeouts prevent measurements from hanging indefinitely.

Read the result using both `curl` exit code and HTTP response:

| Result | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| TLS verify error | Trust/name/time or path-to-endpoint issue remains | Token/RBAC not yet evaluated |
| HTTP 200 with expected version JSON | TCP/TLS/HTTP path to the API works in this probe | Deployment identity has list/watch/apply permissions |
| HTTP 401 | Server requires/has not accepted authentication for the request | Insufficient to conclude network/TLS failed |
| HTTP 403 from Kubernetes API | Request reached HTTP layer and was denied under identity/anonymous context | Argo CD identity is authenticated and holds needed permissions |
| HTTP 301/302 or HTML login | May be hitting another proxy/SSO/gateway | Does not prove reaching the right Kubernetes API |
| HTTP 502/503 from gateway | Gateway responded, but backend/path has an issue | Control plane backend is healthy or reachable |

`curl` intentionally omits `--fail` in the example because we need to observe 401/403. A zero exit code from `curl` only states that the transfer completed under the given options; it does not turn every HTTP status into business success. [curl manual](https://curl.se/docs/manpage.html).

Do not blindly add `-L` together with credentials to follow redirects. Identify redirects and the right endpoint before sending credentials.

### 9.1. Probing each IP while preserving TLS hostname

If DNS returns multiple IPs, select one IP confirmed by the control plane team—for instance, the documentation address below is only a placeholder:

```bash
export API_IP='192.0.2.20'

curl --noproxy '*' \
  --resolve "${API_HOST}:${API_PORT}:${API_IP}" \
  --cacert "$API_CA" \
  --connect-timeout 5 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'http_code=%{http_code} remote_ip=%{remote_ip}\n' \
  "${API_URL}/version"
```

Replace the IP with the real address of the lab endpoint. The URL still uses the hostname, so the probe keeps the TLS identity by hostname while TCP uses the chosen IP. Do not swap the URL to an IP and disable certificate verification just to "compare DNS".

If one IP passes while another IP times out or returns a different certificate, inspect LB/backend/routes and DNS records. `--resolve` is a diagnostic tool, not a way to hardcode a temporary IP in production config to avoid fixing DNS.

For IPv6, use the address/bracket syntax of the corresponding tool. When going through a proxy, hostname resolution may happen at the proxy rather than the client; a direct `--resolve` probe no longer fully represents the proxied path.

## 10. Testing proxies per actual Kubernetes client configuration

If config contains `proxyUrl` or the client uses an environment proxy, check the proxy hostname/port, path to the proxy, CONNECT policy, and trust at each hop. Do not infer that because `repo-server` reaches Git through a proxy, `application-controller` has the same API proxy.

Example HTTP proxy without credentials, on a designed path:

```bash
export API_PROXY='http://proxy.lab.example:3128'

curl --proxy "$API_PROXY" --noproxy '' \
  --cacert "$API_CA" \
  --connect-timeout 5 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'http_code=%{http_code} remote_ip=%{remote_ip}\n' \
  "${API_URL}/version"
```

In this probe, `remote_ip` may be the proxy, not the API backend. If proxy authentication is enabled, use an administratively managed credential mechanism; do not put passwords in URLs, command lines, or artifacts.

With an HTTPS proxy, separate trust for the proxy certificate is needed per client; API CA and proxy CA must not be mixed up. TLS interception, if designed by the organization, also changes the observed identity/chain; cross-check architecture and approved trust rather than adding whatever CA was just received.

Check `NO_PROXY` for the exact client/version and real runtime environment. Proxy implementations do not necessarily share identical domain/CIDR rules. A passing `curl` probe does not automatically prove the Kubernetes client picks the same proxy/bypass behavior.

`proxyUrl` in cluster config applies to Kubernetes API connections. Edit it through the existing Secret/registration owner and preserve other authentication fields; do not overwrite config with a JSON containing only proxy and TLS.

## 11. Separating server TLS from authentication and RBAC

After an unauthenticated probe verifies the network/TLS path, verify Argo CD's actual connection. Use credentials only through existing administrative mechanisms; do not pass bearer tokens into verbose `curl` commands or mount the entire cluster Secret into a debug Pod.

Authentication cases that can raise distinct errors:

| Mechanism | What to check after server TLS |
| --- | --- |
| Bearer token | Token still valid, matching audience/issuer, identity still authorized |
| Client certificate | Cert/key match, cert valid, issuer/client usage and identity accepted by API |
| Exec/cloud authentication | Binary in image, right args/env/identity, reaches token-issuing service |
| Kubernetes RBAC | Discovery/list/watch and resource/namespace permissions per assigned scope |

Failure to fetch a cloud token from an STS/identity endpoint may be a separate network path; do not alter Kubernetes API certificates when the failure actually lies in the credential provider.

HTTP 401 usually relates to a request not yet successfully authenticated; HTTP 403 may mean an authenticated identity or an anonymous context lacks permissions. Read the response and actual identity; do not infer that 403 always proves the Argo CD token is valid. [Authenticating to Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/authentication/), [Controlling API access](https://kubernetes.io/docs/concepts/security/controlling-access/).

From an operator workstation, `kubectl` with admin `TARGET_CONTEXT` succeeding is only a control check for the endpoint/control plane from that workstation. It does not prove the controller in the management cluster has the same network path or the same permissions.

## 12. Re-verifying in Argo CD after fixes

Exit the probe session and return to the admin shell with the chosen contexts. Set the exact server URL matching the cluster registration:

```bash
export TARGET_SERVER='https://api.lab-b.example:6443'

argocd cluster get "$TARGET_SERVER" -o json --argocd-context "$ARGO_CONTEXT" \
  | jq '{name: .name, server: .server, connectionState: .connectionState}'
```

Print only needed fields. Output reflects observed/cached system state and may lag; it does not replace checking the real controller right after changing routes or certificates. [argocd cluster get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_get/).

Select a clearly named lab Application permitted to deploy to the target cluster and refresh only to compare state:

```bash
export CHECK_APP='network-check-lab'

argocd app get "$CHECK_APP" --refresh -o json --argocd-context "$ARGO_CONTEXT" \
  | jq '{name: .metadata.name, destination: .spec.destination,
         reconciledAt: .status.reconciledAt,
         conditions: .status.conditions,
         sync: .status.sync, health: .status.health}'
```

Replace `CHECK_APP` with a real lab Application targeting `TARGET_SERVER`. If no suitable Application exists yet, complete registration/permissions per the lab workflow first; do not sync a production application just to test the network path.

Confirm the controller can perform discovery/list/watch on resources/namespaces within the needed scope. A short `GET /version` can pass while `watch` hits a proxy idle timeout or the credential lacks resource list permissions. Observe cache/reconcile stability and controller errors over an interval suited to your operational cycle.

If reading logs is necessary:

```bash
export CONTROLLER_POD='replace-with-the-controller-pod-handling-this-cluster'
kubectl --context "$MGMT_CONTEXT" -n "$ARGO_NAMESPACE" \
  logs "$CONTROLLER_POD" --since=10m --tail=200
```

Choose the installation's actual Pod/container and filter by cluster/app and timestamp in your logging system if available. Redact data before sharing; do not enable global debug logging or capture Secrets just to gather more logs.

## 13. Error patterns and targeted fixes

| Message / Symptom | Suspected layer | Change to verify |
| --- | --- | --- |
| `no such host` | DNS | Endpoint name, private zone, forwarding, and DNS egress |
| `i/o timeout` on connect | Route/firewall/NAT/proxy | Actual source/destination and return path |
| `connection refused` | Listener/port/backend | Endpoint, LB port, and backend health |
| `certificate signed by unknown authority` | CA/chain | Right cluster CA, intermediate, and server-provided chain |
| `certificate valid for X, not Y` | Hostname/SAN | URL, `serverName`, and certificate issued for endpoint |
| `certificate expired/not yet valid` | Validity/clock | Rotation, chain, and client/node clocks |
| `TLS handshake timeout` | Network/endpoint/TLS middlebox | Proxy/LB, API load, and handshake path; do not blame RBAC yet |
| HTTP 401 | Authentication | Token/client cert/exec identity after TLS has been verified |
| HTTP 403 | Authorization or anonymous access | Real identity and requested resource/verb/namespace |
| Short GET passes, watch frequently drops | Proxy/LB/session | Idle timeout, long-lived connections, and client/controller logs |

Do not fix every error with `insecure=true`. Disabling verification skips server identity checks and can allow credentials to be sent to the wrong endpoint. Fix trust, hostname, or endpoint per confirmed administrative sources.

Do not open firewalls wide while simultaneously changing CA, proxy, and credentials and simply log "working now". Change one layer at a time with a hypothesis and before/after evidence so you know what actually solved the issue.

## 14. CA rotation or endpoint replacement

A control plane upgrade, LB swap, or CA rotation can change the connection path without Application manifests changing. Prepare an inventory of clients, endpoints, CA bundles, and cluster registration management sources before maintenance.

A sound sequence:

1. Obtain the new endpoint/certificate/CA from a trusted administrative source and verify identity/SANs.
2. Evaluate routes, DNS, proxy, and source allowlists for the new endpoint.
3. Plan the trust transition per the cluster's rotation mechanism, with an overlap phase if supported by the platform.
4. Update cluster config via the secret manager/governing GitOps, preserving unrelated auth fields.
5. Re-run verification from the controller path and confirm stable discovery/list/watch.
6. Remove old trust/config as planned once all clients have migrated.

Do not add an unverified new CA just because errors appeared right after maintenance. During an incident, preserve error details and inventory before replacing credentials; a chain error does not prove the token is broken.

Set up certificate expiration alerts and runbooks testing from the management cluster to catch issues before the entire fleet stops reconciling. Monitor both leaf and relevant CA certificates, not only the Argo CD UI certificate.

## 15. Control checks and completion criteria

In the lab, you can try unauthenticated control checks:

- Call from both laptop and probe Pod, noting DNS/source route differences; do not use laptop results in place of controller results.
- Pass a known wrong verification name to OpenSSL to observe hostname verification failing, then return to the right name.
- Pass a different lab cluster's CA to observe verification failing; do not import that CA into the registration.
- If DNS returns multiple IPs, test each IP with `--resolve` while keeping the same hostname.
- With a proxy design, compare only permitted direct/proxy paths and record which path Argo CD actually uses.

A final evidence record:

```text
Argo CD instance / management cluster: ...
Controller Pod UID / node / shard: ...
Target cluster / server URL / base path: ...
Probe location and differences vs. controller: ...
DNS A/AAAA and resolver: ...
Confirmed TCP/proxy path and source egress: ...
TLS expected name / CA fingerprint / verify result: ...
Unauthenticated HTTP probe: ...
Argo CD actual auth + discovery/list/watch result: ...
Changes applied / governing source / timestamp: ...
Remaining limitations and owner: ...
```

Complete when the controller's connection path has been verified against the right endpoint, TLS verification is enabled and valid, Argo CD's identity accesses the required scope, and reconciliation runs steadily. Do not conclude solely from one `Connected` line or one HTTP 200.

Clean up temporary Pods/files per their creator and runbook. Do not delete the cluster registration, active CA bundle, or production credentials just because the test finished. Saved artifacts should contain only needed metadata, with no tokens/private keys.

## 16. Self-check questions

**1. Does `kubectl` succeeding on a laptop prove `application-controller` can reach the target cluster?**

No. DNS, VPN, routes, proxies, source IP, and identity can all differ.

**2. Does TCP connected prove the certificate is right?**

No. You must verify the chain, TLS name, and validity period against appropriate trust.

**3. Does `serverName` fix routing or DNS?**

No. It controls SNI/verification name; TCP still follows the configured endpoint/transport.

**4. Why does `s_client` need `verify_return_error` in this check?**

So verification errors actually fail the check, rather than only printing in a debug session that continues the handshake.

**5. Does HTTP 403 in an unauthenticated probe mean the Argo CD token is valid?**

No. The request may have been evaluated under an anonymous context; real identity must be checked in a separate auth/RBAC step.

**6. Why should testing individual IPs keep the URL hostname?**

To separate TCP address selection from TLS identity, avoiding turning a network control check into a connection that skips hostname verification.

**7. Why is a passing `GET /version` insufficient to prove stable reconciliation?**

Argo CD also needs discovery/list/watch operations and long-lived connections with the right permissions; proxies or RBAC can still fail on those steps.

Effective multi-cluster verification starts from the controller's location, keeps TLS identity verified, and isolates failures layer by layer. DNS/TCP/TLS evidence narrows the cause; actual Argo CD client results confirm the delivery path is working again.