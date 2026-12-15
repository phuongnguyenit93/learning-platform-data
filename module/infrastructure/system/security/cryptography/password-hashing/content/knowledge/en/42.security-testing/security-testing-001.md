# Test offline cracking resistance

**Test offline cracking resistance** is the process of evaluating how well a set of password hashes resists **offline** password guessing when an attacker has already obtained the password hashes along with their salts and KDF parameters. In this scenario, the attacker does not need to send requests to the login API: they can test candidates on their own machine, GPU, or cluster. Therefore, the application's rate limiting, CAPTCHA, and lockout controls **do not directly limit** the number of guesses against an exposed dump.

This lesson belongs to the **Security Testing** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module focuses on storing and verifying passwords securely against offline guessing risks, distinguishing one-way password hashing from reversible encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, using unique salts, tuning computational cost, upgrading hashes, and protecting the login flow. The goal of this lesson is to build **a controlled, repeatable evaluation that translates into actionable remediation**, rather than merely running a cracking tool and looking at the number of recovered passwords.

> **Principle:** Only test against hashes generated from synthetic accounts/passwords or data explicitly authorized by the organization. Do not use third-party credential dumps, public data breaches, or real user passwords for testing. Keep the corpus and test results in an isolated environment; never record plaintext passwords, full hashes, tokens, or peppers in standard logs or reports.

## 1. What is offline cracking?

When a database is exposed, an attacker may obtain records such as:

```text
account_id | password_hash | scheme | salt/cost metadata
---------------------------------------------------------
1001      | $argon2id$... | argon2id | m/t/p + salt + tag
1002      | $2b$...       | bcrypt   | cost + salt + output
1003      | ...           | scrypt   | N/r/p + salt + digest
1004      | ...           | pbkdf2   | PRF/iterations + salt + digest
```

The attacker picks a candidate password, runs the same algorithm and parameters with the corresponding salt, and compares the result or invokes a verifier. If it matches, they have found the password candidate. This process takes place **without connecting to the application**.

```mermaid
flowchart TD
    A["Password hash database exposed"] --> B["Attacker has hash + salt + KDF metadata"]
    B --> C["Generate candidate password"]
    C --> D["Run KDF with record's salt/cost"]
    D --> E{"Candidate matches?"}
    E -->|Yes| F["Password recovered"]
    E -->|No| G["Try next candidate"]
    G --> C
    F --> H["Potential credential stuffing / account access"]
```

**Salt is not a secret**: an attacker usually obtains it alongside the hash. A unique salt gives each password a distinct output, rendering precomputed rainbow tables far less useful and preventing identical passwords from being directly identified via identical hashes. Salt does not make a candidate harder to guess in terms of entropy.

**KDF cost** is the factor that makes each candidate resource-intensive. Argon2id and scrypt also actively consume memory, increasing costs for specialized hardware. bcrypt and PBKDF2 primarily increase CPU work.

### Online guessing vs. offline cracking

| Property | Online guessing | Offline cracking |
| --- | --- | --- |
| Where candidates are tried | Login/reset API | Attacker's own machine after obtaining hashes |
| App rate limiting | Can restrict attempts | Has no direct effect |
| CAPTCHA/lockout | Can increase attacker cost | Does not apply |
| Attempt speed | Affected by network/server policy | Depends on attacker hardware and KDF |
| Required data | Endpoint and account | Hash, salt, metadata; may also need pepper |
| Primary controls | Rate limiting, MFA, bot defense, risk controls | Strong passwords, suitable KDF/high cost, salt, isolated pepper, and database protection |

A system can defend well against online brute force yet still have weak password hashes vulnerable to offline cracking. Conversely, a strong KDF does not stop an attacker from guessing passwords via the login API if rate limiting is absent.

## 2. Testing objectives and scope

A good test plan answers:

1. **Is the current KDF configured properly?** Scheme, version, cost, salt length, tag length, text profile.
2. **Is the password population easy to guess?** Based on synthetic passwords representative of user selection patterns.
3. **How many legacy records remain?** Low-cost bcrypt, outdated PBKDF2 iterations, plain SHA-1/SHA-256, or deprecated schemes.
4. **What is the assumed attacker budget?** CPU/GPU, duration, number of devices, candidate sources, and whether a pepper is available.
5. **Are the results repeatable?** Tool versions, hardware, dataset, commands/configuration, and seeds are all recorded.
6. **Which remediation has the highest impact?** Raising KDF cost, resetting high-risk cohorts, improving password quality, adding MFA/passkeys, fixing encoding, or retiring old hashes.

### What the test cannot prove

- It cannot prove that "no password can be cracked" simply because a wordlist found no candidates.
- It cannot imply that all real passwords have the same entropy as a synthetic test corpus.
- It cannot take the number of seconds on one GPU and extrapolate directly to an attacker with different hardware.
- It cannot treat rate limiting as an offline cracking control.
- It cannot conclude a KDF is secure merely by picking the name Argon2id; parameters, implementation, and password population all matter.
- It cannot prove a pepper is secure without also inspecting access paths to the secret manager/KMS.

## 3. Threat model and attacker budget

Before running benchmarks, describe the attacker the organization wants to evaluate. Without a clear budget, a "crack rate" number has no comparative meaning.

| Factor | Questions to settle |
| --- | --- |
| Data obtained by attacker | Password hashes only? Salts/costs too? Account metadata? Pepper? |
| Hardware | Commodity CPU, GPU, multi-GPU, cloud instance, or cluster? |
| Time | 1 hour, 24 hours, 7 days, or longer? |
| Candidate source | Common dictionaries, rule mutations, masks, synthetic passwords following policy? |
| Target knowledge | Language, password rules, organization name? Use only approved synthetic info |
| Objective | A single high-value account or crack percentage across the entire population? |
| Pepper | Attacker lacks pepper, or assume the secret itself is compromised? |
| KDF metadata | Full PHC/encoded hashes available or only custom records? |

### Building multiple scenarios

**Scenario A — Database-only exposure:** the attacker has password hashes, salts, and KDF metadata; the pepper remains in KMS/HSM and is not exposed.

**Scenario B — Hash + metadata exposure:** the attacker also has account identifiers, password policy hints, and fields that may aid guessing. Do not put real personal data into the test; simulate it with synthetic data.

**Scenario C — Pepper compromise:** assume the attacker can use the corresponding pepper/key. Evaluate how much protection drops when the independent secret is exposed, along with rotation/reset procedures.

**Scenario D — Legacy migration:** a portion of accounts still uses old bcrypt/PBKDF2/scrypt profiles or deprecated algorithms. Measure each cohort separately to identify high-risk groups.

### Defining the budget

Example of a lab profile:

| Property | Assumed value |
| --- | --- |
| Hardware | 1 test CPU server + 1 authorized lab GPU |
| Duration | 2 hours per profile |
| Corpus | 500 synthetic accounts |
| Candidate sources | Small internal synthetic dictionary, limited rule set, masks matching synthetic policy |
| KDF profiles | Argon2id, bcrypt, scrypt, PBKDF2 with documented parameters |
| Pepper | Separate scenario; by default do not export pepper into the lab |
| Output | Candidate count, crack coverage, elapsed time, resource usage, tool version |

These numbers are only **planning examples**, not a security standard or a guarantee about attacker capabilities.

## 4. Using synthetic data and an isolated environment

Offline cracking tests require a measurable corpus without creating a new copy of real credentials.

### Suitable corpus

- Synthetic passwords generated by the test harness;
- Sample passwords written specifically for the lab that do not overlap with production credentials;
- Intentional password classes: easily guessable, long passphrases, randomly generated, Unicode, synthetic reused patterns;
- Hashes generated by the test harness itself with unique random salts;
- KDF metadata recorded for cross-checking.

### Do not use

- Customer or employee database dumps;
- Leaked credential files downloaded from the internet;
- Personal password manager exports;
- Production logs containing passwords or reset tokens;
- Production peppers/keys;
- Wordlists containing unauthorized personal data.

### Isolation practices

1. Use dedicated test accounts, databases, and KMS;
2. Disable unnecessary outbound network connections;
3. Do not mount production secrets or production backups;
4. Set CPU/RAM quotas and test expiration limits;
5. Encrypt the corpus, hash files, and results;
6. Restrict who can read plaintext test passwords;
7. Delete or retain artifacts according to the approved retention schedule.

**A synthetic test corpus can still be sensitive** if it models internal policies or contains password patterns the organization does not want disclosed. Access control and retention remain necessary.

## 5. Designing a password corpus for evaluation

Do not just generate 500 long random strings and conclude the password policy is strong. You need cohorts representing the many ways users choose passwords.

| Test group | Description example | Objective |
| --- | --- | --- |
| Common/simple | Single words, keyboard walks, simple number patterns | Test baseline dictionary candidates |
| Organization-pattern synthetic | Fake company name + fake year + symbol | Test predictable patterns under synthetic policy |
| Seasonal/date pattern | Fake word + month/year | Measure predictability under common habits |
| Reused-pattern synthetic | Same base pattern with changing suffixes | Evaluate rule-based mutations |
| Passphrase | Multiple independent words of sufficient length | Measure length/entropy benefits |
| Random-generated | Random strings from a CSPRNG | Baseline for high-entropy passwords |
| Unicode | Vietnamese with diacritics, composed/decomposed, emoji | Test encoding/normalization consistency |
| Long input | Exceeding the historical 72-byte bcrypt limit | Test truncation/profile migration |
| Legacy fixture | Hashes created with old costs | Evaluate cohorts needing upgrade |

### Distribution matters more than raw count

The corpus must document the count per group, generation method, and seed (provided the seed contains no secrets). Do not let random-generated strings dominate the corpus if you want to assess real-world user selection risk. Conversely, do not generate only weak passwords, as that produces an overly pessimistic assessment.

### Do not include real passwords in reports

Reports should use:

- Total sample count;
- Count per group;
- Match rate per group;
- Time and candidate count before match;
- Hash profile/KDF policy;
- Non-identifying fixture IDs.

Do not place plaintext candidates, emails, usernames, or full encoded hashes in standard dashboards/reports. If a specific fixture needs debugging, use a synthetic ID and a controlled test store.

## 6. Password entropy and measurement limitations

Entropy describes unpredictability within a distribution model. If a string is generated uniformly from an alphabet of `N` characters with length `L`, the theoretical entropy is:

\[
H = L \log_2(N)\ \text{bits}.
\]

For example, a 16-character string chosen uniformly from 62 characters:

\[
H = 16 \log_2(62) \approx 95.3\ \text{bits}.
\]

This is the entropy **of the assumed generation process**, not a conclusion that every human-chosen 16-character password has 95.3 bits. Users often choose structured patterns; attackers prioritize high-probability candidates rather than testing every string.

### Why composition rules do not prove entropy

A password with uppercase, lowercase, digits, and special characters can still follow a common pattern such as a single word + year + exclamation mark. Attackers use rules and masks to prioritize those patterns. Length, passphrase independence, and generation method matter more than merely counting character classes.

### Evaluating the password corpus

You should analyze:

- Candidate discovery rate by attempt order;
- Which password groups are found early;
- Character length and byte length distributions;
- Repeated patterns across fixtures;
- Ratio of randomly generated vs. human-style passwords;
- Impact of Unicode normalization;
- Password reuse within the synthetic corpus.

**Do not calculate entropy merely by counting character classes present** and treating that bit count as conclusive proof. Document the password generation model and attacker assumptions.

## 7. Comparing KDFs from an offline cracking perspective

KDFs do not make weak passwords uncrackable. They make each candidate more expensive to test.

| Algorithm | Characteristics | Parameters to record | Areas to test |
| --- | --- | --- | --- |
| **Argon2id** | Memory-hard; hybrid variant combining Argon2i and Argon2d memory access patterns | Version, memory cost, time cost, parallelism, salt/tag length | RAM/throughput, PHC profile, verifier bounds |
| **bcrypt** | CPU-hard, exponential cost | Prefix/variant, cost, salt, output | 72-byte input behavior, legacy costs, library behavior |
| **scrypt** | Memory-hard | N, r, p, dkLen, salt | Memory bound, maxmem, format/version |
| **PBKDF2-HMAC** | CPU-hard, iterated PRF | PRF/hash, iterations, dkLen, salt | Iteration count, runtime/GPU throughput, policy compliance |

### Argon2id

Argon2id is typically a good default for new systems when supported by libraries and environments. Memory cost forces an attacker to allocate significant RAM per candidate; time cost increases computational work; parallelism tunes processing lanes. Benchmarks must examine memory bandwidth, RAM/VRAM, and concurrent attempts together.

### bcrypt

bcrypt has a mature ecosystem and a widely used encoded format. Increasing cost raises CPU time sharply. Pay special attention to testing the **72-byte input limit** in many bcrypt implementations and historical builds. Do not silently truncate new passwords or blindly rehash a long candidate when a legacy verifier ignored the tail.

### scrypt

scrypt is a memory-hard KDF. `N` and `r` significantly impact memory and work; `p` affects parallelization and workload. Validate parameters before running the KDF and ensure the implementation enforces a clear memory limit.

### PBKDF2

PBKDF2 is an iterated HMAC KDF, widely supported and suitable in environments with specific compatibility or compliance requirements. It is not memory-hard like Argon2id/scrypt. Always record both the PRF and iteration count, rather than saying "PBKDF2" generically.

### Do not compare cost numbers directly across algorithms

Argon2id `m=65536,t=3`, bcrypt `cost=12`, scrypt `N=32768,r=8,p=1`, and PBKDF2 `600000 iterations` are not on a single shared scale. Compare them via **benchmarks on the same hardware, environment, and budget**, along with an analysis of the attacker's hardware optimization potential.

## 8. Salt, pepper, and test fixture integrity

### Unique salt per hash

Every new password hash needs a unique random salt generated by a **CSPRNG**. The salt is typically stored alongside the encoded hash/metadata and reused during verification. Do not use:

- A single system-wide salt;
- Username or account ID as salt;
- Timestamp, pod ID, or worker ID;
- A fixed salt in production.

In test vectors, a fixed salt may be used to reproduce outputs, but such fixtures belong only in the lab; production must always generate fresh salts.

### Testing salt uniqueness

The test harness should verify:

- Every new record has a salt;
- The salt is non-empty and meets policy length;
- The salt is stored in the expected format;
- Hashing the same password twice produces different outputs due to different salts;
- The verifier still accepts the correct password for each encoded hash.

Do not expect two workers hashing the same password to produce the same hash string. Conversely, if production records share identical salts in bulk, investigate the CSPRNG, code path, and serialization.

### Pepper

A pepper is an optional additional secret; it must reside outside the database and backups containing the hashes, typically in a KMS, HSM, or secret manager. Testing should include at least two scenarios:

1. The attacker has hashes/salts/costs but **does not have the pepper**;
2. Assume the pepper/key is compromised to understand the blast radius and rotation/reset workflow.

Never feed the real production pepper into lab cracking tools or reports. Use a dedicated synthetic key and test access controls and key IDs. If the pepper is lost, the verifier may no longer validate legacy records; a recovery/reset plan must exist.

### Hash format and metadata integrity

An encoded hash is structured input. Tests should detect:

- Scheme/prefix mismatch against metadata columns;
- Unsupported PHC version or parameters;
- Cost exceeding bounds;
- Truncated salt or tag;
- Malformed Base64/encoding;
- Oversized records;
- Unknown schemes;
- Missing or unauthorized pepper key ID.

Do not fall back to SHA-256 or arbitrarily try multiple algorithms if parsing or verification fails.

## 9. Building a simulated attack plan

An offline cracking test can combine multiple candidate strategies. Each strategy represents an attacker assumption; no single wordlist covers everything.

| Strategy | Idea | What to measure |
| --- | --- | --- |
| Dictionary | Try common words/phrases in the lab corpus | Candidate count and match coverage |
| Rule-based mutation | Case variations, numeric suffixes, character substitutions | Pattern classes guessed |
| Mask | Test according to assumed structure/length | Candidate space and throughput |
| Hybrid | Combine words with suffixes/prefixes | Impact of repeated patterns |
| Passphrase candidates | Test structured multi-word phrases in fixtures | Independence and length |
| Random search | Candidates generated over an alphabet/budget | Cost scaling under assumed entropy |
| Legacy cohort | Run separately against older KDF profiles | Accounts/hash policies needing upgrade |

### Attempt order matters

Attackers prioritize high-probability candidates. Therefore, do not just record "tried 10 million candidates"; record the **strategy, ordering, distribution, and budget**. Two campaigns with the same candidate count can yield very different crack coverage.

### Controlling the test budget

- Set maximum time and candidate limits;
- Set CPU/GPU/RAM quotas;
- Stop automatically when the budget is exhausted;
- Avoid running concurrent campaigns that skew benchmark results;
- Do not use cloud GPUs outside the approved scope;
- Record tool versions and configurations;
- Keep candidates/passwords out of terminal history and shell traces.

## 10. Preparing hash fixtures for the lab

A good fixture consists of a **synthetic password**, an **encoded hash generated by the real library**, **policy metadata**, and a **test group label**. Do not hand-craft encoded hashes by concatenating strings to mimic the format.

### Example fixture structure

```json
{
  "fixture_id": "lab-argon2id-0001",
  "cohort": "synthetic-passphrase",
  "scheme": "argon2id",
  "policy_id": "lab-argon2id-v1",
  "text_profile": "nfc-utf8-v1",
  "password_source": "synthetic-generator",
  "created_at": "2026-11-29T00:00:00Z",
  "password_hash": "<generated PHC string>"
}
```

This is an illustrative schema. If a fixture file must store plaintext test passwords for cross-checking, keep it in a **separate encrypted, access-controlled test store**, isolated from the hash input file passed to cracking tools. The hash file used in a campaign only needs the encoded hashes/metadata and synthetic IDs.

### Preserving metadata

For each fixture, store:

- Scheme and version;
- Actual cost parameters;
- Salt length and tag/digest length;
- Text profile/normalization;
- Library and version that generated the hash;
- Synthetic password class;
- KDF creation policy ID;
- Hardware/runtime profile used for benchmarking.

If a parameter changes, create a new profile or version; do not overwrite older results in a way that breaks comparability.

## 11. Separating KDF benchmarks from crack campaigns

There are two distinct questions:

**KDF benchmark:** how many derivations/verifications per second can the server or attacker hardware execute, and under what CPU/RAM/VRAM and concurrency?

**Crack campaign:** given a specific candidate set and budget, how many password fixtures are recovered and how many candidates/how much time were required?

Do not conflate the two results. A KDF benchmark measures computational cost; a crack campaign measures candidate discovery under **a chosen password distribution model and candidate strategy**.

### What a benchmark should record

| Field | Example |
| --- | --- |
| Tool/library version | argon2-cffi version, hashcat version |
| KDF profile | Argon2id m/t/p; bcrypt cost; scrypt N/r/p; PBKDF2 PRF/iterations |
| Hardware | CPU model, core quota, RAM, GPU model/VRAM |
| Runtime | OS, driver, container/cgroup limits |
| Concurrency | 1, 2, 4, 8 operations |
| Warm-up | Iterations discarded before measurement |
| Samples | Number of verify/hash operations measured |
| Statistics | p50, p95, p99, min/max |
| Resource | CPU utilization, RSS/peak memory, throttling |
| Result | ops/sec, latency, errors/timeouts |

### Do not compare benchmarks across different environments

If Argon2id runs inside a container capped at 2 CPUs / 1 GiB RAM while bcrypt runs directly on a 32-core host, the results are not a fair comparison. Run on identical hardware/limits or explicitly document the differences and avoid claiming superiority from raw throughput alone.

### Server and attacker benchmarks have different goals

Servers optimize for secure verification while meeting SLOs. Attackers optimize candidate throughput on their own hardware. GPUs can dramatically accelerate certain KDFs, whereas memory-hard KDFs bottleneck on memory capacity and bandwidth. **Do not use server CPU throughput to extrapolate attacker GPU speed directly.**

## 12. Using testing tools in an approved lab

Common tools such as **Hashcat** or **John the Ripper** can help verify format parsing, run benchmarks, and execute candidate campaigns on synthetic fixtures. Use them only in an approved environment with synthetic hashes generated by your test harness.

### Hashcat

Hashcat supports many hash modes and hardware backends. Mode IDs and format support depend on the installed version and build configuration; **never guess a mode ID from the algorithm name**. Consult the documentation for your exact installed version, confirm fixture parsing, and test a single lab fixture before running the full corpus.

Example benchmark command using a verified mode:

```bash
# Benchmark only supported modes on the lab machine.
hashcat --benchmark --hash-type MODE_ID
```

Replace `MODE_ID` with the verified mode ID from the documentation of the installed version.

Example dictionary campaign command on a **synthetic lab hash file**:

```bash
# lab-hashes.txt contains only fixtures generated by the test team.
# lab-candidates.txt is the approved synthetic candidate corpus.
hashcat --hash-type MODE_ID \
  --attack-mode 0 \
  lab-hashes.txt \
  lab-candidates.txt
```

Replace `MODE_ID` with the verified mode ID; the filenames are examples within the lab directory.

Never put production passwords or hashes on the command line or in shell history. Do not post results containing plaintext candidates to broad-access tickets or dashboards. For lab data, retain only match counts and fixture IDs; if inspecting matched plaintexts is needed to verify a test, use a tightly restricted store.

### John the Ripper

John the Ripper can benchmark supported formats and run wordlists against fixtures. Verify build/format support (e.g., Jumbo builds) and the exact format name; do not manually alter hash strings by stripping metadata just to force tool recognition.

```bash
# Run a benchmark for a verified format on fixtures.
john --test --format=FORMAT_NAME

# Campaign strictly on synthetic fixture files and lab wordlist.
john --format=FORMAT_NAME \
  --wordlist=lab-candidates.txt \
  lab-hashes.txt
```

Replace `FORMAT_NAME` with the verified format name for your build.

### Checking the parser before running a campaign

1. Create a single fixture with a known synthetic password;
2. Verify the fixture using the application's library;
3. Confirm the tool recognizes the exact scheme/format;
4. Run one matching candidate and one non-matching candidate in the lab;
5. Confirm the results match the application's verifier;
6. Run the budgeted campaign;
7. Record the tool version, mode/format, hardware, and candidate strategy.

**If a tool does not support a format**, do not conclude the hash is uncrackable. Record `unsupported_by_tool` and use another appropriate verifier or benchmark.

## 13. Python example: creating and testing Argon2id fixtures

The example below uses `argon2-cffi` to hash **synthetic** passwords and test a small candidate list controlled by the test team. Its purpose is to demonstrate fixture construction and coverage tracking, not to act as a production credential-checking tool.

```python
from time import perf_counter
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

# Synthetic data generated exclusively for the lab.
synthetic_passwords = {
    "lab-001": "LabOnly-Blue-River-2031!",
    "lab-002": "Synthetic-Passphrase-Cedar-Window",
}

# Each hash call automatically generates a fresh salt.
records = {
    fixture_id: hasher.hash(password)
    for fixture_id, password in synthetic_passwords.items()
}

# Synthetic candidate set; never sourced from real accounts or dumps.
candidates = [
    "Welcome123!",
    "LabOnly-Blue-River-2031!",
    "Summer2026!",
    "Synthetic-Passphrase-Cedar-Window",
]

matches = []
attempts = 0
started = perf_counter()

for fixture_id, encoded_hash in records.items():
    for candidate in candidates:
        attempts += 1
        try:
            matched = hasher.verify(encoded_hash, candidate)
        except VerifyMismatchError:
            matched = False
        if matched:
            # Record only the fixture ID; never print candidates or encoded hashes.
            matches.append(fixture_id)
            break

elapsed = perf_counter() - started
print({
    "fixtures": len(records),
    "candidate_count": len(candidates),
    "attempts": attempts,
    "matches": len(matches),
    "matched_fixture_ids": matches,
    "elapsed_seconds": round(elapsed, 3),
})
```

**Note:** the code intentionally embeds synthetic passwords inside a lab script. Do not copy this snippet and swap in a real password list. In a real harness, candidate/fixture secrets should come from a test secret store and never be printed to logs. For larger campaigns, enforce time, candidate count, and concurrency limits.

### Why use verify() instead of hashing and comparing strings?

`hasher.hash(candidate)` typically generates a new salt, so the encoded output differs from the stored hash even when the password is correct. `hasher.verify(stored_hash, candidate)` uses the salt and parameters embedded in the record for verification. The same principle applies to bcrypt, scrypt, and PBKDF2: use the format-aware verifier rather than comparing newly salted raw hashes.

## 14. Measuring meaningful latency and throughput

A campaign should record **timing per profile and concurrency**. Example of measuring repeated fixture verifications:

```python
from time import perf_counter
from statistics import median
from argon2 import PasswordHasher, Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

fixture_password = "LabOnly-Generated-Password-For-Benchmark"
stored = hasher.hash(fixture_password)

# Warm-up to avoid measuring initial setup overhead.
for _ in range(3):
    hasher.verify(stored, fixture_password)

durations = []
for _ in range(30):
    start = perf_counter()
    hasher.verify(stored, fixture_password)
    durations.append(perf_counter() - start)

ordered = sorted(durations)
p50 = median(ordered)
p95 = ordered[int(0.95 * (len(ordered) - 1))]
p99 = ordered[int(0.99 * (len(ordered) - 1))]

print({
    "samples": len(durations),
    "p50_ms": round(p50 * 1000, 2),
    "p95_ms": round(p95 * 1000, 2),
    "p99_ms": round(p99 * 1000, 2),
})
```

This is a minimal measurement; it does not capture concurrency, CPU/RAM, cgroup throttling, or attacker GPU speed. With 30 samples, p95/p99 have limited statistical value; formal benchmarks require larger sample sizes and a stable environment. Do not compare results from different machines without documenting hardware and runtime details.

## 15. Metrics to report

A report can be divided into four categories:

### KDF profile

- Scheme, version, and policy ID;
- Cost parameters;
- Salt/tag length;
- Record count per profile;
- Percentage of legacy/deprecated records;
- Percentage of invalid or unsupported metadata.

### Crack campaign

- Total fixture count;
- Candidate strategy and candidate count;
- Matched fixture count;
- Overall crack coverage and coverage by group;
- Candidate rank/attempt count at match;
- Elapsed time and budget consumed;
- Unmatched fixture count (which does not mean uncrackable).

### Resource benchmark

- p50/p95/p99 KDF latency;
- Candidate verification throughput;
- CPU utilization/throttling;
- RSS/peak RAM;
- GPU/VRAM utilization if used;
- Concurrency, queue wait, and error rate.

### Control effectiveness

- Salt uniqueness/format validation;
- Pepper key separation/access test;
- Cost guard rejection;
- Unsupported/deprecated scheme handling;
- Unicode/text profile consistency;
- Rate limit/MFA/session controls (evaluated separately from offline cracking);
- Remediation owner, due date, and retest status.

### Calculating crack coverage

If there are `N` fixtures and `C` fixtures are matched within the budget:

\[
\text{Crack coverage} = \frac{C}{N}\times 100\%.
\]

For example, 18 out of 500 fixtures matched:

\[
\frac{18}{500}\times 100\%=3.6\%.
\]

The 3.6% figure describes only the tested corpus and candidate budget. It does **not** mean 96.4% of real accounts are safe or uncrackable. Break coverage down by password group, KDF profile, and candidate strategy.

### Candidate rank

If a fixture is found at the 12th candidate, it is likely easier to guess than one found at the 900th candidate. Candidate rank helps reveal **how high-priority the guessed pattern is**, though it depends on wordlist/rule/mask ordering. Document the strategy and order so others can interpret it accurately.

## 16. Comparing KDF profiles under the same budget

To compare Argon2id, bcrypt, scrypt, and PBKDF2:

1. Create password fixtures with identical populations, each hashed with a unique salt per scheme;
2. Select parameters from approved policies/benchmarks for each KDF;
3. Run the same candidate strategies and time/budget on comparable hardware;
4. Measure candidate throughput, resource usage, and crack coverage;
5. Run concurrency tests to determine memory and CPU contention effects;
6. Document tool support limitations for each scheme;
7. Do not treat cost numbers across algorithms as equivalent units.

### Illustrative results table

| Profile | Verify latency p50 | Lab candidate throughput | Estimated RAM/worker | Crack coverage in budget |
| --- | ---: | ---: | ---: | ---: |
| Argon2id lab profile A | 180 ms | 5.5/s | 64 MiB + overhead | 3.6% |
| bcrypt lab profile B | 95 ms | 10.5/s | Lower than memory-hard KDF | 3.6% |
| scrypt lab profile C | 150 ms | 6.7/s | 32 MiB + overhead | 3.6% |
| PBKDF2 lab profile D | 70 ms | 14.2/s | Lower than memory-hard KDF | 3.6% |

**All figures above are illustrative placeholders**, not real benchmark results or cost recommendations. If a candidate strategy finds no difference in a small corpus, that does not prove the KDFs are equivalent. Offline cracking resistance also depends on attacker hardware, memory bandwidth, GPU optimization, password distribution, and specific parameters.

### Fair comparison

Do not lower an algorithm's cost just to match another algorithm's latency. Choose a current policy suited to your threat model and server capacity, then benchmark both **attacker cost** and **verifier cost**. A KDF with lower server latency does not automatically provide better cracking resistance.

## 17. Testing Unicode, byte length, and normalization

A candidate password is a character string; a KDF processes bytes. If two nodes normalize Unicode differently, the same user-visible text can become different byte sequences.

Fixtures should include:

- Vietnamese text with diacritics;
- Composed and decomposed characters (e.g., accented letters represented as a single code point vs. a combining sequence);
- Emoji and non-BMP characters;
- Leading/trailing whitespace;
- Passwords that are long by character count and by byte count;
- Inputs containing null/control characters if policy handles them;
- Passwords exceeding the 72-byte bcrypt limit in legacy profiles.

### Text profiles must be versioned

Records can specify `raw-utf8-v1` or `nfc-utf8-v1` per policy. During verification, apply the exact rule recorded for that record. Never silently introduce new trimming, lowercasing, or normalization to a legacy system without a migration plan.

### Bcrypt 72 bytes

Many bcrypt implementations process at most 72 bytes; behavior for longer inputs may be truncation or rejection depending on the library and version. Tests must identify the system's historical behavior. If two passwords differ only after byte 72 and the legacy verifier treated them as identical, do not blindly rehash a long candidate into a new KDF, as that could turn one of several equivalent strings into the new credential. Instead, require users to set a new password through a verified flow.

## 18. Testing legacy hashes and deprecated algorithms

Offline cracking resistance is not limited to the current policy. A database may still hold multiple historical profiles.

| Legacy profile | Risk to evaluate | Action |
| --- | --- | --- |
| Plain SHA-256/SHA-1(password) | Extremely fast, trivial candidate testing | Prioritize migration/reset; block new creation |
| MD5 or other fast hashes | Extremely fast, unsuitable for password storage | Retire according to migration plan |
| Low-cost bcrypt | Lower CPU work than current policy | Rehash after successful verification or reset by risk |
| Low-iteration PBKDF2 | Fewer HMAC rounds than current policy | Upgrade iterations after verification while preserving PRF/metadata |
| Old scrypt profile | Low memory/work or unvalidated parameters | Validate, benchmark, and migrate |
| Legacy Argon2i/Argon2d | Review threat model/implementation/version | Transition to Argon2id per policy |
| Unknown custom record format | Possible encoding/cost bugs or lost metadata | Verify adapter; require reset if safe verification is impossible |

### Uncracked does not mean legacy is safe

A short budgeted campaign failing to find candidates does not turn plain SHA-256 into a safe password KDF. **Fast algorithms still allow attackers to try vastly more candidates** outside the lab budget. Classify risk based on algorithm properties and the threat model, not solely on the number of matches in a single run.

### Migration cannot re-hash old hashes

Upgrading a password hash requires a properly verified candidate password to generate a new hash under the current policy. You cannot take an old encoded hash string, hash it with Argon2id, and call that a password upgrade. If users do not log in for long periods, apply reset/recovery flows based on risk policy.

## 19. Testing pepper and key separation

If the system uses a pepper, verify both design effectiveness and access controls:

1. The password hash database does not contain the raw pepper;
2. Records reference the required key ID/version if the design format calls for it;
3. The auth service only has permission to use the key for its intended purpose, not key administration permissions;
4. Backups, analytics, and CI tests do not contain the production pepper;
5. Rotation supports verifying legacy records during the transition window;
6. KMS outage or missing key fails closed rather than omitting the pepper;
7. Key compromise has an appropriate reset/rehash playbook.

### Two scenarios must be reported separately

**DB-only compromise:** the attacker has encoded hashes/salts/costs without the pepper. Test results must explicitly state this assumption.

**DB + pepper compromise:** the attacker has both. Do not credit the pepper's protection in conclusions when assuming the secret itself was obtained.

Do not deliberately export the production pepper to "simulate" it in cracking tools. Use a dedicated synthetic key in the lab and state the scenario assumptions clearly.

## 20. Remediating based on results

A good test report specifies concrete actions rather than stopping at crack coverage numbers.

| Finding | Typical priority | Remediation |
| --- | --- | --- |
| Fast hashes like SHA-256/MD5 | Critical | Migrate/reset, block new creation, handle potential exposure |
| KDF cost below policy | High | Rehash after verification or reset; update creation policy |
| Predictable password corpus | High | Improve password guidance, blocklist common passwords, encourage passphrases/password managers, MFA |
| Shared/non-random salts | High | Fix CSPRNG/serialization, migrate affected records |
| Pepper stored with database | High | Separate secret, establish rotation/recovery plan |
| Unclear bcrypt input truncation | High | Establish legacy semantics, avoid blind rehash, reset as needed |
| Cross-node Unicode mismatch | High | Define explicit text profile, add cross-runtime test vectors |
| Unguarded KDF metadata | High | Validate before KDF, bound memory/iterations |
| Unverifiable legacy records | Cohort-dependent | Verified recovery/reset; never fall back to fast hashes |
| Non-reproducible benchmark | Medium | Standardize hardware/tools/dataset/budget and rerun |

### Prioritize by exposure level

If an actual hash dump was stolen, remediation goes beyond raising the cost for new hashes. Assess **exposed historical passwords**, password reuse, active sessions, refresh tokens, MFA, and other data in the dump. You may need to revoke sessions, force resets for high-risk accounts, and monitor for credential stuffing.

## 21. Reporting results and retesting

A test report should follow a clear structure:

### Executive summary

- Objectives and scope;
- Brief conclusions under the threat model;
- Key findings;
- Impact on users and systems;
- Prioritized recommendations.

### Methodology

- Synthetic corpus and password groups;
- KDF profile/version/cost;
- Tool/library versions;
- Hardware/runtime;
- Candidate strategies;
- Budget/timebox;
- Pepper assumptions;
- Coverage and latency calculation methods.

### Results

- Fixture count and match count;
- Coverage by cohort;
- Candidate rank/attempt count by group;
- Throughput and resource usage;
- Legacy profiles;
- Metadata/encoding/salt validation;
- Limitations and unsupported tool formats.

### Remediation

- Finding;
- Severity/risk rationale;
- Owner;
- Action;
- Due date;
- Rollback/compatibility plan;
- Retest evidence.

### Do not disclose plaintexts in reports

Never record discovered candidates or passwords in executive summaries, general tickets, or dashboards. If administrators need to act on a specific fixture, use the fixture ID and a dedicated secret-handling process. Never include raw hashes or peppers in screenshots.

### Retesting after changes

After raising KDF cost or tightening password policy:

1. Generate a new corpus using the same generation method;
2. Keep an invariant fixture subset for regression comparison;
3. Generate new hashes under the new policy with fresh salts;
4. Run the same attacker budget and candidate strategies;
5. Benchmark server verification latency and resource capacity;
6. Verify legacy migration and cross-version verification;
7. Compare crack coverage, candidate rank, throughput, and p95/p99;
8. Clearly distinguish improvements from KDF changes vs. password population changes.

Do not compare hash outputs directly across runs because new salts change outputs; compare **policy metadata and verification behavior**.

## 22. Practical scenario: hash audit finds easily guessable legacy cohort

**Hypothetical scenario:** the security team creates 500 lab accounts. 300 fixtures use the current Argon2id profile, 100 use an old bcrypt cost, 70 use low PBKDF2 iterations, and 30 use plain SHA-256 from a legacy application. Passwords come from four cohorts: common-pattern synthetic, passphrase, random-generated, and Unicode.

After a two-hour campaign on authorized lab hardware:

| Cohort | Fixtures | Matched in budget | Notes |
| --- | ---: | ---: | --- |
| Argon2id current | 300 | 4 | Matches concentrated in common-pattern synthetic |
| bcrypt legacy | 100 | 17 | Higher candidate speed than current profile in lab |
| PBKDF2 legacy | 70 | 14 | Low iterations increased candidate throughput |
| Plain SHA-256 | 30 | 26 | Fast hash, critical risk |

**All figures are completely synthetic**, intended solely to illustrate analysis. You cannot extrapolate a real-world crack rate for any organization from this table.

### Analyzing the results

1. Plain SHA-256 requires immediate migration/reset priority because it is not an appropriate password KDF, even if a few fixtures did not match.
2. Legacy bcrypt/PBKDF2 must be categorized by cost, not algorithm name alone; prioritize upgrading after verification or resetting high-risk accounts.
3. Argon2id current still had 4 matched fixtures: a KDF cannot compensate for overly predictable passwords.
4. Passphrases and random-generated cohorts should be analyzed separately; do not collapse everything into one overall percentage.
5. Unicode fixtures must be verified cross-runtime to ensure identical byte profiles.
6. If the pepper was unexposed in the DB-only scenario, state this assumption explicitly in the report; run a separate pepper-compromise scenario using a synthetic key.

### Remediation plan

**Step 1:** block all code paths creating new plain SHA-256 password hashes and deploy a controlled verifier/migration path.

**Step 2:** set Argon2id as the current creation policy based on server benchmarks and capacity; retain a legacy verifier allowlist during the migration window.

**Step 3:** rehash bcrypt/PBKDF2 after successful password verification using fresh salts and CAS; never hash old hash strings.

**Step 4:** reset accounts that cannot be safely verified, have ambiguous input truncation, or belong to high-exposure groups.

**Step 5:** improve password guidance, blocklist common passwords, and encourage password managers/passphrases; deploy MFA/passkeys.

**Step 6:** protect backups/peppers, audit hash read permissions, and revoke sessions if dump exposure is suspected.

**Step 7:** retest with the same budget and candidate strategies while verifying login latency, RAM, and worker capacity.

### Discussion questions

1. Why do 4 cracked fixtures in the Argon2id cohort not automatically prove the Argon2id cost is wrong?
2. Why does plain SHA-256 require migration even if the test budget did not crack all of them?
3. How do you separate improvements due to the KDF from improvements due to the password population?
4. When should you rehash on login vs. require a password reset?
5. If the pepper was not exposed in a DB-only scenario, what assumptions must be documented in the report?
6. Why must you retest both offline cracking resistance and server-side latency/resources after increasing cost?

## 23. Testing checklist and self-assessment questions

### Test plan checklist

- [ ] Is there a threat model specifying attacker-accessible data, hardware, time, candidate sources, and pepper assumptions?
- [ ] Are only synthetic passwords/hashes or explicitly authorized data used?
- [ ] Does the corpus include common-pattern, passphrase, random, Unicode, long input, and legacy fixtures?
- [ ] Are distribution, generation method, non-secret seeds, and fixture IDs documented?
- [ ] Were hashes generated using the real library, unique CSPRNG salts, and accurate metadata?
- [ ] Are online guessing and offline cracking kept separate, without counting rate limits into the offline budget?
- [ ] Were Argon2id, bcrypt, scrypt, and PBKDF2 tested with full profiles/parameters?
- [ ] Are raw cost numbers avoided when comparing directly across algorithms?
- [ ] Are CPU/GPU/RAM/VRAM and p50/p95/p99 benchmarked on documented hardware/runtime?
- [ ] Are candidate strategies and bounded budgets reproducible?
- [ ] Were tool support/formats/modes verified so unsupported formats are not mistaken for uncrackable?
- [ ] Were salt uniqueness, text profiles, Unicode, and bcrypt 72-byte behavior tested?
- [ ] Is pepper separation assumed and are production secrets kept out of the lab?
- [ ] Are record cost/size guards enforced before KDF, and do unknown/deprecated schemes fail closed?
- [ ] Are crack campaign results separated from KDF benchmarks?
- [ ] Do reports contain only aggregate data and fixture IDs, with no plaintexts, raw hashes, tokens, or peppers?
- [ ] Are severity, owner, due date, remediation, and retest plans included?
- [ ] After migration, were cross-version verification, CAS, session/revocation, and worker capacity tested?
- [ ] If a real hash dump is exposed, is there a risk-based playbook for resets, session revocation, and notification?
- [ ] Do the corpus, outputs, temporary files, and tool artifacts have proper retention and deletion controls?

### Self-check questions

1. How does offline cracking differ from online guessing?
2. Why does rate limiting fail to stop an attacker from testing hashes from a database dump?
3. What does a salt protect against, and what does it not protect against?
4. Why does a wordlist finding zero passwords not prove a password cannot be cracked?
5. How does the theoretical entropy of a random string differ from a human-chosen password?
6. Why are Argon2id and scrypt called memory-hard?
7. Which primary resource do bcrypt cost and PBKDF2 iterations impact?
8. Why should you not directly compare Argon2id m/t/p against bcrypt cost or PBKDF2 iterations?
9. How does a pepper differ from a salt, and where should it be managed?
10. Why does a password corpus need multiple groups instead of only random strings?
11. What does a 3.6% crack coverage in a lab test mean, and what does it fail to prove?
12. Why must hardware, tool versions, candidate strategies, and budgets be recorded?
13. Does a tool reporting an unsupported format mean the hash is secure?
14. Why must bcrypt 72-byte input behavior be tested against the library's history?
15. Why must Unicode normalization be included in fixtures?
16. When is rehash-on-login appropriate, and why should you never hash an old encoded hash?
17. If a pepper is exposed alongside a backup, how does the threat model assumption change?
18. Why must raising KDF cost involve benchmarking both attacker resistance and server capacity?
19. Which metrics must be included in a report so another team can reproduce the test?
20. After finding weak passwords in fixtures, what remediations beyond raising KDF cost should be considered?

**Key takeaway:** Testing offline cracking resistance must evaluate the **password population, KDF profile, and attacker budget** together. Argon2id/scrypt raise costs via memory-hardness; bcrypt/PBKDF2 increase CPU work; unique CSPRNG salts ensure every record has its own salt; a pepper adds value only when protected independently. Use a synthetic corpus, bounded campaigns, reproducible benchmarks, aggregate reporting, and concrete remediation. Never let a single wordlist run or a low crack percentage create a false sense of security. Combine an appropriate KDF, strong passwords/passphrases, MFA/passkeys, database/backup protection, and a migration process to reduce the risk of stolen password hashes.
