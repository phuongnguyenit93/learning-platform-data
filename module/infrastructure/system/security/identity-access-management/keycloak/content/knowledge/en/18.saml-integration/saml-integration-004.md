# NameID and Attribute Mapping

A SAML integration can log in successfully yet still match the wrong account or grant the wrong permissions if both parties do not agree on how users are identified. `NameID` answers the question of who the authenticated subject is within the integration context. SAML attributes provide additional information such as full name, email, employee ID, or permissions that the application is allowed to receive.

In this lesson, the primary flow has Keycloak acting as the Identity Provider, abbreviated IdP, and the application acting as the Service Provider, abbreviated SP. The end of the lesson distinguishes this from the case where Keycloak receives SAML from an external IdP. The content applies independently of application implementation language or framework.

## 1. Distinguishing subject identifier from profile attributes

A SAML assertion typically has sections with distinct meanings:

| Component | Purpose |
|---|---|
| `Issuer` | Identifies the party issuing the assertion |
| `Subject/NameID` | Represents the subject identifier in the agreed format and scope |
| `SubjectConfirmation` | Places conditions on how the assertion is presented to the receiver |
| `Conditions` | Limits validity, such as time and audience |
| `AuthnStatement` | Describes the authentication event |
| `AttributeStatement` | Contains attributes granted to the SP |

An email address can appear in `NameID`, in an `Attribute`, or in both places. Containing the same string does not give the two components the same role.

Example:

```text
NameID:       p_7m9K2vQx
Email:        mai.nguyen@corp.example
Display name: Nguyễn Thị Mai
Department:   finance
```

In this design, the SP uses an opaque identifier to link the account, while email is used for contact or display. When the email changes, the application account does not need to change subjects.

Conversely, if the SP uses email as the account key, an email change becomes an identity migration event that must be handled intentionally.

## 2. NameID has both a value and a format

A `NameID` is not merely text content. The `Format` attribute tells the SP how to interpret that identifier; qualifiers can add scope per the integration contract.

Common formats:

| Format | URI | Meaning and considerations |
|---|---|---|
| Unspecified | `urn:oasis:names:tc:SAML:1.1:nameid-format:unspecified` | Does not prescribe detailed semantics; both parties must agree on the content |
| Email address | `urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress` | Value represents an email address; does not by itself prove the mailbox was verified |
| Persistent | `urn:oasis:names:tc:SAML:2.0:nameid-format:persistent` | Suitable for durable identifiers within the designed relationship scope |
| Transient | `urn:oasis:names:tc:SAML:2.0:nameid-format:transient` | Temporary identifier; unsuitable as a stable account key across multiple logins |

The URIs containing `SAML:1.1` in the first two rows can still appear in SAML 2.0 integrations. Do not manually change every URI to `SAML:2.0` just to make them look uniform.

### 2.1. Format does not automatically confer properties on data

Setting the format to persistent while taking the value from a mutable username does not guarantee a durable identifier per application needs.

Similarly, attaching the `emailAddress` format to an arbitrary string does not make that string a valid email. The format name, value source, and data lifecycle must align with each other.

With the persistent format, you must verify stability across re-logins, profile updates, and system changes. If different identifiers per SP are required to limit cross-application user correlation, inspect actual values across clients; do not infer that property merely from having picked a format label.

### 2.2. Transient is for cases not needing long-term linking

An SP that only needs to know the visitor is authenticated for the current interaction may accept transient. However, if the SP auto-provisions internal accounts keyed by `NameID`, this format can make every login appear as a new user.

If the SP still needs a long-term linking key in a separate attribute, re-evaluate the privacy goal of using transient. An accompanying stable identifier attribute can still allow logins to be correlated.

## 3. Choosing the account-linking key at the SP

A `NameID` value is only meaningful in the context of the issuer and integration relationship. Two different IdPs can issue the same string for two different people.

By design, the SP must manage linking keys with an appropriate scope, such as:

```text
Trusted IdP
+ SP / client relationship
+ NameID format
+ NameID value
+ Relevant qualifiers if used by the contract
```

Not every database needs to store each of these parts in separate columns. What matters is that the system does not accidentally treat a matching string from a different source as the same person.

### 3.1. Username and email are intuitive choices with lifecycle risks

Suppose a person has an email:

```text
initial: mai.tran@corp.example
later:   mai.nguyen@corp.example
```

If the SP uses email as the key without an update procedure for the link, this person may get a new account and lose sight of old data. Worse still, when the old email is reassigned to another employee, the new account could be attached to the former owner's profile.

With usernames, similar risks arise during renames, domain merges, or account reuse.

If the SP requires email as `NameID`, clearly agree on:

- Who has permission to modify email at the source.
- What verification process validates emails.
- Whether address reuse is permitted.
- How links are migrated when an email changes.
- How duplicate or missing values are handled.

### 3.2. Internal IDs also have a lifecycle

An ID managed by Keycloak can remain stable while the account exists, yet deleting and recreating a user or migrating a realm can affect the identity the SP receives.

Do not treat any random UUID as a permanent guarantee. Understand where it is generated, whether it is preserved during migration, and what happens when the source object is deleted and recreated.

If the organization uses an employee number as an identifier, check uniqueness, edit permissions, and code reuse policies. Having an attribute named `employeeId` does not by itself guarantee it is suitable as a security key.

## 4. NameIDPolicy in the login request

In an SP-initiated login flow, `AuthnRequest` can contain `NameIDPolicy` to express the format requested by the SP along with related information.

Abbreviated example:

```xml
<samlp:NameIDPolicy
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent"
    AllowCreate="true" />
```

This is a fragment of a request, not a complete XML document to send directly.

`AllowCreate` does not mean allowing arbitrary creation of user accounts in Keycloak or self-registration into the SP. It relates to establishing an identifier under the NameID policy in the protocol context.

### 4.1. Client configuration and SP requests must align

Keycloak has a NameID format setting on the SAML client and may have an option to force using the client-configured format. Exact display labels and detailed behavior must be checked on the deployed version.

Verify:

1. Which format the SP actually sends in requests.
2. Which format the Keycloak client is configured with.
3. Whether policy forces a format or honors requests from the SP.
4. Which format and value the actual response emits.
5. Whether the SP accepts it and links the right account.

Do not silently switch to another format on one side and assume the SP will understand automatically. If a request is unsupported, handle the compatibility error rather than generating an uncontracted new identifier.

For IdP-initiated SSO, there is no `AuthnRequest` from the SP to rely on. Therefore, test this flow separately if the system supports it.

## 5. Attribute mapping in Keycloak

In the IdP role, Keycloak uses SAML protocol mappers to transform data existing in Keycloak's user and permission model into assertion contents.

```mermaid
flowchart LR
    S[LDAP, external IdP, or local data] -->|Imported or updated via source mechanism| U[Profile and permissions in Keycloak]
    U -->|SAML protocol mapper| X[NameID and AttributeStatement per configuration]
    X -->|SP verifies assertion| P[Application profile and permissions]
```

If data comes from LDAP, there are at least two distinct mapping decisions:

```text
LDAP attribute
  → LDAP federation mapper
  → User attribute in Keycloak
  → SAML protocol mapper
  → Attribute received by the SP
```

Creating an LDAP mapper does not automatically make that attribute appear in the assertion. Creating a SAML mapper also does not guarantee that source data has been imported or updated properly.

### 5.1. Standard properties and custom attributes

Example:

| Data in Keycloak | Meaning | Illustrative SAML attribute |
|---|---|---|
| Profile property `firstName` | Given name or name part per chosen model | `urn:corp:iam:given-name` |
| Profile property `lastName` | Family name or surname per chosen model | `urn:corp:iam:family-name` |
| Email | Email address | `urn:corp:iam:email` |
| Custom attribute `employeeNumber` | Employee ID | `urn:corp:iam:employee-number` |
| Custom attribute `department` | Department | `urn:corp:iam:department` |
| Allowed-to-issue roles | Permissions for integration | `urn:corp:iam:roles` |

The URIs in the table are examples mutually agreed upon by two parties, not a mandatory SAML attribute set.

Choose the mapper type matching the data. A standard user property and a custom user attribute may require different configurations. Do not create a duplicate custom attribute with the same name just to compensate for picking the wrong source in a mapper.

### 5.2. Each attribute needs a contract

For every outgoing attribute, document:

- Exact `Name`.
- `NameFormat` if used.
- Single or multiple values.
- Data type or representation accepted by the SP.
- Whether it is required.
- Where the value comes from and who has permission to edit it.
- How to handle missing, empty, or invalid values.
- Intended use: display, account linking, or authorization.

An attribute used solely for display may tolerate absence. An attribute used for account binding or granting privileges requires stricter rules.

## 6. Name, FriendlyName, and NameFormat are not interchangeable

SAML allows an `Attribute` to have fields with distinct meanings.

Example:

```xml
<saml:Attribute
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    Name="urn:corp:iam:department"
    NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri"
    FriendlyName="Department">
  <saml:AttributeValue>finance</saml:AttributeValue>
</saml:Attribute>
```

In the example:

- `Name` is the identifying attribute name in the contract.
- `NameFormat` specifies how to interpret the attribute name.
- `FriendlyName` is a human-readable convenience name.

Do not assume the SP will use `FriendlyName` instead of `Name`. One SP may configure by the name-and-format pair; another SP may have its own rules. Check the exact library and configuration of the receiving party.

Also do not confuse an `Attribute`'s `NameFormat` with a `NameID`'s `Format`. The two fields belong to different elements and use different URIs.

The SP publishing desired attributes in metadata provides information to align the contract. It does not mean the SP can unilaterally demand any sensitive attribute and Keycloak must automatically issue it.

## 7. Multi-valued attributes and permissions

A person may hold multiple roles or belong to multiple organizational units. Representation must be agreed upon before configuring mappers.

Example of an attribute with multiple values:

```xml
<saml:Attribute
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    Name="urn:corp:iam:roles"
    NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri">
  <saml:AttributeValue>invoice-viewer</saml:AttributeValue>
  <saml:AttributeValue>invoice-approver</saml:AttributeValue>
</saml:Attribute>
```

Another SP might expect multiple `Attribute` elements or a different structure it supports. Match mapper capabilities against the receiver's capabilities. Do not switch to a comma-separated string unless the SP has a contract to parse that string.

### 7.1. Outgoing roles do not automatically become application permissions

The SP must decide which attributes are trusted, which values map to which permissions, and what scope applies.

Do not map every realm role or every group in Keycloak to SP administrative privileges. Only issue values relevant to the client and intended usage.

Example:

| SAML value | Permission in the invoicing application |
|---|---|
| `invoice-viewer` | View invoices within authorized business scope |
| `invoice-approver` | Perform the defined approval step |
| Unrecognized value | Grants no additional permissions |

Permission on a specific resource may still require additional business conditions. A general role does not by itself prove the user is authorized to approve every invoice for every tenant.

### 7.2. Do not let user-editable data become a privilege

If users can edit `department` in their profile, having the application grant admin privileges for `department=security` creates a privilege escalation path.

Edit permissions must be audited across the entire data pipeline: directory source, Keycloak profile, admin API, User Profile, and mappers. A SAML signature proves data was issued by the IdP under the trust mechanism; it cannot fix a policy allowing users to set a sensitive attribute themselves.

## 8. Example combining NameID and attributes

The abbreviated assertion snippet below illustrates data structure. It intentionally omits signature, conditions, subject confirmation, and authn statement; it is not a valid assertion for deployment or a template to bypass security checks.

```xml
<saml:Assertion
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_illustration-only"
    Version="2.0"
    IssueInstant="2026-11-30T02:00:00Z">
  <saml:Issuer>https://sso.corp.example/realms/workforce</saml:Issuer>

  <saml:Subject>
    <saml:NameID
        Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent">p_7m9K2vQx</saml:NameID>
  </saml:Subject>

  <saml:AttributeStatement>
    <saml:Attribute
        Name="urn:corp:iam:email"
        NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri">
      <saml:AttributeValue>mai.nguyen@corp.example</saml:AttributeValue>
    </saml:Attribute>

    <saml:Attribute
        Name="urn:corp:iam:employee-number"
        NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri">
      <saml:AttributeValue>E-04218</saml:AttributeValue>
    </saml:Attribute>

    <saml:Attribute
        Name="urn:corp:iam:roles"
        NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri">
      <saml:AttributeValue>invoice-viewer</saml:AttributeValue>
      <saml:AttributeValue>invoice-approver</saml:AttributeValue>
    </saml:Attribute>
  </saml:AttributeStatement>
</saml:Assertion>
```

The contract for this example is:

1. The SP links accounts by the subject from the configured IdP, not by email.
2. Email is used for profile information and can change.
3. Employee ID serves specific business needs and does not override subject linking.
4. Roles are mapped through an approved permission list.
5. The SP only uses data after verifying the response or assertion per trust configuration and protocol constraints.

In real implementations, use a maintained SAML library to handle signatures and XML. Do not grab an arbitrary `NameID` element in the document and trust it just because another part of the response carries a signature.

Checks on issuer, audience, destination or recipient, validity window, request correlation where applicable, and replay protection must still be performed. A properly formatted `NameID` does not replace these checks.

## 9. Workflow for configuring a SAML client

### Step 1: Gather the contract from the SP

Beyond entity ID and ACS URL, determine:

- Whether the SP uses `NameID` or a separate attribute to link accounts.
- Supported `NameID` formats.
- Whether actual requests send `NameIDPolicy`.
- Required and optional attribute sets.
- How the SP handles multi-valued attributes.
- Rules for first-time account creation, updates, and account locking.

Do not infer these details merely from a screen saying "SAML supported." Two products supporting SAML can require different attribute naming conventions.

### Step 2: Choose identifier and value source

Prefer an identifier that satisfies the account lifecycle required by the SP. Document the impact of email changes, username changes, user deletion/recreation, and realm migrations.

If a custom attribute must be used as `NameID`, check the mapping support of your Keycloak version alongside the chosen format. Do not assume every custom value is supported identically or can be substituted with an ordinary attribute mapper.

### Step 3: Configure protocol mappers

Create mappers for the exact properties, user attributes, or roles. Pick the exact target name, format, and multi-value representation per the SP contract.

If using client scopes or shared mapper configurations, evaluate which clients will receive the data. An employee ID needed by one SP should not automatically appear in assertions for every application.

### Step 4: Inspect the actual assertion

Use a test account to capture a response in a controlled environment. Verify `NameID` format, value, attribute names, and value counts.

Responses can contain personal data alongside login credentials that could be abused during their validity window. Do not upload real responses to public decoding tools; strip sensitive data before attaching to reports.

### Step 5: Confirm behavior at the SP

Verify that the account links properly, does not create unintended records, and receives the right permissions. Seeing an attribute in XML does not prove the SP used it properly.

With just-in-time provisioning, determine policies for creating and updating profiles at the SP. JIT does not automatically replace a complete provisioning or deprovisioning process.

## 10. Identity lifecycle testing

| Scenario | Expected outcome under a stable NameID design |
|---|---|
| Same person logs in again | SP links to the existing account |
| Full name changes | Profile updates per policy, link unchanged |
| Email changes | No new user created merely because email changed |
| Username changes | Does not switch unexpectedly to another account |
| Source object deleted and recreated | Handled as a new identity event or controlled migration |
| Two sources have the same username | Not merged just because the name string matches |
| Missing or duplicate email | Does not automatically mis-link to an account with that email |
| Authorization attribute missing | Does not grant overly broad default permissions |
| Multiple roles or Unicode values | SP parses and maps per contract |
| SP requests unsupported format | Clear compatibility error, does not silently alter linking |

Test both SP-initiated and IdP-initiated if supported. Also test with an account that has never logged in and an account with existing business data to detect differences between creation and re-linking.

## 11. Changing NameID after going live

Changing `NameID` can be equivalent to changing the account key at the SP. For example, switching from email to persistent is not just changing a UI option; the application may treat every user as a new subject.

A migration process should include:

1. Identifying the exact old linking key the SP is using.
2. Collecting the old-to-new mapping via supported administrative mechanisms with personal data controls.
3. Assessing collisions, missing accounts, and rollback capability.
4. Testing on a representative set of users.
5. Coordinating link updates at the SP at an appropriate time.
6. Verifying accounts, permissions, business data, and related logout flows.

Do not bulk-delete application accounts and let JIT recreate them just to adopt a new format. That can break data links and audit history.

Likewise, do not auto-merge new accounts with old accounts by email during a transition period. That requires an approved identity-proofing and conflict-checking workflow.

## 12. Attributes change while application sessions retain stale data

An assertion reflects data at the moment it was issued. After the SP creates its own session, the application can continue using the profile or permissions from that login.

Example:

```text
09:00: Assertion contains invoice-approver; SP creates session.
09:10: Permission is revoked at the source.
09:15: Keycloak reflects the change.
09:20: Old SP session may still hold permissions from 09:00 if the app is designed that way.
```

Correct mappers do not guarantee immediate permission revocation. You must align session lifecycles, attribute refresh methods, revocation mechanisms, and application-side authorization checks for sensitive actions.

Do not treat Single Logout as a promise that every application and every session is revoked immediately in every situation. Test the relevant bindings, endpoints, session states, and enforcement capabilities of involved SPs.

## 13. When Keycloak receives SAML from an external IdP

In this case, Keycloak is the SAML receiver in its relationship with the external IdP, and may then act as IdP toward other applications.

```mermaid
flowchart LR
    E[External SAML IdP] -->|Source NameID and attributes| B[Keycloak identity broker]
    B -->|Identity linking and inbound mappers| U[Keycloak user]
    U -->|Separate outbound mappers| A[Application using SAML or OIDC]
```

Distinguish between:

- Inbound mappers take the source `NameID` and attributes to create, update, or link a Keycloak user per the broker flow.
- Outbound mappers issue data to Keycloak clients.
- The `NameID` from the external IdP is not automatically passed verbatim as the `NameID` for every downstream SP.

How inbound attributes update depends on mapper sync modes and broker configuration. Check whether data is imported only on first login or updated on subsequent logins.

In particular, do not automatically link local accounts by email merely because an assertion from an IdP contains a matching email. An email-source trust policy and proper account-linking flow are required. A configuration suitable for a controlled internal IdP is not necessarily safe for an external partner.

## 14. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| SP uses email as key while deployment team thinks SP uses NameID | Email change causes wrong account creation or linking | Confirm the actual linking mechanism at the SP |
| Persistent format but value changes with profile | Loss of account continuity | Pick a stable source and test lifecycle events |
| Configured only FriendlyName | SP cannot find desired attribute | Agree on exact `Name` and `NameFormat` |
| LDAP mapper has data but no SAML mapper exists | Assertion lacks attribute | Verify both mapping layers independently |
| Sending roles as a string when SP expects multi-valued | Missing permissions or mis-parsing | Agree on XML structure and values |
| Sending all groups and roles to every SP | Data leakage and expanded authorization surface | Scope per client and purpose |
| Trusting a NameID just because the response has a signature somewhere | Could consume improperly protected data | Use a verification library and extract only the verified element |
| Changed mapper but SP session still has old data | Misjudging that Keycloak hasn't updated | Check fresh assertion and separate session lifecycle |
| Switched IdP or realm without migrating links | Unintended new accounts | Plan identifier mapping and test beforehand |

## 15. Practical scenario

An HR management application currently uses email as the account key. Keycloak is configured to issue an `emailAddress` NameID along with full name and employee ID attributes. When the organization changes email domains, several users log into new profiles instead of the profiles holding their historical data.

The integration team confirms this is an identity contract issue, not an authentication bug. They agree on a stable `NameID` matching the SP's capabilities, keep email as a profile attribute, and build a mapping table from old accounts to new subjects.

In a test environment, they test email changes, username changes, and two people with similar names. They issue employee ID only to the SP that requires it, while scoping roles sent in assertions.

During cutover, links at the SP are updated following the tested procedure. The team confirms that the same individuals still access their exact history, new users do not inherit former users' profiles, and permission revocations take effect per the agreed session lifecycle.

## 16. Completion criteria

A production-ready `NameID` and attribute configuration requires:

- A clear contract on `NameID` format, value source, and identifier scope.
- Evidence that the SP uses the right key for account linking.
- A mapping table specifying name, format, cardinality, source, and edit permissions for every attribute.
- Scoping of emitted data and roles per client.
- Testing of profile changes, duplicate data, and account deletion/recreation.
- Assertion verification meeting security constraints before using identity or permissions.
- A migration procedure if `NameID` or source IdP changes.
- Clear understanding of latency between source changes, new assertions, and SP sessions.

`NameID` and attributes form the identity contract between Keycloak and applications. When this contract is clear, the system maintains stable account links while issuing the exact data each application needs to operate and authorize access.