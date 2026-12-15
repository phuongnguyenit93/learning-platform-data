# User Profile with Managed and Unmanaged Attributes

## 1. User Profile Is the Data Contract for User Profiles

A Keycloak account may hold username, email, first and last name, and many additional attributes such as department, employee ID, or preferred language. If attributes are added arbitrarily without rules, systems easily end up with malformed data, overlapping fields, or sensitive information editable by users themselves.

User Profile provides a declarative layer to describe attributes: name, display settings, who can view/edit, when required, and how values are validated. Within this model, distinguish:

- **Managed attribute:** an attribute declared in the User Profile configuration.
- **Unmanaged attribute:** an attribute not declared in that configuration.

The word "managed" refers to the attribute being part of the profile contract. It does not mean the value is necessarily entered by an administrator, nor does it mean the data cannot originate from LDAP or an external identity provider.

This lesson applies to identity governance in general, regardless of the language of the application reading the profile or tokens.

## 2. Three Distinct Questions About an Attribute

When encountering a field like `department`, separate three questions:

| Question | Example |
|---|---|
| Is the attribute declared in the profile? | Is `department` managed or unmanaged? |
| Which source holds authority to supply the value? | User, administrator, HR, LDAP, or IdP |
| Who can receive the value as output? | Account Console, Admin API, token, or specific application |

An attribute can be managed, editable only by admins, yet actually synchronized from an HR system. An unmanaged attribute may already exist from earlier integrations and still need inventorying. An attribute appearing in a profile does not mean it automatically appears in tokens.

Good design documents all three aspects instead of merely adding a field to the UI.

## 3. What Describes a Managed Attribute?

Configuration groups typically include:

| Group | Meaning |
|---|---|
| `name` | Technical name used to reference the attribute |
| `displayName` | Display label, optionally paired with localization mechanisms |
| Single/multi-valued | One value or multiple values per supported schema |
| `permissions` | Which principals may view and edit via the profile mechanism |
| `required` | Conditions requiring the attribute to be present |
| `validations` | Rules checking format, length, or allowed value sets |
| Annotations | Presentation hints in UIs supporting that metadata |
| Group | Grouping of fields on forms if used by the configuration |

Field names, JSON structure, and UI capabilities must be checked against the Keycloak version in use. Do not treat a JSON snippet taken from another version as a default compatible contract.

### Standard Fields Have Their Own Placement

Username, email, first name, and last name are typically standard profile fields. When working with a User Representation, several of these fields sit at the top level rather than all being placed inside the `attributes` map like custom attributes.

Conceptual example:

```json
{
  "username": "learner01",
  "firstName": "An",
  "lastName": "Nguyen",
  "email": "learner01@example.test",
  "attributes": {
    "department": ["training"],
    "preferredLanguage": ["vi"]
  }
}
```

This is illustrative data for a synthetic user, not a full User Profile configuration. For custom attributes, many APIs represent values as string arrays even when the profile restricts the attribute to single-valued. Do not assume a string containing JSON will automatically become an object with its own schema and permissions.

## 4. View and Edit Permissions Must Be Designed Independently

Consider three attributes:

| Attribute | User View | User Edit | Admin View/Edit |
|---|---|---|---|
| `preferredLanguage` | Yes | Yes | Yes |
| `department` | Yes | No | Yes per admin permissions |
| `employeeNumber` | Yes if business-appropriate | No | Yes per issuance workflow |

In versions supporting the corresponding structure, permissions can be expressed as:

```json
{
  "name": "department",
  "displayName": "Department",
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin"]
  },
  "multivalued": false,
  "validations": {
    "length": {
      "max": 64
    }
  }
}
```

The snippet above is a **single attribute element** to inspect within an existing configuration, not an instruction to replace the entire User Profile with one object and wipe out standard fields.

The labels `user` and `admin` here describe contexts/principals recognized by the User Profile mechanism. They do not mean any account seeing the word "admin" in a token has permission to edit users. Permission to call the Admin API and manage a realm is still checked under the corresponding administrative model.

### Hiding in the UI Is Not Enough

If a field must not be edited by users, verify behavior across all supported update paths, not merely whether the input box is hidden or disabled.

Account Console, registration forms, required actions, Admin API, federated sources, and integrations may operate under different contexts. Determine which paths enforce User Profile checks and which have authority to update data through their own mechanisms.

Do not put security decisions into UI annotations. Options such as input type, field ordering, or labels only guide presentation; server-side permissions and validations are the conditions that must be verified.

## 5. Required Attributes and Value Validation

### 5.1. Required Can Be Context-Dependent

An attribute may be required for users but not required in every administrative operation, or required when a configured scope/condition is met. Exact capabilities depend on version and User Profile schema.

Example attribute element for preferred language:

```json
{
  "name": "preferredLanguage",
  "displayName": "Preferred language",
  "permissions": {
    "view": ["admin", "user"],
    "edit": ["admin", "user"]
  },
  "required": {
    "roles": ["user"]
  },
  "multivalued": false,
  "validations": {
    "options": {
      "options": ["vi", "en"]
    }
  }
}
```

Do not infer from a `required` field that all legacy accounts will automatically be blocked on their next login across all configurations. Check which flows, required actions, and profile validation mechanisms are actually enabled in that version/environment.

If the goal is to force existing users to complete their profiles, design and test that exact journey. If a required field is only editable by admins and no admin has populated it yet, the user may get stuck at a completion step they cannot resolve themselves.

### 5.2. Validators Check Data, Not Authority

An employee number may be format-checked:

```json
{
  "name": "employeeNumber",
  "displayName": "Employee number",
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

Regex only states the value matches `EMP-` followed by six digits. It does not prove the code belongs to the logged-in person and does not automatically guarantee realm-wide uniqueness.

If business logic requires uniqueness or verification against an HR system, implement an authoritative management mechanism and proper concurrency handling. Do not assume a custom attribute receives a uniqueness constraint simply by being declared managed.

Other rules such as length, allowed value sets, and value count must also be tested against real inputs. Avoid unnecessarily complex regexes and account for Unicode data, whitespace, or normalization accepted by the business.

## 6. What Are Unmanaged Attributes and Why Do They Appear?

An attribute becomes unmanaged when its name is not declared in the active User Profile configuration. Common sources include:

- Attributes created before an explicit profile schema was applied.
- Legacy admin tools or integrations adding arbitrary fields.
- Data imported from another system.
- A mapper/provider using a name not yet added to the profile contract.
- Application teams using different names for the same concept.

For example, having all of these simultaneously:

```text
department
Department
department_name
orgDepartment
```

These may be distinct technical names even if a human thinks they all refer to department. Unmanaged, one client reads one field while another reads a different one, leading to inconsistent data and permissions.

Unmanaged does not automatically mean "valueless" or "safe for users to edit." It is a state that must be governed by policy, not a trust level.

## 7. Policies for Unmanaged Attributes

Versions supporting the corresponding mechanism generally offer these conceptual options:

| Policy | Interpretation |
|---|---|
| `DISABLED` | Prevents unmanaged attributes from participating as permitted attributes via the profile mechanism |
| `ENABLED` | Allows accessing unmanaged attributes in contexts supported by the policy |
| `ADMIN_VIEW` | Only administrative contexts may view unmanaged attributes; does not open editing via this policy |
| `ADMIN_EDIT` | Administrative contexts may view and edit unmanaged attributes |

Read the exact semantics of the version in use, particularly regarding accepting/persisting input and handling pre-existing data. Do not assume defaults are identical across releases.

Example configuration field:

```json
{
  "unmanagedAttributePolicy": "ADMIN_VIEW"
}
```

This is an illustrative piece of configuration, not a full payload to replace the entire User Profile.

### Choosing Policies in Phases

When transitioning from free-form profiles to a schema, an admin-view-only phase can help inventory legacy data without allowing arbitrary new additions. Once a complete contract is established, a stricter policy may fit.

If a team still needs admins to edit legacy undeclared data, document it as a transitional phase and assign ownership for bringing needed fields into the schema. Do not let a temporary exception turn into an unowned attribute dumping ground.

Opening the policy to end users can introduce inputs applications never anticipated. Evaluate mappers, authorization rules, and custom attribute consumers before enabling it.

### Changing Policy Is Not a Data Cleanup Command

Disabling unmanaged attribute access should not be treated as proof that all copies of the data were deleted from databases, backups, tokens, or downstream systems. Specific storage/update behavior must be verified per version and operation path.

If data must be purged because it is no longer permitted to be retained, design a dedicated cleanup and verification procedure. If the goal is merely preventing user edits, do not rely on "not visible in the UI" to conclude the data has vanished.

## 8. Profile Does Not Replace Data Source Ownership

Suppose `department` comes from LDAP. Declaring it as managed describes view/edit/validation within the profile, while the federated source still has its own read/write modes and mappings.

Maintain an authority table:

| Attribute | Primary Source | Who Edits via Profile? | On Sync Conflict |
|---|---|---|---|
| `preferredLanguage` | User | User and admin per permissions | Follow chosen convention |
| `department` | HR/directory | Usually not self-editable by user | Authoritative source wins |
| `employeeNumber` | HR | Authorized admin or integration | Never overwrite with self-asserted data |
| Attribute from IdP | IdP per trust contract | Depends on business logic | Define mapper and update timing |

If users are allowed to edit a value only for a mapper to overwrite it on the next login, the experience becomes confusing. If self-asserted data is trusted and synced back to the primary source, the risk may go far beyond a display bug.

"Managed attribute" and "federated user" are not mutually exclusive. One concept addresses schema, while the other addresses identity source/storage. Both must be designed together.

## 9. Exposing Attributes in Tokens Is a Separate Decision

Declaring a field in User Profile does not automatically put it into ID tokens, access tokens, or UserInfo. Client scopes and protocol mappers determine how data is emitted to those outputs.

Conversely, do not assume setting view permission to admin-only automatically blocks every protocol mapper or integration from reading that data. You must inspect all actual issuance and read paths.

A claim contract should state:

```text
Source attribute
Who has permission to modify the value
Output claim name and data type
Permitted clients/scopes
Target token types or endpoints
Sensitivity level
Required freshness
Whether applications use it for display or authorization decisions
```

For example, `preferredLanguage` may serve UI display only. `employeeNumber` may be internal data that does not need to enter tokens for every app. An attribute like `tenantId` or `accessLevel` may affect authorization and must not be user-editable simply because a UI wants the field.

Do not treat a string attribute as proof of organizational membership without an authoritative source and resource checks. APIs must still verify tokens and check permissions within the right tenant.

### Data in Tokens Can Be Stale

Changing a profile attribute does not rewrite already-issued JWTs. Applications may continue seeing the old value until they obtain a new token or query an appropriate data source.

If an attribute affects sensitive permissions and requires rapid updates, evaluate token lifetimes and how receiving systems check status. Do not solve this by stuffing ever more data into tokens and treating tokens as a real-time profile database.

## 10. Migrating Legacy Attributes to Managed

A migration plan should begin with inventorying, not immediately turning on `required` for every field.

### Step 1: Discover Names and Usage Paths

Identify which attributes exist, how many name variants appear, which sources write them, and which clients read them. Do not export all user data into a shared file just to build an inventory list.

### Step 2: Define the Standard Contract

For each attribute to keep, lock down:

```text
Stable technical name
Meaning and authoritative source
Single or multi-valued
View/edit permissions
Validators
Required conditions
Claim output if any
Operational owner
```

### Step 3: Assess Existing Data

Legacy data may violate new validators: codes too long, multiple values in a single-valued field, values outside allowed lists, or empty fields. Turning on strict schema validation immediately could prevent users or admins from saving profiles.

Distinguish data that can be cleaned automatically, data requiring correction at the primary source, and data requiring user confirmation. Do not guess values for fields affecting permissions or identity.

### Step 4: Roll Out in Phases

You can declare the attribute and restrict edit permissions first, verify read/write paths, clean the data, and only then enable `required` in the necessary contexts. If completion at login is desired, configure the exact flow/required action mechanism of the version in use.

### Step 5: Handle Remaining Unmanaged Attributes

Choose an appropriate policy and plan for deprecated fields. Renaming may require migrating data and updating mappers; creating a new name does not automatically move values from the old name.

### Step 6: Verify Consuming Applications

Check Account Console, Admin API, registration, profile completion, synchronization, and permitted tokens/endpoints. Do not test only a single form.

## 11. Lab Exercise on a Dedicated Realm

### 11.1. Preparation

Use a lab realm such as `profile-lab` and a test user `learner01`. Use one browser profile for admin and another for the user to avoid mixing sessions.

Record the current User Profile configuration without exposing real user data. When using the JSON editor, preserve standard attributes and only add/edit the sections needed for learning. Do not paste stripped-down example snippets to overwrite the entire configuration.

### 11.2. Create Three Managed Attributes

Create or update:

| Attribute | Lab Configuration |
|---|---|
| `preferredLanguage` | User/admin view and edit, single-valued, in `vi` or `en` |
| `department` | User view, admin edit, length limit |
| `employeeNumber` | Not self-editable by user, checked as `EMP-` plus six digits |

Do not enable `required` on every field right away. First test input handling and permissions; then intentionally enable `required` on one field and observe the exact flow.

### 11.3. Test by Role and Input

In the user context:

1. Change `preferredLanguage` to a valid value.
2. Try a value outside the allowed set through the lab's supported update path.
3. Confirm `department` cannot be edited by the user.
4. Confirm a hidden or disabled UI field is not the sole proof of server-side permission.

In the administrative context:

1. Set `department` for the user.
2. Try an invalid `employeeNumber` format and observe the validation error.
3. Set a valid value and review the user profile again.
4. Verify required administrative roles rather than using platform-wide superuser rights for every test if unnecessary.

Do not record passwords, tokens, or real personal data in lab results.

### 11.4. Observe an Unmanaged Attribute

In a lab with suitable test data, you can use an undeclared `legacyCode` attribute to compare unmanaged policies. Creation/observation must follow APIs or tools supported by that version; do not edit the database directly to bypass profile checks.

Switch policies one at a time, check what user/admin can view or edit, and record results. Do not expect a value rejected by profile checks to still be saved simply because a tool sent an HTTP request.

Then declare `legacyCode` as managed with explicit permissions and observe it being handled according to its metadata. Check existing values as well, not only newly created fields.

## 12. Verification Matrix

| Case | Question to Answer |
|---|---|
| User views managed attribute | Does it match view permissions? |
| User edits admin-only field | Does the server reject or preserve data properly via supported mechanisms? |
| Admin edits managed attribute | Are both admin permissions and validators applied properly? |
| Malformed value | Is it rejected with an appropriate message? |
| Missing required field | Which context requires it and can the user complete it? |
| Unmanaged attribute | Which contexts does the current policy allow to view/edit? |
| Sync/IdP | Does the authoritative source overwrite or conflict? |
| Token/UserInfo | Do only intended clients/scopes receive the data? |
| Legacy data | Where does it still reside or require cleanup? |
| Version upgrade | Did schema, defaults, and behavior change? |

When testing edit permissions, verify persisted data after the operation and inspect actual API status codes/responses. Do not rely solely on whether a Save button was clicked or a request left the browser.

## 13. Common Design Mistakes

**Declaring an attribute managed and assuming the data is trustworthy.** Schemas and regexes do not prove a user has authority to self-assert an employee ID, tenant, or access permission.

**Letting users edit fields used for authorization.** A field like `accessLevel` can become a privilege escalation path if mappers/APIs trust it without proper authoritative management.

**Using annotations to protect fields.** UI hints do not replace permission checks on update paths.

**Enabling `required` before handling data and edit permissions.** Users may be forced to fill out a field they are not permitted to edit.

**Enabling unmanaged attributes to avoid all integration errors.** This continues accumulating uncontracted data and opens unexpected input vectors.

**Disabling unmanaged attributes and assuming data is deleted.** Storage, backups, mappers, and downstream consumers must be inventoried separately.

**Putting every attribute into every token.** This increases data exposure scope, token size, and cross-system coupling.

**Assuming profile changes update all existing tokens.** Issued tokens have their own lifecycle and may retain stale data.

## 14. A Profile Contract Sustainable for Operations

Every managed attribute should have an owner, stable meaning, feeding source, clear read/edit permissions, and explicit issuance rules. Unmanaged attributes should be treated as items to inventory or controlled exceptions, not a default free-for-all data zone.

User Profile helps Keycloak bring structure and validation to profiles. To keep that contract secure, connect it with identity source governance, all update paths, and consuming application data policies. When these parts align, profiles remain both manageable and protected against turning self-asserted data into unchecked privileges.