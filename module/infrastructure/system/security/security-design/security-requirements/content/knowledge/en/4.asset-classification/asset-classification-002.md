# Identity Assets

## 1. Why Classify Identity Assets?

A compromised account can open the path to many other assets: customer data, administrative functions, secret stores, or software release privileges. If a team inventories only databases and servers, it can miss the components that decide who is allowed to use them.

**Identity assets** in this lesson are entities and records used to represent principals, establish identity, and maintain identity relationships within a system. During security analysis, related credentials, sessions, permission data, and trust configurations must also be inventoried because they determine how identity is proven and used.

Examples:

- User accounts and service accounts.
- Subject identifiers, account-to-organization memberships, and account links.
- Passwords, authentication keys, API keys, or corresponding verifiers.
- Login sessions, access tokens, refresh tokens, and recovery codes.
- Roles, membership relationships, and policies mapping identity to permissions.
- Accepted identity provider configurations and verification keys.

These groups have different properties. An account ID is not inherently secret; a bearer token that anyone holding it can use to access resources must be protected as privilege-granting information. A public key may not need to be kept secret, yet still needs protection against unauthorized replacement.

The purpose of classification is to translate those differences into concrete requirements for authentication, authorization, data protection, logging, and recovery.

After this lesson, learners can identify identity assets, analyze the impact of their disclosure or modification, document their lifecycles, and link them to verifiable security requirements.

## 2. Distinguishing Foundational Concepts

### 2.1. Subject, Identity, and Identifier

A **subject** is a person, service, or entity capable of requesting actions.

An **identity** is the representation of a subject within a context. The same person may have a work account, an administrative account, and an account in a customer organization.

An **identifier** is a value used to reference an identity within a defined scope, such as a user ID or service account ID.

The uniqueness scope must be explicitly stated. A user ID unique only within one identity provider should not be used as a globally unique system value without binding it to its issuing source.

For example, two sources may both issue subject ID `user-42`. The system must distinguish them by the pair of identity source and subject ID, or an equivalently managed internal mapping.

Display names and email addresses can change or be reassigned. Choosing them as long-lived linking keys requires risk evaluation rather than assuming they are immutable identities.

### 2.2. Credentials and Sessions

**Credentials** support proving an identity or the right to use a mechanism. Examples include login secrets, private keys, API keys, and assertions issued by trusted sources.

**Sessions** maintain context after sign-in. A session cookie or token can allow actions without re-entering a password on every request.

Depending on the mechanism, the system stores a secret, a verifier, or a reference to where the secret is protected. Do not treat all records as the same data type or apply the same storage approach.

For passwords, requirements generally aim for an appropriate one-way verifier rather than readable storage. Keys used for signing or service authentication require key management mechanisms suited to their actual function.

### 2.3. Identity and Access Permissions

Identity answers "which subject is acting?". Authorization answers "what can that subject do to which resource under what conditions?".

Membership relationships, roles, and permission policies are control assets tied to identity. They are not login proofs, yet modifying them can create new access without stealing a password.

For example, changing a membership from organization A to B can disclose B's data. Protecting passwords while neglecting permission to modify memberships leaves a major risk.

### 2.4. Channel Verification and Subject Verification

Confirming that a person controls an email address proves the ability to use that channel under the workflow's conditions. It does not prove every claim that person makes, nor does it grant access to an organization.

Account linking, access recovery, and privileged role assignment require verification levels commensurate with their impact. Sharing an email address should not automatically become the sole basis for merging two accounts with sensitive privileges.

## 3. Asset Groups to Inventory

| Group | Examples | Questions to Clarify |
|---|---|---|
| Human identities | Users, organization admins, support staff | Who does the subject belong to, in what context is it used, and who manages its lifecycle? |
| Machine identities | Service accounts, background jobs, pipelines, scheduled tasks | Which service uses it, does it have an owner, and how far do its permissions reach? |
| Identity IDs and links | Subject ID, issuer, account mappings, organization memberships | How are uniqueness, stability, and link integrity ensured? |
| Credentials | API keys, private keys, passwords, verifiers | Who can use them, where are they stored, what is their lifetime, and how are they revoked? |
| Sessions and tokens | Session cookies, access tokens, refresh tokens | Are they replayable, whom do they represent, and how long do permissions remain effective? |
| Permission data | Roles, memberships, action scopes | Who can grant, modify, approve, and revoke them? |
| Trust configuration | Accepted identity sources, verification keys, mapping rules | Who can change them and how is misconfiguration detected? |
| Recovery assets | Recovery codes, contact channels, support procedures | To what extent can they substitute for primary login paths? |
| Identity evidence | Sign-in events, permission changes, revocations, and recoveries | What must be kept for traceability without copying secrets? |

Classification should cover both direct assets and dependency relationships. A service account may hold no business data itself yet have permission to read all of that data.

For machine identities, "used by the system" is not owner information. Identify the responsible team, purpose, permission scope, and handling when the service is decommissioned.

## 4. Assessing Impact Across Confidentiality, Integrity, and Availability

### 4.1. Three Questions for Each Asset

- **Confidentiality:** what happens if an unauthorized person learns or possesses this value?
- **Integrity:** what happens if the value, link, or policy is altered?
- **Availability:** what happens if the asset cannot be used when needed?

Impact levels must be tied to the actions and data the asset can affect. Do not assign the same level to all accounts merely because they share a storage format.

### 4.2. Illustrative Classification Matrix

| Asset | Confidentiality | Integrity | Availability | Typical Rationale |
|---|---|---|---|---|
| Subject ID and issuer | Context-dependent | High | Function-dependent | Altering mappings can attach a session to the wrong person; linkability also creates privacy impact |
| Memberships and admin permissions | Context-dependent | Very high | High | Directly alters access scope |
| Bearer access token | High | High | Function-dependent | Anyone holding it can exercise permissions within token scope |
| Password verifier | High | High | High | Disclosure aids offline guessing attacks; modification affects authentication |
| Private key signing identity assertions | Very high | Very high | High | Allows forging assertions accepted by the system |
| Public key used for verification | Usually low | Very high | High | Does not require secrecy in many schemes, but must not be replaced with an arbitrary key |
| Release pipeline identity | High for related secrets | Very high | High | Can alter code and configuration, affecting many other assets |
| Account recovery channels and codes | High depending on type | Very high | Per recovery target | Can open a path to alter credentials |
| Permission-change events | Content-dependent | High | High for investigation | Must accurately trace actor, target, and outcome |

This is an example of reasoning, not a mandatory level table for every organization. Levels must be defined according to business impact and actual policies.

### 4.3. Impact Can Exceed the Data Stored in the Asset

A token is just a short string yet may grant permission to export data across multiple organizations. An identity-provider configuration file may contain no secrets, yet modifying it can cause the system to accept forged assertions.

Therefore, classification must examine **exercisable privileges**, **blast radius**, and **trust relationships**, rather than relying solely on data size or type name.

Availability also involves trade-offs. When identity or permissions cannot be verified, the system must apply the specified behavior for each function; never default to opening access to maintain availability.

## 5. Process for Documenting Identity Assets

### Step 1: Identify Identity Creation and Usage Points

Follow the flows:

- Sign-up, organization invitations, and sign-in.
- External identity source integration.
- Service account and pipeline permission provisioning.
- Role assignment, modification, and revocation.
- Session creation, refresh, termination, and revocation.
- Account linking, recovery channel changes, and access recovery.
- Decommissioning accounts, services, or integrations.

At each point, record the issuing component, receiving component, and permission decision point.

### Step 2: Record Source and Uniqueness Scope

Each identity needs a clear source or management domain. The record must state whether the ID is unique within an organization, an identity source, or the entire system.

If mappings exist between external identities and internal accounts, specify who creates the mapping, verification conditions, how it changes, and how to avoid attaching to another account when IDs are reassigned.

### Step 3: Distinguish Subject, Owner, and Technical Administrator

For example:

- The subject of a machine account is the report export service.
- The business owner is the team responsible for the export feature.
- The technical administrator is the team operating credential issuance and revocation mechanisms.

One person can hold multiple roles, but the record must reflect accountability. When an individual leaves, machine identities must still have an active owner.

### Step 4: Determine Permissions and Blast Radius

Record permitted resources, organizations, environments, and actions. Pay special attention to permissions to:

- Grant or modify permissions for others.
- Create new credentials or tokens.
- Export data in bulk.
- Modify code, configurations, or secrets.
- Read backups, restore, or alter audit history.

An identity authorized to create other identities may carry greater impact than its directly visible usage permissions.

### Step 5: Identify Copies and Storage Locations

Identity information can exist in applications, identity providers, caches, support tools, logs, user devices, and backups.

The record must note where they exist and how they are synchronized, expired, or revoked. Do not place actual secret values in inventory documents. Store only references, types, owners, and necessary management information.

### Step 6: Classify and Link to Risks

For each asset, state the impact of disclosure, modification, loss of availability, or use after privilege removal. From there, attach requirements, enforcement components, and evidence.

### Step 7: Set Review Conditions

Review when roles, identity sources, consuming services, environments, owners, or organizational scopes change. Periodic reviews can supplement these event-driven reviews according to risk level.

## 6. Profile Template and Machine Identity Example

A profile can contain:

```text
Asset ID:
Asset type:
Subject and purpose:
Identity source or management domain:
Subject ID and uniqueness scope:
Related organizations, environments, and resources:
Business owner:
Technical administrator:
Permissions and ability to create further permissions:
Credential type; management reference:
Sessions, tokens, and dependencies:
Confidentiality, integrity, availability impact levels:
Creation, activation, modification, revocation, and termination:
Monitoring, recovery, and copies:
Risks, requirements, and evidence:
Confirmation date and review triggers:
```

Illustrative example, containing no secrets:

| Field | Content |
|---|---|
| Asset ID | ID-SVC-EXPORT-01 |
| Type | Report export job identity |
| Subject | Background job generating files for authorized requests |
| Management domain | Production application environment |
| Owner | Reporting service team |
| Technical permissions | Read assigned datasets, write output file store, and emit events |
| Business constraints | Each job processes only authorized organization and data scope |
| Credentials | Reference to approved issuance and management mechanism; no key values recorded |
| Impact | Secret disclosure or permission alteration can affect multi-organization data |
| Revocation | Stop issuing new credentials, handle validity of issued credentials, and disable permissions per policy |
| Evidence | Effective permissions, job-scope tests, logging, and revocation drill |

Broad technical permissions of a job do not automatically allow every job execution to access all data. Distinguish the executing identity from the initiating subject and each job's authorization context.

## 7. Example Identity Ecosystem in a Multi-Organization Service

### 7.1. Key Assets and Relationships

Consider a reporting service serving organizations A and B:

- Users sign in via an accepted identity provider.
- The application maps the subject ID from that source to an internal account.
- One account can hold memberships in multiple organizations.
- Report read and export permissions are decided by organization and resource.
- Background jobs use dedicated machine identities.
- Support staff and pipelines have separate privileged identities.
- Identity events are recorded in the audit system.

```mermaid
flowchart LR
    U["User"]
    I["Identity source"]
    A["Assertion-receiving API"]
    M["Source and subject ID mapping"]
    P["Organization memberships and permission policies"]
    R["Report resources"]
    W["Background job identity"]
    S["Support identity"]
    C["Pipeline identity"]
    L["Audit events"]
    K["Trust config and verification keys"]

    U --> I
    I -->|"Identity assertion"| A
    K -->|"Accepted sources and keys"| A
    A --> M
    M --> P
    P -->|"Decisions by organization and resource"| R
    W -->|"Technical permissions and job scope"| R
    S -->|"Controlled support actions"| A
    C -->|"Code or config changes"| A
    A --> L
    P --> L
    W --> L
```

The diagram shows that risks can arise in many places beyond passwords: identity mapping, organization memberships, verification keys, machine identities, and configuration change paths.

### 7.2. Lifecycles Must Be Distinguished

A user leaving organization A while continuing work with B may need to lose permissions at A while retaining a valid account and permissions at B.

Conversely, if a subject is determined to be compromised, handling scope may cover sessions, credentials, and permissions across multiple organizations per response policy.

Accordingly, distinguish:

- Account lifecycle.
- Membership lifecycle.
- Permission lifecycle.
- Credential lifecycle.
- Session or token lifecycle.

Disabling a membership does not automatically prove that all related tokens or caches have updated.

## 8. Common Risks to Identity Assets

| Scenario | Affected Asset | Consequence |
|---|---|---|
| Merging accounts solely by matching email | Identity mapping and links | Attaches one account's permissions to another subject |
| Using subject ID while ignoring issuer | Identifiers and management domains | Confuses users across sources |
| Altering memberships or roles | Permission data | Cross-organization access or privilege escalation |
| Tokens appearing in logs | Sessions and privilege-granting info | Log readers can exercise unintended permissions |
| Ownerless service accounts | Machine identities | Permissions persist long after the function is retired |
| One secret shared across multiple services | Credentials and accountability | Hard to bound blast radius, revoke, or attribute actions |
| Account recovery weaker than primary sign-in | Recovery assets | Bypasses verification strength of sensitive accounts |
| Verification keys replaced without authorization | Trust configuration | System accepts assertions from improper sources |
| Account locked while tokens remain valid | Account-session relationship | Access continues outside policy |
| Restoring backups containing old permissions or secrets | Identity data and backups | Revives revoked permissions or compromised secrets |

Threat modeling must consider external users, valid account holders, internal staff, and abused machine identities. Remediation priority depends on permission scope, data, and propagation potential.

## 9. From Classification to Concrete Security Requirements

### 9.1. Inventory and Accountability Before Activation

**ID-INV-01:** Every identity with administrative, release, or data-export permissions within the system scope must have its purpose, owner, environment, and permission scope confirmed prior to activation.

**Acceptance criteria:**

- Do not activate identities in the above groups without an owner or permission scope.
- Machine identities have an active responsible team.
- The list is reconciled against designated permission and account management sources.
- Discrepancies have an assigned handler and tracking status.

**Evidence:** inventory records, reconciliation results, and provisioning decisions.

**Owner:** identity management team in coordination with service owners.

### 9.2. Source-Accurate Identity Mapping

**ID-MAP-01:** The application creates user context only after verifying assertions under the selected integration mechanism and mapping both source and subject ID to the appropriate internal account.

Display name or email must not be used as the sole basis for automatically merging accounts with sensitive privileges.

**Acceptance criteria:**

- Identical subject IDs from two different sources are not treated as the same account without a valid link.
- Changing an email address does not transfer permissions to another subject.
- Unaccepted sources or unverifiable assertions do not create a valid session.
- Account linking goes through specified verification and audit procedures.

**Evidence:** tests for mapping, attribute changes, colliding IDs across sources, and linking workflow.

**Owner:** identity integration and application teams.

### 9.3. Protecting Credentials and Tokens

**ID-CRED-01:** Credentials must be managed by type and purpose. Do not place real secrets in inventory records, source code, error messages, or logs. Permissions to read, use, and rotate secrets must be restricted and auditable per policy.

For passwords, store appropriate verifiers instead of readable passwords. For keys used for signing or authentication, only authorized components may use them through the chosen management mechanism.

**Acceptance criteria:**

- Exercise success and error flows with test secrets; secrets do not appear in prohibited channels.
- Unauthorized identities cannot read or use credentials.
- Records contain only references and needed management metadata.
- Credentials can be rotated or revoked through procedure without hunting for scattered secrets in code.

**Evidence:** permission configuration checks, sample channel outputs, and credential lifecycle drill.

**Owner:** development, operations, and secrets management teams.

### 9.4. Measurable-Time Permission Revocation

**ID-REV-01:** Changes to memberships and permissions must have clear effective-time limits on related sessions, tokens, caches, and background jobs.

For example, the system chooses a maximum limit of 60 seconds before new requests can no longer use revoked permissions in an organization. This is an illustrative value and must be confirmed by business and security teams upon adoption.

**Acceptance criteria:**

- Revoking permissions at A causes new requests using those permissions to be rejected within the chosen limit.
- Independent valid permissions at B are handled according to policy.
- Queued jobs, exports, and data downloads obey defined check points.
- Retries with old tokens do not bypass validity policy.
- Limits for in-flight flows are explicitly documented if applicable.

**Evidence:** revocation timeline, access-path tests, and permission-validity configuration.

**Owner:** permission policy team and enforcing services.

A short-lived token does not automatically guarantee all revocation bounds. Design must account for remaining lifetime, re-check mechanisms, and invalidating cached permission copies.

### 9.5. Access Recovery Without Creating a Bypass

**ID-RECOVERY-01:** Access recovery procedures must have verification strength, authority, and auditing commensurate with the account's privileges. Changing recovery channels or credentials must not rely solely on easily gathered information about the subject.

For privileged accounts, a system may choose a recovery workflow controlled by two independent approvers, followed by revoking or re-evaluating related sessions and credentials. This is an example design choice, not a universal rule for all accounts.

**Acceptance criteria:**

- Name, email, or public profile information alone cannot complete privileged recovery.
- Support staff cannot unilaterally alter all recovery information beyond their authority.
- Recovery codes or links obey specified lifetimes, scopes, and usage policies.
- The workflow ends with appropriate session and credential states and emits audit events.

**Evidence:** tests for valid, forged, and over-privileged recovery flows; approval records and events.

**Owner:** identity management, support, and privileged-access owners.

### 9.6. Sufficient Traceability Logging with Data Minimization

**ID-LOG-01:** Account provisioning, identity linking, permission grants or revocations, credential changes, and recoveries must be logged per policy. Events identify the acting subject, target, organization, action, timestamp, and outcome within permitted scope.

Do not log passwords, tokens, recovery codes, or private keys. Identifiers in logs still require assessment for linkability to individuals.

**Acceptance criteria:**

- A permission change can be traced from request to outcome.
- Unauthorized users cannot read or modify audit history.
- Prohibited data does not appear in error or diagnostic streams.
- Retention periods and lookup permissions are configured per approved purpose.

**Evidence:** sample events, permission tests, and inspection of logging channels.

**Owner:** application team and audit operations team.

### 9.7. Reconciled Recovery of Identity Data

**ID-RESTORE-01:** Restoring identity, permission, or trust-configuration data must include a pre-service verification step ensuring revoked permissions or unaccepted secrets are not automatically reactivated.

**Acceptance criteria:**

- Copies containing disabled accounts or stale permissions are handled per current policy.
- Identity source configurations and keys are reconciled against a trustworthy baseline.
- Recovery environment permissions are restricted.
- Dependencies needed for secure sign-in and administration are verified.
- Discrepancy reports, reconciliations, and service-reopening decisions exist.

**Evidence:** recovery drills, permission tests, credential checks, and reconciliation results.

**Owner:** operations team together with identity management team.

## 10. Lifecycle Management of Identity Assets

### 10.1. Creation and Activation

For humans, identify the request source, verification method, organization admission approver, and initial permissions.

For machines, identify purpose, environment, owner, expected usage period, and credential issuance mechanism. An account created for testing must not automatically carry production permissions.

### 10.2. Use and Modification

Changes in roles, duties, or organizations can render old permissions inappropriate. Evaluate direct permissions, group-inherited permissions, and permissions capable of creating further access credentials.

For sensitive actions, requests may require step-up verification or an appropriate session. Specific conditions must tie to the threat model rather than relying only on an "authenticated account" label.

### 10.3. Credential Rotation

Records must state lifetimes, rotation triggers, distribution methods, verification, and revocation of old credentials.

Some mechanisms may require a transition overlap to rotate keys without disruption. If an old key is suspected of compromise, keeping it valid is a risk decision requiring separate handling rather than automatically following routine rotation schedules.

### 10.4. Suspension, Revocation, and Termination

These states require clear semantics:

- Does account suspension block new sign-ins?
- Can existing sessions continue to be used?
- To what extent do issued machine credentials remain valid?
- Are permissions via groups or other integrations removed?
- Which historical data must be kept for traceability?
- Can identifiers be reused?

Reusing an identifier for another subject can confuse history, permissions, or old links. If the system requires re-issuance, design how to separate identity generations and dependent data.

Deleting an account from an application does not automatically delete the identity in an external provider. Conversely, disabling at an external source does not guarantee every application immediately stops accepting previously issued assertions.

## 11. Copies, Privacy Data, and Retention Scope

### 11.1. More Than Just the Users Table

Identity assets and related data can appear in:

- Permission or session caches.
- Queued background jobs.
- Application logs, audit logs, and diagnostic data.
- Support tools, exports, and admin reports.
- Backups and recovery environments.

Track which data is copied, its purpose, who can access it, and its retention period.

### 11.2. Surrogate Identifiers Can Still Link to People

Replacing email with an internal ID can reduce direct personal data in a channel. However, if that ID can be linked to an account or is used stably across sources, the data can still create privacy impact.

Classification must consider linkability and aggregation context. Do not assume every surrogate ID is completely anonymous data.

### 11.3. Inventory Records Also Need Protection

Lists of privileged accounts, permission scopes, trust sources, and secret management locations can help an attacker understand system structure.

Inventory records need read, edit, and export access controls. Having enough information to manage assets does not mean concentrating directly usable secrets into the same document.

## 12. Verification Matrix and Evidence to Retain

| Scenario | What to Observe |
|---|---|
| Two sources issue the same subject ID | Not automatically attached to the same account |
| User changes email address | Does not transfer permissions to another subject or create out-of-process links |
| Submitting self-asserted role or organization attributes | Does not escalate permissions |
| User leaves A but remains in B | Permissions in A and B handled within proper scope |
| Using old token after revocation | Validity obeys specified bounds |
| Running job with broad machine identity | Processed data stays within permitted context |
| Retiring a service using a machine account | Permissions, credential issuance, and related assets handled |
| Performing privileged account recovery | Proper authority, verification strength, and auditing |
| Triggering sign-in or recovery errors with test data | No secrets disclosed in logs and messages |
| Unauthorized change to source config or verification keys | Change prevented or detected per requirements |
| Restoring a backup containing old permissions | Does not reactivate out-of-policy permissions |

Positive cases are needed to confirm the system still meets business needs. Scenarios must be tied to the tested code version, configuration, permission policy, and environment.

API testing does not replace reconciling actual permissions of service accounts. Configuration inspection also does not prove application identity mapping is correct. Evidence should be combined according to the nature of the requirement.

## 13. Prioritizing and Maintaining Classification Across the Lifecycle

### 13.1. Prioritizing by Blast Radius

Review priority can focus on:

1. Identities capable of altering trust sources, granting permissions, or releasing software.
2. Credentials enabling access across multiple organizations or environments.
3. Recovery paths capable of substituting for privileged sign-in controls.
4. Machine identities without clear owners or remaining purpose.
5. Sessions and caches failing to meet revocation policies.
6. Copies and logs containing unexpected identity data or secrets.

Priority must reflect impact and likelihood in the specific system. Marking every asset at the highest level obscures the information needed to allocate work.

### 13.2. Linking to Requirements and Architecture

Each critical asset should trace along the chain:

```text
Identity asset
  -> subject, permissions, and blast radius
  -> risk
  -> security requirement
  -> enforcing component
  -> verification criteria
  -> evidence and accountable owner
```

For example, the "membership relationship" asset links to cross-organization access risk, requirement ID-REV-01, enforcement at APIs and workers, and timeline-based revocation testing.

### 13.3. Changes Requiring Re-Evaluation

- Adding an identity source or account-linking mechanism.
- Opening the application to new organizations or adding roles.
- Switching integrations from user accounts to machine identities.
- Adding pipelines, support tools, or recovery paths.
- Changing session lifetimes, revocation mechanisms, or caches.
- Migrating data, logs, secrets, or recovery environments.
- Retiring a service or changing owners.

When changes occur, update affected profiles, requirements, and evidence. Classification is living management information alongside the system.

## 14. Common Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Inventorying only human accounts | Misses machine identities and privileged pipelines | Follow every subject able to access or modify the system |
| Treating every identifier as secret | Fails to distinguish impact and protection methods | Assess confidentiality, integrity, availability, and linkability separately |
| Treating public data as needing no protection | Verification keys or configurations get replaced | Protect integrity according to trust role |
| Using email as the sole linking basis | Confuses subjects when emails change or get reassigned | Manage stable IDs, sources, and linking workflows |
| Protecting only passwords | Ignores tokens, permissions, recovery, and configuration | Inventory all identity relationships and dependencies |
| Leaving service accounts ownerless | Permissions persist after need ends | Bind purpose, responsible team, and revocation conditions |
| Assuming locking an account revokes all access | Tokens and cached permissions stay valid | Specify validity per asset type and verify over time |
| Copying secrets into inventory documents | Creates another sensitive access store | Record only references and necessary management info |
| Restoring permissions from old backups without reconciliation | Revives revoked access | Verify against current policy before serving traffic |

## 15. Applied Exercise

A learning platform has learners, instructors, organization admins, a grading job, and a release pipeline. Users sign in from two identity providers, and the support team operates an account recovery workflow.

Perform the following:

1. List at least eight identity or related control assets.
2. Distinguish subject, identifier, credential, session, and permissions in each case.
3. Select one public asset needing high integrity and one secret with large blast radius.
4. Write a profile for the grading job identity, including owner, permissions, environment, and lifecycle.
5. Describe the risks when two providers share a subject ID or when a user changes email.
6. Write requirements for mapping, credential protection, revocation, logging, and recovery.
7. Choose observable acceptance criteria, including when a user leaves one organization while retaining permissions in another.
8. Identify copies or support tools that might hold identity data and how to manage them.

The profiles should help readers answer whom an asset represents, what permissions it can create, who is accountable, when it expires, and what evidence confirms those limits are enforced.
