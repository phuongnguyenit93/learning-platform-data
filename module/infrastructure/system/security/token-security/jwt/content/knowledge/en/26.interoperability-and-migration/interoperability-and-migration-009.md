# Reading JWT Standards, the JOSE Suite, Best Current Practices, and Protocol Profiles

## 1. Why Read Standards Methodically?

JWT and JOSE are often introduced with a quick example: create a JSON payload, sign it with a key, and send the token over HTTP. Examples illustrate syntax, yet are insufficient for building interoperable and secure systems.

A production system can simultaneously depend on token format, signature/encryption mechanisms, key structures, issuer/audience validation rules, OAuth or OpenID Connect profiles, credential transport rules, IANA registries, and security guidance published after the foundational specifications.

Reading only the JWT RFC without reading protocol profiles lets a consumer parse and verify signatures successfully while still accepting the wrong token type, wrong audience, or wrong authorization semantics. Following only library documentation risks coupling the system to library defaults and quirks, creating divergence across implementations.

**Reading standards properly** means identifying the protocol contract to satisfy, locating normative dependent documents, distinguishing mandatory from recommended requirements, and verifying behavior with test vectors and interoperability testing.

The scope of this article covers general JWT/JOSE knowledge and protocol standards, independent of programming language, framework, or specific library.

## 2. Distinguishing Types of Source Documents

Not every document containing "JWT" or "OAuth" in its title carries the same authority. Before relying on a document for security behavior, verify its source and status.

| Source | Role | How to use |
| --- | --- | --- |
| Published RFCs | Protocol specifications or guidance published in the RFC series | Read standard text, status, updates, and errata |
| IETF Datatracker | Tracks development history, relationships across RFCs/drafts, and document status | Check whether a document is published or still a draft; find updating/replacing RFCs |
| IANA registries | Authoritative catalogs of registered values for JOSE, JWT, OAuth, and related protocols | Look up identifiers, registration status, and reference documents |
| Specs from other standards bodies | Define profiles or protocols outside a single RFC | E.g., OpenID Connect Core published by the OpenID Foundation |
| Vendor documentation | Explains how a product or library implements a protocol | Use to understand implementation; cross-check against foundational specs |
| Blogs and community tutorials | Explanations, examples, and practical notes | Use for learning or keywords; never treat as normative |

Prioritize official sources:

- [RFC Editor](https://www.rfc-editor.org/) — published RFCs.
- [IETF Datatracker](https://datatracker.ietf.org/) — status, history, and document relationships.
- [IANA JOSE Registries](https://www.iana.org/assignments/jose/jose.xhtml) — registries for JOSE algorithms, keys, and headers.
- [IANA JWT Claims Registry](https://www.iana.org/assignments/jwt/jwt.xhtml) — registered claims and JWT types.
- [IANA OAuth Parameters](https://www.iana.org/assignments/oauth-parameters/oauth-parameters.xhtml) — OAuth parameters.
- [OpenID Connect Specifications](https://openid.net/developers/specs/) — OpenID Connect specifications.

Never treat an RFC copy on a blog or gist as the final source when official text is available. Summaries can omit normative language, errata, or security considerations.

## 3. Understanding RFC Status and Relationships

RFC numbers increase over time, yet a higher-numbered RFC does not automatically replace a lower-numbered one. A document may partially update, add a profile, or simply reference an older document.

When opening an RFC page, inspect:

- **Status/category:** Standards Track, Best Current Practice (BCP), Informational, Experimental, or Historic.
- **Obsoletes:** which earlier RFCs this document replaces.
- **Obsoleted by:** which newer document has replaced the RFC being read.
- **Updates:** which RFCs this document modifies/extends.
- **Updated by:** which newer documents modify/extend the RFC being read.
- **Errata:** reported editorial or technical errors and their resolution status.
- **Normative references:** documents required to understand or comply with requirements.
- **Informative references:** documents providing context or explanation.

### Distinguishing Common Status Categories

- **Standards Track:** technical specification of a protocol or mechanism.
- **BCP:** best current practices in a domain; often crucial for operations and security.
- **Informational:** provides information or description; does not inherently impose implementation requirements like Standards Track.
- **Experimental:** describes experimental technology or approaches.
- **Historic:** document no longer recommended for current use.

Status does not replace reading the content. A Standards Track RFC may define the foundational mechanism, while a later BCP explains how to deploy that mechanism safely. Both may be essential.

### Errata and Updates

Errata may be editorial errors, technical bugs, or unaccepted reports. Not every reported erratum is confirmed. Check status (`verified`, `rejected`, or `held for document update`) on official sources.

When an RFC is updated, do not assume the entire older text is invalidated. Read document relationships and update sections to pinpoint exact affected requirements.

## 4. Map of JWT and JOSE Standards

JWT is the claims format; JOSE is the suite specifying protection and JSON object representations. The specifications are split into multiple parts.

| Document | Scope | Questions answered |
| --- | --- | --- |
| RFC 7519 — JWT | JWT structure, registered claims, and interpretation | What is the payload structure? What do claims mean? |
| RFC 7515 — JWS | JSON Web Signature | How are signing input, protected header, and signatures created/verified? |
| RFC 7516 — JWE | JSON Web Encryption | How is plaintext encrypted and authenticated? |
| RFC 7517 — JWK | JSON Web Key | How are keys represented and distributed? |
| RFC 7518 — JWA | JSON Web Algorithms | What do JOSE algorithm names and parameters mean? |
| RFC 7797 | JWS Unencoded Payload Option | When is a JWS payload not Base64url-encoded? |
| RFC 8037 | ECDH and EdDSA in JOSE | How are additional algorithms/curves represented? |
| RFC 8725 — JWT BCP | JWT security guidance | How do we avoid dangerous JWT implementation patterns? |

Foundational RFCs must be read as an interconnected suite. To understand public-key-signed JWS, read JWS serialization, JWA algorithms, and JWK public key representation. To understand JWE, read JWE structure, key management/content encryption algorithms, and header processing rules.

### JWT Does Not Equal JWS

A JWT can be represented using JWS or JWE. JWS provides integrity and origin authentication per the key model used; standard JWS payloads are unencrypted and readable. JWE provides confidentiality via authenticated encryption per the configured algorithms.

Nested JWTs can combine JWS and JWE inside one another. Consumers must know which structure the profile expects and in what order to unwrap them. Never accept arbitrary serializations simply because a library can parse them.

### JWK and JWKS

A JWK represents one key; a JWKS is a set of JWKs. Understand fields such as `kty`, `use`, `key_ops`, `alg`, `kid`, and key-type-specific parameters.

- `kty` describes the key type.
- `use` indicates intended usage such as signing or encryption.
- `key_ops` describes permitted operations on the key representation.
- `alg` can bind the key to an expected algorithm.
- `kid` is an identifier aiding key lookup within a key set.

Not every field is mandatory in every JWK. Consumers must apply profile and trust configuration, not just verify JSON parsing succeeds.

## 5. Reading JWT Best Current Practices Alongside Foundational RFCs

RFC 8725 — JSON Web Token Best Current Practices (JWT BCP) is essential when designing and reviewing JWT implementations. Read RFC 7519 for format details, and use JWT BCP to verify safe application.

When reading the BCP, focus on:

- **Algorithm verification:** restrict algorithms by policy; never blindly trust token-supplied values.
- **Cryptographic input validation:** handle JOSE inputs, keys, and algorithms properly.
- **Issuer and audience validation:** validate trusted issuers and audiences intended for the current resource.
- **Explicit typing:** distinguish JWT types to prevent cross-purpose token substitution.
- **Mutually exclusive validation rules:** token types with distinct verification rules should not share one ambiguous validator.
- **Indirect attacks:** avoid letting key sources, URLs, or parameters inside tokens cause the verifier to act outside its trust boundary.
- **Compression and privacy:** assess information leakage and side-channels when compression is used.

A JWT with valid JSON, valid signature, and parseable claims is still insecure if the consumer accepts disallowed algorithms, skips `iss`/`aud` checks, accepts an ID Token as an access token, or lets headers trigger key fetches from untrusted hosts. These issues live in validation and profiles, not JSON syntax.

## 6. Reading Protocol Profiles Instead of Applying Generic JWT

RFC 7519 describes generic JWTs. It does not specify every requirement for OAuth access tokens, OpenID Connect ID Tokens, or DPoP proofs. When JWT is used inside a protocol, that protocol's profile defines additional requirements.

| Profile/protocol | Representative document | What to read |
| --- | --- | --- |
| OAuth 2.0 Framework | RFC 6749 | Authorization server/resource server roles, token endpoint, and grants |
| OAuth Bearer Token | RFC 6750 | Presenting bearer tokens, error codes, and `WWW-Authenticate` |
| OAuth 2.0 Security BCP | RFC 9700 | Current OAuth security practices |
| JWT Access Token Profile | RFC 9068 | Claims and validation requirements specific to JWT access tokens |
| OpenID Connect Core | OpenID Connect Core 1.0 | ID Tokens, Authentication Request/Response, `nonce`, issuer, audience, and validation |
| Authorization Server Metadata | RFC 8414 | Discovery metadata and endpoint/algorithm metadata |
| DPoP | RFC 9449 | Proof-of-possession, token binding, and replay protection |
| OAuth mTLS | RFC 8705 | Client certificate authentication and certificate-bound tokens |

These profiles are not interchangeable:

- An RFC 9068 JWT access token is a credential intended for a resource server.
- An OpenID Connect ID Token conveys user authentication results to an OIDC client.
- A DPoP proof is a JWT with its own structure and rules; it is not an access token.
- JWT assertions in OAuth extensions have distinct profiles and audiences.

Consumers must know which token type an endpoint expects and invoke the matching validator.

### Example: Verifying an OAuth JWT Access Token

When an API receives an OAuth JWT access token, the relevant reading set typically includes:

1. RFC 6749 for OAuth roles and flows.
2. RFC 6750 for how clients present bearer credentials and error responses.
3. RFC 7519 for JWT claims.
4. RFC 7515 and RFC 7518 for JWS and signing algorithms used.
5. RFC 7517 for JWK/JWKS and key selection.
6. RFC 8725 for JWT security principles.
7. RFC 9068 for the JWT access token profile.
8. RFC 9700 for current OAuth security guidance.

This is a task-driven reading list; check normative references and the active profile to determine exactly which documents are mandatory for a specific deployment.

## 7. How to Read an RFC Systematically

Do not start reading line-by-line without first framing your questions. A practical workflow:

1. **Abstract and Status:** what problem the document solves, its scope, and publication status; distinguish RFCs from Internet-Drafts.
2. **Introduction and Scope:** identify target actors such as issuer, client, resource server, verifier, or key provider; note what the document explicitly leaves out of scope.
3. **Terminology and Conventions:** look up definitions of issuer, audience, subject, client, resource, protected header, recipient, key management, and content encryption.
4. **Normative requirements:** locate `MUST`, `MUST NOT`, `REQUIRED`, `SHOULD`, `SHOULD NOT`, `MAY`, and `OPTIONAL`; note the actor, conditions, exceptions, and consequences.
5. **Security Considerations:** review threat models, trust assumptions, side-channels, replay, key compromise, downgrade, parsing ambiguity, and error handling.
6. **IANA Considerations:** identify registered algorithms, claims, media types, header parameters, or protocol parameters.
7. **Normative References and Updates:** list dependent documents; a requirement may be defined in another RFC.
8. **Examples and Appendices:** use examples to understand serialization and flows; examples never replace normative requirements.

### Understanding Normative Keywords Properly

RFCs commonly use normative keywords per RFC 2119 and RFC 8174. When written in ALL CAPS in normative context, these words carry specific meanings.

| Keyword | Interpretation |
| --- | --- |
| `MUST` / `REQUIRED` / `SHALL` | Mandatory requirement under the described conditions |
| `MUST NOT` / `SHALL NOT` | Prohibited behavior under the described conditions |
| `SHOULD` / `RECOMMENDED` | Valid reasons may exist to deviate, but full implications must be understood and weighed |
| `SHOULD NOT` / `NOT RECOMMENDED` | Exceptions may exist, but risks must be understood when proceeding |
| `MAY` / `OPTIONAL` | Truly optional, unless an overlaying profile mandates otherwise |

If an RFC says `SHOULD`, check the text for rationale and exceptions. An implementation may choose differently for specific reasons, yet must evaluate peer interoperability and security impact. Conversely, never downgrade a `MUST` to optional simply because your library lacks support.

A normative sentence usually targets a single role. A requirement on the issuer does not automatically become the resource server's duty. When building checklists, record both actor and condition.

## 8. Consulting IANA JOSE and JWT Registries

IANA registries are authoritative catalogs of registered values. They are invaluable when implementations must interoperate across libraries or organizations.

Key registries include:

- JSON Web Signature and Encryption Algorithms.
- JSON Web Key Types.
- JSON Web Key Elliptic Curve.
- JSON Web Key Use.
- JSON Web Key Operations.
- JSON Web Signature and Encryption Header Parameters.
- JSON Web Token Claims.
- JSON Web Token Types.
- OAuth Authorization Server Metadata and OAuth parameters.

For each registry entry, check the exact identifier name, meaning and parameters, registering RFC or specification, status/notes, profile conditions, and key-type compatibility.

Registration with IANA does not mean an algorithm is always secure or recommended by all profiles. Registries often retain historical names for compatibility. Cross-check with JWT BCP, protocol profiles, and current cryptographic policy.

A token declaring `alg` is insufficient for a consumer to accept that algorithm. The verifier must enforce an allowlist per issuer/profile, verify key type, and apply policy. Never let tokens pick the algorithm or force a verifier from asymmetric signatures to MAC by misusing a key type.

Likewise, `kid` only assists in locating a key inside a trusted set; it never makes an arbitrary key trustworthy.

## 9. Reading Protocol Profiles via a Requirements Matrix

Once an organization selects a profile, translate its requirements into a testable matrix. Example for an access token:

| Category | Questions to answer | Required evidence |
| --- | --- | --- |
| Issuer | Which issuers are trusted? | Allowlist/trust configuration |
| Audience | Which resource is the token for? | Audience contract and negative tests |
| Token type | Is this an access token, ID token, or assertion? | Profile/type validation |
| Claims | Which claims are required, optional, or forbidden? | Schema contract |
| JOSE | Which serializations and algorithms are permitted? | Algorithm allowlist |
| Keys | Where are keys fetched and how do they rotate? | JWKS/key management policy |
| Time | How are `exp`, `nbf`, and `iat` validated? | Lifetime and clock skew policy |
| Replay | Can the credential be replayed? | `jti`, nonce, replay store, or sender constraint per profile |
| Transport | Is the credential sent via header, body, or other mechanism? | Protocol transport rules |
| Error | How are invalid tokens, missing privileges, and dependency failures returned? | Error mapping contract |
| Extensions | How are unknown headers/claims handled? | Critical parameter/unknown claim policy |
| Operations | How are logs, metrics, and incident responses handled? | Runbooks and observability controls |

The matrix should record which requirements originate from foundational RFCs, which from profiles, and which from local policy. Avoid lumping everything under a single "JWT standard" column, which makes traceability difficult when changes are needed.

## 10. Distinguishing Standards from Organizational Policy

Standards frequently define multiple options to serve diverse environments. An organization must pick an explicit subset and may enforce stricter constraints than the standard.

For example, internal policy might allow only specific approved signing algorithms, mandate single audiences for specific APIs, cap maximum token lifetimes, require dedicated token types, forbid certain serializations, or require revocation checks for sensitive transactions.

Distinguish three layers:

1. **Protocol requirement:** mandated by normative specification documents.
2. **Profile requirement:** additional constraint so a token kind works properly inside a specific protocol.
3. **Local policy:** choices and restrictions set by the organization or system.

When writing design docs, attribute the source of each requirement. When internal policy is stricter than the RFC, document it as policy so you do not mistakenly claim every JWT implementation mandates the same rule.

## 11. Where Do Library and Product Docs Fit?

Library documentation is useful for APIs, configuration, exceptions, and implementation limits. However, it never replaces protocol specifications.

When evaluating a library:

- Check which RFCs/profiles and versions the library supports.
- Read release notes on algorithm, parser, default, and validation changes.
- Verify whether default algorithms comply with policy.
- Verify whether the library validates issuer/audience/expiration automatically or checks only the signature.
- Check how unknown `crit`, `kid`, JWKs, and key rotation are handled.
- Inspect exception mapping to separate invalid credentials from dependency/runtime failures.
- Run independent test vectors rather than relying solely on library unit tests.

A library may expose a function named `verify` that checks only the cryptographic signature. Never assume it validates the entire profile. Read the API specification and verify every check with tests.

If library docs appear to conflict with an RFC, identify which profile and version the library targets; inspect RFC updates, errata, and release notes. If the library fails mandatory requirements, configure extra checks, upgrade, replace, or restrict its usage.

## 12. Conformance and Interoperability Testing

Reading standards must produce repeatable tests. A strong test suite covers positive cases, negative cases, and cross-implementation differences.

### Conformance Tests

Conformance tests verify an implementation obeys its profile:

- Tokens with valid serialization, algorithm, key, and claims are accepted.
- Invalid signatures, MACs, or authentication tags are rejected.
- Issuer/audience/profile mismatches are rejected.
- Expired or not-yet-valid tokens are handled per policy.
- Disallowed algorithms are rejected.
- Unsupported critical header parameters are handled properly.
- Unknown claims are handled per schema/profile.
- Untrusted keys or mismatched key types are rejected.

### Interoperability Tests

Interoperability tests verify two independent implementations exchange tokens under the same contract:

- Issuer A issues a token and consumer B verifies it.
- Issuer B issues a token and consumer A verifies it if both support the profile.
- JWK/JWKS serialize and parse consistently.
- Algorithms and key parameters are supported identically on both sides.
- Claims carry matching types and semantics.
- Error behavior is consistent enough for clients to handle.
- Key rotation causes no unintended rejection of valid consumers.

### Using Test Vectors

Prefer test vectors from RFCs, profile specifications, and official test suites. Add internal vectors for custom policies. For each vector, record inputs, key/algorithm, profile/issuer/audience, expected outcome, supporting RFC clause or policy, and the implementation/version tested.

Never put production tokens, private keys, or real secrets into test fixtures, repositories, or test reports.

## 13. Example Standards-Reading Workflow for a New Integration

Suppose a service must accept JWT access tokens issued by a partner's Authorization Server. The integration team can proceed as follows:

1. Identify the protocol and profile: OAuth access token or another JWT type.
2. Identify issuer, audience, client, resource, and token transport.
3. Read RFC 6749, RFC 6750, and the applicable access token profile.
4. Read RFC 7519, RFC 7515, RFC 7517, and RFC 7518 for token, signature, and key rules.
5. Read RFC 8725 and RFC 9700 to establish security controls.
6. Check IANA JOSE registries to confirm algorithm and key-type identifiers.
7. Write a profile contract covering required claims, algorithm allowlist, key source, lifetime, error mapping, and replay policy.
8. Select a library with matching support, then verify each API against the contract.
9. Build test vectors and execute conformance tests.
10. Exchange test tokens between two independent implementations.
11. Record document versions, RFC updates, policies, and interoperability results.
12. Establish operational monitoring for standards updates and dependency changes.

The deliverable is a verifiable profile contract and test suite, not just a snippet of token-signing/verifying code.

## 14. Tracking Standards Changes Across the System Lifecycle

Standards and security recommendations can be updated after deployment. Maintain a process to track:

- New RFCs with `Updates`/`Obsoletes` fields touching documents in use.
- Verified errata.
- IANA registry additions for algorithms or parameters.
- New BCPs that revise security recommendations.
- Cryptographic library and runtime release notes.
- Periodic reviews of algorithm allowlists and token profiles.
- Impact on issuers, consumers, partners, and tokens in circulation.
- Test vectors, profile contracts, and runbooks when changes are approved.

Never automatically enable a new algorithm simply because a registry added an entry. Assess support maturity, security posture, profile compatibility, rollout feasibility, and migration needs.

Similarly, a specification update does not automatically mandate an immediate production change. Determine whether it is an erratum fix, new recommendation, backward-compatible update, or breaking impact.

## 15. Common Mistakes When Reading and Applying Standards

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading only RFC 7519 to implement JWT | Misses JOSE, profiles, and JWT BCP | Read the foundational RFC suite and protocol profiles |
| Assuming higher RFC number replaces older RFC | Uses wrong rules or misses active requirements | Check `Updates`/`Obsoletes` and exact changes |
| Treating an Internet-Draft as a published standard | Relies on unstable text | Check document status on Datatracker |
| Reading only Abstract and examples | Misses normative requirements and security considerations | Read conventions, security, IANA, and references |
| Treating every `SHOULD` as `MUST` | Unnecessarily restricts compatibility | Read exact normative language and exception rationale |
| Treating `SHOULD` as arbitrary/optional | Skips security-relevant recommendations | Document rationale whenever deviating |
| Treating IANA registration as security endorsement | Accepts unsuitable algorithms/parameters | Cross-check BCP, profiles, and local policy |
| Using `kid` to decide schema or trust | Conflates key lookup with profile validation | Separate issuer, key, token type, and claims schema |
| Using generic JWT handling across all protocols | Confuses ID Token, access token, and proof JWT | Enforce dedicated validators per profile |
| Trusting library docs over protocol contract | Couples to library defaults or quirks | Cross-check APIs against RFCs and test vectors |
| Testing within a single library only | Misses cross-implementation differentials | Run independent interoperability tests |
| Failing to record policy sources | Cannot trace rationale during migration | Maintain a requirement-to-source table |

## 16. Standards Reading and Profile Selection Checklist

**Sources and Status**

- Identify official document sources.
- Check RFC status/category and Internet-Draft status.
- Check `Updates`, `Obsoletes`, `Updated by`, and `Obsoleted by`.
- Check errata and resolution status.
- Read normative references and IANA considerations.

**JWT and JOSE**

- Read the relevant JWT, JWS, JWE, JWK, and JWA sections.
- Identify accepted serializations and token profiles.
- Check IANA registries for algorithms, key types, header parameters, and claims.
- Read JWT BCP alongside profile requirements.
- Distinguish key identifier, issuer, audience, token type, and claims schema.

**Protocol Profiles**

- Identify issuer, consumer, audience, transport, and token purpose.
- Read the applicable OAuth/OIDC/DPoP/mTLS profile.
- Explicitly document required/optional/forbidden claims and JOSE parameters.
- Define error mapping, lifetimes, clock skew, revocation, and replay requirements.
- Separate protocol requirements, profile requirements, and local policy.

**Implementation and Verification**

- Cross-check library APIs and defaults against the established contract.
- Use test vectors and conformance tests.
- Run interoperability tests across independent implementations.
- Test negative cases and unknown/critical parameters.
- Document sources, document versions, and policy decisions.
- Maintain a process for tracking RFC updates, errata, IANA registries, and library releases.

**Key takeaway:** JWT is one format inside a broader ecosystem of standards. To build interoperable systems, read the foundational JWT/JOSE RFCs, JWT BCP, protocol profiles, and IANA registries within your exact scope. Always check status, update relationships, normative language, and security considerations. Turn what you read into a profile contract, test vectors, and interoperability tests. Library docs guide API usage; standards and profiles define the contract every party must uphold.

### Standard References

- **RFC 7515 — JSON Web Signature (JWS):** signature structure and rules.
- **RFC 7516 — JSON Web Encryption (JWE):** JSON encryption structure.
- **RFC 7517 — JSON Web Key (JWK):** key representation and JWKS.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE algorithms and identifiers.
- **RFC 7519 — JSON Web Token (JWT):** JWT claims and serialization.
- **RFC 7797 — JSON Web Signature (JWS) Unencoded Payload Option:** option for non-Base64url-encoded payloads.
- **RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE:** additional algorithms/curves.
- **RFC 2119 and RFC 8174:** meanings of normative keywords.
- **RFC 8725 — JSON Web Token Best Current Practices:** secure JWT deployment guidance.
- **RFC 6749 and RFC 6750:** OAuth 2.0 framework and Bearer Token Usage.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** authorization server metadata/discovery.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS and certificate-bound tokens.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** JWT access token profile.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained proofs.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current OAuth security guidance.
- **OpenID Connect Core 1.0:** authentication and ID Token profile published by the OpenID Foundation.
