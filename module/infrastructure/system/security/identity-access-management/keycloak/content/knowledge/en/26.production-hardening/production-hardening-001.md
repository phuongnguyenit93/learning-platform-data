# Fixed Hostname and Consistent Issuer

In a centralized login system, Keycloak's public address is part of the trust configuration. Applications do not merely need to reach the server; they must also identify the exact token-issuing system, fetch the right metadata, and send users to the right login address.

A Keycloak cluster may have multiple nodes, multiple IPs, and multiple internal network paths, but a realm sharing the same issuing identity must have a **consistent issuer**. If the issuer changes depending on the node, request headers, or proxy path, logins can fail intermittently and token source validation can become misconfigured.

This lesson belongs to the **Production Hardening** chapter and presents how to choose a canonical hostname, coordinate TLS and reverse proxies, verify the issuer, and manage address changes without weakening authentication. The principles apply to web applications, mobile applications, APIs, gateways, and background services using Keycloak, independent of framework.

## 1. How Do Hostname, Public URL, and Issuer Differ?

Suppose Keycloak's public address is:

```text
https://sso.example.com
```

The realm serving the learning platform is `learning`. The OIDC issuer typically has the form:

```text
https://sso.example.com/realms/learning
```

The realm's discovery document is fetched at:

```text
https://sso.example.com/realms/learning/.well-known/openid-configuration
```

In this model:

| Concept | Example | Role |
|---|---|---|
| Public hostname | `sso.example.com` | DNS name used by parties to access the service |
| Public base URL | `https://sso.example.com` | Published scheme, hostname, port if any, and base path |
| Realm | `learning` | Configuration and identity domain within Keycloak |
| Issuer | `https://sso.example.com/realms/learning` | Exact identifier of the token issuer for the realm |
| Backend address | `http://kc-node-1.internal:8080` | Transport address between proxy and node, usually not the public issuer |
| Client redirect URI | `https://app.example.com/oidc/callback` | Where the application receives the login result, part of client configuration |

The issuer is not just the hostname. Differences in scheme, port, or path can also produce a different issuer. Renaming a realm also affects the issuer via the realm path.

### The Issuer Is an Identifier String Requiring Exact Matching

The following values must not be automatically treated as the same issuer:

```text
https://sso.example.com/realms/learning
http://sso.example.com/realms/learning
https://sso.example.com:8443/realms/learning
https://sso.example.com/auth/realms/learning
https://sso-alias.example.com/realms/learning
```

Applications must follow the issuer-matching rules of the corresponding protocol/library, and must not arbitrarily ignore the scheme, port, or path just to "make login work." Nor should they normalize trailing slashes or other URL components on their own in a way that relaxes validation conditions.

## 2. Why Is a Fixed Hostname a Security Requirement?

### 2.1. Stabilizing the Trust Boundary

Resource servers typically validate the `iss` claim of access tokens. OIDC applications use metadata and validate the ID token's issuer according to the flow. If each node issues a different issuer, the relying party may encounter validation failures depending on which node serves the request.

A dangerous workaround is disabling issuer validation or accepting any issuer ending with the realm name. This breaks the binding between the token and the exact issuing system.

A fixed hostname helps the system maintain a single public identity even when the underlying infrastructure changes.

### 2.2. Reducing Dependence on Request-Supplied Headers

When a system constructs URLs from `Host`, `Forwarded`, or `X-Forwarded-*` without proper trust constraints, the sender can influence the generated addresses.

Depending on the feature and configuration, the consequences can affect redirects, email links, metadata, or other URLs. Fixing the hostname and trusting only headers supplied by controlled proxies reduces this attack surface.

A fixed hostname does not replace client redirect URI validation. The two configurations protect two different relationships: the identity provider's address and the redirect destination back to the application.

### 2.3. Limiting Exposure of Internal Topology

If discovery or redirects contain `kc-node-2.internal:8080`, the user's browser may be unable to reach it while simultaneously receiving unnecessary information about the internal network.

Backend addresses should serve internal transport. Public metadata must reflect the chosen and verified access architecture.

## 3. Choose a Canonical Address Before Deployment

A good choice must remain stable long enough for applications and partners to configure trust. Before locking in an address, determine:

- A domain owned by the organization with a plan for ongoing maintenance.
- HTTPS with a valid certificate for the published hostname.
- The public port and whether there is a path prefix.
- The realm corresponding to the environment, tenant, and identity isolation model.
- Which applications, APIs, and partners need access to discovery, JWKS, and other endpoints.
- How external users and internal workloads reach the same issuer identity.

Example of environment separation:

| Environment | Public address | Example realm issuer |
|---|---|---|
| Production | `https://sso.example.com` | `https://sso.example.com/realms/learning` |
| Staging | `https://sso.staging.example.com` | `https://sso.staging.example.com/realms/learning` |
| Shared Development | `https://sso.dev.example.com` | `https://sso.dev.example.com/realms/learning` |

Having the same realm name does not make different environments the same issuer. Production relying parties must not accept a staging issuer just because they share the same claim structure or run the same software.

Do not use the hostname of a single pod or VM as the realm's public address if the service will replace nodes or scale the cluster.

## 4. The Reverse Proxy Must Preserve the Public Address

A common architecture:

```mermaid
flowchart LR
    USER[Browser or application] -->|HTTPS sso.example.com| EDGE[Reverse proxy / Load balancer]
    EDGE -->|Controlled backend connection| KC1[Keycloak node 1]
    EDGE -->|Controlled backend connection| KC2[Keycloak node 2]
    KC1 --> DB[(Database)]
    KC2 --> DB
    API[Resource server] -->|Discovery / JWKS via canonical address| EDGE
```

TLS may terminate at the proxy or remain encrypted all the way to Keycloak. That choice must be paired with the right public scheme configuration and network boundaries.

### Illustrative Configuration Example

For Keycloak versions with corresponding hostname and proxy options, an example without a path prefix is:

```text
KC_HOSTNAME=https://sso.example.com
KC_HOSTNAME_STRICT=true
KC_PROXY_HEADERS=xforwarded
KC_HTTP_ENABLED=true
```

Meaning of the example:

- Declare the full public URL to avoid unnecessarily inferring the public scheme/port from the request.
- Use a fixed hostname rather than allowing the public identity to vary per request.
- Select the exact header family that the reverse proxy actually produces.
- Enable HTTP on the backend in a proxy-terminated TLS model.

This is an illustrative configuration snippet for a specific architecture, not a complete production configuration. You must verify options and behavior on the running version, and also configure the database, credentials, resources, and related components.

If the backend uses HTTP, the network must prevent users from directly reaching this listener; only authorized proxies or components may access it. When the backend network is not sufficiently trustworthy or security requirements demand it, use TLS to Keycloak instead of assuming internal HTTP is always safe.

### Example of Proxy Overwriting Headers

The illustrative Nginx snippet below assumes Nginx is the direct HTTPS termination point for clients and serves only the selected hostname:

```nginx
upstream keycloak_backend {
    server kc-node-1.internal:8080;
    server kc-node-2.internal:8080;
}

server {
    listen 443 ssl;
    server_name sso.example.com;

    ssl_certificate     /etc/tls/sso.fullchain.pem;
    ssl_certificate_key /etc/tls/sso.private-key.pem;

    location / {
        proxy_pass http://keycloak_backend;

        proxy_set_header Host sso.example.com;
        proxy_set_header X-Forwarded-Host sso.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

The key point is that the proxy generates headers based on data it controls. Do not pass through `X-Forwarded-Host` or `X-Forwarded-Proto` sent by external clients as-is and treat them as trustworthy information.

If Nginx sits behind another load balancer, `$remote_addr` is the peer address seen at this layer, not necessarily the user's IP. In that case, you must design a trusted proxy chain, source address handling, and header-overwriting policy accordingly. Do not treat the example configuration as a valid model for every multi-proxy chain.

The proxy must also reject or safely handle unserved hostnames instead of letting a default virtual host accidentally forward every `Host` to the backend. This control complements Keycloak's hostname configuration.

## 5. Never Trust Forwarded Headers from Everywhere

`Forwarded` and `X-Forwarded-*` are trustworthy only when the request comes from a component authorized to declare them.

All of the following conditions must be met simultaneously:

1. Keycloak accepts backend traffic only from selected sources, enforced by network policy or an equivalent mechanism.
2. The proxy strips or overwrites headers that external clients might supply.
3. Keycloak is configured for the exact header family in use.
4. If the version supports restricting trusted proxies by address, that configuration matches the actual topology.
5. Secondary access paths do not bypass the designed proxy boundary.

Do not assume that placing the backend in an "internal" subnet is enough. A compromised workload in that subnet can send direct requests with arbitrary headers if network policies allow it.

A fixed hostname protects how certain public URLs are determined, but forwarded headers can still affect client addresses, origin checks, or other decisions. Therefore, the header boundary must still be protected even when the issuer is already stable.

## 6. Path Prefixes Must Be Consistent from Outside to Inside

Some organizations publish Keycloak under:

```text
https://identity.example.com/auth
```

In that case, the realm issuer might be:

```text
https://identity.example.com/auth/realms/learning
```

Two deployment models must be distinguished:

- The backend serves the same prefix and the proxy preserves the path as-is.
- The proxy receives the external prefix and rewrites the path before forwarding to the backend, paired with the corresponding public URL configuration.

Each model requires matching Keycloak/proxy configuration. Do not mix path rewriting at the proxy with a backend configuration that also adds the prefix, as this can produce duplicate `/auth/auth/...` URLs. Conversely, missing the prefix can cause discovery or redirects to point to nonexistent paths.

The hostname and HTTP relative path options serve different roles: the published address versus the path the server actually serves. Both must be verified rather than assuming adding a prefix in one place will automatically fix every layer.

Before opening the service, verify at least:

- The public discovery URL.
- The returned `issuer`, authorization endpoint, token endpoint, and JWKS URI.
- The login page, UI assets, and client callbacks.
- Logout and email links, if used.
- Paths from both the internal network and external browsers.

## 7. Frontchannel, Backchannel, and Admin Addresses

### 7.1. Frontchannel

Frontchannel interactions pass through the browser, such as redirecting users to the login page. These URLs must be reachable from user devices and match public HTTPS.

An internal URL reachable only from application servers is unsuitable for redirecting Internet users' browsers to log in.

### 7.2. Backchannel

Backchannel interactions occur server-to-server, such as exchanging a code for a token, introspection, or fetching JWKS. Some deployments have a dedicated internal network path for these operations.

**A different network path does not mean a different issuer.** Split-horizon DNS or internal routing can be used so the same canonical hostname resolves to the appropriate address. When using this approach, you must still ensure certificates, SNI, TLS verification, and published endpoints are correct.

If using dynamic backchannel capabilities supported by your Keycloak version, clearly configure and test their impact on metadata and URLs. Do not enable them merely to mask an incorrect public hostname configuration.

Do not modify `iss` or disable issuer validation on resource servers just because workloads call the token endpoint over an internal network. Resource servers must validate the agreed-upon issuing identity.

### 7.3. Admin Hostname

The administration interface can be published under a separate hostname depending on the running version's capabilities, for example:

```text
https://admin-sso.example.com
```

A dedicated admin address helps organize access paths, but **is not by itself a control that blocks admin access over other paths**. Policies must be enforced at the proxy, network, authentication method, and admin authorization layers.

It is also necessary to distinguish the admin UI/API from infrastructure management listeners or endpoints such as health and metrics. Do not inadvertently expose operational ports or endpoints to the Internet just because a dedicated admin hostname was designed.

## 8. Multiple Nodes and Multiple Regions Must Still Share the Same Issuer

In a cluster serving the same realm and issuing identity, every node must agree on the public URL configuration. Values sourced from environment variables, charts, manifests, or deployment configs must be checked across all replicas.

Common discrepancies that cause failures:

- One node still uses HTTP or the backend port as the public URL.
- One region uses the `/auth` prefix while another uses `/`.
- One deployment retains an old config, or a realm has a custom frontend URL override that is no longer valid.
- Proxies in two regions generate different forwarded headers.
- One node receives direct requests bypassing the canonical load balancer path.

Do not configure each node with its own public hostname to solve load balancing. The load balancer or routing layer should select the node while the public identity remains stable.

In a multi-region model, DNS or a traffic manager may fail over `sso.example.com` to a standby region. Changing IP addresses does not require changing the issuer, though data, keys, sessions, versions, and trust configuration still require separate synchronization/recovery plans.

Two independent systems that happen to use the same URL do not automatically form a secure authority. If they do not unify data, keys, and operational procedures, sharing an issuer can cause failures or blur trust boundaries.

## 9. Verifying Discovery and Tokens

### 9.1. Reading Public Discovery

The commands below only read metadata from the example hostname; substitute an environment you are authorized to inspect:

```bash
curl --fail --silent --show-error \
  'https://sso.example.com/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri, end_session_endpoint}'
```

The output must be checked against the design. In a model using only the canonical public address, no node hostnames, unexpected HTTP schemes, backend ports, or wrong prefixes should appear.

Do not use options that skip TLS certificate verification to turn a failed test into a passing one. Certificate errors are part of the problem that needs fixing.

### 9.2. Cross-Checking the Token Issuer

For a token obtained through a valid test flow:

1. Verify the signature against the key set of the configured issuer.
2. Check that `iss` matches the expected issuer per protocol requirements.
3. Check audience, timestamps, token type, and flow conditions.
4. Cross-check the issuer against the value in discovery.

Decoding a JWT payload to inspect `iss` merely reads data carried by the token; it is not validation. Never extract an arbitrary issuer from an unverified token, fetch keys from it, and trust it.

### 9.3. Checking Consistency Across Multiple Paths

Run checks through the load balancer, across serving regions, and under authorized failover scenarios. If individual nodes must be checked, preserve proper host/TLS context and use protected diagnostic paths, avoiding opening the backend publicly just for testing.

A single successful discovery read does not prove every replica shares the same configuration. Combine deployment configuration review with deliberately routed checks.

### 9.4. Testing Forged Headers

Within authorized testing scope, send a metadata request with deliberately client-supplied forwarded headers, for example:

```bash
curl --fail --silent --show-error \
  --header 'X-Forwarded-Host: untrusted.example.invalid' \
  --header 'X-Forwarded-Proto: http' \
  'https://sso.example.com/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri}'
```

The expectation is that the proxy strips/overwrites that data or rejects the request per policy, and the system does not advertise unintended external URLs. Additionally evaluate redirect paths and emails using appropriate test procedures; one correct endpoint does not prove all other URLs are correct.

## 10. Pre-Production Verification Checklist

| Scenario | Expected result |
|---|---|
| Read discovery via canonical hostname | Issuer and endpoints match architecture |
| Obtain token via valid flow | `iss` is stable and token is accepted by properly configured relying parties |
| Staging token presented to production API | Rejected because it does not belong to a trusted issuer |
| Forged forwarded headers sent from external client | Does not alter published addresses or cross trust boundaries |
| Direct backend access from unauthorized network | Blocked by network policy |
| Request routed to another node/region | Does not change issuer or introduce unintended scheme/prefix |
| Access using unsupported alias hostname | Rejected or handled per explicit design, without generating ad-hoc issuers |
| Access admin interface outside allowed network | Blocked by actual access controls |
| TLS certificate renewal or IP change | Issuer remains unchanged and TLS checks still pass |
| Account action email sent in test environment | Links point to canonical address, without exposing internal nodes |

Tests do not replace reviewing configurations and network boundaries. They provide evidence that components are enforcing the designed behavior.

## 11. Diagnosing Common Issues

### `issuer mismatch`

Compare three values: the issuer configured on the client/API, `issuer` in discovery, and `iss` in the token. Next, check the scheme, hostname, port, prefix, realm, and trailing slashes.

If the error affects only part of the traffic, inspect each replica, deployment region, and metadata cache. Do not disable issuer validation as a temporary workaround.

### Redirects to HTTP Even When Users Connect Over HTTPS

Check the TLS termination model, full public URL, proxy header type, and whether the proxy overwrites the scheme properly. An intermediate proxy layer may be dropping or altering information before the request reaches Keycloak.

### Discovery Contains Internal Hostnames

Check the fixed hostname, realm-level frontend URL configuration if set, backchannel settings, and the access path in use. Do not patch the discovery response via string replacement at the proxy while leaving tokens with a different issuer.

### Login Succeeds but Callback or Logout Fails

Check the client's redirect URIs, prefix, scheme, and published endpoints. A correct Keycloak hostname does not prove the application's callback is also correct.

### Calls Fail Only in the Internal Environment

Check DNS, routing, SNI, trust store, and reachability of the canonical hostname. Avoid switching applications to an internal issuer just to work around a network issue that can be fixed directly.

### Old URLs Persist After Configuration Changes

Check for nodes not restarted/reloaded as required, realm-specific overrides, client/gateway caches, and overriding deployment configs. Distinguish old URLs inside already-issued tokens from URLs newly issued by the system.

## 12. Changing the Hostname Is Changing a Trust Relationship

Migrating from:

```text
https://old-sso.example.com/realms/learning
```

to:

```text
https://sso.example.com/realms/learning
```

is not just a DNS change. New tokens will carry the new issuer while existing tokens still carry the old issuer. Clients, APIs, gateways, mobile apps, and partners may pin the issuer or cache discovery metadata.

A migration plan must include:

1. An inventory of all parties trusting the old issuer and how their configurations will be updated.
2. DNS, certificates, proxies, paths, and endpoints at the new address.
3. Clients with callback/logout configurations or links depending on the old address.
4. Handling of tokens and sessions created before the cutover.
5. A transition support window if needed, with explicitly listed issuers and thorough testing.
6. Criteria for retiring the old address/issuer and a verifiable rollback plan.

An HTTP redirect from the old hostname to the new hostname does not rewrite `iss` inside already-issued tokens and does not force libraries to automatically accept the new issuer. Nor should backchannel interactions be assumed to follow redirects in the same way browsers do.

If an API must trust two issuers during a transition period, explicitly configure each issuer, its key source, and its corresponding audience policy. Do not replace that with "accept any issuer on the same domain" or "skip `iss` for a few days."

Do not repurpose the old domain for another party while applications or partners may still reach out to it and trust it. Domain lifecycle management is part of the issuing identity lifecycle.

## 13. Example: Failover Without Changing the Issuer

A learning platform has two serving regions, with data and key plans already designed for recovery objectives. Both use the public URL:

```text
https://sso.example.com
```

When the primary region goes down, the traffic manager switches this hostname to the standby region. Applications remain configured with the issuer:

```text
https://sso.example.com/realms/learning
```

Items to verify during drills:

- The standby serving point's certificate is valid for the canonical hostname.
- Standby nodes issue the same expected issuer.
- Public keys, data state, and session policies align with the recovery plan.
- Discovery/JWKS and token endpoints are reachable from both users and internal services.
- No URLs containing a standby-region-specific hostname are generated.

If failover inadvertently produces the issuer `https://sso-dr.example.com/realms/learning`, that constitutes a change in issuing identity. Do not handle it by disabling issuer validation at the API; fix the configuration or execute a deliberate issuer migration plan.

## 14. Configuration Completion Criteria

A hostname and issuer configuration ready for production needs evidence that:

- The public address, scheme, port, prefix, and realm are clearly locked in.
- Discovery and newly issued tokens advertise the same expected issuer.
- All nodes/regions preserve that identity.
- Reverse proxies do not blindly trust forwarded headers from external clients.
- Backend and admin paths have appropriate access restrictions.
- Applications/APIs validate the issuer along with signatures, audience, and required protocol conditions.
- Internal paths, public paths, and failover have been tested.
- Hostname changes are managed as trust-relationship changes.

A fixed hostname establishes a stable point of identification for Keycloak. A consistent issuer ensures all verifying parties continue to know exactly which system is being trusted, even as underlying proxies, nodes, and network addresses change.