# Workload identity

An application needs an identity to read databases, fetch secrets, write backups, or deploy other components. The familiar implementation is issuing a long-lived password or access key and placing it in application configuration. Once a credential is copied, target systems often struggle to distinguish the legitimate application from someone holding that copy.

**Workload identity** is the practice of identifying and authenticating a running software entity based on an identity and context attested by a trusted platform. A workload may be a service, container, virtual machine, processing task, or pipeline job. Once recognized, the workload can receive time-bound credentials or permissions to perform authorized work.

In a Privileged Access Management (PAM) program, workload identity helps reduce reliance on long-lived secrets and clarifies which account or service is using elevated privileges. This value is realized only when identity, trust relationships, access permissions, and operational evidence are all designed properly. Short-lived tokens can still carry overly broad permissions, be stolen, or be issued to the wrong workload.

## 1. Learning objectives

After this lesson, you can:

- Distinguish workload identity from service accounts, credentials, and access permissions.
- Explain the chain of trust from the workload execution platform to target resources.
- Identify conditions that must be verified when accepting an identity proof.
- Design identity attachment and permission grants following least privilege.
- Recognize risks of metadata endpoints, stolen tokens, and overly broad federation relationships.
- Plan a workload's migration from long-lived secrets to managed identities.
- Specify logs, tests, and metrics needed to prove PAM controls.

This lesson uses a general model and does not assume every platform shares the same protocol, API, or revocation capability.

## 2. Identity, account, and credential

### 2.1. A workload is software performing work

Examples of workloads:

- An invoice generation service.
- An end-of-day report export job.
- A backup process.
- A virtual machine running an application.
- A deployment pipeline.
- An event-processing container.

An application name in a catalog does not by itself prove a running process belongs to that application. The platform needs a mechanism to bind execution to an authorized identity.

For example, a configuration label `application=invoice` helps organize resources, yet if any user can set that label themselves, the label is not strong enough to grant permission to read financial data.

### 2.2. A service account is an identity object attachable to a workload

A service account is typically an object representing a service within an identity management domain. Workload identity describes more broadly how a workload proves and uses an identity.

A service account may be used in multiple ways:

- The application holds a long-lived password for the account.
- The platform issues time-bound tokens to the workload bound to the account.
- A target system trusts proof from another platform and maps it to an internal account or role.

Therefore, using a service account does not automatically mean workload identity has been applied in a model that reduces long-lived secrets.

### 2.3. A credential is the means of proving identity

A credential or authentication proof may be:

- A signed token.
- A certificate and private key used in an authentication protocol.
- Temporary credentials issued by a service.
- Proof bound to a session or key that the workload must prove possession of.

An identity can remain stable across many deployments, while credentials change and expire. For a service with multiple replicas, instances may represent the service's logical identity while retaining distinct execution metadata for investigation.

Choose appropriate granularity. If all services share one identity, accountability and blast radius limits become weak. If persistent identities are created for every temporary token, the inventory becomes hard to manage without necessarily increasing control value.

### 2.4. Authentication does not replace authorization

Authentication answers: **Who does the system recognize the caller as?**

Authorization answers: **Which actions on which resources, under what conditions, is that identity allowed to perform?**

A successfully authenticated workload can still receive an access-denied result. Conversely, a very narrow authorization configuration has no value if identity proofs can be forged.

| Concept | Illustrative example | What not to infer |
| --- | --- | --- |
| Workload | Production invoice export job | Job name proves origin by itself |
| Identity | Logical identity of invoice export service | Every instance of it is allowed to do everything |
| Credential | Time-bound token or certificate | Short-lived credentials cannot be stolen |
| Permission | Read finalized invoice dataset | Successful authentication allows reading all tables |
| Trust policy | Conditions to accept proof from an issuer | Trusting an issuer means trusting every subject of that issuer |

## 3. Workload identity trust chain

A common model has the following components:

1. **Execution platform:** runs the workload and knows what configuration the workload was deployed with.
2. **Identity proof issuer:** attests to the workload's identity or context using a protected mechanism.
3. **Proof acceptor or broker:** validates the proof and maps it to an identity or permissions understood by the target system.
4. **Target resource:** enforces authorization decisions when processing requests.
5. **Monitoring and lifecycle management system:** records identity attachments, credential issuance, permission usage, and policy changes.

In a system, one component may cover multiple roles. Not every deployment has a separate token-exchange step.

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant P as Identity platform
    participant B as Acceptor / broker
    participant R as Target resource
    W->>P: Request proof for attached identity
    P-->>W: Time-bound, audience-scoped proof
    W->>B: Present proof
    B->>B: Verify source, validity, and trust conditions
    B-->>W: Credential or permission for target
    W->>R: Business request with target-accepted proof
    R->>R: Verify authentication and resource permissions
    R-->>W: Result or denial
~~~

Arrows do not create security by themselves. Each step relies on a concrete trust configuration:

- Who is allowed to attach identities to workloads?
- How does the platform recognize which process is requesting proof?
- Which issuers does the acceptor trust and which subjects does it allow?
- On which resources can the output credential be used?
- Who can change code, configurations, or identity distribution paths?

If an attacker is allowed to modify a legitimate workload, they can run code under a legitimate identity without forging token signatures.

## 4. The bootstrap trust problem

### 4.1. Removing secrets from source code does not solve everything

Moving a password from source code to an environment variable only changes where the secret sits. Moving it to a vault improves manageability, yet the workload still needs a way to authenticate to the vault.

Workload identity partially solves this problem by using platform attestation instead of an application-carried secret. For example, the platform can attest that a VM, task, or job was created within a specific scope and attached to a specific identity.

The question must be pushed to the root:

> What convinces the credential issuer that this request comes from an authorized workload rather than another process trying to borrow the identity?

Platform-layer credentials such as node keys, issuer keys, or agent certificates may exist. The goal is managing them at the appropriate trust boundary, not claiming the system has zero secrets.

### 4.2. Identity binds to platform attestation, not mere claims

A workload sending `service=payment` by itself is insufficient to receive payment service permissions. That claim must be bound to proof from a trusted source and conditions that cannot be arbitrarily self-asserted.

For example, conditions may involve:

- Management domain or trust domain.
- Account, project, or execution environment.
- Identity attached to the workload by the platform.
- Platform-attested namespace and runtime object.
- Repository, workflow, and deployment environment of an automation job.

These fields are trustworthy only when the issuer genuinely attests to them and the acceptor correctly understands their meaning. Not every field in a token is a suitable trust condition.

### 4.3. Permission to modify workloads is indirect identity usage

Someone without permission to read tokens directly can still seize a workload's privileges if they can:

- Modify code or configuration the workload will execute.
- Attach a production identity to a workload they control.
- Modify release pipelines.
- Add API-calling tasks inside a legitimate job.
- Swap images or artifacts trusted by the deployment process.

Therefore, PAM inventories and assessments must cover both workload administration paths and identity attachment paths. Protecting secrets at the target while ignoring deployment permissions leaves a critical privilege path open.

## 5. Common patterns

### 5.1. Execution-platform-managed identity

The workload runtime platform can supply temporary credentials for an attached identity. Applications use platform-supported mechanisms to receive and refresh credentials.

Points to check:

- Whether identity attaches at the host, task, or specific workload level.
- Which processes in the same environment can retrieve credentials.
- Who is allowed to attach, change, or use the identity.
- Whether credentials restrict audience and resources.
- Which credential source the SDK or library actually chooses.

If every process on the same host can retrieve the host's credential, the protection boundary is not individual applications on that host. Design environments and permissions to match the real boundary.

### 5.2. Federation between two trust domains

Federation lets a target system accept proof issued by another domain, per configured policy.

For example, a job running on an automation platform presents proof to a resource management system. That system grants deployment permissions only if the issuer, job identity, and environment all match.

Federation avoids copying long-lived target keys into the source platform. However, it shifts focus to trust policy quality. A policy that checks only the issuer while allowing any job from that issuer to receive production rights creates an overly broad trust scope.

### 5.3. Certificate-based identity and mutual authentication

An environment may issue short-lived certificates to workloads for connection authentication, such as mTLS.

Distinguish:

- Encrypted connection.
- Both sides authenticated per certificate policy.
- Identity inside the certificate accurately mapped.
- Business request authorized.

mTLS does not by itself decide which service can read data or invoke an administrative operation. Verifying the peer's exact identity and applying authorization policies still must be performed.

Short-lived certificates also do not automatically make private keys safe. Protect where keys are generated, stored, and used, and assess the impact if a host or agent is compromised.

## 6. Validating identity proofs

A signed-token model must check much more than whether a token “can be decoded”.

### 6.1. Core checks

| Component | Question to answer |
| --- | --- |
| Issuer | Is the issuer the configured and permitted source? |
| Signature | Is the signature verified with trusted keys and allowed algorithms? |
| Audience | Does audience contain the target this verifier is configured to accept? |
| Subject | Does the source identity match an approved workload or pattern? |
| Time | Is the proof valid per protocol and policy rules? |
| Context | Do environment, workflow, tenant, or required attributes match? |
| Mapping | Which target identity and permissions does this proof map to? |
| Usage constraints | Are anti-misdirection conditions or proof-of-possession checks required? |

Not all formats share the same claims or verification rules. Use libraries and procedures supported by the protocol and platform; the table above is a set of design questions.

### 6.2. Audience is not a permission list

Audience describes the intended recipient per the semantics of the issuing and verifying systems. It does not replace scopes, roles, or resource policies.

A token meant for a credential broker should not implicitly be accepted by a data API. Likewise, an ID token used for an authentication flow is not automatically a valid access token for an arbitrary API.

Recipients must verify the right proof type and intended purpose. Ignoring this distinction easily leads to cross-system token confusion.

### 6.3. Subjects must be sufficiently narrow

Conceptual policy example:

~~~yaml
# Conceptual model; not direct configuration for a specific provider.
trusted_source:
  issuer_ref: approved-ci-issuer
  required_subject: repo:finance/invoice-service:environment:production
  required_audience: production-identity-broker
  required_context:
    deployment_environment: production

mapping:
  target_identity_ref: invoice-deployer-production

authorization:
  allowed_resource_refs:
    - deployment/invoice-service/production
  allowed_actions:
    - publish_approved_release
~~~

This policy still needs verification that the source genuinely protects that environment and subject. If unauthorized people can still create jobs carrying the same context, exact string matching alone does not protect adequately.

When patterns must be used instead of exact values, document the covered entity set clearly and test denied cases that look similar. Avoid broad wildcards on repositories, namespaces, or environments without controllable justification.

### 6.4. Do not build a naive token verifier

Common mistakes:

- Only decoding the payload and reading `sub`.
- Accepting any algorithm arbitrarily proposed by the token.
- Skipping issuer or audience checks.
- Trusting an arbitrary key URL taken from untrusted token data.
- Allowing overly wide clock skew tolerances to mask clock issues.
- Accepting expired tokens when the token issuer experiences an outage.

Verification key sources must originate from trusted configuration. Key updates, caching, and handling new keys must follow platform-supported mechanisms; do not turn self-declared token info into authority to fetch keys from arbitrary addresses.

## 7. Designing least privilege permissions

### 7.1. Separate identity boundaries

Design typically starts by separating:

- Production from other environments.
- Services with different functions.
- Runtime permissions from deployment permissions.
- Data read permissions from administrative permissions.
- Routine tasks from special recovery tasks.

Separate identities are not always needed for every single process. Choose boundaries meaningful for accountability, blast radius, and operable policy.

For instance, an invoice API only needs to read and write records per business functions. A deployment job can update the service version without needing to read invoice contents. Sharing an identity across both workloads mixes two very different privilege classes.

### 7.2. Short-lived permissions do not mean least privilege

Two independent attributes:

~~~text
Duration permissions can be used
            and
Scope of permitted actions / resources
~~~

A short-lived token carrying system-wide administrative permissions can still cause major impact the moment it is exposed. Conversely, a long-lived credential with narrow permissions still creates persistence risk and hard-to-control copies.

Design must reduce both duration and scope per actual need. Also factor in the workload's ability to request new credentials: a hijacked process can keep requesting fresh tokens if it retains identity rights.

### 7.3. Permission to create or use identities is also a privilege

The following operations belong in the PAM model:

- Creating workload identities.
- Attaching identities to applications or execution resources.
- Editing trust policies.
- Granting permissions to target identities.
- Modifying trusted source code, artifacts, or pipelines.
- Reading or controlling environments capable of retrieving credentials.

Change approvals, time-bound administrative rights, separation of duties, and evidence retention may be required for these actions. For continuously running automated workloads, human approval per token fetch is generally unnecessary; place controls on configuration, issuance conditions, and permission lifecycles.

## 8. Protecting credentials at runtime

### 8.1. Bearer tokens can still be copied

If possessing a token suffices to use it, anyone obtaining the token can act within the token's scope while it remains accepted.

Time-bound tokens narrow part of the exploitation window, yet do not prevent:

- A compromised process immediately using the token.
- Tokens leaking via logs or error messages.
- Someone with memory or filesystem read access extracting the token.
- An actor controlling the workload continuously requesting fresh tokens.

Some models support token binding or proof-of-possession, though not every credential should be assumed to have that property.

### 8.2. Metadata endpoints and local credential sources

A platform may deliver credentials via a local endpoint or agent. Examine:

- Which workloads can reach the endpoint.
- Whether the application has flaws allowing external control of server-side requests.
- Whether boundaries exist between workloads sharing a host.
- Whether network and platform configs block unintended access.
- Which identity and scope the returned credential carries.

If an application can be tricked into sending arbitrary requests to the credential source, keeping credentials out of config files is still insufficient protection.

Specific measures depend on the platform. Evaluate metadata protections, workload isolation, and application request handling; do not rely on an endpoint being “internal-only” as sole security proof.

### 8.3. Libraries can pick the wrong credential source

A credential lookup chain may try multiple sources such as static config, environment variables, user profiles, and platform identity. Actual order depends on the library.

A common migration risk is an application succeeding while still using an old key from an environment variable. The deployment team thinks workload identity works because API calls do not fail.

Verify the effective identity using secret-free logs or metadata, and check and remove old credential sources per plan. Do not infer the authentication source merely from success.

### 8.4. Do not log credentials for troubleshooting convenience

Never write raw tokens, auth headers, private keys, or secret values to logs. With structured tokens, payloads may also contain sensitive data even without encryption.

For reconciliation, log:

- Logical identity ID.
- Normalized issuer.
- Accepted target resource or audience when appropriate.
- System-provided issuance event ID or correlation ID.
- Timestamp, outcome, and denial reason.
- Workload instance or version.

These fields also require appropriate access control and retention periods. Do not dump all claims into logs simply because you omitted the token signature.

## 9. Lifetimes, refresh, and revocation

### 9.1. Multiple lifetimes exist in a single flow

A federation flow can involve:

1. Source proof lifetime.
2. Exchanged credential lifetime.
3. Resource session or connection lifetime.
4. Policy and identity metadata cache duration.

These lifetimes do not automatically match. Source proof expiring does not necessarily terminate output credentials or established connections immediately.

Understand each component's behavior before committing to revocation timelines in runbooks.

### 9.2. Refresh must tolerate errors while preserving control boundaries

An operational design typically needs:

- Refreshing before expiration with an appropriate buffer.
- Staggering refresh times so all instances do not call simultaneously.
- Bounded retries with exponential backoff per supported mechanism.
- Reliable clock synchronization.
- Measuring credential issuance errors and time remaining before expiration.
- Avoiding duplicating refresh logic across multiple layers if libraries already handle it properly.

If the credential issuer is temporarily down, valid existing credentials may continue to be used per system behavior and policy. Never extend the validity of expired credentials or skip checks merely to keep a service running.

Applications must handle authentication failures gracefully: report errors properly, shed load, or pause tasks per business requirements. Silently falling back to a long-lived administrative key breaks control objectives.

### 9.3. Stopping new issuance and terminating existing permissions are two tasks

When revoking access:

- Block the workload from receiving new credentials.
- Revoke or reduce permissions at the target per platform capability.
- Handle issued tokens, sessions, or connections if mechanisms exist.
- Isolate the workload or host when needed.
- Check secondary identities and alternative access paths.
- Confirm via evidence that new operations are denied.

Rotating an issuer's signing keys is not a universal substitute for revoking one workload. It can cause wide impact and still requires understanding key caching, verification, and active sessions.

## 10. Integrating with PAM and inventory

### 10.1. Workload identity can complement vaults

There are at least two common directions:

- The workload uses its identity to retrieve a secret needed for a legacy system.
- The workload uses its identity to receive dynamic credentials or directly access a supporting resource.

In the first direction, the target secret still exists. It must still be inventoried, scoped, and rotated; eliminating the vault auth secret does not make the database secret disappear.

In the second direction, manage dynamic credential lifecycles and issuance policies. Permissions to issue credentials or edit issuance policies can be very critical privileges.

### 10.2. Information to keep in the inventory

| Information group | Examples |
| --- | --- |
| Logical identity | Service, owner, environment, stable identifier |
| Trust source | Issuer, trust domain, execution platform |
| Attachment method | Which deployment object receives the identity, who can change it |
| Acceptance conditions | Subject, audience, required context, trust policy version |
| Target identity | Mapped account, role, or principal |
| Permissions and resources | Permitted actions, target resources, conditional limits |
| Credentials and sessions | Type, issuance mechanism, configured lifetime, refresh method |
| Revocation | How to stop new issuance, handle existing permissions or sessions |
| Evidence | Deployment, issuance, denial, and permission usage events |

Do not store a persistent account record for every token. Issuance events can be logged and tokens or sessions linked to the identity per platform capability, while the inventory retains persistent configurations and relationships.

### 10.3. Audit evidence for machine access

For human administrators, session recording can be one source of evidence. For workloads, evidence usually comes from credential issuance events, API logs, resource activity, and configuration changes.

A useful reconciliation chain is:

~~~text
Approved change
    -> deployed workload version
    -> attached identity
    -> accepted proof
    -> granted permissions
    -> operations on resource
~~~

Correlation capability may be incomplete on some platforms. Document gaps and source quality clearly rather than claiming full traceability merely because systems have logs.

## 11. Migration plan from long-lived secrets

### Step 1: Map dependencies

Identify workloads, environments, resources, current credentials, owners, and all shared consumers.

Check infrequent tasks like recovery, end-of-period exports, and manual operational jobs. If only the main flow migrates, the old secret may still be required by an unknown consumer.

### Step 2: Choose identities and permission boundaries

Design identities for runtime, deployment, or recovery as needed. Define minimum permissions and exact resources.

For instance, a report export job only reads approved datasets and writes to its target area. It does not need permission to edit authorization policies or create new accounts.

### Step 3: Configure trust relationships

Select managed issuers, acceptance conditions, and target identity mappings. Define who can modify those conditions.

Store configurations via reviewable change workflows. A wildcard change in a trust policy can expand privileges dramatically without touching resource policies.

### Step 4: Integrate retrieval and refresh

Use platform-supported mechanisms, avoiding custom application token handling unless necessary.

Test:

- Fresh startup.
- Refresh across multiple cycles.
- Temporary connectivity loss to issuer.
- Key or certificate rotation per supported process.
- Scaling across multiple instances.
- Running long enough to exceed initial credential lifetime.

A single API test right after startup does not prove refresh works.

### Step 5: Test allowed and denied cases

Do not check only “can read data”. Verify wrong workloads or contexts do not receive permissions.

Separate authentication errors from authorization errors so you know which policy actually blocked the request.

### Step 6: Controlled traffic or task cutover

Observe effective identity, authentication errors, and business outcomes. Set stop criteria and approved recovery plans.

If old credentials must remain during transition, document scope, owner, end date, and usage evidence. Avoid letting fallback mechanisms persist indefinitely.

### Step 7: Revoke old secrets and reconcile

Once all consumers have migrated:

- Disable old credential usability per target process.
- Inspect configuration sources and distribution locations to remove managed copies.
- Monitor errors from undiscovered consumers.
- Confirm the application does not fall back to old credential sources.
- Update inventory, runbooks, and evidence.

Do not claim full revocation merely from deleting one environment variable on one deployment version.

## 12. Example: invoice export job

### 12.1. Before migration

The `invoice-export` job runs in production. A long-lived access key is placed in configuration to read invoice data and write output files.

Issues:

- Staging used to share the key.
- The key has read permissions across more data areas than needed.
- Unknown which copies remain in old configurations.
- Resource logs record only the shared account, complicating job distinction.
- Key rotation depends on updating multiple locations.

### 12.2. Target design

~~~text
Workload:
  invoice-export, production

Source identity:
  dedicated identity attached to production job

Trust relationship:
  approved issuer
  subject matches production job
  audience matches acceptor
  only production environment maps to target identity

Target permissions:
  read finalized invoice dataset
  write to invoice-export output area
  no policy or account modifications

Operations:
  time-bound credentials
  supported refresh mechanism
  permission issuance and target operation logs
  runbook for stopping new issuance and handling active sessions
~~~

The staging workload uses a separate identity and permissions. It cannot receive production credentials despite sharing the same source code.

### 12.3. Required tests

| Test | Expected result | Evidence |
| --- | --- | --- |
| Valid production job reads permitted data | Succeeds | Effective identity and target operation logs |
| Staging job requests production permissions | Denied | Denial event matching environment or subject condition |
| Proof meant for another recipient | Denied | Audience check failure at appropriate verifier |
| Valid identity reads out-of-scope resource | Denied | Resource authorization logs |
| Job runs across multiple credential cycles | Continues operating via valid refresh | Event chain and business results |
| Block new issuance for job | Receives no new credentials | Issuance logs and retries after block timestamp |
| Use old credential after revocation per target mechanism | Denied per defined behavior | Target logs, noting session or cache bounds if any |

If a negative test fails due to a network error before reaching the verification point, it cannot yet be used to prove identity policy blocked the request. You must know how far the request traveled and which component made the decision.

## 13. Operations and incident response

### 13.1. When signs of token exposure appear

Do not simply wait for the token to expire. Determine:

- Which identity the token or credential belongs to.
- Where it leaked and whether the workload remains attacker-controlled.
- Whether new credentials can still be requested.
- Which resources and actions may be impacted.
- Whether other downstream tokens or sessions were created from that proof.
- Which mechanisms are needed to isolate, reduce permissions, or terminate sessions.

Retain appropriate evidence, yet do not copy live valid tokens into ordinary tickets.

### 13.2. When the issuer or broker fails

Distinguish:

- Workloads without a credential yet.
- Workloads holding a valid credential.
- Workloads needing refresh while the issuer is down.
- Target resources unable to verify proof due to key or config issues.

Each situation may behave differently. Runbooks must rest on actual system lifetimes and capabilities. Avoid an “emergency” mechanism bypassing checks for all workloads, as that opens permissions precisely when observability is weakest.

If an organizationally approved emergency access path exists, it needs dedicated scope, duration, owner, and evidence; it should not hide inside automatic application logic.

### 13.3. When the execution platform is compromised

Workload identity relies partly on platform trustworthiness. If an attacker controls a node, agent, or platform admin rights, they may access credentials or issue requests under the workload identity, depending on architecture.

Remediation may require:

- Isolating affected infrastructure.
- Blocking identity attachment or issuance from that scope.
- Rotating or revoking relevant platform credentials.
- Reviewing permission grant events and target operations.
- Restoring workloads from trusted sources.

Simply swapping application tokens while leaving a compromised environment intact usually fails to remove the root cause.

## 14. Control metrics

Metrics must have explicit denominators and scopes.

### 14.1. Percentage of workloads migrated

~~~text
In-scope workloads verified to use managed identities
/
Total workloads identified for migration in scope
~~~

“Verified” should cover effective identity, refresh mechanism, and old credential status. Having new config alone is insufficient.

### 14.2. Trust policy posture

Track:

- Trust relationships without clear owners.
- Overly broad subject or environment conditions.
- Target identities shared across inappropriate boundaries.
- Policies lacking negative tests.
- Policy changes lacking review evidence.

No single count of wildcards fully reflects risk; understand which entities wildcards cover and what permissions they can receive.

### 14.3. Issuance and refresh health

Track credential issuance errors, refresh errors, latency, clock errors, and spikes. Cross-reference with business outcomes to avoid cases where credentials issue successfully yet apps still cannot access needed resources.

### 14.4. Revocation capability

Measure and drill the time from a block decision until:

- New credentials cannot be obtained.
- New target operations are denied.
- Old sessions or connections are handled per control objective.

Milestones may differ. Reporting “instant revocation” when only issuance was blocked is misleading.

## 15. Design practice exercise

A system has three workloads:

- `orders-api` running continuously in production.
- `orders-deployer` deploying new versions from a pipeline.
- `orders-recovery` running only during data recovery.

Currently all three share one account with permissions to read data, modify services, and administer a storage area.

### Requirements

1. Propose identity boundaries for the three workloads.
2. Document purpose, owner, environment, and resources for each identity.
3. Describe proof sources and conditions for each workload to receive permissions.
4. List people or systems able to modify workloads or attach identities.
5. Design deny tests for wrong environment, subject, and resource.
6. Describe refresh handling and behavior when the credential issuer is down.
7. Specify how to block new issuance and handle already-granted permissions.
8. Plan revocation of the old shared account or credential.

### Reference explanation guide

- `orders-api` needs runtime business data permissions, not deployment permissions.
- `orders-deployer` needs deployment rights scoped to its assigned service, not default access to read customer data.
- `orders-recovery` needs activation workflows, recovery scope, and separate evidence; it should not be deemed redundant merely for running infrequently.
- Permissions to edit pipelines or attach production identities must be treated as indirect privilege usage paths.
- Trust conditions must accurately distinguish workloads and environments while relying on attributes protected by trusted sources.
- Refresh must be tested past the initial credential lifetime.
- Revoking old credentials proceeds only after checking all consumers and preparing incident response.

The exercise passes when the design explains not only who succeeds in accessing, but also why wrong workloads or contexts are denied and what evidence must be verified.

## 16. Self-check questions

**1. Does workload identity mean the system has zero secrets?**

No. It can reduce long-lived secrets applications must manage themselves. Platforms, issuers, or legacy targets may still use keys, certificates, and secrets requiring protection.

**2. Is a token with a valid signature sufficient to grant permissions?**

No. Verify issuer, audience, validity, subject, context, and mapping policies, then enforce permissions at the resource.

**3. Why can short-lived tokens still pose major risk?**

They can carry broad permissions, be used immediately upon exposure, or be continuously re-requested if the workload remains compromised.

**4. Does audience replace resource access permissions?**

No. Audience validates the intended recipient per authentication mechanics. Read, write, or administrative permissions on resources must be granted and enforced separately.

**5. Why must permissions to modify workloads be included in PAM assessments?**

Someone able to edit code or configs can make the workload perform actions under a legitimate identity. This is an indirect privilege usage path.

**6. How do you know an application has genuinely switched away from an old key?**

Verify effective identity, credential source used, operation across refresh cycles, and outcomes after the old credential is revoked per plan.

**7. Does blocking new token issuance terminate all access immediately?**

Not necessarily. Output credentials, issued tokens, caches, or connections may remain valid per separate mechanisms. Runbooks must identify and test those limits.

## 17. Application checklist

- Workloads in scope have clear identities and owners.
- Production, runtime, deployment, and recovery boundaries are appropriately assessed.
- Issuers and verification key sources are configured as trusted.
- Proofs are validated for exact type, issuer, audience, subject, and validity.
- Trust relationships cover only necessary workloads and contexts.
- Resource permissions are restricted to actual tasks.
- Identity attachment and workload modification permissions are governed as privileged paths.
- Credentials do not enter logs or inappropriate stores.
- Refresh mechanisms and issuer outages have been tested.
- Deny tests exist, not only success tests.
- Old credentials have a revocation plan and completion evidence.
- Inventories, logs, and runbooks describe the issuance and permission usage chain.

Workload identity establishes the foundation for software to receive permissions via attested identity, rather than relying on a long-lived secret copied across many places. In PAM, that foundation must pair with least privilege, trust relationship management, runtime environment protection, and evidence across the entire access lifecycle.
