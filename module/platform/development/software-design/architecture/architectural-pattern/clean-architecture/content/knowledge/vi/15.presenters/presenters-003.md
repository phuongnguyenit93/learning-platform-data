# Triển khai output boundary mà không để use case phụ thuộc giao diện

## 1. Vấn đề cần giải quyết

Trong một nền tảng học tập, Use Case **tra cứu đăng ký khóa học** có thể trả về mã đăng ký, trạng thái, số tiền phải đóng và thời điểm tạo. Ứng dụng web muốn hiển thị JSON có mã HTTP; ứng dụng CLI muốn in văn bản; giao diện tiếng Việt có thể cần nhãn “Đã xác nhận” và tiền tệ dạng “350.000 đ”.

Nếu Use Case trực tiếp gọi **res.status(200).json(...)**, dựng HTML, sử dụng component React hoặc định dạng giá tiền theo thiết bị, nó phải thay đổi mỗi khi giao diện hay framework thay đổi. Chính sách nghiệp vụ bị ràng buộc vào chi tiết trình bày ở lớp ngoài.

**Presenter** trong Clean Architecture là một **output adapter** biến kết quả của Use Case thành mô hình phù hợp cho nơi tiêu thụ. **Output boundary** là hợp đồng do lớp **Application/Use Case** sở hữu để giao kết quả ra ngoài mà không phải biết Presenter được cài đặt như thế nào.

Ý tưởng trung tâm:

> Use Case biết **kết quả nghiệp vụ nào cần công bố**; Presenter biết **biểu diễn kết quả đó cho một kênh giao tiếp như thế nào**.

Trong bài học này, ta thiết kế output boundary cho **GetEnrollment**, rồi triển khai **HTTP Presenter** và **CLI Presenter** dùng chung một Use Case. Bài học đồng thời chỉ ra cách tách Response Model khỏi View Model, giữ dữ liệu nhạy cảm ở trong ranh giới thích hợp và kiểm thử hướng phụ thuộc theo **Dependency Rule**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích quan hệ giữa **Use Case, Output Boundary, Presenter và View Model**.
2. Phân biệt output boundary dành cho trình bày với output port dành cho lưu trữ, thanh toán hoặc thông báo.
3. Định nghĩa hợp đồng Presenter ở phía Application mà không import web framework hoặc UI component.
4. Triển khai Presenter cho HTTP JSON và CLI bằng cùng một Response Model.
5. Phân biệt lỗi nghiệp vụ, lỗi ứng dụng và mã lỗi HTTP; bảo vệ dữ liệu trước khi công bố.
6. Tránh lỗi sử dụng Presenter có trạng thái dùng chung giữa các request đồng thời.
7. Viết unit test cho Use Case, Presenter và HTTP Controller mà không khởi tạo database.

## 2. Mỗi thành phần giữ một trách nhiệm

| Thành phần | Câu hỏi cần trả lời | Ví dụ trong bài | Không nên biết |
| --- | --- | --- | --- |
| **Domain Entity** | Trạng thái và bất biến nghiệp vụ là gì? | Enrollment có trạng thái PENDING/CONFIRMED và số tiền VND hợp lệ | HTTP, JSON, CSS, Prisma |
| **Use Case / Interactor** | Để đáp ứng mục tiêu tra cứu phải làm những gì? | Lấy đăng ký trong phạm vi được phép rồi tạo Response Model | res.status, HTML, CLI stdout |
| **Input Boundary** | Thế giới ngoài có thể yêu cầu ứng dụng làm gì? | GetEnrollmentInputBoundary.execute | Express Request |
| **Output Boundary** | Use Case có thể chuyển kết quả nào cho lớp ngoài? | presentFound, presentNotFound | Response object, DOM hoặc logger framework |
| **Presenter** | Biểu diễn kết quả ứng dụng cho một kênh nào? | HttpGetEnrollmentPresenter, CliGetEnrollmentPresenter | SQL, quyết định quyền xem dữ liệu |
| **View Model / Output DTO** | Người dùng hoặc client nhận cấu trúc gì? | JSON có nhãn trạng thái và số tiền định dạng | Bản ghi ORM đầy đủ |
| **Controller** | Chuyển request giao thức thành input Use Case thế nào? | Đọc route param, danh tính đã xác minh, gọi execute | Chi tiết repository |
| **Repository Adapter** | Đọc dữ liệu bằng cơ chế kỹ thuật nào? | PrismaEnrollmentReader | Express Response |
| **Composition Root** | Lắp các implementation và quản lý lifecycle ra sao? | Tạo repository, Use Case, controller, presenter theo request | Bất biến nghiệp vụ |

Presenter không phải một “service biết tất cả”. Nó xử lý **representation**, không xử lý quyền truy cập dữ liệu, truy vấn SQL, xác nhận thanh toán hay sửa Entity. **Use Case** cũng không nên tự thêm các trường chỉ phục vụ UI như màu nhãn, HTML fragment, đường dẫn trang hoặc HTTP status.

### 2.1. Các loại dữ liệu thường bị trộn lẫn

Giả sử đăng ký có các trường:

- Dữ liệu nghiệp vụ: enrollmentId, courseId, status, amountDueVnd, createdAtUtcIso.
- Dữ liệu quản lý nội bộ: tenantId, learnerId, internalNotes, fraudFlag, version.
- Dữ liệu trình bày: statusLabel, amountDisplay, localDateDisplay, HTTP status.

**Domain Model** có thể cần dữ liệu nội bộ để bảo vệ bất biến. **Response Model** chỉ chứa những dữ kiện Use Case được phép công bố. **View Model** có thể bổ sung nhãn, định dạng hoặc cấu trúc JSON dành riêng cho kênh giao tiếp.

Không nên biến Domain Entity thành một JSON response mặc định chỉ vì hai cấu trúc hiện có nhiều trường giống nhau.

## 3. Dependency Rule và vị trí của Output Boundary

Trong sơ đồ sau, **A → B** nghĩa là **mã nguồn A import hoặc tham chiếu hợp đồng B**, không phải thứ tự gọi hàm tại runtime.

~~~mermaid
flowchart TB
  subgraph FRAMEWORK["Lớp ngoài: Interface Adapters / Frameworks"]
    HTTP["HTTP Controller"]
    HTTPP["HTTP Presenter"]
    CLIP["CLI Presenter"]
    DB["Prisma Enrollment Reader"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application / Use Cases"]
    INPUT["GetEnrollment Input Boundary"]
    INTERACTOR["GetEnrollment Interactor"]
    OUTPUT["GetEnrollment Output Boundary"]
    READER["EnrollmentReader Port"]
    RESPONSE["GetEnrollment Response Model"]
  end
  subgraph DOMAIN["Domain"]
    E["Enrollment Entity"]
  end
  HTTP --> INPUT
  HTTP --> HTTPP
  HTTPP --> OUTPUT
  HTTPP --> RESPONSE
  CLIP --> OUTPUT
  CLIP --> RESPONSE
  INTERACTOR --> INPUT
  INTERACTOR --> OUTPUT
  INTERACTOR --> READER
  INTERACTOR --> E
  OUTPUT --> RESPONSE
  READER --> E
  DB --> READER
  DB --> E
  ROOT --> HTTP
  ROOT --> HTTPP
  ROOT --> CLIP
  ROOT --> INTERACTOR
  ROOT --> DB
~~~

Điều này có nghĩa:

- **Application định nghĩa** Output Boundary và Response Model vì Use Case là phía cần gửi kết quả.
- **Presenter triển khai** Output Boundary, có quyền biết kiểu dữ liệu và framework trình bày.
- **Interactor chỉ tham chiếu** interface Output Boundary, không import implementation HTTP/CLI.
- **Repository adapter** hiện thực cổng đọc dữ liệu do phía trong định nghĩa.
- **Composition root** lắp các implementation ở lớp ngoài; nơi này có thể biết cả Application lẫn adapter.

Khi chạy, Interactor gọi presentFound và đối tượng nhận lời gọi thực tế là HttpGetEnrollmentPresenter. **Luồng điều khiển** từ phía trong đi ra ngoài nhưng **hướng phụ thuộc mã nguồn** vẫn hướng vào abstraction phía trong. Đây là cách **Dependency Inversion** bảo vệ Dependency Rule.

### 3.1. Phân biệt Output Boundary với Outbound Port

Thuật ngữ **output port** thường được dùng theo hai cách:

| Thuật ngữ trong ngữ cảnh | Ai hiện thực? | Trách nhiệm |
| --- | --- | --- |
| **Output Boundary** trong mô hình Use Case/Presenter của Clean Architecture | Presenter ở lớp ngoài | Chuyển Response Model thành View Model hoặc biểu diễn kênh giao tiếp |
| **Outbound/Driven Port** trong Ports & Adapters | Repository/payment/email adapter ở lớp ngoài | Cung cấp tác vụ lưu trữ, thanh toán, gửi thông báo hoặc tích hợp |

Cả hai đều là **hợp đồng do phía bên trong sở hữu**, nhưng ý nghĩa khác nhau. **GetEnrollmentOutputBoundary** không được dùng thay cho EnrollmentReader; Presenter không phải repository; và một payment gateway không phải Presenter.

## 4. Hai cách xuất kết quả và lý do chọn Output Boundary

Không phải mọi ứng dụng đều bắt buộc có một class Presenter. Có ít nhất hai thiết kế thường gặp.

### 4.1. Use Case trả Response Model

~~~ts
interface GetEnrollmentInputPort {
  execute(input: GetEnrollmentRequest): Promise<GetEnrollmentResponse>;
}

// Controller nhận response rồi gọi hàm mapResponseToHttp.
~~~

Ưu điểm: ít lớp, dễ đọc, phù hợp nhiều API CRUD nhỏ. Nếu Response Model hoàn toàn thuần, Use Case vẫn không phụ thuộc giao diện. Đây là cách hợp lệ theo Dependency Rule.

Nhược điểm tùy trường hợp: khi kết quả cần nhiều nhánh trình bày hoặc quy trình output có hợp đồng callback riêng, logic giao tiếp với Presenter có thể phân tán ở các adapter.

### 4.2. Use Case gọi Output Boundary

~~~ts
interface GetEnrollmentOutputBoundary {
  presentFound(response: GetEnrollmentResponse): void;
  presentNotFound(response: GetEnrollmentNotFound): void;
}

interface GetEnrollmentInputBoundary {
  execute(
    input: GetEnrollmentRequest,
    output: GetEnrollmentOutputBoundary,
  ): Promise<void>;
}
~~~

Ưu điểm: Use Case nêu rõ **các kết quả có ý nghĩa ứng dụng**; những Presenter khác nhau cùng triển khai một hợp đồng. Từng nhánh được kiểm thử trực tiếp qua spy/fake Output Boundary.

Bài này chọn cách thứ hai để làm rõ mô hình **Use Case → Output Boundary → Presenter → View Model**. Đừng tạo thêm lớp chỉ vì tên gọi: hãy chọn kiến trúc tương xứng với mức độ phức tạp, số giao diện và yêu cầu kiểm thử.

### 4.3. Truyền Presenter vào execute hay inject vào constructor?

Hai cách phổ biến:

1. **Truyền output boundary vào execute:** mỗi lần gọi có thể dùng một Presenter riêng. Phù hợp HTTP request đồng thời vì không cần giữ Presenter có trạng thái dùng chung.
2. **Inject output boundary vào constructor:** phù hợp khi Presenter không có mutable state theo request hoặc mỗi request có một interactor riêng được lắp đúng scope.

Ví dụ sẽ dùng **truyền vào execute**. Nếu một Presenter ghi trạng thái vào field rồi Controller đọc sau khi Use Case kết thúc, nó cần **instance riêng cho mỗi request**. Dùng singleton Presenter có field currentView sẽ gây nguy cơ trộn kết quả của hai người dùng.

## 5. Tình huống xuyên suốt: tra cứu đăng ký của chính học viên

Yêu cầu nghiệp vụ giả định:

1. Học viên đã xác thực có thể xem đăng ký khóa học **của chính mình** trong **tenant đang được cấp quyền**.
2. Học viên không được biết sự tồn tại của đăng ký thuộc học viên hoặc tenant khác.
3. Enrollment có trạng thái **PENDING** hoặc **CONFIRMED**, số tiền phải đóng tính theo VND nguyên, và thời điểm tạo UTC.
4. Response Model không chứa tenantId, fraudFlag, internalNotes hoặc dữ liệu kỹ thuật của database.
5. HTTP Presenter trả JSON dễ tiêu thụ; CLI Presenter trả văn bản tiếng Việt. Hai presenter cùng nhận **Response Model**.
6. Kết quả “không tìm thấy hoặc không được phép xem” được trình bày thống nhất thành **ENROLLMENT_NOT_FOUND** để hạn chế suy đoán sự tồn tại của tài nguyên.

Ví dụ API:

~~~http
GET /enrollments/11111111-1111-4111-8111-111111111111
Authorization: Bearer <valid-access-token>
Accept: application/json
~~~

HTTP output dự kiến khi tìm thấy:

~~~json
{
  "enrollmentId": "11111111-1111-4111-8111-111111111111",
  "courseId": "22222222-2222-4222-8222-222222222222",
  "state": {
    "code": "CONFIRMED",
    "label": "Đã xác nhận"
  },
  "amount": {
    "valueVnd": 350000,
    "display": "350.000 đ"
  },
  "createdAt": {
    "iso": "2026-01-15T08:30:00.000Z",
    "localText": "..."
  }
}
~~~

Giá trị localText phụ thuộc quy ước locale và múi giờ đã chọn tại Presenter. Ví dụ này cố ý không cố định định dạng văn bản ngày giờ theo một phiên bản runtime. **Response Model vẫn chứa timestamp UTC chuẩn**, Presenter mới chịu trách nhiệm hiển thị ở timezone phù hợp.

## 6. Domain: dữ liệu nghiệp vụ, không có View Model

Entity chỉ giữ danh tính, trạng thái và invariant cần thiết. Nó không biết người dùng muốn nhãn tiếng Việt hay JSON field có tên gì.

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED";

export class EnrollmentDomainError extends Error {
  constructor() {
    super("INVALID_ENROLLMENT");
  }
}

export class Enrollment {
  constructor(
    public readonly id: string,
    public readonly tenantId: string,
    public readonly learnerId: string,
    public readonly courseId: string,
    public readonly status: EnrollmentStatus,
    public readonly amountDueVnd: number,
    public readonly createdAtUtcIso: string,
  ) {
    const created = new Date(createdAtUtcIso);
    if (
      !id?.trim() || !tenantId?.trim() || !learnerId?.trim() ||
      !courseId?.trim() ||
      (status !== "PENDING" && status !== "CONFIRMED") ||
      !Number.isSafeInteger(amountDueVnd) || amountDueVnd < 0 ||
      Number.isNaN(created.getTime()) ||
      created.toISOString() !== createdAtUtcIso
    ) {
      throw new EnrollmentDomainError();
    }
  }
}
~~~

Trong sản phẩm thực tế, Entity có thể chứa các hành vi **confirm**, **cancel** hoặc quy tắc trạng thái phong phú hơn. Bài này chỉ cần một mô hình hợp lệ để trình bày ranh giới output. Nếu dữ liệu lịch sử có trạng thái khác, Domain/mapper phải có chính sách tương thích thay vì cưỡng ép trạng thái lạ thành PENDING.

**Không nên trả trực tiếp Enrollment qua res.json**. Nó có tenantId và learnerId phục vụ kiểm tra quyền, nhưng hai trường này không thuộc HTTP response contract đang thiết kế.

## 7. Application sở hữu Input Boundary, Output Boundary và Response Model

### 7.1. Định nghĩa các hợp đồng ở phía trong

~~~ts
// src/application/get-enrollment-boundaries.ts
export type GetEnrollmentRequest = Readonly<{
  actor: Readonly<{
    learnerId: string;
    tenantId: string;
  }>;
  enrollmentId: string;
}>;

export type GetEnrollmentResponseModel = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING" | "CONFIRMED";
  amountDueVnd: number;
  createdAtUtcIso: string;
}>;

export type GetEnrollmentNotFound = Readonly<{
  code: "ENROLLMENT_NOT_FOUND";
}>;

export interface GetEnrollmentOutputBoundary {
  presentFound(response: GetEnrollmentResponseModel): void;
  presentNotFound(response: GetEnrollmentNotFound): void;
}

export interface GetEnrollmentInputBoundary {
  execute(
    input: GetEnrollmentRequest,
    output: GetEnrollmentOutputBoundary,
  ): Promise<void>;
}
~~~

**Đáng chú ý:** đây là các kiểu TypeScript thuần, không import Express, React, Prisma, HTML hay CLI. Output Boundary có các phương thức mô tả **ý nghĩa kết quả**, không mô tả HTTP 200 hay CSS class thành công.

Response Model là một **snapshot được phép công bố** cho use case tra cứu. Nó không phải Domain Entity, cũng không phải raw ORM row. Việc tạo nó trong Application cho phép xét quyền và tối thiểu hóa dữ liệu **trước khi** thông tin đến Presenter.

### 7.2. Outbound Port đọc dữ liệu trong phạm vi được cấp quyền

~~~ts
// src/application/enrollment-reader.ts
import type { Enrollment } from "../domain/enrollment";

export interface EnrollmentReader {
  findVisibleTo(input: Readonly<{
    enrollmentId: string;
    learnerId: string;
    tenantId: string;
  }>): Promise<Enrollment | null>;
}
~~~

Port được đặt ở phía Application. Nó nói rõ Use Case cần **một Enrollment mà actor được phép xem**, không yêu cầu toàn bộ database record hoặc câu lệnh SQL.

Repository adapter phải giới hạn truy vấn theo **enrollmentId + learnerId + tenantId**, không lấy theo ID trước rồi vô tình chuyển bản ghi của người khác ra Presenter. Use Case cũng có thể kiểm tra lại scope của Entity trả về như một lớp phòng vệ.

### 7.3. Interactor thực hiện quy trình và phát kết quả qua boundary

~~~ts
// src/application/get-enrollment.ts
import type {
  GetEnrollmentInputBoundary,
  GetEnrollmentOutputBoundary,
  GetEnrollmentRequest,
} from "./get-enrollment-boundaries";
import type { EnrollmentReader } from "./enrollment-reader";

export class InvalidGetEnrollmentInput extends Error {
  constructor() {
    super("INVALID_GET_ENROLLMENT_INPUT");
  }
}

export class GetEnrollment implements GetEnrollmentInputBoundary {
  constructor(private readonly enrollments: EnrollmentReader) {}

  async execute(
    input: GetEnrollmentRequest,
    output: GetEnrollmentOutputBoundary,
  ): Promise<void> {
    if (
      !input || !input.actor ||
      typeof input.enrollmentId !== "string" ||
      !input.enrollmentId.trim() ||
      typeof input.actor.learnerId !== "string" ||
      !input.actor.learnerId.trim() ||
      typeof input.actor.tenantId !== "string" ||
      !input.actor.tenantId.trim()
    ) {
      throw new InvalidGetEnrollmentInput();
    }

    const enrollment = await this.enrollments.findVisibleTo({
      enrollmentId: input.enrollmentId,
      learnerId: input.actor.learnerId,
      tenantId: input.actor.tenantId,
    });

    // Bảo vệ theo chiều sâu: adapter trả nhầm dữ liệu ngoài scope
    // cũng không được phép đưa bản ghi đó ra Presenter.
    if (
      !enrollment ||
      enrollment.id !== input.enrollmentId ||
      enrollment.learnerId !== input.actor.learnerId ||
      enrollment.tenantId !== input.actor.tenantId
    ) {
      output.presentNotFound({ code: "ENROLLMENT_NOT_FOUND" });
      return;
    }

    output.presentFound({
      enrollmentId: enrollment.id,
      courseId: enrollment.courseId,
      status: enrollment.status,
      amountDueVnd: enrollment.amountDueVnd,
      createdAtUtcIso: enrollment.createdAtUtcIso,
    });
  }
}
~~~

Use Case chịu trách nhiệm:

1. Kiểm tra input contract.
2. Yêu cầu đọc bản ghi trong phạm vi actor/tenant.
3. Không tiết lộ kết quả khi không tìm thấy hoặc ngoài phạm vi.
4. Tạo Response Model chứa **đúng những dữ kiện ứng dụng cho phép công bố**.
5. Gọi phương thức tương ứng của Output Boundary.

Use Case **không quyết định** status 200/404, trạng thái hiển thị màu gì, nhãn tiếng Việt là gì, số tiền có dấu phân cách nào hoặc viết ra stdout ra sao.

**Tại sao response không chứa tenantId?** Vì Presenter không cần dữ kiện đó để thực hiện hợp đồng hiển thị. Việc loại trường nhạy cảm trước khi dữ liệu ra khỏi Application làm giảm rủi ro accidental exposure khi một Presenter mới được bổ sung.

## 8. HTTP Presenter triển khai Output Boundary

Presenter biến dữ liệu ứng dụng thành HTTP-friendly view model. Nó có thể dùng Intl, cấu trúc JSON, nhãn giao diện, định dạng tiền và thời gian. Các chi tiết này **không lan vào Interactor**.

### 8.1. Định nghĩa View Model tường minh

~~~ts
// src/adapters/http/get-enrollment-presenter.ts
import type {
  GetEnrollmentOutputBoundary,
  GetEnrollmentResponseModel,
  GetEnrollmentNotFound,
} from "../../application/get-enrollment-boundaries";

export type GetEnrollmentHttpView =
  | Readonly<{
      statusCode: 200;
      body: Readonly<{
        enrollmentId: string;
        courseId: string;
        state: Readonly<{
          code: "PENDING" | "CONFIRMED";
          label: string;
        }>;
        amount: Readonly<{
          valueVnd: number;
          display: string;
        }>;
        createdAt: Readonly<{
          iso: string;
          localText: string;
        }>;
      }>;
    }>
  | Readonly<{
      statusCode: 404;
      body: Readonly<{ code: "ENROLLMENT_NOT_FOUND" }>;
    }>;

const stateLabels = {
  PENDING: "Đang chờ",
  CONFIRMED: "Đã xác nhận",
} as const;

export class HttpGetEnrollmentPresenter
  implements GetEnrollmentOutputBoundary {
  private view: GetEnrollmentHttpView | null = null;

  presentFound(model: GetEnrollmentResponseModel): void {
    const moneyText = new Intl.NumberFormat("vi-VN")
      .format(model.amountDueVnd) + " đ";

    const localText = new Intl.DateTimeFormat("vi-VN", {
      timeZone: "Asia/Ho_Chi_Minh",
      dateStyle: "medium",
      timeStyle: "short",
    }).format(new Date(model.createdAtUtcIso));

    this.view = {
      statusCode: 200,
      body: {
        enrollmentId: model.enrollmentId,
        courseId: model.courseId,
        state: {
          code: model.status,
          label: stateLabels[model.status],
        },
        amount: {
          valueVnd: model.amountDueVnd,
          display: moneyText,
        },
        createdAt: {
          iso: model.createdAtUtcIso,
          localText,
        },
      },
    };
  }

  presentNotFound(_model: GetEnrollmentNotFound): void {
    this.view = {
      statusCode: 404,
      body: { code: "ENROLLMENT_NOT_FOUND" },
    };
  }

  getView(): GetEnrollmentHttpView {
    if (!this.view) {
      throw new Error("PRESENTER_HAS_NO_RESULT");
    }
    return this.view;
  }
}
~~~

**Từng phần có lý do:**

- Presenter hiện thực interface của Application nhưng Application không import class này.
- Mã HTTP status chỉ xuất hiện ở adapter; có thể thay 404 bằng biểu diễn khác theo API contract mà không sửa Use Case.
- Dữ liệu money/time được định dạng ở đây, không phải trong Domain.
- JSON body được **tạo tường minh**, không dùng spread Domain/ORM object.
- Không có database call, truy vấn quyền, cấp quyền hoặc thay đổi Enrollment trong Presenter.

**Lưu ý về locale:** Intl.NumberFormat và Intl.DateTimeFormat có thể thay đổi các ký tự khoảng trắng, dấu ngăn cách hoặc thứ tự theo cấu hình/phiên bản runtime. Nếu UI yêu cầu định dạng byte-for-byte cố định, hãy định nghĩa một formatter có quy tắc rõ, kiểm thử đúng phiên bản locale và cân nhắc inject formatter ở lớp ngoài.

### 8.2. Presenter có trạng thái: phải tạo mới cho từng request

Class trên giữ field **view** để Controller đọc sau khi Interactor hoàn thành. Đây là một cách trình bày dễ hiểu, nhưng nó có điều kiện sử dụng:

- **Không đăng ký HttpGetEnrollmentPresenter làm singleton dùng chung cho tất cả request.**
- **Tạo một instance mới bên trong mỗi handler** hoặc dùng request scope của framework đã được kiểm chứng.
- Không để hai use case chạy đồng thời ghi cùng field view rồi Controller đọc lẫn kết quả.
- Nếu muốn loại bỏ hoàn toàn mutable state, có thể dùng hàm thuần **mapResponseToView** sau khi Use Case trả dữ liệu, hoặc một output boundary thực hiện callback/push ngay theo contract.

Trong ví dụ, **Interactor có thể là singleton stateless** vì phụ thuộc repository port không giữ trạng thái người dùng; **Presenter không nên là singleton** vì nó giữ View Model riêng từng lần gọi.

## 9. HTTP Controller tiếp nhận input, đọc kết quả Presenter

Controller chịu trách nhiệm HTTP request, không tính tiền hay xây nhãn hiển thị. Ví dụ dùng Express và Zod tại lớp ngoài:

~~~ts
// src/adapters/http/get-enrollment-controller.ts
import type { Request, Response, NextFunction } from "express";
import { z } from "zod";
import type {
  GetEnrollmentInputBoundary,
} from "../../application/get-enrollment-boundaries";
import { HttpGetEnrollmentPresenter } from "./get-enrollment-presenter";

const PathSchema = z.object({
  enrollmentId: z.string().uuid(),
}).strict();

type VerifiedActor = Readonly<{
  learnerId: string;
  tenantId: string;
}>;

function hasActorShape(value: unknown): value is VerifiedActor {
  if (!value || typeof value !== "object") return false;
  const v = value as Record<string, unknown>;
  return typeof v.learnerId === "string" &&
    v.learnerId.trim().length > 0 &&
    typeof v.tenantId === "string" &&
    v.tenantId.trim().length > 0;
}

export function getEnrollmentController(
  useCase: GetEnrollmentInputBoundary,
) {
  return async (req: Request, res: Response, next: NextFunction) => {
    // Chỉ tin dữ liệu do authentication middleware ĐÃ XÁC MINH.
    const actor: unknown = res.locals.verifiedActor;
    if (!hasActorShape(actor)) {
      res.status(401).json({ code: "UNAUTHENTICATED" });
      return;
    }

    const parsed = PathSchema.safeParse(req.params);
    if (!parsed.success) {
      res.status(400).json({ code: "INVALID_INPUT" });
      return;
    }

    // Tạo Presenter mới cho từng request, không chia sẻ mutable state.
    const presenter = new HttpGetEnrollmentPresenter();
    try {
      await useCase.execute({
        actor: {
          learnerId: actor.learnerId,
          tenantId: actor.tenantId,
        },
        enrollmentId: parsed.data.enrollmentId,
      }, presenter);

      const view = presenter.getView();
      res.status(view.statusCode).json(view.body);
    } catch (error) {
      next(error);
    }
  };
}
~~~

**Quan trọng:** hàm hasActorShape chỉ kiểm tra *hình dạng* của object. Nó **không** xác thực chữ ký JWT hoặc session. Middleware chạy trước route phải thực sự xác minh token, issuer, audience, expiration và quyền liên quan rồi mới đặt **verifiedActor** vào ngữ cảnh. Không lấy giá trị tương tự từ một header X-User-Id tự khai.

**Dòng phân chia rõ ràng:**

- Controller: request → input model, thực thi Use Case, lấy view → HTTP response.
- Interactor: input model → repository + chính sách → Response Model.
- Presenter: Response Model → HTTP View Model.

Nếu thay Express bằng Fastify hoặc một RPC transport, cần đổi phần đọc request/trả response ở adapter; output boundary và interactor không cần import framework mới.

## 10. CLI Presenter: một Use Case, nhiều giao diện

Để kiểm tra thiết kế có thực sự độc lập hay không, xây dựng Presenter thứ hai dùng **cùng Output Boundary** nhưng hiển thị văn bản.

~~~ts
// src/adapters/cli/get-enrollment-cli-presenter.ts
import type {
  GetEnrollmentOutputBoundary,
  GetEnrollmentResponseModel,
  GetEnrollmentNotFound,
} from "../../application/get-enrollment-boundaries";

export class CliGetEnrollmentPresenter
  implements GetEnrollmentOutputBoundary {
  private text: string | null = null;

  presentFound(model: GetEnrollmentResponseModel): void {
    const label = model.status === "CONFIRMED"
      ? "Đã xác nhận"
      : "Đang chờ";
    const amount = new Intl.NumberFormat("vi-VN")
      .format(model.amountDueVnd);

    this.text = [
      "Đăng ký: " + model.enrollmentId,
      "Khóa học: " + model.courseId,
      "Trạng thái: " + label,
      "Học phí còn phải đóng: " + amount + " đ",
      "Tạo lúc (UTC): " + model.createdAtUtcIso,
    ].join("\n");
  }

  presentNotFound(_model: GetEnrollmentNotFound): void {
    this.text = "Không tìm thấy đăng ký có thể truy cập.";
  }

  getText(): string {
    if (this.text === null) throw new Error("PRESENTER_HAS_NO_RESULT");
    return this.text;
  }
}
~~~

Một CLI adapter có thể gọi:

~~~ts
// src/adapters/cli/get-enrollment-command.ts
import type {
  GetEnrollmentInputBoundary,
  GetEnrollmentRequest,
} from "../../application/get-enrollment-boundaries";
import { CliGetEnrollmentPresenter } from "./get-enrollment-cli-presenter";

export async function executeGetEnrollmentCli(
  useCase: GetEnrollmentInputBoundary,
  input: GetEnrollmentRequest,
): Promise<string> {
  // input.actor phải được xác minh tại CLI/auth boundary phù hợp.
  const presenter = new CliGetEnrollmentPresenter();
  await useCase.execute(input, presenter);
  return presenter.getText();
}
~~~

CLI adapter nhận trách nhiệm **xác thực hoặc sử dụng ngữ cảnh danh tính tin cậy** trước khi chuyển input. Một người dùng gõ learnerId khác vào command line không đương nhiên được cấp quyền đọc đăng ký của người đó.

Interactor không biết mình đang phục vụ HTTP hay CLI. Cả hai presenter đều hiểu Response Model, nhưng mỗi presenter **tự quyết định cách biểu diễn**.

### 10.1. Các kiểu Presenter khác

Một ứng dụng có thể có Presenter cho:

- **HTML/server-rendered view:** chuyển mã và trạng thái sang View Model phù hợp template.
- **Mobile API:** chuyển sang DTO có trường dành cho mobile.
- **Email/report:** xuất dữ liệu theo hợp đồng định dạng, vẫn cần authorization và giới hạn dữ liệu.
- **GraphQL:** chuyển Response Model thành schema fields được phép công bố.

Không nên để một Presenter tự ý lấy thêm dữ liệu bằng repository hoặc quyết định quyền truy cập. Nếu màn hình cần dữ liệu mới, hãy xác định có cần **Use Case output contract** khác hay một use case query chuyên biệt; trình bày không được tự mở rộng quyền đọc.

## 11. Kiểm thử Output Boundary và Presenter

Phân chia kiểm thử giúp tìm lỗi đúng ranh giới:

- **Use Case unit test:** đảm bảo nhánh found/not-found và Response Model thuần được gửi đến boundary.
- **Presenter unit test:** đảm bảo mapping Response Model → View Model, định dạng và danh sách trường.
- **HTTP adapter test:** đảm bảo Controller tạo Presenter mỗi request, nhận verified identity và trả HTTP status/body.
- **Repository integration test:** đảm bảo dữ liệu được giới hạn theo learner/tenant tại truy vấn thật.
- **Architecture test:** đảm bảo Application/Domain không import lớp ngoài.

### 11.1. Use Case test bằng spy Output Boundary

~~~ts
// tests/application/get-enrollment.test.ts
import { it, expect } from "vitest";
import { Enrollment } from "../../src/domain/enrollment";
import { GetEnrollment } from "../../src/application/get-enrollment";
import type {
  GetEnrollmentResponseModel,
} from "../../src/application/get-enrollment-boundaries";

const ENROLLMENT_ID = "11111111-1111-4111-8111-111111111111";
const COURSE_ID = "22222222-2222-4222-8222-222222222222";

it("gửi Response Model tối thiểu khi tìm thấy đăng ký", async () => {
  const received: GetEnrollmentResponseModel[] = [];
  let notFoundCalled = false;
  const useCase = new GetEnrollment({
    findVisibleTo: async () => new Enrollment(
      ENROLLMENT_ID,
      "school-1",
      "learner-1",
      COURSE_ID,
      "CONFIRMED",
      350_000,
      "2026-01-15T08:30:00.000Z",
    ),
  });

  await useCase.execute({
    actor: { learnerId: "learner-1", tenantId: "school-1" },
    enrollmentId: ENROLLMENT_ID,
  }, {
    presentFound: (model) => { received.push(model); },
    presentNotFound: () => { notFoundCalled = true; },
  });

  expect(notFoundCalled).toBe(false);
  expect(received).toEqual([{
    enrollmentId: ENROLLMENT_ID,
    courseId: COURSE_ID,
    status: "CONFIRMED",
    amountDueVnd: 350_000,
    createdAtUtcIso: "2026-01-15T08:30:00.000Z",
  }]);
  expect(received[0]).not.toHaveProperty("tenantId");
  expect(received[0]).not.toHaveProperty("learnerId");
});

it("không tiết lộ dữ liệu nếu repository trả record khác tenant", async () => {
  let foundCount = 0;
  let notFoundCount = 0;
  const useCase = new GetEnrollment({
    findVisibleTo: async () => new Enrollment(
      ENROLLMENT_ID, "other-tenant", "other-learner",
      COURSE_ID, "CONFIRMED", 350_000,
      "2026-01-15T08:30:00.000Z",
    ),
  });

  await useCase.execute({
    actor: { learnerId: "learner-1", tenantId: "school-1" },
    enrollmentId: ENROLLMENT_ID,
  }, {
    presentFound: () => { foundCount += 1; },
    presentNotFound: () => { notFoundCount += 1; },
  });

  expect(foundCount).toBe(0);
  expect(notFoundCount).toBe(1);
});
~~~

Những test này không tạo Express Response, không dùng locale formatter và không gọi database. Chúng kiểm tra **hợp đồng Application phát ra**.

### 11.2. Presenter test chỉ cần Response Model thuần

~~~ts
// tests/adapters/http/get-enrollment-presenter.test.ts
import { it, expect } from "vitest";
import { HttpGetEnrollmentPresenter } from
  "../../../src/adapters/http/get-enrollment-presenter";

it("biến Response Model thành HTTP View Model và không rò rỉ dữ liệu", () => {
  const presenter = new HttpGetEnrollmentPresenter();
  presenter.presentFound({
    enrollmentId: "enr-1",
    courseId: "course-1",
    status: "CONFIRMED",
    amountDueVnd: 350_000,
    createdAtUtcIso: "2026-01-15T08:30:00.000Z",
  });
  const view = presenter.getView();

  expect(view.statusCode).toBe(200);
  if (view.statusCode !== 200) throw new Error("UNEXPECTED_VIEW");
  expect(view.body.state).toEqual({
    code: "CONFIRMED",
    label: "Đã xác nhận",
  });
  expect(view.body.amount.valueVnd).toBe(350_000);
  expect(Object.keys(view.body).sort()).toEqual([
    "amount", "courseId", "createdAt", "enrollmentId", "state",
  ]);
  expect(view.body).not.toHaveProperty("tenantId");
  expect(view.body).not.toHaveProperty("internalNotes");
});

it("chuyển not-found thành HTTP 404", () => {
  const presenter = new HttpGetEnrollmentPresenter();
  presenter.presentNotFound({ code: "ENROLLMENT_NOT_FOUND" });
  expect(presenter.getView()).toEqual({
    statusCode: 404,
    body: { code: "ENROLLMENT_NOT_FOUND" },
  });
});
~~~

Test kiểm tra giá trị tiền nguyên và trường được công bố mà không ràng buộc byte-for-byte vào dấu phân cách/thứ tự ngày giờ của locale. Nếu sản phẩm có yêu cầu hiển thị chính xác, bổ sung test cho formatter đã chuẩn hóa của adapter.

### 11.3. HTTP Controller test với fake input port

~~~ts
// tests/adapters/http/get-enrollment-controller.test.ts
import express from "express";
import request from "supertest";
import { it, expect } from "vitest";
import type {
  GetEnrollmentInputBoundary,
  GetEnrollmentRequest,
} from "../../../src/application/get-enrollment-boundaries";
import { getEnrollmentController } from
  "../../../src/adapters/http/get-enrollment-controller";

const ID = "11111111-1111-4111-8111-111111111111";

function makeTestApp(useCase: GetEnrollmentInputBoundary) {
  const app = express();
  app.use((_req, res, next) => {
    // Chỉ là verified actor giả trong test, KHÔNG dùng ở production.
    res.locals.verifiedActor = {
      learnerId: "learner-1",
      tenantId: "school-1",
    };
    next();
  });
  app.get("/enrollments/:enrollmentId", getEnrollmentController(useCase));
  return app;
}

it("controller chuyển route/actor sang Use Case và trả View Model", async () => {
  const received: GetEnrollmentRequest[] = [];
  const fake: GetEnrollmentInputBoundary = {
    execute: async (input, output) => {
      received.push(input);
      output.presentFound({
        enrollmentId: ID,
        courseId: "course-1",
        status: "PENDING",
        amountDueVnd: 120_000,
        createdAtUtcIso: "2026-01-15T08:30:00.000Z",
      });
    },
  };

  const response = await request(makeTestApp(fake))
    .get("/enrollments/" + ID);

  expect(response.status).toBe(200);
  expect(received).toEqual([{
    actor: { learnerId: "learner-1", tenantId: "school-1" },
    enrollmentId: ID,
  }]);
  expect(response.body.state.code).toBe("PENDING");
  expect(response.body).not.toHaveProperty("tenantId");
});
~~~

Các trường hợp kiểm thử bổ sung:

| Kịch bản | Kiểm tra kỳ vọng |
| --- | --- |
| enrollmentId sai định dạng | HTTP 400, không gọi Use Case |
| Không có verified actor | HTTP 401, không gọi Use Case |
| Use Case gọi presentNotFound | HTTP 404, response không tiết lộ bản ghi |
| Hai request đồng thời với kết quả khác nhau | Hai Presenter riêng, không trộn View Model |
| Người dùng tenant khác | Repository/use case không trả dữ liệu ngoài scope |
| Database timeout | Error mapper trả response an toàn, không lộ SQL/stack |
| Thay locale của Presenter | Domain/Application không bị ảnh hưởng |
| Presenter nhận một Response Model mới | Kiểm tra mapping và schema output được cập nhật có chủ đích |

**Chú ý:** fake actor trong test HTTP không chứng minh cơ chế authentication thật. Middleware xác minh token/session cần integration test riêng.

## 12. Repository Adapter và Composition Root hoàn tất vòng kết nối

### 12.1. Mapper dữ liệu lưu trữ không lộ ORM row

Ví dụ giả định Prisma schema có model **enrollment** và các trường id, tenantId, learnerId, courseId, status, amountDueVnd, createdAt.

~~~ts
// src/adapters/db/prisma-enrollment-reader.ts
import type { PrismaClient } from "@prisma/client";
import { Enrollment } from "../../domain/enrollment";
import type { EnrollmentReader } from "../../application/enrollment-reader";

export class PrismaEnrollmentReader implements EnrollmentReader {
  constructor(private readonly db: PrismaClient) {}

  async findVisibleTo(input: {
    enrollmentId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<Enrollment | null> {
    const row = await this.db.enrollment.findFirst({
      where: {
        id: input.enrollmentId,
        learnerId: input.learnerId,
        tenantId: input.tenantId,
      },
      select: {
        id: true,
        tenantId: true,
        learnerId: true,
        courseId: true,
        status: true,
        amountDueVnd: true,
        createdAt: true,
      },
    });
    if (!row) return null;
    if (row.status !== "PENDING" && row.status !== "CONFIRMED") {
      throw new Error("UNSUPPORTED_ENROLLMENT_STATUS");
    }
    return new Enrollment(
      row.id,
      row.tenantId,
      row.learnerId,
      row.courseId,
      row.status,
      row.amountDueVnd,
      row.createdAt.toISOString(),
    );
  }
}
~~~

Adapter chuyển ORM row thành Domain Entity. **Không nên** đưa raw row cho Presenter vì trong schema thực tế có thể có paymentToken, internalNotes hoặc metadata chỉ dành cho vận hành.

**Giả định minh họa:** code yêu cầu Prisma schema đúng với những trường được chọn và kiểu Date của createdAt. Hệ thống thật phải kiểm thử dữ liệu không hợp lệ, trạng thái mới, index truy vấn theo tenant và xử lý lỗi tích hợp phù hợp.

### 12.2. Composition Root lắp Use Case một lần, Presenter theo từng request

~~~ts
// src/bootstrap/app.ts — minh họa, lược bỏ import và auth implementation
const prisma = new PrismaClient();
const reader = new PrismaEnrollmentReader(prisma);
const useCase = new GetEnrollment(reader);

const app = express();
app.get(
  "/enrollments/:enrollmentId",
  verifiedAuthenticationMiddleware,
  getEnrollmentController(useCase),
);

// Presenter được tạo mới trong getEnrollmentController MỖI request.
// Bootstrap đóng database connection khi ứng dụng shutdown.
~~~

Composition Root có thể biết Express, Prisma và Use Case concrete. **Interactor không biết** Express, còn HTTP Presenter không biết Prisma. Cấu hình scope của DI container phải đảm bảo Presenter có mutable state không dùng chung ngoài ý muốn.

## 13. Lỗi trình bày, lỗi nghiệp vụ và lỗi hạ tầng

Output Boundary cần diễn đạt **kết quả use case**, không nhất thiết biến mọi exception thành một phương thức presenter. Nên phân loại trước:

| Loại tình huống | Ai quyết định | Cách chuyển qua ranh giới |
| --- | --- | --- |
| Đăng ký được tìm thấy | Use Case | presentFound(responseModel) |
| Không tìm thấy hoặc không được phép xem | Use Case theo chính sách truy cập | presentNotFound({code}) |
| Input sai định dạng UUID | HTTP Controller | HTTP 400 trước khi gọi Use Case |
| Input application thiếu actor hợp lệ | Use Case | Lỗi input ứng dụng, HTTP mapper xử lý |
| Lỗi database timeout | Infrastructure adapter | Phân loại lỗi tích hợp; HTTP mapper trả 503/500 phù hợp |
| Sai schema hoặc record bị hỏng | Domain/adapter | Lỗi dữ liệu, không trả raw row |
| Presenter không nhận được kết quả | Lỗi lập trình/lifecycle | Fail fast; test không để response ngầm định |
| Client yêu cầu locale khác | HTTP Presenter/API contract | Định dạng View Model theo locale hợp lệ |

**Không nên:** bên trong Domain throw HttpNotFound, hay Use Case tự trả HTML error page. **Cũng không nên:** Presenter nhận một Domain Exception chưa chuẩn hóa rồi tự thực hiện truy vấn quyền để quyết định 403/404.

### 13.1. Nơi ánh xạ lỗi bất ngờ

Với Express, middleware lỗi ở lớp ngoài có thể nhận lỗi từ Controller và chuyển thành JSON tối thiểu:

~~~ts
// Ví dụ logic error boundary ở HTTP layer (rút gọn)
function errorResponse(error: unknown) {
  if (error instanceof InvalidGetEnrollmentInput) {
    return { statusCode: 400, body: { code: "INVALID_INPUT" } };
  }
  // Lỗi tích hợp có mã riêng có thể ánh xạ thành 503.
  return { statusCode: 500, body: { code: "INTERNAL_ERROR" } };
}
~~~

Không gửi toàn bộ error object, stack trace, SQL, connection string hoặc dữ liệu nhạy cảm cho client. Khi log, dùng correlation ID và metadata đã kiểm soát thay vì đưa nguyên request/response vào hệ thống giám sát.

## 14. Các phản ví dụ thường gặp

### 14.1. Use Case import HTTP Presenter

~~~ts
// SAI: Application import class của lớp ngoài
import { HttpGetEnrollmentPresenter } from "../adapters/http/presenter";

class GetEnrollment {
  async execute() {
    const presenter = new HttpGetEnrollmentPresenter();
    // Phụ thuộc cụ thể vào giao diện.
  }
}
~~~

**Vì sao sai?** Đổi HTTP sang CLI hoặc đổi framework ảnh hưởng Use Case. **Cách sửa:** đặt interface Output Boundary trong Application, inject hoặc truyền Presenter từ lớp ngoài.

### 14.2. Use Case định dạng View Model

~~~ts
// SAI: Use Case quyết định format dành cho UI
return {
  statusLabel: "Đã xác nhận",
  amountText: "350.000 đ",
  cssClass: "badge-green",
  httpStatus: 200,
};
~~~

**Vì sao sai?** Use Case đang quyết định ngôn ngữ, CSS và HTTP. **Cách sửa:** xuất Response Model gồm status và amountDueVnd; Presenter xử lý nhãn, tiền và giao thức.

**Ngoại lệ cần hiểu đúng:** nếu một nội dung thông báo hoặc tên hợp đồng có ý nghĩa nghiệp vụ và phải giữ nguyên theo luật/chính sách, phần trong có thể sở hữu **nội dung có ý nghĩa nghiệp vụ**. Presenter vẫn quyết định cách hiển thị/chuyển phát nội dung đó; không đồng nhất mọi chuỗi với UI formatting.

### 14.3. Presenter nhận toàn bộ Entity/ORM record

~~~ts
// SAI: dữ liệu riêng tư có thể lộ khi schema thay đổi
presentFound(enrollmentEntityOrOrmRecord: unknown): void;
~~~

**Cách sửa:** Response Model dùng allowlist, chỉ chứa trường Use Case đã được phép công bố. Presenter tiếp tục dựng View Model bằng các field rõ ràng.

### 14.4. Dùng chung Presenter có mutable state

~~~ts
// SAI: singleton Presenter giữ kết quả từng request
const sharedPresenter = new HttpGetEnrollmentPresenter();

app.get("/enrollments/:id", async (req, res) => {
  await useCase.execute(mapRequest(req), sharedPresenter);
  res.json(sharedPresenter.getView().body);
});
~~~

Hai request bất đồng bộ có thể ghi đè currentView của nhau. Lỗi này không chỉ sai response mà còn có thể **rò rỉ dữ liệu xuyên người dùng**. **Cách sửa:** tạo Presenter riêng cho mỗi request hoặc dùng mô hình thuần không lưu mutable state giữa các lần gọi.

### 14.5. Presenter truy vấn thêm dữ liệu hoặc đổi trạng thái

Nếu Presenter gọi database để tìm thông tin thanh toán hoặc cập nhật trạng thái Enrollment, phần trình bày đã chiếm trách nhiệm của Use Case. Presenter nên **chỉ chuyển đổi representation**. Nếu một màn hình cần thêm thông tin, cần xem xét thiết kế một query use case hoặc một output model đầy đủ theo quyền phù hợp, không tự truy vấn hạ tầng trong Presenter.

## 15. Cân nhắc khi ứng dụng lớn hơn

### 15.1. Đa ngôn ngữ và múi giờ

Use Case có thể trả **mã trạng thái** và **timestamp UTC**, Presenter chọn nhãn theo locale. Nếu locale đến từ HTTP Accept-Language hoặc tùy chọn tài khoản đã xác minh, adapter nên kiểm tra danh sách locale được hỗ trợ. Không dùng chuỗi locale tự do để xây đường dẫn file template hoặc thực hiện logic không an toàn.

Thời điểm tạo cần quy ước rõ UTC trong Response Model. Formatter có thể hiển thị theo **Asia/Ho_Chi_Minh** hoặc timezone hợp lệ của người dùng. Khi logic nghiệp vụ phụ thuộc ngày địa phương (ví dụ hạn đăng ký), chính sách xác định hạn đó thuộc Domain/Application chứ không phải quyết định tùy tiện của Presenter.

### 15.2. Bảo mật dữ liệu đầu ra

- Chỉ Response Model được phép đi qua output boundary; không chuyển passwordHash, paymentSecret hoặc internalNotes.
- Presenter không được tự mở rộng quyền đọc; kiểm tra quyền trước khi tạo Response Model.
- Các View Model cho học viên, nhân viên hỗ trợ và quản trị viên có thể cần hợp đồng riêng.
- Nếu Presenter tạo HTML, cần **contextual output encoding** hoặc template engine an toàn; dùng JSON serialization không đồng nghĩa an toàn khi frontend nhúng chuỗi vào HTML.
- Không log toàn bộ Response Model nếu trong đó có dữ liệu riêng tư; áp dụng chính sách tối thiểu hóa và quyền truy cập log.

### 15.3. Trường hợp stream hoặc long-running output

Một Output Boundary đồng bộ với presentFound/presentNotFound phù hợp query trả một kết quả. Với stream hoặc nhiều phần dữ liệu, có thể dùng callbacks, async iterator, stream abstraction ở Application hoặc cơ chế trả DTO phù hợp. Cần giữ **backpressure/cancellation** ở boundary mà không ép Domain import WebSocket, HTTP Response stream hoặc SDK transport cụ thể.

### 15.4. View Model có phải “model ứng dụng” không?

Không. Một View Model có thể chứa label, formatted amount, link, pagination UI, màu sắc hoặc cấu trúc cho màn hình. Đây là **representation-specific model**. Một Response Model của Use Case chứa thông tin ứng dụng có ý nghĩa, được công bố theo hợp đồng nhưng không chứa chi tiết trình bày.

**Một trường hợp cần phân tích thêm:** có ứng dụng cần output model riêng cho các vai trò khác nhau. Không được phụ thuộc vào việc một Presenter tự ẩn secret mà Use Case đã gửi thừa; nên xem xét **Use Case hoặc query khác** và Response Model có allowlist tương ứng với quyền người nhận.

## 16. Checklist review Output Boundary và Presenter

- [ ] Output Boundary được khai báo ở Application/phần trong; không import HTTP framework hoặc UI component.
- [ ] Use Case chỉ tham chiếu Output Boundary interface, không tạo presenter concrete.
- [ ] Response Model dùng kiểu dữ liệu ứng dụng thuần; không trả raw ORM row.
- [ ] Các trường của Response Model được chọn theo nhu cầu và quyền người nhận.
- [ ] Presenter chịu trách nhiệm status/label/format/timezone theo kênh giao tiếp.
- [ ] Presenter không truy vấn dữ liệu, tính lại giá trị nghiệp vụ, cấp quyền hoặc thay đổi Entity.
- [ ] HTTP/CLI Presenters có thể dùng chung một Input Boundary và Use Case.
- [ ] Presenter có trạng thái được tạo riêng cho từng lần gọi/request hoặc thiết kế stateless.
- [ ] Không trộn kết quả giữa các request chạy đồng thời.
- [ ] Lỗi not-found và unauthorized được xử lý theo chính sách công bố, không lộ đối tượng khác.
- [ ] HTTP error mapper không công bố stack, SQL, thông tin đăng nhập hoặc internal metadata.
- [ ] Unit test Use Case không cần Presenter công nghệ; unit test Presenter không cần database.
- [ ] Integration test repository bảo đảm tenant scoping và object-level authorization.
- [ ] Import graph không có Application → HTTP Presenter/Express/Prisma.
- [ ] Composition root quản lý wiring và lifecycle rõ ràng.

## 17. Bài tập thực hành

Một ứng dụng đang có class GetEnrollmentUseCase nhận **Express.Response**, truy vấn Prisma và tự trả JSON gồm trạng thái bằng tiếng Việt, học phí đã định dạng, tenantId và internalNotes. Nhóm phát triển muốn thêm CLI và giao diện tiếng Anh.

**Yêu cầu:**

1. Chỉ ra các vi phạm Dependency Rule và các nguy cơ rò rỉ thông tin.
2. Định nghĩa GetEnrollmentRequest, GetEnrollmentResponseModel và GetEnrollmentOutputBoundary độc lập với HTTP.
3. Thiết kế EnrollmentReader port đọc đúng một đăng ký thuộc actor/tenant, không trả bản ghi của người khác.
4. Chuyển quyền kiểm tra phạm vi và tạo Response Model về Application; để Domain quản lý dữ liệu và invariant.
5. Viết HTTP Presenter trả mã 200/404 và JSON có amountDisplay cùng statusLabel; không trả tenantId/internalNotes.
6. Viết CLI Presenter hiển thị văn bản, gọi lại cùng Use Case mà không dựng Express Request giả.
7. Giải thích vì sao Presenter có field currentView không được dùng làm singleton; viết test mô phỏng hai request khác người dùng.
8. Viết test kiểm tra Response Model không chứa secret và cả hai Presenter không mở rộng dữ liệu ngoài allowlist.
9. Thử thay locale hiển thị từ tiếng Việt sang tiếng Anh; xác định **file nào** cần thay đổi và **file nào không**.
10. Đề xuất một cách ít lớp hơn cho một API đơn giản, sử dụng return DTO và hàm mapper thuần mà vẫn giữ Dependency Rule.

**Gợi ý tự đánh giá:** một thiết kế tốt cho phép đổi phương thức trình bày mà **không sửa Domain hoặc thuật toán Use Case**. Application sở hữu hợp đồng kết quả, Presenter sở hữu View Model, Controller sở hữu HTTP request/response, repository adapter sở hữu truy vấn. Mỗi actor chỉ có thể nhận dữ liệu đã được Application cấp quyền qua boundary.

## 18. Tổng kết

**Triển khai Output Boundary đúng cách** nghĩa là đặt hợp đồng xuất kết quả ở lớp Application, cho Interactor chỉ phụ thuộc abstraction đó và để Presenter ở lớp ngoài hiện thực việc chuyển **Response Model → View Model**. Nhãn ngôn ngữ, định dạng ngày/tiền và mã HTTP thuộc adapter trình bày; quyền truy cập, quy tắc nghiệp vụ và dữ liệu được phép công bố thuộc phía trong.

Đây là một ứng dụng trực tiếp của **Dependency Rule**: phần chứa chính sách ổn định không phụ thuộc framework, giao diện hoặc cách xuất kết quả. Khi dùng Response Model tường minh, Presenter theo request và các phép kiểm thử ở từng boundary, hệ thống có thể thêm HTTP, CLI, mobile hay một giao diện khác mà ít ảnh hưởng tới phần nghiệp vụ nhất.
