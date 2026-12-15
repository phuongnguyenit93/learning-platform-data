# Attribute Read, Edit, and Validation Permissions

A profile attribute may simply serve display purposes, or it may be used to select a tenant, identify an organizational unit, or populate a token claim. Therefore, every attribute must be designed around three questions: who can see it, who can change it, and which values are accepted. A field visible in the UI does not automatically carry a safe policy; a hidden field is not automatically protected at the API layer.

This lesson uses Keycloak's User Profile mechanism to organize these permissions and validations. The content applies to identity-integrated applications in general, regardless of language or framework.

## 1. Separate Three Layers of Control

| Layer | Question | Example |
|---|---|---|
| Read permission | May the principal receive the attribute value? | User may view their own employee ID |
| Edit permission | May the principal set or change the value? | Only administrative workflows may modify employee ID |
| Validation | Does the value satisfy schema and input rules? | ID must match pattern `EMP-123456` |

The three layers do not substitute for one another:

- A properly formatted value can still be submitted by someone lacking edit permission.
- Someone with edit permission can still submit a malformed value.
- Being permitted to view does not imply being permitted to edit.
- An attribute omitted from a form can still be sent in a request by a deliberate client.

The system must enforce policy on the server. The UI helps users act properly, while the server decides whether data may be read or written.

## 2. Start from an Attribute Design Table

Before configuring User Profile, draft a concise table:

| Attribute | Purpose | Authoritative Source | User Self-View | User Self-Edit | Input Validation |
|---|---|---|---|---|---|
| `displayName` or name data per model | Display | User or chosen workflow | Yes | Per policy | Length limits and suitable characters |
| `employeeCode` | HR linking | HR system or authorized admin | Yes | No | Code pattern and source verification |
| `departmentCode` | Organizational info | Organizational source | As needed | No | Valid code set and source rules |
| `preferredContactChannel` | Contact preference | User | Yes | Yes | One of supported values |
| `tenantId` if used by model | Tenant context | Authoritative workflow | As needed | No self-assignment | Membership verification |

Names are design examples. Do not create a field just because it appears in the table; each attribute needs a clear purpose and owner.

In particular, data involved in authorization decisions should not be self-asserted by users and immediately trusted by the system. If anyone can edit `departmentCode`, an API using that field to grant department management rights could receive untrusted data.

## 3. User Profile Manages the Profile Schema

In the realm's User Profile section, administrators can define attributes, context-based permissions, required status, validation, and display metadata according to the version's capabilities.

Components to distinguish:

```text
Attribute name
    -> Technical name used in data

Display name
    -> Human-readable label

View / edit permissions
    -> Which contexts may view or edit

Required
    -> When a value must be present

Validators
    -> Which values are accepted

Annotations and UI metadata
    -> How forms render the attribute when supported
```

An annotation selecting an input widget does not replace validation. For example, a dropdown in the UI does not prevent a client from sending a value outside the list.

## 4. Understanding the `user` and `admin` Contexts

In User Profile configuration, permissions are commonly described using contexts such as `user` and `admin`.

- `user` relates to profile operations performed by the user in supported flows, such as account self-update.
- `admin` relates to administrative contexts.

These terms are not an arbitrary list of business roles. Setting `edit` to `admin` does not create or grant an admin role to anyone.

Illustrative intent:

```json
{
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  }
}
```

This means the attribute can be read in both contexts but edited only in the administrative context through supported mechanisms. Administrative callers still need permission to access the target user and perform the operation.

### 4.1. Do Not Confuse with Fine-Grained Admin Permissions

If the requirement is "HR staff may edit employee IDs, while support staff may only edit phone numbers," basic `admin` and `user` settings alone do not express that separation between admin groups.

You must evaluate supported fine-grained admin permissions, workflows, or an intermediary service with appropriate policies. Do not write a role name like `hr-admin` into a field expecting context names and assume it becomes a role check.

### 4.2. Profile Read Permission Is Not Token Issuance Policy

An attribute hidden from user forms can still be included in tokens if mappers and client scopes are configured to emit it.

Therefore, control separately:

1. Who may read or edit profile data.
2. Which clients receive data via tokens, UserInfo, or corresponding UIs.
3. Which APIs actually need to consume the data.
4. Where logs or exports containing the attribute are stored.

Do not treat `view` as an encryption mechanism or a rule that automatically governs every output of the system.

## 5. Example of an Admin-Only Editable Attribute

Suppose `employeeCode` is issued by an HR workflow. Users may view it for verification but cannot modify it themselves.

Illustrative partial configuration:

```json
{
  "name": "employeeCode",
  "displayName": "Employee Code",
  "multivalued": false,
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  },
  "validations": {
    "length": {
      "min": 8,
      "max": 16
    },
    "pattern": {
      "pattern": "^EMP-[0-9]{4,12}$"
    }
  }
}
```

This is one attribute inside a User Profile configuration, not a full configuration to import and overwrite a realm. Field names and validators must be checked against the deployed version.

A value like `EMP-123456` satisfies the example's format. However, valid format does not prove it is a real employee code or belongs to the right person. Cross-checking against the HR source is an additional rule.

### 5.1. Do Not Impose a Required Condition Users Cannot Fulfill

If `employeeCode` is admin-editable only yet marked required in a new-user flow, users may be blocked on a form where they cannot enter the needed value.

You may need to provision the attribute before activating the account, choose an appropriate `required` condition, or redesign onboarding. Do not solve this by temporarily letting users edit the code themselves and trusting that value in APIs.

## 6. Example of a User-Editable Attribute

`preferredContactChannel` is a choice among channels the system genuinely supports. Users may change it themselves.

```json
{
  "name": "preferredContactChannel",
  "displayName": "Preferred Contact Channel",
  "multivalued": false,
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin", "user"]
  },
  "validations": {
    "options": {
      "options": ["email", "sms"]
    }
  }
}
```

If UI configuration supports a select list, it can render clear choices. Server-side validation must still enforce the allowed value list.

Selecting `sms` does not prove the phone number is verified or that SMS delivery is active. Those conditions belong to a separate process. Similarly, do not let a display preference accidentally bypass an organization's mandated MFA or recovery channel.

## 7. Choosing Validation Based on Data Semantics

### 7.1. Required Differs from Validating a Present Value

Required rules answer whether the attribute must exist in a given context. Validators like pattern or length answer whether a provided value is valid.

An optional attribute can be left blank, yet when populated must match the format. Conversely, adding only a pattern does not necessarily require a value in every flow.

Required conditions may depend on context or scope depending on version features. Test the behavior of each form and API rather than inferring from UI labels alone.

### 7.2. Length

Length limits help reject unreasonable inputs and control processing resources. However, "length" may be measured differently from the number of characters a human perceives, especially with Unicode and combining characters.

For Vietnamese and other supported languages, test real values instead of checking only ASCII strings. Do not set a maximum so short that valid names are rejected.

### 7.3. Pattern

Use patterns for clearly structured data like internal codes. Patterns must match the platform's regex engine and be tested with unusual inputs.

Do not write an overly restrictive regex for human names that rejects diacritics, spaces, or other valid name forms. Do not apply an unvetted complex expression to unbounded input, as processing cost is also an operational factor.

### 7.4. Allowed Value Lists

For enums or small code sets, an allowlist is easier to evaluate than accepting arbitrary strings for downstream apps to interpret. Still, maintain an update process when new codes appear.

If the list depends on frequently changing business data, define which system owns it. Do not maintain drifting copies across User Profile and applications without a synchronization workflow.

### 7.5. Format Is Not Proof of Ownership

A syntactically valid email is not necessarily a mailbox the user controls. A well-formed URL is not necessarily a safe target for the server to fetch. A tenant code in an allowlist does not prove the user belongs to that tenant.

Validation is part of data quality, not a replacement for ownership verification and business authorization.

## 8. Single-Valued and Multi-Valued Attributes

A single-valued attribute holds one value under the profile schema. A multi-valued attribute can hold multiple values according to configuration and corresponding validation.

In some Admin API representations, custom attributes are still represented as arrays even when the schema allows only one value:

```json
{
  "attributes": {
    "employeeCode": ["EMP-123456"],
    "preferredContactChannel": ["email"]
  }
}
```

This is a user data representation, distinct from the User Profile schema snippet above. Do not alter data types based on how a field appears on a form without checking the API contract.

When designing multi-valued attributes, consider:

- Is an empty list accepted?
- Are duplicate values allowed?
- Does ordering matter?
- Is there a maximum element count?
- Do individual elements and the collection itself need separate rules?
- Will mappers emit a string claim or an array claim?

Clients and APIs must agree on claim types; do not write logic that only handles a single element and fails when a list has two values.

## 9. Unmanaged Attributes

A realm can have a policy for attributes not declared in User Profile, commonly called unmanaged attributes. Whether reading or editing is allowed or restricted depends on supported configuration.

Decide intentionally:

```text
Which attributes belong to the official schema?
How will undeclared legacy data be retained and viewed?
Can users or admins submit unknown attributes?
Are any mappers reading an attribute outside the schema?
```

If arbitrary unknown attributes are accepted, clients can submit unanticipated names. If policies are tightened without inventorying legacy data, processes depending on them may break.

Do not enable a permissive policy just to let a schema-less request pass. Declare the attribute and appropriate permissions if it represents data that needs official governance.

## 10. Federated Sources Impose Additional Constraints

When users come from LDAP or an external source, the provider may mark attributes read-only or sync them in a specific direction.

Allowing `edit` in User Profile does not automatically make an external source writable. Conversely, an authorized sync job may update data via a workflow distinct from user self-service edits.

For each federated attribute, document:

| Question | Example to Clarify |
|---|---|
| Who is the source of truth? | HR holds employee ID |
| Can Keycloak write back? | Provider permits or rejects writes |
| What happens when the source changes? | When synchronization updates the value |
| What happens on conflict? | Local value is overwritten or preserved |
| Who fixes errors? | Source operations team or realm admin |

Do not make repeated manual edits to fight a sync process designed as the source of truth. Fix policy or data at the authoritative location.

## 11. Verify Server Enforcement via Both UI and API

A field lacking an edit button in the Account Console is only UI-level evidence. You must also test what happens when a client deliberately submits that field.

Minimum matrix:

| Principal / Action | `employeeCode` Attribute | `preferredContactChannel` Attribute |
|---|---|---|
| User views own profile | Visible if view policy allows | Visible |
| User uses form to edit | Cannot edit per policy | Editable with valid value |
| User sends request directly with protected field | Protected value cannot be modified unauthorized | Must still pass validation |
| Admin with proper permissions | Editable per policy and data source | Editable per policy |
| Admin lacking object permission | Cannot bypass permissions just because context is admin | Cannot bypass permissions |
| Sends invalid format | Rejected or handled per contract; invalid data not saved | Values outside enum not accepted |

When attempting to submit a non-editable attribute, the error code or field-ignoring behavior may vary by endpoint and version. The primary criterion is that protected data is not altered unauthorized. Read state back from a trusted source after the request to confirm.

### 11.1. Check Boundaries via Tokens and UserInfo

After editing a profile, obtain a new token via an appropriate flow and verify:

- Which attributes are actually issued?
- Is unnecessary data present in another client's token?
- Do data types match the contract?
- Do older tokens still hold pre-change values?

Already-issued tokens can retain old claims until refreshed or expired per policy. Changing profile edit permissions does not automatically rewrite existing tokens.

If a claim is used for authorization, the API must know required freshness and trust levels, not merely whether the claim is present.

## 12. Applying a New Schema to Existing Users

Adding a required attribute or tightening a pattern may cause existing users to fall out of compliance. The impact may surface during login, profile updates, or administrative operations depending on the flow.

A migration process can include:

1. Inventory current values and owning sources.
2. Identify users with missing or malformed data.
3. Prepare reconcilable backfill and normalization steps.
4. Test on representative test data.
5. Roll out read and edit permissions first according to plan.
6. Apply required conditions or stricter validation at the appropriate time.
7. Monitor blocked flows and provide user support channels.

Do not test with a single newly created user that already has all fields populated and conclude existing users are unaffected.

### 12.1. Normalization Must Preserve Meaning

For example, trimming leading/trailing spaces on an internal code may be sensible if specified. Automatically stripping diacritics from all human names destroys information.

Do not silently mutate a value just to pass validation if the mutation alters its meaning. For data affecting permissions or HR linking, reconcile with the source.

## 13. Error Messages and Data Protection

Validation messages should help users fix errors:

```text
Employee code must start with EMP- followed by 4 to 12 digits.
```

They do not need to expose complex internal regexes, lists of other accounts, or data belonging to other users.

With multiple locales, keep terminology and placeholders consistent. Forms should display errors near the corresponding fields and support required interactions such as keyboard navigation or screen readers.

Diagnostic logs should record which field was rejected, the error type, and an appropriate correlation ID. Avoid logging entire profiles, identity documents, tokens, or secrets just to see why a validator failed.

## 14. Suggested Lab Exercise

On a test realm:

1. Declare `employeeCode` as user-viewable but not user-editable.
2. Declare `preferredContactChannel` as user-editable with a set of allowed values.
3. Create a user with valid initial values via an administrative workflow.
4. Open the profile as a regular user and observe readable versus editable fields.
5. Try editing the contact channel with a valid value.
6. Try submitting a value outside the allowed set.
7. Try submitting a change to the employee code using the regular user's identity.
8. Read both attributes back to verify the actual outcome.
9. Inspect tokens or UserInfo per configured mappers.
10. Test a legacy user missing a value to evaluate required conditions if applied in the lab.

Use only lab accounts and synthetic data. Do not alter the schema of a realm serving real users just to test attribute edit permissions.

## 15. Completion Criteria

A design meets requirements when:

- Each attribute has a clear purpose, owning source, and sensitivity level.
- View and edit permissions are intentionally set for supported contexts.
- Object-level admin permissions are still enforced outside User Profile configuration.
- Validation reflects data semantics and is enforced on the server.
- Users cannot modify authorization-affecting attributes they lack authority over.
- Unmanaged attribute policies and federated sources are clearly understood.
- Claim issuance is controlled independently of profile permissions.
- Existing user data and flows have been evaluated when changing the schema.

Read permissions, edit permissions, and validation together form the contract for identity data. When that contract is enforced across the UI, APIs, federated sources, and tokens, applications can consume attributes with clearer trust levels and reduce the risk of turning user-asserted data into privileges.