# Distinguishing Structural Compatibility from Business Semantic Changes

A schema can remain valid after a change while the consuming application misinterprets the business logic. Conversely, a change that merely renames a field while keeping the same meaning can prevent old consumers from decoding payloads. Therefore, when managing Kafka data contracts, two separate layers must be verified: **structural compatibility** and **semantic compatibility**.

Schema Registry and schema evolution rules verify data shape across versions. They do not know that `amount` changed from VND to cents, `PAID` changed meaning from "payment authorized" to "funds captured", or `eventTime` changed from occurrence time to processing time. Those details must be documented, reviewed, and tested at the business contract level.

## 1. Two Compatibility Layers Answer Different Questions

**Structural compatibility** answers: can a consumer using one schema version deserialize data written with another schema version? Typical checks cover field names, data types, required/optional fields, defaults, enum symbols, unions, Protobuf field numbers, and format-specific rules.

**Semantic compatibility** answers: after successful decoding, does the consumer still interpret values, units, states, timestamps, identifiers, and processing rules accurately? This layer includes field meanings, invariants, value domains, state transitions, ordering, null semantics, key semantics, and other business commitments.

| Layer | Question | Example Check |
|---|---|---|
| Structural | Can payloads be read under a different schema version? | `amount` remains `long`; new fields have defaults; enum symbols are supported |
| Semantic | Do decoded values carry the same meaning? | `amount` is still in minor units; `PAID` retains its definition; timestamp remains event creation time |

A passing Schema Registry check is evidence only for the structural layer under the active policy and format. It does not prove consumers will produce the right business results.

## 2. Four-Case Matrix

The two compatibility layers are independent. Recognize four cases:

| Structure | Business Semantics | Example | Outcome |
|---|---|---|---|
| Compatible | Compatible | Add optional `campaignId`; existing fields keep their meanings | Usually safe to roll out if consumers ignore unknown fields |
| Compatible | Incompatible | Keep `amount: long` but change unit from cents to dollars | Deserializes cleanly yet computes wrong results |
| Incompatible | Compatible | Rename `customerId` to `clientId` for the same identifier | Meaning is unchanged yet old consumers may fail to read |
| Incompatible | Incompatible | Remove required field and switch `status` from payment status to shipping status | Both parsers and business logic can break |

Never treat "schema compatible" as the sole approval criterion for a data contract change. Reviews must ask both technical deserialization questions and business meaning questions.

## 3. What Does Schema Registry Check and Not Check?

For Avro, Protobuf, or JSON Schema, Schema Registry stores schemas by subject and version, then applies a compatibility policy when registering new schemas. The policy defines the read/write relationship between new and prior schemas.

Common directions:

| Policy | General Meaning When Evolving from v1 to v2 |
|---|---|
| BACKWARD | Consumers using the new schema can read data written with the old schema |
| FORWARD | Consumers using the old schema can read data written with the new schema |
| FULL | Supports both backward and forward directions |
| BACKWARD_TRANSITIVE | Checks backward compatibility across prior versions in subject history |
| FORWARD_TRANSITIVE | Checks forward compatibility across prior versions in subject history |
| FULL_TRANSITIVE | Checks both directions across prior versions in subject history |

Policies are not identical in every detail across formats and Registry versions. Check the exact rules of your serializer, schema format, and Registry. In particular, non-transitive policies typically focus on the latest version; transitive policies extend checks across subject history.

Schema Registry can catch changes such as removing required fields, unreadable type changes, incompatible enums/unions, or reusing field numbers per format rules. However, the Registry does not know:

- Whether `amount` is denominated in VND, USD, cents, or micro-units.
- Whether `createdAt` is when the business event occurred or when the producer published it.
- Whether `status=PAID` means authorized, captured, or settled.
- Whether `customerId` is an internal ID, CRM ID, or global identifier.
- Whether an empty array means "no elements", "unknown", or "not applicable".
- Whether events may arrive late, duplicated, or out of order.

Thus, a schema can register cleanly yet still introduce a business-level breaking change.

## 4. Example: Keeping the Same Data Type While Changing Units

Suppose the first version defines:

    {
      "type": "record",
      "name": "PaymentCaptured",
      "fields": [
        { "name": "paymentId", "type": "string" },
        { "name": "amount", "type": "long" },
        { "name": "currency", "type": "string" }
      ]
    }

Producer v1 sends:

    {
      "paymentId": "pay-42",
      "amount": 125000,
      "currency": "USD"
    }

The consumer interprets `amount` as dollars. Later, producer v2 keeps type `long`, yet switches representation to minor units and sends `125000` cents (equivalent to 1250 USD). The schema retains the same field name and type; the Registry may not flag this change. Old consumers still deserialize `125000` yet interpret it as 125000 USD—off by a factor of 100.

Contracts should specify units and precision clearly, for example:

    {
      "paymentId": "pay-42",
      "amountMinor": 125000,
      "currency": "USD"
    }

Even the name `amountMinor` is insufficient without conventions on currency exponents. Document `amountMinor` as an integer in ISO 4217 minor units, explicitly covering currencies without two decimal places and value bounds. If representation changes, add a new field or publish a new event version; never silently change the meaning of an existing field.

## 5. Example: Keeping the Same Enum While Changing State Meaning

An `OrderStatusChanged` event might keep the exact same schema:

    {
      "orderId": "order-42",
      "status": "PAID"
    }

In the old contract, `PAID` meant the payment provider had authorized the amount. In the new contract, the producer uses `PAID` to mean funds were captured and settled. Field names and enum symbols are unchanged, yet consumers might ship goods prematurely or recognize revenue too early.

An enum merely names a symbol; it does not fully describe a state machine. Contracts must define:

- The exact meaning of each state.
- Preconditions to transition into that state.
- Which states are terminal and which can transition further.
- Whether intermediate states such as `AUTHORIZED`, `CAPTURED`, `SETTLED`, or `REFUNDED` exist.
- Whether the event represents current state or a transition that just occurred.
- Whether consumers may receive duplicate or out-of-order events.

If two business concepts differ, use distinct statuses or event types rather than reusing an enum symbol with a new meaning.

## 6. Example: Null, Absent Field, and Empty Values

The following representations may deserialize fine yet carry different meanings:

| Representation | Possible Meaning | Contract Question to Answer |
|---|---|---|
| Field absent | Old producer does not know the field or it does not apply | May the consumer apply a default? |
| Field set to `null` | Value unknown, cleared, or not provided | What does `null` signify? |
| Empty string | Valid empty string | Does it differ from `null`? |
| Empty array `[]` | Confirmed zero elements currently | Does it differ from "not yet loaded"? |
| `0` | Zero value | Is it ever used as a sentinel for unknown? |

For instance, `phone=null` might mean the user has not provided a phone number, whereas omitting `phone` in a patch event might mean the producer did not update that field. If a consumer treats both as "delete phone number", data will be wiped unintentionally.

For patch-style events, define separately:

- Field absent: keep existing value.
- Field populated: replace with new value.
- Field null: clear value, if defined by the contract.

For snapshot-style events, semantics may differ: absent or null fields may signify an unknown state. Do not apply one blanket null rule to every topic.

## 7. Example: Changing Timestamp Meaning Without Changing Type

Both of the following fields can use `long` or a timestamp logical type:

- `occurredAt`: when the business event actually happened at the source.
- `publishedAt`: when the producer sent the event to Kafka.

If a producer keeps the name `eventTime` yet switches from business occurrence time to publish time, the schema stays identical. However, consumers computing SLAs, payment latency, or business ordering will get different answers.

Timestamp contracts should specify:

- Which point in time is represented: occurrence, creation, publication, ingestion, or processing.
- Timezone and format: UTC/`Instant` recommended for absolute instants.
- Precision: milliseconds, microseconds, or nanoseconds.
- Clock source and acceptable clock skew.
- How late events may arrive and how consumers handle late arrivals.

Never change the meaning of `createdAt` to `processedAt` just because both are timestamps. If a new milestone is needed, add a new field with a clear definition.

## 8. Example: Changing Keys Alters Partitions, Ordering, and Compaction

Kafka keys typically determine partitions via the partitioner. For compacted topics, keys also identify the record groups for which the log cleaner keeps the latest state. Changing key meaning can have major consequences even when the key schema remains `string`.

For example, v1 uses `customerId` as the key:

    key = customer-42

Consumers receive all events for the same customer in the same partition, preserving per-customer order. If v2 switches the key to `orderId` on the same topic, a single customer's events scatter across multiple partitions. Per-customer ordering is no longer guaranteed by a single partition. On a compacted topic, new records keyed by `orderId` also stop overwriting state keyed by `customerId`.

Key contracts must specify:

- The logical identity the key represents.
- Canonicalization, casing, and namespace rules.
- Whether the key stays stable across the entity's lifecycle.
- Whether partitioning relies on the key and at what level ordering is required.
- Whether the topic uses compaction and whether the key is a snapshot key.
- Whether null keys are allowed and what they mean.

Changing key semantics is usually a major contract change. It may require a new topic or phased migration rather than a simple serializer tweak.

## 9. Changing Structure While Preserving Meaning

Some changes preserve business meaning yet still break old consumers if the schema lacks compatibility support.

Examples:

- Renaming `customerId` to `clientId`.
- Changing `int` to a type incompatible with old readers.
- Deleting a field required by old readers without a default.
- Changing Protobuf field numbers or reusing deleted numbers.
- Changing an enum in ways old readers cannot handle.

If old and new names truly mean the same thing, keep the old field during a transition window, add the new field, dual-read/dual-write under an explicit policy, and remove the old field once all consumers have migrated. In Protobuf, never reuse deleted field numbers or names; use `reserved` to prevent accidental reuse.

Structural compatibility is required for safe rollouts even when business semantics remain unchanged.

## 10. Documenting Business Semantics Directly in the Data Contract

Schemas should be paired with a reviewable and testable contract specification. At minimum, every key event/field should document:

| Contract Property | What to Document |
|---|---|
| Event identity | `eventType`, domain, producer/owner, and contract version |
| Field meaning | Concise, clear business definition; avoid ambiguous names |
| Type and unit | Data type, unit, precision, currency, or timezone |
| Required/nullability | Required, optional, meaning of null, whether defaults apply |
| Domain/range | Value domain, min/max, enum symbols, and definitions |
| Invariants | Rules that must always hold across fields |
| State transitions | Valid states and transition conditions |
| Identity/key | Key meaning, partitioning, ordering, and compaction |
| Time semantics | Occurrence time, publish time, timezone, and precision |
| Delivery behavior | Duplicates, ordering, late arrival, replay, and idempotency |
| Privacy/classification | PII, retention, masking, and access control |
| Evolution policy | Structural compatibility policy and semantic versioning workflow |

Condensed contract example for a payment event:

    eventType: com.example.payment.captured
    contractVersion: 2
    owner: payments
    key:
      meaning: paymentId
      stable: true
    ordering:
      scope: paymentId
      guarantee: partition-order
    fields:
      amountMinor:
        type: integer
        required: true
        meaning: Amount captured, represented in the currency minor unit
        constraints:
          minimum: 0
      currency:
        type: string
        required: true
        meaning: ISO 4217 currency code
      occurredAt:
        type: timestamp
        required: true
        meaning: Time at which the capture was confirmed by the payment provider
    invariants:
      - amountMinor is non-negative
      - currency and amountMinor must be interpreted together
    delivery:
      duplicates: possible
      consumerMustBeIdempotent: true

This is an illustrative contract description, not a mandatory Kafka YAML standard. The goal is to make semantics readable, reviewable, and translatable into tests.

## 11. Change Rule: Never Reuse Old Meanings

When modifying a contract, classify the change first:

**Adding information without changing old meanings.** Optional/default fields can be added if format and policy permit. Old consumers must ignore new fields; new consumers need suitable defaults when reading old records.

**Clarifying descriptions without changing behavior.** Clarify documentation, units, or examples if semantics were already that way. If old producers are found sending the wrong meaning, perform data migration rather than only editing docs.

**Changing units, value domains, or state semantics.** This is usually a business breaking change even if the schema stays unchanged. Add a new field, create a new event type/version, or create a new topic depending on blast radius; never silently alter the meaning of a field in active use by consumers.

**Changing identity/key or ordering.** Evaluate impacts on partitioning, state stores, compaction, ordering, and consumer lag. Usually requires a dedicated migration or new topic.

**Removing/changing fields or data types.** Check backward/forward compatibility per consumer rollout and format; use an expand-contract phase when possible.

A safe rule of thumb is: **never reuse a field name, enum symbol, event type, or key with a different business meaning**. If semantics changed, represent the change with a clearly distinguishable new contract.

## 12. Structural Compatibility and Producer/Consumer Rollout

Compatibility policies must be chosen based on deployment order:

| Deployment Scenario | Question to Verify |
|---|---|
| Deploy new consumers before producers | Can new consumers read old records? Common `BACKWARD` requirement |
| Deploy new producers before consumers | Can old consumers read new records? Common `FORWARD` requirement |
| Multiple versions coexist long-term | Are versions older than one step still supported? Consider transitive |
| Replaying historical data | Can current consumers read every schema version still within retention? |
| Compacted topic usage | Do bootstrapping consumers understand remaining records and tombstones across versions? |

Typical expand-contract workflow:

1. **Expand schema:** add new fields compatibly, keeping old fields.
2. **Deploy consumers:** new consumers read both old and new fields with explicit fallbacks.
3. **Deploy producers:** producers begin writing new fields; dual-write during transition if needed.
4. **Observe:** inspect producer/consumer version ratios and actual data.
5. **Migrate:** confirm all consumers use new fields and historical data is handled.
6. **Contract:** remove old fields only when no consumers depend on them and compatibility policies permit.

Expand-contract addresses structural rollout only. If a new field has different semantics, add business migration, mapping, and tests to ensure consumers do not mix two meanings.

## 13. Schema Version vs. Business Contract Version

Schema Registry versions typically increment every time a new schema is registered in a subject. That version reflects the subject's schema history, not necessarily the business version a domain owner wishes to publish.

Distinguish:

- **Schema version:** version managed by the Registry for a subject.
- **Event/contract version:** business version understood by producers and consumers per domain convention.
- **Application version:** deployed service version; not automatically the event version.

Do not bump the semantic contract version for every compatible structural addition that preserves meaning. Conversely, semantic changes may require a new contract version even if not a single byte of the schema changes.

Strategies:

- Compatible field addition keeping old meaning: retain the same event type/contract major version if domain policy permits.
- Breaking semantic change: create a new event type/version or new topic depending on coexistence and migration needs.
- Running two streams in parallel: producers may emit both v1 and v2 events during transition, while designating a canonical data source and avoiding duplicate side effects.

Do not rely on a generic `version` field without clearly defining whether it applies to the envelope, schema, or semantics.

## 14. Testing Both Contract Layers

A CI pipeline should include at least two separate test suites.

### Structural Compatibility Tests

- Register candidate schemas in a test subject or call the Registry compatibility API.
- Verify the right subject naming strategy for keys/values.
- Check backward/forward/full/transitive per actual rollout.
- Deserialize fixture records from older schema versions using new consumers.
- Test unknown fields, defaults, nullability, enums, and field numbering per format.
- Test actual Java/Spring Kafka serializers/deserializers, not just schema file parsing.

### Semantic Contract Tests

- Verify units, currencies, precision, and ranges.
- Verify null/absent/empty semantics.
- Verify enum meanings and valid state transitions.
- Verify timestamp meanings, timezones, and late-arrival behavior.
- Verify key identity, partitioning, ordering, and compaction assumptions.
- Verify duplicates/replays do not trigger duplicate side effects.
- Verify cross-field invariants and boundary data behavior.

Example semantic test for `amount`:

    @Test
    void amountMinorMustBeNonNegativeAndPairedWithCurrency() {
        PaymentCaptured event = new PaymentCaptured(
                "pay-42", 125000L, "VND");

        assertThat(event.amountMinor()).isGreaterThanOrEqualTo(0);
        assertThat(Currency.getInstance(event.currency())).isNotNull();
    }

This is only basic input validation. Real contracts must verify currency-specific exponent/precision rules and domain bounds, not just whether a currency code exists.

### Consumer-Driven Contract Tests

Consumers can publish assumptions they depend on, for example:

- `status=CAPTURED` is the condition authorizing shipment release.
- `amountMinor` is always an integer in the currency's minor unit.
- `customerId` is a stable identifier across the entire customer lifecycle.
- An event may repeat and the consumer must deduplicate by `eventId`.

Producers run contract tests verifying emitted data satisfies those assumptions. This complements Schema Registry; it does not replace schema compatibility checks.

## 15. Change Governance and Ownership

Each critical topic should have a producer owner and consumer owners. When proposing a change, a pull request or change request should state:

1. Schema diff and Registry compatibility check results.
2. Whether field/event/key semantics change or stay the same.
3. Which consumers are affected and the rollout order.
4. Old/new fixtures and results of structural + semantic tests.
5. Dual-read/dual-write, migration, and rollback plans.
6. Handling for data already in Kafka before deployment.
7. Monitoring for producer versions, consumer versions, deserialization errors, and business errors.

Schema Registry is not the sole home of a contract. Manage business descriptions, payload examples, invariants, ownership, and lifecycles in version-controlled contract documentation. Any semantic change must be reviewed by domain owners.

## 16. Common Misconceptions

- **"Schema Registry says compatible, so it is non-breaking."** It only evaluates structural compatibility under format and policy; semantics can still change.
- **"Keeping type `long` means units can change."** Consumers still deserialize, yet business outputs can be wrong.
- **"Adding an enum symbol is always safe."** Old consumers may not understand the new symbol; state semantics also require separate review.
- **"A nullable field is optional and needs no description."** Null, absent, and empty can carry three different meanings.
- **"Changing keys only affects serializers."** Keys can alter partitions, ordering, compaction, and state construction.
- **"Schema version is the contract version."** Registry versions and business versions serve two different purposes.
- **"Backward compatible is enough for every rollout."** Consider consumer-first/producer-first, history replay, and coexistence duration.
- **"Documenting fields is enough."** Invariants, state machines, duplicates, ordering, and operational behavior are also part of the contract.

## 17. Data Contract Review Checklist

- [ ] Verified structural compatibility by format, subject, and rollout direction.
- [ ] Determined whether transitive policies are needed for historical replay.
- [ ] No field, enum symbol, event type, or key reused with a new meaning.
- [ ] Every amount specifies clear unit, currency, and precision.
- [ ] Every timestamp defines occurrence/creation/publication/processing meaning and timezone.
- [ ] Semantics for null, absent, empty, and default are documented.
- [ ] Enums/state machines define meanings and valid transitions.
- [ ] Key semantics, partitioning, ordering, and compaction are evaluated.
- [ ] Invariants and value domains have semantic contract tests.
- [ ] Consumers have fixture tests with older schema versions; producers test new payloads.
- [ ] Expand-contract rollout has an order, observability, and rollback plan.
- [ ] Contract version is distinguished from schema version and application version.
- [ ] Producer/consumer owners reviewed the business change.

Structural compatibility ensures data can be decoded across supported schema versions; semantic compatibility ensures applications still interpret values and business rules accurately. Both layers must be reviewed and tested separately. Schema Registry serves as an important guardrail for schema evolution, while a complete data contract also documents units, states, time, keys, invariants, ordering, and retry/replay behavior so that a change that is "readable" is also genuinely "understood".
