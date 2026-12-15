# Localized legal notices — Localizing legal notices in account recovery

## 1. What must a legal notice help users understand?

Localized legal notices are notices with legal content presented in a language and phrasing appropriate for the recipient, while preserving the applicable scope, rights, obligations, and actual service facts.

During account recovery, users may have lost a password, phone, MFA, or passkey. They must decide whether to submit identity documents, provide alternate contact details, or proceed with a support workflow. A confusing notice can cause them to share unnecessary data, misunderstand retention periods, or assume they must surrender privacy to regain access.

Good localization must solve three things simultaneously:

1. **Accurate content:** accurately describes data processing activities and workflow conditions.
2. **Right recipient:** selects an understandable language and the applicable legal profile.
3. **Right timing:** lets the user review it before taking the action to which the notice relates.

Translating every sentence completely does not prove all three requirements are met. A fluent translation can still be wrong if it refers to another legal entity, cites expired terms, or turns providing information into consent.

**Example:** An identity verification screen is written in Vietnamese but links to the policy of a legal entity that does not provide service for that account. This is a legal content selection error, even though the Vietnamese translation is grammatically correct.

## 2. Distinguish content types in recovery

Do not lump every block of text under the label "terms". Each notice type has a distinct purpose and handling requirement.

| Content type | Example in account recovery | What must not be inferred |
| --- | --- | --- |
| Operational instruction | "Enter the code sent to your registered channel." | This is not a complete notice about data processing |
| Security alert | "An authentication method has been changed." | Does not automatically constitute a statutory data breach notification |
| Privacy notice | Purpose of processing verification documents, processors, retention period, contact method | Display alone does not create a legal basis for every activity |
| Workflow conditions | Conditions for manual support, limits on accepted methods | Must not be translated as the user waiving rights |
| Consent request, if applicable | An activity requiring separate consent under a determined legal profile | Must not be merged into one generic button across all recovery steps |
| Legal incident notification | Content selected after determining notification obligations | Not automatically replaced by a routine security email |

Calling something a "notice" does not determine its legal effect. The content, circumstances of provision, data categories, and applicable regulations are what must be identified.

Example of a specific legal framework: Article 12 of the GDPR requires certain information and communications under that article to be provided in a concise, transparent, intelligible, and easily accessible form, using clear and plain language. Article 34 governs notifying individuals in cases of personal data breaches likely to result in a high risk, along with conditions and exceptions. One cannot infer an Article 34 notification obligation merely from a recovery request. See [GDPR, Articles 12 and 34 on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/).

The structures and examples below are system design approaches. They are not universal terms for every country or every account type.

## 3. UI language is not applicable legal scope

A system must separate at least four concepts:

| Concept | Question addressed | Example |
| --- | --- | --- |
| User-selected language | Which language does the user want to read in? | Vietnamese |
| Display locale | Which regional conventions govern dates, times, numbers, and content? | vi-VN |
| Display time zone | In which time zone are timestamps represented? | Asia/Ho_Chi_Minh |
| Legal profile | Which content set fits the service and this case? | A profile determined from server-side data |

Someone reading Vietnamese may be using a service provided by a legal entity in another region. Conversely, using an English browser does not automatically move an account to a different set of terms.

Current IP address, SIM country, or browser language can be inaccurate or change while traveling. Never rely on a single such signal alone to decide rights, obligations, or terms.

W3C notes that Accept-Language expresses language preferences and is insufficient to determine all locale attributes; users must also have a way to change their selection. In recovery design, this header should be only a display hint, not evidence of residency or applicable jurisdiction. See [Accept-Language used for locale setting](https://www.w3.org/International/questions/qa-accept-lang-locales).

An appropriate organizational model is:

- The policy team defines legal profiles and selection criteria.
- The server selects the profile from authorized data with appropriate provenance and reliability.
- The localization system selects translations corresponding to that profile.
- Users can switch languages without altering recovery permissions or verification policies.

A URL language parameter must never be allowed to select a more lenient legal profile or bypass mandatory notices.

## 4. Base source content on actual processing actions

Notices must be written from real data-processing activities, not from a generic template pasted at the bottom of a page.

Before an identity document upload step, content must clarify relevant details per the legal profile, such as:

- The responsible entity and how to contact it.
- Purposes for using the requested information.
- Types of information to provide and which parts are actually mandatory.
- Practical consequences if the user does not provide mandatory information.
- Parties involved in processing or receiving data, if disclosure is required.
- Retention period or how the period is determined under applicable policy.
- How to learn about and exercise relevant rights.
- Link to the full notice with the exact applicable scope.

This list is a content-authoring framework, not an exhaustive list of legal obligations for every scenario. Matters such as biometric data, children, or cross-border data transfers must be addressed specifically when relevant.

If the service does not use facial recognition, translations must not insert "we analyze biometrics". Likewise, if a vendor actually participates in verification, required details about that party must not be deleted just to make a paragraph shorter.

Do not state a fixed retention period merely because it commonly appears in templates. For example, "deleted immediately after verification" is false if documents are retained during appeal handling under actual policy.

Separate content into a short layer at the point of action and a full layer that can be opened immediately. The short layer clarifies the upcoming action; it must never be used to hide critical information behind a hard-to-find link.

## 5. Preserving legal meaning during translation

Translations must preserve the actor, scope, conditions, choices, timeframes, and level of commitment—not merely vocabulary.

| Meaning to preserve | Possible translation distortion | Consequence |
| --- | --- | --- |
| Additional information may be requested in specific cases | Translated as documents are always required | Over-collection or blocking users |
| Data used for recovery verification | Translated as usable for any purpose | Improperly expands processing scope |
| Alternative methods are available if eligible | Translated as alternatives are always available | Promises an option the system does not provide |
| Period measured from case closure | Translated as measured from document upload | Misunderstands retention duration |
| Information shared only with named parties within defined scope | Translated as never shared | Contradicts actual operations |
| Users are guided on submitting data requests | Translated as all requests are immediately approved | Turns a right to request into a guaranteed outcome |

Keep terminology consistent across the entire journey. For example, "recovery code" should not become "support code" on the next page if both terms refer to the same verification secret.

Legal entity names, contact addresses, and document titles need explicit rules: which parts keep their registered name, which have official translations, and which are purely UI labels. Translators must not invent or alter the responsible entity's name.

Avoid assembling a legal sentence from multiple string fragments. Word order, negation, and pluralization can differ across languages. Translate complete units of meaning with explicitly typed parameters.

Treat personal names or user-supplied data as untrusted data. Inserting a name into a notice must never introduce extra HTML, links, or text that appears to be a new term.

## 6. Choosing a language when the user has lost sign-in access

Recovery usually occurs before a full session exists. Users still need to select the notice language directly on the recovery screen.

An illustrative selection order:

1. Direct user selection in the current recovery session.
2. Saved notification preference, if the system has identified the account and is permitted to use that data.
3. Browser language as a hint when no explicit choice exists.
4. A defined fallback option for that notice type and profile.

Do not use language selection to leak additional account data on an unauthenticated screen. For example, entering an email and seeing the UI switch to "the account's preferred language" can reveal that the account exists. Account-owner preferences for outbound messages and selections on public pages may need separate handling.

Switching languages is a display change. That action must not consume one-time codes, extend tokens, alter verification methods, or record the user as having accepted terms.

For email and SMS, define clear rules for language at creation time and resend time. Do not automatically change the language of emails sent to the account owner solely because the recovery requester sent a different header.

## 7. Fallbacks for legal notices require dedicated policy

Fallback means selecting replacement content when the exact requested translation is unavailable. For legal notices, do not mechanically apply the same fallback chain used for ordinary UI labels.

For example, missing `vi-VN` may fall back to `vi` if that version has been approved as appropriate. However, missing a Vietnamese version for profile A does not permit substituting the Vietnamese version for profile B just because they share a language.

| Situation | Illustrative handling |
| --- | --- |
| Exact translation, profile, and active version exist | Display that version |
| Regional variant missing but compatible general language exists | Select only if permitted by the notice's policy |
| Only a translation for a different legal profile exists | Do not substitute |
| Translation still references outdated source content | Treat as missing an appropriate version |
| A designated replacement exists | State the language clearly and offer appropriate choices |
| No permitted replacement exists | Follow the defined fallback branch for that action |

The final branch may pause further document collection and provide a support channel. Never silently skip providing the notice and continue collecting data as normal.

Nor should the entire ability to report a compromised account be blocked solely because one translation of a document-upload notice is missing. Distinguish minimal report intake, urgent protective actions, and data-processing steps requiring specific notices. Decisions allowing each step must come from defined policy, not from a blanket "allow all" or "block all" default.

For incidents carrying statutory notification deadlines, missing translations must be handled using pre-defined contingency plans. Translation queues must not become an excuse for indefinite delay. How alternative languages, supplemental support, or updated notices are used must be decided for that case.

Do not use live machine translation at render time as the default fallback for legally operative content. If machine translation participates in authoring workflows, its output must still pass through appropriate content governance before becoming approved for use.

## 8. Displaying, acknowledging receipt, and consenting are three distinct acts

A privacy notice may need to be provided without being a consent request. A "Continue" button also does not automatically prove the user consented to every processing activity.

Distinguish:

- **Provided:** the system displayed or delivered a specific notice version over a specific channel.
- **Acknowledged:** the user performed a confirmation action designed for the stated purpose.
- **Consented:** an action and context exist that satisfy the requirements of the applicable consent mechanism.

Never create a bundled checkbox such as "I agree to all data processing and marketing communications to recover my account". Recovery purposes and marketing purposes must be handled separately; displayed text has no authority to broaden processing scope.

If a consent step exists, its structure must bind to a specific activity, content version, and genuine user choice. Declining must lead to defined behavior for that activity rather than an unexplained technical error.

Statements like "the English version always prevails" are not a technical property of a translation system. Do not automatically inject them into every translation; if a language-precedence rule exists in a document, it must be determined specifically for that document and applicable context.

## 9. Readable presentation while preserving identifiers

Readable language is insufficient if content is truncated, links are unusable, or timestamps are misunderstood.

Helpful presentation choices include:

- Recognizable language names in selectors rather than country flags alone.
- Full keyboard and assistive-technology access to all content.
- Descriptive link labels, such as "Account Recovery Privacy Notice".
- Unambiguous dates and expiration timestamps, with time zones when needed.
- Ensuring long content is not obscured by sticky buttons or clipped on small screens.
- Keeping incident reporting paths and contact methods accessible while signed out.

W3C distinguishes the `lang` attribute for declaring language from `dir` for declaring text direction. For right-to-left languages, handle both page direction and embedded segments. See [Structural markup and right-to-left text in HTML](https://www.w3.org/International/questions/qa-html-dir).

Domain names, email addresses, and case IDs must display clearly in multi-script text. Never translate or alter characters inside tokens, contact addresses, hostnames, or lookup identifiers. Dates and times may be localized in formatting, but the underlying instant must not change.

Full notices must live at system-controlled URLs, with links selected from trusted configuration. Locale parameters must never become arbitrary URLs, file paths, or open redirects. If linking to an external page, clarify whether that is where the user will be asked to enter data.

Never place user emails, recovery tokens, or verification document details in query strings of policy links or view-analytics requests. Users must be able to read notices without exposing additional recovery data.

## 10. Bilingual short-layer notice example

Assume the service has an identity verification support step and already maintains an appropriate full notice. The two versions below illustrate only the short explanatory layer prior to data submission; they do not replace all mandatory notices of a service.

### Vietnamese version

~~~text
Xác minh danh tính để khôi phục tài khoản

Chúng tôi sử dụng thông tin bạn gửi ở bước này để xác minh yêu cầu
khôi phục tài khoản. Chỉ cung cấp những thông tin được yêu cầu.

Trước khi gửi, hãy đọc Thông báo quyền riêng tư về khôi phục tài khoản
để biết đơn vị chịu trách nhiệm, cách thông tin được sử dụng và lưu giữ,
cùng cách liên hệ về quyền đối với dữ liệu.

Nếu không thể sử dụng phương thức này, hãy chọn Trợ giúp khôi phục
để xem các lựa chọn phù hợp với tài khoản.

[Nhãn liên kết] Thông báo quyền riêng tư về khôi phục tài khoản
[Nút] Tiếp tục xác minh
~~~

### English version

~~~text
Verify your identity to recover your account

We use the information you submit at this step to verify your account
recovery request. Provide only the information requested.

Before submitting, read the Account Recovery Privacy Notice to learn
who is responsible, how your information is used and retained, and
how to contact us about your data rights.

If you cannot use this method, choose Recovery Help to see the options
available for your account.

[Link label] Account Recovery Privacy Notice
[Button] Continue verification
~~~

Both versions preserve the same purpose, do not turn the continue button into blanket consent, and do not promise that alternative methods always exist. The Recovery Help path must also reflect real options rather than looping back to the very step the user cannot complete.

If the full notice specifies a particular verification vendor, specific data collected, and specific retention durations, translations of the full layer must preserve those facts. A short summary like this example must never be used to replace them.

## 11. Versioning and notice delivery records

It is necessary to know **which content** the user was provided, not merely **which language**. A key like `privacy.vi` may point to different content at two points in time.

Illustrative metadata model for a content repository:

~~~yaml
noticeKey: RECOVERY_IDENTITY_NOTICE
legalProfileId: PROFILE_A
sourceVersion: "3"
locale: vi-VN
translationRevision: "2"
effectiveFrom: "2026-11-23T00:00:00Z"
status: APPROVED
contentDigest: "<digest-of-immutable-content>"
fallbackPolicyId: PROFILE_A_IDENTITY_NOTICE
~~~

The field names and values above are illustrative only. They are not lesson YAML or configuration written into the module.

These attributes serve distinct roles:

| Attribute | Role |
| --- | --- |
| noticeKey | Identifies the notice type |
| legalProfileId | Identifies the applicable content scope |
| sourceVersion | Identifies the semantic version of the source content |
| translationRevision | Identifies a translation edit for the same source version |
| effectiveFrom | Time from which policy permits applying this version |
| contentDigest | Supports verifying immutable content |
| fallbackPolicyId | Defines handling when an appropriate language is missing |

Fixing punctuation may create only a new translation revision. Changing data processing purposes or retention periods is a substantive content change and must never be disguised under a "language update only" label.

A notice delivery record can link the internal recovery transaction ID, notice ID, legal profile, content version, actual language, channel, and timestamp. If a fallback was used, record both the requested language and the provided language.

Evidence levels must be distinguished. Successful rendering proves the system generated the content; mail provider acceptance does not prove the account owner read it; a hash alone does not prove the user consented.

Source content, translations, and meaningful parameter values need a reconciliation mechanism per evidence retention policy. Storing only a hash while losing the corresponding content body may be insufficient to reconstruct what was provided.

These records are also data that require protection. Never duplicate identity documents, OTPs, or tokens into logs merely as notice evidence. Restrict access permissions and retention durations according to actual need; do not keep all details forever by default.

## 12. Illustrative selection and rendering flow

~~~text
handleRecoveryNotice(context):
    action = resolveRecoveryActionOnServer(context)
    profile = resolveApplicableLegalProfile(context, action)
    requestedLanguage = resolveDisplayLanguage(context)

    notice = selectApprovedNotice(
        action,
        profile,
        requestedLanguage,
        currentTime
    )

    if notice is unavailable:
        return handleMissingNoticeUsingPolicy(action, profile)

    parameters = buildAllowedNoticeParameters(action, context)
    rendered = renderWithEscaping(notice, parameters)

    recordNoticeProvision(
        context.recoveryTransactionId,
        notice.identity,
        requestedLanguage,
        notice.actualLanguage,
        currentTime
    )

    return rendered
~~~

This pseudocode does not grant recovery authorization. The server must still verify tokens, enforce usage limits, and decide action permissions through dedicated mechanisms. Successfully rendering a notice does not make a recovery request valid.

If the application uses caching, cache keys must sufficiently distinguish legal profile, language, version, and relevant effective timestamps. Avoid serving profile B content to an account under profile A simply because they share a page route.

Notices containing interpolated personal data must also not be placed into a cache shared with other users. In many cases, the immutable content can be cached while rendering per-transaction permitted data individually.

## 13. End-to-end example and mistakes to avoid

Lan uses a Vietnamese interface while borrowing a computer whose browser is set to English. She lost her MFA device and opens the recovery support workflow.

**Start of journey:** The public page lets Lan choose Vietnamese without revealing whether an account was found. The computer's header does not override that explicit choice.

**Before document submission:** The server has determined the transaction's legal profile from an appropriate source. It selects the Vietnamese version belonging to the exact applicable profile and version. If `vi-VN` is missing, it falls back to `vi` only when policy permits.

**When switching languages:** Lan can view the corresponding English version. Doing so does not change the legal profile, delay token expiration, or skip verification steps.

**When a translation is unavailable:** If no permitted replacement exists, the system follows the defined branch, such as pausing further document uploads and offering help. It still handles minimal intake or protective actions under separate policy.

**After providing the notice:** The system records the exact version displayed. It does not record "Lan consented" simply because the page was opened or the continue button was clicked.

| Design mistake | Recommended practice |
| --- | --- |
| Inferring legal scope from current language or IP | Separate legal profile selection from language selection |
| Using any translation in the same language regardless of profile | Match exact notice type, profile, and version |
| Silently omitting a notice when a translation is missing | Execute fallback policy or a specific support branch |
| Translating "may" as "must" for brevity | Preserve conditions and obligation levels of the source content |
| Bundling privacy, consent, and marketing into one button | Clearly define the purpose and action of each control |
| Logging every page view as proof of consent | Record accurate event types and evidence limits |
| Using policy paths received from arbitrary parameters | Select resources from a system-controlled catalog |

A properly localized notice must pair accurate legal content, accurate actual actions, and a usable support path. Users must understand the information before deciding, even when locked out of their account.
