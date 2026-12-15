# Defense in depth

## 1. Layered defense in IAM

**Defense in depth** is the strategy of combining multiple layers of control so that a single flaw or bypassed mechanism does not immediately lead to the loss of all protection. In IAM, these layers cover identity creation, authentication, session management, authorization, resource access, privilege usage, detection, and recovery.

NIST describes defense in depth as a strategy combining people, technology, and operational capabilities to establish barriers across multiple layers. Therefore, the number of security products is not an adequate measure of defense in depth. [NIST Glossary: Defense-in-depth](https://csrc.nist.gov/glossary/term/defense_in_depth).

For example, an organization has MFA, yet its application allows any signed-in user to read documents belonging to any customer. MFA makes certain account-takeover paths harder, but it does not fix object-level authorization bugs. A valid user or a hijacked session can still access out-of-scope data if the backend does not check permissions.

Layered design adds appropriate checkpoints: verifying sessions, checking permissions by resource and tenant, restricting workload permissions, recording sensitive actions, and maintaining the ability to revoke access. Layers must complement each other along concrete attack paths.

## 2. Starting from resources and harm paths

Before selecting a control, identify the assets to protect and what can happen if IAM is misused.

| Objective of unauthorized behavior | A possible path | Controls to consider |
|---|---|---|
| Account takeover | Leaked credentials, phishing, weak recovery | Appropriate authentication, recovery protection, anomaly detection |
| Reuse a stolen session | Leaked token or cookie | Session protection, validity limits, revocation, and re-evaluation |
| Read another customer's data | Changing tenant or resource ID | Object-level authorization, tenant binding, data isolation |
| Self-escalate privileges | Editing roles, groups, or privileged credentials | Scoped permission governance, delegation controls, approvals |
| Move laterally to other systems | Over-privileged workload or shared secrets | Workload identity, narrow permissions, segmentation, and secret management |
| Erase trails and maintain access | Disabling logs, creating new credentials | Protected audit logs, change monitoring, and response |

Not every incident follows the same sequence. An attacker might start with a password, but could also start with a service account, an authenticated session, or abused administrative permissions. Protecting only the sign-in screen misses other entry points.

For each harm path, ask three questions: which layer blocks first, which layer remains effective if the first layer fails, and what evidence enables detection or recovery? You do not have to assume the first layer will definitely fail, but you must know what the system still has to rely on.

## 3. Four objectives of control layers

Defense in depth encompasses multiple operational objectives:

| Objective | Example in IAM | Limitations to understand |
|---|---|---|
| Prevention | MFA, permission checks, scope limits | No single mechanism stops every type of attack |
| Blast-radius containment | Tenant isolation, least privilege, time-bound privileges | Damage can still occur within legitimate permission scope |
| Detection | Auditing, IAM change alerts, behavioral analysis | Logging does not automatically mean someone or a system responds |
| Response and recovery | Session revocation, credential rotation, restoring approved configuration | Must know the latency and which access paths remain un-invalidated |

A system might detect a compromised account yet lack a way to terminate active sessions. In that case, the detection layer has value, but the response path is missing. Conversely, very fast revocation capability is hard to use without signals telling you whom to revoke and where.

These objectives connect into an operational loop: detection provides the basis for response; response limits damage; recovery restores the system to a controlled state; lessons from incidents improve prevention layers.

## 4. Identity and authentication layer

The first layer is not merely choosing a login method. It also includes identity sources, account provisioning workflows, authenticator enrollment, recovery, and account lifecycle.

**Provision to the right subject.** Accounts should tie to an authorized subject, an accountable unit, and a clear status. When someone leaves the organization, there must be a process to terminate permissions rather than waiting for the account to become inactive naturally.

**Authentication aligned with sensitivity.** MFA, including phishing-resistant methods where appropriate, helps reduce the risk of relying solely on an easily stolen credential. However, entering a password twice or pairing a password with a secret question does not automatically form two independent factors.

**Protect alternative paths.** If the primary path requires strong authentication but the helpdesk can reset access using public information, attackers may choose the recovery path. Adding a new MFA method, changing a recovery email, or issuing recovery codes needs corresponding controls and audit trails.

**Reduce automated abuse.** Rate limiting, password spraying detection, and responses that avoid account enumeration can help protect login. Account lockout mechanisms must also consider the risk of being exploited to deny service to legitimate users.

A useful check is listing every path that creates or restores login capability: SSO, local accounts, recovery, new devices, API keys, and support accounts. The weakest path can become a way around stronger layers.

## 5. Post-login session and token layer

A successful login is only the start of a session. A stolen cookie or bearer token can allow session usage without re-entering a password on every request.

Controls to consider include protecting tokens in transit and at rest, validating protocol issuer and audience, limiting lifetime, controlling refresh tokens, terminating sessions, and re-authenticating for sensitive operations.

In cookie-based web applications, `Secure`, `HttpOnly`, and `SameSite` configurations must fit operational flows. They serve distinct goals: `HttpOnly` does not prevent all impacts of XSS, and `SameSite` does not replace all CSRF protections across every browser architecture and flow.

Do not write access tokens, refresh tokens, or session cookies into logs. Do not place tokens in URLs when doing so can expose them via history, telemetry, or intermediate components.

Revocation design must answer specific questions:

- When an account is locked, can existing application sessions still be used?
- When a refresh token is revoked, how long do already-issued access tokens remain valid?
- When permissions are removed, does the backend look up current permissions or keep using old claims until expiration?
- When a WebSocket or background job has already started, where are security state changes enforced?

Short-lived tokens help limit certain windows of unauthorized use, but do not replace detection, authorization, or session handling mechanisms. You must know precisely to what extent revocation is supported by the platform.

## 6. Authorization layer across functions, objects, and tenants

Authentication answers how the subject proved their identity. Authorization decides which actions the subject may perform on which resources within which scope.

An API must distinguish at least:

1. Function-level permission, such as reading or deleting reports.
2. Object-level permission, such as report `report-41`.
3. Tenant, project, or organization scope owning the object.
4. Active conditions, such as membership status, grant expiration, or step-up authentication requirements.

OWASP recommends deny-by-default configuration and checking permissions on every protected request. Checks must align with the object and business logic, not merely confirm that the caller is signed in. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Java pseudocode example for a reporting service:

```java
ReportView readReport(VerifiedPrincipal principal, ReadReportRequest request) {
    TenantContext tenant = tenantAccess.requireActiveMembership(
            principal.id(), request.tenantId());

    Report report = reports.findByTenantAndId(tenant.id(), request.reportId())
            .orElseThrow(NotFound::new);

    authorization.requireAllowed(
            principal, tenant, "report:read", report.resourceDescriptor());

    accessConditions.requireSatisfied(principal, tenant, report);
    return report.toView();
}
```

The types and methods are illustrative components, not library code to run verbatim. Identity verification happens before constructing `VerifiedPrincipal`. The tenant requested by the client must be validated; it does not automatically become a tenant the user is permitted to use.

The backend checks permissions before returning data. Tenant filters on queries prevent accidentally fetching another customer's report. These two mechanisms support each other, yet a tenant-scoped query is insufficient if the caller has not been granted permission within that tenant.

Hiding delete buttons in the UI, using unpredictable UUIDs, or restricting page navigation via menus does not replace authorization. Users can call APIs directly, and a valid account can still request out-of-scope actions.

## 7. Data, workload, and internal access layer

Beyond the API layer, data still needs protection through architecture-appropriate mechanisms: database permission scopes, row-level security, separate schemas, separate databases, or other isolation measures.

A data layer can limit the impact of application bugs if it genuinely enforces constraints that the application cannot arbitrarily bypass. If a single database credential holds full privileges and is used for every request, that layer may fail to contain consequences when the workload is compromised.

Row-level security also requires proper configuration of database roles and tenant context. Do not assume every role is constrained equally; special privileges or improper connection handling can nullify the intended effect. With connection pools, tenant context must be set and cleared per unit of work.

Workload identities should be separated by function or required scope. A report-reading service does not implicitly need permission to modify IAM configuration; a worker processing tenant A does not implicitly need to read tenant B's secrets. Broadly shared credentials expand the blast radius when a component is compromised.

Private networks, segmentation, or mTLS can control connection paths and service identities. They do not by themselves prove an end user has permission on a resource. When a service calls on behalf of a user, the relationship between the application actor, the subject, and effective permissions must be preserved, rather than treating all internal calls as all-powerful.

Encryption at rest and in transit protects against specific threat scenarios. If a legitimate application already has decryption rights and then returns the wrong data, encryption at rest does not fix that authorization bug. Thus, clarify which threats each layer protects against.

## 8. Privileged administration and IAM change layer

An account authorized to modify policies can change how every other layer behaves. Therefore, administrative permissions over IAM, logs, secrets, deployment systems, and backups must be evaluated separately.

Measures may include dedicated administrative accounts, time-bound privilege grants, narrow scopes, approvals for sensitive changes, separation of duties, and recording usage justification.

Do not monitor only role-assignment operations. Editing a role definition, adding members to a privileged group, minting credentials for a powerful application, or changing an admin's recovery settings can all create new access.

Separation of duties must be reflected in enforcement mechanisms. One person should not be able to create a request, self-approve it, and erase the trail if the governance model requires cross-checks. Two accounts controlled by the same person or the same compromised system are not necessarily two independent parties.

Emergency recovery accounts need an accountable owner, credential protection, usage monitoring, and periodic review. They must not become everyday accounts or unbounded exceptions to every policy.

Deployment paths also fall within this scope. If CI/CD credentials can modify authentication middleware, expand roles, and disable auditing, multi-layer user protection can be nullified through the pipeline. Permissions to alter security code and configuration must be accounted for in the trust model.

## 9. Detection, response, and recovery are real layers

Auditing should cover meaningful events: anomalous logins, authentication method changes, permission grants and revocations, credential creation, privilege usage, sensitive exports, and notable denial decisions.

An event should help determine who acted, which tenant and resource were affected, what the outcome was, and which policy or permission formed the basis. For delegated calls, actor and subject should be distinguished.

Logs must be protected from modification or deletion by the very principal being monitored within the design scope. Merely writing files on an application host where a compromised application account can wipe them diminishes the audit layer's value.

Do not turn logging into a secret store. Minimize sensitive data, control who can read logs, and maintain traceability via event IDs or request IDs.

An illustrative response sequence:

```mermaid
flowchart LR
    A[Detect anomalous identity usage] --> B[Verify and determine scope]
    B --> C[Block or restrict related access]
    C --> D[Revoke sessions and handle credentials]
    D --> E[Inspect remaining permissions and access paths]
    E --> F[Restore approved state]
    F --> G[Reconcile and improve controls]
```

Revoking a session does not guarantee that newly created attacker credentials have been removed. Changing a password also does not automatically revoke every API key, consent, or group-assigned permission. Related persistence mechanisms must be inspected.

Restoring from backup must preserve the effect of newer security decisions when necessary. Do not restore an old configuration snapshot and inadvertently re-open locked accounts or known compromised credentials.

## 10. Multiple layers do not equal multiple independent mechanisms

A design can look multi-layered yet rely on the same flawed assumption.

| Seemingly layered design | Shared weakness | How to re-evaluate |
|---|---|---|
| Frontend and backend both read a client-supplied role | Both trust unverified data | Backend must obtain principal and permissions from trusted sources |
| Two APIs both check only the token signature | Both lack tenant and object authorization | Enforce permissions close to resources, keeping specific scope |
| Two reset steps both rely on the compromised email | Single shared recovery control | Re-evaluate recovery evidence and workflow |
| Gateway checks permissions, but backend has a bypass path | All protection relies on an assumed path | Protect internal paths and identity contracts at the backend |
| Backups and logs can both be deleted by one privileged account | Single administrative failure point | Separate permissions and verify appropriate recoverability |

Absolute independence is not always feasible. The goal is to recognize dependencies and prevent a single misconfiguration, credential, or bypass path from disabling all layers simultaneously.

Do not multiply assumed failure probabilities to declare a system secure without evidence of independence. Two layers sharing the same misconfiguration typically do not fail independently of one another.

Diversity also carries costs. Adding multiple inconsistent policy sets can create gaps, slow revocation, or obscure effective permissions. You can use centrally managed policies enforced at multiple points, provided those enforcement points protect the right resources and handle results consistently.

## 11. Verifying by assuming one layer stops protecting

Layered testing should follow scenarios within authorized environments and scopes. The goal is to confirm remaining layers perform properly, not to arbitrarily disable production controls.

| Test assumption | What to observe |
|---|---|
| A valid user session exists | Still cannot read out-of-scope resources |
| User changes tenant or object ID in request | Backend and data layer maintain proper scope |
| Client calls endpoint directly without UI | Authorization is still enforced |
| Gateway is no longer the only path to backend | Remaining paths reject forged context or missing checks |
| A workload credential is used outside normal need | Scope limits impact and telemetry aids detection |
| A privileged account is suspended | Related sessions, tokens, and permissions are handled per designed limits |
| Policy or risk service is unavailable | Actions requiring mandatory conditions are not automatically allowed |
| Application operator attempts to modify security logs | Log protection measures hold per chosen model |
| Configuration restored from backup | Does not unintentionally resurrect revoked permissions or credentials |

For dependency failures such as policy service outages, a clear degradation policy is needed. Certain functions might use valid cached decisions within approved limits; sensitive actions needing mandatory conditions without sufficient evidence must not execute. Do not default everything to Allow just to preserve availability.

Conversely, do not design every operational failure to lock out all recovery capability. Emergency administrative paths must be separately controlled and verified, with small scope and appropriate monitoring.

Evidence can include access results, decision logs, session state, effective permissions, and time from revocation to enforcement. A label saying "MFA enabled" or "audit enabled" does not prove all protected access paths are covered.

## 12. Operating multiple layers without creating excess permissions

Each layer should have an objective, owner, scope, dependencies, and verification method. For example:

| Layer | Specific objective | Operational evidence |
|---|---|---|
| Authentication and recovery | Reduce unauthorized identity takeover | Testing login and reset paths, method-change events |
| Sessions and tokens | Limit session duration and usage | Revocation results, audience checks, validity limits |
| Authorization | Allow actions only on granted resources | Permission tests by persona, tenant, and object |
| Workloads and data | Limit impact if a component is compromised | Credential scope, isolation results, database permissions |
| Privileged administration | Control high-impact changes | Approvals, privilege expiration, change logs |
| Detection and recovery | Identify and handle unauthorized access paths | Handled alerts, recovery drills, and reconciliation |

Prioritize based on realistic harm paths and resource impact. A small tenant does not necessarily need the same tool count as a large platform, yet still needs to know who has access, where permissions are enforced, and how to terminate access during an incident.

Useful indicators include coverage of authentication and recovery paths, ability to block out-of-scope access, actual revocation latency, time to detect sensitive permission changes, and recovery test outcomes. Number of firewalls, MFA prompts, or log volume alone does not prove defense in depth.

Defense in depth in IAM succeeds when one layer reduces entry likelihood, another restricts permitted actions, another maintains resource boundaries, and operational capabilities detect and remediate whatever slips through. Quality lies in how layers coordinate and which dependencies are controlled, not in repeating the exact same check multiple times.
