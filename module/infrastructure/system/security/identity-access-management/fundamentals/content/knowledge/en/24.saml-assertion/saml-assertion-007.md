# NameID

In SAML, the Identity Provider (IdP) authenticates the user and sends an assertion to the Service Provider (SP). The SP still has to solve one task: which account in the application corresponds to the subject described in the assertion? `NameID` is one way of representing a subject identifier for that purpose.

Choosing the wrong identifier can cause users to lose their link to data after changing emails, generate duplicate accounts, or receive someone else's account by mistake. This lesson focuses on the meaning of NameID and how to design identity linking in an IAM system.

## 1. Distinguishing identifier, profile data, and permissions

Suppose a training management application has internal account `usr_2048`. Employee Lan signs in through the company's IdP. The application needs to link the external identity to `usr_2048`; display name and email are used for the UI and notifications.

Three questions must be kept separate:

| Question | Data to examine |
|---|---|
| Which subject is this in the federation relationship? | NameID and context of the IdP–SP connection |
| What is the subject's current profile? | Email, full name, department, and issued attributes |
| What is the subject allowed to do in the application? | Authorization policy, roles, attributes, and account status |

Do not deduce that if a NameID string contains the word `admin`, the user has administrative privileges. In application design, account lookup and permission decisions must have separate responsibilities.

## 2. Reading a NameID

The example below only illustrates part of `Subject`, not a complete assertion or a message usable for sign-in:

```xml
<saml:Subject xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion">
  <saml:NameID
      Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent"
      NameQualifier="https://idp.example.org/metadata"
      SPNameQualifier="https://training.example.org/saml/metadata"
  >p_N8vQ6xR2mL7cT9sK4aH5</saml:NameID>
</saml:Subject>
```

The element content is the identifier value; `Format` describes how to interpret it. `NameQualifier` adds the identifier domain, while `SPNameQualifier` adds the SP or SP-group scope. Specific meanings depend on the format. `SPProvidedID`, if used, is an alternative identifier provided by the SP. See the `NameIDType` definition in [SAML Core, Sections 2.2.2–2.2.3](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

The URLs in the example are configuration identifiers. When processing NameID, the application does not need to fetch URLs carried by the message to decide whether to trust the user.

## 3. Common formats

| Format | Core meaning | Design considerations |
|---|---|---|
| `persistent` | Pseudonymous identifier, stable within an IdP–SP relationship or SP group | Suitable for long-term linking when provisioned with proper semantics |
| `transient` | Temporary identifier, treated as an opaque value | Do not use as a long-term account key |
| `emailAddress` | Value formatted as an email address | Must account for address changes and mailbox reassignment |
| `unspecified` | Interpretation agreed upon by the deployment | Must have an explicit mapping contract |

Full URIs must be used accurately:

```text
persistent   = urn:oasis:names:tc:SAML:2.0:nameid-format:persistent
transient    = urn:oasis:names:tc:SAML:2.0:nameid-format:transient
emailAddress = urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress
unspecified  = urn:oasis:names:tc:SAML:1.1:nameid-format:unspecified
```

The `1.1` portion in the last two URIs still appears in SAML 2.0 definitions. Formats are described in [SAML Core, Section 8.3](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

### Persistent and pairwise properties

A semantically proper persistent NameID is opaque and pairwise: an SP typically receives a value specific to that user, rather than all SPs receiving the same public ID. The [Shibboleth documentation on persistent NameID](https://shibboleth.atlassian.net/wiki/spaces/IDP5/pages/3199507892/PersistentNameIDGenerationConfiguration) explains these properties and identifier generation strategies.

Example illustrating the relationship, not a NameID generation algorithm:

| User at IdP | Receiving SP | Persistent NameID |
|---|---|---|
| Lan | Training app | `p_N8vQ6xR2mL7cT9sK4aH5` |
| Lan | Booking app | `p_B3dF7wJ9rA2uE6zC8kM4` |

The training app should not assume it can take its NameID to look up Lan in the booking app. The pairwise property reduces the ability to correlate identities solely from shared identifiers; it does not remove identifying information located in other attributes.

Operationally, mapping data or identifier-generation inputs must be protected. If a configuration change alters values across the board, the SP may see many external identities that have never been linked before.

## 4. NameIDPolicy is a request for an identifier

The SP can state a requirement in `AuthnRequest`:

```xml
<samlp:NameIDPolicy
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent"
    AllowCreate="true" />
```

`Format` suggests the desired NameID form. `AllowCreate` relates to whether the IdP is permitted to create a new identifier to represent the subject; it is not a directive to provision an account or permissions at the SP. Fulfillment also depends on the IdP and connection configuration. For example, [Microsoft Entra ID SAML protocol documentation](https://learn.microsoft.com/en-us/entra/identity-platform/single-sign-on-saml-protocol) separately describes the NameIDPolicy values supported by the product.

Distinguish two situations:

- The IdP creates a new federation identifier for Lan.
- The SP creates a new application account for Lan under a Just-in-Time provisioning policy.

These are two different decisions. The SP can require pre-provisioned accounts even though the IdP returned a valid NameID. When the SP needs persistent but receives transient, it must handle the configuration or policy error; do not silently treat transient as a stable identifier.

## 5. Designing mapping to internal accounts

This section presents an illustrative design approach, not a mandatory SAML schema.

Separate the application's internal key from the external identifier. A link record might contain:

```json
{
  "connectionId": "corp-a-saml",
  "tenantId": "tenant-a",
  "issuer": "https://idp.example.org/metadata",
  "nameIdFormat": "urn:oasis:names:tc:SAML:2.0:nameid-format:persistent",
  "nameQualifier": "https://idp.example.org/metadata",
  "spNameQualifier": "https://training.example.org/saml/metadata",
  "nameIdValue": "p_N8vQ6xR2mL7cT9sK4aH5",
  "localUserId": "usr_2048"
}
```

`connectionId` represents a connection configured and trusted by the application. Do not allow unverified data in an assertion to choose a tenant or a higher-privileged connection.

A recommended mapping workflow:

1. The SAML library verifies the message against the connection configuration and supported profile.
2. The application checks that the NameID satisfies that connection's identifier contract.
3. The system looks up the link within the exact configured tenant and namespace.
4. If there is exactly one link, retrieve `localUserId` and check account status.
5. If none exists yet, apply provisioning policy or route to a controlled linking workflow.
6. If mapping data conflicts, reject and log an event for investigation.

Enforce a uniqueness constraint on the link key per design to avoid two concurrent sign-in requests creating two accounts. When qualifiers are omitted, use rules derived from the context agreed for the format and connection; do not automatically treat all empty strings as the same identifier domain.

### Do not look up accounts solely by NameID string

Suppose two partners have separate IdPs that both issue NameID `user-17`. If the application only queries `WHERE external_id = 'user-17'`, partner B's user could be matched to partner A's account.

Therefore, lookup keys must include the appropriate connection and tenant scope. For opaque data, the default design should preserve the value verbatim, rather than lowercasing, stripping prefixes, or transforming into an email. Any normalization needs a contract and evaluation of the risk of collapsing two distinct identifiers into one.

## 6. Only use NameID from a verified message

An XML containing a plausible-looking NameID is insufficient for sign-in. One must check the signature against configured trust, audience scope, expiration, recipient, and request correlation when required by the flow; and also have anti-replay measures. The NameID consumed by the application must belong to the exact content protected by a valid signature, avoiding XML Signature Wrapping flaws. These principles are presented in the [OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html).

In the training example above, the application only looks up `usr_2048` after the verification layer returns a trusted subject. Do not scan XML manually by taking the first `NameID` element and treating it as the current user.

Identifying the identity also does not replace status management. If `usr_2048` has been locked, the application needs to enforce the lock policy even though the identifier data still maps successfully.

## 7. Email is not always a suitable key

In many products, the data source for issuing NameID can be configured from profile attributes. One must distinguish the data source from the declared format. [Microsoft Entra ID: customize SAML claims](https://learn.microsoft.com/en-us/entra/identity-platform/saml-claims-customization) separately describes choosing format, source attribute, and behavior when the source or transformation lacks a valid value.

A design scenario to avoid:

1. Lan has email `lan@example.org`, used by the application as the linking key.
2. Lan leaves the company; the mailbox is later assigned to Mai.
3. Mai signs in with the same address.
4. The application matches Mai to Lan's old account and exposes historical data.

This is why stability, uniqueness, and reuse policies of the identifier attribute must be clearly agreed. Declaring the email format does not solve the organization's account lifecycle.

If an integration is forced to use email, incorporate email change and reassignment risks into operational processes. Do not automatically merge two existing accounts just because their email addresses match.

## 8. Handling changes in the identity lifecycle

The following decisions are design recommendations for the illustrative system:

| Event | Recommended handling |
|---|---|
| Lan changes email, persistent NameID stays same | Update profile per authorized source; keep link to `usr_2048` |
| Application receives new NameID after IdP config change | Investigate change; use a migration plan rather than auto-creating duplicate accounts |
| IdP account deleted and recreated | Treat as potentially a new subject; require proof before restoring old link |
| Lan transfers departments | Re-evaluate permissions per policy; do not use NameID change to replace permission management |
| Enterprise migrates to another IdP | Establish verified mapping between old link, new link, and internal account |
| Lan leaves the organization | Revoke permissions and sessions per the application's offboarding process |

A migration should include an inventory of links, proof of subject source, rollback capability, approver audit log, and duplicate account checks. For administrative accounts, the re-linking process requires controls commensurate with the privileges held.

NameID must also be treated as identity data. In normal operational logs, prefer connection IDs, request IDs, and appropriate internal account IDs; limit logging verbatim assertions or NameIDs, and restrict viewing permissions and retention periods.

## 9. Isolating integration failures

For example, a user signs in successfully at the IdP but the application reports account not found. The recommended investigation approach is checking layer by layer:

| Symptom | Question to check |
|---|---|
| Only one person lacks the expected NameID | Is the source attribute missing or did a transformation fail? |
| Everyone starts getting new NameIDs | Was generator config, source data, or SP identifier changed? |
| Every sign-in creates a different account | Is the application using transient as a long-term key? |
| Some people get duplicate accounts after email change | Does the linking key depend on email and lack an address-change workflow? |
| Someone from tenant B sees tenant A's account | Does the mapping query omit tenant or IdP connection? |

Only use diagnostic messages collected within authorized scope, masking personal data when sharing. The goal is to find the discrepancy between the identifier contract and the actual received value, then fix the exact configuration or mapping layer.

## 10. Check your understanding through scenarios

**Scenario 1:** Lan changes email, but NameID and the external link do not change. Is a new application account needed?

No, in the illustrative design, the link still points to `usr_2048`. Only update profile attributes per policy; permissions are evaluated independently.

**Scenario 2:** An application uses a transient NameID as the key to store learning results. What needs to be fixed?

A stable identifier contract for accounts and a migration plan for existing links are needed. Do not solve it by extending session lifetime and treating transient as persistent.

**Scenario 3:** A new IdP sends an email matching an old administrative account. Should it auto-merge?

No. Linking must be verified through a controlled workflow proving subject ownership and logging the change. Email collision is insufficient to hand over an administrative account.

When deploying SSO, treat NameID as part of the identity linking contract: clearly define source, format, scope, stability, and change handling. The quality of that contract determines whether the application recognizes the right person across multiple sign-ins and organizational changes.
