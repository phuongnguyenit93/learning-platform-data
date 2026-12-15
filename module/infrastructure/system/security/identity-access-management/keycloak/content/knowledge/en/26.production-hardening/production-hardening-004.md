# Separating Admin Access Paths from Public Login Paths

A Keycloak system needs to accept user logins and protocol requests from applications. That does not mean the administration console and administration API also need to be reachable from anywhere on the Internet.

Separating admin access paths means designing two flows with distinct purposes and access conditions: a flow serving public identities and a flow controlling configuration, accounts, permissions, clients, or keys. Separation must be enforced through routing, network policies, authentication, and authorization; merely changing the admin domain name does not establish a protective boundary.

This lesson belongs to the **Production Hardening** chapter and applies to Keycloak as a centralized identity platform for web applications, APIs, background services, and OIDC/SAML systems, independent of application language or framework.

## 1. Distinguish Three Groups of Access Paths

### 1.1. User and Identity Protocol Paths

This group may need to be public, depending on architecture and audience:

- Login endpoints and authentication flow steps.
- Discovery, authorization, token, and JWKS endpoints per protocol needs.
- Logout endpoints, identity brokering, and related callbacks.
- Account self-service pages or verification/reset links depending on enabled features.
- Realm SAML endpoints if SAML integrations exist.
- UI assets required for served pages.

"Public" means the serving path is reachable, not that every operation is unauthenticated. For example, the token endpoint still validates the client and the conditions of the corresponding grant.

### 1.2. Keycloak Admin Paths

This group can make changes affecting the trust domain:

- Admin Console.
- Admin REST API.
- Automation tools or CLIs calling the Admin REST API.

The Admin Console typically uses the admin API to perform operations. Blocking only the console's HTML page while leaving the API reachable from the Internet does not achieve admin path separation.

Exact URLs depend on base path and version. A common structure places the console under `/admin/.../console/` and the API under `/admin/realms/...`. Policies must cover the entire actual group of admin paths, not just one URL operators happen to open.

### 1.3. Infrastructure Operations Paths

Health checks, readiness, and metrics serve load balancers, monitoring systems, or orchestration platforms. In versions/configurations with a dedicated management interface, these can be served on a separate management listener.

The infrastructure management listener is not the same as the Admin Console or Admin REST API. Moving health/metrics to a separate port does not automatically remove the admin API from the application listener.

| Group | Users / systems | Primary controls |
|---|---|---|
| Login and protocols | Users, apps, APIs, partners | TLS, protocol policies, client controls, abuse limits |
| Identity administration | Administrators, authorized automation | Dedicated path, strong authentication, least privilege, auditing |
| Infrastructure operations | Proxies, orchestrators, monitoring | Private network, machine identity, endpoint restrictions |

## 2. Why Separate Admin Paths?

The Admin API can allow modifying clients, redirect URIs, identity providers, roles, groups, or user states according to granted permissions. A compromised admin account or an erroneous admin configuration therefore has a large blast radius.

Separating access paths helps:

- Reduce the number of sources able to attempt logins or probe the admin surface.
- Enforce device posture checks, VPN, access proxies, or mTLS as required.
- Restrict automation credentials to selected runners or networks.
- Distinguish administrative alerts from normal login traffic.
- Control and investigate privileged operations along a clear operational path.

This is an additional layer. Someone who has reached the admin network must still authenticate and hold the right permissions. Someone without privileges does not become an administrator merely because a request originates from an internal IP.

## 3. Two-Access-Path Architecture

A baseline model uses the same Keycloak cluster with two access layers:

```mermaid
flowchart LR
    U[Users and applications] -->|HTTPS sso.example.com| PUB[Public edge]
    A[Administrators with authorized devices] --> ACCESS[VPN / Access proxy]
    ACCESS -->|HTTPS admin-sso.example.com| ADM[Private admin edge]
    AUTO[Authorized admin automation] --> ADM
    PUB -->|Public serving routes only| KC[Keycloak cluster]
    ADM -->|Controlled admin routes| KC
    MON[Monitoring / Orchestrator] --> MGMT[Protected management interface]
    MGMT --> KC
    KC --> DB[(Database)]
```

Properties to preserve:

- The public edge does not forward the admin path group.
- The private admin edge accepts only selected sources or identities.
- The Keycloak backend cannot be reached directly from sources outside the design.
- The management interface is not published through the public edge.
- Login paths, assets, and callbacks that the console genuinely needs continue to work through the defined architecture.

Two hostnames can point to the same cluster while enforcing different edge policies. The difference must live in enforcement configuration, not merely in DNS records.

### What Does Sharing a Listener Mean?

If the console and admin API are served on the same application listener as login endpoints, a firewall looking only at IP/port cannot distinguish the two URL groups. In that case, HTTP-layer policy is required at a reverse proxy, gateway, or corresponding enforcement component.

Do not write a rule saying "allow only the public proxy to Keycloak's port" and conclude the public proxy cannot forward `/admin/...`. You must restrict which routes that proxy is permitted to pass to the backend.

If stronger separation is required, the architecture can add controls across multiple layers. Verify actual capabilities of Keycloak and the platform instead of assuming one hostname option creates two independent authorization systems.

## 4. Admin Hostname Is Routing, Not an ACL

For Keycloak versions supporting admin hostname configuration, it can be declared along these lines:

```text
KC_HOSTNAME=https://sso.example.com
KC_HOSTNAME_ADMIN=https://admin-sso.example.com
KC_HOSTNAME_STRICT=true
```

This is an example of addresses used in URL configuration, not a complete production setup. Check options and behavior on the running version.

Understand the limitations clearly:

- `KC_HOSTNAME_ADMIN` does not create a VPN or an IP allowlist.
- A separate admin hostname does not automatically block access to admin paths via another listener/hostname.
- Not publishing DNS to the Internet does not prove an address or IP is unreachable.
- A certificate for a hostname only authenticates the server's name; it does not determine whether the caller has admin privileges.

Hostname configuration must work alongside virtual hosts, routes, network policies, and authorization. Both public and admin hostnames must also handle `Host` and forwarded headers within proper trust boundaries.

## 5. Design Route Policies Around Actual Needs

A policy should begin from the inventory of endpoints each group uses, rather than "open everything and hide the admin button."

Design-level example:

| Source / entry path | Path group | Expected policy |
|---|---|---|
| Internet via `sso.example.com` | Approved user/application realm endpoints | Allow per protocol configuration |
| Internet via `sso.example.com` | Assets required for public pages | Allow verified scope |
| Internet via `sso.example.com` | Admin Console and Admin REST API | Deny, do not forward to backend |
| Internet via `sso.example.com` | Health/metrics and internal operational endpoints | Deny |
| Access proxy/VPN via `admin-sso.example.com` | Admin Console/API | Allow after admin-path controls |
| Authorized monitoring | Necessary health/metrics endpoints | Allow at selected interface and scope |
| Any source outside design | Keycloak backend IP/port | Deny |

Do not copy this table verbatim as a path list into every environment. Keycloak prefixes, realms, themes, or features can alter routing requirements. Policies must be verified against active flows.

### UI Assets Are Not Admin Data

The console may use shared UI assets or resource paths generated by Keycloak. Being able to download a JavaScript/CSS file does not grant admin privileges; the API must still enforce authorization.

Conversely, blocking UI files so the console fails to render also does not protect the API. Never use hiding the UI as a success criterion.

### Watch Out for Path Prefixes and URL Normalization

If Keycloak is published under `/auth`, public admin paths may carry that prefix. Proxies may strip the prefix before forwarding to the backend. Blocking rules must be placed at the right layer and match the right path form.

Test differences in trailing slashes, URL encoding, and path rewriting across components. Two layers parsing URLs differently can allow a rule that only matches a superficial string to be bypassed.

Prefer consistent routing and clear policies over patching together an incomplete list of character variants. Keycloak-side admin authorization remains a mandatory layer if a request gets past the edge.

## 6. Do Not Confuse User Accounts with Realm Administration

The Account Console for users managing their own details within their own permissions is distinct from the Admin Console. Blocking every path involving account actions can break password changes, MFA enrollment, or user session management.

Similarly, do not assume all administrators log into the `master` realm. Keycloak supports administration models across different realms. Clearly identify:

- Which realm issues sessions/tokens for administrators.
- Which realms are being administered.
- Which clients the console and automation use.
- Which login endpoints and assets must be reachable from admin devices.
- Which realms are allowed to be exposed on the public edge.

A policy blocking only `/realms/master/...` does not replace blocking `/admin/...`. It can also break admin login paths while still failing to prevent the admin API from being reached over other paths.

## 7. Administrator Login Flows Must Still Work Properly

The Admin Console still requires authentication interactions. Depending on configuration, the admin browser may navigate to the public hostname or a designated realm endpoint to complete the flow, then return to the console hostname.

When designing a dedicated path, verify the entire sequence:

1. The administrator connects via VPN or access proxy.
2. The browser opens the admin hostname with a valid certificate.
3. The console redirects to the expected login endpoint.
4. The administrator completes MFA or the required authentication method.
5. The browser returns to the console and calls the admin API over the controlled path.
6. Logout and session expiration behave per policy.

If this path breaks, do not open all of `/admin/` on the public edge as a "quick fix." Identify which endpoint, origin, hostname, cookie, or redirect URI is mismatched.

### Strong Authentication and Privileged Sessions

Enforce appropriate MFA for administrators; consider phishing-resistant methods when deployment requirements allow. Admin session policies must reflect privilege levels and working conditions.

Avoid using privileged accounts for routine daily tasks when unnecessary. Scope permissions by realm/task, inspect composite roles and effective delegation, and avoid granting full privileges just because an automation job needs to edit a small set of resources.

An access proxy authenticating users does not replace Keycloak authorization. Both layers must independently verify the request is valid.

## 8. Admin Automation Needs Its Own Path and Own Identity

Jobs creating clients, syncing groups, or updating configurations often call the Admin REST API without going through a browser UI. Testing only the console can miss this group.

Automation design should define:

- Which runners or environments are allowed to reach the admin edge.
- Which client/service account or authentication mechanism is used.
- Least-privilege permissions for the required operations.
- Where credentials are stored and the rotation procedure.
- How changes are audited and linked to specific runs.
- How admin credentials are prevented from being used from out-of-design sources.

Do not share one personal admin account across multiple pipelines. A compromised credential must have a clear scope for investigation and revocation.

If using mTLS between automation and the admin edge, API authorization must still be checked at Keycloak. A machine certificate validates a connection-level relationship; it does not replace business-level admin permissions.

### Pre-Issued Tokens

Blocking the public admin login path does not automatically invalidate already-obtained admin tokens. If admin credentials or tokens are suspected compromised, revoke affected sessions/tokens, review resulting activity, and block appropriate API paths.

Similarly, an attacker already positioned inside the admin network can bypass source-restriction layers. Auditing and least privilege are therefore necessary inside the private path as well.

## 9. Protecting the Backend and Paths Bypassing the Edge

After establishing two edges, check whether any paths lead straight to the backend:

- Legacy services or other load balancers left over from older configurations.
- NodePorts, published ports, or temporary firewall rules.
- Secondary DNS records, default ingresses, or wildcard hostnames.
- IPv6 addresses lacking equivalent IPv4 policies.
- Open test ports, tunnels, or standby environments.
- Paths from another tenant/workload in a shared network.

If such paths exist, callers can bypass the public edge's path policy.

Do not rely solely on backend IPs being "hard to guess." Network controls must block unauthorized sources, and deployment configs must prevent accidental re-exposure of backend ports.

Also restrict permissions to modify routes, ingresses, and firewalls. Someone able to edit the public edge to route `/admin/` to the backend can undermine the designed boundary even if they are not directly a Keycloak administrator.

## 10. Verifying Path Separation

A meaningful test must verify both blocking behavior and legitimate operation.

| Test | Expected result |
|---|---|
| User logs in via public hostname | Allowed flow completes |
| Application fetches token/JWKS per config | Operates normally |
| Open console URL via public hostname from Internet | Rejected by public edge or not routed to admin functions |
| Call Admin REST API via public hostname | Blocked at public access layer |
| Open private admin hostname outside access conditions | Blocked per private-path policy |
| Valid administrator opens console via private path | Logs in and exercises exact granted permissions |
| Regular user via private path | Gains no admin privileges just by entering the network |
| Authorized automation calls right API | Succeeds within required permission scope |
| Automation attempts out-of-scope action | Rejected by Keycloak |
| Access backend IP/port from unauthorized source | Blocked by network |
| Access health/metrics from Internet | Not exposed beyond design |
| Fail over to standby region | Path-separation policy remains intact |

### Distinguish Edge Blocking from Missing-Token Rejection

An Admin API request without credentials may receive `401` or `403` from Keycloak. That confirms an authentication/authorization check is running, but does not prove the API has been removed from the public path.

If the goal is that the public edge does not serve the admin API, you need evidence that the route is blocked at the edge and the request does not reach the backend as designed. Combine responses, edge logs, and backend logs to identify which layer actually made the decision.

Do not rely solely on HTTP status codes. A custom error page or a redirect route can mask the actual path taken.

### Real Admin Credentials Are Not Needed for Every Test

Most reachability and routing checks can use requests containing no secrets and cross-check logs. Tests needing permission verification should use clearly scoped test accounts/clients, avoiding feeding privileged bearer tokens into uncontrolled tools.

## 11. Observability and Auditing Across Both Streams

Separating public and admin traffic helps surface anomalous behavior:

- Requests targeting `/admin/` or variants at the public edge.
- New sources attempting to reach the private admin hostname.
- Repeated admin authentication or MFA failures.
- Creating/deleting clients, changing redirect URIs, altering identity providers, or changing key providers.
- Granting privileged roles, adding admin group members, or expanding service account permissions.
- Changing routes, proxy policies, allowlists, or hostname configurations.

Audits should link subject, source, timestamp, resource, and change type according to system capabilities. Do not log client secrets, passwords, Authorization headers, or full tokens as evidence.

Edge alerts and Keycloak admin events complement each other. A request blocked by the edge may never appear in Keycloak logs; a valid operation through the private edge still needs inspection if the change itself is risky.

## 12. Rolling Out Separation from an Open System

If the current system publishes both login and administration on one hostname, migrate in sequence:

1. Inventory administrators, automation, and dependent flows.
2. Prepare the dedicated hostname/path, TLS, DNS, and access policy.
3. Configure admin URLs per the running Keycloak version's capabilities.
4. Thoroughly test console, Admin API, login, assets, and logout over the new path.
5. Migrate automation and operational workflows to the private path.
6. Enforce blocking the admin path group at the public edge.
7. Check for bypass paths and monitor impact.
8. Remove temporary configs and update support/recovery runbooks.

Do not keep public admin routes open indefinitely because one pipeline has not migrated. Assign an owner, a target completion date, and a plan to handle that pipeline.

### Admin Access Recovery Plan

Have a procedure ready if the VPN or access proxy fails. The recovery path must be protected, restricted to authorized users, audited, and rehearsed.

Never leave an Internet ingress permanently open as an unmonitored "backup door." If an emergency procedure alters network policy, include a step to revert the change and re-verify the boundary afterward.

Access recovery capability does not mean bypassing strong authentication or issuing a shared full-privilege credential to everyone on call.

## 13. Example: Learning Platform with Internet Users

A platform uses the `learning` realm for students and instructors. Initially, `https://sso.example.com` sent all requests to Keycloak, including the console and Admin REST API.

New design:

| Component | Design |
|---|---|
| Students / instructors | Continue using public hostname for enabled identity flows |
| APIs and apps | Use the same agreed issuer; do not change issuer just because admin is separated |
| Administrators | Use `https://admin-sso.example.com` behind access proxy and policy-compliant MFA |
| Client-config pipeline | Runs on authorized runners with dedicated identity and scoped permissions |
| Public edge | Does not route admin console/API; serves only verified public scope |
| Backend | Accepts connections only from selected edges/infrastructure |
| Monitoring | Reaches management interface over appropriate internal path |

During testing, the team found the console was blocked on the public hostname, yet `/admin/realms/...` was still forwarded by a legacy route. The UI failing to open was therefore insufficient. After fixing the route and checking logs, admin requests via the public edge no longer reached admin functions.

On another occasion, automation called the backend service directly and thus continued working despite not migrating to the admin edge. This was a bypass path to resolve per policy, not proof that the migration plan was complete.

## 14. Misconceptions to Avoid

### "A Separate Admin Hostname Means We Have a Separate Admin Network"

DNS and URL configuration do not enforce source restrictions by themselves. An enforcement layer controlling reachability must exist, and you must verify no alternate path bypasses it.

### "We Closed the Management Port So the Admin API Is No Longer Public"

Health/metrics and the Admin REST API are different groups. Inspect actual listeners and serving paths for each group.

### "The Admin API Has Authentication, So Access Restrictions Are Unnecessary"

Authentication and access-path restrictions complement each other. Separating paths shrinks exposure, while Keycloak continues checking identity and permissions on every operation.

### "Blocking Only the `master` Realm Is Enough"

Administration can involve other realms, and the Admin API resides under its own admin URL group. Map everything thoroughly rather than inferring from one default realm.

### "VPN Makes Every Machine Inside Trustworthy"

Devices or workloads inside a private network can still be compromised. Individual identities, MFA where appropriate, least privilege, and auditing are still needed.

### "Separating Admin Requires Changing the Users' Issuer"

Typically the goal is keeping the public issuing identity stable while changing the admin path. If an architecture alters the issuer, evaluate it as a separate trust-relationship change.

## 15. Completion Criteria

Separating admin access paths is complete only when:

- Both the console and Admin REST API are covered by the private-path policy.
- The public edge does not route admin requests to admin functions as designed.
- The backend has no direct access paths outside the permitted scope.
- Health/metrics and operational interfaces are protected separately per purpose.
- Administrators and automation can still perform legitimate tasks with appropriate permissions.
- Public login flows, account self-service, and protocol integrations remain unbroken.
- Hostname, proxy headers, and issuer maintain consistency.
- Auditing, alerting, failover, and access recovery procedures have been verified.

A secure admin path requires three things to coexist: only selected sources can reach it, callers authenticate with appropriate identities, and each operation is permitted only within necessary privilege scope.