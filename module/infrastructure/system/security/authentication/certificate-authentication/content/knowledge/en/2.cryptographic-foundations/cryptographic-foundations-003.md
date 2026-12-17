# Distinguishing Digital Signing, Encryption, and Key Agreement

Digital signing, encryption, and key agreement all use public-key cryptography techniques, but they serve different goals. **Digital signing** produces verifiable evidence of integrity and use of the corresponding private key. **Encryption** transforms data into a form readable only by a party with the appropriate key. **Key agreement** enables two or more parties to derive a shared secret for use in mechanisms that protect a communication session.

These three operations are not interchangeable. A digital signature does not by itself conceal content. Encryption with a public key does not by itself prove who the sender is. Key agreement does not by itself authenticate the participating parties. A secure system typically combines them with digital certificates, authentication mechanisms, and properly designed protocols.

This lesson presents principles at a general system security level, independent of programming language and deployment platform.

## Objectives

After this lesson, learners can:

- State the primary security goal of digital signatures, encryption, and key agreement.
- Explain the role of the public key and private key in each operation.
- Distinguish public-key encryption from secret-key encryption and describe how hybrid encryption is typically used.
- Explain why key agreement must be authenticated to prevent man-in-the-middle attacks.
- Identify misconceptions such as treating signing as encryption, treating a shared key as authentication, or reusing a session secret without a key derivation function.

## 1. Foundations: key pairs and security goals

### Public key and private key

In public-key cryptography, a subject can possess a mathematically related key pair:

- **Public key:** can be distributed to other parties. Recipients can use this key to verify signatures or perform encryption operations depending on the algorithm.
- **Private key:** must be protected and only authorized subjects may use it. This key can be used to create signatures or decrypt, depending on the algorithm type and the purpose of the key pair.

The two keys are mathematically related, yet knowing the public key should not make it feasible to compute the private key under the algorithm's security assumptions. Not every key pair can be used for every purpose: a key or certificate may be restricted to signing, encryption, key exchange, or key agreement.

Public keys are often distributed alongside digital certificates. A certificate is signed by an issuer to bind a public key to subject information and usage constraints. The verifier must validate the trust chain, identity, validity period, usage purpose, and certificate status according to policy. A certificate helps evaluate who or which service a public key belongs to; it does not replace proving that the subject currently controls the private key.

### Three common security goals

| Goal | Question | Commonly associated mechanisms |
|---|---|---|
| Confidentiality | Can unauthorized parties read the content? | Encryption |
| Integrity | Has the data been modified without detection? | Digital signature, message authentication code, or appropriate integrity mechanism |
| Origin authentication | Was the data created by a subject controlling the corresponding verification key? | Digital signature or message authentication code within a trusted key context |

These goals are related but not identical. For example, an encrypted file can keep content confidential, yet the recipient may not know who created the file. A signature can help verify key origin and integrity, yet the content may still be publicly readable.

## 2. Digital signing: creating verifiable evidence

A digital signature is the output of an algorithm that uses the signer's private key to generate evidence bound to data. The verifier uses the corresponding public key to verify the signature.

General workflow:

1. The signer prepares the message or document.
2. The signature algorithm processes the data, typically through a cryptographic hash function, then uses the private key to create the signature.
3. The signer sends the data along with the signature to the recipient.
4. The recipient obtains the signer's trusted public key and verifies the signature over the exact received data.
5. If verification succeeds, the recipient has cryptographic evidence that the signature matches the data and the public key used for checking.

~~~text
SIGNER                                  VERIFIER
Message                                 Receive message + signature
    |                                           |
    v                                           v
Create signature with private key       Obtain trusted public key
    |                                           |
    v                                           v
Send message + signature                Verify signature on message
                                                |
                                                v
                                         Valid / Invalid
~~~

### What does a digital signature provide?

- **Tamper detection:** if data is modified after signing, signature verification over the new data will fail, assuming secure algorithms and hash functions.
- **Proof of key usage:** a valid signature indicates the signature was generated with the private key corresponding to the verified public key, or by a party authorized to use that key.
- **Origin authentication support:** if the public key is reliably bound to a subject's identity, the signature helps establish data origin within that context.

### What does a digital signature not provide?

A digital signature does not hide content. Anyone with the message and signature can still read the message if it is not separately encrypted.

A valid signature also does not by itself prove that the content is true, that the signer read the content, or that a specific individual personally performed the action. A signature shows that the corresponding private key was used. Binding a key to an identity, controlling who is permitted to use the key, protecting the key, and managing the certificate lifecycle are other parts of the trust system.

The concept of non-repudiation is sometimes mentioned alongside digital signatures. However, a signature does not automatically create a legal conclusion or absolute proof that an individual signed. Assessing accountability requires examining key management, identity verification, approval workflows, timestamps, logs, and applicable regulations.

### Example: verifying a published document

An organization publishes an electronic document and signs it with the organization's private key. The recipient obtains the trusted certificate or public key, checks certificate status, and verifies the signature over the exact document content. If the signature is valid, the recipient has grounds to trust that the data has not been altered since signing and that the signature corresponds to the organization's public key under the verified trust chain.

If even a single part of the document is altered, the signature over the altered version no longer verifies as valid. If the certificate is expired, revoked, or unsuitable for document signing, the recipient should also not conclude that the signature can be trusted based solely on mathematical verification.

## 3. Encryption: protecting data confidentiality

Encryption transforms plaintext into ciphertext using an algorithm and key. A party with the appropriate decryption key can recover the content. The primary goal of encryption is to keep data confidential from those without authorization to decrypt.

### Secret-key encryption

Symmetric encryption uses the same secret key for encryption and decryption, or keys derived from the same secret. Both parties need a way to distribute and protect the key before exchanging data.

~~~text
Plaintext + Secret key
          |
          v
      Encryption
          |
          v
      Ciphertext
          |
          v
Decryption + same secret key
          |
          v
      Plaintext
~~~

The advantage of secret-key encryption is efficiency and suitability for protecting large volumes of data. The main challenges are distributing keys securely, controlling who knows the key, and rotating keys when needed.

### Public-key encryption

In the public-key encryption model, the sender can use the recipient's public key to encrypt data or a secret. The recipient uses the corresponding private key to decrypt.

~~~text
SENDER                                 RECIPIENT
Data or secret
      |
      v
Encrypt with public key    -------->   Ciphertext
                                           |
                                           v
                                Decrypt with private key
                                           |
                                           v
                                    Original content
~~~

Only the subject controlling the matching private key can decrypt according to the algorithm's design. Nevertheless, encryption with a public key does not by itself prove who created the ciphertext. Anyone possessing the recipient's public key can create encrypted data and send it to that recipient. Therefore, if sender origin authentication is needed, the system must add a digital signature or appropriate message authentication mechanism.

### Hybrid encryption in practice

Public-key encryption generally has higher computational cost than symmetric encryption algorithms and is not optimal for directly encrypting bulk data. Many protocols use a hybrid encryption model:

1. Generate a random session key.
2. Use a symmetric algorithm to encrypt the content with the session key.
3. Use an appropriate public-key mechanism to protect or establish the session key for the recipient.
4. The recipient recovers the session key and uses it to decrypt the content.

In modern protocols, session key establishment is typically performed via key agreement and a key derivation function, rather than simply encrypting the session key directly. Regardless of the mechanism used, session keys must be generated, used, scoped, and destroyed according to a secure design.

### Encryption does not automatically guarantee integrity

Encryption only aims to preserve confidentiality if a confidentiality-only mode is used. Some encryption schemes allow an attacker to modify ciphertext or induce unintended behavior without full detection by the recipient.

For data requiring both confidentiality and integrity, use authenticated encryption, commonly referred to as AEAD. This mechanism generates ciphertext along with an authentication tag so the recipient can verify both the encrypted data and protected associated data. The recipient must verify the tag before using decrypted content. Do not stitch together encryption and integrity checks in an arbitrary order without an evaluated cryptographic design.

## 4. Key agreement: jointly establishing a secret

Key agreement is a process in which parties exchange public information to jointly compute a shared secret that an observer knowing only the exchanged information cannot feasibly deduce. The parties then use a key derivation function (KDF) to generate session keys for encryption, message authentication, or other defined purposes.

A common conceptual example is Diffie–Hellman. Each party generates a private secret value, exchanges a public value computed from that secret and shared parameters, and combines the other party's public value with its own secret to compute the same shared secret.

~~~text
PARTY A                                PARTY B
Private secret a                       Private secret b
      |                                      |
      v                                      v
Compute public value A                 Compute public value B
      |                                      |
      +------------ Exchange --------------->+
      |<----------- Public value ------------+
      |                                      |
      v                                      v
Combine B with a                       Combine A with b
      |                                      |
      v                                      v
Shared secret S                        Shared secret S
~~~

The two parties compute the same shared secret without transmitting their private secrets over the network. An eavesdropper can observe the public values but, with secure parameters and algorithms, cannot practically deduce the shared secret.

### Key agreement is not encryption

Key agreement produces a shared secret. It does not by itself encrypt application messages. Once a shared secret is established, the parties typically pass it through a KDF to derive symmetric keys and then use those keys with an appropriate encryption mechanism.

### Key agreement does not automatically authenticate the peer

If a key agreement protocol does not authenticate the identities of the parties, an attacker can sit between two connections and establish a separate key with each party. Each party believes it is sharing a key with the other, while in reality both are sharing keys with the attacker. This is a man-in-the-middle attack.

To defend against this attack, the protocol must bind the key agreement process to authenticated identities, such as by using digital signatures over handshake data, digital certificates, message authentication codes with trusted keys, or another suitably designed authentication mechanism. Identity verification must include checking the certificate and its intended usage, not just reading a subject name.

### Ephemeral keys and forward secrecy

Some protocols use ephemeral keys generated specifically for a single session or a short period. When properly combined with an authenticated protocol and key derivation, using ephemeral keys can support forward secrecy: if one party's long-term key is later compromised, the attacker does not automatically gain the ability to decrypt previously recorded sessions.

Forward secrecy depends on the protocol, how ephemeral secrets are generated and destroyed, and how session keys are protected. Simply labeling a value "ephemeral" is not enough to achieve this property.

## 5. Role of key derivation functions

The shared secret obtained from key agreement should not be used directly as an encryption key for all purposes. A Key Derivation Function (KDF) transforms an input secret into one or more keys of defined sizes and purposes.

A KDF can incorporate contextual information, such as:

- Identities or roles of the parties.
- Information distinguishing send and receive directions.
- Session identifiers or handshake parameters.
- Intended purpose of the key.
- Public random values or salts as specified by the protocol design.

Including context in key derivation helps prevent misusing a single key for different roles or purposes. For example, two parties can derive separate keys for the send and receive directions so each communication direction has independent key material.

A KDF cannot fix a weak key agreement or a compromised secret. Input quality, protocol, algorithms, parameters, and state protection all matter.

## 6. Comparing the three operations

| Aspect | Digital signing | Encryption | Key agreement |
|---|---|---|---|
| Primary goal | Integrity and proof of signing key use | Content confidentiality | Jointly establishing a secret |
| Primary inputs | Data and signing private key | Data and encryption key | Public parameters and each party's private secret |
| Role of public key | Verify signatures | May encrypt or protect a secret for the recipient | May participate in key exchange or authentication mechanisms, depending on algorithm |
| Role of private key | Create signatures | May decrypt data encrypted for the subject | Produce values participating in the agreement |
| Output | A verifiable signature | Ciphertext decryptable by a party holding the key | A shared secret for key derivation |
| Self-authenticates identity? | Only when the public key is reliably bound to an identity and the signing process is verified | No | No, unless combined with an authentication mechanism |
| Protects all goals on its own? | Does not provide confidentiality | Does not necessarily provide integrity or origin authentication | Does not directly protect application data |

You can remember them by goal:

- Need to prove data is bound to a signing key and detect modification: use digital signing.
- Need to keep content secret from unauthorized parties: use encryption.
- Need to establish a shared session secret over an exchange channel: use key agreement.
- Need a secure communication channel: combine authenticated key agreement, a KDF, authenticated encryption, and key management under an evaluated protocol.

## 7. Combining them in a secure communication session

A secure communication session typically requires multiple goals simultaneously: both parties need to know who they are talking to, establish shared keys, keep content confidential, and detect modified data.

A general workflow may include:

1. Two parties exchange handshake information and supported cryptographic parameters.
2. Each party verifies the other's identity through certificates and signature proof over handshake data, or through another appropriate authentication mechanism.
3. The two parties perform key agreement to generate a shared secret.
4. A KDF derives session keys scoped by context, transmission direction, and usage purpose.
5. Application data is protected using authenticated encryption.
6. When the session ends or reaches policy limits, session keys and secret state are destroyed or rotated according to design.

~~~text
Verify identity and handshake parameters
                 |
                 v
      Authenticated key agreement
                 |
                 v
           Shared secret
                 |
                 v
      Key Derivation Function
                 |
                 v
       Distinct session keys
                 |
                 v
   Authenticated encryption of data
                 |
                 v
 Verify and decrypt at the recipient
~~~

This is a conceptual description, not a guide to designing your own protocol. In production implementations, use evaluated standard protocols with proper configurations. Manually assembling individual algorithms can miss authentication, context binding, replay protection, or error handling.

## 8. Common misconceptions and design mistakes

- **Treating digital signing as a form of encryption:** digital signatures create verifiable evidence; they do not make content confidential.
- **Encrypting with a public key and thinking the sender is authenticated:** anyone with the recipient's public key can encrypt data sent to them. An additional origin authentication mechanism is needed.
- **Thinking encryption always prevents tampering:** confidentiality-only modes may not detect ciphertext modification. Use authenticated encryption or an appropriate integrity mechanism.
- **Treating key agreement as authentication:** two parties can derive a shared key without knowing who the other party is. Key agreement must be authenticated to prevent man-in-the-middle attacks.
- **Sending private keys over the communication channel:** private keys must remain secret and protected. Public-key protocols are designed so peers can verify or establish secrets without ever receiving your private key.
- **Reusing one key for multiple purposes:** signing keys, encryption keys, and session keys have different requirements. Use keys strictly for their intended purpose, derive separate keys, and respect usage constraints.
- **Skipping certificate verification:** a certificate is not trustworthy merely because it has a signature. The trust chain, identity, validity period, purpose, and status must be checked.
- **Not binding handshake data to authentication:** signatures or authentication tags must cover the appropriate data and protocol context to prevent redirection to another session or role.
- **Rolling your own algorithms or protocols:** small mistakes in parameters, operation order, error verification, and key management can break every security property. Prefer evaluated protocols and cryptographic libraries.

## 9. Self-check exercises

1. An organization digitally signs a document and sends it to a partner. Can the partner read the content? What does the signature allow the partner to verify?
2. A sender encrypts data with the recipient's public key. Why can the recipient not yet conclude who created that data?
3. Two parties perform key agreement without authenticating identities. Describe how a man-in-the-middle attacker can establish two separate secrets with the two parties.
4. Why should the exact same shared secret not be used directly for both transmission directions and for multiple purposes? What is the role of a KDF?
5. A ciphertext decrypts into content but lacks a valid authentication tag. How should the recipient handle that data and why?
6. For a communication session requiring mutual authentication, content confidentiality, and modification detection, identify the responsibilities of certificates, digital signatures, key agreement, KDF, and authenticated encryption.

## Conclusion

Digital signing, encryption, and key agreement are three cryptographic operations with three distinct roles. Digital signing supports integrity verification and proof of signing key use; encryption protects confidentiality; key agreement helps parties establish a shared secret to derive session keys. They must be combined with identity authentication, trusted certificates, key derivation functions, and proper key management. Understanding the boundaries between these operations helps you select appropriate mechanisms and avoid creating a false sense of security when a required security property is still missing.
