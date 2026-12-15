# Attribute privacy

## 1. What is identity attribute privacy?

Attribute privacy is controlling identity attribute data throughout collection, usage, sharing, retention, and disposal. The goal is for each party to receive and process only information suited to its defined task, within the necessary scope and duration.

For example, an enterprise learning portal needs to identify who logged in, know whether that person is still an employee, and check whether they may enroll in a course. It does not inherently need salary, home address, full date of birth, or the entire history of privileged groups in the directory.

Suppose the IAM system issues the entire HR profile to every application for integration convenience. The token has a valid signature, transit is encrypted, and the application is the intended recipient. Data is still overshared: the learning application is receiving information that serves none of its tasks. This problem is not solved merely by strengthening signatures or TLS.

In IAM, attributes are both information about a subject and potential inputs to authorization. Privacy must go hand in hand with accuracy, authoritative sources, and fact freshness. Never replace a trusted attribute with a client-declared boolean just to reduce the number of fields sent.

After this lesson, learners should be able to:

- Identify direct identifiers, linkable data, and information inferred from attributes.
- Design attribute release by recipient, purpose, and tenant scope.
- Use derived facts or decision outcomes when full raw values are unnecessary.
- Understand benefits and limits of pairwise identifiers, masking, and encryption.
- Control copies in tokens, caches, logs, exports, and downstream systems.
- Read a Java example building allowlisted responses and reading only attributes needed for release.

Schemas, applications, field names, and policies in the examples are hypothetical designs for learning. They are not a universal protocol profile applicable to every system.

## 2. Privacy is not just hiding passwords

Passwords, private keys, or OTP secrets must be protected as authentication material. However, many non-secret attributes still carry privacy impacts.

| Data group | Example | What could be disclosed |
| --- | --- | --- |
| Direct identifiers | Personal email, phone number, employee ID | Linking attributes to a specific person |
| Stable identifiers | Subject ID, enterprise-wide user ID | Correlating activity across apps or over time |
| HR attributes | Department, job title, direct manager | Organizational position and relationships |
| Memberships and roles | Investigation group, privileged admin group | Duties or privileges that should not be widely exposed |
| Authentication facts | Authenticator type, login time, assurance level | Access habits or security mechanism details |
| Contextual data | Location, device, access network | Activity and subject-tracking capabilities |
| Derived attributes | Eligible to participate, meets age requirement | A conclusion about the subject even without raw inputs |

This is a technical grouping for analyzing data flows, not a legal classification table. Sensitivity depends on context: an ordinary-looking group name can reveal a confidential project or a special user status.

Individual fields can also be weakly identifying alone yet become identifying in combination. A small department, office location, and rare job title may suffice to identify someone, even if the response omits name and email.

Therefore, the question to ask is not just "is this field a secret?" but also "does the recipient need to know it, what data could they join it with, and may they reuse it for other purposes?"

## 3. Tracking attributes across the entire lifecycle

```mermaid
flowchart LR
    A[Attribute sources] --> B[Collect and verify]
    B --> C[Identity store]
    C --> D[Usage and release policy]
    D --> E[Receiving application]
    E --> F[Caches, logs, exports, replicas]
    F --> G[Retention expiry and disposal]
```

Each step raises a different question:

| Step | Design question | Example control |
| --- | --- | --- |
| Collection | Is fetching this attribute needed for the task at hand? | Do not ask for date of birth when only eligibility status is needed |
| Verification | Which source may assert the value? | Employee status comes from a managed source |
| Storage | Is storing a copy necessary, or can it be queried on demand? | Separate business profiles from minimal login facts |
| Usage | Which flows are permitted to read it? | Separate policies for login and sending notifications |
| Release | Which recipient may see which fields? | Allowlists per recipient and purpose |
| Copying | Which secondary systems receive the data? | Restrict token payloads, caches, and logs |
| Disposal | When do data or copies reach end of purpose? | Expiration, deletion, and backup-restoration handling rules |

Hiding a field in the UI does nothing if the API still sends it in JSON. Removing a claim from new tokens does not delete copies in old tokens, already-written logs, or exported files.

Designs must know where copies are created and who manages them. An attribute list in the central database does not describe the full scope of data already shared.

## 4. Function-based attribute minimization

### 4.1. Collecting less and releasing less are two different things

An HR repository may need home addresses to do its job. That does not mean every relying party of the IdP needs addresses. Similarly, an application should not necessarily store an attribute even if it is permitted to use it transiently for a decision.

NIST SP 800-63C-4 emphasizes exchanging the minimum necessary data between IdP and relying party, and notes using derived attributes instead of full values where appropriate. This provides the technical basis for determining each recipient's needs rather than releasing the whole profile. [Source: NIST SP 800-63C-4, Data Minimization](https://pages.nist.gov/800-63-4/sp800-63c.html).

In the learning portal example:

```text
Function: determine whether the user may enroll in an internal course.

Facts likely needed:
    identifier for the learning application;
    active employee status;
    course eligibility outcome.

Facts not inherently needed:
    salary;
    home address;
    full date of birth;
    all privileged groups;
    HR profile history.
```

### 4.2. Derived attributes must keep provenance and meaning

Instead of sending the entire employment contract, the system can send `employeeActive`. Instead of sending detailed HR criteria, an authoritative source can provide `trainingEligible` for a specific program.

Explicitly define:

- Who has authority to compute the derived result?
- Which course, tenant, or purpose does the result apply to?
- When was it confirmed and how stale may it be?
- When origin facts are missing, is the result indeterminate or a specific value?
- Does the recipient genuinely need the value, or only an allow decision for an action?

`trainingEligible=true` sent by a browser cannot replace facts from the governance system. A trusted-source boolean, a self-declared boolean, and a default value share the same data type yet carry different assurance.

Derived values are not automatically anonymous or non-sensitive either. Knowing who is eligible for a program can enable inferences about that person. If an API lets callers query many granular conditions repeatedly, a recipient can reconstruct near-raw inputs across multiple queries.

### 4.3. Do not send raw data everywhere just to decide

One approach lets a policy engine or managed fact service process sensitive attributes and return conclusions with appropriate scope and lifetime. Business applications receive only what they need to enforce.

This approach reduces the number of places holding raw data while concentrating responsibility at the decision component. That component still needs least-privilege access, audits, query controls, and data protection. Moving data to another service does not eliminate risk by itself.

## 5. Attribute release policies

### 5.1. Evaluating recipient, purpose, and scope

A release decision can rely on:

```text
identified subject and tenant
    + recipient identity
    + registered function or purpose
    + requested attribute list
    + source policy and applicable runtime conditions
    -> permitted attribute release set
```

In the example, a policy table might be:

| Recipient | Purpose | Required attributes | Optional attributes |
| --- | --- | --- | --- |
| `learning-portal` | Learning portal sign-in | Recipient-scoped ID, `employeeActive`, `trainingEligible` | `displayName` |
| `learning-portal` | Course notification signup | Recipient-scoped ID, `workEmail` | `displayName` |
| `expense-service` | Evaluate expense feature rights | Recipient-scoped ID, relevant condition outcomes | Per separate contract |
| `support-console` | Support an assigned ticket | Ticket reference ID and ticket-serving fields | Per support-case policy |

These rows are hypothetical designs. That an app needs email for notifications does not mean email must be included in every login token for that app.

### 5.2. Recipients must not decide their own authority

If a client sends `purpose=SUPPORT_INVESTIGATION`, the server must not treat that string as proof of investigation rights. Purpose must bind to client type, endpoint, workflow, and authenticated scope.

Similarly, `requestedAttributes` only expresses a request. It must be checked against server-side policy. An API accepting an arbitrary field list and returning every field on the entity creates unintended data exposure.

Tenant and subject must also be confirmed. A request from a tenant A app must not switch to reading profile B merely by swapping an ID. Reading attributes requires permission on both the object and individual fields.

### 5.3. Distinguishing notice, runtime choice, and authorization

A screen explaining which attributes a recipient will receive helps users understand the transaction. For optional attributes, the system may allow opting in or out within permitted feature bounds.

That choice does not replace authorization: users cannot grant any app permission to read attributes they themselves have no policy authority to share. Conversely, an "agreed" label must never serve as a flag bypassing recipient, tenant, or purpose restrictions.

In the example, `displayName` can be omitted when the user declines to share it, whereas a workflow needing email must handle missing email eligibility per contract. Never silently pull email from another field to bypass an applied choice.

## 6. Identifiers, correlation, and pairwise subjects

### 6.1. One ID used everywhere enables data correlation

If every application receives the same employee ID or email, parties can join events for the same person even if each system holds only part of the data. Renaming the field to `anonymousId` does not remove linkability if the value stays globally stable.

Even random IDs enable tracking when used long-term across multiple services. Evaluate an ID's stability scope, who can recognize it, and where mapping tables reside.

### 6.2. Pairwise identifiers reduce certain correlation paths

OpenID Connect distinguishes public and pairwise subject identifiers. With pairwise, the OP computes `sub` by sector identifier; clients within the same sector can receive consistent values per configuration. Therefore, do not interpret this mechanism as guaranteeing every client always receives a distinct ID across all configurations. [Source: OpenID Connect Core, Sections 8 and 8.1](https://openid.net/specs/openid-connect-core-1_0.html#SubjectIDTypes).

In a hypothetical design:

```text
Internal identity Lan
    -> distinct identifier for learning
    -> distinct identifier for expense
```

Each application still recognizes returning users within its own scope. Linking data across scopes must go through governed mechanisms rather than defaulting to one shared ID.

Pairwise does not eliminate all correlation. If two applications still receive the same email, phone number, rare attribute combination, or shared behavioral analytics ID, they can link the user via those facts.

### 6.3. Do not treat email hashes as anonymous

Emails and phone numbers can fall within value spaces another party can guess. Unkeyed hashes of such values can be compared or dictionary-tested. Shared hashes also preserve cross-system linkability.

When recipient-specific identifiers are needed, prefer identity-system mechanisms or properly designed and managed pseudonym services. Protect keys or mapping tables, define tenant scopes, and plan for configuration changes.

Never auto-link two accounts just because emails match, and never expect pairwise `sub` values to match across two recipients. In OIDC, issuer and subject context must be preserved to identify the exact identity within protocol scope. [Source: OpenID Connect Core, Section 5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

## 7. Privacy when issuing claims and API responses

### 7.1. Signatures do not hide JWT contents

Signed but unencrypted JWTs let any holder of the token read claims. RFC 9068 notes privacy considerations for JWT access tokens and options such as omitting unnecessary attributes, appropriate encryption, or using opaque tokens. The final resource server still receives the facts needed for processing, so its authority to receive data must be evaluated separately. [Source: RFC 9068, Section 6](https://www.rfc-editor.org/rfc/rfc9068.html#section-6).

Do not pack salary, home address, or all groups into an access token simply because payloads are easy to extend. Every token stored in browsers, proxies, or observability tools multiplies copies of that data.

In the example design, the frontend fetches display information from an authorized endpoint rather than relying on decoding access tokens as a UI contract. Access tokens serve their intended purpose; profile data has its own contract.

### 7.2. Broad scopes do not mean all claims are needed

A login integration may request scopes out of habit and receive far more profile information than actually needed. Inspect claim-issuance configuration and provider support rather than looking only at scope names in requests.

A requested claims list is also insufficient to decide release. The IdP or attribute service must still check recipient, context, and policy. A field marked "essential" in a client request does not create permission to read its value.

### 7.3. API responses must use bounded schemas

A `GET /me` endpoint must not serialize an entire identity-store entity directly. Entities can contain internal fields like investigation flags, verification sources, recovery metadata, or unreleased role lists.

Responses should use DTOs or allowlist-based builders. When an origin entity gains a new field, that field does not automatically appear on the API. For GraphQL, exports, or batch endpoints, field-level controls must also sit on actual execution paths.

Masking fields in the UI alters only visual display. Once the browser received the raw value in a response or state, rendering asterisks does not retract data already sent to the client.

## 8. Java example: policy first, read attributes after

### 8.1. Example contract

This Java 17+ example illustrates an attribute-release service for `learning-portal` with two registered purposes. It does not implement the OIDC protocol, generate tokens, or serve as a complete consent framework.

The integration layer must authenticate subject, tenant, recipient, workflow, and requested permissions before constructing the context. Java records describe only internal data, not proof that the request was authenticated.

Design choices:

- Sign-in requires `employeeActive`, `trainingEligible`; display name is optional.
- Notification signup requires `workEmail`; display name is optional.
- Attributes outside the allowlist cause the request to be rejected.
- Optional attributes are released only when present in the system-confirmed runtime selection.
- Missing required data never turns into `false` or empty strings.
- The service reads only attributes included in the release plan.

### 8.2. Context and allowlist

```java
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;

enum AttributeKey {
    DISPLAY_NAME,
    EMPLOYEE_ACTIVE,
    TRAINING_ELIGIBLE,
    WORK_EMAIL
}

enum ReleasePurpose {
    LEARNING_SIGN_IN,
    COURSE_NOTIFICATION
}

record IdentityScope(UUID subjectId, UUID tenantId) {
    IdentityScope {
        Objects.requireNonNull(subjectId);
        Objects.requireNonNull(tenantId);
    }
}

record ReleaseContext(
        IdentityScope identity,
        String recipientId,
        ReleasePurpose purpose,
        Set<AttributeKey> requested,
        Set<AttributeKey> approvedOptional) {
    ReleaseContext {
        Objects.requireNonNull(identity);
        Objects.requireNonNull(recipientId);
        Objects.requireNonNull(purpose);
        requested = Set.copyOf(requested);
        approvedOptional = Set.copyOf(approvedOptional);
    }
}

record PolicyKey(String recipientId, ReleasePurpose purpose) {
}

record ReleaseRule(Set<AttributeKey> required, Set<AttributeKey> optional) {
    ReleaseRule {
        required = Set.copyOf(required);
        optional = Set.copyOf(optional);
    }
}

final class AttributeReleasePolicy {
    private static final Map<PolicyKey, ReleaseRule> RULES = Map.of(
            new PolicyKey("learning-portal", ReleasePurpose.LEARNING_SIGN_IN),
            new ReleaseRule(
                    Set.of(AttributeKey.EMPLOYEE_ACTIVE,
                           AttributeKey.TRAINING_ELIGIBLE),
                    Set.of(AttributeKey.DISPLAY_NAME)),
            new PolicyKey("learning-portal", ReleasePurpose.COURSE_NOTIFICATION),
            new ReleaseRule(
                    Set.of(AttributeKey.WORK_EMAIL),
                    Set.of(AttributeKey.DISPLAY_NAME)));

    Set<AttributeKey> plan(ReleaseContext context) {
        ReleaseRule rule = RULES.get(
                new PolicyKey(context.recipientId(), context.purpose()));
        if (rule == null) {
            throw new SecurityException("Attribute release is not allowed");
        }

        EnumSet<AttributeKey> permitted = EnumSet.noneOf(AttributeKey.class);
        permitted.addAll(rule.required());
        permitted.addAll(rule.optional());
        if (!permitted.containsAll(context.requested())
                || !context.requested().containsAll(rule.required())) {
            throw new SecurityException("Attribute request violates policy");
        }

        EnumSet<AttributeKey> selectedOptional = EnumSet.noneOf(AttributeKey.class);
        selectedOptional.addAll(context.requested());
        selectedOptional.retainAll(rule.optional());
        selectedOptional.retainAll(context.approvedOptional());

        EnumSet<AttributeKey> result = EnumSet.noneOf(AttributeKey.class);
        result.addAll(rule.required());
        result.addAll(selectedOptional);
        return Set.copyOf(result);
    }
}
```

`approvedOptional` is a fact from a managed runtime decision. Letting clients send this set arbitrarily and treating it as confirmed choices defeats the example's assumption. Even if that set contains `WORK_EMAIL`, it still does not expand the sign-in rule, which allows only two required fields and optional display name.

Never register arbitrary purposes simply because a client asks. Changing the policy table alters data-sharing scope, requiring owners and impact assessment.

### 8.3. Fetching only data needed for release

```java
interface AttributeSource {
    Optional<String> displayName(IdentityScope identity);
    Optional<Boolean> employeeActive(IdentityScope identity);
    Optional<Boolean> trainingEligible(IdentityScope identity);
    Optional<String> workEmail(IdentityScope identity);
}

interface SubjectReferenceProvider {
    String forRecipient(IdentityScope identity, String recipientId);
}

final class AttributeUnavailableException extends RuntimeException {
}

record ReleasedAttributes(
        String recipientId,
        ReleasePurpose purpose,
        Map<String, Object> values) {
    ReleasedAttributes {
        values = Map.copyOf(values);
    }
}

final class AttributeReleaseService {
    private final AttributeReleasePolicy policy;
    private final AttributeSource source;
    private final SubjectReferenceProvider subjects;

    AttributeReleaseService(
            AttributeReleasePolicy policy,
            AttributeSource source,
            SubjectReferenceProvider subjects) {
        this.policy = Objects.requireNonNull(policy);
        this.source = Objects.requireNonNull(source);
        this.subjects = Objects.requireNonNull(subjects);
    }

    ReleasedAttributes release(ReleaseContext context) {
        Objects.requireNonNull(context);
        Set<AttributeKey> plan = policy.plan(context);
        IdentityScope identity = context.identity();

        String subjectReference = subjects.forRecipient(
                identity, context.recipientId());
        if (subjectReference == null || subjectReference.isBlank()) {
            throw new AttributeUnavailableException();
        }

        Map<String, Object> values = new LinkedHashMap<>();
        values.put("recipientSubject", subjectReference);
        for (AttributeKey key : plan) {
            switch (key) {
                case DISPLAY_NAME -> source.displayName(identity)
                        .ifPresent(value -> values.put("displayName", value));
                case EMPLOYEE_ACTIVE -> values.put("employeeActive",
                        source.employeeActive(identity)
                                .orElseThrow(AttributeUnavailableException::new));
                case TRAINING_ELIGIBLE -> values.put("trainingEligible",
                        source.trainingEligible(identity)
                                .orElseThrow(AttributeUnavailableException::new));
                case WORK_EMAIL -> values.put("workEmail",
                        source.workEmail(identity)
                                .orElseThrow(AttributeUnavailableException::new));
            }
        }

        return new ReleasedAttributes(
                context.recipientId(), context.purpose(), values);
    }
}
```

`recipientSubject` is a custom field of the example, not a DIY implementation of OIDC's `sub` claim. Providers must manage identifiers by scope and recipient; never return internal subject IDs directly if that violates data-linkability design.

In the sign-in flow, `workEmail` is not in the plan, so the email-reading method is never called. This is cleaner than loading the entire profile and stripping a few fields before serialization. Implementations of `AttributeSource` must still uphold that bound at the query or adapter layer, avoiding silently loading the full profile inside every getter.

A `false` value of a boolean attribute is preserved as a genuine value. Missing facts differ from `false`; the example throws an error when required fields are missing. Data sources must also meet freshness and authoritative-source contracts, which `Optional` or `Boolean` types do not guarantee on their own.

`ReleasedAttributes.recipientId` is metadata for the integration layer to route properly. Having that field in the object does not create cryptographic audience binding or stop an API from sending the response to the wrong recipient. Signing, encryption, audience verification, and channel protection must follow real protocols.

### 8.4. Boundaries not yet implemented by the example

The example does not yet handle identity federation protocols, subject authorization checks, workflow consent state, distributed attribute sources, TTLs, or auditing. Those responsibilities must be integrated explicitly; never treat calling a public Java method as proof they were satisfied.

Policy is evaluated only once to build the plan for this release. If workflows are long-lived or sharing permissions change mid-flight, the system needs re-check rules and appropriate consistency. An old plan should not become a perpetual license to release data.

## 9. Caches, freshness, and invisible copies

### 9.1. Caches must not mix sharing contexts

Caching responses by `subjectId` alone can cause data permitted for `support-console` to appear in responses meant for `learning-portal`. A suitable key may need:

```text
subject namespace + subject ID + tenant
    + recipient + purpose
    + released attribute set
    + policy version and relevant runtime decisions
```

There is no single cache key formula for every system. What must be preserved is that every fact capable of changing release permissions is reflected or re-checked. Adding a `policyVersion` name without updating it when policies change does not prevent serving stale outcomes.

### 9.2. TTLs have different meanings

Cache expiration means stopping reuse of that cached entry under that rule. Token expiration means the token is no longer accepted per protocol. Neither automatically deletes data a recipient already copied into a database or export.

For instance, a profile response cached for 5 minutes may still sit in logs for a year if log config captures full bodies. Source or token lifetimes are not a mechanism that automatically propagates deletion to all copies.

### 9.3. Changing and revoking sharing permissions

When a user changes optional attribute choices or policy narrows permitted fields, determine:

- When do subsequent releases start applying the change?
- Which caches and session contexts must be invalidated?
- For which tasks and how long are downstream copies retained?
- Do already-issued tokens need handling via relevant mechanisms?
- Must queued jobs re-evaluate before sending data?

Stopping future releases and disposing of already-shared data are two distinct tasks. Systems must track both per each flow's contract rather than claiming one config save revoked every copy.

## 10. Logs, telemetry, and support tools

### 10.1. Observing systems without logging full profiles

OWASP recommends avoiding directly logging access tokens, passwords, secrets, and sensitive personal data; observability data must also be scoped and handled appropriately. This matters for IAM because login logs or traces can accidentally become a secondary attribute store. [Source: OWASP Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

A hypothetical release event might record only:

```json
{
  "event": "identity_attributes_released",
  "requestId": "request-example-017",
  "subjectAuditRef": "audit-ref-example-42",
  "recipientId": "learning-portal",
  "purpose": "LEARNING_SIGN_IN",
  "policyVersion": "attribute-policy-example-v3",
  "releasedAttributeCount": 2,
  "decision": "PERMIT"
}
```

Values are mock data. The count of two fields in the example counts only business attributes chosen by policy, excluding the subject reference ID. Counting and audit schemas must remain consistent across implementations.

`subjectAuditRef` can still correlate activity and is therefore not implicitly anonymous. It needs appropriate usage scope, read permissions, and retention. If audits must record attribute names, check whether those names themselves reveal sensitive details.

### 10.2. Leakage paths often overlooked

| Location | Data that can be logged unintentionally | Control in the example |
| --- | --- | --- |
| Access logs | Query strings holding emails or tokens | Avoid putting such data in URLs; filter logged fields |
| Debug logs | `toString()` of full profiles or contexts | Log events with bounded schemas |
| Distributed tracing | Request/response bodies, baggage holding global IDs | Propagate only metadata needed for observability |
| Error trackers | Failing payloads or memory snapshots | Configure redaction and limit capture |
| Support exports | Full user tables sent to support agents | Export per case, scope, and needed fields |
| Analytics | Shared email or subject joining behavior | Scope identifiers and data per designed purpose |

Redacting after logs have already shipped to multiple systems does not erase originals everywhere. Minimize sensitive content before emitting events while keeping secondary controls in ingestion pipelines.

Structured logging helps control fields yet does not protect privacy automatically. If the schema allows a `details` field holding the entire source JSON, data still escapes the allowlist.

## 11. Retention, disposal, and backup data

### 11.1. Define retention periods by task

An attribute used once to decide course enrollment need not be stored verbatim for the entire lifetime of the account. Evidence of the decision, source, and timestamp can be kept at necessary granularity instead of full input profiles, depending on business needs.

Conversely, do not arbitrarily wipe every trail so the system cannot explain a permission change or investigate an incident. Separate operational data, business profiles, audits, and temporary copies to set suitable retention rules.

| Copy type | Question to answer |
| --- | --- |
| App profile | Which fields are still needed for current functions? |
| Cache | When does the cached entry expire and actually get purged? |
| Token | When does it stop being accepted and where might tokens be stored? |
| Export | Who manages files, access permissions, and deletion timing? |
| Audit | What minimum facts are needed to explain events? |
| Backup | On restore, how do we avoid re-serving already-disposed data? |

### 11.2. Deleting at the source does not mean deleted downstream

If the directory removes an attribute, an application may still keep a previously fetched copy. Mechanisms are needed to update or dispose at targets when flows require it, along with provenance to identify the exact copies.

With backups, old data can reappear upon restoration. A design might use protected change logs or deletion-suppression lists re-applied before serving data. That list itself holds sensitive info and has its own lifecycle.

Never report "completely deleted" when only the primary row was deleted without handling caches, export files, or backup restoration. Operational reports must reflect the actual scope completed.

### 11.3. Rotating identifiers and keys does not erase information by itself

Rotating pseudonyms can reduce some future correlation paths, yet does not delete mapping tables or previously joined data. Rotating encryption keys also requires an explicit data-and-key management design; it does not automatically mean all plaintext copies vanished.

## 12. Common design mistakes

| Practice | Consequence | More suitable design |
| --- | --- | --- |
| Sending full profiles to every application | Recipients hold data outside their tasks | Release policy by recipient and purpose |
| Hiding fields only in the UI | Clients still receive raw values | Limit responses server-side |
| Assuming signed JWTs have secret payloads | Claims can be read wherever tokens are held | Minimize claims and pick suitable protection |
| Letting clients set privileged purposes | Purpose becomes an authorization bypass | Bind purpose to authenticated workflows |
| Hashing shared emails and calling it anonymous | Still linkable or dictionary-guessable | Scoped identifiers and correlation governance |
| Pairwise IDs while still sending global email | Two parties still link the same person via email | Assess full attribute set and metadata |
| Loading full entity and relying on blocklists | New fields leak when schemas grow | Allowlists and plan-driven data reads |
| Converting missing facts into `false` | Creates wrong conclusions about subjects | Separate missing facts from real values |
| Caching by subject while omitting recipient | Broad response served to narrower recipient | Cache preserves full release context |
| Treating derived attributes as non-sensitive | Conclusions still reveal info or get probed | Limit purpose, queries, and recipients |
| Deleting at source and assuming all places deleted | Downstream copies keep surviving | Track lineage and enforce target lifecycles |

No single technique solves this entire table. Encryption protects data within specific boundaries; allowlists bound release; pairwise identifiers reduce certain correlation paths; lifecycle management handles downstream copies. Assign each mechanism its proper responsibility.

## 13. Verifying attribute privacy

### 13.1. Checking what actually leaves the system

| Test case | Outcome to observe |
| --- | --- |
| `learning-portal` sign-in | Does not read or release work email unless policy requires it |
| Adding a new sensitive field to origin entity | Old responses do not automatically expose that field |
| Client requests field outside allowlist | Forbidden value is neither fetched nor returned |
| Client changes purpose to support flow | Does not gain new permissions outside permitted workflows |
| User declines optional displayName | Response omits optional field per contract |
| `employeeActive=false` from trusted source | Preserves `false`, never conflates with missing field |
| Required field unavailable | Does not synthesize dummy values or fall back to other profiles |
| Same subject with different recipients | Caches and IDs do not leak another recipient's context |
| Tenant A request targets subject B | Object controls block out-of-scope data reads |
| Token or response causes error | Error trackers and logs do not keep raw sensitive payloads |
| Policy narrows permitted field set | Caches and jobs follow defined update rules |
| Backup restoration | Does not automatically re-serve procedurally disposed data |

For the Java example, use a mock source recording which methods were called. In the sign-in flow, verify not only that JSON lacks email, but also that `workEmail()` was never called. That tests minimization at fetch time, not just serialization time.

### 13.2. Tracking copies in observability systems

Use test data with clearly recognizable values to inspect responses, logs, traces, exports, and caches in a test environment. Then confirm values do not appear where policy forbids. Never use real profiles just to test data filtering.

A successful verification must state the scope observed. Seeing no email in application logs does not prove proxies, tracing agents, or support tools are not collecting emails either.

## 14. Practice exercises

### Scenario 1: Learning portal receives the full profile

IdP sends salary, home address, all groups, and personal email on every login. The dev team says TLS and signatures are in place so there is no privacy issue. What needs correcting in their analysis?

**Hint:** examine recipient needs and minimal dataset. Secure channels and integrity do not prove sharing all fields fits the function.

### Scenario 2: Pairwise ID yet analytics still links users

Two applications receive different subjects yet both send email to a shared analytics system. Can we conclude pairwise ensured the two activities cannot be linked?

**Hint:** evaluate every identifier and attribute usable as a join key. Changing one ID does not eliminate other correlation paths.

### Scenario 3: Backend drops email from response yet still reads full profile

API response matches the allowlist, yet the upstream client library loads the entire profile into memory and an interceptor logs full bodies in debug mode. Where else are controls needed?

**Hint:** minimize data reads as well, control interceptors, and restrict log content. Final response filtering does not cover upstream components.

### Scenario 4: A derived boolean can be probed too finely

A service lets applications query many thresholds and conditions repeatedly about one person. Each answer is only true or false. Why is there still an information-disclosure risk?

**Hint:** combinations of answers can narrow down input values or reveal sensitive traits. Restrict query types, purposes, and recipients rather than just per-response byte counts.

### Scenario 5: User stops sharing display name

A new policy drops optional displayName, yet a subject-keyed cache keeps serving old responses for hours. Where is the change complete, and what is still missing?

**Hint:** separate source policy, release decision, cache, and already-received data. Define effective timing and invalidation mechanisms per contract rather than treating a config save as updating every copy.

## 15. Questions to answer before releasing an attribute

1. Which function needs the attribute, and can less-granular facts be used?
2. Which source is authoritative and how fresh must the facts be?
3. Where are recipient, purpose, tenant, and subject confirmed?
4. Is the attribute required or optional in this workflow?
5. Are responses built via allowlists while avoiding reading surplus data?
6. Which identifiers or attribute combinations enable unintended activity correlation?
7. Which copies will tokens, caches, logs, traces, exports, and backups create?
8. When the purpose ends or policy changes, how is each copy handled?

Attribute privacy requires preserving data purpose, intended recipient, and scope from source to every place of use. A clearly designed IAM system releases enough trustworthy facts for authentication and authorization while preventing an application from receiving an entire identity profile simply because the data is available.
