# Authentication, Authorization, and Access Auditing

A system needs to know **who is requesting to use a resource**, **what that party is allowed to do**, and **what happened during usage**. These three questions correspond to *authentication*, *authorization*, and *auditing* (or *accounting*). They work together to protect accounts, data, devices, and services on a single computer or in a distributed system.

This lesson belongs to the **System Protection** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. These mechanisms build on processes, threads, memory, operating systems, networking, and storage: the kernel checks process permissions, services verify identities, APIs enforce access policies, and logging systems record events for investigation and operations. Understanding them helps design secure services, limit the impact of bugs or compromised accounts, and trace incidents reliably.

After this lesson, you will be able to:

- Distinguish identity authentication, action authorization, and event auditing.
- Describe principal, subject, resource, action, credential, and policy.
- Explain passwords, multi-factor authentication, sessions, and tokens at the system level.
- Compare RBAC, ABAC, ACL, DAC, and MAC; apply the principle of least privilege.
- Describe how the operating system and applications perform access control checks.
- Design audit records useful for investigation while limiting sensitive data.
- Trace a request from login through allow or deny decision and audit recording.

## 1. Three Questions Protecting a Resource

Consider an employee opening a customer record on an internal service. The system needs to perform three tasks:

1. **Authentication:** verify whether the requester is truly the declared account, for example by verifying a password and a second factor.
2. **Authorization:** check whether that account is permitted to read the specific record in the current context.
3. **Auditing:** store the login event, the allow/deny decision, and important actions so they can be monitored or investigated later.

The three concepts are related but do not replace one another:

| Concept | Question | Typical Outcome |
| --- | --- | --- |
| Authentication | Who are you? Is the proof valid? | Verified identity or failed login |
| Authorization | What is this identity allowed to do with which resource? | Allow, deny, or policy-based decision |
| Auditing / accounting | Who did what, when, where, and with what result? | Queryable and correlatable event record |

A user who has logged in successfully is **not automatically entitled to do everything**. Conversely, a valid allow decision still needs to be recorded if the operation is sensitive. Logs also do not prevent an unauthorized request by themselves; they support detection, investigation, and proving what happened.

### 1.1. Components in an Access Model

| Term | Meaning | Example |
| --- | --- | --- |
| Principal | Entity with an identity in the system | User, service, machine, or workload |
| Subject | Principal currently executing a request | Process running under account `app-user` |
| Credential | Evidence used for authentication | Password, private key, passkey, certificate |
| Resource / object | Asset to be protected | File, database table, API, device |
| Action / operation | Requested operation | Read, write, delete, approve, configure |
| Policy | Rule governing permissions | Only team managers may approve requests |
| Context | Environmental information affecting decisions | Time, device, network location, risk level |
| Audit event | Record of a meaningful event | User denied when reading a document |

In a simple model, a decision can be written as:

```text
Decision = Policy(subject, action, resource, context)
```

For example: subject `employee-42` requests action `read` on resource `customer-17`. The policy may allow if the user belongs to customer support, the record falls within their assigned scope, and the session is still valid. The outcome depends not only on account name, but also on the resource and context.

## 2. Authentication: Verifying Identity with Evidence

Authentication is the process of verifying that a principal controls or possesses one or more pieces of evidence bound to an identity. The system needs to know **which evidence is accepted**, **how to verify it**, and **how to handle lost or compromised evidence**.

### 2.1. Authentication Factor Categories

Factors are commonly divided into:

- **Something you know:** password, PIN, or secret answer.
- **Something you have:** security device, hardware token, phone, or securely held private key.
- **Something you are:** biometric traits such as fingerprint or face.

Two verification steps are not automatically multi-factor authentication. If both steps are a password and a security question, they still belong to the same "something you know" category. **MFA (Multi-Factor Authentication)** requires combining at least two independent factor categories.

| Method | Primary Factor | Strengths | Limitations |
| --- | --- | --- | --- |
| Password | Something you know | Ubiquitous, easy to deploy | Easy to guess, reuse, phish, or leak |
| TOTP via authenticator app | Something you have (code-generating device) | Does not require cellular network at code generation time | Short-lived codes can still be phished/relayed |
| SMS OTP | Right to receive SMS/device | Accessible | Risks of SIM swap, forwarding, and carrier dependence |
| FIDO2/WebAuthn security key | Something you have, often combined with local PIN/biometric | Phishing-resistant via origin binding | Requires platform support and recovery procedures |
| Biometrics | Something you are | Convenient on personal devices | Not a secret that can easily be rotated; usually requires accompanying protecting device/factor |

Biometrics are commonly used to unlock a credential on a device rather than sending raw fingerprint/face templates to every service. Good design avoids centralizing biometric data and provides a recovery path when a sensor fails.

### 2.2. How Should Passwords Be Stored?

A server should not store user passwords in plaintext or reversible encryption that allows recovering the password. Instead, the system stores a **password hash** generated by a purpose-built password hashing function, with a unique salt per record.

An overview flow:

```text
On registration/password change:
  password + salt + cost parameters
      -> password hashing function
      -> store algorithm, parameters, salt, derived hash

On login:
  user-entered password
      + stored salt/parameters
      -> recompute hash
      -> constant-time/safe comparison with stored hash
```

Common choices include **Argon2id**, **scrypt**, **bcrypt**, and **PBKDF2** when configured appropriately. These are intentionally resource-intensive functions to make bulk password guessing expensive. Do not use plain MD5, SHA-1, or SHA-256 as a password hash: they are far too fast for this purpose. A salt does not need to be secret; it ensures each password produces a distinct output and reduces the effectiveness of precomputed lookup tables.

Cost parameters should be tuned to server capacity and reviewed periodically. The system also needs to rate-limit login attempts, detect anomalous behavior, support long passwords, and avoid overly rigid composition rules that push users toward predictable passwords.

**Do not log passwords, OTP codes, private keys, access tokens, or session cookies.** Failed login logs should record only what is necessary for monitoring, such as the attempted account, timestamp, connection source within policy limits, and outcome code.

### 2.3. MFA, Passkeys, and Phishing Resistance

MFA reduces the risk that a leaked password leads to account takeover, but not all MFA methods have equal phishing resistance:

- Manually entered OTP codes can be captured by a phishing site and replayed while still valid.
- Push notifications can be abused through repeated prompts (*MFA fatigue*) to trick users into approving by mistake.
- FIDO2/WebAuthn binds credentials to the website's origin; the browser and authenticator will not sign for a different spoofed origin in the same way. This provides stronger phishing resistance than manually typed OTPs.

Systems should provide secure recovery methods: controlled backup codes, backup devices, or appropriate identity verification workflows. A weak recovery process can become a bypass around MFA.

### 2.4. Login, Sessions, and Tokens

After successful authentication, a service typically creates a **session** or issues a **token** so the user does not have to send their password on every request.

- **Session:** server-managed login state; the browser typically holds a session identifier in a cookie.
- **Access token:** credential with a defined lifetime and permission scope, sent by the client to an API.
- **Refresh token:** credential used to obtain new access tokens; must be strongly protected with appropriate revocation/rotation mechanisms.

A secure session cookie for web applications typically considers `Secure`, `HttpOnly`, and `SameSite` attributes, reasonable lifetimes, session rotation after login/privilege elevation, and revocation on logout or suspected compromise. Tokens should be bounded by audience, scope, lifetime, and revocation capability by design. Long-lived tokens should not be stored where JavaScript or other apps can easily read them if a safer option exists.

**Logging in is not a permanent permission decision.** Permissions can change, accounts can be locked, sessions can expire, and sensitive requests may require re-authentication (*step-up authentication*).

### 2.5. Federated Identity and Single Sign-On

Within an organization, an identity system can authenticate users and supply identity assertions to multiple applications:

- **SAML 2.0** typically uses assertions to support federated login in enterprise environments.
- **OpenID Connect (OIDC)** adds an identity layer on top of OAuth 2.0, using ID tokens to convey user authentication information to clients.
- **OAuth 2.0** is primarily an authorization framework for clients accessing resources; OAuth 2.0 itself is not a user login protocol.

Applications receiving assertions/tokens must verify the signature, issuer, audience, expiration, and protocol conditions. Simply decoding a JWT does not mean the token is valid; verification must check the signature and claims against trusted configuration. Applications must also map external identities to internal accounts/roles in a controlled manner.

## 3. Authorization: Deciding Who Can Do What

After authentication, the system must decide which action a subject can perform on which resource. **Authorization** is checking policy at request time, based on the verified identity and relevant attributes.

### 3.1. Principle of Least Privilege

**Least privilege** requires that every user, process, and service hold only the permissions needed to complete its task for the duration needed.

Examples:

- A reporting service only needs read access to aggregated tables; it does not need database admin permissions.
- A web process does not need to run as `root` just to serve HTTP.
- A support agent can view assigned records without being able to self-approve refunds above a threshold.
- A deployment job only needs permission to update its assigned service during the deployment window.

Related principles:

- **Default deny:** deny by default unless an explicit allow rule exists.
- **Need to know:** grant read access only to data required for the task.
- **Separation of duties:** split sensitive steps across multiple roles to reduce the risk of a single person executing an entire sensitive workflow alone.
- **Just-in-time access:** grant elevated privileges briefly with justification and proper approval.
- **Periodic review:** review and revoke permissions that are no longer needed.

Least privilege limits the blast radius when an account is compromised or software has a vulnerability. It also reduces operational errors caused by over-privileged processes.

### 3.2. RBAC: Role-Based Access Control

**Role-Based Access Control (RBAC)** assigns permissions to roles, and then assigns users or workloads to roles. Users receive permissions through roles rather than direct individual assignment.

Example:

| Role | Permissions |
| --- | --- |
| `viewer` | Read reports |
| `analyst` | Read analytics data, create reports |
| `approver` | Approve requests within limit |
| `admin` | Manage configurations and accounts within admin scope |

A user may hold multiple roles if the organization permits. RBAC is easy to manage when organizational duties are relatively stable, but can produce too many roles if every minor variation is encoded as a separate role (*role explosion*).

### 3.3. ABAC: Attribute-Based Access Control

**Attribute-Based Access Control (ABAC)** makes decisions based on attributes of the subject, resource, action, and environment/context.

Example policy:

```text
ALLOW read customer_record
IF subject.department == resource.owner_department
AND subject.account_status == "active"
AND context.device_trust == "managed"
```

ABAC expresses data- and context-dependent conditions more flexibly than RBAC. In return, policies can become complex, hard to test across all combinations, and dependent on attribute quality. Reliable attribute sources, precedence rules when policies conflict, and decision-explaining logs are required.

RBAC and ABAC can be combined: roles define baseline permission groups, while attributes constrain specific resources and conditions.

### 3.4. DAC, MAC, ACL, and Capabilities

Other common models and mechanisms include:

| Model / Mechanism | How Decisions Are Made | Example |
| --- | --- | --- |
| DAC (Discretionary Access Control) | Resource owner can grant permissions according to system rules | Owner grants file read permission to a group |
| MAC (Mandatory Access Control) | Central policy and security labels govern permissions; users cannot arbitrarily relax them | Data classification labels and clearance |
| ACL (Access Control List) | List of principals/groups and permissions attached to a resource | File or bucket ACL |
| Capability | Permission represented as an unforgeable reference/token granting object access | Open file descriptor or system capability |

An ACL is a way to represent/manage permissions attached to an object; DAC/MAC describe broader control models. A Unix file descriptor can be seen as a limited capability: the process is given a handle to an already-opened object, with the permissions checked by the kernel at open time and subsequent constraints.

### 3.5. Allow/Deny Decisions and Evaluation Order

An authorization checker needs to determine:

1. Is the verified subject identity still valid?
2. Which object is the requested resource, and which tenant/scope does it belong to?
3. What is the requested action?
4. Which policies apply? Are there role, attribute, time, or device conditions?
5. Do any explicit deny, restriction, or approval rules take precedence?
6. Where is the decision enforced, and is it recorded?

A simple model:

```text
if identity_is_valid(subject)
   and resource_is_in_scope(subject, resource)
   and policy_allows(subject, action, resource, context):
       ALLOW
else:
       DENY
```

In real systems, policies may have deny overrides, explicit denies, permission inheritance, conditional constraints, and decisions from multiple services. Conflict resolution rules must be explicitly defined rather than letting outcomes depend on accidental evaluation order.

## 4. Access Control at the Operating System Level

The operating system provides mechanisms to enforce permissions for processes. In Unix/Linux, a process has a user ID (UID), group ID (GID), effective IDs, and capabilities; the filesystem stores mode bits and potentially ACLs. The kernel checks these attributes when a process performs operations.

### 4.1. Owner, Group, and Permission Bits

Basic permissions on a Unix/Linux file typically have three classes:

- **Owner:** the user owning the file.
- **Group:** the group owning the file.
- **Others:** all remaining users.

Each class has read (`r`), write (`w`), and execute (`x`) permissions. Example:

```text
-rwxr-x--- 1 alice developers 4096 report.sh
```

Interpretation:

| Class | Permissions | Meaning for Regular Files |
| --- | --- | --- |
| Owner (`alice`) | `rwx` | Read, write, execute |
| Group (`developers`) | `r-x` | Read and execute |
| Others | `---` | No permissions |

For directories, `x` means *search/traverse* permission (passing through/looking up names inside), `r` allows listing entry names when combined with appropriate permissions, and `w` allows modifying directory entries when `x` is also present. Therefore, directory permissions are not identical to file permissions.

### 4.2. UID, GID, and Effective Process Privileges

When a process accesses a file, the kernel uses the process credentials (such as real/effective UID, group list, and capabilities) together with the object's permissions to make a decision. A program can run with an effective UID different from its real UID in specially configured cases; this is why `setuid` programs and elevated privileges must be tightly controlled.

`root` has broad privileges in the traditional Unix model, but Linux splits some administrative privileges into **capabilities** so a narrower set of permissions can be granted. For example, a process might need permission to bind to a privileged port or manage a namespace without needing full root powers. Capabilities should be granted minimally and evaluated alongside other sandboxing mechanisms.

### 4.3. Example of Observing Permissions on Linux

The following commands only read existing information:

```bash
# Identity and groups of the current shell
id

# Permissions, owner, and group of a file
ls -l /etc/hosts

# Extended ACLs if supported by tools and filesystem
getfacl /etc/hosts

# Capability information of the current process (if exposed by procfs)
grep '^Cap' /proc/self/status
```

`ls -l` only shows basic mode bits; extended ACLs can add permissions for specific users/groups. When an ACL is present, a `+` sign often appears after the permission string in many listings. Inspect actual ACLs to understand access outcomes.

### 4.4. Access Checks Do Not Happen Only at Login

The kernel checks permissions at the protected operation, such as opening a file, writing to a socket, changing attributes, or calling an administrative syscall. Applications must also check permissions at the business logic layer: a user may be able to open a connection to an API yet still not be allowed to edit a specific record.

Do not rely merely on hiding UI buttons to protect operations. Clients can be modified or APIs called directly. **The server must check authorization on every sensitive request**, and must perform object-level authorization checks to prevent accessing other users' data.

## 5. Authentication and Authorization in Network Applications

A web service typically processes a request through several steps:

1. Client sends credentials or a token over a protected channel such as TLS.
2. Authentication component verifies credentials, token signature, expiration, and issuer/audience depending on the mechanism.
3. Service constructs a verified principal/context for the request.
4. Middleware or business logic checks permissions for the specific action and resource.
5. Service executes the operation if permitted; otherwise, returns an appropriate error.
6. System records the security event and outcome per audit policy.

For example, a token containing claim `role=analyst` does not mean the user can read every table in every tenant. The API must check tenant, resource permissions, and data conditions. If a client sends a different record ID, the server must verify the user has permission on that exact record.

### 5.1. Authentication and Authorization Must Be Checked Separately

A high-level API flow:

```text
Request + credential/token
          |
          v
Verify identity and credential validity
          |
        failed ------------------> 401 Unauthorized
          |
       succeeded
          v
Check action + resource + policy
          |
        denied ------------------> 403 Forbidden
          |
        allowed
          v
Execute operation and record audit event
```

In HTTP, `401` typically indicates missing or invalid authentication credentials (alongside an appropriate challenge mechanism); `403` typically indicates the server understood the request but refuses to authorize it. An application may intentionally use a different response to avoid disclosing whether a resource exists. Status code choices should balance usability against information probing.

### 5.2. Avoiding Confused Deputy and Checking Object Scope

A **confused deputy** occurs when a highly privileged component is tricked by a caller into performing an action the caller is not permitted to perform. For example, a service with permission to read any file accepts an arbitrary path from a user and returns its contents without checking scope. Similarly, an API might use a broad service account to query records solely based on a client-supplied ID.

Design countermeasures:

- Bind caller identity and authorization scope to the request context.
- Check permissions on the exact object and tenant on the server side.
- Never trust client-declared IDs, roles, or owners.
- Separate service accounts by task and limit their permissions.
- Propagate explicit authorization context across services; do not let a broad internal token replace end-user permissions.

## 6. Access Recording and Audit Trails

**Logging** collects events for operations, debugging, and monitoring. An **audit trail** focuses on significant actions involving identities, permissions, data, and configuration changes, with stronger traceability and integrity protections. Both may share infrastructure, but their goals, retention policies, and control requirements differ.

A system may record:

- Successful/failed logins, logouts, account lockouts, or account recoveries.
- Changes to passwords, MFA, credentials, or authentication settings.
- Granting, modifying, or revoking roles and permissions.
- Access to sensitive data, downloads, or data exports.
- Changes to configuration, policy, firewall rules, or encryption keys.
- Administrative operations, approvals, data deletions, or denied actions.

Not every read of a resource needs auditing at the same level of detail. Control objectives, risk levels, event volume, and retention obligations must be defined to avoid excessive logging or collecting unnecessary data.

### 6.1. What Should an Audit Event Contain?

A useful record typically includes:

| Field | Purpose |
| --- | --- |
| `event_id` | Unique identifier for lookup and deduplication |
| `timestamp` | Time of occurrence, with consistent timezone/format |
| `actor` | Principal performing the action |
| `subject` / `target` | Affected person or resource if different from actor |
| `action` | Specific action, e.g., `document.read` |
| `resource` | Resource type and identifier within an appropriate scope |
| `decision` | Allow/deny or execution status |
| `reason_code` | Standardized reason code, containing no secrets |
| `source` | Service, host, client, or request origin |
| `request_id` | Links logs across components of a single request |
| `auth_context` | Authentication mechanism or required assurance level |

Example of a deny event:

```json
{
  "event_id": "evt-8f31",
  "timestamp": "2026-11-29T10:15:30.412Z",
  "actor": {
    "type": "user",
    "id": "user-42"
  },
  "action": "customer_record.export",
  "resource": {
    "type": "customer_record",
    "id": "record-17"
  },
  "decision": "deny",
  "reason_code": "MISSING_EXPORT_PERMISSION",
  "source": {
    "service": "customer-api"
  },
  "request_id": "req-a7d2"
}
```

This is illustrative data. In real systems, resource identifiers may be hashed, substituted, or reduced in detail if direct names/IDs could expose sensitive information.

### 6.2. Recording Both Successes and Failures

Recording only successful operations misses attack signals such as password guessing, permission probing, or unauthorized data access attempts. Recording only failures does not help investigate legitimate yet noteworthy changes.

Depending on risk level, record:

- Allow/deny decisions with action and resource at the needed level of detail.
- Changes to account state, credentials, roles, and policies.
- Administrative operations and sensitive approvals.
- Token/signature verification errors or expired sessions using reason codes, avoiding logging tokens.
- Exports, downloads, or high-volume access per monitoring thresholds.

Application logs, OS logs, identity provider logs, database logs, and network logs complement one another. A `request_id`, `trace_id`, or correlation identifier helps stitch events across services, though it should not be used as proof of identity.

### 6.3. Timestamps and Event Ordering

Machines in a distributed system can experience clock skew. Using standardized UTC timestamps and managed time synchronization (e.g., NTP) helps correlate events across machines. When exact ordering within a process is needed, sequence numbers or monotonic time can supplement wall-clock time because system clocks can be adjusted.

A timestamp alone does not always prove causal order across machines. For multi-service operations, correlation IDs, spans/traces, and event relationships (request/response) help reconstruct the flow better.

### 6.4. Protecting Log Integrity and Availability

If an attacker can delete or alter logs after compromising a machine, logs are no longer a reliable source of evidence. Countermeasures include:

- Sending logs to a centralized system over a protected channel, separated from the administrative privileges of the logging application.
- Using write-once or append-only models where suitable; restricting who can delete, modify, or change retention policies.
- Protecting log stores with encryption, access control, backups, and monitoring of administrative actions.
- For high-assurance requirements, using immutable/WORM storage, signatures, or hash chains to detect tampering; keys and verification procedures must be managed properly.
- Monitoring log drops, forwarding latency, storage capacity, agent errors, and pipeline configuration changes.

A hash chain can help detect record modification/deletion if designed and keyed properly, but does not by itself protect logs if an attacker controls the source, signing keys, and storage system. Privileges must be separated and events replicated to an independent administrative domain.

### 6.5. Protecting Privacy and Sensitive Data

Audits need enough detail for investigation without becoming a secondary store of sensitive data. Avoid logging:

- Passwords, OTP codes, private keys, access/refresh tokens, and session cookies.
- Full contents of records, documents, or messages when only the action type and reference ID are needed.
- Personal data beyond the control objective.
- Secret information in query strings, exceptions, or arbitrary headers.

There should be policies for log classification, read access, retention periods, and deletion/anonymization according to legal requirements and intended use. Logs can also contain user-controlled data; characters should be normalized or escaped to prevent log injection and event line forging.

## 7. Complete Flow: From Login to Audit Recording

Consider a user accessing an API to view a report:

1. The user submits login credentials over TLS.
2. The identity service checks the password via its password hash and verifies the MFA factor.
3. The service creates a session or issues a token with appropriate subject, lifetime, and scope.
4. The client sends a `report.read` request with the session/token.
5. The API verifies the session/token, checks account status, and creates a security context.
6. The policy engine checks roles/attributes, tenant scope, and permissions on the specific report.
7. If allowed, the API retrieves the data; if denied, the API returns no content.
8. The system records an audit event containing actor, action, resource, decision, timestamp, and request ID.
9. Logs are forwarded to a centralized location for monitoring, alerting, and policy-based retention.

```mermaid
sequenceDiagram
    participant U as User
    participant I as Identity service
    participant A as API
    participant P as Policy engine
    participant D as Database
    participant L as Audit pipeline
    U->>I: Credential + MFA
    I->>I: Verify identity
    I-->>U: Session / token
    U->>A: report.read + session/token
    A->>A: Verify session/token
    A->>P: Subject + action + resource + context
    P-->>A: Allow / deny
    alt Allow
        A->>D: Read report within permission scope
        D-->>A: Permitted data
        A-->>U: Result
    else Deny
        A-->>U: Deny
    end
    A->>L: Audit event + decision
```

In real deployments, authentication events may be logged by the identity service, authorization decisions by the API/policy engine, and data operations by the data service. They need a shared correlation ID or linking metadata for investigation, while each component should log only the data it knows and is permitted to store.

## 8. Practical Example: Checking File Permissions

Suppose a process running under account `reporter` needs to read `/srv/reports/monthly.csv`. The kernel evaluates process credentials and permissions on every path component, including directory traverse permission and file read permission. Example permissions:

```text
drwxr-x--- root report-team /srv/reports
-rw-r----- root report-team monthly.csv
```

The `reporter` account can read the file only if it belongs to group `report-team` (or has another permitting ACL/capability/mechanism) and has traverse permission on parent directories. If it has file read permission but lacks `x` permission on the directory, the process still cannot reach the file along that path.

Information can be observed with:

```bash
id reporter
namei -l /srv/reports/monthly.csv
ls -l /srv/reports/monthly.csv
getfacl /srv/reports/monthly.csv
```

These commands only read information. Actual outcomes also depend on namespaces, mount options, ACLs, SELinux/AppArmor, capabilities, and system policies. Traditional Unix permissions are not the only control layer on Linux.

### 8.1. Mandatory Access Control: SELinux and AppArmor

Linux systems can supplement access control with MAC via security modules:

- **SELinux** applies labels and policies to control interactions between a process domain and an object type.
- **AppArmor** uses profiles attached to programs to restrict permitted paths, capabilities, and operations.

A file whose mode bits permit reading can still be denied by SELinux/AppArmor. When investigating, check system audit logs or security logs to identify which policy layer made the decision.

## 9. Common Risks and Mitigations

| Risk | What Can Happen? | Appropriate Controls |
| --- | --- | --- |
| Credential stuffing | Attackers test passwords leaked from other services | MFA, anomalous login detection, rate limiting, non-reused passwords |
| Phishing | Users enter credentials on spoofed sites | Passkey/WebAuthn, training, domain verification, and reporting procedures |
| Session theft | Cookies/tokens are stolen and reused | TLS, cookie flags, reasonably short lifetimes, rotation, revocation, and anomaly detection |
| Privilege creep | Users retain old permissions after changing duties | Periodic review, joiner/mover/leaver process, JIT access |
| Broken object-level authorization | Users change IDs to read/modify others' resources | Server-side authorization checks per resource and tenant |
| Overly broad service account | One compromised service can access many systems | Dedicated identity per workload, narrow scopes, secret rotation |
| Audit log tampering/deletion | Loss of evidence and difficulty detecting intrusion | Centralized logs, separated privileges, immutable storage, and pipeline monitoring |
| Secrets in logs | Tokens/passwords exposed via logging systems | Redaction, schema allowlists, log testing, and restricted readers |
| Weak recovery process | Attackers bypass MFA through recovery channels | Strong verification, change notifications, session revocation, and auditing |

### 9.1. Control Is Not Just About Passwords

Account security is a lifecycle:

1. **Provision identity:** verify the person or workload, issue a unique identifier.
2. **Issue credential:** create and enroll credentials via secure procedures.
3. **Authenticate:** verify credentials, MFA, and session risk.
4. **Authorize:** assign needed roles/attributes and approve sensitive permissions.
5. **Monitor:** record events and detect anomalous behavior.
6. **Modify/revoke:** update permissions when roles change, revoke credentials/sessions on incident or departure.

If a departed employee's account still has long-lived valid tokens, simply disabling the password may be insufficient. The system needs session/token revocation mechanisms, refresh token controls, and account state synchronization across services.

## 10. Designing Operational Policies and Audit Workflows

When building an authentication, authorization, and audit system, follow these steps:

1. **Inventory resources and sensitivity:** personal data, business secrets, configurations, admin accounts, devices.
2. **Identify principals:** users, groups, services, workloads, machines, and external identities.
3. **Enumerate actions:** read, create, update, delete, export, approve, administer.
4. **Choose permission models:** RBAC for stable roles; ABAC when attributes/context are needed; ACLs or capabilities for object-bound permissions.
5. **Set default deny and least privilege:** clearly define allow, deny, and conflict handling.
6. **Choose authentication assurance:** require MFA/passkeys or re-authentication for sensitive operations.
7. **Define audit events:** which logins, permission changes, data accesses, and administrative actions must be logged.
8. **Protect logs:** centralize, restrict access, synchronize time, preserve integrity, and set appropriate retention.
9. **Test and review:** test both allowed and denied cases, check object/tenant permissions, and verify logs are sufficient to reconstruct events.

A good policy must answer: who has permission, on which resource type, to perform which action, under what conditions, who approved it, and how it is revoked. If an allow/deny decision cannot be explained, the policy will be hard to operate and audit.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Successful login means access to all data." | Authentication verifies identity; authorization must still check by action and resource. |
| "Two login steps always count as MFA." | Two steps from the same factor category are not multi-factor. |
| "Hashing passwords with SHA-256 is enough." | A dedicated password hashing function with salt and appropriate cost is required. |
| "A decodable JWT is a valid token." | Signature, issuer, audience, expiration, and required claims must be verified. |
| "Hiding the Delete button in the UI is enough protection." | The server must check permissions for every sensitive request, even when clients call APIs directly. |
| "RBAC and ACL are the same thing." | RBAC assigns permissions via roles; an ACL is a permission list attached to an object. |
| "Logging means the system prevented unauthorized action." | Logs record events; authorization mechanisms decide allow/deny. |
| "The more data written to logs, the better." | Over-collection increases privacy risk, secret exposure, and cost; log minimal purposeful data. |
| "Having logs on the host is enough against tampering." | An attacker compromising the host can delete local logs; replicate and protect them independently. |

## 12. Self-Check Questions

**Question 1.** A user has authenticated successfully, but a request to delete a record is rejected. Which mechanism is the system enforcing?

**Answer:** Authorization. Identity has been verified, but policy does not allow the `delete` action on that resource in the current context.

**Question 2.** Why does storing password hashes require a unique salt per account?

**Answer:** A salt ensures the same password across two accounts yields different outputs and reduces the effectiveness of precomputed hash tables. Salt does not replace a slow/costly password hashing function.

**Question 3.** A JWT has a valid signature, but its `audience` is not the receiving API. Should the API accept it?

**Answer:** No. The token must be issued for the right audience and satisfy required claims/expiration per trusted configuration; a valid signature alone is insufficient.

**Question 4.** Why should a service with permission to read all records not accept an arbitrary record ID from a client and return data?

**Answer:** The service can become a confused deputy, using its own privileges to bypass the caller's permissions. End-user permissions must be checked on the specific record and tenant.

**Question 5.** An audit event logs `decision=deny` without actor, action, or resource. What is the limitation?

**Answer:** It is hard to tell who requested which operation on which resource, making the event of little investigative value. The schema needs sufficient identifying and correlation fields while avoiding secrets.

**Question 6.** Why must logs be forwarded to an independent system?

**Answer:** If stored only locally, an attacker controlling the machine can alter or delete evidence. Centralized storage with separated privileges and integrity controls increases trustworthiness.

## Key Takeaways

**Authentication** verifies identity using credentials; **authorization** decides which action a principal may perform on which resource; **auditing** records significant events for monitoring and investigation. Strong authentication requires secure management of credentials, MFA, sessions, and tokens. Authorization requires least privilege, default deny, and server-side object-level checks. Auditing requires a clear schema, correlatable timestamps, integrity, controlled access, and sensible retention.

These three mechanisms form a continuous control loop in operating systems and distributed services: verify the caller, constrain execution privileges, and record outcomes. When designing or investigating incidents, inspect identity, policy, enforcement points, and log paths separately; this helps pinpoint whether a request was allowed, denied, or bypassed a protection boundary.
