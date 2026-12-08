# Private Network Access — Protecting Connections from Public Web to Internal Networks

> **Chapter:** Advanced CORS  
> **Goal:** Understand the threat when a public website uses a user's browser to send requests to a router, LAN device, or localhost service; grasp the Private Network Access (PNA) model and historical preflight headers; distinguish the Local Network Access (LNA) approach currently implemented by Chrome; and know how to verify permissions, CORS, secure contexts, and actual behavior.

## 1. The Problem: A Public Website Can Reach the User's Private Network

When a user opens a website, the page's JavaScript can make requests to network addresses reachable from the user's machine. Those addresses are not limited to public servers on the Internet. The user's computer may simultaneously have connectivity to:

- A router or modem on a home network, such as `192.168.1.1`.
- Printers, cameras, NAS devices, or IoT devices on the LAN.
- Internal corporate administration pages.
- Companion services running on the user's machine, such as an agent at `127.0.0.1`.
- Development servers or dashboards accessible only within a private network.

Imagine a user logs into their router in one tab, then opens a malicious website in another tab. The malicious website could attempt to send requests to the router, probe common ports or endpoints, or trigger an administrative action if the router accepts requests based on existing cookies or login state.

The public website might not be able to read the response due to the Same-Origin Policy or CORS. Nevertheless, **merely being able to send the request can cause an impact** if the target device executes the command. That is why CORS alone is insufficient to prevent all attacks targeting internal networks.

**Private Network Access (PNA)** was proposed to add a boundary for requests traveling from a less private address space to a more private address space. The goal is to reduce the ability of public websites to abuse the browser as a "network proxy" to attack internal devices or probe network topology.

## 2. Threat Model: The Browser Becomes a Confused Deputy

In this model, the browser has network connectivity to both the Internet and the LAN. A malicious website does not need its own route into the LAN; it only needs to make **the victim's browser** send requests on its behalf.

For example, a public page can try to:

1. Send GET or POST requests to a router's admin interface.
2. Probe multiple private IP addresses to infer which devices are active.
3. Send requests to a localhost service to trigger functionality in a companion app.
4. Rely on response timing, network errors, or resource-load status to infer details about the internal network.
5. Leverage cookies or credentials that the browser may automatically attach to requests.

Impacts requiring defense include **CSRF targeting routers/devices**, network scanning, internal network fingerprinting, and abuse of services running on the user's machine.

PNA/LNA focuses on requests **targeting a destination address with a higher privacy level**. They do not replace device authentication, CSRF checks, network segmentation, firewalls, or protecting applications against XSS.

## 3. Address Spaces: Public, Private, and Local

The original PNA design classified targets by address space. Naming and classification details have evolved during development, so it is important to distinguish the historical PNA model from the current Local Network Access (LNA) model in Chromium.

### Historical PNA Model

PNA used the conceptual groups **public**, **private**, and **local** to represent address privacy levels. Requests from public to private/local or from private to local were the directions entering more private zones that needed scrutiny.

### Current LNA Model in Chrome

Current Chrome guidance describes a three-level lattice:

```text
public  →  local  →  loopback
less private             more private
```

| LNA Address Space | Address Examples | Meaning |
| --- | --- | --- |
| **public** | Ordinary Internet addresses | Public targets |
| **local** | IPv4 RFC1918: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`; link-local `169.254.0.0/16`; IPv6 ULA `fc00::/7`, link-local `fe80::/10`; `.local` mDNS hostnames | Devices on an internal or local network |
| **loopback** | IPv4 `127.0.0.0/8`, IPv6 `::1/128`, `localhost` | Services running on the user's own machine |

LNA checks when a request goes from a less private zone to a more private zone, for example:

- Public origin → local address space: requires `local-network` permission.
- Public origin → loopback address space: requires `loopback-network` permission.
- Local origin → loopback address space: requires `loopback-network` permission.

Not every address that looks "non-public" is classified by application guesswork. The browser determines address space based on address rules and hostname resolution results. Refer to the table in the [Local Network Access specification](https://wicg.github.io/local-network-access/).

## 4. PNA Preflight: The Original Protocol Model

PNA once proposed a pre-check step before sending requests from a less private address space to a more private address space. This step was called **Private Network Access preflight**.

In the historical model, the browser sent an `OPTIONS` request containing:

```http
OPTIONS /admin/status HTTP/1.1
Host: 192.168.1.1
Origin: https://portal.example
Access-Control-Request-Method: GET
Access-Control-Request-Private-Network: true
```

The PNA design intended to require this check even when a request was CORS-safelisted and would not need a normal CORS preflight. As a result, even a simple GET request to a router would have to pass an opt-in check before the browser sent the actual request.

The target device had to explicitly express consent for requests entering a private network with a response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example
Access-Control-Allow-Methods: GET
Access-Control-Allow-Private-Network: true
```

If the request needed non-simple request headers, the preflight response also had to allow them via `Access-Control-Allow-Headers`. If JavaScript needed to read the actual response, the actual response also had to satisfy normal CORS rules.

### Meaning of the Two PNA Headers

| Header | Direction | Meaning |
| --- | --- | --- |
| `Access-Control-Request-Private-Network: true` | Sent by browser in OPTIONS | Signals the request wants to reach a more private address space |
| `Access-Control-Allow-Private-Network: true` | Returned by server in preflight response | Server expresses opt-in for this PNA request type under the legacy model |

This preflight is an **opt-in by the target server/device**. It is not a cookie, not a login token, and does not prove the user is authorized to perform administrative actions.

### Preflights Do Not Carry Credentials

Like normal CORS preflights, the pre-check `OPTIONS` request does not carry session cookies or HTTP credentials from the actual request. The server must allow `OPTIONS` handling without requiring a session cookie.

The actual request afterward remains subject to credentials, cookie, and CORS policies. If the actual request uses credentials and JavaScript needs to read the response, the server must still return a specific `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials: true` per CORS rules.

## 5. PNA and CORS Solve Two Different Layers

Do not conflate PNA preflight with regular CORS:

| Mechanism | Primary Question | Scope |
| --- | --- | --- |
| **CORS preflight** | Does the server allow the origin to send a request with the intended method/headers? | Cross-origin resource sharing |
| **PNA preflight (legacy model)** | Does the target server opt in to requests entering a more private address space? | Private network protection |
| **CORS response check** | Is JavaScript allowed to read the cross-origin response? | Response read permission |
| **LNA permission (current Chrome model)** | Does the user allow this website to connect to the local network or loopback? | Permission to send requests to local network zones |

A request can pass one layer yet fail at another. For example:

- The API allows CORS, but the browser blocks the request because the user has not granted LNA permission.
- The user has granted LNA, but the server fails to return valid CORS headers so JavaScript cannot read the response.
- Both CORS and LNA allow the request, yet the device returns `401` or `403` due to missing business permissions.

**CORS is not authorization**, and LNA permission does not replace device login or authentication.

## 6. Current Status: LNA Replaces the PNA Preflight Direction in Chrome

This is an important point when reading older PNA documentation.

Chrome previously experimented with PNA using the CORS preflight headers `Access-Control-Request-Private-Network` and `Access-Control-Allow-Private-Network`. However, the PNA rollout was placed on hold. Chrome transitioned to **Local Network Access (LNA)**, requiring user permission before a website connects to the local network or loopback.

According to Chrome guidance updated on 2026-10-07, PNA preflights were never enforced as a mandatory blocking requirement in Chrome; they have been deprecated and do not need to be implemented as a fallback. Legacy servers or firmware can continue returning `Access-Control-Allow-Private-Network: true` harmlessly, but you should not add this handling to new code.

According to Chrome documentation:

- The LNA permission prompt began rolling out in Chrome 142.
- Chrome 145 split the permission into `local-network` and `loopback-network` for finer-grained user control.
- Chrome guidance updated on 2026-10-07 advises **not adding PNA preflight headers to new code**; legacy servers/firmware can keep existing headers without treating them as a current protection mechanism.

Therefore, this lesson still explains PNA preflight to help understand the design and legacy systems, but when building new applications you must check **LNA and target browser support**. Other browsers may have different mechanisms, rollout timelines, or permission UIs.

Further reading:

- [Chrome: New permission prompt for Local Network Access](https://developer.chrome.com/blog/local-network-access) — explains why Chrome moved from PNA to LNA.
- [Chrome Modern Web Guidance: Local Network Access](https://developer.chrome.google.cn/docs/modern-web-guidance/guides/security/local-network-access?hl=en) — implementation guide, permissions, `targetAddressSpace`, and Permissions Policy; updated 2026-10-07.
- [Chrome Enterprise release notes](https://support.google.com/chrome/a/answer/10314655?hl=en) — track permission changes and administrative policies by version.

## 7. LNA: User Permissions for Local Network and Loopback

In Chrome's LNA model, requests from a public website to a local network or loopback service are gated by a permission prompt. Permissions can only be requested from a **secure context**.

Two current permissions:

| Permission | Used When | Examples |
| --- | --- | --- |
| `local-network` | Connecting from a public origin to the local address space | Router `192.168.1.1`, LAN printer, `printer.local` device |
| `loopback-network` | Connecting from a public or local origin to loopback | `127.0.0.1`, `[::1]`, `localhost` |

Permissions generally have three states:

- `granted`: the browser has allowed the origin to use the corresponding address zone.
- `prompt`: no decision yet; the application should explain the need and let the user explicitly trigger the connection.
- `denied`: the user or policy has denied it; the application should show instructions to change permissions in Site settings.

Do not automatically fire local network requests on page load when the state is `prompt`. First explain why the connection is needed and trigger the request from an explicit user gesture, such as clicking a "Connect printer" button.

### Checking Permission State

The example below uses the granular permission names:

```js
async function getLocalNetworkPermission(name) {
  if (!navigator.permissions || !navigator.permissions.query) {
    return "prompt";
  }

  try {
    const status = await navigator.permissions.query({ name });
    return status.state;
  } catch {
    // Browser does not support this PermissionName yet.
    return "prompt";
  }
}

const localState = await getLocalNetworkPermission("local-network");
const loopbackState = await getLocalNetworkPermission("loopback-network");

console.log({ localState, loopbackState });
```

This is a progressive enhancement example. Do not query the legacy permission name `local-network-access` as a fallback: Chrome documentation warns that the old name exhibits unsafe behavior in some older versions. Check target browser support and catch errors when a `PermissionName` is unrecognized.

## 8. Calling Local Devices with Fetch and `targetAddressSpace`

When an HTTPS page calls an HTTP endpoint on a LAN or loopback, the browser needs to know which address space the destination belongs to. In current Chrome LNA, Fetch/Request has the `targetAddressSpace` option:

| Value | Used For |
| --- | --- |
| `local` | Targets on the LAN, RFC1918, ULA, link-local, or `.local` hostnames |
| `loopback` | `localhost`, `127.0.0.1`, or `::1` |

Example connecting to a LAN printer:

```js
async function readPrinterStatus() {
  const request = new Request(
    "http://192.168.1.100:8080/api/status",
    {
      method: "GET",
      mode: "cors",
      targetAddressSpace: "local",
    }
  );

  const response = await fetch(request);
  if (!response.ok) {
    throw new Error("Printer returned HTTP " + response.status);
  }
  return response.json();
}
```

Example connecting to a companion service on the user's machine:

```js
async function readCompanionStatus() {
  const request = new Request(
    "http://127.0.0.1:45678/health",
    {
      method: "GET",
      mode: "cors",
      targetAddressSpace: "loopback",
    }
  );

  const response = await fetch(request);
  if (!response.ok) {
    throw new Error("Companion service returned HTTP " + response.status);
  }
  return response.json();
}
```

`targetAddressSpace` does not grant permission to the request. It declares the expected address zone; the browser still checks permissions and verifies the IP after DNS resolution. If a hostname declared as `local` resolves to a public IP, the browser can abort the request rather than continuing with a mismatched classification.

### Why Does `targetAddressSpace` Also Relate to Mixed Content?

An HTTPS page calling an HTTP endpoint normally hits Mixed Content blocking. The browser checks Mixed Content before DNS resolution. When an application knows the endpoint actually resides on the LAN/loopback, declaring `targetAddressSpace` or using a hostname/IP the browser clearly recognizes can allow the browser to apply the local-network Mixed Content exception once permission is granted.

Never declare `local` for a public hostname merely hoping it resolves to the LAN. If the post-DNS address does not belong to the declared address space, the request can be aborted. Use this exception only for internal devices and services the application genuinely needs to access.

## 9. Permissions Require User Interaction and Clear Error Handling

A good UI should clearly state:

- Which device or service the application wants to connect to.
- What the purpose of the connection is, such as discovering a printer or reading device status.
- What data is sent/received and whether it is stored.
- Where the user can deny or revoke permission.

Example UI flow:

```mermaid
flowchart TD
  A["User opens page"] --> B["Check permission state"]
  B -->|granted| C["Show connect button"]
  B -->|prompt| D["Explain purpose and wait for user action"]
  B -->|denied| E["Show Site settings instructions"]
  D -->|Click connect| F["Send local/loopback request"]
  C -->|Click connect| F
  F --> G{"Request succeeded?"}
  G -->|Yes| H["Display device status"]
  G -->|No| I["Report permission, network, CORS, or device error"]
```

Do not auto-trigger on first visit from `DOMContentLoaded` while permission is still in the `prompt` state. Per Chrome guidance, Service Workers and Shared Workers have no attached Document to open a prompt; an initial request from a worker will fail if permission has not already been granted. Trigger the permission from a page with a user interface first.

Handling pattern:

```js
async function connectFromUserAction() {
  try {
    const state = await getLocalNetworkPermission("local-network");

    if (state === "denied") {
      throw new Error(
        "Local Network permission is blocked. Please check Site settings."
      );
    }

    // Call this from a click handler after explaining the need to the user.
    const result = await readPrinterStatus();
    renderPrinterStatus(result);
  } catch (error) {
    showConnectionError(error.message);
  }
}

document.querySelector("#connect-printer")
  .addEventListener("click", connectFromUserAction);
```

In production products, check the specific permission for the required address space; e.g., LAN devices need `local-network`, localhost daemons need `loopback-network`. Catch network and permission errors, and provide recovery instructions without asking users to disable all browser protections.

## 10. CORS Is Still Required After the User Grants LNA

LNA determines whether a website is allowed to **send requests to the local network zone**. If the request is cross-origin and JavaScript needs to read the response, the device server must still satisfy CORS.

For example, the device may return:

```http
Access-Control-Allow-Origin: https://portal.example.com
Vary: Origin
Content-Type: application/json

{"status":"ready"}
```

If the device requires cookies or credentials, credentialed CORS response rules also apply: a specific origin and `Access-Control-Allow-Credentials: true`; cookies must be eligible to be sent. Yet LNA permission does not replace logging into the device.

An internal device should not return wildcard CORS for administrative data just because it sits on a LAN. Machines on a LAN may still hold sensitive information. Use proper authentication, CSRF protection, and restrict allowed origins.

## 11. Delegating LNA to Cross-Origin Iframes

Under current Chrome guidance, `local-network` and `loopback-network` permissions default to an allowlist of `'self'`. A cross-origin iframe is not automatically allowed to make local/loopback requests simply because the parent page has permission.

If a partner widget genuinely needs to connect to a device, the parent page must explicitly delegate via `allow` on the iframe and/or a `Permissions-Policy` response header on the top-level document.

Example:

```html
<iframe
  src="https://setup.partner.example/device-bridge"
  title="Device connection"
  allow="local-network; loopback-network"
></iframe>
```

A response header on the parent page can restrict the delegated origins:

```http
Permissions-Policy: local-network=(self "https://setup.partner.example"), loopback-network=(self "https://setup.partner.example")
```

The `Permissions-Policy` header must be sent by **the top-level document embedding the iframe**. Delegate only to verified partner origins, never open it to every iframe. User permissions and other browser conditions still apply.

## 12. WebSocket, WebTransport, and Other Protocols

Local network connections do not use Fetch exclusively. Applications may use WebSocket or WebTransport for real-time communication with devices or companion services.

Per current Chrome guidance:

- LNA also applies permissions to WebSocket connections to local/loopback addresses recognized by the browser.
- The `WebSocket` constructor accepts a URL and a subprotocol list; do not pass an object `{ targetAddressSpace }` as the second argument.
- For custom non-`.local` hostnames pointing to local endpoints, Chrome guidance recommends using `wss://`.
- WebTransport uses `https://` and the browser checks address space/permissions during connection; the API does not accept a `targetAddressSpace` option like Fetch.

WebSocket example:

```js
const socket = new WebSocket(
  "ws://192.168.1.100:8080/stream",
  ["device-v1"]
);

socket.addEventListener("open", () => {
  console.log("Device connected");
});

socket.addEventListener("error", () => {
  console.error("Unable to connect; check permissions and device status");
});
```

LNA support across WebSocket, WebTransport, and other networking APIs varies by browser and version. Check current documentation and test on target browsers; do not assume all APIs share the same interface or permission-check timing.

## 13. Testing Legacy PNA and Current LNA

### Experiment A — Understanding Legacy PNA Preflights

In an isolated lab environment, review the `OPTIONS` request:

```http
OPTIONS /device/status HTTP/1.1
Origin: https://portal.example
Access-Control-Request-Method: GET
Access-Control-Request-Private-Network: true
```

And the opt-in response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example
Access-Control-Allow-Methods: GET
Access-Control-Allow-Private-Network: true
```

This is a historical model to help understand older docs and existing firmware. **Do not use these headers as a new solution for current Chrome LNA.** Current Chrome docs clearly state PNA preflights are deprecated; legacy servers can retain the headers without adding new handling.

### Experiment B — Testing Local Network Access in Chrome

Conduct this on lab devices and networks you manage:

1. Serve the test page from an **HTTPS secure context**.
2. Prepare a mock endpoint on a LAN IP or a loopback service; do not use production routers or devices.
3. Add a "Connect device" button so the request is triggered only after a click.
4. Check permission using `navigator.permissions.query({ name: "local-network" })` or `"loopback-network"` depending on target.
5. Send Fetch with the appropriate `targetAddressSpace: "local"` or `"loopback"`; catch errors and display status.
6. Observe the prompt, choose Allow/Block in the lab environment, then re-test after toggling the permission in Site settings.
7. If JavaScript needs to read a cross-origin response, configure CORS separately on the device endpoint.

### Why Might a Localhost Dev Server Not Trigger a Prompt?

`http://localhost` and loopback IPs already belong to the loopback address space. If the test page itself is served from localhost, it does not fully simulate a public origin accessing a private network. Use a test secure public origin pointing to a lab device, or use Chromium's official address-space override mechanisms for testing per official guidance.

Never disable browser protections or attempt to scan real networks. The goal is to observe permissions for a single specific request in a controlled network.

## 14. Distinguishing LNA Errors, CORS Errors, Mixed Content, and Device Errors

| Symptom | Potentially Involved Layer | Investigation Steps |
| --- | --- | --- |
| Browser reports permission denied or request to local network disallowed | LNA permission | Check secure context, permission state, Site settings, and user gesture |
| Request reached device but JavaScript reports CORS error | CORS | Inspect response `Access-Control-Allow-Origin` and credentials if applicable |
| HTTPS page blocked calling HTTP endpoint | Mixed Content or address space declaration | Confirm whether target is local/loopback; check browser `targetAddressSpace` guidance |
| Request returns 401/403 | Device authentication/authorization | Check session, token, user privileges, and device logs |
| Request times out or connection refused | Network/device | Check IP, port, firewall, device powered on and on same network |
| Hostname resolves to different address space than declared | DNS/address-space validation | Check DNS, `targetAddressSpace`, and endpoint configuration |
| Partner iframe cannot access local network | Permissions Policy / iframe delegation | Check top-level header and `allow` attribute |

A CORS error can obscure a device's response without proving the request was never sent. An LNA error is a network-access permission decision; a 401/403 error is a target application decision. Diagnosing the right layer prevents loosening policies in the wrong place.

## 15. Protection Limits: PNA/LNA Do Not Replace Device Security

Even when the browser requires the user to grant local network permission, the target device still needs to protect itself:

- **Authentication:** do not treat every LAN request as trustworthy; require credentials for sensitive functions.
- **Authorization:** restrict each action and resource per user/device.
- **CSRF protection:** use tokens or suitable mechanisms; validate origin/fetch metadata where appropriate.
- **Do not use GET for state changes:** read requests must never reboot routers, unlock doors, or alter configurations.
- **Reduce attack surface:** expose only needed endpoints/ports, update firmware, and disable unused admin interfaces.
- **Prevent DNS rebinding and Host confusion:** verify Host/Origin appropriately; do not trust a hostname merely because it resolves to an internal IP.
- **Restrict CORS:** allow only necessary origins to read responses; never return sensitive data to every website.
- **Network segmentation:** firewalls and ACLs remain critical boundaries between guest Wi-Fi, IoT devices, workstations, and management systems.

LNA reduces the ability of websites to send requests to local networks arbitrarily without user consent. It does not turn a device with weak admin APIs into a secure device, and it does not replace firewalls or authentication.

## 16. Design Checklist for Apps Accessing Internal Devices

- Clearly classify endpoints as public, local, or loopback; do not infer solely from hostname.
- Request `local-network`/`loopback-network` only when the feature genuinely needs it.
- Serve the app from a secure context and check target browsers/versions.
- Explain the access purpose before triggering the permission prompt.
- Initiate the first request only from an explicit user gesture while permission is `prompt`.
- Check appropriate permission states; handle browsers that do not yet support the `PermissionName`.
- For Fetch/Request in Chrome LNA, declare the right `targetAddressSpace` for the endpoint and handle post-DNS mismatches.
- Configure CORS separately if scripts need to read cross-origin responses; do not treat LNA permission as a CORS grant.
- For cross-origin iframes, delegate minimally using `Permissions-Policy` and `allow`.
- Protect devices with authentication, authorization, CSRF defenses, and Host/Origin checks.
- Do not add PNA preflight headers to new code just to follow an outdated guide; clearly distinguish legacy server firmware from current LNA.
- Test across supported browsers/versions; document differences and provide clear fallbacks.

## 17. Self-Check Questions

1. Why can a public website harm a router even when JavaScript cannot read the router's response?
2. Which two headers did the original PNA preflight use to request and approve private network access?
3. Why should `Access-Control-Allow-Private-Network: true` not be treated as a new solution for current Chrome?
4. How does LNA distinguish `local-network` and `loopback-network` permissions?
5. Why does LNA require a secure context and an explicit user gesture?
6. Does `targetAddressSpace` grant access permission or only declare/validate the expected address space?
7. Why might granting LNA permission still not allow JavaScript to read the response?
8. Why does historical PNA preflight not replace authentication, authorization, or CSRF protection?
9. When a partner iframe needs access to a LAN device, what additional layer must be configured?
10. Why can a localhost page not always simulate requests from a public origin to loopback?

**Takeaway:** PNA is a design protecting requests traveling from less private network zones to more private zones; the historical model used preflights with `Access-Control-Request-Private-Network` and `Access-Control-Allow-Private-Network`. Chrome has shifted toward **Local Network Access (LNA)** with user permissions for `local-network` and `loopback-network`, requiring a secure context and potentially `targetAddressSpace` for Fetch requests to HTTP local/loopback targets. CORS still governs response reading, while devices still need authentication, authorization, and CSRF protection. Always check target browsers/versions and consult current documentation before implementation.
