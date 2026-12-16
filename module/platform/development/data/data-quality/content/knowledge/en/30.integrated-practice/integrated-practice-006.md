# Normalizing and Matching Duplicate Customer Profiles

## Learning Objectives

This is an **integrated practice** lesson for the **DATA_QUALITY** module. An organization often receives customer profiles across CRM, web, mobile app, and in-store POS systems; the same person appears multiple times due to accented vs unaccented names, phone numbers formatted with country codes, uppercase email addresses, or secondary account creation. Conversely, **two different people can share a contact number**, household address, or name. Merging solely on a single field risks **incorrectly merging two distinct individuals**, corrupting access permissions, purchase history, customer analytics, and exposing personal data.

This lesson constructs a workflow from **profiling → normalization → candidate-pair generation → matching and verification → clustering → survivorship governance → monitoring and remediation**, mapped onto all six quality dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Learners practice with **PostgreSQL and Java 17**, including evidence tracking, metric contracts, golden oracles, fault injections, `AUTO`/`REVIEW`/`REJECT` decisions, and publication gates.

After completing this lesson, you will be able to:

1. Identify the **grain of a source profile, real-person identity, candidate pair, and entity cluster**.
2. Distinguish **duplicate deliveries**, **multiple profiles for the same person**, and **different people sharing an attribute**.
3. Define normalization rules for **Unicode/Vietnamese names, emails, and phone numbers**, preserving raw values and normalization policy versions.
4. Design **blocking keys** and inspect candidate recall alongside the risk of missed matches when blocking is overly strict.
5. Combine signals across **verified email/phone, name, and date of birth**, enforcing hard-contradiction checks; never auto-merge solely on a shared unverified phone.
6. Separate **`AUTO_MATCH` / `HUMAN_REVIEW` / `REJECT`** while handling missing evidence and privacy rules.
7. Compute pairwise TP/FP/FN/TN, precision/recall, and measure **cluster purity, over-merge, and under-merge**.
8. Recognize why a **false merge** is typically far costlier than temporarily keeping two profiles separate.
9. Construct a golden fixture of 12 profiles, 7 real people, 66 total pairs, 6 true duplicate pairs, and 8 candidates.
10. Implement complete SQL and Java 17 covering normalization, candidate evaluation, pair decisions, union-find clustering, and an oracle.
11. Establish survivorship rules selecting surviving values **by source trustworthiness and timestamps**, never blindly picking "latest" or erasing provenance.
12. Design manifests, replay/idempotency, review queues, rollback/splits, privacy-safe evidence, and operational runbooks.

> **Principle:** **Normalizing for comparison never means altering original source truth.** A candidate pair is not a confirmed match; a matched pair does not guarantee the entire cluster is valid. Every merge decision requires reproducible evidence, confidence/state, ownership, and the ability to split back apart on a false merge.

## 1. Problem Definition and Data Contract

### 1.1. Different Kinds of “Duplicates”

| Phenomenon | Example | Interpretation |
|---|---|---|
| **Duplicate delivery** | Same `event_id` delivered twice | Deduplicate by event identity/version without multiplying business effects |
| **Duplicate profile** | Two distinct `profile_id`s for one person | Entity resolution; eligible for policy-governed linking |
| **Household/shared contact** | Two people sharing one phone number | Does not imply the same person |
| **Similar-looking name** | Two people named “Nguyễn Văn An” | Insufficient proof; requires corroborating signals |
| **Changed contact** | One person updates email or phone | Track field-level history and verified effective timestamps |
| **Conflicting identity** | Matching email yet trusted DOBs differ | Hard contradiction; block auto-merge or investigate |
| **Duplicate entity after retry** | Re-running merge job spawns a fresh `cluster_id` | Idempotency / identity governance defect |
| **False merge** | Wrongly merging two people and needing unmerge | Incident requiring audit, cluster split, and downstream rebuild |

**Profile ID** keys the source record; **entity ID** represents the resolved person under a decision version; **gold entity ID** is an independent label reserved strictly for testing. Never leak gold entity IDs into production blocking or matching features (**label leakage**).

### 1.2. Input Data Contract

~~~text
data_product          customer_identity_resolution
source_snapshot       CUST-S1
source_final          true
raw_record_grain      1 row per profile_id per source snapshot
expected_profile_ids  C001 through C012 (independent manifest)
normalization_policy  CUST-NORM-V1
matching_policy       CUST-MATCH-V1
cluster_policy        CUST-CLUSTER-V1
review_policy         CUST-REVIEW-V1
evaluation_as_of      2026-11-20T12:00:00Z
name                  Unicode human-readable; normalized for comparison
email                 raw value + verified flag from trusted source
phone                 raw value + verified flag from trusted source
birth_date            ISO date, validated by source
source_system         CRM, WEB, APP, POS
evidence              immutable source ref/verified attestation
forbidden             auto merging on unverified shared phone alone
~~~

Production sources must verify **`source_final`, identity set, duplicate profile IDs, schema version, consent/access policy, key ownership, and freshness** prior to entity resolution. The lesson dataset is synthetic, using **`example.test`** email domains and no real customers.

### 1.3. Formulas and Acceptance Criteria

When 12 profile rows represent 7 people, the surplus profiles relative to a one-profile-per-person model is **12 − 7 = 5**; however, **5 is not the number of duplicate pairs**.

Total unordered pairs across 12 records:

\[
\binom{12}{2}=\frac{12\cdot11}{2}=66.
\]

Given gold group sizes **3, 2, 2, 1, 1, 2, 1**, the positive pairs count is:

\[
\binom{3}{2}+\binom{2}{2}+\binom{2}{2}
+\binom{2}{2}=3+1+1+1=6.
\]

There remain **60 negative pairs**. “Duplicate extra profiles” = 5, “true pairwise links” = 6, and “distinct real entities” = 7 are **three metrics at three distinct grains**.

### 1.4. Decision States

| State | Meaning | Cluster Effect |
|---|---|---|
| **AUTO_MATCH** | Strong evidence, zero conflicts, policy permits | Union after cluster-level guard |
| **HUMAN_REVIEW** | Similarity signals present yet proof insufficient | Hold from union; route to review queue/SLA |
| **REJECT** | Insufficient evidence or hard contradiction | Do not union; record reason |
| **UNKNOWN_SOURCE** | Unfinalized source, redacted data, or lookup error | HOLD/retry/secure proof; never auto-match |
| **ERROR/NOT_RUN** | Matcher or control failed to complete | Block publication; never assume zero issues |
| **REVIEW_APPROVED** | Reviewer confirms same individual | Union in new version while keeping reviewer evidence |
| **REVIEW_DENIED** | Reviewer confirms distinct individuals | Cannot-link constraint / negative evidence |

**`REJECT` due to contradiction** differs fundamentally from **`REJECT` due to absent signals**; explicit reason codes separate hard negatives from low-evidence candidates.

## 2. Fixture of 12 Profiles and Independent Ground Truth

### 2.1. Source Profiles

| ID | System | Display Name | Email (verified?) | Phone (verified?) | Birth Date |
|---|---|---|---|---|---|
| C001 | CRM | Nguyễn Văn An | an.nguyen@example.test (Y) | +84 912 345 678 (Y) | 1990-04-12 |
| C002 | APP | NGUYEN VAN AN | AN.NGUYEN@EXAMPLE.TEST (Y) | 0912-345-678 (Y) | 1990-04-12 |
| C003 | POS | Nguyen Van An | NULL (N) | 0912 345 678 (Y) | 1990-04-12 |
| C004 | CRM | Trần Thị Bình | binh.tran@example.test (Y) | +84 987 654 321 (Y) | 1985-09-02 |
| C005 | WEB | TRAN THI BINH | NULL (N) | 0987 654 321 (Y) | 1985-09-02 |
| C006 | CRM | Lê Minh Châu | chau.le@example.test (N) | NULL (N) | 1993-02-20 |
| C007 | APP | LE MINH CHAU | CHAU.LE@EXAMPLE.TEST (N) | NULL (N) | 1993-02-20 |
| C008 | CRM | Phạm Quốc Dũng | dung.pham@example.test (Y) | 0933 444 555 (Y) | 1988-07-07 |
| C009 | POS | Hoàng Mai | mai.hoang@example.test (Y) | 0966 777 888 (Y) | 1994-12-01 |
| C010 | CRM | Võ Thu Hà | ha.vo@example.test (Y) | 0900 000 001 (N) | 1991-01-15 |
| C011 | WEB | VO THU HA | HA.VO@EXAMPLE.TEST (Y) | +84 900 000 001 (N) | 1991-01-15 |
| C012 | POS | Đặng Kim Lan | lan.dang@example.test (Y) | 0900-000-001 (N) | 1976-03-09 |

**Y/N** represents attribute verification status in this fixture. Production requires trusted verification proof and effective timestamps; a raw client-submitted boolean is insufficient. C010, C011, and C012 share a phone number **not verified as personal contact ownership**, forming an intentional false-merge trap.

### 2.2. Independent Gold Entities

| Gold person | Profiles | Profile count | True pairs |
|---|---|---:|---:|
| E-A | C001, C002, C003 | 3 | 3 |
| E-B | C004, C005 | 2 | 1 |
| E-C | C006, C007 | 2 | 1 |
| E-D | C008 | 1 | 0 |
| E-E | C009 | 1 | 0 |
| E-F | C010, C011 | 2 | 1 |
| E-G | C012 | 1 | 0 |
| **Total** | **12** | **12** | **6** |

Gold IDs exist solely for **verification and lesson exercises**. Production systems require human-audited gold labels sampled from independent authorities with explicit confidence, sampling designs, and freeze cutoffs rather than omniscient truth.

### 2.3. Expected Pipeline Outcomes

| Stage | Outcome | Explanation |
|---|---|---|
| Input profiles | **12** | 12 distinct profile IDs, source FINAL |
| Gold entities | **7** | E-A through E-G |
| All pairs | **66** | 12 choose 2 |
| True-match pairs | **6** | 3+1+1+1 |
| Candidate pairs | **8** | Email/phone blocking |
| Candidate true pairs | **6** | Candidate recall = 6/6 |
| Candidate false pairs | **2** | C010–C012, C011–C012 sharing phone |
| **AUTO_MATCH** | **5** | Strong verified evidence |
| **HUMAN_REVIEW** | **1** | C006–C007, unverified email |
| **REJECT** | **2** | Shared unverified phone, conflicting name/DOB |
| Clusters after AUTO | **8** | 4 effective union operations |
| Clusters after review APPROVED | **7** | Reviewer verifies C006–C007 |
| Published changes | **None yet** | Subject to approval, DQ gate, and downstream sync |

“100% blocking recall” describes only the 6 positive pairs in this **fixture**, never guaranteeing production recall. False candidate pairs cause zero false auto-merges as long as the `REJECT` rules fire correctly.

## 3. Non-Destructive Normalization

### 3.1. Vietnamese Names

Transforms used purely to **build search/matching keys**:

1. Unicode **NFD** normalization, stripping combining diacritical marks per policy.
2. Explicit mapping **đ/Đ → d/D**.
3. Lowercase using `Locale.ROOT`.
4. Trim and collapse whitespace.
5. Keep **`raw_name`** separate; never overwrite it.
6. Record **`normalization_policy_version`** so evaluations replay identically.

~~~text
"Nguyễn Văn An"  → "nguyen van an"
"NGUYEN VAN AN"  → "nguyen van an"
"Trần Thị Bình"  → "tran thi binh"
"Lê Minh Châu"   → "le minh chau"
"Võ Thu Hà"      → "vo thu ha"
"Đặng Kim Lan"   → "dang kim lan"
~~~

Matching accent-stripped names provides only a **candidate hint**, never proof of identity. Distinct people share names, people legally change names, and transliteration varies by locale. Never auto-merge on `normalized_name` equality alone.

### 3.2. Email

For this fixture, comparison uses **trim + lowercase**. However, **never automatically strip plus-aliases (`+tag`), strip dots, collapse domains, or rewrite aliases** using provider-specific assumptions. Email local-part semantics depend on the mail provider; the fixture assumes case-insensitive matching is policy-approved for these sources.

- Keep raw email immutable alongside token kind, verified status, and proof reference.
- **`AN.NGUYEN@EXAMPLE.TEST`** normalizes to **`an.nguyen@example.test`**.
- NULL email indicates **missing evidence**, never converted to literal string `"null"` or a shared key.
- Matching unverified emails yield **candidates and review**, insufficient for auto-merging.
- Even verified matching emails still require DOB/name corroboration, hard-contradiction checks, and access boundaries.

### 3.3. Vietnamese Phone Numbers

The fixture models mobile patterns **`0[35789]XXXXXXXX`** (10 digits) or **`84[35789]XXXXXXXX`** (11 digits) after stripping separators, normalizing to **`0xxxxxxxxx`**. This is **not a full E.164 parser** nor a guarantee covering every valid Vietnamese phone number.

~~~text
"+84 912 345 678" → "0912345678"
"0912-345-678"    → "0912345678"
"+84 987 654 321" → "0987654321"
"0987 654 321"    → "0987654321"
"+84 900 000 001" → "0900000001"
"0900-000-001"    → "0900000001"
~~~

Retain verification flags and trusted attestations for phone ownership. Shared household phones, recycled numbers, proxy contacts, or call-center lines **do not uniquely identify one person**. Unparseable phones must emit **`INVALID_PHONE_FORMAT`** with raw evidence without dropping the profile from the population.

### 3.4. Normalization Anti-Patterns to Avoid

- Never join **NULL to NULL** as a match signal. Converting `COALESCE(email, '')` before joining creates massive false matches.
- Never rely on **`SELECT DISTINCT *`** to “cure” duplicate customers: one person's profiles vary across columns while distinct people share contact values.
- Never overwrite `raw_name`/`email`/`phone` with normalized keys; original values are mandatory for audit and UI display.
- Never leak raw PII into general logs or dashboards; production prefers **keyed HMAC / tokenization** with strict key governance and access controls.
- Never trust a client-supplied verified boolean without trusted verification proof and versioning.
- Never silently mutate diacritic rules; version normalization policies and re-evaluate on a fresh snapshot.

## 4. Blocking, Matching, and Reason-Coded Decisions

### 4.1. Key-Based Blocking Is Not Auto-Merging

A candidate pair forms whenever **two distinct profile IDs** share at least one **non-NULL** normalized key:

\[
\operatorname{candidate}(a,b)=
(e_a=e_b\ne\mathrm{NULL})\lor(p_a=p_b\ne\mathrm{NULL}).
\]

Emit canonical ordering **`a.profile_id < b.profile_id`** to avoid symmetric duplicates. In this fixture:
- Email: C001–C002, C006–C007, C010–C011.
- Phone: three E-A pairs (C001/C002/C003), C004–C005, and three pairs across C010/C011/C012.
- Deduplicated union produces **8 pairs**.

Blocking reduces pairwise comparisons from **66 down to 8** (an **87.88% reduction = 58 pairs pruned**). Yet if two profiles for the same person changed both email and phone, blocking misses them; measure **candidate recall against golden sampled positives** across cohorts and contact-change histories.

### 4.2. Policy `CUST-MATCH-V1`

Once blocking emits a candidate pair:

1. **Hard contradiction:** if both trusted DOBs exist and differ, or an identity authority holds a cannot-link, **never AUTO-merge**. In this fixture, return **`REJECT / DOB_CONFLICT`**.
2. **`AUTO_MATCH`** when **`normalized_name` matches, `DOB` matches and is non-NULL**, AND either:
   - normalized email matches **with both `email_verified=true`**, OR
   - normalized phone matches **with both `phone_verified=true`**.
3. **`HUMAN_REVIEW`** when name and DOB match while relying solely on an **unverified email/phone** block (e.g., C006–C007), routing to a reviewer with external proof.
4. **`REJECT`** when a shared contact lacks corroborating name/DOB support; log the explicit reason rather than just labeling non-match.
5. **`UNKNOWN_SOURCE`** when the source isn't `FINAL`, evidence is missing/redacted, or lookup/matcher services fail; never rewrite uncertainty into “clean REJECT”.

This policy is **deliberately conservative**, not a universal identity law. Names, DOBs, and verified contacts remain vulnerable to typos or account takeover; production requires trusted evidence authorities and conflict workflows.

### 4.3. Eight Candidate Decisions

| Pair | Evidence | Decision | Reason |
|---|---|---|---|
| C001–C002 | Verified email + phone, name + DOB | **AUTO_MATCH** | `VERIFIED_EMAIL_AND_PHONE` |
| C001–C003 | Verified phone, name + DOB | **AUTO_MATCH** | `VERIFIED_PHONE` |
| C002–C003 | Verified phone, name + DOB | **AUTO_MATCH** | `VERIFIED_PHONE` |
| C004–C005 | Verified phone, name + DOB | **AUTO_MATCH** | `VERIFIED_PHONE` |
| C006–C007 | Matching unverified email, name + DOB | **HUMAN_REVIEW** | `UNVERIFIED_EMAIL_REVIEW` |
| C010–C011 | Verified email, name + DOB | **AUTO_MATCH** | `VERIFIED_EMAIL` |
| C010–C012 | Shared unverified phone, differing name/DOB | **REJECT** | `DOB_CONFLICT` |
| C011–C012 | Shared unverified phone, differing name/DOB | **REJECT** | `DOB_CONFLICT` |

**C010–C012 and C011–C012** are false candidates correctly `REJECT`ed — **not false-positive auto-merges**. The fixture treats DOB as trusted; if DOB is unverified, outcomes should reflect evidence state rather than asserting unfounded hard rejections.

### 4.4. Cluster-Level Guards and Transitivity

Sameness of personhood is an equivalence relation, yet **pairwise scores may fail transitivity**. Both A–B and B–C might score high while A–C holds a trusted **cannot-link**. Uniting A, B, C would false-merge the entire cluster. Before every union:
- Check cannot-links across **all cross-cluster member pairs**, not just the newly proposed edge.
- Verify DOB, identity authority, tenant/business boundaries, and effective-time conflicts.
- Accept only `AUTO_MATCH` / `REVIEW_APPROVED` edges backed by source/review evidence and policy versions.
- Persist merge events, before/after cluster membership, and rollback/split pointers.

Five AUTO edges execute **4 union operations**, since the third edge of triangle `(C001, C002, C003)` merges already-connected components. Starting from 12 profiles yields **8 clusters after AUTO**. Reviewer approval on C006–C007 executes one more union, reaching **7 clusters**.

## 5. Multi-Grain Evaluation

### 5.1. Candidate Blocking

Out of 66 pairs, 6 are true and 60 are negative. Blocking yields 8 candidates (**6 true, 2 false**):

\[
\mathrm{CandidateRecall}=\frac{6}{6}=100\%,
\qquad
\mathrm{CandidatePrecision}=\frac{6}{8}=75\%.
\]

75% candidate precision is **not** auto-merge precision. Blocking simply shrinks the search space; the matcher still evaluates every candidate.

### 5.2. `AUTO_MATCH` Before Human Review

Treating only `AUTO_MATCH` as predicted positive while `HUMAN_REVIEW` stays pending:

| | Gold Same Person | Gold Different People |
|---|---:|---:|
| Predicted AUTO | **TP 5** | **FP 0** |
| Not AUTO (incl. REVIEW) | **FN 1** | **TN 60** |

\[
\mathrm{AutoPrecision}=\frac{5}{5}=100\%,
\qquad
\mathrm{AutoRecall}=\frac{5}{6}\approx83.33\%.
\]

Labeling the REVIEW pair an FN applies strictly to **auto-only binary scoring**; operational workflows preserve an **abstention / review queue**, reporting `pending=1` separately. **100% precision over 5 fixture pairs proves nothing about production accuracy.**

### 5.3. After Independent Review

An authorized reviewer confirms C006–C007 belong to the same person via external proof beyond the unverified email, emitting **`REVIEW_APPROVED`** in a new run/version. Synthetic final score: **TP 6, FP 0, FN 0, TN 60** — 100% precision/recall within this fixture, never to be extrapolated as deployment capability.

### 5.4. Clusters, Over-Merge, and Under-Merge

| Metric | After AUTO | After Review | Gold |
|---|---:|---:|---:|
| Cluster count | **8** | **7** | 7 |
| Successful unions | **4** | **5** | 5 |
| Implied true pairs in same cluster | **5** | **6** | 6 |
| False cross-person pairs | **0** | **0** | 0 |
| Under-merged gold groups | **1** | **0** | 0 |

One bad union linking C010 and C012 **after C010–C011 already merged** pulls C012 into cluster E-F and generates **2 false-positive pairwise relationships**, not just 1 bad edge. Enforce global cluster constraints and maintain split/rollback readiness.

### 5.5. Six Dimensions of DATA_QUALITY

| Dimension | Appropriate Check |
|---|---|
| **Completeness** | Are all 12 expected IDs, per-source required fields, and partitions present? |
| **Validity** | Do emails/phones, DOBs, source enums, and verification proofs match valid contracts? |
| **Accuracy** | Do linked pairs match real individuals per independent reviewer/identity evidence? |
| **Consistency** | Do DOB, name, contact, and reference states contradict across sources? |
| **Uniqueness** | Are there 12 distinct profile IDs, 7 post-review entity clusters, and zero false merges? |
| **Timeliness** | Is the snapshot `FINAL`, review within SLA, verification fresh, and late fixes tracked? |

**Multiple accounts for one person are not always an error** when products permit household, multi-role, or multi-tenant accounts; consult the business identity contract to decide between logical linking and physical merging.

## 6. PostgreSQL: Fixture Setup, Source Snapshot, and Manifest

All SQL in Sections 6–9 targets **PostgreSQL**, using `TEMP` tables/views within a single session without external extensions. Synthetic data uses the **`example.test`** domain; never run demos on live customer databases.

### 6.1. Independent Manifest and Source State

~~~sql
CREATE TEMP TABLE dq_match_snapshot (
    snapshot_id text PRIMARY KEY,
    source_final boolean NOT NULL,
    normalization_version text NOT NULL,
    match_policy_version text NOT NULL,
    evaluated_at timestamptz NOT NULL
);

INSERT INTO dq_match_snapshot VALUES (
    'CUST-S1',true,'CUST-NORM-V1','CUST-MATCH-V1',
    '2026-11-20 12:00:00+00'
);

CREATE TEMP TABLE dq_match_expected_ids (
    snapshot_id text NOT NULL,
    profile_id text NOT NULL,
    PRIMARY KEY(snapshot_id,profile_id)
);

INSERT INTO dq_match_expected_ids
SELECT 'CUST-S1','C' || lpad(n::text,3,'0')
FROM generate_series(1,12) AS n;
~~~

The manifest pre-declares **C001..C012**, never derived from received actual rows. Production requires trusted expected **business ID sets / partition inventories**: two sets both having `COUNT=12` can still carry different identities.

### 6.2. Raw Source of 12 Profiles

~~~sql
CREATE TEMP TABLE dq_match_profiles (
    profile_id text PRIMARY KEY,
    source_system text NOT NULL,
    raw_name text NOT NULL,
    raw_email text,
    email_verified boolean NOT NULL,
    raw_phone text,
    phone_verified boolean NOT NULL,
    birth_date date NOT NULL,
    source_updated_at timestamptz NOT NULL
);

INSERT INTO dq_match_profiles VALUES
('C001','CRM','Nguyễn Văn An',
 'an.nguyen@example.test',true,
 '+84 912 345 678',true,
 '1990-04-12','2026-11-20 08:00:00+00'),

('C002','APP','NGUYEN VAN AN',
 ' AN.NGUYEN@EXAMPLE.TEST ',true,
 '0912-345-678',true,
 '1990-04-12','2026-11-20 09:00:00+00'),

('C003','POS','Nguyen Van An',
 NULL,false,'0912 345 678',true,
 '1990-04-12','2026-11-20 10:00:00+00'),

('C004','CRM','Trần Thị Bình',
 'binh.tran@example.test',true,
 '+84 987 654 321',true,
 '1985-09-02','2026-11-20 08:05:00+00'),

('C005','WEB','TRAN THI BINH',
 NULL,false,'0987 654 321',true,
 '1985-09-02','2026-11-20 08:55:00+00'),

('C006','CRM','Lê Minh Châu',
 'chau.le@example.test',false,
 NULL,false,
 '1993-02-20','2026-11-20 08:10:00+00'),

('C007','APP','LE MINH CHAU',
 'CHAU.LE@EXAMPLE.TEST',false,
 NULL,false,
 '1993-02-20','2026-11-20 09:10:00+00'),

('C008','CRM','Phạm Quốc Dũng',
 'dung.pham@example.test',true,
 '0933 444 555',true,
 '1988-07-07','2026-11-20 08:20:00+00'),

('C009','POS','Hoàng Mai',
 'mai.hoang@example.test',true,
 '0966 777 888',true,
 '1994-12-01','2026-11-20 08:30:00+00'),

('C010','CRM','Võ Thu Hà',
 'ha.vo@example.test',true,
 '0900 000 001',false,
 '1991-01-15','2026-11-20 08:40:00+00'),

('C011','WEB','VO THU HA',
 'HA.VO@EXAMPLE.TEST',true,
 '+84 900 000 001',false,
 '1991-01-15','2026-11-20 09:40:00+00'),

('C012','POS','Đặng Kim Lan',
 'lan.dang@example.test',true,
 '0900-000-001',false,
 '1976-03-09','2026-11-20 09:50:00+00');
~~~

### 6.3. Pre-Normalization Data Profiling

~~~sql
SELECT
    count(*) AS physical_rows,
    count(DISTINCT profile_id) AS distinct_ids,
    count(*) FILTER (
        WHERE raw_email IS NULL OR btrim(raw_email)=''
    ) AS missing_emails,
    count(*) FILTER (
        WHERE raw_phone IS NULL OR btrim(raw_phone)=''
    ) AS missing_phones,
    count(*) FILTER (WHERE email_verified)
        AS verified_emails,
    count(*) FILTER (WHERE phone_verified)
        AS verified_phones
FROM dq_match_profiles;
~~~

Expected: **12 rows, 12 IDs, 2 missing emails (C003/C005), 2 missing phones (C006/C007), 8 verified emails, and 7 verified phones**.

### 6.4. Versioned SQL Canonicalization

To avoid installing extensions, this example uses PostgreSQL **`translate()`** for *precomposed* Vietnamese characters in the fixture. This illustrative SQL **does not cover all Unicode normalization forms or locales**; production requires parity tests against Java's canonicalization library or a shared versioned normalization service.

~~~sql
CREATE TEMP VIEW dq_match_normalized AS
WITH base AS (
    SELECT
        p.*,
        regexp_replace(
            btrim(
                translate(
                    lower(p.raw_name),
                    'àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ',
                    'aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd'
                )
            ),
            '[[:space:]]+',' ','g'
        ) AS norm_name,
        CASE
            WHEN p.raw_email IS NULL
              OR btrim(p.raw_email)=''
            THEN NULL
            ELSE lower(btrim(p.raw_email))
        END AS norm_email,
        regexp_replace(
            coalesce(p.raw_phone,''),
            '[^0-9]','','g'
        ) AS phone_digits
    FROM dq_match_profiles AS p
)
SELECT
    profile_id,source_system,raw_name,raw_email,
    email_verified,raw_phone,phone_verified,
    birth_date,source_updated_at,
    norm_name,norm_email,
    CASE
        WHEN phone_digits ~ '^84[35789][0-9]{8}$'
            THEN '0' || substr(phone_digits,3)
        WHEN phone_digits ~ '^0[35789][0-9]{8}$'
            THEN phone_digits
        ELSE NULL
    END AS norm_phone
FROM base;
~~~

~~~sql
SELECT
    profile_id,norm_name,norm_email,norm_phone,
    email_verified,phone_verified,birth_date
FROM dq_match_normalized
ORDER BY profile_id;
~~~

Expected canonical keys: C001/C002/C003 share **`nguyen van an`**, phone **`0912345678`**; C004/C005 share **`tran thi binh`**, phone **`0987654321`**; C006/C007 share **`le minh chau`**, email **`chau.le@example.test`**, `phone=NULL`; C010/C011 share **`vo thu ha`**, email **`ha.vo@example.test`**; C010/C011/C012 share unverified **`0900000001`**.

### 6.5. Source Population Gate

~~~sql
CREATE TEMP VIEW dq_match_source_guard AS
WITH expected AS (
    SELECT count(*)::integer AS expected_count
    FROM dq_match_expected_ids
    WHERE snapshot_id='CUST-S1'
),
observed AS (
    SELECT
        count(*)::integer AS observed_count,
        count(DISTINCT profile_id)::integer
            AS distinct_count
    FROM dq_match_profiles
),
missing AS (
    SELECT count(*)::integer AS missing_count
    FROM dq_match_expected_ids AS m
    WHERE m.snapshot_id='CUST-S1'
      AND NOT EXISTS (
          SELECT 1
          FROM dq_match_profiles AS p
          WHERE p.profile_id=m.profile_id
      )
),
extra AS (
    SELECT count(*)::integer AS extra_count
    FROM dq_match_profiles AS p
    WHERE NOT EXISTS (
        SELECT 1
        FROM dq_match_expected_ids AS m
        WHERE m.snapshot_id='CUST-S1'
          AND m.profile_id=p.profile_id
    )
)
SELECT
    s.snapshot_id,s.source_final,
    e.expected_count,
    o.observed_count,o.distinct_count,
    m.missing_count,x.extra_count,
    CASE
        WHEN NOT s.source_final
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN e.expected_count<>12
          OR o.observed_count<>e.expected_count
          OR o.distinct_count<>o.observed_count
          OR m.missing_count>0
          OR x.extra_count>0
            THEN 'BLOCKED_SOURCE_POPULATION'
        ELSE 'READY_FOR_MATCHING'
    END AS source_gate
FROM dq_match_snapshot AS s
CROSS JOIN expected AS e
CROSS JOIN observed AS o
CROSS JOIN missing AS m
CROSS JOIN extra AS x
WHERE s.snapshot_id='CUST-S1';
~~~

~~~sql
SELECT * FROM dq_match_source_guard;
~~~

Expected: **`expected=12 / observed=12 / distinct=12 / missing=0 / extra=0 / READY_FOR_MATCHING`**. An execution failure, unfinalized partition, or unverified schema/reference must return **`ERROR`/`UNKNOWN`/`HOLD`**, never assuming `READY` solely because a SQL query completed without raising an error.

## 7. PostgreSQL: Candidate Pairs and Reason-Coded Decisions

### 7.1. Generating Candidates via Normalized Email or Phone

~~~sql
CREATE TEMP VIEW dq_match_candidate_features AS
SELECT
    a.profile_id AS left_id,
    b.profile_id AS right_id,
    (
        a.norm_email IS NOT NULL
        AND a.norm_email=b.norm_email
    ) AS email_same,
    (
        a.norm_phone IS NOT NULL
        AND a.norm_phone=b.norm_phone
    ) AS phone_same,
    (
        a.norm_name IS NOT NULL
        AND a.norm_name=b.norm_name
    ) AS name_same,
    (
        a.birth_date IS NOT NULL
        AND a.birth_date=b.birth_date
    ) AS dob_same,
    (
        a.birth_date IS NOT NULL
        AND b.birth_date IS NOT NULL
        AND a.birth_date<>b.birth_date
    ) AS dob_conflict,
    (a.email_verified AND b.email_verified)
        AS both_email_verified,
    (a.phone_verified AND b.phone_verified)
        AS both_phone_verified
FROM dq_match_normalized AS a
JOIN dq_match_normalized AS b
  ON a.profile_id<b.profile_id
 AND (
      (a.norm_email IS NOT NULL
       AND a.norm_email=b.norm_email)
   OR (a.norm_phone IS NOT NULL
       AND a.norm_phone=b.norm_phone)
 );
~~~

This join executes **blocking**, never auto-merging profiles. A single shared unverified phone across 1,000 profiles would generate \(1000\times999/2\) pairs; production requires managing key skew, capping/overflow evidence, decomposing large blocks, and tracking candidate recall rather than silently discarding pairs.

### 7.2. Reason-Coded Classification Policy

~~~sql
CREATE TEMP VIEW dq_match_pair_decisions AS
SELECT
    f.*,
    CASE
        WHEN f.dob_conflict
            THEN 'REJECT'
        WHEN f.name_same AND f.dob_same
         AND (
              (f.email_same AND f.both_email_verified)
           OR (f.phone_same AND f.both_phone_verified)
         )
            THEN 'AUTO_MATCH'
        WHEN f.name_same AND f.dob_same
            THEN 'HUMAN_REVIEW'
        ELSE 'REJECT'
    END AS decision,
    CASE
        WHEN f.dob_conflict
            THEN 'DOB_CONFLICT'
        WHEN f.name_same AND f.dob_same
         AND f.email_same AND f.both_email_verified
         AND f.phone_same AND f.both_phone_verified
            THEN 'VERIFIED_EMAIL_AND_PHONE'
        WHEN f.name_same AND f.dob_same
         AND f.phone_same AND f.both_phone_verified
            THEN 'VERIFIED_PHONE'
        WHEN f.name_same AND f.dob_same
         AND f.email_same AND f.both_email_verified
            THEN 'VERIFIED_EMAIL'
        WHEN f.name_same AND f.dob_same
         AND f.email_same
            THEN 'UNVERIFIED_EMAIL_REVIEW'
        WHEN f.name_same AND f.dob_same
         AND f.phone_same
            THEN 'UNVERIFIED_PHONE_REVIEW'
        ELSE 'INSUFFICIENT_EVIDENCE'
    END AS reason_code,
    'CUST-MATCH-V1'::text AS policy_version,
    'CUST-S1'::text AS source_snapshot_id
FROM dq_match_candidate_features AS f;
~~~

~~~sql
SELECT
    left_id,right_id,email_same,phone_same,
    name_same,dob_same,
    both_email_verified,both_phone_verified,
    decision,reason_code
FROM dq_match_pair_decisions
ORDER BY left_id,right_id;
~~~

Expected: **8 rows**: `AUTO_MATCH` for C001–C002, C001–C003, C002–C003, C004–C005, C010–C011; `HUMAN_REVIEW` for C006–C007; `REJECT` for C010–C012 and C011–C012.

### 7.3. Counting Decision Reasons

~~~sql
SELECT
    decision,reason_code,count(*) AS pairs
FROM dq_match_pair_decisions
GROUP BY decision,reason_code
ORDER BY decision,reason_code;
~~~

Expected:

~~~text
AUTO_MATCH    VERIFIED_EMAIL_AND_PHONE   1
AUTO_MATCH    VERIFIED_PHONE             3
AUTO_MATCH    VERIFIED_EMAIL             1
HUMAN_REVIEW  UNVERIFIED_EMAIL_REVIEW    1
REJECT        DOB_CONFLICT               2
~~~

Total **1+3+1+1+2 = 8**; the 5/8 AUTO ratio differs from 5/5 pairwise precision because gold labels are absent at this operational stage.

## 8. PostgreSQL: Independent Oracle, Review, and Precision/Recall

### 8.1. Gold Entity Labels Isolated From the Matcher

~~~sql
CREATE TEMP TABLE dq_match_gold_entities (
    profile_id text PRIMARY KEY,
    gold_person_id text NOT NULL
);

INSERT INTO dq_match_gold_entities VALUES
('C001','E-A'),('C002','E-A'),('C003','E-A'),
('C004','E-B'),('C005','E-B'),
('C006','E-C'),('C007','E-C'),
('C008','E-D'),
('C009','E-E'),
('C010','E-F'),('C011','E-F'),
('C012','E-G');

CREATE TEMP VIEW dq_match_gold_positive_pairs AS
SELECT
    a.profile_id AS left_id,
    b.profile_id AS right_id
FROM dq_match_gold_entities AS a
JOIN dq_match_gold_entities AS b
  ON a.profile_id<b.profile_id
 AND a.gold_person_id=b.gold_person_id;
~~~

**Gold labels never enter blocking or matching.** This acts purely as an independent fixture oracle. Production requires audited reference labels sampling both positives and negatives, with evidence proving reviewers did not simply rubber-stamp model suggestions.

### 8.2. Checking Blocking Recall

~~~sql
SELECT
    (SELECT count(*)
     FROM dq_match_profiles) AS profiles,
    (SELECT count(DISTINCT gold_person_id)
     FROM dq_match_gold_entities) AS gold_entities,
    (SELECT count(*)
     FROM dq_match_gold_positive_pairs) AS true_pairs,
    (SELECT count(*)
     FROM dq_match_candidate_features) AS candidates,
    (SELECT count(*)
     FROM dq_match_gold_positive_pairs AS g
     JOIN dq_match_candidate_features AS c
       ON g.left_id=c.left_id
      AND g.right_id=c.right_id) AS true_candidates;
~~~

Expected: **`profiles=12`, `gold_entities=7`, `true_pairs=6`, `candidates=8`, `true_candidates=6`**. Candidate precision 6/8 = 75% and candidate recall 6/6 = 100% over the fixture.

### 8.3. Per-Pair Golden Outcomes with Reasons

~~~sql
CREATE TEMP TABLE dq_match_golden_decisions (
    left_id text NOT NULL,
    right_id text NOT NULL,
    expected_decision text NOT NULL,
    expected_reason text NOT NULL,
    PRIMARY KEY(left_id,right_id)
);

INSERT INTO dq_match_golden_decisions VALUES
('C001','C002','AUTO_MATCH','VERIFIED_EMAIL_AND_PHONE'),
('C001','C003','AUTO_MATCH','VERIFIED_PHONE'),
('C002','C003','AUTO_MATCH','VERIFIED_PHONE'),
('C004','C005','AUTO_MATCH','VERIFIED_PHONE'),
('C006','C007','HUMAN_REVIEW','UNVERIFIED_EMAIL_REVIEW'),
('C010','C011','AUTO_MATCH','VERIFIED_EMAIL'),
('C010','C012','REJECT','DOB_CONFLICT'),
('C011','C012','REJECT','DOB_CONFLICT');

CREATE TEMP VIEW dq_match_golden_decision_mismatches AS
SELECT
    coalesce(g.left_id,a.left_id) AS left_id,
    coalesce(g.right_id,a.right_id) AS right_id,
    g.expected_decision,a.decision,
    g.expected_reason,a.reason_code
FROM dq_match_golden_decisions AS g
FULL JOIN dq_match_pair_decisions AS a
  ON g.left_id=a.left_id
 AND g.right_id=a.right_id
WHERE g.expected_decision IS DISTINCT FROM a.decision
   OR g.expected_reason IS DISTINCT FROM a.reason_code;
~~~

~~~sql
SELECT *
FROM dq_match_golden_decision_mismatches
ORDER BY left_id,right_id;
~~~

Expected: **0 rows**. The `FULL JOIN` catches both expected pairs dropped by normalization/blocking changes and unexpected new pairs outside the golden baseline rather than merely checking counts.

### 8.4. Review Ledger Independent of Gold

An authorized reviewer verified **C006/C007 belong to the same person** using independent proof beyond the unverified email. Review decisions are entered explicitly, **never reading gold labels to auto-approve**:

~~~sql
CREATE TEMP TABLE dq_match_review_ledger (
    left_id text NOT NULL,
    right_id text NOT NULL,
    review_decision text NOT NULL CHECK (
        review_decision IN ('APPROVED','DENIED')
    ),
    reviewer_role text NOT NULL,
    evidence_ref text NOT NULL,
    reviewed_at timestamptz NOT NULL,
    review_policy_version text NOT NULL,
    PRIMARY KEY(left_id,right_id)
);

INSERT INTO dq_match_review_ledger VALUES (
    'C006','C007','APPROVED',
    'identity-reviewer',
    'evidence://synthetic-review/C006-C007',
    '2026-11-20 12:30:00+00',
    'CUST-REVIEW-V1'
);
~~~

An `APPROVED` review decision feeds **a new entity-graph revision**; never `UPDATE` the prior `AUTO` run's output. Production requires reviewer authorization, proof pointers, confidence scores, and audit/unmerge support when mistakes occur.

### 8.5. Pairwise Scores Across All 66 Pairs

~~~sql
CREATE TEMP VIEW dq_match_all_pair_predictions AS
SELECT
    a.profile_id AS left_id,
    b.profile_id AS right_id,
    (ga.gold_person_id=gb.gold_person_id)
        AS same_person_gold,
    (d.decision='AUTO_MATCH') IS TRUE
        AS auto_positive,
    (
        (d.decision='AUTO_MATCH')
        OR (
            d.decision='HUMAN_REVIEW'
            AND r.review_decision='APPROVED'
        )
    ) IS TRUE AS post_review_positive
FROM dq_match_profiles AS a
JOIN dq_match_profiles AS b
  ON a.profile_id<b.profile_id
JOIN dq_match_gold_entities AS ga
  ON ga.profile_id=a.profile_id
JOIN dq_match_gold_entities AS gb
  ON gb.profile_id=b.profile_id
LEFT JOIN dq_match_pair_decisions AS d
  ON d.left_id=a.profile_id
 AND d.right_id=b.profile_id
LEFT JOIN dq_match_review_ledger AS r
  ON r.left_id=a.profile_id
 AND r.right_id=b.profile_id;
~~~

~~~sql
CREATE TEMP VIEW dq_match_pair_scores AS
SELECT
    count(*) FILTER (
        WHERE same_person_gold AND auto_positive
    ) AS auto_tp,
    count(*) FILTER (
        WHERE NOT same_person_gold AND auto_positive
    ) AS auto_fp,
    count(*) FILTER (
        WHERE same_person_gold AND NOT auto_positive
    ) AS auto_fn,
    count(*) FILTER (
        WHERE NOT same_person_gold AND NOT auto_positive
    ) AS auto_tn,
    count(*) FILTER (
        WHERE same_person_gold AND post_review_positive
    ) AS final_tp,
    count(*) FILTER (
        WHERE NOT same_person_gold AND post_review_positive
    ) AS final_fp,
    count(*) FILTER (
        WHERE same_person_gold AND NOT post_review_positive
    ) AS final_fn,
    count(*) FILTER (
        WHERE NOT same_person_gold AND NOT post_review_positive
    ) AS final_tn
FROM dq_match_all_pair_predictions;
~~~

~~~sql
SELECT * FROM dq_match_pair_scores;
~~~

Expected: **AUTO TP 5 / FP 0 / FN 1 / TN 60; FINAL TP 6 / FP 0 / FN 0 / TN 60**. These pairwise metrics cover **all 66 pairs** against synthetic gold labels. Production evaluation also requires tracking **review abstentions, cluster-level co-membership impacts, confidence intervals, and labeled-negative coverage**.

### 8.6. Golden Assertions for Expected Counts

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_match_gold_entities)=12
         AND (SELECT count(*)
              FROM dq_match_gold_positive_pairs)=6
         AND (SELECT count(*)
              FROM dq_match_candidate_features)=8
         AND (SELECT count(*)
              FROM dq_match_pair_decisions
              WHERE decision='AUTO_MATCH')=5
         AND (SELECT count(*)
              FROM dq_match_pair_decisions
              WHERE decision='HUMAN_REVIEW')=1
         AND (SELECT count(*)
              FROM dq_match_pair_decisions
              WHERE decision='REJECT')=2
         AND (SELECT count(*)
              FROM dq_match_golden_decision_mismatches)=0
         AND (SELECT auto_tp FROM dq_match_pair_scores)=5
         AND (SELECT auto_fp FROM dq_match_pair_scores)=0
         AND (SELECT auto_fn FROM dq_match_pair_scores)=1
         AND (SELECT final_tp FROM dq_match_pair_scores)=6
         AND (SELECT final_fp FROM dq_match_pair_scores)=0
        THEN 'PASS_GOLDEN_MATCHING_FIXTURE'
        ELSE 'FAIL_GOLDEN_MATCHING_FIXTURE'
    END AS result;
~~~

**`PASS_GOLDEN_MATCHING_FIXTURE` does not authorize publishing a production data product.** It only verifies that fixture queries match oracle expectations. Release gates must still validate quality rules, source finality, consent, reviewer evidence, cluster safety, and downstream contracts.

## 9. PostgreSQL: Clustering, Conflict Guards, and Gating

### 9.1. Connected Components From AUTO Edges

Use a recursive CTE with **`UNION` distinct** to prevent infinite cycles across triangles such as `(C001, C002, C003)`.

~~~sql
CREATE TEMP VIEW dq_match_auto_clusters AS
WITH RECURSIVE reach(root_id,profile_id) AS (
    SELECT profile_id,profile_id
    FROM dq_match_profiles
    UNION
    SELECT
        r.root_id,
        CASE
            WHEN e.left_id=r.profile_id THEN e.right_id
            ELSE e.left_id
        END
    FROM reach AS r
    JOIN dq_match_pair_decisions AS e
      ON e.decision='AUTO_MATCH'
     AND (
         e.left_id=r.profile_id
         OR e.right_id=r.profile_id
     )
)
SELECT
    profile_id,min(root_id) AS cluster_anchor
FROM reach
GROUP BY profile_id;
~~~

~~~sql
SELECT
    cluster_anchor,
    array_agg(profile_id ORDER BY profile_id) AS members,
    count(*) AS profiles
FROM dq_match_auto_clusters
GROUP BY cluster_anchor
ORDER BY cluster_anchor;
~~~

Expected **8 clusters**: (C001, C002, C003), (C004, C005), (C006), (C007), (C008), (C009), (C010, C011), (C012). Five AUTO edges produce only 4 effective unions because the triangle's third edge connects already-joined members.

### 9.2. Graph After Reviewed Decisions

~~~sql
CREATE TEMP VIEW dq_match_final_edges AS
SELECT
    left_id,right_id,
    'AUTO_MATCH'::text AS edge_source
FROM dq_match_pair_decisions
WHERE decision='AUTO_MATCH'
UNION ALL
SELECT
    d.left_id,d.right_id,
    'REVIEW_APPROVED'::text
FROM dq_match_pair_decisions AS d
JOIN dq_match_review_ledger AS r
  ON r.left_id=d.left_id
 AND r.right_id=d.right_id
WHERE d.decision='HUMAN_REVIEW'
  AND r.review_decision='APPROVED';
~~~

~~~sql
CREATE TEMP VIEW dq_match_final_clusters AS
WITH RECURSIVE reach(root_id,profile_id) AS (
    SELECT profile_id,profile_id
    FROM dq_match_profiles
    UNION
    SELECT
        r.root_id,
        CASE
            WHEN e.left_id=r.profile_id THEN e.right_id
            ELSE e.left_id
        END
    FROM reach AS r
    JOIN dq_match_final_edges AS e
      ON e.left_id=r.profile_id
      OR e.right_id=r.profile_id
)
SELECT
    profile_id,min(root_id) AS cluster_anchor
FROM reach
GROUP BY profile_id;
~~~

~~~sql
SELECT
    cluster_anchor,
    array_agg(profile_id ORDER BY profile_id) AS members,
    count(*) AS profiles
FROM dq_match_final_clusters
GROUP BY cluster_anchor
ORDER BY cluster_anchor;
~~~

Expected **7 clusters**, anchored at C001, C004, C006, C008, C009, C010, C012. **`MIN(profile_id)`** serves solely as a temporary fixture label. Production requires stable surrogate entity IDs with versioned mappings so incoming records or cluster splits never silently mutate business identities.

### 9.3. Cluster-Wide Date-of-Birth Conflict Guard

~~~sql
CREATE TEMP VIEW dq_match_cluster_conflicts AS
SELECT
    a.profile_id AS left_id,
    b.profile_id AS right_id,
    ca.cluster_anchor,
    a.birth_date AS birth_left,
    b.birth_date AS birth_right
FROM dq_match_normalized AS a
JOIN dq_match_normalized AS b
  ON a.profile_id<b.profile_id
JOIN dq_match_final_clusters AS ca
  ON ca.profile_id=a.profile_id
JOIN dq_match_final_clusters AS cb
  ON cb.profile_id=b.profile_id
 AND cb.cluster_anchor=ca.cluster_anchor
WHERE a.birth_date IS NOT NULL
  AND b.birth_date IS NOT NULL
  AND a.birth_date<>b.birth_date;
~~~

~~~sql
SELECT * FROM dq_match_cluster_conflicts;
~~~

Expected: **0 rows**. This verifies DOB consistency only. Two distinct individuals can still share DOB, name, and contacts; production also needs **authoritative cannot-link constraints**, privacy/tenant boundaries, and reviewer audits.

### 9.4. Review Completeness and Lineage

~~~sql
CREATE TEMP VIEW dq_match_review_guard AS
SELECT
    (
        SELECT count(*)
        FROM dq_match_pair_decisions AS d
        WHERE d.decision='HUMAN_REVIEW'
          AND NOT EXISTS (
              SELECT 1
              FROM dq_match_review_ledger AS r
              WHERE r.left_id=d.left_id
                AND r.right_id=d.right_id
          )
    ) AS pending_reviews,
    (
        SELECT count(*)
        FROM dq_match_review_ledger AS r
        WHERE NOT EXISTS (
            SELECT 1
            FROM dq_match_pair_decisions AS d
            WHERE d.left_id=r.left_id
              AND d.right_id=r.right_id
              AND d.decision='HUMAN_REVIEW'
        )
    ) AS unauthorized_review_edges;
~~~

Until the reviewer resolves C006–C007, **`pending=1`** and only 8 clusters form. Inserting an `APPROVED` row for a `REJECT`ed pair must never bypass policy.

### 9.5. Operational Gate Independent of Gold Truth

~~~sql
CREATE TEMP VIEW dq_match_operational_gate AS
SELECT
    CASE
        WHEN (SELECT source_gate
              FROM dq_match_source_guard)
             <> 'READY_FOR_MATCHING'
            THEN (SELECT source_gate
                  FROM dq_match_source_guard)
        WHEN EXISTS (
            SELECT 1 FROM dq_match_profiles
            WHERE (raw_email IS NOT NULL
                   AND btrim(raw_email)='')
               OR (raw_phone IS NOT NULL
                   AND btrim(raw_phone)='')
        )
            THEN 'BLOCKED_INVALID_SOURCE_FIELDS'
        WHEN EXISTS (
            SELECT 1
            FROM dq_match_normalized
            WHERE norm_name IS NULL OR norm_name=''
               OR (raw_phone IS NOT NULL
                   AND norm_phone IS NULL)
        )
            THEN 'BLOCKED_NORMALIZATION'
        WHEN (SELECT unauthorized_review_edges
              FROM dq_match_review_guard)>0
            THEN 'BLOCKED_UNAUTHORIZED_REVIEW'
        WHEN (SELECT pending_reviews
              FROM dq_match_review_guard)>0
            THEN 'HOLD_REVIEW_PENDING'
        WHEN EXISTS (
            SELECT 1 FROM dq_match_cluster_conflicts
        )
            THEN 'BLOCKED_CLUSTER_CONFLICT'
        ELSE 'READY_FOR_GOVERNANCE_REVIEW'
    END AS gate_state;
~~~

~~~sql
SELECT * FROM dq_match_operational_gate;
~~~

Expected: **`READY_FOR_GOVERNANCE_REVIEW`**. This is **not a publication release**: consent, tenant/access boundaries, identity authority, field-level survivorship, downstream permissions, checker health, sign-offs, and privacy checks still govern publication. Gold labels **never appear** in the operational gate.

### 9.6. Cluster Oracle and Two-Point-in-Time Audit

~~~sql
SELECT
    (SELECT count(DISTINCT cluster_anchor)
     FROM dq_match_auto_clusters) AS auto_clusters,
    (SELECT count(DISTINCT cluster_anchor)
     FROM dq_match_final_clusters) AS final_clusters,
    (SELECT count(*)
     FROM dq_match_cluster_conflicts) AS conflicts,
    (SELECT count(*)
     FROM dq_match_golden_decision_mismatches)
        AS decision_oracle_mismatches;
~~~

Expected: **`auto_clusters=8 / final_clusters=7 / conflicts=0 / decision_oracle_mismatches=0`**. **Reaching cluster count = 7 does not prove accuracy**: an over-merge and an under-merge can cancel out in cluster counts. Verify set membership and pairwise oracles.

~~~text
graph_snapshot=CUST-GRAPH-R1
source_snapshot=CUST-S1
rule_version=CUST-MATCH-V1
included_edges=5_AUTO
pending_review=1
clusters=8
state=HOLD_REVIEW_PENDING

graph_snapshot=CUST-GRAPH-R2
source_snapshot=CUST-S1
review_version=CUST-REVIEW-V1
included_edges=5_AUTO+1_REVIEW_APPROVED
clusters=7
state=READY_FOR_GOVERNANCE_REVIEW
supersedes=CUST-GRAPH-R1
~~~

Never `UPDATE` R1's history into 7 clusters; persist both graph snapshots and merge/evidence events so identity graphs remain reproducible at any point in time.

## 10. Fault Injection: Catching False Merges and Lost Evidence

Each SQL mutation executes inside **`BEGIN → query → ROLLBACK`**, operating exclusively on fixture `TEMP` tables.

### 10.1. Mutation A — Shared Phone Across Distinct People

~~~sql
SELECT
    left_id,right_id,
    phone_same,both_phone_verified,
    name_same,dob_same,
    decision,reason_code
FROM dq_match_pair_decisions
WHERE (left_id='C010' AND right_id='C012')
   OR (left_id='C011' AND right_id='C012');
~~~

Expected: both return **`REJECT / DOB_CONFLICT`**. Changing the policy to **`phone_equal => AUTO`** creates 2 false links. Once C010/C011 are merged, a single false bridge to C012 corrupts **the entire 3-profile cluster**.

### 10.2. Mutation B — Missing C003 in Source

~~~sql
BEGIN;

DELETE FROM dq_match_profiles
WHERE profile_id='C003';

SELECT * FROM dq_match_source_guard;
SELECT count(*) FROM dq_match_candidate_features;

ROLLBACK;
~~~

Expected: `source_gate` returns **`BLOCKED_SOURCE_POPULATION`**, `observed=11`, `missing=1`. Measuring only AUTO matches after losing C003 would falsely suggest “fewer duplicate profiles.” Always check source completeness **first**.

### 10.3. Mutation C — Unverified Email Vanishes

~~~sql
BEGIN;

UPDATE dq_match_profiles
SET raw_email=NULL
WHERE profile_id='C006';

SELECT *
FROM dq_match_golden_decision_mismatches
WHERE left_id='C006' AND right_id='C007';

SELECT * FROM dq_match_review_guard;

ROLLBACK;
~~~

C006/C007 lose their shared blocking key, causing the **gold review pair to disappear from actuals**; the `FULL JOIN` oracle detects the expected-only pair. The review ledger becomes orphaned against the matcher → **`unauthorized_review_edges=1`**, halting the operational gate at `BLOCKED_UNAUTHORIZED_REVIEW`.

### 10.4. Mutation D — Reviewer Has Not Decided Yet

~~~sql
BEGIN;

DELETE FROM dq_match_review_ledger
WHERE left_id='C006' AND right_id='C007';

SELECT * FROM dq_match_review_guard;
SELECT count(DISTINCT cluster_anchor)
FROM dq_match_final_clusters;
SELECT * FROM dq_match_operational_gate;

ROLLBACK;
~~~

Expected: **`pending_reviews=1`, `clusters=8`, gate `HOLD_REVIEW_PENDING`**. Never “auto-APPROVE” from matching emails or ignore reviewers simply to drop clusters to 7.

### 10.5. Mutation E — Source Not Yet `FINAL`

~~~sql
BEGIN;

UPDATE dq_match_snapshot
SET source_final=false
WHERE snapshot_id='CUST-S1';

SELECT * FROM dq_match_source_guard;
SELECT * FROM dq_match_operational_gate;

ROLLBACK;
~~~

Expected: **`HOLD_SOURCE_NOT_FINAL`**. Seeing all 12 rows does not verify the snapshot passed watermarks, reference readiness, and correction windows.

### 10.6. Mutation F — Reviewer Approves a `REJECT`ed Pair

~~~sql
BEGIN;

INSERT INTO dq_match_review_ledger VALUES (
    'C010','C012','APPROVED',
    'identity-reviewer',
    'evidence://synthetic-review/WRONG',
    '2026-11-20 12:40:00+00',
    'CUST-REVIEW-V1'
);

SELECT * FROM dq_match_review_guard;
SELECT * FROM dq_match_operational_gate;

ROLLBACK;
~~~

Expected: **`unauthorized_review_edges=1`**, gate **`BLOCKED_UNAUTHORIZED_REVIEW`**. Reviewers cannot override a hard contradiction simply by inserting directly into the matcher's ledger.

### 10.7. Mutation G — Tampering With Verification Flags and Source Attributes

~~~sql
BEGIN;

UPDATE dq_match_profiles
SET raw_name='VO THU HA',
    birth_date=date '1991-01-15',
    phone_verified=true
WHERE profile_id='C012';

UPDATE dq_match_profiles
SET phone_verified=true
WHERE profile_id IN ('C010','C011');

SELECT left_id,right_id,decision,reason_code
FROM dq_match_pair_decisions
WHERE right_id='C012';

SELECT *
FROM dq_match_golden_decision_mismatches
ORDER BY left_id,right_id;

ROLLBACK;
~~~

After tampering, C010–C012 and C011–C012 **flip to `AUTO_MATCH`** because name, DOB, and verified phone were altered consistently. Only an independent golden oracle catches these false merges. Operational guards only verify **internal consistency across observed fields**, unable to spot coherent upstream tampering alone. Production needs immutable raw snapshots, signed identity proofs, access controls, and independent cannot-link/reference evidence — a core limitation of rule-based matching.

### 10.8. Mutation H — Malformed Phone Number

~~~sql
BEGIN;

UPDATE dq_match_profiles
SET raw_phone='not-a-phone'
WHERE profile_id='C004';

SELECT profile_id,raw_phone,norm_phone
FROM dq_match_normalized
WHERE profile_id='C004';

SELECT * FROM dq_match_operational_gate;
SELECT * FROM dq_match_golden_decision_mismatches;

ROLLBACK;
~~~

C004 yields `norm_phone=NULL`, triggering **`BLOCKED_NORMALIZATION`**, dropping C004–C005 from candidates, and breaking the golden oracle. Never let invalid phones collapse silently to absent values and falsely report zero duplicates.

### 10.9. Mutation I — Duplicate Delivery vs Duplicate Customer

~~~sql
CREATE TEMP VIEW dq_match_attempts_demo AS
SELECT profile_id FROM dq_match_profiles
UNION ALL
SELECT 'C001'::text;

SELECT
    count(*) AS received_attempts,
    count(DISTINCT profile_id) AS logical_profiles
FROM dq_match_attempts_demo;
~~~

Expected: **13 attempts, 12 unique logical profiles**. Never handle duplicate deliveries by merging `C001` with another person or inflating population counts. Enforce stable event IDs, ingestion idempotency, and `FINAL` source snapshots.

### 10.10. Mutation J — Blocking Misses Caused by Contact Updates

~~~text
Source correction C003:
  email=NULL
  phone updated to a new verified number
  name=Nguyen Van An
  DOB=1990-04-12

If blocking solely on current email/phone:
  C001–C003 and C002–C003 vanish from candidates,
  even though gold truth says same person.
  Fewer candidates yielding prettier precision is never
  proof of more accurate matching.
~~~

This exercise is **mutation reasoning** (do not mutate the fixture). Mitigations: retain historical verified contacts with effective dates, trusted cross-system IDs, policy-approved secondary blocks, candidate-recall audits, and source-correction lineage; never auto-merge on name + DOB alone.

## 11. Java 17: Typed Matching and Cluster Guards

The program below is **self-contained**, using Java 17 standard libraries only without Maven/Gradle. Concatenate **11.1, 11.2, and 11.3** sequentially into **`CustomerProfileResolutionInspector.java`** (the first opens the class, the third closes it). This is an **offline simulation**; it neither calls live customer APIs nor publishes merged identities.

### 11.1. Domain Records, Fixture, and Canonicalization

~~~java
import java.text.Normalizer;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public final class CustomerProfileResolutionInspector {

    enum Decision {
        AUTO_MATCH, HUMAN_REVIEW, REJECT
    }

    record Profile(
        String id,
        String system,
        String rawName,
        String rawEmail,
        boolean emailVerified,
        String rawPhone,
        boolean phoneVerified,
        LocalDate birthDate
    ) {}

    record Canonical(
        Profile raw,
        String nameKey,
        String emailKey,
        String phoneKey
    ) {
        String id() {
            return raw.id();
        }
    }

    record PairDecision(
        String left,
        String right,
        Decision decision,
        String reason
    ) {
        String key() {
            return left+"|"+right;
        }
    }

    record Expected(
        Decision decision,
        String reason
    ) {}

    record Score(
        int tp,int fp,int fn,int tn
    ) {
        int total() {
            return tp+fp+fn+tn;
        }
    }

    static final String SOURCE_SNAPSHOT = "CUST-S1";
    static final String NORM_VERSION = "CUST-NORM-V1";
    static final String MATCH_VERSION = "CUST-MATCH-V1";

    static void check(boolean condition,String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static Profile p(
        String id,String system,String name,
        String email,boolean emailVerified,
        String phone,boolean phoneVerified,
        String birthDate
    ) {
        return new Profile(
            id,system,name,email,emailVerified,
            phone,phoneVerified,LocalDate.parse(birthDate)
        );
    }

    static List<Profile> fixture() {
        return List.of(
            p("C001","CRM","Nguyễn Văn An",
              "an.nguyen@example.test",true,
              "+84 912 345 678",true,"1990-04-12"),

            p("C002","APP","NGUYEN VAN AN",
              " AN.NGUYEN@EXAMPLE.TEST ",true,
              "0912-345-678",true,"1990-04-12"),

            p("C003","POS","Nguyen Van An",
              null,false,"0912 345 678",true,
              "1990-04-12"),

            p("C004","CRM","Trần Thị Bình",
              "binh.tran@example.test",true,
              "+84 987 654 321",true,"1985-09-02"),

            p("C005","WEB","TRAN THI BINH",
              null,false,"0987 654 321",true,
              "1985-09-02"),

            p("C006","CRM","Lê Minh Châu",
              "chau.le@example.test",false,
              null,false,"1993-02-20"),

            p("C007","APP","LE MINH CHAU",
              "CHAU.LE@EXAMPLE.TEST",false,
              null,false,"1993-02-20"),

            p("C008","CRM","Phạm Quốc Dũng",
              "dung.pham@example.test",true,
              "0933 444 555",true,"1988-07-07"),

            p("C009","POS","Hoàng Mai",
              "mai.hoang@example.test",true,
              "0966 777 888",true,"1994-12-01"),

            p("C010","CRM","Võ Thu Hà",
              "ha.vo@example.test",true,
              "0900 000 001",false,"1991-01-15"),

            p("C011","WEB","VO THU HA",
              "HA.VO@EXAMPLE.TEST",true,
              "+84 900 000 001",false,"1991-01-15"),

            p("C012","POS","Đặng Kim Lan",
              "lan.dang@example.test",true,
              "0900-000-001",false,"1976-03-09")
        );
    }

    static String nameKey(String input) {
        if (input==null) {
            return null;
        }
        // NFD removes combining marks on vowels.
        // Đ/đ is not decomposed by NFD.
        String decomposed=Normalizer.normalize(
            input,Normalizer.Form.NFD);

        String withoutMarks=decomposed.replaceAll(
            "\\p{M}+","");

        String key=withoutMarks
            .replace('Đ','D').replace('đ','d')
            .toLowerCase(Locale.ROOT)
            .strip().replaceAll("\\s+"," ");

        return key.isEmpty() ? null : key;
    }

    static String emailKey(String input) {
        if (input==null) {
            return null;
        }
        String key=input.strip()
            .toLowerCase(Locale.ROOT);
        return key.isEmpty() ? null : key;
    }

    static String phoneKey(String input) {
        if (input==null) {
            return null;
        }
        String digits=input.replaceAll("[^0-9]","");

        if (digits.matches("84[35789][0-9]{8}")) {
            return "0"+digits.substring(2);
        }
        if (digits.matches("0[35789][0-9]{8}")) {
            return digits;
        }
        return null; // Explicit invalid format for rule.
    }

    static Canonical normalize(Profile row) {
        return new Canonical(
            row,nameKey(row.rawName()),
            emailKey(row.rawEmail()),
            phoneKey(row.rawPhone()));
    }

    static Map<String,Canonical> canonicalMap(
            List<Profile> profiles) {
        Map<String,Canonical> result=new TreeMap<>();

        for (Profile p : profiles) {
            check(result.put(p.id(),normalize(p))==null,
                "Duplicate profile ID: "+p.id());
        }
        return Map.copyOf(result);
    }

    static Set<String> expectedIds() {
        // Independent fixture manifest, not derived from raw.
        return Set.of(
            "C001","C002","C003","C004","C005",
            "C006","C007","C008","C009","C010",
            "C011","C012");
    }

    static boolean matchesManifest(
            List<Profile> profiles,Set<String> manifest) {
        Set<String> seen=new HashSet<>();
        for (Profile p : profiles) {
            if (!seen.add(p.id())) {
                return false;
            }
        }
        return seen.size()==profiles.size()
            && seen.equals(manifest);
    }

    static Map<String,String> gold() {
        // Test-only independent labels; NEVER feed to matcher.
        return Map.ofEntries(
            Map.entry("C001","E-A"),
            Map.entry("C002","E-A"),
            Map.entry("C003","E-A"),
            Map.entry("C004","E-B"),
            Map.entry("C005","E-B"),
            Map.entry("C006","E-C"),
            Map.entry("C007","E-C"),
            Map.entry("C008","E-D"),
            Map.entry("C009","E-E"),
            Map.entry("C010","E-F"),
            Map.entry("C011","E-F"),
            Map.entry("C012","E-G")
        );
    }
~~~

**Limitations:** stripping NFD combining marks can collide words/names that carry distinct meanings with accents. Lowercasing emails is a fixture-specific policy, and the phone regex covers one Vietnamese mobile shape only. Production requires international phone parsers, Unicode edge-case handling, homonyms, verified contact ownership, and locale-specific policies.

### 11.2. Candidate Generation, Reason-Coded Classifier, and Oracle

~~~java
    static boolean sameNonNull(String a,String b) {
        return a!=null && a.equals(b);
    }

    static boolean isCandidate(Canonical a,Canonical b) {
        return sameNonNull(a.emailKey(),b.emailKey())
            || sameNonNull(a.phoneKey(),b.phoneKey());
    }

    static PairDecision decide(Canonical a,Canonical b) {
        check(a.id().compareTo(b.id())<0,
            "Pair IDs must be ordered");

        boolean emailSame=sameNonNull(
            a.emailKey(),b.emailKey());
        boolean phoneSame=sameNonNull(
            a.phoneKey(),b.phoneKey());
        boolean nameSame=sameNonNull(
            a.nameKey(),b.nameKey());

        boolean dobSame=a.raw().birthDate()!=null
            && a.raw().birthDate().equals(
                b.raw().birthDate());

        boolean dobConflict=a.raw().birthDate()!=null
            && b.raw().birthDate()!=null
            && !a.raw().birthDate().equals(
                b.raw().birthDate());

        boolean verifiedEmail=emailSame
            && a.raw().emailVerified()
            && b.raw().emailVerified();

        boolean verifiedPhone=phoneSame
            && a.raw().phoneVerified()
            && b.raw().phoneVerified();

        if (dobConflict) {
            return new PairDecision(
                a.id(),b.id(),Decision.REJECT,
                "DOB_CONFLICT");
        }

        if (nameSame && dobSame
                && verifiedEmail && verifiedPhone) {
            return new PairDecision(
                a.id(),b.id(),Decision.AUTO_MATCH,
                "VERIFIED_EMAIL_AND_PHONE");
        }
        if (nameSame && dobSame && verifiedPhone) {
            return new PairDecision(
                a.id(),b.id(),Decision.AUTO_MATCH,
                "VERIFIED_PHONE");
        }
        if (nameSame && dobSame && verifiedEmail) {
            return new PairDecision(
                a.id(),b.id(),Decision.AUTO_MATCH,
                "VERIFIED_EMAIL");
        }
        if (nameSame && dobSame && emailSame) {
            return new PairDecision(
                a.id(),b.id(),Decision.HUMAN_REVIEW,
                "UNVERIFIED_EMAIL_REVIEW");
        }
        if (nameSame && dobSame && phoneSame) {
            return new PairDecision(
                a.id(),b.id(),Decision.HUMAN_REVIEW,
                "UNVERIFIED_PHONE_REVIEW");
        }
        return new PairDecision(
            a.id(),b.id(),Decision.REJECT,
            "INSUFFICIENT_EVIDENCE");
    }

    static List<PairDecision> candidates(
            Map<String,Canonical> profiles) {
        List<String> ids=new ArrayList<>(
            profiles.keySet());
        ids.sort(Comparator.naturalOrder());
        List<PairDecision> result=new ArrayList<>();

        for (int i=0;i<ids.size();i++) {
            for (int j=i+1;j<ids.size();j++) {
                Canonical a=profiles.get(ids.get(i));
                Canonical b=profiles.get(ids.get(j));

                if (isCandidate(a,b)) {
                    result.add(decide(a,b));
                }
            }
        }
        return List.copyOf(result);
    }

    static Map<String,Expected> goldenDecisions() {
        return Map.ofEntries(
            Map.entry("C001|C002",new Expected(
                Decision.AUTO_MATCH,
                "VERIFIED_EMAIL_AND_PHONE")),
            Map.entry("C001|C003",new Expected(
                Decision.AUTO_MATCH,"VERIFIED_PHONE")),
            Map.entry("C002|C003",new Expected(
                Decision.AUTO_MATCH,"VERIFIED_PHONE")),
            Map.entry("C004|C005",new Expected(
                Decision.AUTO_MATCH,"VERIFIED_PHONE")),
            Map.entry("C006|C007",new Expected(
                Decision.HUMAN_REVIEW,
                "UNVERIFIED_EMAIL_REVIEW")),
            Map.entry("C010|C011",new Expected(
                Decision.AUTO_MATCH,"VERIFIED_EMAIL")),
            Map.entry("C010|C012",new Expected(
                Decision.REJECT,"DOB_CONFLICT")),
            Map.entry("C011|C012",new Expected(
                Decision.REJECT,"DOB_CONFLICT"))
        );
    }

    static void checkGolden(
            List<PairDecision> actual,
            Map<String,Expected> expected) {
        Map<String,PairDecision> found=new HashMap<>();

        for (PairDecision d : actual) {
            check(found.put(d.key(),d)==null,
                "Duplicate pair decision");
        }
        check(found.keySet().equals(expected.keySet()),
            "Blocking candidates differ from golden set");

        for (Map.Entry<String,Expected> item :
                expected.entrySet()) {
            PairDecision d=found.get(item.getKey());
            Expected gold=item.getValue();

            check(d.decision()==gold.decision()
                  && d.reason().equals(gold.reason()),
                  "Golden mismatch: "+item.getKey());
        }
    }

    static Score score(
            Map<String,Canonical> profiles,
            List<PairDecision> decisions,
            Map<String,String> gold,
            Set<String> reviewApproved) {

        Map<String,PairDecision> byPair=new HashMap<>();
        for (PairDecision d : decisions) {
            byPair.put(d.key(),d);
        }

        List<String> ids=new ArrayList<>(
            profiles.keySet());
        ids.sort(Comparator.naturalOrder());

        int tp=0,fp=0,fn=0,tn=0;
        for (int i=0;i<ids.size();i++) {
            for (int j=i+1;j<ids.size();j++) {
                String key=ids.get(i)+"|"+ids.get(j);
                PairDecision d=byPair.get(key);

                boolean predicted=d!=null
                    && (
                        d.decision()==Decision.AUTO_MATCH
                        || (d.decision()
                            ==Decision.HUMAN_REVIEW
                          && reviewApproved.contains(key))
                    );

                boolean samePerson=gold.get(
                    ids.get(i)).equals(gold.get(ids.get(j)));

                if (predicted && samePerson) {
                    tp++;
                } else if (predicted) {
                    fp++;
                } else if (samePerson) {
                    fn++;
                } else {
                    tn++;
                }
            }
        }
        return new Score(tp,fp,fn,tn);
    }
~~~

**Note:** scoring evaluates **all 66 pairs**, not only the 8 candidates. Gold labels exist purely to compute TP/FP/FN/TN in **tests**; production must obtain labels from independent verification without leaking gold into matchers. Real graphs must also score **all pair relationships implied by cluster transitive closure**, not direct edges alone.

### 11.3. Union-Find, Guards, Mutations, and `main`

~~~java
    static final class Groups {
        final Map<String,String> parent=new TreeMap<>();

        Groups(Set<String> ids) {
            for (String id : ids) {
                parent.put(id,id);
            }
        }

        String find(String id) {
            String p=parent.get(id);
            check(p!=null,"Unknown cluster member "+id);

            if (!p.equals(id)) {
                String root=find(p);
                parent.put(id,root);
                return root;
            }
            return p;
        }

        boolean union(String a,String b) {
            String rootA=find(a);
            String rootB=find(b);

            if (rootA.equals(rootB)) {
                return false;
            }

            // Pick smallest root for fixture determinism only.
            if (rootA.compareTo(rootB)<0) {
                parent.put(rootB,rootA);
            } else {
                parent.put(rootA,rootB);
            }
            return true;
        }

        int count() {
            Set<String> roots=new HashSet<>();
            for (String id : parent.keySet()) {
                roots.add(find(id));
            }
            return roots.size();
        }
    }

    static boolean canUnionWithoutDobConflict(
            Groups groups,
            String left,String right,
            Map<String,Canonical> profiles) {

        String rootLeft=groups.find(left);
        String rootRight=groups.find(right);

        if (rootLeft.equals(rootRight)) {
            return true;
        }

        // Check every cross-cluster member pair.
        for (Canonical a : profiles.values()) {
            if (!groups.find(a.id()).equals(rootLeft)) {
                continue;
            }
            for (Canonical b : profiles.values()) {
                if (!groups.find(b.id()).equals(rootRight)) {
                    continue;
                }
                LocalDate da=a.raw().birthDate();
                LocalDate db=b.raw().birthDate();
                if (da!=null && db!=null
                        && !da.equals(db)) {
                    return false;
                }
            }
        }
        return true;
    }

    static int unionAuto(
            Groups groups,
            List<PairDecision> decisions,
            Map<String,Canonical> profiles) {

        int merged=0;
        for (PairDecision d : decisions) {
            if (d.decision()!=Decision.AUTO_MATCH) {
                continue;
            }

            check(canUnionWithoutDobConflict(
                    groups,d.left(),d.right(),profiles),
                "Cluster-level contradiction for "
                  + d.key());

            if (groups.union(d.left(),d.right())) {
                merged++;
            }
        }
        return merged;
    }

    static int unionReviewed(
            Groups groups,
            List<PairDecision> decisions,
            Set<String> approved,
            Map<String,Canonical> profiles) {

        int merged=0;
        for (PairDecision d : decisions) {
            if (d.decision()!=Decision.HUMAN_REVIEW
                || !approved.contains(d.key())) {
                continue;
            }

            check(canUnionWithoutDobConflict(
                    groups,d.left(),d.right(),profiles),
                "Review cannot override cluster conflict");

            if (groups.union(d.left(),d.right())) {
                merged++;
            }
        }
        return merged;
    }

    static int clusterPairCount(
            Groups groups,
            Map<String,String> gold,
            boolean countCrossPerson) {

        List<String> ids=new ArrayList<>(gold.keySet());
        ids.sort(Comparator.naturalOrder());
        int total=0;

        for (int i=0;i<ids.size();i++) {
            for (int j=i+1;j<ids.size();j++) {
                String a=ids.get(i);
                String b=ids.get(j);

                boolean sameCluster=groups.find(a)
                    .equals(groups.find(b));
                boolean samePerson=gold.get(a)
                    .equals(gold.get(b));

                if (sameCluster
                    && (countCrossPerson != samePerson)) {
                    total++;
                }
            }
        }
        return total;
    }

    static void assertScore(
            Score score,int tp,int fp,int fn,int tn,
            String label) {
        check(
            score.tp()==tp && score.fp()==fp
            && score.fn()==fn && score.tn()==tn
            && score.total()==66,
            label + " score=" + score);
    }

    public static void main(String[] args) {
        List<Profile> raw=fixture();
        Set<String> manifest=expectedIds();

        check(matchesManifest(raw,manifest),
            "Source must include all 12 logical IDs");
        check(raw.size()==12,
            "12 synthetic profiles");

        Map<String,Canonical> profiles=
            canonicalMap(raw);
        Map<String,String> truth=gold();

        check(profiles.get("C001").nameKey()
                .equals("nguyen van an"),
            "Vietnamese diacritics must normalize");
        check(profiles.get("C001").emailKey()
                .equals(profiles.get("C002").emailKey()),
            "Email case and whitespace normalize");
        check(profiles.get("C001").phoneKey()
                .equals("0912345678")
              && profiles.get("C004").phoneKey()
                .equals("0987654321"),
            "Country code and punctuation normalize");
        check(profiles.get("C006").phoneKey()==null
              && profiles.get("C003").emailKey()==null,
            "Missing attributes stay missing");

        List<PairDecision> pairs=candidates(profiles);
        check(pairs.size()==8,
            "Blocking yields 8 candidate pairs");
        checkGolden(pairs,goldenDecisions());

        long autoCount=pairs.stream().filter(
            p -> p.decision()==Decision.AUTO_MATCH
        ).count();
        long reviewCount=pairs.stream().filter(
            p -> p.decision()==Decision.HUMAN_REVIEW
        ).count();
        long rejectCount=pairs.stream().filter(
            p -> p.decision()==Decision.REJECT
        ).count();

        check(autoCount==5 && reviewCount==1
              && rejectCount==2,
            "5 AUTO / 1 REVIEW / 2 REJECT");

        Score autoScore=score(
            profiles,pairs,truth,Set.of());
        assertScore(autoScore,5,0,1,60,
            "AUTO-only pairwise");

        // Reviewer approval is independent of the gold table;
        // NEVER read gold labels to grant approvals.
        Set<String> approved=Set.of("C006|C007");
        Score finalScore=score(
            profiles,pairs,truth,approved);
        assertScore(finalScore,6,0,0,60,
            "Post-review pairwise");

        Groups autoGroups=new Groups(manifest);
        int successfulAuto=unionAuto(
            autoGroups,pairs,profiles);

        check(successfulAuto==4
              && autoGroups.count()==8,
            "AUTO graph has 8 clusters");
        check(clusterPairCount(
                autoGroups,truth,false)==5,
            "AUTO graph implies 5 true pairs");
        check(clusterPairCount(
                autoGroups,truth,true)==0,
            "AUTO graph must have no cross-person pair");

        Groups finalGroups=new Groups(manifest);
        int mergedAuto=unionAuto(
            finalGroups,pairs,profiles);
        int mergedReview=unionReviewed(
            finalGroups,pairs,approved,profiles);

        check(mergedAuto==4 && mergedReview==1,
            "4 automatic + 1 reviewed successful unions");
        check(finalGroups.count()==7,
            "Final graph has 7 clusters");
        check(clusterPairCount(
                finalGroups,truth,false)==6,
            "Final graph implies 6 true pairs");
        check(clusterPairCount(
                finalGroups,truth,true)==0,
            "Final graph has no false co-membership");

        // Shared unverified contact cannot auto-match.
        for (PairDecision d : pairs) {
            if (d.right().equals("C012")
                && (d.left().equals("C010")
                    || d.left().equals("C011"))) {
                check(d.decision()==Decision.REJECT
                      && d.reason().equals("DOB_CONFLICT"),
                    "Shared phone must not cause false merge");
            }
        }

        // Mutation: drop C003 from the expected source.
        List<Profile> dropped=raw.stream()
            .filter(p -> !p.id().equals("C003"))
            .toList();
        check(!matchesManifest(dropped,manifest),
            "Dropped profile must fail manifest gate");

        // Mutation: bypass cluster policy with a bad edge.
        Groups falseBridge=new Groups(manifest);
        unionAuto(falseBridge,pairs,profiles);
        check(!canUnionWithoutDobConflict(
                falseBridge,"C010","C012",profiles),
            "DOB conflict stops C012 from joining E-F");

        // Deliberately bypass guard to show harm.
        falseBridge.union("C010","C012");
        check(clusterPairCount(
                falseBridge,truth,true)==2,
            "One bad bridge creates two false pairs");

        // Mutation: source fields and verification are
        // falsified coherently. Only independent oracle
        // can reveal that truth labels did not change.
        List<Profile> tampered=new ArrayList<>();
        for (Profile p : raw) {
            if (p.id().equals("C012")) {
                tampered.add(new Profile(
                    p.id(),p.system(),
                    "VO THU HA",p.rawEmail(),
                    p.emailVerified(),p.rawPhone(),true,
                    LocalDate.parse("1991-01-15")));
            } else if (p.id().equals("C010")
                    || p.id().equals("C011")) {
                tampered.add(new Profile(
                    p.id(),p.system(),p.rawName(),
                    p.rawEmail(),p.emailVerified(),
                    p.rawPhone(),true,p.birthDate()));
            } else {
                tampered.add(p);
            }
        }

        Map<String,Canonical> tamperedNorm=
            canonicalMap(tampered);
        List<PairDecision> tamperedPairs=
            candidates(tamperedNorm);
        Score tamperedAuto=score(
            tamperedNorm,tamperedPairs,truth,Set.of());

        assertScore(tamperedAuto,5,2,1,58,
            "Falsified verified phone must add FP2");

        System.out.println(
            "SOURCE=12 PROFILES GOLD_ENTITIES=7");
        System.out.println(
            "ALL_PAIRS=66 GOLD_POSITIVES=6");
        System.out.println(
            "CANDIDATES=8 AUTO=5 REVIEW=1 REJECT=2");
        System.out.println(
            "AUTO_SCORE=TP5_FP0_FN1_TN60");
        System.out.println(
            "REVIEWED_SCORE=TP6_FP0_FN0_TN60");
        System.out.println(
            "AUTO_CLUSTERS=8 FINAL_CLUSTERS=7");
        System.out.println(
            "FALSE_BRIDGE_CROSS_PERSON_PAIRS=2");
        System.out.println(
            "MUTATIONS=DROPPED_RECORD_AND_TAMPERING_DETECTED");
        System.out.println(
            "GOLDEN_PAIR_ORACLE=PASS");
    }
}
~~~

### 11.4. Expected Console Output

~~~text
SOURCE=12 PROFILES GOLD_ENTITIES=7
ALL_PAIRS=66 GOLD_POSITIVES=6
CANDIDATES=8 AUTO=5 REVIEW=1 REJECT=2
AUTO_SCORE=TP5_FP0_FN1_TN60
REVIEWED_SCORE=TP6_FP0_FN0_TN60
AUTO_CLUSTERS=8 FINAL_CLUSTERS=7
FALSE_BRIDGE_CROSS_PERSON_PAIRS=2
MUTATIONS=DROPPED_RECORD_AND_TAMPERING_DETECTED
GOLDEN_PAIR_ORACLE=PASS
~~~

This reflects **expected fixture output**, not certification that the code was compiled/benchmarked or meets production scalability. The Java model touches zero real PII and executes zero physical merges; production requires IAM, secure evidence vaults, typed input parsers, lookup consistency, reviewer APIs, event histories, transactional publication, and rollbacks.

### 11.5. Union-Find Notes for Production Systems

- Union-find solves connected components only when **edges are trusted and transitive**. It never replaces cluster-level policies or authorities.
- Production **entity IDs** should never default to the minimum profile ID, which shifts on splits/merges/corrections and leaks source identifiers.
- On `REVIEW_DENIED`, persist cannot-link constraints so indirect edges cannot pull denied profiles back into the same cluster.
- Undoing a false merge on a **mutated union-find structure is non-trivial**; rebuild from immutable approved edges, event sourcing, and versioned entity mappings.
- Validate **member-level consent, tenant boundaries, ownership, DOB conflicts, and identity proof** before every union, not DOB alone.
- **Pairwise scores** over direct edges miss indirect links; evaluate pairwise co-membership across all cluster members as shown in `clusterPairCount`.

## 12. Post-Matching: Survivor Records and Field-Level Provenance

### 12.1. A Correct Match Does Not Authorize Deleting Old Profiles

Even when C001/C002/C003 represent one individual, profiles often serve distinct roles: a login account, a POS loyalty account, or a billing profile. **Logical entity linking** and **physical merging** are separate decisions.

A safe product output emits:

~~~text
entity_id                 ENTITY-0001 (stable, versioned)
entity_graph_snapshot     CUST-GRAPH-R2
member_profiles           [C001,C002,C003]
link_reason               VERIFIED_PHONE / VERIFIED_EMAIL
link_policy_version       CUST-MATCH-V1
source_snapshot           CUST-S1
review_state              RESOLVED
entity_visibility_policy  TENANT-SCOPED
published_at              only after explicit governance approval
~~~

Source profiles preserve their original `profile_id` and raw records. `(profile_id, entity_id, graph_revision)` mappings evolve via versioned event logs so downstream consumers can track revisions and handle unmerges.

### 12.2. Never Apply “Latest Wins” Blindly Across Fields

| Field | Example Precedence | Rationale |
|---|---|---|
| Preferred display name | Verified/trusted CRM identity source | C001 retains accents cleanly |
| Email contact | Verified email with active consent/freshness | C001/C002 share canonical email |
| Phone | Verified ownership and effective timestamp | Never elevate C010/C011/C012 unverified shared phone as unique ID |
| Birth date | Trusted identity proof per conflict rules | DOB can be mistyped; requires provenance |
| Address | Order-scoped shipping address and validity period | Never collapse distinct addresses into one “master address” |
| Consent | Scoped by source/purpose/effective timestamp | Merging never escalates privileges or fabricates consent |
| Risk/fraud flag | Explicit owner, retention, legal basis, policy | Never propagate sensitive flags across uncertain graph matches |

**Survivorship** operates **field-by-field** with owners, versions, and provenance; `max(updated_at)` fails whenever fresher feeds are less trustworthy, masked, or redacted.

### 12.3. Illustrative SQL Selecting Email With Provenance

Purely for the synthetic fixture, pick email by verification flag and source priority. Real data demands verifying contact ownership, consent, usage purpose, revocations, and visibility permissions.

~~~sql
CREATE TEMP VIEW dq_match_survivor_email_demo AS
WITH ranked AS (
    SELECT
        c.cluster_anchor,
        p.profile_id,
        p.source_system,
        p.raw_email,
        p.email_verified,
        p.source_updated_at,
        row_number() OVER (
            PARTITION BY c.cluster_anchor
            ORDER BY
                p.email_verified DESC,
                CASE p.source_system
                    WHEN 'CRM' THEN 0
                    WHEN 'APP' THEN 1
                    WHEN 'WEB' THEN 2
                    ELSE 3
                END,
                p.source_updated_at DESC,
                p.profile_id
        ) AS source_rank
    FROM dq_match_final_clusters AS c
    JOIN dq_match_profiles AS p
      ON p.profile_id=c.profile_id
    WHERE p.raw_email IS NOT NULL
      AND btrim(p.raw_email)<>''
)
SELECT
    cluster_anchor,
    profile_id AS chosen_source_profile,
    raw_email AS chosen_raw_email,
    email_verified,
    CASE
        WHEN email_verified
            THEN 'VERIFIED_EMAIL_CANDIDATE'
        ELSE 'PENDING_VERIFICATION'
    END AS verification_state
FROM ranked
WHERE source_rank=1;
~~~

~~~sql
SELECT
    cluster_anchor,
    chosen_source_profile,
    email_verified,
    verification_state
FROM dq_match_survivor_email_demo
ORDER BY cluster_anchor;
~~~

**Do not print raw emails** onto dashboards; the summary query prints profile IDs and states only. For cluster E-C, C006/C007 share an unverified email, so status stays **`PENDING_VERIFICATION`**. Never upgrade an email to verified merely because a reviewer approved the **identity match**.

### 12.4. Provenance Must Track Every Surviving Field

~~~text
entity_snapshot / entity_id / field_name
canonical_value_ref / source_profile_id / source_field_path
source_record_version / verification_proof_ref
business_effective_at / source_updated_at / evaluated_at
normalization_version / survivorship_policy_version
selection_reason / confidence_or_state
consumer_scope / consent_policy_version / retention_class
reviewer_id / approval_id / supersedes_selection_id
~~~

Saying “merge completed” fails consumer needs unless consumers can verify **which profile supplied the email, when, and for which approved purposes**.

## 13. Pipeline Operations and Change Governance

### 13.1. End-to-End Workflow

~~~mermaid
flowchart TD
    A["Independent source manifest + FINAL snapshot"] --> B["Raw profiling and schema checks"]
    B --> C["Versioned normalization, preserve raw"]
    C --> D["Blocking + candidate coverage"]
    D --> E["Pair features + reason-coded decisions"]
    E --> F["AUTO edges and cluster guard"]
    E --> G["HUMAN_REVIEW queue"]
    G --> H["Approved / Denied signed decisions"]
    H --> I["Versioned graph components"]
    F --> I
    I --> J["Cluster conflicts and provenance QA"]
    J --> K{"Consent / safety / release gates?"}
    K -->|No| L["HOLD, quarantine, incident"]
    K -->|Yes| M["Publish mapping + consumer contracts"]
    L --> N["Correction, replay, unmerge"]
    N --> A
~~~

### 13.2. Preserve Multi-Layer States Instead of One Boolean

- **Data state:** source `FINAL`/`NOT_FINAL`, expected-ID coverage, raw field validity.
- **Pair state:** `AUTO`/`REVIEW`/`REJECT`/`UNKNOWN_SOURCE`, reason, evidence.
- **Review state:** pending/approved/denied/error, reviewer, reference version.
- **Cluster state:** provisional/validated/conflict/unmerge-pending.
- **Governance decision:** approved/restricted/held/denied, consent/privacy purpose.
- **Publication state:** not published/published/superseded/rollback, consumer acknowledgements.

An accurate `AUTO_MATCH` pair never grants login or access to another profile's data. **Identity resolution is a data relationship, not an authorization decision.**

### 13.3. Idempotency, Late Updates, and Snapshot Isolation

- Deduplicate ingestion by **source event ID, profile ID, and event version**, preserving delivery attempts separately.
- Tag batch/replays with **`run_id`, source snapshot, rule/normalization versions, input digest, and output entity-graph revision**.
- When C003 changes phones, **never overwrite `CUST-S1`**; create `CUST-S2` and compute a new candidate/graph revision.
- When a verified proof is revoked, **re-evaluate all edges relying on that proof** instead of keeping prior `AUTO` edges cached forever.
- When a profile crosses tenants or purposes, block cross-boundary graph links lacking explicit policy and consent.
- Use atomic swaps when publishing graph/mapping revisions so consumers never read half-old, half-new graphs.
- Key merge side-effects by graph revision/decision ID; guard alerts and downstream syncs against replay duplication.

### 13.4. Dedicated Runbook for False Merges

**Scenario:** C012 is mistakenly linked into cluster C010/C011 via an unverified shared phone. This poses higher risk than a delayed review because it can expose transactions or account privileges.

1. Freeze **graph revision, input snapshot, decision edges, and verified proof refs**.
2. Halt new publications/entitlements on affected entities and classify sensitivity impact.
3. Verify original trusted identities and authoritative cannot-link evidence.
4. Mark the bad edge **`REVOKED`** in the immutable decision ledger; never `DELETE` history.
5. Rebuild affected connected components strictly from **remaining valid approved edges** rather than patching a single summary row.
6. Emit a fresh graph revision recording **old entity IDs → new entity IDs** alongside scoped blast-radius analysis.
7. Revoke or invalidate derived permissions, segments, and outbound messages where impacted.
8. Reconcile downstream consumers and collect ACKs without triggering duplicate or missing side effects.
9. Identify root cause: spoofed phone verification, normalization bug, transitive bridge, or reviewer/policy flaw.
10. Add golden + mutation/regression tests, owner, SLA, audit log, and privacy-incident handling per compliance policy.

### 13.5. Handling Under-Merges Differently

While C006/C007 sit in `HUMAN_REVIEW`, keep both profiles separated pending proof. The cost may be fragmented UX or slightly inflated unique-customer counts, yet **never force a merge just to hit “7 entities” sooner**. Enforce review evidence, SLAs, business-impact prioritization, and **pending age** tracking.

### 13.6. Unknown Is Not Proven REJECT

When verification services fail, profiles are policy-redacted, or source partitions are not `FINAL`:
- Do not record pairs as “distinct people” in ground truth.
- Do not feed unknowns into negative training examples (**label bias**).
- Record source/reference maturity, reason, and retry/recheck deadlines.
- After cutoff, transition to **`HOLD` or timeliness escalation** without rewriting historical uncertainty into confirmed rejections.
- On matcher crashes, log **`ERROR/NOT_RUN`** against the expected rule inventory; zero output rows never prove zero duplicates.

### 13.7. Security, Privacy, and Access Control

- Raw email, phone, name, and DOB are **PII**; keep raw values out of plain logs and support chats.
- Generate privacy-safe blocking tokens via **keyed HMAC / secure tokenization** with managed keys, collision checks, and domain separation; unsalted raw SHA hashes of emails/phones fall to dictionary attacks.
- Enforce access control by tenant, purpose, data subject, retention, minimization, audit, consent, and rectification rights.
- Never use identity graph links to auto-merge login credentials, roles, or auth tokens.
- Query external verification references via authorized APIs storing proof/version refs rather than dumping bulk PII across unauthorized stores.
- Support **unmerge, correction, and erasure propagation** whenever legal basis or consent changes.

## 14. Monitoring, SLAs, and Quality Over Time

| Metric | Formula / Grain | Fixture |
|---|---|---:|
| **SOURCE_ID_COVERAGE** | matched expected IDs / expected IDs | 12/12 |
| **SOURCE_DUPLICATE_IDS** | extra attempts/physical duplicates beyond logical identity | 0 in accepted snapshot |
| **MISSING_EMAIL_RATE** | 2 / 12 raw profiles | 16.67% |
| **MISSING_PHONE_RATE** | 2 / 12 raw profiles | 16.67% |
| **VERIFIED_EMAIL_COUNT** | verified raw profile emails | 8 |
| **VERIFIED_PHONE_COUNT** | verified raw profile phones | 7 |
| **TOTAL_POSSIBLE_PAIRS** | n(n−1)/2 | 66 |
| **CANDIDATE_PAIRS** | normalized block union | 8 |
| **CANDIDATE_RECALL** | included true pairs / all true pairs | 6/6 |
| **CANDIDATE_PRECISION** | true pairs / all candidates | 6/8 |
| **AUTO_PRECISION** | TP/(TP+FP) auto-only | 5/5 |
| **AUTO_RECALL** | TP/(TP+FN) auto-only | 5/6 |
| **REVIEW_BACKLOG** | pending review pairs | 1 pre-review, 0 post |
| **AUTO_CLUSTERS** | connected components with AUTO | 8 |
| **FINAL_CLUSTERS** | components after review | 7 |
| **CROSS_PERSON_CLUSTER_PAIRS** | false co-memberships vs gold | 0 |
| **REVIEW_AGING** | evaluated_at → reviewed_at | Per policy from live events |
| **MERGE_REVOKE_RATE** | revoked edges / approved edges over time | Do not infer from single fixture |
| **UNMERGE_IMPACT** | affected entities/consumers per correction | Do not infer from single fixture |

Never pool confusion matrices across cohorts with incompatible labels or denominators. Production requires **confidence intervals and representative labeled samples**, especially negatives in the vast \(O(n^2)\) space; labeling only blocking candidates under-estimates false negatives.

### 14.1. Key Alerts to Configure

- Drop in expected source-ID coverage or spike in duplicate deliveries.
- Post-deploy surge in invalid or unverified phones/emails.
- Single shared-phone block exploding in pair count (**blocking skew**).
- Rising `AUTO_MATCH` rate paired with rising reviewer disagreements or false merges.
- Clusters exhibiting DOB or authoritative identity contradictions.
- `HUMAN_REVIEW` backlog or queue aging breaching SLA.
- Unavailable verification references, non-`FINAL` sources, or matcher `ERROR/NOT_RUN`.
- Sudden jump/drop in cluster counts after a normalization-policy rollout.
- Graph revision published without downstream acknowledgements.
- Unresolved false-merge incidents, access mismatches, or revoked proofs.
- Rising implied cross-person pairs despite high edge-level precision.

### 14.2. Performance Optimization Without Altering Semantics

- Normalize once per **snapshot + policy version**, caching canonical keys with correction-aware invalidation/TTL.
- Index/block on email/phone tokens under access control while guarding against key skew and overflow.
- Partition by tenant/purpose where mandated by contract, preventing accidental cross-boundary matches.
- Evaluate **each unordered pair once**, deduplicating candidate pair keys.
- Prioritize review queues by business risk without dropping low-confidence pairs from DQ denominators.
- Run union-find/connected components over approved edges while enforcing cluster-level cannot-links.
- Re-run incremental matching across changed profiles **and their graph neighbors**, never ignoring legacy edges backed by revoked proofs.
- Decouple edge computation from publication side effects via versioned atomic swaps.
- Monitor memory/spill, latency, index cardinality, and queue age without sacrificing recall by silently truncating overflow blocks.

## 15. Common Pitfalls to Avoid

1. **Merging on phone alone:** C010/C011/C012 share an unverified phone that would drag distinct individuals into one cluster.
2. **Merging on normalized name:** stripped names collide frequently and are never unique identifiers.
3. **Overwriting raw values during normalization:** destroys auditability, UI fidelity, and conflict triage.
4. **Matching NULL to NULL:** missing values never form a shared cluster signal.
5. **Trusting unverified client booleans:** client flags can be forged; demand trusted proofs.
6. **Inspecting direct pair scores only:** one false bridge corrupts multiple implied relationships.
7. **Checking cluster counts alone:** a count of 7 can still hide simultaneous over-merges and under-merges.
8. **Labeling candidates only:** fails to measure false negatives missed by blocking.
9. **Feeding gold labels into the matcher:** leaks test truth and inflates metrics artificially.
10. **Auto-approving `REVIEW` from matching emails:** review demands independent source evidence.
11. **Replacing edge history with one master row:** prevents unmerging or point-in-time replay after incidents.
12. **Applying “latest wins” everywhere:** newer feeds may carry lower trust or lack consent.
13. **Equating entity links with login authorization:** identity resolution does not grant credentials or permissions.
14. **Changing policies without bumping versions:** breaks score and cluster reproducibility across runs.
15. **Ignoring `UNKNOWN`/`ERROR`:** failed matchers silently look like zero duplicates.
16. **Allowing un-fenced late corrections:** stale replays overwrite newer verified proofs.
17. **Dumping raw PII into logs:** DQ validation never reduces privacy risk.
18. **Excluding quarantined rows from denominators:** defective profiles remain part of expected source populations.

## 16. Practice Exercises

### Exercise 1 — Profiles vs Real People

There are 12 profile IDs representing 7 gold people. How many surplus profiles exist? Can that surplus count serve as the number of true duplicate pairs?

### Exercise 2 — All-Pair Space

Across 12 profiles, how many unordered pairs exist? Why must we avoid generating both `(C001, C002)` and `(C002, C001)`?

### Exercise 3 — True Pairs

Gold groups have sizes 3, 2, 2, 1, 1, 2, 1. Compute positive pairs and negative pairs.

### Exercise 4 — Profile ID vs Entity ID

Contrast `profile_id=C001` with `gold_entity=E-A`. Can production use gold `E-A` as a matching feature?

### Exercise 5 — Vietnamese Names

Normalize `"Nguyễn Văn An"`, `"NGUYEN VAN AN"`, and `"Đặng Kim Lan"` using NFD, accent stripping, `đ→d`, and lowercasing.

### Exercise 6 — Vietnamese Phone Numbers

Normalize `+84 912 345 678` and `0912-345-678` per fixture rules. Why must raw strings be retained?

### Exercise 7 — Email Plus-Aliases

May we automatically strip `+promo` to equate `an+promo@example.test` with `an@example.test`?

### Exercise 8 — NULL Blocking Keys

Two profiles both lack email and have differing names. May we `COALESCE(email, '')` to form a shared email candidate?

### Exercise 9 — Profiling

Count source rows, missing emails, missing phones, verified emails, and verified phones.

### Exercise 10 — Candidate Blocking

List all eight candidate pairs. Which pairs are false candidates triggered by a shared phone?

### Exercise 11 — Pair Reduction

Calculate the reduction from 66 pairs down to 8 and express it as a percentage.

### Exercise 12 — Candidate Quality

Blocking captures 6 of 6 true pairs within 8 candidates. Compute recall and precision, and contrast both metrics.

### Exercise 13 — C006/C007

Why is C006–C007 routed to `HUMAN_REVIEW` despite identical normalized name, email, and DOB?

### Exercise 14 — C010/C011/C012

All three share phone key `0900000001`. Why must all three not be merged?

### Exercise 15 — C001/C003

C003 has no email. Why does it still `AUTO_MATCH` with C001 under the policy?

### Exercise 16 — Exact `AUTO` Reason

C001–C002 share name, DOB, verified email, and verified phone. What exact reason code fires?

### Exercise 17 — Decision Counts

Across the eight candidates, how many are `AUTO_MATCH`, `HUMAN_REVIEW`, and `REJECT`?

### Exercise 18 — `AUTO`-Only Confusion Matrix

Treating only `AUTO_MATCH` as predicted positive, compute TP/FP/FN/TN across all 66 pairs.

### Exercise 19 — `AUTO` Precision/Recall

Compute precision/recall, and explain why `HUMAN_REVIEW` shows up as FN under auto-only binary scoring.

### Exercise 20 — Post-Review `APPROVED`

The reviewer confirms C006–C007 are the same person. Compute final pairwise scores and name the required evidence/approvals.

### Exercise 21 — `AUTO` Unions

Why do 5 `AUTO` pair edges execute only 4 union operations?

### Exercise 22 — Clusters After `AUTO`

List all clusters and cluster count immediately after `AUTO` unions.

### Exercise 23 — Clusters After Review

Once C006/C007 becomes `APPROVED`, what are the cluster count and successful union count?

### Exercise 24 — False Bridge

Forcing C012 into cluster `{C010, C011}` introduces how many false cross-person pairs? Why more than one?

### Exercise 25 — Cluster Count Matching Gold

If one cluster over-merges while another under-merges, can the cluster count still equal the gold count? Which additional metrics catch this?

### Exercise 26 — Missing C003 in Source

C003 drops out while the manifest expects 12 IDs. What must the operational gate emit?

### Exercise 27 — Two ID Sets With Identical COUNT

C003 disappears while C999 arrives, leaving `actual=12`. Why can't `COUNT=12` guarantee completeness?

### Exercise 28 — Unresolved Review

Delete the C006/C007 row from the review ledger. What happens to pending count, cluster count, and the gate?

### Exercise 29 — Review Violating Hard Contradiction

If a reviewer logs `APPROVED` for C010/C012 despite `REJECT` for `DOB_CONFLICT`, how must the gate respond?

### Exercise 30 — Spoofed Verification Flags

If `phone_verified` is flipped true on C010, C011, and C012 while C012's name/DOB copy C010, which pairs wrongly trigger `AUTO`? What check catches it?

### Exercise 31 — Invalid Phone

C004 carries raw phone `"not-a-phone"`. What does `norm_phone` yield, and which gate blocks it?

### Exercise 32 — Duplicate Delivery

C001 is delivered twice while accepted profiles remain 12 unique IDs. Contrast attempt count vs logical ID count.

### Exercise 33 — Contact Update

C003 changes phones while still lacking email. What breaks if blocking keys only read current email/phone? What techniques mitigate this?

### Exercise 34 — Survivorship for E-A

For `{C001, C002, C003}`, policy prioritizes CRM verified email ahead of APP/POS. Which source supplies email, and may C002's raw email be deleted?

### Exercise 35 — Unverified Email on E-C

Once a reviewer approves C006/C007 as the same person, does `chau.le@example.test` automatically become verified?

### Exercise 36 — Access Permissions

Does linking a logical entity automatically transfer credentials, roles, permissions, or consent across accounts?

### Exercise 37 — Revoked Verified Proof

A verification proof supporting C010–C011 is revoked. What must happen to edges, graph revisions, and downstream consumers?

### Exercise 38 — Hashing PII

Why are unsalted SHA-256 hashes of phone numbers or emails vulnerable to dictionary attacks? What is a safer alternative?

### Exercise 39 — Six DQ Dimensions

Give one concrete check per dimension (completeness, validity, accuracy, consistency, uniqueness, timeliness) in identity resolution.

### Exercise 40 — Production Capstone

Design a **DATA_QUALITY** pipeline for tens of millions of profiles spanning multiple sources, tenants, delayed corrections, unverified shared contacts, household identities, privacy redaction, review queues, and false-merge incidents. Cover contracts, SQL/Java, independent labels, monitoring, release gates, audit, and rollback.

### Answers and Explanations

1. **12 − 7 = 5 surplus profiles** under a one-profile-per-person model. This is not the pair count because a 3-profile group creates three pairwise links, not two.
2. **12×11/2 = 66 unordered pairs.** Ordering `left_id < right_id` prevents double-counting symmetric pairs.
3. **6 positive pairs** = 3+1+1+1; **60 negative pairs** = 66−6.
4. `C001` identifies one raw profile; `E-A` is the fixture's gold person label. **Never feed `E-A` into matching features**, as production lacks gold labels and doing so causes label leakage.
5. Both `"Nguyễn Văn An"` and `"NGUYEN VAN AN"` become **`nguyen van an`**; `"Đặng Kim Lan"` becomes **`dang kim lan`**. Map `Đ/đ` explicitly because Unicode NFD does not decompose `đ` into `d`.
6. Both yield **`0912345678`**; raw forms differ in spaces, hyphens, and `+84` prefix. Always preserve raw strings alongside parser versions.
7. **Not automatically.** Plus-sign semantics vary across mail providers; blind alias stripping can falsely collapse distinct mailboxes or mask shared aliases.
8. **No.** NULL/blank indicates missing evidence, never a shared key. `COALESCE` to `''` fabricates false candidates across every email-less profile.
9. **12 raw rows / 12 distinct IDs; 2 missing emails, 2 missing phones, 8 verified emails, 7 verified phones.** These counts do not yet reveal 7 people.
10. **8 pairs:** C001–C002, C001–C003, C002–C003, C004–C005, C006–C007, C010–C011, C010–C012, C011–C012. The last two are false candidates via unverified phone `0900000001`.
11. **58 pairs pruned**, a reduction of **58/66 ≈ 87.88%**. Speeds fixture evaluation without proving production candidate recall.
12. **Recall = 6/6 = 100%; precision = 6/8 = 75%.** Recall measures positive coverage inside candidates; precision measures true share of candidates, not AUTO accuracy.
13. C006/C007's email is **unverified** and phones are NULL. Matching name + DOB suffices only for `HUMAN_REVIEW`; reviewers must validate independent proof.
14. The shared phone across all three is an **unverified shared contact**. C010/C011 match on verified email + name + DOB, whereas C012 has differing name/DOB and no shared verified proof; both pairs involving C012 return `REJECT / DOB_CONFLICT`.
15. C001/C003 share normalized name, DOB, and **mutually verified phone**, meeting `AUTO_MATCH` (`VERIFIED_PHONE`) even without C003's email.
16. **`AUTO_MATCH / VERIFIED_EMAIL_AND_PHONE`** because both verified email and verified phone agree alongside name and DOB.
17. **5 `AUTO_MATCH`, 1 `HUMAN_REVIEW`, 2 `REJECT`** across 8 candidates.
18. **TP 5, FP 0, FN 1, TN 60** across **66** pairs. C006–C007 is gold-positive yet held out of AUTO.
19. Precision **5/5 = 100%**; recall **5/6 ≈ 83.33%**. Counting a pending review pair as FN occurs solely in binary auto-only scoring; report `review_backlog=1` explicitly.
20. **TP 6, FP 0, FN 0, TN 60** (100% fixture pairwise precision/recall). `APPROVED` requires authorized reviewers, trusted independent proof, timestamps, policy versions, and audit trails — never consulting gold labels.
21. Group E-A forms a triangle of **three pair edges where only two unions alter graph components**. Adding E-B (1 union) and E-F (1 union) yields **4** effective unions from 5 AUTO edges.
22. **8 clusters:** `{C001,C002,C003}`, `{C004,C005}`, `{C006}`, `{C007}`, `{C008}`, `{C009}`, `{C010,C011}`, `{C012}`.
23. Approving C006/C007 performs one more union, reaching **7 clusters** and **5 successful unions** (4 AUTO + 1 reviewed).
24. Merging C012 into `{C010, C011}` introduces **two false co-membership pairs**: C010–C012 and C011–C012. One bad bridge corrupts multiple implied relationships.
25. **Yes.** Over-merging shrinks counts while under-merging inflates counts, offsetting each other. Verify exact membership sets, pairwise precision/recall, false cross-person pairs, cannot-link checks, and cluster purity.
26. **`BLOCKED_SOURCE_POPULATION`**: expected 12, observed 11, missing C003. Never interpret missing profiles as fewer duplicates.
27. `COUNT=12` still passes when C003 vanishes and C999 enters. Enforce **exact set equality / anti-joins on expected IDs** alongside duplicate checks rather than row counts.
28. **`pending_reviews=1`, final cluster count = 8, gate `HOLD_REVIEW_PENDING`.** Never mark E-C resolved without proof.
29. **`BLOCKED_UNAUTHORIZED_REVIEW`** because `APPROVED` targets a pair the matcher never sent to `HUMAN_REVIEW`; preserve `REJECT / DOB_CONFLICT` and route through formal exception governance.
30. C010–C012 and C011–C012 trigger **false `AUTO_MATCH`** after tampering; only an independent gold oracle catches the two FPs, whereas internal field consistency checks miss them. Require immutable raw snapshots, signed verification proofs, and cannot-link constraints.
31. `norm_phone` becomes **NULL due to invalid format** and the operational gate returns **`BLOCKED_NORMALIZATION`**. Never coerce malformed phones to NULL and falsely declare C004–C005 non-duplicates.
32. **13 delivery attempts vs 12 accepted logical profile IDs.** Enforce idempotency by source event/profile version without multiplying business profiles.
33. C001–C003 / C002–C003 risk **falling out of blocking** once C003 changes phones while lacking email. Mitigate with historical effective-dated verified contacts, trusted cross-system IDs, secondary approved blocks, and recall sampling — never auto-merging solely on name + DOB.
34. Under the stated priority, select **C001 CRM's verified email** with full provenance while preserving C002's raw email and all profile histories untouched.
35. **No.** Approving an identity match never verifies mailbox ownership. E-C's email stays **`PENDING_VERIFICATION`**, requiring dedicated verification proof.
36. **No.** Identity linking is distinct from authentication, authorization, and consent. Enforce scoped access rules across accounts, tenants, and purposes.
37. Log proof revocation as a new event, re-evaluate dependent edges, rebuild impacted components under a new graph revision while keeping history intact, re-check consent/access, atomically publish the split mapping, and sync downstream caches/consumers.
38. Phone numbers and emails inhabit small, guessable domains easily cracked via unsalted dictionary attacks. Prefer **keyed HMAC / managed tokenization** with key rotation, access controls, and minimal metadata leakage.
39. **Completeness:** expected profile IDs and required fields; **Validity:** phone/email format; **Accuracy:** true person match via trusted audits; **Consistency:** DOB/identity contradictions; **Uniqueness:** logical ID and entity duplicate controls; **Timeliness:** `FINAL` sources, review SLAs, and correction latency.
40. Architecture: versioned sources/manifests/partitions; schema + PII classifiers; versioned Unicode/phone/email normalizers; skew-guarded HMAC blocking; explainable `AUTO`/`REVIEW`/`REJECT`/`UNKNOWN` matchers with trusted proofs; cluster-wide cannot-link guards; independent labeled samples across candidates and non-candidates, pairwise+cluster metrics, and mutation suites; RBAC/SLA review queues; provenance/consent-backed field survivorship; event-sourced graph revisions, stable entity IDs, idempotent publication, privacy-safe APIs; alerts on false merges/unknowns/backlogs, audit trails, and unmerge/rollback runbooks.

## 17. Comprehensive Practice Checklist

- [ ] Define the **business purpose**, false-merge risk tolerance, and downstream consumers.
- [ ] Distinguish source `profile_id` from logical person/`entity_id`.
- [ ] Maintain an **independent expected-ID manifest** and `FINAL` source snapshot.
- [ ] Check duplicate source IDs, missing/extra IDs, and partition inventories.
- [ ] Retain `source_system`, `source_updated_at`, raw token types, and field provenance.
- [ ] Never overwrite raw values with normalized comparison keys.
- [ ] Version **normalization policies**, explicitly handling Vietnamese diacritics and `đ/Đ`.
- [ ] Test phone/email parsers across country formats, invalid inputs, and NULLs.
- [ ] Never turn NULL, whitespace, or placeholders into shared blocking keys.
- [ ] Never strip email plus-aliases or dots without explicit provider policy.
- [ ] Require **trusted authorities/proofs** behind verified flags rather than client booleans.
- [ ] Separate personal contacts from shared household or proxy contacts.
- [ ] Deduplicate unordered candidate pairs so each pair is evaluated once.
- [ ] Track candidate volumes, key skew/overflow, and missing evidence.
- [ ] Sample outside blocking candidates to measure true candidate recall.
- [ ] Prohibit independent gold labels from entering production matching features.
- [ ] Produce explicit **reason codes** explaining every pair decision.
- [ ] Require strong corroborated proof and hard-contradiction checks for `AUTO_MATCH`.
- [ ] Keep `HUMAN_REVIEW` as pending abstention rather than auto-merging.
- [ ] Distinguish contradiction `REJECT`s from insufficient-evidence `REJECT`s.
- [ ] Never classify `UNKNOWN`/`ERROR`/`NOT_RUN` as confirmed negatives.
- [ ] Record reviewer role, authorization, proof ref, and timestamp in the review ledger.
- [ ] Prevent unauthorized reviews from overriding hard `REJECT` decisions.
- [ ] Version source, reference, normalization, match, review, and cluster policies.
- [ ] Maintain an independent pair-level golden oracle covering false candidates.
- [ ] Test NULL/blank handling, malformed formats, accents, casing, and country prefixes.
- [ ] Test false-merge resistance on shared unverified phone numbers.
- [ ] Test missing source IDs, duplicate deliveries, and stale corrections.
- [ ] Test coherent tampering on names/DOBs/verified flags via independent oracles.
- [ ] Measure TP/FP/FN/TN across **all pairs** or representative labeled samples.
- [ ] Report `AUTO` precision/recall separately from blocking precision/recall.
- [ ] Track review coverage, queue age, reviewer disagreements, and appeals.
- [ ] Build cluster unions strictly from approved `AUTO`/`REVIEW_APPROVED` edges.
- [ ] Validate cannot-links and trusted conflicts across **all cross-cluster member pairs**.
- [ ] Measure over-merge, under-merge, and implied cross-person pairs.
- [ ] Never verify graph accuracy solely from final cluster count.
- [ ] Assign stable surrogate entity IDs with versioned graph mappings and history.
- [ ] Apply field survivorship by source trust, verification, and consent instead of “latest wins”.
- [ ] Attach `source_profile_id`, proof, version, and selection reason to every surviving field.
- [ ] Ensure logical entity linking never auto-grants account credentials or permissions.
- [ ] Keep raw PII out of general logs and support tickets.
- [ ] Enforce key governance and scoped ACLs on blocking tokens.
- [ ] Maintain runbooks for proof revocation, source fixes, and unmerging/splitting.
- [ ] Implement idempotency keys, replay fencing, and atomic graph publication swaps.
- [ ] Enforce downstream cache invalidation and ACKs whenever graph revisions change.
- [ ] Gate releases on source finality, review completion, cluster safety, and governance sign-off.
- [ ] Monitor all **six DATA_QUALITY dimensions** with explicit incident owners.
- [ ] Alert on false merges, sudden cluster shifts, review backlogs, and PII exposure.
- [ ] Never declare production `PASS` solely from a 100% synthetic fixture score.

**Conclusion:** **Normalizing and matching duplicate customer profiles** integrates **safe canonicalization, complete source manifests, identity proofs, matching policies, human review, graph clustering, and data governance**. Across this **12-profile / 7-person** fixture, blocking reduces 66 pairs to **8 candidate pairs**; the matcher emits **5 `AUTO_MATCH`, 1 `HUMAN_REVIEW`, and 2 `REJECT`**, refusing to false-merge C012 on a shared unverified phone. Post-review, the graph narrows from **8 to 7 clusters**, matching independent labels strictly within this fixture. SQL and Java 17 verify each step, while **independent manifests, reason codes, golden tests, cluster-level constraints, field provenance, privacy controls, and unmerge procedures** equip the pipeline to catch real discrepancies without triggering dangerous false merges.
