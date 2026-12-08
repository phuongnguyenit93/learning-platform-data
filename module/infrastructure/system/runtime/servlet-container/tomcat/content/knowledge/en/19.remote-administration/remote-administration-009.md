# Managing Access Permissions in CI/CD Pipelines

A CI/CD pipeline deploying a Java web application onto Apache Tomcat needs the ability to push new artifacts to the server, verify application status, and occasionally roll back. To do this, the pipeline may use the **Tomcat Manager Text API**, an SSH deployment account, or an internal deployment agent. All of these mechanisms carry **sensitive administrative privileges**: an actor able to deploy an uncontrolled WAR can run Java code inside the Tomcat process with the OS privileges of the Tomcat service account.

Managing pipeline access permissions is not as simple as storing a username/password in CI variables. You must control **who can trigger the job**, **which code is allowed to run before secrets are provisioned**, **which artifacts are approved**, **what the admin account can do**, **which network paths are open**, and **how to audit, revoke, and roll back** during an incident.

This lesson belongs to the **Remote Administration** chapter of the Apache Tomcat operations module. It focuses on CI/CD for WAR applications: classifying Tomcat Manager and Host Manager roles, least-privilege models, network restrictions and secret protection, release workflow design, Manager Text API call examples, verification checks, change management, and hands-on testing.

> **Core Principle:** Tomcat deployment permission equals code-execution capability. Grant it only to trusted release pipelines for the duration and scope genuinely required; isolate it from jobs executing untrusted pull-request code. Never place the Manager API on the public Internet just because a pipeline deploys remotely.

## 1. Tomcat Management Surfaces in a Pipeline

Several mechanisms can control Tomcat remotely, with differing privileges and risks.

| Mechanism | Typical Use | Resulting Privilege | Notes |
|---|---|---|---|
| **Manager Text API** | Deploy/redeploy WARs, start/stop/reload Contexts, inspect status | Can execute arbitrary WAR code inside Tomcat JVM | Requires `manager-script`; highly sensitive privilege |
| Manager HTML | Browser-based interaction | Deploy and control applications | `manager-gui`, intended for interactive human operators |
| Manager JMX Proxy | Access MBeans over HTTP | Deep server manipulation, near root-like within Tomcat | `manager-jmx`; never grant to ordinary deploy jobs |
| Host Manager | Add/remove/start/stop virtual hosts | Host-wide impact | `admin-script`/`admin-gui`; unneeded for routine WAR deploys |
| Remote JMX/RMI | Monitoring or MBean operations | Potentially very broad depending on MBeans | Separate monitoring from admin; protect TLS/auth/network |
| SSH/SFTP or deploy agent | Copy artifacts, trigger rollouts | Depends on account commands and file permissions | Use restricted accounts/forced commands/agents |
| Filesystem `webapps` | Drop WARs for Host auto-deploy | Affects Contexts on the Host | Grant write access only where deploy automation needs it |

**AJP is not a CI/CD management interface**. AJP serves reverse proxy/Servlet container integration; never expose AJP externally just to automate deployments.

### 1.1. Access Control Model

~~~mermaid
flowchart TD
    A["Developer / Pull request"] --> B["CI: lint, test, build"]
    B --> C["Immutable artifact + digest"]
    C --> D["Trusted artifact repository"]
    D --> E{"Protected release + approval?"}
    E -->|No| F["Never provision production credentials"]
    E -->|Yes| G["Trusted deploy job"]
    G --> H["Secret broker / CI secret store"]
    G --> I["Private management network"]
    H --> I
    I --> J["Tomcat Manager API or deploy agent"]
    J --> K["Tomcat Context"]
    K --> L["Readiness / smoke test / observe"]
    L --> M["Promote further or roll back"]
~~~

Crucially, build stages may process code from many sources, yet **the job holding production deployment credentials** must sit behind an independent trust boundary and never execute arbitrary scripts from unapproved pull requests.

## 2. Why Is WAR Deployment Permission Especially High Privilege?

A WAR contains Servlets, Filters, Listeners, libraries, and initialization code. Once a WAR is deployed, Tomcat can load its classes and run initialization logic from that artifact.

If an attacker obtains credentials with WAR deployment rights, they can attempt to:

- Deploy an application containing unapproved code.
- Read files readable by the Tomcat OS user, including configs or secrets of other Contexts if OS permissions are unisolated.
- Call internal services using the server's network permissions.
- Modify, stop, or replace other web applications on the same Host if the interface allows.
- Tamper with logs, requests/responses, or sessions within the active execution scope.

That is why `manager-script` is not a default "write only one WAR file" permission. If Pipeline A must deploy `/orders` without touching `/billing`, enforce controls outside Manager's default RBAC—such as a deployment broker checking allowlists, separate Hosts/instances, or an agent accepting only approved artifacts for a single app.

### 2.1. Blast Radius Depends on the OS Account and Architecture

If Tomcat runs as root or can read secrets from multiple systems, leaked deployment credentials cause far greater damage. Combine controls:

- Run Tomcat under a least-privilege service account.
- Never allow the service account to modify `$CATALINA_HOME`, security configs, or secret stores.
- Isolate applications of differing trust levels onto separate instances/containers.
- Restrict network egress, secret mounts, and filesystem permissions.
- Never share a single pipeline service account across all environments.

## 3. Tomcat Manager and Host Manager Roles

Tomcat Manager 10.1 distinguishes these roles:

| Role | Permitted Access | Grant to CI Deploy? |
|---|---|---|
| `manager-status` | View server status page | Only for genuine status tasks; monitoring usually uses separate paths |
| `manager-gui` | Interactive HTML interface | **No**, reserved for browser operators |
| `manager-script` | Script-oriented text interface including app management commands | **Yes**, if using Manager Text API; strictly limit network/secrets |
| `manager-jmx` | JMX proxy and server status | **No** for WAR deploys; overly broad privilege |

Host Manager uses different roles:

- `admin-gui`: administer virtual hosts via HTML.
- `admin-script`: administer virtual hosts via text API.

A pipeline deploying WARs onto an existing Host **does not need** `admin-script` or `admin-gui`. An account holding every `manager-*` and `admin-*` role is dangerously over-privileged.

### 3.1. Do Not Combine GUI and Script/JMX Roles on One Account

Tomcat Manager HTML includes CSRF protection, whereas the Text API and JMX proxy lack the same protection. Tomcat documentation recommends **not combining `manager-gui` with `manager-script` or `manager-jmx` on the same account**.

Use separate identities:

- `ops-ui-prod`: operators using the GUI over the management network.
- `ci-deploy-prod`: machine account dedicated to the Text API.
- Monitoring: use an appropriate read-only mechanism rather than borrowing deploy credentials to poll `/manager/text/list` if lower-privilege monitoring works.

### 3.2. Separate "Inspect Status" from "Mutate State"

Reading an application's health endpoint does not require `manager-script`. If a step only verifies `/health/ready` responds cleanly, granting Tomcat admin credentials is unnecessary.

Map every pipeline step to its minimum required permission rather than reusing one admin account everywhere.

## 4. Environment Identity and Privilege Matrix

A minimal separation model:

| Subject | Allowed To | Prohibited From |
|---|---|---|
| Developer on feature branch | Commit code, run tests, read non-sensitive logs | Deploying to production, reading production secrets |
| CI build job | Build, test, scan, produce artifacts and manifests | Logging into production Manager |
| Release coordinator | Approve releases per policy | Extracting secrets directly from secret manager without ops role |
| CI staging deploy identity | Deploy to staging, run smoke tests | Deploying to production, altering host config |
| CI production deploy identity | Execute approved rollout workflows only | Deploying out-of-scope apps, using GUI/JMX, modifying Hosts |
| Tomcat service account | Run applications, read granted resources | OS administration or reading unrelated secrets |
| Emergency operator | Perform audited break-glass actions | Using emergency access for routine daily work |
| Monitoring agent | Read required metrics/status | Undeploying, restarting, editing Contexts |

**These are practical privilege goals**, not capabilities enforced natively by Tomcat Manager's default roles. Manager's `manager-script` holds Host-wide rights; restricting to a single Context requires architectural controls and independent verification.

### 4.1. Never Share Credentials Across Environments

Never reuse the same username/password or token across dev, staging, and production. If staging is compromised, staging credentials must never unlock production access.

Isolate all of the following:

- CI environments and secret namespaces.
- Runners and network segments.
- Artifact promotion policies.
- Tomcat accounts/Realms or deployment agent identities.
- Audit logs and approval histories.

## 5. Trust Boundaries: Pull Requests vs. Releases

A classic CI/CD risk: pull-request test jobs receive access to production secrets. Attackers do not need write access to the main workflow if they can make a PR job run untrusted code/dependencies/scripts while secrets are accessible.

### 5.1. Build Jobs Should Not Hold Deployment Secrets

On untrusted branches:

- Run compilation, unit tests, static analysis, and scans.
- Use test-only secrets with minimal rights, or zero secrets.
- Never mount production keys/tokens.
- Never attach network routes to production Manager.
- Never allow jobs to self-modify protected-branch CI security configurations.
- For fork contributors, enforce appropriate CI isolation policies.

Do not rely solely on CI "masked" variables: malicious scripts can exfiltrate secrets to external endpoints or transform output to evade log redaction.

### 5.2. Release Jobs Run Only Trusted Content

A production deploy job should:

1. Run strictly from a protected ref/tag/commit satisfying release rules.
2. Require approval per environment policy.
3. Use workflow definitions from a controlled source, never executing shell scripts carried inside untrusted artifacts.
4. Fetch artifacts from an authorized repository, verifying version/digest/signature.
5. Retrieve deployment credentials only after validation passes.
6. Connect exclusively to allowlisted management endpoints.
7. Emit audit records and revoke short-lived leases immediately upon completion.

Avoid rebuilding the WAR from mutable source inside the privileged deploy job. Always **promote the exact immutable artifact already tested**.

## 6. Managing Pipeline Credentials

Three distinct credential categories exist:

- **CI platform credentials:** rights to read repositories, artifacts, environments, and trigger jobs.
- **Tomcat/deployment endpoint credentials:** Manager Text API username/password, mTLS client certs, or deploy agent identities.
- **Runtime application credentials:** JDBC passwords, token signing keys, OAuth secrets; pipelines should not freely expose or alter these during WAR deploys.

Each category requires separate protection and scoping.

### 6.1. Secret Storage

Prefer a secret manager or access-controlled secret store:

- Secrets encrypted at rest.
- Readable only by approved jobs/environments.
- Audited access showing which job/condition retrieved each secret.
- Secrets never printed to consoles, logs, test reports, artifacts, or debug traces.
- Runners retain no secrets after job completion.
- Rotation and revocation mechanisms ready when needed.
- Where available, use CI identity federation/OIDC to obtain short-lived credentials from a broker instead of storing long-lived static cloud keys.

Tomcat Manager Text API typically authenticates username/password via a Realm. Simply because CI uses OIDC to fetch a vault secret **does not mean Tomcat Manager natively understands OIDC**. When Basic auth remains in use, manage passwords through a broker or build an intermediate protected management gateway.

### 6.2. Short-Lived Credentials and Time Limits

With built-in Manager, Realm passwords may be long-lived; reduce risk via rotation, private networks, per-environment accounts, limited connection windows, approvals, and alert logs.

If using a deployment broker accepting short-lived identities, the broker can hold/fetch backend secrets and permit deploy actions strictly per policy. The broker must actually verify:

- Job identity and environment.
- Signed/approved artifact digest.
- Authorized Context path.
- Permitted command.
- Expiration and usage count.
- Tomcat's response/outcome.

Do not assume a broker is safe just because it wraps the API; a broker becomes a high-value concentration of privilege unless protected by its own authorization, auditing, and hardening.

### 6.3. Avoid Credentials in Process Arguments

Not recommended:

~~~bash
# DO NOT USE in CI: password may leak in process lists/logs.
curl -u "deploy-user:REAL_PASSWORD" \
  "https://tomcat-mgmt.example.internal/manager/text/list"
~~~

Many runners echo commands in debug traces; passwords can enter process command lines or shell history. Replace with a tightly permissioned secret file provisioned by CI, or a secret broker/credential helper passing credentials safely.

## 7. Dedicated Account Configuration for the Manager Text API

If Tomcat uses `UserDatabaseRealm` with `tomcat-users.xml`, create a user holding only `manager-script`.

**Illustrative fragment in user database file, not real credentials:**

~~~xml
<role rolename="manager-script"/>
<user username="ci-deploy-staging"
      password="VERIFIER_GENERATED_FOR_THE_CONFIGURED_REALM"
      roles="manager-script"/>
~~~

Items to verify:

1. Dedicated automation username; never reuse personal accounts.
2. Holds `manager-script` only; never combine with `manager-gui`, `manager-jmx`, or `admin-script`.
3. To store PBKDF2/bcrypt verifiers, the Realm must configure a matching `CredentialHandler` and password format. **Putting a hash string in the password field alone does not enable hash verification.**
4. User database files and backups are readable only by authorized accounts.
5. Never commit real credential files to Git or bundle them in WARs.
6. Production deploy accounts are completely distinct from staging.

In larger organizations, Realms may back onto LDAP/JDBC/IdP or credential management systems. Apply equivalent policies rather than necessarily using `tomcat-users.xml`.

### 7.1. A Manager Role Does Not Scope by App

`manager-script` permits calling the Manager text API across the Host. Manager does not natively provide a built-in permission meaning "deploy `/orders` only."

When multiple teams share a Host:

- Isolate sensitive application groups onto separate Hosts/instances.
- Use a deployment gateway/agent enforcing strict allowlists on Context, artifact, and action.
- Separate filesystem permissions and secrets per application.
- Avoid sharing runners and Manager credentials across teams without extra infrastructure isolation.

## 8. Network Restrictions for Tomcat Manager

Even a strong password is insufficient if the Manager API faces the Internet.

Layered defenses:

1. Never route `/manager` or `/host-manager` through public reverse proxies.
2. Allow access only from VPN, management networks, or approved runner egress.
3. Enforce infrastructure firewalls/security groups/network policies.
4. Apply an address-restricting Valve on the Manager Context.
5. Enforce HTTPS with certificate verification; optionally add mTLS on internal ingress where supported.
6. Enable proper authentication/authorization in Manager.
7. Monitor access attempts from off-allowlist addresses.

### 8.1. `RemoteCIDRValve` on Tomcat 10.1

Tomcat supports `RemoteCIDRValve` to validate IP addresses against CIDRs. Example **fragment** of a Manager Context descriptor:

~~~xml
<Context>
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="10.24.8.0/24,127.0.0.1,::1"
           usePeerAddress="true" />
</Context>
~~~

Addresses are examples and must be replaced with trusted runner/gateway subnets. `usePeerAddress=true` inspects the actual TCP peer rather than trusting `X-Forwarded-For`, preventing spoofing if infrastructure is misconfigured.

**If Tomcat sits behind a reverse proxy**, the peer Tomcat sees may be the proxy rather than the runner. In that case:

- The proxy's firewall/ingress must filter runners or identities.
- Trust forwarded headers only from controlled proxies.
- Check `RemoteIpValve` if present and ensure proper Valve ordering.
- Never whitelist the entire proxy and mistake that for end-user restriction.
- Test IPv4, IPv6, and direct Connector bypass paths.

### 8.2. Why Choose `RemoteCIDRValve`?

`RemoteAddrValve` uses regexes, and in current Tomcat 10.1 documentation it is marked deprecated for removal in Tomcat 12. `RemoteCIDRValve` is cleaner for IP/subnet lists.

CIDR allowlists do not replace credentials: a compromised runner can still connect from an allowed IP.

### 8.3. Separate Connector for Administration

To expose Manager solely on an internal interface, plan Hosts, Connectors, and routing accurately. `Connector address="127.0.0.1"` helps only when a dedicated internal listener serves management traffic. **Never add loopback binding to a Connector serving public apps expecting customer traffic to stay unaffected.**

## 9. HTTPS, mTLS, and Certificate Verification

CI calls the Manager Text API typically over HTTPS with Basic authentication. Basic auth **does not encrypt passwords**—it Base64-encodes them; TLS provides transport confidentiality.

Checklist:

- Use `https://` URLs exclusively for management endpoints over networks.
- Verify CA trust, hostname, and certificate expiration.
- Never use `curl -k`/`--insecure` to bypass TLS validation in production.
- Secure proxy–Tomcat or gateway–Tomcat segments properly.
- Restrict client certificates/keys when using mTLS.
- Ensure certificate rotation does not hang jobs or silently fall back to HTTP.
- Never log `Authorization` headers.

If Manager is reached solely via a secured internal SSH tunnel, evaluate that design end to end. Never assume all internal HTTP traffic is automatically safe.

## 10. Artifact Trust: Deploy Only Approved WARs

If a pipeline authenticates cleanly to Manager yet uploads the wrong or tampered WAR, the privilege is still compromised.

A release record should capture:

| Element | Purpose |
|---|---|
| Application name and Context path | Prevent deploying the wrong app |
| Version/release ID | Identify the change |
| Git commit/ref | Trace source code |
| Build ID and toolchain | Trace how the artifact was produced |
| SHA-256 digest | Verify file integrity |
| SBOM and scan report | Track dependencies/security posture |
| Signature/attestation if used | Verify build provenance |
| Approval and approver | Establish accountability |
| Target environment/cluster | Prevent using credentials against wrong target |
| Rollback artifact | Restore previous version |

### 10.1. Promote Rather Than Rebuild

A reliable flow:

~~~mermaid
flowchart LR
    A["Protected commit"] --> B["Build/test/scan"]
    B --> C["WAR + SHA-256 + provenance"]
    C --> D["Artifact repository"]
    D --> E["Deploy staging"]
    E --> F["Smoke/acceptance tests"]
    F --> G["Production approval"]
    G --> H["Promote exact tested WAR"]
    H --> I["Production Manager/Agent"]
~~~

Never rebuild a fresh WAR from the same branch inside the production job assuming identical contents. Hashes, dependencies, and build environments may have shifted.

### 10.2. Verify Artifact Provenance

- Download from an access-controlled repository with checksums.
- Prevent untrusted pull-request artifacts from being promoted.
- Pin critical dependencies and build plugins per policy.
- Never execute arbitrary scripts embedded inside artifacts from privileged deploy jobs.
- If signed, verify both the signature and signer identity—not just that a signature file exists.
- Reject any artifact lacking a release record or failing digest checks.

## 11. Controlled Manager Text API Call Example

The Tomcat Manager Text API supports WAR deployment via HTTP PUT. Illustrative endpoint:

~~~text
PUT https://tomcat-mgmt.example.internal/manager/text/deploy?path=/orders&update=true

Request body: approved binary WAR data
Authentication: account holding manager-script role
~~~

This command can replace an existing Context; `update=true` may undeploy the running version before deploying the new one. Plan maintenance/rolling deployments and rollbacks rather than running casually on a sole traffic-serving node.

### 11.1. Provisioning Credentials via a Managed File

With `curl`, `--netrc-file` reads username/password from a file provisioned at runtime by a secret store/CI runner.

**Format example only, containing no real secrets:**

~~~text
machine tomcat-mgmt.example.internal
login ci-deploy-prod
password REPLACE_WITH_SECRET_AT_RUNTIME
~~~

Never commit `.netrc` files to repositories, print them to logs, or package them inside WARs. Runners must create temporary files with minimal permissions (`0600` on Linux), clean up on completion, keep them out of caches/artifacts, and protect transport from the secret manager.

### 11.2. Bash Example for a Trusted Deploy Job

Example running on an isolated Linux runner, strictly post-approval and for digest-verified artifacts:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Variables supplied from CI release record / secret store.
: "$WAR_FILE"
: "$TOMCAT_MANAGER_NETRC"
: "$EXPECTED_SHA256"

# WAR_FILE was downloaded from a trusted repository.
actual_sha256="$(sha256sum "$WAR_FILE" | awk '{print $1}')"

if [ "$actual_sha256" != "$EXPECTED_SHA256" ]; then
    echo "Artifact digest mismatch; deployment blocked" >&2
    exit 1
fi

# Never enable set -x; never pass passwords via -u or CLI args.
response="$(curl \
    --silent --show-error --fail-with-body \
    --netrc-file "$TOMCAT_MANAGER_NETRC" \
    --upload-file "$WAR_FILE" \
    'https://tomcat-mgmt.example.internal/manager/text/deploy?path=/orders&update=true')" || {
    echo "Manager request failed; inspect protected logs" >&2
    exit 1
}

# Manager Text API responses begin with OK - or FAIL -.
case "$response" in
    "OK - "*)
        echo "Manager accepted WAR deployment"
        ;;
    *)
        echo "Manager did not confirm deployment success" >&2
        exit 1
        ;;
esac

# Health/readiness and smoke tests are mandatory after this step.
~~~

Explanation:

- `--upload-file` makes curl use HTTP PUT, matching remote WAR deploy expectations.
- `--fail-with-body` requires a relatively recent curl version; check your runner's version. Older environments can use `--fail`, ensuring both HTTP status and response body are handled per policy.
- `--netrc-file` avoids exposing passwords in URLs, shell history, or `-u` flags.
- `sha256sum` checks the artifact against the immutable release digest.
- `set -euo pipefail` reduces common shell errors but does not replace a security review.
- Avoid logging raw Manager responses if they expose sensitive paths or app names.
- The script **does not invoke a separate `undeploy`** before deploy; update/rollback decisions belong to rollout policy.

**Important:** Manager returning "OK" means the administrative command was accepted and processed at the API level, **not that all business functionality works**. Run smoke tests, readiness checks, metrics, and log reviews.

### 11.3. Never Auto-Retry Deploys Blindly

If a request times out after the server already received and deployed the WAR, the client cannot tell the final state. Retrying `update=true` immediately can cause extra downtime or another undeploy/redeploy cycle.

Proper workflow:

1. Check the request outcome if recorded.
2. Inspect the live Context/release ID.
3. Verify checksum/version on the node.
4. Retry only under designed idempotency/orchestration rules.
5. Escalate to an accountable owner when state is ambiguous.

## 12. Separating Build, Verify, and Deploy Jobs

Never combine every stage into one job holding production credentials from start to finish.

### 12.1. Tiered Job Model

| Job | Input | Secrets Used | Privileges |
|---|---|---|---|
| Build | Trusted/PR source | None or test-only secrets | Read source, write build artifact |
| Unit/integration test | Code and test env | Test secrets | No production access |
| Scan & attest | Immutable artifact | Signing/attestation identity per policy | No deploy rights |
| Staging deploy | Accepted artifact | Staging deploy credential | Staging only |
| Production approval | Release record | No Manager secret needed | Approval and audit rights |
| Production deploy | Signed/verified WAR, target env | Production deploy credential | Administer approved target |
| Post-deploy verify | Release ID, health endpoint | Read-only if needed | Cannot modify app |
| Rollback | Verified prior artifact | Scoped deployment credential | Exact target per runbook |

### 12.2. Pseudo-Pipeline Model

~~~yaml
# LOGICAL DIAGRAM - not directly executable YAML
jobs:
  build-and-test:
    source: approved-ref
    production-secrets: none
    output: immutable-war-and-sbom

  scan-and-sign:
    needs: build-and-test
    output: sha256-and-provenance

  deploy-staging:
    needs: scan-and-sign
    identity: staging-deployer
    network: private-staging
    checks: smoke-and-readiness

  approval:
    needs: deploy-staging
    policy: protected-environment-and-reviewers

  deploy-production:
    needs: approval
    identity: production-deployer
    input: same-approved-war
    network: private-management
    output: release-audit-record
~~~

Each CI platform has its own syntax and permission model. When translating this pseudo-pipeline to GitHub Actions, GitLab CI, Jenkins, or other platforms, enforce real platform security controls rather than simply naming a job "approval."

## 13. Controlling Who Can Modify the Pipeline

Anyone able to edit the deploy workflow can change targets, print secrets, skip scans, or fetch different artifacts. Therefore, **CI configuration edit rights** are effectively part of production access.

Controls:

- Branch protection and code review on workflow/pipeline configs.
- Separate reviewers for deployment/security policy changes.
- Restrict permissions of CI plugins, runner controllers, and webhook triggers.
- Pin third-party actions/plugins per policy; never auto-run uncontrolled updates.
- Govern environment variables, runner tags, secret groups, and protected environments.
- Audit changes to pipeline configs, roles, and secret policies.
- Enforce separation of duties where needed: the change author cannot self-approve production rollouts.

### 13.1. Workflow Injection

Values like commit messages, branch names, or pull request titles are untrusted inputs. Interpolating them directly into shell commands inside privileged jobs enables command injection.

Avoid:

~~~text
Shell script in privileged job:
execute("deploy --message=" + untrusted_commit_title)
~~~

Instead, pass structured arguments via APIs, escape properly, and validate against allowlists when values select targets. Never pass PR metadata into shell commands running with Manager secrets.

## 14. Runner Security and Network Identity

### 14.1. Ephemeral Runners

Prefer isolated, ephemeral runners for sensitive jobs:

- Boot clean environments from verified images.
- Never share workspaces/caches between untrusted tests and production deploys.
- Never persist secrets in disk layers or caches after jobs finish.
- Restrict runner access to host/Docker sockets.
- Never attach production network routes to general build jobs.
- Log runner identity, release ID, and access timestamps.
- Run under non-root/non-Administrator OS accounts unless strictly required.

A compromised self-hosted runner can steal credentials from subsequent jobs even when CI secret masking works flawlessly.

### 14.2. Egress Allowlist

Deploy jobs should need access only to:

- Artifact repository.
- Secret broker.
- Tomcat management endpoint/agent.
- Health/check endpoints.
- Audit/monitoring services per policy.

Block arbitrary Internet egress whenever architecture permits. Egress controls limit secret exfiltration if malicious code executes.

## 15. Separating Deployments from Server Config and Virtual Host Management

A standard application release pipeline **does not need** to modify:

- `server.xml`, Connectors, TLS keystores.
- `conf/tomcat-users.xml`.
- Realms/`CredentialHandler`s and security Valves.
- Virtual hosts or network routes.
- Server Java runtime flags and truststores.
- The Host Manager application.

Those changes belong to an **infrastructure/configuration pipeline** with its own approvals, permissions, and rollback mechanisms.

### 15.1. Do Not Grant Host Manager Rights to WAR Deploy Jobs

`admin-script` manages virtual hosts via the Host Manager Text API. That privilege exceeds deploying a Context. Grant it only when a workflow legitimately manages Hosts and has separate approval.

### 15.2. Scoping Deployment Paths to One Application

If compliance requires a job to deploy only `/orders`:

- Dedicate a Host/instance solely to `orders` or matching trust scope.
- Or place a deployment broker that reads release policies, verifies WAR digests, validates Context paths, and issues only allowed Manager commands.
- Or use a deployment agent with forced commands/allowlists and filesystem write permissions limited to the exact target.
- Verify by attempting `/manager/text/undeploy?path=/other-app` via **controlled tests or policy unit tests**—never test by breaking other apps in production.

If using Manager directly with `manager-script`, **never claim the account is scoped by Context path** when no enforcement actually exists.

## 16. Deployment via SSH or Deploy Agent: When Appropriate?

Some organizations prefer not to enable the Manager application. Alternatives include:

- SSH/SFTP to a dedicated staging directory, then invoking a restricted deploy helper.
- A deployment agent running on a private network receiving signed artifacts.
- IaC/orchestrator (container image rollouts) when Tomcat is containerized.

### 16.1. SSH Keys Are Not "Safe by Default"

If CI holds an SSH key for a root account or unrestricted shell, compromise impact can exceed Manager.

Controls:

- Dedicated `deploy` account.
- No direct root login.
- Forced command or deploy helper validating artifacts/targets.
- Chroot/container/sandbox where appropriate.
- Write only to a staging directory followed by atomic placement into the target `appBase`.
- SSH host key verification; never skip host identity checks.
- Key rotation/revocation, access logs, and network restrictions.
- Never share SSH keys across dev/staging/production.

### 16.2. Never Copy a Partial WAR into an `autoDeploy` `appBase`

If `autoDeploy` watches `webapps`, copying a WAR directly while upload is still in progress can trigger deployment of a truncated file.

Use a safe promote protocol:

1. Upload to a staging directory not watched by the Host.
2. Verify checksum, signature, and file permissions.
3. Move into the deploy target via an operation designed to avoid half-written WAR states, such as atomic rename where supported by the filesystem.
4. Verify Context startup, health checks, and logs.
5. On rollback, restore the exact previously verified artifact.

Never edit exploded deployment directories directly when the WAR is the release source of truth.

## 17. Protecting Potentially Destructive Management Commands

Administrative actions like `undeploy`, `stop`, or virtual host changes demand extra care. A misconfigured pipeline can take services offline even without an attacker.

### 17.1. Action Matrix

| Action | Risk | Control |
|---|---|---|
| List/status | Internal info exposure | Read-only identity and private network |
| Deploy new WAR | Runs new code, wrong version | Artifact approval, digest, and smoke tests |
| Deploy `update=true` | Replaces live version, potential downtime | Rolling strategy and rollback |
| Reload Context | Disrupts sessions/in-flight requests | Use only when suitable; consider draining |
| Stop Context | Stops serving requests | Approval/runbook; avoid out-of-scope automation |
| Undeploy | Removes Context and WAR depending on mode | Rollback procedure and artifact backups |
| Host Manager add/remove | Affects virtual hosts | Separate privilege; keep out of deploy jobs |
| Arbitrary JMX management | Deep server manipulation | Never grant `manager-jmx` unless mandatory |

### 17.2. Do Not Rely Solely on Environment Names

A `PRODUCTION` string in CI does not guarantee the target URL belongs to the real production cluster. Verify hostnames, certificates, inventory, project/cluster IDs, and allowlists. Every deploy command must record its exact target in the release record.

## 18. Pre- and Post-Deployment Checks

### 18.1. Pre-Deployment Gate

Block rollout if:

- Artifact SHA-256 or signature mismatches.
- Branch/tag is unprotected.
- Valid approval is missing.
- Runner is not in the trusted group.
- Target environment/Context path falls outside allowlist.
- Secrets were not provisioned from a trusted source.
- TLS certificate or Manager auth fails.
- Staging tests or vulnerability policies did not pass.
- No verified working rollback exists.
- An incident/maintenance freeze is active per policy.

### 18.2. Post-Deployment Gate

After Manager reports success:

1. Verify the Context exists and is in the expected state.
2. Call the application's actual health/readiness endpoint.
3. Run business smoke tests with test data.
4. Inspect application/Catalina logs and 4xx/5xx/latency metrics.
5. Confirm the running application version/release ID.
6. Monitor session behavior, connection pools, and dependencies.
7. Return the node to live traffic only after passing all gates.
8. On failure: halt rollout and trigger rollback per runbook.

**Tomcat running does not mean the application is ready.** A WAR can deploy cleanly yet fail business APIs due to JNDI, database, or migration errors.

## 19. Auditing and Monitoring CI/CD Access

A deployment audit record should include:

~~~text
timestamp_utc: 2026-11-28T14:00:00Z
pipeline_run_id: release-2048
identity: ci-deploy-prod
environment: production
application: orders
context_path: /orders
artifact_version: 2.4.0
artifact_sha256: <digest-redacted-for-example>
approval_id: change-1234
target_node: tomcat-prod-01
command_category: deploy
result: success
health_check: passed
~~~

This is illustrative data. Never put passwords, `Authorization`, `JSESSIONID` cookies, private keys, or secrets into audit records.

### 19.1. What to Monitor?

- Successful/failed Manager logins from unfamiliar IPs.
- New roles/accounts added in the Realm.
- Deploy jobs running off-hours or without approvals.
- `manager-script` credentials used from unexpected runners.
- Anomalous `undeploy`, `stop`, or Host Manager/JMX commands.
- Artifact deployments lacking approved signatures or digests.
- Repeated consecutive deployments deviating from release plans.
- `webapps` or `conf` modifications outside CI.
- Anomalies in TLS, firewalls, `RemoteCIDRValve`, or forwarded headers.
- Changes to CI runner images, plugins, permissions, or self-hosted runner registrations.

### 19.2. Correlating Multiple Log Sources

Manager logs, access logs, pipeline audits, secret manager audits, artifact repositories, and OS logs may live across separate systems. Use correlation IDs/release IDs to tie them together.

Configure appropriate retention and read controls; centralized logs must never hold raw credentials. CI log masking does not protect Tomcat or reverse proxy logs if they record sensitive headers directly.

## 20. Rotation, Revocation, and Break-Glass

### 20.1. Credential Rotation

For Manager passwords:

1. Create a new credential in the managed identity/Realm store.
2. Update the CI secret store versioned entry.
3. Test connectivity and jobs in staging/controlled production.
4. Revoke the old credential.
5. Verify the old credential no longer authenticates.
6. Confirm no remaining jobs depend on the old account.
7. Record the audit trail.

For mTLS certs, SSH keys, or token brokers, follow equivalent principles using each mechanism's rotation flow.

### 20.2. Suspected Compromised Deploy Secret

Do not stop at "deleting a log line":

1. Pause privileged deploy jobs.
2. Revoke or disable the credential.
3. Restrict network routes to Manager.
4. Inspect access logs, pipeline runs, release artifacts, and Context changes.
5. Check for unauthorized WARs or filesystem/config modifications.
6. Rotate runtime secrets that could have been read by unauthorized deployed code.
7. Redeploy from trusted artifacts onto clean environments if necessary.
8. Restore release pipelines with new credentials and approvals.
9. Preserve evidence, build a timeline, and add regression controls.

### 20.3. Break-Glass

Emergency break-glass accounts must stay separate from daily CI accounts, have an accountable owner, require MFA or vault approval if supported, use short validity windows, and be logged and reviewed after every use.

Never expose break-glass credentials in general build job environment variables.

## 21. Real-World Scenario: Compromised Pipeline

Suppose CI stores `TOMCAT_MANAGER_PASSWORD` at repository scope accessible to all pull requests. A contributor edits a test script to print transformed credentials or call an external HTTP endpoint. When the pipeline runs, the credential leaks; the attacker uses `manager-script` to deploy a rogue WAR.

Attack path:

~~~mermaid
flowchart TD
    A["Untrusted pull request"] --> B["Job holding production secret"]
    B --> C["Arbitrary code reads secret"]
    C --> D["manager-script credential leaked"]
    D --> E["Connects to Manager over network"]
    E --> F["Deploys malicious WAR"]
    F --> G["Code runs as Tomcat service account"]
~~~

Chain-breaking controls:

| Point | Blocking Control |
|---|---|
| PR → CI | Never grant production secrets to PR jobs |
| CI → deploy secret | Provision only to protected release jobs post-approval |
| Credential → Manager | Private network, `RemoteCIDRValve`, TLS, separate accounts |
| Manager → arbitrary WAR | Deployment broker/agent validating Context and signed artifacts; or instance isolation |
| WAR → OS | Least-privilege Tomcat service account; isolated secrets and filesystems |
| Activity → detection | Auditing and alerts on anomalous artifacts/commands |

If Manager still lets the deploy account upload arbitrary WARs freely, CI controls remain vital yet do not create per-Context restrictions inside Tomcat on their own.

## 22. Lab: Simulating a Secure WAR Deployment Pipeline

Goal: build an end-to-end test workflow from build to deploy on Tomcat 10.1, verifying permissions and artifact checks. **Perform strictly in a lab/staging environment you manage.**

### Step 1. Preparation

- Tomcat 10.1 and a supported JDK.
- Test-only `orders-demo.war` webapp.
- Manager Text API installed and restricted solely to the lab runner.
- Account `ci-deploy-lab` holding `manager-script` only.
- Secure management HTTPS endpoint/tunnel and test runner.
- Runtime secret file for `curl --netrc-file`.
- A second account holding `manager-status` only for negative permission testing.

### Step 2. Create Identities

Configure `tomcat-users.xml`/Realm per your environment contract. Ensure passwords use proper verifiers if using `CredentialHandler`. Never put real passwords in repositories.

### Step 3. Test Network Allowlist

Configure `RemoteCIDRValve` on the Manager Context allowing only the lab runner and loopback. Test from a non-allowlisted machine to confirm denial. Ensure tests do not accidentally lock operators out of legitimate admin paths.

### Step 4. Build and Verify Artifact

Compute SHA-256 of `orders-demo.war`, store it in a test release manifest, and verify it against the file downloaded by the runner. Changing a single byte in the WAR must fail the deploy job before calling Manager.

### Step 5. Run Role-Scoped Deploy

Call `PUT /manager/text/deploy?path=/orders-demo&update=true` using the lab `manager-script` account.

Verify:

- Manager response begins with `OK -` on success.
- Context appears and its readiness endpoint passes.
- Artifact version matches.
- Secrets never appear in console output, logs, or CI artifacts.

### Step 6. Negative Tests

In the lab environment:

- `manager-status` account cannot deploy WARs.
- Requests from off-allowlist IPs are blocked.
- Tampered artifact checksums are rejected before upload.
- Unapproved jobs cannot retrieve deployment credentials.
- Simulated PR build jobs cannot view production secrets.
- Invalid TLS certificates cause client failure instead of using `--insecure`.
- Revoked credentials no longer work.

Never test `undeploy` against other apps in production. For brokers enforcing per-Context policies, test authorization with simulated tests or a lab hosting dummy apps.

### Step 7. Test Rollback

Deploy a new test build, simulate a failing smoke test, and restore the prior artifact using its saved digest per runbook. Confirm rollback does not automatically undo database migrations or changed session state; those require dedicated plans.

### Step 8. Record Test Matrix

| Test Case | Expectation | Recorded Result |
|---|---|---|
| Protected release approval | Unapproved job blocked | PASS/FAIL |
| Artifact digest | Tampered file rejected | PASS/FAIL |
| Secret isolation | Build/PR jobs cannot read secret | PASS/FAIL |
| `manager-script` account | Deploys right WAR in lab | PASS/FAIL |
| `manager-status` account | Cannot deploy | PASS/FAIL |
| `RemoteCIDRValve` | Blocks untrusted sources | PASS/FAIL |
| TLS verification | Rejects invalid certs | PASS/FAIL |
| Manager response | Checks `OK -`/`FAIL -` | PASS/FAIL |
| Health/readiness | Verified post-deploy | PASS/FAIL |
| Rollback | Restores exact old WAR | PASS/FAIL |
| Audit | Records identity, release, target, outcome | PASS/FAIL |

## 23. Production Checklist

### Identity and Permissions

- [ ] Build jobs have no production deploy rights.
- [ ] Production deploys run from protected releases with approval.
- [ ] Credentials are never shared across dev, staging, and production.
- [ ] CI accounts hold only `manager-script` when using the Text API.
- [ ] `manager-gui` is never combined with `manager-script`/`manager-jmx` on one account.
- [ ] `admin-script`/`admin-gui` are not granted unless managing virtual hosts.
- [ ] Per-Context least privilege is not claimed unless actually enforced; compensating controls exist if needed.
- [ ] Workflow modifiers and rollout approvers are controlled separately.

### Secrets, Runners, and Network

- [ ] Secrets live in a vault/CI secret store, never in Git/WARs/logs.
- [ ] Passwords are never passed on command lines or in URLs.
- [ ] Privileged runners are isolated and purge secrets post-job.
- [ ] Manager is reachable only via management networks; never public.
- [ ] `RemoteCIDRValve`/firewalls allowlist exact active runners/proxies.
- [ ] HTTPS and certificate verification are always enabled; `curl -k` is never used.
- [ ] Rotation, revocation, and credential-compromise runbooks exist.
- [ ] Tomcat OS account runs with least privilege.

### Releases and Verification

- [ ] Immutable artifacts carry digests and provenance.
- [ ] The exact tested artifact is promoted to production.
- [ ] Context paths and target Hosts are validated against policy.
- [ ] Manager responses are parsed rather than trusting HTTP 200 alone.
- [ ] Readiness/smoke tests and post-deploy observability are in place.
- [ ] Rolling deployment and rollback plans exist.
- [ ] Stop/undeploy/JMX/Host Manager actions stay out of deploy jobs unless needed.
- [ ] Audits capture identity, artifact, approval, target, timestamp, and outcome.
- [ ] Credentials and sessions are never logged across pipelines, Tomcat, or proxies.

## 24. Learning Outcomes

After this lesson, learners should be able to:

1. Explain why WAR deployment rights equal code execution inside Tomcat.
2. Distinguish `manager-status`, `manager-gui`, `manager-script`, `manager-jmx`, and Host Manager roles.
3. Design per-environment permissions separating build/test from privileged releases.
4. Manage CI secrets via brokers or secret stores, keeping credentials off command lines.
5. Restrict Manager with private networks, HTTPS, and `RemoteCIDRValve`.
6. Identify Manager's default RBAC limits and options for per-Context enforcement.
7. Build a WAR deployment flow featuring digests, approvals, artifact promotion, and smoke tests.
8. Parse Manager Text API responses and avoid non-idempotent retries.
9. Establish auditing, rotation, break-glass controls, and credential-compromise response.
10. Run negative tests for permissions, networks, artifacts, and rollbacks prior to production rollout.

A secure Tomcat management pipeline has **clear identities, least privilege matching actual enforcement scope, verified artifacts, just-in-time secret provisioning, isolated management networks, and auditable/reversible changes**. A green deploy job is not enough; you must prove the job cannot be triggered or misused outside policy.

## References

- [Apache Tomcat 10.1 — Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): `manager-*` roles, Manager Text API, and remote WAR deployment.
- [Apache Tomcat 10.1 — Host Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/host-manager-howto.html): `admin-*` roles and virtual host management.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): `RemoteCIDRValve`, `RemoteAddrValve`, and `RemoteIpValve`.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): runtime hardening, admin apps, and access permissions.
- [Apache Tomcat 10.1 — Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): `appBase`, `autoDeploy`, and deployment strategies.
- [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html): least privilege, pipeline trust, secrets, and runner security.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage, provisioning, rotation, and revocation.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/Projects/ssdf): artifact provenance, build/release controls, and release governance.