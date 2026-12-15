# TLS, Certificates, and Trusted Directory Sources

When Keycloak uses LDAP or Active Directory as a user source, the connection to the directory becomes part of the authentication path. Bind account info, profile queries, group attributes, and data used for password verification can traverse this connection. Therefore, a user accessing the login page over HTTPS is not enough to protect the entire login flow.

This lesson focuses on establishing trust between Keycloak and the directory source in user federation: choosing the TLS mode, verifying server certificates, managing CAs, scoping the directory source, and operating when certificates change or connections fail. The principles apply to Keycloak deployments independently of the technology behind downstream applications.

## 1. Distinguishing Trust Boundaries

A system can have multiple independent TLS connections:

```mermaid
flowchart LR
    U[Browser] -->|HTTPS| P[Ingress or Reverse Proxy]
    P -->|Protected Internal Connection| K[Keycloak]
    K -->|LDAPS or LDAP with StartTLS| D[LDAP / Active Directory]
    K -->|Separate Connection| DB[(Database)]
```

The certificate on Keycloak's login page does not automatically protect the connection from Keycloak to LDAP. Configuring HTTPS at the ingress also does not make Keycloak automatically trust Active Directory's CA.

Four distinct questions must be answered:

1. **Right server?** Is the certificate valid and matching the hostname Keycloak connects to?
2. **Transport protected?** Is TLS established before any secrets are transmitted?
3. **Who is allowed to read the directory?** What least-privilege permissions does the bind account hold?
4. **Which data is used to grant permissions?** Which branches, users, groups, and attributes are allowed into the realm?

TLS primarily addresses the first two questions. Successful TLS does not prove that every group in the directory should become an administrative role in Keycloak or an application.

## 2. LDAPS and LDAP with StartTLS

There are two common ways to protect LDAP connections with TLS.

| Connection Method | Progression | Common Port | Security Conditions |
|---|---|---|---|
| LDAPS | TLS handshake immediately upon opening connection, before LDAP exchange | 636 | Valid certificate, hostname check, and trust chain |
| LDAP with StartTLS | Open LDAP connection, request upgrade to TLS before secret-bearing operations | 389 | StartTLS must strictly succeed before bind; failure must close connection |
| Plain LDAP | LDAP exchange with no protocol-layer TLS | 389 | Unsuitable for password-bearing simple bind over unprotected networks |

These ports are conventions, not proof that TLS is active. A service on port 636 can still be misconfigured; an `ldap://` connection can be securely upgraded with StartTLS if both server and client implement it properly.

With Keycloak, the choice must align across the LDAP provider URL, the StartTLS option if supported by the deployed version, and the directory server's policy. Do not enable StartTLS on a connection already using LDAPS as an extra "security boost."

### 2.1. Why Automatic Downgrade Must Be Forbidden

Suppose the system tries StartTLS, receives an error, and then continues with simple bind over the initial LDAP connection. In that scenario, the bind account or user passwords can be exposed even though the administrator believes TLS is enabled.

The desired behavior is:

```text
LDAP connection
  → Request StartTLS
  → Verify certificate and establish TLS
  → Only then bind and query

If TLS upgrade or verification fails
  → Close connection
  → Report operational error
```

Do not add a plain LDAP URL as a fallback for a failing LDAPS URL. When multiple endpoints are needed, every endpoint must satisfy the same protection policy.

## 3. What Must the Server Certificate Prove?

A digitally signed certificate does not automatically become a trusted certificate. The client must evaluate multiple conditions simultaneously.

### 3.1. Certificate Chain Leading to a Trusted CA

A typical chain looks like:

```text
Root CA trusted by Keycloak
  └─ Intermediate CA authorized to issue certificates
      └─ Server certificate ldap.corp.example
```

The server typically sends its own certificate and the required intermediate certificates. Root CAs are installed in the client's trust store; a server cannot make a client trust a new CA merely by sending that CA during the handshake.

When a chain is incomplete, some tools on an admin workstation may still validate successfully due to cached intermediate certificates. A freshly started Keycloak container may lack that intermediate and fail. Therefore, test from the actual runtime environment and ensure the server presents the proper chain.

### 3.2. Endpoint Name Matches Identity in the Certificate

If the LDAP provider connects to:

```text
ldaps://ldap.corp.example:636
```

the certificate must contain a matching identity, typically the DNS name `ldap.corp.example` in the Subject Alternative Name, abbreviated SAN.

A certificate valid for `dc01.corp.example` is not guaranteed valid for the alias `ldap.corp.example`. If connecting by IP address, an appropriate IP identity is needed in the SAN; do not assume a DNS SAN for a hostname will match an IP address.

Do not build new designs relying on a client's willingness to accept legacy Common Name matching. Use explicit SANs and verify the hostname-checking behavior of the specific Keycloak version deployed. A passing check with an external tool does not prove Keycloak's client enforces hostname verification under the same policy.

### 3.3. Appropriate Validity Period and Usage Purpose

Verify that:

- The current time falls within the certificate's validity window; system clocks are synchronized.
- The server certificate is valid for TLS server authentication per PKI policy, including Key Usage and Extended Key Usage constraints when used.
- The chain adheres to CA constraints and algorithms permitted by the environment.
- Negotiated TLS versions and cipher suites meet security policy.

Having a certificate revocation mechanism does not mean the client is actually checking revocation. If the organization requires CRL or OCSP, verify support, configuration, and runtime reachability; also test cases where revocation check sources are unavailable. Do not treat validity-period checks as revocation checks.

## 4. Establishing a Trusted CA Set for Keycloak

The trusted CA set, commonly called a truststore or trust bundle, defines which certificate authorities Keycloak accepts within that configuration scope.

Option names, file formats, and scope of the truststore mechanism may vary across Keycloak versions. During deployment, consult the documentation for the exact version to determine which configuration the LDAP provider actually uses. Do not assume installing a CA into the operating system or browser automatically makes Keycloak's LDAP connections trust that CA.

### 4.1. Selecting CAs by Required Scope

A sound configuration typically starts from the internal CA approved by the organization to issue certificates for the directory.

Do not blindly pull certificates directly from servers into the trust store without verifying their origin. If an attacker swaps the endpoint and presents an arbitrary certificate, downloading and trusting it immediately turns the first connection into accepting the attacker.

A CA onboarding process should include:

1. Obtain the CA through approved PKI governance channels or vetted configurations.
2. Verify the fingerprint using an out-of-band source independent of the endpoint being tested.
3. Confirm that the CA has an appropriate issuance scope for the directory system.
4. Place the CA into version-controlled deployment configuration with an accountable owner.
5. Verify from the actual Keycloak instances that will serve logins.

### 4.2. Trusting a CA vs. Trusting a Single Server Certificate

| Choice | Benefit | Trade-off |
|---|---|---|
| Trust an approved CA | Server can renew certificates without changing client config every time | Requires tight governance of the CA and usage scope; other certs issued by that CA can also be accepted if identity checks pass |
| Directly trust a single server certificate | Narrower scope in some client-supported models | Renewals or key changes easily break connections; requires coordinated rotation workflow |

Directly trusting a server certificate does not equate to implementing certificate pinning with identical semantics across every client. Check the exact mechanism rather than just naming the approach.

In most systems with well-governed internal PKI, trusting the appropriate CA and enforcing hostname verification is easier to operate. In multi-realm environments sharing a cluster, understand whether the truststore is shared across other outbound connections. Adding a CA can expand trust scope beyond a single LDAP provider.

### 4.3. Separating Public CAs from Secrets

CA certificates and server certificates are cryptographically public data; their integrity and provenance must still be protected. Server private keys, client private keys when using mTLS, and bind passwords are secrets.

In deployment configuration:

- Provide CA bundles to Keycloak via appropriate config management with restricted edit permissions.
- Provide bind passwords via secret management; do not write them into example configs committed to code repositories.
- If mTLS is used, manage client private keys as secrets and expose them only to workloads that require them.
- Check file read permissions, mount paths, and reload mechanisms on each instance.

Do not copy the LDAP server's private key to Keycloak to "make the certificate trusted." Server certificate verification requires only public information and the appropriate trusted CA set.

## 5. A Trusted Directory Source Is More Than Just a URL

An LDAP server with valid TLS can still hold data unsuitable for importing into a realm. Trust scope must encompass the endpoint, search branches, read permissions, and attribute mappings.

Example of a read-only employee realm:

```text
Endpoint:   ldaps://ldap.corp.example:636
Users DN:   ou=employees,dc=corp,dc=example
Groups DN:  ou=application-groups,dc=corp,dc=example
Bind DN:    cn=keycloak-reader,ou=service-accounts,dc=corp,dc=example
```

These values illustrate LDAP structure; actual account names and attributes depend on directory type and schema in use.

### 5.1. Limiting Bind Account Permissions

The bind account should have only enough permissions to search and read the attributes needed for federation. Do not use a domain admin account just to bypass access errors.

If the business requirement is read-only, design the provider to avoid write-back and verify that directory ACLs also forbid writes. Keycloak settings and directory ACLs are two separate layers; turning off a UI toggle does not replace restricting permissions at the data source.

When updating passwords or attributes from Keycloak is required, grant exact permissions for the intended branch and operations, and re-evaluate audit workflows. TLS protects write operations in transit, but does not restrict write permissions.

### 5.2. Controlling Referrals and Secondary Endpoints

Directories can return referrals directing clients to other servers. If a client follows referrals, the actual query path can extend beyond the initial endpoint.

Explicitly determine:

- Whether following referrals is allowed and how the LDAP provider handles them.
- Whether target servers are on the approved list and have valid TLS.
- Whether the client forwards or reuses credentials on subsequent connections.
- Whether network policies restrict outbound connections strictly to required directory servers.

Do not enable referral following just to silence an error message without understanding the destination. By the same principle, all fallback URLs or LDAP nodes behind a load balancer must be brought into the testing scope.

### 5.3. Controlling Authorization Sources

Anyone able to modify LDAP groups or attributes can influence application permissions if mappers turn that data into Keycloak groups or roles.

For instance, mapping every group starting with `admin-` to an admin role creates risk if an ordinary OU manager is permitted to create new groups inside the search scope. A completely valid TLS certificate will not prevent this improper privilege grant.

Restrict Groups DN, search filters, and mappers to actual needs. Realm admin rights, sensitive clients, and federation settings require separate policies; do not grant them merely because a user appears in a connected directory.

## 6. Verifiable Configuration Workflow

### Step 1: Define the Connection Contract

Document the FQDN, port, TLS mode, responsible issuing CA, DN scope, and operational owner. Decide upfront on TLS failure behavior, connection timeouts, and requirements for fallback endpoints.

If using a load balancer, determine where TLS terminates:

- With TLS passthrough, Keycloak receives the LDAP backend's certificate; every backend must present an identity matching the endpoint name used by the client.
- With TLS termination, Keycloak verifies the load balancer's certificate; the connection from the load balancer to LDAP requires its own protection and verification policy.

### Step 2: Prepare the CA and Server Certificates

Check SANs, validity period, intermediate chains, and private key permissions on the LDAP side. Install the approved CA into the trust mechanism Keycloak actually uses.

Do not change the URL to an IP address or disable hostname verification to work around a SAN error. Fix the certificate or endpoint name to stay consistent with the identity design.

### Step 3: Verify the TLS Path from the Runtime Environment

The following commands are diagnostic examples using OpenSSL. Run them in a test environment matching Keycloak workload network paths and CAs. `/etc/pki/corp-directory-ca.pem` is an illustrative path; replace it with the approved CA file in your environment.

Test LDAPS:

```bash
openssl s_client \
  -connect ldap.corp.example:636 \
  -servername ldap.corp.example \
  -verify_hostname ldap.corp.example \
  -verify_return_error \
  -CAfile /etc/pki/corp-directory-ca.pem \
  -showcerts </dev/null
```

Test LDAP with StartTLS:

```bash
openssl s_client \
  -connect ldap.corp.example:389 \
  -starttls ldap \
  -servername ldap.corp.example \
  -verify_hostname ldap.corp.example \
  -verify_return_error \
  -CAfile /etc/pki/corp-directory-ca.pem </dev/null
```

`-servername` sends the name used for SNI; it does not replace `-verify_hostname`. `-verify_return_error` makes the check fail explicitly when certificate verification fails. Inspect both the verification result and exit code; do not conclude success merely because a certificate was printed to the screen.

OpenSSL uses its own configuration. This check separates network, chain, and hostname errors, but does not prove the truststore configuration inside Keycloak itself is correct.

### Step 4: Verify Bind and Query Scope

After TLS succeeds, use an LDAP tool with mandatory certificate verification to test the bind account and search DN. Avoid passing passwords in command-line arguments, as they can appear in shell history or process lists.

Example with OpenLDAP tools where `-W` prompts interactively for the password:

```bash
LDAPTLS_CACERT=/etc/pki/corp-directory-ca.pem \
LDAPTLS_REQCERT=demand \
ldapsearch -x \
  -H ldaps://ldap.corp.example:636 \
  -D 'cn=keycloak-reader,ou=service-accounts,dc=corp,dc=example' \
  -W \
  -b 'ou=employees,dc=corp,dc=example' \
  -s base '(objectClass=*)' dn
```

This is a search restricted to the base DN; it does not yet confirm that users and groups beneath it are readable. Follow up with small, filtered, bounded queries; avoid dumping an entire directory just to diagnose a connection.

When testing with `ldapsearch` over an `ldap://` URL, use the tool's mandatory StartTLS flag, such as `-ZZ` in OpenLDAP. A mode that only attempts an upgrade and continues upon failure does not prove fail-closed requirements.

### Step 5: Verify Using Keycloak Itself

Configure the LDAP provider in the realm with the defined endpoint, TLS mode, DN, credentials, and trust policy. Use the connection and authentication test features provided by the deployed version, then run a controlled login with a test account.

Distinguish between:

- TLS connection succeeding.
- Service account bind succeeding.
- User found matching the filter and DN.
- User credential verification succeeding.
- Expected groups and roles received.

Each step verifies a different layer. A successful test-connection button does not replace the full login and authorization scenario.

## 7. Test Cases That Must Fail

A trust configuration is only meaningful if it accurately rejects invalid targets. Perform negative tests in a test environment or against a controlled test endpoint.

| Scenario | Expected Result |
|---|---|
| Certificate issued by a CA not in the trust bundle | Connection rejected prior to secret-bearing operations |
| Valid certificate whose SAN does not match endpoint | Connection rejected due to invalid server identity |
| Expired or not-yet-valid certificate | Connection rejected with appropriate diagnostic info |
| StartTLS rejected | Connection closed; does not continue simple bind over plain LDAP |
| Bind account wrong password | TLS may succeed, but bind fails |
| Bind account lacks read rights on required branch | Query or federation flow fails per actual permissions |
| One backend has a bad certificate chain | Error detected on that backend, not just tested once via VIP |
| Group outside approved scope | Not mapped to roles/permissions in the realm or applications |

Do not alter certificates or swap CAs directly on production systems serving users just to run negative tests. Use test configurations and test accounts to clearly observe rejection behavior.

## 8. Operating in a High-Availability Keycloak Cluster

### 8.1. Uniform Trust Across Every Instance

If only one pod or node has the new CA, the system may succeed on some logins and fail on others depending on which instance handles the request. The same occurs when one LDAP backend has not yet renewed its certificate.

Manage the exact same CA bundle version and configuration cluster-wide. Check network paths, DNS, file mounts, and truststore reload behavior of the deployment; do not assume editing a file causes every process to pick up the new content immediately.

Checks must cover both distribution dimensions:

```text
Every Keycloak instance
        ×
Every selectable LDAP endpoint or backend
```

You do not need to continuously perform real logins with user passwords for monitoring. Combine TLS checks, queries using a low-privilege monitoring account, and synthetic login checks at an appropriate cadence.

### 8.2. Renewing Certificates Under the Same CA

When the CA is unchanged and the hostname stays accurate, renewing server certificates usually does not require changing client CA bundles. Still, verify intermediate chains, keys, SANs, and rollout across all backends.

Already-open LDAP connections may persist in a pool. A successful login over an old connection does not prove new connections can complete handshakes with the replaced certificate. Post-renewal verification must establish fresh TLS connections in a controlled manner.

### 8.3. Phased CA Rotation

A common sequence for planned CA transitions:

1. Distribute a trust bundle containing both the old and new CAs to every Keycloak instance.
2. Confirm the new configuration is loaded and existing connections continue operating.
3. Deploy server certificates issued by the new CA across LDAP backends.
4. Test new connections and login flows across each connection path.
5. Once no backends depend on the old CA and the approved transition period ends, remove the old CA from the trust bundle.

If the old CA is compromised, do not mechanically apply a prolonged dual-trust overlap window. Handle it as a PKI incident, shrinking acceptance of the old CA per incident response decisions and assessing login impact.

### 8.4. Do Not Treat Caching as a Replacement for TLS

When LDAP disconnects, login behavior depends on federation settings, user import, caches, credential storage, and configured flows. Never claim that every previously signed-in user will keep logging in; nor claim that an LDAP outage automatically invalidates all existing sessions.

Existing SSO sessions and issued tokens have their own lifecycles. A TLS failure on the LDAP path does not automatically revoke them. If an incident involves a compromised identity source, also evaluate revoking sessions, tokens, and rotating credentials according to the impact scope.

## 9. Layer-by-Layer Fault Diagnosis

| Symptom | Layer to Check First | Remediation Direction |
|---|---|---|
| Timeout or connection refused | DNS, routing, firewall, port, and listener | Test from the Keycloak workload's network |
| Unknown CA or unable to build chain | Trust bundle and server-side chain | Verify authentic CA source, complete intermediates, and loaded config |
| Hostname mismatch | URL, SAN, and backend identity | Align used FQDN with issued SAN |
| Certificate expired or not yet valid | Validity dates and clocks | Check NTP, renew, and deploy consistently |
| TLS handshake failure | Protocol, cipher suites, mTLS, and server policy | Align both sides; do not downgrade just to connect |
| Invalid credentials after TLS succeeds | Bind DN, password, account status | Check credentials and account lockout policies |
| Bind succeeds but users not found | Base DN, filter, scope, and ACLs | Test a small query within the exact scope |
| Failures appear on only a fraction of logins | Configuration differences across nodes or backends | Compare CAs, certificates, DNS, and paths per node |

Diagnostic logs must contain enough detail to distinguish layers without logging passwords, private keys, or full directory dumps. Only raise debug logging levels for controlled windows and evaluate what data might be captured.

mTLS, if required and supported by deployed components, adds client authentication at the TLS layer. It does not automatically replace LDAP bind, directory ACLs, or user authorization checks. Determine whether the server maps client certificate identity to an LDAP authentication mechanism or still requires a separate bind.

## 10. Real-World Scenario

An organization placed Keycloak behind an HTTPS ingress and connected Active Directory via `ldaps://directory.corp.example:636`. On an admin workstation, OpenSSL completed the handshake, yet half the logins through Keycloak failed.

Investigation uncovered two independent issues:

- The internal CA was mounted into only one of the two Keycloak instances.
- The load balancer routed to two directory servers, one of which omitted the intermediate certificate in the chain sent to clients.

The fix was to distribute a uniform CA configuration to every instance, repair the certificate chain on the backend, and test fresh connections across every path combination. Neither certificate verification was disabled nor plain LDAP adopted to make the errors disappear.

Later, the operations team discovered Groups DN pointed to the entire directory tree. They narrowed it to the application's group branch and reviewed mappers. That was a permissions and data-source decision—not something TLS could solve on its behalf.

## 11. Completion Criteria

A protected federation configuration requires evidence for the following conditions:

- The LDAP endpoint and all fallback paths belong to the approved scope.
- TLS is established prior to transmitting secrets; StartTLS failures do not fall back to plain LDAP.
- Keycloak verifies CA, chain, validity, and server identity per confirmed policy.
- Bind account, search DNs, and mappers restrict data and permissions entering the realm.
- Every Keycloak instance uses a consistent trust configuration and is tested against every relevant backend.
- Certificate expiration monitoring, renewal or CA rotation runbooks, and post-change fresh connection tests are in place.
- Scenarios rejecting invalid certificates have been verified in a controlled environment.

The outcome to achieve is an explainable and verifiable authentication path: Keycloak knows which directory source it is talking to, protects data in transit, and uses only data within granted permissions.