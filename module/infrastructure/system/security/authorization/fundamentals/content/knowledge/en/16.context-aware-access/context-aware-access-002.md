# Access Location — Safely Bringing Location Signals into Context-aware Access

> **Chapter:** Context-aware access  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Treat access location and network environment as **context attributes** during authorization evaluation, without confusing location signals with identity or sufficient proof to grant access.

An employee is allowed to read internal documents when working in the office. When the employee accesses the same document from a public network during a business trip, should the system treat it identically? If the request is to view a meeting schedule, it may be permitted after normal authentication. If it is to export the entire payroll dataset, the organization may require a managed device, recent multi-factor authentication, a session routed through a controlled network channel, or additional approval.

This belongs to **context-aware authorization**: decisions are made from **subject – action – resource – context**. Within this model, **access location** is a **signal with bounded trust**, such as country inferred from IP, office network, access path via a controlled gateway, or coordinates provided by a device. Each signal has its own provenance, potential inaccuracy, freshness, and risks.

**Never conclude “in the office means allowed” or “IP belongs to country X means the user is definitely in X.”** Location signals are useful for reducing risk or triggering additional checks, but permissions by role, tenant, object, and mandatory conditions must still be satisfied.

After this lesson, learners can:

- Classify **physical location**, **estimated IP location**, **trusted network zone**, and **device-reported location**.
- Evaluate provenance, accuracy, and limitations of location signals, especially across VPNs, proxies, NAT, CDNs, IPv6, and cellular networks.
- Design ABAC/RBAC policies combining location with **action, tenant, resource, MFA, device state**, and object permissions.
- Enforce policies via server-side PEP/PDP; recognize that `Forwarded` and `X-Forwarded-For` are not inherently trustworthy.
- Handle unknown location, stale caches, roaming between networks, step-up authentication, auditing, and privacy.
- Test scenarios involving location spoofing, cross-tenant access, revoked permissions, and API paths bypassing policy.

## 1. What Role Does Access Location Play in Authorization?

*Authentication* determines who the caller is. *Authorization* determines whether that caller is allowed to perform a specific action on a specific resource under current conditions.

Example:

~~~text
subject: u17, authenticated
action: payroll.export
resource: payroll-2026-q4, tenant=t1
context:
  networkZone: corporate
  geoIpCountry: VN
  mfaVerifiedAt: verified timestamp
  deviceManaged: true

decision: PERMIT or DENY, per organizational policy
~~~

**`geoIpCountry=VN` is not enough to grant `payroll.export`.** First, there must be export permission in tenant `t1` on that exact payroll set, an active account, satisfied device/MFA requirements, and no mandatory blocking rules.

Location is typically used for:

- **Restricting access regions:** allowing a sensitive operation only within a defined network/corporate boundary.
- **Risk evaluation:** access from a new place, unfamiliar network, or anomalous location signal may require MFA or extra verification.
- **Enforcing data-scope policies:** some systems restrict sensitive data access through particular network zones or environments.
- **Session control:** a network zone change mid-session can trigger re-evaluation.
- **Audit support:** tracking which location attributes were used in a decision without over-collecting personal data.

Location is **one contextual dimension**, never a substitute for RBAC, ABAC, ACL/ReBAC, tenant isolation, or server-side enforcement.

## 2. Different Types of “Location” Must Not Be Lumped Together

| Signal | Source | What Can Be Inferred | What Is Not Proven |
|---|---|---|---|
| **Source IP determined at trusted edge** | Network connection and trusted proxy chain | Network address observed at the server boundary | Exact physical location of the user |
| **GeoIP country/region/city** | IP geolocation database | Approximate location of the IP/gateway | That the user is actually at that address |
| **Corporate network zone** | CIDR policy, gateway, tunnel, or authenticated network path | Request traversed a network range recognized by the organization | User identity or absolute trustworthiness of the device |
| **VPN/secure gateway** | Connection and gateway authentication evidence | Request traversed a managed channel | That the user is physically at the VPN server's location |
| **GPS/device location** | Browser, OS, device app (if permitted) | Location reported by the device at a point in time | That it was not spoofed or is the user's current location |
| **Device posture** | Device management/assessment system | Whether the device meets management/security criteria | Geographic location |
| **Tenant home region** | System-managed tenant configuration | Region where tenant data is registered/stored | Current location of the request |
| **User-declared location** | Profile or user-submitted body | Self-declared information | Trustworthy enough evidence to grant sensitive permissions |

A serious design flaw is naming all of the above fields `location` and comparing strings, e.g., `if (location === "office") allow`. Without knowing provenance, semantics, and freshness, safe evaluation is impossible.

### Distinguishing Three Questions

1. **Where is the user?** Answers from GeoIP or GPS have only bounded accuracy.
2. **Which network did the request traverse?** This can be verified better if the application controls the gateway and receives trustworthy connection evidence.
3. **Is the user allowed to perform the action?** Only the PDP can conclude this from the policy and full facts, never from location alone.

If a policy requires “a company device over a managed connection,” verify **the device and connection path** rather than trying to use “IP address is near the office” as a proxy.

## 3. Decision Model: Subject, Action, Resource, Environment

An authorization request can be represented as:

~~~text
Decision = evaluate(
  subject,
  action,
  resource,
  environment,
  policyVersion
)
~~~

Here, location belongs to **environment/context**. Example:

~~~json
{
  "subject": { "id": "u17", "accountActive": true },
  "action": "payroll.export",
  "resource": {
    "id": "payroll-q4",
    "tenantId": "t1",
    "classification": "restricted"
  },
  "context": {
    "requestedTenantId": "t1",
    "networkZone": "corporate",
    "geoIpCountry": "VN",
    "locationSignalState": "AVAILABLE",
    "deviceManaged": true,
    "mfaAgeSeconds": 120
  }
}
~~~

This is an **illustrative internal contract**, not a payload for clients to submit themselves. Values such as `accountActive`, the resource's `tenantId`, `networkZone`, or `mfaAgeSeconds` must be determined by an authoritative server-side component.

Mandatory and optional attributes must be defined separately:

| Attribute | Purpose | When Data Is Unavailable |
|---|---|---|
| `subject.id` | Bind permissions to an authenticated identity | Do not grant access on endpoints requiring login |
| `membership.tenantId` | Prevent cross-tenant access | Insufficient basis to ALLOW |
| `resource.tenantId` | Determine the true tenant of the data | Do not rely solely on tenant from URL |
| `networkZone` | Verify network channel requirement for sensitive actions | Never default to `corporate` |
| `geoIpCountry` | Risk signal or region restriction per policy | `UNKNOWN` if untrusted; never infer a favorable region |
| `mfaVerifiedAt` | Verify MFA step close to operation time | Never treat missing as “MFA satisfied” |
| `deviceManaged` | Require a managed device | Never default to true |

Crucial point: **whether each attribute is mandatory depends on the action and policy**. Reading public documents may not require location. Exporting restricted data may require additional signals and must block if they are unavailable.

## 4. Location Signal Quality: Provenance, Freshness, and Confidence

A location signal is only valuable when the system knows **where it came from** and **how it was protected**.

### 4.1. Provenance

- IP must be determined from a **reliably configured** connection/reverse proxy chain.
- GeoIP results must come from a system-controlled source/adapter, not a country string accepted from the client.
- Corporate network status should rely on managed IP ranges, gateways, or administered connection evidence.
- GPS signals from a browser are client-side data; never elevate them into high-assurance security proof without an appropriate complementary verification mechanism.
- Device state must come from an integrated and verified device management/assessment system, not a user-toggled checkbox.

### 4.2. Freshness

Location and network can change:

~~~text
09:00: user logs in on the office network.
09:30: user switches to a cellular network.
10:00: user sends a sensitive export request.
~~~

If the export policy uses `networkZone=corporate` captured at 09:00, the decision could rely on **stale context**. The system should specify clearly which signals must be fetched per request, which may be cached, and the maximum age appropriate for the risk.

### 4.3. Confidence Is Not a Universal Accuracy Percentage

Do not invent a `locationTrusted=100%` scale and apply it across all sources. An IP address may be determined very reliably from a proxy, yet **the GeoIP of that address still does not accurately reflect the user's physical location**. Trust in *IP provenance* and accuracy of *location inferred from IP* are two different concepts.

Similarly, GPS may have good measurement accuracy under favorable conditions, yet still fail to resist device-side spoofing.

## 5. IP Addresses and Proxy Headers: Trust Boundaries

In modern architectures, a request may traverse:

~~~text
Client -> CDN -> WAF -> Load Balancer -> API Gateway -> Application
~~~

The application may see the load balancer's IP rather than the client's IP. Headers like `Forwarded`, `X-Forwarded-For`, and `X-Real-IP` can carry information to locate the origin IP, but **clients can also send those same headers themselves**.

### Anti-pattern: Immediately Trusting Client Headers

~~~ts
// UNSAFE if the header has not been verified at a trusted edge.
const ip = request.headers["x-forwarded-for"];
const country = geoIpLookup(ip);

if (country === "VN") {
  return "ALLOW";
}
~~~

Problems:

1. The header string can contain **multiple comma-separated IPs**.
2. Clients can **spoof the header** if the edge/proxy does not sanitize it.
3. Both IPv4 and IPv6 may appear, and `Forwarded` syntax differs.
4. You cannot deduce the real IP simply by taking the first or last element across all architectures.
5. Even a correctly determined IP **does not prove** the user's physical location.

### Proper Design Approach

- Identify **which proxies are trusted**, based on deployed addresses or connection topology.
- At the first boundary controlled by the organization, strip or normalize externally supplied headers as needed.
- Use the framework/gateway's client IP resolution mechanism **precisely configured with the trusted proxy list and hop order**.
- Disallow requests reaching the backend directly while bypassing the verified edge.
- Propagate IP/zone to internal services via **metadata with verified provenance** or trusted request context; never turn arbitrary HTTP strings into authorization attributes.
- If a trusted source cannot be determined, mark `UNKNOWN` and apply a safe policy.

**Do not hand-roll an algorithm like “take the first IP in X-Forwarded-For” as a universal rule.** How trusted hops are resolved depends on the real proxy chain and each framework's configuration.

## 6. GeoIP, VPN, NAT, and Cellular Networks: Understanding the Limits

A GeoIP lookup may return `country=VN`, `region=...`, or an estimated city. These values can be useful for **anomaly detection**, but overly strong conclusions must be avoided.

| Scenario | What Can Happen | Design Consequence |
|---|---|---|
| **Corporate VPN** | Exposed IP is the VPN egress, not where the device is located | Do not infer user location solely from egress |
| **Proxy/CDN** | Intermediary IP differs from client IP | Must determine the trusted proxy chain |
| **NAT/CGNAT** | Many users share one public IP | Do not use IP as a user identifier |
| **Cellular network** | Egress may be in a different province/country from the device | GeoIP can be inaccurate or fluctuate |
| **IPv6 and changing prefixes** | IP changes by network/device/policy | Do not hardcode or ignore IPv6 |
| **ISP/cloud-owned IP** | Region of the IP/registrant may diverge from user location | Treat location as an estimate |
| **Traveling device** | Location legitimately changes | Avoid false lockouts and provide verification flows |
| **Spoofed GPS** | Client can report false coordinates | Do not use client signals as sole proof |

Never claim “GeoIP pinpoints an employee's exact location” or “an IP in a country proves data never leaves that country.” If data residency/processing requirements must be met, appropriate data-handling architecture and controls are needed; **GeoIP alone is not compliance proof**.

### Impossible Travel: A Suspicious Signal, Not a Verdict

Two logins reported by GeoIP in distant countries within a short interval can suggest risk. However, VPNs, egress switches, stale GeoIP data, or proxy services can also produce this phenomenon.

Depending on policy, the system can:

- Require identity re-verification or MFA.
- Increase session monitoring.
- Temporarily block sensitive actions until the risk is resolved.
- Provide a recovery path for legitimate business travelers.

Do not use a rule like “impossible travel = compromised account” to draw automatic conclusions without cross-checking other signals.

## 7. Trusted Network Zones and Geographic Location Are Two Different Policies

An organization may mandate that HR data exports happen only over an **authenticated corporate network channel**:

~~~text
requiredNetworkZone = corporate
~~~

This is a requirement on the **access path/network channel**, not “the device must be inside an office building.”

Conversely, a rule allowing operations only in a geographic region:

~~~text
allowedGeoCountries = [VN, SG]
~~~

relies on GeoIP and provides only an **estimated signal**. For high-consequence controls, the policy must state acceptable confidence/exceptions clearly and avoid confusing geographic heuristics with guaranteed legal compliance.

A generally appropriate strategy:

| Activity | Location Signal | Illustrative Policy Behavior |
|---|---|---|
| Reading internal calendar | Not required | Check role, tenant, and data |
| Reading sensitive documents | Unfamiliar network is a risk signal | May require fresh MFA |
| Editing project documents | Network/device and resource state | Role/owner policy remains mandatory |
| Exporting payroll data | Managed network channel + device/MFA | Grant only when all conditions are met |
| Changing tenant admin roles | Managed device/MFA/approval step | Increase controls, do not rely solely on GeoIP |
| Logging in from a new place | GeoIP and login history | Consider step-up; avoid treating location as identity |

**Permissions are still granted based on job need.** A trusted network zone does not automatically give `payroll.export` to someone lacking the proper role.

## 8. End-to-End Scenario: Two Tenants and a Sensitive Action

Suppose a SaaS platform has:

~~~text
Tenant t1:
  u17: analyst, active
  u18: payroll_exporter, active
  u19: tenant_admin, active

Tenant t2:
  u17: viewer, active
  u20: payroll_exporter, active

Resources:
  report42: tenant=t1, classification=internal
  payroll43: tenant=t1, classification=restricted
  payroll44: tenant=t2, classification=restricted
~~~

**Illustrative policy**:

1. `report.read` is granted to `analyst`, `payroll_exporter`, and `tenant_admin` when the resource is in the same tenant and the account/membership is active.
2. `payroll.export` is considered only for the `payroll_exporter` role within the tenant owning the payroll.
3. Export requires **networkZone=corporate**, a managed device, and MFA close to operation time.
4. A GeoIP signal outside familiar regions may trigger risk checks, but **never grants or substitutes for export permission**.
5. If a mandatory fact for export is missing or the policy cannot be evaluated, **do not execute**.

### Decision Matrix

| Request and Context | Result | Why |
|---|---|---|
| `u17` reads `report42` from a public network | `PERMIT` | Analyst in t1 has read permission; network is not required for this action |
| `u17` exports `payroll43` from the office | `DENY` | Lacks export role |
| `u18` exports `payroll43` via corporate gateway, managed device, fresh MFA | `PERMIT` | Valid role, tenant, and context |
| `u18` exports `payroll43` from a public network | `DENY` | Fails network requirement |
| `u18` exports `payroll43` with expired MFA | Blocked, may require re-MFA | Do not reuse stale MFA session |
| `u19` exports `payroll43` | `DENY` | Tenant admin does not automatically have payroll data rights |
| `u17` reads `report42` while claiming resource tenant is t2 | `DENY` | True tenant of resource does not match |
| `u18` exports `payroll44` in tenant t2 | `DENY` | Role in t1 grants no access in t2 |
| `u20` exports `payroll44` when networkZone cannot be verified | Not `PERMIT` | Missing required fact |
| Client sends `networkZone=corporate` in body | No privilege escalation | Client-declared value has no authority |

A rule can have **trusted location input and still DENY**, because role and tenant permissions are the foundational requirements. That is the meaning of **location as an additional authorization factor**, not “location grants permission.”

## 9. Combining RBAC, ABAC, Object-Level, and Tenant Controls with Location

Logical model:

~~~text
ALLOW = authenticatedSubject
  AND activeMembershipFor(resource.tenantId)
  AND permissionFor(action, resource)
  AND resourceObjectConstraints
  AND mandatoryContextConstraints
  AND noEffectiveDeny
~~~

For `payroll.export` in the example:

~~~text
PERMIT when:
  subject is not suspended
  AND subject's membership is active
  AND membership.tenantId = payroll.tenantId
  AND membership.role = payroll_exporter
  AND action = payroll.export
  AND payroll.classification = restricted
  AND networkZone = corporate from a trusted source
  AND deviceManaged = true from an authoritative system
  AND MFA has been recently verified
  AND no other blocking constraint applies
Otherwise: do not execute export
~~~

Conditions must be designed explicitly **per action**:

- `report.read` does not imply `payroll.export`.
- `payroll_exporter@t1` does not apply to tenant `t2`.
- `networkZone=corporate` does not compensate for a revoked membership.
- Object-level grants apply strictly to the granted resource ID/set.
- Bulk export actions must filter **every record and field** by allowed scope.
- Regional conditions do not replace SoD constraints or workflow approvals.

**Deny by default:** unknown location when location is a mandatory condition must never be assumed to be an allowed zone. For actions that do not require location, there is no need to block solely because GeoIP is down.

## 10. PEP – PDP – PIP – PAP Architecture for Access Location

~~~mermaid
flowchart TD
    A[Client calls API] --> B[Trusted edge or gateway]
    B --> C[Authenticate subject, build trusted context]
    C --> D[PEP identifies action + resource]
    D --> E[PIP loads membership resource device and network]
    F[PAP supplies policy and version] --> G[PDP evaluates ABAC RBAC context]
    E --> G
    G --> H{Final decision}
    H -- PERMIT --> I[PEP enforces obligations and action]
    H -- DENY --> J[PEP blocks]
    H -- Step-up needed --> K[Require verification step and re-evaluate]
    I --> L[Audit and outcome]
    J --> L
    K --> L
~~~

| Component | Role in Location-Aware Access |
|---|---|
| **Trusted edge/gateway** | Determines IP/network path per trusted proxy config, discards untrusted info |
| **PIP (Policy Information Point)** | Normalizes network zone, GeoIP, and device state attributes; fetches resource/membership facts |
| **PAP (Policy Administration Point)** | Manages which requests need corporate network, MFA, allowed regions, and exceptions |
| **PDP (Policy Decision Point)** | Evaluates policy over verified subject, action, resource, and context |
| **PEP (Policy Enforcement Point)** | Blocks or executes on the server; if MFA is needed, does not execute before re-evaluation |
| **Audit/observability** | Tracks provenance/freshness of signals and decision reasons, avoiding fine-grained location exposure |

A separate PIP microservice is not mandatory. A middleware/repository layer responsible for building trusted context can also act as the PIP. The key is that **every execution path uses the same contract and policy**.

### What Is “Step-up Required”?

Some applications can return a business outcome `STEP_UP_REQUIRED` to request fresh MFA. This is **not PERMIT**. The PEP must halt the current action and proceed only after the user completes verification, then **re-evaluate the policy against the new request and context**.

This business outcome should be distinguished from concrete policy engine effects such as `Permit`, `Deny`, `NotApplicable`, `Indeterminate`. Whichever model is used, **only a valid final PERMIT decision allows execution**.

## 11. TypeScript: Location Data Model with Trusted Provenance

The example below intentionally **does not** place `ipAddress`, `networkZone`, or `geoIpCountry` in the client's request body. Values are produced on the server via a configured edge/network adapter.

~~~ts
type Role = "viewer" | "analyst" | "payroll_exporter" | "tenant_admin";
type Action = "report.read" | "payroll.export";

type Subject = {
  id: string;
  suspended: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Resource = {
  id: string;
  type: "report" | "payroll";
  tenantId: string;
  classification: "internal" | "restricted";
};

type LocationContext = {
  // Derived from trusted edge and attribute provider services.
  networkZone: "corporate" | "public" | "unknown";
  geoIpCountry: string | null; // Estimate from IP only.
  source: "verified_edge" | "unknown";
  observedAtMs: number | null;
};

type SecurityContext = {
  requestedTenantId: string;
  location: LocationContext;
  deviceManaged: boolean | null;
  mfaVerifiedAtMs: number | null;
  nowMs: number;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string }
  | { effect: "STEP_UP_REQUIRED"; reasonCode: string };

const permit = (reasonCode: string): Decision => ({
  effect: "PERMIT", reasonCode
});
const deny = (reasonCode: string): Decision => ({
  effect: "DENY", reasonCode
});
const stepUp = (reasonCode: string): Decision => ({
  effect: "STEP_UP_REQUIRED", reasonCode
});
~~~

Characteristics to note:

- `location.source` describes where the information was constructed, **not that GeoIP has absolute accuracy**.
- `networkZone=unknown` differs from `public`; a failing source must never be spoofed as corporate.
- `deviceManaged=null` indicates unverifiable status, and must not be assumed true.
- `mfaVerifiedAtMs` must be managed by the authentication/MFA system, not a client-supplied timestamp.
- `nowMs` is determined by the server.
- These are TypeScript types; runtime data still requires actual validation in the adapter.

## 12. TypeScript: Evaluating a Policy with Location Checks

The policy below implements the section 8 example: `report.read` requires only tenant permissions, whereas `payroll.export` requires both the role and network/device/MFA conditions.

~~~ts
const MFA_MAX_AGE_MS = 5 * 60 * 1000;
const LOCATION_MAX_AGE_MS = 60 * 1000;

function isRecent(
  timeMs: number | null,
  nowMs: number,
  maxAgeMs: number
): boolean {
  return timeMs !== null &&
    Number.isFinite(timeMs) &&
    timeMs <= nowMs &&
    nowMs - timeMs <= maxAgeMs;
}

function evaluatePolicy(
  subject: Subject,
  membership: Membership | null,
  action: Action,
  resource: Resource,
  context: SecurityContext
): Decision {
  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!membership?.active || membership.userId !== subject.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (
    membership.tenantId !== context.requestedTenantId ||
    resource.tenantId !== context.requestedTenantId
  ) {
    return deny("TENANT_MISMATCH");
  }

  if (action === "report.read") {
    if (resource.type !== "report" ||
        resource.classification !== "internal") {
      return deny("RESOURCE_NOT_READABLE");
    }
    return (
      membership.role === "viewer" ||
      membership.role === "analyst" ||
      membership.role === "payroll_exporter" ||
      membership.role === "tenant_admin"
    ) ? permit("REPORT_READ_ALLOWED") : deny("ROLE_NOT_GRANTED");
  }

  if (action === "payroll.export") {
    if (resource.type !== "payroll" ||
        resource.classification !== "restricted") {
      return deny("ACTION_RESOURCE_MISMATCH");
    }
    if (membership.role !== "payroll_exporter") {
      return deny("EXPORT_PERMISSION_NOT_GRANTED");
    }

    const location = context.location;
    const verifiedLocation =
      location.source === "verified_edge" &&
      isRecent(location.observedAtMs,
        context.nowMs, LOCATION_MAX_AGE_MS);

    if (!verifiedLocation) {
      return deny("LOCATION_CONTEXT_UNAVAILABLE");
    }
    if (location.networkZone !== "corporate") {
      return deny("CORPORATE_NETWORK_REQUIRED");
    }
    if (context.deviceManaged !== true) {
      return deny("MANAGED_DEVICE_REQUIRED");
    }
    if (!isRecent(
      context.mfaVerifiedAtMs,
      context.nowMs, MFA_MAX_AGE_MS
    )) {
      return stepUp("RECENT_MFA_REQUIRED");
    }
    return permit("SENSITIVE_EXPORT_ALLOWED");
  }

  // Runtime guard when an unknown action appears.
  return deny("UNKNOWN_ACTION");
}
~~~

**Significance of condition ordering:**

1. Check account, membership, and tenant before any `PERMIT` branch.
2. Check action and resource type, preventing report read permissions from being used to export payroll.
3. For sensitive exports, check **provenance and freshness of network context**, not just `networkZone` string equality.
4. The corporate network condition is computed on the **server** and still does not grant permissions on its own.
5. The device must be verified as managed.
6. Stale MFA results in a step-up request; **do not perform the export** until verification and re-evaluation succeed.
7. `geoIpCountry` is provided to the risk/audit system, but **is not used as a hard gate** in the sample policy because GeoIP accuracy is limited.

If an organization has a mandatory geofence policy, it must explicitly define acceptable confidence, unknown-state handling, discrepancy resolution, and legal/business responsibility. Never apply the same geofence rule to all actions by default.

### Testing the Same User in Two Contexts

~~~ts
const user: Subject = { id: "u18", suspended: false };
const membership: Membership = {
  userId: "u18", tenantId: "t1",
  role: "payroll_exporter", active: true
};
const payroll: Resource = {
  id: "payroll43", type: "payroll",
  tenantId: "t1", classification: "restricted"
};
const now = Date.now();
const trustedContext: SecurityContext = {
  requestedTenantId: "t1",
  location: {
    networkZone: "corporate",
    geoIpCountry: "VN",
    source: "verified_edge",
    observedAtMs: now
  },
  deviceManaged: true,
  mfaVerifiedAtMs: now - 60_000,
  nowMs: now
};

expect(evaluatePolicy(
  user, membership, "payroll.export",
  payroll, trustedContext
).effect).toBe("PERMIT");

expect(evaluatePolicy(
  user, membership, "payroll.export",
  payroll, {
    ...trustedContext,
    location: {
      ...trustedContext.location, networkZone: "public"
    }
  }
).effect).toBe("DENY");

expect(evaluatePolicy(
  user, membership, "payroll.export",
  payroll, {
    ...trustedContext, mfaVerifiedAtMs: now - 10 * 60_000
  }
).effect).toBe("STEP_UP_REQUIRED");
~~~

In the `STEP_UP_REQUIRED` case, the API only issues a challenge and leaves the request unexecuted; after MFA succeeds, the context must be rebuilt, the action/resource verified again, and a new decision made.

## 13. Building Location Context on the Server: Do Not Let Clients Pick Their Network Zone

The example below illustrates a **contract** with a trusted edge, rather than pretending a real IP can be verified from an arbitrary header string.

~~~ts
type VerifiedEdgeMetadata = {
  // Created only after authenticating source and proxy chain.
  clientIp: string | null;
  trusted: boolean;
  observedAtMs: number;
};

type NetworkClassifier = {
  classifyVerifiedIp(
    ip: string
  ): Promise<"corporate" | "public" | "unknown">;
};

type GeoIpProvider = {
  estimateCountry(ip: string): Promise<string | null>;
};

async function buildLocationContext(
  edge: VerifiedEdgeMetadata,
  classifier: NetworkClassifier,
  geoIp: GeoIpProvider
): Promise<LocationContext> {
  if (!edge.trusted || !edge.clientIp) {
    return {
      networkZone: "unknown",
      geoIpCountry: null,
      source: "unknown",
      observedAtMs: null
    };
  }

  try {
    const [networkZone, geoIpCountry] = await Promise.all([
      classifier.classifyVerifiedIp(edge.clientIp),
      geoIp.estimateCountry(edge.clientIp)
    ]);

    return {
      networkZone,
      geoIpCountry,
      source: "verified_edge",
      observedAtMs: edge.observedAtMs
    };
  } catch {
    return {
      networkZone: "unknown",
      geoIpCountry: null,
      source: "unknown",
      observedAtMs: null
    };
  }
}
~~~

**Important:** `VerifiedEdgeMetadata` is an interface assuming inputs **already verified at the trust boundary**. Merely having `trusted: true` in a TypeScript object **does not make it safe**; the object must be constructed by trusted middleware/gateway and must not be overridable by the user.

### Identifying Corporate Networks Using CIDR

If the classifier uses CIDR, use a standard IP parsing/handling library supporting IPv4/IPv6, canonicalization, prefixes, and malformed inputs. Never do things like:

~~~ts
// WRONG: "10.1." is string matching, not CIDR validation.
const corporate = ip.startsWith("10.1.");
~~~

Private addresses, internal IPs, or addresses arriving over a VPN **do not by themselves prove** a device has authenticated to the enterprise. For sensitive policies, require VPN/gateway connection evidence, client/device identity, or network access controls rather than merely checking IP range membership.

Likewise, if an API sits behind multiple proxies, the classifier must receive the edge-determined IP; do not pull `X-Forwarded-For` directly from untrusted HTTP requests.

## 14. SQL: Fetching Tenant and Resource Data to Prevent Mis-Scoped Grants

Even when location signals are highly trustworthy, requests must still pass **resource** and **membership** checks. Example:

~~~sql
-- $1 = userId from authenticated session
-- $2 = requested and validated tenantId
SELECT user_id, tenant_id, role, active
FROM tenant_memberships
WHERE user_id = $1
  AND tenant_id = $2;
~~~

Querying payroll within the right tenant:

~~~sql
-- $1 = payrollId, $2 = tenantId
SELECT id, tenant_id, classification, status
FROM payroll_documents
WHERE id = $1
  AND tenant_id = $2;
~~~

Querying only by `payrollId` and omitting tenant allows users to guess object IDs in other organizations. Location does not fix **Broken Object Level Authorization (BOLA/IDOR)**.

For sensitive exports, the system must ensure every record belongs to **the exact authorized scope**. A `PERMIT` for one payroll document must not be reused as permission to export the entire tenant.

### Checks at Execution Time

If `u18` receives `PERMIT` while membership is active, yet the role is revoked right before generating the export file, there must be a mechanism ensuring current permissions still hold at runtime. Depending on sensitivity, you can:

- Re-evaluate role and resource scope when the worker starts executing.
- Perform conditional queries or protect with appropriate transactions.
- Lock job scope to specific resource IDs and permission/policy versions per design.
- Invalidate pending jobs upon permission revocation.
- Protect **result file download permission** separately, not just export creation permission.

This is a **TOCTOU** issue; a `PERMIT` decision in an earlier request is not a permanent permission.

## 15. Integrating the PEP into APIs and Handling Step-Up Safely

Example export endpoint:

~~~ts
async function exportPayroll(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const payrollId = parsePayrollId(request.params.payrollId);
  if (!tenantId || !payrollId) return http(400);

  const [membership, resource] = await Promise.all([
    memberships.findForUserAndTenant(actor.id, tenantId),
    payrolls.findByIdAndTenant(payrollId, tenantId)
  ]);
  if (!membership || !resource) return http(404);

  // Context is constructed by trusted server middleware/adapter.
  const context = await securityContextForRequest(request, tenantId);

  const decision = evaluatePolicy(
    actor, membership, "payroll.export", resource, context
  );

  if (decision.effect === "STEP_UP_REQUIRED") {
    return mfaChallengeResponse(decision.reasonCode);
  }
  if (decision.effect !== "PERMIT") {
    return http(403);
  }

  // Backend/worker must re-check permission, tenant, and scope as needed.
  const job = await payrollExports.createAuthorizedJob({
    actorId: actor.id,
    tenantId, payrollId,
    policyVersion: "payroll-policy-v3"
  });

  return http(202, { jobId: job.id });
}
~~~

This is server pseudocode; `Request`, `http`, `securityContextForRequest`, and repository interfaces must be implemented per your framework. `createAuthorizedJob` must verify authorization rules and data limits per contract, rather than assuming that creating a job guarantees the worker may always export later.

**The PEP must check every entry point with equivalent effect**, including REST, GraphQL, gRPC, admin consoles, batches, internal services, schedulers, and workers. A frontend button shown only in the office provides zero protection if the API can be called directly.

### Responses When Location Requirements Fail

Not every failed network condition needs to return the same HTTP status code. The API contract may use `403`, a message requiring a valid network connection, or an additional verification flow. However:

- Do not supply sensitive data before requirements are met.
- Do not leak internal network details beyond necessity.
- Do not turn `DENY` into `PERMIT` just because the user clicks retry.
- Avoid MFA loops: if the missing condition is the corporate network, MFA **cannot substitute** for that condition unless policy provides an explicit exception path.

## 16. Caching, Location Changes, and Session Continuity

A decision cache might store:

~~~text
09:00  (u18, payroll.export, payroll43) -> PERMIT
09:10  user moves from corporate network to public network
09:15  new export request uses PERMIT from stale cache
~~~

If the cache excludes network context and freshness, the system **reuses a decision under invalid conditions**.

Factors to manage:

| Concern | Appropriate Solution |
|---|---|
| **Cache key** | Distinguish subject, action, resource, tenant, policy version, and location-relevant context |
| **TTL** | Short for sensitive actions; may choose not to cache final decisions |
| **Network changes** | Re-determine source IP/zone per request or when signals change |
| **MFA age** | Enforce expiration using server timestamps; avoid unbounded boolean flags |
| **Device posture** | Have update/revocation mechanisms when a device becomes non-compliant |
| **Role revocation** | Invalidate or re-read membership at the required assurance level |
| **GeoIP DB version** | Know which source version produced estimates for investigations |
| **Location source failure** | Never default to corporate; avoid fail-open |
| **Asynchronous jobs** | Define when permissions and scope are re-evaluated |

Network changes can be legitimate, especially with mobile devices or VPNs. Distinguish between fluctuating network signals and confirmed evidence of an attack.

## 17. Privacy When Using Location Data

Access location can be **personal or sensitive data depending on context and applicable law**. An authorization policy should not lead to continuous GPS collection for all users when the system only needs to know whether a request traversed the company gateway.

Practical principles:

1. **Clear purpose:** which action is location collected to protect, and for how long?
2. **Minimization:** if `networkZone=corporate` is needed, precise GPS does not need to be stored.
3. **Separate raw data from policy attributes:** the PIP can return `networkZone=public` or `geoCountry=UNKNOWN` instead of writing full IPs/coordinates into every log.
4. **Controlled access:** never allow tenant A admins to read location history of tenant B users.
5. **Retention limits:** separate operational logs, mandatory audits, and short-lived telemetry.
6. **Transparency:** users must be informed of data processing per applicable obligations and policies.
7. **No secondary misuse:** data collected for access protection does not automatically grant permission to use it for employee surveillance or other purposes.
8. **Reasonable alternative channels:** if GPS is strictly required by a use case, weigh privacy, appropriate consent/legal grounds, and fallback handling when users cannot provide it.

Preferred audit example:

~~~json
{
  "eventType": "authorization.decision",
  "requestId": "req-payroll-71",
  "actorId": "u18",
  "tenantId": "t1",
  "action": "payroll.export",
  "resourceId": "payroll43",
  "policyVersion": "payroll-policy-v3",
  "networkZone": "public",
  "locationSignalState": "AVAILABLE",
  "effect": "DENY",
  "reasonCode": "CORPORATE_NETWORK_REQUIRED"
}
~~~

Do not log access tokens, cookies, precise GPS coordinates, full IP chains, or payroll contents unless genuinely necessary. For IP addresses, consider masking/pseudonymization and access controls since IPs can be linked to users.

## 18. Common Security Mistakes and Mitigations

| Mistake | Consequence | Mitigation |
|---|---|---|
| Trusting arbitrary `X-Forwarded-For` | Client spoofs IP/location | Verify proxy chain at trusted edge |
| Using `request.body.country` to ALLOW | Client picks allowed country | GeoIP/region from server-managed source |
| Treating GeoIP as GPS proof | False blocks or false grants | Treat GeoIP as estimate; use signals matching requirements |
| Treating corporate IP as authenticated user | Others on the network use ungranted rights | Authentication and membership remain mandatory |
| Treating VPN egress as user location | Wrong physical location assessment | Distinguish gateway location from device location |
| Matching IPv4 via string prefix | Misidentifies subnets/IPs | Use a standard CIDR parser and support IPv6 |
| Ignoring tenant when checking location | Tenant A user reads tenant B | Check resource tenant and assignment |
| Export role without resource scope | Unauthorized bulk export | Scope strictly to action/resource and filter every record |
| Missing location defaults to corporate | Fail-open when PIP/gateway fails | UNKNOWN and deny for actions requiring that fact |
| MFA timestamp taken from client | Verification state easily spoofed | Obtain timestamp from authentication service |
| Stale PERMIT cache across network change | Execution violates current context | Full cache keys, TTL/invalidation |
| Hiding UI buttons only | Direct API calls bypass geofence | Enforce on server and workers |
| Requiring MFA yet exporting before challenge | Data leaked prior to verification | STEP_UP is not PERMIT |
| Logging all GPS/IP/traces | Increases personal data exposure | Minimize/redact/set retention and restrict log access |
| No path for legitimate business travel | False denials push users toward workarounds | Approved and audited exception process |
| Computing location at login and never updating | Data does not reflect new requests | Define freshness and re-evaluate appropriately |

## 19. Testing Location-Aware Authorization

Tests must cover **location data**, **business permissions**, and **enforcement**, not just an `isCorporateNetwork()` helper.

### Test Matrix

| Scenario | Expected Result |
|---|---|
| Same-tenant analyst reads internal report from public network | `PERMIT` per sample policy |
| Same-tenant analyst tries to export payroll from corporate | `DENY`: lacks role |
| Right-tenant exporter, corporate, managed device, valid MFA | `PERMIT` |
| Right-tenant exporter on public network | `DENY` |
| Right-tenant exporter when trusted edge cannot be verified | Not `PERMIT` |
| Right-tenant exporter with expired MFA | `STEP_UP_REQUIRED`; no export |
| Right-tenant exporter, `deviceManaged=null` | `DENY` |
| Tenant t1 exporter tries to export t2 resource | `DENY` |
| Tenant admin lacking export role | `DENY` even from the office |
| Client sends fake `X-Forwarded-For` header | Does not make networkZone corporate |
| Client sends `networkZone=corporate` in body | Has no permission-granting effect |
| IPv6 address or malformed forwarded chain | Classified safely, no crash/fail-open |
| GeoIP returns a different country from GPS | Neither treated automatically as conclusive proof |
| GeoIP service failure while networkZone is determined | Obeys only attributes the policy actually requires |
| Source IP changes between requests | New decision uses appropriate context |
| Export permission revoked before worker runs | No unauthorized export data produced |
| Export output created but download permission expired | Download re-checked under its own policy |
| GraphQL/batch/admin API takes alternate path | Cannot bypass PEP |
| Denied request audit | Records reason/policy version, does not log tokens or sensitive payloads |
| Unregistered new action | No PERMIT via fallback |

### Sample Unit Tests

~~~ts
const now = 1_800_000_000_000;

const subject: Subject = {
  id: "u18",
  suspended: false
};
const member: Membership = {
  userId: "u18",
  tenantId: "t1",
  role: "payroll_exporter",
  active: true
};
const payroll: Resource = {
  id: "payroll43",
  tenantId: "t1",
  type: "payroll",
  classification: "restricted"
};
const baseContext: SecurityContext = {
  requestedTenantId: "t1",
  location: {
    networkZone: "corporate",
    geoIpCountry: "VN",
    source: "verified_edge",
    observedAtMs: now - 5_000
  },
  deviceManaged: true,
  mfaVerifiedAtMs: now - 30_000,
  nowMs: now
};

expect(evaluatePolicy(
  subject, member, "payroll.export",
  payroll, baseContext
).effect).toBe("PERMIT");

expect(evaluatePolicy(
  subject, member, "payroll.export",
  { ...payroll, tenantId: "t2" }, baseContext
).effect).toBe("DENY");

expect(evaluatePolicy(
  subject, member, "payroll.export",
  payroll, {
    ...baseContext,
    location: {
      ...baseContext.location, source: "unknown"
    }
  }
).effect).toBe("DENY");

expect(evaluatePolicy(
  subject, member, "payroll.export",
  payroll, {
    ...baseContext,
    mfaVerifiedAtMs: now - 10 * 60_000
  }
).effect).toBe("STEP_UP_REQUIRED");
~~~

**PDP unit tests alone are not enough**: integration tests are required against real trusted proxies/gateways, middleware, APIs, and workers. Deliberately send forged headers, swap resource and tenant IDs, break location sources, revoke membership while a job runs, and verify that **no export file is leaked** on `DENY` or `STEP_UP_REQUIRED`.

## 20. Practice Exercises and Scenarios

Assume the section 8 policy: `payroll_exporter` role in the payroll's tenant, verified corporate network, managed device, and recent MFA are required to export.

### Questions

1. `u18` holds the exporter role in t1 and works from a public network; is export permitted because the user is logged in?
2. `u17` is a t1 analyst currently inside the office; may they export t1 payroll?
3. Can `u18` send `X-Forwarded-For` with an office IP to satisfy the corporate condition?
4. If GeoIP reports country VN, can we assert the laptop is physically in VN?
5. `u18` holds the t1 exporter role and tries to export `payroll44` belonging to t2 through a valid corporate gateway. Decision?
6. When the PIP returns `networkZone=unknown` due to an edge error, should it default to corporate to avoid disruption?
7. `u18` completed MFA at 09:00 but exports at 10:00, while policy requires MFA within 5 minutes. How should this be handled?
8. If `u18` uses a VPN whose egress is located in the office, can we conclude the person is sitting in the office?
9. Reading internal reports may be permitted over a public network per sample policy; why are role and tenant verification still needed?
10. An export job was queued while on the corporate network, and membership is revoked by the time the worker runs. What must be considered?
11. If the export API blocks properly yet the output file download endpoint skips authorization checks, where is the vulnerability?
12. Why is logging only networkZone and reasonCode often better than storing full GPS during auditing?
13. If legal compliance requires data to stay in one region, is blocking users by GeoIP sufficient?
14. What should be tested to ensure an IP change between two requests does not reuse a stale `PERMIT`?
15. When an “impossible travel” signal occurs, must policy conclude the account is compromised?

### Suggested Answers

1. **No.** Having the role is not enough; export requires the corporate network and other conditions.
2. **No.** Location does not replace role; an analyst lacks export permission.
3. **No.** Client headers are untrusted; the server uses only IPs/zones verified by the trusted edge.
4. **No.** GeoIP estimates IP/egress location, which can differ from device location.
5. **DENY.** Membership in t1 does not apply to a t2 resource.
6. **No.** When mandatory location is unknown, do not grant permission.
7. **Require MFA again** and evaluate the policy anew; do not export while waiting.
8. **No.** VPN egress is the gateway's location, not proof of where the user is sitting.
9. Because policy still requires a valid subject, permission, and resource belonging to a valid tenant.
10. Define when actor, membership, data, network, and download permissions are re-evaluated; do not treat job-creation `PERMIT` as permanent authority.
11. **Missing enforcement on a secondary access path**. Output files are also protected resources.
12. **Location data minimization** reduces privacy risk while preserving a decision trail.
13. **No.** Concrete controls are needed over where data is stored, processed, and transmitted per specific requirements.
14. Check cache keys, validity windows, and re-fetching trusted network context for new requests.
15. **No.** It is a risk signal requiring correlation with VPN/GeoIP/device signals and may trigger step-up.

### Self-Check Questions

**Does being on the corporate network mean having admin permissions?** No. Network is only a context signal; roles and scope still require verification.

**Can client-side GPS be used as definitive permission proof?** No, not without appropriate provenance guarantees; self-reported GPS can be spoofed.

**Is GeoIP accurate down to a street address?** Do not expect it; an IP can represent a VPN/proxy/ISP and geolocation data is only an estimate.

**If location is unused for an action, must a GeoIP service failure block all requests?** Not necessarily. Only **policy-mandatory** attributes must block when unverifiable; dependency failure modes should be explicitly designed.

**Does Step-up required mean PERMIT has been granted?** No. Verification must finish, re-evaluation must occur, and execution happens only after a final PERMIT.

## 21. Access Location Adoption Checklist

- [ ] Clearly state the purpose of location per action; never treat it as standalone permission.
- [ ] Distinguish **verified IP**, GeoIP, corporate network, VPN gateway, GPS, and device posture.
- [ ] Define trusted source, freshness, and `UNKNOWN` state for every attribute.
- [ ] Never trust `Forwarded`/`X-Forwarded-For` or location fields self-submitted in request bodies.
- [ ] Configure trusted proxies/edges, block backend bypass; support IPv4/IPv6 and proper CIDR parsing.
- [ ] Do not confuse estimated GeoIP with physical location or legal compliance proof.
- [ ] Verify RBAC, membership, and resource tenant before using location signals to grant an action.
- [ ] Keep ACL/object-level and ABAC attributes like owner/classification/status mandatory when policy requires.
- [ ] Sensitive actions have appropriate network/device/MFA and expiration rules; never use MFA to replace an unmet network condition.
- [ ] Missing mandatory location facts yield **no PERMIT**; PIP/PDP errors never fail-open.
- [ ] Step-up is an ungranted state; PEP executes only after re-evaluation yields PERMIT.
- [ ] Separate job-creation permission, worker execution permission, and export-download permission.
- [ ] Cache PERMIT scoped by context or disable caching for sensitive actions; include revocation mechanisms.
- [ ] Audit decisions, location provenance/freshness, and enforcement outcomes at an appropriate level.
- [ ] Minimize storage of detailed location data; protect logs, retention, and access by tenant.
- [ ] Test header spoofing, VPN/proxy, mobile/IPv6, missing geolocation, tenant/object, stale MFA, network switches, workers, and secondary APIs.
- [ ] Maintain an approved exception workflow for legitimate business travelers without creating privilege backdoors.

**Key Takeaway:** **Access location is a contextual signal, not proof of identity or an access pass.** Context-aware authorization is safe when location signal provenance and limits are accurately defined, combined with RBAC/ABAC, object, and tenant checks, evaluated on the server with **deny by default**, and enforced and tested across uncertain locations, network changes, and permission revocations.
