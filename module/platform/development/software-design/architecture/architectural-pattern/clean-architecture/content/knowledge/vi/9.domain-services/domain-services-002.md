# Phân biệt domain service với application service và dịch vụ hạ tầng

## 1. Vì sao cùng tên “service” nhưng trách nhiệm lại khác?

Trong hệ thống học tập, một yêu cầu **đăng ký khóa học** có thể cần kiểm tra lịch học, đọc thông tin khóa học, lưu bản đăng ký và gửi thông báo. Nếu nhóm dồn tất cả vào một lớp tên EnrollmentService, lớp đó sẽ phải sửa khi chính sách xung đột lịch thay đổi, khi thay cơ sở dữ liệu, khi đổi API gửi email hoặc khi bổ sung một giao diện CLI. Những thay đổi không liên quan bị buộc chạm vào cùng một nơi.

**Clean Architecture** đặt chính sách nghiệp vụ ở phía trong và các quyết định công nghệ ở phía ngoài theo **Dependency Rule**. Trong cách tổ chức này, ba loại service thường được nhắc đến là:

- **Domain service (dịch vụ miền):** diễn đạt một quy tắc hoặc phép tính nghiệp vụ không thuộc tự nhiên về một Entity hoặc Value Object cụ thể.
- **Application service (dịch vụ ứng dụng):** điều phối một mục tiêu sử dụng hệ thống, xác định trình tự công việc, quản lý ranh giới giao dịch và gọi các hợp đồng cần thiết.
- **Infrastructure service (dịch vụ hạ tầng):** hiện thực thao tác kỹ thuật như truy vấn cơ sở dữ liệu, gọi HTTP, gửi email, lưu file hoặc kết nối với hệ thống ngoài.

Tên lớp không quyết định bản chất. Một lớp gắn decorator @Service vẫn có thể là application service hoặc infrastructure service; một lớp Domain có thể tên Policy, Calculator hay Specification thay vì kết thúc bằng Service.

**Mục tiêu học tập:** biết phân loại một hành vi theo *quyết định được bảo vệ*, *nguyên nhân thay đổi* và *hướng phụ thuộc*; chọn vị trí phù hợp cho nghiệp vụ; tổ chức port, adapter và composition root; viết kiểm thử độc lập với framework.

## 2. Bản đồ ba loại service

| Tiêu chí | Domain service | Application service | Infrastructure service |
| --- | --- | --- | --- |
| Câu hỏi chính | **Quy tắc nghiệp vụ đúng là gì?** | **Để hoàn thành mục tiêu này cần làm gì, theo thứ tự nào?** | **Thực hiện việc kỹ thuật đó bằng công nghệ nào?** |
| Vị trí | Domain, gần Entity và Value Object | Application / Use Cases | Interface Adapters, Frameworks & Drivers |
| Trách nhiệm | Tính toán, đánh giá hoặc quyết định chính sách miền | Điều phối Entity, Domain service, port, giao dịch và kết quả use case | Ánh xạ DTO, đọc/ghi dữ liệu, gọi SDK, xử lý lỗi giao thức |
| Đầu vào | Giá trị hoặc mô hình nghiệp vụ | Input command/DTO và các port cần dùng | Dữ liệu/hợp đồng tại ranh giới; cấu hình, client, driver |
| Đầu ra | Giá trị miền, quyết định, Domain error | Kết quả use case hoặc lỗi ứng dụng | Dữ liệu được chuyển đổi đáp ứng port hoặc lỗi tích hợp |
| Phụ thuộc phù hợp | Entity, Value Object, Domain policy/abstraction | Domain và port do phần trong sở hữu | Port phía trong và thư viện hạ tầng |
| Tác nhân thay đổi | Quy tắc nghiệp vụ | Luồng công việc và chính sách ứng dụng | API, cơ sở dữ liệu, SDK, cơ chế retry, cấu hình |
| Cách kiểm thử | Unit test thuần với dữ liệu nghiệp vụ | Unit test dùng fake port, mô phỏng kết quả | Integration/contract test với hệ thống hoặc môi trường phù hợp |
| Ví dụ | EnrollmentSchedulePolicy xác định xung đột lịch | EnrollLearner điều phối đăng ký | PrismaEnrollmentStore, HttpStudentDirectory, EmailSender |

**Điểm phân biệt:** domain service quyết định *liệu lịch có xung đột theo quy tắc đào tạo*; application service quyết định *khi nào cần lấy lịch, kiểm tra rồi lưu*; infrastructure service quyết định *truy vấn lịch bằng SQL nào và ghi dữ liệu ra sao*.

### 2.1. Đừng nhầm service với Entity

Nếu một quy tắc thuộc trực tiếp một đối tượng, ưu tiên đặt nó trong Entity/Value Object. Ví dụ CourseOffering có thể tự bảo vệ quy tắc “khóa học phải đang mở mới nhận đăng ký” vì nó sở hữu trạng thái mở/đóng.

Ngược lại, quy tắc “không đăng ký lớp có lịch trùng với những lớp học viên đang theo học” xét **một lớp đang chọn** và **một tập lịch đăng ký khác**. Không phải một bản ghi Enrollment đơn lẻ nào tự sở hữu toàn bộ tập dữ liệu đó. Đây là ứng viên hợp lý cho domain service hoặc domain policy nhận các dữ kiện cần thiết rồi đưa ra quyết định.

Domain service không phải “nơi đặt mọi nghiệp vụ chưa biết bỏ đâu”. Nếu chỉ có một hàm định dạng chuỗi, ánh xạ JSON hay gọi API, đó không phải lý do tạo domain service.

### 2.2. Phân biệt service với port và adapter

**Port** là hợp đồng do phía cần hành vi sở hữu. **Adapter** là thành phần hiện thực hoặc chuyển đổi ở ranh giới. Một infrastructure service có thể là adapter hiện thực port; nhưng một port không đồng nghĩa một service cụ thể.

Ví dụ Application cần biết lịch hiện tại của học viên. Nó định nghĩa LearnerScheduleReader với phương thức listWindows(learnerId). Adapter Prisma thực hiện truy vấn. Domain service nhận sẵn danh sách TimeWindow, không cần biết nơi lưu hoặc cách truy vấn.

## 3. Cách lựa chọn vị trí của một hành vi

Khi thấy một phương thức tên checkEligibility, calculateFee hoặc processEnrollment, hãy đặt các câu hỏi theo thứ tự:

1. **Đây có phải quyết định nghiệp vụ không?** Nếu không, nó có thể là thao tác chuyển đổi, giao thức hoặc hạ tầng.
2. **Quy tắc gắn chặt với một Entity/Value Object nào?** Nếu có, đặt gần đối tượng sở hữu bất biến đó.
3. **Quy tắc cần phối hợp dữ kiện của nhiều đối tượng nhưng tự nó không cần truy vấn/gọi bên ngoài?** Cân nhắc domain service.
4. **Hàm đang lấy dữ liệu, kiểm tra điều kiện, gọi nhiều bước và quyết định phản hồi của một mục tiêu người dùng?** Đó là application service/use case.
5. **Hàm đang tạo SQL, gọi SDK, gửi HTTP, serialize hoặc xử lý vòng đời kết nối?** Đó là infrastructure service/adapter.

Một hàm có thể chứa cả ba loại hành vi. Khi ấy cần **tách theo trách nhiệm**: application service lấy dữ liệu qua port, domain service đánh giá chính sách, adapter thực thi I/O. Không nhất thiết tạo ba class chỉ để đạt đủ số tầng; điều cốt lõi là quyết định nghiệp vụ không nhập nhằng với công nghệ.

### 3.1. Ví dụ phân loại các việc thường gặp

| Hành vi | Nơi nên đặt | Lý do |
| --- | --- | --- |
| Kiểm tra khóa học đóng có được ghi danh hay không | Entity CourseOffering | Bất biến thuộc khóa học |
| Xác định hai khoảng thời gian học có giao nhau không | Value Object TimeWindow | Phép so sánh thuộc giá trị thời gian |
| Xác định lịch khóa học mới có xung đột với lịch đã chọn không | Domain service EnrollmentSchedulePolicy | Chính sách trên nhiều khoảng thời gian/đăng ký |
| Lấy khóa học, lấy lịch hiện tại, áp chính sách rồi ghi đăng ký | Application service EnrollLearner | Điều phối use case |
| Chuyển HTTP Request thành EnrollInput | HTTP controller/adapter | Phụ thuộc giao thức đầu vào |
| Đọc các lịch học viên bằng Prisma | PrismaScheduleReader | Phụ thuộc schema và database |
| Chuyển lỗi unique constraint thành “đã tồn tại” | Persistence adapter kết hợp hợp đồng Application | Chi tiết mã lỗi ORM ở ngoài, ngữ nghĩa kết quả do bên trong quy định |
| Quyết định khi nào thông báo ghi danh thành công | Application policy/use case | Thuộc quy trình ứng dụng |
| Gửi email bằng API của nhà cung cấp | Email adapter | Thao tác hạ tầng |
| Khởi tạo PrismaClient, lắp các service vào use case | Composition root | Cấu hình và quản lý vòng đời tài nguyên |

## 4. Ví dụ xuyên suốt: không cho đăng ký hai lớp trùng lịch

Giả sử một nền tảng học tập có các yêu cầu đã được xác nhận:

- Khóa học phải đang nhận đăng ký.
- Một học viên không thể đăng ký hai buổi học có khoảng thời gian giao nhau.
- Hai buổi học chỉ **chạm nhau tại điểm kết thúc/bắt đầu** thì không bị xem là trùng lịch: [09:00, 10:00) và [10:00, 11:00) hợp lệ.
- Một học viên không có hai bản đăng ký cho cùng một khóa học.
- Dịch vụ đăng ký phải trả kết quả nghiệp vụ, không trả đối tượng Express hay Prisma.

Ví dụ giả định lịch học đã được chuẩn hóa thành các khoảng thời gian UTC cụ thể của một kỳ học. Nếu lịch lặp theo tuần, ngày nghỉ hoặc múi giờ địa phương, bước chuyển đổi và các quy tắc lịch tương ứng cần được phân tích riêng; không được lặng lẽ coi ngày giờ địa phương là UTC.

### 4.1. Sơ đồ thành phần và hướng phụ thuộc

**Quy ước:** mũi tên A → B nghĩa là **mã nguồn A phụ thuộc vào mã nguồn/hợp đồng của B**, không biểu diễn thứ tự gọi lúc chạy.

~~~mermaid
flowchart TB
  subgraph OUT["Frameworks / Drivers"]
    ROOT["Composition Root"]
    ROUTE["HTTP Controller"]
    PRISMA["Prisma Adapters"]
    DRIVER["Prisma / Database"]
  end
  subgraph APP["Application"]
    UC["EnrollLearner"]
    PORTS["CourseReader / ScheduleReader / EnrollmentStore ports"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["CourseOffering Entity"]
    POLICY["EnrollmentSchedulePolicy"]
    TIME["TimeWindow Value Object"]
  end
  ROOT --> ROUTE
  ROOT --> PRISMA
  ROOT --> UC
  ROOT --> POLICY
  ROUTE --> UC
  PRISMA --> DRIVER
  PRISMA --> PORTS
  PRISMA --> COURSE
  UC --> PORTS
  UC --> POLICY
  UC --> COURSE
  PORTS --> COURSE
  POLICY --> TIME
  COURSE --> TIME
~~~

Domain không import controller, Prisma hoặc SDK. Application biết Domain và các port cần dùng. Adapter phụ thuộc vào port và ORM. Composition root biết các implementation để kết nối chúng. Việc Domain service có nằm cùng package với Entity hay không là quyết định tổ chức; **hướng phụ thuộc** mới là tiêu chí kiểm tra.

## 5. Domain: giá trị thời gian, Entity và Domain service

### 5.1. Value Object bảo vệ quy tắc so sánh thời gian

~~~ts
// src/domain/time-window.ts
export class TimeWindow {
  constructor(
    public readonly startsAtUtcMs: number,
    public readonly endsAtUtcMs: number,
  ) {
    if (
      !Number.isSafeInteger(startsAtUtcMs) ||
      !Number.isSafeInteger(endsAtUtcMs) ||
      startsAtUtcMs >= endsAtUtcMs
    ) {
      throw new Error("INVALID_TIME_WINDOW");
    }
  }

  overlaps(other: TimeWindow): boolean {
    // Hai khoảng dạng [start, end); kề nhau không được xem là trùng.
    return this.startsAtUtcMs < other.endsAtUtcMs &&
      other.startsAtUtcMs < this.endsAtUtcMs;
  }
}
~~~

TimeWindow tự biết thế nào là một khoảng thời gian hợp lệ và khi nào hai khoảng giao nhau. Phép so sánh đơn lẻ thuộc về Value Object, không cần một Domain service chỉ để bọc thêm một phương thức gọi overlaps.

### 5.2. Entity sở hữu quy tắc riêng

~~~ts
// src/domain/course-offering.ts
import { TimeWindow } from "./time-window";

export class CourseRegistrationClosed extends Error {
  readonly code = "COURSE_REGISTRATION_CLOSED" as const;
  constructor() {
    super("COURSE_REGISTRATION_CLOSED");
  }
}

export class CourseOffering {
  private readonly windows: readonly TimeWindow[];

  constructor(
    public readonly id: string,
    private readonly registrationOpen: boolean,
    sessions: readonly TimeWindow[],
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");
    this.windows = [...sessions];
  }

  assertRegistrationOpen(): void {
    if (!this.registrationOpen) throw new CourseRegistrationClosed();
  }

  get sessions(): readonly TimeWindow[] {
    return [...this.windows];
  }
}
~~~

Quy tắc “khóa học còn mở” thuộc CourseOffering vì Entity này sở hữu trạng thái nhận đăng ký. Không nên đẩy nó sang một Domain service chỉ vì muốn có một lớp kết thúc bằng Service.

### 5.3. Domain service quyết định xung đột trên nhiều đối tượng

~~~ts
// src/domain/enrollment-schedule-policy.ts
import type { TimeWindow } from "./time-window";

export class ScheduleConflict extends Error {
  readonly code = "SCHEDULE_CONFLICT" as const;
  constructor() {
    super("SCHEDULE_CONFLICT");
  }
}

export class EnrollmentSchedulePolicy {
  assertCanAdd(
    proposed: readonly TimeWindow[],
    existing: readonly TimeWindow[],
  ): void {
    for (const candidate of proposed) {
      for (const current of existing) {
        if (candidate.overlaps(current)) {
          throw new ScheduleConflict();
        }
      }
    }
  }
}
~~~

Đây là **Domain service** vì nó:

- Đánh giá chính sách miền “các buổi học không được trùng lịch”.
- Hoạt động trên tập dữ kiện của nhiều đăng ký, không tự sở hữu danh tính hay dữ liệu lưu trữ.
- Nhận dữ liệu đã sẵn sàng và trả quyết định qua thành công/Domain error.
- Không biết nguồn dữ liệu là PostgreSQL, API lịch học hay fake trong test.
- Không có mutable state hoặc side effect; có thể tái sử dụng trong nhiều use case.

Với chính sách phức tạp hơn, domain service có thể trả về một Value Object mô tả các xung đột, ví dụ danh sách buổi học trùng và khoảng thời gian, thay vì chỉ ném lỗi. Nếu quy tắc tương lai đổi thành cho phép trùng một số nhóm lớp, chính sách miền sẽ thay đổi ở đây mà không bắt Use Case biết chi tiết so sánh giờ.

**Không phải domain service nào cũng bắt buộc là hàm thuần hoặc stateless.** Tuy nhiên, giữ quy tắc tách khỏi I/O thường giúp bảo vệ Dependency Rule và kiểm thử dễ hơn. Nếu một domain service thực sự cần một abstraction, abstraction đó phải thuộc phần trong; việc kéo HTTP client hay ORM vào Domain vẫn sai ranh giới.

## 6. Application service điều phối use case

Để xét đăng ký, hệ thống phải lấy thông tin khóa học và lịch hiện tại, dùng Domain service kiểm tra, rồi tạo bản ghi. Đó là **trình tự xử lý mục tiêu người dùng**, nên được đặt ở Application.

### 6.1. Các port do Application sở hữu

~~~ts
// src/application/ports.ts
import type { CourseOffering } from "../domain/course-offering";
import type { TimeWindow } from "../domain/time-window";

export interface CourseReader {
  findById(courseId: string): Promise<CourseOffering | null>;
}

export interface LearnerScheduleReader {
  listWindows(learnerId: string): Promise<readonly TimeWindow[]>;
}

export interface EnrollmentStore {
  exists(learnerId: string, courseId: string): Promise<boolean>;
  // Một lời gọi tạo nguyên tử, nhờ unique constraint/transaction thích hợp.
  addIfAbsent(
    learnerId: string,
    courseId: string,
  ): Promise<"CREATED" | "ALREADY_EXISTS">;
}
~~~

Các interface mô tả **năng lực Application cần**. Chúng không biết tên bảng, truy vấn SQL, HTTP path hay token nhà cung cấp. Adapter phía ngoài phải hiện thực đúng contract.

### 6.2. Use case dùng Domain service nhưng không thay thế nó

~~~ts
// src/application/enroll-learner.ts
import { EnrollmentSchedulePolicy } from "../domain/enrollment-schedule-policy";
import type {
  CourseReader,
  LearnerScheduleReader,
  EnrollmentStore,
} from "./ports";

export class CourseNotFound extends Error {
  readonly code = "COURSE_NOT_FOUND" as const;
  constructor() {
    super("COURSE_NOT_FOUND");
  }
}

export class EnrollLearner {
  constructor(
    private readonly courses: CourseReader,
    private readonly schedules: LearnerScheduleReader,
    private readonly enrollments: EnrollmentStore,
    private readonly policy: EnrollmentSchedulePolicy,
  ) {}

  async execute(input: { learnerId: string; courseId: string }) {
    const course = await this.courses.findById(input.courseId);
    if (!course) throw new CourseNotFound();

    if (await this.enrollments.exists(input.learnerId, course.id)) {
      return { outcome: "ALREADY_EXISTS" as const };
    }

    course.assertRegistrationOpen();

    const registeredWindows =
      await this.schedules.listWindows(input.learnerId);
    this.policy.assertCanAdd(course.sessions, registeredWindows);

    const outcome = await this.enrollments.addIfAbsent(
      input.learnerId,
      course.id,
    );
    return { outcome };
  }
}
~~~

Mã Application **không triển khai thuật toán phát hiện trùng lịch**. Nó chỉ biết phải kiểm tra lịch trước khi ghi. Nó cũng không viết SQL hoặc chuyển kết quả thành HTTP status. Việc lấy dữ liệu và lưu trữ diễn ra qua các port.

Ví dụ giản lược giả định đầu vào và quyền ghi danh đã được xác thực theo thiết kế ứng dụng. Với hệ thống thật, cần làm rõ quyền truy cập, cách trả kết quả cho bản đăng ký có sẵn và thứ tự ưu tiên giữa các lỗi nghiệp vụ.

### 6.3. Ai chịu trách nhiệm transaction và concurrency?

Kiểm tra lịch trong bộ nhớ **không đủ** bảo đảm chống xung đột khi hai yêu cầu cho cùng một học viên chạy đồng thời:

1. Request A đọc lịch hiện tại chưa có khóa X hoặc Y.
2. Request B cũng đọc lịch hiện tại chưa có khóa X hoặc Y.
3. Mỗi request dùng Domain service và đều thấy không trùng.
4. Cả hai cùng ghi hai khóa học có giờ chồng nhau.

Domain service đã tính **đúng** trên dữ liệu nó được cấp; lỗi nằm ở việc snapshot dữ liệu và thao tác ghi không được bảo vệ trong cùng một ranh giới nhất quán. Unique constraint trên cặp (learnerId, courseId) chỉ ngăn đăng ký **trùng một khóa**, không ngăn hai khóa khác nhau **trùng lịch**.

Với hệ thống thực tế, Application phải xác định yêu cầu nhất quán và phạm vi giao dịch; một port transaction/Unit of Work có thể cho phép chạy chuỗi **đọc lịch → kiểm tra → ghi** dưới cơ chế đồng bộ thích hợp. Infrastructure hiện thực transaction, isolation, locking hoặc cơ chế đảm bảo khác. Cần integration test hai đăng ký khác khóa nhưng trùng lịch diễn ra đồng thời. Không đẩy transaction API hoặc transaction object của ORM vào Domain service.

## 7. Infrastructure service thực hiện thao tác kỹ thuật

Infrastructure có thể bao gồm repository adapter, HTTP client, email sender, file storage, cache driver và scheduler. Chúng quan tâm tới **cách tích hợp**, không tự quyết định khi nào nghiệp vụ cho phép đăng ký.

### 7.1. Persistence adapter ánh xạ database thành mô hình Domain

Ví dụ giả định schema Prisma có model courseOffering và courseSession; mỗi session có startsAt và endsAt là Date. Đoạn sau chỉ minh họa adapter đọc khóa học:

~~~ts
// src/adapters/db/prisma-course-reader.ts
import type { PrismaClient } from "@prisma/client";
import { CourseOffering } from "../../domain/course-offering";
import { TimeWindow } from "../../domain/time-window";
import type { CourseReader } from "../../application/ports";

export class PrismaCourseReader implements CourseReader {
  constructor(private readonly db: PrismaClient) {}

  async findById(courseId: string): Promise<CourseOffering | null> {
    const row = await this.db.courseOffering.findUnique({
      where: { id: courseId },
      include: { sessions: true },
    });
    if (!row) return null;

    const slots = row.sessions.map(
      (s) => new TimeWindow(
        s.startsAt.getTime(),
        s.endsAt.getTime(),
      ),
    );
    return new CourseOffering(
      row.id,
      row.registrationOpen,
      slots,
    );
  }
}
~~~

Adapter biết Prisma, cấu trúc record và cách ánh xạ Date sang TimeWindow. Entity và Domain service không biết các chi tiết này. Adapter phải xử lý dữ liệu sai định dạng và lỗi kết nối một cách rõ ràng; không tự thay đổi nghiệp vụ khi dữ liệu đọc về bất hợp lệ.

Tương tự, một PrismaEnrollmentStore phải đáp ứng ngữ nghĩa exists và addIfAbsent, ví dụ bảo vệ tính duy nhất bằng unique constraint và ánh xạ đúng lỗi unique thành ALREADY_EXISTS. Nếu thay cơ sở dữ liệu, adapter có thể viết lại, còn Domain service vẫn hoạt động trên cùng tập TimeWindow.

### 7.2. Dịch vụ ngoài và gửi thông báo

Giả sử sau khi ghi danh thành công, hệ thống cần gửi thông báo. Câu **“khi nào gửi?”** thuộc chính sách ứng dụng; câu **“gọi API nhà cung cấp thế nào?”** thuộc infrastructure service. Application có thể khai báo port:

~~~ts
// application/notification-port.ts
export interface EnrollmentNotifier {
  notifyEnrollmentCreated(input: {
    learnerId: string;
    courseId: string;
  }): Promise<void>;
}
~~~

Một EmailEnrollmentNotifierAdapter bên ngoài sẽ hiện thực port bằng SDK hoặc HTTP API. Không đặt SDK trong Domain service. Nếu thông báo phải được gửi đáng tin cậy sau commit, cần cân nhắc outbox, retry có giới hạn và idempotency; việc gửi HTTP đồng bộ sau database commit có thể thất bại dù đăng ký đã được ghi nhận.

Những thành phần như logging, metrics và tracing cũng là quan tâm kỹ thuật. Không đưa logger của framework vào Entity chỉ để ghi một quy tắc; có thể ghi nhận kết quả từ Application hoặc từ adapter/observability infrastructure theo ranh giới đã thiết kế.

### 7.3. Composition root

Composition root kết nối các implementation cụ thể với port và quản lý vòng đời tài nguyên kỹ thuật:

~~~ts
// src/bootstrap/main.ts — minh họa wiring, đã lược bỏ import
const db = new PrismaClient();
const useCase = new EnrollLearner(
  new PrismaCourseReader(db),
  new PrismaLearnerScheduleReader(db),
  new PrismaEnrollmentStore(db),
  new EnrollmentSchedulePolicy(),
);

app.post("/enrollments", enrollLearnerHandler(useCase));
// Bootstrap cũng chịu trách nhiệm đóng db khi ứng dụng dừng.
~~~

Vì Domain service trong ví dụ không có dependency và không giữ trạng thái, composition root có thể tạo một instance và dùng lại. Application service không cần được framework tự động inject nếu constructor injection thuần đã đủ. Dù dùng DI container của framework, các token/decorator/config vẫn nên nằm ở lớp ngoài.

## 8. Hai ví dụ sai ranh giới và cách sửa

### 8.1. Lớp DomainService gọi ORM để tìm dữ kiện

~~~ts
// Ví dụ SAI: Domain biết hạ tầng
import { PrismaClient } from "@prisma/client";

export class EnrollmentScheduleService {
  constructor(private readonly prisma: PrismaClient) {}

  async canEnroll(learnerId: string, courseId: string) {
    const rows = await this.prisma.enrollment.findMany({
      where: { learnerId },
    });
    // Kiểm tra lịch ngay trong cùng phương thức truy vấn dữ liệu.
  }
}
~~~

Lớp này vừa lấy dữ liệu vừa tính quy tắc, nên đổi database sẽ kéo theo sửa chính sách. Tách ra **Application** để gọi LearnerScheduleReader, **Domain service** chỉ nhận các TimeWindow và đánh giá, **Prisma adapter** chịu trách nhiệm query.

### 8.2. Infrastructure service quyết định quy tắc nghiệp vụ

~~~ts
// Ví dụ SAI: chính sách bị khóa trong adapter
async function createEnrollmentViaPrisma(input: EnrollmentInput) {
  if (input.courseId.startsWith("ADV-") && input.learnerLevel < 3) {
    throw new Error("LEARNER_NOT_ELIGIBLE");
  }
  // Thực hiện ghi bằng Prisma...
}
~~~

Quy tắc “khóa nâng cao yêu cầu trình độ tối thiểu” có thể được dùng qua web, CLI hoặc import dữ liệu. Nếu nằm trong persistence adapter, những đường ghi khác dễ bỏ qua điều kiện. Hãy đưa quy tắc về Entity/Domain policy phù hợp; Use Case đảm bảo gọi chính sách đó trước khi ghi.

Không phải mọi validation đều thuộc Domain. Kiểm tra “body có đúng JSON không?” là nhiệm vụ HTTP adapter; kiểm tra “khóa nâng cao yêu cầu trình độ bao nhiêu?” là quy tắc miền. Validation định dạng và validation nghiệp vụ có thể cùng tồn tại mà không trùng vai trò.

## 9. Kiểm thử từng loại service

### 9.1. Domain service: dữ liệu thuần, không có I/O

~~~ts
import { describe, expect, it } from "vitest";
import { TimeWindow } from "../src/domain/time-window";
import {
  EnrollmentSchedulePolicy,
  ScheduleConflict,
} from "../src/domain/enrollment-schedule-policy";

describe("EnrollmentSchedulePolicy", () => {
  const policy = new EnrollmentSchedulePolicy();

  it("không coi hai buổi kề nhau là trùng lịch", () => {
    expect(() => policy.assertCanAdd(
      [new TimeWindow(10, 20)],
      [new TimeWindow(20, 30)],
    )).not.toThrow();
  });

  it("từ chối hai khoảng giao nhau", () => {
    expect(() => policy.assertCanAdd(
      [new TimeWindow(10, 21)],
      [new TimeWindow(20, 30)],
    )).toThrow(ScheduleConflict);
  });
});
~~~

Bài test dùng số nguyên biểu diễn mốc UTC trên cùng thang đo; chỉ kiểm tra quy tắc giao nhau. Với dữ liệu thực, test các trường hợp bao chứa, trùng hoàn toàn, chạm biên, nhiều buổi và vùng thời gian theo chính sách đã thống nhất.

### 9.2. Application service: fake các port, kiểm tra điều phối

~~~ts
import { it, expect } from "vitest";
import { EnrollLearner } from "../src/application/enroll-learner";
import { CourseOffering } from "../src/domain/course-offering";
import { TimeWindow } from "../src/domain/time-window";
import { EnrollmentSchedulePolicy } from "../src/domain/enrollment-schedule-policy";

it("đăng ký khóa mở khi không trùng lịch", async () => {
  let saved = false;
  const useCase = new EnrollLearner(
    {
      findById: async () =>
        new CourseOffering("course-1", true, [new TimeWindow(10, 20)]),
    },
    { listWindows: async () => [new TimeWindow(30, 40)] },
    {
      exists: async () => false,
      addIfAbsent: async () => {
        saved = true;
        return "CREATED";
      },
    },
    new EnrollmentSchedulePolicy(),
  );

  expect(await useCase.execute({
    learnerId: "learner-1",
    courseId: "course-1",
  })).toEqual({ outcome: "CREATED" });
  expect(saved).toBe(true);
});
~~~

Application test không cần chạy HTTP server, database hoặc framework DI. Cần bổ sung các trường hợp khóa học đóng, course không tồn tại, đã đăng ký và domain policy báo SCHEDULE_CONFLICT, đồng thời xác nhận khi có lỗi nghiệp vụ thì port ghi không được gọi.

### 9.3. Infrastructure service: kiểm thử tích hợp và hợp đồng

Với adapter, chỉ fake một interface rồi chứng minh class nhận interface đó chưa đủ để kiểm tra hiệu quả truy vấn, lỗi SQL, transaction hoặc mapping. Nên có integration/contract test cho:

- Chuyển bản ghi course/session thành CourseOffering và TimeWindow đúng, bao gồm UTC.
- Lỗi database, dữ liệu bất thường, bản ghi không tồn tại và ánh xạ lỗi unique.
- Hai yêu cầu đồng thời của **cùng học viên**, cùng hoặc khác khóa học có giờ trùng; xác minh cơ chế nhất quán đã chọn.
- Timeout, retry, phản hồi lỗi và idempotency của email/API bên ngoài.

**Tách ba nhóm test theo ranh giới:** unit test Domain bảo vệ chính sách; unit test Application bảo vệ trình tự và kết quả; integration test Infrastructure bảo vệ contract kỹ thuật. Một nhóm test không thay thế hoàn toàn nhóm còn lại.

## 10. Các hiểu nhầm thường gặp

| Nhận định | Phân tích |
| --- | --- |
| “Mọi nghiệp vụ đều phải nằm trong Domain service.” | Nhiều bất biến tự nhiên thuộc Entity/Value Object; Use Case giữ chính sách điều phối ứng dụng. |
| “Domain service phải gọi repository vì cần nhiều Entity.” | Có thể để Application lấy dữ kiện qua port rồi chuyển vào Domain service; chỉ đưa abstraction vào Domain khi có lý do miền thực sự. |
| “Application service không được có bất kỳ điều kiện nào.” | Nó có thể quyết định trình tự, phân nhánh quy trình, quyền ứng dụng và kết quả use case; tránh lặp quy tắc miền. |
| “Dịch vụ hạ tầng cũng có tên Service, nên được import vào Domain.” | Tên gọi không quyết định hướng phụ thuộc; HTTP client, ORM hoặc SDK cụ thể ở lớp ngoài. |
| “Chỉ cần interface là đúng Clean Architecture.” | Nếu interface nằm trong Infrastructure và Application phải import package ngoài, hướng phụ thuộc vẫn sai. |
| “Domain service chỉ là hàm helper.” | Domain service thể hiện một khái niệm hoặc chính sách miền có ý nghĩa, có tên và kiểm thử nghiệp vụ. |
| “Unit test Domain chạy là đủ để đảm bảo dữ liệu không xung đột.” | Concurrency còn phụ thuộc isolation, transaction và adapter; phải kiểm thử tích hợp. |
| “Một tầng càng nhiều service càng sạch.” | Abstraction không có nhu cầu thực tế làm tăng độ phức tạp; nên ưu tiên trách nhiệm rõ và lý do thay đổi độc lập. |

## 11. Quy trình tách service từ mã hiện có

Giả sử một lớp EnrollmentService hiện tại vừa gọi Prisma, vừa kiểm tra lịch, vừa gửi email:

1. **Ghi lại quy tắc và ca nghiệp vụ:** lớp đóng, trùng lịch, trùng đăng ký, lỗi dịch vụ ngoài, retry, nhiều request đồng thời.
2. **Chỉ ra quyền sở hữu từng quyết định:** CourseOffering sở hữu trạng thái mở; EnrollmentSchedulePolicy sở hữu quy tắc trùng lịch; EnrollLearner sở hữu trình tự; adapter sở hữu truy vấn và giao thức.
3. **Viết unit test cho phép so sánh lịch** trước khi chuyển mã để bảo toàn hành vi.
4. **Đưa Domain service về miền:** đầu vào là TimeWindow hoặc dữ kiện nghiệp vụ thuần; đầu ra là kết quả hoặc lỗi miền.
5. **Định nghĩa outbound ports trong Application:** CourseReader, LearnerScheduleReader, EnrollmentStore và EnrollmentNotifier nếu có nhu cầu.
6. **Tạo adapters hiện thực ports:** mapper giữa Prisma model và Domain; mã HTTP/email chỉ ở phía ngoài.
7. **Giữ orchestration trong Use Case:** lấy dữ liệu → áp dụng Domain policy → thực hiện hành động → trả kết quả; quản lý consistency theo yêu cầu.
8. **Lắp ghép trong composition root và chạy test:** unit cho policy/use case, integration cho database/concurrency và contract của tích hợp.
9. **Kiểm tra import graph:** Domain không import Application/Adapters; Application không import ORM, SDK hoặc web framework; Adapter tham chiếu port phía trong.

Nếu chỉ cần một hàm Domain nhỏ, hãy dùng hàm thuần có tên rõ thay vì tạo class và interface giả. Sự phân tách có giá trị khi giảm lý do thay đổi lẫn nhau, bảo vệ Dependency Rule và giúp kiểm thử.

## 12. Bài tập thực hành

Một nền tảng học tập có lớp StudentEnrollmentService với các phương thức:

- Đọc lớp học và lịch học bằng Prisma.
- Kiểm tra khóa học đã đóng và hai buổi học có trùng giờ hay không.
- Kiểm tra học viên đã đăng ký khóa này chưa.
- Ghi đăng ký, gửi email bằng SDK và trả mã HTTP 201 hoặc 409.

**Yêu cầu:**

1. Phân loại từng hành vi thành Entity/Value Object, Domain service, Application service hoặc Infrastructure service. Giải thích theo **chính sách và lý do thay đổi**, không chỉ theo tên phương thức.
2. Vẽ một sơ đồ với quy ước A → B là hướng import, bảo đảm Domain và Application không import Prisma hoặc Express.
3. Thiết kế chữ ký domain service phát hiện xung đột lịch sao cho có thể gọi trực tiếp trong unit test.
4. Định nghĩa các port mà Use Case cần và các adapter tương ứng.
5. Nêu cách xử lý hai request đăng ký đồng thời vào **hai khóa khác nhau có cùng lịch**, phân biệt rõ trách nhiệm chính sách miền và đảm bảo nhất quán của database.
6. Cho ví dụ một thay đổi chỉ ảnh hưởng Domain service, một thay đổi chỉ ảnh hưởng Application service và một thay đổi chỉ ảnh hưởng Infrastructure service.

**Hướng tự đánh giá:** Nếu đổi Prisma sang SQL driver khác, quy tắc tính giao nhau không đổi. Nếu sửa chính sách “cho phép hai buổi trùng 15 phút”, thay đổi thuộc Domain. Nếu luồng ghi danh cần bước phê duyệt quản trị viên mới, Application sẽ điều phối thêm. Nếu nhà cung cấp email đổi endpoint, adapter gửi thông báo cần sửa. Những thay đổi khác nhau phải có phạm vi ảnh hưởng tương xứng.

## 13. Ghi nhớ

**Domain service** diễn đạt một chính sách nghiệp vụ không thuộc tự nhiên về một Entity hoặc Value Object. **Application service** tổ chức các bước thực hiện mục tiêu người dùng và dùng Domain để ra quyết định. **Infrastructure service** hiện thực cách lấy/lưu dữ liệu và kết nối công nghệ. Chúng phối hợp qua boundary/port/adapter và được lắp ghép tại composition root.

Điều quyết định tính đúng đắn của Clean Architecture là **Dependency Rule**: mã phía trong sở hữu chính sách và hợp đồng cần thiết; mã phía ngoài biết và hiện thực các hợp đồng đó. Đặt đúng trách nhiệm giúp thay đổi chính sách nghiệp vụ mà không sửa driver không liên quan, và thay công nghệ mà không buộc viết lại thuật toán nghiệp vụ.
