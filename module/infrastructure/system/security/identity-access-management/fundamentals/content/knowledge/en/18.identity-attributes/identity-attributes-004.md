# Group attribute — Group attribute in identity management

## 1. What does a group attribute tell us?

Lan is an employee in the invoice-processing group and the accounting-system deployment project group. When Lan signs into an application, the application may receive or look up information about Lan's groups. This information is an input for evaluating permissions, but it does not by itself answer which invoices Lan may read, edit, or approve.

A **group attribute** is an attribute representing membership relationships between an identity and one or more groups. A group can gather users by organizational unit, project, operational duty, granted access, or a system-managed criterion.

In a simple model:

```text
Identity: Lan
Groups:
  - Invoice processing group
  - Accounting project group
```

To use this in IAM, the system needs to know more than group names:

- Which group is being referenced and which administrative domain does it belong to?
- Which source confirms Lan is a member?
- Is that relationship direct, inferred through another group, or rule-computed?
- What point in time does the evidence reflect?
- Which policy translates group information into resource permissions?

This lesson focuses on the group attribute as an identity attribute. Learners should know how to represent, exchange, verify, and manage it across federated authentication, account provisioning, and authorization. Do not treat a string array named `groups` as an entire permission-management system.

## 2. Distinguishing group, group attribute, role, and permission

| Concept | Meaning | Example |
| --- | --- | --- |
| Group | An entity gathering members together | Southern accounting staff group |
| Membership | Relationship of an identity belonging to a group | Lan is a member of the southern accounting group |
| Group attribute | Representation of an identity's group relationships | List of group identifiers in a verified profile |
| Role | A set of responsibilities or capabilities in an application | Invoice approver |
| Permission | Action permitted within a resource scope | Approve tenant A invoices under a limit |
| Group claim | Group info placed by an issuer into a token or assertion | Claim holding group identifiers received by the app |
| Tenant | Customer or organizational isolation scope in an app | Enterprise A in the invoicing platform |

A group can be mapped to a role, but the two concepts are not identical. A project group might exist purely for collaboration. An accounting group might be used across multiple applications, while each application assigns different permissions under its own policies.

Example:

```text
Group g-invoice-reviewers
  -> approved mapping
  -> role invoice-reviewer
  -> permission to read and comment on tenant A invoices
```

This chain has at least three independently mutable parts: group membership, group-to-role mapping, and the role's permission set. Investigating permissions requires examining all three.

Conversely, if an application states "everyone in the Finance group is an administrator," it is placing a very broad policy on an organizational group. Having a group name matching a department does not prove all members need the same privilege level.

## 3. Group attributes are typically multi-valued

One person can belong to multiple groups simultaneously. Therefore, a group attribute usually needs to represent a set of memberships, not a single text field.

An internal representation could be:

```json
{
  "subjectKey": {
    "issuer": "https://login.example.test",
    "subjectId": "user-145"
  },
  "groupKeys": [
    {
      "authority": "company-directory",
      "directoryId": "directory-a",
      "groupId": "g-invoice-reviewers"
    },
    {
      "authority": "company-directory",
      "directoryId": "directory-a",
      "groupId": "g-accounting-project"
    }
  ]
}
```

This is an illustrative self-defined application model, not a mandatory schema of OIDC, SCIM, or any specific provider. `subjectKey` and `groupKeys` only carry security value when constructed from trusted sources after appropriate verification and mapping steps.

Several characteristics need to be specified:

- Is membership interpreted as an unordered set?
- Which rules compare identifiers?
- Can a source return duplicate entries?
- Does the array represent direct groups, inferred groups, or both?
- Is the list complete for the scope required by the policy?

Do not concatenate groups into a string and check with substring matching:

```text
Data: "invoice-admin-assistant,project-member"
Flawed check: whether the string contains "invoice-admin"
```

A longer name containing the same substring does not prove membership in the admin group. Checks must rely on typed elements and exact identifiers per the data contract.

## 4. Group identifiers must be separated from display names

A directory may have a group:

```text
groupId: g-204
displayName: Finance
```

Display name serves humans; identifier serves entity linking. Designs should use a stable identifier guaranteed by the source for the group, adding source context if the identifier is only unique within a scope.

| Value | What can it be used for? | What needs checking |
| --- | --- | --- |
| Display name | Human display and search | Can be renamed or duplicated |
| Group identifier | Referencing groups in policies | Uniqueness scope and lifecycle |
| Group path | Locating within a management hierarchy | Does moving the group change the path? |
| Source or directory name | Distinguishing group domains | Is the source trusted by the app for this permission? |
| Application tenant ID | Limiting permission scope | Is there an approved mapping from directory to tenant? |

### 4.1. Renaming should not accidentally change permissions

If group `g-204` is renamed from Finance to Accounting, an identifier-based mapping keeps the relationship to the same entity. A name-based policy could break or accidentally match another group carrying the old name.

However, a new name may reflect a change in the group's purpose. Stable identifiers prevent technical breakage on rename, but they do not replace reviewing whether the group is still appropriate for the permission.

### 4.2. Deleting and recreating is not implicitly the same group

If an old group is deleted and a new group with the same name is created, treat it as a new entity unless governance processes have confirmed and re-granted the mapping. Do not automatically transfer privileges just because the new name matches the old name.

Verify the directory's commitments regarding identifier stability and reuse. An application should not assume every system shares the same lifecycle rules.

### 4.3. The same groupId in two sources can be two different groups

```text
Internal source / directory A / groupId 204
Partner source / directory B / groupId 204
```

These two keys must not be merged just because the `204` portion matches. An internal key may need to combine authority, directory, and groupId; actual structure depends on where the source guarantees uniqueness.

## 5. What information does membership evidence need?

A list of groups on a profile does not by itself state how trustworthy or fresh it is. When a system uses groups for authorization, it should manage evidence supporting the decision.

Example of an internal lookup result:

```json
{
  "subject": "company-directory/user-145",
  "group": "company-directory/directory-a/g-invoice-reviewers",
  "membershipResult": "MEMBER",
  "membershipMode": "DIRECT",
  "observedAt": "2026-11-26T02:00:00Z",
  "source": "approved-membership-resolver",
  "evidenceRef": "membership-check-582"
}
```

These fields are also illustrative application conventions. `observedAt` is when the system observed or received membership evidence per the defined contract, not automatically when the membership was created.

Key information includes:

1. **Subject:** evidence belongs to the exact identity making the request.
2. **Group and source:** exact group in a trusted domain.
3. **Derivation mode:** direct or including transitive relationships.
4. **Freshness:** whether the evidence meets the operation's requirements.
5. **Result scope:** confirming one specific membership or listing the entire group set.
6. **Status:** whether a conclusion can be drawn or data is missing.
7. **Traceability:** ability to investigate the source and relevant policy version.

A field named `trusted: true` sent by a client does not make data trustworthy. Trust must come from processing boundaries: which component is authorized to produce evidence, where it fetched it, and what it verified.

### 5.1. Three distinct outcomes

For the question "Does Lan belong to the approver group?", distinguish:

| Outcome | Meaning | Usage |
| --- | --- | --- |
| MEMBER | Membership confirmed per required semantics | Can satisfy a policy condition |
| NOT_MEMBER | Sufficient evidence to conclude not in target group | Does not satisfy member condition |
| UNKNOWN | Inconclusive due to error, missing scope, or inadequate data | Handle per policy for missing evidence |

A complete, valid list lacking the target group can prove NOT_MEMBER within that scope. A truncated list or timeout error does not have the same meaning.

Conversely, not every decision needs to load all of a user's groups. If a trusted service confirms the exact membership a policy requires, that confirmation may suffice for that condition.

## 6. Attribute sources and propagation paths

A system may obtain memberships from a directory, application database, entitlement management system, or synced data. The responsible source for each group type must be specified.

An illustrative propagation path:

```mermaid
flowchart LR
    D["Group management source"] --> P["Sync or membership resolution"]
    P --> I["Identity provider"]
    I --> T["Token or session"]
    T --> A["Application verifies and authorizes"]
    P --> Q["On-demand membership lookup"]
    Q --> A
```

The diagram shows two ways to supply information: embedding data in tokens or looking it up via a component trusted by the application. A system may use both, but it must know when each kind of evidence is accepted.

For example, a project group managed in a collaboration system may be suitable for granting read access to project docs. A production administration group needs its own owner and approval process. Do not import all groups from every source and treat them as having equal authority.

If two sources conflict, a pre-designed resolution rule is needed. "First responder wins" or "union all groups from every source" can grant unintended permissions.

## 7. Static, dynamic, and nested groups

### 7.1. Static groups

Memberships are added or removed directly by an authorized person or system. It must be known who is permitted to change members and on what basis.

For example, group `invoice-reviewers` has members approved by the workflow owner. That a directory administrator can edit the group does not mean every edit is business-authorized.

### 7.2. Dynamic groups

Memberships are computed from an expression over other attributes. Conceptual example:

```text
Employee is active
AND department = "Accounting"
AND employmentType = "Employee"
```

This is a business-descriptive expression, not syntax of a specific product.

The trustworthiness of dynamic groups depends on both edit rights for the rule and edit rights for the input attributes. If users can edit their own department and this dynamic group grants payment approval rights, a self-escalation path can emerge.

Microsoft's implementation documentation also highlights controlling write permissions on attributes used in dynamic group rules. [Microsoft Entra — Dynamic membership groups](https://learn.microsoft.com/en-us/entra/identity/users/groups-dynamic-membership)

Dynamic groups may be evaluated asynchronously. That an HR profile changed does not prove membership has immediately updated across all applications.

### 7.3. Nested groups

Suppose:

```text
Lan is a direct member of Accounting-South.
Accounting-South is a member of Invoice-Reviewers.
```

If policies and data sources support transitive inference, Lan may be evaluated as an indirect member of Invoice-Reviewers. If a policy accepts only direct membership, that chain does not satisfy the condition.

It must be clearly defined:

- Are nested groups evaluated?
- Are there limits on group types or domains an inference path may traverse?
- Does the resolver handle cycles and resource bounds?
- If resolution cannot complete, how does it report UNKNOWN?
- Is the membership path recorded so administrators can explain permissions?

A valid path confirmed by a trusted source can prove transitive membership. However, failing to find a path in a prematurely aborted traversal does not prove non-membership. In particular, do not use an incomplete result to conclude a user is absent from a restricted group.

There is no universal rule that every token, directory, and application expands nested groups the same way. Integration contracts must state the exact semantics of the group set received.

## 8. Turning membership into authorization decisions

Membership is a fact. Permission is the result of applying policy to subject, action, resource, and required conditions.

### 8.1. Mapping to roles

An application can manage an explicit mapping:

| Trusted group | Application tenant | Granted role | Scope |
| --- | --- | --- | --- |
| directory-a / g-invoice-readers | tenant-a | invoice-reader | Read tenant-a invoices |
| directory-a / g-invoice-reviewers | tenant-a | invoice-reviewer | Comment on tenant-a invoices |
| directory-a / g-invoice-approvers | tenant-a | invoice-approver | Request approval per policy |
| directory-b / g-invoice-readers | tenant-b | invoice-reader | Read tenant-b invoices |

The approver group satisfies only part of the conditions. The action may still be constrained by invoice state, monetary limits, relationship to the creator, or authentication session requirements.

A member of multiple groups can receive multiple roles. However, one should not assume final permissions are always the union of all permissions: the system may have separation-of-duties constraints or explicit deny rules. Policy combination rules must be defined instead of letting behavior emerge accidentally in code.

### 8.2. Using groups as an attribute in ABAC

Example application policy:

```text
Allow requesting approval if:
  - identity is active;
  - valid membership exists in mapped approver group;
  - invoice belongs to the granted tenant;
  - approval requester is not the invoice creator;
  - amount is within the requester's limit;
  - membership evidence meets freshness requirements.
```

This approach places groups alongside other attributes instead of letting them decide every permission. NIST describes ABAC as evaluating attributes of subjects, objects, operations, and potentially environment against policies. [NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)

### 8.3. Organizational groups vs. resource-shared groups

"Lan belongs to the accounting department" and "Lan's project group has been shared document X" are two distinct relationships. In the sharing case, besides membership, the group must also hold access to that specific resource.

```text
Lan belongs to group Project-A
AND document X is shared with Project-A with read permission
=> Lan can read X under this policy
```

Membership in Project-A does not automatically grant read access to every document in the enterprise. The resource relationship must be tracked as well, not just the user's group set.

### 8.4. Separation of duties

If an invoice creator also belongs to the approver group, policy can still forbid them from self-approving invoices they created. Group rights do not override an object-level constraint.

Sensitive conflicts may need checking both when granting membership and when executing operations. Checking only at group-addition time can miss later changes to resources, duties, or other granted permissions.

## 9. Group attributes in SCIM

SCIM serves identity exchange and management across systems. Two representation directions must be distinguished:

- The `groups` attribute on a User resource describes the groups the user belongs to.
- The `members` attribute on a Group resource describes the members of the group.

RFC 7643 specifies `User.groups` as a read-only attribute; membership changes are performed via the Group resource per its contract. The schema itself does not define business permissions derived from membership. [IETF — RFC 7643, Sections 4.1.2 and 4.2](https://www.rfc-editor.org/rfc/rfc7643.html#section-4.1.2)

Example of a Group resource returned by a server:

```json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:Group"
  ],
  "id": "g-invoice-reviewers",
  "displayName": "Invoice Reviewers",
  "members": [
    {
      "value": "user-145",
      "$ref": "https://directory.example.test/scim/v2/Users/user-145",
      "display": "Lan"
    }
  ]
}
```

In the example, `id` is the group identifier and `members[].value` references the member identifier at the SCIM service. `displayName` and `display` aid human readability; applications must use appropriate identifiers and sources to link entities.

Do not take the JSON example as proof that every connector syncs groups the same way. Integrations must check supported resource types, which groups are synced, membership representation capabilities, and latency.

If an application also has local groups, ownership must be defined: which groups are externally managed, which are application-managed, and where changes are canonical. If an external source owns membership and the application edits the same data locally, the next sync may revert state or cause conflicts.

A common mistake is trying to edit `groups` like an ordinary user profile attribute and assuming permissions were granted. Membership changes must be verified on the right resource and re-read from the state accepted by the service.

## 10. Group attributes in tokens and assertions

An identity provider may include memberships in a token or assertion so the application does not have to query the directory on every request. The issuance and consumption contracts for this information must be checked.

### 10.1. Do not assume all groups claims share a schema

OIDC Core does not require every ID token to include `groups` in its standard claims set. Receiving group data depends on integration contracts and configuration. [OpenID Connect Core — Claims](https://openid.net/specs/openid-connect-core-1_0.html#Claims)

At the same time, one should not claim `groups` is always an entirely ad-hoc claim name: RFC 9068 specifies a groups claim for the JWT access token profile and references SCIM attribute representation. [IETF — RFC 9068, Section 2.2.3.1](https://www.rfc-editor.org/rfc/rfc9068.html#section-2.2.3.1)

Therefore, an application needs to know exactly what it receives:

| Item to agree upon | Example question |
| --- | --- |
| Message type | ID token, access token, SAML assertion, or UserInfo response? |
| Attribute name | Claim named `groups` or another configured name? |
| Data type | Array of identifiers, array of objects, or custom structure? |
| Semantics | Direct groups or expanded groups? |
| Scope | All groups or only groups selected for the app? |
| Source | Which directory manages the groups? |
| When data is too large | Is truncation signaled, paginated, or backed by a lookup mechanism? |

Do not convert every structure to strings and run a single search function. The parsing layer must validate schema and build an internal model with clear semantics.

### 10.2. Right token for the right recipient

ID tokens serve the client in an OIDC authentication flow; APIs receive access tokens under a resource-protection contract. Do not substitute an ID token for an API access token just because it conveniently carries a groups claim.

Before using claims, the receiver must verify the token or assertion per the applicable protocol and profile, including valid issuer, audience, expiration, and required conditions. Decoding the payload to see `groups` does not perform those checks. [Microsoft identity platform — Tokens and claims overview](https://learn.microsoft.com/en-us/entra/identity-platform/security-tokens)

An access token is also not required to always be a JWT that the client may interpret freely. Only use processing defined for the token the system receives.

### 10.3. A valid signature does not prove membership is still current

Signatures verify messages under the protocol's trust model. They do not cause data copied into a token to update automatically when the directory changes.

For example, a token issued while Lan was in the approvers group can still carry that group after Lan has been removed. Applications need freshness and revocation policies aligned with action risk.

Additionally, an issuer trusted to authenticate a user is not necessarily trusted to assert that the user is an application administrator. Authority scope for groups and permission mappings must be approved separately.

## 11. Membership freshness and revocation

A change at the source may traverse multiple components before affecting access decisions.

Example hypothetical timeline:

| Time | Event |
| --- | --- |
| 09:00 | Lan receives a token containing the approver group |
| 09:05 | Owner removes Lan from the group in the directory |
| 09:07 | Application's sync receives the change |
| 09:08 | Lan sends a request using the token issued at 09:00 |
| 09:30 | Old token expires per example configuration |

If the application relies solely on claims in the token, the sync updating at 09:07 might not affect the 09:08 request. If the application enforces querying the updated source for approval operations, the outcome can differ.

These timestamps only illustrate two authorization paths; they do not describe timing guarantees of any product.

### 11.1. Token issuance time is not necessarily membership observation time

An identity provider may issue tokens from previously synced data. A brand-new token can still carry stale memberships if an intermediate source has not updated.

Thus, "newly issued token" and "membership recently confirmed at authoritative source" must be kept separate. If an action has tight freshness requirements, you must know which timestamp is used and what the source can commit to.

### 11.2. Mechanisms to manage propagation lag

A system can combine:

- Appropriately short-lived tokens or sessions.
- Membership lookups for sensitive actions.
- Cache refreshes or change-event invalidations.
- Session and permission revocation at the application.
- Permission checks immediately before high-impact operations.
- Reconciliation to catch missed events or delayed syncs.

No single mechanism covers every path. For instance, removing membership does not automatically delete an independently granted local role; invalidating a login session does not prove all outstanding access tokens are rejected by APIs.

### 11.3. Setting testable revocation goals

Instead of writing "group removal takes effect immediately," specify:

```text
After the authoritative source confirms membership removal:
  - which decisions must stop permitting;
  - across which access paths;
  - within what maximum time window;
  - using what evidence to confirm it.
```

Serial propagation paths and parallel checking mechanisms create latency differently. Do not simply pick an arbitrary TTL as system-wide revocation latency; analyze every path that could still permit access.

Queued jobs also need an explicit policy: evaluate permissions at request intake, at execution, or both. Caching an allow decision for too long can cause an action to run after membership was revoked.

## 12. Missing data, truncation, and caching

### 12.1. Missing claim does not always mean no groups

A claim may be absent because it was not configured, a filter excluded groups, the token is a different type, or the provider uses an overflow mechanism. Follow the data contract to know when an absent claim means an empty group set.

Microsoft Entra has a mechanism signaling group count overflow in tokens and directs applications to fetch memberships via Microsoft Graph. This is a practical example where an absent claim must not be interpreted as having no memberships. [Microsoft — Access token groups overage](https://learn.microsoft.com/en-us/entra/identity-platform/access-token-claims-reference#groups-overage-claim)

Do not assume that specific provider's limits or handling apply to every system.

### 12.2. Pagination must match decision needs

If an API returns multiple pages of groups, the first page may not contain the target group. For negative questions like "is this person absent from the restricted group," not seeing the group on page one is insufficient.

A service supporting direct membership checks for a specific group can avoid loading the entire list. When listing, the resolver must know whether it has covered the required scope and must report missing evidence when inconclusive.

If federated data contains pointers for supplemental queries, do not blindly call arbitrary URLs supplied in payloads. Sources, endpoints, call credentials, and query scopes must belong to a trusted integration to avoid leaking credentials or creating unintended access paths.

### 12.3. Caches must not mix subjects and management domains

A cache key of just `user-145` can confuse two identities from different sources. A subject-only key can mix direct membership results with expanded group results.

Cache keys and metadata must be sufficient to distinguish:

- Identity within its verified domain.
- Directory or group source.
- Queried membership semantics.
- Group scope or relevant policy.
- Observation time and evidence expiration.
- Rule version if results depend on a mutable rule.

Caching `MEMBER` too long can retain revoked rights. Caching `NOT_MEMBER` too long can delay newly granted rights. Caching error outcomes as "no groups" can break both kinds of decisions.

A cache serving allow decisions must check freshness; an entry still existing in memory does not prove it is still permitted for use.

### 12.4. When evidence is insufficient

For operations requiring membership, `UNKNOWN` does not satisfy the allow condition. The application may report that permissions could not be verified or deny the operation per policy, while logging the reason for operations to investigate.

This does not require blocking every feature of the application. A public page or an operation backed by independent evidence may have a different policy. The goal is not to open permissions when missing data is relied upon to decide.

If using a deny-list group as a negative condition, be even more careful: failing to verify the deny-list group does not mean the user passed that condition.

## 13. Groups in multi-tenant systems and identity federation

A platform may accept identities from multiple organizations. Each organization may have a group named Finance or Administrators. Identical names do not create identical permissions in the platform.

A safer mapping must bind source, group, and application scope:

```text
Approved source: directory-a
Group: g-invoice-approvers
Target tenant: tenant-a
Target role: invoice-approver
Scope: tenant-a invoices
```

Do not automatically create mappings like:

```text
Any source with a group named Administrators
  -> platform-wide administration
```

### 13.1. Distinguishing source tenant from application tenant

A directory may have its own tenant concept; an application also has a tenant model for customers. The two concepts may relate, but they are not necessarily the same key.

An enterprise might use multiple identity sources, or one source might serve units that the application isolates into multiple tenants. A managed mapping relationship is required, not inference from email domains or a client-supplied parameter.

### 13.2. Guests and external accounts

A guest invited into an organization does not automatically receive all employee permissions. Group policies must check which memberships were granted within which scope and which source has authority to confirm them.

If an application wants to recognize a partner group, it must explicitly approve the permissions that group yields. Doing so also delegates some permission-granting capability to whoever manages membership on the partner's side, so group-management controls at that source must be considered as well.

### 13.3. Resource scoping remains necessary

Lan may hold permissions in tenant A and none in tenant B. When Lan submits a request with an invoice ID from B, the application must check the object's tenant fetched from a trusted data source.

Checking only "has approver group" and then fetching an invoice by system-wide ID can cross tenant boundaries. Membership, permission mapping, and resource must align within the same decision.

## 14. Policy example in a Java application

Suppose an invoicing application has the following conditions for requesting approval:

1. Identity is authenticated and active.
2. User's tenant context has been accepted by the application.
3. There is a managed mapping to that tenant's approver group.
4. Membership evidence belongs to the right person, right group, and is sufficiently fresh.
5. Invoice is pending approval and requester is not the creator.

The Java code below illustrates only those conditions. Inputs must be produced by the authentication layer, membership resolver, and trusted policy store; do not deserialize them directly from an HTTP body and treat them as evidence.

```java
import java.time.Duration;
import java.time.Instant;

public final class GroupPolicyExample {

    record SubjectKey(String issuer, String subjectId) {}

    record GroupKey(
            String authority,
            String directoryId,
            String groupId) {}

    enum MembershipResult {
        MEMBER, NOT_MEMBER, UNKNOWN
    }

    record MembershipEvidence(
            SubjectKey subject,
            GroupKey group,
            MembershipResult result,
            Instant observedAt) {}

    record Actor(
            SubjectKey subject,
            String activeTenantId,
            boolean active) {}

    record Invoice(
            String tenantId,
            SubjectKey createdBy,
            boolean pendingApproval) {}

    record GroupBinding(
            String tenantId,
            GroupKey requiredGroup,
            Duration maxEvidenceAge) {}

    static boolean canRequestApproval(
            Actor actor,
            Invoice invoice,
            GroupBinding binding,
            MembershipEvidence evidence,
            Instant now) {

        if (!actor.active() || !invoice.pendingApproval()) {
            return false;
        }

        if (!binding.tenantId().equals(invoice.tenantId())
                || !actor.activeTenantId().equals(invoice.tenantId())) {
            return false;
        }

        if (actor.subject().equals(invoice.createdBy())) {
            return false;
        }

        if (!actor.subject().equals(evidence.subject())
                || !binding.requiredGroup().equals(evidence.group())) {
            return false;
        }

        if (evidence.result() != MembershipResult.MEMBER) {
            return false;
        }

        Duration maxAge = binding.maxEvidenceAge();
        if (maxAge.isNegative() || maxAge.isZero()) {
            return false;
        }

        Duration age = Duration.between(evidence.observedAt(), now);
        return !age.isNegative() && age.compareTo(maxAge) < 0;
    }
}
```

The sample assumes required fields were checked non-null upon model construction. It uses `record` to express the data model, without implementing token validation, directory calls, or source verification inside the policy function.

Key points to read from the example:

- Compare the full `SubjectKey` to avoid using someone else's evidence.
- Compare the full `GroupKey` to avoid confusing groups sharing an ID in another source.
- Bind the tenant of both the mapping and the resource within the same decision.
- `UNKNOWN` does not become a valid membership.
- `observedAt` must preserve the source-evidence timestamp; reading from cache must not reset it to current time.
- Evidence expiration is a server-managed policy configuration.
- Having the group does not bypass invoice-state or invoice-creator checks.

This is not yet an entire payment-approval workflow. The application may also need limits, session conditions, concurrency control, and business auditing. If invoice state changes between check and write, protect the decision at update time with an appropriate mechanism.

In real systems, return reason codes such as `MEMBERSHIP_UNKNOWN`, `WRONG_GROUP_SCOPE`, or `EVIDENCE_TOO_OLD` for operations. Not all internal details need to be exposed to external clients.

## 15. Group governance and permission lifecycle

Memberships used for authorization are data capable of changing access rights. Therefore, group managers, rule editors, and sync accounts all fall within IAM governance scope.

### 15.1. Group-editing rights can equal permission-granting capability

If group G is mapped to production deployment rights, anyone who can add members to G can indirectly grant deployment rights. They do not need to edit application policies directly to cause this change.

At least three privilege types require management:

| Privilege | Potential impact |
| --- | --- |
| Add or remove members | Grant or revoke permissions via membership |
| Edit dynamic group rules or input attributes | Alter the computed member set |
| Edit group-to-permission mappings | Alter permissions for all current members |

Changing group owners, creating nested groups, or controlling sync sources can also create indirect impact. When assessing privileges, trace impact paths rather than looking only at roles named administrator.

### 15.2. Do not share one group for every purpose

A group used for meeting invites or mailing lists may be managed more loosely than a privileged access group. Sharing one group for both purposes lets routine collaboration actions accidentally grant system privileges.

Organizational, collaboration, and access-granting groups can be separated when they need different owners or workflows. Separation must stay manageable; creating too many groups without clear owners also makes permissions hard to control.

### 15.3. Grant and revoke with job lifecycles

When an employee changes duties, do not simply add new groups while ignoring old ones. Unneeded memberships—both direct and indirect—must be reviewed.

A governance workflow might include:

```text
Request with justification
  -> owner approval
  -> update membership management source
  -> confirm sync and permissions in application
  -> periodic review or review on role change
  -> revoke and verify remaining access paths
```

Time-bound access needs a component that actually removes or stops recognizing membership upon expiration. An expiration field in a group description does not by itself create a revocation mechanism.

### 15.4. Groups do not replace workload identities

A system may support groups for service accounts or other principal types; check actual capabilities rather than assuming user groups apply to workloads too.

If a workload receives permissions via a group, it still needs its own identity and credentials, appropriate permission scope, an owner, and a revocation mechanism. Do not share one user account inside a privileged group across multiple services just to simplify permission grants.

## 16. Logging, diagnostics, and minimizing data exposure

### 16.1. Decision logs should explain the permission source

For an approval operation, diagnostic details might include:

- Verified subject key.
- Evaluated tenant, action, and resource.
- Groups or mappings involved in the decision.
- Source and timestamp of membership evidence.
- How membership was derived, if relevant.
- Policy version and outcome.
- Correlation ID linking to sync or permission-change events.

Do not copy entire group lists and raw tokens into every log. Groups can reveal sensitive projects, job functions, or special privileges. Limit information to investigation goals, and control log read permissions and retention.

Signed tokens are not automatically encrypted either. Putting many sensitive group names into a token can expose that information to receivers or logging points beyond necessity.

### 16.2. Diagnosing along the data chain

When a user reports missing permissions, inspect step by step:

| Checkpoint | Question |
| --- | --- |
| Membership source | Does the member exist in the right directory? |
| Semantics | Does the app require direct or indirect membership? |
| Synchronization | Has the change reached the copy used for authorization? |
| Token or session | Was it created before or after the change, and does it match contract? |
| Resolver and cache | Is it returning stale data, missing pages, or the wrong subject? |
| Mapping | Right group, right source, and right tenant? |
| Resource policy | Are any other conditions unmet? |

Do not fix issues by adding the user to a broad admin group just to test. Doing so masks source, cache, or mapping bugs and creates unnecessary privileges.

When permissions persist after removing a group, also check local roles, nested groups, independent grant paths, and existing sessions. One removed group does not prove all other permission paths are gone.

## 17. Test matrix for group attributes

The following table is a test design for the invoice example, not a test report run against a deployed system:

| Scenario | Outcome to verify |
| --- | --- |
| Membership in right group, source, tenant, and fresh | Group condition satisfied; other conditions still evaluated |
| Group with same name but different ID | Does not automatically receive target group's permissions |
| Same groupId in another directory | Not confused with the mapped group |
| Old group renamed while keeping same entity | Behavior follows defined identifier policy and governance process |
| Group deleted and new group created with same name | Does not automatically inherit privileged mapping |
| Only indirect membership while policy requires direct | Does not satisfy group condition |
| Resolver fails to finish group expansion | Incomplete result not used to assert non-membership |
| Valid token but membership too stale for action | Not permitted based solely on that evidence |
| Groups claim absent due to overflow mechanism | Executes defined lookup path or returns missing-evidence state |
| Claim has malformed schema | Not arbitrarily interpreted as a trusted group list |
| Client submits group names in request | Not treated as verified membership |
| Cache from another person or tenant | Not used as evidence for current subject |
| Member of approver group approves own invoice | Separation-of-duties constraint remains effective |
| Tenant A user requests tenant B invoice | Resource boundary remains enforced |
| Membership removed while local role remains | Independent grant path detected per design |

Beyond allow or deny outcomes, verify reasons and evidence. A test denied due to an expired token has not verified group rules. A test permitted due to an independent admin role has not proven group mapping works.

For revocation, test using the session and access path the user actually holds. Creating only a new token after removing a group can miss how previously issued tokens or sessions behave.

## 18. Analytical exercises

### Scenario 1: Same group name in two enterprises

Tenant A and tenant B both have a Finance group. The application maps any claim containing the string Finance to read permission for tenant A's financial reports.

**Analysis:** the application stripped group source and scope. A trusted group key must be mapped to a role in the right tenant; afterward, the report's tenant must still be checked. A group name is insufficient proof of cross-tenant rights.

### Scenario 2: Group removed, yet user can still approve

The directory confirms membership removal at 10:00. The user continues using a session created at 09:45, and the application does not re-query membership on approval.

**Analysis:** inspect the evidence the application uses, propagation lag, and revocation policy. Permissions may have been copied into the session or cache. Do not conclude the directory failed just because the operation still succeeded; trace the actual decision and independent permission paths.

### Scenario 3: User edits their own department attribute

The approver group is computed from `department = Accounting`. The profile page lets users edit their own department.

**Analysis:** edit rights on the input attribute have become a way to influence membership. Manage authoritative sources and department write permissions, or redesign how permissions are granted. Protecting only the group-edit API is insufficient.

### Scenario 4: Restricted group not seen on the first page

An application has a policy denying data export to members of group Restricted. The directory API is paginated; the app reads only the first page, does not see Restricted, and permits export.

**Analysis:** absence in incomplete results does not prove non-membership. Complete the query scope or use a trusted specific-membership check. While inconclusive, the negative condition has not been verified.

### Scenario 5: Fresh token, stale data

A freshly issued token contains a privileged group removed at the source a few minutes ago. The identity provider reads from a lagging replica.

**Analysis:** token issuance time does not guarantee membership observation time at the authoritative source. Evaluate freshness across the entire data pipeline and choose an authorization check mechanism suited to privileged actions.

## 19. What learners should be able to do

When receiving a group attribute, learners must be able to identify the subject, group key, authoritative source, membership semantics, and evidence freshness. When using it for authorization, they must point out which policy turns membership into actions on which resource scope.

For each permission-granting group, know who can change members, edit rules, or alter mappings. For each revocation, verify which tokens, sessions, caches, and local permissions may continue granting access.

A useful group attribute in IAM is not just a list of group names. It is managed, verified membership-relationship data applied alongside action conditions, resource scopes, and permission lifecycles.
