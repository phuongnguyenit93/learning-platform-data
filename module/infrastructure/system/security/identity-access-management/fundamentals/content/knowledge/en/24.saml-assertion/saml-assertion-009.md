# Assertion signature — digital signature of a SAML assertion

In SAML SSO, the Service Provider (SP) receives an assertion issued by the Identity Provider (IdP) to identify the user. The assertion typically passes through the browser before reaching the SP. Therefore, the SP cannot trust a message simply because it has valid XML structure or an `Issuer` field bearing a familiar IdP name.

An **assertion signature** is a digital signature attached to the assertion. The IdP signs with its private key; the SP verifies with a public key trusted for that IdP. Verification must answer both questions: has the protected content been altered, and does the signing key truly belong to the partner authorized to authenticate users for this application?

After this lesson, learners should be able to distinguish an assertion signature from a response signature, read the main components of XML Signature, and explain why a valid signature alone is insufficient to create a sign-in session.

## 1. What problem do signatures solve in IAM?

Suppose the `HR Portal` uses enterprise SSO. The IdP sends an assertion indicating the user has employee ID `EMP-1042`, department `Finance`, and group `payroll-reader`.

If the application takes the attributes sent by the browser verbatim and grants permissions, a user could try changing the employee ID or switching the group to `payroll-admin`. A signature allows the SP to detect modifications in the signed data, rather than trusting claims coming from the browser.

However, the following security properties must be separated:

| Mechanism | Primary question addressed | Limitation to remember |
|---|---|---|
| Assertion signature | Was the assertion signed with an accepted key and is it still intact? | Does not conceal assertion content |
| Assertion encryption | Who can read the assertion content? | Does not replace verifying the issuer |
| HTTPS | Is the transport channel between two endpoints protected? | Does not authenticate SAML content that traversed the browser |
| SAML condition checks | Is this assertion usable for the current SP, timestamp, and request? | Must accompany signature and trust source checks |
| SP authorization policy | What is the user allowed to do in the application? | Do not infer all permissions merely from successful sign-in |

In the example above, a validly signed assertion can provide inputs for RBAC or ABAC. The SP must still decide which groups map to which permissions, apply the principle of least privilege, and check account status per its policy.

## 2. How does XML Signature protect an assertion?

SAML uses XML Signature. Two distinct cryptographic tasks must be distinguished: verifying the digest of the referenced data and verifying the signature over `SignedInfo`. If either fails, the signature cannot be considered valid. These are the two parts of core validation in [W3C XML Signature, Section 3.2](https://www.w3.org/TR/xmldsig-core1/#sec-CoreValidation).

Common components:

| Component | Role |
|---|---|
| `Assertion/@ID` | Identifies the assertion within the document |
| `ds:Reference/@URI` | Points to the protected target, typically `#` plus the assertion ID |
| `ds:Transforms` | Specifies transforms applied before computing the digest |
| `ds:DigestMethod` and `ds:DigestValue` | Hash algorithm and hash result of the data after transforms |
| `ds:CanonicalizationMethod` | Specifies canonicalization of `SignedInfo` before signing/verifying |
| `ds:SignatureMethod` | Signature algorithm |
| `ds:SignatureValue` | Digital signature value |
| `ds:KeyInfo` | Supporting information to identify the key; does not establish trust on its own |

The signature generation flow can be visualized as:

```text
Assertion with ID
    -> apply transforms for Reference
    -> compute digest
    -> place Reference and digest into SignedInfo
    -> canonicalize SignedInfo
    -> sign with IdP's private key
```

The SP re-verifies these relationships using a verification library. A digest alone does not prove who issued the data: anyone modifying the XML can also compute a new digest. The signature protecting `SignedInfo`, which contains the digest and reference, is what binds that information to the signing key.

Canonicalization (C14N) normalizes XML according to the chosen XML algorithm. It should not be misunderstood as "deleting all whitespace". Manually pretty-printing, altering namespaces, or converting XML to another object model and re-serializing before verification can alter the data being checked.

## 3. Reading a signed assertion

The following example is abbreviated illustrative XML. The `DEMO_...` strings are not real Base64 digests/signatures; timestamps are fixed example data. Do not use this message as a sign-in token or as a production configuration template.

```xml
<saml:Assertion
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    ID="_assertion_demo_1042"
    Version="2.0"
    IssueInstant="2030-04-08T08:00:00Z">
  <saml:Issuer>https://idp.example.com/entity</saml:Issuer>

  <ds:Signature>
    <ds:SignedInfo>
      <ds:CanonicalizationMethod
          Algorithm="http://www.w3.org/2001/10/xml-exc-c14n#"/>
      <ds:SignatureMethod
          Algorithm="http://www.w3.org/2001/04/xmldsig-more#rsa-sha256"/>
      <ds:Reference URI="#_assertion_demo_1042">
        <ds:Transforms>
          <ds:Transform
              Algorithm="http://www.w3.org/2000/09/xmldsig#enveloped-signature"/>
          <ds:Transform
              Algorithm="http://www.w3.org/2001/10/xml-exc-c14n#"/>
        </ds:Transforms>
        <ds:DigestMethod
            Algorithm="http://www.w3.org/2001/04/xmlenc#sha256"/>
        <ds:DigestValue>DEMO_DIGEST</ds:DigestValue>
      </ds:Reference>
    </ds:SignedInfo>
    <ds:SignatureValue>DEMO_SIGNATURE</ds:SignatureValue>
  </ds:Signature>

  <saml:Subject>
    <saml:NameID>EMP-1042</saml:NameID>
    <saml:SubjectConfirmation
        Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
      <saml:SubjectConfirmationData
          Recipient="https://hr.example.com/saml/acs"
          InResponseTo="_request_demo_17"
          NotOnOrAfter="2030-04-08T08:05:00Z"/>
    </saml:SubjectConfirmation>
  </saml:Subject>

  <saml:Conditions
      NotBefore="2030-04-08T07:59:30Z"
      NotOnOrAfter="2030-04-08T08:05:00Z">
    <saml:AudienceRestriction>
      <saml:Audience>https://hr.example.com/entity</saml:Audience>
    </saml:AudienceRestriction>
  </saml:Conditions>

  <saml:AttributeStatement>
    <saml:Attribute Name="employeeGroup">
      <saml:AttributeValue>payroll-reader</saml:AttributeValue>
    </saml:Attribute>
  </saml:AttributeStatement>
</saml:Assertion>
```

The first pair to read is `ID="_assertion_demo_1042"` and `Reference URI="#_assertion_demo_1042"`. The SP must confirm the reference points uniquely to the exact assertion being processed.

This is the **enveloped signature** form: the signature sits inside the signed element. The `enveloped-signature` transform removes the signature element itself from the digest input data, avoiding the signature needing to contain a digest of itself. SAML signature constraints are specified in [SAML Core 2.0, Section 5](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

If `employeeGroup` is changed in this assertion, a proper verifier must detect that the digest no longer matches. If the message appends another assertion outside the signed target, the SP must not implicitly treat that added assertion as trustworthy.

## 4. Assertion signature and response signature have different scopes

`samlp:Response` is the protocol message that can contain assertions; the signature on the response and the signature on the assertion do not share the same referenced target.

| Signature location | Scope when reference and transforms are right | What SP must distinguish |
|---|---|---|
| Assertion signed | The referenced assertion | Does not protect attributes on the outer response |
| Response signed | The referenced response, including covered child content | Cannot conclude validity just by seeing a `Signature` element |
| Both signed | Both objects checked per individual signature | Each signature must be processed per profile requirements and policy |
| Unsigned | No XML signature protection at these two levels | Does not satisfy the example's policy requiring a signed assertion |

Do not apply a blanket rule "having any single signature is enough" across all integrations. Specifically for Web Browser SSO using HTTP-POST to deliver the response, SAML Profiles 2.0 Section 4.1.4.5 requires the contained assertions to be signed. Section 4.1.4.3 also requires verifying signatures that are present. Profile requirements must be distinguished from a specific product's compatibility modes. [Source: OASIS SAML Profiles 2.0](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

For example, even when the assertion is signed, the `Destination` field on the outer response is not covered by the assertion's signature. The SP must still verify the enclosing message per profile and integration policy, as well as verify constraints inside the assertion.

## 5. Verification keys come from a trust relationship

A signature can be completely mathematically valid yet created by an attacker using their own private key. If the SP takes any certificate attached in `KeyInfo` and treats it as the trust source, the sender has chosen both the message and the key used to verify themselves.

In this lesson's model, an administrator pre-configures the trust relationship between the HR Portal and the corporate IdP. Verification keys are loaded from approved configuration or metadata authenticated by an independent trust mechanism. `KeyInfo`, if used to select a key, may only select from the already permitted key set.

SAML metadata has `KeyDescriptor` describing an entity's keys; the `use` attribute can indicate `signing` or `encryption` purpose. Metadata must be authenticated before keys inside it are used as trust anchors. [Source: OASIS SAML Metadata 2.0, Sections 2.4.1.1 and 4](https://docs.oasis-open.org/security/saml/v2.0/saml-metadata-2.0-os.pdf).

Three operational cases to recognize:

- **Multiple tenants:** a key accepted for tenant A does not automatically become a valid key for tenant B.
- **Multiple key purposes:** the IdP's HTTPS certificate is not automatically the IdP's SAML signing certificate.
- **Unverified information:** `Issuer` read from XML can aid looking up partner config, but is only an untrusted hint until verification succeeds with that config.

`saml:Issuer` is the assertion issuer's identifier, distinct from an X.509 certificate's issuer field which describes the certificate authority. A certificate bearing a familiar organization name also does not automatically grant authority to issue identities for every application.

## 6. Avoiding XML Signature Wrapping: use the exact verified object

**XML Signature Wrapping (XSW)** exploits a discrepancy between the object the verifier checks and the object the application reads data from. An attacker can preserve a signed assertion intact while arranging additional XML so the application reads a different assertion.

The conceptual example below illustrates a flawed processing flow, not a valid SAML payload:

```text
Incoming document
├── Assertion A: normal user data, valid signature
└── Assertion B: forged data, unsigned

Verification code: finds signature for A -> returns true
Sign-in code: reads NameID/role from B -> grants wrong session or permissions
```

The problem is not that the signing algorithm was broken. The problem is that the `true` return value is not bound to the object the application subsequently uses.

SP design must reject duplicate IDs or ambiguous references, control XML structure, and only read identity/attributes from the verified assertion. Do not search arbitrarily for `NameID` or `Attribute` across the entire XML tree after checking a different signature. OWASP describes this class of flaws and requires schema validation with a trusted schema, key verification, and proper XML handling in [SAML Security Cheat Sheet, Validate Signatures](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html#validate-signatures).

An illustrative policy for HR Portal is accepting strictly one assertion used for sign-in. If an integration requires multiple assertions, it must separately define how to select and verify each consumed assertion; never arbitrarily take the first or last element.

## 7. From input XML to sign-in session

The flow below is an illustrative design for HR Portal using SP-initiated SSO and requiring a signed assertion. Functions are pseudocode, not a Java API or configuration of a specific framework.

```text
handleSamlPost(encodedResponse, loginContext):
    partner = configuredPartnerFor(loginContext)

    document = boundedSecureParse(encodedResponse)
    requireExpectedSamlStructure(document)
    requireUniqueIds(document)

    assertion = requireSingleLoginAssertion(document)
    requireSignatureOn(assertion)

    verifiedAssertion = verifyAndBindAssertion(
        assertion,
        trustedSigningKeys = partner.approvedSigningKeys,
        allowedAlgorithms = partner.algorithmPolicy,
        allowedReferences = sameAssertionOnly
    )

    verifyOtherRequiredOrPresentSignatures(document, partner)
    validateResponseForCurrentFlow(document, loginContext, partner)
    validateAssertionForCurrentFlow(verifiedAssertion, loginContext, partner)

    requireAllowedSubjectAndAttributes(verifiedAssertion, partner)
    atomicallyRejectReplayAndRecordUse(
        issuer = verifiedAssertion.issuer,
        assertionId = verifiedAssertion.id,
        retention = acceptedAssertionLifetimeIncludingClockTolerance
    )

    principal = mapVerifiedIdentity(verifiedAssertion, partner)
    return createApplicationSession(principal)
```

Verification functions must control references and transforms, and never fetch data or keys from URLs supplied by the message. The parser must limit resources, disable DTDs/external entities, and not load arbitrary schemas. When using schema validation, avoid mechanisms that mutate the XML tree being verified. [W3C XML Signature Best Practices](https://www.w3.org/TR/xmldsig-bestpractices/) analyzes these risks around references, transforms, and DOM mutation.

After the signature is valid, the SP still must match:

- **Issuer:** exact permitted IdP for the current application and tenant.
- **AudienceRestriction:** permits the current SP to use the assertion.
- **Recipient/Destination:** matches the ACS endpoint and message of the flow being processed.
- **Timing:** validity conditions and bearer confirmation deadline are both accepted; clock skew must be finite and explicitly configured.
- **InResponseTo:** corresponds to the pending sign-in request in SP-initiated SSO.
- **Replay:** the assertion has not been used within the acceptance window.
- **Authentication context and identity:** satisfies required authentication level, has valid user mapping, and attributes match the integration contract.

For IdP-initiated SSO, there is no corresponding relationship with a pending AuthnRequest. If a product supports that flow, it must be enabled by explicit policy; do not "fix" `InResponseTo` errors in SP-initiated SSO by disabling correlation checks system-wide.

The replay cache must be shared or kept consistent across SP instances. Checking and then writing as two separate operations can allow two concurrent requests to pass together. Cache keys should bind assertion ID with issuer, and retention time must cover the actual window during which the SP still accepts the assertion, including clock skew.

## 8. Algorithm policy and key lifecycle

The SP needs an allowlist of accepted algorithms, covering signature, digest, canonicalization, and transform algorithms. Do not accept every algorithm just because the library can process it. The lesson's XML example uses RSA-SHA256 with SHA-256; actual choices must align with cryptographic policy and both parties' capabilities.

The following operational steps are an example policy for HR Portal:

1. Record approved signing keys per partner, the approver, and effective date.
2. During planned key rotation, add the new key to the trust set before the IdP starts signing with the new key.
3. Test sign-in across all SP instances during the overlap period accepting both old and new keys.
4. Stop accepting the old key after the designated transition window expires, accounting for assertion lifetime and config propagation delay.
5. If key compromise is suspected, use an incident process to revoke trust; do not continue a normal overlap period just to keep sign-in working.

Certificate lifecycle, metadata validity, and assertion lifetime are different clocks. Do not infer "the certificate is unexpired so the assertion is still usable" or "the assertion expired so the signing key must change". When an incident affects identity, previously created application sessions must also be evaluated; rotating keys does not automatically sign out all sessions.

## 9. Verification and diagnostic scenarios

The following table lists learning scenarios for the HR Portal policy described, not a test report executed against a specific product.

| Scenario | Expected outcome | Reason |
|---|---|---|
| Assertion signed with approved IdP key, all conditions valid | May proceed to identity mapping | Passed message checks; does not yet mean having all permissions |
| `employeeGroup` altered after signing | Reject | Referenced data no longer matches digest |
| Self-signed with sender's key and certificate attached | Reject | Key does not belong to trust relationship |
| Assertion signature stripped while keeping a response signature | Reject per example policy | No longer satisfies signed-assertion requirement |
| Valid signature but audience is another application | Reject | Assertion is not intended for HR Portal |
| Valid signature but assertion expired | Reject | Signature does not extend usage conditions |
| Resending an already-used assertion | Reject | Replay detected |
| Adding forged assertion to trick attribute reader | Reject | Fails structural and verified-object binding |
| Approved new key during transition period | Accept if all other checks pass | Trust set permits the new key |
| Unable to load trusted key configuration | Do not create new session from unverified message | No basis to authenticate issuer |

When sign-in fails, distinguish `UNTRUSTED_SIGNING_KEY`, `SIGNATURE_INVALID`, `SIGNED_OBJECT_MISMATCH`, `ASSERTION_EXPIRED`, `AUDIENCE_MISMATCH`, and `REPLAY_DETECTED`. These codes are application-defined examples; actual messages vary by product.

Logs should record correlation ID, partner, appropriate key identifier/thumbprint, and error category. Avoid logging raw assertions, personal attributes, or sensitive sign-in data. Signature errors appearing after key rotation should be checked against the key set deployed on each instance, rather than disabling verification for temporary recovery.

## 10. Check your understanding

**If the signature is valid but `Audience` is wrong, can sign-in proceed?** No. Cryptographic integrity and usage conditions are two separate checks.

**Why not trust a certificate in `KeyInfo` immediately?** Because it is data accompanying the message supplied by the sender. It must be matched against an established trust relationship.

**Why can XSW still happen when a library reports a valid signature?** Because the application may extract identity from a different object than the one the library verified.

**Does a signed assertion prevent users from reading attributes?** No. Protecting content confidentiality requires appropriate mechanisms such as assertion encryption and channel protection.

**When may the SP create a session?** After verifying the exact object using a trusted key, accepting all SAML flow conditions, preventing replay, and mapping identity per application policy. Resource access permissions remain under SP control.
