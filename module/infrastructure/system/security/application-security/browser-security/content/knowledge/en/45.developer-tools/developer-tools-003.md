# Debug Endpoint

In Chromium browsers, a debug endpoint is a control interface that developer tools can use to connect to a browser session or an open tab. This interface is typically exposed via the Chrome DevTools Protocol (CDP). DevTools, Puppeteer, Playwright, and automation tools can use CDP to read page state, inspect the DOM, observe requests, execute JavaScript in the page context, and control tabs.

Debug endpoints make development and testing convenient, but they also carry significant power. A process that can connect to the endpoint can control the browser under the privileges of the user running the browser. If that session is logged into real accounts, has internal applications open, or contains sensitive data, an exposed endpoint can lead to session hijacking, data reading, and performing actions on behalf of the user.

In this lesson, `Debug endpoint` primarily refers to the endpoint used to control the browser via CDP. Diagnostic endpoints provided by the web application itself, such as `/debug`, `/metrics`, or `/actuator`, belong to a different attack surface group; they need to be protected separately following the same principle of not exposing administrative interfaces and operational data.

## How Does a Debug Endpoint Work?

When Chromium is launched with remote debugging, the browser opens a TCP port or a pipe channel for external tools to send commands. In TCP mode, an HTTP endpoint provides target discovery information and a WebSocket address to open a CDP session.

~~~mermaid
flowchart LR
    Tool[DevTools or automation tool] -->|HTTP discovery| HTTP[Debug HTTP endpoint]
    HTTP -->|Target ID and WebSocket URL| WS[CDP WebSocket]
    WS <-->|CDP commands and events| Browser[Chromium browser process]
    Browser --> Tab[Tab / page target]
    Browser --> Worker[Worker target]
    Browser --> Profile[Browser profile and session]
~~~

The basic flow consists of two steps:

1. The tool calls the HTTP endpoint to discover the browser session and active targets.
2. The tool opens the returned WebSocket and sends CDP commands; the browser responds with results and corresponding events.

Some common endpoints in a Chromium configuration with remote debugging enabled:

| Endpoint | Purpose | Notes |
|---|---|---|
| `GET /json/version` | Returns browser version, protocol version, and browser-level WebSocket URL | May expose the browser control address |
| `GET /json/list` | Lists targets such as tabs or pages, often with ID, URL, title, and WebSocket URL | May expose information about open pages and the CDP connection path |
| `GET /json/protocol` | Returns the protocol description supported by the browser version | Useful for developer tools, not an authentication mechanism |
| `/devtools/browser/<id>` | Browser-level control WebSocket channel | Has broad control scope |
| `/devtools/page/<id>` | WebSocket channel attached to a page target | Can operate on the corresponding page |

Auxiliary endpoints to create, activate, or close targets may exist depending on the version and configuration. Do not treat these paths as stable application APIs; they belong to the browser's internal debugging interface and are subject to change.

For example, when a debug session runs on a development machine and only binds to loopback, you can view browser information with the command:

~~~bash
curl http://127.0.0.1:9222/json/version
~~~

To view open targets:

~~~bash
curl http://127.0.0.1:9222/json/list
~~~

The output usually contains a `webSocketDebuggerUrl` field in the form `ws://127.0.0.1:9222/devtools/...`. This address tells the tool how to open a CDP session. A URL with a hard-to-guess ID is not a strong enough authentication mechanism; anyone who can access the discovery endpoint can usually also obtain the connection URL.

## Why Does the Endpoint Have High Privileges?

CDP is a browser-level control interface. It is not constrained like ordinary JavaScript running in a web page. Page JavaScript is still subject to the Same-Origin Policy, CORS, and browser isolation mechanisms; whereas an authorized CDP client operates over a debug channel with higher authority.

Depending on the target, browser version, and supported CDP domains, a client can:

- List, open, close, and navigate tabs.
- Read the DOM, page state, console, and JavaScript errors.
- Execute JavaScript in the page context to inspect behavior.
- Observe requests, responses, and network events.
- Take screenshots, read visible content, and inspect application state.
- Access session data or stored information that the browser exposes through the corresponding debug domains.

Therefore, if the endpoint is controlled by an unauthorized party, the consequences can go far beyond viewing logs. An attacker can operate within a logged-in session, read data the user is viewing, or perform actions in the application with that session's privileges. `HttpOnly` protects cookies from page JavaScript, but it should not be treated as a protective boundary against a debug client with browser-control privileges.

CDP can also see multiple targets belonging to different origins within the same browser session. This does not mean an arbitrary website is allowed to bypass SOP; it means the debug channel is a separate administrative privilege and must be protected just like access to the browser session itself.

## Paths That Expose a Debug Endpoint

Risk often arises when development configurations are carried into shared environments or when the debug port's network scope is expanded.

| Scenario | Why It Is Dangerous |
|---|---|
| Running the browser with `--remote-debugging-port` on a shared machine | Other processes can connect if they can reach the port and there is no additional control layer |
| Binding the port to `0.0.0.0` or a public network address | Other machines on the network can reach the endpoint |
| Container publishes the debug port to the host or external network | The port may be forwarded outside the container's network namespace |
| Reverse proxy forwards WebSockets without authentication | Anyone accessing the proxy can control the browser via WebSocket |
| SSH tunnel or port forward outlives the testing session | The port may remain accessible after the debugging purpose has ended |
| Using a personal profile or a profile logged into production | The debug session inherits cookies, tokens, and user data in that profile |
| Running automation in CI with real secrets | Someone controlling the endpoint or logs can hijack the session and pipeline data |

Loopback (`127.0.0.1` or `::1`) reduces reachability from other machines, but does not automatically authenticate local processes. Malware, untrusted processes, or other accounts with appropriate access on the same machine can still pose a threat. Operating system permissions, firewall configuration, port forwarding, and running proxies must all be considered.

You should not rely on the endpoint having random IDs, hard-to-guess WebSocket URLs, or the Origin policy of a specific browser version as a substitute for network and access controls. These mechanisms are not complete authentication boundaries for a service capable of controlling the browser.

## Secure Debug Configuration

The first principle is to enable remote debugging only when truly necessary. When tools support it, prefer pipe channels instead of opening a TCP port because pipes do not create a network port for other machines or processes to probe. Even when using pipes, the parent process, handles, and OS accounts allowed to communicate with the browser must still be protected.

If CDP over TCP is required, limit its scope as follows:

1. **Bind loopback:** listen only on `127.0.0.1` or `::1`; do not bind to all interfaces without a protected remote-access architecture.
2. **Use a dedicated profile:** launch with a separate user data directory for the debug session. Do not attach CDP to a personal profile or a profile containing production sessions.
3. **Use test data:** log in with least-privilege test accounts, dummy data, and revocable secrets.
4. **Limit duration:** enable the port only for the time needed for testing; close the browser and verify the port has stopped listening when finished.
5. **Restrict access:** control machine permissions, firewalls, container networks, and automation workflows. Do not share WebSocket URLs in logs, tickets, or public chat channels.
6. **Separate environments:** do not run debug browsers containing sensitive data on build machines or shared servers without proper isolation and controls.

Example of launching Chromium on a test machine with a loopback port and a temporary profile:

~~~bash
chromium \
  --remote-debugging-address=127.0.0.1 \
  --remote-debugging-port=9222 \
  --user-data-dir=/tmp/chromium-debug-profile
~~~

Executable paths and options may vary by operating system, distribution, and Chromium version. The goal of the example is to use a separate profile and expose the endpoint only on loopback. After testing, close the browser process and delete the test profile if it no longer needs to be kept.

If you need to control a browser on a remote machine, do not expose CDP directly to the Internet. You can use an authenticated SSH tunnel or VPN to forward the remote machine's loopback port to a loopback port on the operator's machine. Example with SSH local forwarding:

~~~bash
ssh -L 9222:127.0.0.1:9222 developer@debug-host
~~~

When the tunnel is active, tools on the local machine can connect to `127.0.0.1:9222`. SSH access permissions, remote machine accounts, tunnel lifetime, and browser privileges still need to be managed. Do not create a public reverse proxy solely for DevTools convenience.

## Checking Endpoints on Development Machines

Reviews need to confirm that the endpoint exists only when actively enabled and does not listen outside the intended scope. Perform this on machines and browser sessions you manage.

**Step 1: check the discovery endpoint.** If the debug session is intentionally enabled, call `/json/version` and `/json/list` on loopback. Verify that the browser, targets, and WebSocket URL belong to the right test session. If debugging is not enabled, the request should fail or there should be no corresponding service.

**Step 2: check the listening address.** On Windows PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 9222 -State Listen
~~~

On Linux:

~~~bash
ss -ltnp | grep 9222
~~~

The address `127.0.0.1:9222` indicates an IPv4 listener bound only to loopback. `0.0.0.0:9222` indicates a listener accepting connections on all IPv4 interfaces; `[::]:9222` may accept on IPv6 interfaces and IPv4 mapping behavior depends on the OS. Cross-check results with actual firewall configurations and port mappings.

**Step 3: check external reachability.** From an authorized test machine on the same network, verify the endpoint cannot be reached when the design requires loopback-only. Do not scan third-party networks. If the endpoint is accessed via a tunnel, verify that only authorized accounts and machines can establish the tunnel.

**Step 4: check the lifecycle.** Close the browser or stop the automation session and check the port again. Do not leave orphaned browser processes, tunnels, or proxies keeping the endpoint open.

**Step 5: check exposed data.** Inspect discovery responses, logs, terminal output, and CI artifacts to ensure sensitive page URLs, WebSocket URLs, tokens, or account data are not stored. If evidence needs to be saved, redact sensitive values before sharing.

Do not connect to a debug endpoint you do not manage to test CDP commands. Only test control permissions on a test browser session created specifically for the test.

## Integration with DevTools and Automation Tools

The DevTools frontend can connect to the browser via CDP to display Elements, Console, Network, and other panels. Puppeteer or Playwright can launch a new browser or connect to an already-running browser. These two approaches have different privilege models:

- **Launch browser:** the automation tool spawns the browser process and controls launch flags, profile, and lifetime. This is usually easier to control for automated jobs.
- **Connect to existing browser:** the tool attaches to a running session. You must clearly verify which browser, which profile, who owns the session, and what data is present in the profile.

Do not share a single CDP endpoint across multiple tenants or untrusted jobs. One job with browser-control privileges can read or modify the state of another job if they share a browser process or profile. Each job should have a separate browser process, profile, OS account, and network namespace appropriate to the sensitivity level.

In CI/CD, use least-privilege test accounts, short-lived secrets, temporary profiles, and networks that allow only necessary services. Delete artifacts containing page or session data after the job finishes according to retention policy. Do not enable remote debugging on a browser used to access production dashboards or real administrative accounts.

## Web Application Debug Endpoints Also Need Protection

An application may expose its own diagnostic endpoints such as `/debug`, `/health`, `/metrics`, `/actuator`, `/env`, `/config`, or runtime info pages. These endpoints are not CDP, but they can disclose environment variables, configuration, internal paths, library versions, database details, or system state.

When reviewing application endpoints:

- Expose only minimal health checks needed for load balancers; separate detailed diagnostics from public endpoints.
- Place metrics and debug APIs behind appropriate authentication, authorization, and network policies.
- Do not return passwords, tokens, cookie signing keys, connection strings, or sensitive environment variables.
- Disable debug mode and detailed stack traces in production; return generic errors to clients and store details in controlled internal logs.
- Check legacy routes, framework endpoints, plugins, monitoring libraries, and reverse proxy configurations.
- Test from an unauthenticated user perspective and from external networks to verify internal endpoints are not unintentionally public.

Do not rely on a path name to conclude an endpoint is safe. A `/health` route might return only liveness status, but it could also expose dependencies and internal information. You must read the response body and verify actual permissions.

## Handling an Exposed Endpoint

If a CDP endpoint is reachable from an unauthorized network or has appeared in public logs, treat the associated browser session as potentially controlled. The response sequence should be:

1. Cut off network access or stop the debug listener to block new connections.
2. Close the browser process and tear down unneeded tunnels, proxies, or port forwards.
3. Identify the profile and accounts running in that session; assume cookies, tokens, and page data may have been read.
4. Revoke sessions, log out related sessions, and rotate potentially exposed secrets according to incident response procedures.
5. Inspect OS, firewall, proxy, automation, and browser logs to determine how long the endpoint was open, connection sources, and actions that occurred.
6. Fix launch configurations, network policies, and CI workflows; then verify the endpoint is no longer accessible outside the permitted scope.

Do not simply change the port or WebSocket ID and continue using the old profile. If an unauthorized party was able to control the browser session, sessions and secrets must be treated as potentially compromised.

## Review Example: Debug Port in a Test Environment

A QA team runs Chromium in a container with `--remote-debugging-port=9222` so an internal dashboard can connect and view test status. The container publishes port `9222` on all interfaces of the host machine. The browser uses a profile logged into the staging system with an administrative account.

The review identifies three issues:

1. The debug port is published to a broader network than the QA team needs. Anyone able to reach the port can fetch the target list and WebSocket URLs to control the browser.
2. The profile is reused across multiple test runs, so session data and tabs from previous jobs may persist.
3. The internal dashboard forwards WebSockets without per-user authentication.

The remediation is to run the browser with a separate temporary profile per job, bind CDP only to loopback within the appropriate network namespace, use an authenticated tunnel or gateway for operators, restrict the staging account, and close the browser after each job. After fixing, QA verifies the endpoint is unreachable from unauthorized machines, WebSocket URLs do not appear in shared logs, and test sessions are deleted when the job ends.

## Review Checklist

- [ ] Clearly distinguish whether the endpoint is browser CDP or an application debug API.
- [ ] Enable remote debugging only when there is an approved need.
- [ ] Prefer pipes when tools support them; if using TCP, bind the listener only to loopback.
- [ ] Do not publish CDP ports to the Internet or shared networks.
- [ ] Use a dedicated profile, dummy data, and least-privilege test accounts.
- [ ] Do not use personal or production profiles for debug sessions.
- [ ] Protect WebSocket URLs, logs, tunnels, proxies, and CI artifacts.
- [ ] Each automation job or tenant has an appropriately isolated browser process and profile.
- [ ] Verify listening addresses, firewalls, container port mappings, and remote reachability.
- [ ] Verify listeners, tunnels, and processes terminate after the debug session.
- [ ] Have a process to revoke sessions and rotate secrets if an endpoint was ever exposed.
- [ ] Application debug APIs are authenticated, data-minimized, and disabled or protected in production.

## Self-Check Questions

1. Why is `webSocketDebuggerUrl` sensitive information even though it contains no password?
2. How does a CDP debug endpoint differ from JavaScript running in a web page in terms of privileges and security boundaries?
3. What risks does binding to `127.0.0.1` reduce, and what risks still remain on the same machine?
4. Why does a CDP session need a dedicated profile and test account instead of a profile logged into production?
5. If an endpoint was accessed without authorization, why is it necessary to revoke sessions and rotate secrets instead of only changing the port?

A secure debug endpoint must have a clearly defined owner, access scope, lifetime, and test data. During review, inspect how the endpoint is enabled, where it listens, who can open the WebSocket, and which browser profile sits behind that control privilege.
