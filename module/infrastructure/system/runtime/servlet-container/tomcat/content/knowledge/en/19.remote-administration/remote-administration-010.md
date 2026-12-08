# Auditing Administrative Actions and Responding to Compromised Accounts

Apache Tomcat can be administered remotely via the Manager app, Host Manager, JMX interfaces, CI/CD tools, SSH channels, or organization-deployed management ports. These channels are invaluable for checking JVM state, deploying WARs, reloading applications, or managing virtual hosts. Yet administrative rights also form a broad attack surface: anyone obtaining a `manager-script` password, `admin-script` privilege, or JMX connection details can disrupt service, deploy unapproved code, or alter configurations affecting multiple applications.

Two separate questions must be answered: **Who performed what action, when, and on which instance and artifact?** and **What must be done immediately when administrative credentials are suspected compromised?** Access logs record HTTP requests and outcomes only up to a point; a `200` or `401` entry does not prove a business action or system change actually succeeded. Reliable auditing requires correlating requests, identities, configuration diffs, SCM/CI events, OS/IdP logs, and post-deployment verification. During an incident, you must simultaneously halt further abuse and preserve evidence to establish blast radius.

This lesson belongs to the **Remote Administration** chapter of the Apache Tomcat module, focusing on Tomcat 11 and production operational practices: role separation, shrinking the admin surface, gathering audit evidence, spotting compromise indicators, revoking access, rotating secrets, investigating, recovering, and exercising runbooks. Examples use fictional hostnames and accounts; never use them as real credentials.

## 1. Administrative Channels to Inventory

Before designing logging and incident response, identify **every pathway capable of altering Tomcat state**, not just `/manager/html`.

| Channel | Typical Actions | Required Trail | Risk |
|---|---|---|---|
| Manager HTML: `/manager/html` | View apps, deploy/undeploy/reload/start/stop | Proxy/access logs, deploy events, release, account | Can replace application code |
| Manager text: `/manager/text/*` | Automated deploy, reload, view sessions/serverinfo | HTTP method/path/status, CI job, artifact hash, role | Suited for automation; highly sensitive |
| Manager JMX proxy: `/manager/jmxproxy/*` | Access MBeans over HTTP | Access logs, gateway audits, MBean operations | Very broad internal control |
| Host Manager HTML/text: `/host-manager/*` | Add/remove/start/stop virtual hosts; persist | Proxy logs, Host changes, saved configuration | Can impact multiple Contexts |
| Remote JMX/RMI | Read/write MBeans, invoke operations | Network/JMX gateway, OS/JVM logs, audited changes | High power; failed-auth logs may be sparse |
| CI/CD, Ant/Maven/Gradle deploy tools | Push WARs to Manager or `appBase` | Pipeline run, approver, checksum, deploy result | Machine secrets easily leaked in CI |
| SSH/RDP, service manager | Edit `server.xml`, restart Tomcat, swap keystores | Bastion/PAM, OS audit, Git/config management | Can bypass management URLs |
| Config/secret stores, container orchestrator | Modify images, mounts, secrets, or environment | Control plane audit, secret access logs, rollout events | Changes system without touching Manager |

Be clear that **Tomcat administration** differs from admin roles inside business applications. An account holding Spring Security's `ROLE_ADMIN` inside a WAR does not automatically hold Tomcat's `manager-script` role, and vice versa. Never share credentials or merge these two authorization domains without formal approval.

### Blast Radius of Compromised Credentials

- `manager-status`: geared toward viewing Server Status, yet can still leak operational metadata.
- `manager-gui`: accesses Manager's HTML UI to perform administrative operations.
- `manager-script`: accesses the automation text interface and Server Status.
- `manager-jmx`: accesses JMX proxy via Manager and Server Status; treat as especially sensitive.
- `admin-gui`/`admin-script`: administers virtual hosts through Host Manager.
- Remote JMX `readwrite`, SSH service accounts, or CI deploy credentials: outside Manager's role system yet carry equal or greater impact.

**Blast radius** depends on actual permissions, Realm placement, Host/Context scope, filesystem rights, and network reachability. A read-only status account differs from a WAR-deploying account; nevertheless, even observation privileges can expose JVM parameters and configs that help attackers escalate.

## 2. Administrative Roles in Manager and Host Manager

According to Tomcat 11's Manager App documentation, the four Manager roles are:

| Role | Scope |
|---|---|
| `manager-gui` | Manager HTML interface |
| `manager-status` | Server Status page |
| `manager-script` | Tool-oriented Text API and Server Status |
| `manager-jmx` | JMX Proxy Servlet and Server Status |

Host Manager uses:

| Role | Scope |
|---|---|
| `admin-gui` | Host Manager HTML interface |
| `admin-script` | Host Manager Text API |

Never grant the full suite of roles "for operational convenience." Separate human UI-only accounts, service script accounts, monitoring status accounts, and break-glass accounts governed by temporary elevation procedures.

### Critical CSRF Distinction

Manager HTML provides CSRF defenses, whereas Tomcat emphasizes that **the text interface and JMX proxy do not share the same CSRF protections**. Accordingly:

- Never combine `manager-gui` with `manager-script`/`manager-jmx` on the same user without dedicated justification and controls.
- Automation accounts must not be used routinely in operator browsers.
- After accessing `manager-script` or `manager-jmx` from a browser, close all browser windows per Tomcat guidance; better yet, avoid browser access entirely.
- Never assume HTTP GET means "read-only": several Manager text commands mutate state via GET requests.

Host Manager is also sensitive. Never grant `admin-script` to standard WAR deploy automation merely because it calls `/manager/text`.

### Sources of Authentication Data

Roles may reside in `UserDatabaseRealm`/`MemoryUserDatabase` via `conf/tomcat-users.xml`, JDBC `DataSourceRealm`, or LDAP/`JNDIRealm`. Consequently, password rotations must happen **at the effective identity source**. Editing `tomcat-users.xml` has no effect if Manager authenticates against a different Realm; user-store changes may require reload/restart or take effect dynamically depending on implementation and configuration.

Tomcat does not grant `manager-gui` to users in the default Realm automatically. If Manager/Host Manager are unneeded, shrink the attack surface by omitting them or blocking proxy/network access; never leave provisioned yet unused admin accounts lying around.

## 3. Network Boundaries Before Logging

A thoroughly logged management URL **is not safe when exposed to the public Internet**. Prioritize preventive controls:

1. Allow access only via VPN, bastion, private network, or equivalent management network.
2. Enforce source allowlists via firewalls/security groups or proxies; optionally add `RemoteCIDRValve` on the Context.
3. Enforce HTTPS/TLS on HTTP channels; never transmit BASIC credentials in cleartext.
4. Use trusted identity stores, strong passwords, secret managers, and gateway/IdP MFA where architecture supports.
5. Block direct Internet access to Connectors that could bypass reverse proxy policies.
6. Separate human and machine roles/credentials; prefer short-lived tokens/secrets or orchestrator workload identities where supported.
7. Remove unused management apps/channels; periodically review all entry points.

Example restricting Manager to loopback in Manager's own Context descriptor:

~~~xml
<Context privileged="true">
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="127.0.0.0/8,::1/128" />
</Context>
~~~

This is a reference example from Tomcat documentation. Do not apply verbatim if legitimate access arrives through a reverse proxy on another internal IP; verify exact peer IPs, topology, and `RemoteIpValve` settings. `RemoteCIDRValve` is supplementary and does not replace firewalls. Test both IPv4/IPv6 and proxy address translation.

With `RemoteIpValve`, trusted proxies must **strip and reset** headers such as `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host`. If applications blindly trust client-sent headers, attackers can spoof source IPs or tamper with redirects/logins. In deployments binding strictly to TCP peers, `RemoteCIDRValve` offers `usePeerAddress` to evaluate the direct connection address.

## 4. What Makes an Audit Event Sufficient?

An access log line stating "client X called `/manager/text/deploy` and server returned 200" cannot verify whether the right artifact actually deployed. An ideal audit record includes:

| Field | Example | Purpose |
|---|---|---|
| `timestamp_utc` | `2026-11-28T06:10:15.123Z` | Multi-node correlation; NTP synchronized |
| `actor_id` | `svc-release-prod` | Real identity, not just IP |
| `auth_source` | `realm-ldap`, `idp`, `ci-oidc` | Which system authenticated the actor |
| `source_ip` / `proxy_peer` | IP verified by trusted layer | Source traffic analysis |
| `request_id` / `change_id` | `change-20261128-042` | Joins proxy, gateway, CI, Tomcat |
| `node_id` / `host` | `tomcat-prod-03` | Affected instance |
| `channel` | `manager-text`, `jmx-rmi` | Management surface used |
| `action` | `deploy`, `undeploy`, `reload`, `host-persist` | Meaningful operation |
| `target` | `/shop`, `localhost`, or MBean object name | Impact scope |
| `artifact_version` / `sha256` | Version + WAR SHA-256 | Verifies deployed payload |
| `decision` / `result` | `allowed`, `denied`, `failed`, `verified` | Separates intent from outcome |
| `approval_ref` | Change ticket ID | Confirms procedural compliance |

This is an **organizationally recommended audit schema**, not a single format auto-generated by Tomcat. Collect and normalize across sources, clearly marking which fields are directly observed versus inferred via correlation.

Example record at a deployment gateway or CI:

~~~json
{
  "timestamp_utc": "2026-11-28T06:10:15.123Z",
  "actor_id": "svc-release-prod",
  "channel": "manager-text",
  "action": "deploy",
  "target": "/shop",
  "node_id": "tomcat-prod-03",
  "artifact_version": "shop-2026.11.28",
  "artifact_sha256": "<approved-sha256>",
  "change_id": "change-20261128-042",
  "decision": "allowed",
  "result": "verified"
}
~~~

**Never record** passwords, bearer tokens, `JSESSIONID` cookies, `Authorization` contents, private keys, JMX credentials, or secret values in audit logs. IPs, usernames, and identifiers may still count as personal data; apply suitable access and retention policies.

### Human Identities vs. Pipeline Identities

If every admin shares a single `tomcat-admin` account, logs cannot tell who acted. If all deploys run under `svc-release-prod`, join events via `pipeline_run`, `initiator`, `approver`, and `change_id` to preserve accountability.

Never put usernames in query parameters just to get them logged, because clients can spoof them and query strings copy across many systems. Identities must originate from a trusted authentication source or protected/signed CI/IdP audits.

## 5. Four Log Layers to Correlate

~~~mermaid
flowchart LR
    A["Administrator or CI"] --> B["SSO / VPN / Proxy"]
    B --> C["Tomcat Manager/Host Manager"]
    C --> D["WAR / Context / MBean"]
    A -.-> E["IdP + CI audit"]
    B -.-> F["Proxy access/security logs"]
    C -.-> G["Tomcat AccessLogValve + JULI"]
    D -.-> H["Deploy logs + checksums + OS audit"]
    E --> I["Centralized audit & SIEM"]
    F --> I
    G --> I
    H --> I
~~~

**Layer 1 — Identity and access gateway:** SSO logins, MFA, VPN, bastion, role edits, account locks, trusted source addresses. This often identifies the specific human behind a service credential.

**Layer 2 — Proxy and network:** method, path, response status, source peer, request ID, TLS metadata, and deny events. Proxies must recognize `/manager/*`, `/host-manager/*`, and HTTP JMX gateway endpoints.

**Layer 3 — Tomcat:** `AccessLogValve`, Catalina/JULI, deploy logs, and Realm/Authenticator logs when configured. Access logs capture URI, status, and remote user, yet by default cannot confirm exact modified objects or MBean operations.

**Layer 4 — Deployment/host/JVM:** pipelines, source control, registry checksums, edits to `server.xml`/`tomcat-users.xml`/Context XML, new WAR files, service restarts, JMX gateways, OS audits, and container orchestrator events.

Do not store logs solely on the Tomcat machine where the Tomcat process itself could wipe them. Ship logs in near real time to a privilege-separated collector/central store with retention, integrity controls, and missing-feed alerts. If a host is compromised, local logs can be altered or deleted.

## 6. `AccessLogValve` for Management Paths

Tomcat's `AccessLogValve` logs requests according to `pattern`. A useful forensic record captures timestamp, IP, method, **query-free path**, status, authenticated user, and a proxy-validated request ID.

Example `Valve` at `Host` level (snippet in `server.xml`):

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="admin_access."
       suffix=".log"
       rotatable="true"
       pattern="%a %t %m %U %s %D %u %{X-Request-ID}i" />
~~~

Placed at Host level, this logs **every request** on that Host, not only Manager. Choose placement (Host/Context/Engine), distinct filenames when running multiple access loggers, and appropriate capacity/retention. Placing the Valve inside Manager's or Host Manager's own Context narrows scope but may miss requests blocked before reaching the Context; combine with proxy/Host access logs.

Token meanings:

| Token | Content |
|---|---|
| `%a` | Remote IP seen by Tomcat; may be the proxy |
| `%t` | Request timestamp in Common Log Format |
| `%m` | HTTP method |
| `%U` | Request URL path, excluding query string |
| `%s` | HTTP response status |
| `%D` | Processing duration in microseconds |
| `%u` | Authenticated remote username if present; otherwise `-` |
| `%{X-Request-ID}i` | Value of `X-Request-ID` request header if supplied by proxy |

Behind a reverse proxy, `%a` can reflect the proxy IP or the client address resolved by `RemoteIpValve`; check `requestAttributesEnabled` and Valve/proxy order. `X-Request-ID` headers can also be forged by clients unless overwritten by the proxy: **never blindly treat header-supplied request IDs or IPs as proof of identity**.

### Why Avoid Logging Manager Query Strings?

`%r` records the full request line and `%q` records the query string. Several Manager text commands pass `path`, `war`, `config`, or other parameters in the query. Logging raw queries can inadvertently write sensitive paths, identifiers, or app/proxy tokens into logs.

Therefore:

- Prefer `%m` + `%U` in general access logs.
- Emit **selective, allowlisted audit records** at the CI/deployment gateway to capture target context/artifact/version.
- Never capture `Authorization`, Cookies, bodies, or full headers.
- If queries are needed for investigations, allowlist safe parameters and redact secrets **before storage**, never relying on manual cleanup afterward.

Note: `%u` may stay empty when authentication occurs at a proxy/IdP instead of a Tomcat Realm. In that case, join against trusted IdP/gateway logs rather than trusting arbitrary client `X-User` headers.

## 7. Distinguishing "Request Received" from "Operation Succeeded"

Never infer from HTTP 200 at `/manager/text/deploy` that a WAR deployed cleanly. The Manager text API returns `OK` or `FAIL` messages inside the response body. Reliable auditing verifies **post-conditions**:

- CI confirms Manager's response and parses the message properly.
- Context path/version in the live app list matches the rollout plan.
- Released WAR SHA-256 matches the deployed artifact.
- Application health, logs, and exposed release ID check out.
- Timestamps, node, approver, and change ticket align.

Critical actions requiring distinct audit evidence:

| Action | Post-Operation Evidence |
|---|---|
| Deploy/Update WAR | Artifact hash/version, Context path, health, and logs |
| Undeploy | Context gone; who approved and whether backups exist |
| Reload/Start/Stop | Context state, startup errors, session impact |
| Expire sessions | Session scope, reason, and approved decision |
| Add/Remove/Start/Stop Host | Host list, config, and availability |
| Host Manager `persist` | Diff of `server.xml`/Host config and snapshots |
| JMX `set`/`invoke` | `ObjectName`, operation/attribute, before/after, and gateway logs |
| User/role or secret edit | Realm/IdP source, revision, actor, and effective verification |
| Restart JVM/service | Host PID, startup arguments, config checksum |

Never confuse **intent auditing (command issued)** with **outcome auditing (state observed)**. Commands sometimes return errors after partially mutating state; conversely, commands can succeed and then be undone by Context crashes or orchestration replacements.

## 8. Auditing JMX/RMI and Host Manager

Tomcat can expose JVM internals over JMX. Official security guidance warns that remote JMX often grants broad control, `readonly`/`readwrite` granularity is coarse, and **many JRE JMX agents fail to log failed auth attempts thoroughly or lock out accounts**. Consequently, Catalina access logs alone cannot prove JMX was untouched.

Controls:

- Keep remote JMX disabled unless needed; co-located same-UID monitoring can use local connections.
- For remote JMX, bind internally with firewall allowlists, TLS, authentication, and dedicated credentials.
- Control RMI registry/connector ports per topology (JMX does not use just one port unless RMI ports are pinned).
- Never enable `jmxremote.authenticate=false` or `jmxremote.ssl=false` on untrusted production networks; minimal Tomcat doc examples are not production hardening.
- Restrict JMX password/access files solely to the service user; separate `readonly` monitors from `readwrite` operators.
- Log at gateways/bastions/networks and OS/JVM where feasible; consider audited JMX proxies while remembering they remain high-privilege surfaces.

Host Manager uses `admin-gui`/`admin-script` and manages virtual hosts via list/add/remove/start/stop/persist. `persist` can write Host state to config files so it survives restarts. If `admin-script` is compromised, checking only for new WARs is insufficient: inspect added/removed Hosts and persisted configurations as well.

**Never put `admin-script` or `manager-jmx` in credentials shared across environments.** Sharing secrets across dev/staging/prod turns a minor leak into a production breach path.

## 9. Indicators of Compromised Admin Accounts

No single log entry proves "credentials were stolen." Combine multiple signals, weigh confidence, and cross-check change windows before jumping to conclusions.

### Group A — Identity-Layer Indicators

- Unusual bursts of auth failures for an admin account.
- Successful logins from unapproved IPs/ASNs/geographies or devices.
- Logins outside on-call hours, or impossible travel between two locations.
- CI service accounts appearing in human browsers, personal VPN logins, or outside pipelines.
- Activity from expired or previously revoked accounts.
- Unapproved MFA changes, password resets, role grants, or new device registrations.
- Secrets appearing in repositories, pipeline logs, tickets, chat, or build artifacts.

Note: VPNs, NAT, proxies, and mobile networks can shift IPs normally. Never lock an account solely on one new IP without checking history, MFA, session, and trust context. Conversely, a "familiar" IP does not guarantee safety if an admin laptop or VPN credential was compromised.

### Group B — Tomcat and Application Deployment Indicators

- Calls to `/manager/text/deploy`, `/undeploy`, `/reload`, `/stop`, or `/host-manager/text/*` outside release windows.
- New WARs, JSPs, JARs, Context XMLs, or Hosts mismatching release manifests.
- `tomcat-users.xml` or Realm configs altered outside configuration management.
- `manager-script`, `manager-jmx`, or `admin-script` granted to unfamiliar accounts.
- `server.xml` showing altered Connectors/Realms/Valves, or out-of-band Host Manager `persist`.
- Unexpected container restarts; unfamiliar JVM flags or JMX listeners absent from baseline.
- Access logs showing probing of multiple admin endpoints, transitioning from 401/403 to 200 or 302; inspect context to tell real success.
- Gaps in centralized logs or audit forwarding stopping right when deployments changed.

### Group C — CI/CD, OS, and JMX Indicators

- Deploy pipelines running without valid commits/approvals, or jobs running with revoked secret versions.
- Node artifact hashes differing from CI-published hashes; out-of-pipeline deployments.
- Files in `webapps` or `conf` written by processes other than approved deployers.
- Unexpected SSH/RDP sessions using service accounts or break-glass accounts.
- Network flows showing new connections to JMX/RMI or Manager from off-allowlist sources.
- MBean operations/writes, restarts, or config edits lacking change tickets.

With remote JMX, zero logged auth failures **does not prove** no brute-force attempts occurred. Tomcat warns that JMX access control/logging depends on the JRE and has limits; compensate with firewall/bastion logs and network policies.

## 10. Building Actionable Alerts

A good alert gives on-call responders enough data to answer: which account, which channel, which action, which environment, whether a valid change ticket exists, and where to contain.

| Alert Name | Suggested Condition | Relative Priority | Verification Steps |
|---|---|---|---|
| Unexpected Manager write | Deploy/undeploy/reload outside window | High | Check CI runs, tickets, WAR SHA-256 |
| New privileged role | New `manager-jmx`/`admin-script` grant | High | IdP/Realm audit, approver, rollout |
| New JMX listener | JMX port/bind opened outside baseline | High | JVM options, network, config diff |
| Suspicious successful admin login | Login from unapproved source | High if corroborated | MFA, source IP, session/activity |
| Repeated auth failure | Many 401s in short window | Medium/High by context | Error/auth logs and lockout policy |
| Artifact drift | WAR checksum differs from release | High | Check node, manifest, deploy logs |
| Host configuration drift | Host/Realm/Connector changed outside change | High | Config diff and Host Manager audit |
| Audit feed loss | Node stops shipping logs for extended period | High for admin channels | Collector health, disk, log rotation |
| Break-glass account use | Emergency account activated | High | Incident/change record and approver |

Thresholds like "n times in m minutes" must be tuned to real traffic rather than hardcoded across all environments. Manager and proxy logs cannot evaluate login attempts if an external proxy/IdP authenticates users; pull alerts from the layer holding the facts.

### Preventing Audit Log Loss and Tampering

- Sync NTP across proxies, Tomcat, CI, IdP, and collectors; store UTC and timezone where needed.
- Ship logs to storage separate from the Tomcat runtime account's permissions.
- Set legal/operational retention; restrict investigation archives to authorized teams.
- Monitor lag, missing intervals, source restarts, and rotation errors.
- Enforce integrity via checksums/signatures or immutable storage retention.
- Version parsers/normalizers so format shifts do not silently blind SIEM rules.

Logs mutable by the application process itself lose evidentiary value. Strong auditing combines **independent logs**, CI/IdP evidence, and on-disk artifact state.

## 11. Incident Response Model: Detect → Contain → Recover

When an admin account is suspected compromised, **the primary goal is halting further abuse without destroying evidence**. Assign an incident commander, production change approvers, and out-of-band communication channels away from potentially compromised systems.

~~~mermaid
flowchart TD
    A["Detect leak or anomalous admin action"] --> B["Triage: verify signal and scope"]
    B --> C{"Trusted admin rights still abusable?"}
    C -->|"Yes or cannot rule out"| D["Contain: block access / revoke credentials"]
    C -->|"Unclear"| E["Preserve logs, snapshots, continue investigating"]
    D --> E
    E --> F["Identify WAR/Realm/Host/JMX/CI changes"]
    F --> G["Rotate secrets and remove footholds"]
    G --> H["Restore from clean verified artifacts/configs"]
    H --> I["Test and reopen traffic node by node"]
    I --> J["Monitor for re-entry and postmortem"]
~~~

Never keep deploying with suspected compromised credentials just to "see if they still work." All containment/verification actions must use trusted alternative channels with least privilege and full logging.

### Phase 0 — Activate Incident and Preserve Evidence

1. Record timestamp, alert source, account, environment, IP, and any ongoing changes.
2. Notify Incident Response, security, platform, and app owners via trusted channels.
3. Flag active pipelines/maintenance to tell legitimate deploys from anomalous actions.
4. Back up or snapshot central audit logs, IdP events, CI job histories, proxy logs, Catalina/JULI, config diffs, and WAR hashes.
5. Record who collected what, when, from where, and evidence checksums; restrict access.
6. Avoid deleting logs, editing suspect files, or running scene-altering commands before assessment.

In active-impact incidents, containment may need to precede complete evidence collection. Incident commanders decide sequencing based on risk; never leave a compromised deploy channel open just to collect prettier logs.

### Phase 1 — Rapid, Reversible Containment

- Disable the account at **the effective identity source** (Realm/IdP/LDAP/secret manager), not merely inside an unused file.
- Revoke `manager-script`, `manager-jmx`, `admin-script`, and related credentials on the principal if affected.
- Restrict network access to Manager/Host Manager/JMX via firewalls/proxies/VPN as needed while preserving an approved rescue channel.
- Pause automated deploy pipelines using the suspect secret; block new jobs from fetching old credentials.
- Revoke tokens/sessions/SSH certs/API credentials derived from that account; invalidate gateway/IdP sessions where supported.
- If JMX or CI could alter runtime/configs, check for newly created users and persistent credentials.

Do not reflexively run "kill all sessions" across all apps: that drops legitimate user transactions. Distinguish Manager/IdP sessions from business sessions and weigh urgency carefully.

### Phase 2 — Establish Blast Radius

Answer with evidence:

- When was the secret exposed? Who or what systems could have read it?
- Does the credential work across dev/staging/prod or multiple Tomcat instances?
- Did it carry `manager-jmx`/`admin-script`, SSH, or CI privileges beyond WAR deploys?
- Were unapproved WARs deployed, Contexts/Hosts changed, Realms/Connectors/Valves edited, or accounts added?
- Were JMX MBean writes/invokes, Host Manager `persist`, or `conf` edits executed?
- Are there signs of secret exfiltration, user data access, token theft, or outbound traffic?
- Are there new files in `webapps`, unfamiliar cron/services/tasks, or modified startup flags?
- Do all cluster nodes share identical artifacts and policies?

**Do not inspect HTTP logs alone:** JMX, RDP/SSH, or CI accounts can alter systems without ever hitting `/manager/text`.

## 12. Proper Credential Revocation and Secret Rotation

Changing one password is insufficient if attackers already hold active sessions, tokens, backup secrets, or created a secondary account. Inventory credentials by **issuing source and access rights**.

| Credential / Source | Controlled Action | Verification Points |
|---|---|---|
| `tomcat-users.xml` via `UserDatabaseRealm`/`MemoryRealm` | Remove/rotate user/role per config, apply via Realm-supported mechanism | Is auth really from this Realm? Reload/restart needed? |
| LDAP/`JNDIRealm`/IdP | Disable account, rotate credential, revoke groups/roles, sessions, tokens | Have caches cleared and all nodes picked up changes? |
| CI service secret | Revoke old secret, issue new one via vault, update pipelines, scrub logs if needed | Are old pipelines still using it? Any fallback branches? |
| Manager BASIC credential | Rotate at Realm, restrict access paths, end related browser sessions | Are cached BASIC headers still replayed? |
| JMX user/password | Revoke/rotate JMX credentials, update access/password files per JVM agent | Does JMX connector reload changes or require restart? |
| OIDC/OAuth2 access token | Revoke/expire per IdP capability; rotate signing keys only if the **key** leaked | Is the token still valid and what scope? |
| SSH key/certificate | Remove authorized key, revoke cert, terminate bastion/PAM sessions | Any other keys for the same owner? |
| mTLS client certificate | Revoke or replace certificate and update trust/revocation policy | Does server actually check CRL/OCSP if required? |
| Keystore/DB credentials readable by admin | Rotate downstream secrets based on exposure likelihood | Audit secret stores and service impact |

### Never Guess Whether a Restart Is Unneeded or Always Required

Realms differ in reload capability: `MemoryRealm` loads at startup, whereas `UserDatabaseRealm` or LDAP have their own lookup/management semantics. Likewise, JMX password/access files, TLS certificates, and IdP caches have distinct lifecycles.

Therefore, secret rotation must include **per-node verification**:

1. Old credentials no longer authenticate (tested via safe, approved methods).
2. New credentials hold only required permissions.
3. Old sessions/tokens are revoked where technically possible, or isolated until expiration.
4. No remaining apps/jobs still rely on old secrets.
5. New secrets never appear in CLI process lists, shell history, proxy queries, logs, or tickets.

Never paste passwords into `curl -u user:password` or `ant -Dpassword=...` inside shared audited terminals: command lines enter history, process listings, and logs. Use vault injection or organization-approved secure tooling.

### Disabling an Account vs. Blocking an IP

Blocking a suspect IP reduces immediate risk, yet attackers can switch IPs, pivot through compromised VPNs, or trigger CI hosts. Always revoke the **credential/role** at the source, lock down unnecessary network paths, and investigate affected endpoints/pipelines.

## 13. Checking for Persistence and Unauthorized Changes

Once new access is blocked, hunt for mechanisms attackers may have planted to keep access:

- New accounts granted `manager-script`, `manager-jmx`, or `admin-script`.
- Altered Realms, password/role sources, or added Identity Provider integrations.
- New Context XMLs, Host configs, or `server.xml` changes from `persist`.
- New Connectors/JMX binds or externally opened admin ports.
- New WARs/JSPs/JARs or modified `WEB-INF/classes` and `WEB-INF/lib`.
- New WARs containing unexpected `META-INF/context.xml` configurations.
- Added JVM system properties/agent flags, modified service units or startup scripts.
- New CI jobs, privileged secret variables/runners, or secondary deploy tokens.
- New startup tasks/cron/scheduled tasks or OS users on the host.

No single check proves a host is clean. Whenever unauthorized code deployment or host command execution is possible, **rebuilding from verified clean images/artifacts and configs** is far more reliable than deleting one suspicious file.

### Verifying Artifacts and Configuration

On Linux, in an authorized investigation environment:

~~~bash
# Check hash of a WAR identified for investigation.
sha256sum /srv/tomcat/instance-a/webapps/shop.war

# Inspect permissions and modification times of main config.
stat /srv/tomcat/instance-a/conf/server.xml

# List Context artifacts (read-only).
find /srv/tomcat/instance-a/webapps -maxdepth 2 -type f \
    \( -name '*.war' -o -name '*.jsp' -o -name '*.jar' \) -print
~~~

PowerShell example:

~~~powershell
Get-FileHash -LiteralPath 'C:\Tomcat\instance-a\webapps\shop.war' -Algorithm SHA256
Get-Item -LiteralPath 'C:\Tomcat\instance-a\conf\server.xml' |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

These are **read-only** commands to run with appropriate permissions on actual paths. File modification timestamps can be altered; hashes mean nothing unless compared against **trusted manifests/release records**. Never treat a WAR sitting on a suspected compromised host as a clean baseline.

## 14. Safe Recovery and Returning Service

Recovery must eradicate footholds and restore security and availability in a controlled sequence:

1. **Establish clean sources:** pull image/JDK/Tomcat builds, WARs, Context descriptors, and `server.xml` from controlled repositories with versions/checksums/signatures per policy.
2. **Isolate suspected hosts:** preserve snapshots if forensics are required, and bring clean nodes into service rather than "cleaning" an infected host in place and trusting it.
3. **Rotate identities/secrets:** replace every potentially readable credential across CI, Realms, JMX, and downstream TLS/SSH if evidence warrants.
4. **Restore network policies:** keep Manager/Host Manager/JMX non-public; verify allowlists and trusted proxy headers.
5. **Restore authorization:** least-privilege roles, personal vs. automation accounts separated, break-glass controlled.
6. **Deploy clean artifacts:** run through verified pipelines and approvers, checking SHA-256 and release IDs.
7. **Verify behavior:** services boot, WARs match, logs flow, and no rogue users/Hosts/Connectors exist.
8. **Test positive and negative admin access:** old credentials fail; new credentials match exact roles; off-allowlist access is blocked.
9. **Reopen traffic node by node:** verify health checks, JMX/GC/HTTP metrics, sessions, DB, and audit logs.
10. **Heightened monitoring:** watch for incident IOCs and unusual new log sources.

Rolling back to an older WAR is insufficient if attackers modified `server.xml`, Realm/CI configs, or Host Manager persisted config. Conversely, rolling back configs without checking databases/secrets does not guarantee a clean system either.

### Preserving Evidence and Containing Data Exposure

Audit events and heap/config snapshots can hold identifiers, secrets, or user data. Manage chain of custody, hashing, encryption, access permissions, retention, and legal handling per policy. Never dump raw logs/tickets publicly or send passwords/heap dumps over unapproved chat channels.

## 15. Two Incident Response Scenarios

### Scenario A — Automation Password Appears in CI Logs

A Tomcat deploy pipeline accidentally prints credentials for `svc-release-prod`. There is no evidence yet of off-hours usage, though logs may have been readable by multiple users or log collectors.

**Handling:**

1. Scope log artifact visibility, read permissions, and exposure window.
2. Notify operations and security; open an incident/change record.
3. Pause jobs using this secret and plan releases using a least-privilege replacement credential.
4. Revoke the old credential at the actual Realm/secret store authenticating Manager.
5. Provision a new credential via vault, narrowing scope if previously over-broad.
6. Inspect proxy/IdP/Manager logs from exposure start through revocation.
7. Reconcile all deploys/updates/reloads against pipeline runs and approved WAR hashes.
8. Restrict log copies containing the secret and handle lifecycle/read permissions per policy.
9. Test that the new job works and old credentials fail.
10. Fix the pipeline so secrets never print to stdout, command lines, build caches, or error messages.

**Scenario takeaway:** Seeing no strange activity **does not prove** zero unauthorized access, especially if logs are incomplete. Still, you need not wipe every application solely over a credential leak lacking code-execution indicators; base recovery scope on privilege level and evidence.

### Scenario B — Unscheduled Deploy Using `manager-script`

SIEM detects a `/manager/text/deploy` request from an unfamiliar admin source; simultaneously, a WAR on a node has a hash differing from CI releases. This is a far stronger signal than Scenario A because **unapproved artifact modification has occurred**.

**Handling:**

1. Escalate to high-priority incident and secure emergency coordination channels.
2. Revoke the account or restrict Manager/JMX access to stop further deployments.
3. Drain the suspect node out of the load balancer; preserve snapshots/logs before altering the scene if forensics require.
4. Compare WAR hashes against clean CI registry manifests, never against samples on the suspect host.
5. Inspect proxy/Manager/Catalina, Host Manager, JMX gateway, and OS logs.
6. Hunt for secondary edits: Context XML, `tomcat-users.xml`, `server.xml`, new accounts, startup flags, or new tokens.
7. Assess potential code execution and downstream secret reads; if plausible, prefer rebuilding the node from clean sources.
8. Rotate all credentials potentially readable within that scope.
9. Re-admit traffic only after the node is clean, policies are verified, audit forwarding works, and auth/authz tests pass.
10. Continue monitoring IOCs and assemble a post-incident timeline.

**Lesson:** Once a deployment credential is abused and a WAR can run arbitrary code, blast radius can extend well beyond a single Context. Deleting one rogue WAR and changing one password does not make the host safe.

## 16. Designing Auditing in an Isolated Lab

You do not need real leaked accounts or unauthorized production access tests to practice. Use a staging Tomcat, proxy, and simulated pipeline or synthetic log data where all credentials/hostnames are lab-only.

### Step 1: Map the Administrative Inventory

Sketch your test environment:

~~~text
Admin / CI / VPN
   |
Reverse proxy + request ID
   |
Tomcat node
   +-- /manager/html        [manager-gui]
   +-- /manager/text/*      [manager-script]
   +-- /manager/jmxproxy/*  [manager-jmx]
   +-- /host-manager/*      [admin-gui/admin-script]
   |
JMX/RMI (if separately enabled in lab)
   |
WAR, Context, Host, configuration
~~~

Mark which paths can run from the Internet, which are loopback/VPN-only, and which should stay disabled. A diagram omitting remote JMX or the CI secret store misses key admin surfaces.

### Step 2: Set Proxy/Host Audit Policies

Choose policies:

- Never log raw queries, `Authorization`, Cookies, or request bodies.
- Log timestamp, actor from a trusted auth source, source peer, request ID, method, URL path, status, and node.
- CI adds release ID, artifact hash, approver, and result.
- Tomcat logs add deploy errors and Context states where available.
- Forward logs to a privilege-separated collector.

Test whether the collector receives events when Manager rejects via allowlist; if requests never reach Tomcat, only proxy/firewall logs will see them.

### Step 3: Generate Synthetic Events to Test Correlation

Use three credential-free records:

~~~json
[
  {
    "timestamp_utc": "2026-11-28T06:10:15Z",
    "source": "ci",
    "actor": "svc-release-prod",
    "event": "deploy_requested",
    "request_id": "req-lab-001",
    "target": "/shop",
    "artifact_sha256": "<known-lab-hash>"
  },
  {
    "timestamp_utc": "2026-11-28T06:10:16Z",
    "source": "tomcat-access",
    "user": "svc-release-prod",
    "method": "PUT",
    "path": "/manager/text/deploy",
    "status": 200,
    "request_id": "req-lab-001"
  },
  {
    "timestamp_utc": "2026-11-28T06:10:25Z",
    "source": "release-verifier",
    "event": "deployment_verified",
    "request_id": "req-lab-001",
    "target": "/shop",
    "result": "healthy"
  }
]
~~~

This is **synthetic design data**, not verbatim Tomcat logs. `tomcat-access` assumes Tomcat's Realm identifies the user; if authentication terminates at the proxy, Tomcat's `user` field may be empty. Define correlation around request IDs and trusted identities, never self-asserted username strings alone.

### Step 4: Simulate an Out-of-Window Event

Inject a synthetic `deploy_requested` event lacking `approval_ref` from an off-allowlist source. SIEM should fire an alert prompting the responder to:

1. Locate associated CI/IdP audit events.
2. Trace requests across proxy and Tomcat.
3. Check whether `deployment_verified` matches approved hashes/targets.
4. Assess suspicion level and verify with change management.
5. If unexplained, propose containment targeting the right principal and channel.

Never send deploy/undeploy commands to production just to generate test events. For real end-to-end tests, use a harmless staging Context, tested artifacts, lab accounts, and approved windows.

### Step 5: Drill Access Revocation

In the lab, use a test account holding `manager-status` or `manager-script`:

- Verify current permissions using an allowed **read-only** action such as checking status.
- Revoke the account in the effective Realm.
- Reload/restart if the Realm type requires, and verify the new config loaded.
- Confirm the old account no longer has access.
- Confirm other operational accounts retain least-privilege access.
- Verify both failed logins and permission changes are recorded across observable systems.

Never use production accounts, never run commands changing real WARs, and never expose passwords in shell history or lab logs.

## 17. Common Design Mistakes and Operational Pitfalls

| Symptom or Choice | Why It Is Risky | How to Improve |
|---|---|---|
| One account holds all `manager-*` roles | Huge blast radius; raises CSRF risk with script/JMX | Separate UI, script, status, and JMX |
| One secret shared across all environments | Leak in dev unlocks prod | Per-environment/role secrets |
| Relying solely on `AccessLogValve` for audit | Lacks target/version/approval and MBean state | Add CI, IdP, proxy, and OS/config diffs |
| Logging raw `Authorization` or `%q` | Secrets spread broadly | Field allowlists and pre-storage redaction |
| Checking only HTTP 200 | Manager text commands can return FAIL bodies; state unseen | Check response body and post-conditions |
| Every command runs as `tomcat-admin` | No human accountability | Personal identities and CI initiator/approver |
| Binding JMX to Internet "because it has a password" | Broad power; weak JRE auditing/lockout | Private network, TLS, auth, firewall |
| Changing password while keeping sessions/tokens | Old rights can linger | Revoke sessions/tokens at source |
| Deleting rogue WAR immediately on discovery | Destroys evidence while footholds remain | Snapshot/log then rebuild clean when needed |
| Blocking one IP and declaring safe | Credentials usable from other sources | Revoke principal, lock down networks/CI |
| Admins using browsers for `manager-script` | Interface lacks HTML CSRF protection | Separate automation tools and accounts |
| Monitoring only `/manager/*` | Misses Host Manager, JMX, and SSH/config changes | Complete inventory of channels |
| Editing `tomcat-users.xml` with no effect | Active Realm is LDAP or hasn't reloaded | Identify effective Realm, test revocation |
| Rolling back WAR without checking Realm/Host | Persistence via users/configs/CI survives | Rebuild from baseline and rotate secrets |
| Access logs empty right during incident | Collector/rotation stopped or wiped by attacker | Audit feed health checks, remote storage |

### `LockOutRealm` Does Not Solve Credential Leaks

Tomcat provides `LockOutRealm` to temporarily lock accounts after consecutive auth failures. In documented default settings, `failureCount` is 5 and `lockOutTime` is 300 seconds. These values apply only if the instance actually uses `LockOutRealm` and matches organizational policy.

Lockout slows some brute-force attempts, yet:

- Does not stop an attacker who already possesses valid credentials.
- Can be abused to lock out legitimate accounts (denial of service).
- Does not replace MFA, network isolation, or secret revocation.
- Does not guarantee remote JMX enforces an equivalent lockout.

When analyzing 401/403 errors, verify which Realm is active and whether `LockOutRealm` is present. Never assume every Tomcat instance locks accounts after 5 wrong tries.

## 18. Production Checklist

### Before an Incident

- [ ] Inventoried Manager, Host Manager, JMX, CI, SSH/RDP, IdP/Realms, and orchestration.
- [ ] Removed unused management apps/ports; restricted remaining ones via VPN/private network and firewalls.
- [ ] Separated human and machine accounts; applied least-privilege roles.
- [ ] Avoided combining `manager-gui` with `manager-script`/`manager-jmx` without dedicated controls.
- [ ] Restricted `admin-script` and JMX `readwrite` strictly to required teams/tasks.
- [ ] Configured and tested HTTPS, trusted proxy headers, and source IP allowlists.
- [ ] Designed audit events with actor, action, target, request ID, node, result, release hash, and approval.
- [ ] Logs exclude passwords, session cookies, tokens, private keys, and unfiltered queries.
- [ ] Logs from IdP/proxy/Tomcat/CI/JMX gateway/OS ship to an isolated central store.
- [ ] Clocks synchronized, retention/integrity enforced, and missing log feeds alerted.
- [ ] Rules detect anomalous deploys/roles/Hosts/JMX and artifact drift.
- [ ] Every WAR/config release has a manifest/checksum stored off the Tomcat host.
- [ ] Break-glass accounts protected by MFA/PAM and audited on use.
- [ ] Documented which Realm is active and how to revoke credentials per node.
- [ ] Rehearsed incident response and confirmed out-of-band communication channels.

### When an Account Is Suspected Compromised

- [ ] Recorded incident ID, source, timestamp, identity, and environment.
- [ ] Convened security/platform owners and appointed an incident coordinator.
- [ ] Revoked credentials/roles at the actual identity source, not merely blocked an IP.
- [ ] Restricted Manager/Host Manager/JMX and paused pipelines using the suspect secret.
- [ ] Revoked related sessions/tokens/certificates as supported by systems.
- [ ] Preserved logs, audits, config snapshots, WAR hashes, and chain of custody.
- [ ] Checked all channels capable of bypassing Manager and any persistence changes.
- [ ] Rotated downstream secrets potentially exposed to reads.
- [ ] Verified old credentials fail across all nodes and replacement accounts are least-privilege.
- [ ] Rebuilt/redeployed from clean artifacts wherever code/config tampering is possible.
- [ ] Verified health, permissions, audits, and alerts before restoring traffic.
- [ ] Monitored IOCs, assessed data impact, and completed a postmortem report.

## Conclusion

Auditing Tomcat administration does not stop at enabling access logs. You must know **who authenticated where**, **which channel carried the command**, **which artifact/Context/Host/MBean changed**, **the actual outcome**, and **whether approval existed**. Manager, Host Manager, JMX, CI/CD, proxies, and OS permissions are all pieces of the same administrative surface. Notably, Manager script/JMX proxy require different privileges and usage models than Manager HTML; remote JMX must be treated as a highly sensitive channel.

When credentials are suspected compromised, effective response both **stops ongoing abuse** and **preserves evidence**, followed by revoking credentials/sessions, scoping blast radius, hunting persistence, and recovering from trusted sources. Changing one password, deleting one WAR, or blocking one IP does not guarantee an incident is over. Resilient systems require least privilege, centralized auditing, release hash verification, rehearsed runbooks, and post-condition verification before returning services online.

## References

- [Apache Tomcat 11 — Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Host Manager App: Text Interface](https://tomcat.apache.org/tomcat-11.0-doc/host-manager-howto.html)
- [Apache Tomcat 11 — Host Manager App: HTML Interface](https://tomcat.apache.org/tomcat-11.0-doc/html-host-manager-howto.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html)
- [Apache Tomcat 11 — Realm Component: LockOutRealm](https://tomcat.apache.org/tomcat-11.0-doc/config/realm.html)
- [Apache Tomcat 11 — Valve Component: AccessLogValve, RemoteCIDRValve, and RemoteIpValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat: JMX](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Logging](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Host Container](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)