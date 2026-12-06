# Runner Networking, Proxies, DNS, and Internal Certificates

## Objectives

After this lesson, you will be able to diagnose GitLab Runner connectivity across internal networks, configure proxies on the proper components, verify DNS resolution, and install internal CAs into the right trust stores. You will learn how to distinguish connection failures across the runner manager, Docker daemon, helper container, and job container; inspect TLS/SNI; and handle GitLab, registry, artifact storage, and internal service endpoints without disabling certificate verification.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. Runners often operate inside corporate networks with forward proxies, private DNS, firewalls, and internal CAs. A configuration that works on the host machine does not necessarily work inside job containers or pods.

## Identifying Components That Need Connectivity

Before altering proxies or DNS, identify which component initiates the request. With the Docker executor, the flow typically looks like:

```mermaid
flowchart TD
    A[GitLab Runner manager] -->|Poll API / accept job| B[GitLab instance]
    A -->|Request container creation| C[Docker daemon]
    C -->|Pull image| D[Container registry]
    A --> E[Helper container]
    E -->|Clone source / download artifacts| B
    E --> F[Job container]
    F -->|Dependencies / API / deploy| G[External services]
    F -->|Upload artifacts / cache| B
```

These flows can traverse different proxies and trust stores:

| Component | Typical Connections | Configuration to Inspect |
| --- | --- | --- |
| Runner manager/service | GitLab API, long polling, API endpoints | Proxy and CA of the `gitlab-runner` process; host DNS/firewall. |
| Docker daemon | Registry to pull job/helper/service images | Daemon/host proxy and CA; registry trust. |
| Helper container | Git clone/fetch, artifacts, cache, GitLab endpoints | DNS, proxy, and CA used by the helper image. |
| Job container | Package registries, dependency mirrors, APIs, deploy targets | Proxy variables, DNS, and trust store inside the job image. |
| Service container | Databases, message brokers, or auxiliary services | Network aliases, DNS, and TLS config of the service. |
| Kubernetes executor | Kubernetes API, node registries, pod egress | Runner manager connectivity to the cluster, container runtime on nodes, and pod DNS/network policies. |

Do not assume a proxy configured for the runner service automatically applies to the Docker daemon or every job container. Each component may run as a separate process or in a distinct network namespace.

## Mapping Endpoints and Network Flows

List hostnames, ports, protocols, and calling components before configuring firewalls or proxies. A minimal table might include:

| Endpoint | Purpose | Connection Origin |
| --- | --- | --- |
| `gitlab.example.internal:443` | Runner polls API, clones source, downloads/uploads artifacts | Runner manager, helper, and jobs depending on the operation. |
| `registry.example.internal:443` | Pulls job/helper images or downloads packages | Docker daemon, job container. |
| `packages.example.internal:443` | Downloads dependencies or publishes packages | Job container. |
| `object-storage.example.internal:443` | Artifact/cache object storage if GitLab redirects to storage | Helper or job depending on the flow. |
| `deploy.example.internal:443` | Deploys to internal environments | Job container. |
| `proxy.example.internal:3128` | HTTP CONNECT/forward proxy | Components configured to use the proxy. |

Actual endpoints depend on how GitLab, registries, object storage, and deployment targets are configured. If GitLab redirects artifacts to object storage or a CDN, allowlisting only the GitLab hostname may not suffice. Use logs/network traces to identify the final hostnames clients must reach.

Distinguish outbound connections from the runner versus inbound connections to the runner. Runners normally initiate outbound connections to GitLab to accept jobs; do not open public inbound ports solely to let a runner receive jobs. With the Kubernetes executor, the runner manager must reach the Kubernetes API per cluster configuration.

## Configuring a Proxy for the Runner Manager

The runner manager needs access to GitLab for authentication, polling, and updating job status. If the host sits behind a forward proxy, configure environment variables for the `gitlab-runner` service.

On systems using systemd, create a service override:

```ini
# sudo systemctl edit gitlab-runner
[Service]
Environment="HTTP_PROXY=http://proxy.example.internal:3128"
Environment="HTTPS_PROXY=http://proxy.example.internal:3128"
Environment="NO_PROXY=localhost,127.0.0.1,gitlab.example.internal,.example.internal"
```

Apply the configuration:

```sh
sudo systemctl daemon-reload
sudo systemctl restart gitlab-runner
sudo systemctl status gitlab-runner
```

Paths and service names may vary depending on how the runner was installed. Inspect the actual unit file before creating an override. If the proxy requires authentication, do not place usernames/passwords directly in world-readable config files; use host-managed credential mechanisms and restrict read permissions.

Service proxy variables affect only the runner manager process. They do not configure proxies for the Docker daemon or created containers. Check service logs after restarting and confirm the runner still communicates with GitLab.

## Configuring a Proxy for the Docker Daemon

The Docker daemon pulls images before the job container starts. Consequently, if the daemon cannot reach the registry through the proxy, jobs can fail during `Pulling docker image` even if the job script has valid proxy settings.

On hosts using systemd, the Docker daemon receives proxy settings via its own service override:

```ini
# sudo systemctl edit docker
[Service]
Environment="HTTP_PROXY=http://proxy.example.internal:3128"
Environment="HTTPS_PROXY=http://proxy.example.internal:3128"
Environment="NO_PROXY=localhost,127.0.0.1,registry.example.internal,.example.internal"
```

Apply and verify:

```sh
sudo systemctl daemon-reload
sudo systemctl restart docker
docker info
docker pull registry.example.internal/ci/base-image:1.2
```

This example applies to Docker Engine installed on Linux with systemd. Docker Desktop, Windows services, containerd, or Kubernetes environments use their own proxy mechanisms. Configure the proxy on the runtime that actually performs image pulls.

## Configuring a Proxy for Job Containers

Job containers need proxy settings when fetching packages, calling external APIs, or reaching systems through a forward proxy. Proxy variables can be declared in CI/CD variables or runner configuration per organizational policy.

Job-level example:

```yaml
variables:
  HTTP_PROXY: "http://proxy.example.internal:3128"
  HTTPS_PROXY: "http://proxy.example.internal:3128"
  NO_PROXY: "localhost,127.0.0.1,gitlab.example.internal,registry.example.internal,.example.internal"

dependency_check:
  image: alpine:3.21
  script:
    - apk add --no-cache curl
    - curl --fail --show-error --connect-timeout 10 https://packages.example.internal/health
```

In real projects, define proxy values at the group/project variable level if multiple jobs share them. Avoid duplicating settings across many YAML files. Some tools read only lowercase `http_proxy`, `https_proxy`, and `no_proxy`; if necessary, configure both uppercase and lowercase variants according to each client's documentation.

Do not hardcode or commit proxy credentials in YAML. If the proxy uses authentication, store secrets in protected CI/CD variables or a secret manager. Note that credentials in URLs must have special characters percent-encoded; centralized authentication mechanisms managed by the organization are preferable.

## Using `NO_PROXY` Correctly

`NO_PROXY` specifies hosts, domains, or IPs that clients should reach directly instead of via the proxy. Common internal targets to consider include:

- The GitLab instance and related internal endpoints.
- Internal container registries and package registries.
- Internal object storage if proxying is not required.
- Kubernetes API or internal cluster services.
- Databases, message brokers, and deployment targets on private networks.
- `localhost` and `127.0.0.1` for local services.

Example:

```text
NO_PROXY=localhost,127.0.0.1,gitlab.example.internal,registry.example.internal,.example.internal,10.20.0.0/16
```

Support for domain suffixes, ports, and CIDRs varies across clients and runtimes. Do not assume every tool parses CIDRs or leading dots identically. Check documentation for curl, Go, Java, Node.js, or your package manager, and test connectivity from inside the actual container.

Do not set `NO_PROXY=*` as a quick fix if jobs still need the proxy for internet access. An overly broad list can send requests straight against the firewall, while omitting an endpoint can route artifact or registry traffic through an inappropriate proxy.

## DNS: Testing from the Correct Network Namespace

DNS resolution can differ across the host, Docker daemon, helper container, job container, and Kubernetes pod. A hostname resolving on the host does not guarantee the job container can resolve it.

Verify layer by layer:

1. Runner host: check the machine's resolver, search domains, and DNS servers.
2. Docker daemon/node: check the DNS used by the runtime when pulling images.
3. Helper/job container: run DNS queries from inside the actual container.
4. Kubernetes pod: check cluster DNS, namespace, DNS policy, and network policies.

Example inside a diagnostic job:

```yaml
network_diagnostics:
  stage: validate
  image: alpine:3.21
  script:
    - apk add --no-cache bind-tools curl ca-certificates
    - nslookup gitlab.example.internal
    - nslookup registry.example.internal
    - curl --fail --show-error --connect-timeout 10 --head https://gitlab.example.internal/
    - curl --fail --show-error --connect-timeout 10 --head https://registry.example.internal/v2/
```

This job checks only DNS and HTTPS reachability; the registry endpoint may return `401 Unauthorized` when authentication is required. With `curl --fail`, a 401 response fails the job even though DNS and TLS succeeded. In that case, check for the expected response code explicitly or query an unauthenticated health endpoint.

If DNS fails, verify the fully qualified hostname, DNS server, search domain, route to the DNS server, UDP/TCP port 53, and network policies. On Kubernetes, inspect `dnsPolicy`, CoreDNS, and NetworkPolicy; a pod might resolve internal cluster services yet fail on external hostnames if upstream resolvers are not configured.

## TLS Certificates and Internal CAs

When GitLab, a proxy, or a registry uses an internal CA, clients must trust that CA. Installing the CA in one place does not mean every component trusts it.

Trust stores are usually independent:

| Component | Trust Store to Inspect |
| --- | --- |
| Runner manager | Host OS trust store or `tls-ca-file` in the runner configuration. |
| Docker daemon/runtime | CA used by the daemon to verify registries or proxy TLS. |
| Helper container | CA inside the helper image or CA supplied by the runner per configuration/version. |
| Job container | CA inside the job image, such as `/etc/ssl/certs/ca-certificates.crt`. |
| Java/Node/custom clients | Runtime/client-specific trust store or TLS config if not using the OS trust store. |

For the runner manager, you can specify a CA file in `config.toml`:

```toml
[[runners]]
  name = "internal-linux-runner"
  url = "https://gitlab.example.internal/"
  tls-ca-file = "/etc/gitlab-runner/certs/internal-root-ca.crt"
```

The path must exist and be readable by the runner service user. The certificate file should contain the appropriate root/intermediate CAs in PEM format. Ensure the chain is valid, unexpired, and that the server certificate's SAN matches the called hostname.

For Alpine-based job images, you can install an internal CA into the container's trust store:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
COPY internal-root-ca.crt /usr/local/share/ca-certificates/internal-root-ca.crt
RUN update-ca-certificates
```

In production, maintain internal base images pre-populated with approved CAs. Never copy private keys into images; only the public CA certificate is required for TLS verification. Rotate CAs in images and host trust stores on schedule.

## Supplying the CA to the Docker Executor

If building custom images for every job is impractical, you can mount the CA certificate into build containers via Docker executor configuration. Illustrative example:

```toml
[[runners]]
  name = "internal-docker-runner"
  url = "https://gitlab.example.internal/"
  tls-ca-file = "/etc/gitlab-runner/certs/internal-root-ca.crt"

  [runners.docker]
    image = "alpine:3.21"
    volumes = [
      "/cache",
      "/etc/gitlab-runner/certs/internal-root-ca.crt:/usr/local/share/ca-certificates/internal-root-ca.crt:ro"
    ]
```

The job image still needs `ca-certificates` installed and `update-ca-certificates` run before calling internal endpoints. The mount path must exist on the runner host; confirm the volume config applies to the intended executor and container type. Helper/service containers may require separate CA injection depending on runner version and image.

For registries that the Docker daemon pulls images from, CA trust must be installed on the daemon/runtime side according to that platform's rules. Mounting a CA into the job container will not resolve image pull errors occurring before the job starts.

## Inspecting TLS, Certificate Chains, and SNI

TLS errors can stem from an untrusted CA, expired certificate, hostname missing from SAN, missing intermediate certificates, or a client sending the wrong SNI.

Test with OpenSSL from the relevant environment:

```sh
openssl s_client \
  -connect gitlab.example.internal:443 \
  -servername gitlab.example.internal \
  -CAfile /usr/local/share/ca-certificates/internal-root-ca.crt \
  -verify_return_error </dev/null
```

`-servername` sends SNI so the server/proxy selects the right certificate. `-CAfile` specifies the CA for verification; `-verify_return_error` returns an error on verification failure. If your setup uses an intermediate CA, ensure the server serves the full chain or the trust store includes the proper chain.

Test with curl:

```sh
curl --fail --show-error --connect-timeout 10 \
  --cacert /usr/local/share/ca-certificates/internal-root-ca.crt \
  https://gitlab.example.internal/
```

Do not use `curl -k`, `--insecure`, `GIT_SSL_NO_VERIFY=true`, or disable TLS verification as a long-term solution. Those options mask misconfigurations and allow connections to spoofed endpoints.

## TLS Inspection Proxies

Some enterprises use proxies that decrypt and re-sign TLS traffic with an internal CA. In that scenario:

- Clients see a certificate issued by the proxy rather than the original website certificate.
- The proxy's CA must be trusted by the exact calling process/client.
- The proxy must permit `CONNECT` to the required hostnames and ports.
- Some registries or services using certificate pinning may not work through TLS inspection.
- Never place the proxy's private signing key on runners or inside job containers.

If `curl` works on the host while jobs fail with `x509: certificate signed by unknown authority` or `unable to get local issuer certificate`, inspect the trust stores inside the job image and helper image. If Docker reports errors while pulling images, inspect the daemon's trust store rather than altering job scripts.

## Configuring DNS for the Docker Executor

In some environments, the Docker executor needs custom DNS servers or search domains. You can configure them under `[runners.docker]` as supported by your runner version:

```toml
[runners.docker]
  dns = ["10.20.0.53", "10.20.0.54"]
  dns_search = ["example.internal"]
```

Only specify DNS servers that the runner host/containers can route to and access. If an internal resolver is reachable only over VPN, verify the Docker daemon and container network namespaces also have a route to that resolver. Do not hardcode public DNS servers if projects must resolve private hostnames.

With the Kubernetes executor, pod DNS is typically managed by cluster DNS. Inspect CoreDNS, `dnsPolicy`, `dnsConfig`, namespaces, and NetworkPolicies instead of modifying `/etc/resolv.conf` inside individual jobs as a fragile workaround.

## A Safe Diagnostic Job

To isolate DNS, proxy, and TLS problems, create a diagnostic job containing no secrets that checks only allowlisted hostnames:

```yaml
runner_network_check:
  stage: validate
  image: alpine:3.21
  script:
    - apk add --no-cache bind-tools curl ca-certificates
    - nslookup gitlab.example.internal
    - nslookup packages.example.internal
    - curl --fail --show-error --connect-timeout 10 --head https://gitlab.example.internal/
    - curl --fail --show-error --connect-timeout 10 --head https://packages.example.internal/health
```

Do not pass tokens or passwords to diagnostic jobs. Avoid printing the full environment because proxy URLs may contain credentials. If you need to verify whether proxy variables are set, print only variable names or proxy hostnames stripped of credentials.

This job runs inside the same executor/network namespace as the workload under investigation. If the failure occurs in the runner manager or Docker daemon before the job is created, the diagnostic job cannot test that layer; use service/daemon logs and host-level commands instead.

## Troubleshooting Procedure by Symptom

| Symptom | Layer to Check First | Action |
| --- | --- | --- |
| Runner offline or unable to poll GitLab | Runner manager | Check host DNS, service proxy, outbound firewall, CA, and `tls-ca-file`. |
| Job pending despite runner online | Scheduling/tags/protected runner | Check runner tags, project assignment, protected status, and concurrency; this may not be a network issue. |
| `Pulling docker image` fails | Docker daemon/runtime | Check registry DNS, daemon proxy, registry CA, authentication, and firewall. |
| Repository clone fails | Helper container | Check GitLab endpoint, proxy/NO_PROXY, CA inside helper, and container DNS. |
| Script fails to download dependencies | Job container | Check proxy variables, `NO_PROXY`, DNS, CA, and package mirror. |
| `Could not resolve host` | DNS of the requesting component | Check resolver, hostname, route to DNS, search domain, and NetworkPolicy. |
| `x509: certificate signed by unknown authority` | Trust store of the failing client | Install the proper internal CA into the corresponding runner, daemon, helper, or job image. |
| `certificate is valid for ..., not ...` | Hostname/SAN/SNI | Use the FQDN matching the SAN; inspect reverse proxy and SNI. |
| Connection timeout through proxy | Proxy/firewall/NO_PROXY | Check CONNECT, port, allowlist, routes, and endpoints bypassed from proxy. |
| Job reaches GitLab but fails downloading artifacts | Object storage/redirect | Check redirect URL, DNS, proxy, and CA for object storage/CDN. |

Inspect logs at the proper layer:

```sh
sudo journalctl -u gitlab-runner -n 100 --no-pager
sudo journalctl -u docker -n 100 --no-pager
sudo gitlab-runner verify
```

Logs may contain hostnames, project paths, or sensitive data. Before sharing, strip tokens, `Authorization` headers, proxy credentials, and unnecessary internal details.

## Safe Configuration Change Procedure

1. Record the hostname, port, calling component, and exact error message.
2. Identify whether the failure happens at the runner manager, daemon, helper, job, or pod.
3. Verify DNS and TCP reachability first, then inspect proxy and TLS.
4. Configure the proxy on the right component; keep `NO_PROXY` to the minimum required.
5. Install internal CAs into the right client trust stores while keeping TLS verification enabled.
6. Test with a secret-free diagnostic job against a controlled endpoint.
7. Check runner/daemon logs after the change and confirm real jobs succeed.
8. Document the owner, endpoints, CA expiry/rotation dates, and update process.

Avoid changing proxy, DNS, and CA settings all at once unless required. Changing one layer at a time makes root-cause identification and configuration rollback much easier.

## Hands-On Exercise

1. Diagram connections from the runner manager, Docker daemon, helper, and job container to GitLab, registries, and package mirrors.
2. Configure a proxy for the runner service and verify the runner continues polling GitLab.
3. Configure a separate proxy for the Docker daemon and verify job images pull cleanly.
4. Add proxy variables and `NO_PROXY` for internal hostnames to job containers and confirm requests route as intended.
5. Create a test DNS record in an internal zone and verify resolution from both the host and a job container.
6. Install an internal CA into the runner manager and job image; verify HTTPS with TLS validation enabled.
7. Intentionally use a mismatched CA or hostname in a test environment, inspect OpenSSL/curl errors, and restore the valid config.
8. Test an artifact/object storage endpoint if GitLab redirects downloads to a separate hostname.
9. Document the endpoint matrix, corresponding trust stores, owners, and CA expiration dates.

Once complete, you can trace requests from the runner manager to the daemon, helper, and job to pinpoint the exact failing layer. Configuring proxies, DNS, and CAs component by component keeps runners reliably connected to GitLab and internal services while preserving TLS verification and organizational network boundaries.
