# PAM and secrets manager

## 1. Why must the two systems be designed together?

An organization that has deployed Privileged Access Management (PAM) may require administrators to request access via tickets, perform multi-factor authentication, and go through a session-recording gateway. However, an application might still use a highly privileged database account with a password sitting in a configuration variable copied over years ago. The human access path is controlled, yet the software access path still creates standing privilege.

The reverse scenario is equally common: all passwords are stored in a secrets manager, yet any member of the operations team can read them at any time. The system protects where secrets are stored, without adequately controlling who is allowed to use the privileges those secrets confer.

In a privileged access management module, integrating PAM with a secrets manager must answer two sets of questions simultaneously:

- **Access rights:** which principal is allowed to perform which privileged action, on which resource, under what circumstances, and for how long?
- **Secret lifecycle:** how is a credential created, stored, issued, used, rotated, and revoked; who is responsible when a step fails?

The goal is to turn every sensitive access path into a chain with an owner, bounded permissions, a time limit, and evidence. Simply moving passwords from a configuration file into a new vault only solves part of that problem.

After this lesson, you should be able to distinguish the scope of the two systems, choose an integration model for humans and workloads, explain the limits of TTL and rotation, and build a verifiable operational workflow.

## 2. Concepts to align on

### 2.1. Secret, credential, and privilege

A **secret** is data that must be kept confidential to protect the system: passwords, private keys, API tokens, signing keys, or other authentication material. Not every secret is directly used to log in; a data encryption key has a different lifecycle from an administrator account password.

A **credential** is material or evidence that a principal presents to be authenticated. In this lesson, the focus is on credentials that contain a secret component, such as database passwords, private keys paired with certificates, or bearer tokens.

A **privilege** is a capability that the target system permits after authentication and authorization: modifying configuration, managing accounts, reading sensitive data, deploying new versions, or performing administrative tasks. A secret does not fully describe privilege on its own; actual permissions also depend on the target account, role, policy, and execution context.

For example, two database passwords are both secrets, but one may belong to an account that only reads reference tables, while the other belongs to an account that can create users and grant roles. Both must be protected; the level of privileged access control need not be identical.

### 2.2. PAM focuses on the use of sensitive privileges

PAM is a set of capabilities to inventory, control, and monitor privileged access. Depending on the design, the system may provide:

- Management of administrative accounts and high-privilege service accounts.
- Approvals, just-in-time access (JIT), and action scoping via just-enough administration (JEA).
- Credential checkout or proxied connections without exposing the credential to the user.
- Password rotation, session monitoring, command logging, and evidence retention.
- Emergency access control and periodic access reviews.

One should not assume every PAM product includes all of the above capabilities. In particular, interactive session recording does not automatically cover all API calls or background workloads.

### 2.3. Secrets manager focuses on secret lifecycle and distribution

A secrets manager provides mechanisms to store, authorize, and distribute secrets to humans or software. Some implementations can also issue dynamic credentials, manage leases, or perform rotation via components integrated with target systems.

These capabilities must be verified per secret type and connector. A static secret sitting in a store does not automatically become a short-lived credential just because an application must use a short-lived token to read it.

"Vault" is a term commonly used on both sides. A PAM solution may include a credential vault; a secrets manager may include checkout or approval mechanisms. Therefore, the design should be based on actual capabilities and responsibilities rather than product names alone.

### 2.4. Workload identity and secret zero

**Workload identity** is the identity of an executing software unit, such as a service, job, or automation component. This identity should be bound to the environment and job scope, rather than sharing an employee's identity.

**Secret zero** is the bootstrap problem: what does an application use to prove its identity before it is allowed to fetch its first secret? Storing a database password in a vault while leaving a long-lived vault admin token next to the application merely shifts the weakness to another credential, potentially with an even larger blast radius.

## 3. Division of responsibilities between PAM and secrets manager

A sound integration must define which system makes decisions, which system holds secret material, and which system enforces permissions at the target.

| Concern | Required responsibility | Alignment points during integration |
|---|---|---|
| Privileged account inventory | PAM or related identity governance system | Which secret belongs to which account, who is the owner, and what is the sensitivity level? |
| Administrative task approval | Privileged access control workflow | Does the approval have a specific scope, duration, and designated approver? |
| Workload authentication | Identity platform and identity verifier | Does the evidence bind accurately to the workload, environment, and audience? |
| Secret protection and distribution | Designated vault or secrets manager | Who is allowed to read the value, and who is only allowed to request a usage operation? |
| Credential creation or change | Component authorized on the target system | Is there a single orchestrator for rotating each credential? |
| Data or administrative permission enforcement | Target database, API, OS, or service | Does the target account truly adhere to least privilege? |
| Revocation and auditing | Multiple coordinating components | At which layer does revocation occur, is it verified at the target, and is there linked evidence? |

System names may vary by architecture, but every responsibility must have a clear owner. If both sides assume the other is responsible for revoking a credential, in practice neither may do it.

A pattern to avoid is having two systems both hold a mutable copy of the same password and both automatically rotate it. This creates two orchestration sources, easily leading to version drift, overwritten updates, or locked target accounts. For each credential, a single authority for issuance or rotation must be designated; the remaining components integrate under an agreed contract.

A secrets manager also does not replace a key management system in every sense. It may use a key management service to protect stored data, but permission to read a secret, permission to use a key for decryption, and permission to administer keys are distinct permissions that must be separated by design.

## 4. Three common integration patterns

### 4.1. Administrators go through PAM, credentials reside in the secret store

An administrator logs in with a personal identity, requests access for a specific task, and opens a session via PAM. PAM or a proxy component retrieves the credential using its own machine identity and uses that credential to connect to the target system.

```mermaid
sequenceDiagram
    participant H as Administrator
    participant P as PAM / proxy
    participant S as Credential store
    participant T as Target system
    H->>P: Authenticate and request task
    P->>P: Check policy, approval, duration
    P->>S: Request credential for approved resource
    S-->>P: Credential or corresponding usage right
    P->>T: Open connection within granted scope
    H->>P: Perform task within session
    P->>T: Close or revoke session per policy
    P->>P: Store evidence and outcome
```

This pattern can reduce the chance of administrators directly viewing and copying passwords. However, the proxy becomes a critical trust point. The proxy's identity must be protected, the resources it can access must be restricted, patching must be managed, and bypass paths around the control plane must be checked.

If an administrator can still connect directly to the target using a reusable credential, going through PAM may merely be optional. Network paths, authentication methods, and target-side permissions must all be evaluated to determine whether the control flow is truly enforced.

### 4.2. Workloads fetch secrets using their own identity

An application uses its workload identity to authenticate to the secrets manager, receives the appropriate credential, and connects to the target. PAM can participate at the sensitive-privilege governance layer, approving policy changes, inventorying service accounts, controlling root credentials, or monitoring exceptions.

Automated flows do not necessarily require a human approver for every single secret read. For continuously running services, organizations typically pre-approve a narrowly scoped policy and control changes to that policy. High-risk automated tasks may still require per-execution approval.

The key point is that a secret issuance to a workload must be explainable by the workload's own identity and policy, not by a deployer's personal password.

### 4.3. Dynamic credentials or brokered operations

In the dynamic credential model, an issuing component creates a credential bound to a single grant or workload. If the target system and connector support it, the credential can have a time limit, a lease, and an independent revocation mechanism.

In the operation-brokering model, a workload or user requests an allowed operation; the broker component performs authentication against the target. The client may never receive the underlying secret value.

Both models can reduce credential copying outside the boundary, but they do not eliminate risk on their own. A credential issued with excessive permissions still causes harm during its lifetime. A broker with broad privileges can become a concentration point of privilege. One must evaluate the permissions of the issuing component, the ability to verify revocation, and behavior during outages.

## 5. Separating three planes: decision, distribution, and enforcement

To analyze an integration, separate the following three planes:

1. **Access decision:** determines the allowed principal, resource, action, conditions, and duration.
2. **Credential distribution or usage:** retrieves, issues, injects, or brokers the credential according to the decision made.
3. **Target enforcement:** applies the actual role, OS privileges, database permissions, or API scopes.

A valid PAM approval should not turn into permission to read every secret at the distribution layer. Likewise, a secrets manager allowing a credential read does not prove the target account has only the required permissions.

Suppose the request is "read reconciliation status in production for 30 minutes." An appropriate design must link:

- The authenticated human or workload.
- The specific purpose and target resource.
- The read permissions needed at the target.
- How the credential is issued or the session is opened for that exact request.
- The access expiration deadline and how effective validity is terminated.
- Evidence linking the request to activity on the target.

If the approval states "read-only" but the retrieved credential belongs to an account that can create users, the decision plane and enforcement plane are misaligned.

## 6. Designing workload identity and policy

### 6.1. Reducing reliance on long-lived bootstrap secrets

Depending on the platform, identity evidence may come from a platform-signed identity token, a client certificate, or another workload attestation mechanism. When verifying, one must check the proper attributes of that mechanism, such as issuer, token audience, subject, validity window, and allowed environment.

Do not accept a self-asserted service name value sent by the client as sufficient proof of identity. A request stating `workload=settlement-api` is merely caller-supplied data unless it is bound to trustworthy authentication evidence.

If a bootstrap secret must be used, limit its scope, lifetime, and storage location; assign an owner and rotation plan; and avoid giving it administrative rights over the entire secret store. The bootstrap mechanism must also be included in the credential inventory.

### 6.2. Authorization by identity, environment, and action

A policy must express at least:

- Which workload is allowed to make requests.
- Which environment applies.
- Which resource or group of secrets can be accessed.
- Which actions can be performed: read, issue, renew, rotate, or administer policy.
- Time limits and additional conditions, if any.

The example below is an **illustrative policy model**, not the configuration syntax of a specific product:

```yaml
subject:
  workload: settlement-api
  environment: production
resource:
  credential_role: settlement-db-runtime
allowed_actions:
  - request_runtime_credential
constraints:
  target: settlement-db-production
  database_role: settlement_runtime
  credential_lifetime_seconds: 900
  maximum_continuous_authorization_seconds: 3600
```

The time values are examples for discussion only. Do not infer that every secret store enforces these fields or supports the corresponding limits. The integration contract must specify which component enforces each constraint and how it is tested.

A runtime policy should not permit modifying policies, reading root credentials, or rotating arbitrary accounts. Deployment identities, service runtime identities, and rotation identities must be separated according to responsibility.

### 6.3. Secret administration is a form of privilege

Someone who can modify a secret-reading policy can open a path for another identity to retrieve sensitive credentials. Someone who can replace a rotation connector can act directly on target accounts. Therefore, protecting the secret value by encryption alone is insufficient.

Changes to policies, authentication configurations, connectors, and issuing accounts should have privileged access controls, separation of duties, and change evidence. In scenarios requiring dual control, self-approval of one's own request must be prevented by the designed workflow.

## 7. How do credentials travel from the store to the application?

### 7.1. Choosing a distribution method based on the threat model

| Method | Common benefits | Risks or limits to address |
|---|---|---|
| Application calls API to fetch secret | Proactive handling of versions, renewals, and errors | Application must safely manage credentials in memory, clients, and retries |
| Agent or sidecar provides secret | Decouples part of authentication logic from the application | Internal communication, output files, and agent identity must be protected |
| Mounted or updated file | Suitable for applications that read config from files | File permissions, copies, reload mechanism, and update timing must be clear |
| Environment variables | Easy integration with some legacy applications | Can be exposed via diagnostics or child processes; updates typically require restarts |
| Proxy or broker | Can avoid delivering raw secrets to the client | Intermediary component needs HA, scoped permissions, and observability |

No method is automatically safe in every environment. For instance, a file with narrow permissions that gets included in an unprotected backup can still expose the secret. Nor are environment variables always readable by everyone; the risk depends on OS permissions, diagnostic tools, and deployment practices.

### 7.2. Treating credentials as sensitive data throughout usage

Do not pass secrets in command-line arguments if tools and the OS can expose them in process listings. Avoid writing responses containing secrets into logs, traces, error messages, tickets, or chat. Do not place files containing secrets into build images or source repositories.

Use only properly authenticated and protected channels. When connecting over TLS, the client must verify the server identity; disabling certificate verification as a "quick fix" undermines the very channel used to receive credentials.

Inside the application, minimize the number of copies and the retention duration of credentials. Do not promise that a secret has completely disappeared just because a variable goes out of scope: runtimes, memory dumps, or libraries may retain copies. Protecting the host, debug permissions, crash dumps, and diagnostic data remains essential.

### 7.3. Caching must be bound to validity limits

Caching can reduce latency and dependency on the secret store on every request. However, one must separate:

- How long the client retains a copy.
- The lifetime of the token used to call the secrets manager.
- The lifetime of the credential at the target.
- The lifetime of the approval or JIT grant.
- The lifetime of an already-opened session.

These durations are not synonymous. Expiration of a vault-reading token does not invalidate a retrieved password at the database. Clearing a cache does not close previously authenticated connections.

## 8. Integrated lifecycle from provisioning to offboarding

A credential needs a traceable lifecycle, rather than only a creation date and a password-change date.

| Stage | Actions required | Evidence to retain |
|---|---|---|
| Registration | Bind account, secret, target resource, owner, and consumer | Asset record, sensitivity level, initial approval |
| Permission setup | Restrict target permissions and credential retrieval policy | Approved policy, role changes, and test results |
| Issuance or usage | Authenticate principal, authorize, issue, or broker | Identity, decision, resource, duration, correlation ID |
| Renewal | Re-verify conditions and total duration limit | Renewal outcome, denial reason if any |
| Rotation | Change credential and update consumers per procedure | Version, target outcome, migrated consumers |
| Revocation | Block new issuance and invalidate related rights or credentials | Revocation execution result, scope of remaining live sessions |
| Offboarding | Remove unused mappings, revoke account, and clean up consumers | Owner confirmation, disabled account, no remaining dependencies |

Recording secret values is not necessary to produce this evidence. The audit store itself must also be protected because metadata can reveal infrastructure topology, accounts, or sensitive targets.

With a service account shared across multiple workloads, identifying which workload triggered an action can be harder, especially if target logs only record the account name. Separate credentials per consumer or per grant can improve traceability if the platform supports it, while still preserving the link between the originating identity and the issued credential.

## 9. Rotation: synchronizing changes across store, target, and consumers

### 9.1. Changing the value in the store alone is not enough

A successful rotation must ensure the new credential works at the target, authorized consumers have switched to it, and the old credential is no longer valid as planned. Updating only the value in the store may cause applications to fetch a password not yet applied at the target.

Changing only at the target may cause un-updated consumers to fail authentication. If two systems rotate the password concurrently, the final value in the vault may not match the active value.

Therefore, each credential needs a single rotation orchestrator, along with procedures for handling connectivity loss between steps. A timed-out job may have already changed the target; blind retries can trigger an unintended additional credential change.

### 9.2. Systems supporting two concurrent credentials

When the target supports multiple credentials or two accounts with controlled equivalent permissions, a transition window can be used:

1. Create the new credential with the exact required permission scope.
2. Verify the new credential using the minimal permitted operation at the target.
3. Publish the new version to designated consumers.
4. Monitor consumer cutover and handle existing connections.
5. Revoke the old credential after the agreed transition conditions are met.
6. Verify the old credential can no longer establish new connections.

The overlap window increases the number of valid credentials, so it must have bounds and an owner. Do not extend it indefinitely simply due to lack of visibility into a consumer.

### 9.3. Systems with only one active password

The two-credential workflow cannot be applied verbatim if an account only supports a single password. It may require coordinating a change window, updating configurations and connection pools, or migrating to another account model if the target permits.

The operational contract must answer:

- Which step changes the password at the target and which step updates the value in the store?
- If only one step succeeds, how is the actual state determined?
- Can consumers reload credentials without restarting?
- How many sessions are using the old credential, and do those sessions remain active after the password change?
- When is rollback permitted, and could rollback inadvertently restore a suspected compromised credential?

In incident response, restoring a compromised old password can reopen the attacker's access path. In that case, prioritize issuing a clean new credential and coordinating service recovery under the incident plan, rather than automatically reverting to the old secret.

### 9.4. Root credentials used for rotation must also be managed

Connectors authorized to change passwords or create accounts at the target typically carry substantial privilege. Their permissions must be constrained according to target capabilities, inventoried, monitored, and placed on their own rotation schedule. Do not store root credentials inside the application itself merely so the application can rotate its own password for convenience.

## 10. Revocation: TTL does not replace target verification

Revocation is a set of related operations, not a single button that takes effect across every component.

For example, when a workload is compromised:

1. Disable or restrict the workload identity to prevent new credential issuance.
2. Revoke tokens or sessions currently used to access the secret store, per platform capabilities.
3. Revoke issued credentials or rotate static credentials at risk of exposure.
4. Handle sessions, connections, derived tokens, or privileges created from that credential at the target.
5. Verify actual results and monitor post-revocation access attempts.

Not every platform supports each step in the same way. In particular, some self-contained tokens may continue to be accepted by the target until expiration if no corresponding revocation mechanism exists. For database passwords, changing the password may block subsequent logins without necessarily closing already-open connections.

Lease expiration also does not by itself prove that target-side permissions are invalidated. The revocation component may encounter network errors or insufficient permissions. One must distinguish "revocation requested," "orchestrator recorded expiration," and "target confirmed invalidation."

A JIT design must explicitly state what ends when time expires: permission to request the secret, permissions at the target, the proxy session, or all of those layers. Without verifying this, a 30-minute approval can yield a session usable for many hours.

## 11. End-to-end example: a reconciliation service accessing a production database

### 11.1. Context and constraints

`settlement-api` is a service performing reconciliation. It needs to read and update a specific set of business data; it does not need to create database accounts, grant roles, or alter database configuration. The support team occasionally needs to investigate production issues using separate read-only permissions.

The initial design had three issues: the service and support engineers shared one account, the password was copied across multiple deployment systems, and no owner was defined for orchestrating rotation.

The target design separates the two usage paths:

- **Runtime:** the `settlement-api` workload identity is allowed to request credentials for a restricted runtime role.
- **Human investigation:** engineers use personal identities, tickets, and JIT read access via PAM; they do not retrieve the service's runtime credential.

The business owner is responsible for validating data access needs. The database platform owner controls target roles. The secrets management team is responsible for the distribution and rotation mechanism under contract. The PAM team manages human privileged access paths and assigned sensitive changes.

### 11.2. Illustrative runtime flow

The following snippet is **pseudocode** illustrating control ordering; function names are not APIs of a specific library:

```text
function start_runtime_connection():
    identity = obtain_platform_workload_identity()

    grant = request_credential(
        identity = identity,
        role = "settlement-db-runtime",
        target = "settlement-db-production"
    )

    require grant.target_matches_expected_target
    require grant.has_sufficient_remaining_lifetime

    connection = connect_to_expected_database(
        credential = grant.credential,
        verify_server_identity = true
    )

    record_metadata_only(
        event = "runtime_connection_opened",
        grant_id = grant.audit_reference,
        target = "settlement-db-production"
    )

    schedule_refresh_or_reconnect_before_effective_expiry()
    return connection
```

The client must not blindly assume the returned credential is correct simply because the request succeeded. The API contract and authentication mechanism must protect response integrity; the application must also use the configured target endpoint and verify metadata actually provided by the system.

When refresh is due, if the request is denied because the workload is no longer authorized, the application should not keep reusing the old credential past the defined limit. Mechanisms to stop accepting work, close or replace connections, and report errors must be designed to match business characteristics.

### 11.3. Engineer investigation flow

The engineer requests time-bound read access accompanied by an incident ticket. PAM checks identity, policy, and approval. The investigation session uses a human-designated account or role with matching permissions; write or privilege-granting capabilities must not be included simply because the runtime account happens to exist.

Evidence must link the engineer, request, grant decision, access session, and database activity. If the target only sees a shared proxy account, there must be a sufficiently trustworthy supplementary correlation mechanism; one should not declare auditing complete merely because the proxy has login logs.

### 11.4. Scenario acceptance criteria

The service cannot read credentials of other environments. The runtime identity cannot modify policies or root credentials. Engineers cannot use the runtime path to bypass approval. Rotation verifies functionality at the database and consumer cutover capability. Upon revocation, new grants are blocked and target permissions are handled within the agreed time objective.

These are outcomes to be proven through testing, not merely through architecture diagrams.

## 12. Audit evidence and monitoring

### 12.1. Log decisions and outcomes, not secrets

A useful audit event might contain information like the following example. Field names are illustrative and all identifiers are dummy data:

```json
{
  "event": "credential_grant",
  "request_id": "req-demo-1042",
  "subject_type": "workload",
  "subject_id": "settlement-api-production",
  "target_id": "settlement-db-production",
  "credential_role": "settlement-db-runtime",
  "policy_revision": "revision-demo-17",
  "decision": "allow",
  "grant_reference": "grant-demo-804",
  "expires_at": "2030-01-10T08:15:00Z",
  "result": "issued"
}
```

Do not log passwords, private keys, bearer tokens, or full responses containing them. Even secret names or secret paths can be sensitive; choose identifiers appropriate to log viewers' access levels. Log filtering mechanisms should cover errors and traces, not only success paths.

Correlation IDs must be propagated and appropriately protected across components. A client-asserted `request_id` is not identity proof on its own; it only assists event correlation when paired with trustworthy logs and authentication mechanisms.

### 12.2. Signals to monitor

- Identities repeatedly requesting out-of-scope secrets or secrets in inappropriate environments.
- Secret reads or credential issuances spiking abnormally compared to workload behavior.
- Policy changes expanding read, issuance, or administrative permissions.
- Failed rotations, consumers still using old versions, or overdue credentials not yet handled.
- Failed revocation requests or target state mismatching orchestration state.
- Emergency access, manual checkouts, and connection attempts bypassing the proxy.

Do not treat every request spike as an attack. Deployments, autoscaling, or post-incident retries can produce similar signals. Alerts must include context so responders can distinguish operational events from signs of compromise.

### 12.3. Evaluating coverage

Useful metrics include the percentage of sensitive accounts with an owner, percentage of consumers using distinct identities, number of static credentials lacking rotation, time to target-verified revocation, and number of active exceptions. The percentage of "secrets in the vault" is a deployment metric, but it does not prove target permissions are minimal or that all access paths are controlled.

## 13. Operating when integration components fail

### 13.1. Secret store unavailable

Separate new issuance behavior from in-flight work behavior. When new issuance permissions cannot be verified, do not open a fallback path allowing secrets to be read via a shared administrative account. For in-flight work, continuing with a still-valid credential must fall within an approved policy, with bounds and observability.

If refreshing before the effective deadline is not possible, the application needs pre-designed behavior: stop accepting new work, perform bounded retries, transition to an unready state, or terminate processing per business rules. Do not extend cache lifetimes indefinitely to mask failures.

Retries should use backoff, jitter, and caps to prevent a fleet of instances from simultaneously overloading a recovering system. Wait times and retry limits must align with credential lifetimes and recovery objectives.

### 13.2. Desynchronization and backup restoration

A secret store backup may contain old credentials or older versions. Restoring a backup does not guarantee the target returns to the same state. After restoration, reconcile target state, rotation state, and consumers before resuming issuance of old values.

Recovery procedures must account for credentials revoked after the backup timestamp. Data restoration must not implicitly resurrect removed privileges. Keys protecting backups, access to copies, and recovery operations also fall within privileged access governance.

### 13.3. Emergency access

Break-glass paths must be prepared and rehearsed in advance. They must have an accountable owner, usage scope, logging mechanism, and post-use review. Credentials exposed or used during an emergency must be handled afterward per procedure, typically involving rotation and activity review.

Do not depend entirely on the very component that is failing if recovery requires access while that component is down. At the same time, the emergency path must not become the daily operational path out of convenience.

## 14. Integration testing before scaling

Testing should be conducted in an appropriate environment with test accounts and test data, where target permissions accurately reflect the intended model. A single successful secret retrieval proves only that the basic happy path works.

| Scenario | Outcome to verify |
|---|---|
| Workload with valid identity and role | Receives the right credential type and can perform only intended tasks |
| Workload in another environment | Denied even if the service name is identical |
| Runtime identity requests policy administration | Denied and generates an appropriate audit event |
| Approval or token expired | No out-of-scope issuance; existing session behavior verified separately |
| Rotation during active connections | Consumers cut over as designed; old permissions not inadvertently retained past deadline |
| Network loss mid-rotation | Actual state can be determined, controlled recovery occurs, no blind retries |
| Revocation of suspected compromised workload | New issuance blocked and both credentials and sessions checked at target |
| Secret store unavailable | No privilege-expanding fallback appears; alerts and service behavior match design |
| Client or server errors | Logs, traces, and error messages do not leak secret material |
| Backup restoration | Previously revoked old credentials are not inadvertently re-issued |

For each test, document preconditions, actions, component-level outcomes, and target-side evidence. If the objective is revocation within a specific time window, measure from the initiating event until the target actually rejects the access to be blocked.

## 15. Common design pitfalls

### 15.1. "We have a vault, so we don't need to review account permissions"

A vault protects and distributes credentials; account permissions are still enforced by the target. Roles must be reviewed and prohibited actions tested. A well-protected credential that carries broad permissions still causes severe impact if the workload is compromised.

### 15.2. "Secret-read TTL is the password TTL"

Secret-read tokens, caches, leases, passwords, and sessions are distinct objects. Specify which lifetime applies where and which mechanism actually invalidates access at the target.

### 15.3. "Having two systems rotate together is safer"

Two independent orchestrators can produce divergent state. Designate one orchestration owner per credential, with clear communication and state-reconciliation procedures.

### 15.4. "One service account for all workloads is easier to manage"

Shared accounts may simplify some initial steps, but they increase blast radius and obscure accountability. Separate by consumer or job scope when feasible; for exceptions, record owner, justification, expiration date, and compensating monitoring controls.

### 15.5. "Changing the password terminates all access"

Sessions or connections may continue existing depending on the target. Revocation must additionally handle that state when control objectives require it. Outcomes must be verified, not inferred from a rotation success message.

### 15.6. "Log entire requests and responses for easier auditing"

This can copy secrets into logs and numerous search, storage, and alerting systems. Audits should record enough metadata to explain decisions and outcomes while keeping authentication material out of observability channels.

## 16. Applying this to a real integration

When starting with a service or a group of accounts, first map existing access paths: principals, credentials, storage locations, target systems, actual permissions, and consumers. Select a scope with a clear owner and the ability to test rotation and revocation.

Next, designate the lifecycle orchestrator for each credential; design workload identities and integration component permissions; choose a distribution method matching the application's reload capability. Human and runtime access paths need separate policies, linked via the same resource record when investigation is required.

Before going into production, you must be able to answer with evidence: who can retrieve or use the credential, how far target permissions reach, what happens upon expiration, how rotation transitions consumers, and how revocation is verified. Only when these answers are clear do PAM and a secrets manager form an operable and auditable privileged access control chain.
