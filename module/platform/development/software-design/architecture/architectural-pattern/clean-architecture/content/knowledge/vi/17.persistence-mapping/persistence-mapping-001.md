# Tách domain entity, persistence model và schema dữ liệu theo nhu cầu cô lập

## 1. Vì sao không nên dùng một model cho mọi lớp?

Một nền tảng học tập có thể lưu thông tin đăng ký khóa học trong PostgreSQL, thao tác dữ liệu qua Prisma, rồi trả kết quả qua HTTP API. Cùng một khái niệm **Enrollment** xuất hiện ở nhiều nơi nhưng mỗi nơi có mục đích khác nhau:

- **Domain Entity** biểu diễn danh tính, trạng thái và quy tắc nghiệp vụ của một đăng ký.
- **Persistence Model** biểu diễn dữ liệu theo cách adapter lưu trữ cần để đọc và ghi.
- **Database Schema** quy định bảng, cột, kiểu dữ liệu, khóa, index và constraint vật lý.

Nếu lấy trực tiếp một ORM model làm Domain Entity, các decorator, kiểu dữ liệu và quan hệ của ORM có thể lan vào chính sách nghiệp vụ. Nếu trả nguyên bản ghi database ra API, schema lưu trữ vô tình trở thành hợp đồng giao tiếp. Khi đổi ORM, chuẩn hóa bảng, thêm cột hoặc thay cách biểu diễn tiền, nhiều lớp có thể phải sửa cùng lúc.

**Persistence mapping** là quá trình chuyển đổi có chủ đích giữa mô hình nghiệp vụ và mô hình lưu trữ. Nó giúp mỗi lớp giữ đúng ngôn ngữ và trách nhiệm của mình, đồng thời bảo vệ **Dependency Rule**: Domain và Application không phải import schema database, ORM client hoặc framework.

Trong bài này, ta sử dụng ví dụ **đăng ký khóa học** để tách ba mô hình, xây dựng mapper và Repository Adapter, rồi xem xét tính toàn vẹn dữ liệu, migration, hiệu năng và kiểm thử.

### Kết quả học tập

Sau bài học, người đọc có thể:

1. Phân biệt Domain Entity, Persistence Model và Database Schema.
2. Quyết định khi nào cần mapper riêng, khi nào một read model đơn giản là đủ.
3. Chuyển đổi kiểu dữ liệu, trạng thái, thời gian và quan hệ một cách tường minh.
4. Giữ ORM và schema ở persistence adapter, không làm Domain phụ thuộc công nghệ.
5. Xử lý constraint, transaction, optimistic concurrency và thay đổi schema.
6. Viết unit test cho Domain/mapper và integration test cho adapter, migration và dữ liệu thực.

## 2. Ba mô hình có ba mục đích khác nhau

| Mô hình | Câu hỏi nó trả lời | Ví dụ | Nơi sở hữu |
| --- | --- | --- | --- |
| **Domain Entity** | Khái niệm nghiệp vụ là gì, trạng thái nào hợp lệ, hành vi nào được phép? | Enrollment có trạng thái PENDING/CONFIRMED, chỉ xác nhận khi đang chờ | Domain |
| **Persistence Model** | Adapter cần dữ liệu và cấu trúc nào để ánh xạ đọc/ghi? | ORM record có tuitionAmount dạng BigInt, createdAt dạng Date, version để concurrency | Persistence Adapter |
| **Database Schema** | Dữ liệu được tổ chức và bảo vệ vật lý ra sao? | Bảng enrollments, UUID, BIGINT, TIMESTAMPTZ, foreign key, unique index | Database/migration |

Ba mô hình có thể trùng tên trường hoặc có cấu trúc gần giống nhau, nhưng **không vì thế mà phải là một class**.

### 2.1. Domain Entity tập trung vào chính sách

Domain Entity quan tâm:

- **Danh tính nghiệp vụ:** enrollmentId, learnerId, courseId.
- **Trạng thái và chuyển trạng thái:** PENDING có thể xác nhận; CONFIRMED không được xác nhận lần nữa.
- **Invariant:** số tiền không âm; thời điểm xác nhận không trước thời điểm tạo.
- **Hành vi:** confirm(), cancel() hoặc những thao tác miền có ý nghĩa.

Domain không cần biết trạng thái được lưu thành PostgreSQL enum, integer code hay chuỗi JSON; cũng không cần biết một quan hệ được biểu diễn bằng foreign key hay join table.

### 2.2. Persistence Model tập trung vào lưu và tải

Persistence Model có thể chứa những trường kỹ thuật mà Domain không cần:

- **version** để kiểm soát cập nhật đồng thời.
- Khóa ngoại, khóa phân vùng, cột denormalized hoặc metadata phục vụ truy vấn.
- Tên cột/kiểu dữ liệu theo ORM hoặc database.
- Quan hệ một-nhiều, join projection và dữ liệu được tải sẵn.

Nó cũng có thể thiếu một số khái niệm Domain: database có một cột status nhưng Domain có Value Object/transition policy phức tạp; database lưu tiền thành số nguyên nhưng Domain muốn biểu diễn Money có currency.

### 2.3. Database Schema tập trung vào toàn vẹn vật lý

Schema mô tả:

- Bảng, cột, kiểu và nullability.
- Primary key, foreign key, unique constraint và check constraint.
- Index, partition, collation, default value.
- Cơ chế migration và tương thích dữ liệu giữa các phiên bản ứng dụng.

Schema phải bảo vệ dữ liệu kể cả khi có nhiều request đồng thời hoặc có một tiến trình khác ghi trực tiếp. Tuy nhiên, database constraint **không thay thế** hành vi và chính sách trong Domain; nó là lớp bảo vệ tính toàn vẹn dữ liệu ở nơi lưu trữ.

## 3. Ví dụ: một Enrollment, ba cách biểu diễn

Giả sử nghiệp vụ yêu cầu:

1. Một học viên có tối đa một đăng ký cho một khóa học trong một tenant.
2. Đăng ký mới có trạng thái **PENDING**.
3. Chỉ PENDING mới được chuyển thành **CONFIRMED**.
4. Học phí lưu bằng **VND nguyên**, không âm.
5. Thời điểm xác nhận không được trước thời điểm tạo.

Một biểu diễn minh họa:

~~~text
Domain Entity — Enrollment
  id, learnerId, courseId, tenantId
  status: PENDING / CONFIRMED
  tuitionVnd
  createdAt, confirmedAt
  hành vi confirm()

          |
          | Mapper: chuyển đổi ngữ nghĩa và kiểu dữ liệu
          v

Persistence Model — EnrollmentRecord
  id, tenantId, learnerId, courseId
  status: chuỗi/enum ORM
  tuitionAmount: BigInt
  createdAt, confirmedAt: Date
  version: integer kỹ thuật

          |
          | ORM mapping và migration
          v

Database Schema — enrollments
  UUID và BIGINT
  TIMESTAMPTZ
  ENUM / CHECK constraint
  UNIQUE (tenant_id, learner_id, course_id)
  version, foreign keys, indexes
~~~

Sơ đồ trên biểu diễn **hướng chuyển đổi dữ liệu** giữa các mô hình, không phải hướng phụ thuộc mã nguồn. Mapper thuộc adapter lưu trữ: nó có thể import Domain Entity và kiểu ORM, trong khi Domain không import mapper hoặc ORM.

### 3.1. Vì sao version không nhất thiết thuộc Domain?

Version ở ví dụ là metadata phục vụ optimistic concurrency: adapter chỉ cập nhật khi version hiện tại trùng expectedVersion. Nếu chính sách nghiệp vụ không dùng version như một khái niệm có ý nghĩa, không cần đưa nó vào Entity. Persistence adapter có thể trả về một envelope:

~~~ts
type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  persistenceVersion: number;
}>;
~~~

Application giữ version để gọi Repository save; Domain vẫn chỉ quan tâm trạng thái và hành vi. Nếu một phiên bản thực sự là khái niệm nghiệp vụ (ví dụ revision của hợp đồng được phê duyệt), khi đó có thể cần mô hình hóa nó trong Domain. Không có quy tắc rằng mọi trường version đều phải nằm ngoài hoặc bên trong; cần xét **ý nghĩa** của nó.

## 4. Dependency Rule trong persistence mapping

Quy ước: **A → B** nghĩa là mã nguồn A phụ thuộc vào B.

~~~mermaid
flowchart TB
  subgraph OUT["Infrastructure / Frameworks"]
    ORM["Prisma Client"]
    DB["PostgreSQL Schema"]
    ADAPTER["Prisma Enrollment Repository"]
    MAPPER["Enrollment Mapper"]
  end
  subgraph APP["Application"]
    PORT["EnrollmentRepository Port"]
    UC["ConfirmEnrollment Use Case"]
  end
  subgraph DOMAIN["Domain"]
    ENTITY["Enrollment Entity"]
    POLICY["Enrollment Policy"]
  end
  UC --> PORT
  UC --> ENTITY
  UC --> POLICY
  ADAPTER --> PORT
  ADAPTER --> ORM
  ADAPTER --> MAPPER
  MAPPER --> ENTITY
  ORM --> DB
~~~

Điểm cần giữ:

- Domain không import Prisma, TypeORM, Hibernate, SQL driver hoặc schema migration.
- Application định nghĩa repository port theo nhu cầu Use Case.
- Persistence adapter import port để hiện thực và import Domain để chuyển đổi.
- Mapper không được gọi Use Case hay quyết định quyền truy cập.
- Composition root ở lớp ngoài lắp Repository implementation vào Use Case.

**Một sai lầm phổ biến:** đưa interface vào package persistence rồi nói rằng Application chỉ import type. Việc dùng type-only import không xóa phụ thuộc mã nguồn. Nếu Application phải biết package của ORM/adapter để lấy interface, hướng phụ thuộc vẫn đi ra ngoài.

## 5. Domain Entity thuần TypeScript

Ta xây dựng Entity độc lập với ORM. Dữ liệu thời gian được biểu diễn bằng ISO-8601 UTC string trong snapshot để mapper chuyển đổi tường minh; tiền là số nguyên VND và được kiểm tra an toàn.

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  status: EnrollmentStatus;
  tuitionVnd: number;
  createdAtIso: string;
  confirmedAtIso: string | null;
}>;

export class EnrollmentDomainError extends Error {
  constructor(
    public readonly code:
      | "INVALID_ENROLLMENT"
      | "INVALID_TRANSITION"
      | "INVALID_CONFIRMATION_TIME",
  ) {
    super(code);
    this.name = "EnrollmentDomainError";
  }
}

function isCanonicalUtc(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const date = new Date(value);
  return !Number.isNaN(date.getTime()) &&
    date.toISOString() === value;
}

export class Enrollment {
  private constructor(private readonly data: EnrollmentSnapshot) {}

  static create(input: {
    id: string;
    tenantId: string;
    learnerId: string;
    courseId: string;
    tuitionVnd: number;
    now: Date;
  }): Enrollment {
    if (
      !(input.now instanceof Date) ||
      Number.isNaN(input.now.getTime())
    ) {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    return Enrollment.restore({
      id: input.id,
      tenantId: input.tenantId,
      learnerId: input.learnerId,
      courseId: input.courseId,
      status: "PENDING",
      tuitionVnd: input.tuitionVnd,
      createdAtIso: input.now.toISOString(),
      confirmedAtIso: null,
    });
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    if (
      typeof snapshot.id !== "string" || !snapshot.id.trim() ||
      typeof snapshot.tenantId !== "string" || !snapshot.tenantId.trim() ||
      typeof snapshot.learnerId !== "string" || !snapshot.learnerId.trim() ||
      typeof snapshot.courseId !== "string" || !snapshot.courseId.trim() ||
      !Number.isSafeInteger(snapshot.tuitionVnd) ||
      snapshot.tuitionVnd < 0 ||
      !isCanonicalUtc(snapshot.createdAtIso)
    ) {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    if (snapshot.status === "PENDING") {
      if (snapshot.confirmedAtIso !== null) {
        throw new EnrollmentDomainError("INVALID_ENROLLMENT");
      }
    } else if (snapshot.status === "CONFIRMED") {
      if (
        !isCanonicalUtc(snapshot.confirmedAtIso) ||
        Date.parse(snapshot.confirmedAtIso) <
          Date.parse(snapshot.createdAtIso)
      ) {
        throw new EnrollmentDomainError("INVALID_ENROLLMENT");
      }
    } else {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    return new Enrollment({ ...snapshot });
  }

  confirm(now: Date): Enrollment {
    if (this.data.status !== "PENDING") {
      throw new EnrollmentDomainError("INVALID_TRANSITION");
    }
    if (
      !(now instanceof Date) ||
      Number.isNaN(now.getTime()) ||
      now.getTime() < Date.parse(this.data.createdAtIso)
    ) {
      throw new EnrollmentDomainError("INVALID_CONFIRMATION_TIME");
    }

    return Enrollment.restore({
      ...this.data,
      status: "CONFIRMED",
      confirmedAtIso: now.toISOString(),
    });
  }

  snapshot(): EnrollmentSnapshot {
    return { ...this.data };
  }
}
~~~

Entity có thể được tạo mới bằng create() hoặc khôi phục bằng restore(). Cả hai đường đều kiểm tra invariant. Persistence adapter không được bypass validation bằng cách gán trực tiếp trường private hoặc tạo object giả chỉ để khớp ORM.

**Vì sao không dùng decorator ORM trong class này?** Entity có thể được khởi tạo trong unit test, CLI hoặc một tiến trình không có ORM. Việc import annotation, base model hoặc lifecycle hook sẽ làm chính sách phụ thuộc cơ chế lưu trữ.

## 6. Persistence Model và mapper

### 6.1. Định nghĩa shape mà adapter cần

Persistence model phản ánh cách adapter làm việc với ORM. Ví dụ:

~~~ts
// src/adapters/db/enrollment-record.ts
export type EnrollmentRecord = Readonly<{
  id: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  status: string;
  tuitionAmount: bigint;
  createdAt: Date;
  confirmedAt: Date | null;
  version: number;
}>;

export type EnrollmentWriteRecord = Readonly<{
  id: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  status: string;
  tuitionAmount: bigint;
  createdAt: Date;
  confirmedAt: Date | null;
}>;
~~~

Persistence Model dùng bigint cho số tiền để tương thích cột BIGINT, Date cho timestamp mà Prisma trả về và version cho concurrency. Đây là **kiểu dữ liệu của adapter**, không phải kiểu Domain bắt buộc phải dùng.

### 6.2. Mapper chuyển từ Persistence Model sang Domain Entity

~~~ts
// src/adapters/db/enrollment-mapper.ts
import { Enrollment } from "../../domain/enrollment";
import type { EnrollmentStatus } from "../../domain/enrollment";
import type {
  EnrollmentRecord,
  EnrollmentWriteRecord,
} from "./enrollment-record";

export class PersistenceMappingError extends Error {
  constructor(public readonly field: string) {
    super("INVALID_PERSISTED_ENROLLMENT:" + field);
    this.name = "PersistenceMappingError";
  }
}

function toSafeVnd(value: bigint): number {
  if (
    value < 0n ||
    value > BigInt(Number.MAX_SAFE_INTEGER)
  ) {
    throw new PersistenceMappingError("tuitionAmount");
  }
  return Number(value);
}

function toDomainStatus(value: string): EnrollmentStatus {
  if (value === "PENDING" || value === "CONFIRMED") return value;
  throw new PersistenceMappingError("status");
}

function toCanonicalIso(value: Date, field: string): string {
  if (!(value instanceof Date) || Number.isNaN(value.getTime())) {
    throw new PersistenceMappingError(field);
  }
  return value.toISOString();
}

export class EnrollmentMapper {
  static toDomain(row: EnrollmentRecord): Enrollment {
    try {
      return Enrollment.restore({
        id: row.id,
        tenantId: row.tenantId,
        learnerId: row.learnerId,
        courseId: row.courseId,
        status: toDomainStatus(row.status),
        tuitionVnd: toSafeVnd(row.tuitionAmount),
        createdAtIso: toCanonicalIso(row.createdAt, "createdAt"),
        confirmedAtIso: row.confirmedAt === null
          ? null
          : toCanonicalIso(row.confirmedAt, "confirmedAt"),
      });
    } catch (error) {
      if (error instanceof PersistenceMappingError) throw error;
      throw new PersistenceMappingError("domainInvariant");
    }
  }

  static toPersistence(
    entity: Enrollment,
  ): EnrollmentWriteRecord {
    const data = entity.snapshot();
    return {
      id: data.id,
      tenantId: data.tenantId,
      learnerId: data.learnerId,
      courseId: data.courseId,
      status: data.status,
      tuitionAmount: BigInt(data.tuitionVnd),
      createdAt: new Date(data.createdAtIso),
      confirmedAt: data.confirmedAtIso === null
        ? null
        : new Date(data.confirmedAtIso),
    };
  }
}
~~~

Mapper thực hiện những chuyển đổi có ý nghĩa:

- **BIGINT → number:** chỉ chuyển khi nằm trong phạm vi Number.MAX_SAFE_INTEGER; không âm thầm làm tròn tiền.
- **ORM enum/string → Domain union:** chỉ nhận trạng thái được Domain hiểu.
- **Date → ISO UTC:** chuẩn hóa timezone và biểu diễn.
- **null → null:** giữ nguyên ý nghĩa không có thời điểm xác nhận.
- **Domain → Persistence:** chuyển số tiền về BigInt và ISO timestamp về Date.

Không được ép kiểu status as EnrollmentStatus rồi giả định dữ liệu hợp lệ. Một trạng thái mới do migration hoặc tiến trình cũ ghi vào phải được xử lý theo chính sách tương thích rõ ràng.

### 6.3. Mapping hai chiều không nhất thiết đối xứng hoàn toàn

Mapping Domain → Persistence thường không phải hàm nghịch đảo hoàn hảo của Persistence → Domain:

- Persistence có thể chứa **version**, audit metadata hoặc cột kỹ thuật không nằm trong Domain.
- Database có thể lưu dữ liệu đã chuẩn hóa thành nhiều bảng, còn Domain cần một aggregate.
- Domain có thể có Value Object được lưu thành nhiều cột hoặc một JSON column.
- Một số trường chỉ dùng cho read projection không cần khôi phục thành Entity.

Do đó, mapper nên thể hiện rõ **các trường được phép chuyển**. Không nên dùng một deep clone hoặc serialize toàn bộ object rồi hy vọng mọi lớp hiểu cùng một cấu trúc.

## 7. Database Schema: ràng buộc toàn vẹn ở nơi lưu trữ

### 7.1. Schema quan hệ minh họa

Ví dụ PostgreSQL:

~~~sql
CREATE TYPE enrollment_status AS ENUM (
  'PENDING',
  'CONFIRMED'
);

CREATE TABLE enrollments (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL REFERENCES tenants(id),
  learner_id UUID NOT NULL REFERENCES learners(id),
  course_id UUID NOT NULL REFERENCES course_offerings(id),
  status enrollment_status NOT NULL DEFAULT 'PENDING',
  tuition_amount BIGINT NOT NULL CHECK (tuition_amount >= 0),
  created_at TIMESTAMPTZ NOT NULL,
  confirmed_at TIMESTAMPTZ NULL,
  version INTEGER NOT NULL DEFAULT 0,

  CONSTRAINT uq_enrollment_tenant_learner_course
    UNIQUE (tenant_id, learner_id, course_id),

  CONSTRAINT ck_enrollment_confirmation
    CHECK (
      (status = 'PENDING' AND confirmed_at IS NULL)
      OR
      (status = 'CONFIRMED' AND confirmed_at IS NOT NULL
        AND confirmed_at >= created_at)
    )
);

CREATE INDEX ix_enrollments_tenant_learner
  ON enrollments (tenant_id, learner_id);
~~~

Các constraint hỗ trợ:

- **PRIMARY KEY:** nhận dạng một bản ghi.
- **UNIQUE:** ngăn hai đăng ký cho cùng tenant/learner/course kể cả khi hai request chạy đồng thời.
- **CHECK:** bảo vệ số tiền không âm và quan hệ trạng thái/thời điểm.
- **INDEX:** hỗ trợ truy vấn theo tenant và learner; cần xác nhận bằng query plan thực tế.

Constraint ở database bảo vệ dữ liệu khi nhiều instance ứng dụng, tác vụ nền hoặc script migration cùng ghi. Nó **không thay thế** phương thức confirm() trong Domain: nếu chỉ có CHECK constraint mà không có hành vi Domain, mọi nơi trong ứng dụng vẫn có thể cố cập nhật trạng thái sai và chỉ phát hiện khi ghi.

### 7.2. ORM schema không phải Domain Schema

Ví dụ Prisma schema ánh xạ property camelCase sang cột snake_case:

~~~prisma
enum EnrollmentStatus {
  PENDING
  CONFIRMED

  @@map("enrollment_status")
}

model Enrollment {
  id             String           @id @db.Uuid
  tenantId       String           @map("tenant_id") @db.Uuid
  learnerId      String           @map("learner_id") @db.Uuid
  courseId       String           @map("course_id") @db.Uuid
  status         EnrollmentStatus @default(PENDING)
  tuitionAmount  BigInt           @map("tuition_amount")
  createdAt      DateTime         @map("created_at") @db.Timestamptz(6)
  confirmedAt    DateTime?        @map("confirmed_at") @db.Timestamptz(6)
  version        Int              @default(0)

  @@unique(
    [tenantId, learnerId, courseId],
    map: "uq_enrollment_tenant_learner_course"
  )
  @@index([tenantId, learnerId], map: "ix_enrollments_tenant_learner")
  @@map("enrollments")
}
~~~

Đây là **ORM schema definition** để Prisma sinh client và migration; database thực tế được quản lý qua migration và trạng thái schema đã áp dụng. Việc một model Prisma có cùng tên Enrollment với Domain Entity không biến hai class thành một. Model Prisma thuộc adapter, có kiểu BigInt/Date và version; Domain Entity thuộc phần trong.

Khi thay ORM, Prisma schema và mapper có thể biến mất, nhưng Domain Entity và chính sách nghiệp vụ không nhất thiết phải thay đổi.

## 8. Repository Adapter sử dụng mapper

### 8.1. Port do Application sở hữu

~~~ts
// src/application/enrollment-repository.ts
import type { Enrollment } from "../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  persistenceVersion: number;
}>;

export interface EnrollmentRepository {
  findForTenant(
    id: string,
    tenantId: string,
  ): Promise<LoadedEnrollment | null>;

  save(
    enrollment: Enrollment,
    expectedVersion: number,
  ): Promise<void>;
}
~~~

Port nói về nhu cầu Application: tìm đăng ký trong tenant và lưu phiên bản đã thay đổi với expectedVersion. Nó không lộ Prisma TransactionClient, updateMany hoặc tên cột.

### 8.2. Prisma adapter chuyển đổi tại ranh giới

~~~ts
// src/adapters/db/prisma-enrollment-repository.ts
import type { PrismaClient } from "@prisma/client";
import type { EnrollmentRepository } from
  "../../application/enrollment-repository";
import { EnrollmentMapper } from "./enrollment-mapper";

export class PersistenceConflict extends Error {
  constructor() {
    super("PERSISTENCE_CONFLICT");
  }
}

export class PrismaEnrollmentRepository
  implements EnrollmentRepository {
  constructor(private readonly db: PrismaClient) {}

  async findForTenant(id: string, tenantId: string) {
    const row = await this.db.enrollment.findFirst({
      where: { id, tenantId },
      select: {
        id: true,
        tenantId: true,
        learnerId: true,
        courseId: true,
        status: true,
        tuitionAmount: true,
        createdAt: true,
        confirmedAt: true,
        version: true,
      },
    });
    if (!row) return null;

    return {
      entity: EnrollmentMapper.toDomain(row),
      persistenceVersion: row.version,
    };
  }

  async save(
    enrollment: Enrollment,
    expectedVersion: number,
  ): Promise<void> {
    const data = EnrollmentMapper.toPersistence(enrollment);
    const result = await this.db.enrollment.updateMany({
      where: {
        id: data.id,
        tenantId: data.tenantId,
        version: expectedVersion,
      },
      data: {
        status: data.status,
        tuitionAmount: data.tuitionAmount,
        confirmedAt: data.confirmedAt,
        version: { increment: 1 },
      },
    });
    if (result.count !== 1) throw new PersistenceConflict();
  }
}
~~~

Đây là ví dụ rút gọn, giả định Prisma model và database schema khớp các trường đã mô tả. Adapter dùng select tường minh để không tải các cột không cần thiết. version nằm trong persistence envelope, không bị đưa vào Domain Entity.

updateMany với điều kiện **id + tenantId + version** tạo một thao tác cập nhật có điều kiện. Nếu hai tiến trình cùng đọc version 4, chỉ một tiến trình cập nhật thành công và tăng version; tiến trình còn lại nhận count 0 và phải xử lý conflict. Trong hệ thống thật, cần phân loại count 0 là không còn bản ghi/không đúng tenant hay xung đột version theo chính sách bảo mật và contract của repository.

### 8.3. Use Case dùng Entity và Repository Port

~~~ts
// src/application/confirm-enrollment.ts
import type { EnrollmentRepository } from "./enrollment-repository";

export class ConfirmEnrollment {
  constructor(private readonly enrollments: EnrollmentRepository) {}

  async execute(input: {
    enrollmentId: string;
    tenantId: string;
    now: Date;
  }): Promise<void> {
    const loaded = await this.enrollments.findForTenant(
      input.enrollmentId,
      input.tenantId,
    );
    if (!loaded) throw new Error("ENROLLMENT_NOT_FOUND");

    const confirmed = loaded.entity.confirm(input.now);
    await this.enrollments.save(
      confirmed,
      loaded.persistenceVersion,
    );
  }
}
~~~

Use Case chỉ biết repository port. Nó không gọi Prisma hoặc sửa trực tiếp cột status. Domain quyết định có thể xác nhận hay không; adapter thực thi lưu trữ với concurrency control.

Nếu save() thất bại vì version đã thay đổi, Application có thể trả lỗi xung đột hoặc tải lại và đánh giá lại theo chính sách. **Không tự retry mù** với Entity cũ: một trạng thái mới có thể khiến hành động confirm không còn hợp lệ.

## 9. Không phải mọi query đều cần khôi phục Domain Entity

Một sai lầm khác là cho rằng mọi dữ liệu đọc từ database đều phải được map thành aggregate Domain đầy đủ.

Nếu một màn hình báo cáo cần:

- Tổng số học viên theo khóa học.
- Tổng tiền thu theo tháng.
- Số đăng ký theo trạng thái.

thì một **read model/projection** có thể phù hợp hơn việc tải từng Enrollment Entity rồi tính lại. Read adapter có thể dùng SQL aggregate, view hoặc projection riêng:

~~~ts
// src/application/enrollment-report-query.ts
export type EnrollmentSummary = Readonly<{
  courseId: string;
  pendingCount: number;
  confirmedCount: number;
  collectedVnd: number;
}>;

export interface EnrollmentReportReader {
  summarizeByCourse(input: {
    tenantId: string;
    fromIso: string;
    toIso: string;
  }): Promise<readonly EnrollmentSummary[]>;
}
~~~

Read adapter có thể dùng SQL aggregate, view hoặc projection riêng. Không nhất thiết map kết quả thành Domain Entity vì báo cáo không gọi hành vi chuyển trạng thái của từng đăng ký.

**Phân biệt rõ:** Domain Entity dùng để bảo vệ nghiệp vụ và invariant; **Read Model** dùng để đọc/trình bày dữ liệu cho mục tiêu truy vấn. Cả hai có thể là model phía trong, nhưng không cùng vai trò.

### 9.1. Khi nào cần mapper?

| Tình huống | Cách tiếp cận phù hợp |
| --- | --- |
| ORM row có nhiều cột kỹ thuật hoặc nhạy cảm | Mapper/projection tường minh |
| Domain dùng Value Object, ORM dùng scalar | Mapper chuyển đổi hai chiều |
| Database chuẩn hóa thành nhiều bảng, Domain là aggregate | Mapper/repository tập hợp dữ liệu |
| Báo cáo chỉ cần aggregate SQL | Read Model/DTO riêng, không ép thành Entity |
| CRUD nhỏ, cấu trúc trùng và không có chính sách phức tạp | Có thể dùng một shape đơn giản ở adapter nếu không làm lộ ORM vào Domain |
| Schema thường xuyên đổi, nhiều nguồn lưu trữ | Mapping boundary rõ để cô lập biến động |

Không nên tạo mapper phức tạp chỉ để chuyển name thành name nếu không có ranh giới hoặc chuyển đổi cần bảo vệ. Mục tiêu là **cô lập thay đổi**, không phải tối đa hóa số class.

## 10. Các trường dữ liệu cần mapping cẩn thận

### 10.1. Tiền và số nguyên

Trong ví dụ, Domain dùng number nhưng chỉ chấp nhận số nguyên an toàn; persistence dùng BigInt để tương ứng PostgreSQL BIGINT.

Các điều phải xác định:

- Tiền là VND nguyên, minor unit của currency khác hay decimal?
- Có cho phép số âm (hoàn tiền, số dư nợ) không?
- Giá trị lớn nhất có vượt Number.MAX_SAFE_INTEGER không?
- Quy tắc làm tròn nằm ở Domain hay Application?
- Database driver có trả BIGINT thành string/BigInt không?

Không ép Number(bigint) mà không kiểm tra phạm vi. Nếu Domain cần tiền rất lớn hoặc nhiều loại currency, dùng **Money Value Object** với đơn vị và quy tắc chính xác; mapper chuyển giữa Money và cặp cột amount/currency.

Một lưu ý khác: JavaScript không hỗ trợ JSON serialize trực tiếp giá trị BigInt. Nếu trả persistence record ra HTTP, JSON.stringify có thể lỗi hoặc buộc phải thêm quy tắc serialize ở sai lớp. Hãy chuyển sang Response DTO có kiểu tiền và định dạng được công bố rõ, chẳng hạn số nguyên an toàn hoặc chuỗi số thập phân kèm currency.

### 10.2. Thời gian và múi giờ

TIMESTAMPTZ trong PostgreSQL biểu diễn một thời điểm tuyệt đối; nó không giữ tên timezone gốc mà người dùng đã chọn. Prisma có thể trả Date, JavaScript Date biểu diễn thời điểm theo UTC epoch. Mapper dùng toISOString() để tạo snapshot chuẩn.

Cần phân biệt:

- **Instant:** thời điểm xảy ra sự kiện, ví dụ createdAt, confirmedAt.
- **Local date/time:** lịch học lúc 09:00 ở một địa điểm.
- **Time zone:** ví dụ Asia/Ho_Chi_Minh, có quy tắc DST tùy vùng.

Không chuyển một giờ địa phương thành UTC mà bỏ timezone gốc khi nghiệp vụ cần tái hiện lịch. Domain có thể cần một Value Object lịch học chứa local date/time + zone; persistence có thể lưu UTC instant kèm zone identifier.

**Độ chính xác thời gian cũng cần được thống nhất:** PostgreSQL TIMESTAMPTZ(6) có thể lưu microsecond, trong khi JavaScript Date chỉ biểu diễn tới millisecond. Mapper dùng Date/toISOString() có thể làm mất phần microsecond. Nếu độ chính xác đó có ý nghĩa nghiệp vụ, hãy chọn representation có thể giữ nguyên (ví dụ epoch microseconds dạng BigInt hoặc chuỗi timestamp chuẩn) và viết test round-trip; nếu không cần, giới hạn precision ở schema theo đúng contract thay vì giả định dữ liệu không mất.

### 10.3. Enum và trạng thái

Domain union, ORM enum và database enum có thể cùng giá trị hiện tại nhưng có vòng đời thay đổi khác nhau. Khi database thêm trạng thái REFUNDED, phiên bản ứng dụng cũ có thể không hiểu. Mapper phải chọn một chiến lược:

- **Reject/raise mapping error** nếu trạng thái không được hỗ trợ và cần bảo vệ dữ liệu.
- **Tương thích tạm thời** bằng một representation rộng hơn nếu có kế hoạch rollout cụ thể.
- **Expand-contract migration**: triển khai code hiểu giá trị mới trước khi cho database hoặc writer ghi giá trị ấy.

Không ánh xạ trạng thái lạ thành PENDING chỉ để UI tiếp tục chạy; điều đó có thể biến một trạng thái thanh toán hoặc hủy thành đăng ký đang chờ.

### 10.4. Null, missing và default

| Trạng thái dữ liệu | Ý nghĩa có thể có |
| --- | --- |
| Cột NULL | Chưa có thời điểm xác nhận hoặc giá trị tùy chọn không tồn tại |
| Cột không có trong projection | Query không tải trường đó; không có nghĩa giá trị là NULL |
| Cột có DEFAULT | Database tự cung cấp khi INSERT bỏ trường |
| PATCH field vắng mặt | Không thay đổi giá trị hiện có |
| PATCH field = null | Có thể yêu cầu xóa giá trị nếu contract cho phép |

Mapper không nên tự thay NULL thành chuỗi rỗng, số 0 hoặc thời điểm hiện tại nếu những giá trị đó có ý nghĩa nghiệp vụ khác. Default nên được xác định rõ ở phía tạo Entity, Application hoặc database theo mục tiêu.

### 10.5. ID và kiểu dữ liệu

Database có thể dùng UUID, sequence integer hoặc composite key; Domain có thể dùng Value Object EnrollmentId. Mapper chuyển đổi ở boundary và xác nhận định dạng. Không cần Domain biết một UUID được lưu dưới UUID, CHAR(36) hay binary.

Nếu dùng composite key, cân nhắc liệu đó có thực sự là danh tính nghiệp vụ hay chỉ là cấu trúc database. Đừng đưa một surrogate key kỹ thuật vào mọi quy tắc Domain nếu nghiệp vụ không cần nó.

## 11. Quan hệ, aggregate và chuẩn hóa dữ liệu

Domain Aggregate và quan hệ ORM không nhất thiết có cùng cấu trúc:

- ORM có thể biểu diễn Enrollment thuộc CourseOffering qua foreign key.
- Domain Entity có thể chỉ giữ courseId thay vì chứa toàn bộ Course object.
- Repository có thể tải thêm các đối tượng cần thiết để dựng aggregate.
- Database có thể tách bảng audit, payment và enrollment; Domain có thể chỉ phối hợp chúng qua các Use Case.

Không nên tải toàn bộ graph ORM chỉ vì model có quan hệ include. Việc đó có thể gây N+1, query nặng hoặc vô tình kéo dữ liệu nhạy cảm vào nơi không cần.

### 11.1. Mapper có thể tổng hợp nhiều bảng

Một Domain Aggregate có thể được dựng từ nhiều persistence records:

~~~text
enrollments
  ├─ enrollment_id
  ├─ learner_id
  └─ course_id

enrollment_payments
  ├─ enrollment_id
  ├─ amount
  └─ payment_status

enrollment_audit
  ├─ enrollment_id
  └─ event history
~~~

Nếu Use Case cần trạng thái đăng ký cùng payment state, repository có thể trả một mô hình ứng dụng hoặc aggregate đã được thiết kế phù hợp. Không mặc định gộp mọi lịch sử audit vào Entity chính; audit có vòng đời và truy vấn riêng.

### 11.2. Write model và read model

Một hệ thống có thể dùng:

- **Write model:** Domain Entity/aggregate để kiểm tra invariant và thay đổi trạng thái.
- **Read model:** projection phục vụ màn hình, báo cáo hoặc tìm kiếm.

Đây là một hình thức tách đọc/ghi; không nhất thiết phải triển khai toàn bộ CQRS. Chỉ cần đảm bảo read model không trở thành nguồn sửa dữ liệu nghiệp vụ hoặc bypass quy tắc ghi.

## 12. Schema evolution: thay đổi database mà không buộc Domain đổi theo

Giả sử ban đầu học phí lưu ở cột tuition_amount BIGINT; sau đó hệ thống cần lưu thêm currency hoặc tách thành amount và currency.

Nếu Domain Entity chỉ dùng một kiểu Money có ngữ nghĩa rõ, có thể thay persistence mapping và migration mà không đổi chính sách nghiệp vụ. Ngược lại, nếu Domain đang chứa Prisma.Decimal, mọi thay đổi ORM có thể lan rộng.

### 12.1. Expand-contract migration

Một quy trình an toàn cho thay đổi lớn thường gồm:

1. **Expand:** thêm cột/bảng mới theo cách code cũ vẫn hoạt động.
2. **Backfill:** chuyển dữ liệu cũ sang dạng mới, có kiểm tra và khả năng chạy lại.
3. **Dual-read hoặc dual-write có kiểm soát:** nếu cần, duy trì tương thích trong giai đoạn rollout.
4. **Switch:** triển khai adapter mới đọc/ghi cấu trúc mới.
5. **Verify:** so sánh số lượng, tổng tiền, trạng thái và các invariant dữ liệu.
6. **Contract:** sau khi mọi writer/reader cũ đã được thay, mới xóa cột/bảng cũ.

Không nên xóa cột cũ ngay khi code mới được deploy; các instance cũ, job nền hoặc tác vụ batch có thể vẫn đang chạy.

### 12.2. Đổi tên trạng thái hoặc chia cột

Nếu status được đổi thành state_code, mapper có thể cô lập thay đổi tên. Nếu status được chia thành paymentStatus và enrollmentStatus, cần phân tích lại mô hình nghiệp vụ: đây có thể là hai khái niệm khác nhau, không chỉ là thay đổi database.

**Mapper không phải công cụ che giấu mọi thay đổi ngữ nghĩa.** Khi chính sách nghiệp vụ thay đổi, Domain và Use Case phải thay đổi tương ứng. Mapper chỉ cô lập cách biểu diễn lưu trữ khi ý nghĩa của dữ liệu không đổi.

### 12.3. Backward/forward compatibility

Khi triển khai rolling deployment:

- Code mới có thể phải đọc cả dữ liệu cũ và mới trong một khoảng thời gian.
- Code cũ không được ghi giá trị enum mới nếu nó không hiểu.
- Migration phải an toàn khi chạy lại hoặc có checkpoint.
- Mapper cần phân biệt dữ liệu cũ hợp lệ theo version với dữ liệu hỏng.
- Test migration trên bản sao dữ liệu đại diện, không chỉ database rỗng.

## 13. Transaction, concurrency và toàn vẹn dữ liệu

Tách Domain Entity khỏi Persistence Model không tự động giải quyết race condition. Database và adapter vẫn phải bảo vệ các invariant cần duy trì khi nhiều request cùng chạy.

### 13.1. Optimistic concurrency

Giả sử hai request cùng tải Enrollment ở version 4:

~~~text
Request A đọc version = 4
Request B đọc version = 4

A: UPDATE ... WHERE id = X AND version = 4
   -> 1 row, version = 5

B: UPDATE ... WHERE id = X AND version = 4
   -> 0 row, conflict
~~~

Version là metadata persistence; adapter thực hiện conditional update. Application nhận conflict và quyết định trả lỗi xung đột hoặc tải lại rồi đánh giá lại theo chính sách. Không được tự ghi đè phiên bản mới chỉ để request cũ thành công.

### 13.2. Constraint bảo vệ invariant xuyên tiến trình

Một invariant như **mỗi học viên chỉ có một đăng ký cho một khóa học** phải được bảo vệ bằng unique constraint thực tế. Kiểm tra trước bằng findFirst() rồi mới create() không đủ khi hai instance ứng dụng chạy đồng thời.

Tương tự, giới hạn sức chứa cần thao tác nguyên tử/transaction/locking phù hợp. Domain có thể quyết định “không vượt capacity”, nhưng adapter/database phải cung cấp dữ liệu và thao tác nhất quán để thực thi quyết định đó.

### 13.3. Transaction không nên rò rỉ API ORM

Nếu Use Case cần nhiều thao tác cùng commit, có thể định nghĩa **Unit of Work** hoặc một port mang ý nghĩa nghiệp vụ ở Application. Adapter hiện thực transaction bằng Prisma/SQL.

Không nên truyền Prisma.TransactionClient vào Domain Entity hoặc để Use Case tự viết query trong transaction callback. Khi nhiều hệ thống ngoài cùng tham gia, transaction database không bao trùm HTTP API hay message broker; cần outbox/saga và cơ chế phục hồi riêng.

## 14. Kiểm thử từng mô hình và mapper

### 14.1. Unit test Domain Entity

~~~ts
import { describe, it, expect } from "vitest";
import { Enrollment } from "../src/domain/enrollment";

describe("Enrollment", () => {
  it("tạo PENDING rồi xác nhận bằng một Entity mới", () => {
    const pending = Enrollment.create({
      id: "enr-1",
      tenantId: "school-1",
      learnerId: "learner-1",
      courseId: "course-1",
      tuitionVnd: 350_000,
      now: new Date("2026-01-15T08:00:00.000Z"),
    });
    const confirmed = pending.confirm(
      new Date("2026-01-15T09:00:00.000Z"),
    );

    expect(pending.snapshot().status).toBe("PENDING");
    expect(confirmed.snapshot().status).toBe("CONFIRMED");
    expect(confirmed.snapshot().confirmedAtIso)
      .toBe("2026-01-15T09:00:00.000Z");
  });

  it("không xác nhận lần thứ hai", () => {
    const confirmed = Enrollment.create({
      id: "enr-1",
      tenantId: "school-1",
      learnerId: "learner-1",
      courseId: "course-1",
      tuitionVnd: 350_000,
      now: new Date("2026-01-15T08:00:00.000Z"),
    }).confirm(new Date("2026-01-15T09:00:00.000Z"));

    expect(() => confirmed.confirm(
      new Date("2026-01-15T10:00:00.000Z"),
    )).toThrow("INVALID_TRANSITION");
  });
});
~~~

Test Domain không cần database, Prisma hoặc mapper. Nó chứng minh bất biến và hành vi của Entity.

### 14.2. Unit test mapper hai chiều

~~~ts
import { it, expect } from "vitest";
import { EnrollmentMapper } from
  "../src/adapters/db/enrollment-mapper";

it("map persistence record thành Domain và quay lại", () => {
  const record = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    status: "CONFIRMED",
    tuitionAmount: 350_000n,
    createdAt: new Date("2026-01-15T08:00:00.000Z"),
    confirmedAt: new Date("2026-01-15T09:00:00.000Z"),
    version: 3,
  };

  const entity = EnrollmentMapper.toDomain(record);
  const saved = EnrollmentMapper.toPersistence(entity);

  expect(entity.snapshot().status).toBe("CONFIRMED");
  expect(saved.tuitionAmount).toBe(350_000n);
  expect(saved.confirmedAt?.toISOString())
    .toBe("2026-01-15T09:00:00.000Z");
  expect(saved).not.toHaveProperty("version");
});
~~~

### 14.3. Test dữ liệu không hợp lệ và trạng thái chưa hỗ trợ

~~~ts
import { it, expect } from "vitest";
import { EnrollmentMapper, PersistenceMappingError } from
  "../src/adapters/db/enrollment-mapper";

it("từ chối trạng thái persistence chưa được hỗ trợ", () => {
  const row = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    status: "REFUNDED",
    tuitionAmount: 350_000n,
    createdAt: new Date("2026-01-15T08:00:00.000Z"),
    confirmedAt: null,
    version: 1,
  };
  expect(() => EnrollmentMapper.toDomain(row))
    .toThrow(PersistenceMappingError);
});

it("không chuyển BigInt ngoài miền số nguyên an toàn", () => {
  const row = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    status: "PENDING",
    tuitionAmount: BigInt(Number.MAX_SAFE_INTEGER) + 1n,
    createdAt: new Date("2026-01-15T08:00:00.000Z"),
    confirmedAt: null,
    version: 1,
  };
  expect(() => EnrollmentMapper.toDomain(row))
    .toThrow(PersistenceMappingError);
});
~~~

### 14.4. Integration test cho Repository và migration

Unit test mapper không chứng minh Prisma mapping hay database constraint đúng. Cần test với database kiểm thử để xác minh:

- Đọc theo tenant chỉ trả record thuộc tenant đó.
- Insert hai Enrollment trùng bộ ba chỉ tạo một bản ghi.
- Check constraint từ chối tuitionAmount âm và trạng thái/thời điểm không hợp lệ.
- Optimistic update với version cũ không ghi đè version mới.
- Migration tạo đúng enum, foreign key, index và unique constraint.
- Mapper xử lý dữ liệu lịch sử theo chiến lược tương thích đã chọn.
- Transaction rollback đúng khi một thao tác trong aggregate thất bại.

Nên có migration test trên **database có dữ liệu đại diện**, không chỉ kiểm tra migration chạy được trên schema rỗng.

## 15. Hiệu năng và giới hạn của mapper

Mapping rõ ràng có chi phí CPU và allocation, nhưng chi phí đó thường nhỏ hơn chi phí I/O database. Dù vậy, một mapper kém thiết kế có thể gây:

- Tải toàn bộ graph với nhiều quan hệ không cần.
- N+1 queries khi map từng aggregate trong vòng lặp.
- Tạo hàng nghìn Domain Entity cho một báo cáo chỉ cần aggregate SQL.
- Chuyển đổi JSON/BigInt/Date lặp lại không cần thiết.
- Giữ cả ORM graph và Domain graph lớn trong bộ nhớ cùng lúc.

Các cách cải thiện:

1. **Projection tối thiểu:** chỉ SELECT cột cần dùng.
2. **Batch query:** gom truy vấn theo lô thay vì gọi repository trong vòng lặp.
3. **Read Model riêng:** dùng query projection cho báo cáo.
4. **Mapping theo aggregate boundary:** tải đủ dữ liệu cần bảo vệ invariant, không tải mọi quan hệ.
5. **Đo hiệu năng:** dùng query plan, tracing và benchmark có dữ liệu thực tế trước khi tối ưu.

Đừng loại bỏ mapper chỉ vì đoán rằng nó chậm. Hãy đo. Nếu cần tối ưu, vẫn giữ ranh giới: có thể dùng một projection adapter hiệu quả mà không buộc Domain import ORM.

## 16. Các phản ví dụ thường gặp

| Cách làm | Vấn đề | Hướng sửa |
| --- | --- | --- |
| Domain Entity kế thừa Prisma Model | Domain phụ thuộc ORM/lifecycle | Entity thuần, mapper ở adapter |
| Dùng Prisma row làm output API | Schema database trở thành API contract, dễ lộ cột | Response DTO allowlist |
| Ép status as EnrollmentStatus | Trạng thái lạ lọt vào Domain | Mapper kiểm tra enum tường minh |
| Number(bigint) không kiểm tra | Mất độ chính xác số tiền | Kiểm tra safe range hoặc Money type |
| NULL tự đổi thành 0 | Mất ý nghĩa “chưa có dữ liệu” | Quy định mapping null/default rõ |
| Domain chứa Prisma.TransactionClient | Chính sách phụ thuộc adapter | Unit of Work/transaction port |
| Mapper tự sửa dữ liệu sai để tạo Entity | Che giấu lỗi dữ liệu | Mapping error, migration hoặc repair có kiểm soát |
| Luôn map mọi query thành Entity | Nặng và sai mục đích read | Read Model/Projection |
| Database chỉ dựa vào validation ứng dụng | Ghi đồng thời có thể vi phạm invariant | Constraint/index/transaction ở DB |
| Đổi schema và xóa cột cũ ngay | Instance cũ/job nền bị lỗi | Expand-contract rollout |

## 17. Checklist review Persistence Mapping

- [ ] Domain Entity không import ORM, database driver, schema migration hoặc framework.
- [ ] Persistence Model được giữ trong adapter, không bị truyền nguyên vẹn ra API.
- [ ] Database Schema được quản lý qua migration có version và được kiểm tra.
- [ ] Mapper chuyển đổi trường, kiểu, enum, thời gian, tiền và null một cách tường minh.
- [ ] Dữ liệu persistence không hợp lệ hoặc trạng thái chưa hỗ trợ được xử lý rõ, không âm thầm đổi nghĩa.
- [ ] Domain invariant vẫn được kiểm tra ở cả create và restore.
- [ ] Projection chỉ tải trường cần thiết và có tenant/object scoping.
- [ ] Unique/check/foreign-key constraints bảo vệ toàn vẹn dữ liệu cần thiết.
- [ ] Version/transaction/concurrency được thiết kế theo hợp đồng, không lộ API ORM vào Domain.
- [ ] Read Model được dùng khi mục tiêu là báo cáo/truy vấn, không ép thành aggregate.
- [ ] Migration có chiến lược tương thích, backfill và rollback/forward-fix phù hợp.
- [ ] Có unit test Domain, mapper test, repository integration test và migration test.
- [ ] Hiệu năng được đo; không tải graph hoặc map Entity dư thừa.

## 18. Bài tập thực hành

Một hệ thống hiện tại dùng trực tiếp PrismaEnrollment trong Domain và trả object đó qua HTTP. Model có các trường:

~~~text
id, tenantId, learnerId, courseId, status,
tuitionAmount (BigInt), createdAt (DateTime),
confirmedAt (DateTime?), version, internalNotes
~~~

Nhóm muốn chuyển từ Prisma sang một SQL adapter khác, đổi cách lưu tiền và thêm trạng thái REFUNDED.

**Yêu cầu:**

1. Thiết kế Domain Entity Enrollment với invariant và hành vi confirm; giải thích trường nào là nghiệp vụ, trường nào chỉ phục vụ persistence.
2. Thiết kế Persistence Model phù hợp với BigInt/Date/version và Database Schema có unique/check constraints.
3. Viết mapper hai chiều; kiểm tra số tiền không mất chính xác, timestamp UTC và trạng thái không được hỗ trợ.
4. Viết Repository port ở Application, adapter hiện thực port và dùng optimistic concurrency.
5. Chỉ ra vì sao PrismaEnrollment không được trả trực tiếp qua HTTP và thiết kế một Response DTO allowlist.
6. Đề xuất migration cho trạng thái REFUNDED theo expand-contract, bao gồm code tương thích và backfill nếu cần.
7. Viết unit test cho Domain/mapper và integration test cho uniqueness, transaction, version conflict và migration.
8. Xác định những file cần thay khi chuyển Prisma sang SQL driver; giải thích vì sao Domain không nhất thiết phải đổi.
9. Phân tích một báo cáo tổng số tiền đã thu theo khóa học: có nên tải mọi Enrollment Entity rồi cộng tiền không, hay dùng read model/query projection?

**Gợi ý tự đánh giá:** Domain không biết BigInt, tên cột hoặc Prisma enum; mapper chuyển đổi rõ ràng; adapter thực thi constraint và concurrency; API chỉ trả DTO được phép. Khi thay cách lưu tiền, phải bảo toàn ý nghĩa và độ chính xác; khi thêm REFUNDED, cần thay đổi Domain nếu đó là trạng thái nghiệp vụ mới, đồng thời migration/mapper phải hỗ trợ rollout an toàn.

## 19. Tổng kết

**Tách Domain Entity, Persistence Model và Database Schema** giúp mỗi lớp được thiết kế theo mục tiêu riêng: Domain bảo vệ chính sách, Persistence Adapter chuyển đổi dữ liệu để lưu/tải, còn Database Schema bảo đảm tính toàn vẹn vật lý và hiệu năng truy vấn. Mapper là ranh giới chuyển đổi, không phải nơi chứa quy tắc nghiệp vụ hoặc âm thầm sửa dữ liệu hỏng.

Với **Dependency Rule**, Domain và Application không phụ thuộc ORM hay schema; adapter phụ thuộc vào port phía trong và chịu trách nhiệm mapping. Khi schema thay đổi, migration và mapper có thể thay mà không làm xáo trộn chính sách. Khi nghiệp vụ thay đổi, Entity/Use Case phải được cập nhật và kiểm thử tương ứng. Kết hợp unit test, contract/integration test, migration test và kiểm tra concurrency sẽ giúp hệ thống dễ thay đổi mà vẫn bảo vệ dữ liệu.
