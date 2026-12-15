# Attribute conflict — handling identity attribute conflicts

HR records An in the Risk department, the directory still records Finance, and an unexpired token also contains Finance. Which value should the application use to decide which department's documents An may read?

If taking the last received value, a late-arriving old sync can restore revoked permissions. If merging all values, An could gain rights for both departments. If arbitrarily picking one system for every attribute, user-editable data can overwrite access-control data.

**Attribute conflict** is a situation where incompatible assertions exist about an attribute within the same semantic scope, identity, and evaluated timeframe. Handling conflicts in IAM means determining which data is accepted for each purpose, preserving the basis for that choice, and adjusting permissions derived from that data.

This lesson focuses on identity attributes and their impact on authentication, authorization, identity linking, provisioning, and permission lifecycles. Schemas, IDs, and precedence rules in the examples are illustrative designs of an organization, not a standardized source hierarchy.

## 1. Learning objectives

After this lesson, you can:

- Determine when two values genuinely conflict and when they differ only in representation or effective time.
- Distinguish authoritative sources, replicas, self-declared data, and signed assertions.
- Build resolution contracts by attribute, tenant, identity kind, and usage purpose.
- Avoid mistakes such as last-writer-wins, unintended permission unions, and treating missing data as a default value.
- Express unresolved outcomes rather than silently picking a value.
- Track impacts on tokens, groups, caches, app permissions, and audits after a conflict is resolved.

Prerequisites include distinguishing authentication from authorization and understanding the role of attributes like department, employment status, manager, or tenant in IAM.

## 2. Before calling it a conflict, define what is being compared

### 2.1. Same field name does not guarantee same meaning

One system has `status=active` to mean an active employment contract; another uses `active` to mean the account is permitted to log in. An employee still actively employed yet suspended from access during an incident is an entirely realistic business state.

If forcing both fields into one `active` attribute, IAM might prioritize HR and re-open a locked account. A clearer model is:

```text
employmentStatus = ACTIVE        -- confirmed by HR source
accessSuspended = true          -- confirmed by security workflow

Eligible for normal permissions when:
    employmentStatus == ACTIVE
    AND accessSuspended == false
    AND other action conditions are met
```

Both facts are simultaneously true; they do not need to overwrite each other. Rules combining attributes differ from rules resolving two values for the same attribute.

### 2.2. Comparison keys need sufficient scope

A unit of comparison can be described as:

```text
(subject, tenant, attribute, semantic-context, effective-time)
```

For example, An's primary department in tenant A is not the same fact as An's department in tenant B. A dual-hatted person with two approved assignments is not implicitly a broken profile either.

Before comparing, answer:

1. Do both records definitely belong to the same internal identity?
2. Do the attributes share the same semantics and schema?
3. Which tenant or organization do the values belong to?
4. Do both assertions apply to the same time interval?
5. Is the attribute single-valued, multi-valued, or a set of conditional relationships?

### 2.3. Situations that look similar yet need different handling

| Situation | Nature | Approach |
| --- | --- | --- |
| `Finance` and `dep-1042` have a managed mapping | Different representation | Normalize to the semantically same identifier |
| HR says Risk, directory keeps Finance from before transfer | Lagging replica | Determine authoritative source and effective version |
| Two current HR records with equal authority state different primary departments | Content conflict | Needs rule or confirmation from data owner |
| Person works in two tenants with different departments | Different scope | Separate by tenant |
| Primary department and approved secondment | Multiple valid relationships | Retain distinct relationship kinds and validities |
| Department-change event takes effect next week | Different timing | Store scheduled change; do not open permissions early |
| Two accounts share email yet have different source IDs | Possible wrong identity link | Verify correlation before merging |

A good resolver starts by eliminating "false conflicts" without erasing security-meaningful differences.

## 3. Data must carry provenance and timing

### 3.1. Bare values are not enough to decide

Two strings `departmentId=dep-risk` and `departmentId=dep-finance` do not tell which value should be used. Evidence—a record asserting an attribute with source basis—may include:

```json
{
  "subjectId": "user-an",
  "tenantId": "tenant-a",
  "attribute": "primaryDepartmentId",
  "presence": "VALUE",
  "canonicalValue": "dep-risk",
  "sourceSystem": "hr-a",
  "sourceRecordId": "employee-901",
  "sourceVersion": "hr-record-184",
  "effectiveFrom": "2026-11-26T02:00:00Z",
  "effectiveUntil": null,
  "receivedAt": "2026-11-26T02:01:00Z",
  "sourceConfirmedAt": "2026-11-26T02:00:30Z"
}
```

This is an illustrative internal model, not a standard SCIM payload. Receiving systems must still verify the source is allowed to assert that attribute for the exact subject and scope. A `sourceSystem` field arbitrarily sent by a client creates no trust.

### 3.2. Timestamps answer different questions

`effectiveFrom` tells when business validity starts. `receivedAt` tells when the message arrived. `sourceConfirmedAt` tells when data was confirmed per the source contract. Token creation or cache refresh times are different milestones.

A later-arriving message can contain stale data. A later-signed token can come from an unsynchronized directory. Reading a stale replica at 10:00 does not turn 08:00 HR data into data confirmed by the source at 10:00.

Clock skew also makes timestamps from two systems unsuitable for direct ranking. If ordering is needed, use version mechanisms within the scope guaranteed by the source and manage effective times separately.

### 3.3. Versions are not a global number

You cannot conclude `directoryVersion=920` is newer than `hrVersion=184`: the two numbers come from different mechanisms. Even within one source, versions may apply to the entire resource rather than the specific evaluated field.

If a source provides ETags or version strings without ordering contracts, treat them as opaque values for protocol matching. Never sort ETags lexicographically to guess which record is newer.

## 4. Authoritative sources are defined per attribute

### 4.1. No single system is always right for every field

An organization-built matrix might look like:

| Canonical attribute | Accepted source in example | Additional constraint |
| --- | --- | --- |
| Employee `employmentStatus` | Approved HR for corresponding legal entity | Check effective time |
| `primaryDepartmentId` | HR and approved org mapping table | Do not take from self-editable profile form |
| `accessSuspended` | Security or access-governance workflow | Only delegated sources may set or lift holds |
| `preferredDisplayName` | User profile per product rules | Display only in the example |
| `contractorSponsorId` | Contractor management workflow | Has engagement expiration |
| `workloadOwnerId` | Service catalog or workload platform | Verify service ownership accountability |

These are choices of the example. Another organization may have different sources, yet still needs to define authority per attribute and identity type.

Directories often distribute replicas. IdPs may issue claims from directories. Applications may cache claims. Three copies saying Finance do not constitute three independent proofs against one HR record saying Risk.

### 4.2. Source authentication and source authority are two tasks

TLS connections, connector credentials, or signatures help establish which party data came from. Afterward, IAM must still check what that party is permitted to assert.

A partner IdP may assert identities and some relationships inside the partner organization, yet lack authority to assign admin roles for an internal tenant. A SaaS app receiving provisioning does not automatically become the master source for `employmentStatus`.

### 4.3. Resolver config permissions are also sensitive privileges

If someone can change the preferred source for department from HR to self-declared profiles, they can change who receives access without directly editing any role. Mapping tables, precedence rules, fallback rules, and overrides need owners, change control, and corresponding history.

Never expose these choices in request parameters so clients pick which source is trusted. Configurations must load from managed server policies.

## 5. Resolution strategies and their limitations

### 5.1. Precedence by authoritative source

For `primaryDepartmentId`, the contract may require using current verified HR data. A directory differing from HR is flagged as a drifted replica and re-synchronized.

If HR is not fresh enough or unreachable, do not switch to self-declared data just to have a value. Fallbacks are valid only when defined for that attribute, purpose, and condition; a replica with provenance and accepted lag bounds plays a different role than unverified manual input.

### 5.2. Versioning within a single data stream

If a source commits to increasing revisions in a specific stream, a late-arriving stale event can be recognized and prevented from overwriting newer state. This rule needs separate handling for future schedules, cancellations, and retroactive changes.

Do not simply pick the largest revision and apply it immediately if the change has not reached its effective time. Nor should you drop every older message by receipt timestamp when it carries needed historical corrections.

### 5.3. Merging multi-valued sets must follow semantics

For permissions or groups, taking the union can widen access. If Source A lists `invoice:approve` while Source B states that right ended, unioning both sets keeps the old privilege.

Some sets can be merged when each source is delegated distinct subsets, values remain valid, and revocation rules per grant basis are clear. Never infer from a field being an array that all elements from all sources stay.

Intersection is not a universal default for every attribute either. It can drop valid data or be meaningless for single-valued fields. Clarify whether you are resolving facts, positive permission sets, deny states, or independent relationships.

### 5.4. Last-writer-wins is valid only when contracts permit

A product may use the latest write for a low-impact UI preference if writer and ordering rules are clear. For authorization attributes, "arrived last" does not prove right source, right time, or write authority.

A connector writing back an entire resource from a stale cache can be the last writer while carrying outdated data. Therefore distinguish the last writer at the receiver from the latest authoritative change at the source.

### 5.5. Time-limited and scoped overrides

An approved exception can let An keep reading handover documents for three days. You do not need to edit canonical department to both the old and new departments to achieve that goal.

Represent exceptions via separate permissions or relationships with resource scope, actions, expiration, approver, and justification. If real data overrides exist, specify which fields they cover, who may create them, which source restores on expiration, and how source changes during the override are handled.

### 5.6. Unresolved is a valid outcome

When two equal-authority sources assert incompatible values and the contract cannot pick one, the resolver should return a conflict state. Never pick the first item in a list because return order happens to be convenient.

Outcomes can be:

```text
RESOLVED: accepted value determined
ABSENT: authoritative source confirms no value per defined semantics
CONFLICT: incompatible assertions remain unselectable
STALE: evidence exceeds permitted usage limit
INVALID: evidence violates schema, scope, or contract
UNAVAILABLE: required evidence could not be obtained
```

These are illustrative design states. Semantics and behavior on each state must be defined at permission enforcement points.

## 6. An explainable resolution workflow

### 6.1. Processing chain

```mermaid
flowchart TD
    A[Receive attribute assertions] --> B[Verify source and write authority]
    B --> C[Validate subject, tenant, schema, and data type]
    C --> D[Normalize via managed mappings]
    D --> E[Evaluate validity, version, and freshness]
    E --> F[Apply attribute's authority contract]
    F --> G{Deterministic outcome?}
    G -->|Yes| H[Value or confirmed absence]
    G -->|No| I[Conflict or missing-evidence state]
    H --> J[Evaluate permission and record trace]
    I --> J
```

### 6.2. Design-level algorithm

```text
resolve(attribute, subject, tenant, purpose, evaluationTime):
    contract = loadApprovedContract(attribute, tenant, subject.type, purpose)
    evidence = loadEvidenceForExactScope(subject, tenant, attribute)

    reject evidence from unauthenticated or unauthorized writers
    reject malformed data and unresolved subject correlations
    normalize only with the contract's schema and mapping rules
    distinguish missing, explicit removal, empty value and unavailable source
    evaluate current state using source ordering and effective-time rules

    if required authoritative evidence is missing or unusable:
        return unresolved state with reason and evidence references

    apply the contract's source selection or typed combination rule
    if incompatible claims remain:
        return CONFLICT

    persist resolution trace with contract version and validity boundary
    return RESOLVED(value) or ABSENT
```

The algorithm does not mandate a specific service or product. What matters is that decision steps are controlled, inputs carry full context, and missing fields never turn into default permission-granting values.

### 6.3. Outcomes must carry their basis

```json
{
  "resolutionId": "resolution-901-74",
  "subjectId": "user-an",
  "tenantId": "tenant-a",
  "attribute": "primaryDepartmentId",
  "state": "RESOLVED",
  "value": "dep-risk",
  "selectedEvidence": ["evidence-hr-184"],
  "rejectedEvidence": [
    {
      "id": "evidence-directory-902",
      "reason": "NON_AUTHORITATIVE_REPLICA_DIVERGENCE"
    }
  ],
  "contractVersion": "department-authority-v3",
  "reconcileRequired": true
}
```

A resolved outcome may still require fixing drifted replicas. Conversely, counts of successful syncs do not prove the resolver holds a valid value for a sensitive action.

## 7. Missing, deleted, empty, and unreachable are not synonymous

A message updating only `displayName` without department probably does not intend to delete department. You must know whether it is a full snapshot, a projection returning selected fields, or a partial update under the protocol.

| Input form | Question to answer before handling |
| --- | --- |
| Field omitted | Unchanged, not returned, or genuinely absent? |
| `null` | Used by source to delete, represent unknown, or invalid value? |
| Empty string | Blank display value or encoding of deletion? |
| Empty set | Confirmed no relationships, or connector failed to load? |
| Explicit remove operation | Does caller have authority to end this value or relation? |
| Timeout reading source | Current state unknown, not confirmation value was deleted |

There can be no universal `null` rule ignoring schemas and protocols. Resolvers must keep evidence status separate from value content.

If an authoritative source confirmed removing a relationship, never fill the gap with a stale cache entry and restore permissions. If a connection merely timed out, do not declare the source confirmed data deletion either.

Note the boundary between facts and safe behavior: a system may temporarily deny attribute-dependent actions when data is missing, without falsely recording that an employee resigned or a department was deleted.

## 8. Identity linking and sync are two common conflict points

### 8.1. Link the right person before merging attributes

Two records sharing an email may be the same person, yet emails can also change, be reused, or be managed by two different domains. If correlation is wrong, the resolver tries to reconcile attributes of two distinct identities as though they belonged to one person.

In OIDC, the `iss` and `sub` pair stably identifies a user within the issuer's context. When using UserInfo alongside login, UserInfo's `sub` must match the ID token's `sub` exactly before using response data. [Source: OpenID Connect Core, Claim Stability and UserInfo](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

That does not create an automatic shared identifier across all issuers or clients. To link two source accounts to one internal subject, use a governed correlation workflow. Never merge merely because full names, usernames, or emails look similar.

SCIM distinguishes service-provider-assigned stable `id` from provisioning-client-supplied `externalId` scoped to the provisioning domain. Never treat identical `externalId` strings from two domains as the same person. [Source: RFC 7643, Common Attributes](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

### 8.2. Concurrency control via protocol

Suppose a connector reads resource version `W/"r-73"`, then another actor updates the resource. The connector should not write back the entire old read just to edit department.

An illustrative request for updating only what the resolver decided:

```http
PATCH /scim/v2/Users/scim-user-901 HTTP/1.1
Host: directory.example.com
Authorization: Bearer <authorized-provisioning-token>
Content-Type: application/scim+json
If-Match: W/"r-73"

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "replace",
      "path": "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User:department",
      "value": "Risk"
    }
  ]
}
```

The example assumes the server supports PATCH and conditional updates via version/ETag; the `If-Match` value comes from the previously read resource. If the server reports the precondition no longer holds, the connector must re-read current state, re-evaluate differences, and send only changes still permitted. Never strip the header and retry overwriting with stale data.

SCIM supports versioning via HTTP ETags and specifies that a PATCH request is atomic on the updated resource. That atomicity does not turn multiple downstream applications into a single shared transaction. [Source: RFC 7644, PATCH and Versioning Resources](https://www.rfc-editor.org/rfc/rfc7644.html#section-3.14).

### 8.3. Two distinct conflict layers

Conditional updates handle resources changing since read time. Resolvers handle attribute semantics, authoritative sources, and desired values. A race-free update can still write a wrong value if the resolver picked the wrong source.

Conversely, a right decision can still be broken by a connector that overwrites out-of-scope fields, ignores version conflicts, or replays old payloads endlessly. Both layers must work together without replacing each other.

## 9. Java example: resolver for a single-valued attribute

### 9.1. Example contract

The example resolves only `primaryDepartmentId`. The authoritative source is selected by the server from configuration for the tenant and identity type. The input list consists of **current snapshots** that have passed provenance verification and correlation checks, not a list of all historical events.

The ingestion layer must handle event ordering, future schedules, and schedule cancellations before producing current snapshots. The resolver does not guess order from ETags or pick whichever arrived later. Under this contract, multiple differing snapshots submitted as current state of the primary source represent an indeterminate input.

A missing, too-stale, or conflicting primary source returns `UNRESOLVED`. The example configures no fallback to the directory; a replica holding a differing value is tracked for reconciliation, never substituted for the primary source.

### 9.2. Illustrative code

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class DepartmentAttributeResolver {
    public enum Presence { VALUE, CLEARED }
    public enum State { RESOLVED, ABSENT, UNRESOLVED }

    // Source-verified evidence; never bind directly from client requests.
    public record VerifiedEvidence(
            String subjectId,
            String tenantId,
            String attribute,
            String sourceId,
            String sourceVersion,
            Presence presence,
            String canonicalValue,
            Instant effectiveFrom,
            Instant sourceConfirmedAt,
            Instant usableUntil) {}

    public record Resolution(
            State state,
            String value,
            String evidenceVersion,
            String reason) {}

    private static Resolution unresolved(String reason) {
        return new Resolution(State.UNRESOLVED, null, null, reason);
    }

    public static Resolution resolve(
            List<VerifiedEvidence> currentEvidence,
            String expectedSubjectId,
            String expectedTenantId,
            String authoritativeSourceId,
            Instant now,
            Duration maxAttributeAge) {
        if (expectedSubjectId == null || expectedSubjectId.isBlank()
                || expectedTenantId == null || expectedTenantId.isBlank()
                || authoritativeSourceId == null || authoritativeSourceId.isBlank()
                || now == null || maxAttributeAge == null
                || maxAttributeAge.isNegative() || maxAttributeAge.isZero()) {
            return unresolved("INVALID_RESOLUTION_CONTEXT");
        }
        if (currentEvidence == null) {
            return unresolved("EVIDENCE_UNAVAILABLE");
        }
        if (currentEvidence.stream().anyMatch(Objects::isNull)) {
            return unresolved("MALFORMED_EVIDENCE");
        }

        List<VerifiedEvidence> candidates = currentEvidence.stream()
            .filter(e -> expectedSubjectId.equals(e.subjectId()))
            .filter(e -> expectedTenantId.equals(e.tenantId()))
            .filter(e -> "primaryDepartmentId".equals(e.attribute()))
            .filter(e -> authoritativeSourceId.equals(e.sourceId()))
            .distinct()
            .toList();

        if (candidates.isEmpty()) {
            return unresolved("AUTHORITATIVE_EVIDENCE_MISSING");
        }
        if (candidates.size() != 1) {
            return unresolved("AMBIGUOUS_CURRENT_EVIDENCE");
        }

        VerifiedEvidence chosen = candidates.get(0);
        if (chosen.sourceVersion() == null || chosen.sourceVersion().isBlank()
                || chosen.presence() == null || chosen.effectiveFrom() == null
                || chosen.sourceConfirmedAt() == null || chosen.usableUntil() == null) {
            return unresolved("INCOMPLETE_AUTHORITATIVE_EVIDENCE");
        }
        if (now.isBefore(chosen.effectiveFrom())
                || now.isBefore(chosen.sourceConfirmedAt())
                || !now.isBefore(chosen.usableUntil())
                || Duration.between(chosen.sourceConfirmedAt(), now)
                    .compareTo(maxAttributeAge) >= 0) {
            return unresolved("AUTHORITATIVE_EVIDENCE_NOT_USABLE");
        }

        if (chosen.presence() == Presence.CLEARED) {
            if (chosen.canonicalValue() != null) {
                return unresolved("REMOVAL_WITH_UNEXPECTED_VALUE");
            }
            return new Resolution(State.ABSENT, null,
                chosen.sourceVersion(), "AUTHORITATIVE_REMOVAL");
        }
        if (chosen.canonicalValue() == null || chosen.canonicalValue().isBlank()) {
            return unresolved("MISSING_CANONICAL_VALUE");
        }
        return new Resolution(State.RESOLVED, chosen.canonicalValue(),
            chosen.sourceVersion(), "AUTHORITATIVE_VALUE_SELECTED");
    }
}
```

The code requires Java supporting records and `Stream.toList()`. Structures are application examples and do not implement full SCIM or a source-verification system.

`distinct()` only deduplicates equal evidence records; it does not merge two sources or infer two different versions represent the same state. If two differing snapshots exist from the same primary source, the data layer must clarify which is current or escalate to conflict handling.

`sourceVersion` is kept for tracing, not ordering comparisons. `usableUntil` must reflect known validity boundaries, including scheduled changes where relevant. Freshness limits are configured per usage purpose, with no single default TTL applying to every action.

### 9.3. Using outcomes at authorization points

A department-document read flow may use `value` only when state is `RESOLVED` and other conditions also hold. `ABSENT` must not turn into department-wide permissions, and `UNRESOLVED` must not be replaced with a stale value merely because the user once logged in successfully.

```text
+ RESOLVED(dep-risk): may proceed to compare document scope per policy
+ ABSENT: no department relationship to grant permission via this branch
+ UNRESOLVED: insufficient basis to use this attribute to allow
```

The `+` sign here is a bullet-presentation symbol, not a permission union. Permissions via exceptions or other relationships, if any, must be evaluated under their own policies.

In real systems, also store resolution ID, contract used, selected or rejected evidence, and reasons. The code returns a condensed outcome to highlight how to avoid off-contract fallbacks.

## 10. Impact of conflicts on access decisions

### 10.1. An attribute is not a complete permission decision

ABAC evaluates attributes of subjects, resources, actions, and environmental conditions against policies. Resolving department yields only one input; it does not prove the user has permission to act on the resource. [Source: NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

Example:

```text
Allow reading department document when:
    identity and session are verified
    AND account is permitted to operate
    AND no security hold applies to this action
    AND subject's and resource's tenants match
    AND holds corresponding action permission
    AND department outcome is accepted for this purpose
    AND department matches resource scope
    AND data-classification conditions are satisfied
```

An unexpired token or a properly resolved department does not bypass the remaining conditions.

### 10.2. Block the exact actions depending on that evidence

A `preferredDisplayName` conflict may only cause the application to temporarily show an identifier instead of a name. A conflict on tenant, active status, or permission scope may halt affected operations from proceeding.

Declare which attributes are mandatory inputs for which decisions. Do not ignore critical conflicts just to keep flows running, yet do not conclude every profile conflict must lock the entire account.

If a source is not permitted to set a blocking status, do not let it lock any account simply by sending `suspended=true`. Revocation or hold assertions themselves must come from authoritative sources within the right scope.

### 10.3. Preserve snapshot consistency within one decision

If an application reads department before a transfer, action permission after the transfer, and account status from another cache, it can assemble a combination that was never a valid state of the identity.

You can use an attribute snapshot resolved under one internal revision, or consistency checks suited to the action's requirements. A change affecting access scope should invalidate related decisions or caches per design.

For sensitive writes, also handle data or permissions changing between evaluation and commit. Resolvers do not replace transactions, resource version checks, or business constraints.

## 11. Resolving conflicts must include derived permissions

### 11.1. Getting the canonical value right is not enough

Once An's department is determined to be Risk, the following places may still retain consequences of Finance:

- Groups or roles auto-granted from the old department.
- Permissions directly assigned by an old provisioning rule.
- Already-created tokens or session contexts.
- Authorization decision caches and content caches filtered by old permissions.
- SaaS apps, export jobs, or related services that have not received the change.

Manage these downstream effects per each target's contract. A successful profile-update response does not prove old permissions ended.

### 11.2. Tracking grant bases

Suppose the Finance documents group was granted to An due to HR assignment `assignment-901`. When that assignment ends, the system must recognize this grant basis has expired.

If An still holds an independently approved handover permission, that right is evaluated under its own scope and expiration. Missing provenance can cause systems either to keep all permissions to avoid accidental deletion, or to delete still-valid permissions.

Grant bases should identify rule, source, relevant assignment or approval, validity window, and target right. When source data or rules change, affected rights can be recomputed instead of making ad-hoc manual edits without audit trails.

### 11.3. Preventing old state resurrection

An old Finance sync arriving after moving to Risk must not re-open Finance permissions. Combine source version tracking, current state, effective schedules, idempotency, and reconciliation.

If a connector replays an already-processed event, it must not create a new perpetual grant basis. If editing source precedence rules, evaluate impact on both active and pending grants.

Rolling back configuration does not mean restoring all data and permissions to an old point in time. Valid HR changes may have happened while config was faulty; recovery must preserve those valid changes.

## 12. Operations, manual resolution, and auditing

### 12.1. Conflict cases need owners

A case needing resolution can record attribute type, subject/tenant, involved sources, permission impact, detection time, status, and responsible unit. Never expose entire profiles or tokens to everyone handling the case.

IAM teams can fix mappings, yet deciding which HR department an employee actually belongs to usually requires organizational data owners. Security teams manage security holds; users cannot lift holds by updating their profiles.

### 12.2. Manual handling must not create a perpetual source

A manual resolution must state the accepted value or outcome, reconciled evidence, approver, and permission impact. If temporary, it must have termination conditions or an expiration timestamp.

Prefer fixing root causes at authoritative sources or mapping rules, then reconciling targets. Patching only a downstream field can be overwritten on the next sync or repeatedly recreate conflicts.

### 12.3. Useful audit content

A trace should allow answering:

1. Which decision used this attribute?
2. Which evidence items did the resolver receive, and what were their scopes?
3. Which value was selected, rejected, or left unresolved?
4. Which contract version decided the outcome?
5. Which permission grants or revocations followed afterward?
6. Which targets were verified updated, and which remain pending?

Store only needed data and protect audit read permissions. Evidence references may suffice in routine logs, while detailed values reside in a store with appropriate access controls.

### 12.4. Impact-oriented metrics

Metrics can include unresolved conflict count, age of open conflicts, recurring offending sources, replica drift, permission revocation latency, and frequency of contract-governed fallbacks.

Do not measure only provisioning payload success rates. A system can send every request successfully yet still retain wrong permissions due to faulty resolver or revocation rules.

## 13. Self-practice matrix

The following matrix describes expectations under an illustrative contract: HR-A is the primary source for employee departments in tenant A; directory is a replica; security holds are managed separately by security workflows.

| Scenario | Expected outcome | What to recognize |
| --- | --- | --- |
| HR-A and directory differ; HR-A is valid and fresh | Use HR-A value, flag drift, and reconcile | Being resolvable does not eliminate drift |
| HR-A too stale while directory has fresher receipt time | Do not auto-pick directory | Receipt time does not create authority |
| Two current HR-A snapshots conflict | Do not pick a value; open resolution case | Never pick first element |
| Old HR message arrives after newer HR state | Do not restore old permissions | Versions need source-specific scope |
| Two different names mapped to the same department | Same canonical value | Different representation is not necessarily conflict |
| Similar names without an existing mapping | Do not auto-merge | Normalization must not invent meaning |
| Same subject in two tenants has two departments | Keep per tenant scope | Never merge across tenants |
| HR confirms active, security hold is in effect | Hold-covered actions stay blocked | Independent attributes apply together |
| User edits profile to Admin or Finance | Does not overwrite authorization attribute | Check writer assertion authority |
| Primary source confirms relationship removal | Do not backfill with stale replica | Removal must have explicit semantics |
| Source times out | Mark as lacking current evidence | Unavailable is not deletion confirmation |
| Transfer event not yet at effective date | Do not open new department rights early | Separate receipt time and effective time |
| ETag mismatch on PATCH | Re-read and evaluate diff | Never drop concurrency control |
| UserInfo `sub` differs from ID token | Do not use that UserInfo data | Check exact identity binding |
| Resolver picked Risk yet Finance group keeps old membership | Permission revocation incomplete | Canonical value and effective rights are two checkpoints |

These scenarios are for learners to predict and cross-check when building test systems, not a report claiming code or infrastructure was executed in a specific environment.

Try two more scenarios: a conflict on a display-only field and a conflict on a field mandatory for write permissions. Explain why impacts on application behavior can differ even though both are data discrepancies.

## 14. Case analysis: multiple replicas agree, yet all are stale

### 14.1. Sequence of events

In an illustrative scenario, HR confirms An transferred from Finance to Risk at 09:00. The identity store receives the change at 09:01. A connector reading from an old directory sends Finance at 09:02. The IdP issues a token at 09:03 from that same directory, and the claim still reads Finance.

A majority-vote resolver sees directory, application, and token all carrying Finance and picks Finance. A receipt-time resolver picks the 09:02 sync or 09:03 token. Neither approach traces data lineage.

### 14.2. Determining evidence

Three Finance values are not independent; they all originate from the lagging directory. A token created at 09:03 does not prove the authoritative source confirmed An's department at 09:03.

The primary-source contract for department picks the effective HR evidence within usage bounds. The directory is flagged for reconciliation. If HR verification or validity time lacks sufficient evidence, state must reflect the unknown rather than relying on replica majority.

### 14.3. Access impact

The canonical value is Risk, yet handling is not finished: expire Finance grant bases, update replicas, invalidate related caches, and handle tokens/sessions per designed mechanisms.

If handover rights remain valid, keep them under a separate time-bound grant basis. If a security hold remains, transferring departments must not lift the hold.

The incident trace must record the chosen source, rejected replicas, applied rules, and proof that enforcement targets updated. That explains both the data decision and the actual access outcome.

## 15. Key takeaways

Attribute conflicts must be evaluated within the exact identity, tenant, semantics, and timeframe. Differing values can represent valid multi-relationships, lagging replicas, broken mappings, or genuine unresolved conflicts.

Authoritative sources must be defined per attribute and purpose. Receipt order, replica count, or valid signatures do not decide which value is right for a current policy.

Resolvers must return outcomes with their basis, preserving clear boundaries among resolved, confirmed absent, and insufficient evidence. The process is complete when affected permissions and enforcement points reflect the right outcome, with history sufficient for explanations and subsequent syncs.
