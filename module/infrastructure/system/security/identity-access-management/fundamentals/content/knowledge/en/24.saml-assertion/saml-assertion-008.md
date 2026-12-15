# Metadata exchange

In a SAML connection, two systems must agree on configuration before users sign in: who issues messages, where to send them, which binding to use, and which key verifies signatures. **Metadata exchange** is the process of exchanging, verifying, and updating that configuration information between federation participants.

For example, a company connects its HR portal to a centralized sign-in system. The HR portal is the **Service Provider (SP)**; the sign-in system is the **Identity Provider (IdP)**. If only a sign-in URL were exchanged over chat, operations teams would still have to enter many parameters manually and could easily mix up environments. Metadata bundles the relevant information into a structured XML document for consistent software processing.

In an IAM platform, metadata management is part of the trust relationship lifecycle: establishing a partner connection, changing endpoints, rotating keys, and terminating the connection. Successfully importing metadata does not mean users have been granted permission to use every function of the application.

## 1. What does metadata describe?

Common elements include:

| Element | Meaning |
|---|---|
| `EntityDescriptor` and `entityID` | Describes a SAML entity along with its identifier |
| `IDPSSODescriptor` / `SPSSODescriptor` | Declares IdP or SP role |
| `SingleSignOnService` | Endpoint receiving sign-in requests at the IdP |
| `AssertionConsumerService` (ACS) | Endpoint receiving authentication responses at the SP |
| `Binding`, `Location`, `index` | Transport method, address, and corresponding endpoint index |
| `KeyDescriptor` | Publishes keys for signing or encryption |
| `NameIDFormat`, `RequestedAttribute` | Describes identifier formats and requested attributes |

A document can describe one entity or a collection of entities inside `EntitiesDescriptor`. These structures are defined in [OASIS SAML 2.0 Metadata](https://docs.oasis-open.org/security/saml/v2.0/saml-metadata-2.0-os.pdf).

`entityID` may look like a URL, but its primary function is an identifier. Do not infer that visiting that URL will download metadata; the metadata distribution address must be configured or determined by an agreed mechanism.

Metadata is not a user's assertion. It does not contain authentication results of the current sign-in session, passwords, or private keys. In the public key section, an X.509 certificate is one representation of a public key; the private key remains on the key-owning system.

## 2. Two-way exchange between IdP and SP

In the HR portal example, the SP team provides the portal's metadata to the IdP team; the IdP team provides the sign-in system's metadata to the SP team.

```mermaid
sequenceDiagram
    participant SP as HR Portal (SP)
    participant IDP as Centralized Sign-In (IdP)
    SP->>IDP: SP metadata via verified channel
    IDP->>IDP: Verify and accept SP configuration
    IDP->>SP: IdP metadata via verified channel
    SP->>SP: Verify and accept IdP configuration
    Note over SP,IDP: After configuration and policies are approved
    SP->>IDP: AuthnRequest in sign-in flow
    IDP->>SP: SAML Response sent to registered ACS
```

This is an illustrative sequence for a bilateral integration. File loading may be performed by administrators or by an automated metadata management service; the two applications are not required to call each other directly to exchange files.

In the HR portal's configuration, operations explicitly records the partner as the company's production IdP. In the IdP's configuration, they register the exact production SP and its ACS. Test environment metadata is handled in a separate relationship. Identical display names between two environments are not proof that they are the same partner.

## 3. Reading an SP metadata example

The self-authored example below illustrates the structure of an SP with one ACS using HTTP-POST:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<md:EntityDescriptor
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    entityID="https://hr.example.com/saml/sp"
    cacheDuration="PT6H">
  <md:SPSSODescriptor
      protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol"
      AuthnRequestsSigned="false"
      WantAssertionsSigned="true">
    <md:NameIDFormat>
      urn:oasis:names:tc:SAML:2.0:nameid-format:persistent
    </md:NameIDFormat>
    <md:AssertionConsumerService
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
        Location="https://hr.example.com/saml/acs"
        index="0"
        isDefault="true"/>
  </md:SPSSODescriptor>
</md:EntityDescriptor>
```

When reading the example, connect each field to a specific configuration decision:

- Operations teams match `entityID` against the HR portal connection record.
- They register the ACS `Location` at the IdP, rather than using the portal's homepage.
- They verify both products support the HTTP-POST binding for delivering responses.
- They agree on using persistent NameID and how to map it to internal accounts.

The example intentionally uses unsigned authentication requests and publishes no SP keys. If the IdP requires signed AuthnRequests, the SP must have a signing key, publish the corresponding public key, and configure signing appropriately. Do not merely flip `AuthnRequestsSigned` to `true` and consider the deployment complete.

The XML above lacks a metadata signature, encryption keys, or absolute expiration timestamp; this is an example for reading structure, not a complete production configuration. `WantAssertionsSigned` also does not replace the SP actually verifying signatures and enforcing authentication policies when processing messages.

## 4. Choosing a metadata distribution approach

An organization can apply different distribution methods depending on partner count and automation capability:

| Deployment approach | Usage example | Operational work required |
|---|---|---|
| Manual file exchange | HR portal connecting to an internal IdP | Store approved versions, log who imported, and give advance notice before each change |
| Fetch from pre-configured URL | SP periodically refreshing IdP metadata | Restrict fetch sources, monitor successful fetches, and validate new versions before activation |
| Receive from federation operator | Multiple universities sharing resources | Manage the distributor's trust anchor and partner selection policy from the metadata aggregate |

These are operational design options, not three mandatory modes of every SAML product. A product that only supports manual file upload will require a different update workflow than one that auto-refreshes from a URL.

In the HR portal example, the manual approach may suffice initially. As the company adds more applications, the IAM team can switch to automated updates to reduce repetitive tasks. Before switching, they must test both scenarios where the fetch source is unavailable and where an update is rejected, rather than testing only the first successful download.

## 5. Establishing trust before importing

A syntactically valid XML file is not enough to become a trusted configuration. The IAM team must define who is authorized to supply metadata for the relationship being configured and how to prove it.

For the HR portal, an approval record might state:

```text
Partner: Company production IdP
Expected entityID: https://login.example.com/saml/idp
Source: URL managed by IAM team
Business owner: HR team
Technical change approver: IAM team
Environment: production
```

The items above are an example governance record, not a SAML XML schema. The goal is to help the operator verify the received file against an approved expectation, rather than blindly accepting whatever appears in the file.

If signed metadata is used, the key verifying the publisher must be established from an independent trusted source. Do not take an arbitrary key directly from an untrusted document and use a matching signature to conclude the publisher's identity. Accepting metadata is a separate trust-establishment step, distinguished from processing keys after acceptance in [OASIS Metadata Interoperability Profile, Section 2.3](https://docs.oasis-open.org/security/saml/Post2.0/sstc-metadata-iop.html).

In operational design, distinguish three roles that may use different keys:

- The **metadata** signing key protects the distributed configuration document.
- The **SAML message** signing key verifies messages from the partner entity.
- The **HTTPS** certificate protects connections to the web service.

Therefore, replacing the HTTPS certificate on a reverse proxy is not automatically rotating the assertion signing key. Conversely, receiving new metadata with a new assertion signing key does not mean the server's HTTPS certificate has changed.

## 6. A controlled ingestion workflow

The workflow below is an implementation suggestion for the HR portal operations team:

1. **Lock down partner and environment.** Record expected entityID, IdP/SP role, distribution source, and authorized approvers.
2. **Stage the document.** Do not immediately replace the configuration serving users. Limit size, timeouts, and redirect counts if fetching over the network.
3. **Process XML with an appropriate library.** Disable DTD and external entity resolution; do not hand-write XML Signature verification. Allow only admin-approved fetch sources to avoid turning metadata import into an arbitrary internal network caller.
4. **Verify trust and appropriateness.** Verify the publisher per the chosen mechanism; match entities, roles, endpoints, validity periods, and algorithm policies. For metadata aggregates, allow only partners within the approved connection scope.
5. **Review the diff.** Highlight added/removed keys, changed ACS or SSO endpoints, and expected impact. Unplanned changes must be clarified before activation.
6. **Activate and observe.** Update configuration using the product's consistent mechanism, tag the version, and test the sign-in flow. Retain the previous configuration for rollback provided it remains valid and was not revoked due to an incident.

These network-fetch and parser controls are design measures for the ingesting system. They must be configured in the product or metadata management service, and cannot be guaranteed merely because an XML document contains desired fields.

A useful test is feeding test-IdP metadata into the production staging area. The system must detect the mismatch against the connection record or require appropriate change handling; it must not auto-create a new trust relationship just because the document parses cleanly.

## 7. Distinguishing cache and validity

`cacheDuration` guides how long before attempting to refresh a cached copy; `validUntil` sets when metadata expires. Expiring cache duration does not always mean expiring validity. Per Errata E94, expired metadata must not be used; stale-by-cache metadata may be used depending on implementation if still valid. With nested structures, a shorter limit on a parent or child element can narrow validity. See [OASIS SAML Errata 05, E76 and E94](https://docs.oasis-open.org/security/saml/v2.0/errata05/os/saml-v2.0-errata05-os.html).

Consider a self-authored operational scenario:

```text
09:00: SP receives valid metadata.
10:00: Scheduled refresh arrives; distribution server temporarily loses connectivity.
10:05: Operations team receives refresh-failure alert.
12:00: Currently held copy reaches its validUntil timestamp.
```

From 10:00, the decision to keep using the held copy depends on remaining validity and configured policy. By 12:00, the operations team must not manually extend the old file's expiration just to ride out the outage.

In the HR portal design, one can separately track time since last successful fetch and remaining time until expiration. These two metrics answer two different questions: whether synchronization is failing, and how much time remains to recover before the configuration can no longer be used. Refresh schedules should leave buffer time for retries and incident response; exact numbers are determined by the organization's availability requirements and risk tolerance.

## 8. Rotating keys without unnecessary disruption

Key rotation must account for SPs not receiving new metadata simultaneously. In the Metadata Interoperability Profile, a publisher can pre-announce a signing key to be used in the future; the old key is removed after an appropriate transition period. A compromised key must be removed immediately, not treated like routine key rotation. See [OASIS Metadata Interoperability Profile, Section 2.5](https://docs.oasis-open.org/security/saml/Post2.0/sstc-metadata-iop.html).

Suppose the company's IdP currently signs with key A and wants to move to B. A self-authored rollout plan might include:

1. Generate B in managed key storage; keep the private key at the IdP.
2. Publish metadata containing both A and B with appropriate usage indicators.
3. Confirm every SP has received the configuration with B, including manually updated SPs and all cluster nodes.
4. Switch the IdP to sign with B and test sign-in across representative applications.
5. After satisfying agreed transition conditions, publish a version removing A and verify the update.

This is a plan for a **signing key**. When rotating an SP's encryption key, one must also verify that the SP can decrypt messages sent to both the old and new keys during the transition phase. Do not assume XML ordering of `KeyDescriptor` elements causes all products to pick the new key the same way.

If A is compromised, the incident response team must coordinate removing trust in A across relying parties and address the blast radius. Do not keep A merely to avoid sign-in failures. Rotating a metadata signing key also requires its own plan because it changes the trust anchor used to verify subsequent updates.

## 9. Metadata does not replace other IAM policies

In the HR portal example, importing IdP metadata is only one part of integration. The application team still needs to decide which accounts can enter the portal, which attributes are mapped, and which permissions are granted.

For example, metadata requesting a department attribute does not mean the IdP will always supply it or that the value is automatically sufficient to grant payroll approval rights. Both sides must agree on an attribute contract; the application must enforce approved authorization rules and handle missing or invalid values.

Similarly, new metadata does not automatically sign out all existing application sessions. When terminating a partner connection, the operational plan must address federation config, issuing new sign-ins, related accounts, and active sessions according to system policy.

## 10. Identifying incidents from configuration evidence

| Symptom at HR portal | Initial investigation direction |
|---|---|
| Sign-in breaks after IdP rotates key | Compare metadata versions and actual key sets on each SP node |
| Responses sent to old address | Check ACS registered at IdP and whether new SP metadata was imported |
| Only some sign-in attempts fail | Compare configuration across nodes instead of checking only one machine |
| Refreshes repeatedly fail yet sign-in still works | Check fetch source, held copy, validity deadline, and cache-use policy |
| Metadata downloads but is not activated | Check source verification errors, signature, entityID, expiration, and unplanned diffs |

The rows above are investigative hypotheses, not root-cause conclusions. A useful incident report should record environment, entityID, timestamp, configuration version, and error messages stripped of sensitive data. Avoid placing assertions containing personal data or secret key material into routine support logs.

A well-operated federation relationship must be able to answer: which metadata version is currently active, who approved it, why that source is trusted, when it must be updated, and how to revoke the relationship when no longer permitted. That lifecycle management is what turns metadata exchange into ongoing IAM work, rather than a one-time XML upload left forgotten.
