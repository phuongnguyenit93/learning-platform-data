# Investigating invalid API key, wrong site, DNS, proxy, and certificate errors

When metrics, logs, or traces stop appearing in Datadog, the failure may lie before authentication: the process cannot resolve hostnames, cannot connect to the proxy, or does not trust the TLS certificate chain. Rotating the API key while DNS is still broken will not restore the data pipeline and makes the original evidence harder to correlate.

An effective investigation identifies **the sending component, the actual destination, the connection path, and the first failing layer**. Each test must answer one narrow question. After fixing, prove not only that HTTP succeeds, but that new telemetry appears in the right site, organization, and query scope.

This lesson focuses on the Datadog Agent and HTTP requests to Datadog. For Browser/Mobile SDKs, Collectors, or standalone forwarders, apply the same layered method while inspecting that component's own configuration, credential type, and trust store. Examples use EU1; substitute the destination matching the organization under investigation.

## 1. Identify the component and failure scope

Before running commands, record which data is missing and where the failure occurs:

| Question | Example information to collect |
| --- | --- |
| Which signal is missing? | Host-wide metrics, logs only, traces only, or a single integration |
| What is the sending component? | Core Agent, Trace Agent, Logs Agent, SDK, or a standalone forwarder |
| Where is it running? | Windows service, Linux service, container, pod, or end-user device |
| What is the actual destination? | Hostname, port, site, and proxy path if used |
| When did the failure start? | Timestamp and timezone, plus last successful send |
| Any recent changes? | Secret rotation, rollout, DNS, proxy, CA bundle, site, or egress policy |
| What is the affected scope? | One pod, one node, one cluster, or multiple independent sources |

If metrics still arrive while logs stop, focus on the logs delivery path first. Do not assume all products share the same hostname, protocol, or proxy settings.

Datadog recommends checking the API key, site, proxy connection, and Agent status; then use status and Agent logs for more details. [Agent Troubleshooting](https://docs.datadoghq.com/agent/troubleshooting/).

### 1.1. Gather status before making changes

On Linux with a host-installed Agent:

```shell
sudo datadog-agent status
sudo datadog-agent version
sudo datadog-agent diagnose --help
```

On Windows, with the default installation path, run PowerShell with appropriate privileges:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" version
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" diagnose --help
```

`status` reports Agent and integration state; `diagnose` runs connectivity diagnostics. Check `--help` on the installed version before picking flags. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/), [Datadog Agent on Windows](https://docs.datadoghq.com/agent/supported_platforms/windows/).

In containers or Kubernetes, run the corresponding command in the actual Agent container. For example, replace placeholders with real pod/container names:

```shell
kubectl exec <POD_NAME> -c <AGENT_CONTAINER> -- agent status
docker exec <CONTAINER_NAME> agent status
```

Use the command matching your platform; you do not need to run every group in this lesson. Preserve the endpoint, error timestamp, and send status. A running service only proves the process exists; it does not prove payloads are accepted by Datadog.

### 1.2. Keep secrets out of investigation records

Record the secret source name or ID, target organization, and deployment version; do not copy API key values, tokens, or proxy passwords. Configuration or environment outputs can contain sensitive data, so extract only necessary portions and redact values before sharing.

Avoid dumping all environment variables just to inspect one setting. A presence check does not need to print values, for example in PowerShell:

```powershell
Test-Path Env:DD_API_KEY
Test-Path Env:DD_SITE
Test-Path Env:DD_PROXY_HTTPS
```

The result only reflects the current PowerShell process environment. It does not prove the Windows service or Agent container receives those same variables.

## 2. Read errors by connection layer

For a direct connection, the client must resolve the target hostname, establish transport connectivity, complete TLS, and then receive an HTTP response. When using a proxy, there is an additional path to the proxy and a step where the proxy opens the connection to the target.

```mermaid
flowchart TD
    A[Sending process] --> B{Actual path}
    B -->|Direct| C[Resolve target hostname]
    C --> D[Connect to target]
    B -->|HTTP proxy| E[Resolve and connect to proxy]
    E --> F[Proxy allows CONNECT to HTTPS target]
    D --> G[Verify TLS and hostname]
    F --> G
    G --> H[Receive HTTP response from target service]
    H --> I[Authenticate credentials and accept payload]
    I --> J[Telemetry appears in expected scope]
```

This diagram is a diagnostic model. An HTTPS proxy path may also involve a separate TLS session to the proxy before TLS to the target; a proxy performing TLS inspection also changes the certificate seen by the client.

| Symptom | Layer to investigate first | What cannot be concluded yet |
| --- | --- | --- |
| Hostname not found, NXDOMAIN | DNS or wrong target hostname | Whether the API key is valid |
| DNS timeout or SERVFAIL | Resolver and path to DNS | That Datadog rejected the request |
| Connection refused | Connectivity to target host/port | Whether TLS or credentials are valid |
| Timeout | Determine whether waiting on DNS, connect, proxy, or response | A single cause from the word timeout |
| Unknown authority, unable to get issuer | TLS trust chain | That the API key was checked |
| Hostname mismatch | URL, SNI, and certificate names | That the API key needs rotation |
| HTTP 407 | Proxy authentication or policy | That Datadog rejected the API key |
| HTTP 403 | Identify the responder and endpoint | That every 403 is an invalid API key |
| HTTP 429 or 5xx | Request rate limits or service/intermediary issue | That credentials are definitely wrong |

These rows are narrowing directions, not strict one-to-one mappings from message to cause. Preserve the exact error text and endpoint to avoid fixing the wrong layer.

## 3. Confirm site, organization, and endpoint

Datadog sites are independent. The published sites table lists both the web application URL and the site parameter; they are not the same value type. [Datadog Sites](https://docs.datadoghq.com/getting_started/site/).

EU1 example:

| Value type | Example |
| --- | --- |
| Web application | `https://app.datadoghq.eu` |
| Agent site parameter | `datadoghq.eu` |
| API host used in validation example | `api.datadoghq.eu` |

API validation uses site-specific endpoints in [API Reference: Validate API key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/). Do not substitute the `app`-prefixed web URL for every API/intake URL.

The Agent uses `site` in its main config file or `DD_SITE` to select a site; if the organization resides outside the default site, configure it accordingly. [Agent Site Issues](https://docs.datadoghq.com/agent/troubleshooting/site/).

Example configuration snippet for EU1:

```yaml
site: datadoghq.eu
```

Or the corresponding environment variable:

```text
DD_SITE=datadoghq.eu
```

Verify the effective configuration of the sending process, not only the file you just edited. In chart/operator or environment-variable deployments, a leftover override can make the actual endpoint differ from the YAML file an operator is reading.

### 3.1. Check overrides and product-specific paths

Beyond `site`, a deployment may have previously configured endpoint overrides, gateways, or additional destinations. Record the exact destination the Agent calls in status/logs and compare it against the expected destination.

The Network Traffic page lists destinations by service and site. Agent traffic is outbound from the Agent to Datadog. [Agent Network Traffic](https://docs.datadoghq.com/agent/configuration/network/).

If API validation succeeds against EU1 while the Logs Agent calls another destination, validation does not test that logs path. Likewise, a working metrics endpoint does not prove tracing or profiling has complete egress.

### 3.2. Detect wrong organization even when key is accepted

A valid key from a different organization on the same site may not raise an "invalid key" error. However, operators will not find data in the expected organization.

Cross-check the organization linked to the secret source, provisioning workflow, and the org open in your query UI. A `valid: true` response alone does not confirm data lands in your intended organization. Always verify telemetry in the target organization at the end.

## 4. Check credential type and provisioning source

API keys belong to an organization and are used by the Agent to submit data. Application keys serve API operations in their respective context; Browser/Mobile SDKs use client tokens to send client-side telemetry. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

Do not put an application key or client token into the Agent's `api_key` field and then diagnose it as a network error. If a component uses another authentication mechanism, check that component's own documentation.

### 4.1. Common provisioning errors to rule out

- The secret points to a key from another org or site.
- The key was revoked or the secret was not updated after rotation.
- Empty value, truncated content, or extra quotes/newlines introduced during secret creation.
- Using the key name/ID instead of the key value.
- The process has not reloaded config, or new pods still reference an old secret revision.
- Two configuration sources coexist, causing the Agent to load an unexpected value.

Do not rely on string length alone to confirm a key is valid. Use the credential management source and a site-matched validation check once DNS and TLS work.

Datadog notes that API/application key changes have a short propagation delay; a newly created key may not work immediately. [Key Propagation](https://docs.datadoghq.com/account_management/api-app-keys/#key-propagation-delay-and-eventual-consistency). If a key was just created, record the timestamp and retry with bounded attempts per guidance; do not generate multiple keys in rapid succession for an unclassified transient error.

### 4.2. Fix the actually deployed configuration source

If the key is correct in the secret manager yet the Agent still uses an old copy, fix distribution or config loading. Generating a new key will not cure a broken provisioning pipeline.

After updating, reload or roll out the specific component using your deployment method. Keep changes small to allow before/after comparison. Do not change key, site, proxy, and TLS settings simultaneously without evidence requiring all of them.

## 5. Investigate DNS and connectivity to the right hop

Run tests from the sending environment or a diagnostic environment sharing the same network path. Success from a laptop does not prove a pod or Windows service has the same DNS, proxy, and egress.

### 5.1. Check hostname resolution

On Windows:

```powershell
Resolve-DnsName -Name api.datadoghq.eu
```

`Resolve-DnsName` performs name resolution queries and can target a specific resolver when comparing behavior. [Resolve-DnsName](https://learn.microsoft.com/en-us/powershell/module/dnsclient/resolve-dnsname).

On Linux, use corresponding tools, for example:

```shell
getent ahosts api.datadoghq.eu
```

`getent` follows the system resolution path; when you need to inspect specific DNS responses, use available DNS tools such as `nslookup` or `dig`. Keep the exact hostname from the error instead of testing an arbitrary Datadog domain.

If using a proxy, check the proxy hostname as well. With HTTP CONNECT, target resolution may occur on the proxy side; target resolution from the client does not fully describe that path.

### 5.2. Interpret results before fixing

| Result | Next check |
| --- | --- |
| NXDOMAIN | Is the hostname misspelled, missing the site suffix, or overridden by DNS policy? |
| SERVFAIL | Is the resolver hitting upstream, authentication, or config failures? |
| Timeout | Is the configured resolver reachable; is failure host-wide or pod-only? |
| A/AAAA returned, connect fails | Check routing, firewall, and the IPv4/IPv6 path used by the client |
| Host resolves, container does not | Check container/pod DNS and path to resolver in that scope |
| Target resolves, proxy does not | If the process must traverse a proxy, fix the path to the proxy first |

Do not pin a resolved IP address as a permanent fix for DNS. Endpoints can change IPs; calling HTTPS by IP can also break hostname/SNI verification.

Compare against a working source in the same scope, noting the exact differences: resolver, node, subnet, network policy, or proxy route. "Another machine works" is only useful when you know how the two machines differ.

### 5.3. Check TCP to the hop the client actually connects to

For a direct path on Windows:

```powershell
Test-NetConnection -ComputerName api.datadoghq.eu -Port 443
```

For a proxied path, test the configured proxy host and port, for example:

```powershell
Test-NetConnection -ComputerName proxy.corp.example -Port 3128
```

These parameters use the TCP test capability of [Test-NetConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/test-netconnection). Replace the example proxy with your environment's actual address.

TCP success only proves a connection can open to that hop. It does not prove the proxy allows CONNECT, TLS is valid, or the API key is accepted. Do not use failed ping as proof that HTTPS is broken, since the two tests use different control paths.

## 6. Investigate proxy using effective configuration

The Datadog Agent supports proxy settings via config file, environment variables, or deployment tools such as Helm/Operator. Proxy environment variables override config file values. [Datadog Agent Proxy Configuration](https://docs.datadoghq.com/agent/configuration/proxy/).

Simple example for HTTPS traffic routed through an HTTP proxy, omitting credentials:

```yaml
proxy:
  https: http://proxy.corp.example:3128
```

The `https` key designates the type of traffic to proxy; the proxy URL in the example still begins with `http://`, matching that proxy type. If your organization uses an HTTPS proxy, verify the scheme and TLS requirements to the proxy for that deployment.

### 6.1. Settings to cross-check

- `proxy.http`, `proxy.https`, and `proxy.no_proxy` in Agent configuration.
- `DD_PROXY_HTTP`, `DD_PROXY_HTTPS`, and `DD_PROXY_NO_PROXY` if set.
- Proxy settings of the actual service/container rather than a personal interactive shell.
- Proxy credentials, source/destination allowlists, and CONNECT permission to required ports.
- Bypass rules matching the exact syntax of the client in use.

Datadog documentation specifies a space-separated list for `DD_PROXY_NO_PROXY` and provides `no_proxy_nonexact_match` to control matching behavior. [Agent Proxy and NO_PROXY](https://docs.datadoghq.com/agent/configuration/proxy/#no_proxy-accepted-values).

Do not blindly copy another tool's `NO_PROXY` syntax into the Agent. When troubleshooting, identify which hostnames are actually bypassed and whether that direct path works.

### 6.2. Test HTTP through the exact proxy without sending an API key

On Linux with curl:

```shell
curl --proxy http://proxy.corp.example:3128 \
  --connect-timeout 5 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'http_code=%{http_code}\n' \
  https://api.datadoghq.eu/api/v1/validate
```

On Windows, invoke `curl.exe` explicitly to run the real executable:

```powershell
curl.exe --proxy http://proxy.corp.example:3128 --connect-timeout 5 --max-time 15 --silent --show-error --output NUL --write-out "http_code=%{http_code}`n" https://api.datadoghq.eu/api/v1/validate
```

Proxy options, timeouts, and HTTP output formatting are documented in the [curl manual](https://curl.se/docs/manpage.html). This test omits the API key, so successful validation is not expected. It determines whether traffic traverses the proxy, completes TLS, and receives an HTTP response.

If the proxy requires authentication, use your environment's supported credential mechanism; do not embed real passwords in examples, tickets, or shared commands. A personal shell may automatically carry credentials that the Agent service lacks.

### 6.3. Distinguish proxy errors from destination errors

- **407**: prioritize checking proxy authentication.
- **403 with a proxy policy HTML page**: check rules, allowlists, or CONNECT permissions; the request may never have reached Datadog.
- **502/504 from proxy**: check the proxy's ability to reach upstream and error timestamps.
- **TLS error after CONNECT**: inspect the certificate presented to the client and the relevant trust store.

Do not conclude from status code alone. Check non-secret response headers/body, proxy logs, and sending process logs to identify who generated the response.

### 6.4. Check the logs path separately

In its proxy documentation, Datadog recommends forcing HTTP for logs delivery when using matching proxy setups:

```yaml
logs_config:
  force_use_http: true
```

[Agent Proxy Configuration](https://docs.datadoghq.com/agent/configuration/proxy/).

Do not apply this snippet blindly to TCP/SOCKS architectures or standalone forwarders. First confirm the active logs transport method. If metrics traverse the HTTP proxy while logs take another path, that explains why the two paths must be investigated separately.

## 7. Investigate TLS and certificates

When a TLS error occurs, the client may have reached the server or proxy but failed to verify the identity it must trust. Check four areas: hostname, validity period, trust chain, and the sending process's own trust store.

### 7.1. Keep hostname and SNI accurate when testing

For a direct path from Linux with OpenSSL, for example:

```shell
openssl s_client \
  -connect api.datadoghq.eu:443 \
  -servername api.datadoghq.eu \
  -verify_hostname api.datadoghq.eu \
  -verify_return_error \
  -showcerts </dev/null
```

`-servername` sends SNI, `-verify_hostname` checks the hostname, and `-verify_return_error` causes verification failures to fail the command. Merely printing a certificate chain does not mean verification succeeded. [openssl s_client](https://docs.openssl.org/master/man1/openssl-s_client/).

This is a direct-path test. If the real path traverses an HTTP proxy, OpenSSL supports `-proxy host:port` with HTTP CONNECT; use the matching option so the test follows the real path. [OpenSSL proxy options](https://docs.openssl.org/master/man1/openssl-s_client/#options).

OpenSSL, curl, and the Agent can use different CA sources. Success from one tool is evidence only for that tool and its configuration; still verify the Agent after changes.

### 7.2. Read errors to choose the fix

| Error or symptom | Investigation direction |
| --- | --- |
| Unknown authority / missing issuer | CA is absent from active store, intermediate missing, or TLS inspection active |
| Certificate expired | Check validity dates, which cert expired, and client clock |
| Certificate not yet valid | Check system clock and validity start time |
| Hostname mismatch | URL, SNI, certificate SANs, and proxy/endpoint overrides |
| Browser works, Agent fails | Compare CA stores, service identity, and proxy path |
| Host works, container fails | Check CA bundle inside image/container and file read permissions |

Expiration, trust, and name errors are also categorized in [Datadog SSL Errors](https://docs.datadoghq.com/synthetics/api_tests/errors/#ssl-errors). For the Agent, preserve the exact error message from the active TLS library for correlation.

Checking current UTC time is a simple step:

```powershell
[DateTime]::UtcNow
```

Or on Linux:

```shell
date -u
```

Compare against a trusted time source in your environment. Do not shift a server clock just to make a certificate appear valid; fix time synchronization or the certificate at the root cause.

### 7.3. With TLS inspection, install the right CA for the right component

If a corporate proxy re-signs certificates, the issuer seen by the client may be an internal CA. Confirm this inspection path is intended, obtain the CA from an authorized administrative source, and add it to the trust store/bundle actually used by the sending component.

With curl, `--cacert` specifies a CA file for that transfer. Example test without an API key:

```shell
curl --cacert /path/to/approved-ca-bundle.pem \
  --connect-timeout 5 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'http_code=%{http_code}\n' \
  https://api.datadoghq.eu/api/v1/validate
```

curl verifies certificates by default and may use native or file-based CA stores depending on the build. [curl TLS Certificate Verification](https://curl.se/docs/sslcerts.html).

A test succeeding with `--cacert` does not configure the CA for the Agent. For the Agent, choose the CA update method matching your OS, image, version, and package; verify file mounts, read permissions, and effective store paths.

If using an HTTPS proxy, TLS to the proxy and TLS to the server are two distinct layers to inspect. curl also distinguishes proxy CAs from server CAs. [curl HTTPS Proxy Certificates](https://curl.se/docs/sslcerts.html#https-proxy).

### 7.4. Do not treat disabling TLS verification as a fix

Options like `curl -k`, `--insecure`, or settings that skip SSL validation alter the test conditions. Succeeding when verification is bypassed only shows the error relates to verification; it does not prove the trust chain and hostname are right.

Complete resolution requires fixing the endpoint, CA chain, trust store, or clock based on evidence, then retesting with TLS verification enabled. Do not send an API key "for a quick test" over an unverified path where destination authenticity is unproven.

## 8. Validate the API key once transport is clear

The `GET /api/v1/validate` endpoint validates an API key, not an application key. Documentation states a 403 response for an invalid key and `valid: true` when valid. [Validate API key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/).

Use the hostname for the right site and send the key only over a verified HTTPS connection. PowerShell example reading a key already loaded into the environment without embedding its value in the command:

```powershell
if ([string]::IsNullOrWhiteSpace($env:DD_API_KEY)) {
    throw 'DD_API_KEY is not loaded for the test process.'
}

$validationParameters = @{
    Uri         = 'https://api.datadoghq.eu/api/v1/validate'
    Method      = 'Get'
    Headers     = @{ 'DD-API-KEY' = $env:DD_API_KEY }
    TimeoutSec  = 15
    ErrorAction = 'Stop'
}

# If the real path requires an explicit proxy, configure Proxy here.
# $validationParameters.Proxy = 'http://proxy.corp.example:3128'

$validationResult = Invoke-RestMethod @validationParameters
$validationResult | Select-Object -Property valid
```

This is an HTTP test from PowerShell. It does not read the full Agent configuration; align endpoint, proxy, and trust with your test target, then verify again with the Agent itself. Do not log request headers or print objects containing the key when saving evidence.

### 8.1. Interpret results

| Validation result | Narrow conclusion allowed | Next step |
| --- | --- | --- |
| `valid: true` from right API host | Key accepted at the tested endpoint/site | Confirm Agent uses same key source and telemetry lands in right org |
| 403 from Datadog validation endpoint | Key rejected in that test | Check key type, site, org, status, and provisioning source |
| 403/407 returned by proxy | Test did not authenticate with Datadog | Fix proxy path per logs and policy |
| DNS/TLS/connect error | Did not reach validation layer | Continue transport troubleshooting; draw no conclusion on key |
| 429 or service error | No stable validation conclusion | Retry boundedly; record timestamp and response |

If validation succeeds while the Agent still reports an invalid key, prioritize comparing **the real configuration path** against your test environment. Sharing the same variable or secret name does not guarantee the same value loaded into the process after rollout.

If validation succeeds and the Agent sends without error yet data is missing, check org, time range, hostname, and tags. A valid key does not confirm dashboard filters are right.

### 8.2. Do not probe keys across multiple sites

Determine the site from the account and credential management source first, then validate against the confirmed destination. Sending keys to multiple hostnames unnecessarily adds investigative noise.

For a different credential type or endpoint, read its corresponding authentication requirements. Do not use a failure at `/api/v1/validate` to conclude a client token, application key, or access token fails in its intended function.

## 9. Remediate from evidence and verify the full data path

A remediation cycle should preserve the link between hypothesis, change, and outcome:

```text
Hypothesis → narrow test → evidence → targeted change
           → retest under same conditions → end-to-end telemetry check
```

### 9.1. Practical sequence

1. Record the sending component, failure timestamp, destination, and effective configuration.
2. Confirm the site/org and required credential type.
3. Determine direct vs. proxy path, then test DNS for the appropriate hop.
4. Check connectivity and CONNECT if proxied.
5. Check TLS with the right hostname and trust store.
6. Validate the key against the right site once transport is ready.
7. Fix the configuration source, reload the exact process, and rerun the test.
8. Confirm new data appears in the right organization and query scope.

You do not always have to wait for every command to complete before reading higher-layer logs. The goal of this order is to avoid blaming credentials before requests even reach that step, while skipping irrelevant checks once clear evidence exists.

### 9.2. Required post-fix evidence

| Layer | Completion evidence |
| --- | --- |
| DNS | Sending component or proxy resolves required hostname along real path |
| Connect/proxy | Path to destination opens; no policy or proxy auth errors remain |
| TLS | Verification passes with right hostname, verification enabled, and right CA |
| API key/site | Authentication with right credential type and site succeeds |
| Agent | Corresponding send errors stop; affected component status recovers |
| Datadog UI/query | New telemetry arrives with expected timestamp and service/env/host in target org |

Use a post-change timestamp when looking for new data. An old point still visible on a dashboard does not prove the failure ended. Nor does one successful point justify ignoring intermittent failures on other sources.

If retries or backlogs exist, monitor delivery stability over an appropriate window. Record separately what data is visible, what arrived late, and what interval remains missing; do not claim all historical data recovered without verification.

### 9.3. Check related signals

If a shared proxy or CA changed, check metrics, logs, traces, and every component configured to use that path separately. If only one component's configuration changed, keep your conclusion within that scope.

Compare tags and hostnames so you do not mistake data arriving under a new identity for lost data. If multiple sources replay backlogs after recovery, watch volume and retries to catch error loops or unintended duplicate submissions.

## 10. Three illustrative scenarios

Results in this section are hypothetical to practice reasoning. They are not real output from a user account or machine.

### 10.1. Valid key, but Agent sending to wrong site

**Symptom:** after a rollout, a group of pods stops reporting metrics to the EU1 org. Logs show authentication errors against an endpoint on a different site.

**Investigation:** the secret source is confirmed to belong to the EU1 org; validating the key against the EU1 API succeeds. The deployment spec of the failing pods still carries the old site config, whereas the YAML file the operator is reading locally was already updated to EU1. Running pods are not using the intended config bundle.

**Remediation:** update the active deployment configuration source and roll out the affected component. Keep the valid key; do not create a new key to mask an endpoint bug.

**Verification:** status/logs show the EU1 destination, authentication errors clear, and new metrics appear in the EU1 org with expected tags.

**Takeaway:** a valid key in a test shell does not prove the Agent process uses the right site or configuration.

### 10.2. Fixing the proxy uncovers a trust chain error

**Symptom:** the Windows Agent reports proxy send errors. Testing from a personal terminal succeeds, while the service keeps failing.

**Investigation:** testing along the service path returns HTTP 407 from the proxy. The personal terminal carried a different authentication context. After updating proxy configuration appropriately for the service, the error changes to unknown authority. The certificate received by the client is issued by an internal TLS inspection CA.

**Remediation:** confirm the inspection proxy is expected, add the managed CA to the trust store used by the Agent, and check service access permissions. Keep TLS verification enabled.

**Verification:** TLS completes, validation succeeds over the proper path, the Agent resumes sending, and new telemetry appears.

**Takeaway:** an error changing after a fix can mean you moved past the first failing layer to the next layer. Do not take the absence of immediate data as proof that the proxy fix itself was wrong.

### 10.3. Destination resolves, but proxy hostname fails DNS

**Symptom:** an operator runs DNS lookup for the Datadog API from the host and sees valid records, yet the Agent inside a container keeps logging lookup errors.

**Investigation:** the hostname in the error message is the internal proxy, not the Datadog API. The container has a different resolver config from the host and cannot resolve the proxy name. Because the Agent must go through the proxy, it never gets a chance to connect to Datadog.

**Remediation:** fix container DNS resolution for the proxy path, retest from the same scope, and verify subsequent CONNECT/TLS steps.

**Verification:** the Agent connects to the proxy, completes TLS, and data reaches the target org. No API key change or hardcoded Datadog IP is needed.

**Takeaway:** always read the exact hostname and failing hop; a successful test against another domain does not rule out an active DNS failure.

## 11. Document findings for handoff and recurrence prevention

A concise investigation record can follow this template:

```text
Affected signal:
Sending component / version / runtime location:
Start time and timezone:
Expected site and organization:
Actual endpoint and proxy path:
Config/secret reference (do not record secret values):
Verbatim error with sensitive details redacted:
DNS / connect / proxy / TLS results:
Validation result and responder:
Confirmed or ruled-out hypotheses:
Changes applied:
Evidence of new telemetry post-fix:
Remaining gaps or items to monitor:
Owner and next check time:
```

To prevent recurrence, bind site metadata to credential provisioning, keep deployment configs consistent, and test CA/proxy paths from the actual runtime environment. During key rotation, verify distribution to all relevant components instead of only confirming a new key was created.

If further help is needed, prepare layered evidence with versions and timestamps. Datadog provides the flare mechanism to collect diagnostics for support. [Agent Troubleshooting](https://docs.datadoghq.com/agent/troubleshooting/). Review contents and sharing scope per team process; never send raw secrets or unreviewed debug output.

## 12. Lab exercise

Use a test environment or a set of outputs with sensitive data redacted. You do not need to revoke live keys, break system-wide DNS, or disable TLS verification to practice this method.

### 12.1. Classify five symptoms

For each symptom below, state the layer to investigate and what cannot yet be concluded:

1. `lookup proxy.corp.example: no such host`.
2. HTTP 407 when opening a path to the proxy.
3. TLS reports missing trusted CA after CONNECT.
4. Right-site Datadog validation endpoint returns 403.
5. Validation returns `valid: true`, Agent logs no send errors, yet dashboard remains empty.

Answer guide:

| Symptom | Evidence-based next step |
| --- | --- |
| 1 | Check proxy hostname resolution inside the failing runtime |
| 2 | Check proxy authentication/policy; do not rotate Datadog key yet |
| 3 | Check certificate chain and CA store of the sending process |
| 4 | Cross-check key, site, org, status, and provisioning |
| 5 | Check org, query scope, time range, identity, and new telemetry |

### 12.2. Run a bounded investigation cycle

Pick an active source in a test environment and inventory its site, endpoint, proxy, and credential type. Run the necessary read-only status, DNS, and connectivity checks; perform key validation only when given an appropriately scoped credential and a verified TLS path.

Record each test in three lines: question, result, narrow conclusion. Example:

```text
Question: Can the Agent container resolve the proxy hostname?
Result: Lookup from the container failed; the same name succeeded from the host.
Conclusion: Investigate DNS/runtime differences; no conclusion on API key yet.
```

A passing result identifies the first failing layer, proposes a targeted fix at the root cause, and states how post-fix telemetry will be confirmed. If you lack a lab environment, complete the reasoning on hypothetical output and clearly mark what remains unverified in practice.