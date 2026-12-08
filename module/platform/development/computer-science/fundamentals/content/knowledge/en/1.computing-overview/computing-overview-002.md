# Distinguishing Computer Science, Programming, Information Technology, and Software Engineering

An ordering app may show only a **Buy** button, yet for that button to work correctly, quickly, securely, and continuously, many different kinds of problems must be solved. Some people study how to search and process data efficiently; some write the programs that execute the steps; some design, test, and maintain the software product; and some manage servers, networks, accounts, and recovery when the system encounters failures.

The four concepts—**computer science**, **programming**, **information technology (IT)**, and **software engineering**—describe related but non-identical perspectives. Understanding their boundaries and overlaps helps you learn the right foundational knowledge, choose problem-solving approaches, and collaborate effectively.

## 1. Concept Map

| Concept | Nature | Typical Questions | Common Outputs |
| --- | --- | --- | --- |
| **Computer Science (CS)** | Discipline studying computation, information, algorithms, and computing systems | Is the problem solvable? How to solve it correctly and efficiently? | Models, algorithms, data structures, proofs, experimental results, system mechanisms |
| **Programming** | Activity of expressing a solution in code for a computer to execute | What instructions make the program process inputs and yield the desired output? | Source code, programs, scripts, functions, bug fixes |
| **Information Technology (IT)** | Field applying, deploying, integrating, administering, and operating information systems | How can users and organizations use systems stably, securely, and with support? | Infrastructure, services, configurations, access permissions, backups, monitoring, operational procedures |
| **Software Engineering (SE)** | Discipline applying engineering principles to create and maintain quality software | How to build a product that meets requirements and can be tested, operated, scaled, and maintained? | Designs, source code, tests, architecture, release pipelines, documentation, and maintained products |

You can visualize it as:

~~~text
             COMPUTER SCIENCE
       Models, logic, data, algorithms
                       |
          Basis for choosing solutions
                       v
   PROGRAMMING <----> SOFTWARE ENGINEERING
   Implement          Design, verify,
   in code            integrate, release,
                      maintain over the long term
                       |
                       v
              OPERATED SOFTWARE
                       ^
                       |
            INFORMATION TECHNOLOGY
         Infrastructure, accounts, network, data,
         support, monitoring, and recovery
~~~

The diagram shows only one way of looking at it. In reality, CS also studies operating systems, networks, databases, and security; SE also includes programming; IT can include software development, automation, and systems design. One engineer may perform work across multiple groups.

**Key distinction:** CS, IT, and SE are commonly called *fields/disciplines*, whereas programming is an *activity/skill* that appears in all three. They should not be forced into four separate professions with rigid walls.

## 2. Computer Science: Understanding the Nature of Computation

CS studies how to represent, transform, store, and transmit information through precisely describable procedures. Its core questions do not depend on any single programming language:

- **Problem:** What are the inputs, what output is needed, and what assumptions and constraints must hold?
- **Correctness:** Why does an algorithm always produce valid results for defined cases?
- **Efficiency:** As data volume grows, how do processing time and memory change?
- **Limits:** Are there problems that cannot be solved by any general algorithm, or for which no efficient solution is known?
- **Execution mechanisms:** How are instructions and data encoded, stored in memory, run on processors, and exchanged over networks?

### 2.1. Six Foundational Knowledge Areas

**Computational thinking** helps decompose large problems into smaller parts, recognize patterns, abstract away unnecessary details, and describe solution steps. For example, to search for books in a digital library, we specify search keys, matching rules, sorting, and handling of empty results before starting to write code.

**Information representation** answers how a computer stores content. A bit has value 0 or 1; a byte is a group of 8 bits; integers, floating-point numbers, Unicode text, images, and audio are represented using different conventions. Representation choices directly affect correctness: currency should be stored in the smallest integer unit (e.g., whole đồng or cents, depending on the currency and problem), avoiding arbitrary binary floating-point addition and subtraction when accounting precision is required.

**Logic and correctness** use propositions, conditions, invariants, and deduction. For example, an order is confirmed only when payment is valid and stock is available; checks must happen at the right moment to avoid conflicts among concurrent requests.

**Algorithms** are finite procedures with well-defined steps that solve a class of problems. The same requirement—searching, sorting, or scheduling work—can have multiple algorithms with different characteristics.

**Data structures** organize information for needed operations: arrays/lists support sequential traversal; sets support membership tests; hash tables support key mapping; trees and graphs model relationships; queues support ordered processing.

**Complexity** analyzes how cost grows with input size, commonly using Big-O notation. This is a way to compare growth trends at large data scales, not an exact runtime measurement in seconds.

### 2.2. Example: Finding a Student ID

Suppose a system repeatedly needs to check whether a student ID appears in a registered list.

~~~python
registered_ids = ["SV001", "SV002", "SV003", "SV004"]
target_id = "SV003"

# List scan: O(n) worst-case lookup cost.
found_in_list = target_id in registered_ids

# Build a set: O(n) average construction cost.
registered_set = set(registered_ids)

# Membership check: O(1) average with a hash table.
found_in_set = target_id in registered_set

assert found_in_list == found_in_set
~~~

If checking **only once** on a very small dataset, building a set beforehand may cost more work. If checking **many times** against the same ID set, a set structure is generally advantageous, at the trade-off of extra memory. Actual performance still depends on data size, hashing behavior, structure creation overhead, and the runtime environment.

This is CS thinking: formulating a cost model, weighing the data, and justifying the choice. A programmer implements that choice in code; software engineering adds testing, monitoring, and ensures the entire product handles failure cases; IT ensures the runtime environment meets resource and usage needs.

### 2.3. CS Is Broader Than Algorithms

CS also studies computer architecture, compilers, operating systems, computer networks, databases, information security, human–computer interaction, artificial intelligence, and many other topics. Therefore, the notion that "studying CS is just studying math and algorithms" is incomplete. Theoretical analysis, prototyping, experimentation, and systems research all have a place in the discipline.

## 3. Programming: Turning Solutions into Runnable Instructions

Programming is the process of writing, reading, checking, running, and fixing source code in languages such as Python, Java, JavaScript, C, or SQL. A program typically combines **input data**, **processing rules**, **state**, and **output**, while handling scenarios outside the happy path.

For example, requirement: "Calculate the total price of a shopping cart and reject negative prices." One Python implementation:

~~~python
def total_amount_vnd(prices_vnd: list[int]) -> int:
    """Calculate total price in integer dong."""
    if any(price < 0 for price in prices_vnd):
        raise ValueError("Price must not be negative")
    return sum(prices_vnd)


assert total_amount_vnd([12000, 8000, 5000]) == 25000
assert total_amount_vnd([]) == 0
~~~

The snippet above completes a small task. However, from there to a real retail service many questions remain: is user input valid, can two concurrent requests miscalculate, how are errors reported, who is authorized to change prices, and is the code tested and safely deployed?

Thus, **knowing how to write a function that works on examples does not automatically mean you have built a reliable software system**. Programming is a central skill in many roles, but it does not cover all research, design, administration, or operations activities.

Programming also does not mean "just typing code." Good programmers often clarify requirements, read existing code, decompose problems, debug, analyze data, and verify behavior. A language is a tool; reasoning ability and system understanding help transfer across tools.

## 4. Information Technology: Making Systems Serve People and Organizations

IT focuses on putting information technologies into practical use and keeping services running. Depending on the organization, IT's scope can be very broad: managing workstations, accounts, internal networks, servers, storage systems, cloud services, enterprise software, databases, user support, risk management, and security.

Typical activities include:

1. **Deployment and configuration:** Provisioning servers, operating systems, networks, accounts, access permissions, certificates, and required services.
2. **Operations and monitoring:** Tracking availability, latency, capacity, error alerts, server load, and abnormal indicators.
3. **Security and governance:** Managing identities, least-privilege access, applying patches, auditing configurations, and protecting information.
4. **Backup and recovery:** Designing data backups, testing recoverability, and establishing incident response plans.
5. **Support and service improvement:** Helping users resolve issues, handling change requests, and reducing recurring errors via automation.

For example, when an employee cannot access an internal app, an IT specialist might check whether the account is locked, DNS resolves properly, network routes work, certificates have expired, services have sufficient resources, and what errors appear in logs. If a business-logic bug in code is discovered, they coordinate with the development team to fix it.

IT typically measures success by **service usability**, **security**, **recovery time**, **operating cost**, and **support quality**, rather than counting lines of code written. Two useful terms:

- **RTO (Recovery Time Objective):** Target time to restore service after an incident.
- **RPO (Recovery Point Objective):** Target maximum acceptable data loss, measured as the time window of data at risk of not being recovered.

For example, if a store requires an RPO of 5 minutes, a daily scheduled backup strategy is usually insufficient; appropriate backup, logging, or data replication mechanisms must be considered alongside **actual recovery testing**.

Note: IT **is not just fixing computers or installing software**. Several IT roles specialize deeply in network infrastructure, platform administration, security, data, architecture, and automation. Titles such as system administrator, network engineer, cloud engineer, IT operations, and IT support reflect different areas of work.

## 5. Software Engineering: Building Products That Operate and Can Be Maintained

Software engineering (SE) applies engineering principles across the **entire software lifecycle**. The goal is not merely correct functionality today, but a system that meets requirements, has appropriate quality, can evolve, and operates in real-world user contexts.

A lifecycle typically involves interconnected activities that iterate multiple times:

| Activity | Questions to Answer | Artifacts or Outputs |
| --- | --- | --- |
| Requirements discovery | Who uses it, what must it do, what failure cases must be handled? | Requirements, acceptance criteria, constraints |
| Design | Where does data flow, how do components communicate, what trade-offs are sound? | Data models, APIs, architectural decisions |
| Implementation | How to write and integrate code according to agreed contracts? | Source code, configuration, reviewed changes |
| Verification | How to catch faulty behavior and prevent regressions? | Unit tests, integration tests, scenario tests |
| Release | How do changes safely reach the production environment? | Releases, CI/CD pipelines, rollback plans |
| Observability and maintenance | When incidents occur or requirements change, how to locate and fix issues? | Logs, metrics, alerts, documentation, patches |

Quality attributes must be balanced according to goals: **functional correctness, security, reliability, performance, maintainability, scalability, usability, and cost**. Not every product needs a complex architecture; engineering rigor should match the scale and consequences of failure.

### 5.1. Example: Preventing Duplicate Orders

A user may click **Buy** twice, an app may automatically retry requests on a flaky network, and two customers may try to buy the last remaining item at the same time. A "decrement inventory" function that works under normal conditions does not solve all of these scenarios.

A software engineering design must establish **invariants** and test cases:

- Inventory must not become negative due to two concurrent transactions.
- A retried purchase request with the same identifier must not accidentally create two orders.
- Order creation and inventory updates must follow consistent rules; failures between steps must be handled.
- Users receive messages reflecting true state; never confirm payment success without evidence.
- Mechanisms exist to detect, trace, and recover when part of the system becomes unresponsive.

Conceptual processing flow:

~~~text
Receive purchase request with a request ID.
Authenticate the user and validate input data.
Within an appropriate data transaction scope:
    Ensure the request ID is not processed twice.
    Decrement inventory only if sufficient quantity remains.
    Create an order record consistent with the inventory decrement.
If the transaction fails: roll back changes and return an appropriate error.
If successful: return a traceable result.
For external payment/services: design separate coordination
and recovery mechanisms, because a single DB transaction does not span them.
~~~

In a real product, unique constraints, transactions, concurrency control, and proper retry handling are needed; they cannot be replaced with an arbitrary "check then update" statement. SE must also decide on deployment, load testing, logging, and incident response procedures.

Programming implements the steps. CS provides state models, algorithms, concurrency, and correctness reasoning. IT coordinates to ensure databases, infrastructure, permissions, and recovery procedures work as designed.

## 6. One User Action Through Four Perspectives

Consider a library management app allowing users to search and borrow books.

### 6.1. How Does Data Flow Through the System?

~~~text
[User enters book title]
            |
            v
[App sends request over network]
            |
            v
[Server receives and checks permissions]
            |
            v
[Program executes query]
            |
            v
[Database returns results]
            |
            v
[App displays book list]
~~~

Beneath this simple diagram lie many layers. Domain names may be resolved via DNS; connections transmit data over network protocols often protected by TLS; the operating system manages processes, memory, and resources; the program enforces business rules; the database uses storage structures and indexes for retrieval; and the system records logs and metrics for operators to monitor.

**Not every box corresponds to one job title.** A software engineer can configure systems, an IT specialist can write scripts, and a CS researcher can build prototypes. The table below describes the primary questions of each perspective in the same example:

| Perspective | Questions When Building Book Search |
| --- | --- |
| CS | How are book titles and keywords represented? Exact or fuzzy search? Which algorithm/index to choose, and how does cost scale with data? |
| Programming | With what code do we read the search string, validate input, invoke the query, transform results, and render output? |
| SE | Does the API have a clear contract? How to test end-to-end from input to output? How to handle errors, permissions, schema changes, and deployment? |
| IT | Are servers, networks, databases, identities, and backups ready? How to detect outages, measure resources, and restore service? |

### 6.2. When Incidents Occur, Reasoning Also Differs

Suppose book search becomes slow during peak hours. A sound collaborative workflow is:

1. **Identify symptoms:** Record latency, request volume, error percentage, and which step is slow; separate network, application, and database issues using observability data.
2. **Analyze causes:** Is the query doing a full table scan? Is an algorithm repeating redundant work? Is the server running out of memory or DB connections? Was a change recently deployed?
3. **Propose solutions with trade-offs:** Adding an index can speed up reads at the cost of storage and update overhead; caching can be faster but risks stale data; adding servers can help capacity but does not fix a bad query.
4. **Verify:** Test with representative data and load, compare before/after, verify correctness, then monitor in production.

CS helps explain algorithmic and data causes; programmers implement specific changes; SE organizes experiments, tests, and deployments; IT provides infrastructure and operational telemetry. Actual task division varies by team structure.

## 7. Distinguishing by Goals and Success Criteria

A piece of code may **run** without being **correct**: it returns wrong results on an empty list. It may pass tests without being **secure**: it accepts actions from unauthorized users. It may be secure without being **operationally resilient**: it goes down whenever a single server fails. It may also run stably yet be **hard to maintain**: every small change breaks another feature.

This is why the four perspectives complement one another:

- **Correct according to the problem model:** Clear specification, reasoned correctness, and algorithmic limits — a core focus of CS.
- **Executable according to instructions:** Code turns inputs into outputs with basic case handling — the focus of programming.
- **Correct at the product level:** Multiple components coordinate, with tests and safe change mechanisms — the focus of SE.
- **Usable under real conditions:** Resources, identity, network, backups, support, and recoverability are maintained — the focus of IT.

These are perspectives for analyzing responsibilities, not a way to grade or rank the value of each field.

## 8. Common Misconceptions

**"Studying computer science means learning a programming language."** A language is a vehicle for experimenting with and implementing ideas. Concepts like logic, data structures, complexity, and operating systems remain valuable even as specific technologies change.

**"Knowing how to program is enough for software engineering."** A multi-user product requires requirements management, interface design, testing, version control, security, observability, and maintenance. Programming is essential but insufficient.

**"IT only does helpdesk or computer repair."** IT also includes systems administration, networking, cloud services, data operations, security, automation, and supporting mission-critical organizational operations.

**"CS is purely theoretical; SE is purely practical."** CS has very practical systems and experimental branches; SE also uses models, quantitative methods, and empirical research. The difference lies in the focus of questions, not an absolute split between theory and application.

**"Every organization divides roles the same way."** Titles such as developer, software engineer, IT engineer, SRE, DevOps engineer, or platform engineer are used differently across organizations. Read actual responsibilities and deliverables rather than inferring an entire specialization from a title.

**"If a system is slow, just buy a bigger server."** The root cause might be an algorithm, query, interface design, configuration, or resource bottleneck. Adding hardware does not always fix the root cause and can increase costs unnecessarily.

## 9. Connecting to the Computer Science Fundamentals Learning Path

To understand how programs operate on operating systems, networks, and databases, build knowledge according to dependency relationships rather than learning isolated technology names:

| Knowledge Area | Learning Question | Application in a Project |
| --- | --- | --- |
| Computational thinking, logic | What states, conditions, and invariants does the problem have? | Specify book borrowing/returning rules |
| Information representation | How are numbers, characters, timestamps, and identifiers stored? | Choose data types, avoid bugs in comparisons or calculations |
| Algorithms and data structures | Which operations are needed most, and how does cost grow? | Book lookup, duplicate detection, waiting queues |
| Programming and testing | How to turn a model into a verifiable program? | Write functions, APIs, edge-case tests |
| Operating systems and machine architecture | How does a program use CPU, memory, files, and processes? | Explain resource errors, concurrency, I/O |
| Computer networks | Where do packets and requests go, and at which step can they fail? | API calls, timeouts, authentication, connection protection |
| Databases | How to store, query, and update data consistently? | Table design, keys, transactions, indexes |
| Software design and operations | How to change a system under control? | Automated tests, releases, logs, monitoring, backups |

In this learning path, **CS provides the foundational models and mechanisms**. Programming lets you test them. Software engineering turns experiments into structured products with a lifecycle. IT builds and maintains the environment serving users.

### 9.1. Integrative Exercise: A Small Book-Borrowing System

Requirements: each book copy has a unique code, one copy can be borrowed by at most one person at a time, and borrow/return history must be stored.

**Step 1 — Modeling (CS).** Identify entities Book, Borrower, and Loan; states available/borrowed; and the invariant "active loans per book copy do not exceed one." Distinguish *book title* from *physical book copy* to avoid treating multiple copies as a single object.

**Step 2 — Choosing data structures (CS).** If looking up copies by code in memory, consider a map from code → book copy. If data is persisted in a DB, analyze primary keys and indexes, without assuming every query is as fast as memory access.

**Step 3 — Implementation (programming).** Write borrow, return, and search functions, validate nonexistent codes, and reject borrowing when no copies remain. Add test cases for repeated operations.

**Step 4 — Product design (SE).** Define APIs, error messages, user permissions, data constraints, concurrent borrowing by two users, integration tests, and schema upgrade paths.

**Step 5 — Operations (IT).** Configure the runtime environment, collect logs, manage DB connection permissions, back up data, and test recovery. Define how to detect when the system cannot serve requests.

From a small project, learners see that questions from all four groups can appear simultaneously; what matters is knowing *which kind of problem* is being solved and what evidence confirms it is resolved.

## 10. Self-Check

**Scenario A:** A system must look up a code among millions of records many times per second. Indexes, data structures, and complexity must be evaluated. Which perspective stands out?

**Scenario B:** A developer writes a function to accept a book code, call an API, and display borrowing status. What activity is this?

**Scenario C:** Two users try to borrow the last book copy at once, corrupting the data. The team needs concurrency rules, transactions, tests, and a patch release plan. Which perspective stands out?

**Scenario D:** Users cannot sign in because permissions or service configurations are broken; the identity system and logs must be checked and service restored. Which perspective stands out?

**Answers and reasons:**

- **A — CS:** Analyzing the problem, algorithms, data structures, and complexity. Implementation still requires programming and empirical measurement.
- **B — Programming:** Writing concrete code to implement behavior. Quality of the overall feature still relates to SE.
- **C — SE:** Ensuring system-level correctness and maintainability; requires CS knowledge of concurrency and may need IT operational support.
- **D — IT:** Managing identity, configuration, and service operations; if the root cause is a code bug, coordinate with the development team.

### Reflection Questions

1. Why might an algorithm with better asymptotic complexity not run faster on every input? Consider initialization cost, memory, and data scale.
2. When a feature works on a personal machine but fails on a production server, which layers could be involved: code, OS, network, database, configuration, and permissions?
3. If an application keeps its service running yet occasionally records wrong balances, is a "high uptime" metric enough to call the product good? What additional criteria on data correctness and transaction verification are needed?

## 11. Conclusion: Learning to Ask the Right Questions

When facing a computing problem, ask in turn: **What are the problem and computational model?** (CS); **How do we express the solution so the machine runs it?** (programming); **How do we build and evolve a reliable product?** (SE); **How do we deploy, protect, and maintain the service for users?** (IT).

The four questions are not mutually exclusive. From a simple lookup to a transactional system, knowledge of computational thinking, information representation, logic, algorithms, data structures, and complexity connects directly to how code runs on an operating system, travels over a network, accesses a database, and serves real-world problems. Recognizing which perspective you are using is the first step toward deeper learning and choosing a solution suited to the need.
