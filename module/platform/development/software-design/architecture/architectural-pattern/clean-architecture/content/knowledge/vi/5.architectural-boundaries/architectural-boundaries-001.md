# Xác định ranh giới theo chính sách, quyền sở hữu và lý do thay đổi

## 1. Vì sao phải xác định ranh giới kiến trúc?

Trong một nền tảng học tập, quy tắc **học viên chỉ được đăng ký khóa học còn mở** có thể tồn tại trong nhiều năm; biểu mẫu đăng ký, thư viện HTTP, cấu trúc bảng cơ sở dữ liệu và API kiểm tra trạng thái học viên có thể thay đổi thường xuyên hơn. Nếu tất cả nằm trong cùng một controller hoặc một class phụ thuộc ORM, mỗi lần đổi công nghệ đều có nguy cơ làm thay đổi hoặc phá vỡ chính sách đăng ký.

**Ranh giới kiến trúc (architectural boundary)** là đường phân chia trách nhiệm và phụ thuộc giữa các thành phần có chính sách, người quyết định hoặc động lực thay đổi khác nhau. Ranh giới cho biết thành phần nào **sở hữu quyết định**, thành phần nào chỉ **thực thi hoặc chuyển đổi** quyết định đó, và các thành phần được phép giao tiếp qua **hợp đồng** nào.

Trong **Clean Architecture**, ranh giới được củng cố bằng **Dependency Rule**: phụ thuộc mã nguồn hướng vào phía trong, nơi đặt các chính sách nghiệp vụ ổn định hơn. Entities và Use Cases không import chi tiết giao diện, cơ sở dữ liệu, framework hay SDK. Các chi tiết đó được nối với chính sách bên trong qua boundary, port, adapter và composition root.

Bài này tập trung vào **cách chọn vị trí ranh giới** dựa trên ba câu hỏi:

1. **Chính sách:** Thành phần đang bảo vệ quyết định hoặc bất biến nghiệp vụ nào?
2. **Quyền sở hữu:** Ai có thẩm quyền thay đổi quyết định và ai sở hữu hợp đồng/dữ liệu?
3. **Lý do thay đổi:** Những sự kiện nào khiến thành phần phải sửa, và các sự kiện đó có thực sự liên quan với nhau không?

Kết quả mong đợi là một bản đồ trách nhiệm và phụ thuộc có thể kiểm chứng bằng mã nguồn và kiểm thử, thay vì chỉ có các thư mục đặt tên `domain`, `application`, `infrastructure`.

## 2. Hiểu đúng về ranh giới

Một ranh giới có thể tồn tại giữa các hàm, class, module, package, tiến trình hay hệ thống. Nó **không tự động đồng nghĩa** với microservice, database riêng, API qua mạng hoặc một tầng thư mục. Ví dụ, `EnrollmentService` và `PrismaEnrollmentRepository` có thể chạy trong cùng một process nhưng vẫn được ngăn cách bởi một interface thuộc Application.

Ranh giới đủ rõ thường có bốn đặc điểm:

| Đặc điểm | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Trách nhiệm** | Mỗi phía có nhiệm vụ nào? | Use case quyết định có tạo đăng ký; adapter thực hiện lệnh ghi |
| **Hợp đồng** | Phía trong yêu cầu đầu vào/đầu ra gì? | `EnrollmentWriter.addIfAbsent(...)` |
| **Quyền sở hữu** | Ai có quyền sửa ý nghĩa hợp đồng? | Nhóm phụ trách nghiệp vụ đăng ký xác định “trùng đăng ký”; nhóm lưu trữ chọn cách đảm bảo unique |
| **Hướng phụ thuộc** | Mã nguồn bên nào phải biết bên nào? | `PrismaEnrollmentWriter → EnrollmentWriter`; không có cạnh ngược từ use case tới Prisma |

### 2.1. Ranh giới không phải là sự cô lập tuyệt đối

Use case vẫn cần lấy dữ liệu từ cơ sở dữ liệu và dịch vụ ngoài. Ranh giới không cấm tương tác; nó quy định **ai định nghĩa giao tiếp** và **chi tiết nào được phép đi qua**. Khi use case gọi một port, hệ thống thực thi lời gọi đó qua adapter đã được lắp ghép lúc khởi động. Lời gọi lúc chạy có thể đi từ trong ra ngoài, trong khi import và phụ thuộc mã nguồn vẫn hướng vào trong.

Tương tự, một hệ thống không thể hoàn toàn độc lập với mọi thay đổi. Khi **ý nghĩa nghiệp vụ** thay đổi, entity hoặc use case có thể và nên thay đổi. Mục đích của ranh giới là tránh để thay đổi không liên quan, như tên bảng hoặc định dạng JSON của nhà cung cấp, lan đến chính sách nghiệp vụ.

## 3. Trục thứ nhất: xác định ranh giới theo chính sách

**Chính sách** là quy tắc quyết định điều gì được phép, bắt buộc hoặc được tính như thế nào. Trong Clean Architecture có thể phân biệt hai mức thường gặp:

- **Chính sách nghiệp vụ cốt lõi (Domain/Entities):** bất biến và quy tắc gắn với khái niệm nghiệp vụ, cần nhất quán qua nhiều cách sử dụng. Ví dụ: không được đăng ký vào một khóa học đã đóng.
- **Chính sách ứng dụng (Use Cases):** trình tự và điều kiện phối hợp để hoàn thành một mục tiêu người dùng. Ví dụ: lấy khóa học, kiểm tra tình trạng học viên, tạo đăng ký duy nhất và trả kết quả.

Controller, repository adapter và HTTP client có thể chứa **quy tắc kỹ thuật** như đọc tham số URL, xác thực payload, ánh xạ model, timeout hoặc phân loại lỗi transport. Chúng không nên tự quyết định lại điều kiện nghiệp vụ.

### 3.1. Phân biệt chính sách với chi tiết triển khai

| Quyết định hoặc thao tác | Vị trí sở hữu phù hợp | Vì sao? |
| --- | --- | --- |
| Khóa học đóng thì không thể đăng ký | Domain entity hoặc domain policy | Quy tắc đúng bất kể giao diện hay hệ lưu trữ |
| Khi nào tiến hành kiểm tra và lưu đăng ký | Application use case | Thuộc quy trình đăng ký |
| “Đăng ký trùng” được xem là lỗi hay kết quả đã có | Application policy | Thuộc ngữ nghĩa thao tác đăng ký |
| Kiểu JSON của request `POST /enrollments` | HTTP adapter | Phụ thuộc kênh giao tiếp |
| Tên bảng, tên cột, cú pháp upsert | Persistence adapter | Phụ thuộc công nghệ lưu trữ |
| Endpoint và JSON của dịch vụ trạng thái học viên | Integration adapter | Phụ thuộc giao thức đối tác |
| Cách bảo đảm lưu duy nhất khi có hai request đồng thời | Port nêu yêu cầu nhất quán; adapter/database hiện thực | Nghiệp vụ sở hữu **điều kiện**, hạ tầng cung cấp **cơ chế** |

Không nhất thiết đặt mọi `if` trong Entity. Một điều kiện chỉ phục vụ orchestration của một use case có thể nằm trong Application; một bất biến có ý nghĩa rộng, tái sử dụng và cần được bảo vệ xuyên các luồng nên nằm gần mô hình Domain. Quy tắc được đặt ở đâu phải dựa vào **ý nghĩa và phạm vi áp dụng**, không dựa vào số dòng code.

### 3.2. Xác định bất biến trước khi thiết kế interface

Giả sử hệ thống cho phép đăng ký khóa học. Các bất biến và yêu cầu cần được ghi thành câu có thể kiểm chứng:

1. Khóa học không nhận đăng ký khi đã đóng.
2. Học viên phải có trạng thái hoạt động để đăng ký.
3. Một cặp `(courseId, studentId)` có tối đa một đăng ký.
4. Khi dịch vụ kiểm tra trạng thái không khả dụng, hệ thống phải báo lỗi tích hợp hoặc xử lý theo chính sách đã thống nhất, không tự suy diễn “học viên không hoạt động”.

Các câu này nói về **điều phải đúng**. Chúng chưa nói dùng Express, Prisma, PostgreSQL hay REST. Tách bất biến khỏi lựa chọn công nghệ là bước đầu để vạch ranh giới.

## 4. Trục thứ hai: xác định quyền sở hữu

**Quyền sở hữu** không chỉ là người đang viết code. Có ít nhất ba loại sở hữu cần phân biệt:

| Loại sở hữu | Ý nghĩa | Ví dụ trong hệ thống học tập |
| --- | --- | --- |
| **Sở hữu chính sách** | Ai được quyết định ý nghĩa quy tắc và chấp nhận thay đổi? | Người phụ trách nghiệp vụ đăng ký xác định điều kiện đủ để ghi danh |
| **Sở hữu hợp đồng/dữ liệu** | Thành phần nào có thẩm quyền định nghĩa schema hoặc API mà bên khác phải tuân thủ? | Application sở hữu `StudentStatus` port; dịch vụ hồ sơ học viên sở hữu API và dữ liệu trạng thái thật |
| **Sở hữu vận hành/triển khai** | Ai bảo trì phương thức cung cấp dữ liệu và xử lý sự cố? | Nhóm tích hợp bảo trì HTTP adapter; nhóm hạ tầng quản lý database |

Ba loại sở hữu có thể thuộc những người hoặc nhóm khác nhau. Chẳng hạn, use case được quyền nói **“tôi cần biết học viên có đang hoạt động không”**, nhưng không được tự định nghĩa lại **“tài khoản đang hoạt động”** nếu trạng thái đó là chính sách của hệ thống hồ sơ học viên. Use case tiêu thụ dữ kiện theo hợp đồng; adapter chuyển từ API bên ngoài sang hợp đồng của ứng dụng.

Nếu hai nhóm thường xuyên sửa cùng một module vì các lý do độc lập, đó có thể là tín hiệu module đang chứa nhiều trách nhiệm. Ngược lại, nhiều nhóm sử dụng chung một quy tắc không có nghĩa cần sao chép quy tắc vào từng module; hãy làm rõ nơi sở hữu quy tắc và cách các nơi khác sử dụng nó.

### 4.1. Hợp đồng thuộc về bên cần hành vi

Với các thao tác gọi ra hạ tầng, một nguyên tắc thực dụng là **consumer-side port**: Application định nghĩa cổng theo điều nó cần, adapter phải đáp ứng cổng đó.

```ts
// application/ports.ts
import type { Course } from "../domain/course";

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export interface StudentStatus {
  isActive(studentId: string): Promise<boolean>;
}

export interface EnrollmentWriter {
  // Thao tác nguyên tử: true nếu tạo mới, false nếu đã tồn tại.
  addIfAbsent(courseId: string, studentId: string): Promise<boolean>;
}
```

Những port này không chứa từ `Prisma`, `REST`, `PostgreSQL` hay tên nhà cung cấp. Chúng mô tả nhu cầu từ góc nhìn use case. Adapter được quyền chọn công nghệ để thực hiện contract, nhưng không được tự ý thay đổi ý nghĩa “nguyên tử” của `addIfAbsent`.

Lưu ý: **sở hữu hợp đồng không đồng nghĩa sở hữu dữ liệu gốc**. Ứng dụng đăng ký sở hữu cách nó đặt câu hỏi `isActive()`; dịch vụ học viên vẫn là nơi có thẩm quyền đối với dữ liệu tài khoản. Nếu có khác biệt ngữ nghĩa, phải thống nhất hợp đồng, không che giấu bằng cách tùy ý ánh xạ dữ liệu.

### 4.2. Ownership của API không tự quyết định ranh giới Domain

Một nhóm có thể chịu trách nhiệm cả database lẫn API, nhưng việc đó không khiến kiểu dữ liệu ORM trở thành kiểu dữ liệu Domain. Việc tổ chức nhân sự có thể thay đổi; ranh giới mã nguồn nên dựa trên trách nhiệm và chính sách. Sơ đồ kiến trúc cần ghi rõ **ai duyệt thay đổi hợp đồng**, nhưng không nên biến sơ đồ tổ chức hiện tại thành toàn bộ cấu trúc module.

## 5. Trục thứ ba: gom các phần có cùng lý do thay đổi

**Lý do thay đổi (reason to change)** là loại quyết định hoặc biến cố khiến một thành phần cần sửa. Đây là cách cụ thể hóa nguyên tắc Single Responsibility: một module nên có một trách nhiệm mạch lạc với một tập tác nhân hoặc nguồn quyết định rõ ràng, thay vì chịu những yêu cầu thay đổi không liên quan.

Ví dụ đối với chức năng đăng ký:

| Sự kiện thay đổi | Nguồn quyết định | Thành phần lý tưởng chịu ảnh hưởng |
| --- | --- | --- |
| Khóa học chỉ nhận đăng ký trong khung thời gian cho phép | Chính sách đào tạo | Domain policy và có thể use case |
| Phải ghi nhận kết quả đăng ký là “đã tồn tại” thay vì tạo lỗi | Quy định nghiệp vụ đăng ký | Application use case / output contract |
| Màn hình web chuyển sang mobile | Thiết kế trải nghiệm và kênh nhập | Inbound adapter, presenter |
| API hồ sơ học viên đổi tên trường `active` thành `enabled` | Nhà cung cấp dịch vụ | Outbound adapter tương ứng |
| Chuyển từ Prisma sang driver truy vấn khác | Quyết định kỹ thuật lưu trữ | Persistence adapter, cấu hình |
| Thay cách cấp phát connection pool | Vận hành hạ tầng | Driver configuration / composition root |

Nếu một class phải sửa cho **tất cả** các lý do trên, ranh giới đang quá rộng. Nếu hai class luôn thay đổi cùng nhau vì **cùng một quyết định nghiệp vụ** và không có lý do độc lập để tách, chia nhỏ thêm có thể chỉ tăng chi phí truyền dữ liệu và điều phối.

Không nên suy luận rằng “ít lần thay đổi” đồng nghĩa “thuộc Domain”. Có những component hiếm thay đổi nhưng vẫn là driver ngoài; và có chính sách nghiệp vụ thay đổi thường xuyên. **Nguồn và ý nghĩa thay đổi** quan trọng hơn số lần commit.

### 5.1. Heuristic: thử thay đổi một điều

Đặt các kịch bản sau trước khi chốt ranh giới:

- Nếu thêm một giao diện CLI, **có phải sửa quy tắc đăng ký không?**
- Nếu đổi ORM nhưng giữ nguyên yêu cầu nghiệp vụ, **use case có phải import API mới không?**
- Nếu thay nhà cung cấp hồ sơ học viên, **các entity có phải hiểu JSON của nhà cung cấp mới không?**
- Nếu bổ sung điều kiện “chỉ học viên đã hoàn thành khóa nhập môn mới được đăng ký”, **ai có thẩm quyền sửa điều kiện và bổ sung dữ liệu đầu vào?**

Ba câu đầu nên chủ yếu tác động các adapter và composition root. Câu cuối là thay đổi chính sách thực sự, có thể tác động Domain, Use Case và port. Đây là kết quả mong muốn, không phải thất bại của Clean Architecture.

## 6. Quy trình xác định ranh giới từng bước

Một nhóm có thể dùng quy trình sau khi thiết kế mới hoặc tái cấu trúc module đang trộn nghiệp vụ với công nghệ.

### Bước 1: Chọn một mục tiêu nghiệp vụ có điểm bắt đầu và kết thúc

Viết một câu hành vi có thể quan sát: **“Học viên đăng ký một khóa học và nhận kết quả.”** Xác định tác nhân, dữ liệu vào, kết quả ra và những thất bại có ý nghĩa nghiệp vụ. Tránh bắt đầu bằng quyết định “ta cần ba package và một message broker”.

### Bước 2: Liệt kê quyết định và bất biến

Ghi các điều phải đúng, ai có thể thay đổi chúng và chính sách áp dụng cho những luồng nào. Nếu quy tắc đúng cho mọi cách đăng ký, cân nhắc đặt trong Domain. Nếu quy tắc quyết định thứ tự phối hợp các dịch vụ để thực hiện yêu cầu, cân nhắc Application.

### Bước 3: Phân loại lý do thay đổi

Đánh nhãn từng hành vi: **nghiệp vụ**, **quy trình ứng dụng**, **giao diện/transport**, **lưu trữ**, **tích hợp bên ngoài**, **vận hành**. Hai hành vi liên quan về mặt luồng chạy chưa chắc thuộc cùng module; hãy xem chúng thay đổi vì cùng quyết định hay vì các quyết định khác nhau.

### Bước 4: Ghi người sở hữu quyết định và dữ liệu

Với mỗi dữ kiện, chỉ ra nguồn có thẩm quyền. Ví dụ, khóa học và điều kiện mở đăng ký thuộc vùng nghiệp vụ khóa học; trạng thái tài khoản lấy từ hệ thống hồ sơ học viên. Nếu quyền sở hữu chưa rõ, đánh dấu làm câu hỏi cần xác nhận. Đừng tự sao chép dữ liệu và ngầm biến bản sao thành nguồn sự thật.

### Bước 5: Đặt boundary và xác định contract

Tách Entity/Domain policy, Use Case, inbound adapter, outbound port, outbound adapter và composition root. Port cần mô tả **khả năng mà bên trong cần**, bằng kiểu dữ liệu do bên trong sở hữu. Đặt mapper tại ranh giới để ORM model, HTTP request và SDK response không đi vào Domain/Application.

### Bước 6: Kiểm tra hướng phụ thuộc và thay đổi giả định

Vẽ graph import `A → B` với nghĩa “A phụ thuộc vào mã/hợp đồng B”. Tìm cạnh từ Domain hoặc Use Case đi ra framework, database hay vendor SDK. Dùng unit test với fake port và integration test cho adapter để chứng minh contract có thể thay implementation.

### Bước 7: Chỉ tăng độ cứng ranh giới khi có lợi ích rõ

Ranh giới có thể chỉ là file/module với quy tắc import, hoặc tăng lên package, library riêng, thậm chí dịch vụ riêng khi có nhu cầu triển khai và vận hành độc lập. Mỗi lớp phân tách có chi phí: mapping, API versioning, xử lý lỗi, debugging và transaction. **Độ mạnh của ranh giới nên tương xứng với giá trị bảo vệ trước thay đổi.**

## 7. Ví dụ xuyên suốt: thiết kế ranh giới cho đăng ký khóa học

Giả sử nền tảng học tập nhận request `POST /enrollments`, cần đọc trạng thái mở đăng ký của khóa học từ database, xác minh tài khoản học viên qua một dịch vụ khác và lưu một đăng ký duy nhất. Mục tiêu là giữ nguyên quy tắc nghiệp vụ khi thay Express, Prisma hoặc nhà cung cấp dữ liệu học viên.

### 7.1. Bản đồ trách nhiệm và quyền sở hữu

| Thành phần | Chính sách/hành vi sở hữu | Lý do thay đổi chủ yếu |
| --- | --- | --- |
| `Course` | Khóa học có cho phép đăng ký không | Điều kiện nghiệp vụ khóa học |
| `EnrollStudent` | Điều phối kiểm tra tài khoản và tạo đăng ký, quyết định kết quả trùng | Quy trình đăng ký |
| `CourseReader` | Contract đọc khóa học theo ID | Nhu cầu của use case |
| `StudentStatus` | Contract trả về trạng thái có thể dùng trong đăng ký | Nhu cầu thông tin của use case |
| `EnrollmentWriter` | Contract tạo đăng ký duy nhất | Yêu cầu nhất quán của nghiệp vụ |
| `HttpEnrollmentController` | Ánh xạ HTTP request/response | Giao diện/transport |
| `PrismaCourseReader`, `PrismaEnrollmentWriter` | Chuyển đổi và lưu dữ liệu bằng Prisma | Schema/ORM/driver |
| `HttpStudentStatusAdapter` | Dịch API hồ sơ học viên thành contract | API/giao thức bên ngoài |
| `CompositionRoot` | Chọn và lắp ghép implementation | Cấu hình môi trường, wiring |

**Chú giải mũi tên trong sơ đồ dưới:** `A → B` nghĩa là **mã nguồn A biết hoặc import B**. Sơ đồ không mô tả thứ tự thực thi.

```mermaid
flowchart TB
  subgraph OUT["Frameworks & Drivers / Composition"]
    ROOT["Composition Root"]
    HTTP["HTTP Controller / Router"]
    ORM["Prisma Course/Enrollment Adapters"]
    SDK["HTTP Student Adapter"]
  end
  subgraph APP["Application: chính sách quy trình"]
    UC["EnrollStudent"]
    CR["CourseReader port"]
    EW["EnrollmentWriter port"]
    SS["StudentStatus port"]
  end
  subgraph DOMAIN["Domain: chính sách cốt lõi"]
    COURSE["Course + assertEnrollmentOpen"]
  end
  ROOT --> HTTP
  ROOT --> ORM
  ROOT --> SDK
  ROOT --> UC
  HTTP --> UC
  ORM --> CR
  ORM --> EW
  SDK --> SS
  UC --> CR
  UC --> EW
  UC --> SS
  UC --> COURSE
  CR --> COURSE
```

Điểm quan trọng: `EnrollStudent` chỉ phụ thuộc vào các port của Application và chính sách Domain. Mặc dù use case **gọi** `StudentStatus.isActive()` và `EnrollmentWriter.addIfAbsent()` lúc chạy, nó không import các adapter HTTP hoặc Prisma cụ thể.

### 7.2. Chính sách Domain sở hữu ngữ nghĩa “khóa học mở”

```ts
// domain/course.ts
export type Course = Readonly<{
  id: string;
  registrationOpen: boolean;
}>;

export class CourseClosedError extends Error {
  constructor() {
    super("COURSE_CLOSED");
  }
}

export function assertEnrollmentOpen(course: Course): void {
  if (!course.registrationOpen) throw new CourseClosedError();
}
```

Đoạn mã không biết khóa học được hiển thị qua web hay mobile, dữ liệu lấy từ SQL hay một file giả lập. Việc thay đổi tiêu chí “đang mở” là thay đổi nghiệp vụ nên được thực hiện trong Domain, không nằm trong callback HTTP.

### 7.3. Use Case điều phối qua boundary thuộc Application

Các interface `CourseReader`, `StudentStatus` và `EnrollmentWriter` được định nghĩa trong `application/ports.ts` ở mục 4.1. Use case sử dụng chúng mà không biết các class cụ thể.

```ts
// application/enroll-student.ts
import { assertEnrollmentOpen } from "../domain/course";
import type { CourseReader, StudentStatus, EnrollmentWriter } from "./ports";

export class EnrollmentError extends Error {
  constructor(
    public readonly code: "COURSE_NOT_FOUND" | "STUDENT_INACTIVE",
  ) {
    super(code);
  }
}

export class EnrollStudent {
  constructor(
    private readonly courses: CourseReader,
    private readonly students: StudentStatus,
    private readonly enrollments: EnrollmentWriter,
  ) {}

  async execute(input: { courseId: string; studentId: string }) {
    const course = await this.courses.findById(input.courseId);
    if (!course) throw new EnrollmentError("COURSE_NOT_FOUND");
    assertEnrollmentOpen(course);

    const active = await this.students.isActive(input.studentId);
    if (!active) throw new EnrollmentError("STUDENT_INACTIVE");

    const created = await this.enrollments.addIfAbsent(
      input.courseId,
      input.studentId,
    );
    return {
      courseId: input.courseId,
      studentId: input.studentId,
      outcome: created ? "ENROLLED" : "ALREADY_ENROLLED",
    } as const;
  }
}
```

Ở đây, Application sở hữu việc **xử lý đăng ký đã có** bằng kết quả `ALREADY_ENROLLED`. Domain bảo vệ quy tắc khóa học mở. Dữ liệu `active` đến từ hệ thống bên ngoài, nhưng API và logic retry của hệ thống đó không xuất hiện trong use case. Nếu API thất bại, adapter phải báo lỗi tích hợp phù hợp; không tùy tiện trả `false` vì điều đó làm sai ngữ nghĩa “học viên không hoạt động”.

Trong sản phẩm thực tế, cần kiểm tra và chuẩn hóa đầu vào, xác định cách kiểm soát quyền của người gọi, xử lý lỗi persistence và cân nhắc giao dịch nếu nhiều dữ liệu cần cập nhật cùng lúc. Những phần này không làm thay đổi nguyên tắc sở hữu ranh giới nêu trên.

### 7.4. Adapter thực hiện contract, composition root lắp ghép

Một triển khai `EnrollmentWriter` dùng Prisma phải đảm bảo `addIfAbsent` có tính **nguyên tử**. Việc “đọc `exists` rồi `create`” không đủ khi hai request đồng thời. Có thể dùng unique constraint `(courseId, studentId)` và thao tác ghi phù hợp, hoặc transaction/primitive nguyên tử mà hệ lưu trữ cung cấp. Adapter dịch lỗi unique thành kết quả `false`; các lỗi khác vẫn được báo ra.

```ts
// adapters/prisma-enrollment-writer.ts
import { Prisma } from "@prisma/client";
import type { PrismaClient } from "@prisma/client";
import type { EnrollmentWriter } from "../application/ports";

export class PrismaEnrollmentWriter implements EnrollmentWriter {
  constructor(private readonly db: PrismaClient) {}

  async addIfAbsent(courseId: string, studentId: string): Promise<boolean> {
    try {
      await this.db.enrollment.create({
        data: { courseId, studentId },
      });
      return true;
    } catch (error) {
      if (
        error instanceof Prisma.PrismaClientKnownRequestError &&
        error.code === "P2002"
      ) {
        return false;
      }
      throw error;
    }
  }
}
```

Ví dụ giả định schema Prisma đã có unique constraint trên cặp `(courseId, studentId)`; nếu không, mã không bảo đảm yêu cầu chống đăng ký trùng. Prisma là chi tiết riêng của adapter; Domain/Application không import `PrismaClient` hay xử lý mã lỗi `P2002`.

Trong composition root, hệ thống kết nối adapter với use case:

```ts
// bootstrap/composition-root.ts (rút gọn; đã import các class cần thiết)
const useCase = new EnrollStudent(
  new PrismaCourseReader(prisma),
  new HttpStudentStatusAdapter(studentApiClient),
  new PrismaEnrollmentWriter(prisma),
);

const controller = new HttpEnrollmentController(useCase);
```

Đây là ví dụ về **dependency injection**: đối tượng phía trong được cấp các implementation thỏa contract khi khởi tạo, thay vì tự khởi tạo `PrismaClient` hoặc HTTP client. Các import cụ thể của Prisma/HTTP chỉ có trong adapter và composition root. Controller có thể chuyển `ENROLLED` thành HTTP 201 và `ALREADY_ENROLLED` thành một phản hồi phù hợp với API contract; use case không biết mã HTTP.

### 7.5. Một cách đặt ranh giới sai

```mermaid
flowchart LR
  UI["HTTP Controller"] --> DB["PrismaClient"]
  UI --> POLICY["Quy tắc đăng ký ngay trong controller"]
  POLICY --> EXT["External Student SDK"]
  POLICY --> DB
  DOMAIN["Domain Course"] --> ORM["Prisma Course Model"]
```

Trong thiết kế này, điều kiện đăng ký và cách xử lý lỗi được cài trong controller hoặc class nhận `Request`/ORM entity. Khi CLI thực hiện đăng ký, nhóm phải sao chép quy tắc hoặc mô phỏng HTTP. Nếu đổi Prisma hoặc SDK, mã mang chính sách bị sửa dù hành vi đăng ký không đổi.

**Cách sửa:** chuyển bất biến khóa học vào Domain, quy trình điều phối vào use case, đặt port ở phía Application, chuyển Prisma/SDK vào adapter và nối các class tại composition root. Khi đặt ranh giới, hãy tìm lý do khiến mã thay đổi thay vì chỉ tách file theo tên công nghệ.

## 8. Những tình huống dễ phân ranh giới sai

### 8.1. Phân lớp theo kỹ thuật nhưng không chia quyền quyết định

Một dự án có thư mục `controllers/`, `services/`, `repositories/` vẫn có thể vi phạm Clean Architecture nếu `services/` import Prisma và trả `Response`. Tên thư mục không đủ chứng minh ranh giới. Kiểm tra **hướng import** và **ai ra quyết định nghiệp vụ**.

### 8.2. Đặt interface trong Infrastructure rồi bắt Application import

Khai báo `EnrollmentWriter` trong package `infrastructure` chỉ vì repository adapter nằm đó sẽ khiến Application phụ thuộc ngược ra hạ tầng. Cần chuyển contract mà Application sử dụng vào module Application hoặc vùng bên trong thích hợp, để adapter phụ thuộc vào contract.

### 8.3. Gộp mọi thứ vào “shared” hoặc “common”

Một thư viện `shared` chứa DTO HTTP, entity và helper ORM tạo phụ thuộc xuyên ranh giới khó phát hiện. Chỉ đưa vào vùng dùng chung những phần có **ý nghĩa ổn định và chủ sở hữu rõ ràng**; tách mapper cho từng boundary. Nếu hai vùng dùng những từ giống nhau nhưng có ngữ nghĩa khác nhau, không nhất thiết dùng chung một model.

### 8.4. Đồng nhất quyền sở hữu dữ liệu với quyền sở hữu chính sách

Database giữ bản ghi `Course` nhưng không vì vậy mà tất cả quy tắc khóa học phải nằm trong stored procedure hay repository. Ngược lại, nếu một dịch vụ bên ngoài là nguồn có thẩm quyền về trạng thái tài khoản, Domain của ứng dụng không tự tái định nghĩa ý nghĩa trạng thái đó. Phân biệt nơi **lưu** dữ liệu, nơi **định nghĩa** dữ kiện và nơi **sử dụng** dữ kiện để ra quyết định.

### 8.5. Tách một service riêng cho mỗi boundary

Boundary là ranh giới thay đổi và phụ thuộc; process/network là quyết định triển khai. Tách thành microservice sớm có thể làm khó transaction, versioning, quan sát lỗi và vận hành. Trước tiên hãy tạo ranh giới module rõ ràng trong một ứng dụng; chỉ tách dịch vụ khi cần triển khai độc lập, quy mô vận hành hoặc ownership thực sự đòi hỏi.

### 8.6. Tạo port cho mọi class dù không có ranh giới cần bảo vệ

Một hàm thuần nội bộ không cần tự động có interface `IHelper`. Port có giá trị khi phía trong **cần một hành vi được thực hiện bởi thế giới bên ngoài**, hoặc có biến thể rõ ràng cần kiểm thử/thay thế. Quá nhiều abstraction không có trách nhiệm cụ thể sẽ làm luồng đọc mã khó hơn mà không tăng tính độc lập.

## 9. Kiểm chứng ranh giới bằng kiểm thử và kịch bản thay đổi

### 9.1. Unit test chính sách bằng fake port

Unit test của use case có thể tạo các object thỏa interface mà không cần chạy Express, mở kết nối database hay gọi API ngoài:

```ts
import { describe, expect, it } from "vitest";
import { EnrollStudent } from "../application/enroll-student";

describe("EnrollStudent", () => {
  it("trả ALREADY_ENROLLED nếu hợp đồng ghi báo đã tồn tại", async () => {
    const useCase = new EnrollStudent(
      { findById: async () => ({ id: "course-1", registrationOpen: true }) },
      { isActive: async () => true },
      { addIfAbsent: async () => false },
    );

    const result = await useCase.execute({
      courseId: "course-1",
      studentId: "student-1",
    });

    expect(result.outcome).toBe("ALREADY_ENROLLED");
  });
});
```

Cần thêm các trường hợp khóa học đóng, khóa học không tồn tại, học viên không hoạt động và lỗi dịch vụ trạng thái. Với adapter Prisma, dùng integration test để kiểm tra unique constraint và **hai thao tác ghi đồng thời**. Unit test chứng minh use case có thể thực thi độc lập với framework và driver; nó không đủ để xác nhận adapter thực hiện đúng hợp đồng nguyên tử.

### 9.2. Ma trận tác động của thay đổi

Sau khi thiết kế, hãy ước lượng phần mã cần chạm tới trong các tình huống:

| Thay đổi | Phần nên thay đổi | Phần nên giữ được |
| --- | --- | --- |
| Web form → CLI | Input adapter và presenter | Quy tắc Domain, use case và outbound ports |
| PostgreSQL/Prisma → công nghệ lưu trữ khác | Persistence adapters, schema/migration, wiring | Chính sách đăng ký, contract `EnrollmentWriter` |
| Dịch vụ trạng thái chuyển từ REST sang gRPC | `StudentStatus` adapter, config, xử lý lỗi kỹ thuật | Quy trình kiểm tra trạng thái và tạo đăng ký |
| Quy tắc khóa học mở thay đổi theo lịch | Domain policy và có thể các port/dữ liệu cần thêm | Adapter không liên quan, kênh nhập |
| Chính sách “đăng ký trùng” đổi thành báo lỗi | Use case/output contract, presentation mapping | Driver lưu trữ nếu contract nguyên tử vẫn phù hợp |

Đây là **dự báo tác động**, không phải lời hứa tuyệt đối. Thay đổi nghiệp vụ có thể yêu cầu dữ liệu mới, migration và cập nhật cả adapter. Thay đổi công nghệ có thể tác động đến hiệu năng hoặc transaction. Câu hỏi là liệu **các phần bị sửa có phù hợp với lý do thay đổi** và mã nguồn có giữ Dependency Rule hay không.

### 9.3. Checklist review ranh giới

- [ ] Quy tắc nghiệp vụ được phát biểu rõ, có ví dụ đúng/sai và người chịu trách nhiệm quyết định.
- [ ] Domain/Use Case không phụ thuộc HTTP, ORM, database schema hay SDK cụ thể.
- [ ] Hợp đồng outbound nằm ở bên cần hành vi; adapter triển khai đúng hợp đồng.
- [ ] Dữ liệu đi qua boundary được chuyển đổi sang kiểu do phía trong sở hữu.
- [ ] Nguồn có thẩm quyền đối với dữ liệu ngoài được ghi nhận; lỗi tích hợp không bị nhầm với trạng thái nghiệp vụ.
- [ ] Mỗi module có lý do thay đổi mạch lạc; các quyết định không liên quan không bị buộc sửa chung.
- [ ] Composition root chứa cách lắp ghép, không chứa quy tắc quyết định nghiệp vụ.
- [ ] Kiểm thử unit dùng fake và kiểm thử integration xác nhận các cam kết kỹ thuật của adapter.
- [ ] Chi phí chia module/process tương xứng với nhu cầu thay đổi, triển khai và vận hành.

## 10. Bài tập thực hành

Một đội phát triển có class `EnrollmentManager` chứa các hành vi:

1. Kiểm tra khóa học còn mở và học viên đủ điều kiện.
2. Gọi endpoint REST của dịch vụ hồ sơ học viên.
3. Tạo bản ghi bằng Prisma.
4. Chuyển kết quả thành mã HTTP 201/409.
5. Gửi email xác nhận bằng SDK của một nhà cung cấp.

**Yêu cầu:**

- Phân loại năm hành vi theo **chính sách**, **quyền sở hữu** và **lý do thay đổi**.
- Phác thảo các ranh giới Entity, Use Case, inbound adapter, outbound ports và outbound adapters.
- Vẽ sơ đồ `A → B` biểu diễn import; đánh dấu cạnh nào sẽ vi phạm Dependency Rule nếu `EnrollmentManager` hiện thực tất cả.
- Đề xuất cách kiểm thử nghiệp vụ đăng ký khi chưa có database, SMTP/email SDK hoặc HTTP server.
- Giả sử nhà cung cấp email đổi SDK, chỉ ra những nơi phải thay đổi và điều kiện nào khiến một use case cũng có thể cần thay đổi.

**Hướng tham khảo:** Điều kiện khóa học mở thuộc Domain; use case điều phối quyết định đăng ký và (nếu yêu cầu nghiệp vụ) tạo yêu cầu thông báo; HTTP controller chỉ ánh xạ request/response; adapter riêng làm việc với Prisma, API hồ sơ học viên và email SDK. Nếu gửi email phải đáng tin cậy sau khi ghi thành công, cần xem xét transaction/outbox và cách phục hồi lỗi; nếu quy tắc **khi nào gửi thông báo** đổi, đó là thay đổi ứng dụng/nghiệp vụ, không chỉ thay SDK.

## 11. Kết luận

Xác định ranh giới kiến trúc đòi hỏi nhiều hơn việc chia dự án thành các tầng kỹ thuật. Hãy bắt đầu với **chính sách cần bảo vệ**, làm rõ **ai sở hữu quyết định, hợp đồng và nguồn dữ liệu**, rồi phân tách các phần có **lý do thay đổi độc lập**. Sau đó dùng Dependency Rule để giữ import hướng vào Entity, Use Case và các abstraction được sở hữu phía trong; adapter và composition root chịu trách nhiệm kết nối công nghệ thực tế.

Một ranh giới tốt giúp thay giao diện, cơ sở dữ liệu, framework hoặc dịch vụ ngoài mà không kéo theo việc viết lại chính sách nghiệp vụ. Đồng thời, khi quy tắc nghiệp vụ thực sự thay đổi, kiến trúc cho phép xác định đúng nơi cần sửa, kiểm thử và đánh giá tác động.
