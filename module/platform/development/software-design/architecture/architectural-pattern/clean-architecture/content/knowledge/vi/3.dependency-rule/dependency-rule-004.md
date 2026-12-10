# Đảo chiều lời gọi ra ngoài bằng interface do phía chính sách sở hữu

## 1. Mục tiêu bài học

Trong Clean Architecture, **Dependency Rule** yêu cầu các phụ thuộc trong mã nguồn hướng vào phía chính sách nghiệp vụ. Tuy vậy, use case vẫn phải đọc dữ liệu từ database, gửi thông báo, gọi cổng thanh toán hoặc truy cập các hệ thống bên ngoài. Làm sao có thể **gọi ra ngoài khi chạy** mà không để **mã của phía trong phụ thuộc vào phía ngoài**?

Câu trả lời là đặt một **interface mô tả nhu cầu của chính sách ở phía trong**, để thành phần hạ tầng phía ngoài triển khai interface đó. Use case gọi qua interface; ở điểm khởi động ứng dụng (*composition root*), ta truyền đối tượng adapter cụ thể vào use case. Cách tổ chức này là một ứng dụng của nguyên lý **Dependency Inversion Principle (DIP)**.

Sau bài học, người học có thể:

- Phân biệt **hướng gọi lúc chạy (runtime control flow)** với **hướng phụ thuộc mã nguồn (source-code dependency)**.
- Thiết kế **outbound port** bằng ngôn ngữ nghiệp vụ và đặt nó trong tầng chính sách sử dụng port.
- Tạo adapter triển khai port để truy cập database hoặc dịch vụ bên ngoài, rồi nối chúng tại composition root.
- Kiểm thử use case bằng fake mà không cần khởi động HTTP server, database hay framework.
- Phát hiện các trường hợp vi phạm Dependency Rule khi tái cấu trúc ứng dụng.

## 2. Vấn đề: nghiệp vụ cần hạ tầng nhưng không nên bị hạ tầng chi phối

Giả sử nền tảng học tập có quy trình **kích hoạt quyền truy cập khóa học**:

1. Đọc thông tin ghi danh (*enrollment*) bằng mã định danh.
2. Chỉ cho phép kích hoạt khi ghi danh ở trạng thái **pending** và điểm cuối khóa đạt tối thiểu **80/100**.
3. Cập nhật trạng thái thành **active**.
4. Gửi thông báo kích hoạt cho học viên.

Một cách viết gắn chặt chính sách với chi tiết kỹ thuật:

~~~ts
// Minh họa cách tổ chức vi phạm hướng phụ thuộc mong muốn.
import { PrismaClient } from "@prisma/client";
import { SmtpMailer } from "../infrastructure/smtp-mailer";

export async function activateEnrollment(id: string) {
  const db = new PrismaClient();
  const mailer = new SmtpMailer();
  const row = await db.enrollment.findUnique({ where: { id } });

  if (!row || row.status !== "pending" || row.finalScore < 80) {
    throw new Error("NOT_ELIGIBLE");
  }
  await db.enrollment.update({
    where: { id },
    data: { status: "active" },
  });
  await mailer.send(row.studentEmail, "Quyền truy cập đã được kích hoạt");
}
~~~

Ví dụ trên làm use case import trực tiếp ORM và dịch vụ email, tự quản lý kết nối, đồng thời chứa chính sách nghiệp vụ. Khi viết bài kiểm thử cho ngưỡng điểm **80**, người phát triển có thể phải giả lập API của Prisma và SMTP. Khi thay cơ sở dữ liệu hoặc công cụ gửi email, file use case cũng phải sửa.

Điều cần thay đổi là **hướng phụ thuộc ở cấp mã nguồn**, không phải loại bỏ nhu cầu sử dụng database hay email.

## 3. Hai chiều thường bị nhầm lẫn

### 3.1. Luồng gọi thực tế vẫn đi ra hạ tầng

Khi người dùng gửi yêu cầu, use case phải nhờ adapter truy xuất dữ liệu. Sau khi kiểm tra quy tắc, use case lại nhờ adapter ghi thay đổi và gửi thông báo. Đó là **luồng điều khiển lúc chạy**:

~~~mermaid
sequenceDiagram
    participant Controller as HTTP controller
    participant UseCase as ActivateEnrollment
    participant Repository as Repository adapter
    participant DB as Database
    participant Notifier as Email adapter

    Controller->>UseCase: execute({ enrollmentId })
    UseCase->>Repository: getById(id), qua interface
    Repository->>DB: SELECT
    DB-->>Repository: Bản ghi
    Repository-->>UseCase: Enrollment
    Note over UseCase: Kiểm tra chính sách kích hoạt
    UseCase->>Repository: save(activated), qua interface
    Repository->>DB: UPDATE
    UseCase->>Notifier: sendActivation(message), qua interface
    UseCase-->>Controller: Kết quả nghiệp vụ
~~~

Trong sơ đồ, use case gọi ra phía ngoài là bình thường. **Dependency Rule không cấm lời gọi runtime đi ra ngoài**.

### 3.2. Phụ thuộc mã nguồn phải hướng vào chính sách

Vấn đề của Clean Architecture là **file hoặc module nào phải biết kiểu và import định nghĩa từ module nào**. Sau khi áp dụng DIP:

~~~mermaid
flowchart TB
    subgraph Outside["Vòng ngoài: framework và adapter"]
      Controller["HTTP controller"]
      SqlAdapter["PrismaEnrollmentRepository"]
      EmailAdapter["SmtpAccessNoticeSender"]
      Root["Composition root"]
    end
    subgraph Inside["Vòng trong: chính sách"]
      UC["ActivateEnrollment use case"]
      Ports["EnrollmentRepository<br/>AccessNoticeSender (interfaces)"]
      Domain["Enrollment + activateByPolicy"]
    end

    Controller -->|"import, gọi"| UC
    UC -->|"phụ thuộc"| Ports
    UC -->|"phụ thuộc"| Domain
    SqlAdapter -->|"implements / import type"| Ports
    EmailAdapter -->|"implements / import type"| Ports
    Root --> UC
    Root --> SqlAdapter
    Root --> EmailAdapter
~~~

Adapter phải biết interface mà nó triển khai, trong khi interface **không biết tên hoặc công nghệ của adapter**. Ví dụ, core chỉ yêu cầu một thao tác **getById** và **save**; còn lớp bên ngoài có thể dùng Prisma/PostgreSQL hôm nay và một API khác ngày mai.

Điểm phân biệt:

| Câu hỏi | Lúc chạy (*runtime*) | Lúc biên dịch / tổ chức mã (*source dependency*) |
| --- | --- | --- |
| Ai khởi phát thao tác đọc ghi? | Use case gọi phương thức trên đối tượng đã được truyền vào | Use case chỉ biết kiểu interface trong core |
| Ai thực hiện I/O thật? | Adapter dùng database, email hoặc hệ thống ngoài | Adapter phụ thuộc vào interface của core |
| Ai chọn implementation? | Composition root gắn adapter với use case | Composition root được phép import cả hai phía |
| Điều gì phải tuân theo Dependency Rule? | Không bắt buộc mọi lời gọi đều đi vào trong | **Mọi tham chiếu mã nguồn giữa các vòng phải hướng vào trong** |

Đây chính là ý tưởng **đảo chiều phụ thuộc**: thay vì viết **use case → thư viện database**, ta có **use case → interface do use case sở hữu ← adapter database**. Tại runtime, lời gọi vẫn đến adapter database.

## 4. Quyền sở hữu interface: ai cần hành vi thì định nghĩa hợp đồng

Một **outbound port** là interface cho một khả năng bên ngoài mà use case cần. Nên đặt port trong **tầng ứng dụng/chính sách có nhu cầu sử dụng nó**, không đặt nó vào package ORM, SMTP hay một module chỉ gồm implementation hạ tầng.

Ví dụ:

~~~text
src/
  core/
    domain/
      enrollment.ts                  # Entity và chính sách nghiệp vụ
    use-cases/
      activate-enrollment.ts         # Use case + outbound ports do core sở hữu
  adapters/
    persistence/
      prisma-enrollment-repository.ts
    notification/
      smtp-access-notice-sender.ts
  bootstrap/
    main.ts                          # Composition root
test/
  activate-enrollment.test.ts
~~~

Trong dự án lớn, các port có thể tách thành file riêng như **core/ports/enrollment-repository.ts**. Chỗ đặt file có thể khác nhau, nhưng **quyền sở hữu hợp đồng và hướng import không thay đổi**.

### 4.1. Hợp đồng diễn đạt nhu cầu nghiệp vụ

Một port tốt cần trả lời: “use case cần làm gì và nhận lại điều gì?” thay vì “ORM đang cung cấp phương thức nào?”.

**Nên:**

~~~ts
interface EnrollmentRepository {
  getById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}
~~~

**Tránh:**

~~~ts
// Đừng đưa chi tiết của ORM vào chữ ký interface thuộc core.
interface EnrollmentRepository {
  findUnique(args: Prisma.EnrollmentFindUniqueArgs):
    Prisma.Prisma__EnrollmentClient<unknown>;
}
~~~

Ví dụ thứ hai khiến chính sách phụ thuộc vào kiểu và API của Prisma dù đã dùng từ khóa **interface**. Chỉ thêm interface chưa đủ; hợp đồng cần được định nghĩa bằng kiểu nghiệp vụ hoặc DTO trung lập với hạ tầng.

Nên chú ý ba điểm khi thiết kế port:

1. **Đặt tên theo nhu cầu use case:** getById, save, sendActivation; tránh phơi bày các thao tác nội bộ như rawQuery, sessionFactory hoặc tên endpoint cụ thể.
2. **Định nghĩa ngữ nghĩa:** khi không tìm thấy trả null hay ném lỗi, save hoàn thành nghĩa là gì, có cần bảo đảm chống ghi đè đồng thời hay không.
3. **Giữ phạm vi nhỏ:** một use case chỉ cần đọc và lưu enrollment thì không nhất thiết phụ thuộc vào một repository khổng lồ với hàng chục phương thức.

Đặt port ở tầng application không có nghĩa phải đưa mọi yêu cầu I/O vào entity. **Entity và chính sách miền thuần** nên giữ độc lập khỏi cả những port nếu không cần chúng; use case chịu trách nhiệm điều phối qua ranh giới đó.

## 5. Ví dụ TypeScript: use case gọi ra ngoài qua port của core

### 5.1. Domain: entity và quy tắc kích hoạt

File minh họa **src/core/domain/enrollment.ts**:

~~~ts
export type Enrollment = Readonly<{
  id: string;
  studentEmail: string;
  status: "pending" | "active" | "revoked";
  finalScore: number;
}>;

export class BusinessError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

// Hàm chính sách thuần: không import ORM, email SDK hoặc HTTP.
export function activateByPolicy(enrollment: Enrollment): Enrollment {
  if (enrollment.status !== "pending") {
    throw new BusinessError("ENROLLMENT_NOT_PENDING");
  }
  if (!Number.isInteger(enrollment.finalScore) ||
      enrollment.finalScore < 0 || enrollment.finalScore > 100) {
    throw new BusinessError("INVALID_FINAL_SCORE");
  }
  if (enrollment.finalScore < 80) {
    throw new BusinessError("SCORE_TOO_LOW");
  }

  return { ...enrollment, status: "active" };
}
~~~

Hàm **activateByPolicy** nhận trạng thái miền và trả về trạng thái miền mới. Nó không đọc SQL, không gửi email và không sửa đối tượng đầu vào. Vì vậy có thể kiểm thử quy tắc này bằng dữ liệu thuần, không cần fake nào.

### 5.2. Application: use case và hai outbound port

File minh họa **src/core/use-cases/activate-enrollment.ts**:

~~~ts
import {
  activateByPolicy,
  BusinessError,
  type Enrollment,
} from "../domain/enrollment";

// Port truy xuất dữ liệu: use case định nghĩa những thao tác mình cần.
export interface EnrollmentRepository {
  getById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

// Port cho tác động bên ngoài: gửi thông báo, không biết SMTP.
export interface AccessNoticeSender {
  sendActivation(message: {
    enrollmentId: string;
    recipientEmail: string;
  }): Promise<void>;
}

export type ActivateEnrollmentCommand = Readonly<{
  enrollmentId: string;
}>;

export class ActivateEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly notices: AccessNoticeSender,
  ) {}

  async execute(
    command: ActivateEnrollmentCommand,
  ): Promise<{ enrollmentId: string; status: "active" }> {
    const enrollment = await this.enrollments.getById(command.enrollmentId);
    if (!enrollment) {
      throw new BusinessError("ENROLLMENT_NOT_FOUND");
    }

    const activated = activateByPolicy(enrollment);
    await this.enrollments.save(activated);
    await this.notices.sendActivation({
      enrollmentId: activated.id,
      recipientEmail: activated.studentEmail,
    });

    return { enrollmentId: activated.id, status: "active" };
  }
}
~~~

Chú ý:

- **ActivateEnrollment** chỉ import mã miền cùng tầng hoặc phía trong. Nó không import **PrismaClient**, **SmtpMailer**, HTTP request/response hay dependency injection framework.
- Hai interface nằm ở core vì **core sở hữu yêu cầu**: “tìm/lưu một Enrollment” và “thông báo đã kích hoạt”.
- Constructor injection là TypeScript thông thường. Use case không cần biết container DI đang dùng là gì, thậm chí không cần container.
- Kiểu đầu vào **ActivateEnrollmentCommand** và đầu ra là dữ liệu ứng dụng, không phải HTTP status hoặc bản ghi ORM.
- Port nêu rõ tác động bên ngoài nhưng không quy định nhà cung cấp; adapter có trách nhiệm chuyển đổi dữ liệu và lỗi của công nghệ cụ thể.

**Lưu ý về độ tin cậy:** Đoạn mã minh họa lưu trạng thái trước rồi gửi email. Nếu gửi email thất bại, ghi danh **đã active** nhưng execute có thể ném lỗi. Đây là một vấn đề tính nhất quán giữa database và hệ thống bên ngoài, không được Dependency Rule tự động giải quyết. Ở hệ thống thực, có thể dùng **transactional outbox**: lưu trạng thái và sự kiện cần thông báo trong cùng transaction, sau đó worker gửi thông báo có retry/idempotency. Cần xác định rõ hợp đồng thành công/thất bại, đặc biệt khi client thử lại.

### 5.3. Infrastructure: adapter phụ thuộc vào port phía trong

Ví dụ một adapter dùng Prisma. File minh họa **src/adapters/persistence/prisma-enrollment-repository.ts**:

~~~ts
import type { PrismaClient } from "@prisma/client";
import type { Enrollment } from "../../core/domain/enrollment";
import type { EnrollmentRepository } from
  "../../core/use-cases/activate-enrollment";

function parseStatus(value: string): Enrollment["status"] {
  if (value === "pending" || value === "active" || value === "revoked") {
    return value;
  }
  throw new Error("UNSUPPORTED_ENROLLMENT_STATUS");
}

export class PrismaEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly db: PrismaClient) {}

  async getById(id: string): Promise<Enrollment | null> {
    const row = await this.db.enrollment.findUnique({ where: { id } });
    if (!row) return null;

    return {
      id: row.id,
      studentEmail: row.studentEmail,
      status: parseStatus(row.status),
      finalScore: row.finalScore,
    };
  }

  async save(enrollment: Enrollment): Promise<void> {
    await this.db.enrollment.update({
      where: { id: enrollment.id },
      data: { status: enrollment.status },
    });
  }
}
~~~

Ví dụ giả sử schema Prisma có model **enrollment** cùng các trường tương ứng. Khi tích hợp vào dự án, tên model, kiểu enum và quy tắc lưu cần điều chỉnh theo schema thực. **Điểm quan trọng là hướng import:** adapter import type từ core, còn core hoàn toàn không import adapter hoặc Prisma. Hàm **parseStatus** còn cho thấy công việc chuyển đổi/kiểm tra dữ liệu thuộc adapter, thay vì ép core hiểu một kiểu của database.

Adapter gửi thông báo có cùng hướng phụ thuộc. File minh họa **src/adapters/notification/smtp-access-notice-sender.ts**:

~~~ts
import type { AccessNoticeSender } from
  "../../core/use-cases/activate-enrollment";

// Hợp đồng nội bộ của adapter với thư viện gửi email thực tế.
type MailClient = {
  send(input: {
    to: string;
    subject: string;
    text: string;
  }): Promise<void>;
};

export class SmtpAccessNoticeSender implements AccessNoticeSender {
  constructor(private readonly mail: MailClient) {}

  async sendActivation(message: {
    enrollmentId: string;
    recipientEmail: string;
  }): Promise<void> {
    await this.mail.send({
      to: message.recipientEmail,
      subject: "Quyền học tập đã được kích hoạt",
      text: "Ghi danh " + message.enrollmentId +
        " đã được kích hoạt thành công.",
    });
  }
}
~~~

Nếu sau này chuyển từ SMTP sang API email của nhà cung cấp khác, chỉ adapter và phần lắp ghép liên quan cần thay đổi khi hợp đồng **AccessNoticeSender** không đổi.

### 5.4. Composition root: nối port với implementation

Tại nơi khởi động ứng dụng, mã tầng ngoài được phép biết cả use case và adapter:

~~~ts
// Pseudocode trong bootstrap/main.ts; dbClient và mailClient
// là các dependency đã được khởi tạo ở tầng ngoài.
const enrollmentRepository = new PrismaEnrollmentRepository(dbClient);
const noticeSender = new SmtpAccessNoticeSender(mailClient);

const activateEnrollment = new ActivateEnrollment(
  enrollmentRepository,
  noticeSender,
);

// Controller được truyền use case, không tự tạo PrismaClient.
const controller = new ActivateEnrollmentHttpController(activateEnrollment);
router.post("/enrollments/activate", controller.handle);
~~~

Composition root chọn và cấu hình implementation, sau đó đưa các đối tượng đã tạo vào constructor. **DIP không có nghĩa là phải dùng một DI framework**. Một hàm khởi tạo thuần cũng đủ để nối dependency. Chỉ ở đây mới cần biết tên các adapter cụ thể.

## 6. Kiểm thử mà không cần khởi động hạ tầng

Vì use case phụ thuộc vào interface, test có thể cung cấp những implementation trong bộ nhớ:

File minh họa **test/activate-enrollment.test.ts**, sử dụng Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import type { Enrollment } from "../src/core/domain/enrollment";
import {
  ActivateEnrollment,
  type AccessNoticeSender,
  type EnrollmentRepository,
} from "../src/core/use-cases/activate-enrollment";

const eligible: Enrollment = {
  id: "enr-1",
  studentEmail: "learner@example.test",
  status: "pending",
  finalScore: 86,
};

class FakeEnrollments implements EnrollmentRepository {
  private readonly rows = new Map<string, Enrollment>();
  saveCalls = 0;

  constructor(...initial: Enrollment[]) {
    for (const enrollment of initial) {
      this.rows.set(enrollment.id, { ...enrollment });
    }
  }

  async getById(id: string): Promise<Enrollment | null> {
    const value = this.rows.get(id);
    return value ? { ...value } : null;
  }

  async save(enrollment: Enrollment): Promise<void> {
    this.rows.set(enrollment.id, { ...enrollment });
    this.saveCalls += 1;
  }

  snapshot(id: string): Enrollment | null {
    const value = this.rows.get(id);
    return value ? { ...value } : null;
  }
}

class FakeNotices implements AccessNoticeSender {
  readonly sent: Array<{
    enrollmentId: string;
    recipientEmail: string;
  }> = [];

  async sendActivation(message: {
    enrollmentId: string;
    recipientEmail: string;
  }): Promise<void> {
    this.sent.push({ ...message });
  }
}

function fixture(...initial: Enrollment[]) {
  const enrollments = new FakeEnrollments(...initial);
  const notices = new FakeNotices();
  return {
    enrollments,
    notices,
    useCase: new ActivateEnrollment(enrollments, notices),
  };
}

describe("ActivateEnrollment", () => {
  it("kích hoạt và yêu cầu gửi thông báo khi đạt điều kiện", async () => {
    const { enrollments, notices, useCase } = fixture(eligible);

    await expect(useCase.execute({ enrollmentId: "enr-1" }))
      .resolves.toEqual({ enrollmentId: "enr-1", status: "active" });

    expect(enrollments.snapshot("enr-1")?.status).toBe("active");
    expect(enrollments.saveCalls).toBe(1);
    expect(notices.sent).toEqual([{
      enrollmentId: "enr-1",
      recipientEmail: "learner@example.test",
    }]);
  });

  it("từ chối điểm thấp và không tạo tác động bên ngoài", async () => {
    const { enrollments, notices, useCase } = fixture({
      ...eligible,
      finalScore: 79,
    });

    await expect(useCase.execute({ enrollmentId: "enr-1" }))
      .rejects.toThrow("SCORE_TOO_LOW");

    expect(enrollments.saveCalls).toBe(0);
    expect(notices.sent).toEqual([]);
  });

  it("từ chối trạng thái không hợp lệ", async () => {
    const { enrollments, notices, useCase } = fixture({
      ...eligible,
      status: "active",
    });

    await expect(useCase.execute({ enrollmentId: "enr-1" }))
      .rejects.toThrow("ENROLLMENT_NOT_PENDING");

    expect(enrollments.saveCalls).toBe(0);
    expect(notices.sent).toEqual([]);
  });

  it("báo không tồn tại và không thực hiện ghi hay gửi", async () => {
    const { enrollments, notices, useCase } = fixture();

    await expect(useCase.execute({ enrollmentId: "unknown" }))
      .rejects.toThrow("ENROLLMENT_NOT_FOUND");

    expect(enrollments.saveCalls).toBe(0);
    expect(notices.sent).toEqual([]);
  });
});
~~~

Bài kiểm thử trên chạy bằng **npx vitest run test/activate-enrollment.test.ts** trong một dự án TypeScript đã cài Vitest. Nó không cần khởi tạo Prisma, mở kết nối database hay kết nối máy chủ SMTP. Những fake chỉ mô phỏng **hợp đồng do core định nghĩa**, vì vậy kích thước nhỏ và dễ kiểm soát.

Có ba khía cạnh cần kiểm tra:

- **Kết quả:** use case trả trạng thái active khi đạt điều kiện và ném lỗi khi không đạt.
- **Tác động qua port:** chỉ gọi save và sendActivation đối với trường hợp hợp lệ.
- **Độc lập đầu vào:** fake trả bản sao dữ liệu; test quan sát kết quả được save, không vô tình phụ thuộc vào việc cùng giữ tham chiếu một object.

Không nên suy ra rằng fake chứng minh một SQL adapter hoặc SMTP adapter hoạt động chính xác. Thử kết nối, ánh xạ dữ liệu, câu lệnh UPDATE, timeout và hợp đồng với nhà cung cấp thuộc **integration test / contract test**; luồng người dùng qua HTTP/UI thuộc **end-to-end test**.

## 7. Một số tình huống thiết kế port cần cân nhắc

| Tình huống | Thiết kế theo Dependency Rule | Lưu ý |
| --- | --- | --- |
| Use case cần dữ liệu đơn hàng | Interface **OrderReader/OrderRepository** ở core | Không trả model gắn annotation hoặc kiểu ORM |
| Use case cần thực hiện thanh toán | Interface **PaymentGateway** ở core | Xác định idempotency, trạng thái giao dịch và cách chuyển lỗi |
| Use case cần biết thời gian hiện tại | Interface **Clock** hoặc hàm cung cấp thời gian ở core | Test dùng đồng hồ cố định, không phụ thuộc giờ máy |
| Use case cần gửi email/đẩy sự kiện | Interface **Notifier/EventPublisher** ở core | Xác định việc gửi đồng bộ hay thông qua outbox |
| Use case cần trả dữ liệu cho web/mobile | Trả output DTO trung lập hoặc gọi output boundary ở core | Presenter/controller phía ngoài chuyển sang JSON/ViewModel |
| Có nhiều adapter database | Mỗi adapter triển khai cùng hợp đồng cần thiết | Contract test giúp phát hiện lệch ngữ nghĩa giữa adapter |

### 7.1. Cùng nguyên tắc với output boundary / presenter

Một số biến thể Clean Architecture, đặc biệt theo cách mô tả *Input/Output Boundary*, để use case gọi interface của **output port/presenter**:

~~~ts
// Interface định nghĩa trong lớp use case
interface ActivationOutputBoundary {
  presentSuccess(output: { enrollmentId: string }): void;
  presentFailure(output: { code: string }): void;
}

// Use case gọi outputBoundary.presentSuccess(...) tại runtime.
// Presenter ngoài triển khai interface và chuyển output thành ViewModel.
~~~

Use case gọi một đối tượng presenter ở vòng ngoài, nhưng **interface presenter vẫn được khai báo ở vòng trong**. Vì vậy, hướng gọi và hướng phụ thuộc vẫn khác nhau như với repository. Tuy nhiên, nếu use case chỉ cần trả một DTO đơn giản như ví dụ chính, không bắt buộc phải thêm interface presenter.

### 7.2. Port không bắt buộc đồng nghĩa với mock

Port là **ranh giới kiến trúc**; fake, stub và mock chỉ là những cách triển khai phục vụ kiểm thử:

- **Stub:** trả dữ liệu chuẩn bị trước, chẳng hạn repository trả Enrollment có finalScore = 86.
- **Fake:** lưu trạng thái đơn giản nhưng hoạt động được, chẳng hạn repository dùng Map.
- **Mock/spy:** ghi nhận lời gọi quan trọng để kiểm tra tương tác bên ngoài, chẳng hạn số lần yêu cầu gửi thông báo.

Không nên tạo port chỉ để “mock được một class”. Port hữu ích khi nó thể hiện một phụ thuộc mà core cần kiểm soát, đặc biệt đối với I/O, thời gian, sinh ID hoặc dịch vụ bên thứ ba. Một hàm tính điểm thuần thường không cần interface riêng.

## 8. Lỗi thường gặp và cách nhận diện

### Lỗi 1: Interface tồn tại nhưng ở sai phía

~~~text
core/use-case.ts  -->  infrastructure/repository-interface.ts
                                    ^
infrastructure/prisma-repository.ts-+
~~~

Dù use case chỉ import interface, interface vẫn thuộc module hạ tầng. Điều này **chưa đảo chiều phụ thuộc**: core vẫn phải tham chiếu phía ngoài. Hãy chuyển hợp đồng cần thiết vào core và để adapter import ngược vào core.

### Lỗi 2: Port làm lộ dữ liệu/kiểu của thư viện ngoài

Trả về **PrismaPromise**, **ResultSet**, **HttpResponse** hoặc DTO gắn với SDK từ port có thể kéo phụ thuộc hạ tầng vào chính sách. Adapter nên chuyển đổi chúng sang entity/DTO trung lập. Cũng cần tránh đưa các ngoại lệ cụ thể của database ra toàn bộ use case nếu chúng không thuộc hợp đồng ứng dụng.

### Lỗi 3: Core dùng service locator để tự lấy implementation

~~~ts
// Sai hướng: use case phải biết container và tên adapter.
const repository = globalContainer.resolve("PrismaEnrollmentRepository");
~~~

Cách này chuyển phụ thuộc từ import trực tiếp sang phụ thuộc cấu hình runtime nhưng vẫn khiến core gắn với cơ chế lấy service và tên hạ tầng. Dùng **constructor injection**, còn composition root thực hiện resolve và lắp ghép.

### Lỗi 4: Cho rằng đảo chiều phụ thuộc tự giải quyết transaction

Các interface không tự bảo đảm tính nguyên tử, nhất quán hoặc retry. Chẳng hạn **save rồi gửi email** có thể thành công một phần. Khi nghiệp vụ yêu cầu nhiều thay đổi xảy ra cùng nhau, hãy thiết kế hợp đồng transaction/UnitOfWork hoặc outbox phù hợp và kiểm tra tính chất đó với hạ tầng thực.

### Lỗi 5: Phụ thuộc vòng hoặc abstraction quá rộng

Nếu **core → adapters → core**, thiết kế đã tạo vòng phụ thuộc và có nguy cơ vi phạm Dependency Rule. Nếu một interface chứa tất cả thao tác của database, use case bị phụ thuộc vào quá nhiều khả năng không dùng đến. Dùng port nhỏ theo nhu cầu của ca sử dụng và xây dựng quy tắc kiểm tra import giữa module.

## 9. Tái cấu trúc và xác minh hướng phụ thuộc

Khi tách một hệ thống hiện có thành Clean Architecture, thực hiện theo thứ tự:

1. **Xác định quyết định nghiệp vụ**: điều kiện, bất biến, dữ liệu đầu vào/đầu ra của ca sử dụng; trích thành entity hoặc chính sách thuần.
2. **Liệt kê các lời gọi đi ra ngoài**: repository, API, email, clock, payment gateway, message bus. Mỗi lời gọi cần một hợp đồng tương ứng nếu core đang phụ thuộc chi tiết kỹ thuật.
3. **Đặt port tại phía sở hữu nhu cầu**: các interface và DTO chỉ nêu điều use case cần, không dùng kiểu ORM/SDK.
4. **Đưa phần I/O vào adapter**: adapter triển khai port, chuyển đổi dữ liệu và những lỗi kỹ thuật; thay import của core bằng interface.
5. **Nối tại composition root**: khởi tạo implementation cụ thể và truyền qua constructor cho use case.
6. **Kiểm thử theo tầng**: unit/use-case test với fake, adapter integration test với hạ tầng phù hợp; kiểm tra quy tắc import module để ngăn phụ thuộc ngược xuất hiện trở lại.

Ví dụ có thể kiểm tra bằng quy tắc tĩnh: **core/** không được import bất cứ thứ gì từ **adapters/**, **bootstrap/** hoặc SDK infrastructure. Có thể cấu hình ESLint boundaries hoặc công cụ phân tích dependency graph để kiểm tra tự động trong CI; lựa chọn công cụ tùy hệ sinh thái.

### Câu hỏi tự kiểm tra

1. Nếu thay Prisma bằng SQL thuần, những file nào cần thay đổi? **Use case và entity có cần sửa không?**
2. Nếu cần chạy bài test ngưỡng điểm 80 mà không có database/email, có thể khởi tạo use case chỉ từ fake không?
3. Nếu interface repository nằm trong module infrastructure còn use case import interface đó, Dependency Rule đã được thỏa mãn chưa?
4. Nếu use case gọi adapter ở runtime, điều đó có tự động vi phạm Dependency Rule không?
5. Nếu email thất bại sau khi lưu thành công, port hay một transaction/outbox cần thay đổi để đáp ứng cam kết nghiệp vụ?

**Gợi ý đáp án:** (1) lý tưởng chỉ adapter và composition root thay đổi; (2) có, như test ở mục 6; (3) chưa, vì hướng import vẫn đi ra; (4) không, khi kiểu phụ thuộc vẫn do vòng trong sở hữu; (5) cần làm rõ ngữ nghĩa và giải quyết tính nhất quán, không thể chỉ đảo chiều import.

## 10. Kết luận

Trong Clean Architecture, **lời gọi ra ngoài không đồng nghĩa với phụ thuộc mã nguồn ra ngoài**. Use case vẫn cần database, email và hệ thống ngoài, nhưng chỉ nên biết những **interface do phía chính sách sở hữu**. Adapter bên ngoài thực hiện các hợp đồng ấy; composition root chọn implementation; kiểm thử thay adapter bằng fake để xác minh logic cốt lõi mà không cần chạy hạ tầng.

Đây là cách thực hành Dependency Rule và Dependency Inversion để tách **chính sách nghiệp vụ** khỏi **giao diện, cơ sở dữ liệu và framework**. Lợi ích không nằm ở việc thêm thật nhiều lớp interface, mà ở việc đặt đúng ranh giới phụ thuộc: khi chi tiết kỹ thuật thay đổi, quy tắc và use case vẫn có thể giữ nguyên, dễ kiểm thử và dễ tái cấu trúc hơn.
