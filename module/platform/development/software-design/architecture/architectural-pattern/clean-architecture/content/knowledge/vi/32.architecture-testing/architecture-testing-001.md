# Chuyển Dependency Rule thành các ràng buộc có thể kiểm tra tự động

## 1. Vì sao cần kiểm thử kiến trúc?

Clean Architecture yêu cầu mã nguồn phụ thuộc hướng vào trong: domain không biết application, database, HTTP framework hay giao diện. Application định nghĩa use case và port; adapter ở vòng ngoài triển khai port; composition root lắp các thành phần cụ thể.

Quy tắc này có thể đúng ở thời điểm thiết kế nhưng dần bị phá vỡ khi dự án lớn lên. Một developer có thể import ORM vào use case để viết truy vấn nhanh, controller gọi thẳng repository SQL, hoặc entity dùng kiểu `Request` của framework. Code vẫn biên dịch và unit test vẫn chạy, nhưng core đã phụ thuộc vào chi tiết bên ngoài.

**Architecture test** kiểm tra dependency graph của mã nguồn và biến các quy tắc kiến trúc thành điều kiện CI có thể từ chối. Nó bổ sung cho unit/integration test: unit test kiểm tra hành vi; architecture test kiểm tra cấu trúc phụ thuộc.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết các quy tắc dependency theo layer và boundary.
2. Dùng công cụ phân tích import graph để phát hiện vi phạm tự động.
3. Bảo vệ domain/application khỏi framework và infrastructure.
4. Phát hiện dependency cycle và adapter gọi xuyên tầng.
5. Đưa architecture checks vào local workflow và CI.
6. Kiểm tra chính bộ quy tắc bằng một thay đổi cố ý vi phạm.

## 2. Chuyển sơ đồ layer thành ma trận phụ thuộc

Giả sử module có cấu trúc:

~~~text
src/
  domain/
    course/
  application/
    use-cases/
    ports/
  adapters/
    inbound/
      http/
    outbound/
      persistence/
  bootstrap/
    create-app.ts
~~~

Ma trận phụ thuộc mong muốn:

| Nơi import | Domain | Application | Inbound adapter | Outbound adapter | Bootstrap |
| --- | :---: | :---: | :---: | :---: | :---: |
| Domain | Có | Không | Không | Không | Không |
| Application | Có | Có | Không | Không | Không |
| Inbound adapter | Có | Có | Có | Không | Không |
| Outbound adapter | Có | Có | Không | Có | Không |
| Bootstrap | Có | Có | Có | Có | Có |

Đây là quy ước của ví dụ. Một dự án có thể tổ chức layer khác, nhưng cần viết rõ **ai được phép phụ thuộc vào ai** trước khi cấu hình công cụ. Điểm quan trọng của Dependency Rule là source code ở vòng trong không biết tên hoặc API của vòng ngoài.

~~~mermaid
flowchart TB
  subgraph Outer["Vòng ngoài"]
    HTTP["Inbound adapter<br/>HTTP controller"]
    SQL["Outbound adapter<br/>SQL repository"]
    ROOT["Composition root"]
  end
  APP["Application<br/>Use case + ports"]
  DOMAIN["Domain<br/>Entity + policy"]
  HTTP --> APP
  SQL --> APP
  APP --> DOMAIN
  ROOT --> HTTP
  ROOT --> SQL
  ROOT --> APP
~~~

Mũi tên biểu diễn hướng phụ thuộc mã nguồn. Khi chạy, use case có thể gọi port và object thực tế là SQL adapter; điều đó không có nghĩa application import class SQL.

## 3. Ví dụ: port ở trong, implementation ở ngoài

Port thuộc application:

~~~ts
// src/application/ports/course-reader.ts
import type { Course } from "../../domain/course/course";

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}
~~~

Use case chỉ biết port:

~~~ts
// src/application/use-cases/get-course.ts
import type { CourseReader } from "../ports/course-reader";

export class GetCourse {
  constructor(private readonly courses: CourseReader) {}

  execute(courseId: string) {
    return this.courses.findById(courseId);
  }
}
~~~

Adapter SQL phụ thuộc vào port để triển khai nó:

~~~ts
// src/adapters/outbound/persistence/sql-course-reader.ts
import type { CourseReader } from
  "../../../application/ports/course-reader";
import type { Course } from "../../../domain/course/course";
import type { SqlClient } from "./sql-client";

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: SqlClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const result = await this.db.query(
      "SELECT id, title FROM courses WHERE id = $1",
      [courseId],
    );
    const row = result.rows[0];
    return row ? { id: row.id, title: row.title } : null;
  }
}
~~~

Composition root được phép biết cả hai phía:

~~~ts
// src/bootstrap/create-app.ts
import { GetCourse } from "../application/use-cases/get-course";
import { SqlCourseReader } from
  "../adapters/outbound/persistence/sql-course-reader";
import { createSqlClient } from
  "../adapters/outbound/persistence/sql-client";

const db = createSqlClient();
const courseReader = new SqlCourseReader(db);
export const getCourse = new GetCourse(courseReader);
~~~

Nếu `get-course.ts` import trực tiếp `SqlCourseReader`, use case sẽ không còn thay được database adapter độc lập. Architecture test cần bắt được sự phụ thuộc đó dù TypeScript vẫn compile.

## 4. Chọn công cụ kiểm tra dependency graph

Có thể dùng ESLint import rules cho các quy tắc đơn giản. Với dependency graph nhiều layer, alias TypeScript và phát hiện vòng phụ thuộc, ví dụ này dùng **dependency-cruiser**.

Cài công cụ:

~~~bash
npm install --save-dev dependency-cruiser
~~~

Tạo file `.dependency-cruiser.cjs` ở root dự án:

~~~js
// .dependency-cruiser.cjs
module.exports = {
  forbidden: [
    {
      name: "domain-must-not-depend-on-outer-layers",
      severity: "error",
      from: { path: "^src/domain" },
      to: { path: "^src/(application|adapters|bootstrap)" },
    },
    {
      name: "application-must-not-depend-on-adapters",
      severity: "error",
      from: { path: "^src/application" },
      to: { path: "^src/(adapters|bootstrap)" },
    },
    {
      name: "inbound-must-not-import-outbound",
      severity: "error",
      from: { path: "^src/adapters/inbound" },
      to: { path: "^src/adapters/outbound" },
    },
    {
      name: "outbound-must-not-import-inbound",
      severity: "error",
      from: { path: "^src/adapters/outbound" },
      to: { path: "^src/adapters/inbound" },
    },
    {
      name: "adapters-must-not-import-bootstrap",
      severity: "error",
      from: { path: "^src/adapters" },
      to: { path: "^src/bootstrap" },
    },
    {
      name: "core-must-not-import-frameworks",
      severity: "error",
      from: { path: "^src/(domain|application)" },
      to: {
        path: "^node_modules/(express|fastify|typeorm|sequelize|@nestjs/)",
      },
    },
    {
      name: "no-circular-dependencies",
      severity: "error",
      from: {},
      to: { circular: true },
    },
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    tsPreCompilationDeps: true,
    tsConfig: { fileName: "tsconfig.json" },
  },
};
~~~

Giải thích các rule:

- Domain không import application, adapters hoặc bootstrap.
- Application không import adapter cụ thể hoặc composition root.
- Inbound và outbound adapter không import trực tiếp lẫn nhau; cả hai giao tiếp qua application contract.
- Adapter không import composition root; chỉ bootstrap được phép lắp các thành phần.
- Domain/application không import các framework được liệt kê.
- Dependency cycle bị coi là lỗi.

Danh sách framework phải được điều chỉnh theo stack thực tế. Với package manager dùng symlink hoặc pnpm, đường dẫn dependency đã resolve có thể khác; hãy xem output dependency-cruiser và điều chỉnh matcher cho đúng. Không nên thêm một rule quá rộng cấm mọi package nếu domain thực sự được phép dùng thư viện thuần, ổn định.

### 4.1. Khai báo lệnh kiểm tra

Thêm vào `package.json`:

~~~json
{
  "scripts": {
    "test:architecture": "depcruise --validate .dependency-cruiser.cjs src"
  }
}
~~~

Chạy:

~~~bash
npm run test:architecture
~~~

Khi có vi phạm ở mức `error`, lệnh trả exit code khác 0. Có thể dùng output chi tiết để xem module nguồn, dependency đích và rule bị vi phạm. Architecture test nên quét toàn bộ thư mục source production; nếu chỉ quét một vài folder, import vi phạm ở folder bị bỏ qua sẽ không được phát hiện.

## 5. Những vi phạm mà rule cần bắt

### 5.1. Domain import framework

~~~ts
// Sai: src/domain/course/course.ts
import type { Request } from "express";

export class Course {
  constructor(readonly id: string) {}
  updateFromRequest(request: Request) {
    // Domain không nên biết HTTP request.
  }
}
~~~

Entity nên nhận kiểu miền hoặc giá trị thuần:

~~~ts
// Đúng: src/domain/course/course.ts
export class Course {
  constructor(
    readonly id: string,
    private title: string,
  ) {}

  rename(title: string): void {
    if (!title.trim()) throw new Error("COURSE_TITLE_REQUIRED");
    this.title = title;
  }
}
~~~

Inbound adapter chịu trách nhiệm đọc request, kiểm tra schema và gọi use case với input đã chuẩn hóa.

### 5.2. Application import implementation

~~~ts
// Sai: src/application/use-cases/get-course.ts
import { SqlCourseReader } from
  "../../adapters/outbound/persistence/sql-course-reader";
~~~

Use case chỉ import `CourseReader` từ application port. Composition root tạo `SqlCourseReader` rồi inject vào use case.

### 5.3. Inbound adapter gọi thẳng outbound adapter

~~~ts
// Sai: src/adapters/inbound/http/course-controller.ts
import { SqlCourseReader } from
  "../../outbound/persistence/sql-course-reader";
~~~

Controller nên gọi input port/use case. Điều đó giúp đổi HTTP framework hoặc database mà không làm adapter này phụ thuộc trực tiếp vào adapter kia.

## 6. Đưa architecture test vào CI

Chạy architecture check như một bước bắt buộc trước khi merge:

~~~yaml
# Ví dụ GitHub Actions workflow
name: verify
on:
  pull_request:
  push:
    branches: [main]

jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
      - run: npm ci
      - run: npm run test:architecture
      - run: npm test
~~~

Đây là ví dụ workflow; hãy ghép bước architecture check vào pipeline hiện có và dùng phiên bản Node/package phù hợp dự án. Không cần tạo workflow thứ hai nếu repository đã có job kiểm tra.

Architecture test nên chạy nhanh và có kết quả xác định. Nếu rule quá nhiễu hoặc chỉ chạy thủ công, developer sẽ bỏ qua nó. Khi có ngoại lệ hợp lệ, hãy giới hạn ngoại lệ theo path và ghi lý do; không hạ severity toàn bộ rule để làm CI xanh.

## 7. Kiểm tra chính bộ quy tắc bằng một vi phạm có chủ đích

Một test guard chỉ có ý nghĩa khi chứng minh nó thất bại đúng lúc. Có thể kiểm tra thủ công trong branch thử nghiệm:

1. Tạm thêm import `SqlCourseReader` vào `src/application/use-cases/get-course.ts`.
2. Chạy `npm run test:architecture`.
3. Xác nhận lệnh thất bại và báo `application-must-not-depend-on-adapters`.
4. Xóa import vi phạm, chạy lại và xác nhận thành công.

Không commit import vi phạm. Cũng nên thử import `express` vào một file domain để xác nhận rule framework hoạt động.

Nếu muốn tự động kiểm thử cấu hình rule, có thể tạo fixture nhỏ trong thư mục test architecture và gọi dependency-cruiser API/CLI trên fixture. Fixture cần được cô lập khỏi source production để không làm hỏng mọi lần quét bình thường. Với dự án nhỏ, phép thử mutation có kiểm soát trong CI hoặc một script kiểm tra fixture riêng có thể đủ.

## 8. Giới hạn của static architecture tests

Architecture test dựa trên import graph không phát hiện mọi hành vi runtime. Cần hiểu rõ phạm vi:

| Trường hợp | Static dependency rule |
| --- | --- |
| Import trực tiếp adapter từ use case | Phát hiện được nếu file nằm trong phạm vi quét |
| Import framework từ domain | Phát hiện được nếu dependency được resolve và matcher khớp |
| Vòng phụ thuộc giữa module | Phát hiện được với rule circular |
| Dynamic loading theo tên chuỗi | Có thể không phát hiện |
| Service locator/global registry lúc runtime | Không nhất thiết phát hiện |
| Reflection, plugin discovery hoặc DI container cấu hình ngoài mã nguồn | Cần kiểm tra bổ sung |
| Business rule sai dù dependency đúng | Unit/domain test mới phát hiện |

Vì vậy, architecture tests không thay thế code review, unit test hay integration test. Chúng kiểm soát một lớp rủi ro cụ thể: dependency direction và module boundaries.

## 9. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ dựa vào folder naming | File có thể nằm đúng folder nhưng import sai layer | Kiểm tra dependency graph thực |
| Chỉ kiểm tra domain | Application vẫn có thể import SQL/HTTP | Viết rule cho từng boundary |
| Cấm mọi dependency bên ngoài một cách máy móc | Core không dùng được thư viện thuần dù không vi phạm policy | Cấm framework/infrastructure cụ thể theo kiến trúc |
| Không resolve TypeScript alias | Import alias bị bỏ sót hoặc báo sai | Cấu hình tsconfig cho dependency-cruiser |
| Chỉ chạy trên máy developer | CI vẫn nhận dependency vi phạm | Thêm vào pipeline bắt buộc |
| Cho phép ngoại lệ toàn cục | Rule mất tác dụng | Ngoại lệ hẹp, có lý do và owner |
| Nghĩ static check chứng minh runtime behavior | Bỏ sót service locator, reflection và business bug | Kết hợp test ở các tầng khác |

## 10. Quy trình áp dụng cho module

1. Liệt kê layer và xác định hướng phụ thuộc được phép.
2. Định nghĩa port tại application/domain boundary phù hợp.
3. Chọn công cụ phân tích import graph.
4. Viết rule cấm domain/application phụ thuộc adapter và framework.
5. Bật rule phát hiện vòng phụ thuộc.
6. Chạy trên toàn bộ source và xử lý vi phạm thật.
7. Thêm command vào CI và xác minh bằng một import cố ý sai.
8. Review ngoại lệ và cập nhật rule khi kiến trúc thay đổi.

### Checklist review

- Domain có độc lập framework, database và adapter?
- Application có phụ thuộc port thay vì implementation?
- Inbound adapter có gọi use case thay vì SQL adapter?
- Outbound adapter có triển khai port của core?
- Composition root là nơi lắp concrete dependencies?
- Có rule phát hiện dependency cycle?
- TypeScript alias và package resolution đã được cấu hình?
- Architecture check chạy trong CI và trả exit code thất bại khi vi phạm?
- Ngoại lệ có phạm vi hẹp, lý do và người chịu trách nhiệm?

## 11. Bài tập vận dụng

**Tình huống A — Domain import logger:** Một entity import logger từ package logging để ghi sự kiện. Hãy xác định rule nào nên bắt vi phạm và chuyển trách nhiệm logging đến đâu.

**Tình huống B — Use case import ORM:** Một developer import model ORM để tránh mapping. Hãy mô tả dependency graph đúng bằng port và adapter.

**Tình huống C — CI luôn xanh dù có import sai:** Hãy liệt kê các nguyên nhân có thể: thư mục source chưa được quét, alias chưa resolve, matcher không khớp đường dẫn package hoặc rule chỉ có severity warning.

**Gợi ý:** (A) domain không phụ thuộc logging infrastructure; phát event/result hoặc để application boundary ghi log; (B) use case phụ thuộc repository port, ORM adapter triển khai port và composition root wiring; (C) xác minh scope, resolver, matcher và severity bằng một vi phạm có chủ đích.

## 12. Kết luận

Dependency Rule cần được thể hiện thành các ràng buộc cụ thể trên dependency graph: domain và application không phụ thuộc adapter/framework; inbound và outbound adapter giao tiếp qua port; composition root lắp implementation; vòng phụ thuộc bị từ chối.

Khi architecture check chạy trong CI, vi phạm cấu trúc được phát hiện ngay trong pull request thay vì đợi đến khi việc thay framework hoặc database trở nên khó khăn. Kết hợp static architecture tests với unit/integration tests và review sẽ giữ các boundary có ý nghĩa trong suốt vòng đời hệ thống.
