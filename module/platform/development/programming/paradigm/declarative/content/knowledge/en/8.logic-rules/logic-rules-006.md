# Negation, Closed-World Assumption, and Unknown Data

In logic programming and rule systems, a fact not appearing in the knowledge base can carry several meanings. It may be false, it may be unknown, or it may simply not have been loaded into the system yet. How this absence is interpreted determines the meaning of negation and can change inference outcomes.

Two common assumptions are the **Closed World Assumption (CWA)** and the **Open World Assumption (OWA)**. Under CWA, within a data scope considered complete, what cannot be proved can be treated as false. Under OWA, failing to find evidence is insufficient to conclude falsehood; the result may still be unknown.

For declarative programming, this is part of the semantic contract. A rule such as "allow if there is no ban" is safe only when the system knows ban data is complete within the relevant scope. If data is still syncing, the absence of a ban may merely reflect information not yet received.

## 1. Three epistemic states: true, false, and unknown

When evaluating a proposition such as "Alice is suspended", at least three states must be distinguished:

| State | Meaning | Possible evidence |
|---|---|---|
| True | Grounds exist to affirm the proposition | Valid suspension fact exists |
| False | Grounds or a sufficiently strong convention exist to conclude the proposition does not hold | Explicit non-suspension confirmation, or a complete data source lacks any suspension fact |
| Unknown | Insufficient information to conclude true or false | Unsynchronized, missing record, stale data, or unverified |

A simple rule database often stores only positive facts, for example:

~~~prolog
registered(alice).
registered(binh).
suspended(binh).
~~~

We have evidence that Binh is registered and suspended. There is no suspended(alice) fact. However, looking solely at these three lines of data cannot tell us whether Alice is definitely not suspended or whether Alice's suspension info has simply not been entered.

If the data source is committed to be complete for all registration records at a given point in time, CWA may be chosen to treat absence as false. If data comes from multiple systems without guaranteed synchronization, keep the state unknown.

The key point is that **lack of evidence for a proposition is not automatically evidence for its negation**. A system should transition from unknown to false only when semantics or the data contract allows it.

## 2. Explicit negation vs. default negation

In classical logic, the negation of a proposition is a distinct proposition. For example:

- suspended(alice): Alice is suspended.
- not suspended(alice): Alice is not suspended.

If the system supports explicit negation, these two pieces of information can be stored separately. When neither is present, the state can remain unknown.

In logic programming, another commonly used negation is **negation as failure (NAF)**. A negated goal is considered successful if the system fails to prove the corresponding positive goal after searching according to the engine's rules.

In Prolog, the common operator is \+:

~~~prolog
registered(alice).
registered(binh).
suspended(binh).

eligible(X) :-
    registered(X),
    \+ suspended(X).
~~~

When queried:

~~~prolog
?- eligible(X).
~~~

The system finds registered people, then checks that suspended(X) cannot be proved. Because registered(X) is evaluated first and binds X to alice and binh in turn, negation is checked on each identified person. With the current dataset, Alice is considered eligible while Binh is excluded.

### NAF is not explicit negation

The \+ operator in Prolog means the positive goal cannot be proved given the running program and data. It does not create a new fact stating that Alice has been confirmed not suspended.

This distinction matters:

- **Explicit negation:** the system has information confirming the negative proposition.
- **NAF:** proving the positive proposition fails under the engine's search procedure.
- **CWA:** a semantic policy allowing absence of a fact to be interpreted as false within a defined scope.

NAF is often used alongside CWA in finite logic databases, but the two concepts are not identical. NAF describes an inference mechanism; CWA describes an assumption about knowledge completeness.

## 3. Closed World Assumption (CWA)

Under CWA, if a proposition is absent from the database and the database is considered complete for that proposition, the system can conclude the proposition is false.

Intuitively:

~~~text
If data is complete for scope P:
    P(x) is in data     -> P(x) is true
    P(x) is not in data -> P(x) is false
~~~

For example, a permission management system has a complete table of granted permissions. If there is no row for a user's REPORT_EXPORT permission, the policy can consider that permission ungranted.

~~~sql
SELECT u.user_id
FROM app_user u
WHERE NOT EXISTS (
    SELECT 1
    FROM user_permission p
    WHERE p.user_id = u.user_id
      AND p.permission_code = 'REPORT_EXPORT'
);
~~~

The query expresses "no matching permission grant record exists". If the user_permission table is authoritative and complete for the user scope, the result can be used to conclude the permission has not been granted.

### CWA must be scoped

Do not apply CWA globally across an entire system by default. Define:

- **Which predicates are complete?** For instance, granted permissions may be complete, whereas ongoing incidents may be incomplete.
- **Complete for which entities?** It may be complete only for verified customers, not all potential users.
- **Complete up to what point in time?** Data may be complete through end-of-day yesterday while missing today's events.
- **Who certifies completeness?** Know which source system or pipeline guarantees no data is missing.

A table may be complete for a finished batch yet incomplete for an in-progress batch. Therefore, a missing row can be interpreted as false only when batch completion status and scope are known.

## 4. Open World Assumption (OWA)

Under OWA, if the knowledge base does not contain proposition P(x), we do not infer not P(x). The proposition may be true or false in reality; the system simply lacks sufficient information to decide.

For example, a business directory system stores only companies submitted by partners. If company X is not found in the directory, we cannot conclude company X does not exist. It may not have been supplied by a partner or synced yet.

OWA fits:

- Knowledge graphs and knowledge bases consolidated from multiple sources.
- Linked data where each source describes only part of the world.
- Records currently being updated or verified.
- Distributed systems with synchronization lag.
- Workflows that must distinguish "insufficient info" from "confirmed negative".

### A decision example

Suppose a business rule states: "approve an application only if the applicant is not on the blocked list".

If the blocked list is fully synced with a completion marker, CWA can apply to that list. If the list has not finished syncing, not finding the applicant on the list is insufficient to approve.

A clear state model might be:

| Check status | Meaning | Action |
|---|---|---|
| BLOCKED | Evidence exists that the applicant is on the blocked list | Reject or escalate per policy |
| CLEAR | Authoritative data source is complete and has no block record | May proceed with review |
| UNKNOWN | No reliable result yet or source incomplete | Wait for data or require verification |

A three-state model avoids treating a query returning zero rows as a safe conclusion when source data may be incomplete.

## 5. Negation as failure in Prolog: ordering and safe variables

NAF is an operational mechanism. In Prolog, a negated goal is generally evaluated by trying to prove the inner goal. If the proof fails, NAF succeeds.

Returning to the example:

~~~prolog
eligible(X) :-
    registered(X),
    \+ suspended(X).
~~~

Goal ordering has practical significance. registered(X) generates X values first; then \+ suspended(X) checks each concrete value.

A rule like the following may not behave as the author expects:

~~~prolog
eligible(X) :-
    \+ suspended(X).
~~~

Here X is unbound when negation runs. The system may try the goal suspended(X) with a free variable. If any suspended person is found, the negated goal fails; if none is found, it may succeed without generating any list of eligible people.

Calling NAF on a goal with unbound variables is often termed **floundering** in logic programming discussions. Some systems warn on or restrict this case; exact behavior depends on the engine.

The practical rule is to **bind the variable's domain before negating**:

~~~prolog
eligible(X) :-
    registered(X),
    \+ suspended(X).
~~~

At the same time, ensure the registered(X) domain is finite or paired with a suitable search strategy. Swapping goal order can change runtime behavior even if the reader thinks of the two conditions as an unordered AND.

## 6. Negation in SQL and NULL values

SQL has its own handling for unknown data via NULL and three-valued logic. A logical expression can evaluate to:

- TRUE: true.
- FALSE: false.
- UNKNOWN: undetermined, typically resulting from comparisons involving NULL.

For example:

~~~sql
SELECT *
FROM customer
WHERE email = NULL;
~~~

The condition above does not check for empty email as intended. Equality comparison with NULL yields UNKNOWN. Use:

~~~sql
SELECT *
FROM customer
WHERE email IS NULL;
~~~

### NOT does not turn UNKNOWN into TRUE

In three-valued logic:

| Expression | Result |
|---|---|
| NOT TRUE | FALSE |
| NOT FALSE | TRUE |
| NOT UNKNOWN | UNKNOWN |

A WHERE clause keeps only rows whose expression evaluates to TRUE; FALSE and UNKNOWN rows are both filtered out.

For example:

~~~sql
SELECT customer_id
FROM customer
WHERE status <> 'SUSPENDED';
~~~

Customers with a NULL status do not appear in the result, because NULL <> 'SUSPENDED' evaluates to UNKNOWN rather than TRUE. If the business wants rows lacking a status as well, state it explicitly:

~~~sql
SELECT customer_id
FROM customer
WHERE status <> 'SUSPENDED'
   OR status IS NULL;
~~~

This does not mean NULL should always be considered valid. Define the business meaning of unknown data and express conditions accordingly.

### NOT EXISTS and NOT IN

When finding records lacking a corresponding relation, NOT EXISTS usually expresses intent clearly:

~~~sql
SELECT c.candidate_id
FROM candidate c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_candidate b
    WHERE b.candidate_id = c.candidate_id
);
~~~

The query selects candidates with no matching row in blocked_candidate. It cleanly expresses an anti-join and avoids a common pitfall of NOT IN.

Consider the query:

~~~sql
SELECT c.candidate_id
FROM candidate c
WHERE c.candidate_id NOT IN (
    SELECT b.candidate_id
    FROM blocked_candidate b
);
~~~

If the subquery result set contains NULL, comparisons with non-matching values can evaluate to UNKNOWN. Then the NOT IN query may return zero rows contrary to the author's intent. If using NOT IN, ensure the subquery column contains no NULLs or filter NULLs intentionally.

NOT EXISTS still needs examination with respect to key semantics. If c.candidate_id can be NULL, the equality condition in the subquery finds no matching row and NOT EXISTS can return TRUE for that candidate. If business logic requires the key to be present, add c.candidate_id IS NOT NULL or enforce a NOT NULL constraint in the schema.

### LEFT JOIN ... IS NULL

Another way to write an anti-join:

~~~sql
SELECT c.candidate_id
FROM candidate c
LEFT JOIN blocked_candidate b
    ON b.candidate_id = c.candidate_id
WHERE b.candidate_id IS NULL;
~~~

The IS NULL check must inspect a right-side column guaranteed non-NULL for matched records, typically the primary key. Choosing a nullable column by mistake can confuse matched records with unmatched ones.

## 7. Unknown differs from not applicable and not yet received

In real systems, a blank field can carry multiple meanings:

- Unknown: not enough information yet to determine.
- Not applicable: the attribute has no meaning for this entity type.
- Not yet provided: the source has not sent the data.
- Pending verification: data received but not yet confirmed.
- Does not exist: authoritative source thoroughly checked and confirmed absent.

SQL NULL usually does not distinguish all these meanings. If they affect rules, model them with explicit statuses or metadata.

For example, instead of only a nullable verification_date column, the system can also store verification_status:

~~~text
verification_status:
    PENDING
    VERIFIED
    NOT_APPLICABLE
    REJECTED
~~~

A verification date is meaningful only when the status matches. A rule can require:

~~~text
approve(application) if:
    verification_status = VERIFIED
    and all other conditions are satisfied
~~~

Thus, the system does not have to guess whether "no verification date" means verified or never checked.

## 8. CWA in distributed data and time-varying data

Completeness assumptions often depend on time. For example, a service receives transaction lists from an external source in batches. While a batch is incomplete, a transaction not yet visible may still be in transit. Applying CWA immediately could falsely conclude the transaction does not exist.

A safer workflow needs completeness metadata:

- Batch ID or watermark indicating how far data has been processed.
- Source status: RUNNING, COMPLETE, FAILED.
- Last sync timestamp.
- Confirmed data scope, such as tenant, business date, or partition.
- Mechanism to detect late-arriving records and update earlier conclusions.

For example, conclude "no transactions on this day" only once the source marks that day's batch COMPLETE and the watermark has passed the end of the business day. Before then, the result should be PENDING/UNKNOWN.

This is critical when combining declarative logic with event processing: absence in the current snapshot does not imply permanent absence. A late event can invalidate an earlier conclusion, so rules for revising results or replaying inference are necessary.

## 9. Recursive negation and cyclic rules

Simple rule systems are easier to understand when negation only references relations computed in lower strata. When a negated rule feeds back into the very result being inferred, the system can run into negation cycles.

Example of two mutually dependent rules:

~~~prolog
p :- \+ q.
q :- \+ p.
~~~

If p is true, q cannot be proved; if q is true, p cannot be proved. The program may have multiple stable models or lack a simple two-valued conclusion depending on engine semantics. Under well-founded semantics, propositions in such cycles may evaluate to undefined.

A common design is **stratified negation**: partition relations into strata so that a rule only negates relations from strictly lower strata. This lets the system finish computing base relations before applying negation in upper strata.

For example:

~~~prolog
registered(alice).
registered(binh).
suspended(binh).

eligible(X) :-
    registered(X),
    \+ suspended(X).

can_receive_offer(X) :-
    eligible(X),
    verified_contact(X).
~~~

Here eligible depends on registered and suspended; can_receive_offer depends on eligible and verified_contact. Without backward rules from suspended or registered negating eligible, the dependency structure is straightforward to stratify and explain.

Not all rule engines share the same semantics for recursive negation. Read the engine documentation regarding stable models, well-founded semantics, or stratification constraints before relying on outputs.

## 10. Choosing CWA or OWA by data contract

| Scenario | Suitable assumption | Reason |
|---|---|---|
| Access-control table is authoritative and fully synced | CWA within table and snapshot scope | No grant row means permission not granted |
| Multi-partner consolidated catalog with possibly missing data | OWA | Not finding an entry does not prove the entity does not exist |
| Ingestion batch currently running | OWA or pending state | Data is incomplete |
| Blocklist with periodic completion markers | CWA within confirmed period and scope | Absence can be interpreted per policy |
| Record under verification | Explicit unknown | Cannot yet conclude pass or fail |
| Relations in an open knowledge graph | Usually OWA | Each source describes only part of the world |

An entire system does not have to adopt a single assumption. One service may apply CWA to its internal authorization table, OWA to external company data, and a pending state to unsynchronized data.

### Questions before using negation

1. Which data source is authoritative?
2. Is the data complete for the predicate, entities, and time window under consideration?
3. Is there a signal or metadata confirming the source is complete?
4. When a fact is not found, should the business conclude false or unknown?
5. If late data arrives, must earlier conclusions be recomputed?
6. Is negation explicit negation, NAF, or an anti-existence check in SQL?
7. Are variables in negated goals safely bound?
8. Are there dependency cycles through negation?

## 11. Testing negation and unknown data

Testing only the "record exists" case is insufficient. Create test data for every state:

| Case | Input data | Expected result to verify |
|---|---|---|
| Positive evidence exists | suspended fact present | Rule must not treat entity as eligible |
| No evidence, complete source | No suspended fact and source is COMPLETE | CWA may allow concluding clear |
| No evidence, incomplete source | No suspended fact while batch still RUNNING | Result must be unknown/pending if business requires |
| Explicit negation | Explicit not suspended confirmation | Distinguish from merely lacking a positive fact |
| Late-arriving data | Earlier clear conclusion, then suspended fact arrives | Rule updates or retracts conclusion properly |
| SQL NULL values | Column in condition contains NULL | Verify UNKNOWN, NOT IN, and NOT EXISTS |
| Free variable in NAF | Negation called before binding variable | Detect floundering or unintended behavior |
| Negation cycle | Mutually negating rules | Output matches engine semantics |

Test both outcomes and reasoning. Logs or provenance can show which facts a decision rested on, which sources were complete, and which CWA scope applied. This explains why an entity was deemed clear rather than showing only a final result.

## 12. Misconceptions to avoid

- **Not found means non-existent.** True only when the source and scope are considered complete under CWA.
- **NAF is classical logical negation.** NAF only states that the engine failed to prove the positive goal under its inference procedure.
- **NULL means false.** In SQL, NULL typically turns comparisons into UNKNOWN.
- **NOT IN and NOT EXISTS are always equivalent.** NULLs in the subquery result can cause NOT IN to behave differently.
- **CWA must apply system-wide.** Assumptions can and usually should be scoped by predicate, source, entity scope, and time.
- **Missing data is purely a technical issue.** When business decisions depend on absence, data completeness is part of the policy.
- **Prolog goal order does not matter.** NAF on unbound variables can change results or cause floundering.
- **A negative conclusion is permanent.** In distributed systems, late-arriving data may invalidate prior conclusions.

## Conclusion

Negation in declarative systems depends on how data absence is interpreted. CWA treats what is absent from a complete source as false; OWA keeps it unknown until evidence arrives. Negation as failure is a common inference mechanism in logic programming, while SQL expresses part of unknownness through NULL and three-valued logic. Define completeness scopes, distinguish false from unknown, bind variables before negating, and test late-arriving data. Only then do negative rules reflect the true business contract instead of turning missing data into wrong decisions.
