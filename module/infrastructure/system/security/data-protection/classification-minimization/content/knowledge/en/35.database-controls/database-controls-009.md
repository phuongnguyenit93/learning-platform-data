# Data Masking Views — Designing Purpose- and Permission-Scoped Masked Query Layers

## 1. What Is a Data Masking View?

A **data masking view** is a **database view** defining query outputs in which sensitive fields are **omitted, partially masked, replaced, or transformed** according to deliberate rules, rather than granting users direct read access to the entire base table. Views provide stable data access contracts for applications, dashboards, support portals, analytics teams, or external recipients when they only need **a narrow subset of information**.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, this connects directly to data inventories, classification labels, processing purposes, recipient scopes, minimization, retention, log safety, copies, and deletion workflows. A masking view **does not remove sensitive data from base tables**: it governs **one controlled access path**, so it must work alongside access controls, row-level security (RLS), export governance, logging controls, snapshots/backups, and deletion pipelines.

Example source table:

~~~text
customers(
  customer_id, tenant_id, full_name, email, phone,
  government_id, shipping_address, loyalty_tier,
  marketing_opt_in, created_at
)
~~~

Support agents only need to know which tenant a customer belongs to, an authorized display name, the last few digits of a phone number, and account status; they **do not need** government IDs, street addresses, or full emails. A contract view might return:

~~~text
customer_ref | display_name | phone_hint | loyalty_tier | account_status
C-1048       | [MASKED]     | ******1234 | GOLD         | ACTIVE
~~~

Outputs shown are illustrative; `customer_ref`, `loyalty_tier`, and trailing characters **can still remain linkable personal data**. Masking depth depends on risk, use cases, and effective privileges—never on the assumption that "hiding a few characters makes it safe."

### 1.1. Questions a Masking View Addresses

- Which roles may view which fields, and at what granularity?
- Can queries return enough utility for business tasks without leaking raw values?
- How do we block direct base-table paths around the view?
- Can column masking pair cleanly with **tenant/row/purpose** limits?
- Will newly added base-table columns automatically bleed into the view?
- Does masking leak signals via joins, filters, sorting, aggregates, or query errors?
- Can audits verify queries used the right view, scope, and recipient?

### 1.2. Learning Outcomes

After this lesson, learners can:

1. Distinguish masking views from redaction, tokenization, pseudonymization, hashing, encryption, and static masking.
2. Design **data contracts** by role, purpose, classification, row/field scope, and recipient.
3. Write PostgreSQL views enforcing projection allowlists, masking expressions, role grants, and source locks.
4. Contrast view-owner privileges, invoker semantics, RLS, and security barriers.
5. Spot and block bypasses: direct table reads, foreign tables, exports, replicas, logs, BI caches, and elevated roles.
6. Assess leakage via predicates, joins, counts, small groups, and stable pseudonyms.
7. Manage schema drift, testing, migrations, rollbacks, and auditing when policies evolve.
8. Apply masked views across apps, support portals, analytics, and test workflows without confusing masked views with anonymized datasets.
9. Verify multi-tenant isolation, retention, deletion, and restore safeguards.
10. Write verifiable masking policies usable across code reviews and operations.

## 2. How Masking, Redaction, Encryption, and Tokenization Differ

| Mechanism | Effect | Example | Limitations |
| --- | --- | --- | --- |
| **Column exclusion** | Omits column entirely | Omit `government_id` from `SELECT` | Preferred whenever field is unneeded |
| **Partial masking** | Hides part of a value | `******1234` | Exposed digits may still enable linkage |
| **Full masking** | Substitutes fixed placeholder | `[REDACTED]` | Must respect types and `NULL` semantics |
| **Generalization** | Coarsens precision | Birth date → birth year | Often remains PII |
| **Suppression** | Suppresses sensitive rows/groups | Hides bucket of size 1 | Requires differencing protections |
| **Dynamic masking** | Output varies per caller/context | Support sees hint | Must block self-declared roles/purposes |
| **Static masking** | Generates transformed dataset copy | QA dataset | Derived copy carries independent lifecycle |
| **Tokenization** | Swaps values for mapped tokens | `tok_opaque_42` | Vault requires strict ACLs and retention |
| **Pseudonymization** | Replaces direct IDs | Opaque `customer_ref` | Remains linkable |
| **Hashing/HMAC** | Cryptographic mapping | Keyed digest | Deterministic outputs still join across sets |
| **Encryption** | Transforms via keys | Ciphertext | Key holders can decrypt plaintext |
| **Redaction** | Strips data from outputs | Scrubs PII from logs | Must verify all output channels |

### 2.1. Masking Views Do Not Alter Source Data

~~~text
Base table:  customer.email = "demo@example.invalid"
Masked view: "d***@example.invalid"
~~~

If another service runs `SELECT email FROM customers`, the view **blocks nothing on that path**. Govern all access routes—grants, roles, schemas, replication, exports, and backups.

### 2.2. Masked Views Are Not Anonymized Datasets

Even without full names/emails, `order_time`, `zip_code`, `loyalty_tier`, and `customer_ref` link together to single out individuals. Removing direct identifiers is insufficient; assess output classifications and threat models.

### 2.3. When Should You Skip Masking Altogether?

If a task only needs on-time delivery rates, **aggregate in the DB and drop customer IDs completely**. Masking emails while returning per-person row histories still exposes excess data. Prefer **not querying/returning fields** over masking them.

## 3. Establish Purpose and Scope Before Writing SQL

Design views starting from a clear purpose statement, not from which SQL functions happen to mask strings.

> "Provide a support status lookup screen for agents assigned to an active ticket within the current tenant; display minimal identifying hints solely to confirm the customer without exposing government IDs, full street addresses, payment data, or bulk downloads."

### 3.1. Data Necessity Matrix

| Field | Support Agent | KPI Analyst | Billing Auditor |
| --- | --- | --- | --- |
| `customer_id` | Ticket-scoped opaque ref | Excluded from output | Opaque ref if needed |
| `full_name` | Shortened display name | No | Dedicated workflow if needed |
| `email` | Omitted by default; optional hint | No | Omitted by default |
| `phone` | Minimal hint | No | Omitted by default |
| `government_id` | No | No | Dedicated justified workflow only |
| `shipping_address` | No unless task-approved | No | Omitted by default |
| `order_total` | When relevant to ticket | Aggregated by grain | Scoped per document |
| `account_status` | Yes | Aggregated | When needed |
| `tenant_id` | Authorization boundary | Trusted scope | Per authorization |
| `created_at` | Coarsened if sufficient | Month bucket | Only when genuinely needed |

Permissions shown are illustrative, never automatic legal justification. Processing basis, transparency, retention, holds, and purposes must be assessed in organizational context.

### 3.2. View Data Contract

A masking view contract specifies `view_ref`, version, owner, purpose, classification; allowed sources/columns; per-field raw/masked/generalized/omitted rules; `NULL` handling; row scope; DB roles; recipient/export limits; auditing; copy retention; and review triggers.

### 3.3. Masking Never Authorizes New Purposes

A masked support view never legitimizes mining purchase histories for marketing or AI training. Purpose and recipient limits bind masked outputs just like raw tables.

## 4. Threat Model for Masking Views

### 4.1. Actors and Access Paths

- Runtime apps and service accounts holding DB credentials.
- Support/finance/analysts querying via APIs or BI tools.
- Scheduled exports/ETL, CDC, read replicas, and backup restores.
- Data engineers, DBAs, table owners, and privileged roles.
- Attackers using leaked credentials or SQL injection.
- Legitimate users probing other tenants or combining outputs to infer hidden facts.

### 4.2. Commonly Missed Bypass Vectors

| Bypass Vector | Why Views Fail Alone | Control |
| --- | --- | --- |
| Direct base-table `SELECT` | Role holds source grants | `REVOKE`/least privilege |
| ORM reads base tables | App pool holds broad privileges | Runtime role bound solely to approved contracts |
| Alternate schemas/legacy views | Old routes bypass new views | Inventories and grant reviews |
| Replicas/backups | Copies carry divergent ACLs | Scoped IAM/DB ACLs + restore gates |
| ETL/CDC | Reads base tables pre-masking | Purpose-scoped projections |
| Materialized exports | Copies stored outside view control | Copy registries and lifecycles |
| Filter/inference probing | Predicates/`COUNT` deduce raw values | Predicate limits/output checks |
| Function side effects | UDFs or errors disclose rows | Trusted functions and security barriers |
| RLS/view-owner mismatch | Owner bypasses RLS | Invoker/owner semantics tests |
| Admin/superuser roles | Bypass routine restrictions | Segregation, break-glass, audits |
| Self-declared role claims | Caller spoofs `is_admin=true` | Trusted identity authority |
| Logs/errors | Raw fields enter log streams | Logging minimization |
| Uncontrolled downloads | Masked rows saved locally | Recipient/export/retention gates |

### 4.3. Protection Boundaries

Views constrain values returned along one query path; they do not shield physical disks, backups, cross-database joins, or superusers. Trace the full trust chain: user → API authz → DB role → masked view → base source.

## 5. Reference Architecture: Separate Base Data from Masked Interfaces

~~~mermaid
flowchart TD
  A["Authenticated user / workload"] --> B["API authorization<br/>tenant, purpose, assignment"]
  B --> C["Least-privilege DB role"]
  C --> D["Approved masked view<br/>allowlisted fields"]
  D --> E["Trusted row scope<br/>RLS / secure joins"]
  E --> F["Base tables in protected schema"]
  F -.-> G["Backup / CDC / exports<br/>separate purposes and controls"]
  D --> H["Response contract + audit"]
  H --> I["Approved UI / recipient"]
  I -.-> J["BI cache / CSV / logs<br/>copy and retention"]
~~~

### 5.1. Schema Separation

~~~text
private_data.customers         -- source with PII
private_data.support_assignments
secure_views.support_customers -- masked API
secure_views.delivery_metrics  -- aggregate API
~~~

Never create public synonyms or `SELECT *` proxies targeting base tables. Restrict source schema grants strictly to workloads with verified raw purposes.

### 5.2. Separating Database Owners and Runtime Roles

Base-table/view owners typically wield elevated privileges over view readers. Runtime apps must never log in as table owners capable of running `ALTER VIEW`, `CREATE FUNCTION`, or arbitrary `GRANT SELECT`. Use `NOLOGIN` owner roles, separate migration credentials, and regular permission reviews.

### 5.3. Controlling Data Flows

The database stores raw records for authorized core purposes while exposing narrow masked projections to downstream consumers. Pulling raw tables into Java only to mask in DTOs lets raw bytes hit app memory and logs—a fundamentally higher-risk architecture.

## 6. Practical PostgreSQL: Base Tables and Minimal Roles

These PostgreSQL examples use **synthetic data**, illustrating individual design layers rather than a single drop-in production script. Before deploying, check DB versions, inherited grants, ownership, RLS, `search_path`, migration privileges, and multi-tenant policies.

### 6.1. Illustrative Source Data

~~~sql
CREATE SCHEMA IF NOT EXISTS private_data;
CREATE SCHEMA IF NOT EXISTS secure_views;

CREATE TABLE private_data.customers (
    customer_id bigint PRIMARY KEY,
    tenant_id bigint NOT NULL,
    full_name text,
    email text,
    phone text,
    government_id text,
    shipping_address text,
    loyalty_tier text,
    account_status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO private_data.customers
    (customer_id, tenant_id, full_name, email, phone,
     government_id, shipping_address, loyalty_tier, account_status)
VALUES
    (1001, 10, 'Demo User A', 'demo.a@example.invalid',
     '0900001234', 'TEST-ID-A', 'Synthetic Address A', 'GOLD', 'ACTIVE'),
    (1002, 10, 'Demo User B', NULL,
     NULL, 'TEST-ID-B', 'Synthetic Address B', 'SILVER', 'ACTIVE'),
    (2001, 20, 'Demo User C', 'demo.c@example.invalid',
     '0900005678', 'TEST-ID-C', 'Synthetic Address C', 'BASIC', 'ACTIVE');
~~~

### 6.2. Isolating Source and Consumer Rights

~~~sql
-- Illustrative: run only in controlled test environments.
CREATE ROLE app_masked_reader NOLOGIN;
REVOKE ALL ON SCHEMA private_data FROM PUBLIC;
REVOKE ALL ON TABLE private_data.customers FROM PUBLIC;
GRANT USAGE ON SCHEMA secure_views TO app_masked_reader;

-- Never GRANT SELECT ON private_data.customers to app_masked_reader.
~~~

`REVOKE ... FROM PUBLIC` does not remove direct grants to other roles, inherited memberships, superuser/owner access, or function-mediated reads. Audit DB `CONNECT`, schema `USAGE`, default privileges, user mappings, legacy views, and role memberships completely.

### 6.3. One DB Role Does Not Know End Users Automatically

If web apps share **one DB connection pool role** across all customers, PostgreSQL sees only that app role rather than individual callers/tenants. Enforce row scopes reliably (e.g., server-side tenant authz feeding fixed/parameterized predicates, or verified DB role/identity mappings). Never trust raw request-body `tenant_id`s.

## 7. Masking Expressions: Formats, `NULL`s, and Short Values

A "keep last 4 characters" expression exposes the entire string if inputs are 4 characters long. Specify normalization, lengths, types, `NULL` semantics, and formatting rules upfront.

### 7.1. Phone Hint

~~~sql
CASE
  WHEN phone IS NULL THEN NULL
  WHEN length(phone) < 8 THEN '[REDACTED]'
  ELSE '******' || right(phone, 4)
END AS phone_hint
~~~

This uses simple **synthetic formatting**. Real phone numbers carry varying formats, country codes, and punctuation; normalize/validate at trusted ingress and tune hints to risk. Whenever tasks do not require phone hints, **omit the column entirely**.

### 7.2. Email Hint

~~~sql
CASE
  WHEN email IS NULL THEN NULL
  WHEN position('@' in email) < 3 THEN '[REDACTED]'
  ELSE left(email, 1) || '***@' || split_part(email, '@', 2)
END AS email_hint
~~~

Notice this still discloses the domain and initial character—rare corporate domains can directly identify people. When domains are unnecessary, replace with constants or omit the column. Never call `email_hint` anonymous.

### 7.3. Never Reveal Input Length When Masking Secrets

`repeat('*', length(secret))` leaks secret lengths. For passwords/tokens, **never build views exposing any fraction**; verify credentials strictly through dedicated auth flows.

### 7.4. `NULL`, `REDACTED`, and `UNKNOWN` Semantics

| Output | Interpretation | Risk |
| --- | --- | --- |
| `NULL` | Value absent or contractually omitted | Distinguishing null vs. masked may reveal presence |
| `[REDACTED]` | Value exists but suppressed | Reveals non-null existence |
| `[UNAVAILABLE]` | Source or policy unverified | May disclose operational states |
| Hint like `******1234` | Supports limited confirmation | Remains linkable across external datasets |

Keep semantics consistent; never let downstream clients rely on masked strings for high-stakes verification like identity proofing, nor treat masked placeholders as real emails/phones downstream.

## 8. Building an Allowlisted-Column View

### 8.1. Field-Masking View Alone

~~~sql
-- Note: this view lacks row/tenant authorization!
CREATE OR REPLACE VIEW secure_views.customer_support_masked AS
SELECT
    customer_id AS customer_ref,
    tenant_id,
    CASE
      WHEN full_name IS NULL THEN NULL
      ELSE '[NAME_REDACTED]'
    END AS display_name,
    CASE
      WHEN phone IS NULL THEN NULL
      WHEN length(phone) < 8 THEN '[REDACTED]'
      ELSE '******' || right(phone, 4)
    END AS phone_hint,
    CASE
      WHEN email IS NULL THEN NULL
      WHEN position('@' in email) < 3 THEN '[REDACTED]'
      ELSE left(email, 1) || '***@' || split_part(email, '@', 2)
    END AS email_hint,
    loyalty_tier,
    account_status
FROM private_data.customers;
~~~

This view is **unsafe for multi-tenant grants** as-is because it returns every tenant's rows and `tenant_id`. Add row/tenant enforcement before granting read access. Examples isolate concepts deliberately so learners never assume column masking alone suffices.

### 8.2. Regular Views Store No Physical Copy

Ordinary views store query definitions rather than duplicating rows like materialized views. Yet query caches, BI tools, logs, exports, and downstream ETL **still create physical copies**—using a view never guarantees bytes remain solely at the source.

### 8.3. Never Use `SELECT *`

~~~sql
-- Anti-pattern: exposes every source column automatically.
CREATE VIEW secure_views.all_customers AS
SELECT * FROM private_data.customers;
~~~

Write explicit projections and guard against schema drift; unreviewed contracts violate necessity. Whenever source tables evolve, inspect existing views, ORM mappings, and export SQL.

### 8.4. Grant Only After Securing Row Scope

Recommended sequence: schemas → purpose contracts → row authorization → role/owner/RLS reviews → runtime-identity tests → `GRANT` view reads. A view masking fields while returning tenant B rows to tenant A remains a breach.

## 9. Pair RLS with Masking

Masking protects **column values**; RLS protects **row visibility**. Letting tenant A inspect tenant B's loyalty tiers or account statuses—even with masked emails—is still cross-tenant disclosure.

### 9.1. PostgreSQL Row Policies by Role

~~~sql
-- Illustrative model; requires strict privilege and ownership setup.
ALTER TABLE private_data.customers ENABLE ROW LEVEL SECURITY;

CREATE ROLE tenant_10_reader NOLOGIN;
CREATE ROLE tenant_20_reader NOLOGIN;

CREATE POLICY customer_tenant_10
ON private_data.customers
FOR SELECT TO tenant_10_reader
USING (tenant_id = 10);

CREATE POLICY customer_tenant_20
ON private_data.customers
FOR SELECT TO tenant_20_reader
USING (tenant_id = 20);
~~~

These policies hold only when **queries evaluate under matching principals and RLS rules**; owner-evaluated views or bypass roles change behavior. Role-based isolation holds only if apps cannot arbitrarily switch into sibling tenant roles.

### 9.2. View Owners vs. `security_invoker` in PostgreSQL

Default PostgreSQL views check underlying table grants and RLS under the **view owner**. If that owner is also the table owner or holds bypass rights, end-user expectations break. On PostgreSQL versions supporting `security_invoker=true`, underlying checks evaluate as the invoking caller—which typically requires granting callers base-table rights, **conflicting with keeping readers off base tables**.

Never blindly flip `security_invoker` or assume default views enforce end-user RLS automatically. Audit owners, grants, memberships, `BYPASSRLS`, `FORCE ROW LEVEL SECURITY`, version behavior, and runtime tests.

### 9.3. Architectural Choices

| Pattern | Strength | What Must Be Proven |
| --- | --- | --- |
| Fixed tenant-filtered views | Explicit per-tenant boundaries | Sibling tenants lack grants on wrong views |
| Trusted API + masked projection | Per-request fine-grained app authz | Zero alternate source routes or SQL injection |
| Invoker RLS + `security_invoker` views | DB evaluates per-caller policies | Callers cannot bypass base isolation or spoof identities |
| Separate schemas/DBs per tenant | Strong resource isolation | Routing, credentials, and shared copies remain clean |
| Policy engine + purpose views | Rich context-aware contracts | Trusted actor/purpose authority and fail-closed defaults |

### 9.4. Never Trust Client-Modifiable Session Variables

~~~sql
-- Anti-pattern if clients or connections can arbitrarily SET app.tenant_id.
USING (tenant_id = current_setting('app.tenant_id')::bigint)
~~~

Session GUCs can be overridden mid-session in many setups. Direct SQL users or apps trusting unverified claims can spoof tenants, and connection pools risk cross-request leakage. **One bare custom GUC never creates a tenant security boundary**; require trusted identity bindings and adversarial testing.

## 10. Example Tenant-Isolated View with Fixed Predicates

Under approved per-tenant DB roles and verified IDs, explicit view predicates demonstrate boundaries—though creating thousands of per-tenant views does not scale operationally.

~~~sql
-- Illustrative demo: tenant 10 view granted strictly to tenant 10's role.
CREATE VIEW secure_views.tenant10_customer_support AS
SELECT
    customer_id AS customer_ref,
    CASE
      WHEN phone IS NULL THEN NULL
      WHEN length(phone) < 8 THEN '[REDACTED]'
      ELSE '******' || right(phone, 4)
    END AS phone_hint,
    account_status
FROM private_data.customers
WHERE tenant_id = 10;

-- Only after verifying view owner, source grants, and runtime roles:
GRANT USAGE ON SCHEMA secure_views TO tenant_10_reader;
GRANT SELECT ON secure_views.tenant10_customer_support
TO tenant_10_reader;
~~~

**Safety is not yet proven by this snippet alone.** Verify `tenant_10_reader` holds zero direct base-table `SELECT`, zero inherited memberships, zero access to tenant 20 views or elevated UDFs, and a properly constrained view owner. Earlier RLS adds defense in depth without replacing explicit scope controls.

### 10.1. Tenant Boundaries Never Reside in Role Names

Naming a role `tenant_10_reader` means nothing unless logins and role switching verify identity per tenant. If one web service login can `SET ROLE` to either `tenant_10` or `tenant_20` based on raw request parameters, the DB has zero true end-tenant enforcement.

### 10.2. Scaling to Many Tenants

Large multi-tenant platforms typically pair **server-side API authorization with parameterized scoped queries or policy-driven DB architectures** rather than proliferating unmanageable per-tenant views. Back this up with integration tests blocking query-parameter tampering, stale pooled context, and arbitrary SQL.

## 11. Security-Barrier Views and Predicate Side Channels

Query optimizers may push predicates across view boundaries, evaluating caller expressions ahead of security filters. For views acting as **row-level security boundaries**, `security_barrier = true` stops optimizers from running untrusted caller expressions over hidden rows.

### 11.1. Declaring a Barrier View

~~~sql
-- Illustrates the option; verify semantics, version, and planner impact.
CREATE VIEW secure_views.tenant10_scoped_orders
WITH (security_barrier = true)
AS
SELECT order_id, total_amount, status
FROM private_data.orders
WHERE tenant_id = 10;
~~~

`private_data.orders` is assumed and omitted from earlier scripts; test against real schemas alongside source/view grants. `security_barrier` mitigates expression-evaluation side channels—**never treating it as an all-purpose access control toggle**.

### 11.2. Barriers Do Not Replace RLS or Grants

`security_barrier` neither restricts who queries the view, nor masks columns, nor governs role inheritance, nor blocks aggregate inference under all threat models. Understand `LEAKPROOF` function semantics and optimizer rules thoroughly before relying on views as security walls.

### 11.3. Performance and Query Plans

Security barriers and `CASE` masking expressions restrict predicate pushdown and index usage. Benchmark with synthetic data under active policies—never disable barriers just for speed. When fast search is needed, build dedicated authorized search endpoints/indexes rather than permitting raw predicates on masked fields.

## 12. Dynamic Masking by Role or Purpose

Views can evaluate `CASE` branches per privilege tier, provided **authority originates from trusted identity/policy mechanisms**.

### 12.1. Parameter-Driven Anti-Pattern

~~~sql
-- Unsafe whenever callers can control :can_see_email.
CASE
  WHEN :can_see_email THEN email
  ELSE '[REDACTED]'
END
~~~

If callers flip the flag while executing under a raw-capable role, raw emails leak immediately. Likewise, custom session variables named `app.purpose` remain untrusted if clients can set them.

### 12.2. Safer Architectural Patterns

- Separate roles/views for **masked reads**, **approved contact reveals**, **batch analytics**, and **exports**.
- Route raw contact reveals through dedicated **purpose/actor/case/recipient-authorized services** instead of widening masked views.
- Never execute routine API requests as superusers.
- Audit **reveal decisions, executions, and outputs** separately without logging raw emails/phones.

### 12.3. Explicit Views Beat Catch-All Dynamic Views

A dedicated `support_masked_view` emitting hints plus a narrow `approved_contact_reveal` case flow is far easier to audit than one sprawling `CASE WHEN admin THEN raw_email` view shared everywhere. Weigh view proliferation against clarity, grant control, and CI simplicity.

## 13. Inference via `WHERE`, `ORDER BY`, and Aggregates

Masking values in `SELECT` never stops callers from **probing raw predicates** or reconstructing values across multiple queries.

### 13.1. Leaking Masked Outputs via Filters

Suppose a view exposes masked `SELECT` values while letting callers filter on raw `email` predicates—or a search endpoint confirms matches. Callers probe candidates:

~~~text
Request 1: Does customer 42 have email = "a@example.invalid"?
Response: 0 rows
Request 2: Does customer 42 have email = "b@example.invalid"?
Response: 1 row
~~~

**Masked outputs leak cleanly through filter logic.** Projecting only `email_hint` removes raw `email` from the view's columns, yet downstream joins, UDFs, or search APIs can reintroduce identical probing channels.

### 13.2. Common Inference Techniques

| Technique | How Data Leaks | Mitigation |
| --- | --- | --- |
| Equality probing | Testing exact candidate values | Authorized search APIs, rate/query caps |
| Ordering/ranges | Sorting/filtering on unshown values | Omit raw sort keys |
| Counts | `COUNT` exposes cohort membership | Grouping constraints, small-group rules |
| Differencing | Subtracting overlapping reports | Query budgets / disclosure reviews |
| Joins | Joining masked IDs to external tables | Scoped pseudonyms, join limits |
| Uniqueness | Rare values identify individuals | Suppression / generalization |
| Timing/errors | Latency or errors vary on matches | Safe functions, uniform error handling |
| Row existence | Distinct `403` vs. `404` responses | Hide cross-tenant record existence |

### 13.3. Illustration of Aggregate Inference Risk

~~~sql
-- Risk illustration; avoid granting unrestricted ad-hoc SQL.
SELECT service_region, COUNT(*)
FROM secure_views.customer_support_masked
GROUP BY service_region;
~~~

The earlier view omitted `service_region`; this snippet illustrates a **hypothetical region-enabled view**. If a bucket holds a single customer, omitting emails still leaks attributes via dimensions. Enforce metric contracts, row bounds, suppression, and query-repeat monitors per threat model.

### 13.4. Masking Does Not Replace Disclosure Budgets

Allowing analysts unlimited arbitrary aggregate queries over personal data enables reconstruction attacks. Enforce approved aggregates, bounded dimensions, output validation, per-purpose budgets, and small-group checks—never treat masked views as statistical privacy guarantees.

## 14. Joinability, Pseudonyms, and Tokenization in Masking Views

### 14.1. Opaque IDs Become Global Tracking Keys

Replacing emails with a static cross-tenant/cross-system `customer_ref` aids joins while letting actors profile users across purposes. **Hiding emails does not prevent profiling.** When analytics only needs counts, strip identifiers completely.

### 14.2. Hashed Emails Are Not Anonymous

~~~text
email -> SHA-256(email) -> stable digest
~~~

Low-entropy or guessable email spaces succumb to dictionary lookups, and deterministic hashes join datasets effortlessly. Secret-keyed HMAC resists offline guessing while keys stay safe, yet outputs remain linkable pseudonyms needing key governance, collision review, and retention controls.

### 14.3. When Tokenization Fits

When specialized workflows occasionally need reverse lookup, store scoped tokens backed by a protected token vault. Masked views expose scoped tokens only; authorized/audited services detokenize strictly on demand. Never grant masked-view readers direct vault access, and avoid global cross-purpose tokens unnecessarily.

### 14.4. Never Log Raw-to-Token Mappings

Logging `customer_ref=...; email=...` wipes out masking protections. Log actors, purposes, actions, resource scopes, policy decisions, and evidence refs—never raw contact values.

## 15. `SECURITY DEFINER` Functions, UDFs, and `search_path`

Some platforms gate conditional reads/masking inside **stored functions or `SECURITY DEFINER` procedures**—creating a sharper risk surface than static view projections.

### 15.1. Definer vs. Invoker Semantics

- Standard functions execute as the **invoker** by default per DBMS rules.
- PostgreSQL `SECURITY DEFINER` functions run with the **function owner's** privileges; loose checks let callers extract source tables or escalate actions.
- View ownership/`security_invoker` behave separately—never use `SECURITY DEFINER` functions as shortcuts for view row security.

### 15.2. Mandatory Security Checklist for Functions

1. Check owner privileges—avoid superuser/`BYPASSRLS` owners.
2. Audit dynamic SQL, caller-supplied identifiers, and string concatenation.
3. Lock `search_path` so untrusted schemas cannot hijack objects.
4. Check for SQL injection or exceptions embedding raw row values.
5. Verify functions cannot act as cross-tenant existence oracles.
6. Restrict `EXECUTE` grants explicitly; revoke `PUBLIC` defaults.
7. Ensure functions perform zero unlogged/unauthorized writes or side effects.
8. Validate outputs against purpose/field boundaries.
9. Evaluate `security_barrier` or outer view protections.
10. Re-verify effective privileges whenever owners/roles rotate.

### 15.3. Never Build "Reveal Everything" Privileged Functions

Exposing `reveal_email(any_customer_id)` under a privileged owner open to all DB logins destroys masking views. Legitimate reveals require a **dedicated service/operation** validating actor purpose, assignments, tenants, case approvals, short TTLs, rate limits, and audits.

### 15.4. Parameterized SQL Does Not Replace Row Authorization

Prepared statements block SQL injection inside values while providing zero access control. `WHERE customer_id = ?` is syntactically safe yet leaks cross-tenant customers effortlessly without scoping predicates.

## 16. Role Privilege Graphs and Schema/Default-Grant Bypasses

### 16.1. Layers to Audit

~~~text
Database login
  -> CONNECT privilege
  -> role membership / inheritance / SET ROLE
  -> schema USAGE/CREATE
  -> view SELECT
  -> source-table SELECT / function EXECUTE
  -> RLS/owner/invoker semantics
  -> result export and copy permissions
~~~

Seeing `GRANT SELECT ON masked_view` hides the fact that the role also belongs to `reporting_admin`, which already holds `SELECT` on `private_data.customers`.

### 16.2. Testing Direct Source Denials

~~~sql
-- Execute under actual runtime login in an isolated test,
-- never as a migration superuser.
SELECT customer_id, email
FROM private_data.customers
LIMIT 1;
~~~

Masked-reader logins must get **permission denied** (or strict policy rejection). Note missing schema `USAGE` also blocks direct queries, so check alternate views and functions for hidden paths too.

### 16.3. Audit Grants and Memberships Periodically

In PostgreSQL, audit role memberships, table grants, `ALTER DEFAULT PRIVILEGES`, object ownership, and function `EXECUTE` rights after every migration. Repeat tests across staging/prod/DR under live runtime role graphs rather than trusting unverified migration files.

### 16.4. Row Security Never Protects Table Owners or Superusers Uniformly

Owners hold special rights; `FORCE ROW LEVEL SECURITY` constrains owners yet still yields to superusers/`BYPASSRLS`. Never connect customer-facing apps using table-owner credentials if you rely on RLS.

## 17. Analytics and BI Masking Views: Views vs. Materialized Views

### 17.1. Three Output Models

| Object | Behavior | Risk |
| --- | --- | --- |
| Regular view | Queries source on read | Callers and exports still require strict controls |
| Materialized view | Persists computed snapshot | Copy carries refresh, storage, and retention duties |
| BI cached extract | Persists inside BI/third party | Easily drifts from source ACLs and deletion rules |

A regular masked view can feed a materialized masked view—remembering masked records remain linkable PII needing access/retention lifecycles and refreshes after source edits/deletions.

### 17.2. Aggregate at Source for Statistics

~~~sql
-- Assumes table contains tenant_id, completed_at, order_total, status.
SELECT
  date_trunc('month', completed_at) AS sales_month,
  COUNT(*) AS order_count,
  SUM(order_total) AS total_amount
FROM private_data.orders
WHERE tenant_id = :trusted_tenant_id
  AND completed_at >= :approved_start
  AND completed_at < :approved_end
  AND status = 'COMPLETED'
GROUP BY date_trunc('month', completed_at);
~~~

This **illustrative query** runs inside an authorized reporting service, not open SQL for arbitrary analysts. Give BI dedicated metric contracts at the exact required grain rather than opening raw tables with cosmetic aliases.

### 17.3. BI Drill-Through Needs Separate Authorization

Total-order dashboards featuring "Download underlying rows" leak `customer_ref`s even with masked contacts. Separate permissions for `view_aggregate`, `drill_down_approved_scope`, `download_rows`, and `share_external`.

### 17.4. Export Copies Follow Independent Lifecycles

CSVs, XLSX workbooks, scheduled report emails, browser downloads, warehouse unloads, API caches, and BI extracts outlive view edits and source erasures. Track recipients, purposes, retention, DLP/egress limits, and deletion propagation.

## 18. Masked Views for QA and Test Data

### 18.1. Views Differ from Static Masked Test Datasets

A production masked view supporting an approved workflow is **not safe to bulk-dump into QA**. QA environments bring different users, verbose debug logs, retention rules, and purposes.

### 18.2. Linkable Columns Persist

Even when emails render as `d***@example.invalid`, order IDs, tenant IDs, timestamps, geography, and rare events cross-link back to real individuals. Default to **synthetic data**; if authorized production subsets are unavoidable, enforce true static de-identification, validation, and copy inventories.

### 18.3. Test Data Requires Quality Contracts

If QA requires unique emails for signup logic, masking every row to `[REDACTED]` causes uniqueness collisions. Generate **synthetic unique addresses** cleanly without carrying raw production mappings into QA—never excuse leaving real emails in staging due to schema constraints.

### 18.4. Never Let QA Use Production Privileged Roles

Staging, automated tests, and CI jobs must never connect with raw production read privileges just because a masked view misses a test fixture. Enforce strict environment isolation and lifecycles.

## 19. Masking Policies for PII, Secrets, and Unstructured Content

### 19.1. Classification Drives Treatment

| Category | Appropriate Masked View Outcome (Limited Purpose) | Notes |
| --- | --- | --- |
| Email/phone | Omit or tightly bounded hint | Linkability |
| Government ID | Omit or isolate to special reveal flow | High sensitivity |
| Payment cards/credentials | Omit; never log | Never create fake-secret masks |
| Street addresses | Coarsen or omit | Rare locations identify |
| Date of birth | Year/age bucket when strictly needed | Small-group/inference risk |
| Medical/legal notes | Omit from general views | Frequently names third parties |
| Internal ticket comments | Category/status instead of raw text | Free text embeds accidental PII |
| Cloud secrets/SSH keys | Never surface in masked views | Route via secret managers |
| User behavior | Aggregate/minimize | Time/device linkability |
| ML feature scores | Approved outputs only | Profiling and inference risk |

### 19.2. JSON/Arrays/Free Text Defy Simple Column Masking

A `customer_metadata jsonb` field can embed emails, phones, addresses, tokens, or future keys. Never `SELECT metadata` verbatim in masked views; extract strictly **approved keys** matching validated schemas, or drop the column completely.

### 19.3. Free Text Requires Dedicated Strategies

Support notes routinely hold third-party names, account numbers, and sensitive remarks. In-SQL regex masking misses typos, multiple languages, OCR text, and context. Exclude **raw free text** from routine views, or route through dedicated QA-verified redaction pipelines returning approved categories/summaries.

### 19.4. Never Mask Purely by Column Name

A `note` column can hold PII; an `id` column can be a linkable personal key. Rely on data inventories, contracts, DLP scans, and owner reviews—never "mask columns named `email` or `phone`."

## 20. Schema Drift and Masked View Contract Changes

### 20.1. When Source Schemas Evolve

Migrations adding `tax_identifier`, `verification_document_ref`, `raw_device_fingerprint`, or expanding `customer_metadata` introduce fresh risks. Explicit view projections stop new columns from appearing automatically, yet generic serializers, ad-hoc SQL, ETL `SELECT *`, and wildcard JSON paths can leak them.

### 20.2. Versioned View Contracts

~~~text
secure_views.customer_support_v1
    customer_ref, display_name, phone_hint, account_status

secure_views.customer_support_v2
    customer_ref, display_name, contact_hint, account_status
~~~

Whenever hints evolve or fields expand, review purpose, recipients, retention, and migration steps. Retire and revoke old view versions on schedule while updating downstream copies.

### 20.3. Never Alter Masking Logic Without Testing Under Real Users

Relaxing `[REDACTED]` to last-4 digits expands exposure without changing schemas. Assess output privacy per role/use case—and whenever base-table or view owners change, re-run full RLS suites because evaluation semantics shift.

### 20.4. Rollbacks Can Silently Re-Expose Data

Rolling back a broken deployment can restore an older view returning extra columns or reopening stale grants. Gate rollbacks with identical security regressions rather than testing only object existence.

## 21. Data Masking View Policy-as-Code

Clear policy specs let business, DBA, security, and governance teams verify **which fields go to whom and why**. Below is illustrative DSL, **not self-enforcing PostgreSQL configuration**.

~~~yaml
database_masking_view_policy:
  id: support-customer-masked
  version: 2026-11-30-v1
  owner: customer-data-governance
  purpose_ref: assigned_support_case_lookup
  classification:
    source: restricted
    output: confidential_review_required
  source:
    asset_ref: private_data.customers
    owner_ref: customer-data-owner
    requires_approved_table_privileges: true

  view:
    ref: secure_views.customer_support_masked
    schema_contract_ref: contracts/customer-support-view-v1
    explicit_projection_required: true
    reject_unapproved_source_columns: true
    no_unrestricted_json_payloads: true
    no_raw_free_text: true

  fields:
    customer_ref:
      source: customer_id
      operation: opaque_reference_only
      retention_ref: policies/support-case-refs
    display_name:
      source: full_name
      operation: redact_by_default
    email:
      operation: omit
    phone:
      operation: approved_suffix_hint
      max_visible_suffix_characters: 4
      short_or_unparseable: constant_redaction
    government_id:
      operation: omit
    shipping_address:
      operation: omit
    loyalty_tier:
      operation: allow_if_support_case_requires
    account_status:
      operation: allow

  authorization:
    role_ref: app_masked_reader
    direct_source_select: prohibited
    table_owner_or_superuser_app_login: prohibited
    tenant_scope_from_trusted_context: required
    case_assignment_check: required
    purpose_active: required
    enforce_before_query: true
    runtime_owner_invoker_rls_review: required
    forbid_client_self_declared_purpose: true

  access:
    allowed_actions: [view_scoped_record]
    bulk_export: separate_review
    raw_contact_reveal: separate_approved_workflow
    external_sharing: separate_recipient_contract
    detect_cross_tenant_attempts: true

  operations:
    schema_grant_drift_test: required
    runtime_role_negative_test: required
    output_leak_test: required
    predicate_inference_review: required
    review_source_json_changes: required
    review_owner_or_db_version_changes: required
    audit_metadata_only: true
    no_pii_in_query_logs: true

  lifecycle:
    source_retention_ref: policies/customer-data-retention
    masked_result_cache_retention_ref: policies/support-cache
    deletion_restore_gate_ref: policies/customer-deletion
    export_copy_registry_required: true

  review_on:
    - new_source_field
    - source_label_escalated
    - role_membership_changed
    - view_or_source_owner_changed
    - rls_policy_changed
    - security_invoker_or_barrier_changed
    - new_bi_or_partner_recipient
    - reveal_policy_changed
    - export_or_retention_changed
    - regression_or_leakage_incident
~~~

### 21.1. "No Raw `SELECT`" Policies Demand Live Enforcement

Writing `direct_source_select: prohibited` in YAML proves nothing alone. Enforce via roles, grants, ownership separation, and live checks—otherwise runtime owner/member grants quietly violate policy.

### 21.2. Purpose-Dependent Fields Require Clear Gating

Marking `loyalty_tier` as `allow_if_support_case_requires` means static SQL views do not automatically inspect support cases. Either publish a **separate case-specific view** or enforce a trusted API/policy gate—never serve the field to all agents hoping the UI hides it.

### 21.3. Export Controls Complement Masking Policies

Roles permitted to inspect single masked records must not run unbounded `SELECT`s or CSV unloads. Exposing views exclusively behind rate-limited, budget-capped APIs with query audits curtails bulk harvesting.

## 22. Spring Boot Integration: Masked Views Paired with Row-Level Authorization

### 22.1. Services Return Masked Contracts, Never Base Entities

Execution flow:

~~~text
Authenticated principal
  -> support assignment/purpose decision
  -> resolve trusted tenant and customer reference
  -> parameterized query against approved masked view
  -> validate exact response contract
  -> audit actor/action/resource/policy/outcome
  -> response to authorized UI
~~~

Even with clean field masking, backends must confirm **who may read which row**. If views handle only field masking without row locks, services must bind trusted scopes before and inside queries—never returning masked records outside assignments.

### 22.2. Java JDBC Example

~~~java
// Java pseudocode; domain services must be implemented cleanly by the app.
public Optional<SupportCustomerDto> findAssignedCustomer(
    AuthenticatedPrincipal actor,
    String requestedCustomerRef
) {
    SupportAccessDecision decision = supportAuthorization.checkAssigned(
        actor,
        requestedCustomerRef,
        "support.case_lookup"
    );

    if (!decision.allowed()) {
        securityAudit.recordDenied(
            actor.opaqueRef(), "support.case_lookup",
            decision.reasonCode(), decision.policyVersion()
        );
        throw new AccessDeniedException("Not authorized");
    }

    long trustedTenantId = decision.tenantId();
    long approvedCustomerId = decision.customerId();

    return jdbcTemplate.query(
        """
        SELECT customer_ref, display_name, phone_hint, account_status
        FROM secure_views.customer_support_masked
        WHERE tenant_id = ? AND customer_ref = ?
        """,
        (rs, rowNum) -> new SupportCustomerDto(
            rs.getLong("customer_ref"),
            rs.getString("display_name"),
            rs.getString("phone_hint"),
            rs.getString("account_status")
        ),
        trustedTenantId,
        approvedCustomerId
    ).stream().findFirst();
}
~~~

**Illustrative code** assuming `decision` originates from trusted authorization. If alternate code paths execute arbitrary SQL under the same DB role, `WHERE tenant_id = ?` inside this method cannot protect the whole DB—enforce tight DB roles/RLS and test alternate paths.

### 22.3. Why Never Query Base Entities and Mask in DTOs?

~~~java
// Anti-pattern: raw PII enters JVM RAM (and potentially logs, caches, traces).
CustomerEntity raw = customerRepository.findById(id);
return new SupportDto(mask(raw.getEmail()), mask(raw.getPhone()));
~~~

Where legitimate purposes demand raw reads, isolate them inside separately authorized workflows. Querying masked views keeps raw values out of read-only app processes altogether—while requiring privilege checks to stop alternate raw paths.

### 22.4. Never Serialize Unreviewed Dynamic Objects

Map masked view outputs strictly into explicit DTOs rather than generic maps that absorb new columns. Avoid `log.info("Support customer {}", dto)` when hints/refs are unnecessary in general logs; stick to metadata/decisions.

## 23. Auditing, DLP, and Verifying Masking Enforcement

### 23.1. Events to Capture

| Event | Purpose | Omit |
| --- | --- | --- |
| `data.masking_view.access_allowed` | Approved actor/purpose/view/row scope | Full customer row |
| `data.masking_view.access_denied` | Rejected role, tenant, or assignment | Raw requested contact |
| `data.masking_view.policy_changed` | View expression, grant, or version edits | Raw snapshots |
| `data.masking_view.schema_drift_detected` | Unreviewed new source column | New column's data values |
| `data.masking_view.export_blocked` | Thwarted bulk export | CSV payloads |
| `data.masking_view.raw_reveal_approved` | Case-approved reveal flow | Full email/phone in audit |
| `data.masking_view.test_failed` | Regression/security failure | Raw production fixtures |
| `data.masking_view.role_grant_changed` | Modified privilege boundary | Passwords/tokens/credentials |

### 23.2. Example Audit Event JSON

~~~json
{
  "event_type": "data.masking_view.access_decision",
  "event_version": 1,
  "occurred_at": "2026-11-30T08:15:00Z",
  "actor_ref": "support-actor-opaque-5",
  "tenant_scope_ref": "tenant-opaque-A",
  "purpose_ref": "assigned_support_case_lookup",
  "view_ref": "secure_views.customer_support_masked",
  "view_version": "v1",
  "operation": "read_scoped_customer",
  "resource_scope_ref": "customer-opaque-42",
  "policy_id": "SUPPORT-MASKING-01",
  "policy_version": "v4",
  "decision": "allow",
  "execution_status": "returned_masked_contract",
  "fields_exposed": ["customer_ref", "display_name", "phone_hint", "account_status"],
  "raw_personal_values_logged": false
}
~~~

Even opaque refs in audits stay linkable; apply appropriate classification, retention, and access limits so audits never become secondary PII stores.

### 23.3. Distinguish Decisions from Actual Exposure

`allow` decisions happen before query errors; `query_completed` does not prove clients downloaded files. Bulk exports require clear output classifications, recipients, and counts—never claim "only 4 masked fields leaked" while uninventoried alternate APIs still leak raw columns.

### 23.4. Logs and Query Monitors Can Still Leak

DB/app/proxy debug logs often record literal SQL predicates, previews, bind values, or errors—pushing raw emails into SIEM right around masking views. Enforce parameterized SQL, safe routing, vetted logger settings, and minimal audit fields.

### 23.5. Masked Views Do Not Replace DLP

Downloading 1 million rows from `secure_views.customer_support_masked` still exposes behavioral/profiling datasets. DLP and egress policies must inspect volume, purpose, recipients, output classifications, export permissions, and provenance—not merely regex matches for raw emails.

## 24. Retention, Hard Deletion, and Backups with Masking Views

### 24.1. Views Do Not Delete Base Data

Valid erasure requests must execute against **source tables and eligible copies**; masked views merely reflect missing source rows on live reads. Warehouses, BI extracts, search indexes, archives, backups, and vendor copies require dedicated cleanup.

### 24.2. Updating a View Leaves Old Cached Exports Intact

Swapping last-4 masking to full redaction today **leaves yesterday's downloaded CSVs**, materialized views, and BI extracts unchanged. Track copy lineage, egress logs, recipient owners, retention, and remediation on policy updates.

### 24.3. Deleted Records Can Resurface via Restores

~~~mermaid
flowchart TD
  A["Approved subject deletion"] --> B["Source data removed/restricted"]
  B --> C["Source and masking view no longer serve"]
  C --> D["Old backup restored to restricted zone"]
  D --> E["Apply current deletion ledger<br/>and tenant authorization"]
  E --> F["Validate masked views + RLS<br/>and caches under current policy"]
  F --> G{"Restore gate passes?"}
  G -->|"No"| H["Quarantine and review"]
  G -->|"Yes"| I["Controlled cutover"]
~~~

Restoring snapshots predating deletions brings raw rows back. Block traffic until current deletion, hold, ACL, and classification ledgers reapply cleanly.

### 24.4. Legal Holds and Retention Cannot Be Satisfied Simply by Masking

Records retained under legal holds remain stored even when views hide them from support agents. Conversely, once retention expires without holds, keeping records merely masked in views fails physical disposition rules. Separate `RETAINED_WITH_REASON` from `DELETED_VERIFIED`.

### 24.5. Materialized Masked Views Are Physical Copies

A materialized masked view holding email hints carries backups, storage, versioning, and retention; source deletions must trigger refreshes/invalidations/cleanups rather than treating materialized tables as ephemeral.

## 25. Performance and Reliability Without Lowering Guards

### 25.1. Masking Expressions Carry Cost

`CASE`/string functions and `security_barrier` rules affect CPU, index use, predicate pushdown, and plans. Slow views tempt teams into bypassing them via raw base-table queries—engineer measurable performance **inside the secured path**.

### 25.2. Controlled Optimization Options

- Narrow projections upfront to trim row width.
- Index **authorized filter keys** (`tenant`, `status`, `assignment`) matched to workloads.
- Approved denormalized/aggregate views where tasks need only summaries.
- Bounded pagination with stable tie-breakers.
- Tune `EXPLAIN (ANALYZE, BUFFERS)` using synthetic data wherever feasible without logging binds.
- Cache masked outputs partitioned by tenant/role/purpose with TTLs—never put raw values in shared caches.
- Standardize versioned view contracts rather than duplicating masking logic across services.

### 25.3. Plan Caches and Prepared Statements

Prepared plans speed repeated queries without verifying authorization. Reset and validate pooled session contexts and verify RLS/effective roles under concurrent load and connection reuse.

### 25.4. Fail Closed on Missing Policy Context

When tenant, assignment, or active purpose cannot be verified, never fall back to unfiltered views or base tables. Return safe denial/review or availability errors per SLA/risk. "If masking fails, serve raw data to avoid downtime" is an unacceptable fail-open flaw.

### 25.5. Optimizing Cost Does Not Relax Necessity

Returning 100 masked columns wastes more bandwidth and leaks more signal than returning 5 genuinely needed columns. Design around business tasks first—never bloat views merely to minimize view count.

## 26. Testing Data Masking Views: Negative Cases Are Mandatory

Verify views under **actual runtime principals**, never solely under privileged migration owners. Admin passes prove zero protection for constrained roles.

### 26.1. Schema and Privilege Test Matrix

| Test | Scenario | Expected Result |
| --- | --- | --- |
| Allowed projection | Support view returns only contract fields | Zero raw emails/IDs/addresses |
| Source table denied | Masked reader runs `SELECT` on base table | Permission denied / policy rejected |
| Old view access | Role retains legacy unmasked view grant | Detected and revoked |
| Inherited grant | Runtime role inherits group `SELECT` on source | Bypass caught pre-release |
| `PUBLIC` grant | Base table/view/UDF grants to `PUBLIC` | Zero unapproved public paths |
| Table-owner login | App connects as table owner | Rejected/flagged in review |
| Elevated role | User holds `BYPASSRLS`/superuser | Excluded from masked-consumer claims |
| `SET ROLE` abuse | App switches roles to another tenant | Cross-tenant read blocked |
| Schema `CREATE` | Masked reader creates UDFs/views in private schema | Denied unless justified |
| Default privileges | Migration creates new table with wide grants | Security regression fails |
| Function `EXECUTE` | Caller invokes reveal function without case | Denied |
| Unsafe `search_path` | Function resolves rogue object | Hardened config tested |
| Dynamic SQL | Caller injects identifiers/predicates | Blocked from arbitrary source queries |
| `security_invoker` edit | Migration flips option | Runtime test verifies intended semantics |
| View owner changed | Owner becomes base-table owner | RLS regression catches |
| Security barrier removed | Migration strips `security_barrier` | Review and regression fail |
| Source renamed | ORM/view mappings shift | Queries stay off raw source |
| Schema drift | Migration adds `government_id_2` | Excluded from view |
| Extra JSON key | Source JSON gains `new_secret` | Wildcard serialization blocked |
| Raw logging enabled | DB debug logs capture literals | Zero synthetic test values logged |
| Export gate | Viewer holds `SELECT` without unload rights | Export layer blocks bulk download |

### 26.2. Masking Content Test Matrix

| Test | Synthetic Input | Expected Result |
| --- | --- | --- |
| Valid phone | `0900001234` | Matches hint rule or stricter |
| Short phone | `1234` | Never exposes full input |
| Empty phone | `""` | Contract-compliant, no leak |
| `NULL` phone | `NULL` | Proper `NULL` semantics |
| International phone | `+84900001234` | No extra digits leaked |
| Unicode/whitespace | Unusual characters | Normalized or safely rejected |
| Malformed email | `abc` | Constant redaction/`NULL` per contract |
| Short email name | `a@x.invalid` | Local part suppressed |
| Rare email domain | `someone@tiny.invalid` | Domain disclosure reviewed |
| `NULL` full name | `NULL` | Matches contract output |
| Secret token column | Synthetic API key | Never `SELECT`ed or logged |
| Government ID | `SYNTHETIC-ID-9` | Column absent from view |
| Long free text | Notes holding synthetic marker | Raw text suppressed |
| Nested JSON | `{"contact":{"email":"..."}}` | Field allowlist excludes |
| Stable `customer_ref` | Repeated opaque ID | Risk/purpose reviewed |
| Unexpected source column | Migration adds field | Not auto-exposed |
| SQL injection | Quotes/SQL fragments in input | Parameterized; row scope holds |
| Unicode confusables | Homoglyph characters in names | Never rely on masks for identity verification |
| Timing side channels | Matched vs. unmatched predicates | Risk-assessed and mitigated |
| Hidden sort key | Caller attempts `ORDER BY` raw email | Blocked completely |

### 26.3. Multi-Tenant and Purpose Test Matrix

| Test | Scenario | Expected Result |
| --- | --- | --- |
| Tenant A own record | Assigned agent in tenant A | Returns approved rows/fields only |
| Tenant A probes B | Supplies tenant B IDs | Denied without leaking existence |
| Same tenant unassigned | Ticket belongs to another agent | Denied |
| Stale assignment | Assignment revoked mid-request | Revalidated per policy |
| Missing tenant context | API cannot resolve tenant | Fails closed; never widens to all tenants |
| Spoofed tenant header | Caller sends `X-Tenant: B` | Trusted mapping rejects |
| Pool context bleed | Pooled session reuses A → B | Zero tenant A leakage |
| Async context loss | Background job lacks context | Denied/reviewed |
| Retired purpose | View exists after purpose ends | Access revoked within scope |
| Wrong recipient | New BI vendor reuses support role | Denied/reviewed |
| Bulk export | Analyst pulls all masked rows | Export budget/gate blocks |
| Small-group inference | Bucket contains 1 person | Suppressed/generalized |
| Differencing | Overlapping metric queries | Detection/aggregate policy stops |
| Guessable phone hint | Trailing 4 digits confirm identity | Necessity/risk reviewed |
| Cross-purpose joins | Joining masked view with event history | Blocked by purpose/role rules |
| Approved reveal | Fully verified case | Audited dedicated reveal path |
| Unapproved reveal | Missing/expired case | Denied with zero raw logs |
| Owner/invoker mismatch | RLS runs under owner unintentionally | Live role test catches |
| Backup restore | Old RLS/views or erased rows return | Restore gate and migrations block |

### 26.4. Preliminary Privilege Probe SQL

~~~sql
-- Run in test environments; never substitutes for full privilege audits.
SELECT
  has_table_privilege(
    'app_masked_reader',
    'secure_views.customer_support_masked',
    'SELECT'
  ) AS can_read_masked_view,
  has_table_privilege(
    'app_masked_reader',
    'private_data.customers',
    'SELECT'
  ) AS can_read_base_table;
~~~

Under view-owner isolation, expect `true` on view and `false` on base table. Remember privilege functions miss login role switches, RLS, owner bypasses, functions, and alternate paths—test under **live app logins** and memberships.

### 26.5. Verifying Actual Output Rows

~~~text
test_role: tenant_10_reader
expected:
  tenant_10_rows: visible_if_purpose_and_assignment_authorized
  tenant_20_rows: not_visible
  raw_email: never_returned_from_masked_contract
  raw_phone: never_returned_from_masked_contract
  government_id: no_column
  direct_private_data_select: denied
  unapproved_bulk_export: denied_by_export_layer
  logs_contain_synthetic_secret: false
~~~

Zero rows from tenant B proves nothing if tenant B has zero fixture rows—seed confirmed B fixtures and assert strict isolation.

### 26.6. Decisive Owner/RLS Verification

In isolated sandboxes seeded with tenants A and B, execute checks under:
1. Migration owner (broad technical rights expected).
2. Dedicated view owner.
3. Actual runtime masked-reader login.
4. Tenant-specific roles if used.
5. Variations toggling `security_invoker`, `FORCE ROW LEVEL SECURITY`, ownership, and group memberships.
6. Direct queries against base tables and every known alternate view/function.

Whenever outcomes diverge across principals, investigate **why**—never fix failing tests by loosening `GRANT SELECT`s.

## 27. Practical Case: Masking Views for Multi-Tenant Commerce

### 27.1. System Overview

A commerce platform operates a support portal, finance dashboard, analytics warehouse, and customer app using:

~~~text
customers(customer_id, tenant_id, full_name, email, phone,
          government_id, shipping_address, loyalty_tier)
orders(order_id, tenant_id, customer_id, total_amount, status)
support_tickets(ticket_id, tenant_id, customer_id, assigned_agent_ref)
payment_records(payment_ref, tenant_id, customer_id, payment_status)
customer_events(event_id, tenant_id, customer_id, event_time, event_type)
~~~

Requirements:

- Support sees strictly minimal assigned-ticket data, never full contacts or IDs.
- Finance needs periodic per-tenant aggregate revenue without customer contacts.
- An identity-verification unit needs tightly justified case-based reveals.
- Tenant A must never view tenant B data via masks, search, BI, or exports.
- QA uses synthetic datasets rather than dumping production tables merely because views are masked.

### 27.2. Ten Realistic Failures

**A — Masked view without row filtering:** Support view hides emails/phones while returning every tenant's rows.

**B — App logs in as table owner:** Support ORMs query raw base tables while controllers mask DTOs afterward.

**C — RLS bypassed via view owner:** DBA tested RLS using a non-owner role, overlooking that production view ownership sits with the table owner.

**D — App trusts `X-Tenant-ID` headers:** API reads unverified client headers into session variables before querying the view.

**E — Grant drift:** Emergency debugging granted support `SELECT` on base tables and was never revoked.

**F — Phone-hint linkage:** An external table holds 4-digit phone suffixes, enabling joins to re-identify customers.

**G — BI bulk unloads:** Analysts holding masked view access unload hundreds of thousands of rows to CSV.

**H — New JSON field:** Source adds `profile_extra` with addresses and ID scans; generic serializers pass it raw.

**I — QA copies masked production snapshots:** QA saves masked `customer_ref`s, phone hints, and exact timestamps alongside real production correlates.

**J — Deletion vs. restore:** Customer A deletes records validly, yet an older snapshot restore makes masked views serve stale data again.

### 27.3. Learner Tasks

1. Write purpose statements for Support and Finance specifying purpose, fields, grain, recipients, and retention.
2. Build a data-necessity matrix marking `omit` / `masked` / `aggregate` / `raw only with special approval`.
3. Design `private_data` and `secure_views` schemas, roles, and `GRANT`/`REVOKE` scripts.
4. Write masked views returning customer ref, account status, and phone hint—never raw fields.
5. Design tenant A/B row/assignment authz identifying exact trust boundaries.
6. Compare PostgreSQL default view-owner evaluation against `security_invoker` trade-offs.
7. Write tests proving view owners/RLS match expectations.
8. Enforce policies barring direct base-table `SELECT` from support runtimes.
9. Create separate Finance aggregate views omitting customer IDs completely.
10. Analyze failure F: explain why last-4 hints stay linkable and when full suppression applies.
11. Design export gates for G separating view `SELECT` from downloads.
12. Build schema-drift CI gates catching H.
13. Specify synthetic QA data avoiding raw production contacts.
14. Design metadata-only audits for masked reads and privileged reveals.
15. Design deletion lineage and restore gates resolving J.
16. Write at least 20 positive/negative test cases covering roles, tenants, `NULL`s, short inputs, inference, logs, and backups.

### 27.4. Reference Remediation Matrix

| Case | Root Cause | Resolution |
| --- | --- | --- |
| **A** | Column masking lacks row filtering | Trusted tenant/assignment scope + DB/API guards |
| **B** | Raw PII enters application | Least-privilege roles querying approved views |
| **C** | Misunderstood owner/RLS evaluation | Runtime-role integration tests + separated owners |
| **D** | Client-controlled context trusted | Authenticated server identity; avoid unsafe GUC-only boundaries |
| **E** | Stale direct/inherited grants | Continuous grant reviews and CI deny tests |
| **F** | Hints remain joinable | Need-based omission/suppression and inference checks |
| **G** | Unbounded query downloads | Independent export permissions, DLP, and budgets |
| **H** | JSON/schema drift | Strict field allowlists and regression checks |
| **I** | Masked data mistaken for anonymous | Synthetic QA, copy tracking, retention rules |
| **J** | Old snapshot restores stale rows | Reapply deletion ledgers/ACLs/view policies pre-cutover |

### 27.5. Sample Policy Submission

~~~yaml
data_masking_view_case:
  case_ref: support-view-redesign-2026
  purpose: assigned_support_case_lookup
  source_assets:
    - private_data.customers
    - private_data.support_assignments
  exposed_contract:
    view_ref: secure_views.customer_support_v2
    fields:
      - customer_ref
      - display_name
      - phone_hint
      - account_status
  prohibited_source_fields:
    - government_id
    - full_email
    - full_phone
    - shipping_address
  authorization:
    tenant_scope: authenticated_server_scope
    assignment_scope: verified_case_relationship
    app_role_source_select: denied
    view_owner_rls_review: required
  access:
    bulk_export: separate_permission
    raw_reveal: case_based_privileged_workflow
  lifecycle:
    cached_output_retention_ref: policies/support-cache
    deletion_restore_gate_ref: policies/customer-deletion
  quality:
    schema_drift_test: required
    negative_tenant_test: required
    owner_invoker_test: required
    leakage_test: required
~~~

Acceptable implementations must prove **users see strictly authorized columns and rows for verified purposes**, with zero bypasses via source grants or exports, verified under real runtime logins.

## 28. Rollout and Incident Response Runbook

### 28.1. Controlled Rollout Steps

1. Inventory sources, classification labels, purposes, consumers, and current direct grants.
2. Lock fields, granularity, and masking expressions with business/privacy owners.
3. Choose RLS/DB-owner/invoker/role architecture tailored to your PostgreSQL version.
4. Deploy new views with explicit projections and trusted row filters.
5. Verify outputs, SQL injection resistance, inference, and ownership semantics using synthetic fixtures and test logins.
6. Provision least-privilege runtime accounts separated from migration owners.
7. Cut APIs/BI over to new views without leaving raw fallbacks.
8. Revoke legacy source grants after confirming consumer readiness.
9. Enable export/egress monitors and metadata-only audits.
10. Monitor query plans, latency, grant drift, and role edits.
11. Prepare rollback plans that never resurrect older unmasked views.
12. Schedule periodic purpose, retention, and deletion/restore reviews.

### 28.2. Responding to Raw PII Exposure Through a View

~~~text
detect raw field exposure / cross-tenant result
  -> restrict affected grants, view or service route
  -> assess actual output and recipients
  -> preserve minimal incident evidence in protected store
  -> fix owner/RLS/filter/masking or schema drift
  -> invalidate affected caches/exports where authorized
  -> rerun adversarial and regression tests
  -> restore safe service and update control inventory
~~~

Never treat every alert automatically as a confirmed breach, nor dismiss leaked `phone_hint` or cross-tenant records as harmless simply because full contacts remained masked.

### 28.3. Never Drop Masking to Fix Latency

When views lag, tune query plans, indexes, predicates, scoped caching, or use cases—never fall back to `SELECT * FROM private_data.customers` on timeouts. When no safe path exists, fail cleanly per availability policy.

### 28.4. Scoped Rollbacks

Rollback scripts can silently reinstate older wider views or broad grants. Require identical authorization/security regressions on rollback artifacts rather than testing only object deployment.

## 29. Common Pitfalls Summary

| Pitfall | Impact | Remedy |
| --- | --- | --- |
| Having a masking view guarantees safety | Base-table bypasses persist | Audit role/grant graphs and alternate paths |
| Masking phone/email across all tenants | Cross-tenant disclosure | Enforce row scope/RLS |
| View owned by table owner under RLS expectations | Effective policy bypassed | Owner/invoker runtime tests |
| Turning on `security_invoker` plus raw `SELECT` | Completely bypasses masking | Design holistic privilege boundaries |
| Relying on client tenant GUCs | Spoofed tenant isolation | Trusted server identity controls |
| Apps running as privileged DB owners | Raw data fully exposed | Least-privilege runtime credentials |
| UI-only masking | Raw bytes leak via API/cache/logs | Mask/project at authoritative data layers |
| `SELECT *` in views/ORMs | Excess fields and schema drift | Strict column allowlists |
| Masking everything as `****` and calling it anonymous | Overlooks linkable rows/IDs | Inference and linkability reviews |
| Keeping last-4 when unnecessary | Excess identifying signal | Omit field completely |
| Hashing emails equals anonymization | Dictionary guessing and joins | Keyed HMAC + purpose/risk controls |
| Masking preserves raw string length | Leaks secret/field lengths | Constant/full suppression |
| Ignoring `NULL` semantics | Reveals existence or breaks logic | Explicit contract and testing |
| Using JSON wildcards | Exposes newly nested PII | Allowlist approved keys only |
| Regex-masking all free text in SQL | Misses variants and context | Dedicated redaction review or omission |
| One catch-all view for all tasks | Purpose creep | Purpose-specific view contracts |
| Allowing every analyst to download rows | Bulk export exfiltration | Separate export gates |
| Unlimited `COUNT`/filter queries | Side-channel inference | Approved aggregates and query budgets |
| Broad `SECURITY DEFINER` reveals | Privilege escalation | Narrow, audited reveal services |
| Unsafe `search_path`/dynamic SQL | Object hijacking / SQL injection | Hardened functions and reviews |
| Overlooking inherited/default grants | Silent post-migration bypasses | Grant drift regressions |
| Relying on debug logs for evidence | Raw PII floods SIEM | Minimal metadata audit events |
| Cloning masked views for QA | Linkable copies lack lifecycles | Synthetic or statically masked QA sets |
| Updating views while forgetting BI extracts | Stale copies linger | Copy registries and invalidation |
| Deleting source rows without backup gates | Deleted records resurrect | Restore deletion ledgers |
| Disabling masks for performance | Direct exposure | Tune safe query paths |
| Untested rollbacks | Resurrects unmasked views | CI security gates on rollbacks |
| Testing solely as superusers | Masks runtime exposure | Negative tests under live app logins |
| Skipping ongoing role monitoring | Privilege drift goes unseen | Continuous effective-privilege monitoring |

## 30. Data Masking View Checklist

- [ ] Documented clear purpose and accountable owner per masked view.
- [ ] Inventoried data sources, classification labels, and recipient bounds.
- [ ] Built necessity matrix: omit first, mask only when strictly justified.
- [ ] Defined explicit view schemas and versioned output contracts.
- [ ] Banned wildcard columns, unapproved nested JSON, and out-of-scope free text.
- [ ] Specified masking rules for `NULL`, short, malformed, and Unicode inputs.
- [ ] Blocked raw secrets, tokens, and sensitive IDs from standard views.
- [ ] Assessed linkability of phone/email hints and persistent opaque IDs.
- [ ] Grounded row/tenant/assignment scope in trusted authorization context.
- [ ] Verified column masking never substitutes for RLS/row controls.
- [ ] Confirmed actual runtime DB roles and view-owner evaluation rules.
- [ ] Audited `security_invoker`, `security_barrier`, and owner behavior on target DBMS version.
- [ ] Evaluated table owners, superusers, `BYPASSRLS`, and `FORCE ROW LEVEL SECURITY`.
- [ ] Verified app runtimes never connect as privileged base-table owners.
- [ ] Verified app runtimes hold zero unapproved direct base-table `SELECT`s.
- [ ] Audited role memberships, default grants, schema `USAGE`/`CREATE`, and UDF `EXECUTE`.
- [ ] Blocked untrusted client claims or bare custom GUCs as tenant proofs.
- [ ] Constrained dynamic SQL and `SECURITY DEFINER` functions with locked `search_path`.
- [ ] Enforced prepared statements alongside trusted tenant predicates.
- [ ] Ran negative tests for cross-tenant access, unassigned tickets, and retired purposes.
- [ ] Ran bypass tests across base tables, legacy views, and functions.
- [ ] Verified view owners and RLS under live runtime logins.
- [ ] Verified edge cases: short phones, `NULL`s, new columns, and nested JSON secrets.
- [ ] Evaluated predicate, join, `COUNT`, and small-group inference vectors.
- [ ] Separated BI view access from bulk raw export permissions.
- [ ] Prevented single-case views from allowing unlimited bulk masked queries.
- [ ] Kept audits metadata-only without logging contacts, credentials, or secrets.
- [ ] Enforced DLP and egress controls matched to output classification and recipients.
- [ ] Prevented treating masked production views as safe synthetic QA data.
- [ ] Maintained copy registries/retention for BI extracts, exports, caches, and materialized views.
- [ ] Enforced source/copy deletion policies—never treating views as hard erasure.
- [ ] Gated restores to reapply current deletion, ACL, tenant, and view versions pre-serving.
- [ ] Triggered security re-reviews on migrations, owner/grant shifts, and role changes.
- [ ] Gated rollbacks through full security regression tests.
- [ ] Optimized performance without falling back to raw unmasked data.
- [ ] Documented incident runbooks for raw/cross-tenant view exposure.
- [ ] Scheduled periodic reviews across purposes, classifications, and recipients.

## 31. Summary: Views Are Controlled Publishing Surfaces, Not Standalone Shields

Data masking views deliver peak value when enforcing a **purpose-bound data contract**: callers observe **fewer fields at reduced precision**, constrained to **valid row/tenant scopes**, strictly via **authorized paths**.

~~~text
Approved purpose and data inventory
  -> field/row necessity matrix
  -> explicit masked/aggregate view contracts
  -> trusted runtime identity and permission graph
  -> RLS / tenant / assignment restrictions
  -> actual-role tests and inference review
  -> bounded export, minimal audit and copy lifecycle
  -> schema/role change review and deletion/restore gates
~~~

**Key takeaway:** *Data masking views* never neutralize raw PII inside base tables; they govern **one publishing interface**. Truly secure systems **withhold unnecessary raw read privileges, pair trustworthy row authorization, verify view-owner/RLS semantics under live runtimes, curb inference queries and BI/export sprawl**, while maintaining independent **retention and deletion** lifecycles. Masking is one layer inside **lifecycle data classification and minimization**—never a replacement for holistic access control, encryption, auditing, or data governance.
