# Appropriate Age Verification

## 1. Problem Statement: How Much Do We Need to Know About Age?

A multi-age learning platform wants to differentiate experiences for young children and older students. A service with community features needs to apply safety measures for minor users. A service with age-restricted content must control access under applicable rules. All three products must care about user age, yet **do not necessarily have to collect the same data types or use the same verification method**.

If you only need to know whether a user meets an age threshold to use a feature, storing ID card photos, identification numbers, full date of birth, or facial images can create privacy risks greater than the original need. Conversely, if a feature carries high risks for children or is subject to specific verification rules, a simple "I am old enough" checkbox may fail to provide the required assurance.

**Appropriate age verification** means selecting and implementing measures to determine or assess whether a user belongs to a required age group, with an **assurance level commensurate with risk, purpose, and applicable requirements**, while processing only minimal personal data. In international documentation, the broader concept is commonly called **age assurance**.

Within the **SECURITY_DATA_PROTECTION_PRIVACY** module, this lesson belongs to the **Children and Sensitive Data** chapter, tied to privacy protection throughout the data lifecycle: purpose specification, collection reduction, transparent notice, Privacy by Design, controlled sharing, retention/deletion, data subject rights fulfillment, and privacy impact assessment.

### After This Lesson, Learners Can

- Distinguish age declaration, age estimation, evidence-based verification, and parent/guardian confirmation mechanisms.
- Choose an assurance level suited to each feature instead of collecting documents from every user.
- Design APIs that answer "does the user meet the age threshold?" while minimizing exposure of date of birth or identity.
- Identify risks of error, discrimination, over-collection, cross-service tracking, and misuse of children's data.
- Establish retention, deletion, exception handling, and testing policies for age verification workflows.

## 2. Terminology: Age Assurance Is More Than Entering a Birthdate

| Concept | Description | Limitations |
| --- | --- | --- |
| **Age assurance** | Umbrella term for methods evaluating whether a person belongs to an age group or meets an age requirement | Encompasses multiple confidence levels; not every method precisely verifies age |
| **Age declaration** | User enters their own age, birth year, date of birth, or selects an age group | Easy to use, low cost; can be inaccurately declared |
| **Age estimation** | System predicts age group via models or signals, such as visual appearance where permitted | Error-prone, bias risks, processes sensitive data; does not inherently determine exact age |
| **Age verification** | Using evidence sources or trusted services to confirm a specific age requirement | Assurance depends on source, verification method, timing, and spoofing potential |
| **Age threshold** | Age condition to use a feature, consent to processing, or access a service | Depends on applicable rules, product, and purpose; no universal threshold fits every case |
| **Parental / guardian consent** | Approval or permission from an authorized person within the applicable context | Distinct from verifying the child's age and distinct from an adult merely ticking a box |
| **Age band** | Output such as "below threshold," "meets threshold," or an age bracket | Can suffice for feature decisions without storing exact date of birth |

A user may be **old enough for Feature A** yet **not old enough for Feature B**, because age rules and risks differ. In many cases, what the system needs to know is merely a condition—such as "meets the age threshold for this function"—not an exact birthdate.

**Verifying age does not equal verifying identity.** An age-eligibility credential can confirm an age condition without revealing name or ID number to a website. Conversely, having a name and photo on a document does not automatically prove the current user is the document holder without proper provenance verification.

## 3. Why Do Children Require a Cautious Approach?

Children may struggle to assess long-term consequences of sharing data, struggle to spot tracking activities, or have less ability to push back against coercive designs. A poorly thought-out age check can force children to supply extra sensitive details just to use a simple feature.

Characteristic risks include:

1. **Over-collection:** demanding document photos or facial scans for every visit when only distinguishing two age groups is needed.
2. **Unnecessary identity linking:** reusing the same age-verification token across multiple apps, enabling cross-service user tracking.
3. **Evidence leakage:** document photos, dates of birth, guardian info, and verification results stored in logs, backups, or third parties.
4. **Inaccuracy and unfairness:** people who look younger, poor lighting, or older devices may be misclassified; children lacking suitable documents may also be excluded.
5. **Coercive designs:** requiring users to provide excess data or accept advertising purposes just to access the service.
6. **Guardian ambiguity:** assuming any adult claiming to be a parent holds authority without checking at the needed assurance level.

Thus, selecting an age-check approach is a **product safety and privacy** decision, not merely a field in a registration form.

## 4. Starting from Purpose, Age Thresholds, and Risk

Before picking a verification SDK, the product team must determine:

- **Which features** genuinely require an age condition?
- **Why** restrict: applicable law, child safety, service rules, consent conditions for data processing, or content governance?
- **Which threshold** applies to this function, in the specific jurisdiction and context?
- **What happens upon false verification** in either direction: a child gets excess access or an eligible person is rejected?
- **What minimum result** needs to be returned: meets threshold, fails threshold, or insufficient evidence?
- **Who** processes the evidence, **how long is it kept**, **where is it shared**, and what alternatives do users have?

Statutory age thresholds vary by country, service category, data type, and processing purpose. Verify current legal sources, sector regulations, platform policies, and specialist guidance when setting policy. **Ages 13, 16, or 18 appearing in examples below are purely design illustrations, not default statutory thresholds.**

### Illustrative Needs Matrix

| Context | Goal | Options to Consider | What to Avoid |
| --- | --- | --- | --- |
| General info page suitable for all ages | Deliver general content | No need to collect age without a necessary purpose | Forcing every visitor to submit date of birth |
| Personalize study content by age group | Match material to learning ability | User/caregiver picks age bracket, with suitable adjustment workflow | Storing child documents or IDs just to pick lesson difficulty |
| Interactive feature carrying potential risk | Enforce safety controls and access conditions | Determine age group and assurance level based on risk, paired with content safeguards | Relying solely on a checkbox if risk and applicable rules demand higher assurance |
| Feature restricted by age under applicable rules | Permit only eligible individuals | Sufficiently reliable verification matching obligations and risk | Allowing checks to be bypassed simply via UI tweaks |
| Workflow needing guardian consent | Record authorized person and approval scope | Dedicated consent flow with appropriate checks | Treating child age verification as having obtained parental consent |

Assurance should rise as the consequences of wrong decisions rise. Even high-assurance workflows must still restrict processing beyond the defined purpose.

## 5. Verification Methods and Trade-offs

| Method | Benefits | Risks / Limitations | When to Consider |
| --- | --- | --- | --- |
| Select age band or self-declare | Low friction; avoids collecting full date of birth | Can be misdeclared; low reliability | Low-risk personalization when high assurance is unnecessary |
| Enter birth year or date of birth | Enables computing age conditions and thresholds changing over time | More exact personal data than needed; self-entry remains unverified | Only when exact age calculation is genuinely needed and grounded |
| Confirm age band from a trusted source | Supplies only "meets threshold" result without exposing DOB to service | Must verify source, evidence, session binding, and provider | When high confidence is needed and suitable tech is available |
| Document-based verification | Can check birthdate against evidentiary sources | High risk for photos, ID numbers, and child docs; risk of excluding undocumented users | Only when proportionate, necessary, and tightly safeguarded |
| Visual age estimation | May avoid documents in some designs | Error, bias, facial image processing; may not meet required assurance | Only after separate risk assessment, alternatives, and valid basis |
| Confirmation via family-configured account | Reduces repeated steps when source holds verified relationship | Accounts may be shared; guardian authority and source quality need checks | When supported by platform and verification conditions are understood |
| Reusing prior verification result with expiry | Fewer re-verification prompts for users | Risks of long-term linking, wrong scope, or expiration | When tokens restrict purpose, audience, and duration |

No single method is always best. Verification proof from an external provider may suit an age-restricted feature, yet that provider should not automatically receive data on all subsequent user behavior.

### 5.1. Self-Declaring Age Differs from Verifying Age

If a user types "18 years old" and the server stores that exact value, the system only received a **declaration**. Never label a result `verified` merely because it arrived over HTTPS or sits in a server database.

If self-declaration suffices for low-risk purposes, name and represent its confidence accurately, e.g., **ageBandDeclared**. If verification is required, an additional step must yield an **ageClaimVerified** from an appropriate source.

### 5.2. Age Estimation Is Not an Absolute Result

Age estimation models can be affected by device, image quality, lighting, and differences across user groups. An estimate like "approximately 15–19 years old" does not prove someone is 18. Define error margins, uncertain outcomes, fallback methods, and appeal mechanisms.

If using facial images, carefully evaluate image and potentially sensitive data processing, retention of photos/derived features, third-party processors, identity-recognition linkage risk, and deletion timelines. Do not assume every image processing constitutes identical biometric processing under every law; specific roles and legal classifications must be assessed.

## 6. Minimization Principle: Prove Eligibility, Limit Raw Data Collection

Good architecture separates **evidence** from the **decision outcome**.

A user can present evidence to a trusted verifier through an assessed workflow. The service provider receives only a suitably scoped assertion—such as "meets the 16-year threshold for this feature"—instead of full name, document number, and exact date of birth.

~~~mermaid
flowchart TD
    U[User requests feature] --> A[API looks up feature age policy]
    A --> B{Verification needed?}
    B -->|No| C[Apply appropriate default protections]
    B -->|Yes| D[Initiate verification workflow]
    D --> E[Assessed verifier or internal mechanism]
    E --> F[Return narrowly scoped age assertion]
    F --> G[Server verifies signature, source, binding, expiry]
    G --> H{Meets requirements?}
    H -->|Met| I[Grant access only to corresponding feature]
    H -->|Uncertain| J[Offer alternative verification method]
    H -->|Not met| K[Provide safe / appropriately limited experience]
    G --> L[Do not store raw evidence if unneeded]
    L --> M[Apply retention and deletion policy]
~~~

**Minimization design** must review the entire flow:

1. Client only requests an eligibility check for a specified feature.
2. Server selects threshold and assurance level from trusted config, never accepting client-supplied thresholds.
3. Verification system collects strictly needed data; avoid collecting documents when only an age band is required.
4. Server receives **meets threshold**, **does not meet**, or **undetermined** alongside verifiable metadata.
5. Server grants access solely to the target feature, never silently expanding to other features or tracking.
6. Raw evidence, tokens, temp records, and states follow separate retention and purpose policies.

## 7. Designing Per-Feature Age Policies

Never hardcode a single **if (age >= 18)** statement system-wide. Policies must vary by feature, jurisdiction, basis, and required assurance.

Example **hypothetical** policy table:

| Feature | Expected Audience | Illustrative Age Condition | Required Assurance |
| --- | --- | --- | --- |
| Read general content | All ages if suitable | No verification required | Do not collect age |
| Group-based lesson suggestions | Students | Self-declared age bracket when sufficient for purpose | Low; accurately labeled "declared" |
| Moderated community chat | Age groups defined in product policy | Threshold set by rules and risk assessment | Risk-dependent; paired with safety controls |
| Age-restricted function | Users above eligible threshold | E.g., 18 in a hypothetical context | Higher assurance per obligations |
| Create child account with required consent | Users within statutory guardian-required range | Threshold per current regulations | Determine age and separate guardian-consent flow |

Beyond **minAge**, real policies should include: feature ID, applicable jurisdiction, basis, accepted methods, verification validity window, approver, version, uncertain-case handling, and review schedule.

**Never treat IP address as infallible proof of applicable country.** VPNs, roaming, corporate networks, and travel make IP location unstable. When applying jurisdiction-specific rules, document how jurisdiction is determined, its reliability, and missing-data handling; minimize storing granular location unnecessarily.

## 8. Server-Side Enforcement: Do Not Block Only in the UI

A screen with an "I am old enough" button is purely a UI signal. Anyone can tamper with requests, call APIs directly, or alter client app values. When a feature requires verification, eligibility must be enforced at the **feature-owning server**, alongside account permissions and other constraints.

### 8.1. Example Minimal Outcome Contract

A verification service can issue an assertion confirming the user meets the age threshold, authenticated and scoped to the right recipient:

~~~json
{
  "claimType": "age_at_least",
  "minimumAgeProven": 16,
  "assuranceLevel": "verified",
  "audience": "learning-service",
  "expiresAt": "2026-12-01T00:00:00Z",
  "requestBinding": "nonce-for-this-verification"
}
~~~

This is **illustrative data produced after evidence verification**, not JSON a client can self-populate and submit for access. In practice, claims must be protected by signatures or suitable authentication; the server checks issuer, purpose, audience, nonce/anti-replay, integrity, expiration, and assurance level. Depending on architecture, bind the claim to the session/account without creating a shared cross-service tracking identifier.

If an API returns **ageEligible=true** to the client, that flag is strictly for display. The backend must still enforce policy on every protected action.

### 8.2. TypeScript Example: Server-Side Age Condition Decision

The snippet below assumes **proofVerifier** has already checked cryptography, issuer, audience, request binding, and expiration. It illustrates the service's decision logic, not a full evidence-verification implementation.

~~~ts
type AssuranceLevel = "declared" | "verified";

type AgePolicy = {
  minimumAge: number;
  requiredAssurance: AssuranceLevel;
};

type TrustedAgeClaim = {
  minimumAgeProven: number;   // >= this threshold, confirmed by verifier
  assuranceLevel: AssuranceLevel;
  expiresAtMillis: number;
  // Exists only after full proofVerifier verification.
};

type AgeDecision =
  | { outcome: "allowed" }
  | { outcome: "verification_required" }
  | { outcome: "not_eligible" };

// Example policies. Real config sources require approval and versioning.
const policies: Record<string, AgePolicy> = {
  "public-guide": { minimumAge: 0, requiredAssurance: "declared" },
  "restricted-feature": { minimumAge: 16, requiredAssurance: "verified" }
};

function assuranceSatisfies(
  actual: AssuranceLevel,
  required: AssuranceLevel
): boolean {
  return actual === "verified" || required === "declared";
}

async function checkAgeForFeature(
  feature: string,
  proofToken: string | null,
  proofVerifier: {
    verifyForThisRequest: (token: string) => Promise<TrustedAgeClaim | null>;
  }
): Promise<AgeDecision> {
  const policy = policies[feature];
  if (!policy) return { outcome: "not_eligible" }; // Unknown feature: deny
  if (policy.minimumAge === 0) return { outcome: "allowed" };
  if (!proofToken) return { outcome: "verification_required" };

  const claim = await proofVerifier.verifyForThisRequest(proofToken);
  if (!claim || claim.expiresAtMillis <= Date.now()) {
    return { outcome: "verification_required" };
  }
  if (!assuranceSatisfies(
    claim.assuranceLevel,
    policy.requiredAssurance
  )) {
    return { outcome: "verification_required" };
  }
  if (claim.minimumAgeProven < policy.minimumAge) {
    // A claim proving >=16 does not suffice for access needing >=18.
    // Lacking proof of threshold does not mean proven underage.
    return { outcome: "verification_required" };
  }
  return { outcome: "allowed" };
}
~~~

The sample code intentionally distinguishes **not yet having proof of meeting the threshold** from **proven ineligible**. Returning **not_eligible** by age in practice requires reliable evidence of being below the threshold and a clear policy; missing a token does not prove the user is a child. How to respond when ineligible also depends on product requirements, children's rights, and applicable regulations.

Even for authorized users, backends must verify login, feature permissions, session limits, and specific conditions; an age-eligibility token is not a replacement authentication token. Verification states may need re-evaluation when thresholds or legal rules change.

## 9. Protecting Integrity and Preventing Out-of-Scope Claim Reuse

Key checks when consuming verification evidence:

| Check | Purpose |
| --- | --- |
| **Issuer / trust source** | Accept results only from assessed, authorized sources |
| **Signature / integrity** | Detect tampered or forged assertions |
| **Audience** | Prevent reusing a result meant for Service A to unlock Service B out of scope |
| **Purpose / policy version** | Confirm result was issued for the right threshold and context |
| **Expiration** | Stop accepting expired credentials |
| **Nonce / request binding** | Reduce replay risk or transferring results across sessions |
| **Assurance level** | Distinguish declared, estimated, and evidence-verified claims |
| **Account/session binding when needed** | Reduce risk of someone passing another person's result to unlock features |
| **Revocation when supported** | Reflect results revoked or found untrustworthy |

Avoid putting persistent verification tokens in URLs, query strings, analytics records, logs, or referrers. When using tokens, restrict lifespan and acceptance scope; never use one global identifier to link child users across multiple websites.

**Verifying once does not grant lifelong tracking permission.** Never use collected data to build behavioral profiles, advertise, or share with others without an independent basis.

## 10. Distinguishing Age Verification from Guardian Consent

A workflow may need to know **a child's age**, and separately need to know **who holds authority to consent on behalf of or alongside the child** under applicable law. These are two distinct decisions.

For example, in a legal context requiring guardian consent for a specific data processing activity:

1. Determine whether the user falls into the age group covered by that rule using risk-proportionate methods.
2. Present purpose, processed data, choices, and impact in plain language.
3. Identify and verify the person regarded as parent/guardian at the required assurance level, not solely by letting them type their own email.
4. Record scope and timestamp of consent; avoid bundling consent for all features or transferring data to advertising.
5. Support withdrawing consent, updating guardianship rights when appropriate, and handling collected data per policy.
6. When the child reaches an age with self-determination rights under applicable law, handle transitions transparently and safely.

**Do not assume all processing of children's data rests on parental consent.** Processing bases, authorized parties, age limits, and organizational obligations vary by context and applicable law. Workflows must be defined by privacy and legal teams, not copied from a generic rule online.

### Avoid Accidentally Exposing Children's Data to Parents

Notices to parents should not dump the child's entire browsing history, message contents, or sensitive behavior unless needed for consent. Design guardian access with appropriate scope, weighing the child's privacy and best interests for each data type.

## 11. User Experience: Clear, Accessible, and with Alternatives

An age verification flow is appropriate when users understand **why** verification is needed, **what must be provided**, **who receives the info**, **when it is deleted**, **what happens if unverified**, and **whether alternatives exist**.

UX principles:

- **Age-appropriate language:** concise explanations avoiding dense legal jargon; detailed sections for parents and older users.
- **No coercion:** avoid scare tactics or layouts pressuring users to overshare photos/documents.
- **Reasonable choices:** if the primary method requires a camera or document a user lacks, consider an alternative with equivalent assurance where permitted.
- **Accessibility:** keyboard navigation, screen readers, low-end devices, weak networks; avoid mandating face-only checks when safe alternatives exist.
- **Clear states:** distinguish "unverified," "unable to verify," "not eligible," and "guardian required" without leaking unnecessary data.
- **Do not encourage lying:** when someone is below a threshold, provide safe alternative experiences instead of coaching them to enter a different birthdate.
- **Separate ad permissions:** never make tracking consent a mandatory condition of age verification when the two purposes are unrelated.

Example explanation:

> "This feature is for users meeting the age requirement. We need to check that requirement, without asking for your birthdate in the app if another suitable verification method works. You can pick a supported verification method or use other features."

Actual copy must accurately reflect the method, data recipients, and options supported by the system. Never promise "we store nothing" if logs or vendor data still persist.

## 12. Handling Unverifiable or Uncertain Outcomes

Situations requiring explicit design:

| Situation | Avoid | Proper Handling |
| --- | --- | --- |
| User lacks documents | Automatically treating as fraud | Offer a trustworthy alternative if available |
| Estimation model has low confidence | Automatically concluding user is underage | Undetermined state; offer additional verification |
| Verification service fails | Granting access to sensitive feature "to avoid friction" | Fail closed for restricted feature; preserve other safe experiences |
| Token expires | Auto-renewing indefinitely | Re-run verification as needed with clear UX |
| Eligible user falsely rejected | No appeal path | Appeal, re-check, and alternative method workflow |
| User changes country / context | Keeping permissions without checking rules | Re-evaluate applicable policy while minimizing extra collection |
| User ages into a new bracket | Keeping "child" label permanently | Review validity, permissions, and age-related data |

**Fail closed** does not mean locking the entire service. When evidence is insufficient for a restricted feature, withhold only that feature while continuing to serve safe, valid content and functions.

Do not build a "suspicious users" list simply because users hit network errors or lack cameras. Separating anti-fraud from age verification prevents unintended harm.

## 13. Retention and Deletion of Age Verification Data

Verification workflows can create data across multiple layers: app, server, verifier, caches, customer support systems, logs, and backups. Every data category needs an approved purpose and retention limit.

| Data | Potential Need | Risk-Reduction Approach |
| --- | --- | --- |
| Self-declared date of birth | Calculate age group if truly needed | If only age band is needed, convert to bracket and drop exact DOB when unneeded |
| Document photos | Verify evidence in a specific workflow | Avoid routing raw photos through main app if a trusted vendor handles it; delete on schedule and restrict access |
| Estimation images / outcomes | Produce estimation result | Do not retain raw photos/derived features long-term if only short-term outcome is needed |
| Threshold-proof tokens | Permit feature per session or valid window | Restrict audience, expiry, anti-replay; avoid cross-service tracking IDs |
| Age-eligibility state | Grant access to needed features | Store minimally per purpose; re-validate when policies change |
| Guardian consent evidence | Accountability and enforcing choices per rules | Store required evidentiary details; do not record child's private life contents |
| Verification audit logs | Error investigation, abuse detection, auditing | Log only action/result codes, not full documents or tokens; separate retention |

There is no single retention period suitable for every age verification activity. Durations must align with purpose, specific obligations, risks, and enforceable deletion. For example, session tokens can be very short-lived, whereas accountability evidence may follow a different schedule if validly grounded.

**Successfully verifying age is never a reason to keep documents forever.** An eligibility status may be retained for the period needed to avoid forcing repeated verification; retaining status requires clear purpose, access control, and expiration.

### Deletion Must Cover Derived Data and Third Parties

When retention expires or a valid deletion request arrives, inspect:

1. Initial evidence, photos, identity data, and request records.
2. Tokens, linking tables, and caches.
3. Application logs, API gateways, monitoring tools, crash reporting, and support systems.
4. Exports, data held by vendors and subprocessors per contract.
5. Backups and whether restores reintroduce expired data.

A record "deleted from the UI" does not prove deletion across all storage locations. Where mandatory retention or valid exceptions apply, document scope, duration, access rights, and grounds for continuing retention; never assume blanket exemption from privacy requests.

## 14. Controlling Age Verification Vendors

Using an external service can keep raw documents off the main app, yet does not remove responsibility for assessing processing and sharing.

Questions to answer before integration:

- Which **exact fields** does the vendor process, and do they require document photos, face photos, or ID numbers?
- Can they return only a "meets threshold" outcome instead of birthdate, name, and document number?
- Is data used to train models, advertise, analyze behavior, or serve other customers?
- Can the vendor link a person across multiple services via shared identifiers or verification codes?
- Which subprocessors do they use, where is data processed, and what obligations govern cross-jurisdiction transfers?
- How are retention periods described for images, raw data, tokens, copies, audit logs, and backups? Are deletion workflows and deletion proof provided?
- Are cryptographic verification, anti-replay, error handling, appeals, and alternative verification methods supported?
- How are data-processing roles, contracts, and data subject request responsibilities defined?

Even when a verification endpoint sits under the app's own domain, data may still route externally via proxies or SDKs. **Verify live data flows** via network capture, server-to-server configuration, and vendor documentation, not solely domain names or marketing labels.

## 15. Privacy Impact Assessment

Age verification can process children's data and, in some methods, involves photos, documents, or highly identifying data. When activities pose high risk or require assessment under rules, perform a privacy impact assessment before launch.

An assessment should examine:

1. **Necessity:** what level of verification does the feature truly need; is there a lower-data option?
2. **Proportionality:** harm of a child bypassing the check versus harm of an eligible person being falsely rejected.
3. **Data and sources:** what fields are collected, accuracy, who supplies them, must raw evidence be stored?
4. **Individual risks:** document exposure, cross-service recognition, age estimation error, bias, exclusion, and sense of coercion.
5. **Children's rights:** transparency, suitable choices, appeal support, access, correction, restriction, or deletion under applicable rules.
6. **Guardians:** when guardian involvement is needed, how authority is verified, and avoiding over-disclosing child info.
7. **Sharing:** verifiers, subprocessors, processing locations, each party's own purposes, and contractual limits.
8. **Lifecycle:** retention per data type, deletion of derived data, copies, and restore behavior.
9. **Controls:** proof validation, anti-replay, authorization, encryption, auditing, and incident response.
10. **Review:** triggers for re-assessment when changing features, thresholds, laws, AI methods, or vendors.

The goal is reducing risks for users—especially children—not merely proving an "Verify age" button exists on screen.

## 16. Practical Scenario: Learning Platform with Community Features

**Context:** A teaching platform serves content for multiple age groups. Anyone can read tutorials, yet messaging strangers and joining public communities carry age conditions and dedicated safety measures under product policy.

**Initial design:**

- Every user must enter full date of birth immediately upon opening the site.
- Frontend decides eligibility via JavaScript condition; messaging API performs no re-check.
- Document photos are required for all users even if many only read articles.
- Photos and DOB are stored in the same profile table and forwarded to analytics.
- Users without cameras or misestimated by models have no alternative verification path.

**Improved design:**

1. **Separate features:** general content requires no age verification if unnecessary; community features are risk-classified separately.
2. **Establish policy:** set thresholds and assurance levels per legal context, interaction type, children's rights, and safety rules.
3. **Collect minimal outcome:** for features needing only threshold checks, prefer scoped "meets threshold" assertions; avoid storing full DOB or photos in the main service.
4. **Enforce on backend:** messaging, user search, and group-join APIs verify the same policy; never trust UI conditions.
5. **Default protections:** search/contact limits, content moderation, abuse reporting, and other safety measures remain essential; age verification does not replace child-safety governance.
6. **Alternatives:** when verification fails, provide safe alternate content, clear guidance, and a reasonable review path.
7. **Retention and sharing:** keep photos/exact age out of analytics; limit recipients, purge temp data, and audit vendors.
8. **Handle transitions:** when users move age brackets or policies change, re-evaluate eligibility and adjust permissions; avoid keeping child labels indefinitely.

### Self-Evaluation Questions

1. If the goal is knowing whether a user meets an age threshold for a feature, why shouldn't document photos and full DOB be stored by default?
2. If a user enters "I am 18," can that result be treated as verified?
3. If a model outputs "approx. 15–19 years old," can that prove the user is at least 18?
4. Does a document proving a user is old enough imply guardian consent has been obtained when processing requires guardian consent?
5. Why must an age-eligibility token never substitute for a login or account-access token?
6. When an external verification service returns only a threshold-met result, what must the organization still check regarding data the vendor processed?
7. If a user lacks a camera or is misverified, what must a proper workflow offer?

## 17. Implementation and Testing Checklist

| Check Group | Passing Criteria |
| --- | --- |
| Purpose | Every feature has an approved age-need rationale and threshold; no age collection where unneeded |
| Legal | Policy identifies jurisdiction, service, authorized parties, and applicable basis, with review date |
| Assurance | Method matches risk; declared, estimated, and verified claims clearly distinguished |
| Data | Prefer age-band/threshold-met; minimize DOB, documents, photos, and unneeded identifiers |
| Server | Protected feature APIs enforce authorization server-side; client cannot set thresholds or `verified` states |
| Evidence | Verifies issuer, signature, audience, nonce, expiry, assurance level, and session scope |
| Error cases | Tests false positives/negatives, boundary cases, estimation failures, bias, and alternative verification paths |
| Guardians | Where needed, separate consent flow checks appropriate role/authority and supports withdrawal |
| UX | Clear, accessible language; no coercive over-collection or undue pressure |
| Privacy | Notices cover data, purpose, recipients, choices, and valid rights workflows |
| Security | No logging photos, document numbers, full tokens, or unneeded DOB; field-level access and encryption applied |
| Retention | Defined durations for evidence, tokens, states, logs, exports, vendors, and backups |
| Deletion | Verified across source stores, derived data, third parties, and post-restore behavior |
| Sharing | Age-verification data never used for ads, tracking, or new purposes without valid basis |
| Impact assessment | Risks of children's data, erroneous decisions, exclusion, tracking, and vendors assessed |
| Operations | Error monitoring, appeals workflow, policy updates, and evidence expiration handling in place |

### Suggested Integration Test Suite

1. **No check needed:** accessing general content does not prompt for photos or DOB if policy requires no age check.
2. **No proof yet:** calling a restricted feature API directly returns verification-required state; cannot be bypassed via frontend changes.
3. **Valid proof:** submit a claim meeting exact threshold, valid issuer, valid audience, unexpired, and session-bound; grants only permitted feature.
4. **Invalid proof:** test tampered, expired, wrong-service, wrong-nonce, replayed, or declared-only tokens; system denies access when assurance is insufficient.
5. **Age boundaries:** test before/after birthday, Feb 29, timezone offsets, changing thresholds, and undetermined jurisdictions; never infer country with certainty from IP alone.
6. **Uncertain outcomes:** simulate camera failure, misestimation, missing documents, network drop; never label users fraudulent or default them underage.
7. **Guardian flow:** test confirmation from unauthorized persons, consent withdrawal, and state transitions as the child grows older.
8. **Data flows:** verify requests, logs, crash reporting, analytics, and vendors receive no raw data outside the approved list.
9. **Lifecycle:** test expired evidence, temp data cleanup, deletion at processors, and preventing backups from restoring expired data.

## 18. Key Takeaways

- **Appropriate age verification starts from each feature's purpose and risk.** No single verification tier or age threshold applies across every product.
- **Age assurance spans multiple confidence levels:** self-declaration, estimation, and evidence-based verification are distinct methods.
- **When only proving eligibility is needed, favor threshold-met outcomes.** Avoid collecting and retaining documents, dates of birth, face photos, or identities unnecessarily.
- **Backends must verify authorization and evidence trustworthiness.** A UI button, client-submitted value, or unverified token is not proof of age.
- **Age verification differs from guardian consent.** Each workflow carries distinct conditions and responsibilities within the applicable context.
- **Protecting children requires lifecycle-wide design:** transparency, non-coercion, alternatives, restricted sharing, retention/deletion, data subject rights, and privacy impact assessments.
