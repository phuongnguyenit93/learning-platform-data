# VaultTokenOperations for Creating, Looking Up, Renewing, and Revoking Tokens

Every time a Java application using **Spring Vault** calls HashiCorp Vault, the request is typically authenticated by a **Vault token**. The token represents the client's identity and permission set; creating, inspecting, renewing, or revoking tokens can determine whether the application continues reading KV secrets, requesting dynamic database credentials, using Transit encryption, or issuing PKI certificates.

In the **System API** chapter of the `SPRING_VAULT` module, this lesson walks through working with **`VaultTokenOperations`** via `VaultTemplate`/`VaultOperations` and Vault's Token auth API. The focus is distinguishing built-in library wrappers from endpoints that must be called directly, tracking TTL and authorization policies, and preventing token management from leaking secrets or inadvertently revoking other workloads' tokens.

> **Important API note:** `VaultTokenOperations` currently provides **`create`, `createOrphan`, `renew`, `revoke`, and `revokeOrphan`**, but **does not provide a `lookup()` method**. To *look up* a token, call `auth/token/lookup-self`, `auth/token/lookup`, or `auth/token/lookup-accessor` via `VaultOperations.read/write` or an HTTP client with a Vault session. Never call a nonexistent Java method `tokenOperations.lookup(...)`.

## 1. What Is a Vault Token?

A Vault token is a secret value used to authenticate requests to Vault, usually sent in the `X-Vault-Token` header. Vault associates properties such as the following with each token:

| Property | Meaning | Practical Consequence |
|---|---|---|
| Token value / client token | Actual credential used to call Vault | **Never log, commit, or return in application API responses** |
| Policies | Read/write permissions by Vault path and capability | Without a matching policy, even a valid token receives `403` |
| TTL | Remaining lifetime of the token | Upon expiry, the token and its associated leases may be revoked |
| Renewable | Whether Vault accepts renewal requests for the token | `renewable=true` does not guarantee infinite renewal |
| Accessor | Administrative token identifier; cannot authenticate calls to Vault | Allows looking up, revoking, or renewing via authorized APIs |
| Parent / child | Hierarchical relationship between tokens | Revoking a parent usually revokes the entire child token tree |
| Orphan | Token without a parent in the token tree | Not automatically revoked when a regular parent token expires |
| Token type | Service or batch | Differ in storage, renewal, revocation, and accessor support |

Two facts must be kept separate: **a valid token** does not mean **the token is allowed to perform every request**; and **an application holding a token** does not mean it can create, read metadata for, or revoke other applications' tokens.

### Service Tokens vs. Batch Tokens

| Characteristic | Service token | Batch token |
|---|---|---|
| Stored and tracked by Vault | Yes | Not tracked like a service token |
| Renewable | Yes, if configured and within TTL limits | No |
| Actively revocable via token API | Yes | Does not follow service-token revocation mechanics |
| Has an accessor | Yes | No |
| Has a cubbyhole | Yes | No |
| Can create child tokens | Yes, if ACL permits | No |
| Best suited for | Workloads needing session/renewal management, child tokens, accessors | High-volume workloads with fixed lifetimes needing low token-store overhead |

The `VaultTokenOperations.renew(...)` and `revoke(...)` examples below target **service tokens**. If your system issues batch tokens, do not assume all of these management operations are available.

## 2. Four Operations and Their Corresponding API Locations

In Spring Vault, obtain the token management API via:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTokenOperations;

// VaultOperations is configured by Spring and authenticated per workload.
VaultTokenOperations tokens = vaultOperations.opsForToken();
```

The following table shows the boundary between Java wrappers and Vault's Token auth API:

| Operation | Spring Vault | HTTP Vault API | CLI for Verification |
|---|---|---|---|
| Create token | `tokens.create(request)` | `POST /v1/auth/token/create` | `vault token create` |
| Create token via role | `tokens.create(role, request)` | `POST /v1/auth/token/create/:role` | `vault token create -role=...` |
| Create orphan token | `tokens.createOrphan(request)` | `POST /v1/auth/token/create-orphan` | `vault token create -orphan` |
| Look up **current token** | `vaultOperations.read("auth/token/lookup-self")` | `GET /v1/auth/token/lookup-self` | `vault token lookup` |
| Look up specified token | `vaultOperations.write("auth/token/lookup", body)` | `POST /v1/auth/token/lookup` | `vault token lookup TOKEN` |
| Look up by accessor | `vaultOperations.write("auth/token/lookup-accessor", body)` | `POST /v1/auth/token/lookup-accessor` | `vault token lookup -accessor ACCESSOR` |
| Renew specified token | `tokens.renew(token)` | `POST /v1/auth/token/renew` | `vault token renew TOKEN` |
| Renew current token | `vaultOperations.write("auth/token/renew-self", body)` | `POST /v1/auth/token/renew-self` | `vault token renew` |
| Revoke token and child tree | `tokens.revoke(token)` | `POST /v1/auth/token/revoke` | `vault token revoke TOKEN` |
| Self-revoke current token | `vaultOperations.write("auth/token/revoke-self", ...)` | `POST /v1/auth/token/revoke-self` | `vault token revoke -self` |
| Revoke by accessor | `vaultOperations.write("auth/token/revoke-accessor", body)` | `POST /v1/auth/token/revoke-accessor` | `vault token revoke -accessor ACCESSOR` |
| Revoke token, keep children as orphans | `tokens.revokeOrphan(token)` | `POST /v1/auth/token/revoke-orphan` | `vault token revoke -mode=orphan TOKEN` |

`:role`, `TOKEN`, and `ACCESSOR` are placeholders, **not** literal strings to copy into your system. Permissions can differ between managing **self** and managing **other tokens**; for example, `lookup-self` permission does not allow looking up every token in Vault.

## 3. Creating Scoped Tokens

### 3.1. Use a Token Role Instead of Granting Arbitrary Creation Rights

Suppose a **provisioner** needs to issue a token that only reads KV v2 config for a reporting application. An operator previously created:

- Policy `reports-read`, allowing only `read` on `secret/data/apps/reports`.
- Token role `reports-reader` to constrain allowed policies, TTL, and issuance options.
- Provisioner identity granted only `update` on `auth/token/create/reports-reader`.

The code below runs inside the **authorized provisioner**, never arbitrarily inside every business service:

```java
import java.time.Duration;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTokenOperations;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.VaultTokenRequest;
import org.springframework.vault.support.VaultTokenResponse;

public final class ReportTokenProvisioner {

    private final VaultTokenOperations tokens;

    public ReportTokenProvisioner(VaultOperations vault) {
        this.tokens = vault.opsForToken();
    }

    // Sensitive credential: return only over a secure distribution channel.
    public VaultToken issueForReportWorkload() {
        VaultTokenRequest request = VaultTokenRequest.builder()
                .withPolicy("reports-read")
                .displayName("reports-workload")
                .ttl(Duration.ofMinutes(30))
                .renewable()
                .build();

        VaultTokenResponse response = Objects.requireNonNull(
                tokens.create("reports-reader", request),
                "Vault returned no token response");

        // NEVER log response, token, or response.getToken().getToken().
        return Objects.requireNonNull(
                response.getToken(), "Vault returned no token");
    }
}
```

`VaultTokenRequest.builder()` also offers options such as `policies(...)`, `noDefaultPolicy()`, `numUses(...)`, and `explicitMaxTtl(...)`. Do not treat them as ways to bypass server-side bounds: the Vault token role and Vault system/mount TTLs can clamp the TTL or restrict which policies may be issued.

**Requesting `ttl=30m` is not a guarantee the token lives exactly 30 minutes.** Look up the token or inspect returned metadata, because Vault may enforce a shorter TTL per configuration. Conversely, initial `ttl` does not itself set a hard maximum on the token's total lifetime; `explicit_max_ttl`, role/auth-mount caps, and periodic token rules govern subsequent renewability.

### 3.2. Creating a Token Without a Role

```java
VaultTokenResponse created = tokens.create(
    VaultTokenRequest.builder()
        .withPolicy("reports-read")
        .ttl(Duration.ofMinutes(15))
        .build()
);
VaultToken createdToken = created.getToken();
```

This calls `auth/token/create`, better suited to policy-controlled admin tooling. If the creating actor is not root, requested policies generally must fall within what the actor or token role permits; you cannot escalate privileges simply by requesting `root`.

Most tokens created by a current token are **child tokens**, whereas `tokens.createOrphan(...)` creates tokens independent of the parent tree. Use orphan creation only when the operational workflow truly requires decoupling lifecycles and `auth/token/create-orphan` permission is approved. Creating orphans can prevent parent-token revocation from cleaning up everything as expected.

### 3.3. Token Exposure Commonly Happens During Handoff

`VaultTokenResponse` can contain the **raw token** inside its `auth` structure. Therefore:

1. Never return raw `VaultTokenResponse` from an internal REST controller for callers to download JSON.
2. Never print `getToken().getToken()` to stdout or logs; avoid embedding token-bearing objects in exception messages.
3. Use an authenticated, secure distribution workflow (e.g., response wrapping or an orchestrator's secret-injection mechanism).
4. Retain tokens only where genuinely needed; issue short TTLs and narrow policies.
5. If a token leak is detected, revoke the token and any credentials derived from it as required, then re-bootstrap.

## 4. Looking Up Tokens: What `VaultTokenOperations` Does Not Wrap

This is the easiest point of confusion from the lesson title. Current Spring Vault versions specialize `VaultTokenOperations` for **create/renew/revoke**, without a `lookup(...)` method. You must use **`VaultOperations`** or a Vault-aware HTTP client.

### 4.1. Looking Up the Current Session's Token

`GET /v1/auth/token/lookup-self` returns metadata about the **token authenticating the request**. That is the token belonging to the `VaultOperations`/`VaultTemplate` in use—**not** a child token just created via `create()`, unless the application switched to that child token's session.

```java
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class CurrentSessionTokenInspector {

    private final VaultOperations vault;

    public CurrentSessionTokenInspector(VaultOperations vault) {
        this.vault = vault;
    }

    public TokenSnapshot lookupSelf() {
        VaultResponse response = Objects.requireNonNull(
                vault.read("auth/token/lookup-self"),
                "Token lookup did not return metadata");
        return TokenSnapshot.from(response.getData());
    }

    public record TokenSnapshot(
            String accessor, long ttlSeconds, boolean renewable,
            boolean orphan) {

        static TokenSnapshot from(Map<String, Object> data) {
            if (data == null) {
                throw new IllegalStateException("Missing token metadata");
            }
            Object accessor = data.get("accessor");
            Object ttl = data.get("ttl");
            Object renewable = data.get("renewable");
            Object orphan = data.get("orphan");

            if (!(accessor instanceof String a) || a.isBlank()
                    || !(ttl instanceof Number t)
                    || !(renewable instanceof Boolean r)
                    || !(orphan instanceof Boolean o)) {
                throw new IllegalStateException(
                    "Unexpected token metadata shape");
            }
            return new TokenSnapshot(a, t.longValue(), r, o);
        }
    }
}
```

The example returns only a **filtered view**, never forwarding every Vault field out through an application API. A lookup-self response can include `id` containing the client token itself; accidentally serializing `response.getData()` to logs or JSON responses leaks the credential.

### 4.2. Key Metadata Fields

Abbreviated sample of `data` in a lookup response:

```json
{
  "accessor": "example-accessor",
  "policies": ["default", "reports-read"],
  "identity_policies": [],
  "ttl": 1234,
  "creation_ttl": 1800,
  "renewable": true,
  "orphan": false,
  "num_uses": 0,
  "expire_time": "2026-11-26T00:00:00Z"
}
```

This is synthetic data. Common fields to watch:

| Field | Interpretation |
|---|---|
| `ttl` | **Remaining seconds** at lookup time; not the initial TTL |
| `creation_ttl` | TTL assigned when the token was created |
| `expire_time` | Expiration timestamp according to Vault; useful for checking clock skew |
| `renewable` | Whether renewal requests are permitted, not how much TTL headroom remains |
| `policies` and `identity_policies` | Direct token policies and identity-attached policies |
| `orphan` | Whether the token has a parent token |
| `num_uses` | Usage limit if enforced; `0` usually indicates unlimited uses |
| `accessor` | Used for administration without storing the secret token |
| `id` | Actual token value in some responses; never log |

Do not confuse an **auth token's** `ttl` with a **dynamic secret's** `lease_duration` returned from `database/creds/...`. An expiring token can trigger revocation of dynamic leases it created, yet the two objects have separate lease IDs, durations, and lifecycles.

### 4.3. Looking Up Another Token by Token Value

This endpoint accepts **POST** with a body carrying the target token:

```http
POST /v1/auth/token/lookup
X-Vault-Token: <authorized-management-token>
Content-Type: application/json

{"token": "<token-to-inspect>"}
```

Illustrative Spring Vault code:

```java
import java.util.Map;
import java.util.Objects;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;

public Map<String, Object> lookupManagedToken(VaultToken target) {
    VaultResponse result = Objects.requireNonNull(
        vault.write("auth/token/lookup",
                Map.of("token", target.getToken())),
        "Token lookup returned no metadata");
    return Objects.requireNonNull(result.getData(), "No lookup data");
}
```

In production code, replace the returned raw `Map` with a DTO omitting sensitive fields. The mandatory precondition is that **the calling session has capability on `auth/token/lookup`**. Possessing the target token string does not grant management authority; the request still runs under the management token in the header.

### 4.4. Looking Up by Accessor Without Touching the Secret Token

For systems that **issue tokens to jobs and must track jobs later**, store the `accessor` instead of the raw token in management tables:

```http
POST /v1/auth/token/lookup-accessor
X-Vault-Token: <authorized-management-token>
Content-Type: application/json

{"accessor": "example-accessor"}
```

```java
public Map<String, Object> lookupByAccessor(String accessor) {
    VaultResponse result = Objects.requireNonNull(
        vault.write("auth/token/lookup-accessor",
                    Map.of("accessor", accessor)),
        "No accessor lookup response");
    return Objects.requireNonNull(result.getData(), "Missing lookup data");
}
```

`lookup-accessor` returns token metadata **without exposing the token value usable for login**. Accessors remain operationally sensitive: anyone possessing an accessor **plus Vault accessor-management permissions** can revoke the corresponding token. Protect accessor lists and provisioner privileges.

## 5. Renewing Tokens with `VaultTokenOperations.renew`

### 5.1. Requesting Renewal for an Existing Token

`VaultTokenOperations.renew(VaultToken)` calls `POST /auth/token/renew`. For instance, a provisioner operator that issued and still holds a reference to a child service token:

```java
import org.springframework.vault.core.VaultTokenOperations;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.VaultTokenResponse;

public void renewManagedChild(
        VaultTokenOperations tokenOperations, VaultToken child) {
    VaultTokenResponse renewed = tokenOperations.renew(child);
    // Never log renewed: it may contain authentication details.
    // Inspect metadata and TTL returned by Vault to schedule the next step.
}
```

Vault may reject or cap renewal if the token is non-renewable, already expired, revoked, or has hit its TTL cap. A renew request **does not guarantee the TTL increases by the full requested increment**. For example, a token with `explicit_max_ttl=2h` cannot be renewed past 2 hours from creation even if it initially had `renewable=true`.

### 5.2. Self-Renewing the Session Token

`POST /auth/token/renew-self` is for the client actively using the token:

```http
POST /v1/auth/token/renew-self
X-Vault-Token: <current-session-token>
Content-Type: application/json

{"increment": "30m"}
```

```java
import java.util.Map;
import org.springframework.vault.support.VaultResponse;

VaultResponse renewedSession =
    vault.write("auth/token/renew-self", Map.of("increment", "30m"));
// Inspect returned TTL metadata; never log auth/client_token.
```

The difference between `renew(VaultToken child)` and `renew-self` is the **target token**. `renew-self` always targets the token used to make the call; even if the caller created 10 child tokens, it does not renew those 10 children.

### 5.3. Let Spring Vault Manage Runtime Sessions

A Spring Boot application using `VaultTemplate` normally does not need a manual loop calling `VaultTokenOperations.renew(...)` to keep its own session alive. `LifecycleAwareSessionManager` tracks tokens from `ClientAuthentication` and performs renewals based on `LoginToken`, TTL, and renewal policies.

```mermaid
flowchart TD
    A["Workload receives Vault token T"] --> B["VaultTemplate uses T to call secrets engines"]
    B --> C{"Token renewable and still valid?"}
    C -->|Yes| D["Session manager renews on schedule"]
    D --> E{"Renewal succeeded?"}
    E -->|Yes| B
    E -->|No| F["Handle auth failure / reauthenticate"]
    C -->|No| F
    F --> G["Valid auth method or bootstrap credential available?"]
    G -->|Yes| H["Acquire new token per workflow"]
    G -->|No| I["Fail closed, alert operations"]
    H --> B
```

Do not let two independent managers renew the same session token on separate schedules without coordination. With JWT, Kubernetes, AppRole, or other workload authentication, prefer re-authentication flows over holding a long-lived static token. If bootstrapping via a single-use wrapping token, ensure a mechanism exists to obtain a fresh wrapping token upon re-authentication.

### 5.4. TTL Limits to Remember

| Concept | Meaning |
|---|---|
| `ttl` requested at creation | Desired initial duration; Vault may clamp it |
| Remaining `ttl` in lookup | Time left for the token at the moment of lookup |
| `renewable` | Indicates renewal is permitted, not how much headroom remains |
| `increment` in renew | Requested TTL **from the moment of renewal**, not added onto remaining TTL |
| `explicit_max_ttl` | Hard ceiling from creation time that renewals cannot exceed |
| Periodic token | TTL resets to the period on each valid renewal; may still be bounded by explicit max TTL |

When reading a renewal response, always inspect how much TTL the server actually returned and account for timeouts, clock skew, and scheduling jitter. When little TTL remains, treat it as a session needing credential re-issuance rather than retrying furiously until expiry.

## 6. Scoped Token Revocation

### 6.1. Revoking a Specific Token

```java
import org.springframework.vault.core.VaultTokenOperations;
import org.springframework.vault.support.VaultToken;

public void revokeManagedChild(
        VaultTokenOperations tokenOperations, VaultToken child) {
    tokenOperations.revoke(child);
}
```

`revoke` calls `POST /auth/token/revoke`. For **service tokens**, Vault revokes the target token along with **child tokens in its parent tree** and their associated dynamic secret leases. This operation can immediately cause applications using those tokens to receive `403`; never treat it as a harmless "soft logout".

### 6.2. Parent-Child and Orphan: Revocation Scope

```mermaid
flowchart TD
    P["Provisioner token P"] --> A["Child token A"]
    P --> B["Child token B"]
    A --> A1["Grandchild A1"]
    O["Orphan token O"] --> O1["Child O1"]
```

If **P** is revoked normally, tokens A, B, and A1 are also revoked. Token O has no parent P, so it is not revoked via this tree (though it remains subject to its own TTL and other administrative controls).

`tokens.revokeOrphan(P)` has **different semantics**: it revokes P while leaving its child tokens **orphaned** rather than revoking the tree. This endpoint is highly privileged and must be strictly restricted; accidentally calling it during an emergency leaves applications able to keep using child tokens that operators believed were stopped.

**Do not confuse:**

- `createOrphan`: creates a **new token** with no parent.
- `revokeOrphan`: revokes an **existing token** while preserving its children by making them orphans.
- `revoke`: revokes a token and its descendant tree along parent relationships.

### 6.3. Revoking by Accessor

For a job provisioned with a token where the management system stores only the accessor, use:

```java
// Runs under a management token with update on auth/token/revoke-accessor.
vault.write(
    "auth/token/revoke-accessor",
    Map.of("accessor", jobTokenAccessor)
);
```

This sends `POST /auth/token/revoke-accessor`, revoking the corresponding token and its children. Accessors **cannot** be used directly as credentials in `X-Vault-Token`. Using accessors avoids storing raw tokens in management systems after job token distribution completes.

### 6.4. Self-Revoke Is Appropriate Only When Intentionally Closing a Session

```http
POST /v1/auth/token/revoke-self
X-Vault-Token: <token-being-revoked>
```

`revoke-self` immediately invalidates **the token used to call it** and its child tree. Calling it with a token shared by `VaultTemplate`/the session manager causes subsequent Vault requests through that session to fail. Never put `revoke-self` in a regular business request handler or a health check.

## 7. ACLs and Token Administration Privilege Model

To prevent every service from creating or revoking tokens arbitrarily, separate **regular workloads** from **token provisioners/administrators**:

| Role | Appropriate Permissions | Not Needed |
|---|---|---|
| KV v2 read-only app | `read secret/data/apps/reports`, `lookup-self`/`renew-self` as needed | Global `auth/token/create`, `auth/token/revoke` |
| Dedicated token provisioner | `update auth/token/create/reports-reader` | `auth/token/create-orphan` and `root` unless strictly justified |
| Token auditor | Its own `read auth/token/lookup-self`, workflow-scoped `lookup-accessor` | Global list of all accessors and token values |
| Incident-response operator | Scoped `revoke-accessor` or token revocation within approved scope | Sharing root credentials with applications |

Example **runtime policy** strictly for reading a secret plus self lookup/renew:

```hcl
path "secret/data/apps/reports" {
  capabilities = ["read"]
}

path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}
```

Example policy dedicated to a **provisioner** constrained by an operator-configured token role:

```hcl
path "auth/token/create/reports-reader" {
  capabilities = ["update"]
}
```

If an administrative tool needs accessor lookup/revocation, grant it separately to a management identity after scoping operational boundaries:

```hcl
path "auth/token/lookup-accessor" {
  capabilities = ["update"]
}

path "auth/token/revoke-accessor" {
  capabilities = ["update"]
}
```

**Policies check only endpoints and capabilities**, not "which job this accessor belongs to" from an arbitrary JSON field. An actor with broad `revoke-accessor` rights could affect tokens outside the jobs it is supposed to manage. At the management layer, verify ownership/job ID and isolate identities/namespaces/policies before sending requests. For `create` operations, token roles tighten allowed policies and TTLs.

Depending on Vault setup, the `default` policy may already include self endpoints. Never assume every token carries `default`: tokens can be issued with `no_default_policy`. Verify **actual effective policies** during deployment.

## 8. Full Workflow: Create, Look Up, Renew, Revoke

### 8.1. Java Provisioner Example

This snippet ties together the available methods. It assumes a lab environment where the provisioner is authorized to create tokens under `reports-reader`, renew/revoke child tokens per policy, and token delivery is handled separately.

```java
import java.time.Duration;
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTokenOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.VaultToken;
import org.springframework.vault.support.VaultTokenRequest;
import org.springframework.vault.support.VaultTokenResponse;

public final class ManagedTokenWorkflow {

    private final VaultOperations vault;
    private final VaultTokenOperations tokens;

    public ManagedTokenWorkflow(VaultOperations vault) {
        this.vault = vault;
        this.tokens = vault.opsForToken();
    }

    public VaultToken issue() {
        VaultTokenRequest request = VaultTokenRequest.builder()
                .withPolicy("reports-read")
                .ttl(Duration.ofMinutes(20))
                .renewable()
                .build();

        VaultTokenResponse created = tokens.create("reports-reader", request);
        return Objects.requireNonNull(created.getToken());
    }

    public long remainingTtlSeconds(VaultToken child) {
        // lookup-self would return the provisioner token, NOT the child.
        VaultResponse lookup = Objects.requireNonNull(
                vault.write("auth/token/lookup",
                        Map.of("token", child.getToken())));
        Map<String, Object> data =
                Objects.requireNonNull(lookup.getData());
        Object ttl = data.get("ttl");
        if (!(ttl instanceof Number seconds)) {
            throw new IllegalStateException("Token TTL missing");
        }
        return seconds.longValue();
    }

    public void renew(VaultToken child) {
        tokens.renew(child);
    }

    public void revoke(VaultToken child) {
        tokens.revoke(child);
    }
}
```

In production, use the **accessor** to track tokens after issuance; avoid retaining raw child tokens long-term inside management services just to call lookup/revoke. If you must renew by accessor, call `POST /auth/token/renew-accessor` with an appropriately authorized management token and inspect the returned TTL.

### 8.2. Equivalent CLI Lab

Run only on a **test Vault**, using a dedicated provisioner token and pre-configured policy/role. Never run token create/revoke exercises in a production Vault with a root account just for practice.

```bash
# 1. Current token is the provisioner identity.
vault token lookup

# 2. Create a new token using the operator-controlled role.
# Output contains the new token: avoid printing into public logs.
vault token create -role=reports-reader -ttl=20m

# 3. Look up metadata for the new token using its securely recorded accessor.
vault token lookup -accessor "<test-token-accessor>"

# 4. Renew the new token, if authorized and renewable.
vault token renew -accessor "<test-token-accessor>"

# 5. Revoke the new token when finishing the lab.
vault token revoke -accessor "<test-token-accessor>"

# 6. Looking up the old accessor after revocation must fail.
vault token lookup -accessor "<test-token-accessor>"
```

Compare TTL **before and after** renewal. A successful renewal returning a shorter TTL than requested does not mean Vault is broken; Vault may clamp to policy limits or approach `explicit_max_ttl`.

### 8.3. Testing Parent-Child Relationships on Test Tokens

Purely to observe behavior:

1. Issue token A from provisioner P; use A to issue child A1 if A's policy permits.
2. Look up metadata and confirm both are valid, recording their accessors.
3. Revoke A using P's authorized credentials.
4. Verify both A and A1 stop working while P remains valid.
5. Test creating an orphan token **only if the lab role permits**, then revoke P; observe the orphan is outside P's tree.
6. At the end of the lab, revoke remaining test tokens and check related dynamic leases.

Never commit raw tokens in automated test fixtures or CI snapshots; for integration tests, create tokens during setup and revoke them during cleanup with proper redaction.

## 9. Common Errors and Operational Scenarios

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `403` on `create(role, request)` | Provisioner lacks `update`, missing/wrong role, blocked policy | Check `auth/token/create/<role>`, role, and effective policies |
| `403` on `lookup-self` | Missing capability or invalid current token | Distinguish policy denial from expired/revoked token via audit |
| `403` looking up child | Calling token lacks `auth/token/lookup` permission | Never swap the child token into the provisioner session to bypass ACLs |
| `renew(...)` fails | Non-renewable, expired, unauthorized, or cap reached | Check `renewable`, remaining TTL, explicit max TTL, and policy |
| Renew succeeds yet TTL grows less than expected | Vault caps TTL/period | Schedule using actual TTL in response; prepare re-authentication fallback |
| Revoking parent breaks multiple services | Child tokens share the same parent tree | Check dependencies before revoking; use proper token roles/lifecycles |
| Lookup by accessor not found | Token expired/revoked or wrong accessor | Cross-check job mapping, issuance time, and audit logs |
| Renewing a batch token | Batch tokens do not support this mechanism | Choose service tokens or a suitable re-issuance flow |
| `400` on POST lookup | Wrong `token`/`accessor` field name or malformed payload | Verify HTTP contract; avoid retrying malformed schemas |
| Raw token leaked in logs | `auth` response or `getToken()` was serialized | Redact/lock logs, revoke token, and assess blast radius |
| Token created yet KV read fails | Token lacks `secret/data/...` policy | Check capabilities on the actual KV v2 path |

### Never Log Token Values When Debugging

These fields can contain secrets: `X-Vault-Token`, `auth.client_token`, token values in lookup responses, `VaultToken.getToken()`, and JSON request bodies for `auth/token/lookup` or `auth/token/revoke` when passing token values.

Log instead the **operation name**, response code, Vault request ID, elapsed time, logical job ID, and a normalized administrative identifier. Accessors must also be policy-controlled because anyone with `revoke-accessor` can disrupt workloads; avoid exposing global accessors in public logs.

### Do Not Use `lookup-self` as a Per-Request Health Check

Each `lookup-self` adds a Vault round-trip. When an application uses a session manager to maintain its token, individual business requests should not inspect token metadata separately. Use health indicators/auth error metrics and scheduled checks by design, rather than adding heavy load and new failure modes just to verify TTL on every KV read.

## 10. Integration Testing for Spring Vault Applications

Spin up a dedicated test Vault or dev instance with minimal token roles and policies. Tests should use **two genuinely distinct identities**: a provisioner using `VaultTokenOperations` and a runtime workload using the issued child token. Mocking `VaultTokenOperations` only tests code branching; it never proves Vault server ACLs or lifecycles.

| Scenario | Condition | Expected Outcome |
|---|---|---|
| Create token with valid role | Provisioner has `create/reports-reader` | Token created; actual policies/TTL fall within role bounds |
| Create token outside policy | Attempt to request disallowed policy | Vault rejects or constrains via role; no privilege escalation |
| Lookup-self | Runtime calls with child token | Returns **runtime's** metadata, not provisioner's |
| Lookup token by accessor | Management token with capability | Returns metadata without exposing raw token |
| Forbidden lookup | Runtime lacks permission to inspect other tokens | `403`; other token's metadata is not leaked |
| Renew before expiry | Renewable service token within limits | Inspect actual returned TTL rather than inferring from requested increment |
| Renew after revoke | Token already invalidated | Renewal fails |
| Revoke child token | Revoke A which has child A1 | A/A1 stop working; parent P remains valid |
| Revoke by accessor | Authorized management token, test job accessor | Token stops working without ever storing raw token |
| Batch token | `type=batch` token | Renew/revoke operations unsupported unlike service tokens |
| Dynamic secret lease | Token acquires DB credential then gets revoked | Observe impact on lease and workload reconnect path |
| Log redaction | HTTP/JSON logging enabled in test config | No token value or auth response appears in logs/traces |

In automated tests, verify both sides: **the API returns the expected status** and **requests with the revoked token can no longer access secrets**. Never declare revocation successful simply because Java did not throw an exception; when state certainty is required, perform an authorized readback with bounded retries.

## 11. Design Decisions to Consider

### 11.1. When to Issue Tokens Manually with `VaultTokenOperations`?

This API fits **provisioning services / job schedulers** that must hand out child tokens with custom TTLs, policies, and lifetimes, or operational tools that revoke a job's token. For standard Spring Boot applications that only need to **read KV or call Transit**, authenticate directly via workload identity such as Kubernetes, AppRole, JWT/OIDC, or cloud auth. That delivers session tokens without building a custom token-issuance service per request.

### 11.2. Why Choose Accessors for Management Systems?

Example job management table:

| Field | Meaning |
|---|---|
| `job_id` | Internal task identifier |
| `token_accessor` | Reference for controlled lookup/renew/revoke |
| `issued_at` | When the token was issued |
| `expected_expires_at` | Estimate for scheduling checks; does not replace Vault's TTL |
| `policy_profile` | Approved role or policy profile |
| `revocation_status` | Administrative task status reconciled with Vault |

Do not store a raw `client_token` column merely for lookup convenience when the management system does not need that token to call Vault. Although an accessor cannot authenticate on its own, it can still be abused by principals with accessor-admin privileges; authorize database rows and management APIs by job ID.

### 11.3. Aligning Token Lifecycle with Business Lifecycle

When a job finishes, revoke its token during cleanup. When an application restarts, re-authenticate as the workload and refresh the session manager. When a policy changes, do not assume existing tokens automatically pick up every expected change; verify effective policies and perform rotation/re-authentication per procedure. During a security incident, inspect parent trees before bulk revocation, because token revocation can cascade into dynamic secrets used by other services.

## 12. Self-Check Questions

1. Does `VaultTokenOperations` have a Java `lookup()` method? If not, which endpoint and HTTP method do you use for self-lookup?
2. Which Vault path does `vault.opsForToken().create("reports-reader", request)` hit? Which policy must exist on that path?
3. Why does `lookup-self` not inspect a child token newly created by the same `VaultOperations`?
4. How do `ttl=30m` at creation time and `ttl=500` in a lookup response differ?
5. Can an accessor replace `X-Vault-Token` to read a KV secret? What can it be used for?
6. How does `revoke(token)` differ from `revokeOrphan(token)` with respect to child tokens?
7. Why cannot batch tokens follow the same renew/revoke workflow as service tokens?
8. What problems can arise when both a session manager and a separate scheduled job renew the same runtime token?
9. Why must JSON responses containing `auth.client_token` and `id` in lookup results be redacted before logging?
10. If renewal returns a lower TTL than requested, which value should the application schedule against and when should it re-authenticate?

**Key takeaway:** Spring Vault's `VaultTokenOperations` helps **create, renew, and revoke** service tokens; **lookup** operations use Vault's Token auth endpoints via `VaultOperations`. What a token can do still depends on ACLs, token roles, and Vault's lifecycle, while runtime sessions should be coordinated by a workload-appropriate authentication/session manager.

## Official Documentation

- [Spring Vault — `VaultTokenOperations` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTokenOperations.html)
- [Spring Vault — `VaultOperations` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Vault — `VaultTokenRequest` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultTokenRequest.html)
- [Spring Vault — Secrets Engines: Token](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — Authentication, sessions, and token renewal](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [HashiCorp Vault — Token auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/token)
- [HashiCorp Vault — Token concepts: types, TTL, accessor, and hierarchy](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [HashiCorp Vault — Lease, renew, and revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HashiCorp Vault — Token CLI commands](https://developer.hashicorp.com/vault/docs/commands/token)
