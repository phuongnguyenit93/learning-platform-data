# Context-Aware Standardization of Addresses, Phone Numbers, and Identifiers

## Learning Objectives

In the **DATA_QUALITY** module, records arriving from CRMs, order systems, partners, and mobile apps often use different representations for the **exact same value**: `TP.HCM` and `Thành phố Hồ Chí Minh`, phone numbers `0912345678` and `+84 912 345 678`, or customer IDs `abc-009` and `ABC-009`. Standardization enables systems to **compare, link, and report consistently**, yet performing it without context can corrupt data: stripping leading zeros from IDs, merging distinct customers, updating administrative codes using the wrong historical catalog, or turning international phone numbers into Vietnamese numbers.

This lesson belongs to the **Data Standardization** chapter, focusing on **"Context-Aware Standardization of Addresses, Phone Numbers, and Identifiers."** The core is defining rules by **country, source system, tenant, data type, effective period, and business contract**, rather than applying a single `TRIM` function or universal regex everywhere.

After this lesson, learners can:

1. Distinguish **representation standardization**, **validity checks**, **authoritative verification**, and **entity resolution**.
2. Design address standardization by **component, administrative tier, country, and catalog version**, without guessing addresses from ambiguous strings.
3. Standardize phone numbers into international representation when **sufficient country context exists**, while retaining extensions and flagging unparseable numbers.
4. Standardize identifiers by **namespace and source rules**, preserving leading zeros and avoiding treating phone numbers/emails as permanent identities.
5. Write **PostgreSQL** and **Java 17+** code for profiling, attaching reason codes, enforcing quality gates, and recording lineage.
6. Measure standardization pass rates, items needing verification, and downstream pipeline impact across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

## 1. What Is Context-Aware Standardization?

**Standardization** converts a source representation into a canonical form **defined by a data contract**, while preserving traceability to original values and conversion steps. It must not be confused with "cleaning to look neat" or asserting real-world truth.

| Raw Value | Context | Safe Standardization | What Cannot Yet Be Concluded |
| --- | --- | --- | --- |
| `TP.HCM` | Approved Vietnam locality catalog | City code `HCM` in the illustrative catalog | Does not prove the street address physically exists. |
| `P. Mẫu 1` | HCM City, demo catalog | Assumed ward code `HCM-W01` | Cannot infer the equivalent ward at another point in time if catalogs change. |
| `0912345678` | Mobile number national format, `country=VN` | `+84912345678` per illustrative syntax rules | Does not confirm the number is assigned, active, or owned by that person. |
| `+84 912 345 678` | `country=VN` | `+84912345678` | Does not prove ownership from matching numbers. |
| `000123` | `source=CRM, tenant=A`, 6-digit ID | Preserve `000123` | Never cast to number `123`. |
| `abc-009` | `source=PARTNER`, case-insensitive ID per contract | `ABC-009` | Does not prove the partner issued a valid or non-duplicate ID. |
| `C100` | `tenant=A` and `tenant=B` | Two keys in **different namespaces** | Never merge customers solely because code strings match. |

### 1.1. Four Distinct Tasks to Separate

1. **Normalization/standardization:** transform representations—e.g., removing phone formatting spaces and prepending country code when justified.
2. **Validity:** check whether outputs satisfy **patterns, catalogs, domains, and policies**.
3. **Accuracy/verification:** confirm that phone numbers, addresses, or IDs **match an authoritative source**, not merely syntax.
4. **Entity resolution:** determine whether two records belong to the **same real-world entity** based on evidence, never relying solely on matching standardized strings.

A record with `phone_e164=+84912345678` does not guarantee the user owns that number. An address standardized down to the ward code does not guarantee an order is deliverable.

### 1.2. Minimum Standardization Contract

| Metadata | Question |
| --- | --- |
| `source_system` | Which source sent the data? Under which schema/version? |
| `tenant_id / namespace` | Are IDs unique per tenant, country, or system? |
| `country_context` | Which country does the phone/address belong to, and from which source did that context come? |
| `field_semantics` | Is this a mobile number, hotline, extension, customer ID, or transaction ID? |
| `catalog_version` | Which version of administrative catalogs, aliases, and prefixes applies? |
| `effective_at / observed_at` | For which period is the address or code valid? |
| `normalization_policy_version` | Which transformation rule applies so it can be replayed? |
| `confidence / verification_state` | Is there verification evidence, syntax parse only, or review needed? |
| `raw_value` | Is the original input preserved, including diacritics, casing, and whitespace? |

Principle of **preservation and reproducibility**: retain **raw**, standardized values, and **rule/catalog versions**; never overwrite source data such that why outputs changed becomes untraceable.

## 2. Why There Is No One-Size-Fits-All Standardization Rule

The exact same representation carries different meanings across contexts:

- `00123` is a **five-character** text ID; casting to integer `123` strips leading zeros. Yet `quantity=00123` can validly mean the number 123.
- `1.234` may mean one thousand two hundred thirty-four or decimal 1.234 depending on locale/contract; never normalize without knowing the format.
- `(02) 1234 5678` could match different national numbering plans; stripping punctuation alone cannot identify country or number type.
- `P. Mẫu 1` cannot uniquely resolve a ward code from name alone, because the same short name can appear across multiple cities or administrative eras.
- `ABC-009` and `abc-009` match only if the **source confirms identifier case-insensitivity**. Other systems distinguish two IDs by case.
- `0`, `N/A`, and empty strings may be placeholders in one source, yet valid or distinct in another.

Accordingly, design standardization APIs taking at least **`value + semantic_type + source + namespace + locale/country + as_of + policy_version`** whenever those dimensions apply.

A safe processing order:

~~~mermaid
flowchart TD
    A["Raw value + source/tenant/country + observed_at"] --> B["Determine field semantics & contract version"]
    B --> C["Check required context & raw completeness"]
    C --> D["Minimal technical normalization: trim, Unicode, spaces"]
    D --> E["Catalog lookup/parse by data kind"]
    E --> F{"Exactly one valid interpretation?"}
    F -->|Yes| G["Canonical candidate + rule/version + lineage"]
    F -->|Missing/ambiguous| H["HOLD / REVIEW / do not guess"]
    F -->|Clear violation| I["BLOCK / quarantine"]
    G --> J["Independent verification if consumer requires"]
    J --> K{"Quality gate"}
    K -->|PASS| L["Publish"]
    K -->|HOLD/BLOCK| H
~~~

**Standardization can succeed while verification stays `UNKNOWN`**; store both states separately.

## 3. Address Standardization: Component Parsing and Administrative Versions

### 3.1. Addresses Are Structured Data

An address typically comprises:

| Component | Illustrative Example | Note |
| --- | --- | --- |
| `country_code` | `VN` | Never infer solely from text language. |
| `administrative_area` | Province/city code from catalog | Codes must tie to versions/effective dates. |
| `subdivision_code` | Ward/commune code from catalog | Requires parent scope; never JOIN by name alone. |
| `street_line` | `12 Đường Hoa Mai` | Preserve house number, alley, floor, unit; never split inaccurately. |
| `building/unit` | `Tầng 3, Căn 03` | Often essential for delivery. |
| `postal_code` | Only when provided by source/required by contract | Never fabricate postal codes. |
| `address_type` | Shipping, contact, legal | Different types share structure yet follow different rules. |
| `valid_from / valid_to` | Effective period of the address | User addresses change over time. |

A string `"12 Đường Hoa Mai, P. Mẫu 1, TP.HCM"` can be partially split by rules, yet confirming **ward codes and real streets** requires reference data. For free-form inputs, store `parsed_components`, `parse_confidence`, and `review_reason` instead of claiming factual accuracy.

### 3.2. Never Collapse All Name Variants Into One Address

- **Approved aliases:** `TP.HCM` and `TP HCM` can map to the same city code in the catalog.
- **Identical names across regions:** `Phường Mẫu 1` in HCM and in Hanoi in the fixture represent **two distinct codes**.
- **Old vs. new names:** administrative boundaries get reorganized; map by **catalog version and valid interval** rather than bulk-replacing strings across all historical records.
- **Missing lower tier:** an address with a city yet missing ward is not universally invalid; shipping consumers may mandate it while city-level analytics may allow it.
- **Vietnamese diacritics:** Unicode NFC enforces consistent encoding, whereas **stripping diacritics** risks merging distinct names; use only verified aliases.

> Labels like **"Phường Mẫu 1"**, **"Phường Mẫu 2"**, and codes `HCM-W01`, `HAN-W01` below are **entirely fictional**, not asserting real administrative units. In production, use official catalogs matching the applicable period and scope.

### 3.3. Standardization Is Not Geocoding

| Step | Permitted Conclusion |
| --- | --- |
| Address parsing | Syntactically identifies candidate components. |
| Versioned alias lookup | Components correspond to **a catalog code** at the given timestamp. |
| Geocoding via suitable service | Yields candidate coordinates with confidence and provider info. |
| Delivery verification | Address is **deliverable** by a specific carrier at a specific time. |

Never treat low-confidence geocoding coordinates as absolute proof of address accuracy. Address services can also change coding across updates; record `geocoder_version` and `match_confidence` if used.

## 4. Context-Aware Phone Standardization by Country

### 4.1. National vs. International Formats

In this learning exercise, the contract models Vietnamese mobile numbers:

- National format **`0` + 9 digits**, e.g., `0912345678`.
- International format **`+84` + 9 digits**, e.g., `+84912345678`.
- When `country_context=VN`, `0912345678` can convert to `+84912345678` by stripping leading `0` and prepending `+84`.
- `+84 912 345 678` strips formatting spaces to become `+84912345678`.

This is a **simplified practice syntax pattern**, **not a complete validator for national numbering plans**. Passing the pattern does not prove a mobile number is allocated or active. In production, use an international phone library with maintained numbering-plan metadata plus country/number-type contracts.

| Source Value | Context | Example Output | Status |
| --- | --- | --- | --- |
| `0912345678` | `VN` | `+84912345678` | Parsed under illustrative pattern. |
| `+84 912 345 678` | `VN` | `+84912345678` | Same canonical form as above. |
| `12345` | `VN` | None | Fails contract pattern. |
| `+1 415 555 2671` | `VN`, source permits VN only | Do not auto-convert | Country mismatch against contract; handle per policy. |
| `912345678` | `VN` | Never auto-prepend `0` | Could lack prefix or follow a different format. |
| `0912345678 x123` | `VN` | Never delete `x123` silently | Extensions must be extracted and stored separately per contract. |
| `00 84 912 345 678` | No international dialing prefix rule for source | Never assume `+84...` | Must confirm dialing prefix and source country. |

### 4.2. E.164 and Semantic Limitations

**E.164** is an international phone format combining country code and national number; output strings commonly appear as `+<country-code><national-number>` (the plus sign is a standard presentation convention). `canonical_phone` can use that format, yet:

- Extensions/PBX lines **do not belong inside the main E.164 number**; store them in a separate field.
- Country **cannot be inferred from the customer's name language**; Vietnamese users may use foreign phone numbers.
- Phone numbers can be recycled to new subscribers, so **never use phone numbers as permanent identity keys**.
- Sharing one number across accounts can be legitimate for families/hotlines; define separate uniqueness policies.
- **Successful SMS OTP** proves control over a number at one point in time, not legal identity or perpetual ownership.

Never log raw phone numbers in metric labels or broad-access logs. Apply access controls and appropriate retention limits.

## 5. Standardizing Identifiers: Namespaces, Zero-Padding, and Versions

### 5.1. Identifiers Are Contracted Strings, Not Measurements

Suppose `CRM` defines customer IDs as **exactly 6 digits** preserving leading zeros, while `PARTNER` defines **3 letters + hyphen + 3 digits**, case-insensitive. In the example:

| Source | Value | Verdict |
| --- | --- | --- |
| CRM | `000123` | Pattern-valid. |
| CRM | `123` | **Never auto-pad `000`**; verify whether the ID really is `000123`. |
| CRM | `00123` | Distinct from `000123` and wrong length if contract requires 6 digits. |
| PARTNER | `abx-009` | Standardizes to `ABX-009` per source rule. |
| PARTNER | `AB-009` | Fails the illustrative source pattern. |
| CRM tenant A | `000123` | Not assumed to be the same customer as CRM tenant B `000123`. |

**ID uniqueness** must be scoped to `(source_system, tenant_id, canonical_id)` or an approved scope. A warehouse-wide `UNIQUE(canonical_id)` creates false collisions across tenants.

### 5.2. When May Punctuation Be Stripped or Casing Changed?

- `BTRIM`/`strip` outer whitespace only when permitted by contract.
- Convert to uppercase only when IDs are **case-insensitive**.
- Never remove `-`, `/`, dots, or leading zeros if they can carry identifier significance.
- Never replace placeholders `UNKNOWN`, `N/A`, `0` with NULL unless confirmed by the data owner.
- For Unicode, pick **NFC** as technical baseline when needed, yet test **NFKC** (compatibility folding) carefully, since it can alter meaningful identifier characters.
- When codes get retired/reused, track `(key, valid_from, valid_to, identity_id)` history; normalization **does not solve ownership over time**.

### 5.3. Code Standardization Is Not Entity Merging

Two rows sharing `canonical_id` within the same namespace require **uniqueness checks at the right grain**. If they are two CDC events of different versions, that can be totally valid. If they are two current records for two different people, it is a severe defect. **Never run `SELECT DISTINCT` to drop one row** before gathering evidence.

Standardized addresses and phone numbers aid duplicate candidate discovery, yet **entity resolution** needs its own sources and rules: `POSSIBLE_MATCH` must never auto-promote to `SAME_PERSON_VERIFIED`.

## 6. PostgreSQL Practice: Standardizing 12 Contact Records

This exercise runs in **a single PostgreSQL session** using temporary tables. All ward names and ward codes are **fictional**; phone numbers are format examples, not real contacts to call. Assume:

- `country_context='VN'` is trusted metadata from the source.
- Cities/wards must resolve via the **demo catalog** and are both mandatory for delivery flows.
- `CRM` and `PARTNER` enforce **different** customer ID rules.
- Phone validation accepts only this lesson's VN patterns; other international numbers need separate rules.
- Canonicalization **does not confirm** phone ownership, address deliverability, or registered IDs.

### 6.1. Raw Data with Multiple Variants

~~~sql
CREATE TEMP TABLE raw_contacts (
    row_id          bigint PRIMARY KEY,
    batch_id        text NOT NULL,
    source_system   text NOT NULL,
    tenant_id       text NOT NULL,
    country_context text,
    city_raw        text,
    ward_raw        text,
    address_line_raw text,
    phone_raw       text,
    customer_id_raw text,
    observed_at     timestamptz NOT NULL
);

INSERT INTO raw_contacts (
    row_id, batch_id, source_system, tenant_id,
    country_context, city_raw, ward_raw, address_line_raw,
    phone_raw, customer_id_raw, observed_at
) VALUES
    (1, 'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', ' 12 Đường Hoa   Mai ',
     '0912345678', '000123', '2026-12-09 08:00+00'),
    (2, 'b001', 'CRM', 'A', 'VN',
     'Tp HCM', 'Phường Mẫu 1', '12 Đường Hoa Mai',
     '+84 912 345 678', ' 000123 ', '2026-12-09 08:05+00'),
    (3, 'b001', 'CRM', 'B', 'VN',
     'Hà Nội', 'Phường Mẫu 1', '5 Phố Sen',
     '0987654321', '000123', '2026-12-09 08:10+00'),
    (4, 'b001', 'CRM', 'A', 'VN',
     'Hà Nội', 'P. Mẫu 1', '7 Phố Trúc',
     '0933445566', '000124', '2026-12-09 08:15+00'),
    (5, 'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 9', '8 Đường Lúa',
     '0901234567', '000125', '2026-12-09 08:20+00'),
    (6, 'b001', 'CRM', 'A', 'VN',
     'TP.HCM', NULL, '8 Đường Tre',
     '0901234568', '000126', '2026-12-09 08:25+00'),
    (7, 'b001', 'CRM', 'A', 'VN',
     'Thành phố không rõ', 'P. Mẫu 1', '10 Đường Cây',
     '0901234569', '000127', '2026-12-09 08:30+00'),
    (8, 'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', '3 Đường Sáng',
     '12345', '000128', '2026-12-09 08:35+00'),
    (9, 'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', '3 Đường Sáng',
     '0901234570', '123', '2026-12-09 08:40+00'),
    (10,'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', '3 Đường Sáng',
     '0901234571', NULL, '2026-12-09 08:45+00'),
    (11,'b001', 'PARTNER', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', '14 Đường Nắng',
     '0901234572', 'abx-009', '2026-12-09 08:50+00'),
    (12,'b001', 'CRM', 'A', 'VN',
     'TP.HCM', 'P. Mẫu 1', '15 Đường Mây',
     '+1 415 555 2671', '000129', '2026-12-09 08:55+00');
~~~

Rows **1 and 2** share CRM/A code `000123`, phone number, and address after standardization. They are **duplicate candidates for profiling**, not proof of two customers or one customer; they could be two update events. Row **3** shares `000123` yet sits in **tenant B**, so it does not collide in namespace with the first two rows.

### 6.2. Explicitly Scoped Alias Catalogs

The lesson uses catalog **`demo-v1`**. City names map to illustrative internal codes, while fictional ward names resolve **scoped within a city**.

~~~sql
CREATE TEMP TABLE city_aliases (
    catalog_version text NOT NULL,
    country_code text NOT NULL,
    alias_token text NOT NULL,
    city_code text NOT NULL,
    city_display text NOT NULL,
    PRIMARY KEY (catalog_version, country_code, alias_token)
);

INSERT INTO city_aliases VALUES
    ('demo-v1','VN','tp.hcm','HCM','Thành phố Hồ Chí Minh'),
    ('demo-v1','VN','tp hcm','HCM','Thành phố Hồ Chí Minh'),
    ('demo-v1','VN','hồ chí minh','HCM','Thành phố Hồ Chí Minh'),
    ('demo-v1','VN','tp. hồ chí minh','HCM','Thành phố Hồ Chí Minh'),
    ('demo-v1','VN','hà nội','HAN','Thành phố Hà Nội'),
    ('demo-v1','VN','hn','HAN','Thành phố Hà Nội');

CREATE TEMP TABLE ward_aliases (
    catalog_version text NOT NULL,
    city_code text NOT NULL,
    alias_token text NOT NULL,
    ward_code text NOT NULL,
    ward_display text NOT NULL,
    PRIMARY KEY (catalog_version, city_code, alias_token)
);

INSERT INTO ward_aliases VALUES
    ('demo-v1','HCM','p. mẫu 1','HCM-W01','Phường Mẫu 1'),
    ('demo-v1','HCM','p mẫu 1','HCM-W01','Phường Mẫu 1'),
    ('demo-v1','HCM','phường mẫu 1','HCM-W01','Phường Mẫu 1'),
    ('demo-v1','HAN','p. mẫu 1','HAN-W01','Phường Mẫu 1'),
    ('demo-v1','HAN','phường mẫu 1','HAN-W01','Phường Mẫu 1'),
    ('demo-v1','HAN','p. mẫu 2','HAN-W02','Phường Mẫu 2');
~~~

**Never** JOIN wards solely by `"Phường Mẫu 1"`: HCM and HAN yield **two distinct ward codes**. In production, catalogs also store **`valid_from/valid_to`, administrative decree versions, and lineage**. `demo-v1` is a fixed illustration, not a live official boundary catalog.

### 6.3. Technical Normalization While Preserving Raw

~~~sql
CREATE TEMP VIEW contact_tokens AS
SELECT
    r.*,
    NULLIF(
        LOWER(REGEXP_REPLACE(BTRIM(city_raw),
                            '[[:space:]]+', ' ', 'g')), ''
    ) AS city_token,
    NULLIF(
        LOWER(REGEXP_REPLACE(BTRIM(ward_raw),
                            '[[:space:]]+', ' ', 'g')), ''
    ) AS ward_token,
    NULLIF(
        REGEXP_REPLACE(BTRIM(address_line_raw),
                       '[[:space:]]+', ' ', 'g'), ''
    ) AS address_line_clean,
    NULLIF(
        REGEXP_REPLACE(BTRIM(phone_raw), '[ ().-]', '', 'g'), ''
    ) AS phone_token,
    NULLIF(UPPER(BTRIM(customer_id_raw)), '') AS id_token
FROM raw_contacts r;
~~~

These steps adjust only **whitespace/casing per example policy**; source values remain in `*_raw` columns. PostgreSQL `LOWER` follows environment/collation settings; to guarantee consistent Unicode across systems, normalize NFC at boundaries and run cross-platform tests. **Never strip Vietnamese accents** or "fix" addresses by substituting uncataloged near-matches.

### 6.4. Context-Scoped City and Ward Lookup

~~~sql
CREATE TEMP VIEW contact_candidates AS
SELECT
    t.*,
    c.city_code,
    c.city_display,
    w.ward_code,
    w.ward_display,
    CASE
        WHEN t.country_context = 'VN'
         AND t.phone_token ~ '^0[0-9]{9}$'
            THEN '+84' || SUBSTRING(t.phone_token FROM 2)
        WHEN t.country_context = 'VN'
         AND t.phone_token ~ '^[+]84[0-9]{9}$'
            THEN t.phone_token
        ELSE NULL
    END AS phone_e164_candidate
FROM contact_tokens t
LEFT JOIN city_aliases c
  ON c.catalog_version = 'demo-v1'
 AND c.country_code = t.country_context
 AND c.alias_token = t.city_token
LEFT JOIN ward_aliases w
  ON w.catalog_version = 'demo-v1'
 AND w.city_code = c.city_code
 AND w.alias_token = t.ward_token;
~~~

In the demo dataset, rows 1 and 2 both produce `phone_e164_candidate=+84912345678` and `(HCM, HCM-W01)`. Rows 3 and 4 return ward code `HAN-W01` even though ward text resembles HCM.

Never equate a parsed phone with `phone_verified=true`. Naming the column `phone_e164_candidate` intentionally signals it is a **pattern-based proposed canonical form**, lacking subscriber verification.

### 6.5. Assigning Per-Field Statuses

~~~sql
CREATE TEMP VIEW contact_field_status AS
SELECT
    c.*,
    CASE
        WHEN c.country_context IS NULL
            THEN 'MISSING_COUNTRY_CONTEXT'
        WHEN c.country_context <> 'VN'
            THEN 'UNSUPPORTED_COUNTRY_CONTEXT'
        WHEN c.city_token IS NULL
            THEN 'MISSING_CITY'
        WHEN c.city_code IS NULL
            THEN 'UNRESOLVED_CITY'
        ELSE 'RESOLVED'
    END AS city_status,
    CASE
        WHEN c.ward_token IS NULL
            THEN 'MISSING_WARD'
        WHEN c.city_code IS NULL
            THEN 'PARENT_CITY_UNRESOLVED'
        WHEN c.ward_code IS NULL
            THEN 'UNRESOLVED_WARD'
        ELSE 'RESOLVED'
    END AS ward_status,
    CASE
        WHEN c.phone_token IS NULL
            THEN 'MISSING_PHONE'
        WHEN c.country_context IS NULL
            THEN 'MISSING_COUNTRY_CONTEXT'
        WHEN c.country_context <> 'VN'
            THEN 'UNSUPPORTED_COUNTRY_CONTEXT'
        WHEN c.phone_e164_candidate IS NOT NULL
            THEN 'PARSED'
        WHEN c.phone_token ~ '^[+][0-9]+$'
            THEN 'PHONE_COUNTRY_MISMATCH'
        ELSE 'INVALID_PHONE_PATTERN'
    END AS phone_status,
    CASE
        WHEN c.id_token IS NULL
            THEN 'MISSING_IDENTIFIER'
        WHEN c.source_system = 'CRM'
         AND c.id_token ~ '^[0-9]{6}$'
            THEN 'RESOLVED'
        WHEN c.source_system = 'PARTNER'
         AND c.id_token ~ '^[A-Z]{3}-[0-9]{3}$'
            THEN 'RESOLVED'
        WHEN c.source_system NOT IN ('CRM', 'PARTNER')
            THEN 'UNSUPPORTED_SOURCE'
        ELSE 'INVALID_IDENTIFIER_PATTERN'
    END AS id_status
FROM contact_candidates c;

CREATE TEMP VIEW contact_decisions AS
SELECT
    f.*,
    CASE
        WHEN id_status IN (
            'MISSING_IDENTIFIER', 'INVALID_IDENTIFIER_PATTERN'
        ) OR phone_status IN (
            'MISSING_PHONE',
            'INVALID_PHONE_PATTERN',
            'PHONE_COUNTRY_MISMATCH'
        ) THEN 'BLOCK'
        WHEN id_status <> 'RESOLVED'
          OR phone_status <> 'PARSED'
          OR city_status <> 'RESOLVED'
          OR ward_status <> 'RESOLVED'
            THEN 'HOLD'
        ELSE 'PASS'
    END AS row_gate
FROM contact_field_status f;
~~~

Illustrative policy in the lesson:

- **BLOCK:** missing/malformed mandatory ID, VN phone failing pattern or violating country contract.
- **HOLD:** unmapped city/ward, or missing context needed to decide. Never pick a similar-looking city/ward automatically.
- **PASS:** fields **pass the illustrative standardization rules**, not proof of deliverable addresses or verified phone numbers.

Production systems may set different rules: for city-level analytics, **missing ward might be `WARN`**. Conversely, COD delivery may require verified address and phone prior to dispatch. **Severity depends on the consumer.**

### 6.6. Verifying Sample Results

~~~sql
SELECT
    row_id,
    source_system, tenant_id,
    city_code, ward_code,
    phone_e164_candidate,
    id_token AS canonical_customer_id,
    city_status, ward_status, phone_status, id_status,
    row_gate
FROM contact_decisions
ORDER BY row_id;

SELECT
    row_gate,
    COUNT(*) AS rows
FROM contact_decisions
GROUP BY row_gate
ORDER BY row_gate;
~~~

Reference output:

| Row | Gate | Reason / Notable Point |
| --- | --- | --- |
| 1 | PASS | `TP.HCM`, `P. Mẫu 1`, `0912345678`, `000123` standardize cleanly. |
| 2 | PASS | Matches row 1 canonical city/ward/phone/ID; check duplicates separately. |
| 3 | PASS | Tenant B uses `000123` validly in another namespace; ward `HAN-W01`. |
| 4 | PASS | Same ward name as HCM yet city HAN gives ward code `HAN-W01`. |
| 5 | HOLD | `P. Mẫu 9` lacks an alias in the demo catalog. |
| 6 | HOLD | Missing ward required by delivery policy. |
| 7 | HOLD | City absent from catalog; ward cannot be auto-assigned. |
| 8 | BLOCK | `12345` fails the illustrative VN phone pattern. |
| 9 | BLOCK | CRM ID `123` wrong length; never auto-pad to `000123`. |
| 10 | BLOCK | Missing mandatory customer ID. |
| 11 | PASS | PARTNER `abx-009` → `ABX-009` per source rule. |
| 12 | BLOCK | `+1...` violates VN-only contract; inspect context. |

Total: **12 rows**, **5 PASS**, **3 HOLD**, **4 BLOCK**. Only **5 rows pass standardization checks in the fixture**; never call them **"5 accurate addresses/phone numbers."** HOLD rows preserve raw data for review and can be reprocessed once catalogs are updated.

### 6.7. Separating Per-Rule Findings; Do Not Sum Findings Into Row Counts

~~~sql
CREATE TEMP VIEW contact_rule_findings AS
SELECT row_id, batch_id, source_system, tenant_id,
       'CITY'::text AS field_group, city_status AS rule_result
FROM contact_decisions
WHERE city_status <> 'RESOLVED'
UNION ALL
SELECT row_id, batch_id, source_system, tenant_id,
       'WARD', ward_status
FROM contact_decisions
WHERE ward_status <> 'RESOLVED'
UNION ALL
SELECT row_id, batch_id, source_system, tenant_id,
       'PHONE', phone_status
FROM contact_decisions
WHERE phone_status <> 'PARSED'
UNION ALL
SELECT row_id, batch_id, source_system, tenant_id,
       'IDENTIFIER', id_status
FROM contact_decisions
WHERE id_status <> 'RESOLVED';

SELECT
    field_group, rule_result, COUNT(*) AS finding_occurrences
FROM contact_rule_findings
GROUP BY field_group, rule_result
ORDER BY field_group, rule_result;

SELECT
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE row_gate = 'PASS') AS passed_rows,
    COUNT(*) FILTER (WHERE row_gate = 'HOLD') AS held_rows,
    COUNT(*) FILTER (WHERE row_gate = 'BLOCK') AS blocked_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE row_gate = 'PASS')
            / NULLIF(COUNT(*), 0), 2
    ) AS standardization_pass_pct
FROM contact_decisions;
~~~

The second query returns **`standardization_pass_pct = 5/12 ≈ 41.67%`**. If one row fails both city and ward, findings record **two occurrences** while only **one `row_id`** is affected. When counting records needing remediation, use `row_gate` or `COUNT(DISTINCT row_id)`; never sum finding counts and report that as failing row count.

### 6.8. Collisions: Detecting Matching Canonical Strings Without Auto-Merging

~~~sql
SELECT
    source_system,
    tenant_id,
    id_token AS canonical_customer_id,
    COUNT(*) AS observed_rows,
    COUNT(DISTINCT phone_e164_candidate) AS distinct_phones
FROM contact_decisions
WHERE row_gate = 'PASS'
GROUP BY source_system, tenant_id, id_token
HAVING COUNT(*) > 1
ORDER BY source_system, tenant_id, id_token;
~~~

Result: group **`CRM/A/000123` has 2 rows** (rows 1 and 2); `CRM/B/000123` sits in a separate namespace. If grain is "one current customer profile per ID," group A may be a **duplicate candidate**. If grain is "one profile-change event," both rows can be valid. Inspect `event_id`, `source_version`, and snapshots before deduplicating.

In particular, sharing `phone_e164_candidate` does not prove two rows belong to one person. Phone numbers can be shared or reassigned, as can addresses.

## 7. Java 17+: Standardizing by Country, Catalog, and Namespace

The Java 17+ snippet below uses only the **standard library** and runs standalone. It applies an illustrative catalog mirroring SQL and preserves **reason codes**, without promoting parsed values to verified facts.

~~~java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class ContextAwareStandardizer {
    enum Gate { PASS, HOLD, BLOCK }

    record RawContact(
        String source, String tenant, String country,
        String cityRaw, String wardRaw,
        String phoneRaw, String customerIdRaw
    ) {}

    record Result(
        Gate gate, String cityCode, String wardCode,
        String phoneCandidate, String canonicalCustomerId,
        List<String> reasons
    ) {}

    // Illustrative catalog: aliases are scoped by city.
    private static final Map<String, String> CITY = Map.of(
        "tp.hcm", "HCM",
        "tp hcm", "HCM",
        "hồ chí minh", "HCM",
        "hà nội", "HAN"
    );

    private static final Map<String, String> WARD = Map.of(
        "HCM|p. mẫu 1", "HCM-W01",
        "HCM|phường mẫu 1", "HCM-W01",
        "HAN|p. mẫu 1", "HAN-W01",
        "HAN|phường mẫu 1", "HAN-W01"
    );

    private static String token(String input) {
        if (input == null || input.isBlank()) return null;
        String value = Normalizer.normalize(input, Normalizer.Form.NFC)
            .strip().replaceAll("\\s+", " ")
            .toLowerCase(Locale.ROOT);
        return value.isBlank() ? null : value;
    }

    private static String phoneCandidate(String raw, String country) {
        if (raw == null || raw.isBlank()
                || !"VN".equals(country)) return null;
        String cleaned = raw.strip().replaceAll("[ ().-]", "");
        if (cleaned.matches("0[0-9]{9}")) {
            return "+84" + cleaned.substring(1);
        }
        if (cleaned.matches("[+]84[0-9]{9}")) {
            return cleaned;
        }
        return null;
    }

    static Result normalize(RawContact raw) {
        if (raw == null || raw.source() == null
                || raw.tenant() == null || raw.tenant().isBlank()) {
            return new Result(
                Gate.HOLD, null, null, null, null,
                List.of("MISSING_SOURCE_OR_NAMESPACE")
            );
        }

        List<String> reasons = new ArrayList<>();
        String city = null;
        String ward = null;
        String phone = null;
        String id = null;
        boolean block = false;
        boolean hold = false;

        if (!"VN".equals(raw.country())) {
            reasons.add("COUNTRY_CONTEXT_UNRESOLVED");
            hold = true;
        } else {
            city = CITY.get(token(raw.cityRaw()));
            if (city == null) {
                reasons.add("CITY_UNRESOLVED");
                hold = true;
            } else {
                String wardToken = token(raw.wardRaw());
                ward = wardToken == null ? null :
                    WARD.get(city + "|" + wardToken);
                if (ward == null) {
                    reasons.add("WARD_UNRESOLVED");
                    hold = true;
                }
            }

            phone = phoneCandidate(raw.phoneRaw(), raw.country());
            if (phone == null) {
                reasons.add("PHONE_NOT_ALLOWED_BY_VN_CONTRACT");
                block = true;
            }
        }

        String rawId = raw.customerIdRaw();
        if (rawId == null || rawId.isBlank()) {
            reasons.add("MISSING_CUSTOMER_IDENTIFIER");
            block = true;
        } else if ("CRM".equals(raw.source())) {
            String candidate = rawId.strip();
            if (candidate.matches("[0-9]{6}")) {
                id = candidate; // preserve leading zeros
            } else {
                reasons.add("INVALID_CRM_IDENTIFIER");
                block = true;
            }
        } else if ("PARTNER".equals(raw.source())) {
            String candidate = rawId.strip().toUpperCase(Locale.ROOT);
            if (candidate.matches("[A-Z]{3}-[0-9]{3}")) {
                id = candidate;
            } else {
                reasons.add("INVALID_PARTNER_IDENTIFIER");
                block = true;
            }
        } else {
            reasons.add("UNKNOWN_IDENTIFIER_NAMESPACE");
            hold = true;
        }

        Gate decision = block ? Gate.BLOCK : hold ? Gate.HOLD : Gate.PASS;
        if (reasons.isEmpty()) reasons.add("SYNTAX_AND_CATALOG_RESOLVED");
        return new Result(
            decision, city, ward, phone, id, List.copyOf(reasons)
        );
    }

    public static void main(String[] args) {
        RawContact good = new RawContact(
            "CRM", "A", "VN", "TP.HCM", "P. Mẫu 1",
            "0912345678", "000123"
        );
        RawContact badId = new RawContact(
            "CRM", "A", "VN", "TP.HCM", "P. Mẫu 1",
            "0901234570", "123"
        );
        RawContact unknownWard = new RawContact(
            "CRM", "A", "VN", "TP.HCM", "P. Mẫu 9",
            "0901234567", "000125"
        );

        System.out.println(normalize(good));
        // PASS / HCM / HCM-W01 / +84912345678 / 000123
        System.out.println(normalize(badId).gate());       // BLOCK
        System.out.println(normalize(unknownWard).gate()); // HOLD
    }
}
~~~

Java uses `Normalizer.Form.NFC` to minimize Unicode representation differences **without stripping accents**; catalogs must record aliases and versions for reproducible behavior. The `phoneCandidate` pattern covers only the lesson's assumed VN subset and does not replace a maintained phone library.

**Demo limitations:** Java uses static maps, lacks effective-date checks, skips phone verification services, does not connect to an identity registry, and omits international addresses. Production systems must track `catalog_version`, `observed_at`, and check which rules actually ran so `PASS` is never granted on missing evidence.

## 8. Standardization Over Time: Catalogs Change

The same administrative name can map to different codes after boundary reorganizations. Customers also change addresses and phone numbers over time. Therefore distinguish:

- **Source event time:** when the address/identifier was recorded in business operations.
- **Reference valid time:** effective period of an alias/administrative tier.
- **Ingestion time:** when the pipeline received the record (which can arrive very late).
- **Evaluation as-of:** when the pipeline evaluated the rules.
- **Catalog version:** rule snapshot used to reproduce outcomes.

A time-bounded catalog can be structured as:

~~~sql
-- Design pattern; does not need to run for the fixture.
CREATE TEMP TABLE address_alias_history (
    country_code text NOT NULL,
    parent_area_code text NOT NULL,
    alias_token text NOT NULL,
    canonical_area_code text NOT NULL,
    catalog_version text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

-- Lookup must simultaneously enforce:
-- a.country_code = r.country_context
-- a.parent_area_code = r.parent_area_code
-- a.alias_token = r.alias_token
-- r.observed_at >= a.valid_from
-- (a.valid_to IS NULL OR r.observed_at < a.valid_to)
-- And verify exactly 1 active assignment matches.
~~~

If an old name is reused or one alias maps to two regions within overlapping windows, flag **`AMBIGUOUS_MAPPING`**. Never pick `MIN(canonical_area_code)` or the latest `ingested_at` and claim accuracy.

To prevent silently rewriting historical reports on catalog updates:

1. Store `raw_components` and the original `catalog_version`.
2. When a new catalog ships, **create a new evaluation/snapshot** rather than overwriting old outputs without an audit trail.
3. Reconcile code-change counts, unresolvable addresses, and regional totals before–after.
4. If an address provider issues retroactive corrections, process timeline/lineage per policy.
5. Roll out downstream updates with versions and transition dates, particularly for regional reports.

## 9. Designing Data Contracts and Quality Gates

### 9.1. States to Separate

| State | Condition | Action |
| --- | --- | --- |
| **STANDARDIZED** | Exactly one valid conversion per contract/catalog | May use canonical representation within rule scope. |
| **VERIFIED** | Independent evidence of accuracy for address/phone/ID | Consumers trust per verification source's assurance level. |
| **UNRESOLVED** | Missing alias or unsupported catalog entry | HOLD; update references or review. |
| **AMBIGUOUS** | Multiple valid candidates or record matches multiple regions/IDs | HOLD; never auto-pick one. |
| **INVALID** | Proven violation of mandatory pattern/domain | BLOCK; quarantine and fix at producer. |
| **NOT_APPLICABLE** | Field is optional in this business state | Exclude from relevant denominator, stating reason clearly. |
| **PENDING_VERIFICATION** | Syntactically standardized yet awaiting ownership/deliverability proof | HOLD if consumer requires verification. |

**STANDARDIZED is not VERIFIED.** An E.164-parsed phone may pass the standardization gate for an aggregate count dashboard, while a high-value shipment gate may mandate independent phone/address verification.

### 9.2. Illustrative Severity Policy

| Finding | Gate | Reason |
| --- | --- | --- |
| Missing required customer ID on paid order | **BLOCK** | Cannot reliably identify reference key. |
| CRM ID `123` wrong length | **BLOCK** | Never fabricate `000123`; risk of misidentification. |
| Phone fails mandatory contract parse | **BLOCK** or HOLD by flow | Cannot use as standard contact without context. |
| City/ward absent from catalog | **HOLD** | Possibly missing alias or boundary shift; not proven wrong. |
| Ward maps to multiple active codes | **HOLD/BLOCK** | Must not assign wrong region. |
| Two records share canonical phone | **WARN/INVESTIGATE** | Do not conclude two identities are one. |
| Catalog version unpinned | **HOLD** | Lacks standardization evidence. |
| Phone ownership verified per policy and unexpired | Can **PASS_VERIFICATION** | Still does not prove absolute identity. |

Avoid indefinite `HOLD`s: set `recheck_due_at`, owner, deadline, required documentation, and escalation criteria to incident or BLOCK.

### 9.3. Quarantine and Replay Flow

~~~mermaid
flowchart LR
    A["Producer: raw contact"] --> B["Immutable raw + context"]
    B --> C["Rule & catalog version"]
    C --> D["Field statuses + canonical candidates"]
    D --> E{"Gate"}
    E -->|PASS| P["Curated canonical + lineage"]
    E -->|HOLD| H["Review queue / missing alias"]
    E -->|BLOCK| Q["Quarantine + producer feedback"]
    H --> R["Approved reference update"]
    Q --> S["Corrected source event"]
    R --> C
    S --> C
    D --> M["Metrics, dashboard, alert"]
~~~

A remediated and replayed record must never create a duplicate customer or order just because the canonical ID changed. Use `event_id`, `source_version`, and grain-appropriate idempotency keys; retain source records and transformation audit history.

## 10. Profiling, Metrics, and Anomaly Detection

Monitor by **source, tenant, country, field, catalog version, policy version, partition, and business date**, avoiding PII in time-series labels.

| Metric | Numerator / Denominator | Usage |
| --- | --- | --- |
| `missing_address_component_pct` | Rows missing required components / rows requiring them | Separates delivery requirements from regional analytics. |
| `city_resolution_pct` | Rows with resolved city code / eligible catalog-lookup rows | Detects new aliases or upstream schema changes. |
| `ward_resolution_pct` | Rows with parent-scoped ward code / rows needing ward | Tracks catalog gaps by province/city. |
| `phone_parse_pct` | Rule-parsed rows / rows requiring phone | Monitors source formatting changes. |
| `phone_verification_pct` | Phones with valid ownership proof / phones requiring verification | Distinct from syntactic parse rate. |
| `invalid_identifier_pct` | IDs violating contract / required IDs | Catches producers casting strings to integers or changing schemas. |
| `canonical_collision_groups` | ID/phone/address groups with multiple rows post-standardization | **Candidates** for grain-level resolution, never auto-deduped. |
| `manual_review_backlog` | Unresolved HOLD rows | Measures operational cost and backlog. |
| `catalog_ambiguity_rows` | Rows matching >1 active alias | Prevents silent mis-mapping. |
| `standardization_pass_pct` | PASS / total eligible rows | Rule-set pass rate; **not overall accuracy**. |
| `change_impact_pct` | Rows changing canonical under new version / reprocessed rows | Tracks drift and downstream compatibility. |

When aggregating partitions, **sum numerators and denominators** across disjoint groups before dividing. Never take an unweighted average of percentages between a 10-row tenant and a 100,000-row tenant. If the denominator is 0, report **N/A/NO_DATA**, never 100%.

### 10.1. Signals to Investigate

- A source abruptly sends `"123"` instead of `"000123"`: producer may have switched IDs from string to integer, **dropping leading zeros**.
- Numbers starting with `+84` spike suddenly: SDK may have changed formatting; not necessarily an error if parser and contract were updated.
- `UNRESOLVED_WARD` climbs after a catalog update: possibly new administrative names; reconcile against source versions.
- Collisions jump after stripping diacritics or punctuation too aggressively: normalizer is **over-merging**.
- Customers sharing a canonical phone rise: could be legitimate shared hotlines or duplicated profiles; gather evidence before concluding.
- `PASS` rows drop to 0 without job failure: monitor **quality metrics** independently of job execution success.

### 10.2. Never Let Valid Formats Hide Bad Data

An address with valid city/ward codes can still have the **wrong house number or belong to another customer**. A pattern-valid CRM ID may **not exist in the master registry**. An E.164 phone may be **disconnected**. Critical pipelines therefore also enforce:

- **Completeness:** required fields and source batches arrive in full.
- **Validity:** patterns/countries/ID formats/catalog mappings conform.
- **Accuracy:** reconcile against registries, contact verification, or authoritative address sources when needed.
- **Consistency:** country, city, ward, and customer identity agree across tables.
- **Uniqueness:** check canonical collisions by grain and namespace.
- **Timeliness:** data, catalogs, and verification evidence stay valid and meet deadlines.

## 11. Safe Governance of Personal Data

Addresses, phone numbers, and customer IDs can identify or contact individuals; treat standardization as a sensitive data-processing step:

1. **Purpose limitation:** standardize and share only fields necessary for business use.
2. **Access controls on raw/canonical:** raw may contain sensitive PII; enforce RBAC, audit logs, and retention schedules.
3. **No PII in public metrics/logs:** report aggregate counts by rule, source, and tenant/partition without printing full phone numbers or street addresses.
4. **Mask defect reports:** use record references and masking/tokenization in incident tickets.
5. **Never rely on plain hashes as anonymous IDs:** phone number spaces are small enough to brute-force; for privacy-preserving matching, use encryption/tokenization or keyed HMAC with managed keys, explicit purpose, and access controls.
6. **Manage changes/revocations:** users change numbers and addresses; never keep stale links forever.
7. **Auditable reproducibility:** log versions, evidence sources, mapping approvers, timestamps, and purposes.

Never infer personal identities or attributes from names, addresses, or phone numbers solely because representations match.

## 12. Practice Exercises

Run `raw_contacts`, `city_aliases`, `ward_aliases`, and the three views `contact_tokens`, `contact_candidates`, `contact_decisions` in sequence:

1. **Concepts:** distinguish standardization, validity, accuracy, and entity resolution. Is a successfully parsed `+84912345678` verified as belonging to that subscriber?
2. **Namespaces:** why aren't `CRM/A/000123` and `CRM/B/000123` automatically the same customer key? When are two `CRM/A/000123` rows duplicates vs. valid events?
3. **Addresses:** find `city_code` and `ward_code` for rows 1 and 3; why does `Phường Mẫu 1` produce two different ward codes?
4. **Aliases:** add `"TP Hồ Chí Minh"` to `city_aliases` in the demo catalog; list the approval and versioning steps needed in production.
5. **Missing ward:** row 6 has a resolved city. Why is the gate HOLD instead of picking the most common ward?
6. **Phone numbers:** compute canonical candidates for `0912345678` and `+84 912 345 678`; explain why the VN formula must not run on row 12's international number.
7. **Extensions:** suppose `0912345678 x123` arrives. Propose a `phone_main` and `extension` structure; why can deleting extensions break outreach?
8. **Zero-padding:** explain why row 9 with ID `123` must not be auto-padded to `000123`, even though such a code exists in row 1.
9. **Source-specific IDs:** what canonical code does row 11 produce? Would that spelling be valid from CRM?
10. **Metrics:** verify **12 rows**, **5 PASS**, **3 HOLD**, **4 BLOCK**, and PASS rate 41.67%. Distinguish finding counts from affected row counts.
11. **Collisions:** run profiling SQL by `(source_system, tenant_id, id_token)`. When is deduplication valid? Which `event_id` or `source_version` metadata is needed?
12. **Java:** run the example comparing good/badId/unknownWard; add tests for `country=null` and `source=UNKNOWN`.
13. **Temporal catalogs:** assume an administrative alias changes codes effective `2027-01-01`. Which timestamps must be saved to replay 2026 and 2027 events accurately?
14. **Quality gates:** design different policies for city-level analytics vs. shipping workflows needing verified wards/phone numbers.
15. **Privacy:** propose a logging and metric design for anomaly detection that omits full phone numbers and street addresses.
16. **Incident:** after a release, `UNRESOLVED_CITY` spikes from 2% to 35%. List at least 5 investigation steps before bulk-adding aliases.
17. **Upstream reconciliation:** if a producer changes `customer_id` from text to integer, what must be checked in the data contract and historical data?

### Quick-Check Answers

- Rows 1 and 2 standardize identically to **`HCM / HCM-W01 / +84912345678 / CRM-A-000123`** across `(source,tenant,id)`; **never** conclude they are one customer from matching representations alone.
- Row 3 belongs to tenant B with ward `HAN-W01`; row 4 shares that ward code in Hanoi, not `HCM-W01`.
- Rows **5, 6, 7 = HOLD** because ward/city lack sufficient catalog evidence to standardize.
- Rows **8, 9, 10, 12 = BLOCK** because phone/ID violate the illustrative contract.
- Row **11 = PASS**, PARTNER ID `abx-009` becomes **`ABX-009`**.
- **PASS = 5/12 = 41.67%**, not the rate of factually accurate addresses or active phone numbers.
- CRM ID `123` cannot be auto-padded to `000123`; identical ID strings across two tenants do not prove the same identity.
- Standardize by catalog version and effective time to preserve history; version updates require impact checks and controlled replays.

## Key Takeaways

**Standardizing addresses, phone numbers, and identifiers must be context-aware**, never driven by one global regex or trim helper. Retain **raw + canonical candidate + status + country/source/tenant + catalog/rule version + effective window**; separate **parseable** from **verified**, preserve leading zeros, never auto-merge identities, never guess missing cities/wards, and protect personal data. Combining profiling, SQL/Java, catalog quality, quality gates, quarantine, and audited replays delivers usable standardized data without sacrificing accuracy, consistency, or referential integrity.
