# Network Address Constraints and Vault-Side Conditions

## 1. Objectives and Context

In the **AppRole Authentication** chapter of **SPRING_VAULT**, having a valid RoleID and SecretID **is not enough** for a Java application to log in to HashiCorp Vault. Vault also enforces constraints configured on the **server side**, most notably source IP ranges (CIDRs), SecretID lifetimes and usage limits, token issuance policies, and limits on the token itself.

This lesson focuses on three layers of control:

1. **AppRole login conditions:** does Vault allow a client from the current network address to send RoleID and SecretID to obtain a token?
2. **Post-login token usage conditions:** from which network addresses, for how long, and with what permissions can the issued token be used?
3. **Per-SecretID conditions:** how can an instance-specific SecretID be restricted more tightly than the role?

After this lesson, you will be able to:

- Distinguish `secret_id_bound_cidrs`, `cidr_list` at SecretID issuance, and `token_bound_cidrs` at the role or individual token level.
- Understand **which source IP** Vault evaluates for CIDR checks in architectures with NAT, reverse proxies, Kubernetes, or load balancers.
- Design an AppRole with `bind_secret_id`, TTL, use count, and token policies suited to the workload.
- Configure an AppRole in Vault and use `AppRoleAuthentication`, `AppRoleAuthenticationOptions`, and `VaultTemplate` to read KV v2.
- Accurately diagnose login errors versus token usage errors, policy errors, and TLS/network failures.
- Design positive/negative tests with distinct source IPs **without spoofing IP headers**.

Examples use a **local lab Vault** and **Spring Vault Core 4.1.x** with Java 17+. Production requires verified TLS, credentials delivered over trusted channels, least-privilege policies, and accurate egress network observability. The `127.0.0.1/32` and `10.50.0.0/16` ranges here are **illustrative**, not values to copy verbatim into every environment.

## 2. From RoleID/SecretID to Token: Where Does Vault Check?

In a typical AppRole configuration, Java uses:

~~~java
AppRoleAuthenticationOptions options = AppRoleAuthenticationOptions.builder()
        .path("approle")
        .roleId(RoleId.provided(roleId))
        .secretId(SecretId.provided(secretId))
        .build();
~~~

Spring Vault sends RoleID and SecretID to `POST /v1/auth/approle/login`. Vault verifies the constraints attached to the role and SecretID, then issues an **AppRole client token** if login is valid. Afterward, `VaultTemplate` uses this token to read KV or call Transit/PKI according to policy.

~~~mermaid
sequenceDiagram
    autonumber
    participant Java as Java / Spring Vault
    participant LB as NAT / LB / Proxy
    participant Auth as Vault AppRole auth
    participant Token as Vault token store
    participant KV as KV v2
    Java->>LB: POST auth/approle/login
    LB->>Auth: RoleID + SecretID, observed source IP
    Auth->>Auth: Check role, TTL, uses, CIDR
    alt Constraints not satisfied
        Auth-->>Java: Login fails (400/403 depending on case)
    else Constraints satisfied
        Auth->>Token: Create client token, policies, bound CIDRs
        Auth-->>Java: Client token + TTL + policies
        Java->>LB: GET secret/data/apps/ledger (X-Vault-Token)
        LB->>KV: Request and observed source IP
        KV->>Token: Check token, bound CIDRs, policy
        KV-->>Java: Data or token/ACL error
    end
~~~

**Two distinct evaluation points:**

- **Before a token exists:** Vault can reject `auth/approle/login` even with valid RoleID and SecretID if the source IP is outside allowed ranges, the SecretID is TTL-expired or exhausted, or another role condition fails.
- **After a token is issued:** a `GET secret/data/...` request can still be rejected due to `token_bound_cidrs`, an expired/revoked token, missing `read` policy, or wrong path.

Do not lump every `permission denied` into a SecretID error; identify **which endpoint returned the error**.

## 3. What Is CIDR and How Does Vault Match It?

**CIDR** (Classless Inter-Domain Routing) describes a range of IP addresses using a network prefix. Examples:

| CIDR | Illustrative Range | Practical Meaning |
| --- | --- | --- |
| `127.0.0.1/32` | Exactly the IPv4 loopback `127.0.0.1` | Used when Vault and client communicate locally over IPv4 |
| `10.50.0.0/16` | Addresses from `10.50.0.0` to `10.50.255.255` | Example broad private workload network range |
| `10.50.12.0/24` | Addresses `10.50.12.x` | Example subnet dedicated to a worker group |
| `10.50.12.37/32` | Only `10.50.12.37` | Example egress gateway with a static IP |
| `2001:db8::/32` | Documentation IPv6 prefix | Must check which IPv6 address Vault actually observes |

In production, **do not choose CIDRs based solely on a pod's or VM's local IP**. Vault evaluates the client address it actually observes, which may be the address behind NAT, SNAT, a load balancer, a service mesh, or a trusted reverse proxy. Furthermore, the address seen during **login** and during **subsequent KV requests** can differ if traffic routes through multiple paths.

### 3.1. CIDR Is a Network Boundary, Not a Workload Identity

A single CIDR can encompass many pods, nodes, or clients sitting behind the same egress gateway. Therefore:

- A matching IP **does not replace** RoleID/SecretID, tokens, or policies.
- CIDR does not guarantee a request came from the intended app when multiple workloads share one egress IP.
- Allowing `0.0.0.0/0` or `::/0` effectively applies no IP restriction for that address family.
- Overly narrow CIDRs can lock out the application during zone shifts, node replacements, NAT gateway changes, or failovers.
- Only adopt CIDRs after observing actual egress traffic and establishing testing, change, and rollback procedures.

CIDR is a **defense-in-depth** layer alongside credentials, TLS, and access policies. Never use it to compensate for poor SecretID management.

## 4. Accurately Distinguishing the Three AppRole CIDR Controls

### 4.1. `secret_id_bound_cidrs`: Role-Level **Login** Constraint

Example role configuration:

~~~bash
vault write auth/approle/role/ledger-worker \
    bind_secret_id=true \
    secret_id_bound_cidrs="10.50.0.0/16"
~~~

`secret_id_bound_cidrs` restricts which source IPs are allowed to **perform AppRole login**. If the source falls outside the range, Vault rejects login even with valid credentials. This is a **Vault-side** condition; Spring Vault cannot bypass it by changing builder options.

On a role with `bind_secret_id=true`, you still need a valid SecretID. If the individual SecretID also specifies `cidr_list`, both role-level and SecretID-level restrictions must be satisfied.

### 4.2. `cidr_list`: Narrowing Where an **Individual SecretID** Can Be Used

When a provisioner creates a SecretID, it can supply a narrower CIDR list for that credential:

~~~bash
vault write auth/approle/role/ledger-worker/secret-id \
    cidr_list="10.50.12.0/24" \
    ttl=10m \
    num_uses=1
~~~

If the role permits `10.50.0.0/16`, the newly issued SecretID can only log in from `10.50.12.0/24`. If the provisioner tries to request a `cidr_list` outside the role's range, Vault rejects the invalid configuration.

Examples:

| Role `secret_id_bound_cidrs` | SecretID `cidr_list` | Result |
| --- | --- | --- |
| `10.50.0.0/16` | `10.50.12.0/24` | Valid: SecretID is narrowed further |
| `10.50.0.0/16` | `10.51.0.0/16` | Invalid: exceeds role scope |
| `10.50.12.0/24` | `10.50.12.37/32` | Valid: single specific IP |
| Unconstrained on role | `10.50.12.0/24` | Can constrain individual SecretID to this CIDR |

**Do not confuse parameters:** `secret_id_bound_cidrs` is a **role property**, whereas `cidr_list` is a **SecretID property set at issuance**. Trying to configure `cidr_list` in Java's `AppRoleAuthenticationOptions` does nothing: it is not a client builder method.

### 4.3. `token_bound_cidrs`: Constraining the **Post-Login Token**

A role can configure:

~~~bash
vault write auth/approle/role/ledger-worker \
    bind_secret_id=true \
    token_bound_cidrs="10.50.0.0/16"
~~~

According to the Vault AppRole API docs, role-level `token_bound_cidrs` defines the IP ranges permitted to authenticate successfully and attaches those ranges to the **issued client token**. Afterward, the token is restricted in where it can be used. Do not interpret it solely as a filter on post-login KV requests: at the role level, **login itself can also be subject to this constraint**.

When issuing a SecretID, the provisioner can also set a per-SecretID `token_bound_cidrs`:

~~~bash
vault write auth/approle/role/ledger-worker/secret-id \
    cidr_list="10.50.12.0/24" \
    token_bound_cidrs="10.50.12.0/24"
~~~

Per the AppRole API, `token_bound_cidrs` on a SecretID overrides the role-level value when minting tokens, except when the role already sets a restriction—in which case the SecretID's list must be a **subset of the role's range**. It tightens tokens generated from that SecretID and cannot expand access beyond role limits.

### 4.4. Do Not Treat All Three Settings as One

| Setting Name | Configured Where? | Primary Control | Who Configures It? |
| --- | --- | --- | --- |
| `secret_id_bound_cidrs` | AppRole role | Source IPs allowed to perform AppRole login | Vault admin/IaC |
| `cidr_list` | SecretID issuance call | Source IPs allowed to use **this specific SecretID** to log in | Provisioner authorized to issue SecretIDs |
| `token_bound_cidrs` on role | AppRole role | IP restriction on authentication and on issued tokens | Vault admin/IaC |
| `token_bound_cidrs` at SecretID issuance | SecretID issuance call | IP range bound to tokens minted from **this SecretID**, narrowing the role | Provisioner authorized to issue SecretIDs |

For these bound lists, an **empty value** generally means no CIDR restriction is imposed by that specific setting. It does not mean the token is unconstrained by TTL, policies, token type, or other controls.

### 4.5. Example of Intentional Network Composition

Suppose a worker group has stable egress:

~~~text
Corporate / Vault network for AppRole login:  10.50.0.0/16
Specific worker subnet needing login:         10.50.12.0/24
Egress IP using that group's client token:    10.50.12.37/32
~~~

One possible design is:

~~~text
Role:
    secret_id_bound_cidrs = "10.50.0.0/16"
    token_bound_cidrs     = "10.50.0.0/16"

SecretID issued for the group:
    cidr_list             = "10.50.12.0/24"
    token_bound_cidrs     = "10.50.12.37/32"
~~~

This example makes sense **only if** worker requests reach Vault from those corresponding IPs and both login and token usage actually follow those paths. If login traverses a different egress IP than KV requests, redesign the paths and CIDR sets accordingly; never assume this layout works in every Kubernetes cluster.

## 5. Other Conditions Checked by Vault at the Role Level

### 5.1. `bind_secret_id` and the Minimum-One-Constraint Requirement

A standard AppRole sets `bind_secret_id=true`, meaning login requires presenting `secret_id` alongside `role_id`.

~~~bash
vault write auth/approle/role/ledger-worker \
    bind_secret_id=true \
    secret_id_bound_cidrs="10.50.0.0/16"
~~~

An AppRole requires **at least one valid constraint** when created or updated. If `bind_secret_id` is disabled, never create a RoleID-only role with broad data access without strong compensating protections. For roles without SecretID, Spring Vault provides `SecretId.absent()`, but client configuration must align with Vault policy and undergo risk review.

**Never disable `bind_secret_id` just to fix `permission denied`.** For most workloads, keeping SecretID together with minimal policies and CIDRs is far safer.

### 5.2. SecretID TTL and Usage Count

| Field | Meaning | Effect on Login |
| --- | --- | --- |
| `secret_id_ttl` | SecretID lifetime | Once TTL expires, that SecretID cannot be used for new logins |
| `secret_id_num_uses` | Number of times SecretID can mint a token | Once exhausted, new logins are rejected |
| `ttl`/`num_uses` at issuance | Per-SecretID overrides within role limits | Can expire the credential earlier |
| `local_secret_ids` | When enabled, SecretIDs are local to the cluster | Tied to replication topology, **not** an IP CIDR restriction |

**Note on `local_secret_ids`:** this flag can only be set at role creation and cannot be toggled arbitrarily later. Do not confuse it with `secret_id_bound_cidrs`; "local" here does not mean "connections from localhost only."

TTL and use-count limits are evaluated at **new login time**. Previously issued client tokens follow their own lifecycle.

### 5.3. Token Constraint Properties

| Field | Role | Operational Notes |
| --- | --- | --- |
| `token_policies` | Policies encoded into tokens issued by AppRole | Grant only capabilities/paths needed by the workload |
| `token_no_default_policy` | If enabled, omits the `default` policy | Understand impact on required self-service APIs |
| `token_ttl` | Initial token TTL | Still subject to mount/system limits |
| `token_max_ttl` | Configured renewal TTL cap | Does not guarantee infinite renewability |
| `token_explicit_max_ttl` | Hard TTL ceiling that stops renewal even on renewable tokens | Especially important for long-running services |
| `token_num_uses` | Limit on how many requests the client token can make | **Distinct from** `secret_id_num_uses` |
| `token_type` | Token type such as `service` or `batch` | Batch tokens do not offer the same renewal features as service tokens |
| `token_period` | Configures a periodic token | Use only after understanding token renewal and related TTL caps |
| `token_bound_cidrs` | Binds IP ranges to tokens / role-level login constraint | Can break requests if egress networking changes |

Vault policies govern **path/capability** authorization; CIDRs restrict request origin without granting data permissions. A valid token arriving from an allowed network **still gets 403** if it calls a path outside its policy.

### 5.4. SecretID Issuance Parameters and Metadata

A provisioner can issue a SecretID with `cidr_list`, `token_bound_cidrs`, `ttl`, `num_uses`, and `metadata`. When the role defines finite constraints, per-SecretID values must fit within the role. Vault enforces both layers.

Metadata can be written to audit logs in plaintext; **never put tokens, passwords, or sensitive data into metadata**. Record only non-secret environment/instance identifiers and follow log retention rules.

## 6. Real Source IP: NAT, Kubernetes, Load Balancers, and Proxies

### 6.1. Container IP Is Not Necessarily the IP Vault Sees

Suppose a Java worker has:

~~~text
Pod IP:             10.244.1.42
Node IP:            10.50.12.18
Egress Gateway IP:  10.50.12.37
Vault IP:           10.90.0.20
~~~

If traffic goes through SNAT or an egress gateway, Vault may see **10.50.12.37**. In that case:

- `secret_id_bound_cidrs="10.244.0.0/16"` may **fail to match** at login.
- `token_bound_cidrs="10.50.12.37/32"` may work if every token-authenticated request exits via that gateway.
- If Vault actually sees a load balancer or proxy IP, inspect listener and trust settings to know which IP is evaluated.

Never infer source IPs solely from running `ip addr` inside a container. Cross-check network architecture and Vault audit `remote_address` records in a properly access-controlled environment.

### 6.2. When a Reverse Proxy Sends `X-Forwarded-For`

Vault supports listener settings related to client origin IP, including:

- `x_forwarded_for_authorized_addrs`: proxy/load balancer addresses **trusted by Vault** to supply the `X-Forwarded-For` header.
- `x_forwarded_for_hop_skips`: selects how many hops to skip across multi-tier proxies.
- `x_forwarded_for_reject_not_authorized` and `x_forwarded_for_reject_not_present`: behavior when the source or header fails checks.

These belong to **Vault listener configuration** managed by infrastructure teams, not `AppRoleAuthenticationOptions`. Trust only controlled proxies, ensure proxies overwrite/handle origin headers safely, and test the entire topology.

**Never work around CIDR errors by manually adding an `X-Forwarded-For` header in Java.** If a server trusts client-supplied headers from untrusted callers, an attacker can spoof source IPs. Only enable this mechanism behind proxies inside your trust boundary with narrow `authorized_addrs` and accurate hop skipping.

### 6.3. Network Scenarios to Test

| Scenario | CIDR Risk | What to Verify |
| --- | --- | --- |
| Vault runs locally, Java connects to localhost | `127.0.0.1/32` matches IPv4 loopback, while `::1` differs | Is the client connecting via IPv4 or IPv6? |
| Pod exits via a fixed NAT gateway | Vault sees the gateway IP instead of the pod IP | Is the egress gateway IP stable? |
| Multi-zone / multi-region scaling | Each zone has one or more egress IPs | Does the CIDR set cover all valid sources? |
| Load balancer in front of Vault | Vault may see LB IP or forwarded client IP | How are listener/trusted proxies configured? |
| VPN change or egress failover | Login succeeds, then KV requests from the new route are blocked | Token-bound CIDR behavior across failover paths |
| Different Vault cluster or namespace | Mounts, policies, roles, and network paths may differ | Are Vault address, namespace, and auth mount accurate? |

Never widen a CIDR to `0.0.0.0/0` simply because you have not yet identified the source IP. Measure and verify first, then configure the exact approved networks.

## 7. Lab A: Configuring a CIDR-Bound AppRole Usable from Localhost

This section intentionally uses **`127.0.0.1/32`** so learners can practice on a local dev Vault and Java on the same host over IPv4. When running in Docker or Kubernetes with bridged networking, replace the CIDR with the source IP **Vault actually observes**, rather than copying `127.0.0.1/32` and expecting it to pass.

### 7.1. Prepare Auth Method and KV v2

On an initialized/unsealed local/dev Vault, from an admin shell with a privileged token:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"

# Run only if auth/approle does not exist yet:
vault auth enable approle

# Run only if secret/ does not exist yet as KV v2:
vault secrets enable -path=secret -version=2 kv

# Dummy secret for the exercise, not production data.
vault kv put secret/apps/ledger message="cidr-ok"
~~~

If a mount already exists, skip the corresponding enable command. Never modify mounts used by other systems for practice runs.

### 7.2. Policy Allowing Reads on One KV v2 Secret

Create `ledger-read.hcl` on the lab host:

~~~hcl
path "secret/data/apps/ledger" {
  capabilities = ["read"]
}
~~~

Load the policy:

~~~bash
vault policy write ledger-read ledger-read.hcl
~~~

For KV v2, the CLI logical path is `secret/apps/ledger`, while the ACL uses the API path containing `data/`: `secret/data/apps/ledger`.

### 7.3. Create the Role with Login and Token CIDR Constraints

~~~bash
vault write auth/approle/role/ledger-worker \
    bind_secret_id=true \
    secret_id_bound_cidrs="127.0.0.1/32" \
    token_bound_cidrs="127.0.0.1/32" \
    secret_id_ttl=15m \
    secret_id_num_uses=3 \
    token_policies="ledger-read" \
    token_ttl=20m \
    token_max_ttl=1h \
    token_type=service \
    token_num_uses=0

vault read auth/approle/role/ledger-worker
~~~

Here:

- AppRole login requires RoleID and SecretID.
- Login requests must arrive from a source IP matching the role constraint.
- Post-login tokens are also constrained by `token_bound_cidrs`.
- SecretID has its own TTL and use limit; the token has its own TTL and use count.
- The token can only read the granted KV path.

**Never use a root token in the application.** Admin tokens are strictly for creating roles, policies, and issuing credentials in the lab/provisioner environment.

### 7.4. Issue an Individual SecretID with Tighter Conditions

Provisioner generates a SecretID with tighter TTL/uses:

~~~bash
vault write auth/approle/role/ledger-worker/secret-id \
    cidr_list="127.0.0.1/32" \
    token_bound_cidrs="127.0.0.1/32" \
    ttl=5m \
    num_uses=2
~~~

Vault returns `secret_id` and `secret_id_accessor`. Pass the actual SecretID to the lab app via a trusted channel; never commit it to a repository. `secret_id_accessor` can be used to inspect or destroy the SecretID under provisioner policies, **not** as a substitute for SecretID at login.

With `127.0.0.1/32`, the client **must actually connect from IPv4 loopback**. Connecting from another host, VM, or container will fail even when the role and SecretID values are completely valid.

### 7.5. Test Login Locally

Provisioner reads RoleID:

~~~bash
vault read -field=role_id \
    auth/approle/role/ledger-worker/role-id
~~~

In an isolated lab, you can verify login using placeholders:

~~~bash
vault write auth/approle/login \
    role_id="<ROLE_ID_LAB>" \
    secret_id="<SECRET_ID_LAB>"
~~~

The example prints a client token on success. **Run this only with dummy credentials in a lab environment**; CLI arguments and output can remain in shell history, process inspection, or terminal logs. In production, use your application's provisioning/authentication channel and never put secrets on command lines.

If login succeeds, the token carries the `ledger-read` policy and CIDR binding. If an IPv6 client connects over `::1` or a bridge network causes Vault to see a different IP, a CIDR rejection confirms the constraint is working as configured.

## 8. Lab B: Testing Subnets and Token Constraints in a Stable Egress Environment

This section is a **staging scenario only**; do not run these commands verbatim on the local Vault used in Lab A unless your network matches the example.

Suppose client egress IPs belong to `10.50.12.0/24`, within an admin-approved corporate block `10.50.0.0/16`.

~~~bash
# Only for staging with real egress inside 10.50.0.0/16.
vault write auth/approle/role/ledger-worker \
    bind_secret_id=true \
    secret_id_bound_cidrs="10.50.0.0/16" \
    token_bound_cidrs="10.50.0.0/16" \
    secret_id_ttl=10m \
    secret_id_num_uses=1 \
    token_policies="ledger-read" \
    token_ttl=20m \
    token_type=service
~~~

Provisioner issues a SecretID scoped to the worker group:

~~~bash
vault write auth/approle/role/ledger-worker/secret-id \
    cidr_list="10.50.12.0/24" \
    token_bound_cidrs="10.50.12.0/24" \
    ttl=5m \
    num_uses=1
~~~

**Expected outcomes** with accurate topology:

| Request | Source IP Observed by Vault | Expected Outcome |
| --- | --- | --- |
| AppRole login with individual SecretID | `10.50.12.37` | Allowed if other conditions are met |
| AppRole login with individual SecretID | `10.50.13.42` | Rejected by SecretID's `cidr_list` |
| AppRole login with individual SecretID | `10.51.0.10` | Rejected by role-level CIDR constraint |
| Read KV with issued client token | `10.50.12.37` | Succeeds if token is valid and policy permits |
| Read KV with same token | `10.50.13.42` | Rejected by token's `token_bound_cidrs` |

**Important:** never reuse the **same `num_uses=1` SecretID** across multiple positive/negative login checks and draw conclusions about CIDR; the credential may simply have run out of uses. Issue a **dedicated SecretID** with identical settings per test case, or track remaining uses carefully. To test token usage from another IP, send requests from an **actually distinct client/network**, never by spoofing headers.

### 8.1. Attempting to Issue a SecretID Outside the Role's Range

A negative test case:

~~~bash
# Role permits only 10.50.0.0/16; requested SecretID is outside that range.
vault write auth/approle/role/ledger-worker/secret-id \
    cidr_list="10.51.0.0/16"
~~~

Vault rejects the invalid request because `cidr_list` exceeds `secret_id_bound_cidrs`. Likewise, per-SecretID `token_bound_cidrs` must stay within the role's token-bound CIDR scope.

## 9. Integration with Spring Vault and `VaultTemplate`

### 9.1. CIDR Conditions Live in Vault, Not in the Java Builder

In Spring Vault, `AppRoleAuthenticationOptions` describes **how RoleID/SecretID are obtained** and the mount path; it does not configure `secret_id_bound_cidrs` or `token_bound_cidrs`. Those constraints belong to Vault-side AppRole administration and SecretID issuance.

Once Java receives valid credentials, it can use provided mode:

~~~java
package example.vault;

import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AppRoleAuthentication;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class LedgerVaultConfig extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        // Production: HTTPS and valid CA/truststore.
        return VaultEndpoint.from(URI.create(requiredEnv("VAULT_ADDR")));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        String roleId = requiredEnv("VAULT_ROLE_ID");
        String secretId = requiredEnv("VAULT_SECRET_ID");

        AppRoleAuthenticationOptions options =
                AppRoleAuthenticationOptions.builder()
                        .path("approle")
                        .roleId(RoleId.provided(roleId))
                        .secretId(SecretId.provided(secretId))
                        .build();

        return new AppRoleAuthentication(options, vaultClient());
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required configuration: " + name);
        }
        return value;
    }
}
~~~

This example uses Spring Vault Core 4.1.x, where `AppRoleAuthentication` has a constructor taking `vaultClient()`. Older versions have different constructors, so check your Javadoc/version. Deployment must inject `VAULT_ADDR`, `VAULT_ROLE_ID`, and `VAULT_SECRET_ID` rather than hard-coding secrets.

**Key observation:** if the application runs outside the CIDR allowed by Vault, the Java code above will still be rejected at login. Swapping `RestClient`, reusing RoleID, or increasing timeouts **cannot fix** a network mismatch.

### 9.2. Reading KV v2 to Verify Both Token Policy and Token-Bound CIDR

~~~java
package example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class LedgerSecrets {

    private final VaultTemplate vaultTemplate;

    public LedgerSecrets(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public String loadMessage() {
        VaultResponse response = vaultTemplate
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("apps/ledger");

        if (response == null) {
            throw new IllegalStateException("KV secret not found");
        }

        Map<String, Object> data = response.getRequiredData();
        Object message = data.get("message");

        if (!(message instanceof String)) {
            throw new IllegalStateException("KV value has invalid type");
        }
        return (String) message;
    }
}
~~~

The expected outcome from Lab A is `cidr-ok` when Java connects over `127.0.0.1` and the token holds `read` on `secret/data/apps/ledger`. If Java runs on another machine and reaches Vault from an address outside the allowed CIDR, adjust the lab config to match your known test topology.

**Path distinction:** Java uses `opsForKeyValue("secret", KV_2).get("apps/ledger")`, whereas the Vault policy must grant `read` on `secret/data/apps/ledger`. A 403 after login can still be a **policy** issue even when the token's CIDR matches.

### 9.3. Provided, Pull, and Wrapped Are All Subject to Vault-Side Constraints

| SecretID Retrieval in Spring Vault | Input | Does Spring Vault Bypass CIDR? |
| --- | --- | --- |
| `SecretId.provided(secretId)` | Pre-issued SecretID | No. Vault still checks role/SecretID CIDRs at login |
| `SecretId.pull(initialToken)` | Bootstrap token authorized to issue SecretIDs | No. Pull requires its own ACL, and login still enforces CIDRs |
| `SecretId.wrapped(wrappingToken)` | Short-TTL, single-use wrapping token | No. Successful unwrap does not mean login from the current IP is allowed |
| `SecretId.absent()` | No SecretID | Valid only for roles with `bind_secret_id=false` and matching constraints |

With `pull`, the bootstrap token also has its own ACL/TTL/use limits and may itself be CIDR-bound. With `wrapped`, a wrapping token unwraps only once; if unwrap succeeds while AppRole login is blocked by CIDR, you may consume the wrapper without obtaining a client token. Design a credential re-issuance channel instead of retrying with the stale wrapper.

## 10. Token Lifecycle When Egress IP Changes

Consider a service that logs in successfully from `10.50.12.37` and receives a token bound to `10.50.12.0/24`. Later, the service moves to another node or fails over to a route sending requests from `10.50.14.9`.

- **SecretID is not sent** on each KV request. An access failure at this stage is not necessarily related to the SecretID.
- Vault checks the token and `token_bound_cidrs` on the next request; being outside the range causes rejection.
- Even while the token still has TTL and its policy permits `read`, the network constraint remains enforced.
- `SessionManager` token renewal can also fail if renewal requests arrive from an unauthorized IP.
- A new AppRole login can likewise be rejected by `secret_id_bound_cidrs` or `cidr_list` if the new egress IP is disallowed.

`LifecycleAwareSessionManager` can assist with **client token** renewal when Vault allows it, but it cannot change CIDR policies, extend SecretID TTLs, or discover new egress routes.

An operational plan must decide whether to pin CIDRs to a **stable egress gateway**, use a carefully scoped covering range, or issue fresh tokens/SecretIDs for the new zone. Never disable all IP restrictions merely to avoid designing network routing.

## 11. Security, Administrative Privileges, and Configuration Changes

### 11.1. Separating Operational Identities and Roles

| Component | Recommended Privileges | Should Not Have Unless Necessary |
| --- | --- | --- |
| **Vault admin/IaC** | Create auth mounts and roles; update CIDRs, TTLs, and policies | Using a root token in the JVM |
| **Provisioner** | `update` on target role's SecretID endpoint, `read` role-id when needed | Policy to read all business KV data |
| **Java workload** | Distributed AppRole credentials and a token restricted to needed business APIs | Permission to create SecretIDs or edit roles/policies |
| **Operator/auditor** | Inspect configs and audits per responsibility | Unnecessary access to raw SecretIDs/client tokens |

Vault offers dedicated endpoints for updating a role's `secret-id-bound-cidrs` and `token-bound-cidrs`, enabling granular administrative delegation rather than granting `sudo` or root across all auth methods. When changing CIDRs, follow change management, canary testing, and rollback plans.

### 11.2. Do Not Lock Out All Instances with an Unverified Change

A CIDR change plan:

1. Inventory real egress IPs (both login and API calls) for every zone/cluster, including DR/failover.
2. Confirm which source Vault sees via audit records/network checks and trusted proxy configuration.
3. Create a staging role/test with the new range and dedicated test credentials; verify both login and KV requests.
4. Test from a source **outside** the range to verify the constraint actually blocks unauthorized origins.
5. Roll out via canary while monitoring login/token failure rates; keep a rollback ready.
6. Evaluate active tokens and previously issued SecretIDs: updating a role does not automatically rewrite every attribute of existing tokens/SecretIDs. Re-issue and revoke deliberately per change/incident policy.

Never put `0.0.0.0/0` in "temporarily" and forget to roll back. If emergency service restoration is needed, follow an approved, time-bounded break-glass procedure.

### 11.3. CIDRs Do Not Replace TLS, Policies, or Credential Protection

Even when the source IP matches, Vault still enforces credential validation and policies. Protect RoleID/SecretID, bootstrap tokens, wrapping tokens, and client tokens from logs/traces/backups; use response wrapping or secret injection where appropriate; bound lifetimes and use counts; and never place real secrets in command-line arguments on shared hosts.

`token_policies`, `token_no_default_policy`, and `token_num_uses` strongly affect availability and permissions; understand them before tweaking settings to "fix" an IP issue.

## 12. Layered Troubleshooting Table

| Symptom | Layer | Possible Cause | How to Check |
| --- | --- | --- | --- |
| Login returns 403 despite valid RoleID/SecretID | AppRole login | Source IP outside `secret_id_bound_cidrs` or `cidr_list`; or role `token_bound_cidrs` | Compare IP observed by Vault, role config, and SecretID metadata |
| Login succeeds on host A, rejected on host B | AppRole login | CIDR excludes host B or B routes via a different NAT | Inspect actual egress rather than pod-assigned IP |
| IPv4 login succeeds, IPv6 fails | AppRole login | Only `127.0.0.1/32` allowed, missing `::1/128` | Check DNS, connection IP family, and CIDR config |
| Provisioner cannot issue SecretID with wider CIDR than role | Issue SecretID | `cidr_list` or per-secret `token_bound_cidrs` exceeds role scope | Check CIDR subset containment |
| Already has token, then KV returns 403 after route change | Token use | `token_bound_cidrs` blocks the new egress | Check token bound CIDRs and request source IP |
| Already has token, KV returns 403 despite right IP | Authorization | `token_policies` lacks `read`, wrong KV v2 path, expired token | Check policies, `secret/data/...`, and TTL |
| KV read returns 404 or `null` | Secret engine/path | Wrong mount, KV1 vs KV2, secret missing | Verify logical path and KV v2 |
| One replica logs in, another does not | Deployment | Different egress IP, exhausted SecretID, SecretID from wrong role | Check each constraint separately; issue per-replica credentials |
| Token renewal fails after several hours | SessionManager/token | Token reached TTL/renewal cap or renewal arrived from disallowed IP | Check token type/TTL/renewability and network path |
| `SecretId.wrapped(...)` unwraps, then login fails | Unwrap → login | Valid wrapper, but AppRole or SecretID CIDR mismatched | Issue new wrapper/SecretID after fixing network rules |
| Changed `path("approle")` to another mount and hit errors | Auth path | Wrong mount, namespace, or RoleID/SecretID from another mount | Compare `path`, auth mount, and role |
| Audited IP differs from expected client IP | Network listener | NAT, LB, proxy forwarding, or trust configuration | Inspect Vault listener and proxy; never blindly trust client headers |

Ordered investigation:

1. Identify which request failed: **SecretID issuance**, **unwrap**, **AppRole login**, or **`VaultTemplate` KV read**.
2. Verify `VAULT_ADDR`, TLS, auth mount, role, TTL, and remaining uses first.
3. Verify the **source IP observed by Vault**, not only the IP inside the container.
4. Inspect role `secret_id_bound_cidrs` and SecretID `cidr_list` for login errors.
5. Inspect **client token** `token_bound_cidrs`, policies, and TTL for post-login request errors.
6. Use access-controlled Vault audit logs/metrics; never log RoleID, SecretID, wrapping tokens, or client tokens.

## 13. Integration Testing with Deterministic Network Sources

A dev/staging Vault or Testcontainers setup can create roles and credentials to test policies and TTLs. However, **a single test running from one source IP cannot prove CIDR constraints across multiple network origins**. Structure tests in two layers:

- **Logic/API tests:** create roles, issue SecretIDs, verify CIDR subset rules, log in, and read KV from an allowed origin.
- **End-to-end network tests:** send login and token requests from two **truly distinct workloads/egress paths** observed by Vault using a reproducible network topology.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Local happy path | Both role and SecretID allow `127.0.0.1/32` | Local Java logs in and reads `cidr-ok` |
| Wrong IP at login | Real client from IP outside `secret_id_bound_cidrs` | AppRole login is rejected |
| SecretID CIDR narrower than role | Role `10.50.0.0/16`; SecretID `10.50.12.0/24` | Login outside `10.50.12.0/24` fails |
| Issuing SecretID exceeding role | Role `10.50.0.0/16`; request `cidr_list=10.51.0.0/16` | Vault rejects credential issuance |
| Token-bound CIDR | Client token bound to `10.50.12.0/24`, used from another network | Token-authenticated request is rejected |
| Token right IP, missing policy | AppRole token lacks `read` on KV path | Login succeeds, `VaultTemplate` gets 403 |
| Exhausted SecretID | `num_uses=1`, two independent logins with same SecretID | Second login is rejected |
| Expired SecretID | `ttl=30s`, wait past expiration | Login rejected even from allowed IP |
| Source IP shifts on failover | Same token across two genuinely different egress paths | Token-bound restriction clearly takes effect |
| Renewable token after network change | Renewal request sent from outside token-bound CIDR | Renewal can be rejected by Vault |
| Wrapped SecretID, login wrong CIDR | Valid unwrap, login request outside range | Unwrap finishes yet no AppRole token is obtained |
| Simultaneous CIDR and token policy | Origin within CIDR, unauthorized KV operation | Vault still rejects out-of-scope action |

Do not inject `X-Forwarded-For` yourself to simulate an out-of-range IP: that **is not a valid test** unless you are specifically testing a Vault-trusted proxy and its header handling. Tests should use genuinely separate network namespaces, worker nodes, or egress gateways.

### 13.1. Example Spring Integration Test for the Happy Path

~~~java
package example.vault;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

// Test Vault already provisioned with AppRole/KV, credentials via env, network matches CIDR.
// For integration tests only, never run against production Vault.
@SpringBootTest
class LedgerSecretsIT {

    @Autowired
    LedgerSecrets secrets;

    @Test
    void readsKvWhenRoleTokenAndNetworkConstraintsAreSatisfied() {
        assertEquals("cidr-ok", secrets.loadMessage());
    }
}
~~~

This example assumes Spring Boot Test and an integration environment with Vault/secrets properly provisioned. If the application uses plain Spring Framework, swap in Spring Test with `@ContextConfiguration`. **Do not just assert the builder is non-null**; verify real requests and Vault responses.

### 13.2. Thought Exercises

**Exercise 1 — Source IP.** A worker has Pod IP `10.244.2.9`, while Vault audits `10.50.12.37`. Which CIDR should you verify for login and token usage? Why can't you rely solely on the Pod IP?

**Exercise 2 — Two-layer restriction.** A role has `secret_id_bound_cidrs=10.50.0.0/16` and a SecretID has `cidr_list=10.50.12.0/24`. A client at `10.50.13.9` holds valid RoleID/SecretID. Should Vault permit login?

**Exercise 3 — Post-login token.** A service logs in from `10.50.12.37` and receives a token usable only from `10.50.12.0/24`. After failover, KV requests hit Vault from `10.50.14.2`. Why can requests be rejected even though the token's TTL has not expired and its policy is valid?

**Exercise 4 — Data permissions.** An AppRole client token satisfies its CIDR check, yet `token_policies` lacks `read` on `secret/data/apps/ledger`. Should you change the CIDR or the ACL? Why?

**Exercise 5 — Safe change.** Plan migrating an egress gateway from `10.50.12.37` to `10.50.14.2` without stopping every replica; outline pre-checks, canary rollout, auditing, and rollback.

**Completion criteria:** you accurately explain the roles of CIDRs at login and token usage, verify role/SecretID constraints, configure Java Spring Vault to read KV v2 with a least-privilege token, distinguish network errors from auth/authorization errors, and design tests using **real source IPs**.

## References

- [HashiCorp Vault — AppRole HTTP API: role settings, SecretID fields, CIDR](https://developer.hashicorp.com/vault/api-docs/auth/approle)
- [HashiCorp Vault — AppRole auth method: Credentials and Constraints](https://developer.hashicorp.com/vault/docs/auth/approle)
- [HashiCorp Vault — Best practices for AppRole authentication](https://developer.hashicorp.com/vault/docs/auth/approle/approle-pattern)
- [HashiCorp Vault — TCP listener: X-Forwarded-For and trusted proxies](https://developer.hashicorp.com/vault/docs/configuration/listener/tcp)
- [HashiCorp Vault — Token concepts and TTL](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [Spring Vault — Authentication Methods, AppRole](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — AppRoleAuthentication API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthentication.html)
- [Spring Vault — AppRoleAuthenticationOptions API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AppRoleAuthenticationOptions.html)
- [Spring Vault — VaultTemplate imperative API](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
