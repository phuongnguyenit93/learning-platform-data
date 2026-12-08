# Distinguishing the HTML Interface from Administrative APIs

Apache Tomcat can manage applications through two common interfaces in **Tomcat Manager**: an **HTML interface for human operators** and a **text-based HTTP API for automated tools**. **Tomcat Host Manager** provides a similar pair of interfaces for a different task: managing virtual hosts rather than web applications. Although both run inside Tomcat and can share Realm authentication mechanisms, the interfaces differ in **paths, roles, interaction flows, CSRF protection characteristics, and operational risks**.

Key takeaway: **the HTML UI is not a stable API for automated pipelines to click buttons; the text interface is not a public REST/JSON API for browsers to call arbitrarily.** Both are high-privilege administrative surfaces that must be restricted to management networks, require authentication, enforce least privilege, use HTTPS over the network, and maintain change logs.

This lesson guides you in accurately identifying management endpoints, choosing UI vs. API per task, designing accounts/roles and secure connections, verifying results from actual responses, and establishing rollback-ready operational workflows.

## 1. Why Does Tomcat Have Multiple Types of Administrative Interfaces?

A Tomcat system has three distinct targets to observe or manage:

1. **Web Application Context:** an application such as `/orders`, `/shop`, or `/api` deployed onto a Host.
2. **Virtual Host:** a Catalina `Host` representing a hostname and the set of Contexts for a website.
3. **JVM/Connector/runtime:** thread pool, session, HTTP Connector state, and MBeans for monitoring.

Tomcat separates these functional groups into distinct applications and administrative surfaces:

| Component | Used For | Common Interfaces |
|---|---|---|
| Tomcat Manager | Deploy, start, stop, reload, undeploy, and view app status | HTML UI, text commands, status pages, JMX proxy |
| Tomcat Host Manager | Add/remove/start/stop virtual Hosts per supported features | HTML UI and text commands |
| JMX/MBeans | Inspect or manipulate parts of JVM/Tomcat state | Remote JMX, MBean tools; optionally exposed via Manager JMX proxy |

Do not conflate these interfaces. In particular, **Manager's text API is not equivalent to remote JMX**; they use different protocols and permission models.

The paths described below are **the default paths when Manager/Host Manager are deployed under standard Context paths**. If an administrator changes the Context path or does not deploy these applications, the corresponding URLs may differ or not exist.

## 2. Access Architecture: Browser vs. Automation Client

~~~mermaid
flowchart TD
    U[Human operator] --> VPN[VPN / management network]
    P[CI/CD runner] --> VPN
    VPN --> GW[Management gateway / reverse proxy]
    GW --> TOMCAT[Tomcat instance]
    TOMCAT --> M[Manager application]
    TOMCAT --> H[Host Manager application]
    M --> HTML[HTML UI - human users]
    M --> TEXT[Text commands - automation]
    M --> STATUS[Status / JMX proxy by role]
    H --> HHTML[Host Manager HTML]
    H --> HTEXT[Host Manager text]
    M --> CTX[Applications in Contexts]
    H --> HOST[Virtual Host]
~~~

The diagram highlights two points:

- **HTML interface users** interact via pages, forms, and browser state; state changes are still executed by the server.
- **Automation** calls text endpoints with HTTP requests and handles status codes, response bodies, and deployment outcomes directly.

Routing all traffic through a management gateway is an example of a secure architecture, not something Tomcat builds automatically. When running Tomcat behind a proxy or in a container, apply ACLs and firewalls at the layer actually connecting to Manager.

## 3. Manager HTML: Interface Designed for Humans

Common path:

~~~text
https://admin.example.test/manager/html
~~~

Manager's HTML interface typically displays the list of applications, running/stopped status, deployment info, and permitted operations. This interface fits when an operator needs to:

- Inspect which Contexts are deployed on a Host.
- Check application status before and after a change.
- Perform a controlled administrative action in an authorized environment.
- Read feedback clearly in a browser.
- Investigate deploy/reload issues when no suitable automated pipeline exists.

**Strengths:** visual operation without writing an HTTP client.

**Limitations:** HTML markup, forms, and action links are a user interface, not a stable data contract for parsers or long-term browser automation. Tomcat version upgrades can break screen-scraping code or click-simulation scripts. For CI/CD workflows, use the text interface or supported deployment tooling rather than parsing HTML.

GUI actions can still stop a Context or replace a WAR and disrupt active sessions/requests. Having a visual UI does not make them "read-only" actions.

## 4. Manager Text Interface: Command API over HTTP

Common path:

~~~text
https://admin.example.test/manager/text
~~~

The text interface is built for scripts, build/deploy tools, and HTTP clients like `curl`. Commands are typically called via URLs with corresponding suffixes:

| Example Endpoint | General Function | Impact Level |
|---|---|---|
| `GET /manager/text/list` | Lists deployed applications | Read status |
| `GET /manager/text/serverinfo` | Server/runtime info per supported feature | Read info |
| `GET /manager/text/sessions?path=/shop` | Views session info for a Context | Read status |
| `GET /manager/text/reload?path=/shop` | Reloads a Context | Alters lifecycle |
| `GET /manager/text/start?path=/shop` | Starts a deployed Context | Alters lifecycle |
| `GET /manager/text/stop?path=/shop` | Stops a Context | Alters lifecycle |
| `GET /manager/text/undeploy?path=/shop` | Undeploys a Context | Potentially disruptive; needs rollback |
| `PUT /manager/text/deploy?path=/shop` with WAR | Deploys a WAR via request body | Replaces artifact and can lose sessions |

Command names/semantics and HTTP methods must be checked against the running Tomcat version; the table lists common examples, **not a guarantee that every Tomcat release provides identical APIs**.

This interface consists of **HTTP text commands**, not a JSON REST API by default. Responses are usually plain text with a success or error message, for example:

~~~text
OK - Listed applications for virtual host [localhost]
/:running:0:ROOT
/shop:running:12:shop
~~~

The lines and numbers above are illustrative. Pipelines must read both the **HTTP status** and the **response text body**. Avoid hardcoding parsers to exact English phrases if supporting multiple versions and locales.

## 5. How Do HTML and Text Differ?

| Criterion | Manager HTML | Manager Text |
|---|---|---|
| Primary user | Administrator operating via browser | CI/CD, scripts, HTTP clients |
| Typical path | `/manager/html` | `/manager/text/...` |
| Response format | HTML | Plain text |
| Interaction method | UI forms and controls | HTTP requests to command endpoints |
| Primary role | `manager-gui` | `manager-script` |
| CSRF approach | UI has CSRF protection tailored for browser interaction | Text interface lacks HTML-UI-style CSRF protection |
| Pipeline integration | Fragile when scraping/click-automating | Callable and parseable via scripts |
| Risk if compromised | Managing apps through a browser | Automated invocation of runtime-altering commands |
| Good operational practice | Authorized users, dedicated management connection | Independent service account, secret vault, audit, restricted runner |

**Do not grant both `manager-gui` and `manager-script` to the same account.** The reason is not just least privilege, but the difference in CSRF protections between the two interfaces; Tomcat explicitly recommends separating these roles.

## 6. Distinguishing Tomcat Manager from Host Manager

**Tomcat Manager** manages **applications inside a Host**: a WAR at `/orders` can be started/stopped/reloaded/undeployed.

**Tomcat Host Manager** manages **Catalina virtual Hosts**: hostnames and related Host configurations per supported capabilities. It is not simply another page of Manager sharing the same permissions; Host Manager has its own Context and roles.

| Application | HTML Interface | Text API | GUI Role | Text Role |
|---|---|---|---|---|
| Manager | `/manager/html` | `/manager/text` | `manager-gui` | `manager-script` |
| Host Manager | `/host-manager/html` | `/host-manager/text` | `admin-gui` | `admin-script` |

Examples of Host Manager text commands (version-dependent):

~~~text
GET /host-manager/text/list
GET /host-manager/text/add?name=example.test&appBase=/srv/apps/example
GET /host-manager/text/remove?name=example.test
~~~

Adding/removing Hosts carries major risk: it can affect routing for multiple Contexts and domains. These URLs are educational illustrations; **never invoke them in production without approval and a rollback plan**.

If an organization manages virtual hosts entirely through `server.xml`/configuration management, Host Manager may not need to be deployed on production servers at all.

## 7. Which Roles May Use Which Interfaces?

Common Manager administrative roles:

| Role | Primary Capability | Granting Principle |
|---|---|---|
| `manager-gui` | Access Manager HTML UI | Grant only to admins operating the UI directly |
| `manager-script` | Call Manager text interface | Grant only to trusted pipelines or scripts |
| `manager-status` | View status pages per permitted scope | For users/tools needing read-only observation |
| `manager-jmx` | Call Manager's JMX proxy | Highly sensitive; restrict to the absolute minimum |

Host Manager typically uses:

- `admin-gui`: use the Host management HTML UI.
- `admin-script`: use the Host management text command API.

**Roles only describe capabilities within the management application; they do not replace IP filtering, TLS, gateway MFA, or auditing.** An account with `manager-script` should not automatically receive `admin-script` if its job is only deploying WARs. Nor should `manager-gui` be assigned to CI/CD jobs.

### User and Role Sources

Users/roles may be authenticated by any Realm Tomcat configures: `UserDatabaseRealm`, JDBC Realm, LDAP, or another source. `tomcat-users.xml` is a common location, **not the only one**.

Do not assume every Tomcat installation has a default admin account. Check the actual Realm; never create test accounts with weak passwords just to access Manager in staging and forget to remove them.

## 8. Example of Separating GUI and Automation Accounts

Illustrative partial user/role configuration in a `tomcat-users.xml`-compatible account store:

~~~xml
<tomcat-users>
    <role rolename="manager-gui"/>
    <role rolename="manager-script"/>
    <role rolename="manager-status"/>

    <!-- The following values are illustrative identifiers only. -->
    <user username="ops-ui"
          password="DO_NOT_USE_THIS_PLACEHOLDER"
          roles="manager-gui"/>

    <user username="release-bot"
          password="DO_NOT_USE_THIS_PLACEHOLDER"
          roles="manager-script"/>

    <user username="status-reader"
          password="DO_NOT_USE_THIS_PLACEHOLDER"
          roles="manager-status"/>
</tomcat-users>
~~~

This is **a snippet illustrating the role model**, not a configuration file to copy verbatim into production: placeholder passwords must be replaced via a trusted secret source, an appropriate Realm, strong password policy, and connection protections. Never put real passwords in Git or documentation.

If using a Realm that does not store users in `tomcat-users.xml`, enforce the equivalent separation in that identity system. A service account should have permissions scoped to its pipeline/project, never shared with human UI logins.

## 9. Authentication and HTTPS for Both HTML and API

Standard Manager setups rely on the application/Realm HTTP authentication mechanism, commonly HTTP Basic Authentication in the bundled configuration. With Basic Auth, username/password are sent in an `Authorization` header encoded with Base64, **not encrypted securely by Base64**.

Therefore:

- Allow access only over HTTPS or a management channel protected with appropriate TLS.
- Restrict access by VPN, private network, bastion, and firewall.
- Do not embed username/password in URLs like `https://user:pass@host/...`.
- Do not hardcode `curl -u user:password` in shell history or build logs.
- Do not pass credentials in query strings or print them to console output.
- Regularly rotate/revoke secrets and deprovision accounts of personnel or runners no longer authorized.
- Verify the management endpoint's certificate and hostname; never treat `curl -k` as acceptable security.

If TLS terminates at a reverse proxy, evaluate the security of the proxy → Tomcat segment. Plain HTTP backends inside a trusted network can fit some topologies, provided connections are restricted and internal risks are not ignored.

## 10. CSRF: The Most Important Security Difference Between the Two Interfaces

**Cross-Site Request Forgery (CSRF)** occurs when an authenticated user's browser is tricked into sending an unintended state-changing request to another system.

Tomcat Manager's HTML interface includes CSRF protection for browser operations. The text interface, designed for scripts, **does not provide the same CSRF protection as the HTML UI**.

Practical consequences:

1. **Do not combine `manager-gui` and `manager-script` on the same account.**
2. Do not visit untrusted websites in a browser storing credentials for a script account.
3. Do not treat the text API as a "public AJAX backend" for a custom admin page without adding full authentication/CSRF/origin controls.
4. The text API is meant for trusted HTTP clients running in operational environments with network/secret controls.
5. Do not assume an endpoint that "only uses GET" is safe: text commands such as `stop` or `reload` change state via URL commands.

You may encounter the UI using POST and anti-CSRF tokens in forms. Do not write scripts that scrape those tokens and impersonate a browser; instead, use the text interface as intended with a separate least-privilege account.

## 11. Manager Text API Is Not a REST JSON API

In a custom REST API, you may be accustomed to JSON bodies, resource URLs, and distinct status codes. Tomcat Manager text is organized differently:

- Commands are placed in the path, such as `/list`, `/reload`, or `/deploy`.
- Many parameters are passed in the query string, such as the Context `path`.
- Certain commands accept WAR bytes via HTTP PUT.
- Responses are normally plain text containing `OK - ...` or `FAIL - ...`.
- There is no default OpenAPI/JSON contract like typical CRUD services.

Therefore, clients must verify:

1. Did the HTTP request reach the intended Manager Context?
2. Are authentication and role valid?
3. What is the HTTP response status?
4. Does the body text indicate success or failure?
5. Is the Context's final runtime state correct after the operation?

A script that only checks HTTP `200` or checks for a non-empty response will falsely report deployment success when a command returns an error in the body. Check both the body **and** runtime state via `list`/health checks.

## 12. Read-Only Demo: Listing Applications with `curl`

Against a management endpoint on a private staging network, you can use `curl` with a protected credential file.

Example:

~~~bash
curl --silent --show-error \
  --netrc-file /secure/path/to/manager.netrc \
  --include \
  "https://admin.example.test/manager/text/list"
~~~

Meaning:

- `--netrc-file`: reads credentials from a file managed by secret/deployment tooling; **the file must have minimal permissions**.
- `--include`: prints HTTP response headers to inspect status.
- `--silent --show-error`: keeps output clean while still reporting connection errors.
- The URL is an illustrative `.test` address for a lab.

The netrc file is a **secret-bearing file**: never put it in source control, artifacts, chat, or logs; never make it readable by other users on the machine. Without a valid netrc, the request may receive `401 Unauthorized`, which is normal.

Example response body:

~~~text
OK - Listed applications for virtual host [localhost]
/:running:0:ROOT
/shop:running:4:shop
/api:running:0:api
~~~

Host names, Contexts, session counts, and formatting details vary by environment. If you receive an HTML login/error page instead of text, check the URL, role, and routing; do not assume it is a valid command response.

## 13. State-Changing Demo: Deploying a WAR via the Text API

Strictly in staging or an authorized pipeline, the text interface can accept a WAR via HTTP PUT. Example:

~~~bash
curl --silent --show-error \
  --netrc-file /secure/path/to/manager.netrc \
  --upload-file build/shop.war \
  "https://admin.example.test/manager/text/deploy?path=%2Fshop&update=true"
~~~

With `--upload-file`, curl uploads the file content using HTTP PUT. The `path=%2Fshop` parameter represents Context path `/shop` after URL decoding. `update=true` triggers update/redeploy behavior per Manager's rules in that version.

This is a **state-changing operation**:

- It can replace the serving application, affecting sessions and in-flight HTTP requests.
- Requires keeping artifact checksums, approval, a maintenance/rollout plan, and a rollback strategy.
- Requires checking the response body, startup/deploy logs, `/manager/text/list`, and health checks afterward.
- Must not be run casually from a personal terminal or an uncontrolled job.
- Should not be used directly against a single public node if a release requires multi-instance rolling deployment.

Do not use a `manager-gui` account to run text deployments. Pipelines should have dedicated credentials granted `manager-script` and restricted to connecting only to instances that job is permitted to manage.

## 14. Which API Operations Can Cause Disruption?

| Operation | What Happens in the Context | Risks to Evaluate |
|---|---|---|
| `list` | Lists states | Exposes deployment info if reader is unauthorized |
| `sessions` | Reads session data | Exposes user/activity counts if unrestricted |
| `reload` | Reloads application | Classloaders/sessions/requests/background tasks can be disrupted |
| `stop` | Stops Context | Requests to the application stop being served |
| `start` | Restarts deployed Context | May fail on configuration or dependency errors |
| `deploy` | Adds or updates WAR/Context | Replaces code and can lose session data |
| `undeploy` | Removes Context | Can cause outage, state loss, and asset deletion |

Do not judge commands solely by whether they use HTTP GET or PUT while ignoring **operational semantics**. A GET URL command like `/reload` still has major side effects.

Enforce concurrency locks in pipelines so two jobs cannot deploy/reload the same Context simultaneously. Tie management commands to change IDs, artifact digests, and deployment history.

## 15. HTTP 401, 403, 404, or 200 Cases

When calling administrative endpoints, the status code narrows down the cause but does not tell the whole story.

| Result | Common Cause | How to Check |
|---|---|---|
| `401 Unauthorized` | Missing credentials or Realm failed to verify | Credential source, TLS endpoint, auth config |
| `403 Forbidden` | Authenticated but missing role, or blocked by IP/Valve | Role, Realm, `RemoteAddrValve`, proxy ACL |
| `404 Not Found` | Manager not deployed, different Context path, proxy not routing | Context inventory, Host, `appBase`/`docBase`, proxy mapping |
| `200 OK` and HTML page | May have hit the HTML UI or a proxy page instead of the text API | `Content-Type` and body; verify URL |
| `200 OK` with body `FAIL - ...` | Command was rejected or failed to execute as expected | Parse body, logs, and actual state |
| `5xx` or timeout | Tomcat/proxy issue, runtime error, slow deploy | Logs, health checks, network, task state |

**HTTP status does not always reflect the command's business outcome.** A pipeline must verify final outcomes such as the app running the right version and passing health checks, not merely that `curl` exited zero.

## 16. What Happens When Manager or Host Manager Is Not Deployed?

If an organization uses GitOps, immutable images, or orchestration/CI/CD-driven deployments, **Manager/Host Manager may not need to be installed** on production instances.

Once the Manager application is removed:

- `/manager/html` and `/manager/text/...` do not exist unless another route exists.
- You cannot deploy via the Manager API on that instance.
- You must use the designed release method: controlled WAR copy, rolling restart, orchestration, or another deployment tool.
- You must check whether monitoring tools depend on Manager status/JMX proxy.

**Do not reinstall Manager just to fix a failing script run** if hardening policy required its removal. First identify the system's official deployment method.

Distinguish a 404 caused by Manager not being deployed from a 404 returned by a blocking reverse proxy. To be certain, inspect actual runtime Contexts and the backend path within authorized boundaries.

## 17. Remote Access: Never Open Manager Directly to the Internet

Management endpoints are high-privilege surfaces; exposing `manager-script` or `admin-script` to the Internet creates a risk of unauthorized application/Host changes if credentials leak or misconfigurations occur.

Recommended architecture:

~~~text
Admin workstation / CI runner
           |
        VPN / mTLS
           |
     Admin gateway
           |
     Private network
           |
     Tomcat Manager
           |
        Webapps
~~~

Minimum controls:

1. Firewall/security groups allow only approved admin/runner subnets.
2. Valid TLS with certificate and hostname verification.
3. Gateway authentication, with MFA for UI operators where supported.
4. IP allowlists and appropriate backend access limits.
5. Separate accounts, least-privilege roles, secret rotation, and offboarding revocation.
6. Audit logs and alerts for failed access or abnormal deploy commands.
7. Prevent external clients from reaching backend Connectors directly by bypassing the gateway.

Hiding the URL by renaming `/manager` to an obscure path **is not a primary security control**.

## 18. `RemoteAddrValve` and Reverse Proxies: Avoiding IP Mismatches

A Manager deployment may ship with `RemoteAddrValve` restrictions, often favoring loopback. When Tomcat sits behind a reverse proxy, the socket IP seen by Tomcat is the proxy's IP, **not necessarily the operator's end IP**.

Illustrative loopback restriction at the Context level:

~~~xml
<Context>
    <Valve
        className="org.apache.catalina.valves.RemoteAddrValve"
        allow="127\.0\.0\.1|::1" />
</Context>
~~~

This snippet fits only if your topology and access paths match this description. If the gateway runs on a separate host, adjust the source IP policy accordingly. If the proxy runs locally, all proxied requests may appear as loopback: **you cannot rely solely on a backend loopback allowlist to tell Internet users apart from admins**.

If using `X-Forwarded-For`/`X-Forwarded-Proto`, trust headers only from identified, trusted proxies; never let clients inject headers to bypass address checks. Depending on requirements, enforce access controls at the gateway, firewall, and appropriate Context.

## 19. Why Should GUI Accounts Not Be Used for CI/CD?

Browser accounts and pipeline accounts have distinct risk profiles:

| Attribute | UI Operator Account | Automation Account |
|---|---|---|
| Actor | Human who may require MFA via gateway | Job/runner with workload identity and secret rotation |
| Privileges | Needed GUI operations by role | Text commands only within permitted runner scope |
| Exposure surface | Browser history, extensions, CSRF, phishing | CI logs, secret exposure, artifact compromise |
| Audit | Who, when, change ticket | Pipeline/job ID, commit, artifact digest, deploy result |
| Lifecycle | Granted on onboarding, revoked on role change | Provisioned for workload, scoped and time-bounded |

Combining both groups into one multi-role user complicates revocation, auditing, and CSRF defense. Specifically, Tomcat advises **against granting `manager-script`/`manager-jmx` to users holding `manager-gui`**.

If fine-grained per-application permissions are needed, note that default Manager roles do not provide detailed per-Context RBAC for all commands. Separating instances, runners, gateway policies, or external deployment tooling may be necessary to prevent a single credential from deploying every app on a Host.

## 20. Managing Secrets When Scripts Use the Manager Text API

Common options:

- Credentials fetched from a secret manager into the runner at job runtime.
- A netrc/curl config file on a protected filesystem, temporarily provisioned per policy.
- A dedicated identity/gateway supporting strong auth and extra authorization checks.
- Per-environment secrets; never reuse staging credentials in production.

**Do not use:**

- Real passwords in documentation or code examples.
- Basic Auth credentials embedded directly in GitHub/GitLab pipeline YAML.
- Secrets in URL query strings, request logs, or artifacts.
- `curl -u username:real-password` lines saved in shell history.
- Permanently disabled TLS verification because internal certificates are not yet trusted.

With a netrc file, restrict read permissions to the runner user, never print the file to logs, and delete it via secure cleanup when the job completes per organizational policy. Avoid verbose output that could accidentally expose sensitive headers or internal responses.

## 21. What Should CI/CD Verify After Deployment?

A reliable deploy job does not stop at an `OK` response. Minimum workflow:

~~~mermaid
flowchart TD
    A[Build WAR + verify hash] --> B[Approval and target instance]
    B --> C[Read Manager list status]
    C --> D[Deploy per rolling / drain strategy]
    D --> E{Text response succeeded?}
    E -- No --> F[Fail job, save logs, evaluate rollback]
    E -- Yes --> G[Verify Context running and build version]
    G --> H{Health and smoke tests PASS?}
    H -- No --> F
    H -- Yes --> I[Record audit and return node to traffic]
~~~

Must verify:

1. Artifact matches the approved build; has checksum/hash.
2. Correct environment, Host, Context path, and instance selected.
3. Account holds only required roles; never logs in with a GUI user.
4. Deploy commands are serialized so two jobs cannot collide on the same Context.
5. Manager reports result in the text body; fail pipeline on error.
6. Context is actually `running` and serving the expected build version.
7. Health/readiness and appropriate business smoke tests pass.
8. Sessions, long-running requests, and background tasks are handled per deploy plan.
9. Audit records job ID, commit/hash, timestamp, and outcome without exposing passwords.
10. Rollback is ready if the app fails readiness or error rates exceed thresholds.

For multi-instance setups, update nodes individually with sufficient capacity and draining. Using the Manager API alone does not implement a rolling update across a cluster.

## 22. How to Check If Manager Is Exposed Where It Should Not Be

In staging or authorized production testing, check from two vantage points: a machine outside the admin network and a machine inside the admin network.

**Read-only** examples without automatically sending credentials:

~~~bash
# From a network source not authorized for administration:
curl --silent --show-error --include \
  "https://public.example.test/manager/html"

curl --silent --show-error --include \
  "https://public.example.test/manager/text/list"
~~~

Compare results against policy: connection blocked, proxy returns 403/404, or endpoint does not exist. **Receiving 401 does not mean Manager has no public exposure**—it only indicates the endpoint requires authentication. If policy prohibits exposing this surface to the Internet, inspect routing/firewalls/deploy state rather than accepting 401.

From the management network, use least-privilege accounts to confirm required endpoints work; use the GUI user to test the UI and the script service account to test `/manager/text/list`. Avoid running deploy/undeploy commands in production when only verifying read permissions.

## 23. Common Errors Table

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Browser opening `/manager/html` gets 401 | Missing credentials or Realm rejected them | Realm, auth, TLS/gateway |
| Browser logs in but gets 403 | Missing `manager-gui` or blocked by IP Valve | Roles and allowlist |
| Script calling `/manager/text/list` gets 403 | Account has `manager-gui` but lacks `manager-script`, or ACL | User/role separation, network source |
| Script receives HTML instead of `OK -`/`FAIL -` | Wrong URL, proxy redirect, HTML error page | `Content-Type`, Location, routing |
| Script receives 200 yet command had no effect | Body reports FAIL or command targeted wrong Context | Parse body, deploy logs, Context inventory |
| Curl reports certificate error | Untrusted CA or wrong hostname/SAN | Provision right CA, verify SNI/SAN, never use `-k` in production |
| Endpoint works on localhost but fails from VPN | `RemoteAddrValve` allows only loopback or firewall blocks | Source IP, proxy topology, ACL |
| Manager missing after image update | Removed per hardening | Confirm official deployment method |
| Text API unexpectedly called from browser | Account has improper role or credentials cached in browser | Separate GUI/script accounts, CSRF, and access logs |
| Host Manager refuses to add Host | Missing `admin-script` or invalid config/path | Role, Host Manager logs, Host config |
| Deploy succeeds yet users are logged out | Context reload/redeploy disrupted sessions | Session Manager, rolling/parallel deployment |
| CI runner times out | Network, reverse proxy timeout, or slow deploy | Proxy, Tomcat logs, actual Context state |

When troubleshooting auth errors, never print usernames/passwords to logs for "debugging." Verify service account identity in the secret management system and log the error category, not credential values.

## 24. Task-Based Interface Selection Workflow

Quick decision guide:

- **Manual inspection/investigation:** HTML UI over management network, `manager-gui` account, least privilege, and auditing.
- **Automated, repeatable deploys:** Manager text API with a dedicated `manager-script` account, run from controlled runners, parsing responses and running smoke tests.
- **Status viewing without deploying:** use `manager-status`/appropriate metrics tooling; do not grant deploy rights unnecessarily.
- **Virtual Host management:** Host Manager (if approved) with `admin-gui` or `admin-script`, never Manager app roles as substitutes.
- **MBean monitoring:** use a separate secured monitoring/JMX channel; do not grant `manager-jmx` indiscriminately.
- **No direct web administration needed:** do not deploy Manager/Host Manager in production; use CI/CD, orchestration, or immutable configuration.

The best approach fits the job while remaining constrainable, observable, recoverable, and verifiable.

## 25. Staging Hands-On Exercise

**Scenario:** two apps `/shop` and `/api` run on Tomcat 10.1; the team needs UI access for operators, the text API for pipelines, and must prevent public Internet visibility of management endpoints.

Lab objectives:

1. Check whether Manager is deployed in the right Host/instance; identify the management URL.
2. Design a separate management network; public proxy must not route to `/manager` or `/host-manager`.
3. Provision `ops-ui` with only `manager-gui` and `release-bot` with only `manager-script` in the lab identity/Realm store.
4. From a VPN-connected browser, open `/manager/html` and inspect the Context list.
5. From a staging runner, call `/manager/text/list` using a protected secret source; verify the response is plain text.
6. Attempt calling the text URL with the GUI account and confirm denial per policy.
7. Attempt accessing the HTML UI with the script account and confirm denial.
8. Use a test WAR and a lab change ticket to test the deploy command; save digest and logs.
9. Read the `OK -`/`FAIL -` body, re-list Contexts, call the health endpoint, and verify build version.
10. From a non-admin network, verify Manager UI/text are unreachable per policy; also verify the backend cannot bypass the gateway.
11. Inspect logs to confirm neither Authorization headers nor passwords are recorded.
12. Revoke lab credentials, cleanly remove the test app, and document the runbook.

Never test deploy/undeploy on Contexts serving production traffic. Never treat 401 as proof that the management surface is isolated from the Internet.

## 26. Manager HTML and Text API Operational Checklist

- [ ] Determined whether Manager/Host Manager truly needs to be deployed in production.
- [ ] Accurately distinguished `/manager/html`, `/manager/text`, `/host-manager/html`, and `/host-manager/text`.
- [ ] UI operators and CI/CD use distinct accounts with least-privilege roles.
- [ ] `manager-gui` is not combined with `manager-script`/`manager-jmx` on one account.
- [ ] GUI and API are reachable only via approved VPN/gateway/management networks.
- [ ] TLS certificates are valid and TLS verification is never skipped.
- [ ] Basic Auth passwords are never stored in URLs, repos, build logs, or shell history.
- [ ] Realms, roles, and privileges are verified on the target instance.
- [ ] Reverse proxies, `RemoteAddrValve`, and forwarded headers leave no ACL bypass paths.
- [ ] Scripts parse HTTP status **and** the command's plain-text body.
- [ ] Every state-changing operation has approval, artifact digest, and rollback.
- [ ] Post-deploy checks always verify Context state, build version, health, and smoke tests.
- [ ] Host Manager is used only when virtual-host management is genuinely required.
- [ ] JMX proxy/status endpoints are not over-privileged.
- [ ] Access logs/audits detect anomalous access without leaking secrets.
- [ ] Tested from both allowed and disallowed networks, including direct backend paths.
- [ ] Hardening/upgrade procedures do not accidentally re-enable management apps.
- [ ] Runbooks document who uses the HTML UI, who uses the text API, and how to revoke access.

**Conclusion:** Tomcat Manager HTML is an interactive interface for human operators, while Manager text is an HTTP command interface for automation; Host Manager administers virtual hosts and offers a similar pair of interfaces. The critical differences lie not just in visual presentation, but in **roles**, **CSRF**, **invocation methods**, **response formats**, and **verification workflows**. By matching the right interface to each task, separating GUI/script identities, restricting networks, and verifying post-deploy outcomes, Tomcat remote administration can be organized tightly without unnecessarily expanding the management surface.