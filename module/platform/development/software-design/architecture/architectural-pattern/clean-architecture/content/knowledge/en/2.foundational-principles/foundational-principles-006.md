# Single Responsibility and Interface Segregation When Designing Boundaries

In Clean Architecture, a boundary defines how one part of the system asks another part to perform work. A good boundary keeps business policies minimally affected when the UI, database, or framework changes. Two object-oriented principles supporting this boundary design are the **Single Responsibility Principle (SRP)** and the **Interface Segregation Principle (ISP)**.

SRP helps determine which group of actors a component is responsible to and what reasons to change it has. ISP helps determine which operations a client needs to see in the contract it uses. Applying both principles together ensures use cases depend on small, meaningful contracts tailored to their goals.

After this lesson, learners can:

- Explain SRP in terms of responsibilities and actors driving change, rather than simply "a class has only one method".
- Explain ISP from the client's perspective and identify overly broad interfaces.
- Distinguish input boundaries, output boundaries, and adapters within a Clean Architecture flow.
- Split a composite interface into ports with clear responsibilities without creating excessive fragmented interfaces.
- Design use cases, adapters, and tests so clients depend only on contracts they actually need.

## 1. What Problem Do Boundaries Solve?

An application typically receives requests from multiple places, applies business policies, reads or writes data, and returns results externally. If all those parts call one another directly using framework or database types, a change in one place easily ripples to many others.

For example, a book-borrowing feature may be invoked from a website, a librarian app, and a partner API. All three channels need to apply the same borrowing rules. Each channel receives input and returns responses differently, yet the eligibility check policy should not be duplicated in every controller.

A **Boundary** is a contract at the point of communication between parts with different responsibilities. In Clean Architecture, these contracts help separate:

- How the system receives a request from the application workflow processing that request.
- The application workflow from persistence mechanisms, notifications, or external service calls.
- Business results from how results are presented over HTTP, CLI, or another channel.

A boundary can be an interface, a DTO, a data type, or a combination thereof. What matters is that it accurately expresses the consumer's needs and does not expose unnecessary implementation details.

## 2. Single Responsibility Principle (SRP)

SRP is often phrased as: **a module should have one reason to change**. A more useful phrasing when designing large systems is: a module should be responsible to one group of actors sharing the same concern.

An actor here is a person, group, or department authorized to request changes. For example:

- The library operations team changes book-borrowing eligibility rules.
- The operations/infrastructure team changes database connection handling.
- The UI team changes HTTP response formatting.
- Customer support changes the wording of overdue reminder emails.

If one class decides whether a reader may borrow a book, builds SQL statements, and formats emails, it has multiple reasons to change coming from different groups. Independent changes can force one team to edit another team's code, increasing risk and coordination cost.

### 2.1. SRP Does Not Mean a Class Does Only One Tiny Task

A use case can perform multiple steps: verify the borrower, fetch book details, check policy, record the loan, and produce a result. Those steps can still belong to a single responsibility if they serve the same application goal and change under the same policy.

Conversely, a class with only one method can still violate SRP if that method mixes two independent decisions. Method count or line count is not enough to conclude whether a class has one responsibility.

Ask these questions:

1. Who requests changes to this component?
2. Do they change it due to business rules, communication protocols, or infrastructure technology?
3. When one decision changes, must code serving another group of actors be modified as well?

If a class frequently changes for unrelated reasons, that is a sign to review responsibility boundaries.

### 2.2. Applying SRP at Boundaries

In Clean Architecture, a flow can be separated into these components:

| Component | Primary responsibility | Common reasons to change |
| --- | --- | --- |
| Controller / inbound adapter | Receive data from HTTP, CLI, or message; convert into use case input. | Protocol, framework, request structure. |
| Use case / interactor | Orchestrate the application goal and apply required policies. | Application workflow or requirement changes. |
| Entity / domain service | Protect domain rules and invariants. | Business policy changes. |
| Output port | Describe needs the use case requires from outside. | Use case needs or business contracts change. |
| Presenter / outbound adapter | Convert results into the format of a communication channel or concrete service. | Display format, protocol, or provider changes. |
| Repository / persistence adapter | Implement storage operations via ports. | Database, schema, or storage technology changes. |

Not every row must be a separate class. Separate when responsibilities have independent reasons to change and separation reduces actual dependencies.

## 3. Interface Segregation Principle (ISP)

ISP states: **clients should not be forced to depend on methods they do not use**.

A client is the component calling or depending on an interface. If an interface exposes too many operations for different purposes, each client must know a broad contract even when it only needs a small subset. That causes several problems:

- Changing an unrelated method can still affect the client.
- Clients or test fakes must supply unnecessary methods.
- The interface is hard to name and describe because it bundles multiple roles.
- An implementation is forced to support capabilities outside its actual responsibility.

ISP recommends designing interfaces around client needs. An interface may contain several methods if they jointly serve one cohesive role. ISP does not require creating a separate interface for every single method.

### 3.1. Signs of an Overly Broad Interface

Suppose a library application has an interface like this:

~~~ts
export interface LibraryOperations {
  findAvailableBook(bookId: string): Promise<Book | null>;
  saveLoan(loan: Loan): Promise<void>;
  listLoansForMember(memberId: string): Promise<LoanSummary[]>;
  listOverdueLoans(): Promise<LoanSummary[]>;
  exportCatalogCsv(): Promise<string>;
  sendDueReminder(memberId: string, loanId: string): Promise<void>;
}
~~~

This interface combines querying books, saving loans, looking up history, reporting, exporting files, and sending notifications. A use case that only creates a loan may need just the first two operations, yet still depends on the entire contract. An adapter serving only history queries may be forced to implement write and notification operations.

The issue is not that the interface has six methods. The issue is that those methods serve different clients and different reasons to change.

## 4. Combining SRP and ISP When Designing Ports

SRP and ISP complement each other while answering two different questions:

| Principle | Design question | Warning sign |
| --- | --- | --- |
| SRP | To whom is this component responsible? What independent reasons to change does it have? | A module changes due to multiple unrelated actor groups or policies. |
| ISP | Which methods does this client actually need? | A client must depend on or implement operations it does not use. |

SRP helps locate responsibility boundaries. ISP helps express those boundaries as contracts suited to clients.

### 4.1. Splitting Interfaces by Client Role

From the composite interface above, we can separate ports:

~~~ts
export interface BookAvailability {
  findAvailableBook(bookId: string): Promise<Book | null>;
}

export interface LoanWriter {
  saveLoan(loan: Loan): Promise<void>;
}

export interface MemberLoanReader {
  listLoansForMember(memberId: string): Promise<LoanSummary[]>;
}

export interface OverdueLoanReader {
  listOverdueLoans(): Promise<LoanSummary[]>;
}

export interface CatalogExporter {
  exportCatalogCsv(): Promise<string>;
}

export interface DueReminderSender {
  sendDueReminder(memberId: string, loanId: string): Promise<void>;
}
~~~

The interfaces are named after the capabilities or roles clients need. The borrow-book use case takes only `BookAvailability` and `LoanWriter`. The view-history use case takes only `MemberLoanReader`. A due-reminder job needs only `OverdueLoanReader` and `DueReminderSender`.

Not every system needs exactly these six ports. If two operations always change together, are always used by the same role, and form a cohesive contract, they can stay in one interface. Split when a client gets dragged into unneeded capabilities or when responsibilities have independent reasons to change.

### 4.2. Inside Defines Needs, Outside Implements Contracts

In Clean Architecture, use cases belong to inner rings and thus define the ports they need. Adapters in outer rings implement those ports using databases, email services, or other technologies.

~~~mermaid
flowchart TB
    subgraph OUT["Outer ring: adapters"]
        HTTP["HTTP Controller"]
        SQL["SQL Library Adapter"]
        MAIL["Email Adapter"]
    end
    subgraph APP["Application: use cases and ports"]
        IN["BorrowBookInputBoundary"]
        UC["BorrowBookInteractor"]
        BA["BookAvailability"]
        LW["LoanWriter"]
    end
    subgraph DOMAIN["Domain"]
        POLICY["Loan / BorrowingPolicy"]
    end
    HTTP --> IN
    IN -. "implemented by" .-> UC
    UC --> BA
    UC --> LW
    UC --> POLICY
    SQL -. "implements" .-> BA
    SQL -. "implements" .-> LW
~~~

The diagram depicts source-code dependency direction. The controller calls the input boundary; the interactor implements that boundary. The interactor calls ports defined by application. The SQL adapter implements those persistence ports. Application does not need to import SQL classes or ORM data types.

### 4.3. Input Boundary and Output Boundary

Two common communication directions in a use case:

- **Input boundary:** the contract called by a controller or inbound adapter to request executing a use case. The use case/interactor implements this contract.
- **Output port / output boundary:** the contract needed by the use case to send data outward or request a capability from infrastructure. Outer adapters implement this contract.

For example, the controller invokes `BorrowBookInputBoundary.execute` with an input DTO. During execution, the interactor invokes `BookAvailability.findAvailableBook` and `LoanWriter.saveLoan`. Upon completion, the interactor returns an output DTO to the controller, or uses a separate output boundary if the architecture requires separating a presenter.

Exact naming may vary across Clean Architecture variants. What must be preserved are contracts expressing clear usage direction, data types free of framework leakage, and inward-pointing dependencies.

## 5. Example: Designing Boundaries for the Borrow Book Use Case

Assume the library has these requirements:

1. Members can only borrow books that are currently available for loan.
2. When borrowing succeeds, the loan is saved.
3. Members can view their borrowing history.
4. Operations staff have a separate job to fetch the list of overdue loans.

These goals have different clients and reasons to change. We do not need a single shared interface for all operations.

### 5.1. Declaring Input Contract and Required Ports

~~~ts
export type BorrowBookInput = Readonly<{
  memberId: string;
  bookId: string;
}>;

export type BorrowBookOutput = Readonly<{
  loanId: string;
  memberId: string;
  bookId: string;
}>;

export interface BorrowBookInputBoundary {
  execute(input: BorrowBookInput): Promise<BorrowBookOutput>;
}

export interface BookAvailability {
  findAvailableBook(bookId: string): Promise<Book | null>;
}

export interface LoanWriter {
  saveLoan(loan: Loan): Promise<void>;
}

export interface MemberLoanReader {
  listLoansForMember(memberId: string): Promise<LoanSummary[]>;
}
~~~

`BorrowBookInputBoundary` is the contract for inbound clients. `BookAvailability` and `LoanWriter` are the two output needs of the use case. `MemberLoanReader` is for the history-reading use case, so it does not appear in the borrow-book interactor's constructor.

### 5.2. Use Case Depends Only on the Ports It Uses

~~~ts
export class BorrowBookInteractor implements BorrowBookInputBoundary {
  constructor(
    private readonly books: BookAvailability,
    private readonly loans: LoanWriter,
  ) {}

  async execute(input: BorrowBookInput): Promise<BorrowBookOutput> {
    const book = await this.books.findAvailableBook(input.bookId);
    if (book === null) {
      throw new Error("Book is not available for borrowing");
    }

    const loan = Loan.start(input.memberId, book.id);
    await this.loans.saveLoan(loan);

    return {
      loanId: loan.id,
      memberId: input.memberId,
      bookId: book.id,
    };
  }
}
~~~

`Loan.start` is an illustrative domain behavior that can enforce invariants such as valid IDs or loan state. In a real system, the use case might also check active loan limits, member privileges, loan duration, and consistency under concurrent requests.

The interactor does not know what headers the HTTP request has, which table stores data, or what methods the ORM uses. It knows only the two capabilities needed to fulfill the borrowing goal.

### 5.3. An Adapter Can Implement Multiple Ports

An SQL adapter can implement `BookAvailability`, `LoanWriter`, and `MemberLoanReader` if those operations belong to the same data-access mechanism and are cohesively organized:

~~~ts
export class SqlLibraryAdapter
  implements BookAvailability, LoanWriter, MemberLoanReader
{
  constructor(private readonly database: Database) {}

  async findAvailableBook(bookId: string): Promise<Book | null> {
    const record = await this.database.books.findAvailable(bookId);
    return record === null ? null : toBook(record);
  }

  async saveLoan(loan: Loan): Promise<void> {
    // Convert Loan into a persistence record and save it.
    await this.database.loans.insert(toLoanRecord(loan));
  }

  async listLoansForMember(memberId: string): Promise<LoanSummary[]> {
    const records = await this.database.loans.listForMember(memberId);
    return records.map(toLoanSummary);
  }
}
~~~

The `database` API here is illustrative code, not representing a specific ORM. In real implementations, the adapter must map persistence models to inner data types and handle errors and transactions appropriately.

Key point: an adapter may implement multiple ports, while each use case still depends only on the ports it needs. ISP restricts the contract a client sees; it does not forbid a single object from implementing multiple contracts.

### 5.4. Controller Only Translates Protocol

~~~ts
export class BorrowBookController {
  constructor(private readonly input: BorrowBookInputBoundary) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const output = await this.input.execute({
      memberId: request.authenticatedMemberId,
      bookId: request.body.bookId,
    });

    return {
      statusCode: 201,
      body: output,
    };
  }
}
~~~

This is an illustrative controller: a real application needs to validate request structure and translate business errors into suitable responses. The controller neither queries the database directly nor decides borrowing policy. A CLI adapter can call the same input boundary by converting command-line arguments into `BorrowBookInput`.

## 6. How Does Testing Benefit from Right-Sized Interfaces?

When the use case depends only on two ports, tests can create two small fakes:

~~~ts
const availableBooks: BookAvailability = {
  async findAvailableBook(bookId) {
    return bookId === "book-1" ? sampleBook : null;
  },
};

const savedLoans: Loan[] = [];
const loanWriter: LoanWriter = {
  async saveLoan(loan) {
    savedLoans.push(loan);
  },
};

const interactor = new BorrowBookInteractor(availableBooks, loanWriter);
const result = await interactor.execute({
  memberId: "member-1",
  bookId: "book-1",
});

assert.equal(result.bookId, "book-1");
assert.equal(savedLoans.length, 1);
~~~

This snippet is a condensed test example, assuming `sampleBook` and `Loan` are defined in the domain. Tests do not have to stub CSV export, sending emails, or listing overdue loans because the borrow-book use case does not depend on those capabilities.

Scenarios to test:

- Book exists and is available: use case creates and saves the loan.
- Book not found or unavailable: use case returns an appropriate error and does not save a loan.
- Storage fails: error is handled according to defined application policy.
- Member ineligible: domain policy or use case rejects before recording the loan.

Unit tests verify use case and domain behavior. Integration tests verify that the SQL adapter handles mapping, transactions, and queries properly. Contract or architecture tests can verify that adapters implement ports properly and inner modules do not import frameworks/infrastructure.

## 7. Common Design Mistakes

### 7.1. One Composite Interface for the Entire System

Interfaces like `ApplicationService`, `Manager`, or `Repository` holding dozens of operations across many use cases force clients into overly broad dependencies. Find groups of operations used by distinct clients and split them along meaningful roles.

### 7.2. Creating One Interface per Method

Splitting too finely also has costs: constructors take too many dependencies, interface names become confusing, and changing contracts grows cumbersome. If a group of methods serves one role, shares one reason to change, and is always used together, keeping them in one interface is usually better.

### 7.3. Designing Interfaces Around Technical Library Structure

An interface mirroring an ORM or SDK API pulls that technology's structure into application. Ports should describe use case needs in business language. Adapters are responsible for translating into technical APIs.

### 7.4. Splitting Interfaces Strictly by CRUD

`CreateRepository`, `ReadRepository`, `UpdateRepository`, and `DeleteRepository` can be useful in certain contexts, yet CRUD does not always reflect application goals. `BorrowBook` needs to find an available book and save a loan; it does not necessarily need a generic repository with every CRUD operation.

### 7.5. Passing Framework or Persistence Types Across Boundaries

If a use case accepts `HttpRequest`, `PrismaClient`, or directly returns ORM entities, the boundary exposes outer-ring details. Use input/output DTOs and domain types instead. Adapters convert data on both sides.

### 7.6. Misconceiving That an Adapter May Implement Only One Interface

A database adapter may implement several ports. What must be preserved is that clients depend only on their own ports and the adapter remains cohesive in responsibility. If an adapter queries SQL, sends emails, and exports file reports all at once, it has likely accumulated multiple reasons to change and should be split further.

### 7.7. Overusing Interfaces Just to "Make Mocking Easy"

You do not need an interface for every internal class. Prioritize boundaries where a dependency needs inversion, where a mechanism is replaceable, or where an external side effect must be isolated for testing. A pure, stable function with no external dependencies usually needs no extra interface.

## 8. Practical Process for Designing Boundaries

When starting a new use case or refactoring an existing interface, you can follow this sequence:

1. **Identify the application goal:** describe what the user or system wants to accomplish, such as "borrow book".
2. **List clients and actors:** web controller, staff app, background job, business or operations team.
3. **Separate policy from mechanism:** determine which rules belong to domain/use case and which operations need infrastructure support.
4. **List each use case's needs:** specify the data and capabilities the use case requires at each boundary.
5. **Name ports after roles:** use language describing the need, such as `BookAvailability` or `LoanWriter`.
6. **Check SRP:** do the methods in the same interface share the same goal and reason to change?
7. **Check ISP:** is any client forced to depend on operations it does not use?
8. **Place adapters in the outer ring:** convert protocols, schemas, and technical APIs; wire dependencies at the composition root.
9. **Test along boundaries:** unit test domain/use cases with small fakes; integration test adapters with real technology.

Before splitting an interface, you can build a usage table:

| Client | Needed operations | Appropriate port |
| --- | --- | --- |
| Borrow book use case | Find available book; save loan | `BookAvailability`, `LoanWriter` |
| View history use case | List loans of a member | `MemberLoanReader` |
| Due reminder job | List overdue loans; send reminders | `OverdueLoanReader`, `DueReminderSender` |
| Catalog export tool | Generate catalog export data | `CatalogExporter` |

This table reveals which clients depend on unneeded operations and identifies where boundaries should exist.

## 9. Self-Check

**Scenario 1:** An `OrderService` interface has methods for creating orders, canceling orders, exporting PDF invoices, sending emails, querying history, and syncing inventory. The create-order use case uses only order creation and inventory syncing. What questions should be asked before splitting the interface?

**Hint:** Identify the clients of each operation group and the actors requesting changes to them. Order creation, PDF export, and email sending likely have different reasons to change. Split ports by actual use case needs, not mechanically one method at a time.

**Scenario 2:** Two different use cases both need to read book status. Is it mandatory to create two separate read interfaces?

**Hint:** Not necessarily. If both use cases need the same cohesive contract, the same semantics, and the same change policy, they can share one port. ISP does not require duplicating interfaces for every client.

**Scenario 3:** An SQL adapter implements three ports; a use case accepts only one of those three ports. Does this violate ISP?

**Hint:** No. ISP governs what a client depends on. One object implementing multiple interfaces is fine as long as the implemented responsibilities are cohesive and the client is not dragged into unused operations.

**Scenario 4:** A use case directly imports the framework's request type to receive input. Which principles help detect the issue, and how should it be fixed?

**Hint:** SRP shows the use case is tied to protocol change reasons; the Dependency Rule shows the dependency points outward. Use an input DTO belonging to the application boundary and let the controller convert the request into that DTO.

## Conclusion

SRP helps organize components by responsibilities and actor groups with corresponding reasons to change. ISP ensures each client depends only on the operations needed for its goal. When designing boundaries in Clean Architecture, let use cases define ports matching inner needs, let outer adapters implement them, and let the composition root connect the components.

A good design is not measured by interface count. It shows through meaningful contracts, right-way dependencies, clients unburdened by unused features, and policies able to change independently of technical mechanisms.