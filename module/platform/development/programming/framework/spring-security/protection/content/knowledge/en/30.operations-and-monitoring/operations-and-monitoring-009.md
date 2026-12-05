# Deploying HSTS Policies by Administrative Scope

In the **Operations and Monitoring** chapter of `SPRING_SECURITY_HTTP_PROTECTION`, deploying HTTP Strict Transport Security (HSTS) is more than adding a response header. HSTS is a commitment by the hostname owner that browsers must continue connecting over HTTPS for a specified duration, even when users type `http://` or click old HTTP links. When the policy expands with `includeSubDomains` or enters browser preload lists, that commitment also affects systems, teams, and partners that may sit outside the Spring Security application's direct control.

This lesson focuses on **deploying HSTS within the right administrative scope**: identifying who operates each hostname, inventorying TLS dependencies before expanding scope, configuring consistently in Spring Security or a reverse proxy, ramping `max-age` gradually, monitoring results, handling incidents, and planning rollbacks. Examples apply to both Servlet and Reactive/WebFlux apps behind load balancers, ingresses, or API gateways.

## 1. What Does HSTS Protect, and What Does It Not Protect?

An HTTPS response can carry the header:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=300
```

A browser receiving and accepting this header over a **valid HTTPS connection** remembers that the hostname must only be accessed via HTTPS for 300 seconds. While valid, if a user or page attempts to visit `http://portal.example.com/`, the browser automatically upgrades it to `https://portal.example.com/` **before sending an HTTP request onto the network**. On an HSTS connection, severe TLS certificate errors have no normal click-through bypass like non-HSTS websites.

HSTS helps mitigate **SSL stripping/downgrade** attacks on subsequent browser visits. However, a browser that has never seen the header from that hostname remains exposed on its **first visit** over HTTP. HSTS preload can close this gap for browser-known hostnames, yet demands much tighter long-term scope governance.

HSTS does not perform the following:

- It does not provision certificates, renew TLS, fix certificate chains, or create HTTPS listeners for services still running HTTP.
- It does not replace server-side HTTP-to-HTTPS redirects for clients that do not yet know HSTS.
- It does not replace CSRF, CORS, CSP, `Secure` cookie controls, authentication/authorization, other security headers, or Spring Security's HTTP firewall.
- It does not guarantee every API client, CLI, service-to-service caller, or HTTP library caches and enforces HSTS like a browser. Those clients require separate TLS/HTTPS configuration.
- It does not protect another hostname simply because two hostnames share an IP, load balancer, or the same application.

For URLs with ports, HSTS still scopes by **hostname**. When upgrading `http` to `https`, default HTTP port 80 changes to default HTTPS port 443, whereas other explicit ports are normally kept. Thus systems running `http://host:8080` under an HSTS-covered domain must verify HTTPS support on that port or change routing/architecture before turning on broad policies.

## 2. Understanding Directives and Hostname Scope Accurately

| Directive | Effect | Operational Consequence |
| --- | --- | --- |
| `max-age=N` | Caches the hostname's HSTS policy for **N seconds** from the most recent valid HTTPS response | Each fresh header extends the expiration window; large values are slow to reverse |
| `includeSubDomains` | Extends the hostname's HSTS to **all child hostnames**, at every level underneath | Can impact legacy systems, partner-managed subdomains, and future DNS records |
| `preload` | Signals intent to register the hostname in HSTS preload lists | Emitting the directive alone does not preload the hostname; requires formal submission and meeting current criteria |
| `max-age=0` | Clears cached policy **only for the exact hostname emitting the header** when received over valid HTTPS | Does not clear independent child policies, parent-inherited HSTS, or published preload entries |

Example DNS hierarchy:

```text
example.com                         (parent domain)
├── portal.example.com              (user application)
│   └── api.portal.example.com      (application API)
├── payroll.example.com             (separate system)
└── legacy.example.com              (legacy HTTP service)
```

If `portal.example.com` returns `Strict-Transport-Security: max-age=300; includeSubDomains`, browsers apply the policy to `portal.example.com`, `api.portal.example.com`, and children of `portal.example.com`. That policy **does not apply** to `example.com`, `payroll.example.com`, or `legacy.example.com`.

If `example.com` returns a policy with `includeSubDomains`, all child hostnames above fall under HSTS, including hostnames created later. `legacy.example.com` emitting `max-age=0` or a shorter policy **cannot override** the active parent policy from `example.com`; browsers store parent and child policies independently.

**Never equate "managing an app" with "managing the domain".** An application team may own `portal.example.com` without authority over `example.com` or sibling apps underneath. Nor does pointing a CNAME to a CDN/provider transfer hostname governance obligations: visitors receive policies bound to the hostname they visit.

## 3. Mapping Ownership Before Changing Configuration

Before expanding HSTS scope, operations needs a **complete inventory across the target domain scope**, covering active hostnames, standby hostnames, partner integrations, legacy addresses, and planned future hostnames. Inventorying endpoints inside a single repository is not enough.

| Illustrative Hostname | Operational Owner | Current TLS State | Self-Approvable Policy | Conditions for Expansion |
| --- | --- | --- | --- | --- |
| `portal.example.com` | Portal app team | HTTPS active with HTTP redirect | HSTS for **this exact hostname** | Verify all routes, edge, error responses, and certificate rotation |
| `api.portal.example.com` | API team | HTTPS active | HSTS for API hostname if used by browsers | If Portal sets `includeSubDomains`, API must stay HTTPS-ready at all times |
| `payroll.example.com` | Payroll team | HTTPS; certs renewed by another team | Only after aligning with Payroll | Covered if apex `example.com` enables `includeSubDomains` |
| `legacy.example.com` | External vendor | HTTP-only | Cannot apply HSTS yet | Must migrate service to HTTPS or move access path before parent sets broad policy |
| `example.com` | Shared DNS/platform team | HTTPS with many subdomains | Only via cross-team approval | Inventory every DNS delegation, CDN, test environment, and legacy host |

The inventory should name **decision owners**, where headers are configured (app, ingress, CDN, WAF), certificate issuance/renewal methods, TLS termination points, HTTP redirects, subdomain coverage, and incident contacts. Checklist items:

1. **Live DNS:** A/AAAA, CNAMEs, wildcards, zone/subzone delegations, low-traffic hosts, redirect domains, and temporarily paused systems.
2. **Live TLS:** valid certificates per hostname/SNI, complete chains, automatic renewal, standby load balancers, `4xx`/`5xx` error paths, DR environments, and partner endpoints.
3. **Access channels:** websites, OAuth/OIDC callbacks, deep links, static assets, file downloads, `wss://` WebSockets, non-standard ports, and hardcoded `http://` URLs.
4. **Change authority:** which team can issue certs, edit DNS, operate edge rules, and respond to incidents for **each hostname** under the planned scope.
5. **Recoverability:** who can push urgent edge changes, config backups, deployment windows, TLS alerts, and user communication plans.

A hostname with an unidentified owner must never be assumed "unused". If you intend to enable `includeSubDomains` on a parent while HTTP-only or unowned hostnames remain, resolve those gaps **before deploying**.

## 4. Choosing Protection Scope in Stages

Three distinct decision levels:

**Single app/hostname level:** enable HSTS on `portal.example.com` with `includeSubDomains=false`, `preload=false`. This is the right starting point when the Portal team controls only its own hostname. It runs smoothly alongside HTTPS redirects and existing Servlet/Reactive protections.

**Subdomain tree level:** enable `includeSubDomains` on `portal.example.com` only when owning or holding operational HTTPS commitments for **every hostname underneath**, including future hostnames. Subdomain creation workflows must enforce automated TLS/HSTS checks prior to DNS publication.

**Parent domain or preload level:** deploy only with governance approval covering the entire domain and subdomains, coordinated DNS/cert/redirect management, full HTTPS readiness across all dependencies, and active incident procedures. This is an organizational decision, not something one dev team flips on at the apex alone.

A pilot rollout can step through the following stages; durations are **illustrative examples** to adjust per traffic and verification cadence:

| Stage | Illustrative Header on Pilot Hostname | Purpose | Criteria to Advance |
| --- | --- | --- | --- |
| Preparation | No new HSTS yet; HTTPS and redirects active | Inventory, verify TLS and recoverability | Owner assigned, auto-renewing certs, endpoints/edge tested |
| Canary | `max-age=300` | Test impact over a few minutes | Zero TLS errors, mixed-scheme issues, or broken client/browser flows |
| Short-term | `max-age=86400` | Collect at least one day of data and test failover | Metrics meet criteria; on-call ready |
| Medium-term | `max-age=604800` or `max-age=2592000` | Observe across multiple deploy/renewal cycles | No unscheduled HTTP dependencies remain |
| Long-term | `max-age=31536000` | Maintain stable ~1-year policy | Stable certs, ownership, SLOs, and incident processes |
| Scope expansion | Add `includeSubDomains` at approved level | Cover your managed hostname tree | Complete inventory + sign-off from all affected owners |
| Preload, if truly needed | E.g., `max-age=63072000; includeSubDomains; preload` | Defend first-ever visit on supporting browsers | Meets current `hstspreload.org` rules and long-term approval |

There is no technical requirement to step through those exact numbers. The core point is to **start within the scope the team truly operates, gather evidence, and increase commitment windows gradually**. As `max-age` grows, browsers persist the policy longer even if a deployment is later rolled back.

## 5. Configuring HSTS in Spring Security Servlet

Spring Security enables HSTS by default on HTTPS responses. In its common default configuration, a one-year `max-age` and `includeSubDomains` are enabled while `preload` is off. That means **leaving defaults untouched is not always appropriate** for short pilot tests or single-hostname teams. Declare the approved policy explicitly.

Servlet example using Spring Security with form login, a five-minute canary window, and **no** child-hostname coverage:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(300)
                    .includeSubDomains(false)
                    .preload(false)))
            .build();
    }
}
```

Corresponding HTTPS response header:

```http
Strict-Transport-Security: max-age=300
```

When reviewing a `SecurityFilterChain`, check other chains in the app too: login, static, health, error, admin, and API routes may hit different chains or bypass Spring Security filters altogether. HSTS is a **per-hostname** policy, so any valid HTTPS response carrying the header on that hostname affects **every path** on that hostname. You cannot scope browser HSTS caching solely to `/admin/**`.

Spring Security Servlet normally writes HSTS only when the request is recognized as **secure** (`request.isSecure()`). If TLS terminates at a reverse proxy that forwards plain HTTP to the app, the app may not treat the request as HTTPS — which is why checking headers on a local HTTP port differs from hitting the public HTTPS hostname.

## 6. Configuring in Spring Security Reactive/WebFlux

WebFlux applications use `ServerHttpSecurity` and `SecurityWebFilterChain` instead of `HttpSecurity`. Equivalent canary policy:

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveSecurityConfiguration {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/public/**").permitAll()
                .anyExchange().authenticated())
            .headers(headers -> headers
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofMinutes(5))
                    .includeSubdomains(false)
                    .preload(false)))
            .build();
    }
}
```

Method casing differs between the two DSLs: Servlet uses `includeSubDomains`, while Reactive uses `includeSubdomains`. This snippet shows only the HSTS piece; in a real application, combine it with authentication, CSRF, CORS, sessions, and remaining security headers per business requirements. Test both HTTP responses through the WebFlux filter chain and live responses at the edge.

## 7. Deploying at the CDN, Ingress, or Reverse Proxy

In Spring Boot deployments, the path typically looks like:

```mermaid
flowchart LR
    B[Browser] -- HTTPS --> E[CDN / WAF / Ingress]
    E -- Internal HTTP or HTTPS --> A[Spring Boot Servlet / WebFlux]
    A --> D[(Database / services)]
    E -- HSTS header on HTTPS response --> B
```

When the **edge** terminates TLS and controls all responses for a hostname, setting HSTS at the edge often unifies static responses, error pages, redirects, caches, and routes bypassing Spring Security. App and edge configurations must agree: designate a single **header owner** or at least verify no conflicting HSTS values appear in the same response.

NGINX example for a hostname authorized for canary deployment:

```nginx
server {
    listen 80;
    server_name portal.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name portal.example.com;

    # Certificate/key paths must be provisioned and managed securely.
    ssl_certificate     /etc/nginx/tls/portal.crt;
    ssl_certificate_key /etc/nginx/tls/portal.key;

    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://spring-app-internal;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

`always` ensures NGINX emits the header even on many error responses, though you must inspect `add_header` inheritance rules whenever child `location`/`server` blocks declare their own headers, as that can drop parent headers on specific routes. Ensure the HSTS block applies only to the **corresponding HTTPS vhost**, not a catch-all vhost serving out-of-scope hostnames. This illustration is not a complete production config for TLS, proxy timeouts, health checks, and hardening.

If HSTS is emitted by the application behind a proxy, use `ForwardedHeaderFilter` (Servlet), `ForwardedHeaderTransformer` (WebFlux), or Spring Boot/container forwarded-header strategies per architecture. **Trust `Forwarded`/`X-Forwarded-*` only from trusted proxies** and strip/overwrite client-supplied headers at the edge. Trusting arbitrary internet headers skews schemes, hosts, and URLs and opens other vulnerabilities. If the edge already owns HSTS, the app does not need forwarded headers solely to emit HSTS.

**HTTP redirects and HSTS complement each other:** HTTP listeners should still issue `301`/`308` redirects to HTTPS for clients lacking the policy; once a browser caches HSTS, upgrades happen before an HTTP request leaves the client. An HSTS header returned over plain HTTP is ignored by browsers, even on redirect responses.

## 8. Pre- and Post-Deployment Policy Verification

### Checking Public Endpoints over HTTP and HTTPS

From an environment with access to the real hostname, test both paths:

```bash
# Verify TLS certificate using curl's default verification behavior.
curl -sSI https://portal.example.com/login

# HTTP should redirect to HTTPS; an HSTS header over HTTP creates no new policy.
curl -sSI http://portal.example.com/login

# Also check error/other paths; substitute a real system endpoint.
curl -sSI https://portal.example.com/not-found
```

Inspect the **final HTTPS response**, HTTP redirect status/`Location`, and count of `Strict-Transport-Security` headers. Never pass `curl -k` to bypass certificate validation in acceptance evidence: HSTS requires a trusted HTTPS connection. Seeing the header in `curl` does not prove browsers cached HSTS; curl's HSTS options do not substitute for real browser verification.

Check routes returning `200`, `302`, `401`, `403`, `404`, `429`, `500`, static assets, edge redirects, CDN cache hits, and fallback flows if they share the hostname. Header emission across all responses must be verified at the **actual header-emitting point**.

### Testing Servlet with MockMvc

When the Spring Security app writes the header, test the filter chain with simulated HTTPS/HTTP. Assuming the canary policy above and `spring-security-test` on the classpath:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class HstsHeaderTest {
    @Autowired MockMvc mockMvc;

    @Test
    void emitsHstsOnHttpsResponse() throws Exception {
        mockMvc.perform(get("/login").secure(true))
            .andExpect(header().string("Strict-Transport-Security", "max-age=300"));
    }

    @Test
    void doesNotEmitHstsOnPlainHttpResponse() throws Exception {
        mockMvc.perform(get("/login").secure(false))
            .andExpect(header().doesNotExist("Strict-Transport-Security"));
    }
}
```

These two tests verify the **configured Servlet filter chain inside the app**. They do not prove CDNs, ingresses, or browsers receive the same response. When the edge owns HSTS instead of Spring Security, test at the proxy/E2E layer rather than forcing app tests to assert HSTS.

In Reactive, initialize `WebTestClient` with the security filter chain to test HTTPS and HTTP schemes in a mock context, then verify via the public hostname. With multiple `SecurityWebFilterChain`s, confirm test requests hit the intended chain; avoid inferring configuration from a single URL.

### Checking Real Browser Behavior

1. In a clean browser profile with no cached HSTS, visit the site over HTTPS, inspect Response Headers, and confirm certificate validity.
2. Revisit `http://portal.example.com/...` and inspect Network/DevTools to verify the request upgrades to HTTPS. Depending on the browser, this upgrade may appear as an internal redirect.
3. Test from another tab, legacy links, login/logout forms, CSS/JS assets, and cross-domain redirects. Confirm all resources load over valid HTTPS.
4. When testing `includeSubDomains`, verify a real child hostname **within your authorized test scope**. Never probe hostnames outside your administrative scope just to prove HSTS.
5. After lowering `max-age` to `0` in a pilot environment, confirm the browser received the fresh HTTPS response and check state in a separate profile. Do not assume "removed" simply because new config deployed: offline browsers or parent/preload HSTS policies may still enforce HTTPS.

In automation, validate `Strict-Transport-Security` via HTTP probes and redirects/TLS via synthetic browsers. Because HSTS state lives client-side, run tests in both clean profiles **and** profiles holding previously cached policy — the two catch different defects.

## 9. Monitoring During Rollout and Long-Term Operations

An HSTS deployment is never complete simply because a pipeline returns `200`. Monitor **headers**, **certificates**, **redirects**, **HTTPS availability**, and **DNS scope changes** concurrently.

| Signal | How to Check | Meaning and Action |
| --- | --- | --- |
| HSTS header at public endpoint | Synthetic HTTPS probes checking presence, directives, and count | Catches dropped headers, accidental `includeSubDomains`/`preload`, or edge/app conflicts |
| TLS certificates | Track expiry dates, CA/chain, SAN/SNI, auto-renewal across all regions/edges | Prevents outages where HSTS browsers refuse connections due to broken TLS |
| HTTP → HTTPS redirects | HTTP probes against right hosts and core routes checking `Location`/loops | Protects clients without HSTS and catches broken scheme/forwarded headers |
| HTTPS availability & latency | SLOs by region, endpoint, CDN/ingress, and backend | Detects real outages, even when headers still appear on error responses |
| Per-route error rates | `4xx`, `5xx`, frontend errors, support tickets post-deploy | Pinpoints mixed content, stale HTTP callbacks, legacy endpoints, and auth failures |
| DNS inventory & ownership | Reconcile zones/delegations and check new hostnames pre-DNS | Prevents HTTP-only new hostnames from falling under a parent policy |
| Policy scope | Monitor edge/app config changes, owner reviews, and approval audits | Ensures `includeSubDomains` and preload are never enabled without authorization |
| Clean vs HSTS-cached browser checks | Scripted E2E in test environments | Separates first-visit bugs, long-lived policy bugs, and redirect bugs |

Never use declining plain-HTTP request counts as your sole success metric: HSTS-cached browsers stop sending HTTP requests to the host, while service-to-service and non-HSTS clients may still hit HTTP. Incomplete sampling can create an illusion of health while browsers are stuck behind certificate errors.

Alerts need specific owners and actionable runbooks: upcoming certificate expiries, renewal failures, missing or altered headers, new HTTP endpoints under an `includeSubDomains` domain, or route/hostname edits by another team. Unowned signals only create operational noise.

## 10. Incident Handling and Rollback Limits

Suppose operations enables `max-age=31536000; includeSubDomains` on `example.com` while `legacy.example.com` still supports only HTTP. Browsers receiving the parent's HSTS automatically force HTTPS on `legacy.example.com`, rendering the legacy endpoint unreachable for those browsers. Stripping headers on `legacy.example.com` or serving plain HTTP redirects **will not** fix the problem.

Sound response order:

1. Identify affected hostnames, browsers, parent/child policies, and preload status; verify live TLS at every edge.
2. **Prioritize restoring valid HTTPS** for the affected hostname — including matching certificates and app routing — because HSTS-compliant browsers refuse to downgrade to HTTP.
3. If your team owns the policy-emitting hostname and must retract the policy, emit `Strict-Transport-Security: max-age=0` from a **valid HTTPS response on that exact hostname** per emergency change procedure. This affects only browsers that **receive the fresh response**.
4. If the parent policy sets `includeSubDomains`, remediate at the parent hostname; emitting `max-age=0` on a child does not override the parent. If the child also has an independent policy, retract both if needed.
5. If a hostname is already on browser preload lists, changing headers or requesting removal does not take immediate effect across browsers. Propagation depends on browser release schedules; keep supporting HTTPS.
6. After remediation, test clean profiles, cached profiles, and affected browsers/regions; tighten ownership inventories, standby tests, and approval gates before re-attempting rollout.

When shrinking `max-age` from one year to five minutes, browsers holding the one-year policy must receive a fresh HTTPS response before adopting the shorter value; otherwise they keep enforcing the old policy until expiration. **Removing the header entirely also does not actively clear client-cached state.** That is why canarying before raising `max-age` and scope is essential.

## 11. Combining with Other HTTP Defense Layers

HSTS governs how **browsers select the transport protocol for a hostname**. The controls below solve distinct problems and must be deployed consistently alongside it:

| Mechanism | Relationship to HSTS |
| --- | --- |
| HTTPS redirects | Moves clients lacking HSTS to HTTPS; does not replace pre-request upgrades on HSTS-aware clients |
| `Secure`, `HttpOnly`, `SameSite` cookies | Protects cookie transport and usage; HSTS does not automatically enable cookie attributes |
| CSRF protection | Validates state-changing requests under cookies/sessions; HSTS does not prevent CSRF |
| CORS | Governs cross-origin response access and requests; HTTPS does not grant cross-origin access |
| CSP / `upgrade-insecure-requests` | Restricts or upgrades insecure resource references in documents; HSTS governs connections to remembered hostnames |
| Other security headers | `X-Content-Type-Options`, anti-framing, cache controls, etc. still require separate management |
| HTTP firewall | Validates and normalizes incoming app requests; does not replace TLS or HSTS |
| Session management | Protects sessions, logout, fixation, and tokens; relies on stable HTTPS |

Never design around HSTS as a band-aid for hardcoded `http://` URLs inside an application. HSTS works only for supporting browsers and hostnames with cached policies. Update links, redirects, callbacks, API URLs, and assets to HTTPS in configuration and code.

## 12. Practice Exercise: Scoping HSTS by Administrative Authority

Suppose the Portal team operates `portal.example.com` and `api.portal.example.com`; Platform manages `example.com`; Legacy runs `legacy.example.com`, currently HTTP-only. Design two options:

**Option A: deploy strictly for `portal.example.com`.** Portal starts with `max-age=300` and `includeSubDomains=false`, verifying HTTPS, redirects, certificate rotation, login/logout, and API callbacks. After a stable monitoring window, `max-age` can increase. `api.portal.example.com` needs its own policy if direct protection is desired without depending on browsers having visited `portal.example.com`.

**Option B: enable `includeSubDomains` on `example.com`.** Prior to approval, Platform must prove `legacy.example.com` migrated to HTTPS or moved outside the covered tree; teams must inventory DNS delegations, wildcards, and standby subdomains, and demonstrate TLS recovery. Without those prerequisites, keep deployment scoped tightly until resolved.

A complete deployment report must record: who owns each hostname/tree, why the chosen `max-age` fits, where headers are emitted, curl/browser and before/after monitoring results, rollback criteria, residual risks, and when scope expansion is permitted. Never assume adding `includeSubDomains` or `preload` is "safer" without operational HTTPS authority across every affected domain.

## 13. Acceptance Checklist

1. Distinguished **hostname**, **subdomain tree**, and **parent domain**; approvers hold authority over the corresponding scope.
2. Inventoried DNS, certificates, HTTP(S) ports, callbacks, legacy systems, partners, and renewal/failover paths.
3. Assigned clear HSTS ownership (Spring Security or edge), preventing missing or conflicting headers; live HTTPS responses verified via public hostnames.
4. Configured `max-age`, `includeSubDomains`, and `preload` per approved roadmap, recognizing Spring Security's default HSTS can be broader than canary policies.
5. Confirmed HTTP → HTTPS redirects, TLS trust chains, and auth/session/asset flows work in browsers and through proxies.
6. Executed probes, appropriate Servlet/Reactive tests, E2E across clean and cached profiles, and smoke tests for covered child hostnames.
7. Configured alerts for TLS errors, header changes, new DNS records, and HTTPS SLOs with assigned owners, HTTPS recovery runbooks, and documented rollback limits.
8. Considered preload only once the system is mature and long-term HTTPS commitments are secured for the entire covered scope.

HSTS works best when browser policy **matches an organization's real operational capability**. A single legacy hostname or expired certificate inside a broad HSTS tree can lock out users for extended periods. Picking the right scope, verifying TLS at the public edge, ramping durations incrementally, and monitoring continuously are core requirements of HTTP protection operations.

### References

- [Spring Security — Security HTTP Response Headers (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Security HTTP Response Headers (Reactive)](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security)
- [HSTS preload service — submission guide and current requirements](https://hstspreload.org/)
