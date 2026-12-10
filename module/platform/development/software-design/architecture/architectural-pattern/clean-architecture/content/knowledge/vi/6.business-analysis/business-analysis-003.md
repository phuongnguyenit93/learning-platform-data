# Tách yêu cầu nghiệp vụ khỏi lựa chọn giao diện, lưu trữ và framework

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **mục tiêu nghiệp vụ**, **quy tắc nghiệp vụ**, **hành vi của use case**, **yêu cầu chất lượng** và **quyết định triển khai kỹ thuật** trong cùng một phát biểu yêu cầu.
2. Chuyển một đề xuất giao diện hoặc công nghệ thành yêu cầu nghiệp vụ có thể kiểm chứng mà không làm mất thông tin quan trọng từ các bên liên quan.
3. Xác định entity, use case, input/output boundary, output port, adapter và composition root dựa trên trách nhiệm và lý do thay đổi.
4. Viết tiêu chí chấp nhận và kiểm thử thể hiện chính sách nghiệp vụ, không phụ thuộc HTTP, database hoặc framework.
5. Phân tích tác động khi đổi kênh sử dụng, cơ sở dữ liệu hoặc framework và biết khi nào ràng buộc công nghệ thực sự là một yêu cầu cần được ghi nhận.

## 1. Từ yêu cầu tính năng đến yêu cầu nghiệp vụ

Một bên liên quan có thể đưa ra yêu cầu:

> “Trong ứng dụng di động, thêm nút **Gia hạn**. Khi bấm nút, gọi một API REST và cập nhật bảng mượn sách trong MySQL.”

Phát biểu này chứa nhiều loại thông tin:

- **Mục tiêu cần đạt:** người mượn có thể gia hạn lượt mượn sách hợp lệ.
- **Hành vi nghiệp vụ chưa được nói rõ:** ai được gia hạn, khi nào được phép, giới hạn bao nhiêu lần, hạn trả mới được tính ra sao, khi nào bị từ chối.
- **Lựa chọn giao tiếp:** màn hình di động, nút Gia hạn, REST API.
- **Lựa chọn lưu trữ:** bảng dữ liệu, MySQL.

Nếu coi toàn bộ câu trên là “đặc tả nghiệp vụ”, nhóm phát triển dễ đặt các quy tắc như “tối đa hai lần gia hạn” vào callback của nút bấm, HTTP controller hoặc trigger/database procedure. Khi bổ sung quầy tự phục vụ, đổi sang hàng đợi xử lý yêu cầu hoặc thay hệ quản trị cơ sở dữ liệu, chính sách nghiệp vụ sẽ bị kéo theo chi tiết kỹ thuật.

**Phân tích nghiệp vụ cho Clean Architecture** bắt đầu bằng việc tìm ra *điều hệ thống phải bảo đảm* rồi mới lựa chọn *cách người dùng tương tác và cách hệ thống thực hiện*. Ranh giới này giúp bảo vệ entity và use case trước thay đổi của UI, cơ sở dữ liệu và framework theo **Dependency Rule**.

Điều đó không có nghĩa giao diện hoặc công nghệ không phải yêu cầu. Khả năng truy cập cho người khuyết tật, thời gian phản hồi, khả năng vận hành offline, quy định lưu trữ dữ liệu hoặc một hệ thống bắt buộc tích hợp có thể là **ràng buộc thực sự**. Chúng cần được ghi nhận và kiểm chứng, nhưng không nên bị nhầm với chính sách nghiệp vụ cốt lõi.

## 2. Phân loại thông tin trước khi thiết kế

Một phép phân loại thực dụng gồm các nhóm sau:

| Loại thông tin | Câu hỏi phân tích | Ví dụ về gia hạn sách | Đầu ra mong đợi |
| --- | --- | --- | --- |
| **Mục tiêu / giá trị nghiệp vụ** | Vì sao cần tính năng? Ai hưởng lợi? | Giảm lượt trả sách trễ mà không cản trở người đang chờ | Mục tiêu, kết quả cần đo |
| **Quy tắc / bất biến nghiệp vụ** | Điều gì luôn đúng hoặc phải được từ chối? | Không gia hạn nếu đã trả sách, quá hạn hoặc có người chờ | Danh mục quy tắc và trường hợp biên |
| **Quy trình / use case** | Ai kích hoạt? Hệ thống cần phối hợp bước nào? | Xác định lượt mượn, kiểm tra điều kiện, cập nhật hạn trả | Luồng chính, luồng ngoại lệ |
| **Dữ liệu có ý nghĩa nghiệp vụ** | Khái niệm nào phải được ghi nhận? | Lượt mượn, hạn trả, số lần gia hạn, hàng chờ | Từ điển thuật ngữ, mô hình miền |
| **Hợp đồng giao tiếp** | Tác nhân gửi gì và cần nhận gì? | Mã lượt mượn, người yêu cầu, hạn trả mới hoặc lý do từ chối | Input/output model, mã lỗi ứng dụng |
| **Yêu cầu chất lượng / ràng buộc** | Hệ thống phải hoạt động tốt đến mức nào? | Không gia hạn trùng khi bấm hai lần; có dấu vết thay đổi | Tiêu chí về nhất quán, bảo mật, hiệu năng |
| **Giải pháp kỹ thuật** | Dùng công cụ nào để triển khai? | React, REST, Spring, PostgreSQL/MySQL | Thiết kế adapter, cấu hình, quyết định kiến trúc |

**Nguyên tắc phân biệt:** nếu chuyển từ giao diện di động sang quầy thủ thư hoặc từ MySQL sang PostgreSQL mà một câu vẫn đúng, câu đó có khả năng là yêu cầu nghiệp vụ hoặc yêu cầu chất lượng độc lập với công nghệ. Nếu câu chỉ mô tả thao tác trên một framework, đó thường là chi tiết triển khai. Đây là phép thử tư duy, không phải tiêu chuẩn tuyệt đối: một nghĩa vụ pháp lý có thể nhắc trực tiếp đến kỹ thuật nhưng vẫn bắt buộc.

### Không bắt đầu từ database schema

Tên bảng như LOAN, trường is_renewable hoặc quan hệ khóa ngoại có thể hữu ích cho triển khai. Nhưng nếu đặt câu hỏi “bảng cần thêm cột gì?” trước câu hỏi “khi nào được gia hạn?”, nhóm dễ xây API theo thao tác CRUD mà chưa nắm chính sách.

Ví dụ, một cờ is_renewable lưu sẵn có thể lỗi thời ngay khi người khác đăng ký chờ cuốn sách. Khả năng gia hạn là **quyết định tại một thời điểm** từ nhiều sự kiện và quy tắc; nó không mặc nhiên là một thuộc tính độc lập, ổn định để UI tự quyết định.

## 3. Khai thác yêu cầu qua tình huống cụ thể

Giả sử thư viện muốn cung cấp tính năng gia hạn lượt mượn. Để minh họa, ta thống nhất các **quy tắc giả định của thư viện này**, không xem chúng là chính sách chung cho mọi thư viện:

1. Chỉ thành viên đang sở hữu lượt mượn mới được yêu cầu gia hạn qua kênh tự phục vụ.
2. Lượt mượn phải đang ở trạng thái **ACTIVE** và chưa quá hạn vào ngày xử lý.
3. Mỗi lượt mượn được gia hạn tối đa **hai lần**.
4. Không gia hạn nếu đã có người khác đang chờ bản sách.
5. Mỗi lần hợp lệ, hạn trả mới bằng **hạn trả hiện tại cộng 7 ngày lịch**, không tính từ ngày người dùng bấm yêu cầu.
6. Hệ thống ghi nhận một lần gia hạn thành công và hạn trả mới; yêu cầu bị từ chối không làm đổi hạn trả hay số lần gia hạn.

Để làm rõ những quy tắc này, người phân tích có thể hỏi:

- “Người mượn” được nhận diện bằng tài khoản, thẻ thư viện hay ủy quyền? Nhân viên có quyền gia hạn hộ không?
- “Quá hạn” được tính tại **ngày nghiệp vụ theo múi giờ nào**? Ngày bằng hạn trả có còn được gia hạn không?
- Hàng chờ tính trên **đầu sách** hay **bản sách vật lý**? Đăng ký chờ của chính người đang mượn có được bỏ qua không?
- Hai yêu cầu được gửi cùng lúc thì hệ thống được phép gia hạn một hay hai lần?
- Nếu ứng dụng mất kết nối sau khi máy chủ đã lưu, việc thử lại có làm gia hạn thêm lần nữa không?
- Có trường hợp ngoại lệ hoặc quyền phê duyệt thủ công không? Ai được phê duyệt?

Những câu hỏi này nhằm xác định **ngữ nghĩa nghiệp vụ và tính nhất quán**, không nhằm chọn công cụ kỹ thuật. Khi bên liên quan chưa quyết định, ghi rõ đó là **vấn đề mở** cần xác nhận, không tự biến giả định thành sự thật.

### Định nghĩa thuật ngữ miền

| Thuật ngữ | Định nghĩa trong ví dụ |
| --- | --- |
| **Thành viên** | Người có quyền mượn và gia hạn sách theo quy chế thư viện |
| **Lượt mượn (Loan)** | Việc một thành viên đang giữ một bản sách với hạn trả cụ thể |
| **Hạn trả** | Ngày lịch cuối cùng mà lượt mượn được coi là chưa quá hạn |
| **Số lần gia hạn** | Số lần gia hạn thành công đã ghi nhận cho lượt mượn |
| **Hàng chờ** | Yêu cầu giữ chỗ hợp lệ của người khác đối với bản sách đang được mượn |
| **Gia hạn thành công** | Hạn trả tăng đúng 7 ngày, số lần gia hạn tăng một, thay đổi được lưu nhất quán |

Một từ điển miền như vậy giảm tranh luận mơ hồ giữa nghiệp vụ, backend, frontend và đội dữ liệu. Nó là đầu vào tốt cho tên entity, phương thức domain và output port.

## 4. Viết yêu cầu độc lập công nghệ và tiêu chí chấp nhận

Yêu cầu nghiệp vụ sau khi làm rõ có thể phát biểu:

> **BR-01:** Thành viên sở hữu một lượt mượn còn hiệu lực, chưa quá hạn, chưa gia hạn đủ hai lần và không có người khác chờ bản sách có thể gia hạn thêm 7 ngày lịch. Mỗi yêu cầu thành công làm tăng số lần gia hạn đúng một lần; yêu cầu không hợp lệ phải bị từ chối mà không làm thay đổi lượt mượn.

Đây là một phát biểu kiểm chứng được mà không yêu cầu biết nó sẽ chạy trên web, ứng dụng di động, máy tự phục vụ, Spring hay một loại database nào.

### Bảng quyết định

Các hàng được xem theo thứ tự từ trên xuống; nếu nhiều điều kiện cùng sai, hệ thống cần thống nhất mức ưu tiên lỗi cho người dùng.

| Chủ sở hữu hợp lệ | Trạng thái ACTIVE | Chưa quá hạn | Số lần gia hạn dưới 2 | Không có người chờ | Kết quả |
| --- | --- | --- | --- | --- | --- |
| Không | Bất kỳ | Bất kỳ | Bất kỳ | Bất kỳ | Từ chối vì không đủ quyền |
| Có | Không | Bất kỳ | Bất kỳ | Bất kỳ | Từ chối vì lượt mượn không hoạt động |
| Có | Có | Không | Bất kỳ | Bất kỳ | Từ chối vì quá hạn |
| Có | Có | Có | Không | Bất kỳ | Từ chối vì đã đạt giới hạn |
| Có | Có | Có | Có | Không | Từ chối vì có người chờ |
| Có | Có | Có | Có | Có | Tăng hạn trả 7 ngày, tăng số lần gia hạn một |

**Ranh giới ngày:** nếu ngày xử lý bằng đúng ngày hạn trả, lượt mượn vẫn *chưa quá hạn* theo chính sách giả định. Nếu quy định thực tế đặt hạn chót vào một thời điểm cụ thể (ví dụ 18:00), phải đổi từ mô hình “ngày lịch” sang quy tắc thời điểm và xác định múi giờ cụ thể.

### Acceptance criteria theo hành vi

~~~gherkin
Feature: Gia hạn lượt mượn sách

  Scenario: Gia hạn hợp lệ
    Given thành viên A đang mượn bản sách X
    And lượt mượn ACTIVE, hạn trả ngày 20/05
    And đã gia hạn 0 lần và không có người khác chờ X
    When A yêu cầu gia hạn vào ngày 19/05
    Then hạn trả mới là 27/05
    And số lần gia hạn trở thành 1

  Scenario: Yêu cầu đúng ngày hạn trả
    Given lượt mượn ACTIVE, hạn trả ngày 20/05
    And các điều kiện khác đều hợp lệ
    When thành viên sở hữu yêu cầu gia hạn ngày 20/05
    Then yêu cầu được chấp nhận và hạn trả mới là 27/05

  Scenario: Đã có người khác chờ
    Given bản sách có một yêu cầu chờ hợp lệ
    When thành viên sở hữu yêu cầu gia hạn
    Then hệ thống từ chối với lý do HAS_WAITING_READER
    And hạn trả và số lần gia hạn không thay đổi

  Scenario: Thành viên khác gửi yêu cầu
    Given lượt mượn thuộc thành viên A
    When thành viên B yêu cầu gia hạn lượt mượn đó
    Then hệ thống từ chối
    And không thay đổi dữ liệu lượt mượn
~~~

Các kịch bản Given/When/Then mô tả **hành vi nhìn thấy được từ góc độ nghiệp vụ**. Chúng không nhắc route REST, mã HTTP, câu SQL, framework hay button. Nhóm giao diện và hạ tầng vẫn có thể bổ sung kiểm thử riêng cho những phần đó.

## 5. Từ yêu cầu nghiệp vụ đến ranh giới Clean Architecture

Phân tích nghiệp vụ không tự động sinh một hệ thống class cố định. Tuy nhiên, khi đã rõ trách nhiệm, ta có thể đặt ranh giới như sau:

| Trách nhiệm | Thành phần | Lý do thay đổi |
| --- | --- | --- |
| Định nghĩa trạng thái lượt mượn và quy tắc gia hạn | **Loan entity / domain policy** | Quy chế thư viện thay đổi |
| Điều phối tra cứu lượt mượn, xác thực quyền và áp dụng chính sách | **RenewLoan use case** | Quy trình gia hạn thay đổi |
| Đọc và lưu lượt mượn, tra cứu hàng chờ, lấy ngày nghiệp vụ | **Output boundary / port** | Nhu cầu phối hợp với bên ngoài của use case thay đổi |
| Nhận yêu cầu và trả kết quả theo kênh | **Inbound adapter / presenter** | HTTP, CLI, ứng dụng di động, kiosk thay đổi |
| Thực hiện truy cập SQL/ORM, tích hợp hệ thống hàng chờ | **Outbound adapter** | Database, schema, SDK hoặc dịch vụ thay đổi |
| Chọn implementation và nối phụ thuộc | **Composition root** | Công nghệ triển khai, cấu hình runtime thay đổi |

~~~mermaid
flowchart LR
    subgraph delivery["Adapter đầu vào"]
        WEB["Web/mobile HTTP"]
        KIOSK["Kiosk / CLI"]
    end
    subgraph core["Lõi nghiệp vụ và ứng dụng"]
        UC["RenewLoan use case"]
        DOMAIN["Loan + chính sách gia hạn"]
        PORTS["LoanRepository, Waitlist, BusinessCalendar"]
    end
    subgraph infra["Adapter đầu ra"]
        STORE["ORM / SQL adapter"]
        QUEUE["Waitlist adapter"]
        CLOCK["Calendar adapter"]
    end
    WEB --> UC
    KIOSK --> UC
    UC --> DOMAIN
    UC --> PORTS
    STORE -->|triển khai port| PORTS
    QUEUE -->|triển khai port| PORTS
    CLOCK -->|triển khai port| PORTS
~~~

**Dependency Rule** nói về hướng **phụ thuộc mã nguồn**: adapter biết và triển khai hợp đồng của lõi, còn lõi không import adapter, framework HTTP hoặc ORM. Khi chạy, use case vẫn có thể gọi chức năng lưu trữ thông qua đối tượng thực thi port. Hai hướng này không mâu thuẫn.

Một input boundary hợp lý có thể là lệnh gia hạn chứa mã lượt mượn và danh tính tác nhân đã xác thực. Output boundary trả hạn trả mới cùng số lần gia hạn, hoặc một lỗi ứng dụng có ý nghĩa. Những dữ liệu này thuộc hợp đồng use case; mã HTTP 200/403/409 và định dạng JSON thuộc về inbound/outbound adapter.

## 6. Ví dụ TypeScript: chính sách độc lập giao diện và database

Ví dụ sau dùng **ngày nghiệp vụ dạng số nguyên tăng một mỗi ngày lịch**, được adapter chuyển từ ngày địa phương theo múi giờ chính thức của thư viện. Đây là cách đơn giản hóa cho bài học: hệ thống thực tế cần định nghĩa cụ thể múi giờ, cách chuyển đổi và giới hạn giá trị. Không lấy giờ hiện tại trực tiếp trong domain.

### 6.1. Domain mô tả Loan và chính sách

~~~typescript
// domain/Loan.ts
export type Loan = Readonly<{
  id: string;
  readerId: string;
  copyId: string;
  status: "ACTIVE" | "RETURNED";
  dueDay: number;
  renewalCount: number;
  version: number;
}>;

export type RenewalViolationCode =
  | "NOT_ACTIVE"
  | "OVERDUE"
  | "RENEWAL_LIMIT_REACHED"
  | "HAS_WAITING_READER";

export class RenewalViolation extends Error {
  constructor(public readonly code: RenewalViolationCode) {
    super(code);
  }
}

export function renewLoan(
  loan: Loan,
  today: number,
  hasWaitingReader: boolean
): Loan {
  if (loan.status !== "ACTIVE") {
    throw new RenewalViolation("NOT_ACTIVE");
  }
  if (today > loan.dueDay) {
    throw new RenewalViolation("OVERDUE");
  }
  if (loan.renewalCount >= 2) {
    throw new RenewalViolation("RENEWAL_LIMIT_REACHED");
  }
  if (hasWaitingReader) {
    throw new RenewalViolation("HAS_WAITING_READER");
  }

  return {
    ...loan,
    dueDay: loan.dueDay + 7,
    renewalCount: loan.renewalCount + 1
  };
}
~~~

Lớp chính sách này **không biết** HTTP request, React event, MySQL table, JPA entity hay Spring service. Nó chỉ biết trạng thái và các điều kiện cần cho quyết định gia hạn. Việc giới hạn số nguyên và kiểm tra dữ liệu bất thường cần được bảo đảm tại điểm tạo/khôi phục entity, hoặc bằng value object trong một hệ thống đầy đủ; ví dụ này tập trung vào ranh giới nghiệp vụ.

### 6.2. Application sở hữu port và điều phối use case

~~~typescript
// application/RenewLoan.ts
import { Loan, renewLoan } from "../domain/Loan";

export interface LoanRepository {
  findById(id: string): Promise<Loan | null>;
  saveIfVersionMatches(next: Loan, expectedVersion: number): Promise<boolean>;
}

export interface Waitlist {
  hasWaitingReader(copyId: string): Promise<boolean>;
}

export interface BusinessCalendar {
  today(): number;
}

export type RenewLoanInput = Readonly<{
  loanId: string;
  actorReaderId: string;
}>;

export type RenewLoanOutput = Readonly<{
  loanId: string;
  newDueDay: number;
  renewalCount: number;
}>;

export type RenewalApplicationCode =
  | "LOAN_NOT_FOUND"
  | "NOT_LOAN_OWNER"
  | "CONCURRENT_CHANGE";

export class RenewalApplicationError extends Error {
  constructor(public readonly code: RenewalApplicationCode) {
    super(code);
  }
}

export class RenewLoan {
  constructor(
    private readonly loans: LoanRepository,
    private readonly waitlist: Waitlist,
    private readonly calendar: BusinessCalendar
  ) {}

  async execute(input: RenewLoanInput): Promise<RenewLoanOutput> {
    const loan = await this.loans.findById(input.loanId);
    if (!loan) throw new RenewalApplicationError("LOAN_NOT_FOUND");
    if (loan.readerId !== input.actorReaderId) {
      throw new RenewalApplicationError("NOT_LOAN_OWNER");
    }

    const hasWaitingReader = await this.waitlist.hasWaitingReader(
      loan.copyId
    );
    const next = renewLoan(
      loan, this.calendar.today(), hasWaitingReader
    );
    const saved = await this.loans.saveIfVersionMatches(next, loan.version);
    if (!saved) throw new RenewalApplicationError("CONCURRENT_CHANGE");

    return {
      loanId: next.id,
      newDueDay: next.dueDay,
      renewalCount: next.renewalCount
    };
  }
}
~~~

Vai trò từng thành phần:

- **Loan** chứa dữ kiện và chính sách gia hạn của miền.
- **RenewLoan** điều phối ca sử dụng, kiểm tra chủ sở hữu và gọi policy tại thời điểm yêu cầu.
- **LoanRepository** nói rõ ứng dụng cần đọc và lưu có điều kiện theo phiên bản; không tiết lộ SQL, ORM hay schema.
- **Waitlist** chỉ nêu thông tin về người đang chờ; implementation có thể dùng database hiện tại hoặc dịch vụ khác.
- **BusinessCalendar** kiểm soát khái niệm “hôm nay” của nghiệp vụ để có thể kiểm thử ngày biên một cách xác định.

Ví dụ dùng optimistic concurrency để phát hiện hai yêu cầu đồng thời cùng thay đổi một lượt mượn. **Chưa thể coi việc kiểm tra hàng chờ và lưu lượt mượn ở đây là nguyên tử**: nếu người khác đăng ký chờ giữa hai thao tác, chính sách có thể bị vi phạm. Trong hệ thống thực tế, nếu yêu cầu nghiệp vụ đòi tính đúng tuyệt đối tại thời điểm commit, cần cơ chế transaction/locking hoặc một thao tác atomically kiểm tra điều kiện và cập nhật do adapter triển khai theo hợp đồng ứng dụng; lựa chọn cách triển khai phụ thuộc vào nơi sở hữu dữ liệu và khả năng nhất quán.

Tương tự, optimistic concurrency **không tự giải quyết retry sau khi đã commit**. Nếu nghiệp vụ yêu cầu mỗi thao tác người dùng chỉ gia hạn một lần ngay cả khi mạng bị ngắt, cần thêm *idempotency key* và ràng buộc lưu kết quả tương ứng.

### 6.3. Adapter chuyển đổi dữ liệu và giao thức

Một HTTP adapter có thể:

1. Xác thực danh tính thành viên, lấy actorReaderId từ ngữ cảnh đã xác thực thay vì tin giá trị do client tự khai.
2. Đọc loanId từ route; chuyển thành RenewLoanInput.
3. Gọi RenewLoan.execute.
4. Chuyển RenewLoanOutput sang response JSON có định dạng ngày theo giao diện; ánh xạ lỗi nghiệp vụ sang mã HTTP phù hợp.

Ví dụ ánh xạ ở phía ngoài:

~~~typescript
// adapters/http/renewLoanHandler.ts (minh họa)
export async function renewLoanHandler(
  request: { params: { loanId: string }; authenticatedReaderId: string },
  useCase: RenewLoan
) {
  const result = await useCase.execute({
    loanId: request.params.loanId,
    actorReaderId: request.authenticatedReaderId
  });

  return {
    statusCode: 200,
    body: {
      loanId: result.loanId,
      dueDay: result.newDueDay,
      renewalCount: result.renewalCount
    }
  };
}
~~~

Đoạn handler minh họa nhánh thành công và giả định request đã được xác thực, validate. Adapter thực tế cần thêm ánh xạ lỗi, chuyển đổi ngày nghiệp vụ thành ngày hiển thị và bảo vệ quyền truy cập. Với thông tin không được phép tiết lộ, đôi khi chính sách bảo mật yêu cầu không phân biệt “không tồn tại” với “không thuộc sở hữu” ở thông điệp trả ra; use case vẫn có thể phân biệt nguyên nhân nội bộ.

Persistence adapter có thể thực hiện LoanRepository bằng:

- SQL update có điều kiện theo id và version, tăng version khi commit thành công.
- ORM mapping từ các cột và entity lưu trữ sang Loan, không trả entity ORM vào application.
- Giao dịch và ràng buộc dữ liệu để bảo đảm không ghi đè thay đổi đồng thời.

Nếu đổi từ MySQL sang PostgreSQL hoặc từ SQL sang một dạng lưu trữ khác, các câu lệnh và mapper nằm ở adapter. Quy tắc “tối đa hai lần, tăng hạn trả 7 ngày” vẫn thuộc domain. Composition root tạo adapter cụ thể, calendar và use case rồi nối chúng với HTTP handler, kiosk hoặc message consumer.

## 7. Truy vết yêu cầu đến thiết kế và kiểm thử

Một yêu cầu có thể được triển khai bởi nhiều thành phần. Bảng truy vết giúp bảo đảm mỗi quy tắc có nơi thực thi và cách xác minh rõ ràng.

| ID | Quy tắc / yêu cầu | Nơi thực thi chính | Kiểm chứng |
| --- | --- | --- | --- |
| BR-01 | Chỉ chủ sở hữu được tự gia hạn | RenewLoan use case và cơ chế nhận diện tác nhân ở adapter | Unit test actor A/B; test xác thực ở adapter |
| BR-02 | Chỉ lượt mượn ACTIVE | Loan domain policy | Unit test trạng thái RETURNED |
| BR-03 | Không gia hạn sau ngày hạn trả | Loan domain policy + BusinessCalendar | Unit test hôm trước, đúng ngày, sau ngày |
| BR-04 | Tối đa hai lần | Loan domain policy | Unit test renewalCount = 0, 1, 2 |
| BR-05 | Từ chối khi có người khác chờ | Loan domain policy + Waitlist port | Unit test fake waitlist; integration test dữ liệu hàng chờ |
| BR-06 | Hạn mới = hạn cũ + 7 ngày lịch | Loan domain policy | Unit test và kiểm tra chuyển đổi ngày |
| NFR-01 | Không ghi đè khi xử lý đồng thời | Use case + hợp đồng save có điều kiện + adapter | Integration test tranh chấp phiên bản |
| NFR-02 | Yêu cầu gửi lại không làm gia hạn hai lần (nếu được chốt) | Hợp đồng idempotency và cơ chế lưu kết quả | Integration test retry cùng khóa |
| UX-01 | Có nút Gia hạn trên mobile | Mobile adapter/UI | UI test và kiểm thử khả dụng |
| INF-01 | Lưu trạng thái trong database được lựa chọn | Persistence adapter | Integration test schema/mapping/transaction |

Hai hàng NFR cần được xác nhận mức bảo đảm và phạm vi áp dụng trước khi coi là tiêu chí hoàn tất. **Không biến một yêu cầu chất lượng còn mơ hồ thành cam kết kỹ thuật tuyệt đối**.

### Kiểm thử lõi không cần dựng HTTP hoặc database

Một unit test cho domain policy có thể viết:

~~~typescript
import assert from "node:assert/strict";
import { renewLoan, type Loan } from "./domain/Loan";

const loan: Loan = {
  id: "L-100",
  readerId: "R-1",
  copyId: "COPY-8",
  status: "ACTIVE",
  dueDay: 20_000,
  renewalCount: 1,
  version: 4
};

const renewed = renewLoan(loan, 20_000, false);
assert.equal(renewed.dueDay, 20_007);
assert.equal(renewed.renewalCount, 2);
assert.equal(loan.dueDay, 20_000); // không thay đổi input
~~~

Sau đó cần kiểm thử các nhánh từ chối, luồng chủ sở hữu và xung đột phiên bản bằng fake port của application. Integration test tập trung vào mapper, persistence, hàng chờ và các ràng buộc nhất quán. Kiểm thử giao diện tập trung vào việc truyền lệnh và hiển thị kết quả. Các nhóm kiểm thử có mục tiêu khác nhau và bổ sung cho nhau.

## 8. Phân biệt thay đổi chính sách và thay đổi giải pháp

| Tình huống thay đổi | Vùng cần xem xét | Vùng nên giữ ổn định nếu hợp đồng vẫn đúng |
| --- | --- | --- |
| Gia hạn thêm 14 thay vì 7 ngày | Domain policy, test, tài liệu quy tắc | HTTP controller, ORM mapping |
| Chỉ thủ thư mới được gia hạn lượt mượn quá hạn | Quy tắc quyền, use case hoặc use case riêng, test | Kỹ thuật SQL và cách render nút nếu không liên quan |
| Thêm kiosk tự phục vụ | Inbound adapter, thành phần bootstrap, kiểm thử kênh | Domain policy và output port hiện tại |
| Đổi React sang Flutter | UI/transport adapter, biểu diễn lỗi và ngày | Entity, use case, repository port |
| Đổi từ MySQL sang PostgreSQL | Persistence adapter, migration, integration test | Chính sách gia hạn và input/output boundary |
| Đổi Spring sang framework khác | Adapter, DI/composition root, cấu hình | Mô hình miền và use case |
| Thêm quy định lưu lịch sử gia hạn | Khai thác yêu cầu, use case, port/adapter lịch sử, transaction | Các phần không liên quan nếu bảo đảm được hợp đồng mới |
| Cần xử lý 10.000 yêu cầu/phút | Thiết kế hạ tầng, đo đạc, kiểm thử hiệu năng, có thể thay cơ chế phối hợp | Quy tắc nghiệp vụ nếu chưa đổi về mặt ngữ nghĩa |

Một thay đổi không nhất thiết chỉ chạm một file. Nếu quy tắc nghiệp vụ làm thay đổi output contract, có thể phải sửa adapter trình bày. Mục tiêu Clean Architecture là **không để lựa chọn công nghệ ép chính sách thay đổi vô cớ**, không hứa rằng mọi thay đổi đều hoàn toàn độc lập.

### Ghi quyết định kỹ thuật có căn cứ

Sau khi xác định hành vi, nhóm mới đánh giá cách thực hiện:

- REST hay message queue phù hợp với đặc tính kênh sử dụng và yêu cầu phản hồi?
- Transaction cục bộ có thể bảo vệ đồng thời điều kiện hàng chờ và lượt mượn không?
- Có cần lưu idempotency key hoặc dùng unique constraint?
- Khả năng truy vết ai gia hạn, lúc nào, từ kênh nào là yêu cầu vận hành hay nghĩa vụ pháp lý?
- Đổi database có đáng với chi phí migration, vận hành và thay đổi cơ chế nhất quán?

Những quyết định quan trọng nên được ghi lại trong tài liệu quyết định kiến trúc (ADR): **bối cảnh, lựa chọn, lý do, hệ quả**. ADR giải thích vì sao chọn một giải pháp trong những ràng buộc hiện tại; nó không thay thế danh mục quy tắc nghiệp vụ.

## 9. Sai lầm thường gặp khi phân tích và giao việc

### 9.1. Viết user story theo thao tác UI

“Là người dùng, tôi muốn có nút Gia hạn màu xanh” mô tả một phương tiện tương tác. Phần “để làm gì?” và điều kiện được phép vẫn chưa rõ. User story tốt nên nói “Là thành viên, tôi muốn gia hạn lượt mượn hợp lệ để có thêm thời gian đọc sách”; kèm tiêu chí chấp nhận. Yêu cầu màu sắc, vị trí và accessibility được quản lý trong đặc tả UX riêng.

### 9.2. Đồng nhất entity với bảng

Domain Loan phải bảo vệ quy tắc trạng thái, hạn trả và số lần gia hạn. Bảng loan_records chỉ là cách lưu. Có thể cần nhiều bảng, document hoặc sự kiện để lưu một aggregate; cũng có thể một bảng phục vụ nhiều mô hình đọc. Thiết kế database theo nhu cầu truy vấn và toàn vẹn dữ liệu, không để tên bảng quyết định cấu trúc miền.

### 9.3. Để controller hoặc stored procedure giữ quy tắc chính

Nếu chỉ controller HTTP biết quy tắc gia hạn, kiosk có thể xử lý khác. Nếu chỉ stored procedure biết quy tắc, unit test miền và việc thay database khó hơn. Quy tắc nghiệp vụ nên có một nguồn diễn đạt chính trong lõi; database vẫn có thể dùng constraint để hỗ trợ tính nhất quán.

### 9.4. Tưởng rằng “không phụ thuộc framework” nghĩa là không được dùng thư viện

Use case có thể dùng các kiểu và thư viện có tính ổn định, phù hợp với ngữ nghĩa lõi khi đã cân nhắc phụ thuộc. Vấn đề là không buộc lõi nhận kiểu của HTTP/ORM/SDK hoặc import adapter. Một chuẩn dữ liệu phổ quát không tự động phá Dependency Rule, nhưng phải xem ai sở hữu hợp đồng và khả năng thay đổi của nó.

### 9.5. Tách quá nhiều tầng hình thức

Không cần tạo interface cho từng class, DTO trùng lặp ở mọi vị trí hay service chỉ truyền tiếp một lời gọi mà không mang trách nhiệm. Ranh giới có ích khi có **lý do thay đổi khác nhau**, chính sách cần bảo vệ hoặc một cổng tương tác với cơ chế bên ngoài. Hãy giữ thiết kế đủ nhỏ để hiểu và đủ rõ để kiểm thử.

### 9.6. Bỏ qua trường hợp tranh chấp và kiểm chứng

Yêu cầu “hệ thống cập nhật hạn trả” chưa đủ để quyết định hai yêu cầu đồng thời có thể cùng thành công hay không. Cần xác nhận idempotency, thứ tự ưu tiên, độ nhất quán hàng chờ, phân quyền và dữ liệu lịch sử. Đây thường là nguồn lỗi nghiêm trọng hơn việc chọn framework nào.

## 10. Quy trình phân tích có thể áp dụng ngay

1. **Ghi lại phát biểu gốc** của bên liên quan, gồm mục tiêu, bối cảnh, kênh dự kiến và ràng buộc được nêu.
2. **Hỏi “vì sao” và “khi nào”** để xác định tác nhân, giá trị, điều kiện tiền đề, trường hợp từ chối và kết quả quan sát được.
3. **Phân nhóm concern** thành business policy, application workflow, contract, NFR và technology decision; chỉ đánh dấu thông tin chưa được xác nhận là giả định.
4. **Định nghĩa thuật ngữ miền và bảng quyết định** để làm rõ trạng thái, ngưỡng, ngoại lệ, thời gian, quyền hạn và tác động phụ.
5. **Viết acceptance criteria** theo Given/When/Then hoặc ví dụ đầu vào/đầu ra, bao phủ biên và tình huống tranh chấp.
6. **Định hình boundary của use case** với input/output và port do phía trong sở hữu. Đặt mapping giao diện và lưu trữ tại adapter; lắp ghép ở composition root.
7. **Thiết kế kiểm thử** theo từng nhóm yêu cầu: unit test chính sách, use case test với fake, integration test hạ tầng, UI test và kiểm thử chất lượng.
8. **Đánh giá thay đổi giả định**: thay UI, database, framework và chính sách; xem thay đổi nào thật sự cần chạm lõi. Ghi nhận các quyết định kỹ thuật quan trọng.

Đầu ra tối thiểu của một buổi phân tích có thể gồm: mô tả mục tiêu, từ điển thuật ngữ, quy tắc/ngoại lệ, tiêu chí chấp nhận, ranh giới use case, các vấn đề mở và ràng buộc phi chức năng. Nhóm không cần chờ đầy đủ mọi chi tiết công nghệ mới có thể kiểm chứng phần nghiệp vụ.

## 11. Bài tập vận dụng

Một doanh nghiệp đề nghị:

> “Trên trang quản trị Angular, tạo nút **Duyệt đề nghị chi phí**. Bấm nút sẽ gọi API Spring Boot; hệ thống update cột approved trong bảng expense_request của PostgreSQL và gửi email.”

Qua trao đổi, nhóm xác nhận:

- Chỉ quản lý trực tiếp của người đề nghị được phê duyệt.
- Đề nghị ở trạng thái PENDING mới được duyệt.
- Đề nghị vượt 20.000.000 VND cần thêm phê duyệt từ bộ phận tài chính.
- Sau khi hoàn tất mọi bước duyệt, trạng thái chuyển sang APPROVED và người đề nghị được thông báo.

**Yêu cầu thực hành:**

1. Chia phát biểu ban đầu thành mục tiêu, quy tắc, use case, yêu cầu chất lượng còn thiếu và lựa chọn kỹ thuật.
2. Viết ba acceptance criteria không nhắc Angular, Spring Boot hoặc PostgreSQL.
3. Đề xuất entity, một hoặc nhiều use case, input/output boundary và các output port cần thiết.
4. Mô tả những gì thay đổi nếu dùng ứng dụng di động thay Angular và lưu dữ liệu sang MySQL.
5. Nêu ít nhất hai câu hỏi chưa được xác nhận về quyền phê duyệt, đồng thời hoặc thông báo.

### Gợi ý đáp án

**Mục tiêu** là xử lý đề nghị chi phí đúng thẩm quyền, rõ trạng thái và có thông báo. **Quy tắc** gồm quan hệ quản lý trực tiếp, trạng thái PENDING và ngưỡng phê duyệt bổ sung trên 20 triệu VND. **Use case** chịu trách nhiệm xác định tác nhân, kiểm tra tính hợp lệ, thực hiện bước duyệt, chuyển trạng thái khi đủ điều kiện và phát yêu cầu thông báo. **Giải pháp kỹ thuật** gồm Angular, Spring Boot, PostgreSQL và cách gửi email.

Các acceptance criteria minh họa:

- Given đề nghị PENDING, số tiền 5.000.000 VND, người duyệt là quản lý trực tiếp; When người đó duyệt; Then đề nghị trở thành APPROVED và kết quả được ghi nhận.
- Given đề nghị PENDING, số tiền 25.000.000 VND, quản lý trực tiếp đã duyệt nhưng tài chính chưa duyệt; When hoàn thành bước quản lý; Then đề nghị vẫn chờ bước phê duyệt tài chính, chưa ở trạng thái APPROVED.
- Given người không phải quản lý trực tiếp yêu cầu duyệt; When hệ thống xử lý; Then yêu cầu bị từ chối và trạng thái đề nghị không đổi.

Entity có thể là ExpenseRequest và ApprovalDecision; use case là ApproveExpense hoặc một quy trình phê duyệt gồm nhiều bước. Output port có thể bao gồm ExpenseRepository, OrganizationDirectory và NotificationPublisher. Adapter thực hiện HTTP, ORM/SQL và email; composition root nối các triển khai với use case. Khi thay giao diện hoặc database, quy tắc ngưỡng và thẩm quyền giữ nguyên nếu yêu cầu nghiệp vụ không đổi.

Các câu hỏi mở quan trọng: người quản lý thay thế khi vắng mặt có quyền duyệt không; cùng lúc hai người duyệt thì cơ chế tránh lặp thế nào; nếu thông báo thất bại thì yêu cầu đã duyệt có rollback không; “vượt 20 triệu” có tính thuế và phí không; dữ liệu tiền tệ, tỷ giá và thời điểm tính ngưỡng được xác định thế nào.

## Ghi nhớ

**Phân tích nghiệp vụ tốt bảo vệ ý nghĩa của yêu cầu trước lựa chọn triển khai.** Bắt đầu từ mục tiêu, tác nhân, quy tắc, bất biến, kết quả và tiêu chí chấp nhận; sau đó thiết kế entity, use case và boundary bằng ngôn ngữ nghiệp vụ. UI, database và framework được kết nối ở các adapter thông qua composition root theo **Dependency Rule**. Khi ranh giới được đặt đúng, nhóm có thể thay công nghệ với phạm vi ảnh hưởng được kiểm soát và kiểm thử chính sách nghiệp vụ một cách độc lập.
