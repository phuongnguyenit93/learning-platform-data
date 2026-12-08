# Deploying via Administrative APIs and Protecting Credentials

Apache Tomcat includes the **Manager web application**, which provides an administrative UI and a **Text API** to list, deploy, reload, stop, start, or undeploy a Java web application remotely. For CI/CD, the Text API lets pipelines push tested WARs onto a Tomcat instance without manual browser steps. However, deployment privilege is also the privilege to alter Java code running on the server: anyone controlling the deployment account or management endpoint can replace applications, disrupt services, and potentially introduce malicious code into the runtime.

Therefore, **protecting the Manager API is part of server hardening**, not merely configuring a username/password. You must combine least privilege, a dedicated management network, HTTPS with certificate verification, secret management, artifact verification, release workflow controls, change observability/auditing, and rollback readiness. This lesson is framed around operating Tomcat as a Servlet container: Manager is Tomcat's deployment tool, while Servlets, Filters, Sessions, and application resources are affected whenever a Context is deployed or stopped.

## 1. What Is the Manager API, and How Does It Differ from Application APIs?

An `orders.war` application might expose `/orders/api/...` REST endpoints for business logic. The `/manager/text/...` endpoint does not belong to that WAR: it belongs to **Tomcat Manager**, a separate administrative application shipped with some Tomcat distributions that must be deployed/configured to be used.

| Component | Who Uses It? | Primary Job |
|---|---|---|
| WAR application, e.g., `/orders` | End users, service clients | Processes business logic via Servlet/JAX-RS/Spring and app APIs |
| Tomcat Manager HTML | Authorized administrators | Observe, deploy, start/stop via browser |
| Tomcat Manager Text API | Ops tools, CI/CD | Deploy/undeploy/reload/list over HTTP |
| Tomcat Manager JMX proxy | Admin tools with dedicated rights | Access JMX operations via Manager |
| Direct JVM JMX | Monitoring/admin tools | Observe MBeans; may allow management actions per config |
| Host Manager | Virtual host administrators | Different functions and roles from regular Manager |

Manager capabilities depend on the Manager application being installed and running. Do not assume every Tomcat image/distribution enables it by default; if remote administration is unnecessary, **removing or disabling Manager** is an effective way to shrink the attack surface.

## 2. Secure Deploy Flow: Who Talks to Whom?

```mermaid
flowchart LR
    D[Developer / Merge] --> C[CI build + test]
    C --> A[Artifact repository / SHA-256]
    A --> J[CD runner: deploy identity]
    S[Secret manager] -->|Short-lived / scoped secret| J
    J -->|HTTPS + authentication| E[Management gateway / VPN]
    E -->|Trusted channel| M[Tomcat Manager Text API]
    M --> W[Context /orders and WAR]
    W --> H[Readiness + smoke tests]
```

Required control points:

1. Developers do not need to know production Manager passwords.
2. Build artifacts carry version, checksum, commit source, and test results.
3. CD runners use a dedicated **machine identity**, never an administrator's personal account.
4. Secrets are provisioned only to jobs needing to deploy, never printed to logs or bundled into artifacts.
5. Manager accepts requests only from management networks or approved runners.
6. Pipelines do not mark success simply because an HTTP request succeeded; they must check **Manager's response and actual application health**.

TLS termination may be at Tomcat or a reverse proxy, but **the entire path carrying authentication credentials** must remain inside a protected trust boundary. Public HTTPS followed by unencrypted backend HTTP over an uncontrolled network remains a risk.

## 3. Four Core Tomcat Manager Roles

Tomcat Manager divides permissions by role; the following names belong to the Manager app, not business roles inside `orders.war`.

| Role | Primary Function | Appropriate Subject |
|---|---|---|
| `manager-gui` | HTML management interface | Administrators genuinely needing the GUI |
| `manager-script` | Text API for scripts/automation | CI/CD deployment bots |
| `manager-jmx` | Manager's JMX proxy interface | Tools needing this interface; tightly controlled |
| `manager-status` | Status/monitoring functions supported by Manager | Observer identities, if needed |

**Grant only `manager-script` to deployment bots** if they only need the Text API. Do not grant `manager-gui`, `manager-jmx`, or Host Manager roles just to deploy a WAR.

Tomcat warns against combining `manager-gui` with `manager-script` or `manager-jmx` on the same account: the HTML interface includes CSRF defenses suited for browsers, whereas the Text/JMX interfaces are designed for automated clients and behave differently. Create **separate accounts** by function.

Do not use `manager-script` inside a business WAR's `<security-constraint>`. Authentication/authorization for Tomcat Manager and for applications are independent scopes, even when sharing a Realm in some configurations.

## 4. Account Sources and Realms

Tomcat can pull identities/roles from `tomcat-users.xml` via `UserDatabaseRealm` or use other Realms such as JDBC/JNDI/directory services fitting the system. Minimal structure **illustrating** the role separation concept:

```xml
<tomcat-users>
    <role rolename="manager-script"/>
    <user username="deploy-robot"
          password="REPLACE_WITH_NONPRODUCTION_PLACEHOLDER"
          roles="manager-script"/>
</tomcat-users>
```

**Never use the placeholder value above in real environments**; nor should you copy this config to store plaintext production passwords in Git. Systems require credential storage policies and file permissions matching the active Realm/`CredentialHandler`.

Important notes:

- In a standard `tomcat-users.xml`, the `password` field can be human-readable under default settings; **Tomcat does not automatically ensure every file uses password hashes**.
- If using password digests, configure the matching `CredentialHandler`/Realm and ensure algorithms, encoding, and rotation lifecycles align; do not simply hash a string manually and drop it in the file.
- With centralized identity backends, understand role bindings, account locking/revocation, and login restrictions.
- Configuration files holding credentials must have restricted read permissions; the OS user running Tomcat may need read access, while untrusted users must not.

Prefer deployment identities that can be revoked/rotated independently of human admin accounts. Never share a single password between staging and production or across multiple Tomcat instances without an evaluated administrative rationale.

## 5. HTTP Basic Authentication Is Not Encryption

Many Tomcat Manager configurations use **HTTP Basic Authentication**. Browsers/clients send a header conceptually shaped like:

```http
Authorization: Basic <base64-encoded-username-and-password>
```

Base64 is merely encoding; anyone reading the header can decode the credentials. Therefore **Basic Auth must traverse proper TLS**. Clients must verify the server certificate (hostname, CA trust, chain) so credentials are never sent to an impersonated endpoint.

Avoid using:

- Plain HTTP to call Manager.
- `curl -k`/`--insecure` in production.
- Passwords in query parameters, URLs, or artifact names.
- Credentials in request bodies or application logs under another field name.
- URLs with userinfo like `https://user:password@host/...`.

If TLS terminates at a reverse proxy, the proxy must control forwarding `Authorization` to the right backend and protect the proxy–Tomcat hop per threat model: loopback/restricted network or certificate-verified re-encryption. Never let browser clients send credentials via a path bypassing the proxy.

## 6. Protecting Manager Endpoints with a Management Network

Strong username/password credentials are necessary but **insufficient** if the endpoint can be scanned and brute-forced from the Internet. Best practices typically include:

- Exposing Manager only on an internal management network, VPN, bastion, or private service.
- Using firewalls, security groups, or Kubernetes NetworkPolicies to restrict allowed source IPs/identities.
- Separating management vhosts or routes from public business application routes when using a gateway.
- Protecting `/manager/html`, `/manager/text`, and all other Manager endpoints—not blocking just one URL.
- Never opening backend Tomcat HTTP ports to the Internet.
- Enforcing authentication and auditing at both network access and Manager layers where appropriate.
- Not deploying the Manager app at all in environments that do not need remote deployment.

Do not rely on `robots.txt`, renaming the Manager path, or hiding HTML links as security measures. Real endpoints remain directly reachable if network and roles allow.

## 7. `RemoteAddrValve` and Whitelisting Manager

Tomcat supports `RemoteAddrValve` to restrict IPs accessing a Context. **Illustrative** example allowing only loopback and one CI runner at `10.20.0.10`:

```xml
<Context privileged="true">
    <Valve className="org.apache.catalina.valves.RemoteAddrValve"
           allow="127\.0\.0\.1|10\.20\.0\.10" />
</Context>
```

This snippet illustrates restricting the Manager Context; **do not blindly overwrite Manager's entire existing Context descriptor**, as your Tomcat version may include other Loaders, resources, or Valves. Insert/edit only the Valve section under approved configuration workflows and test access blocking.

Limits to remember:

1. If Tomcat sits behind a proxy, `getRemoteAddr()` may show only the proxy's address. Allowing the proxy without blocking public routes can inadvertently allow **all clients via the proxy** to reach Manager.
2. If using `RemoteIpValve` to extract client IP from forwarded headers, trusted proxy lists and Valve order must be verified; never trust client-supplied headers.
3. The `allow` list must match actual IPv4/IPv6 addresses of runners/proxies; bad regexes can lock out operators or widen access unintendedly.
4. `RemoteAddrValve` is defense-in-depth; firewall/network isolation should remain an independent layer.

Do not wildcard an entire internal network just for "easy deploys" if untrusted workloads share that network.

## 8. Why Are Management APIs Risky If Used from a Browser?

Tomcat Manager HTML and Text API follow different interaction models. Several state-changing Text API commands are invoked via HTTP GET, such as stop/reload/undeploy depending on the command. Therefore, the Text API **must not be treated as a safe browser page for logged-in users**.

Risk mitigation:

- Grant `manager-script` to automated clients, never sharing the identity with `manager-gui` accounts.
- Do not authenticate to the API in a personal browser and then browse untrusted sites with the same session/credentials.
- Protect endpoints via network allowlists and authentication, not URL "obscurity."
- Never paste state-changing admin URLs into emails, tickets, or public dashboards.
- If humans must approve deploys, have them approve in the CI/CD system rather than granting direct Manager access.

This is managing a control plane capable of executing server-side code, not a typical business REST API.

## 9. Core Manager Text API Commands

Example base URL:

```text
https://tomcat-admin.example.internal/manager/text
```

Common commands:

| Endpoint | Common Method | Purpose |
|---|---|---|
| `/list` | GET | Lists deployed Contexts and states |
| `/deploy?path=/orders` | PUT when uploading WAR | Deploys artifact from client into Tomcat |
| `/deploy?path=/orders&update=true` | PUT when uploading WAR | Replaces/updates existing deployment |
| `/deploy?path=/orders&war=file:/...` | GET | Instructs Tomcat to deploy a WAR on the **server's** filesystem |
| `/reload?path=/orders` | GET | Reinitializes a deployed Context |
| `/stop?path=/orders` | GET | Stops a Context |
| `/start?path=/orders` | GET | Restarts a stopped Context |
| `/undeploy?path=/orders` | GET | Removes deployment; may affect artifacts depending on deploy method |

Methods/parameters and supported details must be checked against **the Tomcat Manager documentation for the running version**, especially when using versioned/parallel deployments or Context descriptors.

**Deploy**, **reload**, and **redeploy** are not identical: reload restarts the same Context; upload/deploy update can replace the WAR, create a new classloader, and lose in-memory state. Do not call `reload` when you actually intend to deploy a new artifact without verifying the code source loaded.

## 10. Inspecting the Application List Before Deploying

GET `/list` helps identify running Contexts, while also requiring you to verify the right instance, Host, and URL:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  "https://tomcat-admin.example.internal/manager/text/list"
```

Responses typically begin with `OK -` on success, followed by Context status lines. A line can include path, state, session count, and display name. Do not rely on one exact output format as the sole check if deployments include versioned contexts or differing Tomcat versions.

In particular, multi-node systems require calling `/list` against **the exact node** just deployed to; hitting a randomly load-balanced hostname can return another node's state and mislead verification. Management endpoints should have explicit addresses or routes per target.

## 11. Supplying Credentials to `curl` Without Printing Passwords in Commands

A suitable pattern for Linux CI/CD runners is provisioning a **netrc file via a secret manager** with strict permissions:

```text
machine tomcat-admin.example.internal
  login deploy-robot
  password <secret-provided-at-runtime>
```

This file illustrates structure only; never create a file containing literal `<secret-provided-at-runtime>` for real deployments. Pipelines should mount/inject the file from a secret store and lock permissions, e.g., `0600` owned by the job user.

```bash
# Check permissions without printing secret contents to stdout.
stat -c '%a %U %n' /run/secrets/tomcat-manager.netrc

# Use the CI-provisioned file; do not pass password on CLI.
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  "https://tomcat-admin.example.internal/manager/text/list"
```

Notes:

- `--netrc-file` puts a path in process arguments, **not the secret value**; the file itself must still be protected from other users on the host.
- Do not enable `set -x`, `curl --verbose`, or dump full request headers in jobs holding credentials.
- `curl --user "name:password"` is convenient in labs, but values can leak via logs, process inspection, or CI tooling; avoid this in production.
- Do not pass passwords via unprotected environment variables if runners dump all variables in debug/error logs.
- After the job, remove secrets from workspaces and clean up temporary tokens/configs per system policy.

Passwords existing briefly in process memory during use are hard to avoid; the goal is minimizing exposure via persistent storage, logs, argv, artifacts, and unauthorized access.

## 12. Uploading a WAR to a New Context

Assumed scenario:

- Artifact on runner: `build/libs/orders.war`.
- Target Context: `/orders`.
- Manager endpoint reachable only from runners on the management network.
- Secret file injected by CI/CD.

Deploy command using HTTP PUT:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  --upload-file build/libs/orders.war \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/orders"
```

`curl --upload-file` selects PUT by default; **do not confuse** with `--data-binary @file`, which sends POST in standard `curl` usage and may not match the endpoint.

On success, Tomcat Manager reports `OK - ...`. If the Context already exists without `update` enabled per supported rules, Manager may return `FAIL - ...`. Inspect the response and decide whether an update is needed rather than automatically appending `update=true` to every call.

Never allow Context names or URLs to be concatenated directly from untrusted pull-request inputs: production bots must not permit arbitrary deployments to `/manager`, `/host-manager`, or critical security apps.

## 13. Updating a Deployed WAR: `update=true`

Example intentionally replacing the current `/orders` release:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  --upload-file build/libs/orders.war \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/orders&update=true"
```

The `update=true` parameter enables updating a matching deployment. This operation can affect active users:

- The old Context may be removed or restarted as the new artifact deploys.
- Servlets, Filters, Listeners, Webapp ClassLoader, and resources are recreated per lifecycle.
- In-memory `HttpSession` state **is not guaranteed** to survive unless Session Manager/persistence supports it.
- Long requests, WebSockets, async tasks, and background jobs may be interrupted.
- If the new WAR fails startup, you must roll back the artifact/config using a prepared procedure.

Avoid updating in place on a single Tomcat instance receiving all traffic when SLAs require zero downtime. Normally, drain traffic, deploy per node, verify readiness, and return the node to the pool.

## 14. Server-Local File Deploy vs. CI Upload

Another method instructs Manager to read a WAR already present on **the Tomcat host's** filesystem:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/orders&war=file:/srv/releases/orders.war"
```

Clear distinction:

- With `--upload-file`, the WAR lives on the **client/runner**; content is uploaded via HTTP PUT.
- With `war=file:/...`, the path points to a file on the **Tomcat server**; Manager must be able to read the file under the Tomcat process's permissions.
- File/URL parameters and how Tomcat handles artifact sources have distinct security requirements/constraints depending on the deployment method.

Do not treat the `war` parameter as a path pointing back to a remote runner. If the WAR sits outside `appBase` or uses a Context descriptor, confirm exact `docBase`, file permissions, and undeploy/cleanup policies beforehand.

## 15. Parallel Deployment and the `version` Parameter

Tomcat supports multiple versions of the same context path using WAR names with `##version`, for example:

```text
shop##20261128-01.war
shop##20261128-02.war
```

Depending on the Manager version, you can pass `version` to deploy/undeploy a specific version. Example uploading a new version artifact:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  --upload-file build/libs/shop.war \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/shop&version=20261128-02"
```

When parallel deployment is configured properly, requests carrying a valid session ID generally continue hitting the Context version holding that session, while new requests go to the latest version. This is **not** automatic session migration between versions or across two nodes.

Before removing an old version, monitor active sessions, long-running requests, background jobs, and rollback readiness. When using Manager, ensure endpoints and parameters target the exact version to avoid deleting the entire application by mistake.

## 16. Start, Stop, Reload, and Undeploy: Dangerous Administrative Rights

State commands can be invoked via the Text API:

```bash
# View list.
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  "https://tomcat-admin.example.internal/manager/text/list"

# Reload an existing Context.
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager.netrc \
  "https://tomcat-admin.example.internal/manager/text/reload?path=/orders"
```

Never place an `undeploy` command into an automated cron job without target validation and rollback: undeploy can delete the Context and Manager-managed artifacts. `stop` normally keeps the deployment so it can be `start`ed again, whereas `undeploy` removes the Context from the Host. `reload` reinitializes the same deployed app and does not guarantee picking up a new WAR.

With `manager-script`, bots can execute **many state-changing operations** beyond deploy. If a bot must only deploy a specific Context, standard Manager roles may not be granular enough to restrict by path; add a **deployment controller/gateway** or CI/CD policy to enforce Context, artifact, and operation allowlists.

## 17. Parsing `OK`/`FAIL` Responses and HTTP Status

The Tomcat Manager Text API typically returns a body starting with:

```text
OK - <message>
```

or:

```text
FAIL - <reason>
```

HTTP status is helpful, but **never treat a `curl` exit code of 0 as sufficient**. An endpoint can return HTTP 200 with a failure message inside the body; with the Manager Text API, always check the `OK -`/`FAIL -` prefix and verify runtime state afterward.

Defensive shell logic example:

```bash
set -euo pipefail

MANAGER="https://tomcat-admin.example.internal/manager/text"
NETRC="/run/secrets/tomcat-manager.netrc"
WAR="build/libs/orders.war"

result="$(curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  --upload-file "$WAR" \
  "$MANAGER/deploy?path=/orders&update=true")"

case "$result" in
  "OK - "*) printf 'Manager accepted deploy\n' ;;
  "FAIL - "*) printf 'Manager reported failure\n' >&2; exit 1 ;;
  *) printf 'Unexpected Manager response\n' >&2; exit 1 ;;
esac

# Next step: verify exact node, build ID, and health endpoint.
```

This illustrates a verification mechanism, **not a full production pipeline**. For multi-line output, parse the first line appropriately; avoid dumping raw failure bodies to logs if they may expose sensitive paths or operational info. Re-call `/list` and health endpoints to confirm the Context started cleanly.

## 18. Verifying Artifacts Before Sending via API

Manager accepts whatever WAR CI/CD provides, so it **does not replace testing and artifact provenance approval**. Before deploying, pipelines should verify:

1. The artifact was built from an approved commit/tag.
2. Unit/integration/security tests met required thresholds.
3. The WAR has an immutable version/build ID and checksum.
4. No `.env` files, credentials, private keys, or unauthorized debug endpoints are bundled.
5. Dependencies match target Java, Servlet API (`javax`/`jakarta`), and Tomcat versions.
6. JNDI, datasources, sessions, TLS, and runtime permissions are ready.
7. No database migration or message format breaks older versions during rolling updates.
8. The artifact was scanned per policy and is traceable to its build source.

Example hash check on a CI runner:

```bash
sha256sum build/libs/orders.war
```

Checksums detect artifact tampering, but if the hash file comes from the same untrusted source, **it does not prove supply-chain integrity on its own**. Use artifact signing/attestation where organizational verification infrastructure supports it.

## 19. Standard CI/CD Workflow for Multiple Tomcat Instances

```mermaid
flowchart TD
    A[Build WAR] --> B[Test / Scan / Checksum]
    B --> C[Approve production deployment]
    C --> D[Get scoped Manager credential]
    D --> E[Drain Tomcat node A]
    E --> F[PUT WAR to Manager node A]
    F --> G{Manager OK and readiness/build ID valid?}
    G -->|No| X[Rollback / keep node out of traffic]
    G -->|Yes| H[Return node A to pool]
    H --> I[Continue to nodes B, C ...]
    I --> J[Observe + release secret]
```

A safe pipeline can use these stages:

- **Prepare:** validate artifact, enforce branch/tag policies, confirm target environment.
- **Authorize:** production approval under dual control where required.
- **Stage:** temporarily remove node from load balancer, wait for in-flight requests to drain.
- **Deploy:** call the **exact node's** Manager text API with the prepared artifact.
- **Verify:** check `OK -` body, `/list`, health/readiness, build ID, and smoke tests.
- **Promote:** return the node to the pool once checks pass.
- **Observe:** monitor latency, error rate, sessions, CPU, and dependencies.
- **Rollback:** if thresholds breach, redeploy the previous artifact or shift traffic back to the old pool as appropriate.

When accessing management hostnames through a load balancer, ensure deploy requests hit the intended node. Avoid a single Manager URL routing randomly across nodes during a sequential rollout.

## 20. Concurrency Handling and Idempotency

Two pipelines running concurrently against the same Context can cause a race condition: job A deploys build 21, job B deploys build 22, then job A triggers a reload or overwrites the live version. The Text API does not provide an end-to-end transaction spanning CI/CD, database migrations, and load balancers.

Controls:

- Lock by `environment + Tomcat cluster + context path` in the CD system.
- Use an immutable release identifier per WAR; never upload an unchecksummed `latest.war`.
- Enforce sequential promotion policies and reject older builds overwriting newer ones outside approved rollbacks.
- Read pre/post state and compare actual build IDs rather than relying on timestamps.
- Store deployment records and audit events separately from logs that handle credentials.
- Before retrying after a timeout, **check current state**: the server may have completed the deploy even though the client lost the response.

Do not treat admin PUT/GET retries as completely idempotent regarding sessions, active requests, or updated artifacts. A blind retry can trigger a second redeploy and unnecessary downtime.

## 21. Secret Lifecycle Management

Manager credentials must be treated as secrets capable of code execution in the target environment:

- **Create:** use strong random passwords or centralized auth compatible with the Realm; never use default/guessable passwords.
- **Store:** keep in a secret manager or dedicated CI/CD credential store; encrypt at rest and restrict retrieval.
- **Provision:** inject only into jobs/runners authorized to deploy to the specific target.
- **Use:** never place secrets on command lines/URLs or in debug logs; verify endpoint TLS.
- **Expire:** use short TTL credentials if supported; schedule rotation for long-lived passwords.
- **Revoke:** immediately disable identities if a runner is compromised or a credential leaks.
- **Audit:** record which person/job used the credential, when, target, and action; never log the secret itself.
- **Clean up:** delete temporary files; forbid caching secrets in artifacts, caches, Docker layers, or shared workspaces.

Tomcat Manager uses configured HTTP auth/Realms; **not every Manager setup natively understands OAuth tokens or short-lived passwords**. If short-lived workload identities are required, place a controlled compatible gateway in front that holds Manager credentials rather than assuming Tomcat parses CI JWTs natively.

## 22. Zero-Downtime Rotation and Revocation Plan

To rotate a Manager password in a multi-node setup:

1. Check the active Realm and how credential updates take effect (immediately, via reload, or requiring restart).
2. Create a new deploy identity or credential per supported policy.
3. Grant least privilege and test `/list`/deploy in staging first.
4. Update the pipeline's secret reference without writing secret values into source code.
5. Test the new credential in production with a safe read-only call during an authorized window.
6. Switch deployment jobs to the new credential.
7. Revoke the old credential after confirming no valid jobs still depend on it.
8. Verify audit logs and update incident runbooks.

If the Realm design does not allow two active credentials on one account simultaneously, use **two separate robot accounts** during cutover instead of changing the sole account's password mid-flight during a running job.

Never use sharing one password across all nodes as an excuse to skip rotation. Each cluster or environment should maintain clear secret and revocation boundaries.

## 23. HTTPS, Proxies, and the `Authorization` Trust Zone

Possible management topologies:

```text
CI runner --HTTPS--> Management proxy --HTTPS backend--> Tomcat Manager
```

Or, when proxy and Tomcat share a host:

```text
CI runner --HTTPS--> Nginx (loopback HTTP) --> Tomcat Manager
```

In both cases, know **where TLS terminates**, where `Authorization` can be read, logging policies, and backend network boundaries. If Nginx passes `Authorization` to Tomcat, ensure access logs do not dump full headers or credential-bearing requests.

Server certificates must be verified by the CI runner. Proxies must block public traffic to Manager and prevent arbitrary Host/route headers from reaching the control plane. If client certificates/mTLS are used at the gateway, that identity **does not automatically equate to a Manager role** unless verified mapping/authorization is implemented.

Do not trust `X-Forwarded-User` or similar headers as an admin identity merely because the proxy can add them; enforce a strict trust contract and strip forged client headers.

## 24. Auditing, Monitoring, and Alerting

No audit log is sufficient if it only records "Manager deploy returned 200." Recommended fields:

| Category | Appropriate Data Examples |
|---|---|
| Identity | CI job ID, service account, approver |
| Artifact | WAR name, build ID, commit, checksum |
| Target | Cluster, Tomcat instance, Host, Context path |
| Action | Deploy/update/reload/stop/undeploy and version |
| Time | Start time, finish time, elapsed time |
| Result | HTTP status, OK/FAIL prefix, readiness, build check |
| Operational health | Error rate, p95 latency, session impact |
| Security | Authentication failure, access denied, source network, suspicious management requests |

Never put passwords, `Authorization`, `JSESSIONID`, or private keys into logs. Store enough detail to trace changes without turning observability systems into a credential vault.

Worthwhile alerts: repeated 401/403 responses on `/manager/*`, Manager access from outside allowlists, undeploy/stop commands outside deployment windows, repeated deploy failures, and build ID drift across nodes.

## 25. Common Errors and Remediation

| Symptom | Possible Cause | What to Check |
|---|---|---|
| HTTP 401 Unauthorized | Missing or invalid Basic credentials, Realm cannot authenticate | Identity, secret reference, Realm, TLS |
| HTTP 403 Forbidden | Auth succeeded but lacks proper role or blocked by Valve/network policy | `manager-script`, `RemoteAddrValve`, gateway policy |
| HTTP 404 on `/manager/text/list` | Manager not deployed, different context path, bad proxy route | Manager app, Host, and route |
| Manager returns `FAIL - ...` | Wrong path, bad artifact, Context exists, insufficient file perms, or deploy failure | Response, Tomcat Catalina/Host logs |
| `curl` exit code 0 yet pipeline broken | Checked HTTP status only without parsing body or readiness | `OK/FAIL`, health/build ID |
| WAR upload succeeds yet app fails | Servlet/Filter/Listener startup error, JNDI, classloader, config | Tomcat logs and health endpoint |
| SSL certificate verify error | Wrong cert/CA/SAN, rogue proxy, or missing trust | Public cert, hostname, truststore |
| Deployed to wrong instance | Manager hostname behind non-pinned LB | Node ID, Manager target, deploy logs |
| Sessions lost after update | Context redeploy and non-persistent Session Manager | Session persistence, rollout/drain |
| Manager reachable outside VPN | Proxy/backend exposed or wrong IP allowlist | Firewall, `RemoteAddrValve`, ingress |
| Bot holds excess privileges | Combined `manager-gui`/`manager-script`/`manager-jmx` roles | Least privilege rules |
| Secret appeared in CI log | Debug/xtrace or CLI password | Log masking, netrc file, secret injection |
| Retry overwrote newer deploy | Missing concurrency lock and build ID check | Pipeline locking, release state |

**Never** fix 401/403 errors by granting all roles or opening allowlists to the Internet. Pinpoint the exact cause across network, authentication, authorization, or filesystem layers.

## 26. Staging Lab: Safe Deployment and Verification

Goal: perform a repeatable administrative deployment with authentication/verification and zero credential leaks.

1. Create an isolated staging Tomcat with Manager reachable only over VPN or loopback; never use production accounts.
2. Create `deploy-robot` with **`manager-script` only**, assigned a staging-specific credential.
3. Configure an allowlist admitting only the lab runner/laptop; verify requests from other sources are denied.
4. Store the secret in a netrc file mounted by CI with permissions scoped strictly to the job user; never commit the file.
5. Call `/manager/text/list` and verify an `OK -` response.
6. Build a sample WAR exposing a `/health` endpoint and build ID.
7. Upload the WAR via PUT `/deploy?path=/sample`; inspect Manager's response body.
8. Re-call `/list` and the health endpoint; verify build ID.
9. Create a new WAR version and intentionally use `update=true`; observe lifecycle logs and session impact.
10. Test connections with no credentials, bad credentials, and a `manager-status`-only account to confirm deploy is denied.
11. Record an audit entry: action, timestamp, target, artifact checksum, job ID, and result **without passwords**.
12. Delete the temporary secret file, remove the lab app, and revoke staging credentials per runbook.

Never test undeploy/redeploy on applications you do not own, never send lab credentials to public hosts, and never capture screenshots showing `Authorization` headers or session tokens.

## 27. Production Checklist Before Enabling the Manager API

- Manager is genuinely required; otherwise omit it from the Tomcat runtime.
- Admin endpoints are not exposed to the public Internet; placed behind VPN/private network/gateway.
- HTTPS is enabled with client certificate verification; backend hops are appropriately secured.
- Dedicated CI/CD accounts, never shared with human users or across environments.
- Bots hold only `manager-script`; GUI/JMX/Host Manager use separate identities if needed.
- Realm/`CredentialHandler` stores credentials per policy; plaintext files are not assumed safe.
- Passwords/secrets live in a secret manager, temporary netrc files, or equivalent restricted injection mechanism.
- No secrets appear in URLs, command args, Docker layers, logs, artifacts, or debug traces.
- `RemoteAddrValve`/gateway/NetworkPolicy restricts exact sources; proxy trust is verified.
- Deploy paths are constrained to allowed Contexts/artifacts via policy/pipelines.
- Artifacts carry checksums, build IDs, tests, dependency scans, and clear provenance.
- Pipelines parse `OK -`/`FAIL -` and verify health/build ID after deploy.
- Locks prevent concurrent updates to the same Context; retries check state first.
- Plans exist for traffic draining, rollback, and session protection during redeploy.
- Logs/audits capture identity, time, version, node, and action without leaking tokens.
- Rotation/revocation procedures and alerts for abnormal Manager access are in place.
- Tested 401/403, target node, bad URLs, broken artifacts, and startup failures in staging.

## 28. Self-Check Questions

1. How does the Tomcat Manager Text API differ from a WAR application's REST endpoints?
2. Why can a deploy bot be dangerous even if restricted to a single management URL?
3. Distinguish `manager-script`, `manager-gui`, and `manager-jmx`.
4. Why should the same account not be used for both GUI and Text API?
5. Does HTTP Basic Authentication encrypt passwords? What is the role of TLS?
6. Why can running `curl --user "user:password"` in CI leak information?
7. How does `--netrc-file` reduce secret exposure? How must the file still be protected?
8. What misunderstandings can `RemoteAddrValve` cause when Tomcat sits behind a reverse proxy?
9. What is the difference between uploading a WAR via PUT vs. `war=file:/...`?
10. How can `update=true` impact the Servlet lifecycle, classloader, and sessions?
11. Why is checking only HTTP 200 or exit code 0 insufficient to declare deployment success?
12. When is Manager's `version` parameter needed in parallel deployment?
13. If a deploy request times out, why should you not immediately retry without checking the build ID?
14. What drain, verification, and rollback steps should a multi-node deployment workflow include?
15. When production Manager credentials are suspected compromised, what must you revoke and investigate?

## 29. Conclusion

The Tomcat Manager Text API is a useful tool for deploying and managing Java web applications over HTTP, especially in CI/CD pipelines. However, the `manager-script` privilege can modify WARs and Context lifecycles and must be treated as a **sensitive administrative privilege**. A secure design requires least privilege, separating GUI/API accounts, isolating Manager on private networks, verifying TLS, provisioning credentials from secret managers, restricting deployment targets, verifying `OK/FAIL` plus health/build IDs, and auditing without exposing credentials. Combined with artifact controls, multi-node rollouts, rollback, and rotation, administrative APIs enable Tomcat automation **without trading away production security boundaries**.