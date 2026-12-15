# Federation Assurance — Assurance Level of Federated Identity Transactions

## 1. Why Does Signing In Through an IdP Still Require Assurance Evaluation?

An enterprise has enabled MFA at its identity provider. However, the application receiving sign-in results fails to check the intended recipient properly, accepts callbacks not bound to pending transactions, or processes the same assertion multiple times. In that situation, strong authentication at the IdP does not automatically fix weaknesses along the path transferring the result to the application.

**Federation assurance** is the assurance provided over the process of conveying and consuming identity and authentication information between parties in a federated transaction. The central question is: does the application have sufficient grounds to trust that the session was created for the right intended subject, from a permitted source, and through a protected transaction?

In this article, **IdP — Identity Provider** is the party supplying identity assertions, and **RP — Relying Party** is the party relying on that result to handle sign-in. **Assertion** is the verifiable statement message in the protocol, such as a SAML assertion or an OIDC ID Token in its corresponding context.

When discussing FAL levels, this article uses **NIST SP 800-63C-4**, the final edition published in July 2025, as the reference framework. The version must be stated clearly during assessments because requirements from different guideline editions must not be mixed. [NIST SP 800-63C-4 Publication Page](https://csrc.nist.gov/pubs/sp/800/63/c/4/final).

The goal of this article is to understand assurance dimensions and how to incorporate them into design. Policy examples are illustrative, not claims that any specific system has achieved a given FAL level.

## 2. Separating IAL, AAL, and FAL

Three distinct questions must be answered in an identity system:

| Assurance Dimension | Core Question | Example Issue |
| --- | --- | --- |
| Identity Assurance Level — IAL | To what confidence level was the identity established and proofed? | Does a profile actually belong to the claimed person? |
| Authentication Assurance Level — AAL | How does the authenticating person prove control of an authenticator? | Can someone else sign in using stolen credentials? |
| Federation Assurance Level — FAL | How does the federated transaction protect transmission and acceptance of assertions? | Can an assertion be swapped, replayed, or bound to the wrong session? |

NIST separates identity proofing, authentication, and federation in the digital identity model; they are not three names for the same security level. [NIST SP 800-63-4, Digital Identity Model](https://pages.nist.gov/800-63-4/sp800-63/model/).

For example, an account can be authenticated using a strong mechanism yet created from an unverified profile. Conversely, a thoroughly proofed profile does not help a weak callback prevent an assertion from being injected into the wrong session.

Therefore, do not infer `FAL2` from "two factors are present," do not infer `AAL3` from a `FAL3` label, and do not treat a claim about MFA as proof of high-level real-world identity proofing.

Beyond these three dimensions, the application still needs **authorization**: which actions the signed-in subject is allowed to perform on which resources. A well-protected federation transaction does not automatically grant administrative privileges, data export rights, or payment approval.

## 3. Which Deviations Does Federation Assurance Protect Against?

| Threat | Illustrative Scenario | Control Needed |
| --- | --- | --- |
| Forging or altering assertions | Changing subject and resending message | Origin and integrity |
| Wrong recipient misuse | Presenting training portal's assertion to finance app | Audience and application context |
| Replay | Resending already-processed evidence | Prevent re-acceptance per protocol rules |
| Assertion injection | Binding a valid assertion to an unrelated transaction or session | Correlating transaction, browser, and result |
| Trust relationship mix-up | Using valid keys belonging to an unpermitted issuer or tenant | Binding issuer, keys, and trust scope |
| Subject mix-up | Merging two accounts merely because names or emails match | Identifiers and account mapping |

Replay and injection can be related yet are not identical. Replay focuses on reusing evidence; injection focuses on forcing an RP to accept evidence or an assertion reference in the wrong context. An assertion never previously used by the RP can still be injected into the wrong session.

For example, an attacker possesses a valid assertion of their own but causes the victim's browser to complete sign-in under the attacker's identity. The issue is not necessarily breaking the signature. The issue may lie in the system failing to bind the result to the transaction the browser is waiting for.

Therefore, verifying only the signature and expiration is not the whole job. Message paths, transaction state, and how the RP creates sessions must be evaluated.

## 4. FAL Levels According to NIST SP 800-63C-4

The following levels are progressive and inherit lower-level requirements unless stricter rules apply. The table highlights distinguishing points and does not replace full requirements:

| Level | Key Points |
| --- | --- |
| FAL1 | Signed assertion, audience restriction, and replay protection at each RP; injection resistance is recommended. |
| FAL2 | Mandatory injection resistance; RP-initiated transaction; single audience; pre-established trust agreement. |
| FAL3 | Adds user authenticator verification at the RP via holder-of-key or bound authenticator; manual establishment of party identifiers. |

FAL2 also restricts plaintext personal information in federated identifiers; this does not mean all personal attributes are forbidden in assertions. At FAL3, manual establishment of identifiers does not mean every key distribution or key rotation must be done manually. Compliance assessment requires checking all applicable conditions. [NIST SP 800-63C-4, Federation Assurance Level](https://pages.nist.gov/800-63-4/sp800-63c/fal/).

### 4.1. FAL Is a Property of the Deployed Transaction

A product label stating "supports high FAL" indicates a capability, not proof that every integration using that product achieves the same level. RP, IdP, configuration, sign-in flow, key management, and actual behavior all matter.

For example, the same IdP can serve a document portal and a privileged administration system using flows with different policies. The specific flow and purpose under review must be evaluated, rather than using a test configuration as evidence for all production applications.

### 4.2. Do Not Reduce FAL to a Single Switch

One should not describe FAL1 as "having a signature is enough," FAL2 as "enabling encryption is enough," or FAL3 as "adding one OTP entry is enough." Every such reduction drops corresponding requirements for transactions, trust, or verification.

Encryption serves content confidentiality, yet must be evaluated separately from integrity, audience, and injection resistance. A message unreadable by outsiders can still be misused by the application if transaction bindings are omitted.

## 5. Understanding the Additional Protection Step at FAL3

According to NIST, holder-of-key indicates an authenticator for the RP to verify user control. A bound authenticator is linked to an account at the RP and managed by the RP. These mechanisms must be phishing-resistant; the RP must process the assertion and verify the authenticator, refusing to create a session if the additional verification fails. [NIST SP 800-63C-4, Sections 3.15–3.17](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#holder-of-key-assertions).

The point to understand is that **the RP performs an additional verification**, rather than merely reading a string claiming the user already did MFA elsewhere. Adding an arbitrary `fal=3` claim to a token does not produce proof of authenticator control.

This mechanism should not be viewed as a generic "sign to confirm" action. One must know which authenticator binds to which account, what the RP verifies, and how the initial binding process is protected.

Thought experiment: a system checks that a user controls a key, yet binds that key to an account solely based on a self-entered email. Key verification may be accurate while the relationship between key and account was established erroneously. Binding, replacement, loss, and revocation of authenticators must all be evaluated.

Additional measures do not make a system immune to all risks. Compromised devices, weak recovery workflows, or wrong account mappings still must be addressed with appropriate controls.

## 6. Incorporating Assurance Requirements into Trust Relationships

A useful trust agreement must specify which party has authority to assert what and within which scope the RP accepts it. This is the basis for interpreting configurations and claims, rather than trusting every value sent by an external source.

Design questions that should be answered clearly:

- Which issuers, tenants, user populations, and applications are in scope?
- Which protocol profiles and required versions are used?
- Where are key configurations fetched from, who approves changes, and how is key rotation handled?
- What identity-proofing and authentication levels are needed for each function?
- What do authentication context attributes or values mean, and who attests to them?
- When conditions fail, how does the RP deny, require step-up, or restrict functionality?
- Who handles incidents, trust termination, and impacts on existing sessions?

For example, an RP cannot treat the value `strong` from two IdPs as equivalent merely because the strings match. It must know which mechanism each IdP associates with that value and what evidence supports that interpretation.

In OIDC, claims such as `acr`, `amr`, and `auth_time` serve different roles; `iat` is the token issuance time, not when the user last authenticated. The RP must process them per protocol and agreed policy, rather than turning an authentication-method claim into a FAL certification on its own. [OpenID Connect Core, Sections 2 and 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

An illustrative policy configuration can be stored as follows:

```yaml
policyId: sensitive-customer-export
policyVersion: 6
referenceFramework: NIST-SP-800-63C-4
requiredFederationLevel: FAL2
acceptedFederationProfile: enterprise-rp-initiated-v3
acceptedIssuerConfiguration: company-a-idp-production
requiredAuthenticationProfile: recent-strong-authentication
unknownAssuranceResult: DENY_SENSITIVE_ACTION
```

This is hypothetical internal policy data, not standard claims or configuration directly usable by a library. The `requiredFederationLevel` field describes the requirement; that the transaction actually meets the requirement must be demonstrated by corresponding design and execution.

## 7. Handling Assurance in Live Transactions

```mermaid
flowchart TD
    A[User requests a function] --> B[Determine policy for the function]
    B --> C[Initiate federation with managed context]
    C --> D[Receive and verify protocol result]
    D --> E{Required conditions met?}
    E -->|Yes| F[Map account and check local permissions]
    E -->|Insufficient and step-up flow exists| G[Execute step-up transaction]
    E -->|Invalid or unknown| H[Deny per policy]
    G --> D
    F --> I{Action permitted?}
    I -->|Yes| J[Allow function within approved scope]
    I -->|No| H
```

In this design, policy is selected based on the function and trusted context, not based on a browser-supplied parameter claiming the transaction reached a high level.

After receiving the result, the RP needs to use data verified by the library, correlate the exact transaction, and evaluate assurance conditions. Only then does it proceed to account mapping and local authorization.

If required information is missing, do not assign a high value just to let the user continue. Missing, unknown, and unmet are states that may require different handling, yet none of them automatically turns into "met."

### Step-Up Must Address the Exact Gap

If recent authentication is missing, re-authentication via a supported flow may be needed. If the federation flow lacks required injection protection, an extra password prompt does not fix that callback flow.

If proof of authenticator control at the RP is required, a fresh message from the IdP may not substitute for verification at the RP. Therefore, before calling everything "step-up," identify which assurance dimension is being elevated and which outcome is being checked.

## 8. Choosing Requirements Based on Risk and Purpose

NIST describes selecting assurance levels based on service impact and risk, alongside privacy, usability, and continuous evaluation. One should not assign a level solely from the name of an application category. [NIST SP 800-63-4, Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/).

A practical analysis starts from the consequences if the RP creates a session for the wrong person. The same application can have an operation to view documents and an operation to export sensitive data; the two operations need not share the same requirements.

Illustrative example of framing questions, not a mandatory FAL mapping table:

| Function | Consequences to Assess | Assurance Question |
| --- | --- | --- |
| Viewing general training content | Wrong-account access, exposure of learning records | Are the identity source and session bound properly? |
| Exporting customer data | Large-scale data leakage | Is the transaction sufficiently protected and is authentication still appropriate? |
| Privileged account management | Impact expanding across multiple systems | Are additional RP protections, session controls, and separate approvals needed? |

After defining requirements, check whether the integrating party actually meets them. If not, the organization must redesign, restrict functionality, or handle exceptions through appropriate authority. Requirements should not be silently lowered merely because a partner IdP lacks support.

## 9. Evaluating a Chain with a Broker or Proxy

In an architecture with a broker, the RP may receive assertions from the broker instead of directly from the origin IdP. When analyzing assurance, examine input data, how the broker verifies, and how the broker issues output results.

A mental model can be used:

```text
Origin IdP
    → first-hop transaction and verification
Broker
    → transforms claims, identifiers, or protocol
    → second-hop transaction and verification
Final RP
```

An assurance label at the start of a chain should not be assumed to retain its meaning after all transformations. For example, a broker dropping data needed to evaluate recent authentication, or mapping subjects from multiple partners into the same account, strips the final RP of part of the evidence it needs.

Nor should the level of the entire chain be calculated by simple arithmetic on FAL numbers. Identify which transaction is being assessed, which trust relationships apply, and which conditions are enforced at each boundary.

A useful report must indicate evidence at each hop, configuration owners, and assumptions still depending on the broker. This makes investigations more concrete than claiming "the entire SSO system achieves high assurance."

## 10. Evidence to Assess Compliance

An assurance level label must be backed by evidence matching the assessment scope:

| Evidence Type | Example |
| --- | --- |
| Policy | Which function requires which level, per which guideline edition? |
| Trust relationship | Approved issuers, scopes, profiles, and key configuration sources |
| Runtime configuration | Validation rules, transaction management, and permitted flow limits |
| Behavioral testing | Accepting valid cases; rejecting wrong audience, replay, and uncorrelated transactions |
| Operations | Key rotation, alerting, error handling, and trust cessation |
| Traceability | Which policy and configuration decided the outcome of a transaction? |

Test cases must prove boundaries, not only prove successful sign-ins. For example, if transactions for sensitive functions must be RP-initiated, attempting to send a result without a valid transaction must trigger the policy-defined handling.

An external link directing a user to an RP so the RP initiates sign-in itself differs from an RP directly accepting an unsolicited assertion. Actual behavior must be verified rather than concluding solely from where the user clicked the first button.

If an additional authenticator verification step exists, test valid, invalid, missing, and no-longer-bound cases. Seeing a UI prompting for authentication does not prove the server enforces that outcome before creating a session.

Do not log full assertions, tokens, or credentials just as assurance evidence. Correlation IDs, verified issuer, policy version, result type, and rejection reasons can be logged per the system's data protection design.

## 11. Assurance Must Continue to Be Maintained Post-Deployment

A previously verified integration can change when an IdP rotates keys, an RP swaps libraries, a broker is added, a new sign-in flow opens, or mapping policies change. Those changes must be assessed for impact.

For example, operations adds a fallback sign-in path to handle incidents but allows skipping a mandatory check. The primary path remaining right does not make the fallback path safe. All entry paths to the same sensitive function must follow the corresponding policy.

After federation finishes, the local session still has its own lifecycle. An expired assertion does not prove the session ended; permission changes also require appropriate update and revocation mechanisms. Do not use the FAL label of the initial sign-in to skip protecting session cookies or checking permissions on every operation.

Useful metrics include transactions with undetermined assurance, failed step-up attempts, verification failures by issuer, unapproved configuration changes, and access paths lacking evidence of policy compliance. Measurement scope must be known; an IdP reporting no errors does not prove all conditions are being checked.

## 12. Self-Check Scenario

An administration portal requires federation transactions meeting the organization's sensitive policy. The vendor states the IdP has MFA enabled and tokens include `assurance=high`. The RP verifies signatures yet still accepts sign-in results not bound to pending transactions.

One cannot yet conclude requirements are met. It is necessary to know what the claim means under the trust relationship, which profile is used, whether the RP properly prevents injection and replay, and whether conditions on each side have execution evidence. If policy requires additional verification at the RP, that exact step must be checked.

Even assuming those transaction issues are fixed, the account still does not automatically hold rights to modify other administrators. Authorization, separation of duties, and permission lifecycles still must be enforced separately.

Federation assurance requires looking end-to-end from the trust relationship through to the session created at the RP. An assurance level is meaningful when tied to the **exact requirement version, exact transaction, exact enforced controls, and verifiable evidence**, rather than merely a label on a token or product brochure.
