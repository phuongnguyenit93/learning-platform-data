# Audience restriction

An enterprise shares a single Identity Provider (IdP) for its HR portal and accounting system. A user signs in successfully to the HR portal and receives a SAML assertion issued by the legitimate IdP. If the accounting system only checks the signature and username, it might mistakenly accept an assertion originally issued for the HR portal.

Audience restriction helps a Service Provider (SP) answer the question: **"Was this assertion issued specifically for my service to use?"** This is an important boundary when multiple applications trust the same IdP.

## 1. Audience is the intended consumer of the assertion

In SAML, `AudienceRestriction` is a condition inside `Conditions`; `Audience` elements identify the intended relying parties by URI. An SP must satisfy this condition to use the assertion. Audience does not identify the signing-in user and does not represent their role. See the definition in [SAML Core 2.0, Section 2.5.1.4](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf#page=23).

The example below only illustrates the condition section, not a complete assertion to send into a real system:

```xml
<saml:Conditions xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion">
    <saml:AudienceRestriction>
        <saml:Audience>urn:example:sp:hr:prod</saml:Audience>
    </saml:AudienceRestriction>
</saml:Conditions>
```

With this example configuration, `urn:example:sp:hr:prod` is the identity of the HR SP in the production environment. It is not a username, employee group, or open browser address.

Questions must be separated when designing the sign-in flow:

| Question | Relevant data or processing step |
|---|---|
| Who issued this information? | Issuer and trust relationship with the IdP |
| Is the information protected from tampering? | Signature verification and the exact object protected by the signature |
| Is the assertion intended for this SP? | Audience restriction |
| Which user is the assertion about? | Subject, NameID, and account mapping rules |
| What is the user allowed to do in the application? | Application authorization policy |

The HR application receiving the right audience still needs to verify that the account is active and whether the user has permission to view payroll. Business permissions cannot be inferred solely from a valid audience.

## 2. Choosing the right SP entityID

SAML metadata uses `entityID` to identify a SAML entity. `entityID` and HTTP serving endpoints are two different configurations; metadata describes them in different places. See [SAML Metadata 2.0, Sections 2.3.2 and 2.4.4](https://docs.oasis-open.org/security/saml/v2.0/saml-metadata-2.0-os.pdf#page=10).

In an illustrative deployment, we have:

```text
IdP entityID:  https://idp.example.org/saml
SP entityID:   urn:example:sp:hr:prod
SP ACS URL:    https://hr.example.org/saml/acs
Audience:      urn:example:sp:hr:prod
```

Here, Assertion Consumer Service (ACS) is the endpoint receiving SAML responses. Audience is matched against the agreed SP identity, not automatically matched against the ACS URL.

An `entityID` can also be formatted as a URL, such as `https://hr.example.org/saml/metadata`. Looking like a URL does not make it a callback address and does not require the application to fetch that URL to decide whether to accept the audience.

With Web Browser SSO using bearer subject confirmation, the profile requires the assertion to contain an audience restriction with the SP's unique identifier. Therefore, a missing audience restriction in this case must be treated as a profile validation error, rather than interpreted as the assertion being meant for every application. See [SAML Profiles 2.0, Section 4.1.4.2](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf#page=19).

## 3. Distinguishing Audience, Recipient, and Destination

Suppose the HR portal has entityID `urn:example:sp:hr:prod` and ACS `https://hr.example.org/saml/acs`. When inspecting a response, an operator may encounter three values serving different purposes:

| Field | Meaning when verifying a response |
|---|---|
| `Conditions/AudienceRestriction/Audience` | Whether the assertion is intended for the SP identity currently processing it |
| `SubjectConfirmationData/@Recipient` | Whether the subject confirmation is directed to the appropriate receiving endpoint |
| `Response/@Destination` | Whether the response message is directed to the appropriate destination address per binding and profile |

For example, a response is delivered to the HR portal's exact ACS, but the inner assertion has audience `urn:example:sp:accounting:prod`. A correct delivery address does not fix the fact that the assertion was issued for the accounting system.

Conversely, a valid audience does not replace checking recipient. Browser SSO requires the SP to check `Recipient` of bearer subject confirmation against the receiving ACS; there are also time checks and `InResponseTo` correlation depending on the flow. See [SAML Profiles 2.0, Section 4.1.4.3](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf#page=19).

In verification design, treat these steps as simultaneous conditions. Do not use one field to deduce that the other fields are certainly valid.

## 4. Multiple audiences: OR within, AND across restrictions

A single restriction can list multiple audiences; audiences within the same restriction combine via OR. If an assertion has multiple restrictions, each restriction must pass, meaning they combine via AND. This is clarified in [SAML 2.0 Approved Errata](https://docs.oasis-open.org/security/saml/v2.0/sstc-saml-approved-errata-2.0.pdf).

### 4.1. Two audiences within the same restriction

```xml
<saml:Conditions xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion">
    <saml:AudienceRestriction>
        <saml:Audience>urn:example:sp:hr:prod</saml:Audience>
        <saml:Audience>urn:example:sp:accounting:prod</saml:Audience>
    </saml:AudienceRestriction>
</saml:Conditions>
```

In the example, either the HR SP or the accounting SP can individually satisfy this audience condition. That does not mean both applications must participate in one sign-in, nor does it mean other checks have passed.

### 4.2. Two independent restrictions

```xml
<saml:Conditions xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion">
    <saml:AudienceRestriction>
        <saml:Audience>urn:example:sp:hr:prod</saml:Audience>
        <saml:Audience>urn:example:sp:accounting:prod</saml:Audience>
    </saml:AudienceRestriction>
    <saml:AudienceRestriction>
        <saml:Audience>urn:example:sp:accounting:prod</saml:Audience>
        <saml:Audience>urn:example:sp:reporting:prod</saml:Audience>
    </saml:AudienceRestriction>
</saml:Conditions>
```

If in the example model each SP uses strictly one entityID, the outcomes are:

| Processing SP | First restriction | Second restriction | Audience outcome |
|---|---|---|---|
| HR | Pass | Fail | Reject |
| Accounting | Pass | Pass | Pass |
| Reporting | Fail | Pass | Reject |

Do not flatten all audiences in the assertion into a single flat list and just look for one matching value. That approach loses the AND relationship, causing the HR and reporting SPs to be wrongly accepted in this example.

## 5. Matching audience against trusted configuration

The expected value must come from the SP configuration or registration identified by a trusted context. Do not take the audience from the assertion and set it as the expected audience; such a comparison is always true and no longer checks service boundaries.

SAML defines URI identifier comparison as string matching, without arbitrary URL normalization. When implementing, let the SAML library handle it per standard and keep configured values consistent with metadata. See [SAML Core 2.0, Sections 1.3.1–1.3.2](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf#page=9).

The following "flexible matching" approaches are dangerous design choices:

- Comparing only the domain name while ignoring path or environment suffix.
- Using `startsWith` to accept any value sharing the same prefix.
- Using wildcards for an entire family of applications.
- Automatically stripping trailing `/` or changing uppercase to lowercase to mask config mistakes.
- Accepting audiences of any tenant because tenants share one IdP.

For example, if the SP configuration is `urn:example:sp:hr:prod`, the strings `urn:example:sp:hr:prod-admin` and `urn:example:sp:hr:test` must not be accepted just because they start with `urn:example:sp:hr:`.

### Illustrating the algorithm in Java

The code snippet below only illustrates audience combination logic for a single-SP, single-entityID model. It does not parse XML, verify signatures, or serve as a complete SAML validator.

```java
import java.util.List;

public final class AudienceRuleExample {
    private AudienceRuleExample() {
    }

    public static boolean matches(
            String expectedSpEntityId,
            List<List<String>> restrictions) {

        if (expectedSpEntityId == null || expectedSpEntityId.isEmpty()) {
            return false;
        }

        // Illustrative policy for Browser SSO bearer:
        // do not accept an assertion missing an audience restriction.
        if (restrictions == null || restrictions.isEmpty()) {
            return false;
        }

        for (List<String> audiences : restrictions) {
            if (audiences == null || audiences.isEmpty()) {
                return false;
            }

            boolean currentRestrictionMatches = false;
            for (String audience : audiences) {
                if (expectedSpEntityId.equals(audience)) {
                    currentRestrictionMatches = true;
                    break;
                }
            }

            if (!currentRestrictionMatches) {
                return false;
            }
        }

        return true;
    }
}
```

The inner loop finds at least one matching audience. The outer loop requires all restrictions to pass. Input data in the example consists of values after XML has been parsed; in a real system, the application must use the exact assertion verified and condition-evaluated by the library.

A custom helper returning `true` is not enough to create a session. The SAML library must still run the full validation workflow, with all necessary validators enabled and properly configured.

## 6. Place audience checks before session creation

One way to organize the processing flow at the SP is:

```text
Receive response at configured endpoint
    → library parses and verifies message per profile
    → verify issuer, signature, and protocol constraints
    → verify Conditions, including audience and timing
    → verify request correlation, subject confirmation, anti-replay
    → map account and apply application policy
    → create session when all mandatory checks pass
```

This is an organizational model for understanding responsibilities, not a requirement to rewrite a library's internal ordering. The key invariant is that all mandatory checks must complete before the application treats sign-in as successful.

When using the authentication result, do not search for an arbitrary assertion in XML by tag name and re-read user attributes. Data used to create a session must belong to the exact object accepted by the validator. Checking audience on assertion A while reading NameID from assertion B breaks the link between verification and consumed data.

Audience restriction also does not protect confidentiality. An assertion can still be read if exposed; encryption, channel protection, and sensitive data handling must be addressed separately. Similarly, a valid audience does not prevent the assertion from being replayed to that same SP; anti-replay mechanisms must still operate.

## 7. Applying across multiple environments and multiple tenants

In an illustrative design, distinct SP identities should be assigned for boundaries requiring isolation:

```text
urn:example:sp:hr:development
urn:example:sp:hr:staging
urn:example:sp:hr:production
```

If staging and production share the same entityID, audience can no longer distinguish those two environments. Other checks might still block an erroneous response, but the design has weakened the ability to detect misrouted assertions via audience.

With a multi-tenant application, there may be one shared SP or multiple separate SP registrations. The two models have different consequences:

- If each tenant has a separate entityID, select the right registration from trusted request context and check the corresponding audience.
- If all tenants genuinely share an entityID, audience only confirms the shared SP. Binding the user to a tenant must rely on policies and other verified data.

Do not pick a tenant solely from an unverified audience and then use that chosen tenant to conclude the assertion is valid. Similarly, do not treat an email sharing a domain suffix as sufficient proof of tenant access rights.

When changing an entityID, the migration approach must be explicitly designed. One option is configuring controlled registrations for old and new identities, defining a transition window, and testing independently. Avoid adding every observed value to a global allowlist just to clear sign-in errors.

## 8. Diagnosing audience mismatch errors

Suppose a user authenticates successfully at the IdP, but the SP rejects the response with an audience error. Narrow the issue down to the federation configuration between the exact IdP application and the exact SP registration.

A useful verification sequence is:

1. Confirm which application, tenant, and environment is processing the sign-in attempt.
2. Read the expected entityID from the active configuration of that registration.
3. In a controlled diagnostic tool, inspect audiences per restriction of the relevant assertion.
4. Compare the IdP-side audience configuration against the agreed SP entityID.
5. Check for mix-ups involving ACS URL, IdP entityID, old aliases, or values from another environment.
6. Fix the misconfigured source and retest both valid cases and cases that must be rejected.

Examples of possible configuration mistakes:

| Expected SP config | Value issued by IdP | What to check |
|---|---|---|
| `urn:example:sp:hr:prod` | `https://hr.example.org/saml/acs` | Was ACS mistakenly used as audience? |
| `urn:example:sp:hr:prod` | `https://idp.example.org/saml` | Was IdP identity mistakenly entered? |
| `urn:example:sp:hr:prod` | `urn:example:sp:hr:staging` | Was the wrong app or environment selected? |
| `urn:example:sp:hr:prod` | `urn:example:sp:hr:prod-old` | Have both sides completed the entityID migration? |

Values in the table are examples of a specific configuration, not a rule that an ACS URL can never simultaneously be chosen as an entityID. The point is to use the exact agreed identifier, rather than guessing from string shape.

Do not disable audience validation to troubleshoot an outage. Doing so turns a detectable configuration error into a vulnerability in restricting assertions to the right application.

Diagnostic logs should include error code, registration, correlation ID, and information required by organizational policy. Limit logging full assertions, NameIDs, and personal attributes; if sample data must be collected, control storage location and retention period. Do not create a temporary session simply because the user entered the right password at the IdP.

## 9. Self-check through scenarios

For an SP with entityID `urn:example:sp:hr:prod`, predict the standalone result of audience validation:

| Scenario | Expected outcome |
|---|---|
| One restriction containing the exact SP entityID | Passes audience condition |
| One restriction containing only the accounting system entityID | Reject |
| Valid signature but audience is for staging | Reject |
| Two restrictions, only the first contains the SP entityID | Reject |
| No restriction in a Browser SSO bearer assertion | Reject per profile requirement |
| Audience valid but assertion expired | Audience may pass, but sign-in must still be rejected |
| Audience valid but user lacks permission to view payroll | Do not infer permission to view payroll |

A design question to ask yourself is: if a new application is added that trusts the current IdP, could an assertion issued for that application be accepted at my SP? The answer must be proven by audience configuration, registration scoping, and negative testing, not merely by two applications sharing the same IdP certificate.

Audience restriction is only effective when the SP actually verifies it on a verified assertion. Keeping SP identities distinct, properly evaluating each restriction, and creating sessions only after all constraints pass will help maintain boundaries between applications in an IAM system.
