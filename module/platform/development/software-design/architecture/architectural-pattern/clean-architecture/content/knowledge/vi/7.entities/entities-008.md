# Giữ entity độc lập với HTTP, cơ sở dữ liệu và vòng đời của framework

## 1. Mục tiêu của bài học

Trong Clean Architecture, **Entity** là nơi biểu diễn danh tính, trạng thái và các quy tắc nghiệp vụ cốt lõi cần được giữ đúng, bất kể người dùng thao tác qua web, ứng dụng di động hay một tiến trình chạy nền. Entity không nên buộc phải thay đổi khi đội phát triển đổi HTTP framework, thư viện ORM, hệ quản trị cơ sở dữ liệu hoặc cách tạo và hủy các đối tượng ở runtime.

Ví dụ, một bản đăng ký khóa học chỉ được chuyển từ **đang chờ** sang **đã xác nhận** nếu nó đang ở trạng thái hợp lệ. Quy tắc ấy vẫn đúng khi ứng dụng nhận yêu cầu bằng Express, NestJS hoặc message queue; cũng không phụ thuộc bản đăng ký được lưu bằng Prisma, TypeORM hay SQL trực tiếp.

Bài học tập trung trả lời năm câu hỏi:

1. Phân biệt **Domain Entity** với HTTP DTO, ORM model và đối tượng do framework quản lý như thế nào?
2. Đặt ranh giới ở đâu để mã Entity không phải import giao diện, cơ sở dữ liệu hoặc framework?
3. Làm sao thiết kế constructor/factory, hành vi và bất biến của Entity mà không lệ thuộc lifecycle hook?
4. Mapper, repository port, use case và composition root phối hợp thế nào để lưu và tải Entity?
5. Kiểm thử và kiểm tra phụ thuộc ra sao để xác nhận Entity thực sự độc lập?

Trong phạm vi nền tảng học tập, ta sẽ dùng tình huống **xác nhận đăng ký khóa học** để thiết kế một Entity có thể hoạt động bằng mã TypeScript thuần, rồi nối nó với HTTP và Prisma thông qua các lớp bên ngoài.

## 2. Phân biệt các đối tượng cùng mang tên “entity”

Trong tài liệu và thư viện lập trình, từ *entity* có thể mang những ý nghĩa khác nhau. Đây là nguyên nhân thường gặp của thiết kế dính ORM.

| Loại đối tượng | Trách nhiệm | Ví dụ | Có nên nằm trong Domain? |
| --- | --- | --- | --- |
| **Domain Entity** | Giữ danh tính, trạng thái và quy tắc nghiệp vụ xuyên các thao tác | Enrollment: đang chờ, được xác nhận; không xác nhận hai lần | Có |
| **Value Object** | Giá trị được xác định bởi nội dung, có thể chứa validation và hành vi | CourseId, Money, DateRange | Có, khi có ý nghĩa nghiệp vụ |
| **HTTP request/response DTO** | Dạng dữ liệu trao đổi qua một giao thức | JSON có trường enrollmentId, HTTP status 200 | Không; thuộc inbound adapter/presenter |
| **ORM entity / database record** | Phản ánh ánh xạ cột, quan hệ, key và cơ chế ORM | Model Enrollment của Prisma, class có @Entity của TypeORM | Không; thuộc persistence adapter |
| **Framework-managed object** | Đối tượng được container, request scope hoặc lifecycle runtime khởi tạo | Controller, provider, session, EntityManager | Không; thuộc lớp ngoài |

Một **Domain Entity** có thể mang mã định danh và trường dữ liệu giống một bản ghi cơ sở dữ liệu. Sự trùng nhau này không bắt buộc chúng là cùng một class. Domain quan tâm tới **ý nghĩa**, ORM quan tâm tới **lưu và tải**; khi cần, adapter ánh xạ giữa hai mô hình.

Entity cũng khác Use Case: Entity bảo vệ điều kiện nghiệp vụ của **một khái niệm hoặc cụm bất biến**; Use Case điều phối các bước nhằm đạt mục tiêu ứng dụng, chẳng hạn tìm bản đăng ký, xác nhận nó và yêu cầu lưu kết quả.

## 3. Dependency Rule áp dụng cho Entity

**Dependency Rule** yêu cầu phụ thuộc mã nguồn hướng về phần chứa chính sách ổn định hơn. Trong kiến trúc nhiều lớp, các công nghệ như web framework và ORM ở phía ngoài, còn Entity ở phía trong.

Trong sơ đồ sau, **A → B nghĩa là mã nguồn A được phép import hoặc tham chiếu B**. Đây là đồ thị phụ thuộc mã nguồn, không phải thứ tự lời gọi khi chạy.

~~~mermaid
flowchart TB
  subgraph OUT["Frameworks & Drivers"]
    BOOT["Composition Root"]
    EXPRESS["Express"]
    PRISMA["Prisma / Database"]
  end
  subgraph ADAPTER["Interface Adapters"]
    HTTP["ConfirmEnrollment HTTP Controller"]
    DB["PrismaEnrollmentRepository"]
  end
  subgraph APP["Application / Use Cases"]
    UC["ConfirmEnrollment"]
    PORT["EnrollmentRepository port"]
    CLOCK["Clock port"]
  end
  subgraph DOMAIN["Domain / Entities"]
    E["Enrollment Entity"]
    ERROR["DomainError"]
  end
  BOOT --> HTTP
  BOOT --> DB
  BOOT --> UC
  HTTP --> EXPRESS
  HTTP --> UC
  DB --> PRISMA
  DB --> PORT
  DB --> E
  UC --> PORT
  UC --> CLOCK
  UC --> E
  E --> ERROR
~~~

Để xác nhận đăng ký, Use Case có thể **gọi** phương thức trên repository port, còn đối tượng được inject thực tế là Prisma adapter. Điều này không có nghĩa Use Case hoặc Entity phải import class Prisma cụ thể. Hướng gọi lúc chạy và hướng phụ thuộc mã nguồn là hai vấn đề khác nhau; **Dependency Inversion** cho phép phần bên trong định nghĩa hợp đồng, còn lớp ngoài hiện thực hợp đồng đó.

Một Entity đúng ranh giới:

- **Có thể biết:** value object, domain error, chính sách nghiệp vụ khác ở cùng vùng, kiểu dữ liệu và thư viện thuần không ràng buộc hạ tầng.
- **Không nên biết:** Express Request/Response, HTTP status, JSON schema của API, ORM model, database connection, EntityManager, SDK ngoài, controller, dependency injection container và lifecycle hook riêng của framework.
- **Được phép nhận dữ liệu:** thời gian, trạng thái xác thực đã được diễn giải, giá trị đã kiểm tra hoặc kết quả từ dịch vụ khác dưới dạng dữ liệu nghiệp vụ phù hợp. Nó không cần biết cách dữ liệu được lấy.

Tính độc lập không có nghĩa Entity **không dùng được thư viện nào**. Một thư viện thuần có thể phù hợp nếu nó không bắt Domain phụ thuộc framework hoặc giao thức ngoài. Quyết định chọn thư viện vẫn phải cân nhắc độ ổn định và khả năng thay đổi, nhưng quy tắc quan trọng là không để chi tiết hạ tầng quyết định mô hình nghiệp vụ.

## 4. Ba dạng kết dính cần loại bỏ

### 4.1. Entity phụ thuộc HTTP

Ví dụ sai:

~~~ts
// domain/enrollment.ts — ví dụ VI PHẠM
import type { Request, Response } from "express";

export class Enrollment {
  confirm(req: Request, res: Response): void {
    if (req.body.status !== "PENDING") {
      res.status(409).json({ error: "INVALID_TRANSITION" });
      return;
    }
    res.status(200).json({ status: "CONFIRMED" });
  }
}
~~~

Lớp này biết cấu trúc Express request, quyết định HTTP status và trình bày JSON. Nếu chuyển sang CLI hoặc message consumer, nghiệp vụ bị buộc phải dựng request giả hoặc viết lại logic xác nhận.

**Ranh giới đúng:**

- HTTP controller tiếp nhận đường dẫn, header và request body; kiểm tra định dạng, xác thực ở biên và chuyển thành input thuần.
- Use Case tìm Entity và gọi hành vi nghiệp vụ.
- Entity trả trạng thái mới hoặc ném **Domain Error** chứa mã có ý nghĩa nghiệp vụ.
- Controller/presenter chuyển kết quả hoặc lỗi ứng dụng sang HTTP status và JSON; CLI adapter có thể chuyển chúng sang thông điệp khác.

HTTP 409, 404 và 200 là cách biểu diễn kết quả qua một giao thức. “Không thể xác nhận đăng ký đã xác nhận” là **quy tắc nghiệp vụ**. Hai thứ phải nằm ở những nơi khác nhau.

### 4.2. Entity phụ thuộc cơ sở dữ liệu hoặc ORM

Ví dụ sai:

~~~ts
// domain/enrollment.ts — ví dụ VI PHẠM
import { PrismaClient } from "@prisma/client";

export class Enrollment {
  constructor(private readonly prisma: PrismaClient) {}

  async confirm(id: string) {
    const row = await this.prisma.enrollment.findUnique({ where: { id } });
    if (!row) return null;
    return this.prisma.enrollment.update({
      where: { id },
      data: { status: "CONFIRMED" },
    });
  }
}
~~~

Lúc này Entity vừa áp đặt chính sách vừa trực tiếp truy vấn bảng. Muốn kiểm tra quy tắc xác nhận cần có Prisma client hoặc mock phức tạp; thay ORM có nguy cơ chạm vào mã nghiệp vụ. Một lỗi khác thường gặp là truyền trực tiếp model Prisma hoặc class TypeORM vào phương thức Domain, khiến Entity tham chiếu các kiểu dữ liệu do ORM sở hữu.

**Ranh giới đúng:** Application định nghĩa repository port theo nhu cầu use case; persistence adapter hiện thực port và chuyển đổi ORM record sang Domain Entity. Bản thân Entity không cần biết trường trong bảng có tên gì, dùng khóa ngoại nào hoặc transaction được mở bằng API nào.

Không phải mọi trường giống cột dữ liệu đều là phụ thuộc sai: một Domain Entity hoàn toàn có thể có **id, status, createdAt** nếu chúng là phần có ý nghĩa của nghiệp vụ. Phụ thuộc sai nằm ở việc dùng kiểu, annotation, phương thức hoặc vòng đời do ORM quy định.

### 4.3. Entity phụ thuộc vòng đời của framework

Framework có thể quản lý đối tượng theo **request scope**, **singleton**, **transaction scope**, **session** hoặc các callback như **onInit**, **beforeSave**, **onDestroy**. Nếu điều kiện nghiệp vụ chỉ được thực thi trong callback kỹ thuật đó, hành vi Entity sẽ thay đổi khi được dựng ở ngoài framework.

Ví dụ dễ phát sinh lỗi:

~~~ts
// Ví dụ VI PHẠM: quy tắc nghiệp vụ ẩn trong persistence hook
@Entity()
export class EnrollmentRecord {
  @Column()
  status!: string;

  @BeforeUpdate()
  ensureAllowedTransition() {
    // Chỉ chạy khi ORM kích hoạt đúng lifecycle hook.
  }
}
~~~

Đoạn mã mang tính minh họa, không đại diện cú pháp của mọi ORM. Vấn đề là **quy tắc chỉ được bảo vệ khi đi qua một cơ chế lưu trữ cụ thể**. Nếu có code sửa trực tiếp bản ghi, bulk update bỏ qua hook, test dựng object thuần hoặc thay framework, bất biến có thể bị bỏ qua.

Entity có thể có **vòng đời nghiệp vụ** như “đang chờ → đã xác nhận → đã hủy”. Vòng đời đó phải được diễn đạt bằng phương thức, trạng thái và quy tắc rõ ràng trong Domain. Nó khác hoàn toàn với **vòng đời kỹ thuật** của một request, ORM session hoặc dependency injection container.

**Nguyên tắc thực hành:** Entity không tự mở transaction, kết nối database, lấy request-scoped service, đăng ký handler framework, thực hiện HTTP call hoặc phụ thuộc callback của container để trở nên hợp lệ. Composition root và adapter ở lớp ngoài quản lý việc tạo/đóng các tài nguyên kỹ thuật đó.

## 5. Thiết kế một Domain Entity thuần TypeScript

Giả sử quy tắc đăng ký như sau:

1. Mỗi Enrollment có danh tính duy nhất, mã học viên, mã khóa học và thời điểm tạo.
2. Khi tạo mới, Enrollment có trạng thái **PENDING**.
3. Chỉ Enrollment ở trạng thái PENDING mới được xác nhận.
4. Sau khi xác nhận, phải có thời điểm xác nhận không sớm hơn thời điểm tạo.
5. Enrollment đã xác nhận không được xác nhận lần thứ hai.

Các quy tắc trên thuộc Domain; chúng không nhắc tới HTTP, ORM hay cách framework tạo object. Code dưới đây dùng factory để tạo mới, phương thức restore để khôi phục trạng thái đã lưu, và một hành vi nghiệp vụ trả về Entity mới.

### 5.1. Bản cài đặt Entity

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  studentId: string;
  courseId: string;
  status: EnrollmentStatus;
  createdAt: string;     // ISO-8601 UTC
  confirmedAt: string | null;
}>;

export class EnrollmentDomainError extends Error {
  constructor(
    public readonly code: "INVALID_ENROLLMENT" | "INVALID_TRANSITION",
  ) {
    super(code);
    this.name = "EnrollmentDomainError";
  }
}

function isoTime(value: Date): string {
  if (!(value instanceof Date) || Number.isNaN(value.getTime())) {
    throw new EnrollmentDomainError("INVALID_ENROLLMENT");
  }
  return value.toISOString();
}

function isCanonicalIsoTime(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const parsed = new Date(value);
  return !Number.isNaN(parsed.getTime()) &&
    parsed.toISOString() === value;
}

function nonBlank(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

export class Enrollment {
  private constructor(private readonly data: EnrollmentSnapshot) {}

  static create(
    id: string,
    studentId: string,
    courseId: string,
    now: Date,
  ): Enrollment {
    return Enrollment.restore({
      id,
      studentId,
      courseId,
      status: "PENDING",
      createdAt: isoTime(now),
      confirmedAt: null,
    });
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    if (
      !nonBlank(snapshot.id) ||
      !nonBlank(snapshot.studentId) ||
      !nonBlank(snapshot.courseId) ||
      !isCanonicalIsoTime(snapshot.createdAt)
    ) {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    if (snapshot.status === "PENDING") {
      if (snapshot.confirmedAt !== null) {
        throw new EnrollmentDomainError("INVALID_ENROLLMENT");
      }
    } else if (snapshot.status === "CONFIRMED") {
      if (
        !isCanonicalIsoTime(snapshot.confirmedAt) ||
        snapshot.confirmedAt < snapshot.createdAt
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

    return Enrollment.restore({
      ...this.data,
      status: "CONFIRMED",
      confirmedAt: isoTime(now),
    });
  }

  get id(): string {
    return this.data.id;
  }

  get status(): EnrollmentStatus {
    return this.data.status;
  }

  snapshot(): EnrollmentSnapshot {
    return { ...this.data };
  }
}
~~~

**Vì sao thiết kế này độc lập?**

- Entity chỉ sử dụng ngôn ngữ TypeScript và các kiểu dữ liệu thuần, không import Express, Prisma, container hoặc SDK ngoài.
- Factory **create** và phương thức **restore** cùng kiểm tra cấu trúc trạng thái hợp lệ. Việc tải từ database không tự động được miễn quy tắc Domain.
- Phương thức **confirm** bảo vệ chuyển trạng thái; không có lời gọi SQL và không trả HTTP response.
- Thời điểm được **truyền vào** thay vì Entity phải biết request, clock service hoặc lifecycle hook của framework.
- Trạng thái được đóng gói trong object riêng. Thay đổi tạo ra một instance mới; snapshot trả về một bản sao, giảm nguy cơ bên ngoài sửa trạng thái mà không qua hành vi Domain.

Ví dụ dùng timestamp ISO chuẩn hóa để tạo snapshot đơn giản, nhưng thiết kế khác có thể dùng Value Object thời gian. Trọng tâm không phải kiểu string hay Date, mà là **Entity sở hữu bất biến và không biết cách lấy thời gian hoặc lưu dữ liệu**.

Ở đây chỉ minh họa hai trạng thái. Nếu bổ sung hủy đăng ký, hoàn tiền, đặt chỗ hoặc giới hạn thời gian, cần bổ sung chính sách và hành vi phù hợp. Không nên lén bổ sung transition bằng cách cho adapter cập nhật trường status trực tiếp.

### 5.2. Create và restore có trách nhiệm khác nhau

**Create** đại diện cho việc bắt đầu một Entity mới theo chính sách hiện hành. Nó phải tạo một trạng thái ban đầu hợp lệ.

**Restore (rehydration)** phục hồi một Entity từ dữ liệu đã được lưu. Restore cần bảo đảm cấu trúc trạng thái không vi phạm các bất biến mà phần còn lại của ứng dụng dựa vào. Nếu phát hiện bản ghi cũ sai hoặc thiếu dữ liệu, adapter hoặc quá trình migration phải xử lý bằng một chiến lược được quyết định rõ; không được tự sửa tùy ý để đi qua validation.

Một điểm cần cân nhắc khi quy tắc thay đổi: dữ liệu lịch sử hợp lệ theo phiên bản trước có thể không còn thỏa điều kiện mới. Hệ thống cần kế hoạch migration, versioning hoặc một cơ chế diễn giải trạng thái cũ; không nên thay restore thành hàm chấp nhận mọi dữ liệu và bỏ qua bất biến.

## 6. Use Case sở hữu quy trình, Entity sở hữu bất biến

Use Case **ConfirmEnrollment** cần tìm Enrollment, gọi hành vi xác nhận và lưu trạng thái mới. Việc truy cập database là một *nhu cầu* của use case nhưng không phải việc Entity cần tự thực hiện.

### 6.1. Khai báo port ở phía Application

~~~ts
// src/application/ports.ts
import type { Enrollment } from "../domain/enrollment";

export interface EnrollmentRepository {
  findById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

export interface Clock {
  now(): Date;
}
~~~

Port định nghĩa khả năng theo ngôn ngữ nghiệp vụ. Nó không trả Prisma model, kết nối database hoặc transaction object. Cổng **Clock** cho phép điều khiển thời gian trong kiểm thử; bản triển khai tại composition root có thể sử dụng đồng hồ hệ thống.

### 6.2. Use Case điều phối hành vi

~~~ts
// src/application/confirm-enrollment.ts
import type { EnrollmentRepository, Clock } from "./ports";

export class EnrollmentNotFoundError extends Error {
  constructor() {
    super("ENROLLMENT_NOT_FOUND");
  }
}

export class ConfirmEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly clock: Clock,
  ) {}

  async execute(input: { enrollmentId: string }) {
    const enrollment = await this.enrollments.findById(input.enrollmentId);
    if (!enrollment) throw new EnrollmentNotFoundError();

    const confirmed = enrollment.confirm(this.clock.now());
    await this.enrollments.save(confirmed);

    return {
      enrollmentId: confirmed.id,
      status: confirmed.status,
    };
  }
}
~~~

Use Case quyết định **thứ tự thao tác** và kết quả ứng dụng. Entity quyết định **có được phép chuyển trạng thái hay không**. Cả hai không chứa HTTP status hay câu lệnh SQL.

Ví dụ rút gọn giả định định danh và quyền của người yêu cầu đã được kiểm tra ở ranh giới phù hợp. Sản phẩm thực tế phải kiểm soát quyền xác nhận, xác thực input và xử lý lỗi lưu trữ theo đặc tả nghiệp vụ.

## 7. Adapter chuyển đổi từ HTTP và database

### 7.1. HTTP controller chỉ chuyển dữ liệu

~~~ts
// src/adapters/http/confirm-enrollment-handler.ts
import type { Request, Response, NextFunction } from "express";
import type { ConfirmEnrollment } from "../../application/confirm-enrollment";

export function confirmEnrollmentHandler(useCase: ConfirmEnrollment) {
  return async (req: Request, res: Response, next: NextFunction) => {
    try {
      const result = await useCase.execute({
        enrollmentId: req.params.id,
      });
      res.status(200).json(result);
    } catch (error) {
      next(error);
    }
  };
}
~~~

Controller biết Express, nhưng Entity không biết controller. Middleware lỗi ở lớp HTTP có thể ánh xạ **ENROLLMENT_NOT_FOUND** thành HTTP 404 hoặc **INVALID_TRANSITION** thành HTTP 409. Với CLI adapter, cùng hai mã lỗi có thể được trình bày bằng thông báo văn bản. Những quyết định về giao thức không đi vào Domain.

### 7.2. Prisma adapter ánh xạ record sang Entity

Ví dụ giả định Prisma schema có model **enrollment** với các trường **id**, **studentId**, **courseId**, **status**, **createdAt** và **confirmedAt**. Adapter chuyển từ kiểu dữ liệu ORM sang snapshot Domain; không truyền raw record trực tiếp vào Use Case.

~~~ts
// src/adapters/db/prisma-enrollment-repository.ts
import type { PrismaClient } from "@prisma/client";
import { Enrollment } from "../../domain/enrollment";
import type { EnrollmentStatus } from "../../domain/enrollment";
import type { EnrollmentRepository } from "../../application/ports";

export class PrismaEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly db: PrismaClient) {}

  async findById(id: string): Promise<Enrollment | null> {
    const row = await this.db.enrollment.findUnique({ where: { id } });
    if (!row) return null;

    if (row.status !== "PENDING" && row.status !== "CONFIRMED") {
      throw new Error("UNSUPPORTED_PERSISTED_STATUS");
    }

    const status: EnrollmentStatus = row.status;
    return Enrollment.restore({
      id: row.id,
      studentId: row.studentId,
      courseId: row.courseId,
      status,
      createdAt: row.createdAt.toISOString(),
      confirmedAt: row.confirmedAt?.toISOString() ?? null,
    });
  }

  async save(enrollment: Enrollment): Promise<void> {
    const data = enrollment.snapshot();
    await this.db.enrollment.update({
      where: { id: data.id },
      data: {
        status: data.status,
        confirmedAt: data.confirmedAt === null
          ? null
          : new Date(data.confirmedAt),
      },
    });
  }
}
~~~

Adapter biết schema Prisma, kiểu Date của database, tên cột và cách cập nhật; Entity chỉ biết chính sách. Nếu đổi từ Prisma sang một repository dùng SQL trực tiếp, chỉ adapter và phần lắp ghép cần thay đổi **khi hợp đồng ứng dụng không đổi**.

**Giới hạn quan trọng của ví dụ:** Thao tác find → confirm → save ở trên chưa chống được hai request xác nhận cùng lúc. Trong ứng dụng thật, repository cần có cơ chế optimistic concurrency (version hoặc điều kiện status), locking/transaction phù hợp, hoặc thao tác cập nhật nguyên tử; nếu phát hiện xung đột, adapter phải chuyển lỗi kỹ thuật thành kết quả/lỗi ứng dụng được định nghĩa rõ. Domain bảo vệ quy tắc của một đối tượng trong bộ nhớ; database bảo vệ các cam kết nhất quán giữa các thao tác đồng thời.

Ngoài ra, repository ví dụ hiện thực **tải và cập nhật** Enrollment đã tồn tại. Quy trình tạo mới có thể có use case và phương thức repository khác; không cần ép mọi thao tác vào một phương thức save đa năng nếu điều đó khiến contract khó hiểu.

### 7.3. Composition root quản lý vòng đời kỹ thuật

~~~ts
// src/bootstrap/main.ts (minh họa phần lắp ghép)
const prisma = new PrismaClient();
const repository = new PrismaEnrollmentRepository(prisma);
const useCase = new ConfirmEnrollment(repository, {
  now: () => new Date(),
});

app.post(
  "/enrollments/:id/confirm",
  confirmEnrollmentHandler(useCase),
);

// Khi ứng dụng dừng, bootstrap chịu trách nhiệm đóng kết nối Prisma.
~~~

Đoạn mã rút gọn lược bỏ import, cấu hình ứng dụng và error middleware để nhấn mạnh việc lắp ghép. **Composition root** biết cả implementation lẫn abstraction, có thể quản lý scope, kết nối, cấu hình và shutdown. Entity vẫn là object nghiệp vụ thông thường: không có request scope, container token, callback khởi động/dừng hoặc service locator.

## 8. Kiểm thử để chứng minh tính độc lập

Một bằng chứng thực tế là kiểm thử Entity bằng cách khởi tạo object trong bộ nhớ, không khởi chạy Express, không tạo PrismaClient, không giả lập HTTP Request và không phụ thuộc vòng đời ORM.

### 8.1. Unit test bất biến của Entity

~~~ts
import { describe, expect, it } from "vitest";
import {
  Enrollment,
  EnrollmentDomainError,
} from "../src/domain/enrollment";

describe("Enrollment", () => {
  it("chỉ xác nhận bản đăng ký đang chờ", () => {
    const created = Enrollment.create(
      "enr-1", "student-1", "course-1",
      new Date("2026-01-01T10:00:00.000Z"),
    );

    const confirmed = created.confirm(
      new Date("2026-01-02T10:00:00.000Z"),
    );

    expect(created.status).toBe("PENDING");
    expect(confirmed.status).toBe("CONFIRMED");
    expect(confirmed.snapshot().confirmedAt).toBe(
      "2026-01-02T10:00:00.000Z",
    );
    expect(() => confirmed.confirm(new Date())).toThrow(
      EnrollmentDomainError,
    );
  });

  it("từ chối dữ liệu lưu trữ không nhất quán", () => {
    expect(() => Enrollment.restore({
      id: "enr-2",
      studentId: "student-1",
      courseId: "course-1",
      status: "CONFIRMED",
      createdAt: "2026-01-01T10:00:00.000Z",
      confirmedAt: null,
    })).toThrow(EnrollmentDomainError);
  });
});
~~~

Những kiểm thử này xác nhận quy tắc ngay khi Entity được gọi trực tiếp. Nếu bảo vệ trạng thái chỉ nằm trong hook **beforeUpdate** của ORM, bài kiểm thử sẽ không phát hiện hành vi đúng khi không có ORM. Việc test dễ dàng vì Domain không kéo theo các dependency bên ngoài.

### 8.2. Unit test Use Case bằng fake port

~~~ts
import { it, expect } from "vitest";
import { Enrollment } from "../src/domain/enrollment";
import { ConfirmEnrollment } from "../src/application/confirm-enrollment";

it("xác nhận đăng ký qua fake repository và fixed clock", async () => {
  const records = new Map<string, Enrollment>();
  records.set(
    "enr-1",
    Enrollment.create(
      "enr-1", "student-1", "course-1",
      new Date("2026-01-01T10:00:00.000Z"),
    ),
  );

  const useCase = new ConfirmEnrollment(
    {
      findById: async (id) => records.get(id) ?? null,
      save: async (value) => { records.set(value.id, value); },
    },
    { now: () => new Date("2026-01-02T10:00:00.000Z") },
  );

  const result = await useCase.execute({ enrollmentId: "enr-1" });
  expect(result.status).toBe("CONFIRMED");
  expect(records.get("enr-1")?.status).toBe("CONFIRMED");
});
~~~

Fake port cho thấy Use Case không cần biết repository nào được dùng ở production. Tuy nhiên, **unit test không chứng minh adapter đúng hợp đồng**. Integration test với cơ sở dữ liệu thật hoặc môi trường được kiểm soát cần xác nhận:

- Mapper khôi phục đúng Entity và phát hiện dữ liệu bất hợp lệ.
- Adapter xử lý trường hợp record không tồn tại, schema đổi hoặc transaction thất bại.
- Hai lời gọi xác nhận đồng thời không vô tình ghi đè trạng thái theo cách vi phạm chính sách.
- Lỗi framework/ORM được phân loại và trình bày ở ranh giới phù hợp.

## 9. Tái cấu trúc từ Active Record hoặc ORM Entity

Một hệ thống hiện có có thể có class ORM vừa chứa dữ liệu, vừa query và có cả phương thức nghiệp vụ. Việc tách Domain cần được thực hiện theo từng luồng thay đổi và vẫn bảo đảm hành vi người dùng.

**Trước khi tách:**

~~~text
HTTP Controller
  -> ORM Enrollment model
       -> load from DB
       -> mutate status
       -> beforeUpdate lifecycle hook
       -> save to DB
~~~

**Sau khi tách:**

~~~text
HTTP Controller -> ConfirmEnrollment Use Case
                        |                 ^
                        v                 |
                  Enrollment Domain       |
                        ^                 |
                        |                 |
                EnrollmentRepository port
                        ^
                        |
               Prisma Repository Adapter -> ORM / Database
~~~

Hình minh họa đường phối hợp; để kiểm tra Dependency Rule cần phân biệt luồng gọi với import: mã của Domain không import bất kỳ module adapter hay ORM nào, còn adapter tham chiếu port và Entity.

Quy trình tái cấu trúc gợi ý:

1. **Liệt kê bất biến** đang nằm trong controller, model, hook và stored procedure; xác định nguồn quy định và tác động khi chúng bị vi phạm.
2. **Viết bài kiểm thử hành vi hiện có** cho các luồng chính, đặc biệt là trạng thái không hợp lệ và khi nhiều request diễn ra đồng thời.
3. **Tạo Domain Entity thuần**, đưa quy tắc vào factory hoặc phương thức nghiệp vụ; định nghĩa rõ cách phục hồi dữ liệu cũ.
4. **Đặt repository port phía Application**, ghi rõ hợp đồng gồm cả tính nhất quán khi cần.
5. **Tạo mapper/adapter** biến ORM row thành Domain Entity và ngược lại.
6. **Đưa orchestration vào Use Case**, truyền Clock hoặc dữ liệu kỹ thuật đã chuẩn hóa qua boundary.
7. **Chuyển việc lắp ghép về composition root** và giữ HTTP/ORM lifecycle ở phía ngoài.
8. **Chạy unit và integration test**, kiểm tra lại import graph, transaction, idempotency và dữ liệu lịch sử.

Không nhất thiết xóa ngay toàn bộ ORM model. ORM model vẫn là cấu trúc hữu ích ở adapter; điều cần tránh là dùng nó làm lớp Domain hoặc công khai nó ra Use Case.

## 10. Những hiểu nhầm thường gặp

| Nhận định | Điều cần phân biệt |
| --- | --- |
| “Entity không được có id vì id đến từ database.” | Entity có thể có **danh tính nghiệp vụ**; không nên phụ thuộc cách DB sinh id hoặc metadata ORM. |
| “Đưa import ORM sang import type là đã độc lập.” | Một tham chiếu kiểu vẫn tạo coupling ở cấp mã nguồn/biên dịch. |
| “Có DTO là đủ, không cần Entity.” | DTO chuyên chở dữ liệu; Entity bảo vệ danh tính, trạng thái và bất biến. Các trường hợp CRUD đơn giản có thể không cần Domain Entity phức tạp. |
| “ORM entity có phương thức nghiệp vụ nên chính là Domain Entity.” | Nếu class phải import annotation/driver hoặc phụ thuộc hook của ORM, nó vẫn gắn với lớp ngoài. |
| “Không được truyền Date vào Entity.” | Có thể truyền thời gian như giá trị nghiệp vụ; tránh việc Entity tự tìm clock/container/framework để lấy thời gian. |
| “Dùng repository port là chống được mọi race condition.” | Port làm rõ contract; adapter và DB phải thực hiện transaction/locking/concurrency phù hợp. |
| “Bất kỳ callback nào trong Entity đều vi phạm.” | Callback hoặc hàm thuần của Domain có thể phù hợp; vấn đề là ràng buộc vào lifecycle và API của framework/ORM. |
| “Không có dependency framework nghĩa là entity chạy được mọi nơi.” | Tính độc lập về mã nguồn không tự giải quyết các khác biệt runtime, cơ chế lưu trữ hoặc triển khai. |

### Khi nào nên tách Domain Entity khỏi persistence model?

Đặc biệt có ích khi nghiệp vụ có **bất biến, chuyển trạng thái, nhiều kênh truy cập, nhiều cách lưu trữ hoặc nhiều nguồn dữ liệu**. Với một CRUD rất nhỏ, có thể dùng mô hình đơn giản và mapper mỏng; đừng tạo thêm tầng chỉ để có đủ tên thư mục. Dù chọn cách tối giản, hãy bảo vệ hướng phụ thuộc: nếu chính sách nghiệp vụ xuất hiện, nó phải được kiểm thử độc lập với framework.

## 11. Checklist đánh giá một Entity

Khi review một class được gọi là Entity, hãy lần lượt kiểm tra:

- [ ] Class có danh tính hoặc hành vi nghiệp vụ rõ ràng, không chỉ là bản sao của bảng database.
- [ ] Quy tắc trạng thái và chuyển trạng thái nằm trong Domain, có thể kiểm thử trực tiếp.
- [ ] Domain không import HTTP Request/Response, ORM entity, database client, SDK hoặc container framework.
- [ ] Entity không trả HTTP status, JSON response hoặc message transport-specific.
- [ ] Entity không cần onInit, beforeSave, afterLoad hay callback kỹ thuật để giữ bất biến.
- [ ] Thời gian, định danh và thông tin ngoài được truyền vào dưới dạng giá trị/hợp đồng phù hợp.
- [ ] Factory và restore không cho phép tạo object ở trạng thái tự mâu thuẫn.
- [ ] Mapping giữa ORM record, HTTP DTO và Domain object diễn ra tại adapter.
- [ ] Use Case điều phối qua port; composition root quản lý implementation và tài nguyên kỹ thuật.
- [ ] Có unit test Entity không cần database/framework và integration test cho persistence/concurrency.

## 12. Bài tập thực hành

Một đội phát triển có lớp **Enrollment** dùng decorator của ORM, chứa trường status, phương thức confirm(req, res) và callback beforeUpdate để từ chối xác nhận lần thứ hai. Lớp cũng tự gọi thư viện HTTP để lấy trạng thái của học viên từ một dịch vụ ngoài.

**Yêu cầu:**

1. Liệt kê từng phụ thuộc vào HTTP, ORM, vòng đời framework và dịch vụ ngoài. Vẽ sơ đồ phụ thuộc mã nguồn trước khi sửa.
2. Xác định những điều kiện là **bất biến của Enrollment** và những bước là **điều phối của Use Case**.
3. Thiết kế Domain Entity với hành vi confirm và lỗi Domain; không truyền Request, Response, Prisma Client hoặc SDK vào Entity.
4. Đề xuất repository port, student-status port và Clock (nếu cần) ở Application, cùng các adapter tương ứng.
5. Nêu cách xử lý bản ghi trạng thái không hợp lệ khi restore, hai lời gọi xác nhận đồng thời và trường hợp API hồ sơ bị timeout.
6. Viết unit test Entity bằng dữ liệu trong bộ nhớ; chỉ rõ những kiểm thử nào phải chạy ở tầng tích hợp.

**Gợi ý đối chiếu:** Lỗi “đã xác nhận thì không xác nhận lại” thuộc Domain. HTTP 409 là cách HTTP adapter trình bày lỗi đó. ORM callback có thể hỗ trợ ghi dữ liệu nhưng không nên là nơi duy nhất giữ quy tắc. Use Case quyết định khi nào cần hỏi dịch vụ học viên; adapter chịu trách nhiệm giao thức, timeout và ánh xạ response. Composition root lắp ghép chúng mà không làm Entity biết framework.

## 13. Tổng kết

Giữ Entity độc lập là một quyết định thiết kế mang lại khả năng thay đổi dài hạn: **quy tắc nghiệp vụ được bảo vệ bởi chính mô hình Domain**, trong khi HTTP, persistence, dependency injection và framework lifecycle nằm ở các lớp ngoài. Entity có vòng đời **nghiệp vụ** do chính sách quy định, nhưng không bị buộc sống trong vòng đời kỹ thuật của request, ORM session hay container.

Thực hành bằng cách viết Entity có bất biến rõ ràng, đưa nhu cầu dữ liệu qua repository port, chuyển đổi bằng adapter, quản lý tài nguyên trong composition root và kiểm thử Domain không cần framework. Đó là cách áp dụng Dependency Rule để phần chính sách ổn định nhất của hệ thống không phải thay đổi chỉ vì giao diện, cơ sở dữ liệu hoặc thư viện thực thi thay đổi.
