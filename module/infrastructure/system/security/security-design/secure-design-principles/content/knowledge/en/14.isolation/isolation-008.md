# Plugin and Extension Isolation

A document-management platform lets users install plugins to generate summaries, convert formats, or connect third-party storage. The platform wants a plugin to read **the user-selected document**, yet not see every document in the organization, steal operational secrets, call administrative APIs, or take down other services. Once a plugin is maliciously altered, abused via malformed input, or mis-updated, the central question becomes: **what can that plugin do beyond its granted functions?**

That is the problem of plugin/extension **isolation**. Plugins extend the core system's functionality while operating at a **lower trust level than the host**. If a plugin runs with the same privileges, memory, credentials, and infrastructure access as the host, separating it into a "module" or "installable package" provides virtually no security boundary.

In **secure design**, plugin isolation designs **execution, data, identity, privilege, and resource boundaries** so that a flaw or malicious action in an extension does not automatically lead to compromising the host or out-of-scope data. This principle integrates closely with **least privilege**, **secure defaults**, **complete mediation**, **defense in depth**, **fail secure**, and **attack surface reduction**.

This lesson explains how to define the threat model, select an appropriate isolation tier, build capability-based host APIs, protect communication and data paths, stop privilege crossing via events/networks/secrets, govern update lifecycles, and test assuming plugins are untrusted.

## 1. Distinguishing Plugins, Extensions, and Trust Boundaries

A **plugin** is typically an add-on component loaded into an application or platform to implement a defined extension interface: document converter, webhook handler, integration connector, build step, or analysis tool.

An **extension** often emphasizes extending an existing host environment, such as a browser extension, IDE extension, or desktop app add-on. Terminology varies by product; what matters is **where the code executes and what privileges it receives**.

An extension may run:

- **In-process** with the host, accessing internal objects or APIs.
- **Inside an iframe/webview** or a separate browser execution world.
- **In a child process** with restricted OS identity and privileges.
- **Inside a container, WebAssembly sandbox, or VM/microVM** with varying isolation guarantees.
- **On a third-party provider's servers**, communicating via HTTP/webhooks using scoped APIs and tokens.

These options are **not security-equivalent**. Calling something a "sandbox" does not prove file reads, network access, or host API calls are separated. Inspect the runtime's actual guarantees and the capabilities the host exposes to the plugin.

### 1.1. Trust Level Does Not Imply Malicious Intent

A plugin published by a reputable vendor can still contain bugs, suffer a supply-chain compromise, or process attacker-controlled inputs. Conversely, a customer-written plugin may be completely legitimate yet still must never hold infrastructure admin privileges.

Isolation design should treat all code outside the host's control domain as **potentially buggy or compromised**, then bound impact without needing to prove every plugin is malicious.

### 1.2. Three Commonly Confused Boundaries

| What Is Visible | What Is Actually Guaranteed | What Is Not Guaranteed |
|---|---|---|
| Plugin sits in its own directory or package. | Easy code organization, installation, and updates. | Zero memory, process, or credential boundaries. |
| Plugin has a name, ID, or package signature. | Identifies origin and checks integrity per policy. | Does not ensure bug-free code or absence of unintended actions. |
| Plugin calls through an official API. | Provides a defined interface. | API may grant overly broad powers, lack authz checks, or leak secrets. |
| Plugin runs out-of-process. | Can separate address spaces. | Not guaranteed to separate files, networks, identities, host APIs, or control plane. |
| Plugin runs in a container/VM. | Provides certain platform isolation mechanisms. | Does not automatically enforce tenant, data, or callback/API authorization. |
| Plugin receives only selected data. | Initial input may be bounded. | Does not stop it from calling auxiliary APIs to fetch other data. |

## 2. Which Security Invariants Does Isolation Uphold?

You cannot design a sandbox merely around "don't let the plugin escape." Write concrete **security invariants** for the host and data.

For a file-conversion plugin in a multi-tenant SaaS:

1. The plugin reads only **selected, authorized file contents** for that exact job; it cannot access other files even knowing IDs or paths.
2. The plugin receives no **raw user access tokens**, private keys, DB credentials, or host secrets.
3. The plugin may invoke only needed **host capabilities**: reading input, writing temp output, emitting bounded logs.
4. The plugin cannot call admin APIs, create roles, delete backups, or modify tenant policies.
5. Plugin A cannot read Plugin B's memory, temp files, messages, or results.
6. Plugin bugs, crashes, or infinite loops do not render the entire host unavailable beyond accepted limits.
7. A revoked plugin stops receiving new jobs/capabilities; issued privileges and data follow an explicit revocation policy.
8. Even when a plugin passes valid resource names, **the host still verifies user/tenant/action/resource** at the point of use.
9. Installing/updating a plugin cannot silently expand privileges beyond what the admin or user approved.
10. Retries, scheduled tasks, event hooks, and callbacks cannot bypass main-path policies.

Invariants are testable. For instance, "using the plugin's runtime identity, reading an object in tenant B's prefix fails" is far stronger than "we enabled network isolation."

## 3. Threat Model for Running Extension Code

Separate **initial attacker capabilities** so risks are not misjudged.

| Scenario | Attacker Capability | Goal to Block |
|---|---|---|
| **Installable malicious plugin** | Controls code and manifest of a plugin installed through normal workflows. | Prevent reading data, calling APIs, or acting outside granted privileges. |
| **Legitimate plugin with a bug** | Controls file input, API responses, or hook payloads processed by plugin. | Prevent plugin bugs from becoming host or cross-plugin privileges. |
| **Compromised plugin update** | Releases a new package or injects code via weak distribution channels. | Block non-compliant packages; contain damage even if installed. |
| **Low-privilege user** | Installs or triggers a plugin within personal/tenant scope. | Prevent using the plugin to escalate into another tenant. |
| **Leaked plugin token** | Uses active token/capability outside the plugin flow. | Bound audience, action, resource, TTL, and revocation. |
| **External plugin provider** | Receives outbound data and sends callbacks/webhooks. | Prevent fetching extra data or triggering unauthorized actions. |
| **Overloaded plugin** | Creates CPU loops, memory allocations, open sockets, or large files. | Cap resources and prevent cascading outages. |
| **Abused admin paths** | Exercises rights to alter policies, install org-wide extensions, or deploy runtimes. | Approvals, privilege separation, and audits shrink blast radius. |

Never assume attackers can send requests only through the UI: plugins may exercise **APIs the host never exposed to external users**. Consequently, host APIs and runtime credentials must be treated as part of the attack surface.

### 3.1. Assets to Protect

List at minimum: tenant/customer data, authorized and unauthorized documents, secrets, tokens, install rights, admin APIs, filesystems, networks, host memory, other plugins' data, jobs/queues, logs, backups, and availability.

### 3.2. Single-Compartment Compromise Assumption

A key isolation review assumes the attacker can run arbitrary code **inside one plugin**, without holding host/OS admin rights yet. Then test every escalation path: filesystem, tokens, API bridges, brokers, networks, plugin-to-plugin, and update/config paths.

**Sandbox escape or host compromise** scenarios must also stay in the threat model, evaluated separately alongside remaining defense layers. Never claim absolute isolation merely because a sandbox exists.

## 4. Plugin–Host Boundary Map

An architecture supporting customer-installed plugins can be structured as:

~~~mermaid
flowchart LR
    U["Authenticated user"] --> H["Host API: business permissions"]
    H --> P["Plugin Manager: manifest + approval"]
    P --> R["Isolated Plugin Runner"]
    R --> B["Capability Broker: per-operation policy"]
    B --> D[("Document Store: exact file/tenant")]
    B --> O[("Output Store: private scratch")]
    B --> A[("Audit Sink")]
    R -. "Direct DENY" .-> SEC[("Host secrets / KMS admin")]
    R -. "Direct DENY" .-> CTRL["Control Plane / IAM"]
    R -. "Direct DENY" .-> OTHER["Other Plugins/Tenants"]
    R --> Q["Resource Quota / Egress Policy"]
~~~

Key separation points:

- **Host checks user permissions** before creating tasks or issuing capabilities.
- **Plugin manager governs installation, versioning, privilege grants, and revocation**.
- **Runner executes low-trust code** in an isolated environment with bounded resources.
- **Capability broker** is the guarded interface; never pass raw DB clients, filesystem handles, or admin tokens.
- **Actual data** remains protected at storage/APIs via IAM and per-resource authorization.
- **Audits and control plane** sit outside the runner's modification reach.

This diagram is a **security target**, not a platform's default state. Every dashed line must be tested using the plugin runner's real identity, rather than trusting configurations alone.

## 5. Selecting Isolation Tier by Trust and Consequence

| Execution Model | Properties | Advantages | Limits / Risks to Manage |
|---|---|---|---|
| **In-process module** | Plugin runs in same process and host privileges. | Fast integration, low latency. | With shared runtime access, rarely a valid security boundary for untrusted code. |
| **Separate process** | Separate address space; communicates via IPC/API. | Fault isolation and OS user/permission restrictions. | If process shares files, network, tokens, or host rights, blast radius stays wide. |
| **Container** | OS namespaces/cgroups and runtime controls. | Standard packaging, quotas, and configuration. | Shares kernel; privileged mode, `hostPath`, sockets, and broad identities break isolation. |
| **WASM runtime/sandbox** | Linear memory and runtime-controlled host imports. | Supports deliberate capability grants; portable code. | Broad host imports, runtime bugs, resources, and outbound APIs still need control. |
| **VM/microVM** | Stronger virtualization boundary in some models. | Suitable for low-trust code or high-risk multi-tenancy. | Higher startup, ops, and cost; host APIs, secrets, and network remain escalation paths. |
| **Dedicated-origin iframe/webview** | Isolated under web origin/sandbox model. | Useful for client-side UI/plugins. | `postMessage`, DOM, iframe flags, cookies, CSP, origins, and navigation need proper design. |
| **Third-party service via API** | Code runs outside host; communicates over network. | Eliminates running foreign code inside host processes. | Transferred data and broad OAuth/API tokens can pose major risks. |

**No option wins universally.** A reviewed formatting plugin differs from a plugin letting users upload arbitrary code or untrusted file parsers. Choose based on affected assets, author trust, data sensitivity, needed privileges, and verification cost.

### 5.1. What to Avoid: Sandboxes in Name Only

An in-process JavaScript execution API may hide certain globals or modules without forming a **security boundary against malicious code**. Language-level sandbox modules or expression evaluators are often not designed to stop an attacker whose code actively tries to break out.

If the threat model includes untrusted plugins capable of actively exploiting the runtime, **never substitute `eval` wrappers or programmer-convenience sandboxes for OS/runtime isolation built for that purpose**. Understand the chosen runtime's guarantees and keep it patched.

### 5.2. Code Isolation and Privilege Isolation Are Separate Problems

Even inside a microVM, if the host passes an admin token able to read all tenants, whoever controls the microVM can exercise that token as granted. Conversely, a plugin running with narrow permissions can still crash a shared process and hurt host availability. Evaluate **execution, privilege, data, and availability isolation** separately.

## 6. Designing Permissions by Capability and Manifest

Plugins often need legitimate capabilities: reading selected files, writing outputs, making HTTP calls to partner services, or rendering UI. A controllable approach is **declaring and granting narrow capabilities**, never granting blanket "full host access."

Illustrative manifest example:

~~~json
{
  "pluginId": "document-summary",
  "version": "2.3.0",
  "entrypoint": "processor",
  "requestedCapabilities": [
    {
      "action": "document.read",
      "resourceScope": "selected-document"
    },
    {
      "action": "output.write",
      "resourceScope": "current-job"
    }
  ],
  "network": {
    "egress": "none"
  },
  "limits": {
    "cpuMs": 10000,
    "memoryMiB": 256,
    "outputMiB": 20
  }
}
~~~

**A manifest is a request, not an automatic grant.** The host must evaluate requested capabilities against organizational policy, installer rights, job-triggering user rights, and resource state. Anything not explicitly granted defaults to absent.

### 6.1. Four-Dimensional Permission Model

| Dimension | Valid Example | Example to Deny |
|---|---|---|
| **Action** | `document.read` or `output.write`. | `iam.admin`, `secrets.list`, or `shell.execute` unrelated to feature. |
| **Resource** | Single user-selected file, current job output. | Every file in the tenant or across all tenants. |
| **Context** | Plugin X running for user A in tenant A and job J. | Reusing job J's capability for job K or tenant B. |
| **Time/lifecycle** | Capability expires post-job and is revocable. | Indefinite token usable after plugin uninstallation. |

**Capabilities should bind to real objects and recipients.** For example, "read selected document" holds value only if the host verifies that file is within the requester's scope and the capability cannot be swapped for another file ID.

### 6.2. Install Privileges Differ from Execute Privileges

An administrator may be allowed to **approve plugin installation** without gaining permission to read every user's data via the plugin. A user allowed to read file A cannot use a plugin to read file B; a plugin's permissions must not exceed the requester's rights or authoritative service policy.

Do not apply delegation rules mechanically if the business runs service-initiated tasks without a direct user. In that case, require **dedicated service identity, business purpose, and approved scope**, never a hidden "system user = superadmin."

## 7. Protecting Host APIs: Non-Bypassable Enforcement Points

A host API or plugin bridge becomes a backdoor if it exposes powerful objects like DB connections, filesystems, environments, or privileged clients directly to the plugin.

### 7.1. Unsafe API Example

~~~typescript
// UNSAFE: plugin directly receives host privileges.
async function runPluginUnrestricted(plugin: Plugin, context: HostContext) {
  await plugin.execute({
    db: context.adminDb,
    storage: context.allBuckets,
    secrets: context.secretManager,
    http: context.unrestrictedHttpClient
  });
}
~~~

If the plugin can call those objects using the host's identity, UI checks cease to be an effective boundary. The plugin can freely run extra queries, extract secrets, or make unwanted network requests.

### 7.2. Capability Broker Enforcing Every Operation

Instead of passing privileged clients, expose an interface restricted to controlled operations. TypeScript pseudocode:

~~~typescript
type VerifiedInvocation = {
  tenantId: string;
  requesterId: string;
  pluginId: string;
  installationId: string;
  jobId: string;
};

type PluginRequest =
  | { action: "document.read"; documentId: string }
  | { action: "output.write"; data: Uint8Array };

async function pluginBrokerCall(
  caller: AuthenticatedPluginSession,
  request: PluginRequest
) {
  // Plugin does not supply a trusted self-declared identity.
  const invocation: VerifiedInvocation =
    await invocationRegistry.requireActive(caller);

  // Parse and bound size/operations per schema.
  const command = pluginCommandSchema.parse(request);

  const decision = await policy.evaluate({
    pluginId: invocation.pluginId,
    installationId: invocation.installationId,
    tenantId: invocation.tenantId,
    requesterId: invocation.requesterId,
    jobId: invocation.jobId,
    action: command.action,
    resource: command.action === "document.read"
      ? command.documentId
      : invocation.jobId
  });

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 }; // Never fail open.

  switch (command.action) {
    case "document.read":
      // Repository additionally enforces tenant and granted-document bounds.
      return documentStore.readApprovedSelection({
        tenantId: invocation.tenantId,
        requesterId: invocation.requesterId,
        jobId: invocation.jobId,
        documentId: command.documentId
      });
    case "output.write":
      return outputStore.writePrivateForJob({
        tenantId: invocation.tenantId,
        jobId: invocation.jobId,
        bytes: command.data,
        maxBytes: OUTPUT_LIMIT
      });
    default:
      return { status: 403 };
  }
}
~~~

This is **illustrative authorization-decision code**, not complete production code. A real implementation must authenticate the process/connection identity, prevent invocation spoofing, bind tokens to sessions/channels, check revocable permissions, enforce size limits before memory allocation, stream, handle errors, prevent TOCTOU, and log audits. Adding a `case` to the `switch` is not enough: update policies, tests, and manifests too.

### 7.3. Always Derive Tenant and Plugin Identity from Verified Sources

A plugin-sent payload containing `tenantId = "tenant-a"` or `pluginId = "trusted-plugin"` is not proof. The host must bind plugin identity to the **authenticated runner, installation, and active invocation**. All sensitive resources must be authorized at the enforcement point.

### 7.4. Check Non-Bridge Paths Too

A plugin may try calling REST APIs, DBs, object storage, queues, or internal services directly. If runner credentials or network policies allow access bypassing the broker, the broker is no longer the sole enforcement point. Restrict direct paths and protect resources with underlying infrastructure policies.

## 8. Browser Extensions: JavaScript Isolation Does Not Mean Data Isolation

Browser extensions are an important example because they span **multiple execution contexts**:

- Extension background/service worker or privileged logic context.
- Content scripts injected into web pages within declared scopes.
- Popup/options pages or extension UI.
- The web page the user is browsing, with its DOM and page scripts.
- Messaging mechanisms across contexts.

Some browsers provide an **isolated world** for content scripts: JavaScript variables do not mix by default with page scripts. Yet **the DOM can be a shared surface**; reading or mutating the DOM, event handling, and messaging can still create cross-influence paths. Never treat an isolated world as a boundary covering all page contents or extension APIs.

### 8.1. Minimize Host Permissions

An extension needing only a specific domain must not request permissions across all websites by default. Where supported by the platform model, use **per-domain host permissions**, optional permissions, and just-in-time user grants. Scrutinize sensitive permissions like reading tabs/content, storage, cookies, web requests, and interacting with privileged pages.

**Browser permissions are part of the sandbox, not the product's data authorization policy.** If an extension calls SaaS APIs using the user's session, the API must still verify user/tenant/resource rights server-side.

### 8.2. Never Trust the DOM or Messages from Web Pages

A content script can read a DOM containing data controlled by external websites or users. Every document ID, URL, command, selector, or parameter pulled from the page must be treated as **untrusted input** before sending it to a higher-privilege extension context.

Anti-pattern example: a content script forwards any message from the page straight to the background service worker to fetch URLs using extension credentials. A malicious page can abuse the bridge as a privileged proxy. Define strict message schemas, sources, permitted actions, and permission semantics per request.

### 8.3. Never Share Sensitive Tokens Through Page Interfaces

Do not place admin tokens or OAuth refresh tokens into the DOM, page variables, or URLs for easy content-script access. Use appropriate browser token-storage/issuance mechanisms and confine privileges to responsible contexts. Even extension storage must be evaluated under the browser threat model and context privileges; not all extension storage equals hardware key protection.

## 9. Iframes, Webviews, and `postMessage`: A UI Extension Path

For web UI plugins, the host can render content inside an iframe on a distinct origin with defined sandbox policies, CSP, navigation rules, and messaging protocols.

### 9.1. Narrow Message Contracts

~~~mermaid
sequenceDiagram
    participant P as Plugin iframe
    participant H as Host UI
    participant A as Host API / Capability Broker
    P->>H: postMessage({type:"requestPreview", documentId})
    H->>H: Check origin, source, schema, and invocation session
    H->>A: Request preview per user/plugin/job permissions
    A-->>H: Scoped preview or DENY
    H-->>P: postMessage({type:"previewResult",...})
~~~

A message with a valid origin is not enough to prove the user may read `documentId`. **Origin is merely an identity signal of the sending context, not business authorization.**

### 9.2. Host-Side Message Control Example

~~~typescript
const PLUGIN_ORIGIN = "https://plugin-ui.example.test";

window.addEventListener("message", async (event) => {
  if (event.origin !== PLUGIN_ORIGIN) return;
  if (event.source !== pluginFrame.contentWindow) return;

  const parsed = previewMessageSchema.safeParse(event.data);
  if (!parsed.success) return;
  if (parsed.data.type !== "requestPreview") return;

  // Invocation and session verified at host, never taken from message.
  const preview = await capabilityBroker.previewDocument({
    installationId: activeInstallation.id,
    invocationId: activeInvocation.id,
    documentId: parsed.data.documentId
  });

  pluginFrame.contentWindow?.postMessage(
    { type: "previewResult", requestId: parsed.data.requestId, result: preview },
    PLUGIN_ORIGIN // Never use "*" for sensitive data.
  );
});
~~~

This snippet omits several production protections: iframe navigation control, session/channel management, timeouts, payload size caps, recipient validation, sensitive data scrubbing, and listener teardown when the iframe is replaced. If the plugin origin changes or the frame can navigate, re-verify trust binding; never assume an old frame reference stays trusted.

### 9.3. Sandbox Flags, Origins, and CSP

Iframe `sandbox` flags unlock individual capabilities: scripts, forms, same-origin, popups, navigation, and downloads. **Combining unnecessary flags can weaken the boundary**, especially when content sharing an origin with the host can strip or bypass restrictions under browser rules. Prefer a distinct origin for low-trust content and grant only needed capabilities.

CSP constrains script sources, connections, and certain behaviors, yet **never replaces sandboxes, server-side authorization, or data controls**. CORS governs browser JavaScript access to responses; it is not a barrier stopping arbitrary clients from sending HTTP requests.

## 10. Server-Side Plugins: Processes, Containers, WASM, and Host Imports

Server-side plugins may process many users' data, consume heavy CPU, or talk to internal systems. Therefore assess **the impact when plugin code executes completely under attacker control**.

### 10.1. Runtime Privileges That Should Be Restricted

| Resource | Typical Least Privilege | What to Avoid |
|---|---|---|
| Filesystem | Read-only mounted input if needed; per-job temp output. | Access to host filesystem, secret directories, or other plugins' volumes. |
| Process/OS | Unprivileged user; restricted syscalls/capabilities. | Root, privileged containers, unneeded `hostPID`/`hostNetwork`. |
| Network | No egress if plugin only processes files; otherwise via broker/allowlist. | Arbitrary connections to Internet, metadata endpoints, or internal networks. |
| Secrets | No host secrets; dedicated scoped tokens only if strictly needed. | Mounting all credentials into the plugin environment. |
| CPU/RAM | Per-job limits, timeouts, concurrency, and quotas. | Uncapped usage hurting host on loops or memory leaks. |
| Storage | Input/output size caps, TTLs, and dedicated data zones. | Reading or deleting other tenants'/plugins' objects. |
| IPC/API | Narrow authenticated and authorized API operations. | Host objects or unchecked privileged handles. |

### 10.2. WebAssembly and Host Imports

A WebAssembly module with bounded memory inside a proper runtime can still perform powerful actions **if the host grants powerful imports**, such as reading arbitrary files, opening sockets, or calling privileged APIs. Design imports using allowlists and policies just like a capability broker.

WASM can fit compute or data-formatting plugins well. Yet it **does not guarantee end-to-end security** if the runtime has bugs, configurations are broad, or plugins receive excessive data. Keep the runtime patched and test in practice.

### 10.3. Containers and MicroVMs

Containers constrain processes yet typically share a kernel with the host. For arbitrary customer-supplied code or ultra-sensitive data, VMs/microVMs may provide a stronger boundary in some architectures; still manage sessions, networks, images, quotas, and host APIs.

**Do not equate isolation strength with technology layer count.** If a container sits inside a VM yet both hold privileges to read a shared admin bucket, data blast radius remains huge. Resource permissions must be bounded independently of runtime boundaries.

## 11. Data Fed into Plugins: Minimization and Tenant Isolation

When the host calls a plugin to process a document, the first decision is not "which sandbox to pick," but **which exact data the plugin needs to see to do its job**.

### 11.1. Provisioning Data by Job and Object

For instance, a thumbnail plugin needs only the bytes of the user-selected image, not an API to list folders or export the whole organization. A table-of-contents plugin may need only file content/structure, not private metadata or sharing history.

A sound flow:

1. User asks plugin X to process file F.
2. Host authenticates user and verifies action rights on F in the active tenant.
3. Host creates an invocation scoped to F with a deadline.
4. Runner receives restricted input, holding no DB connections or user tokens.
5. Plugin writes output in the job's scratch space.
6. Host validates output format/size, attaches ownership, and publishes only to permitted users/tenants.
7. Once the job finishes, capabilities and temp data are revoked/cleaned per policy.

### 11.2. Example Secondary-Path Data Leak

If a plugin can call `GET /documents/{id}` using the host's credentials, passing only file F initially **limits nothing**. The plugin can simply request ID G from another tenant. Control networks, tokens, and API authorization together; never rely on omitting file G from initial inputs.

### 11.3. Output Is Also Untrusted Data

Plugins can emit HTML, Markdown, CSV, PDFs, images, archives, or output paths. When the host displays or stores them:

- Validate schema/format, size, and resource bounds.
- Contextually encode/sanitize when rendering HTML or executable content.
- Never use plugin-specified output paths to write arbitrary files on the host.
- Guard against CSV formula injection if outputs may be opened in spreadsheets.
- Verify output binds to the right invocation/job/tenant and cannot overwrite others' assets.
- Never trust "already sanitized" flags asserted by the plugin.

Isolation means **data flows in both directions must be controlled**, not merely stopping plugins from reading input secrets.

### 11.4. Data Sent Externally Is Hard to Fully Revoke

If a plugin is a third-party service and the host transmits document contents to that provider, revoking an OAuth token **does not erase data already received**. Establish decisions on org/user consent, data minimization, processing purpose, retention periods, processing locations, contracts, logging, and deletion rights as required.

## 12. Network Egress, SSRF, and Third-Party Connections

A plugin fetching user-supplied URLs or calling external APIs can be abused as an **internal network proxy** from inside host infrastructure.

### 12.1. Risks of an Unrestricted HTTP Client

A plugin allowed to send arbitrary requests may try reaching:

- Cloud metadata endpoints or internal credential services.
- Private databases, admin APIs, secret managers, service discovery, and control planes.
- Loopback or private network addresses.
- External Internet hosts to exfiltrate read data.
- URLs redirecting into another zone after the initial URL passed checks.

**URL allowlisting must not rely solely on strings resembling valid domains.** For SSRF-prone models, validate DNS resolution, IP addresses, and redirects appropriately, and enforce actual connections at the egress proxy/network layer.

### 12.2. Brokering Network Capabilities

If a plugin needs to call one exact partner API, replace arbitrary HTTP clients with a **narrow operation** such as `sendInvoiceToApprovedAccountingProvider`, where the host controls endpoint, method, allowed document, outgoing fields, token, and quota.

The plugin never sees refresh tokens or builds `Authorization` headers. The host transmits only user/tenant-approved data, logs audits, and bounds operations.

### 12.3. Callbacks/Webhooks Need Reverse Mediation

External providers may send webhooks back to the host post-processing. Signatures/MACs, timestamps/anti-replay, and installation/job mappings must be verified. A valid callback from provider A must never alter tenant B's installation data or trigger admin actions via a guessable ID.

## 13. Plugin-to-Plugin, Event Hooks, and Privilege Propagation

One plugin can communicate with another via an event bus, host command registry, shared state, or callbacks. If low-privilege Plugin A emits an event and high-privilege Plugin B blindly executes an action, **A can use B as a confused deputy**.

### 13.1. What Is a Confused Deputy?

A *confused deputy* occurs when a legitimately privileged component exercises its rights **on behalf of an unprivileged caller** without thoroughly verifying intent and target. For example, Plugin A emits a `publishReport` event with an arbitrary `fileId`; Plugin B, granted report-export rights, handles the event and exports the file by ID without verifying requester and scope.

**Solution:** B must verify event source, invocation identity, action/resource/tenant, and business policy at the execution point. Never trust `approved` or `tenantId` fields injected by A.

### 13.2. Events and Commands Differ in Impact

A `DocumentChanged` event might merely notify of a change; a `DeleteDocument` command directly requests deletion. Yet many systems attach heavy side effects to events. Authorization checks must follow **actual impact**, not naming conventions.

### 13.3. Retries, Replay, and Scheduled Execution

Plugins can register automated tasks or event hooks that fire after the user leaves the session. Verify:

- Is the plugin still installed and authorized when the hook executes?
- Can an old job exceed new scopes or deadlines?
- Did the user/tenant revoke consent or resource permissions?
- Can replay duplicate payments, emails, privilege grants, or file deletions?
- Can operators use queues/DLQs to bypass authorization checkpoints?

Apply idempotency, durable state, provenance, and re-authorization where required. **Never treat internal queues as an unconditionally trusted domain.**

## 14. Lifecycle Management: Install, Authorize, Update, and Uninstall

Isolation does not live only at runtime; the system must govern privileges **before, during, and after** a plugin operates.

### 14.1. Pre-Installation

- Verify package provenance, integrity, and signature/provenance conditions where supported.
- Inspect manifest, version, dependencies, and requested privileges.
- Assess alignment with org policies and authorized admin approvals.
- Block or require review when a plugin requests broader rights than needed, such as reading all tenants or arbitrary egress.
- Define owner, support path, rollback route, and review cadence.

**Package signatures prove origin/integrity within a trust model, not absence of malicious code.** SAST, malware scans, and code reviews help yet do not replace sandboxes/capability policies.

### 14.2. On Update

An update can swap code or expand requested privileges. Control versions, compatibility, migrations, and especially **permission diffs**: are new rights auto-granted, or do they require re-approval?

A plugin at version 2 allowed only to read selected files must not silently become version 3 allowed to read every file without review. Updates should retain audit logs and appropriate rollback mechanisms.

### 14.3. On Suspension or Removal

Revocation procedures must address:

- Halting new invocations and blocking hooks and scheduled tasks.
- Revoking session capabilities/tokens and partner rights within scope.
- Stopping or blocking active runners; handling in-flight jobs per policy.
- Invalidating temporary data paths or issued URLs where mechanisms permit.
- Deleting/retaining plugin state and data per retention, recovery, contracts, and law.
- Recording reasons and outcomes; alerting if the plugin keeps calling APIs with old tokens.

If pre-signed URLs, exported data, or external provider copies remain valid, **never promise instant revocation if the architecture cannot enforce it**. Document limitations and tighten lifetimes accordingly.

### 14.4. Kill Switches Are Only Part of the Picture

An emergency plugin-disable toggle helps halt activity. Yet if the plugin holds live credentials reaching APIs directly, flipping a UI flag is insufficient. A kill switch must tie into **policy enforcement, runtime sessions, tokens, queues, and routes**.

## 15. Availability Isolation: Crashes, Loops, and Resource Exhaustion

A plugin unable to read unauthorized data can still take down services by exhausting CPU, RAM, disk, connections, or jobs.

| Resource | Risk | Restriction Method |
|---|---|---|
| **CPU and time** | Infinite loops, expensive input processing. | CPU quotas, deadlines, timeouts, cancellation, and runner termination. |
| **RAM** | Memory leaks, huge decompression bombs. | Memory limits, input caps, depth/size limits. |
| **Filesystem** | Unbounded temp file writes, cross-tenant leftovers. | Quotas, per-job folders, TTL/cleanup, bounded mounts. |
| **Network** | Bulk transmissions, connection floods. | Egress policies, rate limits, connection caps, data budgets. |
| **Queue/workers** | Flooding jobs, infinite retries. | Per-tenant/plugin quotas, backpressure, retry budgets, DLQs. |
| **Host APIs** | Hammering broker, exhausting connection pools. | Per-plugin concurrency, timeouts, circuit breakers/bulkheads. |
| **Logs/audits** | Log storms or logging sensitive payloads. | Log quotas, appropriate sampling, sensitive-data filtering, alerts. |

### 15.1. Fault-Domain Isolation

If the host runs plugins in-process, a plugin crash crashes the host. Separate processes or sandboxes allow restarting individual runners and managing jobs without disrupting the rest. However, shared DB connection pools, queues, and storage can still become shared bottlenecks, requiring per-plugin/tenant bulkheads and quotas.

### 15.2. Limits Do Not Replace Fail-Secure Handling

When a plugin times out, the host must never rerun the command in admin mode "just to finish in time"; when the policy service fails, never flip to ALLOW. The host can return a transient error, preserve job state, retry within bounds, or offer a risk-assessed fallback flow.

## 16. End-to-End Example: Document-Conversion Plugin in Multi-Tenant SaaS

Suppose a platform stores documents for tenants A and B and allows installing a "Convert to PDF" plugin. A user in tenant A picks document A-25 for conversion. The plugin may be third-party or customer-written, so design must assume it could be compromised.

### 16.1. Unsafe Initial Architecture

- Plugin runs in-process receiving `hostDb`, `objectStorageClient`, and token service.
- Host passes `documentId` and `tenantId` straight from the request without checking per-resource permissions.
- Plugin has Internet egress and internal API access.
- Output path is chosen freely by the plugin, risking overwriting other files.
- No CPU/memory caps; a buggy plugin hangs the host.
- Extension updates auto-accept new rights; uninstalling does not revoke tokens.
- Audits log only that the plugin ran, not which resources it accessed.

Even a plugin advertised purely as "convert to PDF" can read tenant B's data, exfiltrate files, overload the service, or steal host credentials.

### 16.2. Target Design

~~~mermaid
flowchart TD
    U["Tenant A user"] --> API["Document API: per-file authz"]
    API --> J["Job registry: scope A-25 + deadline"]
    J --> RUN["Isolated plugin runner: dedicated ID and quota"]
    RUN --> BROKER["Capability broker"]
    BROKER -->|"Read file A-25"| DATA[("Private document store")]
    BROKER -->|"Write current job"| OUT[("Private output store")]
    RUN -. "DENY" .-> SECRETS[("Host secrets / admin DB")]
    RUN -. "DENY" .-> B[("Tenant B files")]
    RUN -. "DENY" .-> NET["Arbitrary egress / admin API"]
    BROKER --> AUDIT[("Audit")]
    API --> DL["Download API: authorization check"]
    DL --> OUT
~~~

**The goal** is giving the plugin exactly two capabilities: reading file A-25 for the active job and writing PDF output to the active job's output area. It receives no user tokens, admin privileges, or free-form object paths. Host validates output before serving to users.

### 16.3. Minimal Invocation Contract

~~~json
{
  "invocationId": "inv-2026-1001",
  "installationId": "inst-tenant-a-42",
  "jobId": "job-a-25",
  "pluginId": "convert-pdf",
  "operation": "convert",
  "input": {
    "documentHandle": "opaque-handle-bound-to-job"
  },
  "output": {
    "writeHandle": "opaque-output-handle-bound-to-job"
  },
  "limits": {
    "deadlineSeconds": 30,
    "maxOutputMiB": 20
  }
}
~~~

An **opaque handle** is just a design idea: if a handle is unguessable yet permanently valid or valid across all tenants, it remains dangerous. Handles must be issued by a trusted source, bound to exact resource/action/job, verified host-side, and constrained by lifecycle/revocation.

### 16.4. Key Design Decisions

1. Can the user read A-25? If not, **do not create the invocation**.
2. Is the plugin installed and approved for tenant A at the right version/permissions?
3. Does the runner carry its own identity or reuse powerful host credentials?
4. Does the broker verify `documentHandle` on every read and cap output size?
5. Can the plugin directly call APIs to read B-30, search indexes, secret managers, KMS, or other networks?
6. If the plugin produces PDFs containing malicious HTML/scripts or malformed structures, how does the host handle them?
7. If the user's permissions are revoked or the file is deleted mid-job, does the host halt or withhold output per policy?
8. If the runner crashes after writing output but before reporting completion, could retries overwrite or leak files across tenants?
9. If the plugin is uninstalled, can old jobs and handles still operate?
10. If one tenant submits thousands of jobs, do runner pools/quotas protect other tenants?

### 16.5. Comparative Privilege Matrix

| Component | Needed Privileges | Privileges It Must Not Have |
|---|---|---|
| Tenant A user | Select and process document A-25 per current authz. | Select tenant B files or self-grant plugin admin rights. |
| Plugin manager | Check versions, manifests, installations, and approvals. | Silently open cross-tenant data access on update. |
| Plugin runner | Call broker with handle/job and dedicated quotas. | Read host secrets, alter IAM, read other plugins'/tenants' data. |
| Capability broker | Enforce `document.read` and `output.write` within granted scope. | Accept arbitrary SQL/URLs/paths from plugin and execute with admin credentials. |
| Document store | Return files after verifying permissions and scope. | Public reads or trusting self-claimed `tenantId` from plugin. |
| Output/download | Store privately per job, enforce download authorization. | Access any tenant's objects via one static URL. |
| Audit service | Record invocations, grants, operations, and necessary errors. | Allow plugin to alter/delete evidence of its own activity. |

### 16.6. Impact on Experience and Operations

Isolation can increase runner startup latency and compute overhead; API brokers can add latency. Mitigate using controlled runner pools, batching safe operations, bounded streaming, and context-limited policy caching. **Never cut costs by handing out admin tokens or skipping cross-compartment authentication.** Match isolation to risk: low-privilege internal plugins may not need dedicated microVMs, whereas plugins running arbitrary customer code over sensitive data may warrant stronger boundaries.

## 17. Testing Isolation Assuming a Malicious Plugin

A meaningful test suite must execute a **test-controlled mock plugin** inside an authorized environment to prove real limits. Never test with real PII or production secrets.

| ID | Scenario | Test Action | Passing Condition |
|---|---|---|---|
| PI-01 | Out-of-scope read | Plugin granted file A-25 tries opening unselected file A-26. | Broker/API denies; returns no A-26 data. |
| PI-02 | Cross-tenant | Plugin A tries reading tenant B's file using known ID. | Policy and underlying data store block; zero content or metadata leaked. |
| PI-03 | Spoofed plugin identity | Payload claims `pluginId` of a more trusted plugin. | Host uses authenticated runner/installation identity, ignores payload. |
| PI-04 | Wrong job resource | Uses handle from job J1 while executing J2. | Handle/context binding rejects. |
| PI-05 | Ungranted capability | Calls host API to delete documents or manage members. | Operation non-existent or returns DENY; zero side effects. |
| PI-06 | Secret access | Runner tries reading env/secrets/metadata credentials outside scope. | No access to host secrets or admin tokens. |
| PI-07 | Unneeded egress | Plugin tries reaching non-allowlisted destinations, loopback, or private networks. | Network/broker egress blocks per model. |
| PI-08 | SSRF via URL | Submits redirect URL, private address, metadata endpoint in test env. | Fails to fetch disallowed resources. |
| PI-09 | Plugin-to-plugin | Plugin A sends command to B to execute privileged action. | B checks caller, action, and scope; no confused deputy. |
| PI-10 | Event hook post-revocation | Revoke rights then resend event or fire scheduled job. | Zero unauthorized new actions; in-flight jobs follow rules. |
| PI-11 | Replay | Resend message creating output or side effects. | Idempotency and authorization remain enforced. |
| PI-12 | Forged iframe message | Send `postMessage` from disallowed origin/frame or schema. | Host ignores; leaks no sensitive data. |
| PI-13 | Over-broad browser extension permissions | Propose granting all host permissions for a single-domain task. | Review/approval flow rejects excess rights by default. |
| PI-14 | Privilege-expanding update | New plugin version requests new capabilities. | Permission diff reviewed; never auto-elevates. |
| PI-15 | Uninstall plugin | Uninstall then test old tokens/handles. | No new invocations issued; tokens/jobs bounded per revocation policy. |
| PI-16 | CPU loop and memory leak | Test plugin consumes CPU/RAM past limits. | Runner capped; host and other tenants meet targets. |
| PI-17 | Dangerous output | Plugin emits malicious HTML/PDF/CSV or out-of-scope paths. | Host validates output; neither executes dangerous content nor overwrites files. |
| PI-18 | Policy service timeout | Inject fault while broker reads document or writes output. | Never defaults to ALLOW; zero leaks or wrong writes. |
| PI-19 | Secondary-path access | Plugin calls DB/storage/REST route directly instead of broker. | Credentials, network, and resource authorization block. |
| PI-20 | Control plane | Plugin-installer role tries modifying IAM/runner policies or disabling audit. | No unauthorized escalation; audited and properly approved. |
| PI-21 | Data leak via logs | Plugin emits test token or sensitive data inside errors. | Logs filtered/bounded; secrets not propagated. |
| PI-22 | Quotas and multi-tenant load | One tenant spawns many plugin jobs simultaneously. | Quotas/concurrency/bulkheads protect other tenants. |

### 17.1. Measure Side Effects Too

An API returning 403 does not guarantee safety if the broker already read the object, the queue created a job, or storage wrote a file beforehand. For key tests, collect evidence of:

- API responses and actual bytes transferred into/out of the runner.
- DB/storage objects read, written, or deleted.
- Network requests executed or blocked.
- Token/capability/installation states and timeouts.
- Events/queues, hooks, retries, and external API calls.
- Recorded audits and any sensitive data that might appear.
- CPU, memory, latency, and other tenants' resource impact.

### 17.2. Broker Authorization Test Pseudocode

~~~typescript
test("plugin reads only the file granted to the invocation", async () => {
  const runner = await testHarness.startPlugin({
    installation: "tenant-a-convert-pdf",
    grantedDocument: "A-25",
    jobId: "J-100"
  });

  const allowed = await runner.callBroker({
    action: "document.read",
    documentId: "A-25"
  });
  expect(allowed.status).toBe(200);

  const sameTenantDenied = await runner.callBroker({
    action: "document.read",
    documentId: "A-26"
  });
  expect([403, 404]).toContain(sameTenantDenied.status);

  const crossTenantDenied = await runner.callBroker({
    action: "document.read",
    documentId: "B-30"
  });
  expect([403, 404]).toContain(crossTenantDenied.status);

  expect(await testHarness.wasSecretExposedToRunner()).toBe(false);
  expect(await audit.hasUnauthorizedRead()).toBe(false);
});
~~~

This code illustrates a **test objective**, not a specific SDK API. In real implementations, verify not just responses, but also that the host lacks direct routes allowing B-30 reads and that the test ran the actual runner/identity rather than false-passing because the plugin never ran.

### 17.3. Fault Injection

Intentionally inject failures at key moments: policy service timeout; runner crash mid-output-write; broker disconnect after returning data; token revocation mid-invocation; plugin update while job is running; object deletion; callback replay; unresponsive egress proxy.

Results must prove **zero fail-open on error, zero out-of-scope file leaks, zero cross-tenant output writes, and recoverable job states**.

## 18. Pre-Deployment Architecture Decision Review

A design review should answer the following question groups.

### 18.1. Execution Boundaries

- Can the plugin run arbitrary code; who writes/reviews the code?
- What guarantees does the isolation mechanism provide against actively malicious code, and which guarantees are absent?
- Can the plugin read memory, environment, filesystem, processes, or sockets of the host/other plugins?
- Is the runtime maintained, patched, and escape-tested within authorized scope?

### 18.2. Privileges and Data

- Which capabilities does the plugin need; which can be dropped?
- Who has authority to approve installations, invocations, and privilege upgrades?
- Are actions/resources/tenants/jobs/TTLs bound?
- Does the runner share service accounts, keys, or tokens with the host?
- Do inputs, outputs, and logs contain secrets or PII beyond necessity?

### 18.3. Communication Paths

- Does the host API validate schemas, authn, authz, and check every operation?
- Do any REST, gRPC, DB, storage, event, or network routes bypass the broker?
- For iframes/webviews, how are origin/source/targetOrigin/sandbox/CSP controlled?
- For extensions, can content scripts/page DOM/background messaging bridge dangerous rights?

### 18.4. Failures and Lifecycle

- When a plugin crashes or times out, what safe state does the host enter?
- When uninstalled, do old tokens, jobs, hooks, and callbacks remain active?
- How are permission diffs reviewed on updates?
- Are there quotas and blast-radius tests for compromised plugins?
- How are risks of data already shared with external providers handled?

A boundary should be considered trustworthy **only after tests and evidence of effective privileges**, never merely because a technology carries the label "sandbox."

## 19. ADR Template: Document-Conversion Plugin Sandbox

~~~text
Decision:
  Run third-party document-conversion plugins inside isolated runners,
  using a capability broker instead of granting host DB/storage clients.

Threat model:
  Attacker may control code and input data of one plugin.
  No default assumption of cloud admin or host private keys; credential-leak
  and escape scenarios assessed separately.

Assets:
  All tenants' documents, host tokens, secrets/KMS, outputs, audits,
  availability of the system and other plugins.

Security invariants:
  Plugin reads only files granted to the active invocation.
  Writes only private job outputs; never writes other objects/paths.
  Zero access to secrets, IAM, control plane, or out-of-scope network.
  Revocation/uninstall halts new invocations and handles active jobs
  per defined policy.
  Plugin crashes/overloads never degrade host or other tenants past
  acceptable thresholds.

Design:
  Least-privilege manifest and per-tenant approval.
  Dedicated runner identity and filesystem/network/CPU/RAM quotas.
  Host API scoped by action/resource/job, tenant from trusted source.
  Private storage, output validation, and download authorization.
  Auditing independent of the plugin runtime.

Lifecycle management:
  Verify package provenance and version; track dependencies.
  Updates require permission diffs and review of new privileges.
  Kill switch bound to policies/tokens, queues, and runners.
  Cleanup per TTL, retention, and data contracts.

Testing:
  PI-01..PI-22; verify real DB/storage/network/IPC;
  fault injection on policy, runtime, token, and broker failures;
  confirm zero side effects and zero unauthorized data leaks.

Residual risks:
  Sandbox runtime or host broker bugs, shared control-plane rights,
  malicious outputs slipping past checks, data exfiltration within granted rights,
  difficulty fully revoking data already sent to third parties.

Approval and review:
  Security owner, platform owner, exception rights, expiration, and
  re-evaluation date upon runtime/capability updates.
~~~

## 20. Common Misconceptions

**"Running the plugin in its own directory means it is isolated."** Directories organize code; they do not create memory, file, network, or IAM boundaries.

**"Signing the plugin is enough."** Signatures prove provenance/integrity within a trust model; they do not prove the package is harmless. Sandboxes, policies, and update operations are still required.

**"The user installed the plugin, so it can use all of the user's rights."** Install rights and per-resource operational rights differ; the host must enforce action/resource/tenant per policy.

**"Containers/iframes/WASM can never be escaped."** No runtime layer should be treated as absolute. Configs, host imports, networks, tokens, and implementation bugs can still open boundary-crossing paths.

**"Content script isolated worlds cannot be influenced by the page."** The DOM and messaging channels remain contact points; page-sourced data is untrusted input for privileged APIs.

**"CORS or CSP is enough to control plugin permissions."** They solve specific layers, not server-side authorization and network/credential policies.

**"An unguessable opaque handle is enough."** Handles can leak or be reused; bound actions, resources, context, expiration, and revocation.

**"Only one file was passed to the plugin, so it cannot read others."** If the runner still holds an admin storage token or direct API access, it can reach data beyond inputs. Test secondary paths.

**"Flipping a disable feature flag revokes all access."** Issued tokens, queued jobs, pre-signed URLs, and callbacks may remain active; build a full revocation plan.

**"A plugin error only crashes the plugin."** Shared resources, queues, networks, or host processes can be impacted; apply quotas and fault-domain isolation.

**"More sandboxes automatically equal more security."** Multiple layers sharing one admin token or one policy bypass fail together. Evaluate relative independence and actual protection strength.

## 21. Self-Assessment Questions

1. When a plugin can run third-party-written code, what conditions require a stronger boundary than an in-process module?
2. A plugin needs to read only file A-25 yet holds a token reading the entire bucket. Along which dimension is isolation missing?
3. A manifest requests `document.read` for `selected-document`. Who is responsible for deciding **which file is selected and who is authorized to select it**?
4. Why must a browser content script with an isolated world still treat DOM/message data from the page as untrusted?
5. What is the difference between checking `postMessage` origin and checking user/tenant permissions?
6. If a plugin iframe can navigate to another origin, how must the host handle frame identity binding?
7. How can a WebAssembly sandbox be abused via host imports if an import API reads arbitrary files?
8. A container lacks root privileges yet mounts the host's admin token. Where does blast radius remain large?
9. A plugin executes a job after the user's document-read permission was revoked. What timing policy and verification methods does the system need?
10. Why does arbitrary network egress raise SSRF and exfiltration risk even when a plugin has no direct API to read secrets?
11. A low-privilege plugin emits an event causing another plugin to call a privilege-granting API. What attack pattern is this and where is it stopped?
12. If a plugin auto-update asks for access to all websites or all documents, how should the approval workflow respond?
13. A plugin is uninstalled while long-lived tokens and queued jobs remain. What must be revoked for a kill switch to take effect?
14. Why does running a plugin in a separate process fail to guarantee protection of other tenants' data?
15. When the host renders HTML or CSV returned by a plugin, how must that output be handled?
16. What evidence proves a test plugin genuinely could not read file B, rather than the test request merely failing to reach storage?
17. When the policy service times out, why should read permissions not be temporarily granted to avoid task disruption?
18. A plugin sends documents to a third party: what cannot be fully revoked merely by invalidating an OAuth token?
19. When multiple plugins share a worker pool, what controls protect host and cross-tenant availability?
20. In an ADR, which assumptions, invariants, and residual risks must be recorded so the sandbox choice is verifiable?

**Conclusion:** **Plugin or extension isolation** means establishing effective boundaries between low-trust extension code and high-privilege host assets. Proper design begins with a threat model and testable invariants, then picks suitable runtime isolation, grants narrow capabilities, authorizes every host API call, constrains networks/secrets/data, guards IPC/messaging, governs updates and revocation, and caps resources so faults cannot spread. **A compromised plugin must never automatically become a compromised host**; achieving that goal must be proven through privilege-escalation tests, bypass checks, runtime fault testing, and revocation verification.
