# Danh tính, vòng đời và sự khác biệt giữa entity miền với entity ORM

Trong Clean Architecture, **entity** nằm gần trung tâm chính sách nghiệp vụ. Một entity miền có thể thay đổi trạng thái qua nhiều thao tác mà vẫn đại diện cho **cùng một đối tượng nghiệp vụ**. Trong khi đó, nhiều framework ORM (Object–Relational Mapping) cũng dùng từ *entity* để chỉ đối tượng được gắn với một bảng, một khóa chính và cơ chế theo dõi thay đổi. Hai khái niệm liên quan nhưng **không đồng nghĩa**.

Ví dụ, một lượt **đăng ký lớp học** có thể chuyển từ *Đang chờ* sang *Đã xác nhận*, rồi *Đã hủy*. Dù trạng thái thay đổi, đây vẫn là cùng một đăng ký có mã `ENR-42`. Ngược lại, một bản ghi ORM được tạo từ database có thể bị tách khỏi session, được nạp lại hoặc được ORM thay bằng một proxy khác; những sự kiện kỹ thuật này không tự tạo ra một đăng ký nghiệp vụ mới.

Bài học thuộc chương **Entity** tập trung vào **danh tính (identity), vòng đời nghiệp vụ (lifecycle) và ranh giới giữa domain entity với ORM entity**. Người học sẽ dùng Dependency Rule để giữ quy tắc nghiệp vụ độc lập với giao diện, cơ sở dữ liệu và framework; xây dựng entity, use case, output port, persistence adapter, composition root và kiểm thử phù hợp.

## 1. Trước hết, “entity” đang được dùng theo nghĩa nào?

| Thuật ngữ | Mục đích chính | Đặc điểm nhận diện |
| --- | --- | --- |
| **Domain entity (entity miền theo DDD)** | Biểu diễn một đối tượng nghiệp vụ có danh tính liên tục qua thay đổi | Có identity, quy tắc chuyển trạng thái, hành vi và bất biến |
| **Entity trong Clean Architecture** | Chứa chính sách nghiệp vụ cốt lõi, có thể tái sử dụng và ít phụ thuộc cơ chế bên ngoài | Có thể là đối tượng, hàm hoặc cấu trúc quy tắc; **không bắt buộc** mọi entity đều có ID |
| **ORM entity / persistence model** | Ánh xạ dữ liệu với bảng/collection theo quy ước của thư viện lưu trữ | Có annotation/decorator, khóa chính, quan hệ ORM, lazy loading, persistence context hoặc dirty checking |
| **DTO / API model** | Chuyển dữ liệu qua ranh giới một giao thức hay use case | Có cấu trúc phục vụ input/output; không tự động chứa hành vi nghiệp vụ |
| **Value object** | Biểu diễn một giá trị được xác định bằng thành phần của nó | Thường bất biến, so sánh theo giá trị, không có identity độc lập trong miền |

Cần phân biệt hai cách nói về entity: trong DDD, **identity là đặc trưng quan trọng của domain entity**; trong các vòng của Clean Architecture, tên **Entities** chỉ khu vực quy tắc nghiệp vụ cấp cao và không áp đặt rằng mọi phần tử ở đó phải là một lớp có ID, getter/setter. Vì vậy, không nên suy ra cấu trúc Clean Architecture trực tiếp từ cách ORM định nghĩa `@Entity`.

### Entity hay value object?

Giả sử hai yêu cầu đăng ký đều có trạng thái `PENDING` và cùng thời gian tạo. Chúng vẫn có thể là **hai đăng ký khác nhau** vì mỗi yêu cầu có danh tính riêng. Trái lại, hai giá trị `Money(100_000, "VND")` có cùng số tiền và đơn vị tiền thường được xem như **cùng một giá trị**, bất kể chúng được tạo thành hai object khác nhau trong bộ nhớ.

Một **học viên** cũng là entity nếu hệ thống cần theo dõi người đó qua thay đổi tên, email hoặc địa chỉ. **Địa chỉ giao hàng** có thể là value object trong một miền, nhưng lại là entity có ID riêng trong miền quản lý địa chỉ nếu cần lịch sử, quyền sở hữu và thao tác độc lập. **Ranh giới miền và yêu cầu nghiệp vụ quyết định mô hình**, không phải chỉ tên danh từ.

## 2. Danh tính (identity) là gì?

**Danh tính** trả lời câu hỏi: *“Đây có còn là cùng đối tượng nghiệp vụ mà ta đang theo dõi hay không?”* Danh tính phải tồn tại ổn định qua những thay đổi thuộc tính không làm đối tượng biến thành một thực thể nghiệp vụ khác.

Ví dụ:

```text
Đăng ký ENR-42
  Học viên: L-09
  Đợt mở lớp: O-11
  Trạng thái: PENDING
                |
                | Xác nhận đăng ký
                v
Đăng ký ENR-42
  Học viên: L-09
  Đợt mở lớp: O-11
  Trạng thái: CONFIRMED
                |
                | Hủy đăng ký
                v
Đăng ký ENR-42
  Học viên: L-09
  Đợt mở lớp: O-11
  Trạng thái: CANCELLED
```

ID `ENR-42` **không đổi**. Những trạng thái trên biểu thị *vòng đời của cùng một đăng ký*, không phải ba entity mới.

### 2.1. Danh tính khác bằng nhau theo giá trị

Hãy so sánh hai đối tượng:

```text
Enrollment A: id=ENR-42, status=PENDING
Enrollment B: id=ENR-42, status=CONFIRMED
Enrollment C: id=ENR-43, status=CONFIRMED
```

Trong **cùng ngữ cảnh đăng ký lớp**:

- A và B đại diện cho **cùng entity** ở những thời điểm khác nhau, dù trạng thái khác nhau.
- B và C là **hai entity khác nhau**, dù có thể có tất cả thuộc tính khác trùng nhau.
- Hai object JavaScript khác tham chiếu trong bộ nhớ vẫn có thể đại diện cho cùng entity nghiệp vụ. So sánh `a === b` chỉ kiểm tra tham chiếu, không phải identity nghiệp vụ.
- Nếu hai bản sao cùng ID có trạng thái khác nhau, không nên tùy ý chọn một; cần làm rõ **phiên bản dữ liệu, thời điểm đọc và quy tắc đồng bộ**.

Có thể biểu diễn quan hệ bằng một phép kiểm tra identity:

```typescript
function sameEnrollmentIdentity(
  a: { id: string },
  b: { id: string }
): boolean {
  return a.id === b.id;
}
```

Hàm này chỉ có ý nghĩa nếu hai đối tượng thuộc **cùng loại entity và cùng phạm vi định danh**. Trong hệ thống nhiều tổ chức, identity có thể cần cặp `(tenantId, enrollmentId)`. Nếu chỉ so sánh ID cục bộ khác tenant, có thể nhận nhầm đối tượng.

### 2.2. Chọn định danh ổn định

| Kiểu định danh | Ví dụ | Điều cần cân nhắc |
| --- | --- | --- |
| **ID do ứng dụng sinh** | UUID/ULID hoặc mã được cấp bởi một dịch vụ định danh | Có thể có identity trước khi lưu; phải quản lý cách sinh và phạm vi duy nhất |
| **ID do database sinh** | Sequence/identity column | Cần xác định entity được nhận diện thế nào trước khi insert; tránh để domain phụ thuộc trực tiếp API ORM |
| **Khóa tự nhiên** | Số hợp đồng được quy định bất biến trong tổ chức | Chỉ phù hợp nếu thực sự ổn định, duy nhất và đúng phạm vi miền |
| **Khóa tổng hợp** | `(organizationId, enrollmentNumber)` | Cần nhất quán khi truy vấn, truyền qua port và so sánh identity |
| **ID ngoài hệ thống** | Mã đơn hàng từ đối tác | Có thể thay đổi theo nhà cung cấp hoặc chỉ duy nhất trong một tích hợp |

Không nên chọn email, số điện thoại hay tên hiển thị làm identity chỉ vì chúng hiện tại có vẻ duy nhất: đây thường là thuộc tính có thể thay đổi. Ngược lại, dùng UUID không tự tạo ra **bản sắc nghiệp vụ**; các quy tắc sử dụng, phạm vi và vòng đời vẫn cần định nghĩa.

**Identity nghiệp vụ không bắt buộc trùng cột khóa chính kỹ thuật.** Đôi khi ORM dùng một khóa nội bộ để tối ưu lưu trữ, còn domain dùng ID nghiệp vụ. Adapter ánh xạ chúng. Nếu khóa chính trùng domain ID và vẫn đáp ứng ranh giới, không nhất thiết phải tạo thêm một ID vô ích.

### 2.3. Entity được tạo trước khi persist thì có ID chưa?

Có hai cách hợp lệ tùy yêu cầu:

1. **Ứng dụng cấp ID trước khi lưu** bằng một `IdGenerator` port; domain entity được tạo với identity hoàn chỉnh, rồi repository persist. Thuận lợi cho event và liên kết tham chiếu ngay trong use case.
2. **Hạ tầng cấp ID khi lưu**, và use case nhận lại identity đã tạo. Khi đó phải thiết kế rõ mô hình trước/sau lưu, tránh để domain tùy tiện dùng “ID chưa có” như một identity hoàn chỉnh.

Chọn cách nào cần dựa trên **ngữ nghĩa nghiệp vụ**, khả năng tích hợp và nhu cầu nhất quán. Không có quy tắc “entity phải luôn dùng UUID” hoặc “entity phải nhận khóa từ ORM”.

## 3. Vòng đời nghiệp vụ khác vòng đời trong bộ nhớ

**Vòng đời entity** là các giai đoạn mà cùng một đối tượng nghiệp vụ được phép trải qua; mỗi thay đổi phải tuân thủ **bất biến và quy tắc chuyển trạng thái**.

Với đăng ký lớp minh họa, các trạng thái là `PENDING` (đang chờ), `CONFIRMED` (đã xác nhận), `CANCELLED` (đã hủy):

```mermaid
stateDiagram-v2
    [*] --> PENDING: Yêu cầu đăng ký
    PENDING --> CONFIRMED: Xác nhận hợp lệ
    PENDING --> CANCELLED: Hủy yêu cầu
    CONFIRMED --> CANCELLED: Hủy đăng ký theo chính sách
    CANCELLED --> [*]
```

Trong ví dụ này:

- Chỉ được **xác nhận** khi đăng ký đang `PENDING`.
- Có thể **hủy** từ `PENDING` hoặc `CONFIRMED` nếu đáp ứng các điều kiện hủy đã thỏa thuận.
- `CANCELLED` là trạng thái kết thúc; không tự chuyển lại `PENDING` nếu nghiệp vụ không định nghĩa chức năng khôi phục.
- ID giữ nguyên khi chuyển trạng thái. Nếu cần đăng ký lại sau hủy, nghiệp vụ có thể yêu cầu tạo **entity đăng ký mới có ID khác**.
- Quy tắc “đợt lớp còn chỗ” liên quan đến **nhiều entity/aggregate**; không thể suy ra chỉ từ trạng thái một đăng ký và cần được điều phối, bảo đảm nhất quán tại ranh giới giao dịch phù hợp.

Đây là **quy tắc giả định để học thiết kế**, không phải quy định của mọi hệ thống giáo dục.

### 3.1. Những thứ không phải vòng đời nghiệp vụ

Cùng một `Enrollment` có thể lần lượt được:

- Nạp thành ORM object từ database;
- Chuyển đổi thành domain entity;
- Lưu trong bộ nhớ khi xử lý use case;
- Chuyển thành row/update rồi commit;
- Nạp lại bởi request khác hoặc bởi một ORM session khác.

Những thao tác ấy **không đương nhiên đổi trạng thái nghiệp vụ**. Một bản ghi “đã nạp” không phải một đăng ký “đã xác nhận”; một transaction “đã commit” là sự kiện kỹ thuật về lưu trữ, không đồng nghĩa với việc policy cho phép xác nhận.

### 3.2. Bất biến phải được giữ trong mọi chuyển trạng thái

**Bất biến (invariant)** là điều kiện phải đúng tại những ranh giới nhất quán đã xác định. Ví dụ: ID và khóa tham chiếu của đăng ký không được rỗng; trạng thái phải thuộc tập đã định nghĩa; không được xác nhận một đăng ký đã hủy.

Đối với quy tắc ảnh hưởng nhiều entity — như “số đăng ký được xác nhận không vượt chỉ tiêu của đợt lớp” — cần xác định **aggregate/transaction boundary** hoặc cơ chế đồng bộ phù hợp. Một phương thức `enrollment.confirm()` chỉ biết trạng thái của chính nó không thể tự bảo đảm chỉ tiêu khi có nhiều request chạy đồng thời.

Bởi vậy, **entity chứa và bảo vệ những quy tắc mà nó có đủ dữ liệu để quyết định**, còn use case điều phối các tương tác cần thiết với repository, policy khác hoặc dịch vụ miền. Không nên biến entity thành một lớp tự gọi API, SQL hoặc container DI để tự đi tìm mọi thông tin còn thiếu.

## 4. Domain entity và ORM entity khác nhau ở đâu?

| Khía cạnh | **Domain entity** | **ORM entity / persistence model** |
| --- | --- | --- |
| Trọng tâm | Ý nghĩa, hành vi và bất biến nghiệp vụ | Cấu trúc lưu trữ và cơ chế ánh xạ |
| Identity | Theo ngữ cảnh và quy tắc miền | Theo primary key/identity mapping của ORM |
| Trạng thái | Trạng thái nghiệp vụ như `PENDING`, `CONFIRMED` | Có thể kèm trạng thái ORM như new/managed/detached/removed |
| Hành vi | Phương thức có nghĩa nghiệp vụ như `confirm()`, `cancel()` | Getter/setter, lazy loading, dirty checking, persistence operation |
| Phụ thuộc | Không cần ORM, driver, HTTP hay framework | Có thể phụ thuộc annotation/decorator, base class, proxy, mapping config |
| Quan hệ | Quan hệ và ranh giới tổng hợp theo mô hình miền | Foreign key, quan hệ tham chiếu, fetch strategy, cascade |
| Kiểm thử | Có thể khởi tạo và kiểm tra policy không cần database | Thường cần giả lập/persistence context hoặc integration test để kiểm tra mapping |
| Vòng đời | Yêu cầu → xác nhận → hủy theo nghiệp vụ | Transient → persistent/managed → detached/removed, tùy ORM |
| Thay đổi thường gặp | Yêu cầu và quy tắc của miền thay đổi | Schema, index, driver, ORM hoặc hiệu năng truy vấn thay đổi |
| Vị trí trong Clean Architecture | Lõi `domain/entities`, không import tầng ngoài | Adapter lưu trữ/infrastructure, phụ thuộc vào hợp đồng phía trong khi cần |

**Ví dụ một đăng ký đã hủy về nghiệp vụ vẫn có thể được ORM quản lý và lưu trong database.** Ngược lại, một ORM object được gọi `remove()` có thể xóa bản ghi về mặt kỹ thuật mà không bảo đảm nghiệp vụ đã cho phép hủy.

### 4.1. Chữ `Entity` trong tên class không quyết định trách nhiệm

Ví dụ Java:

```java
// Ví dụ persistence model nằm ở adapter
@Entity
@Table(name = "enrollments")
public class EnrollmentJpaEntity {
    @Id
    private String id;

    @Column(name = "status_code")
    private String statusCode;

    // Constructor, getter/setter đáp ứng cơ chế JPA
}
```

Annotation `@Entity` chỉ cho biết class được ORM quản lý. Nó **không tự thực hiện** các quy tắc “chỉ xác nhận khi đang chờ” hoặc “không xác nhận nếu hết chỗ”. Đặt class trên vào package `domain` cũng không khiến các annotation framework trở thành nghiệp vụ.

Ngược lại, một class `Enrollment` không annotation, không kế thừa lớp ORM, chỉ chứa identity và phương thức `confirm()` vẫn có thể là domain entity hoàn chỉnh.

### 4.2. Có bắt buộc luôn có hai class tách biệt?

**Không.** Với hệ thống nhỏ, mapping ORM ổn định, chính sách đơn giản và ít nguy cơ lệ thuộc framework, cùng một đối tượng có thể phục vụ cả miền và lưu trữ; đây là một **quyết định đánh đổi**. Nhưng nếu yêu cầu là giữ **Dependency Rule nghiêm ngặt**, việc đưa annotation, base class hoặc kiểu ORM vào lõi tạo ràng buộc phụ thuộc cần được đánh giá.

Tách riêng có lợi khi:

- Miền nhiều bất biến/trạng thái hoặc cần kiểm thử độc lập;
- Schema thay đổi vì tối ưu lưu trữ mà ngữ nghĩa miền cần giữ ổn định;
- Cần dùng nhiều loại adapter hay thay ORM;
- ORM yêu cầu constructor/setter/proxy khiến việc bảo vệ bất biến trở nên khó khăn;
- Cần chuyển đổi giữa aggregate và nhiều bảng/collection.

Đổi lại, tách riêng có **chi phí mapping, thêm class và quy tắc đồng bộ dữ liệu**. Mục tiêu là bảo vệ chính sách quan trọng, không tạo hai class cho mọi trường dữ liệu chỉ để hoàn thành “mẫu kiến trúc”.

## 5. Entity miền phải biết và không cần biết điều gì?

Một `Enrollment` miền có thể biết:

- ID đăng ký, ID học viên, ID đợt mở lớp;
- Trạng thái nghiệp vụ hiện tại và thời điểm tiếp nhận nếu có ý nghĩa;
- Điều kiện chuyển trạng thái mà nó đủ dữ liệu để đánh giá;
- Phương thức diễn đạt hành vi như `confirm()` và `cancel()`.

Nó **không cần biết**:

- Tên bảng `enrollments`, câu `UPDATE` hay cách đánh index;
- `EntityManager`, `PrismaClient`, JPA annotation hay ORM session;
- HTTP response code, JSON request hoặc tên endpoint;
- Cách lấy secret, mở kết nối, phát message Kafka, gửi email;
- Cách composition root chọn implementation và cấu hình framework.

Những thao tác ngoài miền được thực hiện qua use case và port/adapter theo Dependency Rule.

```mermaid
flowchart LR
    HTTP["HTTP controller (input adapter)"] --> UC["ConfirmEnrollment use case"]
    UC --> DOMAIN["Enrollment (domain entity)"]
    UC --> PORT["EnrollmentRepository (application port)"]
    DBADAPTER["SqlEnrollmentRepository (persistence adapter)"] --> PORT
    DBADAPTER --> DOMAIN
    DBADAPTER --> ORM["ORM model / SQL driver"]
    ROOT["Composition root"] --> HTTP
    ROOT --> UC
    ROOT --> DBADAPTER
```

Sơ đồ biểu diễn **phụ thuộc mã nguồn**. Khi chạy, use case có thể gọi một instance `SqlEnrollmentRepository` qua kiểu `EnrollmentRepository`. Nhưng import từ application vẫn hướng đến port do application sở hữu, không trỏ thẳng đến ORM.

## 6. Ví dụ TypeScript: xây entity có identity và vòng đời rõ ràng

Các khối mã sau đại diện cho **những file tách biệt**. Chúng minh họa quy tắc của chính đăng ký. Việc xác nhận chỗ cuối cùng của đợt lớp, authorization và transaction phân bổ chỗ sẽ được thiết kế bổ sung theo nhu cầu nghiệp vụ thực tế.

### 6.1. Domain entity giữ danh tính và bảo vệ trạng thái

```typescript
// domain/Enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

export type EnrollmentSnapshot = {
  id: string;
  learnerId: string;
  offeringId: string;
  status: EnrollmentStatus;
  requestedAt: Date;
};

export class Enrollment {
  private currentStatus: EnrollmentStatus;
  private readonly createdOn: Date;

  private constructor(snapshot: EnrollmentSnapshot) {
    if (!snapshot.id.trim() ||
        !snapshot.learnerId.trim() ||
        !snapshot.offeringId.trim()) {
      throw new Error("ENROLLMENT_IDENTITY_REQUIRED");
    }
    if (!["PENDING", "CONFIRMED", "CANCELLED"].includes(snapshot.status)) {
      throw new Error("UNKNOWN_ENROLLMENT_STATUS");
    }
    if (!Number.isFinite(snapshot.requestedAt.getTime())) {
      throw new Error("INVALID_REQUEST_TIME");
    }

    this.id = snapshot.id;
    this.learnerId = snapshot.learnerId;
    this.offeringId = snapshot.offeringId;
    this.currentStatus = snapshot.status;
    this.createdOn = new Date(snapshot.requestedAt.getTime());
  }

  readonly id: string;
  readonly learnerId: string;
  readonly offeringId: string;

  static request(input: {
    id: string;
    learnerId: string;
    offeringId: string;
    requestedAt: Date;
  }): Enrollment {
    return new Enrollment({ ...input, status: "PENDING" });
  }

  // Dùng khi khôi phục từ dữ liệu đã lưu, vẫn xác minh bất biến.
  static rehydrate(snapshot: EnrollmentSnapshot): Enrollment {
    return new Enrollment(snapshot);
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  get requestedAt(): Date {
    return new Date(this.createdOn.getTime());
  }

  confirm(): void {
    if (this.currentStatus !== "PENDING") {
      throw new Error("ONLY_PENDING_CAN_BE_CONFIRMED");
    }
    this.currentStatus = "CONFIRMED";
  }

  cancel(): void {
    if (this.currentStatus === "CANCELLED") {
      throw new Error("ENROLLMENT_ALREADY_CANCELLED");
    }
    this.currentStatus = "CANCELLED";
  }

  sameIdentityAs(other: Enrollment): boolean {
    return this.id === other.id;
  }
}
```

Những lựa chọn đáng chú ý:

1. **Identity bất biến:** các trường `id`, `learnerId` và `offeringId` là `readonly`. Trong ví dụ này, quan hệ của đăng ký không được chuyển sang học viên/đợt lớp khác; nếu sản phẩm cho phép chuyển lớp, phải xác định đó là **thay đổi entity cũ hay tạo đăng ký mới**.
2. **Trạng thái có kiểm soát:** client không có setter `status` tùy ý; `confirm()` và `cancel()` thể hiện hành động miền.
3. **Khởi tạo có ý nghĩa:** `request()` tạo `PENDING`, không nhận bất kỳ trạng thái nào từ HTTP request.
4. **Khôi phục không bỏ qua bất biến:** `rehydrate()` dùng khi adapter đọc dữ liệu đã lưu, nhưng vẫn kiểm tra ID, trạng thái và thời gian.
5. **Thời gian được truyền vào:** entity không tự gọi `new Date()` để quyết định thời điểm yêu cầu; use case có thể dùng `Clock` port và kiểm thử bằng thời gian cố định.
6. **Không có ORM:** entity chỉ dùng kiểu cơ bản của TypeScript/JavaScript và quy tắc nghiệp vụ.

Đoạn mã chưa kiểm tra quyền hủy, thời hạn hủy hay sức chứa của đợt lớp vì những dữ kiện này chưa nằm trong phạm vi entity. Việc gọi `cancel()` khi `CONFIRMED` được phép trong giả định của bài; hệ thống thật phải xác nhận chính sách này trước.

### 6.2. Use case tương tác qua repository port

```typescript
// application/enrollment/EnrollmentRepository.ts
import type { Enrollment } from "../../domain/Enrollment";

export interface EnrollmentRepository {
  findById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}
```

```typescript
// application/enrollment/ConfirmEnrollment.ts
import type { EnrollmentRepository } from "./EnrollmentRepository";

export class ConfirmEnrollment {
  constructor(private readonly enrollments: EnrollmentRepository) {}

  async execute(id: string): Promise<"CONFIRMED" | "NOT_FOUND"> {
    const enrollment = await this.enrollments.findById(id);
    if (!enrollment) return "NOT_FOUND";

    enrollment.confirm();
    await this.enrollments.save(enrollment);
    return "CONFIRMED";
  }
}
```

Use case quyết định **tìm, xác nhận, lưu** theo một luồng nghiệp vụ. Nó không biết PostgreSQL, Prisma hay JPA. Lỗi `ONLY_PENDING_CAN_BE_CONFIRMED` bắt nguồn từ domain entity.

Ví dụ này cố tình **chỉ kiểm tra chuyển trạng thái của một đăng ký**, chưa kiểm tra khả năng còn chỗ, phân quyền hay concurrency. Nếu yêu cầu xác nhận phụ thuộc vào sức chứa, cần mở rộng use case/port và bảo đảm kiểm tra sức chứa **nguyên tử** với việc lưu, chẳng hạn bằng transaction và cơ chế khóa/điều kiện cập nhật phù hợp. Không nên coi `findById()` rồi `save()` trong đoạn minh họa là giải pháp chống xác nhận vượt chỉ tiêu.

## 7. ORM entity và mapper nằm ở adapter

Một database có thể lưu đăng ký trong bảng `enrollments` với các cột:

| Cột lưu trữ | Ý nghĩa kỹ thuật | Ánh xạ phía domain |
| --- | --- | --- |
| `enrollment_id` | Khóa chính/khóa tham chiếu trong database | `Enrollment.id` |
| `learner_id` | Khóa tham chiếu học viên | `Enrollment.learnerId` |
| `offering_id` | Khóa tham chiếu đợt lớp | `Enrollment.offeringId` |
| `status_code` | Mã trạng thái được lưu | `Enrollment.status` |
| `requested_at` | Giá trị thời gian theo quy ước lưu trữ | `Enrollment.requestedAt` |
| `row_version` | Phiên bản phục vụ optimistic locking | Chi tiết kỹ thuật hoặc token concurrency theo hợp đồng, **không phải trạng thái nghiệp vụ** |

Trong SQL, **row** là dữ liệu lưu trữ; ORM có thể tạo **entity persistence** có những field tương ứng. Ở ví dụ TypeScript dưới đây, ta dùng `EnrollmentRow` làm mô hình persistence để tập trung vào mapping, không buộc người học phải cài một ORM cụ thể.

### 7.1. Chuyển từ row sang domain và ngược lại

```typescript
// infrastructure/persistence/EnrollmentMapper.ts
import {
  Enrollment,
  type EnrollmentStatus
} from "../../domain/Enrollment";

export type EnrollmentRow = {
  enrollment_id: string;
  learner_id: string;
  offering_id: string;
  status_code: string;
  requested_at: string;
  row_version: number;
};

function parseStatus(value: string): EnrollmentStatus {
  switch (value) {
    case "PENDING":
    case "CONFIRMED":
    case "CANCELLED":
      return value;
    default:
      throw new Error("INVALID_STORED_ENROLLMENT_STATUS");
  }
}

export function toDomain(row: EnrollmentRow): Enrollment {
  return Enrollment.rehydrate({
    id: row.enrollment_id,
    learnerId: row.learner_id,
    offeringId: row.offering_id,
    status: parseStatus(row.status_code),
    requestedAt: new Date(row.requested_at)
  });
}

export function toPersistence(
  entity: Enrollment
): Omit<EnrollmentRow, "row_version"> {
  return {
    enrollment_id: entity.id,
    learner_id: entity.learnerId,
    offering_id: entity.offeringId,
    status_code: entity.status,
    requested_at: entity.requestedAt.toISOString()
  };
}
```

Mapper là một **chi tiết của infrastructure**: nó có thể biết cả `EnrollmentRow` lẫn `Enrollment`. Domain không import mapper. `row_version` được lược khỏi dữ liệu nghiệp vụ để nhấn mạnh rằng cơ chế khóa phiên bản có thể được xử lý ở adapter hoặc qua một hợp đồng concurrency riêng, thay vì bắt domain entity mang theo mọi cột kỹ thuật.

Việc chuyển đổi có thể thất bại nếu dữ liệu cũ không hợp lệ. Đây là tín hiệu cần xử lý dữ liệu hoặc luật tương thích một cách rõ ràng; **không được âm thầm bỏ qua validation** trong `rehydrate()` chỉ để cho qua mọi row.

### 7.2. Adapter thực thi repository port

```typescript
// infrastructure/persistence/SqlEnrollmentRepository.ts
import type { EnrollmentRepository }
  from "../../application/enrollment/EnrollmentRepository";
import type { Enrollment } from "../../domain/Enrollment";
import {
  toDomain, toPersistence, type EnrollmentRow
} from "./EnrollmentMapper";

export interface SqlClient {
  queryOne(sql: string, values: readonly unknown[]):
    Promise<EnrollmentRow | null>;
  execute(sql: string, values: readonly unknown[]):
    Promise<{ rowCount: number }>;
}

export class SqlEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly db: SqlClient) {}

  async findById(id: string): Promise<Enrollment | null> {
    const row = await this.db.queryOne(
      "SELECT * FROM enrollments WHERE enrollment_id = $1",
      [id]
    );
    return row ? toDomain(row) : null;
  }

  async save(entity: Enrollment): Promise<void> {
    const data = toPersistence(entity);
    const result = await this.db.execute(
      "UPDATE enrollments SET status_code = $1 WHERE enrollment_id = $2",
      [data.status_code, data.enrollment_id]
    );
    if (result.rowCount !== 1) {
      throw new Error("ENROLLMENT_WRITE_NOT_APPLIED");
    }
  }
}
```

`SqlClient` là hợp đồng kỹ thuật nội bộ của adapter, có thể được triển khai bằng driver PostgreSQL phù hợp. Dùng placeholder `$1`, `$2` để truyền tham số thay vì ghép chuỗi SQL. Trên thực tế, adapter còn cần thống nhất hành vi tạo mới, thời điểm cập nhật, lỗi, transaction, kiểu thời gian và tương thích schema.

**Quan trọng:** hàm `save()` ở đây chỉ minh họa **mapping và hướng phụ thuộc**. Câu `UPDATE` chưa kiểm tra phiên bản `row_version` và không an toàn trước mọi tình huống concurrent update. Phải bổ sung bảo vệ phù hợp trước khi dùng cho luồng nhiều người xác nhận/hủy đồng thời.

### 7.3. Composition root quyết định implementation thực tế

```typescript
// bootstrap/createConfirmEnrollment.ts
import { ConfirmEnrollment }
  from "../application/enrollment/ConfirmEnrollment";
import {
  SqlEnrollmentRepository, type SqlClient
} from "../infrastructure/persistence/SqlEnrollmentRepository";

export function createConfirmEnrollment(db: SqlClient): ConfirmEnrollment {
  return new ConfirmEnrollment(new SqlEnrollmentRepository(db));
}
```

**Composition root** được phép import use case và SQL adapter để nối chúng. Entity và use case **không import ngược** composition root hoặc database driver. Khi cần thay lưu trữ bằng adapter khác, mã nguồn chính sách có thể giữ nguyên **nếu port và ngữ nghĩa nghiệp vụ vẫn phù hợp**.

## 8. Identity, ORM session và tính nhất quán khi chạy đồng thời

Một ORM có thể cung cấp các tính năng hữu ích nhưng không thay thế thiết kế vòng đời miền.

### 8.1. Identity map không phải toàn bộ identity nghiệp vụ

ORM thường quản lý **identity map trong một session/persistence context**: mỗi row theo khóa chính có thể được biểu diễn bởi cùng một object managed trong phạm vi session đó. Điều này giúp nhất quán tham chiếu trong session, nhưng không chứng minh hai object lấy ở **hai request khác nhau** là hai entity nghiệp vụ khác nhau.

Sau khi đóng session, entity miền vẫn có identity `ENR-42`. Khi nạp lại, object mới có thể có tham chiếu khác nhưng vẫn đại diện cho cùng đăng ký.

### 8.2. Managed/detached không đồng nghĩa PENDING/CONFIRMED

Trạng thái ORM và trạng thái nghiệp vụ là **hai trục khác nhau**:

| Trạng thái hoặc thao tác ORM | Ý nghĩa kỹ thuật | Không được suy ra |
| --- | --- | --- |
| New/transient | Object chưa được ORM quản lý/lưu | Chưa gửi yêu cầu đăng ký |
| Managed | Object đang được persistence context theo dõi | Đã xác nhận đăng ký |
| Detached | Object không còn gắn với context đang hoạt động | Đăng ký đã hủy |
| Removed/deleted | ORM có kế hoạch hoặc đã xóa dữ liệu | Nghiệp vụ đã cho phép hủy |
| Flush/commit | Đồng bộ hoặc xác nhận transaction lưu trữ | Mọi quy tắc nghiệp vụ đã được kiểm tra |

Có thể cần **soft delete** hoặc giữ lịch sử đăng ký sau hủy. Gọi `repository.delete(id)` không thể thay thế `enrollment.cancel()` nếu chính sách yêu cầu kiểm tra quyền, thời hạn hoặc hoàn chỗ.

### 8.3. Lost update và optimistic concurrency

Giả sử hai request cùng đọc `Enrollment(id=ENR-42, status=PENDING)`, rồi một request **xác nhận**, request còn lại **hủy**. Nếu cả hai lưu bằng `UPDATE` không có kiểm tra phiên bản, lệnh sau có thể ghi đè lệnh trước dù nó đã dựa trên dữ liệu cũ.

Một cơ chế thông dụng là **optimistic locking**:

```sql
UPDATE enrollments
SET status_code = :new_status,
    row_version = row_version + 1
WHERE enrollment_id = :id
  AND row_version = :expected_version;
```

Nếu số row được cập nhật bằng **0**, adapter có thể phát hiện xung đột phiên bản hoặc dữ liệu không còn tồn tại, rồi báo theo hợp đồng đã thiết kế. Cần phân biệt hai nguyên nhân đó khi ứng dụng cần hành vi khác nhau. Một cách khác là dùng transaction với khóa phù hợp.

Đối với ràng buộc **sức chứa đợt lớp**, chỉ kiểm tra phiên bản *một đăng ký* chưa đủ; phải bảo vệ phép xác nhận liên quan đến tổng số chỗ của đợt lớp. Entity chỉ bảo vệ bất biến nội bộ; **quy tắc liên aggregate cần một ranh giới nhất quán rộng hơn**.

Không nên để use case truyền trực tiếp `EntityManager` hay `PrismaTransactionClient` chỉ để xử lý concurrency. Nếu use case cần một ngữ nghĩa “xác nhận nguyên tử khi còn chỗ”, hãy thiết kế port hoặc đơn vị giao dịch thể hiện ngữ nghĩa đó và để adapter cung cấp cơ chế phù hợp.

## 9. Kiểm thử entity miền độc lập ORM

### 9.1. Unit test cho identity và vòng đời

```typescript
// tests/Enrollment.test.ts - minh họa bằng Vitest
import { expect, it } from "vitest";
import { Enrollment } from "../domain/Enrollment";

const requestedAt = new Date("2026-12-01T10:00:00.000Z");

it("giữ nguyên identity sau khi xác nhận rồi hủy", () => {
  const enrollment = Enrollment.request({
    id: "ENR-42",
    learnerId: "L-09",
    offeringId: "O-11",
    requestedAt
  });

  const originalId = enrollment.id;
  enrollment.confirm();
  expect(enrollment.status).toBe("CONFIRMED");
  enrollment.cancel();
  expect(enrollment.status).toBe("CANCELLED");
  expect(enrollment.id).toBe(originalId);
});

it("không cho xác nhận một đăng ký đã hủy", () => {
  const enrollment = Enrollment.request({
    id: "ENR-42",
    learnerId: "L-09",
    offeringId: "O-11",
    requestedAt
  });
  enrollment.cancel();

  expect(() => enrollment.confirm())
    .toThrow("ONLY_PENDING_CAN_BE_CONFIRMED");
});

it("nhận diện cùng entity dù trạng thái khác nhau", () => {
  const previous = Enrollment.rehydrate({
    id: "ENR-42", learnerId: "L-09", offeringId: "O-11",
    status: "PENDING", requestedAt
  });
  const latest = Enrollment.rehydrate({
    id: "ENR-42", learnerId: "L-09", offeringId: "O-11",
    status: "CONFIRMED", requestedAt
  });

  expect(previous === latest).toBe(false);
  expect(previous.sameIdentityAs(latest)).toBe(true);
});
```

Những test này **không cần ORM, HTTP server hay database**; chúng xác nhận chính sách và cách hiểu identity. Test khi `rehydrate()` nhận dữ liệu sai cũng cần có, vì dữ liệu persistent có thể được tạo từ phiên bản phần mềm cũ.

### 9.2. Unit test cho use case qua fake repository

```typescript
// tests/ConfirmEnrollment.test.ts - minh họa Vitest
import { expect, it } from "vitest";
import { Enrollment } from "../domain/Enrollment";
import { ConfirmEnrollment }
  from "../application/enrollment/ConfirmEnrollment";
import type { EnrollmentRepository }
  from "../application/enrollment/EnrollmentRepository";

class FakeEnrollments implements EnrollmentRepository {
  readonly saved: Enrollment[] = [];
  constructor(private readonly enrollment: Enrollment | null) {}

  async findById(id: string): Promise<Enrollment | null> {
    return this.enrollment?.id === id ? this.enrollment : null;
  }

  async save(enrollment: Enrollment): Promise<void> {
    this.saved.push(enrollment);
  }
}

it("xác nhận đăng ký đang chờ và yêu cầu lưu", async () => {
  const original = Enrollment.request({
    id: "ENR-42", learnerId: "L-09", offeringId: "O-11",
    requestedAt: new Date("2026-12-01T10:00:00.000Z")
  });
  const repository = new FakeEnrollments(original);

  const result = await new ConfirmEnrollment(repository)
    .execute("ENR-42");

  expect(result).toBe("CONFIRMED");
  expect(repository.saved).toHaveLength(1);
  expect(repository.saved[0].status).toBe("CONFIRMED");
});
```

Fake bảo đảm use case không cần SQL adapter để kiểm tra **điều phối nghiệp vụ**. Nhưng unit test với fake không chứng minh rằng câu SQL, mapper, optimistic locking hay transaction hoạt động đúng.

### 9.3. Integration test cho ORM/SQL adapter

Kiểm thử riêng tầng persistence cần xác minh:

1. Row tạo hoặc đọc từ database được ánh xạ đúng sang domain identity, trạng thái và thời gian.
2. Khi persist rồi nạp lại, entity có **cùng identity nghiệp vụ** và đúng trạng thái được cho phép.
3. Schema constraint và logic kiểm tra trùng ID hoạt động dưới truy cập đồng thời.
4. Khi hai update cùng phiên bản, adapter phát hiện lost update theo chiến lược đã chọn.
5. Row không hợp lệ (trạng thái không biết, thời gian sai) được báo lỗi đúng thay vì âm thầm sửa.
6. Lazy loading, cascade, transaction, mapping quan hệ và migration được thử với hạ tầng phù hợp.

Kiểm thử kiến trúc hoặc lint có thể ngăn `domain` import `infrastructure`/ORM và ngăn `application` import implementation lưu trữ. Đây là cách biến Dependency Rule từ lời khuyên thành kiểm tra có thể lặp lại.

## 10. Các sai lầm thường gặp khi nhầm domain entity với ORM entity

| Dấu hiệu | Tác động | Hướng điều chỉnh |
| --- | --- | --- |
| Dùng `@Entity` hoặc `PrismaModel` rồi gọi đó là domain entity chỉ vì tên class | Quy tắc nghiệp vụ gắn vào chi tiết ORM | Xác định hành vi/bất biến trước; xem có cần mô hình domain riêng hay không |
| Entity chỉ có getter/setter, use case sửa trạng thái tùy ý | Quy tắc chuyển trạng thái phân tán, khó bảo vệ invariant | Dùng phương thức có ý nghĩa như `confirm()`, `cancel()` |
| So sánh entity chỉ bằng mọi thuộc tính hiện tại | Một entity thay trạng thái bị coi thành đối tượng khác | So sánh dựa trên identity trong đúng ngữ cảnh |
| Dùng email hoặc tên người làm ID của học viên | Thuộc tính thay đổi khiến identity không ổn định | Chọn định danh bền vững, giữ email là thuộc tính |
| Dùng `===` để suy ra cùng domain entity giữa hai request | Tham chiếu object không thể hiện identity giữa các lần nạp | So sánh ID phù hợp, xét phiên bản dữ liệu khi cần |
| Constructor ORM được tự do set mọi field rồi lưu | Có thể tạo trạng thái miền bất hợp lệ | Chặn tại domain factory/transition và bảo vệ bằng constraint lưu trữ |
| Chuyển `CANCELLED` bằng cách xóa row | Mất lịch sử, lách kiểm tra hủy | Mô hình hóa hành vi hủy theo quy tắc; tách khỏi delete kỹ thuật |
| Để domain tự query database để kiểm tra còn chỗ | Vi phạm Dependency Rule, khó test và khó kiểm soát transaction | Use case điều phối qua port; adapter thực hiện kiểm tra/ghi nhất quán |
| Bỏ qua version/concurrency vì “ORM sẽ tự lo” | Có thể ghi đè cập nhật hoặc vượt chỉ tiêu | Xác định ranh giới nhất quán và cấu hình cơ chế khóa có kiểm thử |
| Luôn tạo hai class với mapping 1:1 cho mọi CRUD | Độ phức tạp và chi phí bảo trì tăng | Tách khi ranh giới mang lại giá trị rõ, ưu tiên chính sách quan trọng |
| DTO/API nhận trực tiếp ORM entity có quan hệ lazy | Rò rỉ schema, gây query ngầm hoặc lộ dữ liệu | Ánh xạ sang model đầu ra chuyên biệt ở adapter |

## 11. Quy trình xác định entity từ yêu cầu thực tế

Khi phân tích một miền chưa quen, có thể tiến hành:

1. **Ghi nhận ngôn ngữ nghiệp vụ:** những đối tượng nào cần được theo dõi liên tục qua nhiều sự kiện? Cách người dùng nhận diện chúng là gì?
2. **Tách identity khỏi thuộc tính:** xác định cái gì đổi được và cái gì giữ entity vẫn là chính nó; làm rõ phạm vi duy nhất.
3. **Vẽ vòng đời:** liệt kê trạng thái, lệnh chuyển trạng thái, điều kiện hợp lệ và trường hợp cấm.
4. **Xác định bất biến:** quy tắc thuộc một entity hay cần phối hợp nhiều entity/aggregate? Điều gì phải được bảo đảm khi xử lý đồng thời?
5. **Đặt hành vi trong domain khi đủ dữ kiện:** dùng phương thức có tên nghiệp vụ, tránh setter mở tự do.
6. **Đặt điều phối trong use case:** lấy dữ liệu và gọi domain qua port, không cho entity import adapter hoặc framework.
7. **Thiết kế mô hình lưu trữ riêng khi cần:** cấu hình bảng, key, index, ORM relationship, mapping và cơ chế transaction tại infrastructure.
8. **Kiểm thử từng ranh giới:** unit test identity/vòng đời, use case test bằng fake, adapter integration test và architecture rule.

### Ma trận ra quyết định nhanh

| Câu hỏi | Nếu câu trả lời là “có” | Gợi ý |
| --- | --- | --- |
| Đối tượng phải giữ cùng danh tính qua nhiều lần thay đổi? | Cần nhận diện bằng ID ổn định | Xem xét **domain entity** |
| Đối tượng chỉ quan trọng bởi giá trị hiện tại, không có vòng đời riêng? | Hai giá trị giống nhau có thể xem là tương đương | Xem xét **value object** |
| Class có decorator, proxy, khóa lưu trữ và dirty checking? | Phục vụ ORM/persistence | Xếp trách nhiệm kỹ thuật vào adapter |
| Quy tắc cần kiểm thử mà không kết nối database? | Chính sách quan trọng cần độc lập | Tách behavior/entity khỏi lớp ORM khi có lợi |
| Có nhiều request thay đổi cùng entity? | Rủi ro lost update hoặc vi phạm invariant | Xác định transaction/locking và thử concurrency |
| Dữ liệu cần lưu nhưng không có chính sách đáng kể? | Chủ yếu CRUD/mapping | Có thể giữ thiết kế gọn, tránh tách lớp không cần thiết |

## 12. Bài tập và câu hỏi tự kiểm tra

**Bài tập A — Danh tính:** Trong hệ thống bán hàng, khách hàng đổi số điện thoại và địa chỉ nhưng giữ cùng mã khách hàng. Hãy giải thích vì sao đó thường là **cùng entity**. Nếu email được dùng làm khóa chính, điều gì xảy ra khi đổi email? Phân biệt ID nghiệp vụ với khóa kỹ thuật.

**Bài tập B — Vòng đời:** Vẽ state diagram cho `Order` với `DRAFT`, `PLACED`, `PAID`, `CANCELLED`. Định nghĩa những chuyển trạng thái hợp lệ và các tình huống bị từ chối. Xác định thao tác nào cần dữ liệu của entity khác hoặc cổng thanh toán.

**Bài tập C — Phân biệt ORM:** Một class có `@Entity`, `@Id` và `@ManyToOne`, đồng thời có phương thức `approve()` kiểm tra điều kiện nghiệp vụ. Hãy chỉ ra phần nào là chi tiết ORM, phần nào là chính sách. Đề xuất cách tách nếu muốn lõi không phụ thuộc JPA.

**Bài tập D — Concurrency:** Hai request cùng đọc đăng ký `PENDING`, sau đó một request xác nhận còn request kia hủy. Chỉ dùng `UPDATE status_code WHERE id` có thể gây lỗi gì? Hãy đề xuất ít nhất một chiến lược phát hiện xung đột và cách kiểm thử.

**Bài tập E — Mapping:** Một ORM row có `row_version`, `status_code`, `created_timestamp`. Domain entity có `status`, `requestedAt` và hành vi `confirm()`. Những thông tin nào nên đi qua mapper? Điều gì phải được kiểm tra khi `rehydrate()`?

**Câu hỏi tự kiểm tra:**

1. Vì sao hai object khác nhau trong bộ nhớ có thể đại diện cho cùng domain entity?
2. Khi nào ID của một entity cần mang thêm `tenantId` hoặc phạm vi ngữ cảnh?
3. Vì sao trạng thái `managed` của ORM không cho biết đăng ký đã `CONFIRMED`?
4. Tại sao không nên coi phép gọi `repository.delete(id)` là nghiệp vụ “hủy đăng ký”?
5. Domain entity có nhất thiết phải là một class được annotate bởi ORM không? Hãy phân biệt entity trong Clean Architecture với domain entity theo DDD.
6. Trong ví dụ `ConfirmEnrollment`, điều gì phải bổ sung để bảo đảm không vượt sức chứa khi nhiều người cùng xác nhận?
7. Vì sao tách mapper/domain entity vẫn cần integration test cho SQL adapter?

## 13. Kết luận

**Domain entity** diễn đạt một đối tượng nghiệp vụ có **danh tính và vòng đời**; trạng thái thay đổi thông qua hành vi phải giữ bất biến, còn identity vẫn ổn định trong phạm vi miền. **ORM entity** diễn đạt cách framework ánh xạ và quản lý dữ liệu, với vòng đời session/persistence khác với vòng đời nghiệp vụ. Hai cách dùng từ “entity” không nên bị trộn thành một.

Trong Clean Architecture, entity và use case cần bảo vệ **chính sách** khỏi HTTP, database, ORM và framework theo **Dependency Rule**. Repository port do phía trong sở hữu, adapter bên ngoài thực thi lưu trữ/mapping, còn composition root nối các implementation. Tách domain entity khỏi ORM entity không phải mục tiêu hình thức: giá trị của nó nằm ở chỗ **dễ mô hình hóa identity, kiểm thử chuyển trạng thái, giữ invariants và thay đổi cơ chế lưu trữ có kiểm soát**. Khi nghiệp vụ đơn giản, có thể cân nhắc một thiết kế ít lớp hơn với chi phí phù hợp; khi chính sách quan trọng và vòng đời phức tạp, ranh giới rõ ràng giúp hệ thống tiến hóa an toàn hơn.
