# Profile data reconciliation

## 1. Reconciling profile data when merging accounts

During account recovery, users may discover they have two accounts: an old account containing usage history and a new account created after losing access. If the product allows merging, the system must decide which profile data is kept, which data is transferred, and which fields require an authorized person's choice.

**Profile data reconciliation** is the process of comparing profile values, applying per-field policy, resolving conflicts, and producing an explainable, traceable outcome. It is not an operation that copies the entire user object from one account to the other.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the objective is to help users retain necessary information after recovery without inadvertently transferring verified identity claims, authentication factors, or access privileges to an ineligible account.

For example, Linh's old account has display name "Linh Nguyễn," language Vietnamese, and an email address verified in the context of the old account. The new account has name "Linh," language English, and a different email. The system may let Linh choose the display name and language, but it must not attach the old email's verification flag to the new email just because names are being merged.

## 2. Security preconditions before reading and merging

Profile reconciliation starts only once the merge workflow has established authority to act on both accounts under product policy. Being signed in to the new account is insufficient to fetch the old account's data.

Required input conditions include:

- Source and target accounts have been identified from authoritative data.
- The operator has permission to view and propose merging both profiles.
- Required recovery or authentication paths have completed, remain valid, and match the scope.
- The account pair belongs to a supported merge scope, including tenant or organization if applicable.
- No blocking state prevents merge, such as a profile under investigation or unresolved administrative constraints, if defined by product policy.
- The system has determined which account survives post-merge and which becomes the source of transferred data.

Two accounts having the same name, profile photo, or identical email do not by themselves prove they belong to the same subject. Profile matching can assist duplicate detection, but it does not replace verifying authority.

Even when the user has authority over both accounts, they are still not implicitly permitted to move organization-managed data into a personal account. User operational permission and permission to transfer each data category are distinct conditions.

## 3. Classifying fields before choosing rules

A single universal strategy cannot be applied to every attribute in the `user` table.

| Data group | Examples | Appropriate handling |
|---|---|---|
| Display profile | Display name, short bio, avatar | Per-field policy; may require user choice |
| Experience preferences | Language, timezone, date format | Keep target or allow selection; does not alter trust level |
| Contact channels | Email, phone number | Handle via dedicated linking and verification workflows |
| Attested attributes | Verified name, identity verification level | Preserve origin and attestation scope; do not copy a standalone flag |
| Privileges and org relationships | Roles, groups, tenant, admin rights | Do not merge like ordinary profile data |
| Secrets and auth factors | Password hash, MFA secret, recovery codes, passkeys | Outside profile reconciliation scope; follow dedicated security workflow |
| Privacy settings and contact choices | Visibility level, notification preferences | Do not auto-expand public visibility or user opt-ins |
| Organization-managed data | Job title, employee ID, corporate email | Follow authoritative source and organization policy |

The lists above are examples only. Each product needs an explicit catalog of fields permitted for merge. Fields lacking a rule should not automatically enter the transfer process merely because they appear in a new schema.

An allowlist helps prevent mass assignment vulnerabilities: only approved fields enter the reconciliation plan. Do not accept arbitrary JSON and write every key into the target profile object.

## 4. Value model: not just null and strings

A profile field must distinguish states with different meanings:

| State | Meaning | Example |
|---|---|---|
| `MISSING` | No value present in this data source | New account has not entered a bio yet |
| `VALUE` | Valid stored value exists | Interface language is `vi` |
| `CLEARED` | An authorized party intentionally deleted the value | User removed the old bio |
| Unreadable | Value cannot be determined due to error or missing permission | Source profile service did not respond |

"Unreadable" must not be converted into `MISSING`. Otherwise, a source read error could lead the system to falsely conclude there is no conflict or overwrite a valid value with empty.

`CLEARED` also differs from `MISSING`: a person may have intentionally removed an old display name or deleted personal information. Automatically restoring the old value from the source account could reverse that choice.

Beyond the value, appropriate metadata is needed:

```text
field_name
value_state
source_account_reference
source_system
field_version
updated_at
updated_by_reference
verification_reference, if any
management_policy_reference, if any
visibility_scope, if any
```

Not every field needs all metadata, but values must be interpreted in proper context. Having `verified=true` without knowing which value was verified, where, and when is insufficient information to transfer trust level.

## 5. Per-field reconciliation strategies

### Keep target value

Suitable when the target account is chosen as the continuing profile and the user configured it recently. This is usually the option least likely to cause unintended changes, yet management constraints and field requirements must still be checked.

Source data should not be discarded silently. The preview can indicate which fields will not be transferred and why, within the bounds of data the viewer is authorized to access.

### Fill from source when target is missing

Applicable to permitted non-sensitive display fields. For example, target has not chosen a timezone while source has a valid value.

This rule applies only when target is genuinely `MISSING`, not intentionally deleted, hidden by permissions, or temporarily unreadable. It must also be confirmed that source satisfies current data policy.

### Require explicit choice

If both sides have different values, display the values and let an authorized person choose. The selection must bind to the plan version, rather than sending standalone new strings.

For instance, the user picks the name from source while keeping language from target. The system stores decisions per field, rather than a "prefer source for everything" button that could drag along sensitive attributes.

### Preserve authoritative managed source

For organization-managed data, individual choice may not be valid. If a job title or employee ID comes from an organizational directory, merging must not turn self-entered values into official managed values.

If two managed sources conflict, it may be necessary to block that field or block the entire merge depending on constraint strictness. Do not choose arbitrarily by update timestamp.

### Union value sets

Use only when the field truly has set semantics, such as a list of non-sensitive interests. Normalize, deduplicate, and check limits and valid sources.

Do not apply union to permission lists, access groups, trusted devices, or recovery methods. Unioning two privilege sets can give the target account more privileges than any merge path permits.

### Do not transfer or require re-verification

Applies to fields that do not yet meet transfer conditions. A new contact channel may be retained as unlinked or pending verification under a separate workflow, rather than turning into a recovery channel right when reconciling profiles.

## 6. Why "latest value wins" is often insufficient

A timestamp only tells when a source recorded a write; it does not prove correctness or authority to edit.

For example:

- The newest display name could have been modified by an attacker in a hijacked session.
- A directory sync running today might carry data effective from months ago.
- Two systems use different clocks or update `updated_at` when only metadata changes.
- Intentionally clearing a value on target could be overwritten by old data re-written on source.

Therefore, last-write-wins is suitable only when the field and data source have explicit assumptions. Do not use timestamps as a general rule for emails, attested names, verification statuses, or organization-managed data.

Similarly, "verified value wins" is not a universal rule. A value may have been verified for the source account, a specific purpose, and a specific time, yet remain ineligible for the target. The scope of the attestation must be examined, not just a boolean flag.

## 7. Contact channels, attestation, and access rights

One of the most severe mistakes is merging display data while simultaneously elevating the account's trust level.

Incorrect example:

```text
Source: email = old@example.invalid, emailVerified = true
Target: email = new@example.invalid, emailVerified = false

After merge: email = new@example.invalid, emailVerified = true
```

The verification flag of the old address was attached to the new address. This alters security semantics, rather than resolving a profile conflict.

A proper model must keep verification bound to value and context:

```text
verification.subject_reference
verification.value_reference
verification.purpose
verification.method
verification.verified_at
verification.expires_at, if any
verification.issuer_reference
```

Transfer or reuse attestation only if a dedicated workflow establishes valid conditions. Otherwise, keep the unverified state or require re-performing the necessary step.

Identical display names also do not make two accounts the same legal identity or organizational identity. A name attested by an identity provider may need to be kept as a claim managed by that source, separate from self-entered names.

Password hashes, MFA secrets, recovery codes, and passkey credentials are not profile fields to copy automatically. Retaining or changing login methods post-merge requires a separate workflow covering subject binding, sessions, tokens, and security notifications.

Administrative roles, subscription rights, assets, or transaction data do not merge automatically under profile rules either. They require a dedicated transfer model if the product supports it.

## 8. Building a reconciliation plan before writing

A plan should describe input data and proposed outcomes per field:

```json
{
  "mergeCaseId": "mc_example_420",
  "planRevision": 3,
  "sourceProfileVersion": 18,
  "targetProfileVersion": 7,
  "policyVersion": "profile-merge-example-v4",
  "fields": [
    {
      "field": "displayName",
      "strategy": "USER_CHOICE",
      "resolution": "KEEP_TARGET"
    },
    {
      "field": "locale",
      "strategy": "FILL_MISSING_TARGET",
      "resolution": "COPY_SOURCE"
    },
    {
      "field": "email",
      "strategy": "SEPARATE_CONTACT_WORKFLOW",
      "resolution": "NOT_CHANGED"
    }
  ]
}
```

The example depicts only references and decisions. Real systems must retain snapshots or references to versioned values so they know exactly which data was selected, rather than relying on a profile constantly mutated in place.

The user preview can show old values, projected values, and reasons. Present data from both sides in the UI only after corresponding viewing permissions have been established. The preview must also not contain tokens, identity documents, or internal attributes.

If mandatory unresolved conflicts remain, do not silently commit default values. Independent fields may proceed only when the product has explicitly defined partial merges; do not leave an account in a half-merged state nobody knows about.

## 9. Java illustration of display name reconciliation

The following example handles only a single display field; it is not for emails, privileges, or attestations. Inputs must be read by the backend from the exact two authorized profiles, and the user's choice must be bound to the active plan.

```java
import java.util.Objects;

public final class DisplayNameReconciler {
    public enum Kind { MISSING, VALUE, CLEARED }
    public enum Pick { NONE, KEEP_TARGET, USE_SOURCE }
    public enum Resolution { KEEP_TARGET, COPY_SOURCE, NEEDS_CHOICE }

    public record FieldValue(Kind kind, String value) {
        public FieldValue {
            Objects.requireNonNull(kind);
            if (kind == Kind.VALUE) {
                if (value == null || value.isBlank()) {
                    throw new IllegalArgumentException("Missing display name");
                }
            } else if (value != null) {
                throw new IllegalArgumentException("Unexpected value");
            }
        }
    }

    public record Result(Resolution resolution, FieldValue selected) {}

    public Result reconcile(FieldValue target, FieldValue source, Pick pick) {
        Objects.requireNonNull(target);
        Objects.requireNonNull(source);
        Objects.requireNonNull(pick);

        if (pick == Pick.KEEP_TARGET) {
            return new Result(Resolution.KEEP_TARGET, target);
        }

        if (pick == Pick.USE_SOURCE) {
            if (source.kind() == Kind.MISSING) {
                throw new IllegalArgumentException("Source has no value to select");
            }
            return new Result(Resolution.COPY_SOURCE, source);
        }

        if (target.kind() == Kind.CLEARED || source.kind() == Kind.MISSING) {
            return new Result(Resolution.KEEP_TARGET, target);
        }

        if (target.kind() == Kind.MISSING && source.kind() == Kind.VALUE) {
            return new Result(Resolution.COPY_SOURCE, source);
        }

        if (target.equals(source)) {
            return new Result(Resolution.KEEP_TARGET, target);
        }

        return new Result(Resolution.NEEDS_CHOICE, null);
    }
}
```

In this illustrative rule, a value intentionally deleted on target is not automatically restored from source. If the user explicitly picks source within a valid plan, that is an explicit decision distinct from automatically filling missing fields.

`COPY_SOURCE` with a `CLEARED` source indicates the user selected the cleared state, not copying an empty string. The UI must clearly express this consequence prior to confirmation.

`NEEDS_CHOICE` carries no writable value. The coordinator must block committing unresolved fields rather than turning `null` into an instruction to wipe target data.

The snippet does not model source read errors: those errors must be handled before constructing `FieldValue`. Nor does it check length, characters, organizational policy, versions, or transactions. Those checks belong to the per-field pipeline and plan execution step.

## 10. Normalization and data validation

Normalization aids consistent comparison, but it must not strip meaning or turn data into identity proof.

For example:

- Languages and timezones are validated against the set of values supported by the product.
- Display names require length limits and control-character handling per policy.
- Bio text is rendered using appropriate escaping or content filtering.
- Avatars go through an allowed file pipeline rather than having the backend fetch arbitrary user-supplied URLs.
- Interest lists undergo element validation, deduplication, and count limits.

Do not apply a blanket lowercase or character-stripping transform to all fields. For instance, transforming a name can alter how a user presents themselves; contact comparison rules should not be invented via naive string processing either.

Visually identical Unicode strings do not prove two identities are the same. If a product applies Unicode normalization to a field, it must store and compare under a consistent policy; do not take post-normalization similarity as a sufficient condition to merge.

Image paths, HTML content, and links in bios are untrusted data. Data that already existed on the source account does not automatically become safe just because it is transferred internally to the target.

## 11. Privacy and contact preferences

Merging values should not silently broaden where data appears.

For example: source has a phone number used only internally, while target has a public profile. If the product allows transferring the phone number, do not automatically attach target's public visibility level to the newly transferred number. Visibility rules must be determined by field and context.

A cautious default for transferable data is not expanding public scope without a proper decision. However, not every scope should be reduced to a simple ordering like "private is less than public": data used inside one organization and data used inside another group may be two scopes that cannot be compared directly.

Choices to receive marketing emails, product notifications, and security alerts are not a single flag either. Do not take consent on source to automatically enable every contact category on target. Purpose, channel, context, and choice version must be preserved per product model.

Security notifications required for merging belong to a separate policy and must not be accidentally suppressed just because a promotional preference was kept from source. Conversely, prevent duplicate sends and send only over system-approved channels.

## 12. Consistent result writes and concurrency protection

Between the time a user previews and confirms, the profile may change. If commit does not check versions, the system could overwrite a new edit the user never saw.

An execution flow can be:

1. Read snapshots or versions of source and target profiles.
2. Build the plan with policies, per-field outcomes, and remaining conflicts.
3. Receive authorized selections bound to the plan revision.
4. Before writing, re-verify permissions, merge case status, and verification validity.
5. Lock or check versions of relevant data.
6. Apply allowed fields, saving provenance and audit within an appropriate transaction.
7. Mark plan outcome along with emitted sync events.
8. Commit before updating secondary systems or sending notifications.

A conditional update statement for the target profile might look like:

```sql
UPDATE user_profile
SET display_name = :selected_display_name,
    locale = :selected_locale,
    profile_version = profile_version + 1
WHERE tenant_id = :tenant_id
  AND account_id = :target_account_id
  AND profile_version = :expected_target_version;
```

The SQL illustrates only writing resolved values. It does not by itself verify authority over source, deletion state, per-field policies, or overall merge validity.

If source can also change, source versions must be protected within the same consistency strategy. Checking only the target version is insufficient when the plan copies source data. Implementation can lock required records or use version preconditions guaranteed by an appropriate transaction boundary.

When a conflict is detected, re-read and generate a new preview. Do not automatically apply the old choice to a new value just because the field name is the same.

## 13. Idempotency, synchronization, and undo

Users may click confirm multiple times or retry after a timeout. An already-applied plan must not run a second time, repeatedly bumping versions, sending duplicate notifications, or restoring stale data.

The idempotency key must bind to merge case, plan revision, authorized actor, and choice identifier. The same key with a different payload must be detected. Once the key expires from retention, plan state must still prevent duplicate application.

If data is also synced to a search index, cache, or other profile services, events should carry revision and operation identifiers. Consumers must deduplicate and never apply older events over newer state. A privacy-protected profile must not temporarily appear public because an index processed updates out of order.

Undo also needs clear limits. Certain profile fields might be restorable from a snapshot if still eligible, yet valid edits occurring after merge must not be overwritten. A condition such as "undo only if value and version still belong to this operation" can be used, routing conflicts to separate handling.

Do not promise that an entire account merge is always reversible merely because a display name can be undone. Business data, identity links, and access privileges may follow different mechanisms. Snapshots containing personal data also require read access control and appropriate retention limits, without creating another unmanaged copy.

## 14. Audit and explainability

A good reconciliation result enables answering: which field changed, from where, under what rule, and who chose it.

Audit may record:

```text
merge_case_id / reconciliation_plan_revision
source_account_reference / target_account_reference
source_profile_version / target_profile_version
field_name / resolution_strategy
selected_origin_reference
user_choice_reference, if any
policy_version
actor_reference
applied_at / operation_id
resulting_profile_version
```

Full profile values do not need to be dumped into application logs. References to protected snapshots can be kept while logging minimal change details for operational purposes. Contact addresses, personal notes, and verification data should not be replicated across numerous logging systems.

For users, explanations can be concise: "Kept the target account's display name per your selection," "Copied timezone from the source account because target was unset," "Email remained unchanged and is handled via a separate verification step." Do not expose internal codes or data from a side they lack permission to view.

## 15. End-to-end scenario

After completing the required recovery path, Linh is permitted to merge old account A into new account B. Policy establishes B as the surviving account and disallows transferring organizational roles during the profile step.

| Field | Source A | Target B | Proposed outcome |
|---|---|---|---|
| Display name | Linh Nguyễn | Linh | Prompt Linh to choose |
| Language | Vietnamese | English | Keep B or choose explicitly |
| Timezone | Asia/Ho_Chi_Minh | Unset | Fill from A if valid |
| Bio | Has old content | Intentionally cleared | Preserve B's cleared state |
| Email | Old verified address | New unverified address | Do not transfer verification flag |
| Admin role | Present in old org | None | Outside profile reconciliation scope |

Linh chooses the name from A, keeps language on B, and agrees to use the source timezone. The system records these selections into plan revision 3, bound to the two viewed profile versions.

Before commit, Linh edits the name on B in another tab. B's version changes, so the merge confirmation detects a conflict. The system generates a new preview instead of using the stale choice to overwrite the freshly edited name.

After re-confirming on the new revision, the system applies permitted fields, preserves the cleared bio, leaves email status untouched, and does not copy the admin role. Sync events are emitted only after the transaction succeeds, carrying identifiers to prevent duplicate processing.

Linh still must complete the contact workflow to use the other email as a recovery channel. Keeping the name and timezone does not relax verification conditions at that step.

## 16. Common design mistakes

- **Copying the entire user object:** pulls in out-of-scope privileges, tenants, or authentication secrets.
- **Always picking the newest value:** ignores managed sources, cleared states, and tampering risks in a hijacked session.
- **Transferring verification flags without binding values:** elevates trust for an unproven email or phone number.
- **Treating read errors as missing data:** produces wrong outcomes or unintended data deletion.
- **Auto-restoring cleared fields:** reverses prior privacy choices.
- **Unioning all value sets:** combines unpermitted privileges or organizational relationships.
- **Displaying both profiles before verifying authority:** leaks data via the preview feature.
- **Not binding choices to versions:** applies old selections onto changed data.
- **Letting consumers apply stale events:** overwrites merge results with earlier state.
- **Promising full undo from profile snapshots:** ignores parts of the merge with different semantics and constraints.

Profile data reconciliation must produce a valid, explainable target profile while preserving the security semantics of every data type. Per-field rules, provenance, versioned choices, and consistent execution ensure post-recovery merging retains useful information without automatically granting extra access or trust.
