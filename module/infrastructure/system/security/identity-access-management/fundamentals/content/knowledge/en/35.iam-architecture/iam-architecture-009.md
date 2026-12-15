# Directory boundary — The directory boundary in IAM architecture

## 1. An account record always belongs to a specific scope

A directory organizes information about objects such as users, groups, devices, or service accounts. In IAM architecture, the **directory boundary** helps determine which information falls within the directory's management scope, who has permission to read or modify that information, and which systems are permitted to rely on it.

For example, two enterprises both have an account named `admin`. Those two records do not inherently represent the same subject or carry the same privileges. To understand which account is being referenced, one needs the source directory, namespace, and corresponding linking rules.

The directory boundary also determines the blast radius when an admin account, connector, or identity data is compromised. An application that only needs to read display names yet is granted permission to modify all groups in the directory can impact far beyond its intended function.

In this article, directory boundary is an architectural analysis lens. Specific enforcement mechanisms depend on the product: an LDAP directory, Active Directory Domain Services, a cloud directory, or an application-managed identity store do not share identical boundary models merely because all store users and groups.

## 2. Distinguishing boundary types

| Boundary type | Question to answer | Example |
|---|---|---|
| Namespace | Within what scope is an object identifier meaningful and unique? | Pair of source directory and object ID |
| Data | Who may see which objects and attributes? | Application reads only permitted profile fields |
| Administration | Who may perform which changes on which scope? | Helpdesk may reset login methods for one group of accounts |
| Source of authority | Which component decides the final value of an attribute? | HR decides employee status; application decides its own business permissions |
| Trust | Which systems accept evidence or data from this directory? | IdP uses attributes to issue claims to applications |
| Security and isolation | Where can an incident or admin in one scope affect? | High-level admin privileges can cross internal delegated zones |

These boundaries are related but not identical. A group or container can help organize data, filter queries, and delegate administration without creating independence from higher-level administrators of the system containing it.

For example, splitting accounts into two folders `production` and `test` does not automatically guarantee a directory admin cannot modify both. To assess isolation, inspect effective permissions, inheritance mechanisms, service principal rights, operational accounts, and recovery paths.

## 3. A directory is not synonymous with an IdP or authorization system

### 3.1. Directory stores data, IdP issues evidence

A directory can be an account and attribute source for an IdP. The IdP executes authentication flows, manages sessions, or issues protocol assertions. One product can integrate both, yet in terms of responsibility one must distinguish who stores state from who may assert what about a subject.

A directory synchronized into two IdPs does not automatically give tokens from both IdPs the same trust scope. Receivers must still check configured issuers, audiences, and linking rules. One cannot accept a token merely because an email in the token matches an email in an internal directory.

### 3.2. Directory groups are inputs, not complete authorization decisions

A group can be used to assign roles or feed attributes into policies. However, the target system still must decide which actions on which resources that role allows. Identical group names `Administrators` across two directories should not automatically map to the same internal admin privileges.

Permissions to edit membership or modify attributes used by policies can constitute indirect privilege-creation rights. If `department=finance` permits approving payments, an account allowed to edit its own `department` has a path to influence authorization decisions. Boundary analysis must include write rights on these inputs, not only account creation or deletion.

## 4. Namespaces and linking keys across multiple directories

### 4.1. Do not use human-readable names as global keys

Usernames, emails, display names, or object paths can change due to lifecycle events and product mechanisms. An account that is migrated, renamed, or recreated may no longer share the same source identifier even when displayed details look identical.

A conceptual reference model might store:

```json
{
  "source_directory_ref": "workforce-directory-a",
  "source_object_id": "object-demo-1042",
  "target_directory_ref": "saas-directory-b",
  "target_object_id": "object-demo-9077"
}
```

These values are dummy data illustrating mapping, not standard field names across all directories. Mappings must bind to the exact objects on both sides, be created by an authoritative workflow, and be protected against arbitrary modification.

If two directories both have `object-demo-1042`, that string alone is insufficient to conclude the two objects are the same. Keep the source namespace in lookups and storage. If an account is deleted and another person later reuses the old email, do not automatically link the new person to the old account's data and permissions.

### 4.2. Directory IDs, SCIM, and federation subjects

Integration layers can use different identifiers. A record ID in the source directory does not necessarily equal the SCIM resource `id` in the target system or the `sub` in an OIDC assertion. Each layer needs a mapping contract rather than assuming every place uses the same identifier.

In SCIM, `id` is assigned by the service provider and is stable and never reassigned per the schema definition. `externalId` is provided by the client and interpreted within the client's provisioning domain, so it should not be treated as a namespace-free global key. [RFC 7643, Section 3.1 — Common Attributes](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

When an application receives federated identity, the subject must be interpreted within the verified issuer's scope. At the data layer, tenant can also form part of the key or access condition depending on the system model. Real boundaries must be expressed in keys and server-side checks, not merely in variable names.

## 5. Organizational boundaries do not automatically create security isolation

### 5.1. Active Directory Domain Services example

In AD DS, forests, domains, and organizational units serve different roles. Microsoft describes the forest as the security and administrative boundary for objects across domains within the forest, whereas a domain is an administrative scope for objects. Two domains inside the same forest should not be treated as completely independent systems against all incidents or forest-wide privileges. [Microsoft Open Specifications — Forest and domain terminology](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-lsad/31ca2a31-0be4-4773-bcef-05ad6cd3ccfb).

OUs are useful for organization and delegating administration, yet separating OUs does not substitute for designing forest boundaries when independent isolation is required. Microsoft's logical structure design documentation also separates choosing forest/domain boundaries from building OUs to delegate management. [Microsoft Learn — Designing the Logical Structure](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/designing-the-logical-structure).

This is an AD DS example. Forest/domain/OU naming or semantics should not be applied verbatim to every cloud directory or other LDAP store.

### 5.2. Cloud directories and tenants example

A separate tenant can establish an independent directory administrative and configuration scope depending on the product. For instance, Microsoft Entra documentation describes separating tenants to isolate management of directory objects, directory roles, and related controls, while also noting the administrative overhead of multi-tenant architectures. [Microsoft Learn — Resource isolation with multiple tenants](https://learn.microsoft.com/en-us/entra/architecture/secure-multiple-tenants).

However, when connecting tenants via multi-tenant apps, guest accounts, federation, or connectors, permissions allowed to cross must be re-analyzed. An app holding broad write permissions in both tenants can become a shared blast-radius path even though data is stored separately.

Also distinguish directory security boundaries from application business-data boundaries. An application sharing an IdP across multiple customers must still enforce resource isolation per tenant itself. Conversely, having two directories does not automatically make a shared business database secure if the API queries the wrong tenant.

## 6. Reading and writing data across boundaries

### 6.1. Read permissions must be limited by object and attribute

A colleague-finder app may need only reference IDs and display names, not account recovery data or all privileged groups. Read permissions must be restricted at the data-providing service, while also limiting responses, exports, and logs in the receiving application.

With LDAP queries, search bases or filters help scope searches by purpose yet do not replace ACLs and permissions of the querying identity. If the connector account can still read the entire directory, a bug or query modification can exceed the intended scope. Values inserted into queries must be handled through proper APIs and escaping mechanisms rather than directly concatenating untrusted input into query expressions.

With an application-managed directory projection, a conceptual query might be:

```sql
SELECT object_id, display_name
FROM directory_projection
WHERE directory_ref = :trusted_directory_ref
  AND tenant_ref = :authorized_tenant_ref
  AND object_id = :requested_object_id;
```

This is a hypothetical table example, not an AD DS or SCIM schema. Values `trusted_directory_ref` and `authorized_tenant_ref` must come from authenticated, authorized server-side context. Naming a parameter "trusted" creates no trust if the application still uses raw tenant values sent by the client without verification.

### 6.2. Write permissions must be evaluated by impact

An illustrative least-privilege matrix:

| Integration principal | Expected read access | Expected write access | Permissions not to be inferred |
|---|---|---|---|
| Directory lookup app | Displayable profiles and fields | No directory writes needed for lookup feature | Reading all attributes or modifying memberships |
| SaaS account provisioning connector | Source attributes within sync scope | Target fields and accounts granted for management | Changing trust configuration or granting privileged directory roles |
| Helpdesk | Data needed to resolve support requests | Delegated operations on a specific group of accounts | Operations on all high-level administrators |
| Audit job | Information needed for reconciliation | No writes needed in reporting function | Auto-modifying permissions when discrepancies are found |

The matrix is meaningful only when checking effective permissions. A role named "Reader" does not guarantee read-only if the subject also receives write rights from another group, app-only permissions, or a broader shared credential.

Operations must be protected on both transport and endpoint: authenticating calling services, scoped permissions, credential management, and audit. Placing a connector inside the internal network does not make all its operations valid.

## 7. Sync, replication, and federation cross boundaries differently

| Mechanism | What is transmitted or accepted | Control points |
|---|---|---|
| Replication | Data replicas per directory mechanism | Replicated dataset, replica permissions, and administrative paths |
| Provisioning or sync | Objects and attributes mapped to target | Scope, source of authority, connector permissions, and revocation handling |
| Federation | Authentication evidence or claims issued by a party | Issuer, audience, keys, trust level, and permission mapping |
| API lookup | Data requested at call time | Read permissions by field, tenant, and purpose |

Federation does not necessarily copy passwords or the entire directory. Conversely, having account sync does not automatically establish a trust relationship allowing all assertions from the source system to be accepted. Mechanisms can be combined, yet each mechanism's impact must be described separately.

### 7.1. Source of authority per attribute

A target account might draw display name from the source directory, employee status from HR, and business permissions from application owners. Define which party manages each field, which changes may be written back, and how conflicts are resolved.

If two connectors write the same field without precedence rules, data can oscillate or be overwritten. If that attribute drives permissions, sync bugs become authorization issues rather than mere profile display glitches.

Do not let a partner directory decide internal admin roles solely by sending a group name or a claim resembling a role name. Cross-boundary mapping must constrain which subjects, attributes, and permissions that source is allowed to assert.

### 7.2. Revocation must be measured at the target system

An account disabled in the source directory may still have an active account, membership, or session in the target application if the revocation flow has not finished running. Measure lag and verify results per obligation: removing permissions, disabling accounts, revoking credentials, or handling sessions per system capabilities.

Do not treat sending a sync event as proof permissions have expired. Retries, mapping errors, or unresponsive target APIs can prolong mismatches between the two sides.

### 7.3. Avoid turning source errors into bad bulk changes

A query returning empty due to a permission error or an incomplete source read should not automatically be interpreted as all users having been deleted. Sync flows must distinguish valid snapshots from collection errors, enforce controls on high-volume changes, and preserve reconciliation capability.

When narrowing mapping scopes, stale data in targets does not necessarily vanish automatically. Understand how connectors represent dropping attributes, clearing values, or retaining existing values. Data boundary changes require readback verification at receiving systems, not just editing source configuration.

## 8. A design scenario with employees and partners

Suppose an enterprise has an employee directory, while partners sign in from their own IdPs to access a collaboration portal. The enterprise wants partners to view only documents of granted projects and not administer the employee directory.

A design can separate responsibilities as follows:

1. The employee directory remains the source of internal accounts under the HR lifecycle.
2. Federation accepts only configured partner sources verified per protocol.
3. The application or platform creates local links for external identities per the chosen model, keeping source namespaces explicit.
4. Project permissions are managed by the enterprise where authority resides; an arbitrary role name sent by the partner is not taken directly as admin privilege.
5. Collaboration portal APIs check project membership, tenant, and action on specific documents.
6. Offboarding workflows handle local permissions and active sessions per policy.

The key point is that trusting a partner to authenticate an account does not mean granting the partner permission to modify the internal directory or grant arbitrary resource permissions. If the enterprise gives a shared connector broad write rights on both sides, that connector must be evaluated as a component capable of crossing that boundary.

## 9. Operations, monitoring, and recovery

### 9.1. Inspect boundary-crossing paths

During design reviews, inspect not only user permissions but also high-privilege roles, integrated applications, sync accounts, admin servers, credentials, and recovery rights. An account lacking privileges in the directory UI can still affect data if it controls connectors or underlying storage infrastructure.

Replicas, exports, and backups also have their own data scope and access controls. Copying data to another store creates an additional place to protect; strict ACLs on the source do not make exports automatically inherit all of those controls.

Separating directories while sharing one unrestricted admin credential across everywhere preserves a shared blast-radius path. Likewise, separating production and test while letting test apps write to production undermines the original isolation goal.

### 9.2. Observing privilege-creating changes

Monitor changes to admin roles, sensitive memberships, app permissions, connector configs, attribute mappings, and trust configurations. Audit trails should show the acting subject, target directory, change type, outcome, and necessary correlation data.

For sensitive data, log only what is needed for investigation; avoid logging credentials or full profiles. Multi-directory reports also need restricted viewing access, because an aggregate dashboard can inadvertently become a way to read data beyond original boundaries.

### 9.3. Recovery must preserve mappings and permission state

When recovering a directory or connector, reconcile identifiers, mappings, and data versions. An old backup may contain previously revoked accounts or invalid memberships. A service having started does not equate to access state being accurately restored.

Plans should include owners, post-recovery verification capability, and handling for changes occurring after the backup timestamp. Emergency access mechanisms must be prepared and controlled upfront so they do not create unmonitored admin paths when a directory fails.

## 10. Check your understanding

**Are two accounts with the same email in two directories automatically the same person?**

No. Source, namespace, and linking rules must be verified. Matching email alone is not enough to merge permissions or account data.

**Does separating accounts into two OUs guarantee isolation from all higher-level administrators?**

No. OUs can serve organization and delegation, yet effective permissions and the security boundaries of the containing product must be evaluated. In AD DS, OU separation should not substitute for forest-level isolation requirements.

**Does accepting sign-in from a partner IdP mean the partner gets to administer the internal directory?**

No. Authentication trust, directory admin rights, and resource permissions are distinct decisions requiring explicit bounds.

**Is a source account being disabled enough to assert all SaaS permissions have expired?**

Not yet. Sync flows, target state, credentials, and corresponding sessions must be checked per each system's contract.

**What should a well-designed directory boundary express?**

Object namespaces, authority per attribute, read and write permissions, administrator capabilities, and crossing sync or trust flows. When these factors are enforced and observable, boundaries support isolation, least privilege, and auditing across the entire IAM architecture.
