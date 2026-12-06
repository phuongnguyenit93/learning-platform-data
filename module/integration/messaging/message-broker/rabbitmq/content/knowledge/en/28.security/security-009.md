# External Authentication Backends Such as LDAP, OAuth 2.0, and Integration Requirements

> **Chapter:** Security  
> **Scope:** RabbitMQ AMQP 0-9-1 with Java and Spring AMQP. This lesson explains integrating external identity systems (LDAP/Active Directory, OAuth 2.0/OIDC), separating authentication and authorization, mapping permissions by virtual host, exchange, queue, and routing key, TLS setup, credential rotation, permission testing, monitoring, and troubleshooting.

## 1. Why Does RabbitMQ Need External Authentication Backends?

When starting with RabbitMQ, applications typically connect with usernames/passwords stored inside RabbitMQ itself. For a handful of services and labs, that is straightforward. However, once an organization runs hundreds of Java/Spring Boot apps, many operators, and multiple virtual hosts, creating, authorizing, and revoking every account directly on the broker has serious limitations:

- Employees leave the organization while their broker access remains active.
- Each service gets a password without a unified rotation workflow.
- Administrators juggle separate accounts across systems, complicating audits and access reviews.
- Service users receive overly broad permissions (`.*` for configure/write/read) just to avoid deployment errors.
- Passwords surface in configuration files, CI logs, or Management UI screenshots.
- Updating group permissions requires manually editing multiple broker environments.

RabbitMQ can delegate to external **authentication/authorization backends**, including LDAP and OAuth 2.0. The goal is letting the broker rely on identities or credentials managed by trusted systems while still enforcing RabbitMQ's own authorization model.

**Note:** Using LDAP/OAuth 2.0 **does not replace** TLS, least-privilege permissions, publisher confirms, consumer acknowledgements, or idempotency. It controls who can connect and what operations they may perform—it does not guarantee zero message loss or no duplicate processing.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authentication (authN)**, **authorization (authZ)**, and AMQP SASL mechanisms.
2. Describe how RabbitMQ integrates LDAP/Active Directory via the `rabbitmq_auth_backend_ldap` plugin.
3. Configure TLS-protected LDAP connections and authorization queries for vhosts/resources/topics.
4. Explain how OAuth 2.0/OIDC issues access tokens and how RabbitMQ validates JWTs and maps scopes.
5. Configure Spring Boot/Java clients using LDAP credentials or access tokens over AMQPS.
6. Choose fallback, token-renewal, and caching strategies without weakening security.
7. Test allowed actions, denied actions, expired tokens, IdP outages, and out-of-scope permissions.
8. Build a rollout/audit checklist for multi-node RabbitMQ clusters.

## 2. How Authentication Differs from Authorization

An AMQP connection typically passes through multiple verification steps:

1. **Network/TLS:** client reaches the RabbitMQ listener and verifies the broker.
2. **Authentication:** broker validates identity (LDAP password, JWT token, certificate, etc.).
3. **Virtual host access:** does that identity have permission to access the requested vhost?
4. **Resource authorization:** does the identity hold `configure`, `write`, `read` on the target exchange/queue?
5. **Topic authorization:** if routing-key checks apply on a topic exchange, is the action allowed for that routing key?

```mermaid
flowchart TD
    C[Java / Spring AMQP client] --> N[Network + AMQPS TLS]
    N --> A{Authentication backend}
    A -->|LDAP bind| L[(LDAP / AD)]
    A -->|OAuth 2.0 JWT| I[(OIDC issuer + JWKS)]
    L --> B{AuthN success?}
    I --> B
    B -->|No| X[Reject AMQP connection]
    B -->|Yes| V{Vhost access}
    V -->|No| Y[Access refused]
    V -->|Yes| R{Resource and topic permissions}
    R -->|Allowed| O[Publish / Consume / Declare]
    R -->|Denied| Z[Operation refused]
```

| Concept | Example | Common Mistake |
| --- | --- | --- |
| **AuthN** | LDAP bind succeeds or JWT signature is valid | Assuming login success grants access to every queue |
| **AuthZ vhost** | User can access only vhost `orders` | Granting `/` access for convenience |
| **AuthZ resource** | Producer has `write` on `orders.events`; consumer has `read` on queue | Granting `.*` across all three permissions to every service |
| **AuthZ topic** | Producer can publish only `orders.created` | Thinking resource permissions restrict routing keys |
| **Management tags** | `management`, `monitoring`, `policymaker`, `administrator` | Giving admin tags to service accounts |
| **Transport TLS** | Encrypts AMQP/LDAP traffic and verifies endpoints | Sending OAuth tokens over unencrypted TCP |

**Distinguish AMQP `PLAIN` from TLS:** `PLAIN` is a SASL mechanism transmitting credentials—it does **not** encrypt the transport. Over an unencrypted `amqp://` listener, credentials risk exposure. Require `amqps://` or an evaluated equivalent network protection layer.

## 3. Common Backends and Selection Criteria

| Backend | Authentication | Authorization | Best Fit | Prerequisites |
| --- | --- | --- | --- | --- |
| `internal` | User/password in RabbitMQ | Broker permission regexes | Labs, small setups, tightly controlled break-glass accounts | Password management/rotation |
| `ldap` | LDAP bind/AD | LDAP query DSL or combined with internal backend | Organizations using AD/OpenLDAP and group roles | LDAP plugin, reachability, TLS, schema/groups |
| `oauth2` | Access token, typically JWT | RabbitMQ scopes/tags inside token | Workload identities, IdP/OIDC, short-lived tokens | OAuth plugin, issuer/JWKS, `aud`, `exp`, scopes |
| `rabbit_auth_backend_http` | HTTP authn/authz service | HTTP endpoints per plugin protocol | Custom identity systems needing custom policy logic | HTTP plugin, TLS-secured API server |
| Certificate + `EXTERNAL` | Client TLS certificate | Matching backend/policy | mTLS setups using client certificates | TLS listener, CA, client certs, compatible backend |

LDAP and OAuth 2.0 are the two primary patterns in this lesson. The HTTP backend and certificate auth are not interchangeable with LDAP/OAuth; evaluate operational fit and permission provisioning for each.

### Quick Selection Guide

- **Humans logging into Management UI:** SSO/OIDC usually fits well, provided management OAuth is configured separately with minimal tags.
- **Spring Boot apps with stable service accounts:** LDAP service accounts can fit when the organization already manages passwords centrally.
- **Cloud-native apps with short-lived tokens and workload roles:** OAuth 2.0 client credentials with JWTs and explicit scopes usually fit well.
- **Paths sensitive to IdP outages:** evaluate caching, key discovery, token lifetimes, refresh/reconnect behavior, and controlled degradation.
- **Dynamic group-based permissions:** LDAP group queries work, yet require benchmarking latency and testing revocation semantics.

## 4. Auth Backend and Plugin Structure in RabbitMQ

RabbitMQ ships separate plugins for LDAP and OAuth 2.0. Plugin names do not always match backend names in `rabbitmq.conf`:

```bash
# Run only on test cluster nodes or approved environments.
rabbitmq-plugins enable rabbitmq_auth_backend_ldap
rabbitmq-plugins enable rabbitmq_auth_backend_oauth2

# Inspect currently enabled plugins on the node.
rabbitmq-plugins list --enabled
```

In a cluster, **every RabbitMQ node clients may connect to must share compatible backends/plugins and config**. If OAuth is enabled only on node A while node B still uses internal auth, users can log in on A yet fail when reconnecting to B.

Selecting a backend:

```ini
# rabbitmq.conf — LDAP only
auth_backends.1 = ldap

# Or OAuth 2.0 only
# auth_backends.1 = oauth2
```

Some setups chain multiple backends or split authN and authZ:

```ini
# Separate example; DO NOT combine with the LDAP-only snippet above.
auth_backends.1.authn = ldap
auth_backends.1.authz = internal

# An LDAP user authorized by the internal backend
# must have a matching user/permissions in RabbitMQ's internal DB.
```

Splitting two backends **does not auto-sync users/groups/permissions**. With LDAP authN + internal authZ, ensure user identities are provisioned in the internal DB for permission lookups.

### Note on Fallbacks

RabbitMQ supports an ordered list of backends, e.g.:

```ini
auth_backends.1 = ldap
auth_backends.2 = internal
```

Depending on RabbitMQ semantics, this can fall back to `internal` if the first backend cannot authenticate. It is **not a safe default**: local users with matching names or stale accounts could bypass LDAP policies. If a break-glass account is needed, design and review it explicitly, restrict its permissions, monitor it, and test both LDAP-deny and LDAP-network-failure cases. Never add broad fallbacks merely to mask IdP outages.

## 5. LDAP: How It Works

LDAP is a directory query protocol; Microsoft Active Directory is a common directory server reachable over LDAP. RabbitMQ's LDAP plugin performs two main jobs:

1. **Authentication:** translates the AMQP username into a Distinguished Name (DN) or looks up the DN, then binds to LDAP with the supplied password.
2. **Authorization:** runs configured LDAP queries to decide vhost, queue, exchange, topic, and management tag permissions.

```mermaid
sequenceDiagram
    participant J as Spring AMQP app
    participant R as RabbitMQ LDAP backend
    participant L as LDAP / AD
    J->>R: AMQPS + SASL PLAIN username/password
    R->>L: TLS connect + bind / DN lookup
    L-->>R: Authentication result
    R->>L: Vhost/group/resource query
    L-->>R: Allowed / denied
    R-->>J: Connection opened or rejected
    J->>R: Publish / consume
    R->>L: Authorisation query when required
    L-->>R: Permission decision
```

LDAP **does not create RabbitMQ virtual hosts automatically**. Vhosts must still be provisioned on the broker. LDAP group memberships matter to RabbitMQ only when translated into **appropriate authorization queries**.

### LDAP Prerequisite Checklist

- LDAP v3/AD endpoints reachable over DNS from **all** RabbitMQ nodes.
- Agreed username format: `uid`, `sAMAccountName`, or `userPrincipalName`.
- DN lookup/base or `user_dn_pattern` matching directory schema.
- Trusted CA cert, valid hostname, and verified TLS handshake.
- LDAP service permissions to search required users/groups; if using a bind account, store credentials in a secret manager.
- Defined reader/writer/admin groups per vhost.
- Authorization queries designed **without leaving allow-all defaults**.
- Bounded timeouts, latency monitoring, caching policy, and an LDAP outage plan.

Note: on OS distributions packaging Erlang OTP components separately, the LDAP plugin requires Erlang's `eldap` library. If the plugin reports missing dependencies, verify the Erlang package first before debugging app config.

## 6. LDAP `rabbitmq.conf`: Secure LDAPS Connection

Example with two LDAP servers on port 636 (LDAPS) and `uid=<username>` DNs:

```ini
# RabbitMQ LDAP backend on one node (deploy consistently cluster-wide).
auth_backends.1 = ldap

auth_ldap.servers.1 = ldap1.identity.example.net
auth_ldap.servers.2 = ldap2.identity.example.net
auth_ldap.port = 636
auth_ldap.use_ssl = true

# Configure trusted CA bundle according to infrastructure PKI.
auth_ldap.ssl_options.cacertfile = /etc/rabbitmq/certs/ldap-ca.pem
auth_ldap.ssl_options.verify = verify_peer

# Valid only when LDAP actually follows this uid schema.
auth_ldap.user_dn_pattern = uid=${username},ou=people,dc=example,dc=net

# Prevent LDAP requests from hanging indefinitely on network/IdP issues.
auth_ldap.timeout = 5000
auth_ldap.log = false
```

These hosts, DNs, and CA paths are **lab placeholders**. Do not copy this DN pattern if your organization uses AD `userPrincipalName` or binds with non-DN usernames. In those setups, configure `dn_lookup_attribute` and `dn_lookup_base`/bind strategy appropriately.

For servers requiring StartTLS on the standard LDAP port, replace `use_ssl` with `auth_ldap.use_starttls=true` and matching port/TLS options; **never enable both `use_ssl` and `use_starttls` simultaneously**.

**Never disable certificate verification** (`verify_none`) as a quick fix for CA or hostname issues. Install proper trust chains and hostnames; LDAPS without peer verification is vulnerable to man-in-the-middle interception.

### DN Pattern vs. DN Lookup

| Method | Example | Fit |
| --- | --- | --- |
| `user_dn_pattern` | `uid=${username},ou=people,dc=example,dc=net` | Fixed DN structure where username equals `uid` |
| `dn_lookup_attribute` + `dn_lookup_base` | Search by `userPrincipalName` across directory tree | AD/complex directory trees with non-predictable DNs |
| `user_bind_pattern` | Template separating bind DN from lookup DN | Schemas where authentication and lookup use different names |

Attribute-based DN lookup example (illustrative; verify bind rights and LDAP schema):

```ini
auth_ldap.dn_lookup_attribute = userPrincipalName
auth_ldap.dn_lookup_base = dc=example,dc=net

# If a service account is required for pre-bind lookup:
# auth_ldap.dn_lookup_bind.user_dn = cn=ldap-lookup,ou=services,dc=example,dc=net
# auth_ldap.dn_lookup_bind.password = <inject-from-secret-manager>
```

Never store bind-account passwords in Git. Review how secrets render into effective node configuration and who can read logs/environments. Lookup service accounts must hold strictly read-only minimal directory privileges.

## 7. Critical Warning: Default LDAP AuthZ Is Overly Permissive

The LDAP plugin uses queries to evaluate RabbitMQ permissions:

| Query | Checked When | Default Behavior to Watch |
| --- | --- | --- |
| `vhost_access_query` | User accesses a virtual host | May permit all vhosts |
| `resource_access_query` | Operations on exchanges/queues | May permit all resources |
| `topic_access_query` | Routing key checks on topic exchanges | May permit all topics |
| `tag_queries` | Management roles/tags | Does not grant `administrator` by default |

**Takeaway:** Setting `auth_backends.1=ldap` and getting LDAP binds working **does not establish least privilege**. Without explicit authorization queries, many operations may default to wider access than intended. Before rollout, configure group-based authZ queries or pair authN with a pre-provisioned authZ backend.

LDAP authorization queries are written as **Erlang terms in `advanced.config`**, not arbitrary JSON/YAML inside `rabbitmq.conf`.

## 8. LDAP `advanced.config`: Group-Based Authorization

Lab example defining basic permissions for vhost `orders`:

- Only members of `rabbitmq-orders-users` can enter vhost `orders`.
- `configure` is denied by default.
- `rabbitmq-orders-publishers` gets `write`.
- `rabbitmq-orders-consumers` gets `read`.
- Nobody receives admin/management tags solely from generic LDAP group membership.

```erlang
[
  {rabbitmq_auth_backend_ldap, [
    {vhost_access_query,
      {'and', [
        {equals, {string, "${vhost}"}, {string, "orders"}},
        {in_group, "cn=rabbitmq-orders-users,ou=groups,dc=example,dc=net"}
      ]}},

    {resource_access_query,
      {for, [
        {permission, configure, {constant, false}},
        {permission, write,
          {'and', [
            {equals, {string, "${vhost}"}, {string, "orders"}},
            {in_group, "cn=rabbitmq-orders-publishers,ou=groups,dc=example,dc=net"}
          ]}},
        {permission, read,
          {'and', [
            {equals, {string, "${vhost}"}, {string, "orders"}},
            {in_group, "cn=rabbitmq-orders-consumers,ou=groups,dc=example,dc=net"}
          ]}}
      ]}},

    {topic_access_query, {constant, false}},

    {tag_queries, [
      {administrator, {constant, false}},
      {management,    {constant, false}},
      {monitoring,    {constant, false}},
      {policymaker,   {constant, false}}
    ]}
  ]}
].
```

This example emphasizes **deny by default**, rather than being a copy-paste template for all apps. `topic_access_query={constant,false}` blocks topic-authorization actions; if apps use topic exchanges, write role-appropriate routing-key queries. `configure=false` also prevents apps from creating queues/exchanges/bindings; either pre-provision topology via the platform or grant limited `configure` to a dedicated deployment service.

More importantly, `resource_access_query` above grants write/read by **group and vhost**, without narrowing **specific exchange/queue names**. In production, add `${resource}`, `${name}`, or approved pattern constraints so producers cannot write to every exchange in the vhost. LDAP group checks alone **do not protect routing keys**.

### Topic Authorization by Routing Key

LDAP exposes `${routing_key}` to `topic_access_query`, and the query DSL supports string/pattern matching. Illustrative example permitting publishing only for `orders.created`:

```erlang
{topic_access_query,
 {for, [
    {permission, write,
      {match, {string, "${routing_key}"}, {string, "^orders[.]created$"}}},
    {permission, read, {constant, false}}
 ]}}
```

Place this inside `advanced.config` combined with the group/vhost/resource conditions above. Never treat routing-key patterns as the sole filter: exchange names, vhosts, resource write/read, and binding operations must all be constrained.

### When Do Group Changes Take Effect?

LDAP query caching and connection/channel state can prevent permission revocations from **taking effect instantaneously everywhere**. Understand your cache, timeouts, session lifecycles, and when RabbitMQ evaluates authorization checks. For compromised accounts, in addition to updating groups, close active connections and revoke credentials per runbook rather than waiting passively for group sync.

## 9. LDAP Query Caching and Availability

Systems with many consumers and thousands of operations can overload LDAP if permissions are queried continuously. RabbitMQ recommends pairing with `rabbitmq_auth_backend_cache` when suitable to cut latency and LDAP load. Caching introduces trade-offs:

| Option | Benefit | Risk |
| --- | --- | --- |
| No cache or short TTL | Detects permission changes relatively quickly | High LDAP load; latency spikes when IdP slows down |
| Long cache | Fewer LDAP calls, steadier performance | Revoked permissions stay valid until TTL expires |
| Multiple LDAP endpoints | Failover connectivity | Replicas may lag on group replication |
| Bounded LDAP timeout | Prevents indefinite hangs | LDAP outages can fail/time out logins |
| Uncontrolled internal fallback | Some accounts still log in during LDAP failures | Risk of bypassing centralized identity policy |

Never pick an arbitrary cache TTL without knowing your **maximum acceptable revocation delay**. For sensitive permissions, combine short TTLs with active connection termination and IdP outage testing.

## 10. OAuth 2.0: RabbitMQ as a Resource Server

With OAuth 2.0, applications obtain an **access token** from an Identity Provider (IdP) or Authorization Server. RabbitMQ validates the token and translates scopes into AMQP permissions; RabbitMQ **does not** issue access tokens.

```mermaid
sequenceDiagram
    participant S as Spring Service
    participant I as Identity Provider / OIDC
    participant R as RabbitMQ OAuth Backend
    S->>I: OAuth client credentials (TLS)
    I-->>S: Signed JWT access token
    S->>R: AMQPS / SASL PLAIN, password = access token
    R->>I: OIDC discovery / JWKS (as needed)
    R->>R: Verify signature, issuer, aud, exp, scopes
    R-->>S: AMQP connection accepted / rejected
    S->>R: Publish / consume according to scopes
```

Key points:

- Over **AMQP 0-9-1**, clients normally pass the access token in the **SASL PLAIN password field**; the username field is not the identity source RabbitMQ validates in the token.
- The token must pass signature and claim validation per resource server configuration; being issued by the IdP does not grant arbitrary access.
- IdP `scope`/roles must align with **RabbitMQ scope grammar** or be mapped via aliases/claims.
- **User login ID tokens are not RabbitMQ access tokens.** Never send an arbitrary JWT whose `aud` targets another web app.
- Parsing JWT JSON client-side without signature verification proves nothing; let RabbitMQ validate tokens and request properly scoped tokens from the IdP.

## 11. OAuth 2.0 Prerequisites and `rabbitmq.conf`

Basic configuration using an OIDC discovery issuer and resource server ID `rabbitmq`:

```ini
# All RabbitMQ nodes run matching plugin/backend config.
auth_backends.1 = oauth2

# Access token audience must include matching resource_server_id.
auth_oauth2.resource_server_id = rabbitmq

# RabbitMQ uses OIDC discovery to fetch JWKS/signing keys.
auth_oauth2.issuer = https://idp.example.net/realms/messaging

# If using an internal CA, provide the trusted CA:
# auth_oauth2.https.cacertfile = /etc/rabbitmq/certs/idp-ca.pem

# Never disable audience or expiration validation
# just to pass tests.
```

Prerequisites before enabling:

1. Enable `rabbitmq_auth_backend_oauth2` on all nodes.
2. IdP issues signed **JWT access tokens** using an algorithm supported by RabbitMQ.
3. RabbitMQ can reach the issuer discovery/JWKS URL over HTTPS and trusts its CA.
4. `iss` matches the configured issuer.
5. `aud` includes resource server ID `rabbitmq`; RabbitMQ validates audience by default.
6. `exp` is valid and unexpired; minimize clock skew between broker and IdP.
7. `scope` contains valid RabbitMQ permissions, not merely `openid profile email`.
8. Each workload has a proper service identity and OAuth client (e.g., `client_credentials`).
9. Token refresh/reconnect strategy and JWKS/key rotation monitoring are in place.
10. Management UI OAuth is tested separately if operator SSO is desired.

**Never set `auth_oauth2.verify_aud=false` or accept tokens without expiry just to stop login errors.** Doing so defeats resource-scoped, short-lived tokens.

If the IdP lacks OIDC discovery, configure `auth_oauth2.jwks_uri` or static keys per your exact RabbitMQ version's docs; avoid `jwks_url`, which is deprecated in newer releases.

## 12. Mapping OAuth Scopes to RabbitMQ Permissions

With `auth_oauth2.resource_server_id=rabbitmq`, the default scope prefix is `rabbitmq.`. Valid examples:

| Scope | Permission Represented |
| --- | --- |
| `rabbitmq.write:orders/orders.events` | Write on matching resource in vhost `orders` |
| `rabbitmq.read:orders/orders.created.q` | Read on queue `orders.created.q` |
| `rabbitmq.configure:orders/orders.created.q` | Configure that queue |
| `rabbitmq.write:orders/orders.events/orders.created` | Topic write for a specific routing key |
| `rabbitmq.tag:management` | Management tag for UI/API according to tag rights |
| `rabbitmq.tag:administrator` | High administrative privilege; grant only when genuinely needed |

Core syntax:

```text
<prefix><permission>:<vhost_pattern>/<resource_pattern>[/<routing_key_pattern>]

Examples:
rabbitmq.write:orders/orders.events
rabbitmq.read:orders/orders.created.q
```

These patterns use **wildcard matching by default** in RabbitMQ's OAuth backend; do not assume full regular expressions work verbatim. If vhost/resource names contain slashes `/` or special characters, encode/escape them per RabbitMQ scope rules and test explicitly. Examples here use vhost `orders` to avoid slash ambiguity.

### Illustrative JWT Claims Example

```json
{
  "iss": "https://idp.example.net/realms/messaging",
  "aud": ["rabbitmq"],
  "sub": "svc-orders-publisher",
  "client_id": "svc-orders-publisher",
  "iat": 1795800000,
  "exp": 1795803600,
  "scope": "rabbitmq.write:orders/orders.events"
}
```

This is an **illustrative JSON payload**, **not a valid signed JWT**. In practice, a JWT requires headers and a signature issued by the IdP, plus real timestamps in `iat`/`exp`. Never paste a JSON object as a password.

**Least privilege:** a publish-only service does not need queue `read`, `configure:*/*`, or `tag:administrator`. A consumer does not automatically need publish permissions to every exchange. If a Spring app uses `RabbitAdmin` to auto-declare topology, `configure` may be needed during deployment; separating topology provisioning from runtime identities is preferable where organizational structure allows.

### Topic Authorization Nuance

When publishing to a topic exchange with routing key `orders.created`, holding resource write without a matching topic scope can still be rejected depending on how RabbitMQ evaluates topic authorization. Verify scopes across:

- Vhost.
- Exchange/queue resource.
- Routing key (when topic permissions apply).
- Binding operations requiring matching read/write permissions.

## 13. IdP Roles/Scopes Are Not Automatically RabbitMQ Scopes

Many IdPs emit roles in custom structures, for example:

```json
{
  "realm_access": {
    "roles": ["orders-publisher", "developer"]
  },
  "scope": "openid profile email"
}
```

Such a token can have a valid signature and audience yet **carry no scopes RabbitMQ recognizes**. Either configure the IdP to emit RabbitMQ scopes directly, or map roles via `auth_oauth2.additional_scopes_key` and explicit scope aliases.

Example intentional alias mapping in `rabbitmq.conf`:

```ini
# Applies only if the token carries role "orders-publisher"
# inside the claim RabbitMQ is configured to read.
auth_oauth2.additional_scopes_key = realm_access.roles

# Grants publish permission on a single exchange in vhost orders.
auth_oauth2.scope_aliases.orders-publisher = rabbitmq.write:orders/orders.events
```

Role-mapping keys and syntax vary across RabbitMQ versions and JWT shapes; test with **real IdP-issued tokens** against your exact broker version. Never alias a broad role like `developer` to `rabbitmq.configure:*/*` or `tag:administrator` without a security review.

### Note on Scopes vs. Management Tags

`management`/`monitoring`/`administrator` are **tags** governing the Management UI/API, and do not imply read/write access on queues across every vhost. Configure roles/tags and AMQP permissions intentionally; never attach admin tags just to make "more UI tabs appear."

## 14. OAuth 2.0 on the RabbitMQ Management UI

Configuring the OAuth backend for AMQP **does not automatically produce a working Management UI SSO screen**. Browser login to the Management UI requires additional configuration for both the management plugin and the IdP.

```ini
# rabbitmq.conf — only when Management UI SSO is desired.
management.oauth_enabled = true

# Per RabbitMQ docs, enabling UI OAuth may disable
# basic UI auth by default. Do not re-enable basic login casually.
```

Depending on the IdP, you also need a client ID, redirect URI, allowed origins/HTTPS URL, and authorization flow settings for the management plugin. Never place a confidential client secret in public browser bundles; use the OAuth flow supported by your Management UI version.

**Security distinction:** Management UI SSO and AMQP service authentication are two distinct token flows. Spring services need no interactive browser flow; they normally use **client credentials**. Human operators using the UI need user identities, Authorization Code Flow, CSRF/redirect protections, and exact OAuth scopes/tags.

If keeping both UI OAuth and Basic Auth for compatibility, document the rationale and restrict who may use Basic Auth per organizational security policy.

## 15. Java Client with an OAuth Access Token

Over AMQP 0-9-1, connections using the OAuth backend pass the access token in the password field. Java RabbitMQ Client example illustrating a **short-lived connection** using a token fetched securely from the IdP:

```java
package com.example.messaging.security;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;
import javax.net.ssl.SSLContext;

public final class OAuthPublishExample {

    public static void publishWithToken(String accessToken) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("mq.example.net");
        factory.setPort(5671);
        factory.setVirtualHost("orders");

        // RabbitMQ OAuth backend authenticates using the access token as password.
        factory.setUsername("oauth-client");
        factory.setPassword(accessToken);

        // TLS context uses the runtime environment's trust material.
        factory.useSslProtocol(SSLContext.getDefault());
        factory.enableHostnameVerification();

        try (Connection connection = factory.newConnection("orders-producer");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();
            channel.basicPublish(
                    "orders.events",
                    "orders.created",
                    true, // mandatory; handle basic.return if unroutable.
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "evt-101".getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(5_000);
        }
    }
}
```

This snippet **does not fetch tokens from the IdP**, handle token refresh, or collect `basic.return` despite setting `mandatory`. It demonstrates connecting with an access token and proper TLS, **not a complete production producer**. In real systems:

- Use a secure token provider following `client_credentials`/workload identity.
- Cache tokens until shortly before expiration rather than calling the token endpoint per message.
- Never log tokens or include them in URLs, Java exception messages, or metric labels.
- Implement **token renewal/`update-secret` or controlled reconnect** before expiry.
- Use publisher confirms, returns, and idempotency/outbox according to delivery requirements.
- Never send tokens over plaintext AMQP or disable broker certificate verification.

### Spring Boot Configuration with Short-Lived Tokens

For a brief lab, you can supply an arbitrary `spring.rabbitmq.username` and set `password` to an access token obtained prior to startup:

```yaml
spring:
  rabbitmq:
    host: mq.example.net
    port: 5671
    virtual-host: orders
    username: oauth-client
    password: ${RABBITMQ_ACCESS_TOKEN}
    ssl:
      enabled: true
      verify-hostname: true
```

**Startup example only:** tokens expire while connections remain open, and static Spring Boot properties **will not fetch fresh tokens automatically**. For long-running production apps, integrate the RabbitMQ Java client's OAuth credentials provider/token refresh or Spring connection factory support for your version, verifying interaction with connection recovery and caching.

## 16. Java/Spring AMQP with LDAP Accounts

When RabbitMQ uses the LDAP backend, Spring AMQP clients keep sending standard **username/password** credentials while the broker delegates authentication to LDAP. Conveniently, the application never calls LDAP directly or exchanges custom tokens with RabbitMQ.

```yaml
spring:
  rabbitmq:
    host: mq.example.net
    port: 5671
    virtual-host: orders
    username: ${RABBITMQ_LDAP_USERNAME}
    password: ${RABBITMQ_LDAP_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
```

On RabbitMQ, vhost `orders` and the matching LDAP groups must exist. If LDAP authN succeeds yet resource queries grant no permissions, the Java client can **authenticate cleanly and still receive `ACCESS_REFUSED` when declaring queues or publishing/consuming**. That is an authorization failure, not a Java serializer bug.

If Spring Boot declares queues/exchanges/bindings via `RabbitAdmin`, the service account needs matching permissions at declaration time. Consider separating a provisioning identity with `configure` from runtime identities holding only `write` or `read`.

### Two Distinct TLS Paths

```mermaid
flowchart LR
    APP[Spring Boot / Java] -->|AMQPS TLS| R[RabbitMQ node]
    R -->|LDAPS TLS| L[(LDAP / AD)]
    R -->|HTTPS TLS| I[(OIDC Discovery / JWKS)]
```

The client and RabbitMQ verify each other under AMQPS policy. **RabbitMQ** then acts as a TLS client when connecting to LDAP or JWKS endpoints. The CA for AMQPS and the CA for LDAPS/HTTPS may differ. If the Java app trusts RabbitMQ's CA yet RabbitMQ does not trust the LDAP/IdP CA, the auth backend will fail.

## 17. Token Expiration, Refresh, and Key Rotation

Access tokens expire. Over **AMQP 0-9-1**, an expired token on an open connection can cause RabbitMQ to **reject subsequent operations after a grace/check interval**, rather than necessarily severing the connection at the exact instant of `exp`.

Clients have two strategies depending on version capabilities:

1. If your RabbitMQ/AMQP Java client version supports **`update-secret`**, push the refreshed access token onto the existing connection before expiration.
2. If not supported, **close and reconnect with the fresh token**, coordinating with consumer recovery, publisher confirms/outbox, and redelivery.

Never assume `CachingConnectionFactory` automatically detects an updated environment variable and swaps credentials on **existing connections**.

### Illustrative Token Lifecycle

```mermaid
sequenceDiagram
    participant A as Spring Client
    participant I as IdP
    participant R as RabbitMQ
    A->>I: Request access token for rabbitmq audience
    I-->>A: JWT exp = T
    A->>R: AMQPS authenticate with token
    Note over A: Reach refresh threshold (before T)
    A->>I: Request new token
    I-->>A: New JWT exp = T2
    A->>R: update-secret if supported / reconnect
    R-->>A: Connection/operation accepted
```

For JWT signing key rotation:

- The IdP publishes new keys via JWKS, typically tagged with `kid`.
- RabbitMQ must fetch/recognize new keys according to plugin and cache settings.
- Maintain overlap between old and new keys until tokens signed by the old key expire.
- Test new `kid` values, slow JWKS endpoints, revoked keys, and issuer certificate rotations.
- Never disable signature or audience verification to mask rotation issues.

**Revocation distinction:** self-contained JWTs remain valid until expiration if the broker verifies offline without real-time introspection/revocation. When immediate revocation is required, combine short token lifetimes, connection termination, and IdP/backend procedures; never promise that disabling a user immediately invalidates already-issued JWTs.

## 18. Integration Requirements for Multi-Node RabbitMQ Clusters

In a multi-node cluster, every node must be configured consistently:

| Component | What to Synchronize / Verify |
| --- | --- |
| Plugins | LDAP/OAuth backends enabled on all client-facing nodes |
| Auth backends | Order, authN/authZ split, and fallback identical |
| LDAP endpoints | DNS, ports, CAs, DN lookups, and group queries |
| OAuth | Issuer/JWKS, resource server ID, scope prefix, algorithms |
| TLS | Broker/server certs, broker-to-LDAP/IdP CAs, hostname verification |
| Cluster config | Node configs rolled/restarted consistently with changes |
| Virtual hosts | Vhosts exist before applications connect |
| Definitions/topology | Exchanges/queues/bindings have clear owners |
| Client failover | Clients reconnecting to another node still authenticate identically |
| Observability | Failed auth/authZ reasons tracked per node |

A safe rollout typically follows:

1. Stand up a test broker matching production version/plugins/test IdP.
2. Configure queries/scopes and run both positive and negative permission tests.
3. Add alerts for auth failures, authZ denials, and token/LDAP latency.
4. Roll out to staging and test client failover across nodes.
5. Keep a tightly controlled admin recovery path ready.
6. Roll out incrementally per supported reload/restart procedure without locking out the whole cluster.
7. Watch producer/consumer connections, publisher confirms, consumer ACKs, and dead-lettering.
8. Audit configuration diffs and keep a rollback plan that **does not delete needed permissions or secrets before clients switch back**.

## 19. When External Backends Fail

### LDAP Unreachable

If RabbitMQ cannot reach LDAP to bind or query permissions, new connections or authorization checks may time out or fail depending on configuration and caches. Existing connections may behave differently depending on active operations and caching; never assume all stay up or all drop immediately.

Check DNS, TLS, LDAP bind accounts, timeouts, connection pools, and group queries. Never enable broad internal fallbacks to mask LDAP errors; follow your reviewed IdP outage runbook.

### OIDC Discovery / JWKS Unreachable

RabbitMQ may fail to retrieve required signing keys, especially after a key rotation. Verify CA trust, issuer URL, DNS, HTTP status, token `kid`/algorithm, and cache/rotation behavior. Cached keys may keep valid tokens working temporarily, yet never rely on that as indefinite offline resilience.

### Token Expired

The client must obtain a new token, call `update-secret`, or reconnect. Raising RabbitMQ heartbeats or consumer prefetch will never resolve `exp`. If many consumers reconnect simultaneously when the IdP recovers, apply jitter/backoff and rate limits to avoid a thundering herd.

### Authorization Denied After Login

Verify the target vhost exists; then inspect queries/scopes for `read/write/configure/topic` along with bindings and topic routing keys. Never work around denials by granting `configure:*/*` or `administrator` broadly.

## 20. Integrated Security Test Matrix

Run all tests on **lab RabbitMQ and lab IdP/LDAP** instances with dedicated vhosts/queues—never with production credentials.

| Test Case | Condition | Expected Outcome |
| --- | --- | --- |
| LDAP valid user/password/group | LDAPS trusts CA | AuthN succeeds; permitted operations succeed |
| LDAP wrong password | Valid user, wrong password | AuthN rejected |
| LDAP missing vhost group | Right password, not in group | AuthN may succeed yet vhost access denied |
| LDAP reader only | Granted queue `read` | Consume works; publish/declare outside scope denied |
| LDAP missing configure | App auto-declares queue | `ACCESS_REFUSED`; resource creation blocked |
| LDAP wrong CA/hostname | LDAP TLS peer verification on | LDAP connection fails; no silent downgrade |
| LDAP down | Endpoint times out | Timely auth failure and alert fired |
| OAuth JWT valid `iss/aud/exp/scope` | JWT signed by trusted key | Only in-scope operations succeed |
| OAuth wrong `aud` | Token issued for different API | AuthN rejected |
| OAuth expired | `exp` in the past | Login/operation rejected per token semantics |
| OAuth bad signature / invalid `kid` | Untrusted signing key | Rejected |
| OAuth valid token yet missing scope | No matching RabbitMQ permission | AuthZ denies resource/topic |
| OAuth key rotation | JWKS publishes new key | New tokens accepted after key discovery |
| OAuth no refresh | Connection token expires | Operations fail per limit; client must renew |
| Multi-node reconnect | Client moves node A → B | Identical authN/authZ behavior on both |
| Admin tag accidentally granted to publisher | Over-privileged scope/policy | Security baseline test MUST FAIL |

### Basic Spring AMQP Integration Test

Service publishing messages, succeeding only when credentials hold `write` on the pre-provisioned exchange:

```java
package com.example.messaging.security;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SecurePublisher {

    private final RabbitTemplate rabbitTemplate;

    public SecurePublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendOrderEvent(String eventId) {
        try {
            rabbitTemplate.convertAndSend(
                    "orders.events",
                    "orders.created",
                    eventId);
        } catch (AmqpException ex) {
            // Never log passwords/tokens or silently fall back to other credentials.
            throw new IllegalStateException(
                    "Publish failed; inspect broker auth/permissions/route", ex);
        }
    }
}
```

A proper authorization test must verify **negative cases** too: producers cannot consume queues and consumers cannot publish to unauthorized exchanges. In AMQP, some authorization failures close the channel/connection rather than throwing synchronously where expected; wait deterministically on lifecycle signals instead of relying solely on method return.

**Never run security tests against a production vhost**; an accidental `purgeQueue` or `queueDelete` can destroy live messages.

## 21. Monitoring, Auditing, and Alerting

Signals worth observing:

| Metric / Log | Meaning |
| --- | --- |
| AuthN failure count by node/backend | Wrong passwords/tokens, IdP unreachable, or brute force? |
| AuthZ denials by vhost/resource/action | Missing scopes/groups or unauthorized access attempts? |
| LDAP bind/query latency | Directory slowing down; how effective is caching? |
| LDAP connection pool saturation | Insufficient LDAP connections or overloaded IdP |
| OAuth JWKS/discovery failures | Broker cannot fetch signing keys |
| Token expiry/reconnect failures | Client refresh/reconnect bugs |
| AMQP channel/connection closures | Are authZ errors causing connection churn? |
| Management login failures / admin actions | Unauthorized access attempts and permission changes |
| Publisher returns/confirms and consumer ACKs | Are apps sending/receiving cleanly after auth rollouts? |

**Never log tokens or passwords**, even in debug logs or exception messages. Avoid enabling LDAP `network_unsafe` logging, which can expose sensitive credentials; if temporarily enabled in a lab, audit exact log levels and scrub artifacts afterward. For JWTs, never place raw `Authorization`/`access_token` values in tracing baggage, message headers, or audit logs.

### Priority Alerts

- Sudden spike in `ACCESS_REFUSED` following a permission rollout.
- IdP/LDAP connectivity or TLS errors on a subset of nodes.
- JWKS key rotation causing new tokens to fail validation.
- Token lifecycle causing continuous publisher/consumer reconnects.
- Any service account granted `administrator`, `configure:*/*`, or out-of-contract vhosts.
- Management API admin actions outside approved maintenance windows.

Some metrics require custom instrumentation/export from the broker or applications; do not assume table labels above are built-in Prometheus metric names.

## 22. Anti-Patterns and How to Fix Them

| Mistake | Impact | Fix |
| --- | --- | --- |
| Enabling LDAP plugin and assuming authorization is secure | Default queries may allow overly broad access | Write and test explicit authZ queries |
| Setting `verify_none` on LDAPS | Vulnerable to spoofed LDAP endpoints | Trust proper CA and verify peer/hostname |
| Granting `configure/write/read=.*` to all services | Violates least privilege | Narrow permissions by vhost/resource/action |
| Sharing one LDAP username/password across all apps | Hard to audit/rotate; huge blast radius | Dedicated identity per workload |
| Adding `auth_backends.2=internal` as an uncontrolled fallback | Can bypass centralized identity policies | Review security and test fallback behavior |
| Mixing LDAP authN with internal authZ without provisioning users | Login succeeds yet permissions fail | Sync identities and exact scoped permissions |
| Putting JWT access tokens inside message payloads/headers | Leaks tokens to brokers/consumers/DLQs | Use tokens strictly on the auth channel |
| Using ID tokens for AMQP login | Wrong audience/semantics | Use access tokens scoped for RabbitMQ |
| Disabling `aud` check to "fix" tokens | Tokens meant for other services may be accepted | Issue tokens with the right resource server ID |
| Omitting `exp` or using very long-lived tokens | Hard to revoke; amplifies leak impact | Short-lived tokens with clean refresh |
| Static password property holding an OAuth token without refresh | Access breaks when token expires | Use credentials provider / `update-secret` / reconnect |
| Enabling OAuth backend expecting Management UI SSO automatically | Browser login remains unconfigured | Configure management OAuth and IdP client |
| Testing only login without publish/consume | Missing scopes or group authZ unnoticed | Test every permission plus negative cases |
| Omitting TLS CA for broker → IdP | AuthN fails even when Java app trusts CA | Verify both TLS segments |
| Letting runtime apps freely auto-declare topology | Increases risk of altered queues/bindings | Provision via separate identity |
| Relying blindly on default scope prefix | Token scopes mismatch resource server ID | Verify prefix against actual tokens |
| Rotating JWKS keys without overlap | Active tokens get rejected | Verify `kid`, overlap window, and caches |
| Checking policy on only one node | Failover connections behave inconsistently | Synchronize plugins/configs across cluster |

## 23. Hands-On Lab: LDAP and OAuth 2.0 with RabbitMQ

**Scenario:** vhost `orders` has exchange `orders.events` and queue `orders.created.q`. Two Spring Boot apps:

- `orders-producer` publishes only `orders.created`.
- `orders-consumer` reads only from the queue and ACKs after processing succeeds.

### Part A — Prepare Topology and Permissions

1. Stand up a test RabbitMQ broker or isolated lab cluster with Management enabled for inspection.
2. Create vhost `orders`, exchange, queue, and binding per contract.
3. Enable AMQPS and distribute the CA to clients.
4. Assign separate user/service identities for producer and consumer.
5. Verify neither `guest/guest` nor default unrestricted permissions appear in the production design.

### Part B — LDAP

1. Set up a lab OpenLDAP/AD with users in `rabbitmq-orders-users`, `rabbitmq-orders-publishers`, and `rabbitmq-orders-consumers`.
2. Enable the LDAP plugin on every test RabbitMQ node.
3. Configure LDAPS, CA trust, DN pattern/lookup, and timeout.
4. Write `advanced.config` with least-privilege vhost/resource/topic queries.
5. Connect Spring Boot using LDAP credentials over AMQPS.
6. Verify producer can publish and consumer can consume.
7. Test that publisher **cannot** consume and consumer **cannot** self-declare exchanges.
8. Remove a user from a group and observe caching/connection behavior; measure effective revocation time.

### Part C — OAuth 2.0

1. Set up a lab IdP/OIDC (e.g., Keycloak) with HTTPS issuer/JWKS.
2. Create separate OAuth clients for producer and consumer using `client_credentials` or an approved workload identity.
3. Grant `aud=rabbitmq` and minimal scopes (writer/reader only).
4. Enable the OAuth 2.0 plugin and configure `resource_server_id`/`issuer` on RabbitMQ.
5. Fetch a valid access token and connect over AMQPS via SASL PLAIN with the token in the password field.
6. Test JWTs with wrong audience, expired `exp`, missing scope, and invalid signature.
7. Simulate token expiry and perform refresh/`update-secret` or version-appropriate reconnect.
8. Rotate the signing key on the IdP and confirm JWKS rotation works without violating SLOs.

### Part D — Comparison, Operations, and Audit

1. Record counts of auth failures, authZ denials, token reconnects, and LDAP latency.
2. Simulate one RabbitMQ node losing connectivity to LDAP/IdP; observe login behavior and rollback.
3. Test client failover to another RabbitMQ node; verify consistent policy enforcement.
4. Assess the blast radius if a credential or token leaks.
5. Write a recommendation report: when to choose LDAP vs. OAuth 2.0 per workload type, rationale, and mandatory prerequisites.

### Completion Criteria

- Evidence that both **authN** and **authZ** behave correctly, including negative tests.
- All connections carrying sensitive credentials use TLS with certificate verification.
- Producer/consumer permissions are separated with no unnecessary admin tags.
- JWTs carry valid issuer/audience/scopes, bounded expiry, and working refresh/reconnect.
- LDAP group queries deny out-of-scope access instead of defaulting to allow-all.
- All RabbitMQ nodes share consistent plugins and configuration.
- IdP failures follow bounded timeouts and runbooks without unauthorized fallbacks.

## 24. Self-Check Questions

1. How do the LDAP backend and OAuth 2.0 backend differ in verifying identity?
2. Why does successful authentication not imply permission to create queues?
3. What are the three permissions `configure`, `write`, and `read` used for?
4. Why can enabling the LDAP plugin without configuring authorization queries be insecure?
5. How does `user_dn_pattern` differ from `dn_lookup_attribute`/`dn_lookup_base`?
6. Why must LDAP `advanced.config` contain Erlang query DSL terms?
7. Which authorization condition does `in_group` support?
8. Why is TLS verification needed on both client→RabbitMQ and RabbitMQ→LDAP/IdP?
9. When the IdP issues a JWT with `aud=orders-api` while RabbitMQ expects `aud=rabbitmq`, what must happen?
10. How does `scope=rabbitmq.write:orders/orders.events` differ from `tag:administrator`?
11. Why can a JWT with a valid signature still be rejected for missing scopes?
12. Does a static Spring property holding an access token refresh the token on long-lived connections?
13. What can happen in AMQP 0-9-1 when a connection's token expires?
14. What benefit and what revocation risk does LDAP caching introduce?
15. Why must an internal backend fallback undergo strict security review?
16. How do Management UI OAuth login and OAuth 2.0 for AMQP services differ?
17. When rotating a JWKS signing key, what must be tested?
18. Why test negative cases beyond happy-path publish/consume?
19. If Spring `RabbitAdmin` hits `ACCESS_REFUSED`, what should you check before granting wildcard permissions?
20. Can OAuth 2.0 replace publisher confirms, consumer acknowledgements, and idempotency?

## 25. Key Takeaways

RabbitMQ supports multiple **authentication/authorization backends**, with LDAP and OAuth 2.0 being two common choices for integrating enterprise identity systems. **LDAP** authenticates via directory bind and authorizes via LDAP queries (or a combined authZ backend). **OAuth 2.0** authenticates IdP-issued access tokens, with RabbitMQ validating signatures, issuer, audience, expiry, and translating scopes into vhost/exchange/queue/topic permissions.

Secure integration requires **consistent plugins and configuration across all nodes**, verified TLS on both AMQP and RabbitMQ-to-LDAP/IdP links, least-privilege permissions without allow-all defaults, token renewal or reconnect handling, auditing, and negative permission testing. Enabling a backend is only the beginning; reliable messaging still depends on publisher confirms, consumer ACKs, retries/DLQs, and business-level idempotency.

## Official References

- [RabbitMQ — LDAP Support](https://www.rabbitmq.com/docs/ldap)
- [RabbitMQ — OAuth 2.0 Authentication Backend](https://www.rabbitmq.com/docs/oauth2)
- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — OAuth 2.0 with Java Client](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
