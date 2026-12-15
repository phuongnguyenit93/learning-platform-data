# Attribute statement

In SAML, **AttributeStatement** is the part of an assertion containing attributes that the issuer declares about the subject. These attributes may describe an employee ID, department, groups, tenant, or other data that the Identity Provider is authorized to provide to the Service Provider.

For example, after an employee signs in via SSO to an expense portal, the Identity Provider sends an assertion with the attributes:

```text
employee-id = EMP-572
department = Finance
groups = FinanceReaders, InvoiceApprovers
```

The Service Provider can use them to map accounts and evaluate permissions. However, an attribute named "admin" does not create administrative privileges on its own: the application must verify the assertion, know which attributes the issuer has authority over, and apply an appropriate mapping policy.

In IAM, AttributeStatement is the connection point between federated identity and profiles, RBAC, ABAC, and permission lifecycles in the application.

## 1. Where is AttributeStatement located?

A SAML assertion can contain multiple statement types. Each type expresses something different about the assertion's subject.

| Component | Main content | Example |
| --- | --- | --- |
| Subject | The subject the assertion refers to and related subject confirmation info | A NameID per agreement between IdP and SP |
| AuthnStatement | Authentication event and related context | Authentication timestamp, authentication method or context class |
| AttributeStatement | Attributes about the subject | Employee ID, department, groups |
| AuthzDecisionStatement | Claim about an authorization decision for a resource and action | A Permit or Deny decision per corresponding model |

In the common SSO model:

- **Identity Provider, IdP:** authenticates the user and issues the assertion.
- **Service Provider, SP:** verifies the SAML response, identifies the subject, and applies application policy.

General structure:

```text
SAML Response
└── Assertion
    ├── Issuer
    ├── Subject
    ├── Conditions
    ├── AuthnStatement
    └── AttributeStatement
        ├── Attribute: employee-id
        ├── Attribute: department
        └── Attribute: groups
```

The diagram only illustrates containment relationships; it does not replace element ordering or SAML schema requirements.

Not every assertion must contain all components in the diagram. An application requiring specific attributes is part of the integration contract; it does not mean SAML mandates by default that every IdP send those attributes.

## 2. What does an AttributeStatement look like?

The XML snippet below is an illustrative fragment, not a complete signed SAML Response or assertion:

```xml
<saml:AttributeStatement
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">

    <saml:Attribute
        Name="urn:example:iam:employee-id"
        NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri"
        FriendlyName="Employee ID">
        <saml:AttributeValue xsi:type="xs:string">EMP-572</saml:AttributeValue>
    </saml:Attribute>

    <saml:Attribute
        Name="urn:example:iam:department"
        NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri"
        FriendlyName="Department">
        <saml:AttributeValue xsi:type="xs:string">Finance</saml:AttributeValue>
    </saml:Attribute>

    <saml:Attribute
        Name="urn:example:iam:groups"
        NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri"
        FriendlyName="Groups">
        <saml:AttributeValue xsi:type="xs:string">FinanceReaders</saml:AttributeValue>
        <saml:AttributeValue xsi:type="xs:string">InvoiceApprovers</saml:AttributeValue>
    </saml:Attribute>

</saml:AttributeStatement>
```

Names starting with `urn:example:iam:` are conventions of this example. SAML does not mandate by default that every IdP have attributes named `groups`, `department`, or a role attribute with identical meaning.

An AttributeStatement can contain Attribute elements and, when the corresponding mechanism applies, EncryptedAttribute elements. An assertion can also have multiple AttributeStatements. The SP needs to handle the structures permitted by the profile and integration contract, rather than assuming there is only one statement in a fixed position.

## 3. Name, NameFormat, and FriendlyName

### Name is the contract attribute name

`Name` identifies the attribute. The SP must know which attribute is being requested and its meaning for the specific issuer.

Example:

```text
urn:example:iam:employee-id
urn:example:iam:department
urn:example:iam:groups
```

A URI serving as an attribute name is not necessarily an address to fetch data from. The SP should not make network requests simply because an attribute name looks like a URL.

Do not map based on a name "looking similar" to a known attribute. Two attributes `department` and `Department` should not automatically be treated as identical unless specified by the contract.

### NameFormat describes how to interpret the name

`NameFormat` indicates the format of the attribute name. Common formats include URI, basic, and unspecified.

The SP needs to match Name and NameFormat interpretation according to the agreement with the IdP. Do not simply take the trailing string after the slash of a URI and treat it as a canonical name.

For example, two issuers might use different names for employee ID:

```text
IdP A: urn:example:iam:employee-id
IdP B: employeeNumber
```

The application can map both into the internal `employeeId` field, but the mapping must be configured separately for each federation, not based on guessing while processing assertions.

### FriendlyName is a human-readable label

`FriendlyName` assists human readers or administrative tools. It should not be used as the sole reliable identifier of an attribute.

For example, the label "Role" may appear on multiple attributes with different meanings. The SP seeing FriendlyName equal to "Role" does not prove the value is its own application role.

## 4. AttributeValue and multi-valued attributes

An Attribute can carry multiple AttributeValue elements.

In the groups example:

```xml
<saml:Attribute
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    Name="urn:example:iam:groups">
    <saml:AttributeValue>FinanceReaders</saml:AttributeValue>
    <saml:AttributeValue>InvoiceApprovers</saml:AttributeValue>
</saml:Attribute>
```

The SP can interpret this as:

```text
groups = ["FinanceReaders", "InvoiceApprovers"]
```

This differs from a single value containing a comma:

```text
groups = ["FinanceReaders,InvoiceApprovers"]
```

SAML does not automatically turn every comma-containing string into a list. If an IdP and SP choose to pass a list inside a single string, splitting and escaping rules must be explicitly defined. Sending multiple AttributeValue elements directly expresses multi-valued data when both sides support it.

### Data types must be agreed upon

AttributeValue can have a type or structure more complex than a simple string. The SP should restrict which data forms it actually supports and validate types according to the contract.

Example:

| Attribute | Expected form | Illustrative handling |
| --- | --- | --- |
| employee-id | A non-empty string | Match against employee ID rules |
| groups | Set of string values | Map each permitted value |
| tenant-id | A tenant code | Match against the tenant the IdP federation is permitted to represent |
| employment-active | Boolean value per agreed schema | Parse type explicitly, not based on "non-empty string" |

The string `"false"` must not become true simply because it is non-empty. A code `"00123"` should also not be automatically converted into the number 123 if leading zeros are significant.

### Missing, empty, and duplicate are distinct situations

The SP must distinguish:

- Attribute is absent.
- Attribute is present but has no usable values.
- Multiple values present when the application permits only one.
- Multiple Attribute elements with the same name.
- Value has the wrong type or falls outside the permitted set.

If an attribute required for an access decision is missing or invalid, do not automatically assign a high-privilege default value. If an attribute is only for display, its absence does not necessarily have to fail the entire sign-in.

Rules for merging duplicate-named Attributes must be clearly defined. A "last value overwrites previous" approach can hide conflicting data and create discrepancies across processing layers.

## 5. Verify the assertion before trusting attributes

AttributeStatement has no evidentiary value simply because the XML can be parsed or contains the right attribute names.

The SP must complete SAML verification according to the deployed profile, including relevant checks such as:

1. Issuer belongs to a permitted identity federation.
2. Signature is verified with a trusted key per metadata or managed configuration.
3. Data being used actually falls within the scope protected by the valid signature.
4. Audience, recipient, and SubjectConfirmation match the SP and flow.
5. Time conditions remain valid.
6. Response matches a pending transaction when required by the flow.
7. Anti-replay mechanisms and other profile conditions are satisfied.

These are groups of verification responsibilities, not a complete SAML algorithm to implement from scratch.

```mermaid
flowchart LR
    A[Receive SAML Response] --> B[Verify protocol and assertion]
    B --> C[Read attributes from verified assertion]
    C --> D[Check schema and issuer authority]
    D --> E[Map account and permissions]
    E --> F[Apply application policy]
```

### Must use the exact element that was verified

XML is tree-structured and can contain multiple elements with the same name. A dangerous flaw is verifying the signature on one assertion while using an overly broad XML query to extract AttributeStatement from a different element.

For example, there should not be two disconnected steps:

```text
1. Find a valid signature somewhere in the document.
2. Grab the first Attribute element named role across the entire document.
```

The processing library must return data belonging to the exact accepted assertion. This is an important principle to prevent unprotected data from being used as verified data, including issues in the XML signature wrapping category.

Do not take a certificate or key embedded in the message as the sole source of trust. Key information is only meaningful when bound to the issuer and configured trust policy.

## 6. Signatures and encryption protect different things

| Mechanism | What it achieves | What it does not imply on its own |
| --- | --- | --- |
| Signature | Verifies integrity and issuer per trust mechanism | Attribute content is kept confidential |
| Encryption | Restricts readability to the party holding the appropriate key | Creator of data is definitely a trusted issuer |
| HTTPS | Protects transport connection between respective endpoints | Every assertion inside has the right audience, is unexpired, and is not replayed |

A signed AttributeStatement may still be readable by anyone who sees the assertion without appropriate encryption. Conversely, an SP successfully decrypting data does not mean it can skip verifying issuer and signature per profile.

SAML supports protections such as encrypting the assertion or encrypting individual attributes. Both sides must agree on supported capabilities and key policies; do not skip mandatory verification when encountering EncryptedAttribute.

Do not place passwords, API keys, or unnecessary secrets inside AttributeStatement just because the system uses HTTPS. Assertions often traverse the browser in Web SSO flows and must be data-minimized at the content level.

## 7. Mapping attributes to internal profiles

After verification, the SP can map attributes to the application's data model:

```text
IdP Attribute                          Internal Field
urn:example:iam:employee-id         -> employeeId
urn:example:iam:department          -> department
urn:example:iam:groups              -> externalGroups
```

Mapping configuration must be tied to a specific IdP federation.

Example:

```text
Federation: company-a-idp

employee-id:
    required: true
    expected: exactly one string

department:
    required: false
    expected: at most one string

groups:
    required: false
    expected: set of strings
```

This is an illustrative policy description, not a mandatory configuration format of a specific SAML library.

### Federation identifier differs from display attributes

An internal account must be linked to a federation identifier according to the convention agreed with the IdP. Typically, this includes the issuer and appropriate subject identifier, along with format or qualifiers when meaningful in the profile.

Do not assume email or display name is an immutable account key. Emails can change or be reassigned; display names can collide.

An employee ID attribute is only suitable as a linking key if lifecycle governance is sufficiently clear: who has authority to issue IDs, whether IDs can be reused, and within what scope uniqueness is guaranteed.

With a transient NameID, the received value should not be treated as a durable identifier across multiple sessions. The SP needs to use a linking model suitable for the NameID format and IdP contract.

### Updating profile does not mean updating all permissions

An application may allow the IdP to be the source of truth for name or department while keeping business roles in its internal database.

Therefore, it is necessary to specify separately:

- Which fields are managed by the IdP.
- Which fields are managed by the application.
- How updates occur when data is missing or changed.
- Whether accounts may be auto-created or must await provisioning.
- Which fields are used for security decisions.

Do not let a single sign-in overwrite all account information just because the assertion contains many attributes.

## 8. Mapping groups to RBAC

AttributeStatement often carries groups or entitlements for the SP to map to internal roles.

Example:

| Group from company-a IdP | Role at expense portal | Scope |
| --- | --- | --- |
| FinanceReaders | INVOICE_READER | company-a |
| InvoiceApprovers | INVOICE_APPROVER | company-a |
| PayrollViewers | No mapping in this application | No permissions granted |
| admin | No default mapping | No permissions granted |

Policy should use explicitly permitted mappings, such as:

```text
(company-a-idp, company-a, InvoiceApprovers)
    -> INVOICE_APPROVER in company-a
```

Do not use a rule like:

```text
Any issuer sends group=admin
    -> system-wide administrator
```

A signature only confirms the issuer issued the data per the trust mechanism. It does not prove the issuer has authority to grant all kinds of roles in the application.

### IdP authority must have boundaries

A customer's IdP may have authority to assert user groups within that customer's tenant. It should not be allowed to self-assign an attribute to move a user into a different tenant.

The tenant receiving the assertion must be bound to the configured federation, not merely taken from a `tenant-id` value chosen by the issuer. If a tenant attribute is used, the SP must verify it matches the federation scope.

Special privileges such as system-wide administration need separate policies. The principle of least privilege requires that external data can only create permissions within the delegated scope.

## 9. Using attributes in ABAC

ABAC uses attributes of the subject, resource, action, and environment to evaluate permissions.

An illustrative policy:

```text
Allow viewing financial reports when:
- Account is active.
- Trusted department of subject is Finance.
- Subject's tenant matches report's tenant.
- Subject has permission to read this report type.
```

The department attribute from AttributeStatement is only one input. The SP must still check the actual resource and other conditions.

An assertion containing `department=Finance` does not mean the subject can read every report of every organization. Nor should a department string be converted into payment approval authority unless defined by policy.

### Distinguishing profile attributes from authentication context

The `department` attribute describes an organizational profile. It does not prove the user just performed MFA.

Information about the authentication event and context is typically examined through AuthnStatement and corresponding policy. If a system uses a separate attribute to represent assurance level, the meaning and authority of that attribute must be clearly agreed upon; do not trust a string named `mfa=true` on its own.

## 10. Attribute lifecycle and permission lifecycle

AttributeStatement reflects data at the time the assertion was issued. It is not a continuous live connection to the HR or access management system.

Example:

```text
08:00: User signs in, assertion contains group InvoiceApprovers.
08:30: User is removed from the group at the authoritative source.
09:00: Old application session still exists.
```

The SP needs to know by what mechanism the 08:30 change is reflected in the old session's permissions. If permissions were snapshotted into the session and never rechecked, the user may retain permissions for a period of time.

Several measures can be combined as required:

- Limit session lifetime or validity period of permission data.
- Re-evaluate permissions against internal source for sensitive operations.
- Use account provisioning and deprovisioning workflows, such as appropriate provisioning integrations.
- Process account or permission change events if supported by the system.
- Require re-authentication or policy re-evaluation when needed.

SSO does not replace overall permission lifecycle management. Group removal at the IdP and revocation of existing permissions at the SP must be designed as an auditable chain.

### Missing attribute does not always mean revoked

Suppose a subsequent assertion lacks the groups attribute. That could be due to an issuance policy change, misconfiguration, or having no groups authorized for release.

The SP needs to clearly define the meaning of absence:

- If groups is the authoritative source and required for a permission, missing data must not unconditionally preserve or grant that permission.
- If internal permissions are managed by application administrators, missing groups do not automatically authorize deleting all internal permissions.
- If data conflicts with the contract, the system needs to deny or handle according to explicit error policy.

Do not use a generic sync mechanism that mixes IdP-owned permissions and application-owned permissions without distinguishing sources.

## 11. Illustrative processing flow at the SP

The following pseudocode describes how to separate verification, mapping, and access decisions:

```text
completeSamlLogin(response, pendingLogin):
    assertion = samlLibrary.validateResponse(
        response,
        trustedFederation = pendingLogin.federation,
        expectedRecipient = configuredAcs,
        expectedRequest = pendingLogin.requestId
    )

    identity = resolveTrustedSubject(assertion)
    attributes = readAttributesFromValidatedAssertion(assertion)

    checkedAttributes = validateAttributeContract(
        attributes,
        federation = pendingLogin.federation
    )

    localAccount = resolveAccount(identity, checkedAttributes)
    requireAccountAllowedToLogin(localAccount)

    externalRoles = mapAllowedExternalGroups(
        checkedAttributes.groups,
        federation = pendingLogin.federation,
        tenant = pendingLogin.tenant
    )

    session = createApplicationSession(
        localAccount,
        externalRoles,
        configuredSessionPolicy
    )

    return session
```

This is not a complete SAML verification implementation. The main point is that data only proceeds to the mapping step after the assertion is accepted and attributes satisfy the contract.

When the user invokes a business function, the application still needs to check the action and resource:

```text
approveInvoice(session, invoice):
    requireCurrentPermission(session, "INVOICE_APPROVE")
    requireSameAuthorizedTenant(session, invoice)
    requireApprovalPolicySatisfied(session.account, invoice)
    performApproval()
```

Having a role from SSO does not bypass business conditions such as approval limits, separation of duties, or invoice status.

## 12. Common mistakes and identification

| Mistake | Consequence |
| --- | --- |
| Reading AttributeStatement before verifying assertion and creating session | Untrusted data becomes identity or permissions |
| Extracting attributes from the whole XML instead of the exact accepted assertion | Risk of using data outside the scope protected by the signature |
| Mapping by FriendlyName | Confusing attributes that share the same label |
| Treating every external group as an internal role | Privilege escalation and loss of issuer authority boundaries |
| Using email to automatically merge accounts across multiple IdPs | Risk of mislinking identities |
| Concatenating multiple values with commas then splitting arbitrarily | Corrupted data and loss of group semantics |
| Granting high default role when attribute is missing | Turning integration errors into privilege escalation paths |
| Retaining permissions from old assertions indefinitely | Revoking permissions fails to take effect in desired timeframe |
| Logging full assertions | Exposing personal data and federation details |

Diagnosis should use error codes and correlation IDs, such as `ATTRIBUTE_REQUIRED_MISSING` or `ATTRIBUTE_CARDINALITY_INVALID`, rather than writing raw assertions or all attribute values to logs.

Attribute names, value counts, and check results may suffice for many support scenarios. When viewing sensitive data is genuinely necessary, appropriate access procedures and scopes must be used.

## 13. Complete scenario

An expense portal integrates with company-a's IdP. After the assertion is verified, the SP receives:

```text
employee-id = EMP-572
department = Finance
groups = [FinanceReaders, InvoiceApprovers]
```

This IdP federation only has authority for company-a. The portal maps the user to a provisioned internal account and grants corresponding roles within that tenant.

The following variants have different outcomes:

| Scenario | Appropriate handling |
| --- | --- |
| Valid InvoiceApprovers group from proper federation | Map approval role in company-a per policy |
| Same group but assertion from an IdP not authorized for tenant | Do not use it to grant permissions in company-a |
| Attribute tenant-id declares company-b | Reject value exceeding federation authority |
| Missing employee-id required by federation contract | Do not pick a user by display name to continue |
| Attribute groups has malformed data | Do not infer into a default role |
| Valid assertion but internal account is locked | Do not create access session per account policy |
| User has approval role but invoice is outside tenant | Deny at resource-check step |

AttributeStatement transports claims about a subject between IdP and SP. To turn those claims into trustworthy data and permissions, the application must preserve the full chain of control: verify the assertion, establish issuer authority, validate the attribute contract, map within boundaries, and evaluate permissions on actual resources.
