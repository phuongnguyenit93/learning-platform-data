# Mô hình các vòng tròn và ý nghĩa của khoảng cách tới lõi nghiệp vụ

## 1. Vì sao Clean Architecture được vẽ bằng những vòng tròn?

Một hệ thống phần mềm thường phải đồng thời giải quyết hai nhóm vấn đề:

- **Chính sách nghiệp vụ:** điều kiện nào cho phép đăng ký một khóa học, khi nào một đơn hàng hợp lệ, cách tính phí, quy tắc phân quyền, trạng thái nào được phép chuyển đổi.
- **Cơ chế kỹ thuật:** nhận HTTP request, vẽ giao diện, truy vấn PostgreSQL, gọi API bên ngoài, ghi log hoặc chạy trong một framework cụ thể.

Hai nhóm có nhịp thay đổi khác nhau. Một quy định đăng ký khóa học có thể tồn tại qua nhiều lần đổi giao diện, framework hoặc cơ sở dữ liệu. Nếu quy định ấy bị trộn trực tiếp vào controller, câu truy vấn SQL hoặc callback của framework, mỗi thay đổi kỹ thuật đều có nguy cơ kéo theo sửa đổi và kiểm thử lại nghiệp vụ.

**Clean Architecture** biểu diễn ranh giới này bằng các vòng tròn đồng tâm. Càng gần tâm, mã nguồn càng thể hiện chính sách mà sản phẩm phải tuân thủ. Càng ra ngoài, mã nguồn càng gắn với cách hệ thống giao tiếp và triển khai chính sách đó. Quy tắc xuyên suốt là **Dependency Rule: sự phụ thuộc của mã nguồn hướng vào trong**, về phía chính sách.

Mục tiêu của bài:

1. Nhận diện vai trò của bốn vùng trong sơ đồ Clean Architecture.
2. Giải thích khoảng cách tới lõi nghiệp vụ phản ánh loại trách nhiệm và mức độ phụ thuộc ra sao.
3. Phân biệt hướng gọi hàm khi chạy với hướng phụ thuộc trong mã nguồn.
4. Áp dụng Dependency Rule qua entity, use case, boundary, adapter và composition root.
5. Nhận ra những trường hợp tách lớp sai hoặc tách lớp quá mức.

## 2. Đọc mô hình từ ngoài vào trong

Sơ đồ dưới đây **trải các vòng tròn thành một hàng** để dễ nhìn hướng phụ thuộc. Trên sơ đồ Clean Architecture nguyên bản, bốn vùng nằm đồng tâm; Entities ở chính giữa, Frameworks & Drivers ở ngoài cùng.

~~~mermaid
flowchart LR
    F["Vòng 4<br/>Frameworks & Drivers<br/>HTTP server, UI framework, DB driver"]
    A["Vòng 3<br/>Interface Adapters<br/>Controller, Presenter, Gateway"]
    U["Vòng 2<br/>Use Cases<br/>Điều phối quy trình ứng dụng"]
    E["Vòng 1 — Lõi<br/>Entities<br/>Quy tắc nghiệp vụ"]

    F -->|"phụ thuộc vào"| A
    A -->|"phụ thuộc vào"| U
    U -->|"phụ thuộc vào"| E
~~~

Mỗi mũi tên minh họa **hướng phụ thuộc được phép**. Trong triển khai thực tế, một vùng ngoài có thể tham chiếu thẳng tới một vùng sâu hơn mà không cần đi qua tất cả các vòng trung gian. Điều bị cấm là mã nguồn ở vòng trong phải biết chi tiết của vòng ngoài.

| Vùng | Câu hỏi chính | Ví dụ trong nền tảng học tập | Những điều không nên buộc lõi phải biết |
| --- | --- | --- | --- |
| **1. Entities — Enterprise Business Rules** | Điều gì luôn đúng trong mô hình nghiệp vụ? | Khóa học đóng đăng ký thì không nhận lượt đăng ký mới; một enrollment có mã người học và khóa học hợp lệ. | HTTP, ORM, tên bảng, thư viện giao diện. |
| **2. Use Cases — Application Business Rules** | Một mục tiêu người dùng được thực hiện qua các bước nào? | Tìm khóa học, kiểm tra điều kiện, lưu đăng ký, trả kết quả. | Route HTTP, câu SQL, kiểu response của Express/NestJS. |
| **3. Interface Adapters** | Dữ liệu đi vào/ra use case được chuyển đổi thế nào? | Controller biến request thành input; presenter tạo response; repository adapter hiện thực cổng lưu dữ liệu. | Không quyết định thay quy tắc nghiệp vụ cốt lõi. |
| **4. Frameworks & Drivers** | Hệ thống chạy và giao tiếp bằng công nghệ nào? | Web server, PostgreSQL driver, thư viện ORM, UI framework, queue client. | Không nên sở hữu chính sách đăng ký khóa học. |

Tên gọi bốn vùng mô tả **vai trò kiến trúc**, không bắt buộc dự án phải có đúng bốn thư mục, bốn package hay bốn lớp trung gian. Một ứng dụng nhỏ có thể tổ chức ít file hơn, miễn phụ thuộc được kiểm soát.

### Vòng 1 — Entities: chính sách nghiệp vụ tương đối độc lập

Entity biểu diễn đối tượng và bất biến của miền nghiệp vụ. Ví dụ, một khóa học có trạng thái mở/đóng đăng ký. Quy tắc “khóa học đã đóng thì không thể nhận đăng ký mới” có thể tồn tại độc lập với trang web hay loại database.

Ở đây, *entity* được hiểu theo Clean Architecture, không đồng nghĩa với **ORM entity** do framework ánh xạ vào bảng. Một đối tượng gắn decorator ORM, tự gọi database hoặc kế thừa base class của framework đang mang chi tiết kỹ thuật; không nên mặc định xem nó là entity lõi.

Entity thường có thể chứa dữ liệu và hành vi, thay vì chỉ là cấu trúc lưu thuộc tính. Nhưng không phải mọi nghiệp vụ đều phải được ép vào một class: value object, domain service hoặc hàm thuần vẫn có thể ở lõi khi chúng thể hiện chính sách miền.

### Vòng 2 — Use Cases: chính sách theo mục tiêu của ứng dụng

Use case trả lời câu hỏi “người học muốn đăng ký khóa học thì hệ thống làm gì?”. Nó điều phối các bước: đọc thông tin khóa học, dùng quy tắc domain để xác nhận, yêu cầu lưu đăng ký và tạo kết quả ứng dụng.

Use case có thể cần đọc/ghi dữ liệu, gửi thông báo hoặc lấy thời gian hiện tại, nhưng nó chỉ nên phụ thuộc vào **cổng giao tiếp (port/interface)** mô tả nhu cầu đó. Nó không cần biết cổng được thực hiện bằng PostgreSQL, Redis hay một API.

Entities và Use Cases đều là phần trong, nhưng mức độ áp dụng khác nhau: quy tắc entity thường là quy tắc miền có thể dùng lại trong nhiều quy trình; quy tắc use case gắn với một tương tác cụ thể của ứng dụng.

### Vòng 3 — Interface Adapters: dịch giữa hai thế giới

Controller diễn giải dữ liệu đầu vào của HTTP, CLI hoặc message queue và gọi use case. Presenter chuyển kết quả use case thành cấu trúc phù hợp với giao diện. Gateway/repository adapter chuyển yêu cầu đọc/ghi ở port thành lời gọi cụ thể tới dịch vụ hoặc database.

Một adapter có thể biết cả **định dạng ngoại vi** lẫn **kiểu dữ liệu nội bộ** vì nhiệm vụ của nó là chuyển đổi giữa hai phía. Ngược lại, use case không nên nhận nguyên request object của framework hoặc trả trực tiếp ORM model.

### Vòng 4 — Frameworks & Drivers: công cụ và cơ chế vận hành

Đây là vị trí của HTTP server, database driver, UI framework, hệ thống gửi sự kiện, công cụ triển khai và cấu hình. Chúng rất quan trọng về kỹ thuật, nhưng đối với chính sách nghiệp vụ, chúng là các **chi tiết có thể thay thế**.

“Để framework ở ngoài” không có nghĩa không dùng framework; nó có nghĩa quyền quyết định nghiệp vụ nằm ở phía trong. Framework tạo điểm vào và kết nối các thành phần, còn quy tắc đăng ký khóa học không phải phụ thuộc vào framework để tồn tại.

## 3. “Khoảng cách tới lõi nghiệp vụ” thực sự có nghĩa gì?

Khoảng cách trong hình là **khoảng cách về trách nhiệm và sự phụ thuộc**, không phải khoảng cách thư mục, số dòng code, thời gian chạy hay số lời gọi hàm.

Khi đi từ ngoài vào trong:

- **Tính đặc thù công nghệ giảm:** ở ngoài có câu SQL và HTTP status; ở gần lõi có “khóa học”, “người học”, “được phép đăng ký”.
- **Mức độ sở hữu chính sách tăng:** phần trong quyết định hành vi nghiệp vụ; phần ngoài dịch và thực hiện yêu cầu qua công cụ.
- **Nhu cầu biết chi tiết bên ngoài giảm:** entity không phải import router, database driver hay giao diện; use case chỉ cần các hợp đồng nó tiêu thụ.
- **Khả năng thay thế cơ chế bên ngoài tăng:** có thể viết adapter mới để đưa cùng use case lên REST API, CLI hoặc job nền.

Ví dụ ba thay đổi:

| Thay đổi | Vùng thường chịu tác động chính | Ý nghĩa của khoảng cách |
| --- | --- | --- |
| Chuyển từ REST sang nhận sự kiện từ queue | Frameworks & Drivers, inbound adapter | Cách đưa input vào thay đổi; chính sách đăng ký vẫn được gọi như cũ nếu hợp đồng đầu vào không đổi. |
| Thay PostgreSQL bằng dịch vụ lưu trữ khác | Gateway adapter và cấu hình lắp ghép | Use case giữ nguyên interface lưu đăng ký; thay implementation ở ngoài. |
| Không cho đăng ký khi khóa học đã đóng | Entity/domain policy, có thể cả use case và kiểm thử | Đây là **thay đổi nghiệp vụ thực sự**, nên có lý do chính đáng để sửa vòng trong. |

**Không nên diễn giải thành “càng ở trong thì không bao giờ thay đổi”.** Chính sách nghiệp vụ vẫn thay đổi khi sản phẩm thay đổi. Điểm cốt lõi là thay đổi từ framework, UI hoặc hạ tầng không được tự động lan vào lõi. Tương tự, không phải mọi class nằm trong thư mục `domain` đều mặc nhiên tuân thủ kiến trúc: hãy xem import và trách nhiệm thực tế của nó.

## 4. Dependency Rule và chiều đi của dữ liệu

Dependency Rule phát biểu: **mã nguồn của vòng trong không tham chiếu tên, kiểu hay module thuộc vòng ngoài**. Một entity không import ORM model. Một use case không import database adapter hoặc HTTP controller.

Điều này dễ gây nhầm lẫn khi use case cần lưu dữ liệu: lúc chương trình chạy, use case rõ ràng phải “gọi xuống database”. Nhưng **luồng điều khiển lúc chạy** khác với **phụ thuộc tại thời điểm viết/biên dịch mã**.

~~~mermaid
flowchart TB
    C["HTTP Controller<br/>(adapter đầu vào)"]
    UC["EnrollStudent<br/>(use case)"]
    P["EnrollmentStore<br/>(port do use case sở hữu)"]
    R["PgEnrollmentStore<br/>(adapter đầu ra)"]
    DB[("PostgreSQL")]

    C -->|"gọi execute"| UC
    UC -->|"gọi interface"| P
    R -.->|"implements / phụ thuộc vào"| P
    R -->|"gửi SQL"| DB
~~~

Trong sơ đồ, đường từ use case đến port là một lời gọi qua interface; adapter cụ thể **phụ thuộc vào port** để hiện thực nó. Composition root bên ngoài chọn adapter nào được gắn vào use case.

Phân biệt hai góc nhìn:

1. **Luồng chạy:** controller nhận request → use case chạy → cổng lưu dữ liệu chuyển lời gọi tới adapter → database trả kết quả.
2. **Hướng phụ thuộc mã nguồn:** controller import use case; use case khai báo/sử dụng port thuộc vùng trong; adapter import port và các kiểu nghiệp vụ. Không có import từ use case đến adapter hay database driver.

Cơ chế biến một nhu cầu gọi ra ngoài thành phụ thuộc hướng vào trong được gọi là **đảo ngược phụ thuộc (Dependency Inversion)**. Nó cho phép chính sách định nghĩa hợp đồng và hạ tầng tự tuân theo hợp đồng đó.

### Dữ liệu đi qua ranh giới bằng gì?

Một boundary tốt có input/output được thiết kế cho mục đích nghiệp vụ: mã người học, mã khóa học, kết quả “đã tạo” hoặc “đã tồn tại”. Các cấu trúc này có thể là object thường, DTO thuần hoặc value object.

Tránh đẩy nguyên **HTTP request/response**, **ORM record**, **SQL transaction object** hay exception gắn với framework vào entity/use case. Adapter chịu trách nhiệm chuyển đổi chúng. Nếu cần trình bày thông điệp đa ngôn ngữ, controller/presenter có thể ánh xạ **mã lỗi nghiệp vụ** sang status, thông điệp và định dạng phù hợp.

## 5. Ví dụ xuyên suốt: đăng ký một khóa học

Giả sử một nền tảng có các yêu cầu:

- Khóa học đang mở mới nhận đăng ký.
- Mỗi cặp người học – khóa học chỉ có một bản ghi đăng ký.
- API trả kết quả “đã đăng ký” hoặc “đã tồn tại”.
- Hệ thống hiện dùng HTTP và PostgreSQL nhưng có thể đổi về sau.

Ví dụ TypeScript sau tập trung vào **ranh giới kiến trúc**. Một số phần như router, pool database và khai báo import được giản lược để làm rõ trách nhiệm.

### Bước 1 — Entity giữ quy tắc miền

~~~typescript
// domain/entities.ts
export class Course {
  constructor(
    public readonly id: string,
    private readonly enrollmentOpen: boolean
  ) {}

  ensureEnrollmentAllowed(): void {
    if (!this.enrollmentOpen) {
      throw new Error("ENROLLMENT_CLOSED");
    }
  }
}

export class Enrollment {
  constructor(
    public readonly studentId: string,
    public readonly courseId: string
  ) {
    if (!studentId.trim() || !courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT");
    }
  }
}
~~~

**Course** kiểm tra chính sách “đang mở mới được đăng ký”; **Enrollment** bảo vệ dữ liệu tối thiểu của một đăng ký. Chúng không biết kết quả được gửi qua HTTP hay được lưu vào bảng nào.

### Bước 2 — Use case định nghĩa các port mình cần

~~~typescript
// application/enroll-student.ts
import { Course, Enrollment } from "../domain/entities";

// Port đầu ra nằm trong vòng ứng dụng, không phụ thuộc PostgreSQL.
export interface CourseLookup {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentStore {
  saveIfAbsent(enrollment: Enrollment): Promise<"created" | "exists">;
}

export type EnrollInput = {
  studentId: string;
  courseId: string;
};

export type EnrollResult = {
  outcome: "enrolled" | "already-enrolled";
};

export class EnrollStudent {
  constructor(
    private readonly courses: CourseLookup,
    private readonly enrollments: EnrollmentStore
  ) {}

  async execute(input: EnrollInput): Promise<EnrollResult> {
    const course = await this.courses.findById(input.courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");

    course.ensureEnrollmentAllowed();

    const enrollment = new Enrollment(input.studentId, input.courseId);
    const outcome = await this.enrollments.saveIfAbsent(enrollment);

    return {
      outcome: outcome === "created" ? "enrolled" : "already-enrolled"
    };
  }
}
~~~

**EnrollStudent** quyết định thứ tự và ý nghĩa các bước. Cách tìm khóa học và lưu đăng ký nằm sau hai port **CourseLookup** và **EnrollmentStore**. Nếu ứng dụng chuyển sang một loại database khác, use case không phải import thêm thư viện.

Chọn **saveIfAbsent** thay vì gọi riêng “kiểm tra tồn tại” rồi “insert” cũng là một quyết định hợp đồng đáng chú ý. Hai request đồng thời có thể cùng thấy “chưa tồn tại”; một thao tác lưu nguyên tử giúp adapter đảm bảo không tạo bản ghi trùng. Ràng buộc duy nhất ở database là biện pháp thực thi nhất quán với chính sách này.

### Bước 3 — Adapter biến port thành thao tác hạ tầng

~~~typescript
// adapters/persistence/pg-enrollment-store.ts
import { Enrollment } from "../../domain/entities";
import { EnrollmentStore } from "../../application/enroll-student";

type Database = {
  query(
    sql: string,
    values: readonly unknown[]
  ): Promise<{ rowCount: number | null }>;
};

export class PgEnrollmentStore implements EnrollmentStore {
  constructor(private readonly database: Database) {}

  async saveIfAbsent(enrollment: Enrollment): Promise<"created" | "exists"> {
    const result = await this.database.query(
      "INSERT INTO enrollments (student_id, course_id) " +
        "VALUES ($1, $2) " +
        "ON CONFLICT (student_id, course_id) DO NOTHING",
      [enrollment.studentId, enrollment.courseId]
    );

    return result.rowCount === 1 ? "created" : "exists";
  }
}
~~~

Đoạn này dùng cú pháp PostgreSQL và giả định bảng có **UNIQUE(student_id, course_id)**. Adapter chịu trách nhiệm hiểu câu SQL, driver và ánh xạ kết quả. Nó import interface **EnrollmentStore** được định nghĩa ở vùng trong; **EnrollStudent** không import **PgEnrollmentStore**.

Một adapter khác có thể dùng API bên ngoài hoặc bộ nhớ trong lúc kiểm thử, miễn bảo đảm đúng hợp đồng **saveIfAbsent**. Trong hệ thống thực, cần bổ sung cách xử lý lỗi lưu trữ, transaction nếu nhiều bản ghi phải cập nhật cùng lúc, và đồng bộ việc kiểm tra trạng thái khóa học khi có cập nhật cạnh tranh.

### Bước 4 — Controller biến HTTP thành lời gọi ứng dụng

~~~typescript
// adapters/http/enrollment-controller.ts
import { EnrollStudent } from "../../application/enroll-student";

type HttpRequest = { body: Record<string, unknown> };
type HttpResponse = {
  status: number;
  body: Record<string, unknown>;
};

export class EnrollmentController {
  constructor(private readonly enrollStudent: EnrollStudent) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const { studentId, courseId } = request.body;

    if (
      typeof studentId !== "string" ||
      typeof courseId !== "string" ||
      !studentId.trim() ||
      !courseId.trim()
    ) {
      return { status: 400, body: { error: "INVALID_INPUT" } };
    }

    try {
      const result = await this.enrollStudent.execute({ studentId, courseId });
      return {
        status: result.outcome === "enrolled" ? 201 : 200,
        body: { status: result.outcome }
      };
    } catch (error) {
      if (error instanceof Error && error.message === "COURSE_NOT_FOUND") {
        return { status: 404, body: { error: "COURSE_NOT_FOUND" } };
      }
      if (error instanceof Error && error.message === "ENROLLMENT_CLOSED") {
        return { status: 409, body: { error: "ENROLLMENT_CLOSED" } };
      }
      throw error;
    }
  }
}
~~~

Kiểm tra hình dạng input và chọn HTTP status là công việc của adapter. Quy tắc “khóa học đóng thì không cho đăng ký” vẫn thuộc entity. Trong sản phẩm thực tế, có thể thay chuỗi lỗi bằng kiểu lỗi nghiệp vụ có cấu trúc; nguyên tắc phân ranh giới không đổi.

### Bước 5 — Composition root nối các thành phần

~~~typescript
// bootstrap.ts (phác họa composition root ở vòng ngoài)
const database = createPostgresConnection(configuration);
const courseLookup = new PgCourseLookup(database);
const enrollmentStore = new PgEnrollmentStore(database);

const enrollStudent = new EnrollStudent(courseLookup, enrollmentStore);
const controller = new EnrollmentController(enrollStudent);

httpRouter.post("/enrollments", async (req, res) => {
  const response = await controller.handle({ body: req.body });
  res.status(response.status).json(response.body);
});
~~~

**Composition root** là nơi tạo instance và ghép dependency thật. Đoạn phác họa giả định **PgCourseLookup**, **createPostgresConnection**, **httpRouter** và **configuration** đã được định nghĩa ở tầng ngoài. Đây là code minh họa cách lắp ghép, không phải chương trình độc lập có thể chạy ngay.

Chú ý: composition root được phép biết cả adapter lẫn use case để tạo graph phụ thuộc. Việc nó import nhiều lớp **không vi phạm Dependency Rule**, vì chính nó nằm ở biên ngoài.

### Khi chạy, việc gì xảy ra?

~~~mermaid
sequenceDiagram
    participant Web as HTTP / Controller
    participant UC as EnrollStudent
    participant Domain as Course
    participant Lookup as CourseLookup (port)
    participant Store as EnrollmentStore (port)
    participant DB as PostgreSQL adapter / DB

    Web->>UC: execute(studentId, courseId)
    UC->>Lookup: findById(courseId)
    Lookup-->>UC: Course | null
    UC->>Domain: ensureEnrollmentAllowed()
    Domain-->>UC: hợp lệ hoặc lỗi nghiệp vụ
    UC->>Store: saveIfAbsent(Enrollment)
    Store->>DB: INSERT ... ON CONFLICT
    DB-->>Store: created / exists
    Store-->>UC: created / exists
    UC-->>Web: enrolled / already-enrolled
~~~

Sơ đồ sequence hiển thị **thứ tự lời gọi lúc chạy**; để hiện thực chính xác, các adapter cụ thể đứng đằng sau các port. Không được suy từ mũi tên sequence rằng source code của use case có quyền import PostgreSQL.

## 6. Thay đổi yêu cầu sẽ lan đến đâu?

Xét ba yêu cầu tiếp theo trong cùng hệ thống:

**Tình huống A — Thêm giao diện dòng lệnh cho quản trị viên.** Tạo một CLI adapter để đọc tham số và gọi **EnrollStudent**. CLI có thể trình bày kết quả dưới dạng văn bản; use case, entity và persistence port vẫn có thể giữ nguyên.

**Tình huống B — Chuyển sang MongoDB.** Viết **MongoEnrollmentStore** và **MongoCourseLookup** hiện thực các port sẵn có; sửa composition root. Cần bảo đảm semantic tương đương, đặc biệt tính nguyên tử của **saveIfAbsent** và uniqueness; chỉ đổi tên công nghệ không tự bảo đảm hành vi tương đương.

**Tình huống C — Chỉ mở đăng ký từ 8:00 đến 17:00 theo múi giờ cấu hình.** Đây là quy tắc nghiệp vụ, vì vậy phải cập nhật chính sách bên trong và kiểm thử. Nếu cần thời gian hiện tại, use case/domain nhận thời gian làm input hoặc định nghĩa một port **Clock**; adapter ngoài cung cấp đồng hồ thật. Không đọc trực tiếp thời gian hệ thống ở một nơi mà kiểm thử nghiệp vụ cần kiểm soát.

Khoảng cách tới tâm vì thế giúp khoanh vùng câu hỏi: **“Thứ thay đổi là chính sách hay cơ chế thực hiện chính sách?”** Nếu là cơ chế, hãy kiểm tra vòng ngoài trước. Nếu là quy tắc nghiệp vụ, hãy sửa vòng trong và cho các adapter tiếp tục tôn trọng hợp đồng mới.

## 7. Các vi phạm Dependency Rule thường gặp

| Dấu hiệu | Tại sao sai ranh giới? | Hướng xử lý |
| --- | --- | --- |
| Use case khởi tạo ORM client rồi truy vấn trực tiếp. | Chính sách ứng dụng bị buộc vào thư viện và schema database. | Định nghĩa port theo nhu cầu use case; đưa truy vấn ra adapter. |
| Entity chứa decorator gắn với ORM và method gọi network. | Mô hình miền cần framework để được nạp hoặc kiểm thử. | Dùng domain entity độc lập; ánh xạ sang persistence model trong adapter. |
| Controller quyết định khóa học có được mở đăng ký hay không. | Một chính sách bị rải ở từng kênh đầu vào; CLI/job có thể bỏ sót. | Đưa quy tắc vào entity/domain hoặc use case thích hợp. |
| Use case nhận nguyên đối tượng request của Express/NestJS. | Hợp đồng ứng dụng đổi theo framework giao tiếp. | Chuyển request thành input DTO thuần ngay tại controller. |
| Use case trả ORM model để giao diện sử dụng. | Cấu trúc database rò rỉ lên response và UI. | Trả output DTO hoặc kiểu ứng dụng; presenter ánh xạ ra JSON. |
| Interface repository đặt trong package hạ tầng rồi use case import từ đó. | Tên interface trông có vẻ trừu tượng, nhưng chiều phụ thuộc vẫn hướng ra ngoài. | Đặt port ở vùng trong tiêu thụ nó; adapter ở ngoài implement. |
| Thêm service, interface, mapper cho mọi hàm rất nhỏ dù không có ranh giới cần bảo vệ. | Tăng số lớp gián tiếp, khó đọc và khó thay đổi mà không giảm coupling đáng kể. | Chỉ tạo abstraction tại ranh giới có nhu cầu thay đổi/kiểm thử rõ ràng. |

Một cách kiểm tra nhanh là đọc các lệnh **import**: thư mục domain có import package của framework không? Application có import adapter, ORM hoặc HTTP không? Chúng có thể là dấu hiệu vi phạm ngay cả khi sơ đồ kiến trúc được vẽ rất đẹp.

## 8. Kiểm thử chứng minh lõi được tách ra

Use case trong ví dụ có thể được kiểm thử bằng các implementation in-memory của port, không cần khởi chạy HTTP server hay PostgreSQL:

~~~typescript
// test ý tưởng: chỉ cần các port và đối tượng domain
import { strict as assert } from "node:assert";
import { Course } from "../domain/entities";
import {
  EnrollStudent,
  CourseLookup,
  EnrollmentStore
} from "../application/enroll-student";

const courses: CourseLookup = {
  async findById(id) {
    return new Course(id, true);
  }
};

const enrollments: EnrollmentStore = {
  async saveIfAbsent() {
    return "created";
  }
};

const useCase = new EnrollStudent(courses, enrollments);
const result = await useCase.execute({
  studentId: "student-17",
  courseId: "course-42"
});

assert.deepEqual(result, { outcome: "enrolled" });
~~~

Để kiểm thử có giá trị hơn, nên bổ sung các trường hợp khóa học không tồn tại, khóa học đóng, đăng ký đã tồn tại, và adapter xử lý yêu cầu đồng thời. Unit test chỉ xác nhận logic của use case; **integration test** với database thật vẫn cần để xác minh unique constraint và tính nguyên tử của câu lệnh lưu.

Với dự án lớn, quy tắc phụ thuộc còn có thể được kiểm tra tự động bằng lint/kiểm tra import: **domain không import application hoặc adapter; application không import adapter hay framework; adapter được phép import contract vùng trong**. Cấu trúc thư mục có thể khác nhau, nhưng phép kiểm tra phải bám vào hướng phụ thuộc thực.

## 9. Phân biệt trách nhiệm khi thiết kế một tính năng mới

Khi nhận yêu cầu mới, hãy lần lượt tự hỏi:

1. **Quy tắc này có đúng dù bỏ HTTP, database và UI không?** Nếu có, nhiều khả năng nó thuộc entity/domain.
2. **Đây có phải chuỗi bước để đạt một mục tiêu người dùng không?** Nếu có, hãy xem nó như use case.
3. **Đây là cách đổi dữ liệu giữa một bên ngoài và contract nội bộ?** Nếu có, hãy xem nó như adapter.
4. **Nó cần biết SQL, router, driver, framework hoặc cấu hình khởi động?** Nếu có, hãy đặt chi tiết ở vòng ngoài.
5. **Use case cần một dịch vụ bên ngoài?** Hãy để vùng trong mô tả port theo ngôn ngữ nghiệp vụ, rồi cung cấp implementation ở ngoài.
6. **Có thể chạy unit test cho quy tắc mà không khởi động framework hay database không?** Nếu không, cần xem lại phụ thuộc hoặc ranh giới.

Không phải mọi hệ thống đều cần vẽ đủ bốn vòng trong code. Mục tiêu là **lõi nghiệp vụ tự biểu đạt được chính sách của nó**, các use case tổ chức hành vi ứng dụng, và adapter/framework có thể thay đổi với tác động được kiểm soát.

## 10. Tự kiểm tra hiểu bài

**Câu hỏi 1.** Nếu lớp **EnrollStudent** import trực tiếp **PgEnrollmentStore** nhưng chỉ gọi một method khai báo trong interface, Dependency Rule có được đáp ứng không?

**Gợi ý:** Không. Dù có interface, use case vẫn phụ thuộc vào tên/class ở vòng ngoài. Cần để use case nhận một port thuộc vùng trong qua constructor.

**Câu hỏi 2.** Nếu chuyển từ web sang mobile app, tất cả use case có phải viết lại không?

**Gợi ý:** Không nhất thiết. Có thể thêm adapter/controller và presenter cho kênh mới; use case chỉ đổi khi yêu cầu ứng dụng hay hợp đồng nghiệp vụ thật sự thay đổi.

**Câu hỏi 3.** Đặt mọi file trong thư mục tên **domain** có làm hệ thống tuân thủ Clean Architecture không?

**Gợi ý:** Không. Phải xét nội dung, lệnh import, nơi định nghĩa port và chiều phụ thuộc thực tế.

**Câu hỏi 4.** Một lệnh **saveIfAbsent** cần tính nguyên tử, vậy có mâu thuẫn khi domain không biết database không?

**Gợi ý:** Không. Port quy định kết quả/hành vi cần bảo đảm; adapter dùng cơ chế kỹ thuật, ví dụ unique constraint và câu lệnh insert phù hợp, để thực hiện hợp đồng đó.

### Ghi nhớ

**Bốn vòng tròn cho biết nơi đặt trách nhiệm; Dependency Rule cho biết hướng phụ thuộc.** Càng gần lõi, thành phần càng phải được diễn đạt bằng khái niệm và chính sách nghiệp vụ thay vì chi tiết công nghệ. Khi một cơ chế bên ngoài đổi, mục tiêu là giữ cho những chính sách không liên quan được ổn định; khi nghiệp vụ đổi, ta sửa đúng nơi sở hữu chính sách ấy.
