# Propositions, truth values, and non-propositional statements

Propositional logic is the foundation for expressing conditions, checking truth or falsity, and reasoning about program behavior. Before combining statements with logical connectives, it is necessary to determine which statements are actually **propositions**, which truth value a proposition takes, and which sentences fall outside the scope of propositions.

In computer science, a condition such as “the user is logged in”, an assertion such as “every element in the array is non-negative”, or a property such as “the program terminates on the given input” can all be analyzed with propositional thinking. Conversely, questions, execution commands, expressions that still depend on unassigned variables, or vague statements are not necessarily propositions.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. After the lesson, learners can:

- Define a proposition and explain the two truth values in classical logic.
- Distinguish true propositions, false propositions, and statements whose context has not yet been specified.
- Identify questions, commands, expressions containing free variables, and vague statements that are not propositions.
- Distinguish between a proposition having a truth value and humans already knowing or having proved that value.
- Classify statements commonly encountered in specifications, testing, and computer programs.

## 1. What is a proposition?

A **proposition** is a statement with definite content to which exactly one of two truth values can be assigned: **true** or **false** according to classical logic.

A sentence is usually considered a proposition when it satisfies the following conditions:

1. That sentence makes an assertion that can be evaluated as true or false.
2. The content and context are clear enough to determine which object, time, and conditions are being referred to.
3. Under the classical interpretation, that sentence takes a single truth value: true or false.

Examples:

- “2 is an even number.” is a true proposition.
- “9 is a prime number.” is a false proposition.
- “Every integer is greater than 0.” is a false proposition, because there exist the integer 0 and negative integers.

An important point is that **a proposition does not have to be true**. A false statement is still a proposition, provided that it can be evaluated as false. If we only accepted true sentences, we would not be able to use logic to detect contradictions, refute hypotheses, or prove that an assertion is false.

A proposition also does not have to be a sentence in natural language. Mathematical notation such as \(2+3=5\), \(n\in\mathbb{N}\) when \(n\) has already been determined, or a clearly interpreted logical expression can all express propositions.

## 2. Truth values

In classical propositional logic, every proposition has one of two values:

| Symbol | Name | Meaning |
|---|---|---|
| \(T\) or \(1\) | True | The statement matches the fact or the model under consideration |
| \(F\) or \(0\) | False | The statement does not match the fact or the model under consideration |

For example, consider two propositions:

- \(p\): “5 is greater than 3.”
- \(q\): “5 is an even number.”

Then:

\[
p=T,\qquad q=F.
\]

We can name a proposition with letters such as \(p\), \(q\), \(r\). Symbolic names make reasoning more concise without needing to repeat wording. When using symbols, it is necessary to clearly specify which statement each letter represents.

### 2.1. Truth values do not depend on perception

A statement does not become true merely because many people believe it, nor does it become false merely because no one has checked it yet. Truth value depends on the content of the statement and the interpretation, not on the speaker's level of confidence.

For instance:

- “A week has 7 days” is a true proposition under the standard calendar convention.
- “A week has 8 days” is a false proposition under the same convention.

If a learner does not yet know whether a statement is true or false, that only reflects a current limitation in knowledge. It does not automatically create a third truth value in classical logic.

### 2.2. Unknown value does not mean no value

Three states must be distinguished:

- **Determined true:** there is evidence or reasoning confirming that the proposition is true.
- **Determined false:** there is evidence or reasoning refuting the proposition.
- **Unknown:** there is currently not enough information or no way has yet been found to determine the value.

“Unknown” is an epistemic state of the observer. In classical logic, a proposition whose content has been specified is still either true or false, even though the observer does not yet know which value it has.

For example, the sentence “Program P terminates when run with input I” can be a proposition if the program, input, and execution model have already been specified. The fact that we have not run the program yet or have not proved that it terminates does not turn this sentence into a question or a command. It remains an assertion that has a truth value in the chosen execution model.

## 3. Simple propositions and symbolizing statements

A simple proposition expresses an assertion that we are treating as a single unit in logical analysis. We can assign symbols for convenience of reference.

For example, in an authentication system:

- \(p\): “The login credentials are valid.”
- \(q\): “The account is not locked.”
- \(r\): “The user is granted access permission.”

Each symbol represents a specific statement. In a defined situation and point in time, each statement receives the value true or false.

Symbolization helps separate the content of a statement from its natural-language phrasing. After obtaining the component propositions, propositional logic can combine them using connectives such as negation, conjunction, disjunction, and implication. These connectives will be studied in subsequent lessons.

One should avoid confusing a propositional symbol with a program variable name. The letter \(p\) in a logic problem represents the content of a statement; a Boolean variable in a program can store the true or false value of that condition at a specific execution state. The two concepts are related but not completely identical: a proposition is the expressed content, whereas a program variable is a storage location for a value.

## 4. Statements that are not propositions

Not every sentence has a truth value. Some sentences assert nothing, some sentences lack information to determine their content, and some expressions depend on variables that have not been assigned values.

### 4.1. Questions

Questions are used to request information; they do not assert content that is true or false.

Examples:

- “Is the server running?”
- “Have you run the tests yet?”
- “What is the complexity of this algorithm?”

The sentences above are not propositions. They can be converted into propositions by providing an answer or rewriting them as assertions:

- “The server is running at 10:00 UTC.”
- “The test suite ran successfully.”
- “The algorithm has \(O(n\log n)\) running time in the model under consideration.”

The new assertive sentences can be evaluated as true or false when the context is sufficiently clear.

### 4.2. Commands and requests

Commands ask someone to perform an action; they do not describe a state of affairs to be evaluated as true or false.

Examples:

- “Restart the server.”
- “Enter a positive integer.”
- “Check the return value.”

These are instructions, not propositions. They can be converted into statements about actions or states:

- “The server has been restarted.”
- “The input value is a positive integer.”
- “The return value has been checked.”

The latter statements can take truth values if the objects and conditions are specified.

### 4.3. Exclamations, wishes, or greetings

Sentences such as “How wonderful!”, “I wish the program ran faster!”, or “Wishing you success!” express emotions, wishes, or greetings. They do not directly assert a fact that can be evaluated as true or false, so they are not propositions in ordinary analysis.

An exclamation can still contain a proposition if it includes a definite assertion inside it. When classifying, one must look at the content being asserted rather than only looking at the exclamation mark or sentence form.

### 4.4. Expressions containing undetermined variables

Consider the statement:

\[
x>10.
\]

If it is not yet known what \(x\) is, this expression does not yet determine a specific proposition. It is a **propositional function** (open statement) or **predicate**, whose value depends on the value assigned to the variable.

When assigning \(x=15\), we obtain:

\[
15>10,
\]

which is a true proposition. When assigning \(x=4\), we obtain:

\[
4>10,
\]

which is a false proposition.

A predicate can become a proposition in two common ways:

- **Assigning a value to the variable:** replacing the variable with a specific value.
- **Using quantifiers:** asserting that the predicate holds for all elements or that there exists at least one element in the domain.

Examples:

\[
\forall x\in\mathbb{R},\;x^2\geq0
\]

is a true proposition, because the square of every real number is non-negative.

\[
\exists x\in\mathbb{Z},\;x^2=2
\]

is a false proposition, because no integer has a square equal to 2.

Quantifiers and predicates will be studied more deeply in predicate logic. Here, what needs to be remembered is that an expression still containing an undetermined free variable is not automatically a proposition.

### 4.5. Vague or context-deficient statements

A sentence may have the form of an assertion yet fail to express content clear enough to evaluate.

Examples:

- “This system is very fast.”
- “The data was recently updated.”
- “The server is running.”
- “This algorithm is better.”

These sentences lack one or more elements: fast according to which criterion, how recent a time interval, which server and at what time, better in accuracy or in running time.

We can clarify them by specifying criteria and scope:

- “The API returns a response in at most 200 ms at the 95th percentile on test load T.”
- “Data table D was updated after 08:00 UTC on 2026-12-05.”
- “Server S has a health-check status of healthy at 10:00 UTC.”
- “Algorithm A performs at most \(3n^2+2n\) comparisons on input of size \(n\).”

When the content and conditions are specified, these sentences can be evaluated as true or false.

Not every context-dependent sentence is permanently a non-proposition. “Today it is raining” can express a proposition in a conversation when the speaker and location are already clear. When removing the sentence from its context, we may no longer know which day and place it refers to. Therefore, it is necessary to examine the context of use before drawing a conclusion.

### 4.6. Self-contradictory or paradoxical statements

Some sentences have an assertive form but create problems when they are self-referential, for example:

“This statement is false.”

If we assume that sentence is true, then its content requires it to be false; if we assume it is false, then its content makes it true. This is a form of the liar paradox.

Classical propositional logic assumes that every proposition has a definite truth value. A self-referential sentence like the one above is not treated as an ordinary proposition to which one of the two values can be consistently assigned. When encountering this kind of sentence, one must examine how the language and interpretation rules are constructed, rather than arbitrarily assigning true or false.

## 5. Classification table of examples

The following table summarizes commonly encountered forms of statements:

| Statement | Is it a proposition? | Explanation |
|---|---|---|
| “12 is divisible by 3.” | Yes | Definite assertion, true |
| “15 is an even number.” | Yes | Definite assertion, false |
| “Every prime number greater than 2 is odd.” | Yes | Evaluable assertion, true |
| “Server S returns HTTP 200 at time T.” | Yes | Object and time are specified |
| “Program P terminates on input I.” | Yes | Is an assertion with a truth value, though it may be hard to determine |
| “Please run program P.” | No | Command |
| “Does program P terminate?” | No | Question |
| \(x+1=5\) when \(x\) is unknown | Not yet a specific proposition | Predicate still has a free variable |
| \(\exists x\in\mathbb{Z}:x+1=5\) | Yes | True proposition |
| “This application is very good.” | Not clear enough | Lacks evaluation criteria |
| “Wishing the system deployment success!” | No | Wish / greeting |
| “This statement is false.” | Not an ordinary classical proposition | Creates a self-referential paradox |

A quick check is to ask: “What specific thing is this sentence asserting, and can it be evaluated as true or false under the same interpretation?” If the sentence is a request, a question, or an expression still containing a free variable, then it is not yet a proposition. If the sentence makes an assertion but lacks criteria or context, it needs clarification before classification.

## 6. Propositions in computer science

Propositional logic appears in software specifications, control conditions, testing, program verification, and digital circuit design. Distinguishing propositions from undetermined expressions helps avoid errors when modeling behavior.

### 6.1. Boolean conditions and program state

A conditional expression can be evaluated to true or false when variables and execution state have been determined.

For example, consider the condition:

~~~java
int age = 20;
boolean eligible = age >= 18;
~~~

In the state under consideration, the expression *age >= 18* has the value true because *age* equals 20. If one only writes the expression *age >= 18* without specifying *age*, this is a variable-dependent condition. Once the variable value has been assigned, the expression is evaluated to a concrete Boolean value.

We must distinguish **Boolean expressions** from **mathematical propositions**. In a program, a Boolean expression is a computational construct that produces *true* or *false* upon execution. In logic, a proposition is assertive content that has a truth value. A Boolean expression can implement the evaluation of a proposition in a specific state.

### 6.2. Requirements specification and testing

Suppose an API has the requirement:

“For every valid request in test suite T, the server returns HTTP code 200.”

This is a proposition because the scope of requests and testing conditions have been specified. We can check it by running the test suite and observing the results.

However, the fact that a test suite detects no errors does not automatically prove the proposition is true for all requests in all environments. We must distinguish:

- The proposition stated in the specification.
- Empirical evidence from test runs.
- Formal proof, if available, showing that the property is guaranteed under the chosen model and assumptions.

Logic helps express properties clearly, while testing and proof provide different ways to evaluate those properties.

### 6.3. Program correctness and termination

The following sentences can be propositions when the program and input domain are specified:

- “The sorting function returns a permutation of the input.”
- “The resulting array is sorted in non-decreasing order.”
- “The program terminates for every input in domain D.”
- “If the input is invalid, then the function returns error E.”

Each sentence is an assertion that can be true or false. The difficulty of proving it does not affect whether it is a proposition.

This is an important point in theoretical computer science: a property can have a definite truth value even though there is no general algorithm to decide that property for every program and input. “Not knowing how to decide” differs from “not being a proposition”.

### 6.4. The UNKNOWN value in data systems

Classical propositional logic uses two values, true and false. However, some practical systems have unknown or missing data states. For instance, in SQL, comparisons with *NULL* often produce the result *UNKNOWN* under SQL's three-valued logic.

Example:

~~~sql
SELECT *
FROM users
WHERE age > 18;
~~~

If *age* is *NULL*, the condition *age > 18* is evaluated neither to *TRUE* nor to *FALSE*, but to *UNKNOWN* according to SQL rules. That row is not selected because the *WHERE* clause only keeps rows whose condition is *TRUE*.

This does not mean classical logic naturally has three values. SQL chooses an extended evaluation system to handle missing data. When analyzing a software system, one must know whether two-valued logic or a specific multi-valued rule is being used. One should not equate *UNKNOWN* due to missing information with the value false.

## 7. Process for identifying a proposition

When reading a sentence in a mathematical problem or technical document, the following process can be used:

1. **Determine the sentence type:** is the sentence asserting, asking, commanding, expressing emotion, or expressing a wish?
2. **Find the assertive content:** if it is an assertive sentence, clearly state the fact or relation the sentence intends to express.
3. **Check variables:** are there any variables not yet assigned values or not yet bound by quantifiers?
4. **Check context:** are the objects, time, scope, and evaluation terms clear?
5. **Determine evaluability:** under a consistent interpretation, can the sentence be assigned true or false?
6. **Record assumptions:** if the sentence depends on a model, data, or convention, explicitly state those conditions.

For example, the sentence “The service works well” is not clear enough. We can revise it to “Out of 10,000 requests in test load T, at least 99.9% of requests complete within 300 ms”. After specifying the load, measurement method, and execution conditions, the revised sentence becomes a proposition that can be evaluated using data.

This process is especially useful when translating natural-language requirements into program conditions or properties to test. A clear specification helps developers, testers, and reviewers understand the exact same content.

## 8. Common misconceptions

**Thinking that only true propositions are propositions.** A false proposition is still a proposition. Truth value is the result of evaluation, not a condition for a statement to be called a proposition.

**Thinking that unknown implies no truth value.** In classical logic, unknown is an epistemic state. An assertion can still be either true or false even if we do not yet know the outcome.

**Equating assertive sentences with propositions.** A sentence in assertive form that is vague, lacks context, or is self-contradictory may fail to express a definite classical proposition.

**Treating expressions with free variables as propositions.** The expression \(x>0\) depends on the value of \(x\). One must assign a value or use quantifiers to form a proposition.

**Equating questions with assertive sentences.** “Is the server running?” is a question; “The server is running at time T” is an evaluable assertion.

**Thinking that what cannot be checked is not a proposition.** A statement may be very hard to check or have no general decision algorithm, yet still be a proposition if its content and interpretation are definite.

**Equating UNKNOWN in SQL with FALSE.** SQL has three-valued rules to handle *NULL*. The *UNKNOWN* state must be handled according to the semantics of the database management system.

## 9. Self-check exercises

For each statement below, determine whether it is a proposition according to classical logic. If it is a proposition, determine its truth value when sufficient information is available. If it is not yet a proposition, state the reason.

**Exercise 1.** “17 is a prime number.”

**Exercise 2.** “21 is a prime number.”

**Exercise 3.** “Please enter an integer.”

**Exercise 4.** “\(n\) is an even number” when the value of \(n\) is unknown.

**Exercise 5.** “Every integer divisible by 2 is an even number.”

**Exercise 6.** “API A returns HTTP code 200 for request R at time T in environment E.”

**Exercise 7.** “This application is very user-friendly.”

**Exercise 8.** “Program P terminates on input I under execution model M”, in the case where no one has currently determined whether the program terminates or not.

**Suggested answers:**

1. It is a true proposition.
2. It is a false proposition.
3. Not a proposition because it is a command.
4. Not yet a specific proposition because the variable \(n\) has not been specified and there is no quantifier.
5. It is a true proposition by the definition of an even number.
6. It is a proposition if the objects and conditions have been specified; whether its value is true or false depends on the actual outcome.
7. Not clear enough to evaluate because “user-friendly” has no specific criterion.
8. It is a proposition. Not knowing or not having proved termination does not strip the statement of its truth value.

**Exercise 9 — Self-conversion.** Rewrite the following three sentences into testable propositions:

- “The server responds quickly.”
- “New data has been imported.”
- “The sorting algorithm works accurately.”

*Hint:* add objects, measurement criteria, time, input set, and execution conditions. For example, “responds quickly” can be replaced by a specific time threshold under a defined load.

## 10. Learning conclusion

A proposition is the basic unit of propositional logic: a definite statement that can take the value true or false. A false proposition is still a proposition; the fact that humans do not yet know its value also does not cause a statement to lose its truth value in classical logic.

Questions, commands, wishes, expressions still containing free variables, and vague statements are not definite propositions under ordinary analysis. When encountering them, one needs to convert them into clear assertions, specify variables, and add context before reasoning.

In computer science, the skill of identifying propositions helps write accurate specifications, construct Boolean conditions, design tests, and state properties to be proved. Only when each assertion has a clear scope and meaning do the logical reasoning operations in subsequent lessons have a solid foundation.
