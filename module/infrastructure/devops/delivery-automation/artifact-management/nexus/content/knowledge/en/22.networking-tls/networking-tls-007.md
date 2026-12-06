# Handling Request Size Limits and Upload Timeouts

> **Chapter:** Networking and TLS. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learning to operate Sonatype Nexus Repository to manage, distribute, and control artifacts in build/release pipelines, covering hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backups, and troubleshooting.

## 1. Problem: Large Uploads Fail Before Artifacts Reach Nexus

A pipeline builds a 2.4 GB container image and publishes it to Nexus. Packages of a few dozen MB upload fine, yet large images fail after several minutes. Sometimes the client receives HTTP 413, other times `504 Gateway Timeout`, or the connection resets. Repeated retries do not resolve the failure and can add extra load to Nexus.

An upload path typically spans multiple layers: package manager/Docker client, load balancer or WAF, reverse proxy/Ingress, TLS termination/network, Nexus Repository, blob store, and storage backend. Any layer can restrict the request body, body-receive intervals, upstream-send intervals, response wait times, temporary disk space, and bandwidth. The lowest limit or shortest timeout often determines the outcome.

After this lesson, learners will be able to:

1. Identify which layer raises 413/408/502/504 errors during artifact uploads.
2. Distinguish request body limits from buffers, timeouts, quotas, and blob store capacity.
3. Configure NGINX reverse proxies/Ingress for large uploads within the proper scope.
4. Distinguish inbound upload timeouts from Nexus proxy repository outbound HTTP timeouts.
5. Test uploads by size/throughput, verify checksums, and inspect logs.
6. Design retries, staging, capacity, and per-repository limits without over-opening system-wide limits.

Hostnames, repositories, sizes, and configs in this lesson are examples. Production values must reflect actual workloads, infrastructure, and versions.

## 2. Understanding the Path of an Upload

```mermaid
flowchart LR
    C["Client / CI"] --> LB["Load balancer / WAF"]
    LB --> RP["NGINX / Ingress"]
    RP --> N["Nexus Repository"]
    N --> B["Blob store"]
    B --> S["Disk / object storage"]
    RP -. "413 / 408 / 504" .-> E["Proxy rejects or times out"]
    N -. "4xx / 5xx" .-> F["Nexus rejects or fails"]
    S -. "I/O / capacity" .-> G["Storage failure"]
```

A request succeeds only when every layer accepts the size, maintains the connection long enough, handles the body cleanly, and persists the data to storage. No single parameter in Nexus replaces configurations across the reverse proxy, Ingress, load balancer, and client.

### 2.1. Distinguishing Limit Types

| Concept | Meaning | Where limits may be set |
| --- | --- | --- |
| Maximum request body | Maximum total body size of a single request | NGINX `client_max_body_size`, Ingress `proxy-body-size`, WAF |
| Buffer size | Data held in RAM before writing/forwarding | Proxy body buffers, request buffering |
| Temporary disk | Where request bodies are spilled when buffered by proxy | NGINX client body temp path, container ephemeral storage |
| Client body timeout | Wait interval between successive body reads from client | NGINX `client_body_timeout` |
| Proxy send timeout | Wait interval between successive writes to upstream | NGINX `proxy_send_timeout` |
| Proxy read timeout | Wait interval between successive reads from upstream | NGINX `proxy_read_timeout` |
| Application processing | Time Nexus spends processing upload/committing asset | Nexus application/JVM |
| Storage capacity | Free space, quotas, IOPS, and object store limits | Blob store/backend |
| Client timeout | Time client waits for responses/keeps connections open | Docker, Maven, npm, curl, CI runner |

Uploading a 2 GB file does not require 2 GB of RAM. Buffering may spill the body to temporary disk or stream the payload, though changing buffering modes affects retries, disk I/O, and proxy behavior.

### 2.2. Three Timeout Groups

- **Client-to-proxy:** does the client send body data steadily enough so the proxy does not time out?
- **Proxy-to-Nexus:** does the proxy transmit the body steadily to upstream and wait long enough for upstream to respond?
- **Nexus-to-remote:** does Nexus wait long enough on remote registries when performing outbound proxy/cache requests?

The first two groups affect uploads into Nexus. The third relates to Nexus fetching content from remote repositories and is configured under HTTP Request and Proxy Settings. Increasing outbound Request Timeout will not fix inbound upload failures returned by NGINX or Ingress.

## 3. Reading Error Codes to Isolate the Layer

HTTP status codes are clues, not standalone proof. Correlate response headers, request IDs, access/error logs, and failure timestamps across layers.

| Symptom | Common cause | Where to check first |
| --- | --- | --- |
| 413 Request Entity Too Large / Content Too Large | Body exceeds max body size | WAF, load balancer, NGINX, Ingress |
| 408 Request Timeout | Proxy did not receive headers/body fast enough | Client network, `client_body_timeout`, gateway |
| 499 in NGINX logs | Client closed connection before proxy finished | Client timeout/cancel, CI job timeout, network |
| 502 Bad Gateway | Upstream closed/reset, invalid response, or unreachable | NGINX error log, Nexus log, network |
| 503 Service Unavailable | Nexus/upstream overloaded or unready | Health, thread pools, storage, load balancer |
| 504 Gateway Timeout | Proxy waited too long on upstream | `proxy_read_timeout`/`proxy_send_timeout` and Nexus |
| Connection reset / broken pipe | One layer closed the socket mid-transfer | Logs on both ends, firewall/LB idle timeout, client |
| HTTP 4xx from Nexus | Invalid auth, permissions, repository, format, or request | Nexus response/logs and repository privileges |
| HTTP 5xx from Nexus | Application, database, blob store, or backend error | Nexus application logs and storage health |

413 typically occurs before Nexus ever receives the full request. If NGINX access/error logs record 413 while Nexus request logs show no matching request, raising limits inside Nexus will not help.

NGINX returns 408 when the client fails to send request body data within the timeout window. 499 is an internal log status commonly seen when the client closes the connection before NGINX responds; it is not an HTTP status generated by Nexus. See [NGINX core module](https://nginx.org/en/docs/http/ngx_http_core_module.html).

## 4. Mapping Maximum Request Size Along the Path

Before changing configs, inventory every hop:

| Layer | Parameter/source | Action needed |
| --- | --- | --- |
| Client/CI | Upload timeout, body size, retries | Read configs and logs |
| WAF/API gateway | Max body, idle/request timeouts | Check infrastructure policies |
| Load balancer | Request/idle timeouts, max payload | Inspect each listener |
| NGINX/Ingress | `client_max_body_size` or `proxy-body-size` | Check configs/annotations |
| Nexus | Auth, repository format, application health | Check responses and logs |
| Blob store | Free space/quota/IOPS | Check backend metrics |

If CDNs, WAFs, external ingresses, service meshes, or chained reverse proxies exist, account for every layer. A 10 GB body limit on Ingress fails if an upstream WAF enforces a 1 GB cap.

### 4.1. Choosing Limits by Workload

Assess the largest expected size per artifact type, concurrent upload count, minimum network throughput, compressed vs. uncompressed sizes, client layer/chunk splitting behavior, temporary disk capacity, blob store quotas, and security/DoS requirements.

Set limits above the largest expected artifact with a reasonable margin, keeping in mind that higher limits allow a single client to consume more network, temporary disk, and storage. Pair higher limits with rate/concurrency controls rather than simply raising max body limits indefinitely.

## 5. Configuring NGINX Reverse Proxy for Large Uploads

Sonatype's reverse proxy documentation shows an NGINX example with `client_max_body_size 1G`, `proxy_request_buffering off`, `proxy_send_timeout 120`, and `proxy_read_timeout 300`. These are illustrative examples, not mandatory defaults for every environment. Sonatype also notes `proxy_buffering off` in reverse proxy setups. See [Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html).

### 5.1. Configuration Example

Example virtual host terminating TLS at NGINX and forwarding to Nexus running internally on port 8081:

```nginx
server {
    listen 443 ssl;
    server_name repo.example.internal;

    ssl_certificate     /etc/nginx/tls/repo-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/repo-key.pem;

    # Limit request body for this virtual host.
    client_max_body_size 8g;
    client_body_timeout 300s;

    location / {
        proxy_pass http://127.0.0.1:8081;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;

        # Stream the request body to Nexus.
        proxy_request_buffering off;
        proxy_buffering off;

        proxy_connect_timeout 30s;
        proxy_send_timeout 3600s;
        proxy_read_timeout 3600s;
    }
}
```

Values like `8g` and `3600s` are illustrative only. Select values based on largest artifacts, network speeds, concurrency, storage, and security policy. If Nexus is exposed under a context path, the virtual host and `proxy_pass` must preserve that context path per Sonatype guidelines; never copy `location /` onto a deployment using `/nexus`.

### 5.2. Directive Reference

| Directive | Role |
| --- | --- |
| `client_max_body_size` | Limits total request body sent by clients to NGINX. Exceeding returns 413 |
| `client_body_timeout` | Timeout between two consecutive body reads from the client |
| `proxy_request_buffering off` | Streams request body to Nexus as received instead of buffering the entire request first |
| `proxy_buffering off` | Disables default response buffering from upstream |
| `proxy_connect_timeout` | Timeout for establishing a connection to Nexus |
| `proxy_send_timeout` | Timeout between two consecutive writes transmitting a request to Nexus |
| `proxy_read_timeout` | Timeout between two consecutive reads receiving a response from Nexus |

NGINX defines `client_body_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` as intervals between successive I/O operations; they are **not total file transfer durations**. As long as body data continues arriving steadily, a transfer can take longer than those timeout values. If no data/response moves within the configured interval, the proxy closes the connection. See [NGINX core module](https://nginx.org/en/docs/http/ngx_http_core_module.html) and [NGINX proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html).

### 5.3. Request Buffering: On or Off?

When `proxy_request_buffering` is enabled (the NGINX HTTP proxy default), NGINX reads the full body from the client before sending it upstream. Large bodies may spill to temporary files. This isolates slow clients from upstream, at the cost of disk I/O and sufficient temporary storage.

When `proxy_request_buffering off` is set, NGINX forwards body chunks upstream as they arrive. This avoids buffering the entire payload first; however, once transmission to upstream begins, the request typically cannot be retried against another upstream server. The connection to Nexus must stay stable throughout the upload.

- Use `off` for large uploads once streaming compatibility with Nexus and the proxy is verified.
- If using `on`, monitor the temp filesystem and ensure adequate disk space/inodes for concurrent uploads.
- Do not treat request buffering as a way to bypass max body limits; `client_max_body_size` still applies.
- Test normal uploads, slow uploads, mid-transfer client aborts, and retries.

## 6. Kubernetes Ingress NGINX

When Nexus runs behind `ingress-nginx`, settings typically live in Ingress annotations or the controller ConfigMap. Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: nexus
  namespace: artifacts
  annotations:
    nginx.ingress.kubernetes.io/proxy-body-size: "8g"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "3600"
    nginx.ingress.kubernetes.io/proxy-send-timeout: "3600"
    nginx.ingress.kubernetes.io/proxy-connect-timeout: "30"
    nginx.ingress.kubernetes.io/proxy-request-buffering: "off"
spec:
  ingressClassName: nginx
  rules:
    - host: repo.example.internal
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: nexus
                port:
                  number: 8081
```

This manifest is illustrative; TLS secrets, service ports, context paths, and ingress classes must match your actual cluster. Do not overwrite a production Ingress with this snippet without merging existing settings.

In `ingress-nginx`, `proxy-body-size` maps to NGINX `client_max_body_size`; `proxy-read-timeout` and `proxy-send-timeout` measure intervals between I/O operations, not total transfer durations. They can be set via annotations or the controller ConfigMap. Avoid raising limits controller-wide if only a single hostname/repository needs large uploads. See [ingress-nginx ConfigMap](https://github.com/kubernetes/ingress-nginx/blob/main/docs/user-guide/nginx-configuration/configmap.md).

Verify configuration after applying:

```bash
kubectl -n artifacts describe ingress nexus
kubectl -n ingress-nginx get configmap
kubectl -n ingress-nginx logs deploy/ingress-nginx-controller --since=30m
```

Namespaces, deployments, and ConfigMaps depend on your cluster. Confirm the ingress controller reloaded the config; never assume `kubectl apply` succeeding means NGINX is already enforcing the new values.

## 7. Nexus HTTP Settings: Inbound vs. Outbound

This is a frequent point of confusion during upload troubleshooting.

### 7.1. HTTP Request and Proxy Settings Are Outbound

Settings → HTTP in Nexus governs HTTP/HTTPS requests initiated by Nexus itself toward remote servers, such as when a proxy repository fetches components from upstream. Sonatype documentation lists these defaults:

| Setting | Default value in documentation |
| --- | --- |
| Connection/Socket Retry Attempts | 2 |
| Connection/Socket Timeout | 20 seconds |
| Request Timeout | 20 seconds |
| Keep Alive Duration | 30 seconds |
| Buffer Size | 8 KB |

Connection/Socket Timeout controls establishing remote connections; Request Timeout controls waiting for a response once connected. These are **outbound remote request settings**, not maximum request-body limits for endpoints receiving uploads into Nexus.

If a proxy repository times out fetching packages from upstream, inspect this section and outbound networking. If NGINX returns 413 when a client pushes a file into a hosted repository, inspect the reverse proxy/Ingress body limit first. See [HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html).

### 7.2. Do Not Raise All Timeouts Together

Raising timeouts can help large artifacts traverse slower links, yet it also keeps connections/sessions alive longer when upstreams hang or clients trickle data slowly. Identify the timeout of the exact hop, size it from minimum measured bandwidth and processing time plus margin, keep connect timeouts shorter than data transfer timeouts, limit concurrency/request rates, and test unresponsive Nexus/backend scenarios.

## 8. Blob Store, Temporary Disk, and Capacity

A request can pass the proxy yet still fail when Nexus persists the asset. Do not confuse HTTP max body limits with storage capacity.

| Component | Risk |
| --- | --- |
| NGINX client body temp path | Runs out of space while buffering requests |
| NGINX proxy temp path | Runs out of space while buffering large responses |
| Container ephemeral storage | Pod eviction or full filesystem |
| Nexus data directory | Insufficient space for application data/logs |
| Blob store filesystem | Out of blocks/inodes, quota exceeded, or mounted read-only |
| Object storage | Quotas, throttling, latency, or credential errors |
| JVM heap | Workload/concurrency pressure; not meant to hold full artifacts |

Do not share a small volume between the NGINX temp path and the Nexus blob store without accounting for peak usage. With buffering off, temporary body files are smaller or avoided, yet the blob store still needs capacity for blobs, metadata, and committed uploads.

### 8.1. Estimating Temporary Capacity

Suppose 6 CI jobs upload concurrently, each sending a 4 GB artifact. If the proxy buffers request bodies to temp disk, worst-case buffered data may require roughly:

```text
6 × 4 GB = 24 GB
```

This is a rough baseline excluding filesystem overhead, logs, response temp files, retries, and headroom. When the proxy streams bodies, temp disk demand for requests drops, though the blob store still absorbs total committed bytes. Blob store sizing also depends on version retention counts, replication/object versioning, and backups.

## 9. Safe Large Uploads in CI/CD

```mermaid
flowchart TD
    A["Build artifact to staging"] --> B["Compute size + SHA-256"]
    B --> C["Check thresholds and quotas"]
    C --> D["Upload to hosted staging repo"]
    D --> E["Check HTTP status"]
    E --> F["Download/HEAD and verify digest"]
    F --> G{"Hash and metadata valid?"}
    G -- "No" --> H["Keep evidence, mark failed"]
    G -- "Yes" --> I["Promote or publish release"]
```

Recommendations:

- Compute size/hash before uploading and log the build ID.
- Upload only required artifacts; strip temporary/duplicate files from bundles.
- Use staging repositories or versioned paths; never overwrite stable releases.
- Use dedicated publisher tokens; never grant repository admin rights to build jobs.
- After uploading, download or inspect asset metadata and compare SHA-256 digests.
- Promote only after tests, scans, approvals, and verification pass.
- Retry with backoff; never retry 413, 401, or 403 indefinitely.
- On 5xx/resets, check whether the PUT/push partially or fully committed server-side before retrying.

### 9.1. Distinguishing Retryable Errors

| Error | Retry? | Action |
| --- | --- | --- |
| 413 | No | Fix body limit at the layer returning 413 |
| 401/403 | No | Fix credentials/permissions |
| 400/404 | No | Fix request, repository, path, or format |
| 408/429 | Conditional | Back off, inspect rate limits/request status |
| 502/503/504 | Conditional | Check upstream/Nexus/storage before retrying |
| Connection reset | Conditional | Check whether server already received/committed the artifact |
| Hash mismatch | Do not promote | Preserve evidence, re-download, and verify artifact |

Upload retries are not always idempotent across every package format's semantics. For immutable package versions or Docker manifests/layers, check repository state before re-sending. Never raise retry counts to mask persistent configuration errors.

## 10. Controlled Testing

Test against lab repositories using harmless files. Never use production release paths to deliberately induce upload failures.

### 10.1. Creating a Test File

Linux:

```bash
fallocate -l 256M upload-test-256m.bin
sha256sum upload-test-256m.bin
```

PowerShell:

```powershell
$path = "upload-test-256m.bin"
$size = 256MB
$stream = [System.IO.File]::Create($path)
try {
    $stream.SetLength($size)
}
finally {
    $stream.Dispose()
}
Get-FileHash $path -Algorithm SHA256
```

Sparse files may not consume the same physical disk space as files containing real data. When benchmarking bandwidth/I/O, generate files with real data or an approved test-data generator.

### 10.2. Uploading with curl

```bash
curl --fail-with-body --show-error --silent \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --upload-file ./upload-test-256m.bin \
  --write-out "HTTP=%{http_code} SIZE_UPLOAD=%{size_upload} TIME=%{time_total}\n" \
  "https://repo.example.internal/repository/raw-upload-lab/network-test/upload-test-256m.bin"
```

Credentials must come from a secret manager/runtime environment, never recorded in shell history or pipeline logs. If credentials contain special characters, use a credential helper or secured file; avoid inline passwords on shared hosts.

### 10.3. Verifying Download and Checksum

```bash
curl --fail --location --show-error \
  --output ./downloaded.bin \
  "https://repo.example.internal/repository/raw-upload-lab/network-test/upload-test-256m.bin"

sha256sum upload-test-256m.bin downloaded.bin
```

Both digests must match. Check HTTP status separately for upload and download. If an upload client times out, inspect the repository before resending; the server may have already received the file while the response was lost on the return path.

### 10.4. Test Matrix

| Test | How to execute | Expected result |
| --- | --- | --- |
| Below body limit | Upload 100 MB with 1 GB limit | Succeeds |
| Above body limit | Upload 1.1 GB with 1 GB limit in lab | Proxy returns 413 |
| Slow upload | Throttle client speed to chosen rate | No timeout if stall gaps stay below timeout |
| Client aborts mid-upload | Cancel client in lab | Request aborted; partial artifact not promoted |
| Slow Nexus | Simulate controlled delay | Proxy times out per config; logs pinpoint hop |
| Near-full storage | Use quota-constrained test env | Clear storage alert and error |
| Concurrent uploads | Run multiple jobs matching workload | Stable throughput, temp disk does not fill |
| Post-upload verify | GET/HEAD and hash | Size/hash match |

## 11. Observing Logs and Metrics Across Layers

Propagate request correlation IDs across the load balancer, NGINX/Ingress, and Nexus if supported by your infrastructure. Never log credentials or secret values.

| Layer | Signals to inspect |
| --- | --- |
| Client/CI | Start/end times, bytes sent, timeouts, retries, exit codes |
| WAF/LB | HTTP status, request size, duration, rule ID, idle timeout |
| NGINX | Access status/bytes/request time, error log, upstream status/time |
| Ingress | Effective annotations/configs, controller events/logs, pod restarts |
| Nexus | Request/application logs, repository ID, auth principal, exceptions |
| Blob store | Free bytes/inodes, IOPS, latency, throttling, quotas |
| JVM/host | CPU, heap, GC pauses, thread pressure, network/sockets |

Questions to ask during investigation:

1. Did the request reach Nexus?
2. Which layer returned the final status?
3. At what byte offset or timestamp did the error occur?
4. Was the request body buffered in RAM, temp disk, or streamed?
5. Did Nexus create the asset/blob or commit the component before the client timed out?
6. Does a retry re-upload the same content or create a new asset/version?
7. Does storage have enough capacity and throughput during peak hours?

Do not rely solely on browser responses; browsers may display truncated 413 errors. Combine `curl`/client logs with proxy and server logs.

## 12. Operations and Configuration Change Checklist

Before increasing limits:

- Collect P50/P95/P99 and actual maximum artifact size statistics.
- Identify which layer returns 413/408/502/504.
- Inspect every proxy hop, WAF, and load balancer.
- Check temp disk, ephemeral storage, blob store quotas, inodes, and IOPS.
- Evaluate concurrency, bandwidth, and DoS exposure.
- Scope configuration changes to specific hosts/paths rather than globally whenever possible.

When making changes:

1. Back up the current config and log a change record.
2. Test changes in staging/lab first.
3. Validate NGINX syntax with `nginx -t` or validate Ingress manifests.
4. Reload/reconcile the controller using platform procedures.
5. Run upload tests below, near, and above the threshold.
6. Check responses, Nexus logs, byte counts, temp disk, and hashes.
7. Monitor post-deployment; keep the rollback config ready.

After changing configs, configure alerts for overly long uploads, high temp disk usage, rising 413/5xx rates, and near-full blob stores. Re-review whenever adding CDNs/WAFs/Ingresses or upgrading client versions. Document the owner and justification for every size/timeout exception.

## 13. Lab Exercise: Allowing 2 GB Artifact Uploads Through NGINX

**Lab scenario:** Self-hosted Nexus runs on `127.0.0.1:8081`, exposed over NGINX HTTPS at `repo.example.internal`. A Raw hosted repository `raw-upload-lab` is used for the lab. Uploading 2 GB triggers a 413 from NGINX due to a low body limit; after raising the body limit, slow uploads may still time out.

### Execution

1. **Baseline:** record current client max body, NGINX/Ingress body size, proxy timeouts, WAF/LB settings, and blob store free space.
2. **Confirm 413:** inspect the NGINX error log and confirm Nexus never received the complete request.
3. **Select limit:** based on the largest approved artifact, set the body limit with sufficient headroom on the right virtual host/location.
4. **Select buffering:** decide `proxy_request_buffering` on/off; note impacts on temp disk and retries.
5. **Timeouts:** set client body timeout and proxy send/read timeouts based on minimum expected speed and measured processing time; remember these are inactivity intervals.
6. **Storage:** inspect NGINX temp path and blob store capacity/IOPS before concurrent uploads.
7. **Reload:** validate config, reload NGINX, and verify workers/controllers picked up the new values.
8. **Upload:** use `curl` to push a 2 GB test file to `raw-upload-lab`, recording HTTP code, bytes, and duration.
9. **Verify:** re-download the file and compare SHA-256; inspect the repository asset and request logs.
10. **Fault test:** test slow uploads, client cancellations, and response timeouts in the lab; verify whether requests committed server-side before retrying.
11. **Concurrency:** run the expected concurrent upload count; observe temp disk, CPU, storage, and latency.
12. **Rollback:** restore the prior config and confirm limits/security behavior return to baseline policy.
13. **Runbook:** record per-workload limits, per-hop timeouts, owners, log paths, and diagnostic steps.

### Acceptance Sheet

| ID | PASS condition | Evidence |
| --- | --- | --- |
| NET-UP-01 | Identified hop returning 413 | NGINX/LB logs and request ID |
| NET-UP-02 | Body limit accommodates 2 GB artifacts per policy | Config review and test |
| NET-UP-03 | Timeouts placed on correct layer with interval semantics understood | Config and slow-upload test |
| NET-UP-04 | Request buffering choice justified | Architecture note and temp-disk metrics |
| NET-UP-05 | 2 GB upload completes | Client log and HTTP success |
| NET-UP-06 | Re-download hash matches | SHA-256 evidence |
| NET-UP-07 | Concurrent uploads do not exhaust temp disk/blob store | Capacity metrics |
| NET-UP-08 | Retries do not create invalid releases or overwrite releases | Repository state and release record |
| NET-UP-09 | Alerts exist for 413/5xx, timeouts, and storage pressure | Alert/dashboard |
| NET-UP-10 | Rollback and runbook exist | Change record/runbook |

**Self-check questions:** Why does increasing Nexus's outbound timeout not fix a 413 in NGINX? How does `client_max_body_size` differ from `client_body_timeout`? What intervals do `proxy_send_timeout` and `proxy_read_timeout` measure? When should `proxy_request_buffering` be turned off? If a client times out after the server already received the file, what must be checked before retrying? Why must max body limits be checked at every hop? How does a blob store quota differ from a request body limit?

Learners pass when they identify the right limiting layer, scope large-upload settings properly, verify re-downloads by checksum, and demonstrate adequate temporary storage, blob capacity, and concurrency handling.

## 14. Official References

- [Sonatype — Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): Apache/NGINX configuration for Nexus, max upload body, request buffering, and timeouts.
- [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound remote HTTP connection/request timeouts, retries, and defaults.
- [NGINX — HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `client_max_body_size`, `client_body_timeout`, and request body handling.
- [NGINX — HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_request_buffering`, `proxy_send_timeout`, `proxy_read_timeout`, and buffering.
- [Kubernetes ingress-nginx — ConfigMap](https://github.com/kubernetes/ingress-nginx/blob/main/docs/user-guide/nginx-configuration/configmap.md): `proxy-body-size`, `proxy-read-timeout`, and `proxy-send-timeout`.