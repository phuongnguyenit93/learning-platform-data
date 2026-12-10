# Đặt interface tại phía sử dụng và implementation tại adapter hạ tầng

## 1. Vấn đề: ai nên sở hữu hợp đồng Repository và Gateway?

Giả sử một nền tảng học tập cần thực hiện Use Case **đăng ký khóa học**. Quy trình phải đọc thông tin khóa học, lấy tình trạng học viên từ một dịch vụ khác và ghi một đăng ký mới vào cơ sở dữ liệu. Cách triển khai nhanh thường là để Use Case trực tiếp gọi Prisma Client và một HTTP SDK:

~~~ts
// SAI: Use Case phụ thuộc trực tiếp vào công nghệ.
import { PrismaClient } from "@prisma/client";
import { StudentDirectorySdk } from "some-student-sdk";

export class EnrollLearner {
  constructor(
    private readonly db: PrismaClient,
    private readonly directory: StudentDirectorySdk,
  ) {}

  async execute(courseId: string, learnerId: string) {
    const course = await this.db.courseOffering.findUnique({
      where: { id: courseId },
    });
    const student = await this.directory.getStudent(learnerId);
    // Kiểm tra điều kiện rồi gọi trực tiếp ORM để ghi đăng ký.
  }
}
~~~

Khi chuyển từ Prisma sang một cơ chế lưu trữ khác hoặc đổi nhà cung cấp thông tin học viên, ta buộc phải chỉnh sửa lớp chứa quy trình nghiệp vụ. Hơn nữa, test Use Case phải tạo SDK, database hoặc các mock gắn với chi tiết công nghệ.

**Clean Architecture** giải quyết vấn đề bằng **Dependency Rule**: phụ thuộc mã nguồn hướng về phần chứa chính sách ổn định hơn. Vì Use Case là **bên cần** khả năng đọc/ghi và truy cập dữ liệu bên ngoài, **interface cần được định nghĩa ở phía sử dụng** (thường là Application), còn **implementation cụ thể đặt tại infrastructure adapter**. Adapter import và hiện thực hợp đồng ấy, không phải ngược lại.

Nguyên tắc cốt lõi:

> **Bên sử dụng quyết định mình cần điều gì. Bên cung cấp kỹ thuật quyết định đáp ứng điều đó bằng cách nào.**

Sau bài học, người học có thể:

1. Phân biệt **Repository**, **Gateway**, **port/interface**, **adapter** và **composition root**.
2. Giải thích vì sao một interface đặt sai package vẫn có thể vi phạm Dependency Rule.
3. Thiết kế hợp đồng theo ngôn ngữ của Use Case thay vì theo API của database hay SDK.
4. Triển khai Prisma Repository Adapter và HTTP Gateway Adapter bên ngoài Application.
5. Kiểm tra lỗi, tính nhất quán, idempotency, tenant scoping và khả năng thay thế implementation.
6. Viết unit test với fake port, integration/contract test cho adapter và kiểm tra import graph.

## 2. Repository, Gateway và port không phải một khái niệm

| Khái niệm | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Port** | Hợp đồng ở ranh giới do phía cần năng lực sở hữu | CourseCatalog, LearnerStandingGateway |
| **Repository** | Truy xuất và lưu mô hình nghiệp vụ hoặc aggregate theo nhu cầu ứng dụng | Tìm CourseOffering theo ID; giữ đăng ký duy nhất |
| **Gateway** | Trừu tượng hóa việc tương tác với một hệ thống/dịch vụ bên ngoài | Lấy tình trạng học viên từ dịch vụ quản lý tài khoản |
| **Adapter** | Implementation cụ thể đáp ứng port và chuyển đổi dữ liệu qua boundary | PrismaCourseCatalog, HttpLearnerStandingGateway |
| **Composition root** | Lắp các implementation vào đối tượng sử dụng chúng | Tạo Prisma Client, HTTP client và EnrollLearner |

**Repository không bắt buộc phải dùng SQL**, và Gateway không nhất thiết dùng HTTP. Repository có thể sử dụng in-memory storage hoặc dịch vụ lưu trữ từ xa; Gateway có thể gọi RPC hoặc message bus. Tên gọi nên phản ánh vai trò với Use Case, không phải bắt buộc một công nghệ.

Điểm chung là **Repository/Gateway interface là outbound port** khi Application cần đọc, ghi hoặc trao đổi với thế giới ngoài. Cả hai không nên công khai kết nối, transaction object, HTTP Response hay các kiểu dữ liệu nội bộ của SDK cho Use Case.

### 2.1. Port khác với implementation

Ví dụ, Application cần:

~~~ts
export interface CourseCatalog {
  findForTenant(
    courseId: string,
    tenantId: string,
  ): Promise<CourseOffering | null>;
}
~~~

Nó không cần biết bên ngoài có class PrismaCourseCatalog, SqlCourseCatalog hay FakeCourseCatalog. Những class ấy là **các implementation** đáp ứng cùng hợp đồng.

Chú ý: TypeScript interface chỉ mô tả **hình dạng ở compile time**; nó không tự tạo ra kiểm tra tenant, transaction hoặc cơ chế retry. Ngữ nghĩa hợp đồng phải được ghi rõ và kiểm thử ở adapter thật.

## 3. “Phía sử dụng” nghĩa là ở đâu?

Không nên hiểu “đặt interface tại phía sử dụng” là đặt nó cùng thư mục với mọi controller hoặc sao chép interface vào một nơi bất kỳ có chữ core. **Phía sử dụng** là phần bên trong chứa nhu cầu và chính sách cần được bảo vệ.

Trong trường hợp phổ biến:

~~~text
src/
├── domain/
│   ├── course-offering.ts
│   └── enrollment.ts
├── application/
│   ├── enroll-learner.ts
│   └── ports.ts                 <-- Hợp đồng do Use Case cần
├── adapters/
│   ├── db/
│   │   ├── prisma-course-catalog.ts
│   │   └── prisma-enrollment-store.ts
│   ├── external/
│   │   └── http-learner-standing-gateway.ts
│   └── http/
│       └── enrollment-controller.ts
└── bootstrap/
    └── main.ts                 <-- Composition root
~~~

- **Domain** chứa Entity, Value Object, invariant và policy cốt lõi.
- **Application** chứa Use Case và các interface cho năng lực nó cần ở bên ngoài.
- **Infrastructure Adapters** hiện thực interface, chuyển đổi dữ liệu và biết thư viện cụ thể.
- **Bootstrap** lắp các thành phần, cấp cấu hình/credentials và quản lý vòng đời kết nối.

Trong một số hệ thống, một **Domain service** thực sự cần một abstraction thuộc ngôn ngữ miền, chẳng hạn khả năng tính tỷ giá theo chính sách. Khi đó Domain có thể sở hữu hợp đồng tương ứng nếu sự phụ thuộc cần thiết cho một chính sách Domain và không mang chi tiết kỹ thuật. Tuy nhiên, **đừng đẩy mọi Repository vào Domain một cách máy móc** nếu chỉ Use Case cần chúng để điều phối I/O.

### 3.1. Interface đặt trong Infrastructure vẫn là phụ thuộc sai

~~~ts
// SAI: Application import contract từ package lớp ngoài.
import type {
  EnrollmentRepository,
} from "../infrastructure/database/enrollment-repository";

export class EnrollLearner {
  constructor(private readonly repo: EnrollmentRepository) {}
}
~~~

Ngay cả khi EnrollmentRepository là một interface TypeScript, Application vẫn import một package do Infrastructure sở hữu. Nếu xóa hoặc thay package hạ tầng, Application phải thay đổi import. Dùng **import type** không xóa đi sự phụ thuộc kiến trúc ở cấp mã nguồn/biên dịch.

Thiết kế đúng đặt interface ở **application/ports** hoặc một package **phía trong** do bên sử dụng sở hữu, rồi để implementation import interface đó:

~~~ts
// src/application/ports.ts
export interface EnrollmentStore {
  reserveIfAbsent(enrollment: Enrollment): Promise<ReservationResult>;
}

// src/adapters/db/prisma-enrollment-store.ts
import type { EnrollmentStore } from "../../application/ports";
export class PrismaEnrollmentStore implements EnrollmentStore {
  // Hiện thực bằng Prisma, nằm ngoài Application.
}
~~~

## 4. Sơ đồ Dependency Inversion

**Quy ước:** A → B nghĩa là **source code A phụ thuộc vào B**, không phải thứ tự gọi hàm khi chương trình đang chạy.

~~~mermaid
flowchart TB
  subgraph OUT["Lớp ngoài: Adapters / Frameworks"]
    HTTP["HTTP Controller"]
    PRISMA_C["PrismaCourseCatalog"]
    PRISMA_E["PrismaEnrollmentStore"]
    STUDENT_HTTP["HttpLearnerStandingGateway"]
    ROOT["Composition Root"]
    ORM["Prisma / Database"]
    REMOTE["Student Directory HTTP API"]
  end
  subgraph APPLICATION["Application: Use Cases + outbound ports"]
    USE["EnrollLearner"]
    CPORT["CourseCatalog interface"]
    EPORT["EnrollmentStore interface"]
    GPORT["LearnerStandingGateway interface"]
    TIME["Clock / IdGenerator interfaces"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["CourseOffering Entity"]
    ENROLLMENT["Enrollment Entity"]
    POLICY["EnrollmentPolicy"]
    STANDING["LearnerStanding type"]
  end
  HTTP --> USE
  USE --> CPORT
  USE --> EPORT
  USE --> GPORT
  USE --> TIME
  USE --> POLICY
  USE --> ENROLLMENT
  CPORT --> COURSE
  EPORT --> ENROLLMENT
  GPORT --> STANDING
  POLICY --> COURSE
  POLICY --> STANDING
  PRISMA_C --> CPORT
  PRISMA_C --> ORM
  PRISMA_E --> EPORT
  PRISMA_E --> ORM
  STUDENT_HTTP --> GPORT
  STUDENT_HTTP --> REMOTE
  ROOT --> HTTP
  ROOT --> USE
  ROOT --> PRISMA_C
  ROOT --> PRISMA_E
  ROOT --> STUDENT_HTTP
~~~

Một điểm dễ nhầm: Use Case **gọi** phương thức của Repository/Gateway trong lúc chạy và adapter thực tế thực hiện I/O. Nhưng Use Case **không import** implementation cụ thể; nó chỉ biết contract. Đó là **Dependency Inversion Principle** giúp tuân thủ **Dependency Rule**.

**Không có chuyện database phải “phụ thuộc runtime” vào Domain**. Sơ đồ trên nói về **tham chiếu mã nguồn**, không phải việc hệ quản trị cơ sở dữ liệu tự khởi tạo Domain object. Adapter là nơi chuyển record thành mô hình phía trong.

## 5. Thiết kế hợp đồng theo nhu cầu Use Case

Interface không nên chỉ là một lớp vỏ đổi tên Prisma Client. Cần bắt đầu từ mục tiêu nghiệp vụ.

### 5.1. Hợp đồng đúng cần trả lời gì?

| Câu hỏi thiết kế | Ví dụ cho Use Case đăng ký |
| --- | --- |
| Dữ liệu nào thực sự cần lấy? | CourseOffering trong tenant của học viên |
| Cần thao tác ghi nào? | Tạo một Enrollment nếu chưa tồn tại |
| Kết quả nào có ý nghĩa? | CREATED hoặc ALREADY_EXISTS kèm enrollmentId |
| Thế nào là “không tìm thấy”? | null ở port đọc, Use Case quyết định lỗi |
| Cần bảo đảm nhất quán nào? | Không có hai đăng ký cho cùng tenant/learner/course |
| Lỗi tích hợp nên biểu diễn ra sao? | DependencyUnavailable, không trả HTTP 503 từ port |
| Có phân vùng theo người dùng/tenant không? | Có; truy vấn phải nhận tenantId từ ngữ cảnh đáng tin |
| Thông tin nào không được lộ? | ORM row, SQL, connection string, HTTP access token |

### 5.2. Tránh interface chỉ phản chiếu CRUD kỹ thuật

~~~ts
// Dễ làm Use Case phụ thuộc ý niệm database hơn mức cần thiết.
interface GenericRepository<T> {
  findMany(where: Record<string, unknown>): Promise<T[]>;
  update(where: unknown, data: unknown): Promise<void>;
  rawQuery(sql: string): Promise<unknown>;
}
~~~

Một GenericRepository có thể hữu ích cho trường hợp CRUD đơn giản nếu thực sự không làm lộ công nghệ, nhưng các phương thức **rawQuery, where, include, transactionClient** thường là dấu hiệu giao diện đang lấy nhu cầu của ORM thay vì Use Case.

Với nghiệp vụ quan trọng, ưu tiên **hợp đồng hẹp và có ý nghĩa**:

~~~ts
interface EnrollmentStore {
  reserveIfAbsent(
    enrollment: Enrollment,
  ): Promise<ReservationResult>;
}
~~~

Tên reserveIfAbsent thể hiện ý định “không tạo trùng” rõ hơn một lệnh save không nói rõ ngữ nghĩa. Hợp đồng có thể quy định điều kiện duy nhất và kết quả mong đợi khi gọi đồng thời.

### 5.3. Interface Segregation và khả năng tái sử dụng

Không nhất thiết tạo một repository interface **khác tên nhưng giống hệt nhau** cho mỗi Use Case. Những use case có chung một nhu cầu và ngữ nghĩa có thể chia sẻ interface ổn định. Ngược lại, một interface EnrollmentRepository với 30 phương thức query/report/CRUD có thể làm nhiều Use Case phụ thuộc các thao tác không cần.

Hãy chọn mức hạt dựa trên **sự thay đổi độc lập của nhu cầu**, không chạy theo quy tắc “càng nhiều interface càng sạch”. Một query phục vụ báo cáo có thể cần **read model/port riêng** thay vì kéo mọi phép aggregate SQL vào repository của nghiệp vụ ghi danh.

## 6. Ví dụ xuyên suốt: đăng ký khóa học với dịch vụ học viên ngoài hệ thống

Quy tắc giả định:

1. Mỗi CourseOffering thuộc một tenant và có trạng thái nhận đăng ký.
2. Chỉ học viên có trạng thái **ACTIVE** mới được đăng ký.
3. Trạng thái học viên do Student Directory bên ngoài cung cấp; phản hồi lỗi hoặc timeout **không được mặc định thành ACTIVE**.
4. Không được tạo hai Enrollment cho cùng bộ ba **tenantId + learnerId + courseId**.
5. Enrollment mới bắt đầu ở trạng thái **PENDING**, dùng thời gian server đã được truyền vào.
6. Actor và tenant được lấy từ authentication boundary đã xác minh, không từ client JSON tự khai.

Ví dụ chọn Repository để đọc/ghi dữ liệu do ứng dụng sở hữu, Gateway để hỏi Student Directory bên ngoài. Tập trung là **vị trí interface và implementation**: Domain bảo vệ invariant, Use Case điều phối, Adapter thực hiện I/O.

## 7. Domain: chính sách không biết Prisma hoặc HTTP

### 7.1. CourseOffering và EnrollmentPolicy

~~~ts
// src/domain/course-offering.ts
export type LearnerStanding = "ACTIVE" | "SUSPENDED";

export type EnrollmentDomainErrorCode =
  | "INVALID_COURSE"
  | "COURSE_CLOSED"
  | "LEARNER_INELIGIBLE"
  | "INVALID_ENROLLMENT";

export class EnrollmentDomainError extends Error {
  constructor(public readonly code: EnrollmentDomainErrorCode) {
    super(code);
    this.name = "EnrollmentDomainError";
  }
}

export class CourseOffering {
  constructor(
    public readonly id: string,
    public readonly tenantId: string,
    private readonly registrationOpen: boolean,
  ) {
    if (
      typeof id !== "string" || !id.trim() ||
      typeof tenantId !== "string" || !tenantId.trim()
    ) {
      throw new EnrollmentDomainError("INVALID_COURSE");
    }
  }

  assertRegistrationOpen(): void {
    if (!this.registrationOpen) {
      throw new EnrollmentDomainError("COURSE_CLOSED");
    }
  }
}

export class EnrollmentPolicy {
  assertCanEnroll(
    course: CourseOffering,
    standing: LearnerStanding,
  ): void {
    course.assertRegistrationOpen();
    if (standing !== "ACTIVE") {
      throw new EnrollmentDomainError("LEARNER_INELIGIBLE");
    }
  }
}
~~~

CourseOffering giữ quy tắc mở/đóng của chính khóa học. EnrollmentPolicy kết hợp dữ kiện khóa học và tình trạng học viên để ra quyết định. **Chính sách nhận giá trị trạng thái đã chuẩn hóa** chứ không gọi HTTP client.

Nếu hệ thống có trạng thái VERIFIED, ON_HOLD hoặc EXPELLED, phải xác định chúng có nghĩa gì và sửa mô hình miền phù hợp. Không ánh xạ mọi trạng thái lạ thành ACTIVE để “cho chạy”.

### 7.2. Enrollment Entity

~~~ts
// src/domain/enrollment.ts
import { EnrollmentDomainError } from "./course-offering";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  status: "PENDING";
  createdAtIso: string;
}>;

export class Enrollment {
  private constructor(private readonly data: EnrollmentSnapshot) {}

  static create(input: {
    id: string;
    tenantId: string;
    learnerId: string;
    courseId: string;
    now: Date;
  }): Enrollment {
    if (
      typeof input.id !== "string" || !input.id.trim() ||
      typeof input.tenantId !== "string" || !input.tenantId.trim() ||
      typeof input.learnerId !== "string" || !input.learnerId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim() ||
      !(input.now instanceof Date) ||
      Number.isNaN(input.now.getTime())
    ) {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    return new Enrollment({
      id: input.id,
      tenantId: input.tenantId,
      learnerId: input.learnerId,
      courseId: input.courseId,
      status: "PENDING",
      createdAtIso: input.now.toISOString(),
    });
  }

  snapshot(): EnrollmentSnapshot {
    return { ...this.data };
  }
}
~~~

Entity không import kiểu dữ liệu Prisma, SQL driver, URL, SDK, framework DI hoặc HTTP Request. Ví dụ chỉ minh họa **tạo đăng ký mới**. Nếu cần tải lại Enrollment, hãy thiết kế restore có kiểm tra invariant; không bypass constructor rồi sửa trường private từ ORM.

## 8. Application sở hữu các Repository/Gateway interfaces

### 8.1. Khai báo outbound ports

~~~ts
// src/application/ports.ts
import type {
  CourseOffering,
  LearnerStanding,
} from "../domain/course-offering";
import type { Enrollment } from "../domain/enrollment";

export interface CourseCatalog {
  // Không trả khóa học của tenant khác.
  findForTenant(
    courseId: string,
    tenantId: string,
  ): Promise<CourseOffering | null>;
}

export type ReservationResult = Readonly<{
  outcome: "CREATED" | "ALREADY_EXISTS";
  enrollmentId: string;
}>;

export interface EnrollmentStore {
  /**
   * Tạo Enrollment nếu chưa có đăng ký cho bộ ba
   * (tenantId, learnerId, courseId); bảo đảm nguyên tử.
   * Nếu đã có, trả ID hiện có, không tạo bản ghi thứ hai.
   */
  reserveIfAbsent(enrollment: Enrollment): Promise<ReservationResult>;
}

export interface LearnerStandingGateway {
  /**
   * null nghĩa là học viên không tồn tại/không nhìn thấy.
   * Lỗi kết nối/timeout không được biến thành null hoặc ACTIVE.
   */
  getStanding(input: Readonly<{
    learnerId: string;
    tenantId: string;
  }>): Promise<LearnerStanding | null>;
}

export interface Clock {
  now(): Date;
}

export interface EnrollmentIdGenerator {
  nextEnrollmentId(): string;
}

export class DependencyUnavailable extends Error {
  constructor() {
    super("DEPENDENCY_UNAVAILABLE");
  }
}
~~~

**Vì sao interfaces này ở Application?** Use Case EnrollLearner là bên cần đọc khóa học, lấy trạng thái học viên và ghi đăng ký. Nó quyết định chữ ký và ý nghĩa thao tác. Prisma adapter hoặc HTTP adapter **không được sở hữu** contract mà Use Case phải import để hoạt động.

**Vì sao tách CourseCatalog, EnrollmentStore và LearnerStandingGateway?** Đây là ba năng lực có lý do thay đổi khác nhau. CourseCatalog và EnrollmentStore được thực hiện bằng persistence adapter; LearnerStandingGateway được thực hiện bằng external-service adapter. Cùng là outbound ports nhưng phạm vi kỹ thuật khác.

**Clock và EnrollmentIdGenerator** cũng là outbound abstractions nếu Application cần nguồn thời gian và sinh ID có thể kiểm soát trong test. Với ứng dụng rất nhỏ, chúng có thể là các hàm inject thay vì interface class, miễn không buộc Domain phụ thuộc framework.

### 8.2. Mô tả hợp đồng vượt ra ngoài TypeScript

| Port | Contract phải bảo đảm | Điều không nên lộ vào Application |
| --- | --- | --- |
| CourseCatalog | Đọc theo courseId và tenantId, trả null nếu không thuộc phạm vi | Prisma select/include, SQL row |
| EnrollmentStore | Tạo nguyên tử, không trùng bộ ba, trả ID tạo mới hoặc ID cũ | Unique constraint error code, transaction client |
| LearnerStandingGateway | Trạng thái đã chuẩn hóa, phân biệt không tồn tại với hệ thống không khả dụng | HTTP 404/503, raw JSON, access token |
| Clock | Thời gian với quy ước rõ ràng | API framework scheduler |
| EnrollmentIdGenerator | Sinh ID đúng định dạng và phạm vi duy nhất cần thiết | Implementation UUID library cụ thể |

Một interface chỉ chứa phương thức và kiểu dữ liệu **chưa đủ**. Nếu backend khác hiện thực reserveIfAbsent bằng hai câu lệnh **SELECT → INSERT** không nguyên tử, nó không tuân thủ hợp đồng dù TypeScript báo implement thành công.

## 9. Use Case chỉ dùng interface ở phía trong

~~~ts
// src/application/enroll-learner.ts
import {
  EnrollmentPolicy,
} from "../domain/course-offering";
import { Enrollment } from "../domain/enrollment";
import type {
  CourseCatalog,
  EnrollmentStore,
  LearnerStandingGateway,
  Clock,
  EnrollmentIdGenerator,
  ReservationResult,
} from "./ports";

export type EnrollLearnerInput = Readonly<{
  actor: Readonly<{
    learnerId: string;
    tenantId: string;
  }>;
  courseId: string;
}>;

export class EnrollmentApplicationError extends Error {
  constructor(
    public readonly code: "INVALID_INPUT" |
      "COURSE_NOT_FOUND" | "LEARNER_NOT_FOUND",
  ) {
    super(code);
  }
}

export class EnrollLearner {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly standings: LearnerStandingGateway,
    private readonly enrollments: EnrollmentStore,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdGenerator,
    private readonly policy: EnrollmentPolicy,
  ) {}

  async execute(input: EnrollLearnerInput): Promise<ReservationResult> {
    if (
      !input || !input.actor ||
      typeof input.actor.learnerId !== "string" ||
      !input.actor.learnerId.trim() ||
      typeof input.actor.tenantId !== "string" ||
      !input.actor.tenantId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim()
    ) {
      throw new EnrollmentApplicationError("INVALID_INPUT");
    }

    const course = await this.courses.findForTenant(
      input.courseId,
      input.actor.tenantId,
    );
    if (!course || course.tenantId !== input.actor.tenantId) {
      throw new EnrollmentApplicationError("COURSE_NOT_FOUND");
    }

    const standing = await this.standings.getStanding({
      learnerId: input.actor.learnerId,
      tenantId: input.actor.tenantId,
    });
    if (standing === null) {
      throw new EnrollmentApplicationError("LEARNER_NOT_FOUND");
    }

    this.policy.assertCanEnroll(course, standing);
    const enrollment = Enrollment.create({
      id: this.ids.nextEnrollmentId(),
      tenantId: input.actor.tenantId,
      learnerId: input.actor.learnerId,
      courseId: course.id,
      now: this.clock.now(),
    });

    return this.enrollments.reserveIfAbsent(enrollment);
  }
}
~~~

**Nhìn vào imports:** Use Case chỉ biết Domain và các port trong Application. Nó không import Prisma, HTTP client, connection, Express Controller hoặc dependency injection framework.

Use Case quyết định **thứ tự lấy dữ kiện → đánh giá chính sách → tạo Entity → yêu cầu lưu**. Domain quyết định khóa học có mở và học viên đủ điều kiện không. Adapters quyết định lấy dữ liệu/ghi như thế nào.

Ví dụ giả định **actor đã được xác thực** bởi inbound authentication boundary và use case chỉ cho đăng ký cho chính actor. Nếu một workflow cho phép nhân viên đăng ký thay học viên, phải có chính sách phân quyền cụ thể, không cho client tự thay learnerId qua body.

**Điểm cần thống nhất theo sản phẩm:** Use Case trên kiểm tra điều kiện trước khi trả ALREADY_EXISTS; khi khóa học đóng, một lời gọi lại có thể trả COURSE_CLOSED thay vì đăng ký cũ. Nếu yêu cầu nghiệp vụ là retry luôn trả bản ghi đã tồn tại ngay cả khi khóa học đổi trạng thái, cần thiết kế luồng tra cứu/khôi phục riêng hoặc đặt thứ tự kiểm tra cho đúng. Đừng để hành vi retry là hệ quả ngẫu nhiên của thứ tự gọi port.

## 10. Persistence adapters: hiện thực Repository bằng Prisma

Adapter nằm ở lớp ngoài. Nó có quyền import Prisma và interface của Application, nhưng không được đẩy Prisma Client hoặc ORM record vào Use Case.

### 10.1. PrismaCourseCatalog

Giả định schema có model courseOffering với các trường **id, tenantId, registrationOpen**.

~~~ts
// src/adapters/db/prisma-course-catalog.ts
import type { PrismaClient } from "@prisma/client";
import { CourseOffering } from "../../domain/course-offering";
import type { CourseCatalog } from "../../application/ports";

export class PrismaCourseCatalog implements CourseCatalog {
  constructor(private readonly db: PrismaClient) {}

  async findForTenant(
    courseId: string,
    tenantId: string,
  ): Promise<CourseOffering | null> {
    const row = await this.db.courseOffering.findFirst({
      where: { id: courseId, tenantId },
      select: {
        id: true,
        tenantId: true,
        registrationOpen: true,
      },
    });
    if (!row) return null;

    return new CourseOffering(
      row.id,
      row.tenantId,
      row.registrationOpen,
    );
  }
}
~~~

**Tại sao tìm theo cả tenantId?** Định danh khóa học đúng định dạng không chứng minh actor có quyền xem hay đăng ký khóa học đó. Adapter dùng **tenant scoping** trong truy vấn và trả null khi ngoài phạm vi; Application kiểm tra lại tenantId của Domain object như lớp phòng vệ.

**Tại sao map tường minh?** ORM row có thể chứa các cột quản trị, thời gian nội bộ hoặc token. Việc chọn projection tối thiểu giúp Domain chỉ nhận dữ liệu phù hợp, không bị phụ thuộc sơ đồ database.

### 10.2. PrismaEnrollmentStore và tính duy nhất

Giả định database có **unique constraint** trên bộ ba (tenantId, learnerId, courseId). Khi hai request đồng thời tạo đăng ký, một thao tác có thể thành công; thao tác còn lại phải trả kết quả tương đương **ALREADY_EXISTS** mà không tạo hàng thứ hai.

~~~ts
// src/adapters/db/prisma-enrollment-store.ts
import { Prisma } from "@prisma/client";
import type { PrismaClient } from "@prisma/client";
import type { Enrollment } from "../../domain/enrollment";
import type {
  EnrollmentStore,
  ReservationResult,
} from "../../application/ports";

function isBusinessKeyConflict(error: unknown): boolean {
  if (
    !(error instanceof Prisma.PrismaClientKnownRequestError) ||
    error.code !== "P2002"
  ) return false;

  // Minh họa provider trả tên các cột trong meta.target.
  const target = error.meta?.target;
  return Array.isArray(target) && target.length === 3 &&
    ["tenantId", "learnerId", "courseId"].every(
      (field) => target.includes(field),
    );
}

export class PrismaEnrollmentStore implements EnrollmentStore {
  constructor(private readonly db: PrismaClient) {}

  async reserveIfAbsent(
    enrollment: Enrollment,
  ): Promise<ReservationResult> {
    const data = enrollment.snapshot();
    try {
      await this.db.enrollment.create({
        data: {
          id: data.id,
          tenantId: data.tenantId,
          learnerId: data.learnerId,
          courseId: data.courseId,
          status: data.status,
          createdAt: new Date(data.createdAtIso),
        },
      });
      return { outcome: "CREATED", enrollmentId: data.id };
    } catch (error) {
      if (!isBusinessKeyConflict(error)) throw error;

      const existing = await this.db.enrollment.findFirst({
        where: {
          tenantId: data.tenantId,
          learnerId: data.learnerId,
          courseId: data.courseId,
        },
        select: { id: true },
      });
      if (!existing) {
        throw new Error("RESERVATION_CONFLICT_UNRESOLVED");
      }
      return {
        outcome: "ALREADY_EXISTS",
        enrollmentId: existing.id,
      };
    }
  }
}
~~~

**Điều phải hiểu đúng về ví dụ:**

- Tên model, schema Prisma và unique index là **giả định minh họa**. Phải xác nhận schema thật trước khi dùng.
- Một số provider báo constraint name dưới dạng string thay vì mảng tên cột. Hàm isBusinessKeyConflict cần được điều chỉnh theo provider; **không nên** coi mọi lỗi P2002 là “đã đăng ký”, vì có thể là trùng ID khác.
- Kết quả trùng bộ ba phụ thuộc unique constraint thực sự ở DB. Kiểm tra trong ứng dụng rồi mới INSERT mà không có bảo vệ nguyên tử là không đủ.
- Nếu record vừa gây xung đột bị xóa trước bước đọc lại, adapter cần chiến lược retry/transaction theo contract; ví dụ **không ngầm giả định** dữ liệu chắc chắn vẫn còn.
- Việc trả ID cũ là một **quyết định contract**. Có hệ thống cần kiểm tra trạng thái hoặc chính sách re-enroll riêng trước khi trả kết quả.

**Không bắt Domain Entity tự mở transaction.** Khi cần transaction cho nhiều thao tác, Application định nghĩa khả năng/ngữ nghĩa nhất quán phù hợp; adapter và database hiện thực transaction/isolation/locking. Chi tiết Prisma.TransactionClient không nên xuất hiện trong Domain.

## 11. Gateway adapter: hiện thực hợp đồng gọi dịch vụ bên ngoài

Giả sử Student Directory có HTTP endpoint trả JSON:

~~~json
{
  "standing": "ACTIVE"
}
~~~

Gateway phải chuyển dữ liệu API bên ngoài thành **LearnerStanding** mà Domain hiểu. Nó cũng phải phân biệt **học viên không tồn tại** với **dịch vụ không truy cập được**. Lỗi HTTP, timeout, JSON sai schema không được tự biến thành ACTIVE hoặc SUSPENDED.

~~~ts
// src/adapters/external/http-learner-standing-gateway.ts
import { z } from "zod";
import type {
  LearnerStandingGateway,
} from "../../application/ports";
import { DependencyUnavailable } from "../../application/ports";
import type { LearnerStanding } from "../../domain/course-offering";

const UpstreamStandingSchema = z.object({
  standing: z.enum(["ACTIVE", "SUSPENDED"]),
}).strict();

export class HttpLearnerStandingGateway
  implements LearnerStandingGateway {
  constructor(
    private readonly baseUrl: URL,
    private readonly serviceToken: string,
  ) {}

  async getStanding(input: {
    learnerId: string;
    tenantId: string;
  }): Promise<LearnerStanding | null> {
    const path = "learners/" +
      encodeURIComponent(input.learnerId) + "/standing";
    const url = new URL(path, this.baseUrl);

    try {
      const response = await fetch(url, {
        method: "GET",
        headers: {
          Authorization: "Bearer " + this.serviceToken,
          "X-Tenant-Id": input.tenantId,
        },
        signal: AbortSignal.timeout(3000),
      });

      if (response.status === 404) return null;
      if (!response.ok) throw new DependencyUnavailable();

      const raw: unknown = await response.json();
      const result = UpstreamStandingSchema.safeParse(raw);
      if (!result.success) throw new DependencyUnavailable();

      return result.data.standing;
    } catch (error) {
      if (error instanceof DependencyUnavailable) throw error;
      // Network, timeout, parse error: không mặc định học viên hợp lệ.
      throw new DependencyUnavailable();
    }
  }
}
~~~

Ví dụ dùng **fetch, AbortSignal.timeout và Zod** ở adapter, giả định runtime hỗ trợ các API đó. Endpoint, cơ chế xác thực và header phân vùng tenant chỉ mang tính minh họa, không đại diện cho một nhà cung cấp cụ thể.

**Quy tắc khi tích hợp thật:**

1. Base URL và token phải được cấp từ cấu hình **đã kiểm tra** ở composition root, không xây URL đích từ input client tùy ý.
2. Dịch vụ upstream phải **xác thực service token và thực thi tenant scoping thật**; một header tên X-Tenant-Id tự nó không bảo đảm phân quyền.
3. Response JSON phải được kiểm tra tại runtime; type assertion TypeScript không đủ để tin dữ liệu từ mạng.
4. Timeout, retry và circuit breaker phải tuân thủ ngân sách thời gian của Use Case. Không retry vô hạn.
5. Không log token, headers xác thực hoặc dữ liệu cá nhân không cần thiết.
6. Mã trạng thái từ upstream phải được ánh xạ theo **ngữ nghĩa API đã thỏa thuận**. Chỉ dùng 404 = không có học viên nếu hợp đồng upstream thực sự quy định như vậy.

Nếu đổi Student Directory sang gRPC, file HttpLearnerStandingGateway sẽ được thay bằng một adapter mới hiện thực **cùng LearnerStandingGateway** khi hợp đồng nghiệp vụ không đổi. Use Case và Domain vẫn không cần biết giao thức đã đổi.

## 12. Composition root kết nối mọi implementation

Phần bên ngoài được phép biết các class cụ thể để tạo đối tượng và inject chúng. Ví dụ bootstrap rút gọn:

~~~ts
// src/bootstrap/main.ts (minh họa lắp ghép, lược bỏ imports)
const prisma = new PrismaClient();
const studentServiceUrl = new URL(
  "https://student-directory.example/api/",
);
const token = loadRequiredSecret("STUDENT_DIRECTORY_TOKEN");

const enrollLearner = new EnrollLearner(
  new PrismaCourseCatalog(prisma),
  new HttpLearnerStandingGateway(studentServiceUrl, token),
  new PrismaEnrollmentStore(prisma),
  { now: () => new Date() },
  { nextEnrollmentId: () => crypto.randomUUID() },
  new EnrollmentPolicy(),
);

app.post(
  "/enrollments",
  verifiedAuthMiddleware,
  enrollLearnerController(enrollLearner),
);

// Bootstrap quản lý shutdown và đóng kết nối Prisma.
~~~

Các hàm loadRequiredSecret, verifiedAuthMiddleware và enrollLearnerController đại diện cho cấu hình/inbound adapter bên ngoài phạm vi ví dụ. Khi triển khai cần xác thực token/session, kiểm tra input DTO và truyền actor đã xác minh vào Use Case.

**Dependency Injection** là cơ chế truyền instance cụ thể vào constructor. **Dependency Inversion** là nguyên tắc quyết định hướng tham chiếu mã nguồn. Có DI container không đồng nghĩa tự động tuân thủ Clean Architecture nếu Application vẫn import implementation Prisma.

Trong một dự án dùng NestJS hoặc framework DI khác, các decorator và provider token nên ở lớp ngoài hoặc composition root phù hợp. Application vẫn chỉ cần những interface/contract thuộc phía trong.

## 13. Lỗi và bảo đảm khi qua boundary

Một hợp đồng tốt không chỉ ghi chữ ký mà còn phân loại sự cố để tránh biến trạng thái hạ tầng thành quyết định nghiệp vụ sai.

| Tình huống | Ý nghĩa | Nơi xử lý |
| --- | --- | --- |
| CourseCatalog trả null | Không có khóa học trong phạm vi tenant | Use Case tạo COURSE_NOT_FOUND |
| Student Directory trả trạng thái SUSPENDED | Học viên không đủ điều kiện | Domain policy quyết định LEARNER_INELIGIBLE |
| Student Directory trả 404 theo hợp đồng | Học viên không tồn tại/không nhìn thấy | Gateway trả null; Use Case tạo LEARNER_NOT_FOUND |
| Student Directory timeout/503/JSON lỗi | Không lấy được dữ liệu đáng tin | Gateway ném DependencyUnavailable; lớp ngoài ánh xạ 503 |
| EnrollmentStore tạo thành công | Ghi nhận đăng ký mới | Adapter trả CREATED |
| EnrollmentStore gặp unique conflict của bộ ba | Đăng ký nghiệp vụ đã có | Adapter tra cứu và trả ALREADY_EXISTS |
| EnrollmentStore gặp trùng ID kỹ thuật khác | Không phải “đã đăng ký” | Adapter không được nuốt lỗi |
| Database lỗi hoặc kết quả sau commit không chắc chắn | Trạng thái ghi có thể chưa biết | Cần cơ chế đối soát/retry theo key và quan sát vận hành |

### 13.1. Cần nói rõ tính nguyên tử và idempotency

Giả sử hai request cùng ghi danh:

~~~text
Request A                       Request B
   |                               |
đọc Course                      đọc Course
   |                               |
đọc Standing                    đọc Standing
   |                               |
reserveIfAbsent(...)            reserveIfAbsent(...)
   |                               |
DB unique constraint: chỉ một bản ghi cho tenant + learner + course
   |                               |
CREATED                         ALREADY_EXISTS
~~~

**Điều kiện duy nhất ở DB** là cơ chế kỹ thuật giúp hiện thực invariant “một đăng ký cho một cặp học viên/khóa trong tenant”. Nếu nghiệp vụ còn giới hạn số chỗ, phải thêm contract nhất quán bảo vệ capacity; unique constraint của đăng ký trùng không tự chống vượt số chỗ.

Idempotency còn có nghĩa **cùng một yêu cầu được gửi lại không tạo tác dụng phụ mới**. Nếu use case ghi bản đăng ký, phát event, gửi email hoặc thanh toán, cần xác định key, phạm vi và cơ chế lưu kết quả. Một Repository interface đơn giản không thể tự bảo đảm toàn bộ luồng qua nhiều hệ thống.

### 13.2. Khi nào cần một transaction port hoặc Unit of Work?

Nếu một Use Case phải cập nhật nhiều bảng trong **cùng nguồn dữ liệu** và cần commit nguyên tử, có thể định nghĩa một port với thao tác nghiệp vụ ghép lại hoặc một UnitOfWork/transaction abstraction ở phía Application. Adapter triển khai giao dịch cụ thể.

Không nên để Application nhận trực tiếp **Prisma.TransactionClient** rồi viết query trong callback: tuy đã dùng interface Repository, chi tiết ORM lại quay vào Use Case. Khi nhiều hệ thống độc lập cùng tham gia, local transaction không tự bao trùm HTTP API hoặc message broker; cần outbox, saga hoặc các cơ chế phục hồi tương xứng.

### 13.3. Dữ liệu bên ngoài là dữ kiện, không phải quyết định quyền

Trạng thái học viên do Gateway trả về là **một dữ kiện** để Domain đánh giá. Nếu Student Directory đã cho biết ACTIVE, điều đó không đồng nghĩa Course còn mở hay actor có quyền đăng ký khóa của tenant khác.

Authorization phải dựa trên actor đã xác thực, phạm vi dữ liệu và policy ứng dụng. Repository query cần scope theo tenant; Gateway không được tin learnerId/tenantId tùy ý từ body HTTP chưa được xác minh.

## 14. Kiểm thử từng phía của interface

### 14.1. Unit test Use Case bằng fake Repository/Gateway

~~~ts
// tests/application/enroll-learner.test.ts
import { describe, it, expect } from "vitest";
import { CourseOffering, EnrollmentPolicy } from
  "../../src/domain/course-offering";
import { EnrollLearner } from
  "../../src/application/enroll-learner";
import type { EnrollmentSnapshot } from
  "../../src/domain/enrollment";

describe("EnrollLearner", () => {
  it("chỉ dùng port và ghi Enrollment khi đủ điều kiện", async () => {
    const saved: EnrollmentSnapshot[] = [];
    const useCase = new EnrollLearner(
      {
        findForTenant: async () =>
          new CourseOffering("course-1", "school-1", true),
      },
      { getStanding: async () => "ACTIVE" },
      {
        reserveIfAbsent: async (enrollment) => {
          const data = enrollment.snapshot();
          saved.push(data);
          return { outcome: "CREATED", enrollmentId: data.id };
        },
      },
      { now: () => new Date("2026-01-15T10:00:00.000Z") },
      { nextEnrollmentId: () => "enr-1" },
      new EnrollmentPolicy(),
    );

    const result = await useCase.execute({
      actor: { learnerId: "learner-1", tenantId: "school-1" },
      courseId: "course-1",
    });

    expect(result).toEqual({
      outcome: "CREATED",
      enrollmentId: "enr-1",
    });
    expect(saved).toEqual([{
      id: "enr-1",
      tenantId: "school-1",
      learnerId: "learner-1",
      courseId: "course-1",
      status: "PENDING",
      createdAtIso: "2026-01-15T10:00:00.000Z",
    }]);
  });

  it("không ghi nếu học viên bị tạm đình chỉ", async () => {
    let writes = 0;
    const useCase = new EnrollLearner(
      {
        findForTenant: async () =>
          new CourseOffering("course-1", "school-1", true),
      },
      { getStanding: async () => "SUSPENDED" },
      {
        reserveIfAbsent: async () => {
          writes += 1;
          return { outcome: "CREATED", enrollmentId: "wrong" };
        },
      },
      { now: () => new Date() },
      { nextEnrollmentId: () => "enr-1" },
      new EnrollmentPolicy(),
    );

    await expect(useCase.execute({
      actor: { learnerId: "learner-1", tenantId: "school-1" },
      courseId: "course-1",
    })).rejects.toThrow("LEARNER_INELIGIBLE");
    expect(writes).toBe(0);
  });
});
~~~

Test Use Case không tạo PrismaClient, HTTP server hoặc request giả. Fake port cho phép chủ động tạo trạng thái **ACTIVE/SUSPENDED/không tồn tại/lỗi tích hợp** để kiểm tra trình tự và chính sách; Clock/IdGenerator giả giúp test lặp lại được.

### 14.2. Contract/integration test cho Prisma Repository

Với database kiểm thử, cần xác nhận:

1. findForTenant trả đúng CourseOffering cho tenant hợp lệ và null cho tenant khác.
2. Bản ghi không được ánh xạ thành raw ORM object trong Domain.
3. reserveIfAbsent với hai lời gọi đồng thời chỉ tạo **một** bản ghi.
4. Kết quả thứ hai trả đúng ID hiện có khi trùng bộ ba.
5. Trùng một unique key kỹ thuật khác **không** bị báo nhầm ALREADY_EXISTS.
6. Cách nhận dạng meta.target hoặc tên constraint hoạt động trên database/provider thực.
7. Giao dịch thất bại và lỗi truy cập được phân loại theo contract, không lộ SQL ra HTTP response.

### 14.3. Contract test cho HTTP Gateway

Sử dụng stub/mock server hoặc môi trường sandbox phù hợp để thử:

| Phản hồi upstream | Kết quả Gateway |
| --- | --- |
| 200 + {standing: ACTIVE} | ACTIVE |
| 200 + {standing: SUSPENDED} | SUSPENDED |
| 404 theo contract | null |
| 200 + standing lạ | DependencyUnavailable, không tự cho ACTIVE |
| 401/403/500/503 | Lỗi tích hợp phù hợp |
| Timeout/mất mạng/JSON sai | Lỗi tích hợp, không diễn giải là không đủ điều kiện |
| Request tới tenant khác | Gateway truyền context đúng; upstream phải bảo vệ quyền theo contract |

Các test cũng nên xác minh timeout và việc **không ghi token vào log**. Đừng dùng thông tin học viên thật hoặc credentials sản xuất để kiểm thử.

### 14.4. Kiểm tra kiến trúc trong CI

Một bộ rule đơn giản có thể mô tả như sau:

~~~text
domain/*                    KHÔNG import application/*, adapters/*, prisma, express
application/*               KHÔNG import adapters/*, prisma, http SDK
adapters/db/*               ĐƯỢC import application/ports và domain
adapters/external/*         ĐƯỢC import application/ports và SDK/fetch
bootstrap/*                 ĐƯỢC import và lắp các implementations
~~~

Có thể dùng ESLint import restriction, dependency-cruiser hoặc kiểm tra module boundaries theo stack. Một dự án compile TypeScript thành công chưa bảo đảm **Dependency Rule** được tuân thủ.

## 15. Phản ví dụ và cách sửa

| Phản ví dụ | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Application import PrismaEnrollmentRepository | Dính implementation hạ tầng | Application chỉ import EnrollmentStore port |
| Interface EnrollmentStore nằm trong infrastructure package | Phụ thuộc mã nguồn vẫn hướng ra ngoài | Chuyển hợp đồng tới Application/phía sử dụng |
| Interface có getPrismaClient hoặc beginPrismaTransaction | Rò rỉ API ORM qua boundary | Định nghĩa ngữ nghĩa lưu/transaction thuần |
| Gateway trả Response hoặc AxiosResponse | Use Case phải hiểu HTTP | Adapter parse và trả Domain/Application type |
| Repository trả ORM entity kèm decorator | Domain/Application phụ thuộc ORM model | Mapper chuyển row thành Entity/snapshot thuần |
| Mọi CRUD cùng dùng GenericRepository lớn | Phụ thuộc vào nhiều thao tác không cần | Hợp đồng nhỏ theo nhu cầu Use Case |
| Gateway biến timeout thành ACTIVE | Có thể ghi danh người chưa kiểm chứng | Phân biệt unavailable với kết quả nghiệp vụ |
| Check rồi insert không có DB constraint | Race condition gây đăng ký trùng | Unique constraint/atomic operation |
| Adapter đổi quy tắc “khóa học còn mở” | Chính sách bị đặt trong hạ tầng | Domain Entity/Policy quyết định |
| Có DI container nên không cần kiểm tra import | DI không tự đảo chiều mã nguồn | Kiểm tra package và import graph |

### 15.1. Đừng tạo interface chỉ để mock

Việc tạo interface có giá trị khi **Application cần bảo vệ mình khỏi một biến thể bên ngoài** hoặc muốn diễn đạt ranh giới có nghĩa. Một phép tính Domain thuần không cần interface chỉ để test. Một adapter có đúng một implementation vẫn có thể cần port vì đó là **chiều phụ thuộc và hợp đồng nghiệp vụ**; ngược lại, tạo hàng trăm abstraction không rõ nhu cầu sẽ làm hệ thống khó hiểu.

### 15.2. Dùng chung interface khi nào?

Nếu nhiều Use Case cần cùng thao tác **tìm CourseOffering trong tenant**, có thể chia sẻ CourseCatalog. Nếu một màn hình báo cáo cần truy vấn tổng hợp phức tạp khác hẳn, cân nhắc QueryPort riêng. Không nên bắt domain model dùng API báo cáo chỉ vì cả hai truy vấn chung một bảng.

## 16. Quy trình tái cấu trúc từ lớp nghiệp vụ dính ORM/SDK

1. **Chọn một Use Case cụ thể:** ví dụ EnrollLearner.
2. **Ghi lại mục tiêu, input/output, bất biến và ràng buộc nhất quán:** tenant, khóa học mở, trạng thái học viên, đăng ký duy nhất.
3. **Phân loại các dòng code:** quy tắc Domain, orchestration Application, truy vấn database, API ngoài, HTTP presentation.
4. **Viết hợp đồng theo nhu cầu Use Case:** CourseCatalog, EnrollmentStore, LearnerStandingGateway với kiểu thuần và cam kết rõ.
5. **Đặt hợp đồng tại Application/phía sử dụng**, không tại package Prisma/SDK.
6. **Tách invariant vào Entity/Domain policy**, không yêu cầu Domain tự mở kết nối.
7. **Sửa Use Case chỉ dùng ports**, thêm Clock/IdGenerator injection nếu cần kiểm thử xác định.
8. **Hiện thực adapters** có mapper, validation response, timeout, scoped query, unique constraints.
9. **Lắp ghép ở composition root**, không tạo concrete adapter trong Use Case.
10. **Viết test ở từng ranh giới:** Domain/Application unit tests; adapter contract/integration tests; concurrency/failure tests.
11. **Kiểm tra import graph** để chắc rằng không còn Application → Infrastructure.
12. **Thử thay adapter bằng fake hoặc implementation khác** để xác nhận hợp đồng giữ nguyên ngữ nghĩa.

Tái cấu trúc không nhất thiết phải thay ORM hoặc hệ thống dữ liệu thực. Mục tiêu là **tách lý do thay đổi**: thay schema/SDK chỉ ảnh hưởng adapter và wiring khi hợp đồng nghiệp vụ không đổi; đổi chính sách chỉ ảnh hưởng Domain/Application và test liên quan.

## 17. Checklist khi review Repository và Gateway

- [ ] Interface được sở hữu bởi phần **cần hành vi** (thường là Application), không phải bởi implementation hạ tầng.
- [ ] Tên port phản ánh năng lực nghiệp vụ, không phản chiếu class SDK/ORM.
- [ ] Input/output của port chỉ gồm kiểu thuộc Domain/Application; không lộ Prisma row hoặc HTTP Response.
- [ ] Repository được định nghĩa theo nhu cầu dùng, không chứa raw SQL/query builder trong contract.
- [ ] Gateway chuẩn hóa response ngoài, phân biệt thiếu dữ liệu, từ chối nghiệp vụ và lỗi tích hợp.
- [ ] Use Case import interface, không import PrismaClient hoặc HTTP SDK.
- [ ] Adapter import/implement interface phía trong và chuyển đổi dữ liệu tường minh.
- [ ] Truy vấn có tenant/object scoping, không tin ID tự khai từ client khi quyết định quyền.
- [ ] Uniqueness, concurrency, transaction và idempotency được nêu trong hợp đồng và kiểm thử thật.
- [ ] Lỗi database/provider không bị tự ý đổi thành kết quả Domain hợp lệ.
- [ ] Credentials/config và resource lifecycle do composition root/adapter quản lý.
- [ ] Có unit test Use Case bằng fake ports và contract/integration test adapter.
- [ ] Có kiểm tra Dependency Rule bằng lint hoặc architecture test.

## 18. Bài tập thực hành

Một lớp EnrollmentService đang import trực tiếp PrismaClient và StudentApiClient. Lớp này dùng findUnique để đọc khóa học, gọi HTTP getStudent, rồi kiểm tra số chỗ trống và tạo đăng ký. Nhóm muốn thay Student API bằng một hệ thống khác và mở thêm giao diện CLI.

**Yêu cầu:**

1. Vẽ **hướng import trước/sau** khi áp dụng Dependency Inversion; ghi rõ quy ước A → B.
2. Thiết kế CourseCatalog, EnrollmentStore và LearnerStandingGateway theo **nhu cầu của EnrollLearner**, không theo API Prisma/Student SDK.
3. Đặt từng interface và implementation vào đúng module; giải thích vì sao import type từ infrastructure vẫn sai khi Application sở hữu nghiệp vụ.
4. Viết Use Case chỉ nhận các interface qua constructor; chỉ ra vị trí Domain policy kiểm tra khóa học mở và tình trạng học viên.
5. Viết adapter chuyển một bản ghi Prisma thành CourseOffering, với điều kiện tenant scoping.
6. Đề xuất contract và cơ chế bảo vệ tính nguyên tử khi hai request cùng đăng ký; giải thích vì sao **SELECT → INSERT** không đủ.
7. Trình bày cách Gateway xử lý 404, 503, timeout và JSON sai, không tự suy ra ACTIVE.
8. Viết unit test bằng fake ports; chỉ ra các integration/contract tests cần thực hiện để xác minh unique constraint, mapper và upstream error semantics.
9. Xác định điều gì phải thay đổi khi đổi Prisma sang SQL driver khác, Student Directory sang gRPC, hoặc HTTP Controller sang CLI.
10. Thêm quy tắc “không vượt sức chứa khóa học”: chỉ rõ thay đổi nào thuộc Domain và hợp đồng nhất quán nào phải bổ sung ở Repository/transaction adapter.

**Gợi ý đánh giá:** nếu Use Case chỉ biết CourseCatalog, EnrollmentStore và LearnerStandingGateway, nó vẫn chạy được với fake trong bộ nhớ. Nếu thay nhà cung cấp Student Directory, chỉnh Gateway adapter và composition root là chủ yếu. Nếu đổi quy tắc đủ điều kiện, chỉnh Domain policy chứ không đưa thuật toán vào HTTP client. Không có bảo đảm hạ tầng nào chỉ được tuyên bố bằng interface mà thiếu kiểm thử.

## 19. Tổng kết

**Đặt interface tại phía sử dụng** nghĩa là để Use Case/Domain sở hữu những hợp đồng cần thiết cho chính sách của mình, trong khi **implementation nằm tại adapter hạ tầng**. Repository và Gateway đều có thể là outbound ports: Repository diễn đạt nhu cầu đọc/ghi mô hình nghiệp vụ; Gateway diễn đạt nhu cầu trao đổi với hệ thống ngoài. Adapter hiện thực cách truy vấn, gọi mạng, ánh xạ dữ liệu, xử lý lỗi và bảo đảm kỹ thuật.

Khi Dependency Rule được giữ đúng, thay giao diện, database hoặc framework không buộc viết lại chính sách nghiệp vụ. Thiết kế có giá trị khi hợp đồng vừa **nhỏ, rõ nghĩa, độc lập công nghệ**, vừa mô tả các bảo đảm thực tế như tenant scoping, transaction, uniqueness và lỗi tích hợp. Unit test ở phía sử dụng và contract/integration test ở phía implementation cùng chứng minh ranh giới đó hoạt động như dự kiến.
