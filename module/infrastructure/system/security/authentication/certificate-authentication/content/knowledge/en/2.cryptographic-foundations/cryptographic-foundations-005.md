# Algorithm Selection, Key Length, and Cryptographic Agility

A secure system may use multiple cryptographic algorithms for different objectives: encrypting data, authenticating messages, creating digital signatures, establishing session keys, and deriving keys. Choosing the right algorithm must be based on the protection objective, risk level, data protection lifetime, compatibility requirements, and operational capability. Key length is an important factor, yet that number alone cannot be used to evaluate the security of every algorithm.

Cryptographic agility is the ability to replace algorithms, parameters, and keys when standards change or weaknesses are discovered. A system with strong agility can upgrade in a controlled manner, track where legacy algorithms are still used, and phase them out on a schedule. This is a design and governance requirement throughout the system lifecycle, not an emergency action performed only after an algorithm is broken.

This lesson presents general security principles, independent of programming language and deployment platform.

## 1. Start from the security objective

Before choosing an algorithm, determine which objective the system aims to achieve. Different objectives require different types of mechanisms:

| Objective | Commonly used cryptographic mechanisms | What must be ensured |
| --- | --- | --- |
| Data confidentiality | Symmetric encryption or public-key encryption where appropriate | Unauthorized parties cannot read the content. |
| Message integrity and authentication | MAC or digital signature | Modifications can be detected and origin verified according to the trust model. |
| Identity authentication | Digital signatures, digital certificates, and authentication protocols | The communicating party proves control of the key corresponding to a verified identity. |
| Session key establishment | Key agreement or key encapsulation mechanisms | The parties generate a secure shared secret to protect the session. |
| Key derivation | Key Derivation Function (KDF) | Produce purpose-specific keys from appropriate input material. |
| Password storage | Password-dedicated KDF | Make bulk password guessing expensive in terms of time or resources. |

Never use one algorithm for every objective. A regular cryptographic hash function does not replace encryption because it is not designed to recover data. Digital signatures do not replace encryption mechanisms for maintaining confidentiality. Encryption does not automatically authenticate the sender if not paired with an appropriate authentication mechanism.

A useful question is: if the data is read, modified, forged, or its key is compromised, what are the consequences? The answer helps determine the protection level, required protection lifetime, and risk tolerance.

## 2. Choose the right algorithm family

### 2.1. Symmetric encryption

Symmetric encryption uses the same secret key to encrypt and decrypt. This family is suited for protecting large volumes of data because it typically offers strong performance. Common algorithms include AES and ChaCha20; in practice, prefer Authenticated Encryption with Associated Data (AEAD) modes, such as AES-GCM or ChaCha20-Poly1305, when aligned with the protocol and policy.

AEAD both protects confidentiality and checks the integrity of encrypted data, and can additionally authenticate unencrypted associated data. The recipient must verify the authentication result before using decrypted content. Simply decrypting while ignoring authentication can allow data to be altered undetected.

Not all encryption modes share the same properties. For example, ECB mode leaks repeating patterns in data and is unsuitable for most general-purpose encryption. Several other modes do not provide authentication on their own. Choose the proper mode and strictly follow the algorithm's nonce or IV requirements; with AES-GCM and ChaCha20-Poly1305, reusing a nonce with the same key can severely degrade security.

### 2.2. Public-key cryptography

Public-key cryptography uses a private and public key pair. Algorithms in this group can serve different functions:

- Digital signatures are used to verify the origin and integrity of signed data.
- Key agreement mechanisms help parties establish a shared secret without sending that secret directly across the channel.
- Public-key encryption mechanisms can protect small amounts of data or a session key per a specific design.

RSA, elliptic-curve-based mechanisms, and modern signature algorithms have distinct properties, parameters, and scopes of use. Do not choose an algorithm solely because it is popular or has a familiar name. Check whether the algorithm is accepted by current standards and policies for the exact intended purpose.

In modern security protocols, bulk data is typically protected by symmetric encryption; public-key cryptography supports authentication or key establishment. This combination leverages the strengths of each family.

### 2.3. Hash functions, MACs, and KDFs

Cryptographic hash functions transform arbitrary-length data into fixed-length values. Unkeyed hash functions are commonly used to generate data fingerprints, serve as components inside signatures, or underpin other mechanisms. SHA-256, SHA-384, and SHA-512 belong to the SHA-2 family; SHA-3 is another standardized family.

When message authentication using a shared secret is needed, a MAC such as HMAC or the authentication built into AEAD can be used. A plain unkeyed hash cannot prove who created the data, because anyone can recompute the hash after altering the content.

KDFs produce derived keys from input material. Protocol and key-management KDFs differ from dedicated KDFs for password storage. Passwords generally have low entropy and are easy to guess; therefore, slow or resource-intensive KDFs such as Argon2id, scrypt, bcrypt, or PBKDF2 are needed according to accepted policies and environments. Passwords should never be stored simply by hashing them once rapidly with SHA-256.

## 3. Properly understanding key length and security level

Key length is the number of bits of a key or represented key parameter. For a given algorithm, key length can affect the cost of brute-force searching. However, real-world security also depends on the algorithm's mathematical structure, implementation, parameters, randomness source quality, protocol, and key management.

**Key bit counts cannot be compared directly across algorithm families.** A 256-bit symmetric key, a 256-bit RSA key, and a 256-bit elliptic-curve key do not provide the same level of security. Different algorithms have different mathematical structures and attack vectors.

Some classical reference points commonly used to illustrate equivalent security levels under classical computation models:

| Mechanism or parameter | Approximate classical security level | Notes |
| --- | --- | --- |
| AES-128 | 128 bits | 128-bit symmetric key. |
| AES-256 | 256 bits | 256-bit symmetric key; provides a larger margin against brute-force search. |
| RSA-2048 | Around 112 bits | Estimated equivalent level; depends on current assumptions and guidance. |
| RSA-3072 | Around 128 bits | Commonly used as a 128-bit equivalent benchmark in classical evaluations. |
| Elliptic curve around 256 bits, e.g., P-256 | Around 128 bits | Key representation size does not equal the bit security level. |
| SHA-256 | Around 128 bits collision resistance; around 256 bits ideal preimage resistance | Security level depends on the type of attack considered. |

The numbers in this table are reference benchmarks to understand differences, not a configuration list applicable to every system. Deployment decisions must follow current standards, cryptographic recommendations, and risk management requirements at the time of use. Never arbitrarily extend keys or modify parameters if the algorithm does not support such configurations.

### 3.1. Key length is not the only factor

A long key cannot rescue a structurally weak algorithm, a misused mode, or a compromised key. For example:

- A strong AES key whose nonce is reused in a mode requiring unique nonces can break security guarantees.
- A private key protected by a weak password or stored where many people can read it remains at risk of compromise.
- A digital signature using a deprecated algorithm may still be insecure even if the key appears long.
- A protocol can be attacked via authentication, session management, or algorithm negotiation even when individual cryptographic primitives remain secure.

Therefore, evaluation must consider the entire system: algorithms, parameters, protocols, randomness sources, implementation, key management, and operational processes.

## 4. Criteria for selecting algorithms and parameters

A selection decision should consider the following criteria together:

1. **Objective and threat model:** is confidentiality, integrity, authentication, or multiple objectives needed? What capabilities and access does the adversary have?
2. **Required security level:** how sensitive is the data, and what is the impact if it is decrypted or forged?
3. **Protection lifetime:** does the data need protection for hours, years, or decades? Could data be collected today for future decryption?
4. **Standards and policies:** are the algorithm, parameters, and usage within standards accepted by the organization or regulators?
5. **Performance and resources:** are the computational cost, memory, bandwidth, power, and latency acceptable?
6. **Interoperability:** do communicating parties support the same algorithms, certificate formats, parameters, and migration workflows?
7. **Maturity and verifiability:** has the algorithm been broadly analyzed, reliably implemented, and backed by clear usage guidance?
8. **Key lifecycle:** can key generation, distribution, storage, rotation, backup, and revocation be managed securely?

In practice, choose algorithm suites and parameters per approved policy. Do not design cryptographic algorithms yourself, do not combine primitives in unanalyzed ways, and do not select an algorithm merely because it is new or fast.

## 5. Data protection lifetime and key usage lifetime

Two timeframes must be distinguished:

- **Data protection lifetime:** the period during which information must remain confidential or maintain integrity. A sensitive record may need protection longer than the lifecycle of any specific key.
- **Key usage lifetime (cryptoperiod):** the duration for which a key is authorized for a single purpose. A key may need to be rotated sooner than the lifetime for which the data needs protection.

For example, data encrypted today may need to remain confidential for ten years. If an algorithm or key risks becoming unsuitable within that timeframe, the organization must plan for long-term data protection, including the ability to decrypt and re-encrypt with a new mechanism when needed. Checking the algorithm only at deployment time is not enough.

Cryptoperiods should be based on sensitivity, volume of protected data, intensity of key usage, likelihood of key compromise, compliance requirements, and revocation capability. Rotating too frequently can create operational overhead and raise error risk; rotating too slowly increases exposure time if a key is compromised. A documented and monitored policy is needed.

## 6. Weakening algorithms and signals to migrate

An algorithm may need to be replaced for several reasons:

- New attack methods reduce the estimated security level.
- Key sizes no longer meet recommendations or expected protection lifetimes.
- A primitive or mode has design flaws, common implementation pitfalls, or hard-to-control configuration risks.
- Standards bodies or regulators remove the algorithm from accepted lists.
- A platform or partner drops support for the algorithm, making compatibility difficult to maintain.
- Threat models change, such as emerging requirements to prepare for future quantum computing capabilities.

These signals must be monitored through public standards, expert advisories, security assessments, cryptographic asset inventories, and stakeholder notices. Do not wait until an algorithm is completely banned before identifying which systems are using it.

## 7. Cryptographic agility

Cryptographic agility is the ability to replace algorithms, parameters, formats, or keys without redesigning the entire system. The goal is to reduce the cost and time needed to respond when a mechanism no longer meets requirements.

An agile design needs:

- **Separate policy from business logic:** policy defines accepted algorithm suites and parameters; components invoke cryptographic mechanisms through controlled boundaries.
- **Explicit algorithm identification:** data, certificates, or protocols must specify algorithms and parameters in standardized formats, never guessing from data length or arbitrary names.
- **Allowlists:** accept only approved algorithms and versions. Avoid automatically downgrading to weak algorithms when negotiation fails.
- **Version management:** ability to distinguish legacy and new configurations, test compatibility, and schedule deprecation of obsolete configurations.
- **Key and certificate replacement support:** procedures for reissuance, distribution, overlapping transition windows, revocation, and retiring legacy keys.
- **Observability:** record algorithms in active use, usage rates of legacy configurations, compatibility errors, and unmigrated components.
- **Migration testing:** confirm legacy data is still handled per policy, new data uses new configurations, and no unintended weak fallback paths exist.

Agility does not mean allowing every algorithm or letting parties freely negotiate any configuration. Unauthenticated negotiation or permissive downgrade paths can be exploited by an adversary to force two parties onto weak configurations. Negotiation must be bound to trusted protocols and approved policies.

## 8. Safe migration roadmap

When replacing an algorithm is necessary, execute it along a controlled roadmap:

1. **Inventory:** identify data, protocols, certificates, keys, devices, partners, and services using the algorithm to be replaced.
2. **Impact assessment:** classify data by sensitivity and required protection lifetime; identify risks, dependencies, and compatibility requirements.
3. **Target selection:** select new algorithms, parameters, formats, and policies according to accepted standards.
4. **Enablement preparation:** update stakeholders, key/certificate issuance workflows, testing, and controlled rollback plans.
5. **Transition:** roll out the new configuration by scope, issue or rotate keys where needed, and verify interoperability across parties.
6. **Monitoring:** observe errors, adoption of the new configuration, and components still using legacy configurations.
7. **Deprecation:** disable legacy algorithms or parameters by the announced deadline; revoke and dispose of keys and certificates no longer authorized for use.
8. **Completion verification:** re-audit the entire scope and update documentation, policies, and inventories.

During the transition phase, supporting both legacy and new configurations simultaneously may be necessary to maintain compatibility. The scope and duration of legacy support must be bounded, monitored, and assigned an end date. Never allow a temporary compatibility mode to become permanent configuration.

## 9. Preparing for quantum computing

Sufficiently capable future quantum computers could significantly impact several current public-key algorithms. Shor's algorithm can theoretically break the mathematical assumptions underlying RSA and discrete-logarithm schemes, including many elliptic-curve systems. Grover's algorithm provides a quadratic search advantage for brute-force search, meaning symmetric algorithms may need larger security margins to preserve desired protection levels.

A risk that must be considered even before cryptographically relevant quantum capability exists: adversaries can collect encrypted data today and attempt to decrypt it in the future, commonly referred to as the "harvest now, decrypt later" threat. Data requiring long-term confidentiality needs early assessment.

Post-Quantum Cryptography (PQC) studies algorithms designed to resist known quantum attacks. New standards include ML-KEM for key encapsulation, and ML-DSA and SLH-DSA for digital signatures. Each algorithm has distinct key sizes, signature sizes, ciphertext sizes, and operational requirements; they cannot be compared solely by published bit counts.

During transition periods, some architectures may employ hybrid mechanisms combining classical and post-quantum components according to standardized protocols. Ensure that the combination method, authentication, and error handling are properly designed; naively gluing two algorithms together does not automatically produce a secure hybrid mechanism. Selection must rely on current standards, compatibility assessments, and the organization's roadmap.

## 10. Common selection and migration mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Comparing algorithms solely by key length | Misjudging security levels across algorithm families. | Use equivalent security levels and standard recommendations for each family. |
| Choosing an algorithm solely for speed | May adopt a mechanism unsuited to the objective or already weakened. | Evaluate security, performance, compatibility, and policy together. |
| Using one primitive for every objective | Lacks required confidentiality, authentication, or integrity. | Select dedicated mechanisms for encryption, signatures, MACs, KDFs, and key establishment. |
| Ignoring nonces, IVs, or parameters | Can break security guarantees despite sufficient key length. | Strictly follow algorithm and protocol specifications. |
| Allowing unrestricted fallback | Adversaries can force weaker configurations. | Use allowlists, authenticated negotiation, and anti-downgrade policies. |
| Failing to inventory where algorithms are used | Leaves legacy components behind during migration. | Maintain an inventory and owners for every cryptographic asset. |
| Swapping algorithms while keeping unsuitable old keys | Keys may not meet new parameters or intended purposes. | Evaluate and regenerate keys/certificates per the target policy. |
| Supporting legacy configurations indefinitely | Risks persist long after replacements are available. | Set clear deadlines, monitoring, and retirement criteria. |

## 11. Pre-approval checklist

Before approving a cryptographic choice or migration plan, confirm:

1. Security objectives and threat model are defined.
2. Selected algorithms match the intended function and are accepted by current standards/policies.
3. Equivalent security levels and key lengths match the required protection lifetime.
4. Modes, nonces/IVs, parameters, and randomness sources are used properly.
5. Keys have clear owners, usage scopes, lifetimes, and lifecycle procedures.
6. Communicating parties are compatible and authenticate negotiated configurations.
7. An inventory exists to identify where legacy algorithms and parameters are used.
8. The migration plan includes testing, monitoring, deprecation milestones, and incident response plans.
9. Data requiring long-term protection has been evaluated for quantum risk and PQC needs.

Algorithm and key length selection is a decision driven by objectives, protection lifetime, and accepted standards. Cryptographic agility enables systems to maintain protection when algorithms, parameters, or requirements change. With clear inventories, explicit policies, key replacement procedures, and deprecation plans for legacy configurations, organizations can migrate in a controlled manner without leaving security gaps in operations.
