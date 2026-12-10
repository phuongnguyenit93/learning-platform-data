# Ánh xạ danh tính, Value Object, quan hệ và trạng thái vòng đời

## 1. Bài toán: lưu một mô hình miền mà không làm biến dạng ý nghĩa của nó

Một học viên đăng ký khóa học. Trong domain, ta có thể có các khái niệm `Learner`, `Course` và `Enrollment`. Enrollment có danh tính riêng, liên kết với learner và course, mang trạng thái `ACTIVE` hoặc `CANCELLED`, có thời điểm đăng ký và những giá trị bất biến như `EnrollmentId`, `CourseId` hay `Money`.

Trong database, những khái niệm ấy có thể được lưu thành:

- Một cột `id` kiểu UUID, ULID hoặc bigint.
- Hai khóa ngoại `learner_id` và `course_id`.
- Một cột `status` kiểu text hoặc enum.
- Một cột timestamp.
- Một số cột biểu diễn các thành phần của Value Object.

**Ánh xạ lưu trữ (persistence mapping)** là quá trình chuyển đổi giữa mô hình miền và cấu trúc lưu trữ, đồng thời giữ đúng ý nghĩa của danh tính, giá trị, quan hệ và trạng thái vòng đời.

Nếu dùng trực tiếp ORM entity làm domain entity, domain có thể bị phụ thuộc decorator, lazy-loading proxy, session và cách ORM quản lý quan hệ. Nếu mapping chỉ là copy field máy móc, dữ liệu có thể mất invariant: hai Enrollment trùng identity, Money có currency không hợp lệ, quan hệ trỏ sang tenant khác, hoặc một trạng thái không hợp lệ được phục hồi thành đối tượng domain.

Bài này thuộc chương **Ánh xạ lưu trữ** trong module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi hơn.

Sau bài học, người học có thể:

1. Phân biệt domain identity với primary key và lựa chọn cách lưu danh tính ổn định.
2. Ánh xạ Value Object theo kiểu atomic, embedded hoặc nhiều cột mà không làm mất invariant.
3. Lưu quan hệ entity bằng foreign key và ID mà không kéo toàn bộ object graph vào aggregate.
4. Phục hồi entity/aggregate từ dữ liệu lưu trữ qua một boundary có kiểm soát.
5. Ánh xạ trạng thái vòng đời, thời gian, soft delete và version mà không để database schema quyết định nghiệp vụ.
6. Xử lý dữ liệu cũ, enum mới, migration, optimistic concurrency và lỗi mapping.
7. Kiểm thử round-trip mapping, repository contract, transaction và tính toàn vẹn dữ liệu.

> **Nguyên tắc chính:** Domain model quyết định ý nghĩa của identity, value, relationship và lifecycle. Persistence adapter quyết định lưu những ý nghĩa đó bằng bảng, cột, khóa, JSON hay ORM như thế nào.

## 2. Vị trí của persistence mapping trong Clean Architecture

Persistence mapping nằm ở phía ngoài của domain/application. Use case cần một khả năng lưu hoặc tải dữ liệu thông qua output port. Adapter hiện thực port bằng database driver hoặc ORM, sau đó map cấu trúc lưu trữ sang kiểu trung lập hoặc domain object.

```
flowchart TB
    UC["Application Use Case"]
    Port["Repository / Unit of Work Port"]
    Adapter["Persistence Adapter"]
    Mapper["Persistence Mapper"]
    DB[("Database schema")]
    Domain["Domain Entity + Value Objects"]

    UC -->|"gọi contract"| Port
    Port -.->|"được implement bởi"| Adapter
    Adapter --> Mapper
    Mapper -->|"reconstitute / persist"| Domain
    Mapper -->|"row / columns"| DB
```

Sơ đồ mô tả trách nhiệm và luồng dữ liệu. **Dependency Rule** kiểm soát chiều import mã nguồn:

- Domain không import ORM, SQL driver hoặc migration framework.
- Application sở hữu repository/output port mà use case cần.
- Persistence adapter import port và domain types để implement.
- Composition root khởi tạo database adapter và inject vào use case.

Một repository có thể trả domain aggregate nếu use case cần hành vi của aggregate; một query adapter có thể trả read DTO nếu chỉ cần trình bày dữ liệu. Không có yêu cầu mọi query phải dựng domain entity.

### 2.1. Runtime call và source dependency là hai chuyện khác nhau

Runtime:

```
sequenceDiagram
    participant U as Use Case
    participant R as Repository Port
    participant P as PostgreSQL Adapter
    participant DB as Database

    U->>R: get(EnrollmentId)
    R->>P: gọi implementation đã inject
    P->>DB: SELECT row
    DB-->>P: persistence row
    P->>P: validate + map
    P-->>U: Domain Enrollment
```

Mã nguồn:

```
flowchart LR
    Adapter["PostgreSQL Adapter"] --> Port["Application Repository Port"]
    Adapter --> Domain["Domain Types"]
    Application["Use Case"] --> Port
    Application --> Domain
    Bootstrap["Composition Root"] --> Adapter
    Bootstrap --> Application
```

Use case gọi repository ở runtime nhưng không import `PostgresEnrollmentRepository`. Adapter phụ thuộc vào abstraction phía trong. Mapping không phải lý do để đưa SQL type hoặc ORM model vào domain.

## 3. Phân biệt Domain Identity và Database Key

### 3.1. Identity là điều làm một entity tiếp tục là chính nó

Một **Entity** được nhận diện bằng identity xuyên suốt vòng đời. Hai enrollment có thể có cùng learner, course, status và thời điểm tạo gần nhau nhưng vẫn là hai entity khác nhau nếu identity khác nhau.

Ví dụ:

- `enr-100` là enrollment được tạo lần đầu.
- Enrollment bị hủy nhưng vẫn tồn tại để audit.
- Học viên đăng ký lại, hệ thống tạo `enr-245`.
- Hai entity có dữ liệu field giống nhau không vì thế trở thành cùng một entity.

Identity là khái niệm domain. Primary key là cơ chế database dùng để nhận diện một row. Chúng có thể dùng cùng một giá trị, nhưng không phải lúc nào cũng bắt buộc.

### 3.2. Surrogate key và natural key

| Cách chọn key | Ví dụ | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Surrogate key** | UUID, ULID, sequence ID | Ổn định, ít phụ thuộc thuộc tính nghiệp vụ, dễ tham chiếu | Cần quản lý sinh ID và tính duy nhất |
| **Natural key** | Mã học viên do tổ chức cấp | Có ý nghĩa nghiệp vụ, có thể dùng để tìm kiếm | Có thể đổi, tái sử dụng hoặc trùng giữa tenant |
| **Composite key** | `(tenant_id, course_code)` | Phản ánh phạm vi tự nhiên | Phức tạp khi tham chiếu và thay đổi thành phần |
| **External identity** | `(provider, external_ref)` | Dùng cho tích hợp | Phải xử lý uniqueness theo provider và vòng đời mapping |

Không chọn natural key chỉ vì nó dễ đọc. Nếu mã học viên có thể đổi khi chuyển trường, dùng nó làm identity lâu dài có thể khiến mọi foreign key và audit reference phải cập nhật. Có thể giữ một surrogate domain identity ổn định, đồng thời lưu mã nghiệp vụ như thuộc tính có unique constraint trong phạm vi tenant.

### 3.3. Một Value Object cho EnrollmentId

```ts
// domain/EnrollmentId.ts
export class EnrollmentId {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static from(raw: string): EnrollmentId {
    const value = raw.trim();
    if (!/^enr-[a-z0-9-]{3,80}$/.test(value)) {
      throw new Error("INVALID_ENROLLMENT_ID");
    }
    return new EnrollmentId(value);
  }

  equals(other: EnrollmentId): boolean {
    return this.value === other.value;
  }
}
```

`EnrollmentId` là Value Object biểu diễn identity của Enrollment. Trong domain, so sánh identity bằng giá trị của ID:

```ts
const sameEnrollment =
  EnrollmentId.from("enr-100").equals(
    EnrollmentId.from("enr-100")
  ); // true
```

Trong database, `enrollment.id` có thể là UUID, bigint hoặc chuỗi `enr-100`. Adapter chịu trách nhiệm chuyển đổi. Nếu database dùng UUID nhưng domain dùng ID có prefix, mapper có thể lưu UUID thuần và giữ format public ở boundary; không cần ép domain biết schema cột.

### 3.4. Identity có phạm vi tenant

Nếu mã học viên `S001` có thể xuất hiện ở nhiều trường, natural key phải được scope:

- Unique `(tenant_id, learner_code)`.
- Domain identity vẫn có thể là `LearnerId` toàn cục.
- Repository lookup cần nhận tenant context khi use case chỉ được truy cập dữ liệu tenant hiện tại.

Không nên suy luận tenant từ ID hoặc tin rằng UUID khó đoán là cơ chế authorization. Identity trả lời “đối tượng nào”; authorization trả lời “actor có được truy cập không”.

## 4. Ánh xạ identity từ domain sang database

Có nhiều chiến lược. Chọn một chiến lược có hợp đồng rõ ràng, không để ORM tự phát sinh identity khác domain mà adapter không biết.

### 4.1. Domain ID chính là primary key

Ví dụ:

```sql
CREATE TABLE enrollments (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  learner_id UUID NOT NULL,
  course_id UUID NOT NULL,
  status VARCHAR(20) NOT NULL
);
```

Domain `EnrollmentId` có thể bọc UUID; adapter serialize giá trị UUID vào cột `id` và parse ngược khi load. Cách này đơn giản khi ID được sinh trước khi ghi và không cần database sequence.

### 4.2. Database surrogate key tách với domain ID

```sql
CREATE TABLE enrollments (
  row_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  enrollment_ref VARCHAR(100) NOT NULL UNIQUE,
  tenant_id UUID NOT NULL,
  learner_id UUID NOT NULL,
  course_id UUID NOT NULL,
  status VARCHAR(20) NOT NULL
);
```

- `row_id` là khóa kỹ thuật cho database/index/join.
- `enrollment_ref` là identity mà domain/application sử dụng.
- Mapper lấy `enrollment_ref` để tái tạo `EnrollmentId`.
- Không trả `row_id` ra public API nếu nó không thuộc hợp đồng.

Chiến lược này hữu ích khi schema cũ đã có numeric primary key nhưng domain cần một identity ổn định khác. Đổi primary key kỹ thuật không nhất thiết làm đổi domain identity.

### 4.3. Không dùng thứ tự danh sách làm identity

Một số hệ thống cũ dùng số thứ tự trong file, vị trí trong mảng hoặc index trong bảng để nhận diện entity. Cách này không ổn định khi sort, delete, import hoặc pagination. Identity cần tồn tại độc lập với vị trí hiển thị.

### 4.4. Sinh ID ở đâu?

Các lựa chọn phổ biến:

- Use case gọi `EnrollmentIdSource` output port.
- Domain factory nhận ID đã được cấp và tạo entity.
- Domain tự sinh ID bằng generator thuần nếu thuật toán không phụ thuộc hạ tầng.
- Database sinh ID rồi adapter trả về, khi hệ thống đã thiết kế rõ việc reconstitution sau insert.

Với Clean Architecture, nếu use case cần kiểm soát ID trước khi ghi hoặc event/outbox cần cùng ID, inject `EnrollmentIdSource` là lựa chọn dễ test. Nếu dùng database sequence, không nên để domain import database client để gọi `nextval`.

## 5. Ánh xạ Value Object

Value Object biểu diễn một giá trị có ý nghĩa và được so sánh theo giá trị. Persistence mapping phải bảo toàn:

- Thành phần cấu tạo.
- Đơn vị và format.
- Invariant khi tạo.
- Quy tắc equality.
- Quy tắc serialize/deserialize.

Một Value Object có thể được lưu dưới dạng một cột hoặc nhiều cột. Cách lưu không quyết định bản chất domain.

### 5.1. Value Object đơn giản: CourseId

```ts
// domain/CourseId.ts
export class CourseId {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static from(raw: string): CourseId {
    const value = raw.trim();
    if (!/^[a-z0-9][a-z0-9-]{1,63}$/.test(value)) {
      throw new Error("INVALID_COURSE_ID");
    }
    return new CourseId(value);
  }

  equals(other: CourseId): boolean {
    return this.value === other.value;
  }
}
```

Mapping:

```ts
function courseIdToColumn(id: CourseId): string {
  return id.value;
}

function courseIdFromColumn(value: string): CourseId {
  return CourseId.from(value);
}
```

Adapter không chỉ ép kiểu. `courseIdFromColumn` kiểm tra dữ liệu DB có còn tuân thủ invariant của domain hay không. Nếu một row cũ có giá trị sai format, mapper nên phát lỗi dữ liệu có ngữ nghĩa và được ghi nhận, thay vì tạo một CourseId không hợp lệ.

### 5.2. Value Object nhiều thành phần: Money

```ts
// domain/Money.ts
export type CurrencyCode = "VND" | "USD";

export class Money {
  private constructor(
    readonly minorUnits: bigint,
    readonly currency: CurrencyCode
  ) {
    Object.freeze(this);
  }

  static of(
    minorUnits: bigint,
    currency: CurrencyCode
  ): Money {
    if (minorUnits < 0n) {
      throw new Error("NEGATIVE_MONEY_NOT_ALLOWED");
    }
    if (currency !== "VND" && currency !== "USD") {
      throw new Error("UNSUPPORTED_CURRENCY");
    }
    return new Money(minorUnits, currency);
  }

  equals(other: Money): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }
}
```

Money gồm **số tiền theo đơn vị nhỏ nhất** và **mã tiền tệ**. Không lưu mỗi số tiền mà bỏ currency; `10000 VND` và `10000 USD` không phải cùng một giá trị.

Một schema relational:

```sql
CREATE TABLE course_prices (
  course_id UUID PRIMARY KEY,
  amount_minor_units BIGINT NOT NULL CHECK (amount_minor_units >= 0),
  currency_code CHAR(3) NOT NULL
);
```

Mapper:

```ts
type MoneyRow = {
  amount_minor_units: string | bigint;
  currency_code: string;
};

function moneyFromRow(row: MoneyRow): Money {
  const amount = typeof row.amount_minor_units === "bigint"
    ? row.amount_minor_units
    : BigInt(row.amount_minor_units);

  if (row.currency_code !== "VND" &&
      row.currency_code !== "USD") {
    throw new Error("UNKNOWN_CURRENCY_IN_DATABASE");
  }

  return Money.of(amount, row.currency_code);
}
```

Nhiều PostgreSQL driver trả `BIGINT` dưới dạng string để tránh mất độ chính xác. Adapter cần parse bằng `BigInt`; ép thẳng sang JavaScript `number` có thể làm sai số khi vượt `Number.MAX_SAFE_INTEGER`.

Đơn vị `minorUnits` phải được định nghĩa theo currency. Ví dụ này dùng số nguyên theo đơn vị nhỏ nhất đã chọn; hệ thống nhiều currency cần bảng/quy tắc exponent rõ, không mặc định mọi currency có hai chữ số thập phân.

### 5.3. Embedded Value Object: Address

Một địa chỉ có thể gồm street, ward, city và country. Trong domain, nó là một giá trị có invariant chung; trong relational schema có thể lưu thành nhiều cột của cùng một aggregate:

```sql
CREATE TABLE learners (
  id UUID PRIMARY KEY,
  address_street VARCHAR(200),
  address_ward VARCHAR(100),
  address_city VARCHAR(100),
  address_country_code CHAR(2)
);
```

Domain:

```ts
export class Address {
  private constructor(
    readonly street: string,
    readonly ward: string,
    readonly city: string,
    readonly countryCode: string
  ) {
    Object.freeze(this);
  }

  static create(input: {
    street: string;
    ward: string;
    city: string;
    countryCode: string;
  }): Address {
    const street = input.street.trim();
    const city = input.city.trim();
    const countryCode = input.countryCode.toUpperCase();

    if (!street || !city || !/^[A-Z]{2}$/.test(countryCode)) {
      throw new Error("INVALID_ADDRESS");
    }

    return new Address(
      street,
      input.ward.trim(),
      city,
      countryCode
    );
  }
}
```

Mapper có thể đọc/ghi các cột `address_*` nhưng không tạo một entity `AddressRow` có identity riêng nếu address không có vòng đời độc lập.

### 5.4. Khi nào Value Object nên có bảng riêng?

Một giá trị có nhiều thành phần không tự động cần bảng riêng. Hãy hỏi:

- Nó có identity riêng không?
- Nó có được nhiều aggregate chia sẻ và cập nhật độc lập không?
- Nó có vòng đời riêng, lịch sử hoặc quyền truy cập riêng không?
- Có cần truy vấn độc lập thường xuyên không?

Nếu câu trả lời cho các câu hỏi đó là có, khái niệm có thể đã trở thành entity/aggregate hoặc một tài nguyên lưu trữ riêng. Nếu không, embedded columns hoặc JSON có thể phù hợp hơn.

### 5.5. JSON column và Value Object

Có thể lưu cấu trúc value vào JSON/JSONB khi:

- Cấu trúc ít cần join.
- Truy vấn theo từng thành phần không phải trọng tâm.
- Schema có version và validation rõ.
- Một aggregate sở hữu toàn bộ giá trị.

Nhược điểm:

- Khó áp dụng foreign key tới từng phần tử.
- Constraint SQL có thể phức tạp.
- Thay đổi schema cần migration/compatibility.
- Query/index theo field JSON phụ thuộc database.

Không chọn JSON chỉ vì mapper dễ viết; chọn theo nhu cầu truy vấn, constraint và vòng đời.

## 6. Ánh xạ quan hệ Entity và Aggregate Boundary

### 6.1. Domain relationship không bắt buộc là object graph đầy đủ

Trong domain, Enrollment có thể biết learner và course thông qua identity:

```ts
export class Enrollment {
  private constructor(
    readonly id: EnrollmentId,
    readonly learnerId: LearnerId,
    readonly courseId: CourseId,
    private currentStatus: EnrollmentStatus
  ) {}

  // hành vi nghiệp vụ...
}
```

Database lưu:

```sql
CREATE TABLE enrollments (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  learner_id UUID NOT NULL,
  course_id UUID NOT NULL,
  status VARCHAR(20) NOT NULL,
  FOREIGN KEY (tenant_id, learner_id)
    REFERENCES learners (tenant_id, id),
  FOREIGN KEY (tenant_id, course_id)
    REFERENCES courses (tenant_id, id)
);
```

Enrollment chỉ giữ `LearnerId` và `CourseId`; repository có thể tải Learner hoặc Course khi một use case cần. Không cần mỗi Enrollment đều giữ toàn bộ `Learner` và `Course` object graph.

Để hai foreign key composite trên hợp lệ trong PostgreSQL, bảng `learners` và `courses` cần có khóa hoặc unique constraint tương ứng trên cặp `(tenant_id, id)`. Nếu `id` đã là UUID toàn cục và được tham chiếu riêng, vẫn cần kiểm tra tenant consistency ở application hoặc bằng constraint phù hợp; foreign key chỉ trỏ tới `id` không tự bảo đảm hai bản ghi cùng tenant.

### 6.2. Aggregate boundary xác định transaction ownership

Trong DDD, aggregate là ranh giới nhất quán của domain model. Thông thường, một aggregate được tải/lưu như một đơn vị; aggregate khác được tham chiếu bằng identity. Quy tắc này giúp tránh một object graph quá lớn và transaction khó kiểm soát.

Ví dụ:

- `Course` aggregate sở hữu capacity và trạng thái mở đăng ký.
- `Enrollment` aggregate sở hữu trạng thái đăng ký của một học viên.
- Enrollment tham chiếu `CourseId` và `LearnerId`.
- Use case phối hợp thao tác trên các aggregate qua repository/unit of work phù hợp.

Không có quy tắc rằng mọi hệ thống phải chia aggregate đúng như ví dụ. Ranh giới phụ thuộc invariant nào cần được bảo vệ nguyên tử. Nếu invariant “số enrollment ACTIVE không vượt capacity” phụ thuộc Course và Enrollment, thiết kế transaction/locking phải bảo vệ phạm vi đó.

### 6.3. One-to-many và many-to-many

| Quan hệ domain | Mapping relational thường gặp | Lưu ý |
| --- | --- | --- |
| One-to-one | FK unique hoặc shared primary key | Cần xác định entity nào sở hữu quan hệ |
| One-to-many | FK ở bảng phía many | Parent không cần tải toàn bộ children trong mọi use case |
| Many-to-many | Join table | Nếu quan hệ có thuộc tính/lifecycle, cân nhắc entity riêng |
| Aggregate reference | Lưu ID/foreign key | Không bắt buộc lưu toàn object graph |
| Owned value collection | Child rows hoặc JSON | Không có identity độc lập nếu chỉ thuộc parent |

Ví dụ Enrollment – Course là nhiều Enrollment thuộc một Course. Nếu join table có thuộc tính như `joined_at`, `status`, `cancelled_at`, đó không còn là một join table thuần; nó biểu diễn entity Enrollment với lifecycle riêng.

### 6.4. Không cascade mọi thứ theo mặc định

Cascade insert/update/delete tiện lợi nhưng có thể gây side effect lớn:

- Xóa Course kéo theo lịch sử Enrollment cần audit.
- Lưu Enrollment vô tình ghi thay đổi Learner đã được gắn vào object graph.
- ORM cascade merge ghi đè state mới hơn từ request khác.

Chỉ cấu hình cascade theo ownership và lifecycle đã xác định. Với dữ liệu lịch sử, thường cần restrict, soft delete hoặc workflow xóa riêng thay vì cascade delete mù quáng.

## 7. Ánh xạ trạng thái vòng đời

### 7.1. Domain state và persistence representation

Một entity thường có trạng thái và các chuyển đổi hợp lệ. Database lưu trạng thái hiện tại, nhưng **không nên là nơi duy nhất định nghĩa ý nghĩa chuyển trạng thái**.

Ví dụ Enrollment:

- `ACTIVE`: đang có hiệu lực.
- `CANCELLED`: đã hủy.
- `COMPLETED`: học viên hoàn thành khóa.

Domain:

```ts
export type EnrollmentStatus =
  | "ACTIVE"
  | "CANCELLED"
  | "COMPLETED";

export class Enrollment {
  private constructor(
    readonly id: EnrollmentId,
    readonly learnerId: LearnerId,
    readonly courseId: CourseId,
    private currentStatus: EnrollmentStatus
  ) {}

  static reconstitute(input: {
    id: EnrollmentId;
    learnerId: LearnerId;
    courseId: CourseId;
    status: EnrollmentStatus;
  }): Enrollment {
    return new Enrollment(
      input.id,
      input.learnerId,
      input.courseId,
      input.status
    );
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  cancel(): void {
    if (this.currentStatus !== "ACTIVE") {
      throw new Error("ENROLLMENT_NOT_ACTIVE");
    }
    this.currentStatus = "CANCELLED";
  }

  complete(): void {
    if (this.currentStatus !== "ACTIVE") {
      throw new Error("ONLY_ACTIVE_ENROLLMENT_CAN_COMPLETE");
    }
    this.currentStatus = "COMPLETED";
  }
}
```

Các method `cancel()` và `complete()` bảo vệ transition. Không để controller hoặc ORM setter gán trực tiếp `status = "CANCELLED"` bỏ qua invariant.

### 7.2. State transition diagram

```
stateDiagram-v2
    [*] --> ACTIVE: create
    ACTIVE --> CANCELLED: cancel
    ACTIVE --> COMPLETED: complete
    CANCELLED --> [*]
    COMPLETED --> [*]
```

Đây là mô hình lifecycle minh họa. Sản phẩm thật có thể cho phép hoàn tác hủy, gia hạn hoặc chuyển sang `EXPIRED`; phải mô tả transition và điều kiện rõ trước khi thay enum.

### 7.3. Database constraint là lớp bảo vệ bổ sung

```sql
CREATE TABLE enrollments (
  id UUID PRIMARY KEY,
  status VARCHAR(20) NOT NULL
    CHECK (status IN ('ACTIVE', 'CANCELLED', 'COMPLETED'))
);
```

Constraint ngăn dữ liệu ngoài tập cho phép, nhưng không thay thế toàn bộ domain policy. `CHECK` trên một cột không biết actor có quyền hủy, thời điểm khóa bắt đầu hay liệu enrollment có đủ điều kiện hoàn thành.

Có thể dùng database trigger khi cần bảo vệ invariant dữ liệu ở nhiều writer, nhưng cần cân nhắc khả năng quan sát, test và coupling với DB. Business workflow phức tạp vẫn nên được điều phối bởi use case/domain.

### 7.4. Enum evolution và giá trị không biết

Khi domain thêm trạng thái `SUSPENDED`, database cũ hoặc consumer cũ có thể gặp giá trị chưa biết. Mapper không nên âm thầm ép:

```ts
const status = row.status as EnrollmentStatus; // Không an toàn
```

Thay vào đó, kiểm tra runtime:

```ts
function statusFromRow(value: string): EnrollmentStatus {
  switch (value) {
    case "ACTIVE":
    case "CANCELLED":
    case "COMPLETED":
      return value;
    default:
      throw new Error("UNKNOWN_ENROLLMENT_STATUS");
  }
}
```

Lỗi dữ liệu cần được ghi nhận và xử lý theo chiến lược tương thích. Nếu hệ thống triển khai rolling deployment, cần thứ tự migration/consumer để code cũ không đọc enum mới trước khi sẵn sàng.

## 8. Reconstitution: khôi phục entity từ dữ liệu lưu trữ

Tạo entity mới và khôi phục entity đã tồn tại là hai thao tác khác nhau.

- `create()` thường áp dụng điều kiện tạo mới.
- `reconstitute()` khôi phục trạng thái đã được lưu hợp lệ.
- `restore()` trong một số domain có thể là hành vi nghiệp vụ khôi phục từ trạng thái soft-deleted; không nên nhầm với việc mapper đọc row.

### 8.1. Vì sao không gọi factory tạo mới khi đọc row?

Một entity đã tồn tại có thể có trạng thái `CANCELLED` hoặc `COMPLETED`. Factory `createActive()` chỉ cho phép tạo mới ở `ACTIVE`. Nếu repository gọi factory đó khi load mọi row, dữ liệu cũ không thể được khôi phục đúng.

Ví dụ:

```ts
export class Enrollment {
  private constructor(
    readonly id: EnrollmentId,
    readonly learnerId: LearnerId,
    readonly courseId: CourseId,
    private statusValue: EnrollmentStatus
  ) {}

  static create(
    id: EnrollmentId,
    learnerId: LearnerId,
    courseId: CourseId
  ): Enrollment {
    return new Enrollment(id, learnerId, courseId, "ACTIVE");
  }

  static reconstitute(input: {
    id: EnrollmentId;
    learnerId: LearnerId;
    courseId: CourseId;
    status: EnrollmentStatus;
  }): Enrollment {
    return new Enrollment(
      input.id,
      input.learnerId,
      input.courseId,
      input.status
    );
  }
}
```

`reconstitute()` nên là một API có kiểm soát, không phải constructor public cho mọi caller. Có thể đặt nó trong domain factory hoặc một persistence mapping module được giới hạn truy cập tùy ngôn ngữ/cấu trúc project.

### 8.2. Không bỏ qua invariant khi reconstitute

Reconstitution không có nghĩa “tin tất cả row”. Mapper cần kiểm tra:

- ID có đúng format?
- Foreign key có hợp lệ và đúng tenant?
- Status có nằm trong tập domain hiểu?
- Timestamp có đúng unit/timezone?
- Money/currency có hợp lệ?
- Version có giá trị hợp lệ?
- Required fields có bị null do dữ liệu cũ hoặc lỗi migration?

Nếu dữ liệu DB vi phạm invariant, nên phát hiện tại persistence/domain boundary, ghi nhận row/entity reference và nguyên nhân có kiểm soát. Không tạo object nửa hợp lệ rồi để lỗi xuất hiện ở một use case khác.

### 8.3. Mapping một persistence row sang domain entity

```ts
type EnrollmentRow = {
  id: string;
  tenant_id: string;
  learner_id: string;
  course_id: string;
  status: string;
  created_at: Date;
  version: number;
};

function toDomain(row: EnrollmentRow): Enrollment {
  return Enrollment.reconstitute({
    id: EnrollmentId.from(row.id),
    learnerId: LearnerId.from(row.learner_id),
    courseId: CourseId.from(row.course_id),
    status: statusFromRow(row.status)
  });
}
```

Ví dụ bỏ qua một số field để tập trung vào identity, relationship và lifecycle. Trong thực tế, nếu domain cần `createdAt`, `cancelledAt`, `completedAt` hoặc version để bảo vệ hành vi, mapper phải chuyển đầy đủ những dữ kiện đó.

### 8.4. Mapping domain entity sang row

```ts
type EnrollmentWriteRow = {
  id: string;
  tenant_id: string;
  learner_id: string;
  course_id: string;
  status: EnrollmentStatus;
};

function toRow(entity: Enrollment): EnrollmentWriteRow {
  return {
    id: entity.id.value,
    tenant_id: entity.tenantId.value,
    learner_id: entity.learnerId.value,
    course_id: entity.courseId.value,
    status: entity.status
  };
}
```

Không nhất thiết domain entity phải có getter `tenantId` trong mọi thiết kế. Nếu tenant là scope của repository/use case, adapter có thể nhận tenant riêng từ transaction context. Ví dụ trên chỉ minh họa phép chuyển đổi. Hãy chọn một nơi sở hữu tenant rõ ràng và tránh lưu cùng thông tin theo nhiều nguồn có thể mâu thuẫn.

## 9. Mapping quan hệ bằng ID và repository

### 9.1. Repository tải aggregate theo ranh giới

Một repository cho `Enrollment` có thể có contract:

```ts
// application/ports/EnrollmentRepository.ts
export interface EnrollmentRepository {
  findById(
    tenantId: TenantId,
    id: EnrollmentId
  ): Promise<Enrollment | null>;

  save(enrollment: Enrollment): Promise<void>;
}
```

Use case cần hành vi hủy có thể tải aggregate, gọi `cancel()` và lưu:

```ts
const enrollment = await repository.findById(
  actor.tenantId,
  command.enrollmentId
);

if (!enrollment) return { kind: "not_found" };

enrollment.cancel();
await repository.save(enrollment);
```

Repository adapter quyết định query row, map sang entity, theo dõi version và update. Application không cần biết ORM Unit of Work hoặc câu SQL.

### 9.2. Khi nào dùng reference ID thay vì object?

Nếu `Enrollment` chỉ cần biết `courseId` để bảo đảm nó thuộc khóa nào, giữ ID là đủ. Nếu một use case cần `course.title` để trình bày, có thể dùng query projection join course mà không buộc domain aggregate Enrollment giữ object Course.

Tránh mô hình:

```
Enrollment
  -> Learner
      -> Enrollments[]
          -> Course
              -> Enrollments[]
```

Object graph vòng tròn làm lazy-loading, serialization và transaction khó kiểm soát. Tham chiếu bằng identity giúp ranh giới aggregate rõ hơn.

### 9.3. Foreign key và domain identity

Foreign key bảo vệ tính toàn vẹn tham chiếu ở DB. Nó không tự bảo đảm:

- Actor có quyền truy cập row.
- Quan hệ có đúng ý nghĩa nghiệp vụ.
- Hai row thuộc cùng tenant.
- Trạng thái vòng đời hợp lệ.
- Một thao tác cập nhật đã tuân theo transition hợp lệ.

Dùng foreign key, unique constraint và check constraint như **lớp bảo vệ dữ liệu** bổ sung cho domain policy.

## 10. ORM mapping: giữ framework ở ngoài

ORM có thể giúp ánh xạ, nhưng không nên quyết định cấu trúc domain chỉ vì decorator thuận tiện.

### 10.1. Active Record và Data Mapper

| Mô hình | Đặc điểm | Đánh đổi với Clean Architecture |
| --- | --- | --- |
| **Active Record** | Object chứa cả dữ liệu và phương thức save/query | Dễ bắt đầu, nhưng domain thường phụ thuộc persistence |
| **Data Mapper** | Object miền độc lập; mapper/repository chuyển đổi sang DB | Giữ domain thuần, cần viết mapping rõ |
| **ORM entity riêng** | Framework model đại diện row/relationship | Phù hợp ở adapter; không nhất thiết là domain entity |
| **Domain entity thuần** | Có identity và behavior, không biết ORM | Dễ test; adapter phải reconstitute/persist |

Với Clean Architecture, Data Mapper thường giúp giữ dependency direction rõ. Tuy nhiên, một hệ thống có thể dùng ORM bên ngoài và vẫn bảo vệ domain nếu model ORM không lọt vào inner layer.

### 10.2. Ví dụ Prisma model không phải domain model

Schema persistence có thể là:

```prisma
model EnrollmentRow {
  id        String @id @db.Uuid
  tenantId  String @map("tenant_id") @db.Uuid
  learnerId String @map("learner_id") @db.Uuid
  courseId  String @map("course_id") @db.Uuid
  status    String @db.VarChar(20)
  version   Int    @default(0)

  @@map("enrollments")
}
```

Domain model có thể là class `Enrollment` không có `@map`, `@db.Uuid`, `PrismaClient` hay decorator. Persistence adapter chuyển:

- Prisma row → `Enrollment.reconstitute(...)`.
- `Enrollment` → Prisma update/create input.

Nếu dùng generated Prisma types trong file mapper/adapter, điều đó hợp lý. Import chúng từ domain/application sẽ kéo framework vào phía trong.

### 10.3. Không để lazy-loading trở thành hidden I/O

Một getter như `enrollment.course` có thể âm thầm phát SQL nếu ORM lazy-load. Điều này làm use case khó biết lúc nào I/O xảy ra, khiến unit test không còn thuần và transaction có thể hết hạn trước khi getter được gọi.

Nên tải dữ liệu rõ qua repository/query port hoặc projection. Domain behavior không nên kích hoạt network/SQL ẩn.

### 10.4. Mapping có thể nằm trong adapter hoặc module riêng

Mapper có thể là function thuần trong `adapters/persistence/mappers`. Không nhất thiết phải tạo một service, factory, interface và DI registration cho mỗi kiểu row. Tách riêng khi mapping phức tạp, được tái sử dụng, có version hoặc cần test độc lập.

## 11. Trạng thái vòng đời, soft delete và lịch sử

### 11.1. Soft delete không tự động là domain status

Một cột `deleted_at` có thể là chi tiết kỹ thuật hoặc phản ánh một chính sách nghiệp vụ. Hãy phân biệt:

- **Soft delete kỹ thuật:** row được ẩn khỏi query thông thường nhưng vẫn giữ để phục hồi/retention.
- **Business cancellation:** Enrollment được hủy theo quy tắc domain, có actor/thời điểm/lý do.
- **Archival:** dữ liệu chuyển sang kho lưu trữ theo chính sách vận hành.
- **Retention/erasure:** dữ liệu được xóa hoặc ẩn danh theo quy định.

Không ánh xạ mọi trường hợp thành `status = DELETED` nếu chúng có hậu quả nghiệp vụ khác nhau.

### 11.2. Lưu lifecycle timestamp nhất quán

Một schema có thể lưu:

```sql
CREATE TABLE enrollments (
  id UUID PRIMARY KEY,
  status VARCHAR(20) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  cancelled_at TIMESTAMPTZ NULL,
  completed_at TIMESTAMPTZ NULL,
  cancelled_by_actor_id UUID NULL
);
```

Invariant ví dụ:

- `ACTIVE` thì `cancelled_at` và `completed_at` phải null.
- `CANCELLED` thì `cancelled_at` có giá trị.
- `COMPLETED` thì `completed_at` có giá trị.
- Không đồng thời có cả `cancelled_at` và `completed_at`.

Có thể kiểm tra một phần bằng DB constraints và bảo vệ đầy đủ trong domain. Nếu hệ thống cần lịch sử mọi transition, một bảng `enrollment_status_history` hoặc domain event có thể phù hợp hơn việc chỉ ghi đè status hiện tại.

### 11.3. Lịch sử transition không giống snapshot hiện tại

Snapshot:

```text
id = enr-100
status = CANCELLED
```

History:

```text
ACTIVE    at 2026-12-01T09:00Z
CANCELLED at 2026-12-04T14:15Z by staff-17
```

Nếu chỉ lưu trạng thái cuối, không thể trả lời ai đã hủy và khi nào nếu không có audit khác. Nếu cần lịch sử, hãy xác định nó là một phần của yêu cầu nghiệp vụ/kiểm toán, không suy ra rằng mọi entity đều phải event-source.

## 12. Optimistic concurrency và version mapping

Hai request có thể cùng tải một Enrollment version 4. Request A hủy; request B hoàn thành. Nếu cả hai ghi mà không kiểm soát, một thay đổi có thể ghi đè thay đổi còn lại.

### 12.1. Lưu version

```sql
ALTER TABLE enrollments
ADD COLUMN version INTEGER NOT NULL DEFAULT 0;
```

Domain/application có thể mang version như metadata cần cho repository, hoặc adapter giữ nó trong persistence record tùy contract. Khi save, adapter thực hiện compare-and-swap:

```sql
UPDATE enrollments
SET status = $1,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $4;
```

Nếu `rowCount = 0`, version đã thay đổi hoặc row không còn thuộc scope. Adapter cần phân biệt conflict với not-found/forbidden theo hợp đồng an toàn. Không tự ghi đè bằng một update mới mà không tải lại và đánh giá nghiệp vụ.

### 12.2. Optimistic lock không thay thế invariant nhiều row

Version trên một Enrollment bảo vệ thay đổi đồng thời của chính Enrollment. Nó không tự bảo vệ invariant “không vượt capacity của Course” khi nhiều Enrollment được tạo. Quy tắc đó cần khóa/atomic update/constraint ở phạm vi Course hoặc cơ chế reservation tương ứng.

### 12.3. Đưa concurrency conflict qua port

Application có thể nhận một lỗi chuẩn hóa:

```ts
export class ConcurrentModification extends Error {
  constructor() {
    super("CONCURRENT_MODIFICATION");
  }
}
```

Use case quyết định retry, yêu cầu người dùng thử lại hoặc trả outcome conflict theo nghiệp vụ. Không để use case phụ thuộc exception class của ORM.

## 13. Mapping khi schema thay đổi: migration và compatibility

### 13.1. Thêm cột mới

Nếu thêm `completed_at`, thứ tự an toàn thường là:

1. Migration thêm cột nullable/default tương thích.
2. Adapter đọc được cả row cũ và mới.
3. Deploy code bắt đầu ghi cột mới.
4. Backfill dữ liệu nếu cần.
5. Thêm constraint sau khi dữ liệu đã hợp lệ.
6. Bỏ đường đọc cũ trong một release riêng khi không còn consumer.

Đây là ví dụ **expand-and-contract**. Thứ tự thật tùy deployment và rollback strategy.

### 13.2. Đổi tên cột

Không nên đổi tên cột và deploy code chỉ đọc tên mới trong một bước nếu có nhiều phiên bản ứng dụng cùng chạy. Có thể:

- Thêm cột mới.
- Dual-write hoặc trigger đồng bộ tạm thời.
- Backfill.
- Cho adapter đọc theo chiến lược chuyển tiếp.
- Chuyển writer/readers.
- Xóa cột cũ sau khi không còn sử dụng.

Mapper giữ domain contract ổn định trong khi schema đổi.

### 13.3. Thay đổi biểu diễn enum

Nếu domain đổi `CANCELLED` thành `WITHDRAWN`, database và API/event có thể còn dùng tên cũ trong một thời gian. Adapter có thể map hai giá trị persistence về cùng domain status nếu ngữ nghĩa thực sự tương đương.

Không map hai trạng thái chỉ vì tên gần giống. Nếu `WITHDRAWN` có chính sách hoàn tiền khác `CANCELLED`, chúng có thể là hai khái niệm domain khác nhau.

### 13.4. Version hóa JSON/value snapshot

Nếu lưu `address_json` hoặc `pricing_snapshot`, cân nhắc trường schema version:

```json
{
  "schemaVersion": 2,
  "street": "12 Example Road",
  "city": "Ho Chi Minh City",
  "countryCode": "VN"
}
```

Adapter có thể hỗ trợ version 1 và 2, migrate lúc đọc hoặc chạy backfill. Cần tránh để domain nhận raw JSON và tự đoán cấu trúc persistence.

## 14. Repository, Unit of Work và mapping trong transaction

### 14.1. Repository là collection-like contract, không phải database wrapper công khai

Một port:

```ts
export interface EnrollmentRepository {
  findById(
    tenantId: TenantId,
    id: EnrollmentId
  ): Promise<Enrollment | null>;

  save(enrollment: Enrollment): Promise<void>;
}
```

nên phản ánh nhu cầu domain/application. Tránh đưa `findMany(options: Prisma.EnrollmentFindManyArgs)` vào port; đó là API ORM chứ không phải hợp đồng của use case.

### 14.2. Unit of Work gom thay đổi thuộc một transaction

Một use case có thể cần ghi Enrollment và một audit/outbox record trong cùng transaction:

```ts
export interface EnrollmentUnitOfWork {
  execute<T>(
    operation: (repositories: EnrollmentRepositories) => Promise<T>
  ): Promise<T>;
}
```

Adapter hiện thực transaction, repository dùng chung transaction context và chỉ trả kết quả sau commit. Domain không nhận connection handle.

Không cần Unit of Work abstraction nếu ORM/repository đã có transaction contract đơn giản phù hợp. Chỉ tạo khi nó diễn đạt một boundary nhất quán thực sự.

### 14.3. Mapping phải hoàn tất trong vòng đời transaction

Nếu adapter trả một lazy ORM object ra ngoài transaction, truy cập relationship sau commit có thể lỗi hoặc tạo query không kiểm soát. Nên map thành domain object/read DTO trong lúc dữ liệu còn được tải và session còn hợp lệ.

## 15. Một ví dụ đầy đủ: PostgreSQL row ↔ Enrollment domain entity

### 15.1. Domain types rút gọn

```ts
export class LearnerId {
  private constructor(readonly value: string) {}
  static from(value: string): LearnerId {
    const v = value.trim();
    if (!v) throw new Error("INVALID_LEARNER_ID");
    return new LearnerId(v);
  }
}

export class Enrollment {
  private constructor(
    readonly id: EnrollmentId,
    readonly learnerId: LearnerId,
    readonly courseId: CourseId,
    private state: EnrollmentStatus,
    readonly version: number
  ) {}

  static reconstitute(input: {
    id: EnrollmentId;
    learnerId: LearnerId;
    courseId: CourseId;
    status: EnrollmentStatus;
    version: number;
  }): Enrollment {
    if (!Number.isSafeInteger(input.version) || input.version < 0) {
      throw new Error("INVALID_ENROLLMENT_VERSION");
    }
    return new Enrollment(
      input.id,
      input.learnerId,
      input.courseId,
      input.status,
      input.version
    );
  }

  get status(): EnrollmentStatus {
    return this.state;
  }

  cancel(): void {
    if (this.state !== "ACTIVE") {
      throw new Error("ENROLLMENT_NOT_ACTIVE");
    }
    this.state = "CANCELLED";
  }
}
```

Đoạn code là domain model thuần; không import Prisma, SQL, decorators hay framework.

### 15.2. Persistence row và mapper

Trong ví dụ đầy đủ này, database dùng khóa kỹ thuật `row_id` và domain identity `enrollment_ref` riêng:

```sql
CREATE TABLE enrollments (
  row_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  enrollment_ref VARCHAR(100) NOT NULL UNIQUE,
  tenant_id UUID NOT NULL,
  learner_id UUID NOT NULL,
  course_id UUID NOT NULL,
  status VARCHAR(20) NOT NULL,
  version INTEGER NOT NULL DEFAULT 0
);
```

Các foreign key tới learner/course có thể được bổ sung theo schema và tenant model thực tế. Nếu cần ngăn tham chiếu chéo tenant ngay trong database, hãy khai báo composite foreign key tới các cặp `(tenant_id, id)` đã có unique constraint.

```ts
type EnrollmentDbRow = {
  enrollment_ref: string;
  tenant_id: string;
  learner_id: string;
  course_id: string;
  status: string;
  version: number;
};

type EnrollmentDbWrite = {
  enrollment_ref: string;
  tenant_id: string;
  learner_id: string;
  course_id: string;
  status: EnrollmentStatus;
  version: number;
};

function mapStatus(value: string): EnrollmentStatus {
  switch (value) {
    case "ACTIVE":
    case "CANCELLED":
    case "COMPLETED":
      return value;
    default:
      throw new Error("UNKNOWN_ENROLLMENT_STATUS");
  }
}

function toEnrollment(row: EnrollmentDbRow): Enrollment {
  return Enrollment.reconstitute({
    id: EnrollmentId.from(row.enrollment_ref),
    learnerId: LearnerId.from(row.learner_id),
    courseId: CourseId.from(row.course_id),
    status: mapStatus(row.status),
    version: row.version
  });
}

function toDbWrite(
  tenantId: string,
  entity: Enrollment
): EnrollmentDbWrite {
  return {
    enrollment_ref: entity.id.value,
    tenant_id: tenantId,
    learner_id: entity.learnerId.value,
    course_id: entity.courseId.value,
    status: entity.status,
    version: entity.version
  };
}
```

Mapper chuyển các kiểu hai phía và kiểm tra invariant. `tenant_id` được truyền riêng từ repository scope trong ví dụ; nếu domain entity sở hữu tenant, có thể map từ entity. Chọn một nguồn có thẩm quyền để tránh mâu thuẫn giữa `tenantId` trong context và entity.

### 15.3. Repository adapter

```ts
export class PostgresEnrollmentRepository
  implements EnrollmentRepository {
  constructor(private readonly tx: SqlTransaction) {}

  async findById(
    tenantId: TenantId,
    id: EnrollmentId
  ): Promise<Enrollment | null> {
    const row = await this.tx.oneOrNone<EnrollmentDbRow>(
      "SELECT enrollment_ref, tenant_id, learner_id, course_id, " +
      "status, version FROM enrollments " +
      "WHERE tenant_id = $1 AND enrollment_ref = $2",
      [tenantId.value, id.value]
    );

    return row ? toEnrollment(row) : null;
  }

  async save(
    tenantId: TenantId,
    entity: Enrollment
  ): Promise<void> {
    const data = toDbWrite(tenantId.value, entity);

    const result = await this.tx.execute(
      "UPDATE enrollments SET status = $1, version = version + 1 " +
      "WHERE tenant_id = $2 AND enrollment_ref = $3 AND version = $4",
      [data.status, data.tenant_id, data.enrollment_ref, data.version]
    );

    if (result.rowCount !== 1) {
      throw new ConcurrentModification();
    }
  }
}
```

Đây là **pseudocode adapter**. Driver thật có thể trả kiểu kết quả khác; repository phải xử lý not-found, unique violation, deadlock, cancellation và transaction theo contract. Ví dụ update minh họa compare-and-swap; cần xác định version hiện tại được tăng ở domain hay adapter để không tăng hai lần. Trong snippet, entity giữ version đã tải và adapter tăng cột trong DB; nếu domain cần version mới ngay trong cùng use case, contract phải trả version mới hoặc cập nhật metadata phù hợp.

### 15.4. Cách đọc một thay đổi qua các tầng

- Use case yêu cầu `findById(tenantId, enrollmentId)`.
- PostgreSQL adapter query theo tenant + domain ID.
- Mapper kiểm tra ID/status/version và tạo `Enrollment`.
- Use case gọi `enrollment.cancel()`.
- Repository adapter map state mới và update theo version.
- Transaction commit.
- Presenter trả result trung lập.

Không có bước nào yêu cầu domain biết câu SQL hoặc use case biết ORM entity.

## 16. Kiểm thử persistence mapping

Kiểm thử cần xác minh **ý nghĩa được bảo toàn qua chuyển đổi**, không chỉ xác minh mapper có trả object.

### 16.1. Round-trip test cho Value Object

```ts
const original = Money.of(1200000n, "VND");
const row = moneyToColumns(original);
const restored = moneyFromColumns(row);

assert(restored.equals(original));
```

Các trường hợp nên test:

- Giá trị hợp lệ và currency hợp lệ.
- Giá trị âm hoặc vượt phạm vi được từ chối.
- Currency không được hỗ trợ.
- `BIGINT` trả string được parse đúng.
- Giá trị lớn không mất độ chính xác.
- Null ở cột bắt buộc bị phát hiện.

### 16.2. Round-trip test cho Entity

Một entity sau khi lưu và tải lại cần giữ:

- Identity.
- Các Value Object.
- Relationship IDs.
- Lifecycle status.
- Timestamp/version cần thiết.
- Các invariant của aggregate.

Round-trip không có nghĩa object reference phải giống nhau (`===`). Repository tải lại có thể tạo instance mới; điều cần giữ là **domain equality/identity và hành vi quan sát được**.

### 16.3. Mapping test cho trạng thái

| Persistence value | Kết quả domain mong muốn |
| --- | --- |
| `ACTIVE` | Enrollment ACTIVE |
| `CANCELLED` | Enrollment CANCELLED |
| `COMPLETED` | Enrollment COMPLETED |
| `SUSPENDED` chưa hỗ trợ | Lỗi dữ liệu/compatibility rõ ràng |
| `null` ở cột NOT NULL | Lỗi persistence data |

Không tự map giá trị lạ thành `ACTIVE`, vì như vậy có thể cấp lại quyền lợi đã bị đình chỉ hoặc hủy.

### 16.4. Repository contract tests

Một bộ contract test có thể chạy trên adapter PostgreSQL và fake phù hợp:

- `findById` không trả entity thuộc tenant khác.
- Save giữ identity và relationship đúng.
- Duplicate identity vi phạm unique constraint.
- Foreign key không cho trỏ tới learner/course không tồn tại.
- Version cũ không ghi đè version mới.
- Transaction rollback không để lại trạng thái một phần.
- Row không hợp lệ được phát hiện khi reconstitute.
- Query chỉ tải quan hệ cần thiết.

Fake kiểm tra use case; integration test với database thật kiểm tra SQL, constraint, isolation và mapping driver. Fake không chứng minh database constraint hoạt động.

### 16.5. Architecture tests

Quy tắc import:

```
domain/**          không import ORM, SQL driver, migration tool
application/**     chỉ import domain và ports/contracts của mình
adapters/persistence/** import application ports, domain types,
                        ORM/driver và mapper
bootstrap/**       khởi tạo concrete adapter và inject
```

Kiểm tra cả `import type`, generated ORM type, barrel exports và dependency vòng. Compile thành công không tự chứng minh Dependency Rule.

## 17. Các lỗi mapping thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng DB row làm domain entity | Domain phụ thuộc schema và ORM | Mapper/reconstitution ở persistence adapter |
| Dùng natural key có thể thay đổi làm identity | Tham chiếu và audit bị vỡ khi đổi mã | Stable domain ID + unique business key |
| Bỏ currency khi lưu Money | Giá trị bị hiểu sai đơn vị | Lưu amount và currency |
| Ép `BIGINT` sang `number` | Mất độ chính xác | Giữ `bigint`/string và validate |
| ORM lazy-load ngoài transaction | Hidden I/O, lỗi session | Tải rõ và map trong adapter |
| Lưu cả object graph | Cascade ghi/xóa ngoài ý muốn | Aggregate boundary, tham chiếu bằng ID |
| Dùng `as EnrollmentStatus` | Row lạ lọt vào domain | Runtime enum mapping |
| Gọi factory tạo mới khi load row | Không phục hồi trạng thái cũ | Factory `reconstitute()` có kiểm soát |
| Cho phép setter status công khai | Bỏ qua lifecycle invariant | Domain transition method |
| Coi soft delete là cancellation | Mất ý nghĩa nghiệp vụ và audit | Phân biệt technical deletion với business lifecycle |
| Chỉ dùng optimistic version cho quota nhiều row | Không bảo vệ invariant cấp aggregate khác | Lock/atomic constraint theo phạm vi invariant |
| Mapper bỏ qua tenant | Cross-tenant relationship hoặc data leak | Scope tenant trong port, query và constraints |
| Migration đổi schema phá code cũ | Deployment không tương thích | Expand-and-contract, versioned mapping |
| Mapper im lặng default field sai | Che dữ liệu hỏng | Fail rõ, log có kiểm soát và repair |
| Tạo mapper/interface cho mọi field | Overengineering | Chỉ tách khi có contract/complexity thực |

## 18. Quy trình thiết kế persistence mapping

1. **Xác định domain identity:** entity nào có vòng đời riêng, ID ổn định nào đại diện nó.
2. **Xác định Value Objects:** giá trị nào có invariant/equality, thành phần nào phải lưu cùng nhau.
3. **Xác định aggregate boundary:** invariant nào phải được bảo vệ trong một transaction.
4. **Xác định relationship:** tham chiếu bằng ID, foreign key, join table hay owned collection.
5. **Định nghĩa lifecycle:** state, transition, timestamp, soft delete và lịch sử cần giữ.
6. **Thiết kế schema và constraint:** primary/foreign/unique/check keys, tenant scope, version.
7. **Viết mapper/reconstitution:** validate kiểu, format, enum, null, đơn vị và dữ liệu cũ.
8. **Hiện thực repository/Unit of Work:** query theo scope, commit/rollback, concurrency.
9. **Kiểm thử round-trip và integration:** dữ liệu hợp lệ, dữ liệu lỗi, tenant, duplicate, race và migration.
10. **Kiểm tra Dependency Rule:** domain/application không import persistence implementation.

Không bắt đầu bằng cách kéo ORM model vào domain rồi mới cố gắng tách. Hãy bắt đầu từ **ý nghĩa domain và contract use case**, sau đó chọn cách lưu phù hợp.

## 19. Bài tập thực hành

### Bài 1 — Domain identity và database key

Một hệ thống dùng `student_code` làm primary key. Khi học viên chuyển trường, mã đổi và mọi enrollment tham chiếu phải cập nhật. Hãy đề xuất schema mới có stable identity, unique business key theo tenant và kế hoạch migration không làm mất lịch sử.

### Bài 2 — Mapping Money

Thiết kế Value Object `Money` có amount và currency. Chọn cách lưu relational hoặc JSON, nêu kiểu cột, precision, quy tắc rounding và test round-trip. Giải thích vì sao chỉ lưu `price = 10000` là thiếu thông tin.

### Bài 3 — Aggregate relationship

Một Course có hàng chục nghìn Enrollment. Hãy quyết định có nên tải tất cả Enrollment trong Course aggregate hay không. Xác định invariant sức chứa, repository boundary và chiến lược transaction phù hợp.

### Bài 4 — Lifecycle mapping

Enrollment có trạng thái ACTIVE, CANCELLED, COMPLETED. Viết transition hợp lệ, schema cột status/timestamp và constraint phù hợp. Nêu cách xử lý row có `status = SUSPENDED` khi code hiện tại chưa hiểu trạng thái đó.

### Bài 5 — Reconstitution và dữ liệu cũ

Một row cũ thiếu `cancelled_at` dù status là CANCELLED. Mapper nên default ngày hiện tại, trả null, hay báo lỗi? Nêu dữ kiện cần hỏi và cách backfill/migration an toàn.

### Bài 6 — Optimistic concurrency

Hai request cùng tải Enrollment version 4. Một request cancel, request còn lại complete. Viết update compare-and-swap và mô tả kết quả khi chỉ một request update được. Phân biệt conflict trên một Enrollment với quota của cả Course.

### Bài 7 — Tenant-aware foreign key

Một enrollment vô tình tham chiếu learner thuộc tenant A và course thuộc tenant B. Thiết kế composite foreign key hoặc constraint để ngăn lỗi. Nêu thêm kiểm tra authorization ở application.

### Bài 8 — Tách ORM khỏi domain

Một class Enrollment đang kế thừa `BaseEntity`, dùng decorator `@Column` và lazy relation. Hãy tách domain entity, persistence model và mapper. Vẽ đồ thị import trước/sau theo Dependency Rule.

### Câu hỏi tự kiểm tra

1. **Domain identity có luôn phải là database primary key không?** Không; có thể dùng một stable domain ID riêng.
2. **Value Object nhiều field có nhất thiết thành bảng riêng?** Không; embedded columns hoặc JSON có thể phù hợp nếu vòng đời và truy vấn cho phép.
3. **Foreign key có bảo đảm authorization?** Không; nó bảo đảm tham chiếu dữ liệu, không quyết định actor có quyền.
4. **Repository có nên trả ORM entity?** Không nên cho inner layer; trả domain entity thuần hoặc read DTO theo nhu cầu.
5. **Reconstitution có giống create mới?** Không; nó phục hồi state đã lưu, bao gồm lifecycle state hợp lệ.
6. **Database CHECK có thay thế domain transition không?** Không; nó là lớp bảo vệ bổ sung.
7. **Soft delete có luôn là trạng thái domain?** Không; có thể là chính sách lưu trữ/retention.
8. **Optimistic lock một row có bảo vệ invariant nhiều row?** Không; cần cơ chế consistency đúng phạm vi.
9. **Mapper có nên âm thầm đổi enum lạ thành ACTIVE?** Không; phải phát hiện dữ liệu/compatibility issue.
10. **ORM lazy loading có thể gây vấn đề gì?** Hidden I/O và phụ thuộc session/transaction.
11. **Migration có cần tương thích code đang chạy đồng thời?** Có, trong rolling deployment hoặc khi rollback cần thiết.
12. **Round-trip test cần so sánh object reference?** Không; cần kiểm tra identity, value và hành vi được bảo toàn.

## 20. Checklist review persistence mapping

- **Identity ổn định?** Domain ID không phụ thuộc field có thể đổi nếu không có chủ đích.
- **Value Object toàn vẹn?** Lưu đủ thành phần, đơn vị, currency và invariant.
- **Relationship rõ?** Foreign key và aggregate reference phản ánh ownership.
- **Aggregate boundary hợp lý?** Transaction bảo vệ đúng invariant, không tải object graph quá lớn.
- **Lifecycle được mô hình hóa?** Transition ở domain, persistence state map rõ và có lịch sử khi cần.
- **Reconstitution an toàn?** Row được validate, enum lạ/null/sai đơn vị không lọt vào domain.
- **Tenant scope được giữ?** Lookup, foreign key và update không vượt tenant.
- **Concurrency được xử lý?** Version/lock/constraint phù hợp phạm vi invariant.
- **ORM nằm ở adapter?** Không có decorator, proxy, DB driver hoặc generated ORM type trong domain/application.
- **Migration có chiến lược?** Expand-and-contract, backfill, version compatibility và rollback.
- **Test đủ mức?** Value/entity round-trip, repository contract, DB integration, concurrency và architecture imports.
- **Không overengineering?** Mapper và abstraction chỉ được thêm khi có ý nghĩa hoặc nguyên nhân thay đổi độc lập.

**Kết luận:** Persistence mapping phải giữ nguyên **danh tính entity, giá trị Value Object, ý nghĩa quan hệ và trạng thái vòng đời** khi chuyển giữa domain và database. Domain xác định invariant và hành vi; application sở hữu repository/output port; persistence adapter ánh xạ ID, cột, foreign key, enum, timestamp và version, đồng thời xử lý transaction/concurrency. Giữ mapping ở phía ngoài giúp thay đổi schema hoặc ORM mà không kéo chi tiết lưu trữ vào chính sách nghiệp vụ, qua đó bảo vệ **Dependency Rule** của Clean Architecture.
