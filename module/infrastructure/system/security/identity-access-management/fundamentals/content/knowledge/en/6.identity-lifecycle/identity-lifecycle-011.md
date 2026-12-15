# Identity duplicate

## 1. What is a duplicate identity?

An self-registers an account with a personal email to use a collaboration portal. When An becomes an employee, the HR system provisions an additional identity profile and corporate email account. Later, an application creates a local account when An logs in via SSO for the first time because it fails to find a link to an existing profile.

One person may now be represented by multiple unlinked records. One profile is disabled upon resignation, while another profile retains permissions. A manager reviews one account's history assuming all access was revoked, yet An can still use the remaining account.

**An identity duplicate is a situation where one subject is unintentionally represented by multiple identity records within a scope that the system needs to identify and manage consistently.** This can be referred to as duplicate identities. The problem is not merely record count, but that the system does not know which records belong to the same subject and which lifecycles must coordinate.

Before concluding "duplicate," clarify scope and data model. One person holding a work account and a separate admin account may be an intentional design. Two people sharing a full name are two distinct subjects. Wrongfully merging that case hands one person's data or permissions to another.

In IAM, handling duplicate identities directly connects to subject resolution, account provisioning, identity linking, authentication, authorization, revocation, and auditing. The goal is accurate linking and proper lifecycle management, not minimizing database row counts.

## 2. Distinguish easily confused cases

| Case | Example | Is it an unintended duplicate identity? |
| --- | --- | --- |
| One person has two unlinked identity profiles in the same management domain | Self-registered first, then provisioned a second profile | Potentially a duplicate needing investigation |
| One person has multiple purposeful accounts | Work account and separated admin account | Not necessarily; maintain separation per policy |
| Two people share a name | Two employees both named Nguyen Minh An | No; identical names do not prove same person |
| Multiple people share one contact address | Department group mailbox | Must not be treated as same person just for matching email |
| One identity synced to multiple applications | IAM profile with linked accounts in doc portal and code repo | Usually normal provisioning if links are clear |
| One person participates in multiple organizations | Same specialist working for two clients | Relationships and permissions must keep scope; never auto-merge across orgs |
| A login name reassigned to someone else | New hire receives email previously held by departed staff | Not the same identity; mis-linking can expose old data |
| Impersonator uses a real person's info | New profile matching victim's name and details | Potentially fraud, not a basis to merge accounts |

Distinguish **similar records**, **multiple accounts of the same person**, and **unintended multiple identity profiles**. They demand different decisions.

One serious mistake is treating matching attributes as definitive proof. Another is deleting all secondary accounts of the same person without checking whether they serve privilege separation, separation of duties, or valid independent relationships.

## 3. Why do duplicate identities occur?

### 3.1. Multiple creation paths lack shared linking mechanisms

User self-registration, HR provisioning, manual admin creation, and first-login app account creation may run independently. Each flow queries only its local data before creating a new profile.

Without unified subject resolution across flows, one person can accumulate multiple profiles even when every individual flow behaves as designed.

### 3.2. Using mutable attributes as identity keys

Emails, display names, usernames, and departments can change. When An's corporate email changes, a sync job looking up only by the new email may miss the old account and create another.

The reverse is equally dangerous: an old email is reassigned to someone else, the system finds the historical account, and links the new person to it. Therefore, preventing duplicate creation and preventing wrongful merges must be solved together.

### 3.3. Retries, concurrency, and late-arriving events

Two requests can simultaneously check "no profile exists yet" before either writes. A callback or provisioning request can resend during network errors. Creating a new record each time produces duplicates.

Stale events can also recreate already-handled accounts if the system lacks sufficient linking and lifecycle tracking. Deleting a secondary profile does not fix root cause if the sync job keeps treating it as missing.

### 3.4. Source and organizational changes

Migrating HR systems, switching identity providers, rehiring staff, or corporate mergers can introduce new source identifiers. Not every record with a new key is a new person; nor is every record with similar details the same person.

Migrations need a mapping plan with explicit evidence and scope. Never apply an "if emails match, merge" rule across the board.

## 4. Identity model that avoids confusion

### 4.1. Separate subject, account, and relationship

A clear model may include:

- **Internal subject:** represents a person or entity managed by IAM.
- **Account:** means to participate in a system, with its own lifecycle and purpose.
- **Organizational relationship:** in what capacity, scope, and timeframe the person participates.
- **Source binding:** maps a source's record to an internal subject or account.
- **Authentication method:** registered to an account under specific conditions.
- **Permissions:** granted for scope and duties, not merely because records belong to the same person.

Valid example:

```mermaid
flowchart TD
    P[Subject An] --> R[Employee relationship org A]
    P --> U[Work account]
    P --> A[Separate admin account]
    R --> U
    U --> D[Project doc read access]
    A --> G[Privileges with separate conditions and approvals]
    H[HR source profile] --> P
    I[Identifier from login provider] --> U
```

The two accounts in the diagram do not need merging merely because both belong to An. Linking under the same subject supports lifecycle governance while keeping account and privilege boundaries intact.

### 4.2. Linking keys must be scoped

An employee ID usually carries meaning only within its issuing source and scope. An external login identifier must be interpreted with its issuer and context. The string `0042` from two different sources does not represent the same person.

Example internal source-linking model:

```json
{
  "organizationId": "org_demo_a",
  "sourceSystem": "hr_demo_a",
  "sourceNamespace": "workforce",
  "sourceSubjectId": "person_demo_0042",
  "internalSubjectId": "subj_demo_018",
  "linkStatus": "confirmed",
  "linkDecisionReference": "decision_demo_071"
}
```

This is an illustrative model, not a standard protocol format. The core idea is preserving source, scope, and linking decisions rather than storing only an email value.

Within a designed mapping scope, an active source identifier should not point concurrently to multiple internal subjects against the model. When transitions or multi-organization history exist, represent effective windows and scopes explicitly; never impose an arbitrary global constraint that breaks valid relationships.

### 4.3. Data links differ from login links

A reference showing two records belong together in reports does not mean all their authentication methods should log into the same account. A profile mapping also does not grant resource access.

Determine separately:

1. Which records describe the same subject?
2. Which accounts remain active and for what purpose?
3. Which login identifiers or authentication methods may access which accounts?
4. Which permissions fit current duties and relationships?

Never turn an "alias" table meant for data lookup into an automatic mechanism letting any credential access the primary account.

## 5. Detecting suspected duplicate records

### 5.1. Generate candidates first, conclude later

Duplicate detection typically begins by finding records worth reviewing. Systems may use signals such as:

- Multiple profiles referencing the same stable identifier from an accepted source.
- Two provisioning requests matching the same source record.
- An email change spawning a new profile while the old profile stays active.
- Multiple profiles sharing identical attribute combinations in the same scope.
- Users or system owners reporting unintended multiple accounts.

**A suspected duplicate candidate is not a same-person conclusion.** Search signals can be sensitive to reduce misses, while merge or link decisions need criteria matching the cost of mistakes.

### 5.2. Value of each signal

| Signal | How it helps | Limitations |
| --- | --- | --- |
| Same stable source ID within right scope | Detects two profiles potentially created from one record | Must verify source, mapping, and possible data error |
| Same email | Finds candidates and catches registration flow shifts | Emails can be shared, changed, reassigned, or unverified |
| Same name, DOB, or identifying attributes | Assists policy-based reconciliation | Can collide naturally or be copied; insufficient for blanket auto-merge |
| Same device or network address | Assists contextual investigation | Shared by multiple people; one person uses multiple devices |
| User controls both accounts | Supports controlled account linking workflows | Proves control at check time, not all real-world profile claims |
| Same photo or document | Can indicate reused evidence | May be forged, stolen, or insufficient quality |

Do not collect additional sensitive data merely to add more matching fields. Know which signals genuinely serve the goal and which information is permitted within service scope.

### 5.3. Normalization is not proof

Normalizing whitespace, name formatting, or organization codes helps find candidates. However, overly aggressive normalization can make distinct values appear identical.

Do not blindly strip diacritics, remove all special characters, or transform identifiers from all sources identically. Rules must match field semantics. Normalized matching values should be kept distinct from original values and never become proof keys for subject identity.

## 6. Evaluating evidence and making decisions

### 6.1. Two error types to manage

**False merges** occur when the system concludes two different subjects are one. Consequences include one person receiving another's permissions, data, or recovery channels, plus misattributed history.

**Missed duplicates** occur when the system fails to recognize two profiles actually belong to one subject. Consequences include incomplete revocation, fragmented permissions, inaccurate reporting, and confusing logins.

Balancing them depends on service risk. For sensitive data or permissions, false merges can be severely damaging. Never choose automation thresholds merely to shrink profile counts.

### 6.2. Separate subject confirmation from proof of control

In services permitting account linking, requiring re-authentication on both accounts can be an important condition. Steps must bind to the exact transaction, be time-limited, and be server-verified.

However, controlling both accounts does not prove the user is the real-world person claimed on both profiles. One account could be compromised or delegated. If decisions impact sensitive data, employee identities, or privileges, authoritative sources and policy-based checks may be required.

Never allow logging into account A and merely typing B's email to claim B's permissions. Overlapping contact channels also never replace the full linking workflow.

### 6.3. Resolving conflicts

Two profiles may share a name yet hold different organizational relationships. First determine whether it is a data conflict or two valid relationships of one person. HR authority over employment relationships does not imply authority over a prior personal account.

When evidence is insufficient, leave status inconclusive and route to the responsible party. Never pick the most recently updated value just to produce a complete profile; a newer source is not necessarily more trustworthy or equivalent in meaning.

Match scores can assist triage, not serve as independent proof. If automating, know which cases the system was evaluated on, which error modes appear, and when human review is mandatory.

## 7. Handling options beyond merging

| Option | When appropriate | What to preserve |
| --- | --- | --- |
| Keep separate and mark confirmed distinct subjects | Evidence shows two different people | Avoid repeatedly queueing the same pair without new signals |
| Link under same subject, keep accounts separate | One person has multiple purposeful accounts | Authentication, permission, and role boundaries per account |
| Select primary profile and migrate links safely | Two unintended profiles truly belong to same subject | Provenance, history, permission plan, and per-step outcomes |
| Retire redundant account after proper migration | One account is no longer needed | Prevent redundant account from accessing or auto-recreating |
| Hold in investigation state | Conflicting data, suspected fraud, or insufficient proof | Never transfer permissions between profiles without basis |

Choosing a primary profile is a data governance decision. It does not make every field in that profile accurate, nor mean all permissions from secondary profiles should transfer.

Attributes must be resolved per source and meaning. Keeping a user-preferred display name can suit the UI, while organizational unit used for authorization must come from the accountable source.

## 8. Workflow for handling a suspected duplicate pair

```mermaid
flowchart TD
    A[Detect or receive report] --> B[Create investigation case within defined scope]
    B --> C[Gather provenance and required evidence]
    C --> D{Conclusion on subject?}
    D -->|Different subjects| E[Keep separate and record reason]
    D -->|Unclear| F[Review or supplement under control]
    F --> C
    D -->|Same subject| G[Choose appropriate linking or merge approach]
    G --> H[Plan accounts, data, authentication, and permissions]
    H --> I[Approve and re-check current state]
    I --> J[Apply coordinated changes]
    J --> K[Reconcile each target system]
    K --> L[Retire redundant access paths when needed]
    L --> M[Monitor and preserve decision history]
```

### 8.1. Record scope and prevent confusing edits

Cases need transaction IDs, evaluated records, organizations involved, reason, and accountable owner. Only appropriately authorized staff or services may view and apply changes.

Depending on risk, sensitive actions like changing login bindings or adding recovery methods may be temporarily restricted during transition. Not every suspected duplicate requires locking whole accounts; decisions must rest on evidence and impact.

### 8.2. Plan separately for data, authentication, and permissions

A plan must answer:

1. Which record or internal identifier remains the management anchor?
2. How are source bindings kept or migrated?
3. Which accounts stay active and which retire?
4. How are business data, ownership, and resource relationships handled?
5. Which authentication and recovery methods are accepted, revoked, or re-registered?
6. From which sources, relationships, and approvals are current permissions calculated?
7. In what order must target applications apply changes?

**Never take the union of all permissions across profiles and grant them to the primary account.** Nor blindly take the intersection, which can drop valid rights without fixing root cause. Recompute the plan for current needs and policies.

If one account holds admin rights and the other is a daily work account, sharing a subject is no reason to collapse separation. RBAC, ABAC, separation of duties, and time-bound permissions must be maintained.

### 8.3. Do not mechanically merge authentication methods

Passwords, passkeys, security keys, shared secrets, or recovery codes are not ordinary profile fields. Keeping all of them as login paths into the primary account can retain paths held by untrusted parties.

Determine which methods belong to the right subject, right account, and remain policy-compliant. Some cases require revocation or re-registration. Never display or exchange passwords and secrets across profiles to "check if they match."

Sessions, tokens, and recovery paths must also be evaluated. When retiring a secondary account, handle issued access capabilities per each system's architecture. Disabling new logins does not necessarily invalidate old sessions instantly.

### 8.4. Controlled execution and reconciliation

Before execution, verify data and decisions remain valid. If a profile received a resignation event, a new blocking hold, or a major permission change, re-evaluate the plan rather than applying a stale snapshot.

Locally, protect binding updates with appropriate transactions or version conditions. Across multiple target systems, track steps, retry safely, and reconcile; never assume all targets participate in one atomic transaction.

If source links moved yet disabling the secondary account failed, never report full completion. Know which access paths persist and enforce appropriate restrictions during remediation.

### 8.5. Preserve history without leaving extra access paths

Do not wipe secondary profiles immediately at the start just to make reports look cleaner. Retaining historical records or retired statuses may be necessary for reconciliation and preventing source recreation.

Past audit events should preserve the account ID, subject, and source at occurrence time. Current reports can follow confirmed links, yet should not rewrite all old events as having "occurred under the primary account" if doing so distorts historical truth.

When following mappings to a primary profile, avoid cycles and ambiguous chains. Following mappings for historical lookup must never let one account log in using another account's credentials.

## 9. End-to-end example: self-registered account and employee account

### 9.1. Initial situation

An had a collaboration account before becoming an employee. After onboarding, HR created a new employee profile. Both profiles belong to An yet are unlinked; the project app also holds two local accounts.

The collaboration account still has Phoenix read permissions from an old invitation. The employee account has baseline rights and is slated for Atlas. A report flagging similar details places both profiles on a suspected duplicate list.

### 9.2. Evaluate instead of merging immediately by name

The handler verifies provenance and HR profile links while running an appropriate verification workflow for the collaboration account. Matching names only surfaced candidates, not sole justification to transfer permissions.

If only matching emails are found without proving the link, profiles stay inconclusive. If signs suggest someone else controlled the collaboration account, resolve that issue before granting any new access.

### 9.3. Build the current plan

With sufficient evidence confirming the same subject, the organization picks a primary profile and builds a plan:

| Item | Illustrative handling |
| --- | --- |
| HR link | Bind exact source profile to primary managed subject |
| Collaboration account | Retire after transition steps and required checks |
| Old Phoenix permissions | Review under current relationship; do not transfer by default |
| Atlas permissions | Grant only upon matching membership or approval |
| Data created by collaboration account | Handle ownership per resource policy, keeping original author trail |
| Authentication methods | Select policy-compliant methods; revoke or re-register when needed |
| Audit history | Retain original account and link decision for reconciliation |

### 9.4. Sync and finalize

The system updates bindings in IAM and target apps, confirming the redundant account holds no unintended access paths. Provisioning sources are adjusted so they do not recreate the secondary account.

If An later resigns, affected accounts must be located via current links and relationships. Separate admin accounts, if any, keep their separate boundary yet fall inside appropriate revocation scope.

A good result is not merely one profile showing in the UI. It is accurate subject identification, accurate current permissions, and complete lifecycle enforcement across relevant access paths.

## 10. Prevent duplicates at registration and provisioning flows

### 10.1. Use stable source identifiers and accountable linking

Provisioning flows should look up established source bindings instead of treating email as a global human key. When email changes, update the attribute appropriately; never create a new person just because an email lookup no longer matches.

When a source issues new identifiers or relationships, consult linking and lifecycle policies. Never guess that same name means same person, nor assume a new key always means a new subject.

### 10.2. Handle concurrency directly where bindings are stored

A "check not exists then create" sequence fails when requests run concurrently. Enforce uniqueness on exact keys and scopes in the data store, paired with conflict handling and duplicate-request detection.

Design conditions can be expressed as:

```text
Within an active source mapping scope:
    same source + namespace + sourceSubjectId
    must not create multiple target subjects unintentionally.

For the same resent provisioning request:
    return or resume the existing result,
    never create extra subjects or accounts.

If a link conflict is detected:
    route to controlled conflict handling,
    never overwrite an existing subject using caller data.
```

These are illustrative invariants. Specific constraints depend on scope models, history, and account types; never use them to forbid valid multiple accounts for the same person.

### 10.3. Control provisioning on first SSO login

Applications creating accounts just-in-time on user login must understand external identifiers, issuers, and internal mappings. Never auto-link old accounts merely on matching email claims.

In federated identity and OIDC, a subject identifier must be interpreted within its issuing context. One person can receive different identifiers across scopes; identical strings from two issuers do not imply the same person.

A validated token supports trusting the protocol response, yet does not prove real-world claims or authorize permission merging. OAuth/OIDC and SSO do not replace account linking policy.

### 10.4. Close the root cause of duplicates

After resolving a pair, determine why it appeared. Mapping configs, manual creation paths, registration flows, or retry event handling may need fixes.

Keeping necessary references for retired accounts distinguishes "already handled" from "never existed." Stale events must not recreate revoked permissions or closed accounts simply because a sync missed an active record.

## 11. When a wrongful merge is discovered

Wrongful merges must be treated as discrepancies potentially impacting access and data, not mere display bugs. First identify which accounts, authentication methods, sessions, permissions, and resources were mis-linked.

Depending on scope and risk, steps may include:

1. Restrict affected access paths and stop further permission or data transfer.
2. Preserve evidence and decision history to identify what changed.
3. Restore accurate subject models and bindings per verified sources.
4. Revoke or replace affected authentication, recovery, and session capabilities when needed.
5. Recompute permissions per subject and reconcile each target system.
6. Assess wrongfully accessed data or actions and handle per organizational procedure.

Splitting two records cannot make a recipient un-see viewed data or undo executed actions. Recovery plans must address actual impact, not just database update rollback.

This also explains why provenance, migration plans, and time-stamped history must be kept. An "undo merge" button lacking awareness of downstream effects creates false confidence in recovery.

## 12. Data protection and auditing

Duplicate detection can aggregate data from multiple sources, potentially exposing information reviewers normally need not access. Data visibility must match duties; different organizations' data must never be opened together merely for matching convenience.

Principles to consider:

- Use only attributes needed for the decision and defined purpose.
- Limit exposing identity documents or raw evidence in bulk lists.
- Protect matching data, source references, and investigation records in transit and at rest.
- Never write passwords, tokens, or authentication secrets into logs or case records.
- Set appropriate retention periods for candidates, evidence, and closed decisions.
- Separate permissions for viewing candidates, concluding same subject, and executing transitions if risk warrants.

Audit trails should show which person or service detected the candidate pair, which evidence and policy applied, who approved, which links and permissions changed, and per-target outcomes.

Retaining "different subjects" or "insufficient evidence" conclusions at appropriate detail helps explain why profiles were not merged. Decisions may be revisited with new info, yet must not be overwritten in a way that erases initial reasoning.

## 13. Measuring quality and extending to workloads

### 13.1. Do not measure success by deleted profile counts

Useful indicators include:

- Suspected duplicate candidates by originating source and cause.
- Rates of candidates confirmed same subject, different subjects, or unclear.
- Confirmed wrongful merges and their impact.
- Missed duplicates caught during revocation, reconciliation, or user reports.
- Resolution time and unfinished transition requests across targets.
- Rate of secondary accounts recreated after handling.
- Permission drift or leftover access capabilities post-transition.

Evaluating matching algorithms by precision or recall requires a reliable ground-truth dataset and clear evaluation scope. Counting approved pairs alone cannot prove all duplicates across the system were found.

Shrinking profile counts may simply reflect aggressive deletion rather than accurate identification or access safety.

### 13.2. Workloads also require distinguishing copies from distinct identities

Two services sharing a name or codebase do not necessarily share an identity to merge. Development and production environments usually require different permission boundaries; deployments can also carry distinct purposes and lifecycles.

When suspecting duplicate workload identities, reconcile provisioning source, environment, accountable owner, and operational purpose. Never merge a service account with an operator's account merely because they share a contact email.

The overarching lesson is that subject resolution must rest on models and appropriate evidence. Similarity in names, labels, or owners is insufficient to merge authentication paths and permissions.

## 14. Key takeaways

Identity duplicates occur when one subject unintentionally holds multiple identity records within a scope needing consistent management. Duplicate detection only yields candidates; linking or merge decisions require evidence of the right subject and a clear grasp of the account model.

Good handling separates profile data, login bindings, authentication methods, permissions, and audit history. Permissions must be computed from current relationships, legitimate separate accounts can remain separate, and duplicate-creating paths must be fixed so errors do not recur. Throughout the process, avoiding false merges is just as critical as finding missed records.
