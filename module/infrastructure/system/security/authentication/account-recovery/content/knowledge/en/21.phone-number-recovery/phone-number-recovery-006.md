# Phone number collision handling in account recovery

## 1. Goal and scope

In the **Phone Number Recovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, a phone number can simultaneously serve as contact info, username, MFA code channel, or account recovery channel. Therefore, a "phone number already in use" error is not merely a data validation error. Handling collisions poorly can transfer password reset or sign-in privileges to someone who has no authority over the account.

Users may lose their password, MFA, passkey, authentication device, or SIM. In those situations, the system must combine account authority verification, new-number confirmation, risk assessment, one-time tokens, and session control.

This lesson focuses on **phone number collision handling**: handling cases where a normalized phone number collides with another binding or another request within the same policy scope. The goal is to protect existing accounts while preserving a resolution path for someone legitimately using the number.

After this lesson, readers can:

- Distinguish representation collisions, shared numbers, recycled numbers, and in-system usage disputes.
- Define a uniqueness scope matching the phone number's role.
- Design detection, hold-for-review, and collision resolution flows without leaking another account.
- Prevent two concurrent requests from simultaneously seizing an exclusive binding.
- Separate revoking a phone channel from granting privileges on an account.

The states, data structures, and endpoints below are illustrative designs. They do not by themselves establish an AAL level or a single universal policy for every product.

## 2. Why can phone numbers collide?

A phone number is not an immutable identifier of an individual. The relationship among number, subscriber, device, and account can change over time.

| Collision type | Example | Proper perspective |
| --- | --- | --- |
| Different format, same number | Domestic and international formats normalize to the same value | Handle normalization and idempotency |
| Same account, multiple requests | User clicks resend or opens two tabs | Version and transaction-state contention |
| Legitimate sharing | Family members or on-call staff sharing a duty phone | Requires explicit sharing policy per purpose |
| Recycled number | Old subscriber drops number; carrier assigns it to a new person | Current SMS recipient has no authority over the old account |
| Number porting | Number stays unchanged while carrier changes | Infrastructure change signal; does not prove ownership change by itself |
| SIM swap or channel hijack | Attacker receives victim's SMS | A valid OTP can still land in an attacker's hands |
| Stale data or typo | Long-abandoned number remains a recovery channel | Requires binding lifecycle management |
| Two accounts requesting together | Two transactions both attempt to bind an exclusive number | Must be enforced at commit time |
| Cross-tenant overlap | One number appears in two organizations | Define exact uniqueness scope and protect cross-tenant data |

Do not conclude every collision is fraud. Nor should you assume the latest OTP presenter has authority over every account ever bound to that number.

## 3. Three types of authority that must be separated

Consider number N currently bound to account A. A user of account B wants to use N.

There are three distinct questions:

1. Does the requester have authority to make changes on **B**?
2. Can the requester receive a challenge sent to **N at the current time**?
3. Does the system have grounds to terminate or alter the **A–N** binding?

Presenting the correct OTP sent to N only supports the second question. It does not automatically answer the first or third.

```text
Authority over account B
    !=
Current access to number N
    !=
Authority over account A previously bound to N
```

Even if the process has grounds to release number N from A, A's data, passwords, passkeys, sessions, and assets remain within A's protection boundary. Never transfer them to B and never automatically merge the two accounts.

NIST SP 800-63B-4 treats setting or changing a pre-registered phone number for out-of-band authentication as binding a new authenticator. The standard also views PSTN as a restricted channel and requires considering signals such as SIM change, device swap, or number porting. This underscores that changing a security phone number must be treated as an authentication authority change. [NIST SP 800-63B-4, section 3.1.3.3](https://pages.nist.gov/800-63-4/sp800-63b.html)

## 4. Normalizing numbers before collision detection

### 4.1. Unified comparison key

Never compare raw user-entered strings directly. Different representations can refer to the same number:

```text
Illustrative data, no messages sent:

+1 202 555 0123
+1 (202) 555-0123
202-555-0123 with explicitly selected region US

Normalized key:
+12025550123
```

Use the exact same normalization policy across registration, contact addition, MFA updates, sign-in, and recovery. If one endpoint compares raw strings while another uses E.164, the system can both allow duplicates and misroute accounts.

Google libphonenumber distinguishes between a number matching a valid numbering range and who that number is currently assigned to or whether it is reachable. Library validation does not confirm real-world control. The documentation also notes the parser may extract or interpret characters from input, so successful parsing does not automatically mean the entire input string meets product policy. [Google libphonenumber FAQ](https://github.com/google/libphonenumber/blob/master/FAQ.md)

### 4.2. Things not to guess

- Never infer region from IP and treat it as the user's definitive selection.
- Never strip all non-digit characters and assume the result is an international number.
- Never strip leading zeros for every country with a manual rule.
- Never use the current carrier as part of the number identifier key; porting preserves the number.
- Never treat two different numbers as one merely because their trailing digits match.
- Never automatically attach extensions to an SMS key if the SMS channel does not support that semantics.

The product must explicitly define whether extensions, service numbers, shared numbers, or other number types are accepted. Metadata line type also does not guarantee the number can receive SMS under all conditions.

### 4.3. Illustrative Java example

The snippet below illustrates generating an E.164 key for an SMS flow with bounded input. It is not a number-ownership verifier or a complete recovery service.

```java
import com.google.i18n.phonenumbers.NumberParseException;
import com.google.i18n.phonenumbers.PhoneNumberUtil;
import com.google.i18n.phonenumbers.Phonenumber.PhoneNumber;

import java.util.Locale;

public final class PhoneCanonicalizer {
    private static final PhoneNumberUtil UTIL =
            PhoneNumberUtil.getInstance();

    public static String forSms(String input, String selectedRegion)
            throws NumberParseException {
        if (input == null || input.isBlank() || input.length() > 80) {
            throw new IllegalArgumentException("Invalid phone input");
        }

        String value = input.strip();

        // Example policy: accept only digits and basic formatting characters.
        if (!value.matches("[+0-9() .-]+")) {
            throw new IllegalArgumentException("Unsupported phone format");
        }

        String region;
        if (value.startsWith("+")) {
            region = "ZZ";
        } else {
            if (selectedRegion == null || selectedRegion.isBlank()) {
                throw new IllegalArgumentException("Region is required");
            }

            region = selectedRegion.toUpperCase(Locale.ROOT);
            if (!UTIL.getSupportedRegions().contains(region)) {
                throw new IllegalArgumentException("Unsupported region");
            }
        }

        PhoneNumber parsed = UTIL.parse(value, region);
        if (parsed.hasExtension() || !UTIL.isValidNumber(parsed)) {
            throw new IllegalArgumentException("Unsupported phone number");
        }

        return UTIL.format(parsed, PhoneNumberUtil.PhoneNumberFormat.E164);
    }

    private PhoneCanonicalizer() {}
}
```

After normalization, still check product-supported scope, provider deliverability, anti-abuse limits, and confirmation challenges. Library metadata can change; never interpret a validation outcome change as proof the user changed numbers.

## 5. Choosing uniqueness policy by purpose

### 5.1. Do not use one uniqueness flag for all roles

A number may be used for:

- Operational contact.
- Non-privileged notifications.
- Sign-in identifier.
- Receiving MFA codes.
- Receiving recovery codes.

If the same `phone_number` field serves all roles, a routine contact edit could accidentally alter the account recovery channel. Separate the roles and their corresponding privileges.

| Role | Can sharing be allowed? | Conditions to clarify |
| --- | --- | --- |
| General contact | Possibly, depending on product | Must not automatically grant sign-in or reset authority |
| Receiving alerts | Possibly, with data controls | Avoid sending private info of multiple people to a shared number |
| Unique sign-in alias | Usually needs uniqueness within chosen scope | Never pick a random account when multiple match |
| MFA or recovery channel | Can be exclusive or shared per dedicated policy | Assurance model and routing must be designed accordingly |

Allowing sharing does not mean a single OTP becomes sufficient to recover every account sharing the number.

### 5.2. Exclusive model

A product may specify:

```text
Within each scope:
each normalized number has at most one unreleased security binding.
```

The advantage is reducing routing ambiguity. In return, resolution paths are needed for recycled numbers and users sharing numbers.

A disputed number or one suspended due to risk may still occupy the exclusive slot. Halting a number's use for authentication and releasing the number for another account are two distinct operations.

### 5.3. Shared model

If the product allows multiple accounts to use the same number:

- The requester must point to the exact account or account context through a protected flow.
- Challenges are bound to the specific account, case, purpose, and binding.
- Never return the list of accounts using the number after entering an OTP.
- Never use logic like "pick the first account with phone = N."
- Never automatically treat a shared number as strong enough for every recovery action.

If the product only has a phone number login field and grants full access right after one OTP, that model cannot simultaneously distinguish multiple independent accounts sharing a number safely. Redesign identifiers or add requirements.

### 5.4. Tenant scope

If authentication is centralized platform-wide, system-wide uniqueness may be needed. If each tenant is an independent identity domain, per-tenant uniqueness can be chosen.

Never enforce a global constraint solely for coding convenience and then leak to tenant X that the number belongs to someone in tenant Y. Even when the unique index is global, information about the account holding the number must stay protected.

The remainder of this lesson uses the **exclusive security binding within a scope** model to illustrate collision handling.

## 6. Security invariants

1. **Stable Account ID is the subject of authority.** Phone numbers are attributes or channels with lifecycles.
2. **Current number proof grants no authority over an old account.**
3. **Never transfer accounts or merge data when resolving number collisions.**
4. **OTPs and proofs have explicit scope.** They belong to the exact account, case, purpose, normalized number, and revision.
5. **Each exclusive binding has only one holder within the same scope.**
6. **Suspending a binding does not automatically release it.**
7. **Changing the target or binding invalidates outcomes no longer matching scope.**
8. **Number confirmation and collision resolution are two separate steps.**
9. **Unauthorized requests must not disrupt another account's ability to sign in.**
10. **Error states and notifications must not leak info about the account holding the number.**

Invariants must be embodied in data, transactions, and code routing paths. A warning screen or disabled button does not protect the API if a client calls directly.

## 7. Data model and lifecycle

### 7.1. Separating bindings from change requests

| Entity | Core data | Role |
| --- | --- | --- |
| `PhoneSecurityBinding` | Scope, account ID, normalized number, status, version, verified timestamp | Active or suspended security channel |
| `PhoneRecoveryCase` | Target account, privilege scope, status, deadline, security version | Manages a single recovery transaction |
| `PhoneCandidate` | Case ID, revision, normalized number, proof and proof expiration | Proposed phone address |
| `CollisionReview` | Colliding binding, evidence, scoped decision, deadline | Manages collision resolution |
| `PhoneChallenge` | Case, candidate revision, purpose, code digest, expiration, generation | Confirms number access |

A candidate record must not automatically become an active binding merely because an OTP was issued or verified.

### 7.2. Binding states

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Binding created after authorized commit
    ACTIVE --> SUSPENDED: Grounds to halt channel use
    SUSPENDED --> ACTIVE: Restored per policy
    ACTIVE --> RETIRED: Approved binding termination
    SUSPENDED --> RETIRED: Released after appropriate handling
    RETIRED --> [*]
```

In the illustrative model:

- `ACTIVE`: binding can be used per granted privileges.
- `SUSPENDED`: not used to issue or accept new security evidence, yet not yet reassigned.
- `RETIRED`: old binding terminated; historical record grants no authority.

When reusing a number for a new binding, create a new binding ID rather than mutating the historical record's account ID. This separates the two usage periods and revokes challenges within exact scope.

### 7.3. Case states

```text
OPEN
  -> AUTHORITY_VERIFIED
  -> PHONE_PROVED
  -> READY_TO_COMMIT                  if no collision
  -> COLLISION_REVIEW                 if another binding exists
       -> READY_TO_COMMIT             once appropriate decision exists
       -> ALTERNATIVE_REQUIRED
       -> REJECTED

READY_TO_COMMIT -> COMPLETED

Any incomplete state can transition to CANCELED or EXPIRED.
```

The order of collecting proofs and detecting collisions can vary by anti-spam and privacy policy. Public statuses need not map one-to-one to internal reason codes.

## 8. Classifying lookup outcomes

After normalization, the server looks up bindings in the exact scope and compares against the authorized account.

| Outcome | Handling approach |
| --- | --- |
| No binding holds the number | Can proceed with confirmation and commit checks |
| Holding binding belongs to the same account | Handle idempotently or re-verify per goal; never create a new account |
| `ACTIVE` binding belongs to another account | Create collision state; never auto-overwrite |
| `SUSPENDED` binding belongs to another account | Still an unreleased collision |
| Only `RETIRED` history exists | Does not hold the number forever, yet review history per policy |
| Multiple holding bindings exist despite exclusive policy | Data error requiring handling; never pick a record arbitrarily |
| Scope or status undetermined | Do not allow commit; handle error under control |

Re-check at commit time. A "none found" lookup is only true at read time; another transaction may bind the number before the current request writes data.

If a user re-enters a number already belonging to themselves, an endpoint may return success without changing data. However, a "re-confirm current access" action still requires a fresh challenge if policy demands it. Idempotency does not turn an old verification result into a fresh proof.

## 9. Handling flow when the number is bound to another account

### Step 1: Verify authority over the account being modified

For user B wanting to add or recover a number on B, proof of authority to modify B is required. This can be re-authentication with a still-trusted method or an accepted recovery branch.

If the user has no account yet and is registering, the authority they receive applies to the new registration case, not access to account A that previously used the number.

### Step 2: Gather proof of number access

If policy allows issuing challenges in this state, send an OTP to the candidate number and check:

```text
account_id
recovery_case_id
candidate_revision
purpose = PROVE_CANDIDATE_PHONE
canonical_phone
generation
expires_at
consumed_at
```

Never use phone number as the sole key to look up OTPs. Two accounts or two cases may be waiting to confirm the same number simultaneously.

### Step 3: Preserve the old binding and separate the collision decision

Successful proof does not automatically modify A. Case B moves to review or guides the user toward another method.

An appropriate response could be:

> This number cannot yet be used for security changes. You can choose another method or continue with the provided support process.

Never mention A's name, email, tenant, or data.

### Step 4: Choose an approved resolution path

Possible paths include:

- User chooses a different number or another security method.
- Someone authorized on A removes the number themselves via a protected flow, after which B binds the number per policy.
- Product permits a shared model for the appropriate role; switching models requires explicit policy.
- A verification and recycled-number reclamation workflow authorizes terminating the old binding and then creating a new binding.
- Case is rejected or lacks sufficient grounds to resolve safely.

Never automatically switch to a shared model simply because a unique constraint error occurred.

### Step 5: Re-check and commit

If a decision permits releasing the number:

1. Decision must specify exact old binding, version, scope, new case, and permitted action.
2. Terminate only the stated phone channel; never transfer account A's data.
3. Revoke remaining challenges and grants tied to the old binding.
4. Create the new binding for B after re-checking B's authority and number proof.
5. Apply notifications, session controls, and history per policy.

```mermaid
sequenceDiagram
    participant B as Requester on B
    participant R as Recovery Service
    participant D as Binding Store
    participant P as Phone Number N
    participant V as Resolution Process
    B->>R: Propose N within authorized context for B
    R->>D: Look up normalized number in scope
    D-->>R: N currently bound to A
    R->>P: Scoped challenge if policy allows
    B->>R: Submit OTP for case B
    R->>D: Record proof for candidate B
    Note over R,D: Grant no authority on A, do not auto-transfer binding
    R->>V: Request collision resolution
    V-->>R: Reject, require alternative, or bounded decision
    R->>D: Re-check and commit when eligible
```

## 10. Recycled numbers: releasing the channel without handing over the account

### 10.1. Do not equate reassignment with SIM swap

In legitimate reassignment, a new person holds the number yet has no authority over the old account. In a SIM swap, an attacker may temporarily receive SMS for a subscription still belonging to the victim.

Number porting can be a legitimate action by the same user. Signals of "recently ported" or "recently swapped SIM" are risk inputs, not conclusive rulings on ownership or fraud.

### 10.2. Carrier data has limits

Products can integrate sources providing reassignment, disconnection, or SIM change signals when scope and usage rights permit. Store the source, lookup timestamp, coverage scope, and exact meaning of the result.

For example, the RND in the United States stores permanent disconnection info for numbers in its service scope. Documentation distinguishes permanent disconnection from number porting. It is not a global database proving subscriber identity. [Reassigned Numbers Database FAQ](https://reassigned.us/resources/faq)

For such a query:

- A result showing a change can flag the old binding for review.
- A no-data result does not mean the number has never been reassigned.
- A no-change result does not by itself prove the OTP recipient is the old account owner.
- A screenshot of a carrier bill does not replace checking the source and linking to the transaction.

Never copy one market's waiting-period rule as the default security waiting time for every country.

### 10.3. Separate two decisions

A number reclamation workflow should produce two explicit decisions:

```text
D1: Is terminating binding A–N permitted?
D2: Is creating binding B–N permitted?
```

D1 protects A from continuing to use an untrustworthy channel. D2 requires authority on B, fresh number proof for N, and policy conditions.

D1 may be approved while D2 is not yet approved. For instance, the system has grounds to halt the old channel while the requester has not yet proved sufficient authority on B. In that case, do not keep N as A's auth channel just to wait for B, yet do not grant N to B automatically either.

Executing D1 independently requires a separately authorized workflow and impact assessment for A's access. It is not a side effect of an unverified add-number request.

### 10.4. Waiting periods and response from the old party

A waiting period can create a notification or dispute window. Waiting long enough does not prove D1 or D2 on its own.

Lack of objection from A could be because A never received the alert. An anonymous objection also must not hold the number forever. Policy must define who has dispute rights, required evidence, and how conflicts resolve within an appropriate deadline.

A path is needed for legitimate holders of recycled numbers without forcing them to obtain an OTP from the old account or contact the previous user directly.

## 11. Data and transactions preventing concurrent contention

### 11.1. Database-level unique constraints

Checks like the following are insufficient:

```text
if noBindingExists(scope, phone):
    createBinding(account, phone)
```

Two requests can both read "none exists" and both create bindings.

In PostgreSQL, a partial unique index can enforce uniqueness over the qualifying subset of rows. [PostgreSQL, Partial Indexes](https://www.postgresql.org/docs/current/indexes-partial.html)

Schema example for an exclusive model:

```sql
CREATE TABLE phone_security_binding (
    binding_id       uuid PRIMARY KEY,
    scope_id         uuid NOT NULL,
    account_id       uuid NOT NULL,
    phone_e164       varchar(16) NOT NULL,
    status           varchar(16) NOT NULL
                     CHECK (status IN ('ACTIVE', 'SUSPENDED', 'RETIRED')),
    binding_version  bigint NOT NULL DEFAULT 1,
    verified_at      timestamptz NOT NULL,
    retired_at       timestamptz
);

CREATE UNIQUE INDEX uq_phone_security_holder
    ON phone_security_binding (scope_id, phone_e164)
    WHERE status IN ('ACTIVE', 'SUSPENDED');
```

`SUSPENDED` remains in the slot-holding set because halting channel use does not automatically permit someone else to take the number. `RETIRED` records are kept for history without occupying the exclusive slot.

The example illustrates only structure. Phone data still requires protection, access control, and retention policies; uniqueness does not replace those controls. Non-security contact details should reside in a separate model if sharing is permitted.

If using an HMAC blind index to look up encrypted numbers, design key rotation without creating two parallel uniqueness domains. Rotating HMAC keys while keeping uniqueness partitioned by key version could allow the same number to be bound twice.

### 11.2. Collision resolution transaction

Pseudocode when both D1 and D2 decisions exist:

```text
BEGIN

Lock involved accounts in a consistent ID order
Lock case and decision
Lock old binding by binding ID

Verify:
    caller is authorized to perform operation
    decision matches scope, account B, case, and candidate revision
    old binding matches ID, account A, normalized number, and version
    authority on B and number proof remain valid
    D1 authorizes terminating old binding
    D2 authorizes creating new binding
    no hold or security change invalidated the decision
    all deadlines and waiting conditions are met

Set old binding to RETIRED and increment version
Revoke unused challenges/grants depending on old binding
Create new binding ID in ACTIVE state for B
Mark decision consumed and case completed
Update security version/sessions per approved grants
Write audit and notification/revocation jobs via outbox

COMMIT
```

If inserting the new binding hits a unique violation because another transaction just claimed the number, roll back the entire transaction. Never leave the old binding half-released and treat the new binding as succeeded.

For a separate D1 decision terminating an old channel due to risk, use a dedicated transaction with appropriate scope and states. Never confuse that branch with the full transfer transaction just described.

Locking an existing row does not cover every "no row yet" case. Unique constraints are the final safeguard for inserts. Every path editing bindings, including admin tools, must obey the same invariants.

### 11.3. Retries and versioning

Clients can lose responses after commit. Use an idempotency key bound to caller, case, and operation payload, or return the persisted case status.

Never reuse an old approval when `binding_version` changes. Nor should you mutate `expected_version` inside an old decision to make it match current state.

If two accounts concurrently request the same unbound number, only one transaction succeeds in creating the holding binding. The other transaction must handle the current collision; never auto-revoke the winner's binding.

## 12. OTPs, challenges, and post-change states

### 12.1. Do not route codes solely by number

A code record should carry explicit context:

```text
challenge_id
scope_id
account_id
case_id
purpose
candidate_revision or binding_id + binding_version
phone_reference
generation
expires_at
consumed_at
revoked_at
```

For candidate challenges, use revision. For challenges based on an active binding, use binding ID and version.

If A and B have separate flows both sending to N, a code for case B must never reset A. Never query "latest OTP for phone N" and infer the account from the number.

### 12.2. Version binding upon acceptance

An OTP sent before binding A–N was suspended or released may arrive in a delayed SMS. The server must verify the binding is still usable and the version still matches.

Revoking a binding is not merely stopping new code sends. It must also invalidate challenges or grants relying on the old binding per policy.

Similarly, when a user changes the candidate number from N to M, N's proof must not confirm M and N's codes must be revoked.

### 12.3. Preventing guessing and mass messaging

Codes must be cryptographically random, time-limited, single-use, and stored securely. For short codes, enforce online attempt controls and avoid exposing material susceptible to offline brute-forcing.

Apply rate limits per challenge, case, account, destination number, scope, and access source. Resending does not reset the entire attempt budget. Two cases sharing a colliding number must not add up to an unlimited SMS source.

Use cooldowns and cost caps to prevent SMS pumping, spam, and harassment of the current number holder. Obtaining proof does not permit the requester to view info about another account to "prove the number was already used."

### 12.4. Valid evidence when case expired

Unexpired tokens or OTPs do not revive an expired recovery session. Each layer has its own lifetime and scope. If continuation on another device is needed, use a purpose-built continuation mechanism rather than granting authority solely via case ID and phone number.

## 13. Privacy and user experience

### 13.1. Do not leak the account holding the number

An API must never return:

```json
{
  "error": "PHONE_EXISTS",
  "existingAccountId": "acc_A",
  "existingEmail": "owner@example.net"
}
```

Even partially masked emails, account counts, or tenants can be unnecessary disclosures.

In contexts lacking appropriate authorization, responses must be uniform without leaking detailed lookup outcomes. Once authority on account B is verified, actionable guidance for B can be provided while keeping A's data secret.

Example response:

```json
{
  "requestStatus": "ADDITIONAL_ACTION_REQUIRED",
  "nextAction": "USE_ALTERNATIVE_OR_CONTACT_SUPPORT",
  "reference": "case_public_opaque"
}
```

Internal reason codes can be more detailed, yet shown strictly to authorized roles.

### 13.2. Do not use a disputed number as A's default alert channel

If N may have been reassigned, sending detailed alerts about account A to N can leak information to the new holder.

Prefer established suitable channels such as a still-trusted email, authenticated app, or other notification methods. Notification policy must consider channel status, especially when N is suspected of no longer belonging to user A.

If a message must be sent to N to process the request, keep content minimal—referring only to the current transaction without revealing the old account's identity or data.

### 13.3. Never force users to reclaim an old number

If a user lost or abandoned a number, demanding an OTP on that number may be impossible and could deliver secrets to someone else. Approved alternative evidence paths are required.

Likewise, someone legitimately assigned a recycled number must never be told to track down the previous user for passwords or OTPs. Support must never suggest two parties share login credentials.

### 13.4. Separate product actions

The UI should distinguish:

- "Confirm the number can receive codes."
- "Request using this number for this account."
- "Processing usage eligibility."
- "Number updated as security channel."

A successful proof must not display "account recovered" while a collision remains unresolved.

## 14. Controlling sessions and remaining grants

Terminating binding A–N does not transfer A's sessions to B. At the same time, review privileges previously granted based on channel N:

- Pending OTPs and unused reset tokens.
- Recovery sessions holding privilege levels derived from the old binding.
- Sessions or refresh tokens created during the suspected channel-hijack period.
- Other sign-in paths still looking up the number from stale cache data.
- External linked systems that received the phone number as a sign-in attribute.

Not every request by B to add a number must log out A. Only authorized actions or appropriate incident reviews may alter A's sessions. Otherwise, attackers could exploit number collisions to cause denial of service.

When grounds exist that the old channel is compromised or untrustworthy, policy may require revoking privileges derived from it, re-authenticating, or applying broader controls. Blast radius must bind to decisions and audits.

If access tokens are validated offline, updating a binding in the database does not immediately invalidate issued tokens. Session versioning, revocation, status checks, or lifetimes suited to the architecture are required.

Slow jobs or old events must also be prevented from reactivating a terminated binding. Events and consumers should verify binding ID, version, and idempotency rules rather than updating solely by phone number.

## 15. Logging, support, and legacy data

### 15.1. Events to track

```text
PHONE_CANDIDATE_SET
PHONE_PROOF_VERIFIED
PHONE_COLLISION_DETECTED
PHONE_COLLISION_REVIEW_OPENED
PHONE_BINDING_SUSPENDED
PHONE_BINDING_RETIRED
PHONE_BINDING_CREATED
PHONE_COLLISION_DECISION_REJECTED
PHONE_RECOVERY_COMPLETED
```

Events should carry case ID, scope, binding ID and version, candidate revision, decision type, policy version, and reason code. Cross-referencing data between two accounts is reserved strictly for roles authorized to handle collisions.

Never write OTPs, raw tokens, cookies, or full phone numbers to general logs. Phone numbers have a relatively small guessing space; unkeyed hashes do not suffice to anonymize them. Even with keyed indices, access and linkability must be controlled.

### 15.2. Support agents

Support agents need visibility into:

- Which account's authority they are acting on.
- Which proofs were verified and remain valid.
- Which old bindings might be affected.
- Which decision authorizes halting or releasing a number.
- Which actions lie outside the request's scope.

Never allow a "transfer number" button to swap a binding's account ID and grant password reset on the old account to the new person.

For exceptions or privileged accounts, independent approval and bounded operational permissions may be required. Staff must never ask users to read OTPs or send recovery codes via tickets.

### 15.3. Legacy data colliding before constraints existed

When legacy data has multiple exclusive bindings sharing a number, never auto-pick the newest, most active, or most recently OTP-verified record to keep the account.

A dedicated workflow is needed:

1. Detect and classify duplicate groups.
2. Prevent ambiguous authentication paths from continuing to grant wrong access.
3. Verify each account's authority via appropriate methods.
4. Apply policy to retain, share, or terminate each binding.
5. Preserve audit trails and notify via appropriate channels.
6. Apply unique constraints only once data satisfies the invariants.

Never auto-delete accounts or merge histories to force a migration through. If an ambiguous phone channel must be suspended, maintain alternative authentication methods and support for legitimate users.

## 16. Examples and scenarios to verify

### 16.1. Number recycled to a new user

An previously used N for account A and later dropped the number. Bình now has N and wants to use it for account B.

1. Bình verifies authority on B using a policy-accepted method.
2. Bình receives an OTP at N, creating proof for B's candidate.
3. The system detects N still has a binding to A.
4. The case routes to collision handling; Bình receives no login info for A.
5. An approved process evaluates conditions for terminating A–N and conditions for creating B–N.
6. If permitted, the system terminates the old binding, revokes related privileges, and creates the new binding in an appropriate transaction.
7. A remains an independent account. An continues or recovers A through other valid methods.

If step 5 lacks sufficient grounds, the system may require Bình to use another method. Receiving the right OTP in step 2 does not bypass step 5.

### 16.2. Two requests racing for an unbound number

C and D both confirm number N in two valid contexts under the product model. At commit:

- C succeeds in creating the binding first.
- D's insert hits the unique constraint.
- D is routed to collision handling or another option.
- Never auto-terminate C's binding just because D had a proof.

Number-access proof is a prerequisite, not authority to override exclusivity policy.

### 16.3. Scenarios to verify

| Scenario | Expected outcome |
| --- | --- |
| Two differently formatted strings normalize to same number | Detected as the same number within the same scope |
| Missing region for domestic format number | Does not guess to create a binding |
| Metadata reports number valid | Still requires proof and account authority |
| User re-enters number already bound to themselves | Does not create duplicate row; re-verifies if action requires |
| Valid OTP yet number bound to another account | Records current proof only; grants no old-account authority |
| Other binding is `SUSPENDED` | Does not treat the number as free |
| Two transactions create exclusive bindings concurrently | At most one side claims the number successfully |
| Failure after attempting to retire old binding in transfer tx | Rolls back entire transition; no partial success |
| D1 exists without D2 | Does not auto-create new binding for requester |
| Binding version changes after approval | Old decision blocked or re-evaluated |
| Old OTP arrives after binding retired | Rejected by binding ID/version and status |
| B's OTP submitted to reset A | Rejected due to wrong account, case, or purpose |
| Candidate number changed from N to M | Revokes proofs and challenges no longer matching target |
| Public API encounters held number | Does not leak name, email, tenant, or account list |
| Unprivileged user reports collision | Does not auto-strip A's sessions or security channel |
| Reassignment lookup returns no data | Not treated as proof the number never changed users |
| Number recently ported | Evaluated as risk signal; not assumed ownership change |
| Commit response lost | Retry neither transfers number nor issues grants twice |
| Old job or event arrives late | Does not reactivate retired binding |
| Legacy data has multiple exclusive bindings | Never picks a random account for sign-in or reset |

The desired outcome of collision handling is a phone binding with clear scope, approval provenance, and lifecycle. The current holder of a number receives only the privileges proved on their own account; accounts that previously used the number remain independently protected.
