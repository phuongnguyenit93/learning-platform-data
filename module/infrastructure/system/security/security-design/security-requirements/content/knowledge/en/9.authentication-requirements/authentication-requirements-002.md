# Unique identifier

## 1. What goal does a unique identifier serve in authentication?

A **unique identifier** enables the system to unambiguously determine the subject to which authentication evidence, sessions, permissions, and events refer within a defined domain.

For example, when someone signs in with the name `minh.nguyen`, the system must look up the exact account to verify evidence, create a session, and evaluate permissions. If the same name within the same context could point to two accounts, or if an old identifier was reassigned to another person, authentication and accountability could fail even when password verification works properly.

In this lesson, a **subject** is an identity managed and assigned permissions by the system, often called a principal. A subject may be a user account, service account, or integrated identity. One real person may have multiple subjects for different purposes; identifier uniqueness does not itself prove "one person has only one account."

The specification must answer:

- Which identifier is used as a stable reference to the subject?
- Which names are used solely for account lookup or display?
- Is it unique within the system, organization, directory, or identity source?
- What are the normalization and collision-handling rules?
- What happens upon renaming, account linking, deletion, or restoration?
- What evidence proves an identifier cannot be mistakenly bound to another subject?

The goal is to connect identity confusion or takeover risks to concrete requirements across authentication, authorization, data, logging, and recovery in the development lifecycle.

## 2. Separating values commonly lumped together as "ID"

| Value | Role | Should it be used as a long-term subject reference? |
|---|---|---|
| Internal subject ID | Canonical reference to a system-managed identity | Yes, if stable, clearly scoped, and not reassigned against rules |
| Username | Value for users to select an account within a sign-in namespace | Not by default; may change or be reissued under policy |
| Email or phone number | Contact address, which may serve as a sign-in alias or verification channel | Not by default; may change owners, be shared, or have multiple representations |
| Display name | Helps humans recognize accounts in the UI | No; multiple subjects can share the same name |
| External source subject ID | Reference issued by an external identity source | Only when paired with the source identifier and a verified lifecycle contract |
| Session ID | Reference to a single sign-in instance or state | No; sessions have a different lifecycle from accounts |
| Role and tenant | Context for authorization, ownership, or administration | Does not replace subject ID; one subject can hold multiple relationships |
| Authentication secret | Evidence or means to exercise an identity | No; must have separate management, rotation, and revocation mechanisms |

Knowing a subject ID does not mean the subject has been authenticated. An ID may appear in URLs, logs, or interfaces. If merely knowing the ID grants access to data, the ID has taken on an authorization capability that the design must recognize and protect separately.

Unpredictable IDs can reduce certain enumeration vectors, but they do not substitute for checking authentication evidence or object-level authorization. Sequential IDs also do not inherently break authentication if the system does not rely on hiding IDs to grant access.

## 3. Defining uniqueness scope

### 3.1. Uniqueness always requires a namespace

A string can be unique in one domain while colliding in another. `admin` in organization A is not automatically `admin` in B. The ID `subject-17` from identity source X does not automatically represent the same subject as `subject-17` from Y.

A **namespace** is the domain over which uniqueness rules and subject lookup apply. The specification should state it explicitly rather than using an unbounded word like "global."

| Model | Meaningful lookup key | What must be controlled |
|---|---|---|
| Single shared account directory | Sign-in namespace and normalized value | Alias collisions within the same namespace, renaming, and lifecycle |
| Accounts isolated by organization | Organization/directory ID and alias within that domain | Determine the domain before lookup; do not arbitrarily pick one matching account |
| External identity sources | Trusted source configuration and source subject ID | Do not accept arbitrary sources; do not merge matching IDs from different sources |
| Single account across multiple tenants | Stable subject ID and separate membership relations | Do not turn a role in one tenant into a role in another tenant |

A design may use an internal ID unique across the entire identity system, while aliases are unique only per directory. These two decisions are distinct and must be specified separately.

### 3.2. Selecting context before resolving the account

If the same username is allowed across multiple organizations, the system must know which organization to search according to defined rules. A domain name, organization selector, or request hint may be used to select the namespace, but does not itself prove the user has rights in that domain.

Do not query across all domains and pick the first record. Resolution must yield a single subject per contract, or fail/request context clarification without mistakenly binding the wrong account.

After authentication, permissions and membership still must be checked. Finding an account in a directory does not mean access is granted to every tenant the caller specifies.

### 3.3. Value uniqueness is not person uniqueness

One person having a personal account, an administrative account, and an account in another organization can be a valid design. Conversely, an account shared by multiple people undermines distinction and accountability even though the account ID is unique.

If the business requires limiting multiple accounts per real person, dedicated requirements and verification mechanisms are needed. That cannot be inferred from an email, phone number, or randomly generated ID.

## 4. Stable subject IDs and mutable aliases

### 4.1. Using the canonical reference for sessions, permissions, and data

The internal subject ID should be used to bind authentication credentials, memberships, permissions, sessions, and events by design. A username or contact address is an attribute or a mapping to that ID.

```mermaid
flowchart LR
    N[Username or alias in defined namespace] --> R[Unambiguous resolution]
    R --> P[Stable subject ID]
    E[Verified external source and external subject ID] --> R
    P --> C[Credentials and account status]
    P --> S[Accepted sessions and evidence]
    P --> M[Tenant memberships and permissions]
    P --> L[Audit event references]
```

The diagram does not prove that the mappings are already protected. Changing a mapping is an action that can impact authentication and must have appropriate permissions, rules, and evidence.

### 4.2. Renaming must not change the subject

If account `user-demo-017` changes its username, its permissions and data must continue referencing that exact ID. Do not create a new subject solely because the name changed, unless it is an explicit business workflow with controlled relationship transfer.

Conversely, if an old alias is reissued to a new account per policy, the new account must not inherit the permissions, data, sessions, or credentials of the previous owner.

For instance, storing permissions by email and then reissuing that same email to a new employee can cause the newcomer to receive the former employee's privileges. Using a stable ID for permission relationships and handling alias mappings across their lifecycle prevents this kind of mix-up.

### 4.3. Never automatically reassign issued IDs

Rules must prevent an old subject ID from being assigned to another subject within the committed management domain and lifecycle, even after suspension, deletion, or restoration. A constraint preventing duplicates only in an active table may be insufficient for historical records deleted from that table.

A non-reusable ID generator, minimal tombstone markers for issued IDs, or an appropriate namespace/generation scheme may be needed. Retaining such records must have a dedicated purpose, access control, and retention policy; it is not an excuse to retain all personal data indefinitely.

Replicas, sessions, tokens, and external systems may still reference old IDs. Therefore, historical impact must be evaluated rather than merely checking whether two current rows share the same ID.

## 5. Alias normalization and unambiguous resolution

### 5.1. Representation rules are part of the contract

The specification must define length, character set, whitespace handling, case sensitivity, Unicode representation, and error reporting for each alias type. The chosen rules must be consistent across registration, sign-in, renaming, recovery, and admin tools.

For example, if a project specifies case-insensitive usernames, `Minh` and `minh` must be treated as the same value per the chosen rule. The UI cannot treat them as duplicates while the store allows two accounts, or vice versa.

Do not apply a single transformation to every type of identifier. External subject IDs may be opaque strings that must be preserved verbatim; forcing lowercase, stripping diacritics, or truncating characters can merge two distinct subjects.

Email addresses also require an appropriate handling contract. Do not apply provider-specific rules—such as ignoring certain dots in an address—to all addresses and treat them as the same person.

### 5.2. Distinguishing policy-level equivalence from visual similarity

Two strings that look alike can be different values; two different representations can be treated as equivalent by policy. Normalization alone does not solve all confusing-name issues.

If confusable names, control characters, or spoof-inducing displays must be restricted, dedicated rules and test criteria are required. Do not arbitrarily merge all visually similar names into a single account.

### 5.3. Avoiding ambiguity across alias types

A single sign-in box might accept either username or email. If queried with "name equals X or email equals X" and the first record is picked, X could be account A's username and account B's email.

The design must prevent collisions within a shared resolution space, or select the type/domain unambiguously and guarantee uniqueness within that domain. When multiple candidates are detected, resolution must fail according to contract instead of arbitrarily choosing one subject.

Changing normalization rules is also a security change. Existing data must be checked for collisions, with a migration plan and rules for handling old sessions or aliases; do not automatically merge accounts if a new rule causes two values to collide.
