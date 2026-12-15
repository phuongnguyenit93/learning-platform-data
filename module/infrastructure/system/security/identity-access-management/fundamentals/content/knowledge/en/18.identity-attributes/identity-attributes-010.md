# Attribute source — Identity attribute sources

## 1. Why knowing an attribute's value is not enough

An application grants access to financial reports for people in the Finance department. Minh's profile has the attribute:

```json
{
  "department": "FINANCE"
}
```

Before using this value to grant permissions, the application needs to know where it came from. There are at least three possibilities:

- Minh typed the department on a profile edit screen.
- The directory copied the department from the HR system.
- A support agent edited it manually while resolving an error.

The same `FINANCE` string can carry different trust levels and intended uses. If an application lets users edit a field themselves and then uses that same field to grant privileges, profile editing becomes a self-privilege-escalation path.

**Attribute source** is the source providing an attribute value. In IAM, source management includes identifying the system creating or asserting data, the path data traverses, the subject the data describes, the scope where the source is trusted, and conditions for using the value.

This lesson helps learners design attribute flows from HR systems, directories, IdPs, provisioning, and applications through to access decisions. The focus is preserving provenance, resolving conflicts, and revoking attribute impacts when data or trust relationships change.

## 2. Distinguishing source, transport channel, and authority

The following concepts are related but not synonymous:

| Concept | Question | Example |
| --- | --- | --- |
| Origin source | Where was the data originally created or confirmed? | HR system confirms department |
| Direct source | Which system did the app receive the data from? | Directory sends a copy of department |
| Transport channel | How is the data delivered? | SCIM, OIDC, API, or event |
| Authoritative source | Which source is allowed to decide the value for this purpose? | HR decides employment status |
| Data provenance | How can data and its transformation steps be traced? | HR → connector → directory → IAM |
| Business owner | Who is accountable for meaning and quality? | Human Resources department |
| Source administrator | Who can modify data or connection config? | Admin group assigned that scope |

SCIM and OIDC are exchange mechanisms, not labels guaranteeing every exchanged value is accurate and authoritative.

Similarly, TLS protects the channel per deployment configuration; signatures help verify the publisher and message integrity. Neither proves a department is accurate or that the publisher is allowed to grant admin privileges in the target application.

Three distinct steps can be represented as:

```text
Message has authenticated source
    -> source is authorized to assert this attribute in this scope
    -> value satisfies conditions for the specific decision
```

Skipping the middle step easily leads to trusting every claim from a connected IdP, including claims originating from user self-declared data.

## 3. Common source groups

There is no universal ranking stating one system category is always more trustworthy than all others. Authority depends on the attribute, tenant, subject group, and intended use.

A hypothetical enterprise design:

| Source | Attributes suitable in this design | Limits to document |
| --- | --- | --- |
| HR system | Employee ID, work unit, termination date | Does not decide all app permissions directly |
| Enterprise directory | Directory groups, work address, directory state | May hold synced copies from upstream sources |
| IdP | Subject at issuer, authentication outcome, agreed claims | Valid login does not grant every entitlement |
| Entitlement governance system | Memberships, roles, approved permissions | Distinguish effective rights from pending requests |
| User self-service | Display name, language, proposed contact info | Cannot set trust levels or access rights directly |
| Device management system | Device compliance state | Do not infer device posture from self-declared claims |
| Workload platform | Verified workload identity, service account, or runtime | Self-edited workload labels may lack authority |
| Delegated administrator | Scoped, time-limited exceptions | Requires evidence, audits, and expiration |

This table is a policy example, not a mandate that every organization must use HR for the exact same attribute set. A company might use its directory as the authoritative department source if its governance process ensures that.

When using ABAC, attributes of subjects, resources, actions, and environment participate in policy evaluation. Input quality therefore directly affects access decisions. This scope is described in [NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

### 3.1. Source edit permissions are a security privilege

If directory group `finance-approvers` generates payment-approval rights, anyone who can add members to that group effectively holds indirect permission-granting capability.

Similarly, anyone who can alter claim mappings, change source precedence, or allow tenants to self-declare departments can alter authorization outcomes.

Privilege reviews must include edit rights on input data and configuration, not just rights to call final business APIs.

## 4. Storing provenance at the attribute level

An aggregated profile may contain fields from multiple sources. Attaching one `source=SSO` label to the whole profile is usually insufficient to explain individual values.

An illustrative candidate record:

```json
{
  "subjectId": "usr-1042",
  "tenantId": "tenant-a",
  "attribute": "department",
  "value": "FINANCE",
  "sourceId": "hr-tenant-a",
  "sourceRecordId": "employee-781",
  "sourceRevision": 42,
  "receivedAt": "2026-11-26T02:00:05Z",
  "sourceConfirmedAt": "2026-11-26T02:00:00Z",
  "effectiveFrom": "2026-11-25T17:00:00Z",
  "validUntil": "2026-11-26T02:15:00Z",
  "state": "PRESENT",
  "mappingVersion": "hr-map-3"
}
```

This is a custom application schema. Fields have meaning only when the system actually checks and enforces the corresponding contract.

| Metadata | Meaning to preserve |
| --- | --- |
| `sourceId` | Source identity determined by server from trusted connection |
| `sourceRecordId` | Record key in that source's namespace |
| `sourceRevision` | Version used per that source's ordering rules |
| `receivedAt` | When the application received the message |
| `sourceConfirmedAt` | When the source confirmed current info, if valid evidence exists |
| `effectiveFrom` | When the change takes business effect |
| `validUntil` | Usage bound per contract or policy |
| `mappingVersion` | Version of data transformation rules |
| `state` | Present, withdrawn, unknown, or other state requiring handling |

Never take `receivedAt` as proof that the source just confirmed the data. An old event can be re-delivered today.

Nor should token issuance time be used as the verification time of individual attributes if the issuer makes no such assertion. Issuing a fresh copy does not guarantee upstream data was just re-verified.

### 4.1. Who sets metadata?

If a client sends:

```json
{
  "department": "FINANCE",
  "sourceId": "hr-tenant-a",
  "trusted": true
}
```

the backend must not treat the last two fields as HR-source evidence.

The server must authenticate the connection, verify connector scope, and assign provenance itself from managed configuration. Externally supplied source fields may only be used under a verified contract, never as self-sufficient assertions.

Managing attribute properties and provenance is part of access-control system design; dedicated further reading is [NIST SP 800-205](https://csrc.nist.gov/pubs/sp/800/205/final).

## 5. Establishing contracts for each source

An attribute contract should answer:

1. Which attributes may the source assert?
2. Which tenants and subject populations does the data apply to?
3. Who can edit values at the source?
4. How are attributes verified, synchronized, and revoked?
5. Is the value used for display or for granting permissions?
6. When the source stops working or is removed, how does the system respond?

Example policy for `department`:

```yaml
attribute: department
purpose: authorization
tenantId: tenant-a
authoritativeSource: hr-tenant-a
allowedValues:
  - FINANCE
  - ENGINEERING
  - OPERATIONS
maximumConfirmationAge: PT15M
onMissing: UNAVAILABLE
onStale: UNAVAILABLE
onWithdrawal: WITHDRAWN
selfServiceOverride: false
```

This YAML only expresses the illustrative application's intent; it does not belong to any protocol standard. Specific values like 15 minutes or error behaviors must be chosen by the organization based on risk and operational capability.

For `displayName`, policy might allow user self-editing. For `employmentStatus`, HR might be authoritative. For `applicationRole`, an entitlement-approval system might be the deciding source.

Never infer from a source being trusted for display names that it is also trusted to grant admin roles.

### 5.1. Authority is scoped

Tenant A's source must not edit tenant B's profiles. A connector managing only contractors does not become the authoritative source for permanent employee data.

Source scope must be checked alongside subject mapping:

```text
(sourceConnection, sourceRecordId, tenant)
    -> internalSubjectId
```

Source record keys may only be unique within one system. Joining two records from two sources simply because an ID number or email matches can attach attributes and permissions to the wrong person.

A source may also hold authority only for a subset of values or a specific action. For instance, tenant admins can manage roles within their tenant without asserting global platform admin roles.

## 6. From incoming data to effective attributes

Do not pass every received field straight into the attribute set consumed by authorization.

```mermaid
flowchart TD
    A["Receive data from source"] --> B["Authenticate connection and verify scope"]
    B --> C["Link to exact subject and tenant"]
    C --> D["Validate schema and map values"]
    D --> E["Store candidate with provenance"]
    E --> F["Apply authority and freshness policies"]
    F --> G{"Eligible value exists?"}
    G -- Yes --> H["Publish effective attribute"]
    G -- No --> I["Return ineligible status"]
    H --> J["Evaluate permissions for action and resource"]
    I --> J
```

### 6.1. Authentication and scoping

Connectors must be bound to the right tenant, source, and writable attribute set. A valid provisioning token issued too broadly can still allow unintended bulk updates across accounts.

When a source uses signing, the application must verify messages per protocol and trust configuration. Never pull arbitrary verification keys pointed to by an external request and treat that source as approved.

### 6.2. Subject mapping

Mapping must use appropriately scoped keys and established relationships. Matching emails, display names, or sequence numbers alone do not suffice to link two identities.

If an item cannot be mapped reliably, hold it for reconciliation rather than assigning it to the "closest-looking" account.

### 6.3. Schema validation and transformation

One source might send `Finance`, another `FIN`. The application must map these to internal values via a governed rule table.

Transformations must preserve semantics. Never convert an unknown value into `ADMIN` because a parser needs a default value. For authorization attributes, invalid values need an explicit status or error.

Mapping IDs and schema versions also belong to the provenance chain: wrong outputs can stem from buggy connector transforms even when source data is completely accurate.

### 6.4. Candidates and effective values

Multiple candidates can be stored for investigation or reconciliation, yet only one value or value set is published as effective per specific policy.

Example:

```text
Candidates for department:
    HR: FINANCE
    Self-service: ENGINEERING

Effective value for authorization:
    FINANCE
    selected per authority-policy-7
```

A profile screen may display the self-declared value in a separate area. That does not require authorization to consume the same data.

## 7. Conflicts between sources

### 7.1. Do not use "last arrival wins" for all attributes

Directory sends `department=ENGINEERING` at 09:00. An HR sync sends `department=FINANCE` at 09:01. Receipt time alone cannot establish that the second value is right.

You must know which source is authoritative, which point in time each dataset represents, and whether messages can be delayed or replayed.

Example concrete policy:

| Situation | Handling in illustrative application |
| --- | --- |
| HR has valid value, self-service differs | Use HR for authorization |
| Two messages from same HR with different revisions | Pick current revision per HR contract |
| Same revision with different payloads | Flag conflict; do not pick arbitrarily |
| HR withdraws attribute | Preserve withdrawal semantics; do not fall back to self-service |
| HR unresponsive, only old copy exists | Apply configured freshness limit |
| Two permitted sources lack precedence rule | Requires explicit resolution policy |

These handling choices belong to this design. Another system may combine sources with different rules, yet rules must be defined before data grants access.

### 7.2. Versions compare only within the same space

Revision 120 from HR does not mean newer than revision 70 from the directory. Two sources may use completely different counters.

Even within one source, a field named `version` is not necessarily a monotonically increasing number. It may be an opaque token usable only for equality checks. Only compare greater-than or less-than when the source contract permits it.

If using timestamps, consider clock synchronization and timestamp semantics. `lastModified` may describe overall resource edits rather than when each attribute was re-verified.

### 7.3. Multi-valued attributes

For group sets, do not always take the union of all sources:

```text
Directory A: [report-readers]
Source B: [platform-admins]
Automatic union: [report-readers, platform-admins]
```

The union expanded privileges if both groups map to entitlements. Whether Source B is allowed to assert that privileged group is a question that must be checked first.

You might pick one authoritative source, union within authorized namespaces, or intersect conditions depending on business logic. There is no single combination rule right for every attribute set.

### 7.4. Missing field does not mean delete

A PATCH missing `department` may simply leave that field untouched. A full snapshot missing `department` may mean something else. `null`, empty string, empty list, and delete messages must be interpreted per protocol and application contracts.

When clearing a value, retain enough state so old messages do not resurrect it. A withdrawal marker or current-version record can serve this purpose.

## 8. Freshness, effective time, and source outages

### 8.1. Stale data can linger in tokens or caches

An employee transferred departments at 10:00, yet an access token issued earlier still carries the old department. Signature checks do not update claims to match HR.

If an attribute affects sensitive rights, the system must define freshness commitments and enforcement mechanisms: short-lived tokens, direct lookups, bounded caches, invalidation events, or a combination.

Token lifetime and source-data freshness are two separate limits. A brand-new token can contain a stale copy of source data.

### 8.2. Effective times can lie in the future

HR announces today that an employee transfers units starting next month. Systems must distinguish receiving the notice from the change taking effect.

Rules must handle effective intervals and scheduled changes. Applying every newest value immediately can grant future-role permissions too early.

### 8.3. Missing data and failed sources

Separate at least:

```text
UNAVAILABLE: no eligible candidate yet
STALE: candidate exists but is too old
WITHDRAWN: authoritative source withdrew value
CONFLICT: unresolved conflicting data
AVAILABLE: eligible value per policy
```

These are illustrative resolver states, not mandatory codes of any standard.

A failing source does not make an attribute `false`, nor does it permit falling back to a weaker source to keep existing permissions alive. Authorization needs to know an input condition was not satisfied.

For sensitive functions, missing mandatory attributes can halt requests before side effects. For lower-risk functions, an application might allow cached copies within an approved window. Express those exceptions per action and scope rather than a system-wide permissive fallback flag.

## 9. Java example: selecting the right source before using a value

The example uses Java 17 or later. Illustrative policy states only the evaluated tenant's HR decides `department` for authorization.

The source contract assumes `revision` is an increasing sequence number per assertion, including withdrawals; redeliveries of the same revision preserve identical content. Never apply this assumption to ETags or opaque versions from other sources.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class AttributeSourceExample {

    enum State {
        AVAILABLE, UNAVAILABLE, WITHDRAWN, STALE, CONFLICT, INVALID
    }

    record SubjectKey(String tenantId, String subjectId) {
        SubjectKey {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(subjectId);
        }
    }

    record Candidate(
            SubjectKey subject,
            String sourceId,
            long revision,
            String value,
            boolean withdrawn,
            Instant sourceConfirmedAt,
            Instant validUntil) {

        Candidate {
            Objects.requireNonNull(subject);
            Objects.requireNonNull(sourceId);
            Objects.requireNonNull(sourceConfirmedAt);
            Objects.requireNonNull(validUntil);
            if (revision < 0 || (!withdrawn && value == null)) {
                throw new IllegalArgumentException("INVALID_CANDIDATE");
            }
        }
    }

    record Policy(String sourceId, Duration maximumAge) {
        Policy {
            Objects.requireNonNull(sourceId);
            Objects.requireNonNull(maximumAge);
            if (maximumAge.isNegative() || maximumAge.isZero()) {
                throw new IllegalArgumentException("INVALID_MAXIMUM_AGE");
            }
        }
    }

    record Resolution(State state, String value, long revision) {
    }

    static Resolution resolve(
            SubjectKey subject,
            Policy policy,
            List<Candidate> candidates,
            Instant now) {

        Candidate latest = null;
        boolean conflict = false;

        for (Candidate candidate : candidates) {
            if (!subject.equals(candidate.subject())
                    || !policy.sourceId().equals(candidate.sourceId())) {
                continue;
            }

            if (latest == null
                    || candidate.revision() > latest.revision()) {
                latest = candidate;
                conflict = false;
            } else if (candidate.revision() == latest.revision()
                    && !candidate.equals(latest)) {
                conflict = true;
            }
        }

        if (latest == null) {
            return new Resolution(State.UNAVAILABLE, null, -1);
        }
        if (conflict) {
            return new Resolution(State.CONFLICT, null, latest.revision());
        }
        if (latest.sourceConfirmedAt().isAfter(now)
                || !latest.validUntil().isAfter(latest.sourceConfirmedAt())) {
            return new Resolution(State.INVALID, null, latest.revision());
        }
        if (latest.withdrawn()) {
            return new Resolution(State.WITHDRAWN, null, latest.revision());
        }

        Duration age = Duration.between(latest.sourceConfirmedAt(), now);
        if (!now.isBefore(latest.validUntil())
                || age.compareTo(policy.maximumAge()) >= 0) {
            return new Resolution(State.STALE, null, latest.revision());
        }

        return new Resolution(
                State.AVAILABLE, latest.value(), latest.revision());
    }

    public static void main(String[] args) {
        var now = Instant.parse("2026-11-26T02:00:00Z");
        var subject = new SubjectKey("tenant-a", "usr-1042");
        var policy = new Policy("hr-tenant-a", Duration.ofMinutes(15));

        var hr = new Candidate(
                subject, "hr-tenant-a", 9, "FINANCE", false,
                now.minusSeconds(60), now.plusSeconds(600));

        var selfDeclared = new Candidate(
                subject, "self-service", 900, "ENGINEERING", false,
                now.minusSeconds(5), now.plusSeconds(600));

        var selected = resolve(
                subject, policy, List.of(hr, selfDeclared), now);
        System.out.println(selected.state() + ":" + selected.value());

        System.out.println(resolve(
                subject, policy, List.of(selfDeclared), now).state());

        var withdrawal = new Candidate(
                subject, "hr-tenant-a", 10, null, true,
                now.minusSeconds(10), now.plusSeconds(600));

        System.out.println(resolve(
                subject, policy,
                List.of(hr, selfDeclared, withdrawal), now).state());
    }
}
```

Expected output:

```text
AVAILABLE:FINANCE
UNAVAILABLE
WITHDRAWN
```

Self-service's revision 900 does not beat HR's revision 9 because the first step checks permitted source and subject, rather than finding the globally highest number.

If HR withdraws the attribute, the resolver does not reuse the older HR value or the self-declared value. In the example, the withdrawal marker is retained to avoid restoring permissions from stale data; restoration requires a valid assertion with a higher revision or a governed policy change.

### 9.1. Trust boundary of the example

`sourceId` in Java has no intrinsic security value. The candidate list must be built by a server-side pipeline from verified connections and mappings. Never deserialize a self-service request into a candidate and call the resolver as though source provenance were proven.

The example does not yet validate allowed department values, connector security, concurrent persistence, or future effective times. Those steps must be handled upstream or added per application contract.

`AVAILABLE` also means only that the attribute is eligible under this resolver. It does not mean the user may access every report. Final access still depends on action, resource, tenant, and other conditions.

## 10. Attribute sources in SSO and identity federation

### 10.1. Authenticating issuer does not imply authority for all claims

An IdP may be trusted to authenticate a tenant's users without being permitted to assert platform-wide admin roles.

Example integration contract:

```text
Source: idp-tenant-a
Subject scope: connected members of tenant-a

Accepted:
    externalSubject
    displayName
    department per approved mapping

Not automatically accepted:
    platformAdministrator
    permissions in tenant-b
    system-wide payment approval limits
```

To decide, the application must verify the response, establish the right issuer and link to the internal subject, and then apply the attribute contract.

In federation, trust relationships need agreements covering participating parties, account groups, and permitted uses of exchanged information. NIST SP 800-63C-4 describes the role of these trust agreements; technical connectivity is part of that relationship. See [NIST SP 800-63C-4](https://pages.nist.gov/800-63-4/sp800-63c.html).

Do not turn every claim named `role` from every issuer into an internal authority of the same name. Namespaces and mappings must bind to issuer, tenant, and delegated scope.

### 10.2. Publisher and asserting source can differ

OIDC distinguishes Normal Claims directly asserted by the OP, Aggregated Claims asserted by another Claims Provider and returned by the OP, and Distributed Claims returned by the OP by reference. Support for the latter two is optional. See [OpenID Connect Core, Section 5.6](https://openid.net/specs/openid-connect-core-1_0.html#ClaimTypes).

The key takeaway is not losing source provenance when an attribute set passes through an intermediary. If an application supports those forms, verify and enforce corresponding policies rather than treating all nested payload fragments as equally authoritative.

A referenced endpoint must also not automatically become an endpoint the backend calls arbitrarily. Integration configurations must constrain allowed sources and retrieval methods.

### 10.3. Avoid attaching attributes to the wrong account

One directory has `employeeId=781`; another directory also has `781`. Those two records do not automatically belong to the same person.

Similarly, a linked account should not automatically switch target subjects just because email or display name changed. A source can update attributes of an already-linked subject, whereas switching a link to another account is a separate operation requiring evidence.

## 11. Sources in provisioning and synchronization

### 11.1. Each connection must preserve its own scope

An IAM service may receive SCIM from multiple tenants. Authenticating a request is not enough; the request must belong to the right connection and manage only objects within its granted scope.

Example correlation key:

```text
provisioningConnectionId
+ externalRecordId
+ tenantId
    -> internalSubjectId
```

In SCIM, `externalId` is provided by the provisioning client and must be understood within its corresponding provisioning domain. It is not a self-sufficient global key across all connectors. See [RFC 7643, Section 3.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

Applications need connection-scoped mappings instead of searching globally by a client-supplied `externalId`.

### 11.2. Full sync vs. partial updates

One connector may send full snapshots while another sends only changed fields. Missing-field handling must suit each data type.

For instance, only when a full-snapshot contract states it represents all groups managed by that source can an absent group be interpreted as revoking group membership in that scope. Never take Source A's snapshot to delete groups managed by Source B or local approval workflows.

Similarly, an error reading one page of data must not turn into "all remaining subjects were deleted." Verify the sync run completed before applying designed deletion reconciliation.

### 11.3. Late-arriving events and replays

A system receives:

```text
revision 41: department = ENGINEERING
revision 42: department = FINANCE
revision 41: resent due to retry
```

If retries overwrite unconditionally, data reverts to the old value. Preserve current version, handle duplicates, and update atomically per the ordering guaranteed by the source.

For sources without reliable ordering, you may need to query current state or reconcile rather than inferring order from arrival times.

Withdrawal or deletion messages also need replay protection. If all version evidence is deleted immediately, an old message can recreate a revoked value.

## 12. Derived attributes must retain provenance chains

An attribute does not have to be ingested verbatim from a single source. It can be computed from other facts.

In the illustrative application:

```text
eligibleForApproval =
    department == FINANCE
    AND employmentStatus == ACTIVE
    AND requiredTraining == CURRENT
```

The result depends on at least three inputs, each input's source policy, and the formula version.

Derived info can be stored as:

```json
{
  "attribute": "eligibleForApproval",
  "value": true,
  "ruleVersion": "approval-eligibility-8",
  "inputReferences": [
    "department:hr-tenant-a:42",
    "employmentStatus:hr-tenant-a:109",
    "requiredTraining:training-tenant-a:17"
  ],
  "evaluatedAt": "2026-11-26T02:05:00Z"
}
```

If HR changes employment status, keeping `true` simply because it was computed recently is wrong. Dependent values must be recomputed or invalidated per design.

In the AND formula above, how long the result may be reused should not extend past the validity limit of any mandatory input. A fresh `evaluatedAt` does not make stale inputs fresh.

### 12.1. Do not turn input data into perpetual permissions

A rule may grant a role when `department=FINANCE`. If the department later changes, entitlements produced by that rule must be reviewed or revoked per designed lifecycle.

Distinguish rule-derived grants from manual grants or separately approved exceptions. Do not delete all permissions sharing a name blindly if their grant bases differ, yet do not leave automated grants active forever because provenance was dropped.

A grant might record:

```text
grantId
subjectId
permission or role
grantBasis = ATTRIBUTE_RULE
ruleVersion
inputReferences
effectiveFrom
validUntil when applicable
```

That way, when a source or rule changes, the system can locate the exact affected permissions.

## 13. Managing source lifecycles and exceptions

### 13.1. Onboarding a new source

New connections need subject mappings, attribute scopes, authority bounds, and config-edit permissions defined upfront.

Reconciliation can be run between current and proposed values to spot conflicts before the new source affects access decisions. An observation phase produces assessment evidence; it does not verify that new policies are enforced.

When migrating from an old HR system to a new HR system, inspect subject keys, mapping tables, and missing values. Do not assume identical field names mean identical semantics.

### 13.2. Manual exceptions

Sometimes source data is wrong yet an urgent task must proceed. An exception should be a distinct object with an approver, justification, scope, and expiration.

```text
Exception:
    subjectId = usr-1042
    purpose = continue reading reports during incident shift
    scope = a set of tenant-a reports
    approver = authorized person
    expiration = approved time limit
```

Do not silently edit department to `FINANCE` and record the source as HR when HR has not actually confirmed it.

Keeping exceptions separate ensures expiration, auditing, and synchronization do not depend on "remembering to fix the data back" after the incident.

### 13.3. Revoked or suspected-compromised sources

When a source is no longer trusted, blocking new updates alone may be insufficient. Already-ingested values, caches, existing claims, derived attributes, and entitlements stemming from that source may still remain active.

Identify the affected set via provenance, apply stop-use or re-verification policies, and verify real effects at authorization points.

Do not assume all historical data must be wiped immediately. Investigation records and data still eligible to grant access have different purposes and lifecycles.

### 13.4. Decommissioning a connector

Deleting a connection configuration does not automatically revoke accounts, permissions, or sessions created by that source. Decommissioning workflows must handle related objects per lifecycle contracts.

Conversely, deleting all subject data simply because one connector was retired can destroy profiles and valid permissions managed by other sources. Rely on data ownership and each object's grant basis.

## 14. Auditing and protecting source data

An access decision must be able to explain which attributes it used and why it accepted their sources.

Example abbreviated explanation record:

```json
{
  "subjectId": "usr-1042",
  "tenantId": "tenant-a",
  "action": "report.approve",
  "attributeReferences": [
    {
      "name": "department",
      "sourceId": "hr-tenant-a",
      "sourceRevision": 42,
      "resolution": "AVAILABLE"
    }
  ],
  "sourcePolicyVersion": "authority-policy-7",
  "authorizationPolicyVersion": "report-policy-12",
  "decision": "DENY",
  "reasonCode": "MISSING_ADDITIONAL_PERMISSION"
}
```

Successful attribute resolution does not guarantee overall policy allows access. The example still denies because another condition is missing.

To investigate discrepancies, monitor events such as out-of-scope source rejections, subject-mapping failures, same-revision conflicts, overly stale data, and expired exceptions.

You do not need to copy full HR records into every access log. Store only necessary data, restrict viewing permissions, and retain references sufficient to reconstruct details from an appropriately secured store.

### 14.1. Useful operational metrics

| Metric | What to observe |
| --- | --- |
| Data ingestion lag | Gap between source event and system receipt |
| Age of used data | Are attributes nearing or exceeding freshness limits? |
| Subject correlation failures | Are records mislinked or left unmapped? |
| Conflict rate | Are mappings or ordering contracts failing? |
| Scope rejections | Is a connector writing to ungranted tenants or fields? |
| Revocation progress | Have source changes taken effect in apps and caches? |
| Active exceptions | Have temporary rights passed expiration or lost their basis? |

Do not measure only whether a connector "is running." A running connector can still copy the same stale dataset repeatedly or apply bad mappings.

## 15. Testing sources with control cases

| Scenario | Expected outcome per design |
| --- | --- |
| User self-declares privileged department | Does not overwrite HR source for authorization |
| Valid connector writes to another tenant | Blocked by source scope |
| Payload self-submits HR source label | Not treated as source evidence |
| Same record ID from two connectors | Not automatically attached to one subject |
| Right source sends attribute outside allowed list | Not ingested into effective attributes |
| Newly received candidate has overly stale origin info | `receivedAt` does not refresh trust |
| Old event replayed after newer event | Does not roll back state |
| Same revision with different content | Conflict detected |
| Source withdraws attribute | Does not self-restore from old value |
| PATCH omits a field | Not interpreted as deletion unless contract specifies |
| Source outage exceeds cache limit | Applies missing-data state and policy |
| Attribute has future effective time | Future permissions not granted early |
| Input attribute changes | Dependent derived attributes recomputed or invalidated |
| Source rule changes | Values and related grants evaluated per new version |
| Source loses trust | Copies still used for permissions handled per plan |
| Exception expires | Exception-derived rights do not persist past bounds |

Unit tests on resolvers verify ordering and source selection. Integration tests must verify real connectors are properly scoped, metadata is server-generated, and updates execute atomically.

For permission revocation, test attribute stores, application decisions, and active sessions or tokens. Seeing a new value in a directory does not prove the user lost access in target systems.

Good tests include control pairs: same value from different sources; same source across different tenants; same subject with older revision; same data with expired source trust. Those pairs prove the system evaluates provenance rather than string values alone.

## 16. Applying to IAM design

For every attribute used to grant permissions, identify which source is authoritative, in which scope, and how evidence is updated. Keep those conditions in verifiable configuration and business logic.

Data must bind to the right subject, have validated semantics, retain provenance, and resolve conflicts before becoming an authorization input. Copies in caches, tokens, or derived permissions must also follow the chosen lifecycle.

Good attribute-source design makes access decisions explainable and revocable: the system knows not only "what the value is," but also who asserted it, when it is valid, and why it is permitted to influence the subject's rights.
