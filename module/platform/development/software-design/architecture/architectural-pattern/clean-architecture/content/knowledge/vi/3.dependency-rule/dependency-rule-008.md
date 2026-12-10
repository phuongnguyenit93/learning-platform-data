# Đọc và kiểm tra sơ đồ phụ thuộc với ví dụ đúng và sai Dependency Rule

## 1. Mục tiêu khi đọc một sơ đồ phụ thuộc

Trong Clean Architecture, **Dependency Rule** quy định mã nguồn ở lớp trong chỉ được phụ thuộc vào các chính sách và abstraction ở cùng lớp hoặc lớp bên trong. Mã nguồn ở lớp trong không được biết tên, kiểu dữ liệu, API hay chi tiết triển khai của lớp ngoài như giao diện web, framework, ORM, cơ sở dữ liệu và dịch vụ của nhà cung cấp.

Khi đọc sơ đồ, câu hỏi quan trọng nhất là: **mũi tên đang mô tả điều gì?** Một sơ đồ có thể mô tả lời gọi lúc chạy, luồng dữ liệu, quan hệ triển khai interface hoặc quan hệ import trong mã nguồn. Những quan hệ này có thể có hướng khác nhau. Dependency Rule áp dụng trực tiếp cho **hướng phụ thuộc mã nguồn**, vì vậy không thể kết luận kiến trúc đúng chỉ bằng cách nhìn thứ tự các bước xử lý request.

Sau bài học, người đọc có thể:

- Xác định lớp và ranh giới của từng thành phần trên sơ đồ.
- Đọc mũi tên theo đúng quy ước, phân biệt phụ thuộc mã nguồn với lời gọi lúc chạy.
- Nhận ra cạnh phụ thuộc đi từ lớp trong ra lớp ngoài.
- Đề xuất cách đảo chiều phụ thuộc bằng port/interface và adapter.
- Đối chiếu sơ đồ với import, package và cách khởi tạo thực tế trong repository.

## 2. Nhắc lại các vòng kiến trúc

Một cách trình bày Clean Architecture thường chia hệ thống thành bốn vùng. Tên gọi có thể khác nhau giữa các dự án, nhưng ý nghĩa về hướng phụ thuộc vẫn giữ nguyên.

| Vùng | Nội dung | Ví dụ |
| --- | --- | --- |
| **Entities** | Chính sách nghiệp vụ cốt lõi và các bất biến có tính ổn định cao | `Course`, `Enrollment`, quy tắc đăng ký hợp lệ |
| **Use Cases** | Quy trình ứng dụng, điều phối nghiệp vụ và các port mà quy trình cần | `EnrollStudent`, `EnrollmentRepository` |
| **Interface Adapters** | Chuyển đổi dữ liệu giữa mô hình bên trong với giao diện hoặc hệ thống ngoài | Controller trung lập framework, presenter, mapper |
| **Frameworks & Drivers** | Công nghệ và chi tiết triển khai ở rìa hệ thống | Express, Prisma, PostgreSQL driver, HTTP SDK |

Dependency Rule có thể ghi ngắn gọn như sau:

```text
Frameworks & Drivers  ───────┐
Interface Adapters   ────────┼──> Use Cases ───> Entities
                             │
Mũi tên phụ thuộc mã nguồn hướng vào trong.
```

Các vòng không bắt buộc phải là bốn thư mục hoặc bốn project riêng. Một ứng dụng nhỏ có thể tổ chức bằng module; một hệ thống lớn có thể chia package. Điều cần giữ là **một module bên trong không import module triển khai nằm ở bên ngoài**.

## 3. Quy ước đọc mũi tên

Trong các sơ đồ của bài này, quy ước thống nhất là:

> `A → B` nghĩa là mã nguồn của thành phần A phụ thuộc vào, import, tham chiếu kiểu hoặc cần hợp đồng do thành phần B cung cấp.

Ví dụ, `EnrollStudent → EnrollmentRepository` nghĩa là use case biết abstraction `EnrollmentRepository`. Nếu `PrismaEnrollmentRepository` triển khai interface đó, ta biểu diễn `PrismaEnrollmentRepository → EnrollmentRepository`. Cả hai cùng phụ thuộc vào hợp đồng phía trong; use case không cần biết class Prisma cụ thể.

Một số sơ đồ UML hoặc sơ đồ kiến trúc dùng đầu mũi tên theo quy ước khác. Khi đọc tài liệu của dự án, hãy tìm chú giải (legend) trước khi suy luận. Không nên mặc định rằng mọi mũi tên đều có nghĩa là “gọi hàm”.

### 3.1. Phụ thuộc mã nguồn và luồng gọi lúc chạy

Giả sử request đăng ký khóa học được xử lý qua controller, use case và repository. Ở cấp mã nguồn:

- Controller phụ thuộc vào use case.
- Use case phụ thuộc vào interface `EnrollmentRepository`.
- Repository adapter phụ thuộc vào interface đó để triển khai nó.
- Adapter phụ thuộc vào thư viện ORM hoặc driver để truy cập dữ liệu.

Ở thời điểm chạy, lời gọi có thể đi theo chiều khác: controller gọi use case; use case gọi phương thức qua tham chiếu có kiểu interface; đối tượng thực thi thực tế là repository adapter đã được truyền vào lúc khởi tạo. Cơ chế đa hình và dependency injection cho phép lời gọi đi tới adapter mà không làm use case import adapter.

```mermaid
sequenceDiagram
    participant Route as HTTP Route
    participant Controller as Controller Adapter
    participant UseCase as EnrollStudent
    participant Adapter as Injected Prisma Adapter
    Route->>Controller: handle(input)
    Controller->>UseCase: execute(input)
    UseCase->>Adapter: save(enrollment) qua EnrollmentRepository
    Note over UseCase,Adapter: Use case chỉ biết kiểu port; object lúc chạy là adapter
    Adapter-->>UseCase: kết quả lưu
    UseCase-->>Controller: output
    Controller-->>Route: response data
```

Sơ đồ sequence mô tả **luồng tương tác lúc chạy**. Nó không có nghĩa use case import `PrismaEnrollmentRepository`. Muốn kiểm tra Dependency Rule, hãy xem thêm sơ đồ module/import.

### 3.2. Import kiểu dữ liệu vẫn là phụ thuộc

Trong TypeScript, `import type` có thể bị loại khỏi JavaScript được sinh ra, nhưng mã nguồn vẫn phải biết module định nghĩa kiểu đó. Vì vậy, nếu Domain viết `import type { PrismaCourse } from "@prisma/client"`, nó vẫn bị gắn với mô hình dữ liệu của Prisma về mặt thiết kế và biên dịch. Chuyển sang `import type` không tự sửa được một phụ thuộc kiến trúc đi sai hướng.

Tương tự, annotation, decorator, generic constraint, class kế thừa, package dependency, dynamic import hoặc chuỗi tên class trong cấu hình DI đều có thể tạo ra sự gắn kết với lớp ngoài. Hãy xem cả các dạng tham chiếu này khi review, không chỉ tìm câu lệnh `import` thông thường.

## 4. Ví dụ sơ đồ đúng Dependency Rule

Xét chức năng đăng ký học viên vào khóa học. Use case cần lưu một bản đăng ký. Nó khai báo port `EnrollmentRepository`; adapter dùng Prisma hiện thực port đó. HTTP route nhận request, controller chuyển dữ liệu sang input của use case. Composition root khởi tạo và nối các implementation cụ thể.

Trong sơ đồ sau, **mỗi mũi tên là phụ thuộc mã nguồn** theo quy ước của bài:

```mermaid
flowchart TB
  subgraph OUT["Frameworks & Drivers — lớp ngoài"]
    ROOT["Composition Root"]
    ROUTE["Express Route"]
    EXPRESS["Express Framework"]
    DBADAPTER["Prisma Enrollment Adapter"]
    PRISMA["Prisma / Database Driver"]
  end
  subgraph ADAPTERS["Interface Adapters"]
    CONTROLLER["Enrollment Controller"]
  end
  subgraph APP["Use Cases"]
    UC["EnrollStudent"]
    PORT["EnrollmentRepository port"]
  end
  subgraph DOMAIN["Entities"]
    ENTITY["Enrollment"]
  end
  ROOT --> ROUTE
  ROOT --> DBADAPTER
  ROOT --> UC
  ROUTE --> EXPRESS
  ROUTE --> CONTROLLER
  CONTROLLER --> UC
  DBADAPTER --> PRISMA
  DBADAPTER --> PORT
  UC --> PORT
  UC --> ENTITY
  PORT --> ENTITY
```

Đọc sơ đồ từ các thành phần cụ thể ở ngoài vào trong:

1. `Express Route` biết Express và gọi `Enrollment Controller`.
2. `Enrollment Controller` biết input/output của `EnrollStudent` để chuyển đổi dữ liệu.
3. `EnrollStudent` biết `EnrollmentRepository` và `Enrollment`, nhưng không biết Prisma.
4. `Prisma Enrollment Adapter` biết Prisma để lưu dữ liệu, đồng thời biết port phía Application để triển khai đúng hợp đồng.
5. `Composition Root` biết các class cụ thể và quyết định dùng implementation nào. Nó là điểm lắp ghép nên được phép tham chiếu nhiều vùng.

Không có mũi tên từ `Entities` hoặc `Use Cases` quay ra `Frameworks & Drivers`. Nếu thay Express hoặc Prisma, phần kết nối và adapter tương ứng có thể thay đổi mà không bắt buộc sửa quy tắc đăng ký trong use case.

### 4.1. Đối chiếu với mã nguồn

Port được khai báo ở phía trong, bằng ngôn ngữ của ứng dụng:

```ts
// application/enrollment-repository.ts
import type { Enrollment } from "../domain/enrollment";

export interface EnrollmentRepository {
  save(enrollment: Enrollment): Promise<void>;
}
```

Use case chỉ nhận port qua constructor:

```ts
// application/enroll-student.ts
import type { Enrollment } from "../domain/enrollment";
import type { EnrollmentRepository } from "./enrollment-repository";

export class EnrollStudent {
  constructor(private readonly repository: EnrollmentRepository) {}

  async execute(input: { courseId: string; studentId: string }): Promise<Enrollment> {
    const enrollment: Enrollment = {
      courseId: input.courseId,
      studentId: input.studentId,
      enrolledAt: new Date(),
    };
    await this.repository.save(enrollment);
    return enrollment;
  }
}
```

Adapter ở phía ngoài hiện thực port và tự xử lý chi tiết ORM:

```ts
// adapters/prisma-enrollment-repository.ts
import type { PrismaClient } from "@prisma/client";
import type { Enrollment } from "../domain/enrollment";
import type { EnrollmentRepository } from "../application/enrollment-repository";

export class PrismaEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly prisma: PrismaClient) {}

  async save(enrollment: Enrollment): Promise<void> {
    await this.prisma.enrollment.create({
      data: {
        courseId: enrollment.courseId,
        studentId: enrollment.studentId,
        enrolledAt: enrollment.enrolledAt,
      },
    });
  }
}
```

Đoạn mã trên minh họa hướng import. Trong hệ thống thật, adapter thường cần mapper để chuyển Domain object thành dữ liệu persistence, nhất là khi schema ORM có cấu trúc khác entity. Đồng hồ (`Clock`) cũng có thể được đưa qua port nếu use case cần thời gian xác định để kiểm thử; ví dụ rút gọn ở trên dùng `new Date()` để tập trung vào hướng phụ thuộc.

## 5. Ví dụ sơ đồ sai Dependency Rule

Một thiết kế sai thường xuất hiện khi use case tự tạo repository cụ thể hoặc nhận trực tiếp kiểu dữ liệu của framework:

```mermaid
flowchart TB
  subgraph OUT["Frameworks & Drivers"]
    PRISMA["Prisma Client"]
    EXPRESS["Express Request / Response"]
    SDK["External Student SDK"]
  end
  subgraph APP["Use Cases"]
    UC["EnrollStudent"]
  end
  subgraph DOMAIN["Entities"]
    ENTITY["Course / Enrollment"]
  end
  UC --> PRISMA
  UC --> EXPRESS
  UC --> SDK
  ENTITY --> PRISMA
```

Các cạnh `EnrollStudent → Prisma Client`, `EnrollStudent → Express Request/Response`, `EnrollStudent → External Student SDK` và `Course/Enrollment → Prisma Client` đều đi từ lớp trong ra lớp ngoài. Đây là vi phạm Dependency Rule.

Ví dụ mã nguồn có vấn đề:

```ts
// application/enroll-student.ts — ví dụ sai
import { PrismaClient } from "@prisma/client";
import type { Request, Response } from "express";

export class EnrollStudent {
  async handle(req: Request, res: Response) {
    const prisma = new PrismaClient();
    const course = await prisma.course.findUnique({
      where: { id: req.body.courseId },
    });
    // Quy tắc nghiệp vụ và chi tiết HTTP/ORM bị trộn vào cùng một lớp.
    if (!course?.registrationOpen) {
      res.status(409).json({ code: "COURSE_CLOSED" });
      return;
    }
  }
}
```

Thiết kế này tạo ra nhiều hệ quả:

- Unit test của use case phải dựng hoặc mock các đối tượng Express và Prisma.
- Đổi ORM buộc phải sửa lớp điều phối nghiệp vụ.
- Gọi cùng nghiệp vụ từ CLI hoặc tác vụ nền khó hơn vì use case đòi `Request` và `Response`.
- Quy tắc nghiệp vụ dễ bị lặp lại ở nhiều controller khi có thêm giao diện.
- Khởi tạo dependency bên trong use case khiến việc kiểm soát vòng đời kết nối, transaction và thay implementation khó hơn.

### 5.1. Cách sửa

Chuyển phần cần thiết thành abstraction do phía trong sở hữu, nhận abstraction qua constructor và để adapter bên ngoài hiện thực nó. Tách việc chuyển HTTP request thành input DTO khỏi việc thực thi nghiệp vụ. Use case không cần biết request đến từ Express, CLI hay message queue.

```text
Sai:
EnrollStudent ──> PrismaClient
EnrollStudent ──> Express Request

Đúng:
EnrollStudent ──> EnrollmentRepository (interface)
PrismaAdapter ──> EnrollmentRepository (implements)
ExpressRoute ──> EnrollmentController ──> EnrollStudent
```

Đảo chiều phụ thuộc không có nghĩa là đưa tất cả interface vào một thư mục `interfaces` chung. Hãy đặt port ở phía đang **cần hành vi đó**. Nếu use case cần lưu đăng ký, Application sở hữu `EnrollmentRepository`; adapter chỉ đáp ứng hợp đồng.

## 6. Cách đọc một sơ đồ chưa quen thuộc

Thực hiện theo thứ tự dưới đây để tránh nhầm lẫn giữa tên gọi, luồng gọi và phụ thuộc thực tế.

### Bước 1: Tìm chú giải và xác định loại sơ đồ

Kiểm tra sơ đồ đang mô tả module/import, class/interface, package, sequence hay deployment. Tìm ý nghĩa của đầu mũi tên, nét liền/nét đứt, hình thoi và các nhãn như `uses`, `implements`, `calls`, `depends on`. Nếu không có chú giải, hỏi tác giả hoặc ghi rõ giả định trước khi kết luận.

### Bước 2: Xếp từng thành phần vào lớp

Đọc trách nhiệm và loại dữ liệu mà thành phần xử lý. Một class tên `Service` có thể là use case, adapter hoặc service hạ tầng; tên class không đủ để phân loại. Hãy xem nó chứa quy tắc nghiệp vụ, điều phối, chuyển đổi dữ liệu hay gọi công nghệ ngoài.

### Bước 3: Theo từng mũi tên từ nguồn đến đích

Với quy ước `A → B`, hỏi:

- A có import hoặc tham chiếu B không?
- B thuộc cùng vùng hay ở sâu hơn trong kiến trúc?
- A có biết kiểu dữ liệu hoặc API riêng của B không?
- Đây là phụ thuộc vào abstraction hay vào implementation cụ thể?

Nếu A nằm trong Use Cases hoặc Entities mà B nằm ở Interface Adapters hoặc Frameworks & Drivers, cần xem đó là cạnh vi phạm cho tới khi chứng minh được mũi tên đang biểu diễn một quan hệ khác.

### Bước 4: Kiểm tra cạnh gián tiếp và điểm lắp ghép

Một use case có thể không import Prisma trực tiếp nhưng lại import `DatabaseService`, mà `DatabaseService` nằm trong package hạ tầng và công khai kiểu Prisma. Phụ thuộc vẫn rò rỉ qua facade hoặc barrel export. Hãy lần theo kiểu dữ liệu, generic, class cha, annotation và package dependency.

Composition root được phép biết cả abstraction lẫn implementation để khởi tạo object graph. Tuy nhiên, không đưa logic nghiệp vụ vào composition root; nó chỉ chọn và nối các thành phần.

### Bước 5: Đối chiếu sơ đồ với repository

Sơ đồ tài liệu có thể đã cũ. Kiểm tra import trong mã nguồn, `package.json` hoặc file cấu hình package, cấu hình DI và điểm khởi tạo ứng dụng. Nếu sơ đồ nói use case chỉ phụ thuộc interface nhưng code lại `new PrismaEnrollmentRepository()`, hãy ghi nhận sai khác và cập nhật thiết kế hoặc mã nguồn.

## 7. Checklist và ma trận kiểm tra

Có thể dùng ma trận dưới đây trong buổi review kiến trúc:

| Thành phần nguồn | Đích phụ thuộc | Đánh giá | Lý do |
| --- | --- | --- | --- |
| Entity | Value object/Entity khác | Thường hợp lệ | Cùng vùng chính sách nghiệp vụ |
| Entity | Use Case | Vi phạm | Domain biết tầng điều phối ứng dụng |
| Entity | Prisma/ORM model | Vi phạm | Chính sách nghiệp vụ phụ thuộc persistence |
| Use Case | Entity | Hợp lệ | Application dùng mô hình nghiệp vụ |
| Use Case | Repository port trong Application | Hợp lệ | Phụ thuộc abstraction cần cho use case |
| Use Case | Prisma repository cụ thể | Vi phạm | Application phụ thuộc implementation ngoài |
| Use Case | Express Request/Response | Vi phạm | Application phụ thuộc transport/framework |
| Adapter | Use Case port | Hợp lệ | Adapter hiện thực hợp đồng phía trong |
| Adapter | ORM hoặc HTTP SDK | Hợp lệ | Adapter là nơi chứa chi tiết công nghệ |
| Composition root | Use Case và implementation | Hợp lệ | Đây là nơi lắp ghép object graph |

Trước khi chấp nhận sơ đồ, hãy đánh dấu từng câu sau:

- [ ] Mũi tên đã được định nghĩa rõ là phụ thuộc mã nguồn hay luồng tương tác.
- [ ] Entity không tham chiếu framework, database, transport hoặc SDK.
- [ ] Use case chỉ tham chiếu entity, abstraction và kiểu dữ liệu do phía trong sở hữu.
- [ ] Adapter phụ thuộc vào port mà nó hiện thực; use case không import adapter cụ thể.
- [ ] Dữ liệu đi qua boundary không làm lộ ORM model, HTTP request hoặc SDK response vào lớp trong.
- [ ] Composition root là nơi lựa chọn implementation và lắp ghép dependency.
- [ ] Sơ đồ khớp với import, package và cấu hình khởi tạo trong mã nguồn hiện tại.

## 8. Công cụ hỗ trợ phát hiện phụ thuộc sai hướng

Đọc sơ đồ bằng mắt là cần thiết nhưng chưa đủ cho repository lớn. Có thể dùng các công cụ phân tích import graph hoặc quy tắc lint để tự động phát hiện cạnh không hợp lệ. Ví dụ, một chính sách có thể yêu cầu:

```text
domain       không import application, adapters, bootstrap hoặc framework
application  được import domain; không import adapters, bootstrap, ORM hoặc web framework
adapters     được import application/domain và thư viện hạ tầng
bootstrap    được import các implementation để lắp ghép hệ thống
```

Các công cụ như dependency-cruiser, ESLint boundaries hoặc quy tắc tương đương có thể biểu diễn chính sách theo đường dẫn package. Tên và cú pháp cấu hình phụ thuộc công cụ và cấu trúc repository; điều quan trọng là chính sách phải phản ánh ranh giới thật của dự án.

Không nên dựa hoàn toàn vào kết quả công cụ. Một import có thể đi qua barrel file; một service có thể che giấu kiểu của SDK; dynamic import và cấu hình tên class có thể không xuất hiện trong graph tĩnh. Ngược lại, test có thể cố ý import adapter để kiểm thử tích hợp. Hãy tách phạm vi mã production và test khi đánh giá.

## 9. Bài tập đọc sơ đồ

Cho các phụ thuộc mã nguồn sau, giả sử `EnrollmentRepository` được định nghĩa trong Application, `Enrollment` thuộc Domain và `PrismaEnrollmentRepository` nằm ở lớp ngoài:

```text
A. EnrollStudent          → Enrollment
B. EnrollStudent          → EnrollmentRepository
C. PrismaEnrollmentRepo   → EnrollmentRepository
D. Enrollment             → PrismaEnrollmentRepo
E. EnrollStudent          → Express.Request
F. CompositionRoot        → PrismaEnrollmentRepo
```

Hãy phân loại từng cạnh là hợp lệ hay vi phạm Dependency Rule, rồi giải thích theo lớp nguồn và lớp đích.

**Gợi ý tự đối chiếu:** A, B, C và F phù hợp với hướng phụ thuộc đã mô tả. D và E đi từ chính sách bên trong ra chi tiết bên ngoài nên vi phạm. C là cạnh quan trọng: adapter biết port để triển khai port, chứ use case không cần biết adapter.

Một câu hỏi sâu hơn: nếu `EnrollmentRepository` được chuyển sang package `infrastructure` chỉ vì nhóm muốn gom tất cả interface vào một chỗ, điều gì xảy ra? Dù tên type vẫn là interface, use case phải import package ngoài. Hãy đánh giá **vị trí sở hữu abstraction và hướng import thực tế**, không chỉ nhìn từ khóa `interface`.

**Ghi nhớ:** Đọc Dependency Rule bằng cách xác định rõ mũi tên, xếp thành phần vào lớp và lần theo hướng phụ thuộc mã nguồn. Một sơ đồ đúng cho phép lớp ngoài phụ thuộc vào hợp đồng phía trong; Entity và Use Case không biết framework, ORM, giao thức hay implementation cụ thể. Khi sơ đồ và mã nguồn không khớp, hãy kiểm tra import và kiểu dữ liệu tại boundary trước khi kết luận kiến trúc đã được bảo vệ.
