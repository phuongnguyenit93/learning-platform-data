# Admin-Only Editable Attributes

## 1. Not All Profile Data Is User-Assertable

A user profile may contain both UI display preferences and data verified by an organization. Users may choose their preferred language, whereas employee numbers, organizational units, or organization-approved statuses typically require an authoritative management source.

If an application trusts a user-editable attribute to make authorization decisions, that attribute can become a privilege escalation path. For example, a user changes `department` to `finance` or switches `tenantId` to another organization while an API simply reads the claim and grants access.

In Keycloak, User Profile can describe attributes editable only by administrative contexts. The goal is not merely locking an input field in the UI, but maintaining an invariant: **users cannot use their profile update paths to alter admin-owned values**.

This lesson focuses on designing, configuring, and verifying that invariant in a shared identity platform, regardless of application language.

## 2. Choose the Right Data to Manage

| Example Attribute | Typically Appropriate Source | Considerations |
|---|---|---|
| `preferredLanguage` | User | Usually self-editable, still requires validation |
| `employeeNumber` | HR system or authorized admin | Not self-asserted; may require uniqueness checks outside profile |
| `department` | HR/directory or org admin | Do not let self-asserted info decide sensitive permissions |
| `accountTier` | Contract/billing system or admin workflow | Requires clear source and lifecycle |
| `tenantId` / membership | Tenant management mechanism | A string attribute does not replace a membership model |
| Roles/groups | Keycloak and business authorization model | Do not replace with a free-text field named like a role |

Do not dump every type of permission into custom attributes just because they are easy to configure. If the data actually represents a role, group, or organizational membership, choose the proper model and then determine how to deliver needed information to applications.

Special fields such as email verification status or account enabled/disabled status have dedicated administrative mechanisms. Do not create a similarly named custom attribute and assume it carries the same security semantics.

## 3. Separate View, Edit, and Issuance Permissions

For each attribute, decide independently:

1. May the user know the value?
2. May the user edit the value?
3. Which administrators may edit it, under what permissions and procedures?
4. Which integrations are authorized to update it from the primary source?
5. Which clients or APIs may receive the value?

Example:

| Attribute | User View | User Edit | Admin Edit | Application Output |
|---|---|---|---|---|
| `department` | Yes | No | Yes per permissions | Only clients that need to know |
| `employeeNumber` | Yes if appropriate | No | Yes per workflow | Restricted as it may be internal data |
| `reviewStatus` | Depends on requirement | No | Authorized review team | Not published to all clients by default |
| `preferredLanguage` | Yes | Yes | Yes per permissions | Used for UI experience |

An admin-only editable field can still be viewable by users. A field users cannot view must still be checked in tokens, UserInfo, and other APIs; hiding a field in Account Console does not guarantee the entire system keeps that value secret.

## 4. Configuring Edit Permissions in User Profile

### 4.1. Declaring a Managed Attribute

An attribute must be declared in User Profile to carry dedicated permission and validation metadata. Example attribute element:

```json
{
  "name": "employeeNumber",
  "displayName": "Employee Number",
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  },
  "multivalued": false,
  "validations": {
    "length": {
      "min": 1,
      "max": 32
    },
    "pattern": {
      "pattern": "^EMP-[0-9]{6}$"
    }
  }
}
```

Meaning of this example:

- The attribute has a stable technical name `employeeNumber`.
- Users and administrative contexts can view it in their respective profile contexts.
- Only administrative contexts may edit it per this metadata.
- The attribute is designed to be single-valued.
- Values must satisfy the declared format rules.

This is a single element to add or update within an existing User Profile configuration, not a full payload to replace the entire schema. Standard attributes must be preserved and the structure verified against the Keycloak version in use.

### 4.2. When Only Admins May View

An internal field can use different permissions:

```json
{
  "name": "reviewStatus",
  "displayName": "Internal Review Status",
  "permissions": {
    "view": ["admin"],
    "edit": ["admin"]
  },
  "multivalued": false,
  "validations": {
    "options": {
      "options": ["pending", "approved", "rejected"]
    }
  }
}
```

This example only describes permissions within the profile mechanism. If a protocol mapper still places `reviewStatus` into a user client's token, the data can still be exposed via that path. Review all read paths rather than stopping at form permissions.

### 4.3. `admin` Is Not an Arbitrary Account Name

The `admin` label in User Profile metadata represents a system-recognized context. It does not grant Admin API permissions to any user with username `admin`, a custom attribute `isAdmin=true`, or an arbitrary custom role unrelated to the administrative model.

Callers still require appropriate user management permissions. Restrict who holds those permissions according to the capabilities of the deployed version and admin model. Do not grant full realm or platform administrative privileges just so a job can update a few attributes.

## 5. Validators Do Not Replace Edit Permissions or Source Verification

The regex `^EMP-[0-9]{6}$` checks format only. A user could guess a properly formatted value that does not belong to them.

Therefore, both sets of conditions are needed:

```text
Principal is authorized to update this field
AND value satisfies schema/validation
AND data source workflow accepts that value
```

If employee numbers must be unique, define where uniqueness is enforced and how concurrent updates are handled. Do not assume a custom attribute gains realm-wide uniqueness from a length or pattern validator.

Likewise, a `department=finance` value inside the allowed option list does not prove the user works in finance. The authoritative source and update workflow establish that meaning.

## 6. Do Not Force Users to Edit a Field They Cannot Edit

A configuration prone to deadlock is:

```text
employeeNumber is required for user
employeeNumber is editable only by admin
Current user does not yet have employeeNumber
Flow requires user to complete profile before continuing
```

The user is asked to supply a value they lack permission to edit.

Before enabling `required`, resolve:

- Has existing data already been populated by the primary source?
- When does the field become required and in which context?
- Which support workflow are users missing data directed to?
- Are new accounts provisioned with the value before or after first login?
- Which steps of the version's flow/required actions actually check the profile?

You may need to provision the attribute before allowing the account to use a business feature, rather than forcing every user to complete it on a form. Do not loosen edit permissions just to get past a misconfigured login step.

## 7. Control Every Update Path

Write paths to inventory include:

| Update Path | What to Verify |
|---|---|
| Account Console | Users cannot change admin-owned fields |
| Account registration | Extra self-submitted data does not become trusted field values |
| Profile update required action | Cannot bypass permissions and causes no deadlocks |
| Admin Console | Only admins with appropriate permissions can update |
| Admin REST API | Caller permissions, profile metadata, and update semantics are enforced properly |
| Application backend | Does not forward raw user payloads using admin privileges |
| LDAP/IdP/provisioning | Only authorized sources update per defined policy |
| Import/migration | Does not introduce unintended values or permissions |

Not every path needs to respond with the exact same HTTP status code. Some mechanisms reject requests, while others ignore disallowed fields per API rules. The invariant to test is that protected values are not changed by the user and handling does not open an alternate write path.

### Be Careful When Applications Use Admin Credentials

Suppose an application accepts a payload from a user and calls the Admin API using a service account with user-editing permissions:

```text
User → Application Profile API → Keycloak Admin API
```

If the backend forwards raw `attributes` submitted by the user, the request reaching Keycloak carries an administrative context. Metadata stating "user cannot edit" does not automatically know an untrusted end user sits upstream.

The backend needs an allowlist of self-service fields on the self-service endpoint and permissions tailored to the operation. Pseudocode:

```text
function updateOwnProfile(currentUser, submittedData):
    require currentUser is authenticated
    require submittedData contains only allowedSelfServiceFields

    data = validateSelfServiceData(submittedData)
    require targetUser is currentUser

    performSupportedProfileUpdate(currentUser, data)
```

Do not let users pick an arbitrary `targetUserId`. Do not combine personal info update endpoints with sensitive attribute admin endpoints and rely on the UI not sending those fields.

## 8. Do Not Rely on Field Names or UI to Protect Data

A `disabled` input, an "admin only" label, or a CSS-hidden field does not stop a user from sending a request different from what the UI constructs.

Also avoid unmanaged lookalike names:

```text
employeeNumber
employee_number
EmployeeNumber
staffCode
```

These names may represent distinct attributes. If a mapper or application has inconsistent normalization logic, data can be interpreted via an unintended path.

Standardize technical names and audit the unmanaged attribute policy. Do not allow users to add arbitrary attributes to fix an integration error without checking which names downstream consumers read.

Do not assume turning off unmanaged attributes deletes old data or protects every protocol mapper. Profile policies, stored data, and token outputs must be evaluated separately.

## 9. Distinguish Manual Admin Entry from Authoritative Automated Sources

"Admin-only editable" often describes the self-service experience, yet the system may still need synchronization from HR or a directory. Explicitly document who owns the value and in which direction updates flow.

Example:

| Attribute | Primary Source | Manual Update | On Conflict |
|---|---|---|---|
| `employeeNumber` | HR | Approved exception workflow only | HR decides per defined rules |
| `department` | Directory | May be prohibited or restricted | Do not silently retain two differing values |
| `reviewStatus` | Review team | Authorized admin | Audited with change reason |
| `accountTier` | Billing/contract system | Per business workflow | Must reconcile validity and timestamps |

A managed attribute can still come from a federated source. Permissions in User Profile do not automatically configure write modes in LDAP or IdP mappings.

If an admin edits a field only for the IdP to overwrite it on the next login, fix the data source contract, not just the input field. If an integration holds broad write permissions, assess its delegation scope and audit mechanisms.

## 10. Issuing Claims and Using Them for Authorization

Before placing an attribute into ID tokens, access tokens, or UserInfo, determine:

```text
Which trusted source supplies the attribute?
Who can edit it across all paths?
Which clients need to receive it?
What are the claim name and data type?
Does it expose internal data?
Does the application use it for display or authorization decisions?
What update latency is acceptable?
```

An admin-only editable attribute does not automatically become a complete access permission. For instance, `department=training` may be HR info, yet permission to edit a course still depends on tenant, resource, role, and job assignments.

If claims are used in authorization decisions, APIs must check token validity, proper audience, and resource context. Do not accept a self-asserted header or body field in place of verified claims.

### Values in Tokens May Be Stale

An admin changing `department` does not rewrite the payload of an already-issued access token. An API verifying JWTs locally may continue accepting the old value until the token ceases to be accepted under policy.

For changes affecting sensitive permissions, design token lifetimes, refresh behavior, and status/revocation checks accordingly. Do not treat a new value appearing in the Admin Console as proof that all applications have applied it immediately.

## 11. Lab Exercise: Configuring and Testing Permissions

### 11.1. Preparation

Use a dedicated realm, such as `profile-lab`, with test user `learner01`. Open separate browser profiles for admin and user.

Choose three fields:

| Field | Lab Permission |
|---|---|
| `preferredLanguage` | User and admin view/edit |
| `department` | User view, admin edit |
| `employeeNumber` | User view per lab goal, admin edit with validator |

Safely back up the current profile configuration. When adding metadata, preserve standard fields and verify JSON against the schema of the version in use.

### 11.2. Seed Initial Data Using Administrative Context

Admin sets:

```text
department = training
employeeNumber = EMP-000123
```

Record the initial values. Do not use a real record or real employee ID as test data.

If using the Admin API, verify the exact semantics of the update operation. Do not assume a `PUT` with a partial `attributes` map behaves like a field-level `PATCH` and always preserves unsent values. Choose a supported update approach and verify unrelated attributes remain intact.

### 11.3. Test Self-Service UI

Log in to Account Console as `learner01`:

1. View `department` and `employeeNumber` per selected view permissions.
2. Confirm the user has no legitimate ability to edit those two fields.
3. Change `preferredLanguage` and save successfully.
4. Cross-check the profile from the admin side.

This tests the UX, which is not sufficient to prove all write paths are secure.

### 11.4. Test Direct Request Under User Permissions

Within your own lab scope, use network inspection tools to observe a profile update request supported by the version. When attempting to include a protected field, make sure you use `learner01`'s session/token rather than accidentally using admin credentials.

Observe:

- Is the request rejected or the field ignored per API mechanics?
- Do `department` and `employeeNumber` remain unchanged?
- Is the allowed field processed properly?
- Are appropriate error messages or events recorded?

Do not copy tokens or cookies into reports. Do not replay requests against realms or accounts outside lab scope.

### 11.5. Test Admin Updates and Validators

Have the admin test an invalid format, such as `ABC`, followed by a valid lab code. Confirm validators still apply when the principal holds edit permission.

If a limited administrative account is available, test that account's permissions under the delegation model in use. Do not infer from a super-admin succeeding that least-privilege admin delegation is configured properly.

## 12. Comprehensive Verification Matrix

| Principal / Path | Operation | Expected Result |
|---|---|---|
| User via Account Console | Change allowed language | Succeeds if data is valid |
| User via supported update path | Change `employeeNumber` | Protected value remains unchanged |
| New user registration | Submit arbitrary employee code | Not treated as authoritatively issued |
| User via required action | Complete profile | Neither allows unauthorized edits nor deadlocks |
| Authorized admin | Change field to valid value | Succeeds within granted scope |
| Authorized admin | Submit schema-invalid value | Handled by validation; invalid data not saved |
| Self-service backend | Forward payload from user | Only allowed fields reach write path |
| HR/IdP sync | Update from primary source | Follows direction and conflict rules |
| Token-receiving client | Receive claims | Only necessary data, matching mapper and source |
| Issued tokens | Admin changes value | Freshness behavior matches designed policy |

Verify final data at the appropriate source rather than relying solely on response codes or UI Save banners. If multiple sync sources exist, observe after a login/sync cycle to catch delayed overwrites.

## 13. Auditing and Attribute Change Procedures

For attributes affecting permissions or business state, track who made the change, which object was affected, when, and an appropriate reason. Specific recording capabilities depend on admin events and logging configurations in use.

Do not assume before/after values are automatically audited in full. Check what data is actually logged and who has access to logs. On the other hand, overly verbose logs can expose profile data or credentials; keep only what is needed for accountability.

An update workflow may include:

```text
Change request
→ verify source and approval authority
→ execute via authorized principal
→ verify persisted data
→ verify claim/permission impact
→ record outcome and monitor sync
```

Do not use a shared admin account for manual edits if individual accountability is required. For automated integrations, separate the service identity and its permissions from user self-service permissions.

## 14. Common Mistakes and Fixing the Right Layer

| Mistake | Resolution |
|---|---|
| Only disabling input in the UI | Configure server permissions and test update paths as a user |
| User still edits via app backend | Restrict input fields, target object, and Admin API calling permissions |
| Attribute overwritten by IdP | Clarify primary source and mapping, not just permissions |
| User cannot complete required action | Align provisioning/required rules with edit permissions |
| Admin enters valid format but duplicate code | Add authoritative uniqueness mechanism rather than relying on regex |
| Admin-only field still appears in tokens | Review client scopes/protocol mappers and issuance needs |
| API keeps using stale value | Review token lifetimes and update/revocation mechanisms |
| Lookalike names appear to bypass rules | Standardize schema, unmanaged policy, and how consumers read data |

Admin-only editable attributes require a consistent chain of controls: User Profile metadata, administrative permissions, restrictions in intermediary backends, authoritative data sources, and claim issuance paths. When this chain is verified, profiles can supply organization-managed information without turning self-service forms into paths for altering sensitive data.