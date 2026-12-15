# Pseudonymous identity

## 1. What is a pseudonymous identity?

A **pseudonymous identity** is an identity represented by an alias or substitute identifier, allowing a system to recognize a subject within a defined scope without directly using their real name or direct identifying attributes.

For example, a training application may recognize an employee by the code `p_train_7cf2`. The application saves learning progress and checks this subject's permissions without needing to know their full name, email, or enterprise-wide employee ID.

A pseudonymous identity can still be an authenticated identity. A user can sign in with a strong method; the application then receives only an appropriately scoped identifier. **Hiding the real name from the application does not mean skipping authentication.**

The goal of this representation is to reduce identifying information sent where it is not needed, while controlling the ability to link activities of the same subject across systems. It does not by itself guarantee that the subject cannot be re-identified.

In IAM, pseudonymous identities must work alongside authentication, session management, RBAC/ABAC, SSO, identity federation, and auditing. Replacing a user's name with an opaque string is only a small part of the design.

After this lesson, learners should be able to explain within what scope an alias operates, recognize correlation paths outside the primary identifier, and choose an identity model suited to usage requirements.

## 2. Distinguishing pseudonymity from closely related concepts

| Concept | Characteristic | Example | Limitation to remember |
| --- | --- | --- | --- |
| Named identity | Represented directly by identifying information | Profile with full name and work email | Easily exposes more information than the application needs |
| Pseudonymous identity | Uses a substitute identifier within a scope | Subject `p_train_7cf2` in the learning application | Can still be correlated or re-identified |
| Anonymous access | Does not establish a recognized user identity under the service's model | Viewing a public page without signing in | Metadata may still permit tracking or inference |
| Pseudonymization | Process of replacing identifying information with an alias | Replacing employee ID with an app-specific code | Mapping and remaining data must be protected |
| Anonymization | Processing aimed at eliminating identifiability under a defined evaluation model | Data processed so it can no longer be attributed to an individual within the evaluation scope | Not achieved merely by dropping names or replacing with IDs |
| Encryption | Protecting content via a keyed cryptographic mechanism | Encrypting a data field at rest | Does not by itself create identity separation across applications |
| Tokenization | Replacing data with a surrogate value, typically with a mapping mechanism | Using a substitute code from a token vault | "Token" here is not automatically an OAuth access token |

A forum account named "Sea Breeze" can be a pseudonymous identity if the service recognizes the same subject across uses without disclosing their real name. However, if the profile still displays a work email and portrait photo, actual identity concealment may be very low.

Similarly, an event table containing only `user_id` where each row is paired with schedule, location, and a rare job title is not necessarily hard to attribute to a specific person.

## 3. An alias is neither an authentication credential nor an access permission

Three roles must be separated:

1. **Identification:** which code is used to reference the subject?
2. **Authentication:** what evidence allows accepting the request as belonging to that subject?
3. **Authorization:** what is the subject allowed to do on which resources?

An alias typically performs only the first role. Knowing the code `p_train_7cf2` does not allow someone else to sign in or read that subject's learning progress.

For example:

```text
subject = p_train_7cf2
action = learning-progress.read
resource.owner = p_train_7cf2
```

The API must still authenticate the request and verify ownership. Do not accept a `subjectId` self-sent by the client and treat it as an authenticated identity.

Unpredictable aliases can reduce certain forms of identifier enumeration, yet do not replace object-level permission checks. A URL containing a random code still needs access control if the resource is not designed for public sharing.

Conversely, if the system intentionally uses a secret link as a capability to grant permissions, that value is also acting as an access-bearing credential. That model should not be confused with an ordinary subject identifier.

## 4. Three questions defining the scope of an alias

### 4.1. Who needs to recognize the same subject?

A learning application needs to link multiple sign-ins to restore progress. Therefore, it usually needs a stable alias within the learning account scope.

An aggregate report might not need user IDs at all. An activity that only needs to distinguish sessions can use short-lived identifiers, though you must not assume changing IDs every session eliminates linkability via other data.

Alias stability must serve a specific purpose. The more durable and widely visible a code is, the more convenient it is for tracing, yet the easier it becomes a data join key.

### 4.2. Which systems are allowed to correlate activities?

Suppose an enterprise has a training application and a discussion forum. Both must verify membership, yet do not need to automatically merge users' activity histories together.

Two different aliases can be issued:

```text
Internal subject: usr_710

In training app: p_train_7cf2
In forum:        p_forum_a918
```

If both applications also receive `employeeId = E0710`, changing `sub` does not stop them from joining data by employee ID. Scope lies not only in the primary identifier, but across all shared data.

Scope can be based on application, application group, tenant, or processing purpose. It must be clearly defined rather than assuming "one code per place" suffices for all cases.

### 4.3. Who is allowed to know or recover the link?

In a federated identity model, the IdP or mapping service may know which internal subject an alias belongs to. The application knows only its own alias.

Some services use user-chosen aliases and store neither real names nor mappings to real-world identities. Therefore, not every pseudonymous identity has a table to look up a real name.

When a re-identification mechanism exists, you must define who can use it, for what purpose, and what audit trail it leaves. Not every application administrator should be granted access to the full identity mapping.

## 5. Identity separation model in an IAM system

```mermaid
flowchart TD
    U["User"]
    IDP["IdP: authenticates subject"]
    M["Scoped alias creation and management service"]
    V["Protected mapping store"]
    A["Training app: p_train_7cf2"]
    B["Forum: p_forum_a918"]
    C["Authorized tracing workflow"]

    U -->|"Provides authentication evidence"| IDP
    IDP -->|"Identified internal subject"| M
    M <-->|"Controlled read or create link"| V
    M -->|"Auth result for training scope"| A
    M -->|"Auth result for forum scope"| B
    C -->|"Requests link for permitted purpose"| V
```

The diagram describes one option using a mapping store, not a mandatory structure for every system. Passing authentication results must use appropriate protocols and protections; do not simply send an alias string and expect the application to trust it.

At the training application, the principal can be mapped from the external identifier to a local account. The application stores progress under that local key and does not need to store the original HR ID.

The service holding mappings becomes a sensitive component. If accessed without authorization, it can expose links across multiple applications even though each individual application only holds one alias.

## 6. Aliases in SSO and OIDC

### 6.1. SSO does not require every application to see the same user ID

SSO allows reusing a sign-in result within an appropriate trust relationship. Applications can still receive different subject identifiers.

In OIDC, subject identifiers can be issued under a public or pairwise model. With pairwise subject identifiers, the `sub` value is differentiated by the sector to which the client belongs. Clients in the same sector may receive the same value for a subject.

Therefore, pairwise should not be described as "every client is guaranteed to always have a different code." Client grouping and sector configuration determine correlation boundaries.

### 6.2. Applications must still verify authentication results

Illustrative claims excerpts for two audiences:

```json
{
  "iss": "https://id.example.test",
  "sub": "p_train_7cf2",
  "aud": "training-app"
}
```

```json
{
  "iss": "https://id.example.test",
  "sub": "p_forum_a918",
  "aud": "discussion-app"
}
```

These are data excerpts illustrating identifier scope, not complete tokens. The application must verify evidence and protocol constraints before trusting claims.

Within the issuer's scope, the application uses the appropriate `sub` to identify the subject. When storing external links, both issuer and subject must be preserved; do not assume `sub` is globally unique.

An opaque-looking `sub` string does not by itself prove the system has a sound privacy-preserving design. You must also inspect other claims, sector configuration, metadata, and the APIs the application can call.

### 6.3. Pairwise subjects do not block every form of correlation

Two applications can still link users if both receive:

- Email or phone number.
- Shared employee ID.
- Another stable identifier in a custom claim.
- A rare set of attributes sufficient for inference.
- Tracking data or information from a shared intermediary system.

The IdP also knows which applications a user signs in to. Pairwise subjects primarily limit using the subject identifier directly to correlate across separated scopes; they do not make activity invisible to all parties.

If the identity platform already supports pairwise identifiers, configure and test the scope of that feature rather than building a custom replacement without understanding the identifier contract.

## 7. Ways to generate aliases and trade-offs

### 7.1. Random codes with a mapping store

One approach is issuing a sufficiently strong random code for each subject-and-scope pair, then storing the mapping:

```text
(internalSubjectId, pseudonymScope) -> pseudonymousId
```

The data store needs appropriate uniqueness constraints and collision handling when issuing codes. The same subject signing in again within the same scope must receive the exact prior alias if the application requires continuity.

The advantage is easy per-link management without exposing internal code structure. The trade-off is having to protect, back up, and operate the mapping store.

A randomness source suited to security objectives should be used. Sequential codes or codes directly embedding tenant, department, and employee number can reveal unnecessary structure.

### 7.2. Keyed and scoped derived values

Another option is deriving codes via a keyed mechanism, such as the following logical model:

```text
pseudonym = Encode(
    HMAC(
        key,
        CanonicalEncode(
            domain = "iam-pseudonym",
            scopeId,
            internalSubjectId,
            derivationVersion
        )
    )
)
```

This is a conceptual description, not a complete cryptographic implementation guide. Key management, input encoding, output length, and version rotation processes must be properly designed.

`scopeId` in the formula is a system-managed alias scope, not synonymous with OAuth scope. Do not allow clients to arbitrarily pick a scope to obtain another application's identifier.

This approach can reduce the need to store individual mappings, yet creates dependency on the key and derivation rules. If the key is exposed alongside required input data, separation can be weakened. Rotating keys can also change all output codes without a migration plan.

### 7.3. Why directly hashing emails is usually insufficient

Simple example:

```text
pseudonym = SHA256(email)
```

There are at least three problems:

1. Emails can be guessed or enumerated; a receiving party can hash candidate values and compare.
2. Using the same formula across multiple applications yields the same output, facilitating cross-app correlation.
3. Email changes or reassignments can break continuity and account mappings.

Adding a public constant does not eliminate testing candidate values. Keyed mechanisms with scope separation address several risks differently from direct hashing, yet still require protecting accompanying data and key lifecycles.

### 7.4. Selection table by need

| Approach | Suitable when | Watch out for |
| --- | --- | --- |
| Random code with mapping | Need per-link control and stable codes | The mapping store is a sensitive asset |
| Scoped keyed derivation | Need deterministic output from subject and scope | Key protection, version changes, and maintaining links |
| IdP pairwise identifier | Using identity federation via a supporting platform | Sector configuration, claims, and per-application mapping |
| User-chosen alias | Communities or products needing custom display names | Names can collide, change, or leak identity; separate from account keys |

Encrypting an email can protect content at rest or in transit in an appropriate design, yet does not automatically prevent applications from correlating data. You must assess who holds decryption keys, whether output is deterministic, and where else other identifiers appear.

## 8. Stable aliases, changes, and account lifecycle

### 8.1. Keep continuity in the right scope

If an application needs to save progress, changing the alias after every login can create fragmented accounts. If a code must change, an authorized migration mechanism is needed to preserve data and ownership.

Do not reassign aliases of departed users to other users. If the application treats that code as the old subject key, the new user may wrongly receive old data or permissions.

In multi-tenant systems, determine whether aliases change when a subject joins, leaves, or switches organizations. There is no single right choice for every product; what matters is preserving exact scope and avoiding unintended permission inheritance.

### 8.2. Changing an alias does not automatically erase historical links

If the application stores a table linking old and new codes, it can still correlate activity. If URLs, logs, or other records retain old codes, changing the display code does not remove those join points either.

Rotating an alias can meet specific needs, yet should not be described as automatically erasing trails or making data anonymous.

### 8.3. Account recovery still needs appropriate evidence

Users who forget login details cannot simply supply a public alias to reset an account. Recovery must verify evidence according to the service's model.

With federated identities, the application can rely on the IdP's authentication and recovery workflows. With standalone pseudonymous accounts, the service needs its own mechanism. If no recoverable information is retained, that limitation must be understood at design time.

Do not automatically relink accounts merely because the requester provides the same email or display name. Those attributes can change, be compromised, or be reassigned.

### 8.4. Key changes and backups are identity issues

If aliases are derived from a key, unplanned key rotation can cause the application to treat an existing user as a new subject. If a mapping store is used, losing the store can disconnect application data from login accounts.

Recovery, version migration, and backup handling must be defined. Recoverability must be balanced with restricting who can access identity links.

## 9. Reducing re-identification from accompanying data

It is not only the primary identifier that reveals a subject. Seemingly harmless attributes can combine into a very distinctive signature.

For example, a forum receives only an alias, yet the profile has:

```text
Department: internal audit
Office: 8-person branch
Job title: department head
Start date: a specific date
```

People familiar with the organizational structure can guess the user even without a real name.

Useful questions when deciding on claims or data fields:

- Does the application truly need this field?
- Can a coarser value be used, such as department group instead of specific job title?
- Does the data need to be sent on every login, or only when a feature requests it?
- Is another stable identifier accidentally being shared?
- Do user-posted content, attachments, or URLs reveal identity?

Network addresses, devices, activity timing, and shared analytics tools can also create linkability. Pseudonymous identity is part of data minimization and correlation restriction, not a replacement for reviewing the entire data flow.

## 10. Controlling permissions on pseudonymous data

Pseudonymity does not make data non-sensitive. Learning progress, discussion content, access history, or product usage records still require protection appropriate to their nature.

At the application, a local subject key can be used to check ownership:

```text
function readLearningProgress(request, progressId):
    principal = verifiedApplicationPrincipal(request)
    if principal is absent:
        return unauthenticated()

    progress = loadProgressInAllowedTenant(
        principal,
        progressId
    )
    if progress is absent:
        return resourceNotAvailable()

    if progress.ownerSubjectId != principal.localSubjectId:
        if not policy.canReadOthersProgress(principal, progress):
            return deny()

    return permittedProgressFields(progress, principal)
```

This snippet illustrates logical responsibilities only. The acting identity must come from the verified context; a subject ID in a URL or body is not an authentication source.

RBAC can grant learning-management permissions; ABAC can restrict by tenant, class, or supervisory relationship. These permissions still need clear scope. Do not grant permission to read all records simply because data uses aliases.

For data-analytics workloads, reading, exporting, and joining permissions must also be restricted. A service may not need user names yet still build detailed behavioral profiles from a stable alias.

## 11. Auditing without excessively expanding linkability

An application may need to answer "which subject modified this resource?" using an alias within its scope. Not every audit record requires a real name or global employee ID.

Necessary facts can be logged such as:

```json
{
  "requestId": "req_420",
  "application": "training-app",
  "localSubjectId": "subject_882",
  "action": "learning-progress.update",
  "resourceId": "progress_661",
  "decision": "allow"
}
```

Additional information such as tenant, timestamp, and policy version is chosen per tracing needs. Do not log full tokens, credentials, or mapping tables into application logs.

If there is a legitimate requirement to link an event to an internal identity, use an authorized workflow where mappings are managed. The workflow can record purpose, scope, operator, and result. Approval level should be commensurate with impact.

A centralized logging system holding both global internal IDs and all aliases can inadvertently become a cross-application correlation store. That store must be controlled as strictly as a mapping component, rather than treating logs as low-sensitivity data.

## 12. Common confusions

| Confusion | Why it is insufficient | How to handle |
| --- | --- | --- |
| Not storing real names means anonymous | Attributes and history can still re-identify | Evaluate both linkability and inference |
| Random UUIDs automatically create privacy | Same UUID used everywhere still joins data | Define usage scope and accompanying data |
| Hashing email is a safe alias in all cases | Emails are guessable and outputs can be shared | Choose code-generation mechanism by risk model |
| Pairwise subjects block every form of linking | Emails, custom claims, and metadata still create join points | Minimize data and inspect the entire flow |
| Knowing an alias grants account access | Identifier is not authentication evidence | Authenticate and check permissions separately |
| Pseudonymous data needs no authorization | Data can still be sensitive and linkable | Apply least privilege to data and mappings |
| Changing an alias erases history | Old codes and join tables may still exist | Manage data lifecycle and correlation points |
| Every administrator needs to know real names | Operational tasks may only need local codes | Separate application admin rights from re-identification rights |

## 13. Scenarios for self-analysis

### Scenario 1: different subjects yet same email

Two applications receive different pairwise subjects, yet both receive the work email.

**Analysis:** subject identifiers were separated, yet email still allows direct joining. If one application does not need email, avoid releasing that attribute to it. Do not evaluate separation solely by the `sub` field.

### Scenario 2: rotating keys causes a new account to appear

The alias-derivation service rotates its key. On the next login, the application creates a new profile because it cannot find the old code.

**Analysis:** rotating the key changed the identifier key the application relied on. A controlled migration plan is needed to avoid data loss or automatically merging accounts via error-prone attributes like email.

### Scenario 3: support needs to handle an incident

A support agent has a request ID and an alias without knowing the user's real name.

**Analysis:** many issues can be handled right within the application scope using the request ID and local account. If linking to an internal identity is needed, use appropriate permissions and workflows; do not open the entire mapping store merely for convenience.

### Scenario 4: exporting "de-named" data

A team exports activity history with a durable user ID, rare job title, and detailed timestamps, then calls it anonymous data.

**Analysis:** removing names does not eliminate durable identifiers or inferable attributes. Purpose, recipients, and required level of detail must be established before evaluating re-identifiability.

## 14. Choosing a model fit for purpose

When designing pseudonymous identity, clearly define:

1. How long does the application need to recognize the same subject?
2. Which scope is permitted to share the same alias?
3. Who holds the mapping or derivation key, and who may use it?
4. Which claims, logs, and metadata still create correlation points?
5. How do alias rotation, account recovery, and permission revocation occur?
6. Are authentication and permission checks still complete?

A sound model lets a system maintain necessary continuity and accountability within the right scope, while reducing distribution of direct identifiers and out-of-purpose data linking. An alias is a choice about how identity is represented and linked; its quality depends on the entirety of how IAM issues, transmits, uses, and manages that identifier.
