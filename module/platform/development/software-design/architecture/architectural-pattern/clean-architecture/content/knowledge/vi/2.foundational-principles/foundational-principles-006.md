# Single Responsibility và Interface Segregation khi thiết kế boundary

Trong Clean Architecture, boundary (ranh giới giao tiếp) xác định cách một phần của hệ thống yêu cầu phần khác thực hiện công việc. Một boundary tốt giúp chính sách nghiệp vụ ít bị ảnh hưởng khi giao diện, cơ sở dữ liệu hoặc framework thay đổi. Hai nguyên lý hướng đối tượng hỗ trợ thiết kế ranh giới này là **Single Responsibility Principle (SRP)** và **Interface Segregation Principle (ISP)**.

SRP giúp xác định một thành phần nên chịu trách nhiệm trước nhóm tác nhân nào và có những lý do thay đổi nào. ISP giúp xác định một client cần nhìn thấy những thao tác nào trong hợp đồng mà nó sử dụng. Áp dụng đồng thời hai nguyên lý giúp use case phụ thuộc vào các hợp đồng nhỏ, có ý nghĩa và phù hợp với mục tiêu của nó.

Sau bài này, người học có thể:

- Giải thích SRP theo trách nhiệm và tác nhân gây ra thay đổi, thay vì hiểu đơn giản là một lớp chỉ có một phương thức.
- Giải thích ISP từ góc nhìn client và nhận diện interface quá rộng.
- Phân biệt input boundary, output boundary và adapter trong một luồng Clean Architecture.
- Tách một interface tổng hợp thành các port có trách nhiệm rõ ràng mà không tạo ra quá nhiều interface vụn.
- Thiết kế use case, adapter và kiểm thử để các client chỉ phụ thuộc vào những hợp đồng chúng thực sự cần.

## 1. Boundary giải quyết vấn đề gì?

Một ứng dụng thường nhận yêu cầu từ nhiều nơi, thực hiện chính sách nghiệp vụ, đọc hoặc ghi dữ liệu và trả kết quả ra ngoài. Nếu tất cả phần đó gọi trực tiếp lẫn nhau bằng kiểu dữ liệu của framework hoặc cơ sở dữ liệu, thay đổi ở một nơi dễ lan sang nhiều nơi khác.

Ví dụ, chức năng mượn sách có thể được gọi từ website, ứng dụng nhân viên thư viện và một API đối tác. Cả ba kênh đều cần áp dụng cùng quy tắc mượn sách. Mỗi kênh có cách nhận dữ liệu và trả phản hồi khác nhau, nhưng chính sách kiểm tra điều kiện mượn không nên bị nhân bản trong từng controller.

**Boundary** là hợp đồng tại điểm giao tiếp giữa các phần có trách nhiệm khác nhau. Trong Clean Architecture, các hợp đồng này giúp tách:

- Cách hệ thống nhận một yêu cầu khỏi quy trình ứng dụng xử lý yêu cầu đó.
- Quy trình ứng dụng khỏi cơ chế lưu trữ, gửi thông báo hoặc gọi dịch vụ bên ngoài.
- Kết quả nghiệp vụ khỏi cách trình bày kết quả trên HTTP, giao diện dòng lệnh hoặc một kênh khác.

Một boundary có thể là interface, DTO, kiểu dữ liệu hoặc một tổ hợp các thành phần đó. Điều quan trọng là nó thể hiện đúng nhu cầu của phía sử dụng và không làm lộ chi tiết triển khai không cần thiết.

## 2. Single Responsibility Principle (SRP)

SRP thường được diễn đạt là: **một module nên có một lý do để thay đổi**. Một cách diễn giải hữu ích hơn khi thiết kế hệ thống lớn là: module nên chịu trách nhiệm trước một nhóm tác nhân (actor) có cùng mối quan tâm.

Tác nhân ở đây là người, nhóm hoặc bộ phận có quyền yêu cầu thay đổi. Ví dụ:

- Bộ phận nghiệp vụ thư viện thay đổi điều kiện được phép mượn sách.
- Nhóm vận hành thay đổi cách kết nối cơ sở dữ liệu.
- Nhóm giao diện thay đổi định dạng phản hồi HTTP.
- Bộ phận chăm sóc khách hàng thay đổi nội dung email nhắc hạn trả.

Nếu một lớp vừa quyết định người đọc có được mượn sách hay không, vừa tạo câu lệnh SQL, vừa định dạng email, nó có nhiều lý do thay đổi đến từ các nhóm khác nhau. Những thay đổi độc lập có thể buộc nhóm này sửa mã của nhóm kia, làm tăng rủi ro và chi phí phối hợp.

### 2.1. SRP không có nghĩa là một lớp chỉ làm một việc nhỏ

Một use case có thể thực hiện nhiều bước: xác minh người mượn, lấy thông tin sách, kiểm tra chính sách, ghi nhận khoản mượn và tạo kết quả. Các bước đó vẫn có thể thuộc cùng một trách nhiệm nếu chúng cùng phục vụ một mục tiêu ứng dụng và thay đổi theo cùng một chính sách.

Ngược lại, một lớp chỉ có một phương thức vẫn có thể vi phạm SRP nếu phương thức đó trộn hai quyết định độc lập. Số lượng phương thức hoặc số dòng mã không đủ để kết luận một lớp có một trách nhiệm.

Hãy đặt câu hỏi:

1. Ai yêu cầu thay đổi thành phần này?
2. Họ thay đổi vì quy tắc nghiệp vụ, vì giao thức giao tiếp hay vì công nghệ hạ tầng?
3. Nếu một quyết định thay đổi, có cần sửa phần phục vụ một nhóm tác nhân khác không?

Nếu một lớp thường xuyên thay đổi vì những lý do không liên quan, đó là dấu hiệu cần xem lại ranh giới trách nhiệm.

### 2.2. Áp dụng SRP tại boundary

Trong Clean Architecture, có thể tách một luồng thành các thành phần sau:

| Thành phần | Trách nhiệm chính | Lý do thay đổi thường gặp |
| --- | --- | --- |
| Controller / inbound adapter | Nhận dữ liệu từ HTTP, CLI hoặc message; chuyển thành input của use case. | Giao thức, framework, cấu trúc request. |
| Use case / interactor | Điều phối mục tiêu ứng dụng và áp dụng chính sách cần thiết. | Quy trình hoặc yêu cầu ứng dụng thay đổi. |
| Entity / domain service | Bảo vệ quy tắc và bất biến của miền nghiệp vụ. | Chính sách nghiệp vụ thay đổi. |
| Output port | Mô tả nhu cầu mà use case cần từ bên ngoài. | Nhu cầu của use case hoặc hợp đồng nghiệp vụ thay đổi. |
| Presenter / outbound adapter | Chuyển kết quả thành định dạng của kênh giao tiếp hoặc dịch vụ cụ thể. | Định dạng hiển thị, giao thức hoặc nhà cung cấp thay đổi. |
| Repository / persistence adapter | Hiện thực thao tác lưu trữ qua port. | Cơ sở dữ liệu, schema hoặc công nghệ lưu trữ thay đổi. |

Không nhất thiết mỗi hàng phải là một lớp riêng. Hãy tách khi các trách nhiệm có lý do thay đổi độc lập và việc tách làm giảm phụ thuộc thực tế.

## 3. Interface Segregation Principle (ISP)

ISP phát biểu: **client không nên bị buộc phụ thuộc vào những phương thức mà nó không sử dụng**.

Client là thành phần gọi hoặc phụ thuộc vào một interface. Nếu interface cung cấp quá nhiều thao tác cho nhiều mục tiêu khác nhau, mỗi client sẽ phải biết đến một hợp đồng rộng dù chỉ cần một phần nhỏ. Điều đó gây ra một số vấn đề:

- Thay đổi một phương thức không liên quan vẫn có thể ảnh hưởng client.
- Client hoặc adapter giả lập trong kiểm thử phải cung cấp các phương thức không cần thiết.
- Interface khó đặt tên và khó mô tả vì nó gom nhiều vai trò.
- Một triển khai buộc phải hỗ trợ những khả năng không thuộc trách nhiệm thực tế của nó.

ISP đề xuất thiết kế interface theo nhu cầu của client. Một interface có thể chứa nhiều phương thức nếu chúng cùng phục vụ một vai trò gắn kết. ISP không yêu cầu tạo một interface cho mọi phương thức.

### 3.1. Dấu hiệu của interface quá rộng

Giả sử ứng dụng thư viện có một interface như sau:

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

Interface này kết hợp truy vấn sách, ghi khoản mượn, tra cứu lịch sử, lập báo cáo, xuất tệp và gửi thông báo. Một use case chỉ tạo khoản mượn có thể chỉ cần hai thao tác đầu, nhưng vẫn phụ thuộc vào toàn bộ hợp đồng. Một adapter chỉ phục vụ truy vấn lịch sử lại có thể bị buộc triển khai thao tác ghi và gửi thông báo.

Vấn đề không nằm ở việc interface có sáu phương thức. Vấn đề là các phương thức phục vụ những client và lý do thay đổi khác nhau.

## 4. Kết hợp SRP và ISP khi thiết kế port

SRP và ISP bổ trợ nhau nhưng trả lời hai câu hỏi khác nhau:

| Nguyên lý | Câu hỏi thiết kế | Dấu hiệu cần xem lại |
| --- | --- | --- |
| SRP | Thành phần này chịu trách nhiệm trước ai? Có những lý do thay đổi độc lập nào? | Một module thay đổi vì nhiều nhóm tác nhân hoặc chính sách không liên quan. |
| ISP | Client này thực sự cần những phương thức nào? | Client phải phụ thuộc hoặc triển khai các thao tác mà nó không sử dụng. |

SRP giúp tìm ranh giới trách nhiệm. ISP giúp thể hiện ranh giới đó thành các hợp đồng phù hợp với client.

### 4.1. Chia interface theo vai trò của client

Từ interface tổng hợp ở trên, ta có thể tách thành các port:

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

Các interface được đặt tên theo khả năng hoặc vai trò mà client cần. Use case mượn sách chỉ nhận `BookAvailability` và `LoanWriter`. Use case xem lịch sử chỉ nhận `MemberLoanReader`. Một tác vụ nhắc hạn trả chỉ cần `OverdueLoanReader` và `DueReminderSender`.

Không phải mọi hệ thống đều cần đúng sáu port này. Nếu hai thao tác luôn thay đổi cùng nhau, luôn được sử dụng bởi cùng một vai trò và tạo thành một hợp đồng gắn kết, có thể giữ chúng trong một interface. Hãy chia khi có client bị kéo theo các khả năng không cần hoặc khi các trách nhiệm có lý do thay đổi độc lập.

### 4.2. Phía trong định nghĩa nhu cầu, phía ngoài hiện thực hợp đồng

Trong Clean Architecture, use case thuộc vòng trong nên định nghĩa những port mà nó cần. Adapter ở vòng ngoài hiện thực các port đó bằng cơ sở dữ liệu, dịch vụ email hoặc công nghệ khác.

~~~mermaid
flowchart TB
    subgraph OUT["Vòng ngoài: adapter"]
        HTTP["HTTP Controller"]
        SQL["SQL Library Adapter"]
        MAIL["Email Adapter"]
    end
    subgraph APP["Application: use case và port"]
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

Sơ đồ mô tả chiều phụ thuộc của mã nguồn. Controller gọi input boundary; interactor hiện thực boundary đó. Interactor gọi các port do application định nghĩa. Adapter SQL hiện thực những port lưu trữ. Application không cần import lớp SQL hoặc kiểu dữ liệu của ORM.

### 4.3. Input boundary và output boundary

Hai hướng giao tiếp thường gặp trong một use case:

- **Input boundary (cổng đầu vào):** hợp đồng mà controller hoặc adapter đầu vào gọi để yêu cầu thực hiện use case. Use case/interactor hiện thực hợp đồng này.
- **Output port / output boundary:** hợp đồng mà use case cần để gửi dữ liệu ra ngoài hoặc yêu cầu một khả năng từ hạ tầng. Adapter phía ngoài hiện thực hợp đồng.

Ví dụ, controller gọi `BorrowBookInputBoundary.execute` với input DTO. Trong quá trình xử lý, interactor gọi `BookAvailability.findAvailableBook` và `LoanWriter.saveLoan`. Khi trả kết quả, interactor trả output DTO cho controller hoặc có thể sử dụng một output boundary riêng nếu kiến trúc cần tách presenter.

Tên gọi cụ thể có thể khác giữa các biến thể Clean Architecture. Điều cần giữ là hợp đồng thể hiện hướng sử dụng rõ ràng, kiểu dữ liệu không rò rỉ framework và chiều phụ thuộc hướng vào trong.

## 5. Ví dụ: thiết kế boundary cho use case mượn sách

Giả định thư viện có các yêu cầu:

1. Thành viên chỉ mượn được sách đang có thể cho mượn.
2. Khi mượn thành công, khoản mượn được lưu lại.
3. Thành viên có thể xem lịch sử mượn của mình.
4. Nhân viên vận hành có một tác vụ riêng để lấy danh sách khoản mượn quá hạn.

Các mục tiêu này có client và lý do thay đổi khác nhau. Ta không cần một interface chung cho tất cả thao tác.

### 5.1. Khai báo hợp đồng đầu vào và các port cần thiết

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

`BorrowBookInputBoundary` là hợp đồng cho client đầu vào. `BookAvailability` và `LoanWriter` là hai nhu cầu đầu ra của use case. `MemberLoanReader` dành cho use case đọc lịch sử, nên không cần xuất hiện trong constructor của interactor mượn sách.

### 5.2. Use case chỉ phụ thuộc vào các port nó sử dụng

~~~ts
export class BorrowBookInteractor implements BorrowBookInputBoundary {
  constructor(
    private readonly books: BookAvailability,
    private readonly loans: LoanWriter,
  ) {}

  async execute(input: BorrowBookInput): Promise<BorrowBookOutput> {
    const book = await this.books.findAvailableBook(input.bookId);
    if (book === null) {
      throw new Error("Sách không có sẵn để cho mượn");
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

`Loan.start` là hành vi miền nghiệp vụ minh họa, có thể kiểm tra các bất biến như định danh hợp lệ hoặc trạng thái khoản mượn. Trong hệ thống thật, use case có thể cần kiểm tra giới hạn số sách đang mượn, quyền thành viên, thời gian mượn và tính nhất quán khi nhiều yêu cầu xảy ra đồng thời.

Interactor không biết request HTTP có header nào, dữ liệu được lưu ở bảng nào hoặc ORM sử dụng phương thức gì. Nó chỉ biết hai khả năng cần thiết để hoàn thành mục tiêu mượn sách.

### 5.3. Adapter có thể hiện thực nhiều port

Một adapter SQL có thể hiện thực cả `BookAvailability`, `LoanWriter` và `MemberLoanReader` nếu các thao tác đó cùng thuộc một cơ chế truy cập dữ liệu và được tổ chức gắn kết:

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
    // Chuyển Loan thành bản ghi persistence rồi lưu.
    await this.database.loans.insert(toLoanRecord(loan));
  }

  async listLoansForMember(memberId: string): Promise<LoanSummary[]> {
    const records = await this.database.loans.listForMember(memberId);
    return records.map(toLoanSummary);
  }
}
~~~

API `database` ở đây là mã minh họa, không đại diện cho một ORM cụ thể. Trong triển khai thực tế, adapter cần ánh xạ persistence model sang kiểu dữ liệu phía trong và xử lý lỗi, transaction phù hợp.

Điểm quan trọng: adapter có thể triển khai nhiều port, nhưng từng use case vẫn chỉ phụ thuộc vào port nó cần. ISP giới hạn hợp đồng mà client nhìn thấy; nó không cấm một đối tượng triển khai nhiều hợp đồng.

### 5.4. Controller chỉ chuyển đổi giao thức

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

Đây là controller minh họa: trong ứng dụng thật cần xác thực cấu trúc request và chuyển lỗi nghiệp vụ thành phản hồi phù hợp. Controller không tự truy vấn cơ sở dữ liệu hoặc tự quyết định chính sách cho mượn. Một adapter CLI có thể gọi cùng input boundary bằng cách chuyển tham số dòng lệnh thành `BorrowBookInput`.

## 6. Kiểm thử được lợi gì từ interface đúng kích thước?

Khi use case chỉ phụ thuộc vào hai port, kiểm thử có thể tạo hai fake nhỏ:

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

Đoạn mã là ví dụ kiểm thử rút gọn, giả định `sampleBook` và `Loan` đã được định nghĩa trong domain. Kiểm thử không cần giả lập xuất CSV, gửi email hoặc liệt kê khoản mượn quá hạn vì use case mượn sách không phụ thuộc vào những khả năng đó.

Nên kiểm tra các tình huống:

- Sách tồn tại và có thể cho mượn: use case tạo và lưu khoản mượn.
- Không tìm thấy sách hoặc sách không sẵn sàng: use case trả lỗi phù hợp và không lưu khoản mượn.
- Kho lưu trữ lỗi: lỗi được xử lý theo chính sách ứng dụng đã xác định.
- Thành viên không đủ điều kiện: chính sách miền hoặc use case từ chối trước khi ghi nhận khoản mượn.

Unit test xác nhận hành vi của use case và domain. Integration test xác nhận SQL adapter ánh xạ dữ liệu, transaction và truy vấn đúng. Contract hoặc architecture test có thể kiểm tra adapter hiện thực đúng port và module phía trong không import framework/hạ tầng.

## 7. Các lỗi thiết kế thường gặp

### 7.1. Một interface tổng hợp cho toàn bộ hệ thống

Interface kiểu `ApplicationService`, `Manager` hoặc `Repository` chứa hàng chục thao tác cho nhiều use case thường khiến client phụ thuộc quá rộng. Hãy tìm các nhóm thao tác được sử dụng bởi những client khác nhau và tách theo vai trò có ý nghĩa.

### 7.2. Tạo một interface cho từng phương thức

Chia quá nhỏ cũng có chi phí: constructor nhận quá nhiều dependency, tên interface khó hiểu và việc thay đổi hợp đồng trở nên rườm rà. Nếu một nhóm phương thức cùng phục vụ một vai trò, có cùng lý do thay đổi và luôn được sử dụng cùng nhau, giữ chúng trong một interface thường hợp lý hơn.

### 7.3. Thiết kế interface theo cấu trúc của thư viện kỹ thuật

Một interface phản chiếu nguyên xi API ORM hoặc SDK sẽ kéo cách tổ chức của công nghệ vào application. Port nên mô tả nhu cầu của use case bằng ngôn ngữ nghiệp vụ. Adapter chịu trách nhiệm chuyển đổi sang API kỹ thuật.

### 7.4. Chia interface chỉ theo CRUD

Các interface `CreateRepository`, `ReadRepository`, `UpdateRepository` và `DeleteRepository` có thể hữu ích trong một số bối cảnh, nhưng CRUD không phải lúc nào cũng phản ánh mục tiêu ứng dụng. `BorrowBook` cần khả năng tìm sách có thể mượn và lưu khoản mượn; nó không nhất thiết cần một repository tổng quát với mọi thao tác CRUD.

### 7.5. Đưa kiểu framework hoặc persistence qua boundary

Nếu use case nhận `HttpRequest`, `PrismaClient` hoặc trả trực tiếp entity ORM, boundary đã để lộ chi tiết vòng ngoài. Hãy dùng input/output DTO và kiểu miền phù hợp. Adapter chuyển đổi dữ liệu ở hai phía.

### 7.6. Hiểu nhầm rằng adapter chỉ được implement một interface

Một adapter cơ sở dữ liệu có thể triển khai nhiều port. Điều cần giữ là client chỉ phụ thuộc vào port của nó và adapter vẫn có trách nhiệm gắn kết. Nếu adapter vừa truy cập SQL, vừa gửi email, vừa xuất báo cáo tệp, nó có thể đã gom nhiều lý do thay đổi và cần được tách tiếp.

### 7.7. Lạm dụng interface chỉ để “dễ mock”

Không cần tạo interface cho mọi class nội bộ. Ưu tiên boundary tại nơi có sự phụ thuộc cần đảo chiều, nơi một cơ chế có khả năng thay thế, hoặc nơi cần cô lập một tác động bên ngoài để kiểm thử. Một hàm thuần, ổn định và không có phụ thuộc bên ngoài thường không cần thêm interface.

## 8. Quy trình thực tế để thiết kế boundary

Khi bắt đầu một use case mới hoặc tái cấu trúc một interface hiện có, có thể thực hiện theo trình tự:

1. **Xác định mục tiêu ứng dụng:** mô tả hành động mà người dùng hoặc hệ thống muốn hoàn thành, chẳng hạn “mượn sách”.
2. **Liệt kê client và tác nhân:** controller web, ứng dụng nhân viên, tác vụ nền, bộ phận nghiệp vụ hoặc vận hành.
3. **Tách chính sách khỏi cơ chế:** xác định quy tắc nào thuộc domain/use case và thao tác nào cần hạ tầng hỗ trợ.
4. **Liệt kê nhu cầu của từng use case:** chỉ ra dữ liệu và khả năng mà use case cần ở mỗi boundary.
5. **Đặt tên port theo vai trò:** dùng ngôn ngữ mô tả nhu cầu, như `BookAvailability` hoặc `LoanWriter`.
6. **Kiểm tra SRP:** các phương thức trong cùng một interface có cùng mục tiêu và lý do thay đổi không?
7. **Kiểm tra ISP:** client có bị buộc phụ thuộc vào thao tác nó không sử dụng không?
8. **Đặt adapter ở vòng ngoài:** chuyển đổi giao thức, schema và API kỹ thuật; lắp ghép dependency tại composition root.
9. **Kiểm thử theo ranh giới:** unit test domain/use case bằng fake nhỏ; integration test adapter với công nghệ thật.

Trước khi tách interface, có thể lập bảng sử dụng:

| Client | Thao tác cần | Port phù hợp |
| --- | --- | --- |
| Use case mượn sách | Tìm sách có thể mượn; lưu khoản mượn | `BookAvailability`, `LoanWriter` |
| Use case xem lịch sử | Liệt kê khoản mượn của thành viên | `MemberLoanReader` |
| Tác vụ nhắc hạn | Liệt kê khoản quá hạn; gửi lời nhắc | `OverdueLoanReader`, `DueReminderSender` |
| Công cụ xuất danh mục | Tạo dữ liệu xuất danh mục | `CatalogExporter` |

Bảng này giúp nhìn thấy client nào đang phụ thuộc vào những thao tác không cần thiết và xác định ranh giới nên tồn tại ở đâu.

## 9. Tự kiểm tra

**Tình huống 1:** Một interface `OrderService` có các phương thức tạo đơn, hủy đơn, xuất hóa đơn PDF, gửi email, tra cứu lịch sử và đồng bộ kho. Use case tạo đơn chỉ dùng tạo đơn và đồng bộ kho. Nên đặt câu hỏi gì trước khi tách interface?

**Gợi ý:** Xác định client của từng nhóm thao tác và tác nhân yêu cầu thay đổi chúng. Tạo đơn, xuất PDF và gửi email có thể có lý do thay đổi khác nhau. Tách các port theo nhu cầu thực tế của use case, không tách máy móc từng phương thức.

**Tình huống 2:** Hai use case khác nhau cùng cần đọc trạng thái sách. Có nhất thiết tạo hai interface đọc riêng biệt không?

**Gợi ý:** Không nhất thiết. Nếu cả hai use case cần cùng một hợp đồng gắn kết, cùng ý nghĩa và cùng chính sách thay đổi, chúng có thể dùng chung một port. ISP không yêu cầu nhân bản interface cho từng client.

**Tình huống 3:** Một adapter SQL implement ba port; một use case chỉ nhận một trong ba port đó. Có vi phạm ISP không?

**Gợi ý:** Không. ISP nói về những gì client phụ thuộc. Một đối tượng triển khai nhiều interface vẫn phù hợp nếu các trách nhiệm triển khai có tính gắn kết và client không bị kéo theo các thao tác không dùng.

**Tình huống 4:** Một use case import trực tiếp kiểu request của framework để nhận dữ liệu. Nguyên lý nào giúp phát hiện vấn đề và nên sửa ra sao?

**Gợi ý:** SRP cho thấy use case đang gắn với lý do thay đổi của giao thức; Dependency Rule cho thấy phụ thuộc hướng ra ngoài. Dùng input DTO thuộc application boundary và để controller chuyển đổi request thành DTO đó.

## Kết luận

SRP giúp tổ chức thành phần theo trách nhiệm và nhóm tác nhân có lý do thay đổi tương ứng. ISP giúp mỗi client chỉ phụ thuộc vào những thao tác cần thiết cho mục tiêu của nó. Khi thiết kế boundary trong Clean Architecture, hãy để use case định nghĩa các port phù hợp với nhu cầu phía trong, adapter phía ngoài hiện thực chúng và composition root kết nối các thành phần.

Một thiết kế tốt không được đo bằng số lượng interface. Nó được thể hiện qua hợp đồng có ý nghĩa, phụ thuộc đúng chiều, client không bị kéo theo chức năng không dùng và các chính sách có thể thay đổi độc lập với cơ chế kỹ thuật.
