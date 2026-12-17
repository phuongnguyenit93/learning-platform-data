# Public Subject and Pairwise Subject

In OpenID Connect (OIDC), the **`sub` (subject)** claim is the end-user identifier issued by the OpenID Provider (OP). The Relying Party (RP) uses this identifier to recognize the authenticated subject. OIDC defines two subject identifier types: **public** and **pairwise**. A public subject keeps the same `sub` value for a user across clients of the same issuer; a pairwise subject generates different values per client group (sector), helping prevent unrelated applications from linking the same person's activity using `sub` alone.

Choosing the subject type directly affects privacy, account-linking capabilities, and integration design. Public subjects are convenient when multiple applications need to recognize the same person via a shared identifier. Pairwise subjects reduce the ability to correlate identities across independent applications, but require the system to have clear account-linking and sector-change management strategies.

This topic falls under general OAuth 2.0/OIDC identity and access security. The concepts apply to web servers, SPAs, native apps, APIs, and services, independent of Java, Spring, or any specific framework. OAuth 2.0 provides the authorization mechanism, while OIDC adds user authentication information and subject identifiers.

## 1. What Is Subject (`sub`) in OIDC?

`sub` is the subject-identifying claim in an ID token. In a standard OIDC login flow, the subject is the End-User authenticated by the OP. The `sub` value is assigned by the OP and used by the RP as an opaque identifier: the RP can store, compare, and link it to an internal account, but should not attempt to decode or infer personal information from the string.

Example verified ID token payload:

```json
{
  "iss": "https://identity.example.com",
  "sub": "00u8f31a2b9c",
  "aud": "employee-portal",
  "iat": 1796396400,
  "exp": 1796400000
}
```

In this example, `iss` identifies the OP that issued the token, and `sub` identifies the subject within the OP's identifier domain. The RP should use the `(iss, sub)` pair as the external identifier key. Using `sub` alone while ignoring the issuer can cause two accounts from two different OPs to be mistakenly merged if they happen to share the same subject string.

According to OIDC, `sub` is a case-sensitive string that is unique within the issuer scope and must never be reused for another user. The RP must treat this value as opaque and must not normalize case, trim characters, or interpret it as an email/username.

### 1.1. `sub` Is Not an Email or Display Name

Other claims can describe the user, such as `email`, `name`, `preferred_username`, or `phone_number`. These values can change, may not be unique, or may be unverified. They are suitable for display or contact according to policy, but are not OIDC identifier keys replacing `(iss, sub)`.

For example, a user changes their email or is reassigned a username by the organization. The OIDC account can still keep the same `sub`. Conversely, the same email may appear at two issuers or be reused according to an organization's policy. If an RP automatically merges accounts solely by email, an attacker can exploit differences in email verification processes or account lifecycles to hijack the link.

### 1.2. `sub` in ID Token and UserInfo

An RP can retrieve additional user claims from the UserInfo endpoint using an access token. When calling UserInfo, the RP must verify that `sub` in the response matches `sub` in the verified ID token exactly. If the two values differ, the RP must reject the UserInfo response because the data may belong to another subject.

This rule is especially important when an OP supports multiple subject types or multiple clients. The RP must not merge UserInfo data into the currently signed-in account solely because the email or display name matches.

## 2. Public Subject Identifier

With the **public** type, the OP issues the same `sub` value for an End-User to every client of the issuer that uses public subjects. Therefore, different RPs can recognize that two logins belong to the same person by comparing the subject, if they are able to exchange data.

Example of the same person signing in to two applications (or three):

| Application | Issuer | Subject received |
| --- | --- | --- |
| HR Portal | `https://identity.example.com` | `user-48291` |
| Training Portal | `https://identity.example.com` | `user-48291` |
| Service Portal | `https://identity.example.com` | `user-48291` |

The RPs can cross-reference the same `sub` to recognize a shared subject within that issuer's domain. This is useful when multiple applications belonging to the same organization need to link accounts or apply unified policies.

### 2.1. Benefits of Public Subject

- **Simpler account linking:** applications in the same ecosystem can recognize a subject using the same `(iss, sub)` pair.
- **Supports multi-application experiences:** the system can link profiles or permissions under a shared identifier after applying appropriate processes and policies.
- **Simplifies internal integration:** an organization can use one stable identifier to reconcile accounts across RPs in the same trust domain.
- **Supports centralized governance:** reconciling identities across applications can be more convenient when there is a valid business need.

### 2.2. Privacy Risks

Public subjects create a shared identifier across applications of the same issuer. If two RPs share data, or a single party collects data from multiple RPs, they can link a user's activity without relying on email. This increases the potential for behavioral profiling and cross-application tracking.

A public subject does not mean the identifier is shared across all OPs on the Internet. Its scope remains within the issuing issuer. However, in an ecosystem with many applications, cross-RP linkability remains a risk to consider.

Choose public subject when there is a clear business requirement for a shared identifier, the RPs belong to the same administrative/trust domain, and the organization has a legal basis, stated purpose, and appropriate data governance controls. Do not choose it merely because implementation is simpler.

## 3. Pairwise Subject Identifier

With the **pairwise** type, the OP issues a different `sub` value for the same user across different **sectors**. A sector is a group of clients defined by the OP according to OIDC configuration. The goal is to prevent unrelated RPs from easily linking the same user by comparing `sub`.

Example of a user signing in to three applications:

| Application | Sector | Subject received |
| --- | --- | --- |
| HR Portal | `corp.example.com` | `pairwise-A91` |
| Training Portal | `corp.example.com` | `pairwise-A91` |
| Partner Store | `partner-shop.example.net` | `pairwise-K72` |

The first two applications belong to the same sector and thus can receive the same pairwise subject. The partner application belongs to a different sector and receives a different value, even though the signed-in person and the issuer are the same.

### 3.1. Benefits of Pairwise Subject

- **Reduces cross-linking:** two RPs in different sectors cannot rely on `sub` alone to conclude that two accounts belong to the same person.
- **Reduces profiling capability:** a party collecting subjects from multiple applications has difficulty merging them into a single identity without additional data.
- **Limits identifier-sharing scope:** each sector receives its own stable pseudonym instead of a shared identifier across all clients.
- **Supports data minimization:** an RP only receives the identifier needed within the scope of its own integration.

Pairwise subjects are a privacy protection measure at the identifier layer. They do not make users completely anonymous and do not prevent all forms of tracking. An RP can still identify or link users through email, phone number, IP address, cookies, business data, or user-provided information.

### 3.2. Why Can the Same Sector Share a Subject?

Pairwise subjects are generated per sector, not necessarily per individual `client_id`. This allows an organization with multiple applications in the same administrative domain to receive the same user identifier, while applications in other sectors receive different values.

For example, the HR portal and training portal may need to link accounts to provide a unified internal experience. If both clients are configured in the same sector, the OP can issue the same pairwise `sub` for the user at both applications. An external partner application should belong to a different sector to prevent unintended identity linking.

## 4. How Is the Sector Identifier Determined?

To generate a pairwise subject, the OP needs to determine the client's sector. Under OIDC, if a client does not use `sector_identifier_uri`, the sector identifier is typically derived from the host of the registered `redirect_uri`. Therefore, two clients with redirect URIs on the same host may belong to the same sector according to OP rules.

If a client has multiple redirect URIs on different hosts, or multiple clients need to share one sector despite callbacks on different hosts, the client can register a **`sector_identifier_uri`**. This is an HTTPS URL pointing to a JSON document containing the list of `redirect_uri` values registered for the client group. The OP uses the host of `sector_identifier_uri` as the sector identifier when applying this mechanism.

Example contents of a sector identifier document:

```json
[
  "https://hr.example.com/oidc/callback",
  "https://learning.example.com/oidc/callback"
]
```

The example above shows two callbacks on different hosts listed in the same sector document. When the OP's registration and verification conditions are met, the related clients can be grouped into the same sector to receive a consistent pairwise subject.

### 4.1. Operational Requirements for `sector_identifier_uri`

- The URL must use HTTPS and be reachable by the OP to fetch the JSON document.
- The document must be valid JSON containing an array of redirect URIs corresponding to the client configurations.
- The listed redirect URIs must match those registered by the clients according to the OP's rules.
- The domain owner must control the document's content and access permissions; never let untrusted parties edit the list.
- Do not arbitrarily change the host or document contents after subjects have been issued to users.
- When changes are necessary, assess the impact on sectors and account-linking workflows before deployment.

The domain name in `sector_identifier_uri` is significant for sector determination. Changing the URL or how redirect URIs are grouped can cause the OP to compute a different sector and consequently issue a different `sub` for the same user. Therefore, this is part of long-term identity configuration, not just a utility URL.

### 4.2. Conceptual Client Configuration Example

```json
{
  "client_id": "employee-learning-portal",
  "redirect_uris": [
    "https://hr.example.com/oidc/callback",
    "https://learning.example.com/oidc/callback"
  ],
  "subject_type": "pairwise",
  "sector_identifier_uri": "https://login.example.com/oidc/sector/employee-apps.json"
}
```

This is a conceptual OIDC registration metadata example. Support for `subject_type`, how sectors are configured, and `sector_identifier_uri` validation rules depend on the OP. Consult the provider's documentation and OIDC Dynamic Client Registration before implementation.

## 5. Comparing Public and Pairwise Subjects

| Criterion | Public subject | Pairwise subject |
| --- | --- | --- |
| `sub` value | Same value for a user across clients using the issuer's public subjects. | Different values across sectors. |
| RP linkability | Easy to link across applications of the same issuer if they share data. | Limits linking across sectors using `sub` alone. |
| Linking within the same organization | Convenient if a shared identifier is needed. | Can preserve linking within a group of applications in the same sector. |
| Privacy | Lower against cross-application correlation risks. | Better at the subject identifier layer. |
| Configuration governance | Less dependent on sector configuration. | Requires designing and maintaining sectors/`sector_identifier_uri`. |
| Impact of configuration changes | Typically does not change solely because a redirect host changes, depending on OP policy. | Changing sector can change `sub` and affect account links. |
| Suitable use cases | Ecosystems of RPs in the same trust domain with a clear need for a shared identifier. | Independent applications, partners, or integrations needing to limit cross-linking. |

No single subject type fits all systems. The decision should be based on integration goals, governance model, privacy requirements, and account-lifecycle handling capabilities.

## 6. Choosing Subject Type When Registering a Client

An OIDC client can declare `subject_type` as `public` or `pairwise` if the OP supports it. Some OPs have their own default policies or allow only one subject type for a group of clients. The RP should verify the actual configuration rather than assuming it can choose freely in every case.

### 6.1. When Should You Choose Public?

A public subject may be suitable when:

- Multiple RPs belong to the same organization and need to share an account identifier.
- The applications share a common purpose, the same administrative domain, and clear data-governance processes.
- The system has a requirement for cross-application account linking based on a stable identifier.
- Users are appropriately informed about the linking purpose and data sharing between applications.

Even within an internal organization, limit which parties receive and use the shared identifier. A public subject is not a reason for every application to freely share personal data.

### 6.2. When Should You Choose Pairwise?

A pairwise subject is generally suitable when:

- RPs belong to different organizations or administrative domains.
- An application does not need to know whether the user has an account at another RP.
- The organization wants to reduce cross-tracking or profile merging across services.
- A partner service only needs a stable identifier within the scope of its own integration.
- Privacy requirements or data policies recommend minimizing shared identifiers.

Pairwise can also be used for applications within the same organization if the organization wants to restrict linking to specific service groups. For example, an internal healthcare app and a benefits portal can be placed in separate sectors even though both use the same OP.

## 7. Impact on Account Linking and User Lifecycle

Pairwise subjects reduce the ability to automatically merge accounts across sectors. If a user accesses two applications in two different sectors, the RPs will receive two different `sub` values. This is an intentional privacy design, not a synchronization bug.

If business requirements call for linking two accounts, there must be a separate authenticated and controlled flow. Do not infer that two subjects belong to the same person solely because their names, emails, or display attributes match.

### 7.1. Secure Account Linking

A linking flow may include:

1. The user signs in to their active account at RP A.
2. The user explicitly chooses to link an identity from OP or RP B.
3. The RP requires re-authentication or executes a new OIDC transaction for identity B, with appropriate state, nonce, and PKCE.
4. The RP fully verifies B's ID token, including issuer, audience, signature, expiration, and nonce.
5. The RP clearly displays which account will be linked and asks for user confirmation.
6. The system stores the mapping between the two identifiers `(iss_A, sub_A)` and `(iss_B, sub_B)` after checking policy, ownership, and CSRF protection.
7. The system logs the link event, timestamp, and authentication source, and supports an unlinking workflow.

Account linking is a sensitive operation because it can grant access to data across two identities. It requires sufficiently strong authentication, protection against login CSRF/account swapping, and preventing users from overwriting existing links without a controlled process.

### 7.2. When a Sector Changes

If a client switches from public to pairwise, changes `sector_identifier_uri`, changes the redirect URI host, or changes sector grouping, the pairwise `sub` value may change. The RP may see a new subject and treat it as a new user.

Before changing sector configuration:

- Identify affected clients and users.
- Assess whether the OP preserves old subjects, supports migration, or provides a linking mechanism.
- Plan to map old subjects to new subjects through a reliable authentication flow.
- Avoid automatic merging based solely on email or username.
- Notify dependent RPs and test in a staging environment.
- Monitor rates of logins creating new subjects, account-lookup failures, and unusual link events.

Do not change a sector identifier just to reorganize domains or clean up configuration without evaluating identity impact.

## 8. Pairwise Subject Does Not Mean Anonymity

Pairwise subjects reduce account linkability via a shared `sub` value, but they do not hide every trace. An RP can still identify a user via:

- Email or phone number provided in claims.
- Name, address, employee ID, or other profile attributes.
- Cookies, IP address, device fingerprint, or browser data.
- Payment information, shipping address, or business data.
- Login events and behavior shared through third parties.

Therefore, pairwise subjects should be combined with claim minimization, appropriate scopes, retention limits, data-sharing controls, and consent policies. If an RP does not need email or phone number, do not request those scopes just for convenient user correlation.

The OP must also protect the internal mapping between users and pairwise subjects. If the mapping database is leaked, an attacker can link pseudonyms across multiple sectors to the same person. Mapping keys and data must have restricted access, monitoring, and protection as sensitive identifying data.

## 9. Practical Example: Enterprise Service Ecosystem

An organization has three applications: an HR portal, a learning portal, and a partner-operated procurement service. All three share the organization's OP.

**Public subject approach:** all three applications receive the same `sub` for a person. This makes account linking easy, but also allows parties with shared data to recognize the same user across services.

**Pairwise approach:** the HR portal and learning portal can share an internal sector and thus receive the same pairwise `sub`. The partner procurement service belongs to a different sector and receives a different subject. As a result, the partner cannot easily link the user to their HR portal account using `sub` alone.

| Application | Sector | Subject | Purpose |
| --- | --- | --- | --- |
| HR Portal | `internal.example.com` | `p-hr-74A` | Identify the user within the internal application group. |
| Learning Portal | `internal.example.com` | `p-hr-74A` | Link accounts with the HR portal within the permitted scope. |
| Partner Procurement | `procurement.partner.net` | `p-vendor-92K` | Use a separate pseudonym for the partner integration. |

If the learning portal needs to access HR data, the API must still verify scopes and business permissions. Sharing a pairwise `sub` does not automatically grant data access. Similarly, having a different subject at the procurement portal does not prevent the organization from linking the two accounts through an authenticated flow with a valid purpose.

## 10. Common Pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Using `sub` alone as a global key without `iss` | Subjects from two different issuers may be mistakenly merged. | Use the `(iss, sub)` pair as the external identifier. |
| Treating `sub` as an email or username | Accounts can lose their link when email/username changes. | Treat `sub` as opaque and stable per issuer. |
| Assuming pairwise creates a unique `sub` per individual client | Clients in the same sector may receive the same pairwise subject; linking design may be misunderstood. | Understand and configure sectors properly per OIDC. |
| Choosing public just because it is easier to implement | Increases cross-linking and user profiling capability. | Evaluate purpose, trust domain, and privacy requirements. |
| Choosing pairwise without managing sectors | Redirect host or sector changes can alter subjects. | Govern `sector_identifier_uri` and test migrations. |
| Auto-merging pairwise accounts by email | Can mis-link accounts or introduce account takeover vulnerabilities. | Use an authenticated account-linking flow with explicit confirmation. |
| Treating pairwise as full anonymity | Other claims or behavioral data can still identify the user. | Minimize claims and control data sharing. |
| Skipping UserInfo `sub` check | UserInfo data could belong to a different subject. | Enforce matching `sub` against the verified ID token. |
| Changing sector without a plan | RPs may create new accounts or lose links to old accounts. | Plan migration and safe subject mapping. |

## 11. Design and Operations Checklist

**Choosing the subject type**

- [ ] Identify which RPs need a shared identifier and which need separation for privacy.
- [ ] Choose `public` or `pairwise` based on purpose, not convenience alone.
- [ ] Confirm the OP supports the intended subject type and understand its default policy.
- [ ] Use `(iss, sub)` as the external OIDC identifier key.
- [ ] Do not use email, username, or display name as a substitute key for `sub`.

**Sectors and configuration**

- [ ] Determine each client's sector by redirect URI or `sector_identifier_uri`.
- [ ] If using `sector_identifier_uri`, ensure the JSON document over HTTPS contains the exact registered redirect URIs.
- [ ] Ensure the domain and contents of the sector document are controlled, monitored, and changed with a plan.
- [ ] Test that clients in the same sector receive consistent subjects and clients in different sectors receive different subjects.
- [ ] Assess impact before changing redirect hosts, sectors, or subject types.

**Linking and data protection**

- [ ] Never automatically merge accounts across sectors by email or display attributes.
- [ ] Ensure the account-linking flow includes authentication, state/nonce, user confirmation, and an audit trail.
- [ ] Ensure the RP verifies UserInfo `sub` matches the verified ID token.
- [ ] Request only necessary claims/scopes; avoid collecting attributes usable for cross-linking without purpose.
- [ ] Protect subject mapping tables and identifying data under the principle of least privilege.
- [ ] Have a procedure to handle subject changes caused by migrations or sector updates.

Public subject and pairwise subject are two ways an OP represents the same subject with different linkability scopes. Public subjects support shared recognition across an issuer's clients; pairwise subjects create stable pseudonyms per sector to limit linking across application groups. Choose based on privacy and business requirements, manage sectors as part of the identity lifecycle, and always treat `(iss, sub)` as an opaque identifier rather than inferring identity from profile fields.
