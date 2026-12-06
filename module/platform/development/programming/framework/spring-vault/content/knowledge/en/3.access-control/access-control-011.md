# Verifying Allowed and Denied Cases in Practice

## 1. Objectives and Context

When a Java application connects to HashiCorp Vault using Spring Vault, a successful connection does not mean the application is permitted to read or write every secret. Vault checks the **authenticated identity**, the **policies attached to the token**, and the **actual API path** of each request before deciding whether to allow or deny it.

This lesson practices **least-privilege** authorization on the KV secrets engine version 2 (KV v2). We verify the same secret using tokens with different permissions, then compare the results across the HTTP API and `VaultTemplate`.

After this lesson, you can:

1. Create a read-only policy, a write-only policy, and a token with no permissions on the secret.
2. Confirm that allowed operations return a success response and forbidden operations return HTTP **403 Forbidden**.
3. Distinguish **403** (forbidden) from **404** (not found) and expired or revoked token errors.
4. Access a secret using **VaultTemplate** in Java with the right KV v2 path.
5. Build a repeatable access-control verification matrix and identify root causes when outcomes differ from expectations.

**Scope:** A Vault server in development mode running on a local machine. The root token is used solely to prepare test data, policies, and tokens. Production applications must authenticate by workload (for example Kubernetes or AppRole), attach appropriate policies, and avoid using root tokens.

## 2. Permission Model in This Lab

Suppose the application needs a configuration under the logical path:

~~~text
secret/                    KV v2 mount
└── lab/ac-011             Secret path used in the application
~~~

KV v2 distinguishes user paths from API paths:

| Purpose | Path |
| --- | --- |
| Call via Spring Vault KV v2 | Mount `secret`, key `lab/ac-011` |
| Read/write content over HTTP | `/v1/secret/data/lab/ac-011` |
| ACL path for reading/writing content | `secret/data/lab/ac-011` |
| ACL path for listing or operating on metadata | `secret/metadata/lab/*` |

In this lab, we only read/write the **contents** of a single secret; we do not grant permissions across the entire mount and do not grant metadata-listing permissions.

Three identity groups:

- **Reader:** may read the secret, cannot create or update it.
- **Writer:** may create/update the secret, cannot read its contents.
- **Outsider:** carries only the `default` policy, with no access to the lab's secret.

Vault combines the capabilities granted by the token's policies. When a path does not match an allowing rule, the operation is denied by default. Common capabilities are `create`, `read`, `update`, `delete`, `list`, `sudo`, and `patch`; each API requires the appropriate capability.

## 3. Preparing Vault and a Sample Secret

Have the Vault CLI and cURL installed. Shell commands in this lesson use **Bash** (Linux, macOS, or Git Bash). Start the Vault development server in the first terminal window:

~~~bash
vault server -dev -dev-root-token-id=root
~~~

Open a second terminal and configure the connection:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="root"

vault status
vault secrets list -detailed
~~~

Standard dev mode includes KV v2 at mount `secret/`. Check the output of `vault secrets list -detailed`: the `secret/` row should have type `kv` and version `2`. If your own dev environment does not have that mount yet, create it with the following command **only after confirming `secret/` does not already exist**:

~~~bash
vault secrets enable -path=secret -version=2 kv
~~~

Use the root token to create a secret dedicated to this lab:

~~~bash
vault kv put -mount=secret lab/ac-011 \
  app="spring-vault-lab" \
  mode="initial"
~~~

The secret above is stored in KV v2 and versioned. Being able to read its contents with the root token **does not** prove the Reader or Writer policies are right, because the root token holds special privileges. Verification must use the restricted tokens.

## 4. Creating Independent Policies and Tokens

### 4.1. Reader Policy

Create a policy allowing reads on only the single content API path:

~~~bash
vault policy write lab-ac011-reader - <<'HCL'
path "secret/data/lab/ac-011" {
  capabilities = ["read"]
}
HCL
~~~

The policy contains neither `create` nor `update`, so Reader cannot write the secret.

### 4.2. Writer Policy

Create a policy allowing creation or updates on that exact path:

~~~bash
vault policy write lab-ac011-writer - <<'HCL'
path "secret/data/lab/ac-011" {
  capabilities = ["create", "update"]
}
HCL
~~~

The Writer policy does not include `read`. A successful write API call does not mean the token can read the data back.

### 4.3. Issuing Three Test Tokens

Use the root token to create short-lived tokens, storing them in shell variables to avoid copying tokens into documentation:

~~~bash
READER_TOKEN="$(vault token create -policy=lab-ac011-reader -ttl=15m -field=token)"
WRITER_TOKEN="$(vault token create -policy=lab-ac011-writer -ttl=15m -field=token)"
OUTSIDER_TOKEN="$(vault token create -policy=default -ttl=15m -field=token)"
~~~

Vault normally also attaches the `default` policy to new tokens. The default policy grants no permissions on this lab's `secret/data/lab/ac-011`, so it does not skew our verification goal. If a token expires during the lab, recreate it with the commands above.

**Note:** Never print token variables onto a shared screen, push tokens to Git, or place real tokens in Java source code. If the environment has namespaces or customized default policies, inspect the token's actual policies before drawing conclusions.

## 5. Verifying Directly via the HTTP API

Use the HTTP API to observe **status codes** clearly, rather than relying only on CLI messages. In the commands below, cURL sends the token in the `X-Vault-Token` header.

### Case A — Reader Allowed to Read: HTTP 200

~~~bash
curl -sS -i \
  -H "X-Vault-Token: $READER_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/lab/ac-011"
~~~

Expected: **200 OK**. The returned JSON follows the KV v2 structure, with business data under `data.data`, for example:

~~~json
{
  "data": {
    "data": {
      "app": "spring-vault-lab",
      "mode": "initial"
    },
    "metadata": {
      "version": 1
    }
  }
}
~~~

This is an **abbreviated form** of the response; Vault also returns additional metadata fields and request info. The `version` value depends on the actual number of writes.

### Case B — Reader Denied Write: HTTP 403

~~~bash
curl -sS -i -X POST \
  -H "X-Vault-Token: $READER_TOKEN" \
  -H "Content-Type: application/json" \
  --data '{"data":{"app":"should-be-denied"}}' \
  "$VAULT_ADDR/v1/secret/data/lab/ac-011"
~~~

Expected: **403 Forbidden** with an error response like `permission denied`. Vault rejects the operation because Reader lacks `create`/`update` capabilities. The existing secret preserves its data and version after the denied request.

### Case C — Writer Allowed to Update: HTTP 2xx

~~~bash
curl -sS -i -X POST \
  -H "X-Vault-Token: $WRITER_TOKEN" \
  -H "Content-Type: application/json" \
  --data '{"data":{"app":"spring-vault-lab","mode":"updated-by-writer"}}' \
  "$VAULT_ADDR/v1/secret/data/lab/ac-011"
~~~

Expected: **success (normally HTTP 200)** and KV v2 creates a new version. To inspect the new data, use Reader or the root token; Writer is not granted read permission.

### Case D — Writer Denied Read: HTTP 403

~~~bash
curl -sS -i \
  -H "X-Vault-Token: $WRITER_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/lab/ac-011"
~~~

Expected: **403 Forbidden**. A policy with `create` and `update` does not automatically include `read`.

### Case E — Outsider Denied Read: HTTP 403

~~~bash
curl -sS -i \
  -H "X-Vault-Token: $OUTSIDER_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/lab/ac-011"
~~~

Expected: **403 Forbidden**. The token is authenticated, yet has no policy for the corresponding secret path.

### Results Table to Record

| Token | Request | Required capability | Expected |
| --- | --- | --- | --- |
| Reader | GET secret content | `read` | **200**, sees content |
| Reader | POST update secret | `create` or `update` depending on operation | **403**, data unchanged |
| Writer | POST update secret | `update` | **2xx**, creates new version |
| Writer | GET secret content | `read` | **403** |
| Outsider | GET secret content | `read` | **403** |

You can read again with Reader after Cases B and C, comparing `data.data.mode` and `data.metadata.version`: the denied Reader write did not create a version; the successful Writer write created a new version.

## 6. Automated Status Code Verification

To avoid mistakes during manual verification, you can use a simple Bash function. The function prints only the **status code**, never secrets or tokens:

~~~bash
assert_status() {
  local expected="$1"
  local token="$2"
  local method="$3"
  local actual

  if [ "$method" = "POST" ]; then
    actual="$(curl -sS -o /dev/null -w '%{http_code}' -X POST \
      -H "X-Vault-Token: $token" \
      -H "Content-Type: application/json" \
      --data '{"data":{"app":"permission-check"}}' \
      "$VAULT_ADDR/v1/secret/data/lab/ac-011")"
  else
    actual="$(curl -sS -o /dev/null -w '%{http_code}' \
      -H "X-Vault-Token: $token" \
      "$VAULT_ADDR/v1/secret/data/lab/ac-011")"
  fi

  if [ "$actual" != "$expected" ]; then
    printf 'FAIL: %s expected=%s actual=%s\n' "$method" "$expected" "$actual"
    return 1
  fi
  printf 'PASS: %s -> HTTP %s\n' "$method" "$actual"
}

assert_status 200 "$READER_TOKEN" GET
assert_status 403 "$READER_TOKEN" POST
assert_status 200 "$WRITER_TOKEN" POST
assert_status 403 "$WRITER_TOKEN" GET
assert_status 403 "$OUTSIDER_TOKEN" GET
~~~

Run while all three tokens are still valid. The function returns a non-zero exit code if any case misses expectations; in CI, you can use `set -e` to fail fast. **Never** change the expected status to `200` for all tokens: doing so defeats the entire purpose of authorization testing.

## 7. Cross-Checking with Spring Vault and VaultTemplate

On the Java application side, Spring Vault provides `VaultTemplate` to interact with Vault and `VaultKeyValueOperations` to access KV. Explicitly select the **KV_2** backend, because KV v2 policies and APIs include the extra `data/` segment.

If the project does not yet include the library, add `org.springframework.vault:spring-vault-core` at a version compatible with your project's Spring Boot/Spring Framework (typically via dependency management BOMs).

The following Java example uses the Reader token created in step 4. Before running, pass the token into the `LAB_VAULT_TOKEN` environment variable; this only simulates identity in the lab:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.vault.VaultException;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public class VaultAccessControlCheck {

    public static void main(String[] args) {
        String address = System.getenv().getOrDefault(
                "VAULT_ADDR", "http://127.0.0.1:8200");
        String token = System.getenv("LAB_VAULT_TOKEN");

        if (token == null || token.isBlank()) {
            throw new IllegalArgumentException("LAB_VAULT_TOKEN is required");
        }

        VaultTemplate vault = new VaultTemplate(
                VaultEndpoint.from(URI.create(address)),
                new TokenAuthentication(token)
        );

        VaultKeyValueOperations kv = vault.opsForKeyValue(
                "secret",
                VaultKeyValueOperationsSupport.KeyValueBackend.KV_2
        );

        VaultResponse secret = kv.get("lab/ac-011");
        if (secret == null || secret.getData() == null) {
            throw new IllegalStateException("Secret is missing");
        }

        // Only confirm data is present; avoid logging secret values.
        System.out.println("READ_ALLOWED: " + secret.getData().keySet());

        try {
            kv.put("lab/ac-011", Map.of("app", "unauthorized-update"));
            throw new IllegalStateException("WRITE_UNEXPECTEDLY_ALLOWED");
        } catch (VaultException ex) {
            // In this lab, cross-check this error with HTTP 403 from step 5.
            // In real tests, verify the HTTP status rather than assuming
            // every VaultException means permission denied.
            System.out.println("WRITE_REJECTED: " + ex.getMessage());
        }
    }
}
~~~

With the Reader token: `get` succeeds and `put` is rejected by Vault. The `VaultException` may wrap the client-layer HTTP error, so rigorous tests must verify HTTP status **403** or inspect the status from the exception/cause in an appropriate test layer. If the application uses the Writer token, the outcome flips: write succeeds while read is rejected.

**On token management:** `TokenAuthentication` in the example uses a static token for learning purposes. In real applications, configure workload-based authentication and proper session/token lifecycle management; never pass a root token to `VaultTemplate`. Token expiration or revocation can turn an operation that previously succeeded into a 403 error.

## 8. Testing a Revoked Token and Identifying Errors

After completing the checks with Reader, revoke the token using the root token:

~~~bash
vault token revoke "$READER_TOKEN"

curl -sS -i \
  -H "X-Vault-Token: $READER_TOKEN" \
  "$VAULT_ADDR/v1/secret/data/lab/ac-011"
~~~

Expect subsequent requests to be rejected, normally returning **403 Forbidden** because the token is no longer valid. Although it is also 403, the cause here is **token lifecycle**, not a missing capability in the policy. You can create a new Reader token and retry to confirm.

Distinguishing common cases:

| Symptom | Cause to check | How to verify |
| --- | --- | --- |
| Expected 200/2xx | Valid token and permitting policy | Verify content/version changed as intended |
| 403 while token is active | Missing capability, wrong ACL path, or policy not bound to right identity | Check policy/token and actual path `secret/data/...` |
| 403 after expiration or revocation | Token is no longer valid | Issue a new token with the same policy and retry |
| 404 when reading | Key does not exist, was deleted, version unavailable, or wrong path | Verify mount, key, and version with an authorized account |
| 5xx or connection failure | Vault service, seal state, network, or TLS | Check `vault status`, URL, and server logs |

**403 does not mean 404.** When a token lacks permission to read, never infer that the secret does not exist. Likewise, applications should not turn every Vault error into `null` or silently fall back to another secret, which masks authorization failures.

If a token permitted to read data fails when calling `vault kv list`, that is not necessarily a bug: KV v2 `list` requires the `list` capability on **`secret/metadata/...`**, which differs from `read` on `secret/data/...`. Similarly, Transit encryption and PKI policies have their own API paths/capabilities; you cannot infer permissions on those secrets engines from the KV policy in this lab.

## 9. Testing and Operational Principles

For results to hold value in real systems:

1. **Use the exact identity per case:** test with Reader/Writer/Outsider tokens; never use a root token to validate application permissions.
2. **Test both allowed and denied paths:** a passing read alone does not prove the application is properly constrained.
3. **Verify side effects:** a denied write must leave data and versions intact; an allowed write must create the expected new version.
4. **Scope paths narrowly:** grant permissions only to the required key or key group; broad wildcards like `secret/data/*` can grant unintended access.
5. **Manage identities and lifecycles:** in real deployments, authenticate by workload, control TTL/renewal/revocation, monitor 403 errors, and use Vault audit logs per security policy.
6. **Protect data during testing:** never write tokens or real secret values into logs, reports, screenshots, or issue trackers.

Once finished with the lab, you can revoke the remaining active test tokens:

~~~bash
vault token revoke "$WRITER_TOKEN"
vault token revoke "$OUTSIDER_TOKEN"
~~~

In the **Vault dev server dedicated to this lab**, if you also want to remove the test data and policies:

~~~bash
vault kv metadata delete -mount=secret lab/ac-011
vault policy delete lab-ac011-reader
vault policy delete lab-ac011-writer
~~~

Deleting KV v2 metadata permanently deletes all versions of the corresponding secret; do this only in a dev environment after confirming the exact key.

## 10. Completion Criteria

This lab is **technically complete** when you have evidence for all five rows in the results table: Reader GET **200**, Reader POST **403**, Writer POST **2xx**, Writer GET **403**, and Outsider GET **403**; Reader POST does not alter the secret; Writer POST creates a new version; and after revocation, the old Reader token can no longer access the secret.

From this emerges a vital rule when integrating Spring Vault: **access rights depend on identity, capability, API path, and token state at request time**. Every branch that must be allowed or denied needs verification using the exact real operation the Java application will invoke.
