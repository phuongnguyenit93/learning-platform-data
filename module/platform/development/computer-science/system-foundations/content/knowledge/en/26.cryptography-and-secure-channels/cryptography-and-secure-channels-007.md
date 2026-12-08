# Cryptographic Randomness Sources and Consequences of Nonce Reuse

## 1. Why Do Cryptographic Systems Need Good Randomness?

Modern cryptography relies on values that attackers cannot predict or control. Secret keys must be sufficiently unpredictable; nonces and IVs must satisfy the specific requirements of each encryption mode; session tokens, authentication challenges, and salts also need purpose-specific generation.

A program may run without syntax errors yet still be insecure if it derives keys from timestamps, uses an ordinary pseudo-random number generator, or reuses a nonce under the same key. These bugs rarely crash the application immediately. Instead, they can leak data or allow attackers to forge messages that the system still accepts.

Two concepts must be distinguished:

- **Cryptographic randomness sources** supply unpredictable inputs to secure random number generators.
- **Nonce (number used once)** is a value used in a single encryption or protocol run. For many AEAD modes, a nonce need not be secret yet must be unique under the same key.

This topic belongs to the Cryptography and Secure Channels chapter of Computer Science System Foundations. It connects entropy, CSPRNGs, key management, authenticated encryption, and protocol design to explain why randomness quality and nonce uniqueness are system-level security prerequisites.

## 2. True Randomness, Entropy, and Predictability

Physical sources can generate unpredictable variation from phenomena such as electronic noise, timing jitter, hardware events, or device activity. The operating system collects many such sources, evaluates them, and mixes them into its internal random state.

**Entropy** in this context describes a value's uncertainty to an observer. You cannot conclude a string has high entropy merely because it looks scrambled or contains varied characters. If an attacker knows the algorithm and initial state, an apparently random sequence can still be predictable.

### 2.1. Entropy Is Not Length

A 256-bit string does not automatically contain 256 bits of entropy. For example:

- A timestamp encoded in 256 bits still has only a small set of possibilities if creation time falls in a narrow window.
- A PID, request sequence number, or MAC address can be long yet mostly predictable.
- A value drawn from a properly initialized CSPRNG can be unpredictable even when the user does not directly observe a physical source.

Representation length, number of possible values, and actual entropy are distinct concepts.

### 2.2. OS-Level Entropy Sources

Operating systems collect variation from multiple hardware sources and system events, mixing them into internal state. Implementations, input sources, and initialization policies vary across OSes and versions.

Ordinary applications should never measure jitter themselves, read raw sensors, or build custom entropy pools. Evaluating raw source entropy and protecting generator state is a complex responsibility best left to the OS or vetted cryptographic libraries.

### 2.3. Salts Are Not Nonces

Salts are commonly used with password hashing or password-based key derivation. Salts ensure the same password produces different outputs across records and reduce the usefulness of precomputed lookup tables. Salts are generally public, stored alongside hashes, and randomly generated at appropriate length.

A salt is not a key, not an AES-GCM nonce, and not a substitute for a CSPRNG. Salt requirements depend on the key derivation algorithm; do not mechanically apply AEAD's unique-nonce rule to salts.

## 3. PRNG, CSPRNG, and DRBG

### 3.1. Ordinary PRNGs

A Pseudo-Random Number Generator (PRNG) produces a sequence of numbers deterministically from an initial state (seed). The same algorithm and seed always produce the same sequence.

Ordinary PRNGs are useful for simulations, games, testing, and algorithms requiring reproducibility. However, if the seed is guessable or internal state leaks, an attacker can predict subsequent values.

Functions like `rand()` in C or `Math.random()` in JavaScript are not designed to generate keys, authentication tokens, or nonces needing protection against an adversary. Never use them for cryptographic purposes.

### 3.2. CSPRNG

A Cryptographically Secure Pseudo-Random Number Generator (CSPRNG) is a pseudo-random generator designed to resist prediction and state recovery under appropriate attack models.

A good CSPRNG generally provides:

- Resistance against predicting future outputs even if an attacker observes prior outputs.
- Resistance against recovering internal state from observed outputs.
- Mechanisms for seeding and reseeding entropy.
- State refresh handling across events like `fork` or snapshot restore per platform design.

A CSPRNG remains deterministic once seeded. Security comes from the algorithm, state secrecy, seed quality, and how the OS manages state lifecycle.

### 3.3. DRBG

Deterministic Random Bit Generator (DRBG) is the term commonly used in cryptographic standards for a stateful deterministic bit generator. A DRBG is initialized from entropy and nonce/seed material per specification, then generates bits via a cryptographic algorithm.

Several standard DRBG families use hashes or block ciphers. CSPRNG is the broad term describing resistance to prediction; DRBG describes deterministic generator constructions under specific standards. In practice, applications should call OS APIs or trusted cryptographic libraries rather than implementing a DRBG themselves.

### 3.4. Why Not Write Your Own Generator?

Rolling your own PRNG/CSPRNG is error-prone:

- Seeds with low entropy or predictability.
- Internal state improperly shared across processes or threads.
- Repeated state after fork, snapshot, or VM cloning.
- Missing proper reseed mechanisms.
- Algorithms lacking independent cryptanalysis.

Running fast and producing seemingly uniform output does not make a generator a CSPRNG.

## 4. Using Safe OS Randomness APIs

Applications should call CSPRNG APIs provided by the operating system. These APIs abstract away entropy collection and state management details.

### 4.1. Linux: getrandom and /dev/urandom

On Linux, `getrandom()` is the API for obtaining bytes from the kernel's random subsystem. Applications must handle the possibility of interrupted calls or returning fewer bytes than requested.

Minimal C example:

~~~c
#define _GNU_SOURCE
#include <errno.h>
#include <sys/random.h>
#include <sys/types.h>
#include <stddef.h>
#include <stdio.h>

int fill_random(void *buffer, size_t length) {
    unsigned char *p = buffer;
    size_t done = 0;

    while (done < length) {
        ssize_t n = getrandom(p + done, length - done, 0);
        if (n > 0) {
            done += (size_t)n;
            continue;
        }
        if (n < 0 && errno == EINTR) {
            continue;
        }
        return -1;
    }
    return 0;
}

int main(void) {
    unsigned char key_material[32];
    if (fill_random(key_material, sizeof key_material) != 0) {
        perror("getrandom");
        return 1;
    }
    /* Pass key_material directly to an appropriate cryptographic library. */
    return 0;
}
~~~

This example illustrates fetching all requested bytes and handling `EINTR`; real programs must use algorithm-appropriate key types, handle errors per policy, and avoid logging secrets.

`/dev/urandom` is also a common interface on Linux. On modern systems after the random subsystem is initialized, it is an appropriate source for most applications. Never replace it by reading raw device events directly or combining timestamps.

### 4.2. Windows

On Windows, applications can call `BCryptGenRandom()` with the `BCRYPT_USE_SYSTEM_PREFERRED_RNG` flag to draw bytes from the system random generator.

### 4.3. Language and Runtime APIs

Common high-level APIs:

| Environment | Appropriate API |
|---|---|
| Python | `secrets.token_bytes()` |
| Java | `SecureRandom` |
| Node.js | `crypto.randomBytes()` |
| Browser | `crypto.getRandomValues()` |
| C on BSD/macOS | `arc4random_buf()` |
| Windows native | `BCryptGenRandom()` |

Exact API names and guarantees depend on runtime version. Use the API recommended by platform documentation for cryptographic data.

### 4.4. /dev/random and /dev/urandom

Historical names can be misleading. On modern Linux, how these two devices behave before and after pool initialization differs from other Unix systems; behavior also changes across kernel versions. For new applications, prefer official APIs like `getrandom()` or OS library wrappers instead of choosing a device based on assumptions about its name.

## 5. Nonces, IVs, and Keys: Three Distinct Roles

A **key** is the secret governing the cryptographic transformation. Keys must be generated, stored, distributed, rotated, and revoked securely.

A **nonce** is a value used once within a scope defined by the algorithm. Nonces are typically transmitted with ciphertext and need not be secret. The critical requirement is never reusing the same nonce under the same key if the encryption mode requires uniqueness.

An **Initialization Vector (IV)** is an initialization input for an encryption mode. Some documentation treats IV and nonce nearly synonymously; some modes impose specific randomness or unpredictability requirements.

Do not generalize that every IV obeys identical rules:

- AES-GCM requires non-repeating nonces under the same key.
- AES-CTR needs non-repeating counter blocks under the same key to avoid repeating keystreams.
- CBC requires unpredictable IVs for typical security models and must be paired with separate authentication.
- SIV modes are designed to mitigate risks if nonces repeat or are omitted per specification, yet still require following API rules.

### 5.1. Nonces Do Not Necessarily Have to Be Random

A nonce can be formed from a unique counter, sequence number, or structure combining node ID and counter. For uniqueness requirements, a properly managed counter can be easier to verify than picking random numbers and hoping collisions do not occur.

Random nonces from a CSPRNG are also widely used. In that case, the design must account for collision probability and limit encryptions per key.

### 5.2. Unique vs. Unpredictable

Two properties must be kept distinct:

- **Unique:** no two encryptions use the same nonce under the same key within the protected scope.
- **Unpredictable:** an adversary cannot predict the nonce before it is used.

AES-GCM and ChaCha20-Poly1305 require per-key unique nonces; nonces do not have to be secret or unpredictable. CBC requires unpredictable IVs under normal usage models. Always read the exact requirements of your algorithm and mode.

## 6. Nonces in Common Encryption Modes

| Mode | Typical Input | Core Requirement to Remember |
|---|---|---|
| AES-GCM | Typically 96-bit nonce | Never reuse nonce under the same key |
| ChaCha20-Poly1305 | 96-bit nonce per RFC 8439 | Never reuse nonce under the same key |
| AES-CTR | Counter/nonce block | Never repeat counter block under the same key |
| AES-CBC | Block-length IV | IV must be unpredictable; must have separate authentication |
| AES-SIV | Optional nonce per variant/API | Misuse-resistant per specification; do not ignore API rules |
| AES-GCM-SIV | 96-bit nonce | More misuse-resistant than standard GCM on nonce reuse; still obey RFC/API limits |
| XChaCha20-Poly1305 | 192-bit nonce | Long nonce makes random nonces convenient; still obey limits and API |

Nonce length and construction depend on the specific variant. Never apply one mode's length requirements to another mode.

## 7. Why Is Nonce Reuse Dangerous?

Many encryption modes generate keystreams or authentication state depending on both key and nonce. If multiple encryptions reuse the same key-nonce pair, internal values repeat. This can expose relationships between plaintexts or break authentication.

Nonce reuse is usually not identical to guessing the key directly. An attacker can exploit repeated structure to recover information or forge messages even while the key itself remains uncompromised.

### 7.1. Core Rule

For an algorithm requiring unique nonces:

~~~text
Must never have:
    Encrypt(key, nonce, plaintext_A)
    Encrypt(key, nonce, plaintext_B)

with the same key and nonce across two fresh encryptions. This rule still applies even if both plaintexts happen to be identical; only retransmitting the exact previously generated ciphertext preserves the old encryption.
~~~

If an encrypted packet must be resent, the protocol may retransmit the exact previously produced ciphertext. Never take the same nonce and encrypt a new plaintext.

## 8. Consequences for CTR and Keystream Reuse

AES-CTR generates keystream by encrypting counter blocks under the key, then XORing the keystream with plaintext. If two messages share the same key and the same nonce/counter sequence, they reuse the same keystream.

Let the two plaintexts be `P1, P2`, corresponding ciphertexts be `C1, C2`, and shared keystream be `S`:

\[
C_1 = P_1 \oplus S
\]
\[
C_2 = P_2 \oplus S
\]

XORing the two ciphertexts:

\[
C_1 \oplus C_2 = P_1 \oplus P_2
\]

The keystream cancels out. An attacker obtains the XOR of the two plaintexts. Knowing one plaintext or guessing part of it allows deducing the corresponding part of the other plaintext.

### 8.1. Intuitive Example

Suppose a protocol encrypts two structured text messages using the same keystream. The attacker knows one message starts with a fixed header or guesses a phrase. XORing the ciphertexts lets them test hypotheses and recover bytes of the other message.

This is known as a two-time pad when a keystream is used twice. CTR is not a one-time pad, yet reusing counters/nonces causes the exact same severe XOR leakage.

### 8.2. Authentication Does Not Appear Automatically in CTR

CTR only encrypts; it provides no integrity or authenticity on its own. Applications must use a properly designed authentication mechanism such as AEAD or Encrypt-then-MAC with separate keys and rules. Adding a MAC does not fix keystream repetition regarding confidentiality.

## 9. Consequences for AES-GCM

AES-GCM is an AEAD mode: it both encrypts and creates an authentication tag covering ciphertext and associated data. With the common 96-bit nonce, GCM runs counter mode for encryption and GHASH for authentication.

Reusing a nonce with the same key repeats critical initial state:

- The plaintext keystream repeats, causing XOR of two ciphertexts to leak XOR of two plaintexts just as in CTR.
- GHASH equations sharing the same hash key and nonce create exploitable relationships revealing authentication information.
- An attacker can construct forged tags for new messages under suitable exploitation conditions.

Thus, nonce reuse in GCM destroys both confidentiality and authenticity. This is a critical failure even if a nonce repeats only a few times.

### 9.1. Why Can Tag Forgery Happen?

A GCM tag combines a key-encrypted value with the GHASH output over ciphertext and associated data. When a nonce repeats, the nonce-dependent tag mask repeats. Relationships across tags of multiple messages can expose polynomial equations involving the GHASH authentication key.

With sufficient data and suitable conditions, an attacker can exploit these relationships to forge valid tags for modified data. Exploitation details depend on message lengths, tag lengths, observed data, and configuration; never treat nonce reuse as a minor bug that merely leaks partial plaintext.

### 9.2. Never Continue Using a Key After Detecting Nonce Reuse

If a key-nonce pair is discovered to have been used across multiple encryptions:

1. Halt new encryptions using that key in the affected scope.
2. Assess which data and messages may have been exposed or forged.
3. Rotate keys following key-management procedures.
4. Investigate the root cause that caused counters or nonce state to repeat.
5. Fix nonce allocation and add monitoring to prevent recurrence.

Rotating keys cannot retroactively restore confidentiality to previously leaked ciphertexts, yet it stops further use of compromised state.

## 10. Consequences for ChaCha20-Poly1305

ChaCha20-Poly1305 is another widely used AEAD. ChaCha20 generates the encryption keystream; Poly1305 produces the authentication tag. In the RFC 8439 variant, the nonce is 96 bits long and must be unique per key.

If a nonce repeats under the same key:

- ChaCha20 regenerates the identical keystream.
- XORing two ciphertexts exposes the XOR of two plaintexts.
- The Poly1305 one-time key derived from ChaCha20 also repeats.
- Reusing the one-time key breaks Poly1305's authentication assumptions and can enable tag forgery.

Hence, nonce reuse impacts both confidentiality and authenticity, mirroring the critical lesson of GCM. Do not assume switching from AES-GCM to ChaCha20-Poly1305 eliminates nonce management bugs.

### 10.1. Longer Nonces Do Not Fix Reset State

XChaCha20-Poly1305 uses a 192-bit nonce, making random nonce generation from a CSPRNG convenient with extremely low collision probability within appropriate usage bounds. However, a program that hardcodes nonces or restores identical RNG state will still repeat values. Longer size lowers accidental collision probability; it does not replace proper usage rules.

## 11. Random Nonces and Collision Probability

If nonces are drawn independently and uniformly from an \(n\)-bit space, the probability of at least one colliding pair after \(q\) generations approximates the birthday bound:

\[
P(\text{collision}) \approx \frac{q(q-1)}{2^{n+1}}
\]

This formula holds as an approximation while probability remains small. For 96-bit nonces:

| Nonces Generated Under Same Key | Approximate Collision Probability |
|---:|---:|
| \(2^{16}\) | \(2^{-65}\) |
| \(2^{24}\) | \(2^{-49}\) |
| \(2^{32}\) | \(2^{-33}\) |

Probability grows quadratically with the number of generations. Doubling message count roughly quadruples collision probability.

### 11.1. Small Probability Is Not a Uniqueness Guarantee

Random nonces from a CSPRNG provide probabilistic uniqueness, not an absolute guarantee. For high-volume systems or multiple machines sharing one key, you must:

- Count maximum encryptions per key.
- Respect limits set by standards, protocols, and libraries in use.
- Compute collision probability across the total across all machines, processes, and regions sharing the key.
- Consider counter-based nonces or provably unique constructions.

Never derive encryption count limits solely from the birthday bound formula. Modes like GCM also carry security bounds tied to total data encrypted, block counts, and tag forgery probabilities.

### 11.2. Same Key Means Shared Uniqueness Scope

If multiple machines or services share one key, having each machine generate locally unique nonces is insufficient. Two machines can inadvertently produce the same nonce. Uniqueness must hold across the entire key-sharing scope.

One design pattern assigns separate keys per node or session with explicit domain separation. When each node holds an independent key, nonce counters can start fresh for the new key per algorithm rules.

## 12. Counter-Based Nonce Design

For protocols capable of maintaining state, a monotonically increasing counter is a verifiable way to generate nonces:

~~~text
nonce = fixed_prefix || counter

For each encryption under the same key:
    atomically obtain next counter
    ensure value is durably reserved
    encrypt using new nonce
~~~

Example 96-bit layout:

~~~text
32-bit node identifier || 64-bit counter
~~~

This example is valid only when:

- Node ID is unique across all nodes sharing the same key.
- Counter never repeats, wraps, or rolls back on restart.
- Counter allocation is safe when multiple threads encrypt concurrently.
- A new key establishes a fresh nonce scope; never reuse the same key once counters revert to old values.

Not every application must use this 32/64-bit split. Field widths must suit node count, message rate, key lifetime, and the algorithm's nonce format.

### 12.1. Counters Must Persist Across Restarts

If a process keeps its counter in RAM and crashes, upon restart it may reset to 0 and repeat nonces. To prevent this:

1. Persist a high-water mark or allocate counter ranges in durable storage.
2. Ensure updates are committed before using allocated values to encrypt and emit ciphertext.
3. On restart, skip any uncertain values and resume from a safely reserved region.
4. Never restore an old snapshot with the same key and old counter if nonces might have been used after the snapshot.

A practical approach is block allocation: the service pre-allocates a range of counters and durably records the boundary. If a crash happens, unused counters in that range are skipped; skipping nonces is harmless, whereas reusing them is fatal.

### 12.2. Atomicity Across Multiple Threads

Two threads must never read the same counter value and both use it. Use atomic increments or a centralized allocator. However, in-RAM atomic increment only prevents collisions among live threads; it does not solve crashes, restarts, or rollbacks.

## 13. Nonces in Distributed Systems

When multiple instances encrypt under one key, nonces must be unique system-wide. Per-instance local counters starting from the same value will collide.

Common strategies:

### 13.1. Node Prefix Plus Counter

Each node receives a non-overlapping identifier; the nonce combines node prefix and local counter. Ensure node IDs are never duplicated, including during autoscaling, restores, or instance recreation.

### 13.2. Centralized Counter Range Allocation

A coordinator service issues disjoint ranges to each instance. Instances durably record their assigned range before use. Upon restart, an instance requests a new range or resumes from verified durable state.

### 13.3. Per-Node or Per-Session Keys

Each node or session derives its own subkey from a root key using a KDF with domain separation and identity context. When subkeys are independent, nonces only need to be unique within each subkey instead of coordinating a global counter.

This design requires managing key lifecycles, derivation contexts, and never reusing subkeys. Never feed public identifiers directly into a homemade XOR to construct keys.

### 13.4. Random Nonces Across Multiple Nodes

If all nodes share one key and one random nonce space, collision probability must be summed across every nonce generated by all nodes. If each node uses an independent key, collision scope separates per key.

## 14. Scenarios Prone to Nonce Repetition

### 14.1. Process Forking

After `fork()`, the child process inherits a copy of the parent's memory. If the application uses a user-space DRBG and its state is copied verbatim, parent and child can emit identical output sequences.

Good cryptographic libraries detect forks or require state reinitialization. Applications must never copy PRNG state across processes. Prefer OS CSPRNG APIs or fork-aware libraries.

### 14.2. VM Snapshots and Cloning

Snapshots capture both memory and runtime state. Cloning multiple VMs from one snapshot can start instances with identical RNG or counter state.

VM deployment systems must refresh randomness sources after restore/clone and ensure nonce prefixes or keys are never duplicated in colliding ways. Simply using boot timestamps or MAC addresses as prefixes is not a general solution.

### 14.3. Database Rollbacks

A transaction rollback or backup restore can revert a counter to an older value while previously emitted ciphertexts still exist elsewhere. The same key may then reuse nonces.

Counters must be backed by monotonic state or range allocations immune to application rollbacks. Use a new key epoch after a restore if prior nonce state cannot be proven intact.

### 14.4. Counter Wraparound

When a counter reaches its maximum value, never wrap around to 0 under the same key. Stop encrypting with the current key and rotate to a new key safely.

### 14.5. Retries and Resends

If a request times out, an application may retry. Never re-encrypt new plaintext with the old nonce. If retransmitting the exact generated message, save and resend the original ciphertext with its matching nonce; if creating a fresh encryption, allocate a fresh nonce.

## 15. Example of Safe AEAD Usage

An AEAD API typically accepts key, nonce, plaintext, and associated data (AAD), returning ciphertext plus authentication tag. The nonce is usually stored or transmitted with ciphertext so the recipient can decrypt.

Python example using the `cryptography` library:

~~~python
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# Keys must be generated and managed via secure mechanisms.
key = AESGCM.generate_key(bit_length=256)
aead = AESGCM(key)

# 96-bit nonce drawn from the OS randomness source.
nonce = os.urandom(12)
plaintext = b"secret record"
associated_data = b"record-type:v1"

ciphertext_and_tag = aead.encrypt(
    nonce,
    plaintext,
    associated_data,
)

# Store nonce alongside ciphertext; nonce need not be kept secret.
stored_record = nonce + ciphertext_and_tag
~~~

This example illustrates API usage, not a complete key manager or quota enforcer for production. When using 96-bit random nonces, applications must still cap encryptions per key and account for collision probability across all instances sharing a key.

The decryption side extracts the nonce from the record and calls the verify-and-decrypt API:

~~~python
nonce = stored_record[:12]
ciphertext_and_tag = stored_record[12:]

plaintext = aead.decrypt(
    nonce,
    ciphertext_and_tag,
    associated_data,
)
~~~

If ciphertext, tag, nonce, or AAD mismatches, the API must raise an authentication error. Applications must never use partial plaintext or ignore tag failures.

### 15.1. Storing Nonces Alongside Ciphertext

Nonces are not secret and can be stored next to ciphertext. A record may have the structure:

~~~text
version || key_id || nonce || ciphertext || tag
~~~

`key_id` helps select the right key from the keystore. `version` helps parse the format. Critical metadata such as version, key ID, or record type can be placed into AAD to detect tampering. Never trust metadata before authentication if it affects how data is interpreted.

## 16. Nonces Do Not Prevent Replay on Their Own

Sender-side nonce uniqueness and replay protection are two separate requirements.

- Nonce uniqueness prevents one key from encrypting different plaintexts with the same nonce.
- Replay protection prevents an attacker from resending a previously recorded valid ciphertext to repeat an effect.

An old AEAD ciphertext will still pass authentication if replayed verbatim. Receivers need additional protocol state, such as sequence numbers, receive counters, replay windows, or caches of processed message IDs.

### 16.1. Sequence Numbers and Replay Windows

In a communication protocol, the sender can embed a sequence number inside AAD or protected plaintext. The receiver authenticates the message before updating replay state, then rejects already-processed sequence numbers or numbers outside the allowed window.

Never advance receive counters based solely on unauthenticated headers; otherwise, an attacker can send forged sequence numbers to cause the receiver to drop valid messages.

### 16.2. Never Use Nonces as Authentication Secrets

Nonces are usually public. A unique nonce does not prove who sent a message and does not replace AEAD tags, MACs, digital signatures, or peer authentication.

## 17. Key Management and Nonce Lifecycle

A nonce is always scoped to a specific key. When the key changes, the nonce uniqueness scope resets for the new key; however, key rotation must never introduce ambiguity between key generations.

Records should carry a key identifier or key epoch so the receiver picks the right key. Systems must specify:

- Which key is currently used for new encryptions.
- How long old keys are retained for decrypting historical data.
- Which nonce counters belong to each key epoch.
- When to stop encrypting with a key nearing its usage quota.
- How to revoke or disable keys suspected of compromise.

### 17.1. Never Reset Counters While Reusing a Key

If an old key is restored from backup while counters reset, the system can reuse nonces. Therefore, counters and key epochs must be backed up/restored consistently, or a new key must be deployed after any restore where prior nonce state cannot be proven.

### 17.2. Separating Keys by Direction and Purpose

Bidirectional protocols should derive separate keys for send and receive directions, or distinct contexts per direction. This prevents both sides from using the same key-nonce pair when both start sequence numbers from the same initial value.

When deriving subkeys, use a standardized KDF with distinct labels/contexts. Never invent ad-hoc concatenation, XOR, or hashing to construct subkeys.

### 17.3. What Does TLS 1.3 Do?

TLS 1.3 derives separate traffic keys and IVs for each transmission direction. For AEAD cipher suites, the record nonce is formed by XORing the static IV with the sequence number padded to the IV length per protocol rules.

The sequence number increments per record within a traffic key's lifetime. When traffic secrets/keys update, sequence state resets for the new epoch. This illustrates how protocols use structured nonces instead of picking independent random nonces per record.

Applications using TLS do not manage TLS record nonces themselves; the TLS library handles them. However, if an application encrypts payloads separately inside TLS, it still must manage nonces for its own encryption layer.

## 18. Misuse-Resistant Modes and Their Limits

Certain AEAD modes are designed to reduce damage if nonces repeat or are misused:

- **AES-SIV** per RFC 5297.
- **AES-GCM-SIV** per RFC 8452.

These modes are termed nonce-misuse-resistant within the models and bounds of their specifications. They can limit damage compared to standard GCM when nonces repeat.

However:

- Misuse-resistant does not mean nonces can be ignored across all APIs.
- Repeated nonces can still reveal whether two encryptions shared the same plaintext and AAD in deterministic or similar constructions.
- Performance, nonce length, message limits, and library support vary.
- They do not replace key management, peer authentication, or replay protection.

If a system risks nonce state rollback, consider a vetted library's misuse-resistant mode as a mitigation layer while still fixing the root cause of nonce repetition.

## 19. Testing and Monitoring Nonce Allocation

Testing cannot mathematically prove nonces will never collide in every run, yet it catches many implementation flaws.

### 19.1. Scenario Testing

- Generate many nonces concurrently across threads and check for duplicates in the sample.
- Restart processes and verify counters do not step backward.
- Run two instances sharing a key and verify prefixes/counters never overlap.
- Test whether process forks and VM clones duplicate RNG state.
- Simulate database rollbacks or backup restores.
- Test counters near overflow to ensure systems halt or rotate keys before wrapping.
- Verify retries do not encrypt new plaintext with previously used nonces.
- Verify decryption rejects invalid tags and mismatched AAD.

### 19.2. Logging Without Leaking Secrets

Safe fields to log:

- Key ID or key epoch.
- Assigned node ID.
- Counter range or high-water mark.
- Encryption count per key.
- Nonce range allocation failures or counter exhaustion warnings.

Never log secret keys, CSPRNG seeds, or internal DRBG state. Logging public nonces can assist investigations, though sensitive data and system logging policies should be considered.

### 19.3. Detecting Nonce Reuse

If using counters, check monotonicity and detect overlapping range allocations. If using random nonces, collision detection within an observed window can be applied, though never store all nonces indefinitely in an unbounded table.

A duplicate nonce indicator is a critical security event. Never merely log a warning and continue encrypting; lock the affected scope and trigger incident response.

## 20. Incident Response Workflow on Detecting Nonce Reuse

When the same key-nonce pair is found to have been used for multiple distinct plaintexts:

1. **Contain further exposure:** pause new encryptions under the affected key and nonce scope.
2. **Scope the incident:** identify key ID, timeframe, instances, record counts, and emitted data.
3. **Preserve evidence:** retain allocation logs, ciphertexts, and metadata needed for investigation; do not log additional secrets.
4. **Assess impact:** for GCM or ChaCha20-Poly1305, evaluate both plaintext exposure and tag forgery risk; for CTR, evaluate XOR plaintext exposure and data inference.
5. **Rotate keys:** generate a new key securely, advance key epoch, and retire the old key from new encryptions.
6. **Restore uniqueness:** fix counters, prefixes, durable state, or clone/restore procedures.
7. **Inspect affected data:** decide whether re-encryption, record revocation, or recipient notification is required.
8. **Verify:** run restart, concurrency, and multi-node tests before re-enabling encryption flows.

There is no way to “change a nonce” retroactively to restore confidentiality to already-emitted ciphertexts. If data leaked via keystream reuse, key rotation only protects future encryptions.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using ordinary PRNG for keys | Predictable values | Use CSPRNG or library key generation APIs |
| Seeding with timestamp/PID | Small search space and guessable state | Never seed manually; use OS sources |
| Using fixed nonce with AES-GCM | Repeats keystream and breaks authentication | Allocate unique nonces per key |
| Storing counter only in RAM | Restarts can repeat nonces | Persist high-water marks or allocate ranges durably |
| Every node counts from 0 with shared key | Two nodes can pick the same nonce | Unique node prefix, centralized range allocator, or separate keys |
| Restoring snapshot with old key and counter | Can reuse already-emitted nonces | Refresh key/epoch or enforce monotonic state |
| Re-encrypting new plaintext on retry with old nonce | Reuses key-nonce pair | Use a fresh nonce or resend exact old ciphertext |
| Assuming nonces are secret | Flawed protocol design missing authentication | Treat nonces as public metadata; use tag/MAC for authentication |
| Assuming AEAD prevents replay | Old valid messages can be replayed | Use sequence numbers and replay windows |
| Assuming long nonces guarantee uniqueness | State resets can still repeat values | Manage state and per-key limits |

## 22. Safe Design Checklist

When adding encryption to an application or protocol, answer:

1. What is the exact algorithm and AEAD mode?
2. How long is the nonce, and is the requirement unique or unpredictable?
3. Is the nonce generated by CSPRNG or counter?
4. Is the key scope one process, one node, or an entire cluster?
5. Does nonce state persist across restarts, forks, snapshots, and restores?
6. Can multiple threads fetch nonces concurrently?
7. Can counters overflow or roll back?
8. Are encryption counts and total data per key within standard limits?
9. Do retries resend old ciphertext or perform a fresh encryption?
10. Does the receiver have dedicated replay protection?
11. How are key ID and key epoch stored alongside records?
12. Are there mechanisms to detect and respond to nonce reuse?

If nonce uniqueness within a key's scope cannot be proven, change the design before shipping to production. For systems subject to state rollbacks or multi-node execution, this is an architectural requirement, not merely a detail inside one encryption function.

## 23. Self-Check

1. Why does a 256-bit string not necessarily have 256 bits of entropy?
2. How does an ordinary PRNG differ from a CSPRNG?
3. How is a DRBG initialized and how does it generate bits?
4. Why should OS randomness APIs be used?
5. Do nonces and IVs always share the exact same requirements?
6. How does unique differ from unpredictable?
7. Why does reusing a nonce in CTR leak the XOR of two plaintexts?
8. Why does nonce reuse in AES-GCM affect both confidentiality and authentication?
9. How is ChaCha20-Poly1305 affected when a nonce repeats?
10. How does random nonce collision probability scale with generation count?
11. Why must counters be durably persisted before emitting ciphertext?
12. Why must multiple nodes sharing a key coordinate nonces?
13. How can process forks and VM snapshots duplicate RNG state?
14. How does nonce uniqueness differ from replay protection?
15. What principle does TLS 1.3 use to form record nonces?
16. Which risks do misuse-resistant modes reduce, and which problems do they not solve?
17. What steps should be taken when nonce reuse is detected under an active key?

**Answer hints:** Representation length is not entropy; ordinary PRNGs can be predicted from their seed whereas CSPRNGs resist prediction per design model; DRBGs generate bits deterministically from entropy-seeded state; OS APIs handle complex pools and state lifecycle; IV and nonce requirements depend on the mode; unique means non-repeating whereas unpredictable means hard to guess; CTR repeats keystream making ciphertext XOR equal plaintext XOR; GCM repeats keystream and leaks GHASH relationships enabling tag forgery; ChaCha20 repeats keystream and Poly1305 one-time keys; birthday bound scales roughly with the square of `q`; counters must be durable so restarts do not roll back; clusters need global uniqueness scope or separate keys; fork/snapshot copies memory state; replay protection rejects previously accepted valid messages; TLS 1.3 XORs static IV with per-traffic-key sequence numbers; misuse-resistant modes mitigate repeated nonces yet do not replace key management and replay protection; halt encryption under the affected key, investigate, rotate keys, and fix nonce allocation.

## 24. Conclusion

Cryptographic randomness sources supply unpredictable inputs for keys, tokens, and protocol values; applications should use OS or trusted library CSPRNGs rather than ordinary PRNGs or homemade seeds. Nonces need not be secret or random, yet for AES-GCM, ChaCha20-Poly1305, and CTR they must never repeat under the same key. Nonce reuse can leak plaintext XORs and break authentication, which is especially catastrophic for AEAD. Multi-threaded systems, clusters, forks, snapshots, and rollbacks must manage nonces as durable state tied to a key epoch. Sound design combines safe randomness APIs, verifiable counters or nonce strategies, per-key usage limits, replay protection, and an incident response workflow if duplicate nonces are ever detected.
