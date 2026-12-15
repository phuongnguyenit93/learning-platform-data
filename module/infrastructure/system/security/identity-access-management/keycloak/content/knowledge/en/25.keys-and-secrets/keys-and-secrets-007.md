# SMTP, LDAP, and Identity Provider Secrets

## Objectives and Scope

Keycloak needs to communicate with external systems to send emails, look up users in directories, and broker logins to external identity providers. Those connections typically use credentials belonging to the Keycloak system itself. If managed poorly, a leaked SMTP or LDAP password can expand an incident from login into corporate email and identity data.

In the **Keys and Secrets** chapter, this lesson helps you:

- Accurately identify SMTP, LDAP, and identity provider secrets, along with the scope of permissions each secret grants to Keycloak.
- Separate secret values from configurations that may enter Git, realm exports, and deployment workflows.
- Use Vault references in fields supported by Keycloak, protecting the secret delivery path to each node.
- Rotate, revoke, and verify secrets without mistaking old-session success for new-credential success.

Examples use a `learning` realm, an SMTP connection emailing learners, an enterprise LDAP directory, and an external OIDC IdP. The content applies to general security infrastructure, independent of programming languages and application frameworks. Usernames, domains, paths, and secret versions in this article are illustrative data.

## 1. Three Connections, Three Different Permission Sets

### 1.1. Keycloak Is Not Only a Token Issuer

When acting as an identity server, Keycloak issues tokens to applications. When connecting outbound, Keycloak acts as a **service consumer** and must prove its identity to the target system.

```mermaid
flowchart LR
    S[Secret management store] -->|Supply right secret to workload| K[Keycloak]
    K -->|Mail-sending account or credential| M[SMTP]
    K -->|Bind DN and bind credential| L[LDAP]
    K -->|Client ID and client secret| I[External OIDC IdP]
    I -->|Protocol authentication result| K
    K -->|Realm sessions and tokens| A[Application]
```

Do not share a single password across all three connections. Each target system needs a dedicated technical identity, appropriate permission scope, and an independent revocation schedule.

| Connection | Common identity | Common secret | Permissions to restrict |
|---|---|---|---|
| Password-authenticated SMTP | Mail-sending account or SMTP username | Service password, app password, or SMTP credential | Send from permitted addresses; limit recipients/rates if supported by service |
| Token-based SMTP | OAuth client accepted by mail server | Client credential to fetch tokens, plus short-lived runtime access tokens | Mail-sending rights for the exact account or application scope needed |
| LDAP simple bind | Bind DN of technical account | Bind credential | Read/search required attributes and directory branches; grant write only when required |
| External OIDC IdP | Client registered at external IdP for Keycloak | Client secret when using shared-secret auth method | Dedicated solely to integration, defined redirect URIs, and scopes |

A username, Bind DN, or client ID is usually a configuration identifier without secret sensitivity equal to a password. Even so, they remain infrastructure data to manage carefully, avoiding unnecessary public disclosure alongside network and account details.

### 1.2. Easily Confused Secrets

**LDAP bind password differs from LDAP user passwords.** The bind account lets Keycloak execute authorized operations in the directory. Changing the bind password is not changing all employees' passwords.

**External IdP client secret differs from client secrets of apps registered inside Keycloak.** In OIDC brokering, Keycloak is a client at the external IdP server. The secret must match the registration on that external server. Changing an application client's secret inside Keycloak does not update the outbound connection to the external IdP.

**Public certificates are not shared secrets.** For SAML or signature-based authentication methods, private keys and trusted certificate sets must be managed per their mechanisms. Do not enter an OIDC client secret into a SAML integration merely because both sides are called identity providers.

**Realm signing keys differ from outbound connection credentials.** Changing the SMTP password does not rotate access token signing keys. Changing an external IdP client secret also does not automatically invalidate tokens Keycloak already issued to applications.

## 2. Where Can Secrets Leak?

A masked field showing dots in the Admin Console only reduces on-screen visibility. It does not prove the value is encrypted across all storage locations, does not prove every API masks identically, and does not stop someone with execution access inside the process from reading the secret at use time.

Exposure points to examine in a threat model:

| Exposure point | Leak scenario | Required control |
|---|---|---|
| Git and config files | Committing passwords, even if deleted in a later commit | Store references only; detect secrets and revoke exposed values |
| Admin API, realm exports, admin tools | Saving responses, request bodies, or exports into shared folders | Restrict permissions; treat output as sensitive until verified |
| CI/CD | Printing variables, running shell tracing, saving full deployment artifacts | Inject secrets via managed mechanisms, mask logs, restrict artifact readers |
| Containers or hosts | Baking secrets into images, overly broad file permissions, over-shared mounts | Grant least privilege to workloads and narrow delivery paths |
| Logs and tracing | Logging bind passwords, Authorization headers, tokens, or URLs with credentials | Log error codes and required metadata; scrub data before shipping to log systems |
| Backups and diagnostic memory | Database backups, snapshots, crash dumps holding sensitive data | Encryption, access control, retention limits, and proper destruction procedures |
| Configured target endpoints | Changing SMTP host or token endpoint to an attacker-controlled server | Protect config-modification permissions, control egress, verify endpoints and TLS |

In particular, permission to **change where Keycloak sends credentials** is a sensitive privilege. An attacker-controlled endpoint can hold a valid TLS certificate. TLS does not verify that a server is an organization-approved recipient for credentials.

General principles for secret lifecycles, authorization, auditing, and distribution are covered in the [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html). The sections below apply them to three specific Keycloak flows.

## 3. Separating Configuration from Secret Values

### 3.1. Two Planes to Manage

You can separate into:

- **Integration configuration:** realm, provider alias, hostname, port, Bind DN, client ID, TLS, scopes, and secret reference names.
- **Secret values:** actual passwords or client secrets, versions, expiration timestamps, access rights, and revocation status.

Example deployment record allowed inside an internal config repository:

```yaml
# Describes deployment intent, not Keycloak's realm import schema.
realm: learning
connections:
  smtp:
    host: smtp.example.org
    username: keycloak-learning
    secretRef: learning/smtp-password
  ldap:
    bindDn: cn=keycloak-reader,ou=service,dc=example,dc=org
    secretRef: learning/ldap-bind-password
  externalOidc:
    alias: corporate-idp
    clientId: keycloak-learning-broker
    secretRef: learning/corporate-idp-secret
```

`secretRef` in this example is a reference name in deployment tooling, not a standard field Keycloak automatically understands across configs. Pipelines or Vault mechanisms must map it to a supported consumption method.

A secret management record can store the following metadata without storing the value:

| Attribute | Example |
|---|---|
| Purpose | LDAP bind for realm learning |
| Owner | Identity management team |
| Target system | ldap.example.org |
| Account or client | keycloak-reader |
| Vault reference | learning/ldap-bind-password |
| Active version | v12 |
| Expiration / next rotation | Per policy and target system expiration |
| Consumers | Production Keycloak nodes |
| Verification method | Open new bind connection and test valid query |
| Revocation method | Change password or disable account in LDAP |

Do not use a raw hash of a short password as a publicly displayed version identifier: it can aid offline guessing. Use an opaque version identifier supplied by the secret manager.

### 3.2. Putting Secrets in a Vault Does Not Solve Everything Automatically

A secret manager centralizes authorization, versioning, and auditing. The path from the store to Keycloak must still be protected:

```text
Secret store -> distributor/agent/volume -> file or provider -> Keycloak -> target system
```

At every hop, know:

1. Who can read the value?
2. Where is the value written to disk or logs?
3. How long do updates take and are they atomic?
4. Which nodes still hold an old version?
5. When the store is temporarily unavailable, what is the behavior?

The workload identity used to retrieve secrets is also part of the trust chain. If it can read the entire production store, separating three passwords no longer bounds access scope if the workload is compromised.

## 4. Vault References in Keycloak

### 4.1. Use Only in Supported Fields

Keycloak supports Vault usage for the relevant fields in this article, including SMTP password, LDAP Bind Credential, and OIDC IdP Client Secret. Reference syntax takes the form:

```text
${vault.<secret-name>}
```

Example values entered into corresponding fields of realm `learning`:

| Configuration field | Illustrative reference value |
|---|---|
| SMTP Password | `${vault.smtpPassword}` |
| LDAP Bind Credential | `${vault.ldapBindPassword}` |
| OIDC IdP Client Secret | `${vault.corporateIdpSecret}` |

Do not generalize that every field containing `password` or `secret` automatically resolves this expression. Field capability, providers, resolvers, and Vault enablement options must be verified against the deployed version. See [Keycloak: Using a vault](https://www.keycloak.org/server/vault).

The expression above is a literal configuration value. If passed through shells, template engines, or variable interpolation tools, ensure those tools do not substitute `${vault...}` before Keycloak receives it.

### 4.2. Example with File-Based Vault

File-based vault lets Keycloak read values from files inside a configured directory. It fits when infrastructure already delivers secrets as files. These are still files containing secret plaintext, not automatically encrypted simply because the directory is named `vault`.

With the default resolver combining realm and key name, an illustrative filename is:

```text
Realm:       learning
Reference:   ${vault.ldapBindPassword}
File:        learning_ldapBindPassword
Content:     actual bind credential value, supplied only via secret channel
```

Realm names and key names containing underscores must follow resolver escaping rules. For instance, `sso_realm` and `ldap_credential` correspond to filename `sso__realm_ldap__credential` when using `REALM_UNDERSCORE_KEY`. Do not invent ad-hoc concatenation rules and tweak references randomly when files are not found. These rules are documented in [Keycloak Vault documentation](https://www.keycloak.org/server/vault).

When operating with files, design for:

- Files readable only by authorized workloads and distribution components; workloads need no write access to source stores.
- Data excluded from images, source directories, build logs, and general diagnostic bundles.
- Consistent mount paths and file permissions across all nodes; never open world-read permissions to work around temporary errors.
- Atomic updates preserving value integrity; avoid processes reading mid-write.
- Checking how file-creation tooling handles trailing newlines, encoding, and special characters. Do not assume every provider trims whitespace.

Per-realm naming helps map secrets, not establish OS isolation boundaries. If one process can read an entire mount directory across multiple realms, a flaw in that process can expose those values. Evaluate tenant isolation at the workload and store-permission levels alongside naming conventions.

### 4.3. When Using Kubernetes or Similar Distribution Systems

Kubernetes Secrets deliver sensitive config, yet base64 is not encryption. Configure encryption at rest, RBAC, and Pod creation permissions restricting who can mount Secrets. Secrets injected as environment variables do not update automatically inside running processes; volumes have their own update behavior and `subPath` mounts do not receive automatic updates. See [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Even when files change, you must verify which value Keycloak and its connections are actually using. Do not equate these three milestones:

```text
New value is in the store
    != new value has reached every node
    != all new connections authenticate with the new value
```

If your version or provider requires a restart to take effect under the active deployment method, include controlled restarts in the plan. Never claim hot reload merely because the platform updated volume contents.

## 5. SMTP: Protecting Email-Sending Privileges

### 5.1. Choose Accounts Fit for Purpose

Emails from Keycloak can handle address verification and account recovery. Losing email-sending capability can block user registration or password resets; leaking credentials can allow sending spoofed mail within the account's allowed scope.

Create dedicated accounts or credentials per Keycloak deployment and environment. Never use an administrator's personal mailbox, mail admin account, or the same credential across staging and production.

Under **Realm settings → Email**, current versions provide server and authentication settings. When using password authentication, Password is the secret to manage. When deployments support token-based authentication, manage the client credential fetching tokens, URLs, and scopes matching the mail service. Mail provider capabilities must be verified independently; do not infer support solely from a UI option existing. Refer to the [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

Examples below use **password-authenticated SMTP** to illustrate rotation steps. When using tokens, swap credential issuance to the corresponding OAuth provider and test acquiring a fresh token rather than merely sending with a cached access token.

### 5.2. TLS and Passwords Protect Two Different Layers

Configure TLS according to the target service: implicit TLS on connect or STARTTLS. Verify hostname and certificate trust chain; never disable verification to bypass errors. Do not enable every TLS option simultaneously thinking more flags equal more security.

The right password gives no protection if sent to a rogue server you configured as trusted. Conversely, proper TLS does not fix overly broad sending permissions on an SMTP account.

Never embed username/password in URLs or test commands where they persist in shell history. For diagnostic tools, use interactive prompts or protected secret inputs, and disable logging of authentication data.

### 5.3. SMTP Checks Must Verify Actual Delivery

After updating the secret:

1. Open a new SMTP session from the node under test.
2. Verify connection and authentication succeed with the new credential version.
3. Send a test email to a controlled test mailbox.
4. Confirm the mail service accepted it and the message arrived properly, not just that saving config succeeded.
5. Run a representative realm email flow with a test account under reasonable rate limits.

Do not send real recovery links or verification codes to operators' addresses for observational convenience. Use test accounts and controlled test mailboxes.

If SMTP supports multiple active credentials simultaneously, create the new credential first, switch Keycloak, verify, and then revoke the old credential. If unsupported, schedule a coordinated window to change at the mail server and update every node within an accepted interruption window.

## 6. LDAP: Restricting Bind Account Permissions

### 6.1. Grant Permissions Based on Federation Needs

For reading and searching users, the bind account should only read required branches and attributes. Never grant domain admin rights or full-directory write access merely to make connection tests pass easily.

If actual requirements include writing attributes or updating passwords, grant permissions strictly for those operations, test separately, and document why. Edit mode settings in Keycloak do not replace ACLs in LDAP. An account with broad write rights can still be abused outside Keycloak if its credential leaks.

Under **User federation → LDAP provider**, Bind DN identifies the account and Bind Credential holds its secret. LDAP connections over TLS require configuring certificate trust on the Keycloak server side. Configuring federation and TLS is described in the [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

Do not treat simple bind over unprotected connections as acceptable merely because LDAP sits on an internal network. With LDAPS or STARTTLS, test certificate errors, hostname mismatches, and failure to establish transport protection per policy.

### 6.2. Test Connection Differs from Test Authentication

TCP connectivity to LDAP may succeed while bind fails due to a wrong password. Bind may succeed while user lookup fails due to ACLs or wrong base DN. Therefore, separate results:

| Check | What does it prove? | What does it not prove? |
|---|---|---|
| DNS/TCP/TLS | Server reachable, connection established, transport trusted | Bind credential is valid |
| New bind with service account | Credential accepted by LDAP at that endpoint | Sufficient search or write permissions |
| Query test user | Base DN, filter, and read rights work for test case | All directory branches work |
| Login with test user | Necessary federation flow works | All nodes use the new credential |
| Controlled-scope sync | Sync tasks still run | No errors in untested groups |

Use the provider's test connection/authentication buttons if supported by your version, yet still test a representative business action. Users with active SSO sessions or cached data can continue working even while the new bind credential is broken, so seeing them open application pages is not evidence.

### 6.3. Watch Out for Connection Pools and Directory Replicas

A connection bound before a password change may stay open depending on server and pool behavior. Testing only on stale connections can miss that every new connection fails.

Verification plans must force new connections, refresh pools or perform controlled restarts as needed, and test across nodes. With multiple LDAP servers, account for credential replication lag and failover endpoint selection. A credential valid on server A is not yet proven valid on server B.

If the directory permits only one active password for the current account, one transition pattern is using a second technical bind account with equivalent approved permissions when policy permits. Both **Bind DN and Bind Credential** must be updated as a matching pair. Never create a second account with higher privileges to shortcut ACL checks.

## 7. External IdP: Rotating Broker Client Secrets

### 7.1. Identify Secret Ownership

In OIDC integration:

```text
User -> Keycloak -> External IdP
                      -> returns result to Keycloak callback
Keycloak -> IdP token endpoint, using configured client authentication
Keycloak -> creates or continues realm session per broker policy
```

Client ID and secret belong to Keycloak's registration at the external IdP. The external IdP owner issues or revokes credentials; Keycloak is the consumer. Assign responsibilities clearly across both parties before rotation, avoiding one side updating UI values while the other has not generated the matching credential.

For secret-based client authentication, place the Vault reference in the OIDC provider's **Client Secret** field. For key/signature-based methods, follow corresponding key management workflows; do not assume changing Client Secret changes other authentication methods.

### 7.2. One Successful Login Might Not Exercise the New Secret

If a user holds an active SSO session at Keycloak, returning to an app may bypass the external IdP. Even if the browser holds a session at the external IdP, the flow must genuinely execute broker steps and client authentication being verified.

After updating:

1. Using a test account, initiate login via the exact external IdP alias.
2. Ensure callback and token exchange requiring client authentication run per the active flow.
3. Observe results in Keycloak and external IdP logs using safe correlation IDs.
4. Confirm the right client registration, endpoint, auth method, and new credential/version if reported by the provider.
5. Test across representative nodes or regions, then revoke the old credential.

Never log authorization codes, client secrets, upstream access tokens, or full ID tokens merely for correlation. When raising log levels to debug, know which fields might appear and bound duration and access.

### 7.3. Revoking Credentials Does Not End Every Session

Revoking a client secret at the external IdP blocks further use of that credential per provider policy, yet does not inherently delete:

- Previously created Keycloak sessions.
- Tokens Keycloak already issued to applications.
- Upstream IdP tokens or sessions issued before revocation.

During incident response, decide separately whether to terminate sessions, revoke tokens, or handle linked accounts. Never assume identical behavior merely because items share the word "secret" or "token".

If the provider supports multiple active secrets per client, prefer a short transition window: add new, update all nodes, verify, then revoke old. If only one secret is allowed, coordinate scheduling and anticipate impact on new logins via that provider. Existing sessions are not evidence of zero disruption.

## 8. Secret Rotation Runbook for All Three Connections

### Step 1: Prepare

Identify the rotation trigger: routine, upcoming expiry, ownership change, or suspected leak. Inventory realm, account/client, current version, consuming nodes, and target systems.

Before changing anything, clarify:

- Does the target system accept two credentials or two equivalent accounts simultaneously?
- How is the new value distributed and what is the maximum propagation delay?
- Does Keycloak/provider need new connections, config refresh, or restarts?
- Are emergency admin accounts and admin access paths independent of the connection being changed?
- What are abort conditions, rollback steps, and old-credential revocation timing?

Emergency accounts must be tightly protected, audited, and tested on schedule rather than becoming daily accounts to bypass enterprise IdPs.

### Step 2: Issue the New Value at the Owning Source

Create credentials via provider-supported mechanisms. Pick entropy, lifetime, and scope per policy; never invent memorable passwords and paste them in chat to deployers.

If using overlap, keep the old credential for the approved window. If the source allows only one credential, changing it begins a potential interruption window; synchronize timing with Keycloak operators.

### Step 3: Update Store and Distribute

Create a new version in the store, maintain change-reference metadata, and grant read access to the right workloads. Update mappings or aliases if processes reference immutable secret versions.

Track which nodes received which version using distributor metadata rather than printing secret values. When swapping an identity/credential pair, ensure both fields transition atomically. A node pairing a new username with an old password can cause failures and unintended account lockouts.

### Step 4: Verify with Fresh Connections and Flows

| Connection type | Minimum meaningful test |
|---|---|
| SMTP | New auth session, send test mail, confirm receipt |
| Token-based SMTP | Acquire fresh access token with new credential then send mail |
| LDAP | Bind on fresh connection, query test user, representative login or federation task |
| OIDC IdP | Fresh broker flow executing token exchange and configured client auth |

Also test restarting a representative node if appropriate for the environment. A running process holding old credentials in memory can succeed while newly spawned nodes fail to read files or references.

### Step 5: Revoke Old Credential and Re-Verify

Once all consumers have switched and tests pass, revoke the old credential at the **issuing system**. Deleting copies from consumer stores does not invalidate passwords still accepted by SMTP, LDAP, or external IdPs.

After revocation, re-run verification with fresh connections. If a safe test exists, confirm the old credential is no longer accepted by the source. Do not repeat bad-password attempts enough to trigger account lockouts or alert floods.

Update inventory, next expiry, and closure evidence. Handle old versions in backups per retention policy; never claim a secret vanished from all copies merely because an entry was deleted from the store.

## 9. Rollback, Leak Incidents, and Recovery

### 9.1. Rollback Must Match State on Both Sides

Reverting Keycloak configuration works only if the target system still accepts the old credential. If it was revoked or the source password changed, restoring old files prolongs outages.

With dual-credential routine rotation, rollback can revert to the still-safe old value within the defined window. With single-credential models, rollback usually requires coordinating a reset at the source or issuing another new value. Document actions at both store and provider; never summarize rollback as "restore config".

### 9.2. Leaked Secrets Must Be Revoked, Not Just Scrubbed

If a secret was committed to Git or appeared in logs:

1. Identify credential, environment, permissions, and potential exposure window.
2. Revoke or replace at target system, distribute new value, and verify required flows.
3. Audit for anomalous usage at SMTP, LDAP, or external IdPs.
4. Handle copies in Git, artifacts, logs, or shared channels per organizational policy.
5. Fix the leak vector so subsequent rotations do not repeat it.

Deleting lines from the current Git branch does not invalidate the credential. When an old credential may be used by outsiders, do not prolong an overlap window merely to avoid brief disruption. Likewise, never roll back to a compromised value.

Consequences must be assessed per permission set: SMTP may be abused to send spam; LDAP may be read or modified within ACL bounds; IdP client secrets may be used across allowed flows and conditions. Never claim leaking any secret automatically grants login access as every user.

### 9.3. Realm Backups Alone Cannot Restore Connections

A config backup containing only `${vault.ldapBindPassword}` requires the external store and matching mappings to function. Conversely, a backup containing old raw values may fail because target systems already revoked them.

Recovery scenarios must verify:

- Workload permissions to fetch secrets in the recovery environment.
- Realm names, resolvers, aliases, and mount paths still match.
- Target systems accept the restored or re-issued credentials.
- Truststores/certificates and DNS/egress remain correct.
- No value previously revoked due to an incident is resurrected.

Test recovery with a fresh flow for each connection. A process status of "running" does not prove email sending, LDAP binding, and broker logins work.

## 10. Observability and Operational Access Control

### 10.1. Collect Outcomes, Not Secrets

Useful observability data includes:

- Connection results by provider type, realm, and region/node.
- Error codes or categories: DNS, TLS, timeout, auth, missing permissions, rate limiting.
- Secret version via managed metadata.
- Config change timestamp, acting user/workload, change reference.
- Failed emails, failed fresh binds, and failed broker logins post-change.

Avoid using user emails, tokens, or secrets as metric labels; besides leaking data, that creates high cardinality. A green dashboard for CPU and health endpoints does not replace checking these authentication dependencies.

### 10.2. Separate Privileges with Distinct Blast Radii

| Operational role | Permissions to consider | Necessary boundary |
|---|---|---|
| Realm config admin | Edit endpoints, providers, references | Not granted read access to all secret stores by default |
| Secret store admin | Issue versions and grant consumer access | Not granted rights to alter login flows or clients by default |
| Keycloak workload | Read needed secrets | Cannot write or read across all environments |
| Deployment pipeline | Distribute references/configs | Restricted from outputting raw values to logs and artifacts |
| Incident responder | Emergency actions scoped to incident | Audited and time-bounded privileges |

This separation reduces accidental edits and exposure scope. It does not create absolute isolation if one person holds full control over the Keycloak process or can freely redirect endpoints. Evaluate effective permissions, not just role names in the UI.

## 11. Scenario Exercise

Realm `learning` runs three Keycloak nodes. SMTP allows two app passwords active simultaneously. LDAP permits only one active password for the bind account. External OIDC IdP allows two client secrets with separate expirations.

Operations updates secret files on two nodes, while the third node misses the new version. System health dashboards remain green. Admin logins still succeed because of existing SSO sessions.

**Tasks to solve:**

1. Why are observed signals insufficient to close the rotation?
2. What must be tested for each connection?
3. How do you handle LDAP without a dual-password overlap window?
4. When may old SMTP and IdP credentials be revoked?

**Analysis approach:**

- Process health and existing SSO sessions do not prove new credentials are in use. The third node may keep using old values or fail once it must open new connections.
- For SMTP, test a new authenticated session and email delivery across nodes. For LDAP, open a new bind and run an appropriate query. For IdP, execute a genuine broker flow through the client authentication step under verification.
- For LDAP, coordinate a short cutover window for simultaneous update or use a second bind account with matching scoped permissions if policy allows. Update the exact Bind DN/credential pair and check LDAP replicas.
- Revoke old SMTP and IdP credentials only after all nodes receive new versions and fresh flows pass. Re-test post-revocation, since overlap can mask a node still using old values.

A completion record template containing metadata only:

```text
Realm and integration: learning / connection type
Credential identity: account or client ID
Store/alias and new version: reference, no value
Nodes updated: list and timestamps
New connection test: result, correlation ID
Business flow test: email / federation / broker
Old credential revocation: timestamp and system
Post-revocation verification: result
Next expiry, owner, change reference: per process
```

Properly managing integration secrets requires tracking **issuance**, **storage**, **distribution**, **consumption**, and **revocation**. Only when fresh connections authenticate cleanly with the new version and the old value loses access at the target system does a rotation have proper proof of completion.
