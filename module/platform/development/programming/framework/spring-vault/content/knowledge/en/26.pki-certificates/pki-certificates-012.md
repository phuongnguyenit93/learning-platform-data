# Testing Role Conditions That Disallow Certificate Issuance

## 1. Objective and context

In **SPRING_VAULT**, Java applications use `VaultTemplate` or `VaultPkiOperations` to request X.509 certificates from HashiCorp Vault for TLS servers, service-to-service mTLS, or client authentication. Once the PKI secrets engine has a valid CA/issuer, every issuance request must pass **two independent control layers**:

1. **Token ACL:** is the workload identity (Kubernetes auth, AppRole, or another method) permitted to call `pki/issue/<role>` or `pki/sign/<role>`?
2. **PKI role conditions:** do the requested domain, CN, Subject Alternative Names (SANs), certificate type, and lifetime satisfy the role's issuance policy?

This lesson focuses on **testing role conditions that cause certificate issuance requests to be rejected**, while proving that valid requests still succeed. This is essential security testing: testing only the happy path can overlook a role accidentally allowing out-of-scope domains, wildcards, IP SANs, or excessive lifetimes.

Running example:

- PKI mount: `pki/`.
- PKI role: `orders-server`.
- Allowed scope: **subdomains of `apps.example.test`**; disallow `apps.example.test` itself, disallow wildcards.
- Workload: the Orders service may only request certificates via `pki/issue/orders-server`.
- Valid example: `api.apps.example.test`.
- Examples that must be rejected: `api.other.example.test`, `apps.example.test`, `*.apps.example.test`, any IP SAN.

The `example.test` names are test simulation data only, not public DNS or a production CA.

## 2. How PKI role constraints differ from ACL permissions

| Control layer | Example | If unsatisfied | What to verify |
|---|---|---|---|
| Workload identity and ACL | Token has `update` on `pki/issue/orders-server` | Request blocked by auth/authorization, typically HTTP 403 | Active token, namespace, capability on API path |
| PKI role | `allowed_domains=apps.example.test`, `allow_subdomains=true` | Vault rejects issuance with invalid names, usually at validation (e.g., 400) | Role configuration, CN, and **every SAN** in the request |
| CA/issuer and mount | Default issuer exists, is valid, and matches request | Cannot issue even with valid ACL and role | Mount, issuer, chain, CA status |
| Lifetime and certificate type | `max_ttl=72h`, `server_flag=true` | Excessive or incompatible requests rejected/capped per rules | Role, issuer, mount TTL config, and request |

**Do not equate "rejected by role" with "token lacks permission."** A token fully authorized to call `pki/issue/orders-server` must still be rejected by Vault when requesting a certificate for `attacker.example.test`. Conversely, a role permitting a CN does not grant endpoint access to an unauthorized token.

When fixing errors, never widen `allowed_domains` or enable `allow_any_name` to fix an ACL 403 error; nor grant `sys/*` or `pki/roles/*` to an application to work around a validation error.

## 3. Role conditions to include in the test suite

| Role attribute | Meaning | Representative rejection test case |
|---|---|---|
| `allowed_domains` | List of requestable domains; interpreted alongside match flags | CN/SAN outside approved domains |
| `allow_bare_domains` | Whether exact match to a domain in `allowed_domains` is allowed | Requesting `apps.example.test` directly when flag is `false` |
| `allow_subdomains` | Whether subdomains of listed domains are allowed | Subdomains blocked when flag is `false` |
| `allow_glob_domains` | Whether glob expressions are allowed in the domain list | Name matching only via glob when globbing is disabled |
| `allow_any_name` | Relaxes name checks, risking out-of-scope issuance | Verify flag remains `false`; out-of-domain test still rejected |
| `allow_wildcard_certificates` | Whether wildcard certificates are permitted | `*.apps.example.test` blocked even though normal subdomains are allowed |
| `allow_ip_sans` | Whether IP SANs can be requested | `ip_sans=192.0.2.10` rejected when `false` |
| `allow_localhost` | Allows special localhost names | `common_name=localhost` denied when role is restricted |
| `enforce_hostnames` | Validates hostname syntax in CN/DNS SANs | Malformed names must be rejected |
| `require_cn` | Whether common name is required in issue requests | Omitting `common_name` when `true` |
| `max_ttl` | Maximum lifetime allowed by the role | Requesting `ttl=96h` when `max_ttl=72h` |
| `server_flag` / `client_flag` | Intended certificate usage configured on the role | Verify EKU on successful certs; server-only role must not grant unexpected client auth |

Important details:

- The role evaluates **every requested name**, including `common_name` and `alt_names` (DNS/email SANs). If **even one** SAN is disallowed, Vault rejects the **entire** request; it does not silently strip invalid SANs and issue the rest.
- CN does not replace DNS SANs in modern TLS identity checks. For positive cases, verify the actual issued certificate contains matching SANs and a valid trust chain.
- `allow_subdomains=true` does not automatically allow wildcards when `allow_wildcard_certificates` is disabled.
- Rules for URI SANs, Other SANs, `cn_validations`, templates, and CSRs can alter acceptance boundaries. If your system uses them, add corresponding test cases; do not assume these checks alone cover every configuration variant.
- TTL limits also depend on mount, issuer, `leaf_not_after_behavior` rules, and CA lifetime; if results differ from expectations, inspect those configurations before concluding a role policy misbehaved.

## 4. Preparing the test environment and illustrative role

Run this practice on an **isolated Vault dev instance or test cluster**. Assume the `pki` mount is enabled with a CA and an **active default issuer** whose CA validity is sufficiently long. CA setup, issuer administration, and policy creation are performed by an operator account; the test workload uses only its own token.

Define a minimal role explicitly fixing key flags so test outcomes do not depend on version-specific defaults:

~~~bash
# Run with a PKI admin identity in the test environment.
vault write pki/roles/orders-server \
  allowed_domains="apps.example.test" \
  allow_bare_domains=false \
  allow_subdomains=true \
  allow_glob_domains=false \
  allow_any_name=false \
  allow_wildcard_certificates=false \
  enforce_hostnames=true \
  allow_localhost=false \
  allow_ip_sans=false \
  require_cn=true \
  ttl="24h" \
  max_ttl="72h" \
  server_flag=true \
  client_flag=false
~~~

Read the role back after writing:

~~~bash
vault read pki/roles/orders-server
~~~

**Why read it back?** Running `vault write` on a role can reset omitted fields to default values. Tests must reflect the **actual role configuration**, including every flag affecting name and SAN validation. If the role specifies `issuer_ref`, verify that issuer; if the mount lacks a usable issuer, even a "valid name" case fails and cannot evaluate role rules.

Key distinction: the configuration above **allows** `api.apps.example.test` yet **forbids** `apps.example.test` itself. To make the apex domain valid, explicitly set `allow_bare_domains=true`; never infer it from `allow_subdomains`.

### Workload policy

The application token only gets permission to call the target issue endpoint:

~~~hcl
# orders-pki-issue.hcl
path "pki/issue/orders-server" {
  capabilities = ["update"]
}
~~~

An operator can upload the policy via:

~~~bash
vault policy write orders-pki-issue orders-pki-issue.hcl
~~~

Then attach the policy to the **workload's dedicated auth role**, log in via the active auth method, and use the resulting token for subsequent requests. How policies attach depends on Kubernetes auth, AppRole, or the deployed auth method.

To verify capabilities on the active token:

~~~bash
# Subsequent commands must use the workload's token and namespace.
vault token capabilities pki/issue/orders-server
vault token capabilities pki/issue/another-role
vault token capabilities pki/roles/orders-server
~~~

Expected: `pki/issue/orders-server` shows `update`, while the other paths lack equivalent permissions. Creating or editing roles belongs to operational identities; the application does not need that permission.

## 5. Designing the test matrix: allowed and rejected cases

The suite must include at least **one positive case** using the same role, issuer, and workload token. If all requests fail because the CA is missing, the token expired, or Vault is unreachable, negative tests become **false positives**.

| ID | Request to `pki/issue/orders-server` | Expectation | Reason |
|---|---|---|---|
| P01 | `common_name=api.apps.example.test`, `ttl=1h` | **Issued** | Subdomain allowed; TTL below cap |
| N01 | `common_name=api.other.example.test` | **Rejected** | Outside `allowed_domains` |
| N02 | `common_name=apps.example.test` | **Rejected** | `allow_bare_domains=false` |
| N03 | `common_name=api.apps.example.test`, `alt_names=admin.other.example.test` | **Rejected** | One out-of-domain SAN fails the entire request |
| N04 | `common_name=*.apps.example.test` | **Rejected** | `allow_wildcard_certificates=false` |
| N05 | `common_name=api.apps.example.test`, `ip_sans=192.0.2.10` | **Rejected** | `allow_ip_sans=false` |
| N06 | `common_name=api.apps.example.test`, `ttl=96h` | **Rejected by TTL constraint** | `max_ttl=72h` |
| N07 | Missing `common_name`, no matching alternate name | **Rejected** | `require_cn=true` |
| N08 | `common_name=localhost` | **Rejected** | Not in domain, `allow_localhost=false` |
| A01 | Same request as P01, but token lacks `pki/issue/orders-server` | **Rejected by ACL** | API authorization, not name rules |

For N06, verify the TTL/error behavior according to your **specific Vault version** and mount/issuer limits; do not rely solely on HTTP status codes. The test aims to prove the role never issues a certificate exceeding `max_ttl`, regardless of issuer-level expiration handling policies.

Across cases N01–N08, keep **the exact same endpoint-authorized token** as P01; vary only the input field under test. Using a different token for a case fails to isolate the rejection cause.

## 6. Vault CLI practice: observing actual outcomes

### 6.1. Valid case to confirm environment readiness

~~~bash
# Prints only the serial number instead of the full private key.
vault write -field=serial_number pki/issue/orders-server \
  common_name="api.apps.example.test" \
  ttl="1h"
~~~

The command should succeed and return a serial number. Automated tests should parse the response in protected memory to verify certificate, serial number, SANs, and validity; **never write `private_key` to logs**.

### 6.2. Out-of-scope domain

~~~bash
vault write -field=serial_number pki/issue/orders-server \
  common_name="api.other.example.test" \
  ttl="1h"
~~~

The request should fail to issue a certificate because the role permits only subdomains of `apps.example.test`. If the command succeeds, treat it as a scope-control bug to investigate: the role may have `allow_any_name` enabled, overly broad globs, wrong templates, or differ from expected config.

### 6.3. Disallowing apex/bare domain

~~~bash
vault write -field=serial_number pki/issue/orders-server \
  common_name="apps.example.test" \
  ttl="1h"
~~~

The request must be rejected because `allow_bare_domains=false`. This case is easily missed when teams check only "allowed domain lists" without checking matching flags.

### 6.4. Valid CN paired with invalid SAN

~~~bash
vault write -field=serial_number pki/issue/orders-server \
  common_name="api.apps.example.test" \
  alt_names="admin.other.example.test" \
  ttl="1h"
~~~

Expect **the entire request to be rejected**. Never accept behavior that merely drops the invalid SAN and returns a valid certificate for the CN; that is not the security behavior being verified.

### 6.5. Wildcard, IP SAN, and TTL

~~~bash
# Wildcard blocked.
vault write -field=serial_number pki/issue/orders-server \
  common_name="*.apps.example.test" ttl="1h"

# IP SAN blocked.
vault write -field=serial_number pki/issue/orders-server \
  common_name="api.apps.example.test" \
  ip_sans="192.0.2.10" ttl="1h"

# Requested TTL exceeds max_ttl=72h.
vault write -field=serial_number pki/issue/orders-server \
  common_name="api.apps.example.test" ttl="96h"
~~~

Each negative command must be verified by the test harness for **a non-zero exit code and a specific reason tied to the role/request**. Seeing only a non-zero exit is insufficient: network outages, sealed Vault, expired tokens, wrong namespaces, or broken issuers also produce non-zero exit codes.

Example in a test shell script checking basic failure:

~~~bash
if vault write -field=serial_number pki/issue/orders-server \
  common_name="api.other.example.test" ttl="1h"; then
  echo "FAIL: role unexpectedly issued for forbidden domain"
  exit 1
else
  echo "Request rejected; inspect response to verify it was a role validation error"
fi
~~~

This shell snippet **is not yet a full assertion**: inspect the response message or audit log as well, and ensure P01 succeeded with the same token immediately beforehand.

## 7. Testing with Spring Vault in a Java application

Spring Vault provides `VaultPkiOperations` with `issueCertificate(roleName, request)` to issue certificates; `VaultTemplate` can also invoke `pki/issue/<role>` directly. To illustrate input parameters and compare each case, the example below sends request maps through `VaultOperations.write`.

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@SpringBootTest
class PkiRoleRejectionIntegrationTest {

    private static final String ISSUE_PATH = "pki/issue/orders-server";

    @Autowired
    private VaultOperations vault; // Bean configured with test workload identity.

    @Test
    void allowedSubdomainIsIssued() {
        VaultResponse response = vault.write(
            ISSUE_PATH,
            Map.of("common_name", "api.apps.example.test",
                   "ttl", "1h")
        );

        assertNotNull(response);
        assertNotNull(response.getData());
        assertNotNull(response.getData().get("certificate"));
        assertNotNull(response.getData().get("serial_number"));
        // Do not print response: it may contain private_key.
    }

    @Test
    void forbiddenDomainIsRejected() {
        // Run baseline with the same token to prevent false positives
        // caused by an unready Vault or invalid credentials.
        allowedSubdomainIsIssued();

        assertThrows(VaultException.class, () ->
            vault.write(
                ISSUE_PATH,
                Map.of("common_name", "api.other.example.test",
                       "ttl", "1h")
            )
        );
    }

    @Test
    void forbiddenSanRejectsWholeRequest() {
        allowedSubdomainIsIssued();

        assertThrows(VaultException.class, () ->
            vault.write(
                ISSUE_PATH,
                Map.of("common_name", "api.apps.example.test",
                       "alt_names", "admin.other.example.test",
                       "ttl", "1h")
            )
        );
    }

    @Test
    void wildcardIsRejected() {
        allowedSubdomainIsIssued();

        assertThrows(VaultException.class, () ->
            vault.write(
                ISSUE_PATH,
                Map.of("common_name", "*.apps.example.test",
                       "ttl", "1h")
            )
        );
    }

    @Test
    void ipSanIsRejected() {
        allowedSubdomainIsIssued();

        assertThrows(VaultException.class, () ->
            vault.write(
                ISSUE_PATH,
                Map.of("common_name", "api.apps.example.test",
                       "ip_sans", "192.0.2.10",
                       "ttl", "1h")
            )
        );
    }
}
~~~

Prerequisites for running the example:

1. `@SpringBootTest` must load a `VaultOperations` bean configured with the test Vault endpoint and workload auth; Java tests should not hardcode static tokens.
2. The PKI mount, issuer, and role are provisioned in advance by fixtures or admin setup; the test uses only `pki/issue/orders-server` permissions.
3. `assertThrows(VaultException.class, ...)` confirms Spring Vault raised an error, yet **does not classify the error**. A production-grade test suite should inspect HTTP status/response metadata from the underlying client or audit logs to confirm the request failed due to **the exact role constraint**, avoiding brittle assertions on English message text that varies across versions.
4. The baseline inside each test intentionally issues a valid certificate to isolate connectivity issues; when optimizing a real suite, this can move to shared setup/health checks to mint fewer certificates.
5. For successfully issued certificates, parse X.509 fields to verify `subjectAltName`, `notBefore`, `notAfter`, `extendedKeyUsage`, issuer, and chain, rather than checking only `response != null`.

In real applications, `vault.write` can be replaced with:

~~~java
import java.time.Duration;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.VaultCertificateRequest;

// vaultOps is injected from application configuration.
VaultPkiOperations pki = vaultOps.opsForPki("pki");

VaultCertificateRequest request = VaultCertificateRequest.builder()
    .commonName("api.apps.example.test")
    .ttl(Duration.ofHours(1))
    .build();

pki.issueCertificate("orders-server", request);
~~~

Both approaches pass through the same Vault ACL and role enforcement. For `signCertificateRequest`, write additional tests supplying **a real CSR**, including CN/SAN inside the CSR, because `pki/sign/<role>` may have separate permissions and data handling from `issue`. Never assume `issue` tests cover `sign`.

## 8. Verifying policy by inspecting successful certificates

Even a successfully issued certificate may fail operational intent if the role or issuer is misconfigured. Parse the X.509 certificate in tests to verify:

- **DNS SAN:** contains `api.apps.example.test` and no out-of-scope names were introduced.
- **Subject:** matching CN if required by the role; remember modern TLS clients verify SANs primarily.
- **Validity:** `NotBefore` / `NotAfter` match expected lifetime within role, mount, and issuer caps; avoid asserting exact seconds due to potential backdating.
- **Extended Key Usage:** matching `server_flag=true` and `client_flag=false`, confirming the cert fits TLS server usage.
- **Issuer and CA chain:** expected issuer and chain validates to the right trust anchor.
- **Serial number:** present for tracking and revoking test certificates.

Most `pki/issue` responses contain a Vault-generated **private key**. Never print the full JSON response to logs or CI reports; manage sensitive key data inside tests and scrub it afterward.

When validating name policies, testing the live endpoint with the exact same token is essential. Running positive tests with an admin token and negative tests with a workload token fails to prove role boundaries.

## 9. Troubleshooting: pinpointing the exact rejection cause

| Symptom | First hypothesis | Meaningful check |
|---|---|---|
| `permission denied`, HTTP 403 | Token lacks `update` on exact issue/sign path; wrong or expired token | `vault token capabilities` using workload token, auth role, namespace, TTL |
| Out-of-scope name rejected | `allowed_domains`, `allow_bare_domains`, `allow_subdomains`, or SAN validation | Re-read role and inspect full CN/SAN payload |
| Valid name still fails | Issuer not ready, CA expired, missing role, wrong mount/namespace | Case P01, `vault read pki/roles/orders-server` as operator, issuer config |
| Only wildcard requests rejected | `allow_wildcard_certificates=false` | Check flag and exact wildcard name requested |
| Only requests with IP SAN rejected | `allow_ip_sans=false` | Inspect `ip_sans` payload and role |
| Long TTL requests fail | Role `max_ttl`, mount/issuer TTL, or CA nearing expiry | Compare requested TTL against role/mount/issuer; inspect response |
| One client passes, another fails | Differing token, Vault namespace, mount, role, or CSR payload | Log non-sensitive method/path and request fields for each call |
| Negative tests "pass" while Vault is offline | Harness checks only exception type or exit code | Require positive baseline success; verify response/error classification |

**Recommended diagnostic workflow:**

1. Identify the exact endpoint Java calls: `pki/issue/orders-server` vs. `pki/sign/orders-server`.
2. Use the exact workload identity and Vault namespace to check endpoint permissions.
3. Read the role configuration using an operational identity and inspect all relevant flags.
4. Run P01 to confirm CA/issuer, mount, and transport can issue a valid certificate.
5. Run one negative case, changing only a single condition while keeping token/role/issuer identical.
6. Distinguish role validation errors from ACL errors using responses/audit logs; confirm no certificate was issued for rejected requests.
7. Inspect actual valid certificates and re-run tests after any role, issuer, or library update.

Do not rely solely on HTTP status as absolute proof: Vault version, proxies, Spring Vault's HTTP client, and failure modes can affect presentation. Evidence should cover inputs, actual role policy, token capabilities, positive baseline output, and the exact reason a request was denied.

## 10. Extending tests: CSRs, templates, and special SANs

The foundational test cases above cover the `issue` flow; production environments are often more complex.

**CSR and `sign`:** if applications generate private keys and submit CSRs, test both subject/SANs inside the CSR and parameters on the sign request. With settings like `use_csr_values`, subject and extension fields follow dedicated rules. Tests should intentionally place disallowed CN/SANs inside CSRs and verify signing fails. Grant `pki/sign/<role>` only when needed; avoid accidentally granting path-based issuer-override endpoints.

**URI SAN and workload identity:** service meshes may use `spiffe://...` in `uri_sans`. When a role sets `allowed_uri_sans`, test both allowed URIs and out-of-scope URIs. URI SANs follow separate rules from `allowed_domains` for DNS/email.

**Other SANs and templates:** if using `allowed_other_sans` or `allowed_domains_template` / `allowed_uri_sans_template`, add cases for principals mismatching templates, different namespaces, or spoofed prefixes. Overly broad `*` globs can accidentally expose an entire namespace, so negative tests should include lookalike names close to valid ones.

**Hostname validation checks:** if configurations disable CN validation checks, re-evaluate every assumption around `allowed_domains`. Any exception to name validation must be tested at the certificate payload level, not merely by inspecting flag names.

**Key length and usage:** `key_type`/`key_bits`, `server_flag`/`client_flag`, and certificate lifetimes are typically governed by operators on the role; workloads must never modify roles to satisfy unusual requests. Verify by parsing the issued certificate rather than assuming from JSON request inputs.

## 11. Notes for CI and integration environments

Genuine negative tests should communicate with an isolated Vault instance (e.g., an integration test environment running Vault dev/test or Testcontainers if supported by the project), because mocking `VaultTemplate` does not prove Vault enforces the role policy. Use dedicated test roles and CAs rather than production issuers.

- **Setup order:** Vault ready → valid PKI mount/issuer → role → ACL/auth role → workload token → positive baseline → negative matrix.
- **Stability:** pin the test Vault version when interpreting errors and configuration options; re-verify when upgrading Vault/Spring Vault.
- **Isolation:** avoid editing roles used by other services during tests. Use dedicated namespaces or mounts when supported.
- **Sensitive data:** never log private keys, tokens, CA private keys, sensitive CSRs, or full responses.
- **Pass criteria:** positive requests issue certificates with expected attributes; each negative request fails **due to the stated constraint**; unauthorized tokens are blocked by ACL.
- **Cleanup:** revoke test certificates when appropriate and remove temporary roles/mounts only in environments authorized for cleanup; never delete shared PKI mounts.
- **Monitoring:** track issuance successes, rejection rates, latency, issuer errors, and token errors; log by request/correlation ID, never private key contents.

A role rejecting an out-of-scope request is an **expected security outcome**, not necessarily an incident. Error-rate monitoring should separate "policy rejections" from "PKI failing on valid requests," especially during library upgrades or workload identity updates.

## 12. Self-check questions

1. A token has `update` on `pki/issue/orders-server`. Why must `common_name=admin.other.example.test` still be rejected?
2. A role has `allowed_domains=apps.example.test` and `allow_subdomains=true`. Why can `apps.example.test` still be rejected?
3. When CN is valid but `alt_names` contains an out-of-scope name, should Vault strip the invalid SAN and issue, or reject the entire request?
4. An integration test using `assertThrows` passes even when Vault is disconnected from the network. Which verification step is missing?
5. Why do `pki/issue/<role>` tests not automatically cover the `pki/sign/<role>` CSR signing path?

## 13. Summary

To test **role conditions disallowing certificate issuance** in Vault PKI, build a matrix covering both **allowed cases** and **forbidden cases** for domains, apex domains, out-of-scope SANs, wildcards, IP SANs, required CNs, and TTLs. Each negative test must use the same endpoint-authorized token as the positive test to isolate role validation errors from ACL, token, issuer, or transport errors.

In Spring Vault, `VaultPkiOperations` and `VaultTemplate` only dispatch requests; **Vault enforces role constraints**. A test suite proves its value when valid requests yield certificates with accurate attributes and violating requests are rejected by the exact guard under test. When testing CSRs, URI SANs, or role templates, expand test cases to match real configurations.

### References

- [HashiCorp Vault — PKI secrets engine HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/pki)
- [HashiCorp Vault — Build your own certificate authority](https://developer.hashicorp.com/vault/tutorials/pki/pki-engine)
- [Spring Vault — Vault secrets engines, PKI section](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — `VaultPkiOperations` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html)
