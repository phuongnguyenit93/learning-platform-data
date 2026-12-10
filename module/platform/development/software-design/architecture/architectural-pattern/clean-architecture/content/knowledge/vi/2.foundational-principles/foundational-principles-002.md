# Đóng gói các quy tắc ổn định và cô lập những chi tiết dễ biến động

## 1. Vì sao cần tách phần ổn định khỏi phần dễ thay đổi?

Trong Clean Architecture, một mục tiêu cốt lõi là **bảo vệ chính sách nghiệp vụ khỏi tác động dây chuyền của những quyết định kỹ thuật**. Khi giao diện, cơ sở dữ liệu hoặc framework thay đổi, hệ thống vẫn phải thực thi đúng các quy tắc nghiệp vụ đã được xác định.

Giả sử nền tảng học tập có chức năng cấp chứng chỉ. Quy tắc nghiệp vụ là:

> Chỉ cấp chứng chỉ cho học viên đã hoàn thành toàn bộ bài học bắt buộc và vượt qua bài đánh giá cuối khóa.

Trong một thiết kế ghép chặt, quy tắc này có thể nằm ngay trong HTTP controller, xen giữa truy vấn SQL và thao tác gửi email. Nếu đổi PostgreSQL sang dịch vụ lưu trữ khác, chuyển REST sang xử lý qua hàng đợi, hoặc thay thư viện gửi email, nhóm phát triển phải mở lại phần mã quyết định ai được cấp chứng chỉ. Mỗi lần chạm vào mã nghiệp vụ như vậy đều tăng nguy cơ gây lỗi ngoài ý muốn.

Clean Architecture giải quyết vấn đề bằng hai quyết định bổ trợ nhau:

1. **Đóng gói chính sách nghiệp vụ** trong những đơn vị có trách nhiệm rõ ràng, có thể đọc và kiểm thử độc lập.
2. **Cô lập chi tiết triển khai dễ biến động** phía sau các boundary (ranh giới) và interface phù hợp; code chi tiết phụ thuộc vào hợp đồng do phía trong sở hữu.

Đây là cách áp dụng **Dependency Rule**: phụ thuộc ở mức mã nguồn phải hướng vào phía chứa chính sách, không để chính sách nhập trực tiếp thư viện giao diện, database driver hay framework.

## 2. “Ổn định” và “biến động” được hiểu như thế nào?

**Ổn định** không có nghĩa là “không bao giờ thay đổi”. Một quy tắc có thể được sửa theo yêu cầu sản phẩm, nhưng vẫn là lý do tồn tại của nghiệp vụ. **Biến động** là khả năng một thành phần bị thay thế hoặc chỉnh sửa do một nhóm quyết định riêng, chẳng hạn chọn nhà cung cấp, kiểu giao tiếp, công nghệ lưu trữ hoặc giao diện người dùng.

| Thành phần | Ví dụ trong hệ thống học tập | Nguyên nhân thường dẫn đến thay đổi | Vị trí hợp lý |
| --- | --- | --- | --- |
| **Entity / domain policy** | Điều kiện học viên đủ tiêu chuẩn nhận chứng chỉ | Quy định đào tạo, chính sách sản phẩm | Lõi domain |
| **Use case / application policy** | Đọc tiến độ, kiểm tra điều kiện, yêu cầu cấp chứng chỉ một lần | Thay đổi quy trình ứng dụng | Lớp ứng dụng |
| **Interface adapter** | Chuyển HTTP JSON thành lệnh cấp chứng chỉ; ánh xạ lỗi thành mã HTTP | Thay đổi REST API, giao thức, biểu diễn dữ liệu | Phía ngoài |
| **Persistence adapter** | Truy vấn tiến độ, ghi chứng chỉ bằng PostgreSQL/ORM | Thay database, schema, ORM | Phía ngoài |
| **Delivery/infrastructure** | HTTP server, connection pool, message broker, dịch vụ email | Thay framework hoặc nhà cung cấp | Vòng ngoài cùng |

Cần phân biệt **bản chất quy tắc** với **tần suất thay đổi**. Ví dụ, ngưỡng đạt bài đánh giá có thể đổi mỗi học kỳ; nó vẫn là *chính sách nghiệp vụ* và nên được quản lý trong domain hoặc một policy của ứng dụng. Việc nó hay đổi không có nghĩa phải chuyển logic quyết định đạt/trượt vào SQL, controller hay cấu hình của framework. Có thể tổ chức chính sách thành các chiến lược, cấu hình được kiểm soát hoặc quy tắc có phiên bản, nhưng nơi thực thi và kiểm chứng ý nghĩa của nó vẫn thuộc phía trong.

Một câu hỏi hữu ích khi phân lớp là: **“Nếu thay thư viện/framework mà yêu cầu nghiệp vụ không đổi, phần mã này có cần thay theo không?”** Nếu có, có thể đã để chi tiết kỹ thuật vượt qua boundary.

## 3. Dùng Dependency Rule để bảo vệ chính sách

Các vòng quan tâm trong Clean Architecture thường được thể hiện như sau:

- **Entities:** chứa đối tượng và bất biến (invariant) nghiệp vụ; càng ít phụ thuộc càng tốt.
- **Use cases:** điều phối một mục tiêu của ứng dụng, sử dụng entity và các hợp đồng cần thiết.
- **Interface adapters:** chuyển đổi dữ liệu và giao tiếp giữa hình thức bên ngoài với use case; triển khai những interface phù hợp.
- **Frameworks & drivers:** HTTP server, database, hệ thống tệp, hệ thống bên thứ ba.

Sơ đồ dưới đây minh họa **hướng phụ thuộc mã nguồn** (mũi tên A → B nghĩa là A biết đến hoặc import B):

~~~mermaid
flowchart TB
    subgraph Outer["Phía ngoài: chi tiết kỹ thuật"]
      HTTP["HTTP controller"]
      SQL["PostgreSQL adapter"]
      ROOT["Composition root"]
    end

    subgraph Inner["Phía trong: chính sách"]
      UC["IssueCertificate use case"]
      PORT["ProgressReader / CertificateWriter (port)"]
      DOMAIN["LearningProgress (entity)"]
    end

    HTTP --> UC
    UC --> PORT
    UC --> DOMAIN
    PORT --> DOMAIN
    SQL --> PORT
    ROOT --> HTTP
    ROOT --> SQL
    ROOT --> UC
~~~

Use case **gọi** một port để lấy dữ liệu; khi chương trình chạy, yêu cầu đó có thể đi tiếp tới PostgreSQL adapter. Nhưng ở **thời điểm biên dịch**, lớp use case chỉ biết interface do phía trong định nghĩa. Đây là điểm quan trọng của **Dependency Inversion**: *luồng thực thi* có thể đi từ trong ra ngoài, trong khi *phụ thuộc mã nguồn* vẫn hướng vào trong.

Boundary sẽ có giá trị khi phía trong không cần biết đối tác ngoài dùng HTTP hay hàng đợi, PostgreSQL hay MongoDB, thư viện nào hoặc phiên bản nào. **Composition root** là nơi lắp các implementation thực tế vào port khi ứng dụng khởi động; nó thuộc phía ngoài vì biết các lớp cụ thể.

## 4. Ví dụ xuyên suốt: cấp chứng chỉ học tập

Các đoạn TypeScript sau tập trung vào cấu trúc phụ thuộc. Chúng giản lược xác thực người dùng, quản lý giao dịch và chi tiết SQL để làm rõ trách nhiệm của từng lớp.

### 4.1. Domain: giữ quy tắc đủ điều kiện trong một thực thể

~~~typescript
// domain/LearningProgress.ts
export class LearningProgress {
  constructor(
    public readonly allRequiredLessonsCompleted: boolean,
    public readonly finalAssessmentPassed: boolean
  ) {}

  canReceiveCertificate(): boolean {
    return (
      this.allRequiredLessonsCompleted &&
      this.finalAssessmentPassed
    );
  }
}
~~~

**Bất biến nghiệp vụ** nằm ở phương thức *canReceiveCertificate*. Đoạn mã không biết đối tượng được lấy từ SQL, API, file hay bộ nhớ; cũng không biết điều kiện sẽ được trình bày trên web hoặc mobile.

Nếu quy tắc học tập thay đổi, chẳng hạn bổ sung điều kiện “đã hoàn thành thực hành”, nhóm có thể điều chỉnh domain policy và các bài kiểm thử tương ứng tại một điểm rõ ràng, thay vì sửa nhiều controller.

### 4.2. Application: điều phối use case thông qua port

~~~typescript
// application/IssueCertificate.ts
import { LearningProgress } from "../domain/LearningProgress";

export interface ProgressReader {
  load(
    learnerId: string,
    courseId: string
  ): Promise<LearningProgress | null>;
}

export interface CertificateWriter {
  // Ghi một lần, trả cùng ID nếu yêu cầu được lặp lại.
  issueOnce(learnerId: string, courseId: string): Promise<string>;
}

export class IssueCertificate {
  constructor(
    private readonly progress: ProgressReader,
    private readonly certificates: CertificateWriter
  ) {}

  async execute(learnerId: string, courseId: string): Promise<string> {
    if (!learnerId.trim() || !courseId.trim()) {
      throw new Error("INVALID_INPUT");
    }

    const learningProgress = await this.progress.load(
      learnerId,
      courseId
    );

    if (!learningProgress?.canReceiveCertificate()) {
      throw new Error("NOT_ELIGIBLE");
    }

    return this.certificates.issueOnce(learnerId, courseId);
  }
}
~~~

Use case quyết định **thứ tự và điều kiện thực hiện**: xác thực đầu vào ở mức ứng dụng, đọc tiến độ, áp dụng policy của domain, rồi yêu cầu ghi chứng chỉ. Nó không nhận HTTP request, không trả HTTP response và không import driver cơ sở dữ liệu.

Hai interface *ProgressReader* và *CertificateWriter* là **output ports**, tức các hợp đồng mà use case cần để làm việc với thế giới bên ngoài. Chúng được đặt ở phía trong vì ngôn ngữ và nhu cầu của use case quyết định hình dạng hợp đồng.

### 4.3. Adapter: đổi cách lưu trữ mà không sửa lõi

~~~typescript
// adapters/PostgresProgressReader.ts
import { LearningProgress } from "../domain/LearningProgress";
import { ProgressReader } from "../application/IssueCertificate";

type Row = {
  required_lessons_completed: boolean;
  final_assessment_passed: boolean;
};

type QueryClient = {
  queryOne(sql: string, params: string[]): Promise<Row | null>;
};

export class PostgresProgressReader implements ProgressReader {
  constructor(private readonly db: QueryClient) {}

  async load(
    learnerId: string,
    courseId: string
  ): Promise<LearningProgress | null> {
    const row = await this.db.queryOne(
      "SELECT required_lessons_completed, final_assessment_passed " +
        "FROM learning_progress " +
        "WHERE learner_id = $1 AND course_id = $2",
      [learnerId, courseId]
    );

    return row
      ? new LearningProgress(
          row.required_lessons_completed,
          row.final_assessment_passed
        )
      : null;
  }
}
~~~

Ở đây, adapter **ánh xạ dữ liệu** từ cột SQL sang đối tượng domain. Nó không chứa câu điều kiện đủ tiêu chuẩn cấp chứng chỉ. *QueryClient*, tên bảng và SQL chỉ xuất hiện ở phía ngoài. Nếu đổi công nghệ lưu trữ, có thể thay *PostgresProgressReader* bằng adapter khác triển khai cùng *ProgressReader*.

*CertificateWriter* cũng có implementation ở phía ngoài. Với hệ thống thật, phương thức *issueOnce* phải có bảo đảm chống cấp trùng ở mức lưu trữ (ví dụ ràng buộc duy nhất theo học viên + khóa học và thao tác ghi nguyên tử), thay vì chỉ dựa vào thao tác “kiểm tra rồi ghi” dễ gặp race condition.

### 4.4. Composition root: nối thành phần với nhau

~~~typescript
// bootstrap.ts — mã minh họa việc wiring
const progressReader = new PostgresProgressReader(db);
const certificateWriter = new PostgresCertificateWriter(db);
const issueCertificate = new IssueCertificate(
  progressReader,
  certificateWriter
);

const controller = new CertificateHttpController(issueCertificate);
router.post("/courses/:id/certificates", controller.handle);
~~~

Các thành phần *PostgresCertificateWriter*, *CertificateHttpController*, *db* và *router* ở đây là các implementation minh họa, không phải một ví dụ ứng dụng hoàn chỉnh. Controller chịu trách nhiệm đọc danh tính đã xác thực, lấy mã khóa học, gọi use case, chuyển kết quả/lỗi thành HTTP response. **Không nên đưa trực tiếp mã HTTP hay SQL vào entity/use case** chỉ vì wiring ở lớp ngoài cần biết chúng.

### 4.5. Kiểm thử chính sách mà không cần database

~~~typescript
import assert from "node:assert/strict";
import { LearningProgress } from "../domain/LearningProgress";
import {
  IssueCertificate,
  ProgressReader,
  CertificateWriter
} from "../application/IssueCertificate";

const reader: ProgressReader = {
  async load() {
    return new LearningProgress(true, true);
  }
};

let writeCount = 0;
const writer: CertificateWriter = {
  async issueOnce() {
    writeCount++;
    return "certificate-001";
  }
};

const useCase = new IssueCertificate(reader, writer);
const certificateId = await useCase.execute("learner-1", "course-1");

assert.equal(certificateId, "certificate-001");
assert.equal(writeCount, 1);
assert.equal(
  new LearningProgress(false, true).canReceiveCertificate(),
  false
);
~~~

Có thể viết thêm các tình huống **chưa đủ bài học**, **chưa qua bài đánh giá**, **không có tiến độ** và **đầu vào thiếu** chỉ bằng fake/stub; chúng không đòi hỏi HTTP server hay PostgreSQL. Sau đó kiểm thử tích hợp riêng để xác nhận adapter ánh xạ đúng dữ liệu và *issueOnce* thực sự chống trùng khi có yêu cầu đồng thời.

## 5. Cách nhận biết boundary đang bị xuyên thủng

Hãy xem hai dạng mã dưới đây:

| Dấu hiệu ghép chặt | Cách cô lập phù hợp |
| --- | --- |
| Controller tự viết điều kiện cấp chứng chỉ | Controller gọi *IssueCertificate*; quy tắc thuộc domain |
| Use case import ORM model và dùng câu lệnh SQL | Use case nhận *ProgressReader*/*CertificateWriter* |
| Entity biết *HttpRequest*, *Response*, *EntityManager* | Đưa chuyển đổi dữ liệu sang adapter |
| Hệ thống có ba nơi tự tính “đủ điều kiện” | Tập trung policy thành một cách diễn đạt có kiểm thử |
| Use case chứa tên nhà cung cấp email, chuỗi kết nối | Ẩn sau port có ngôn ngữ nghiệp vụ phù hợp |
| Code lõi phải khởi động cả framework mới kiểm thử được | Tách I/O và inject fake qua constructor |

Một cách nhìn bổ sung là xét **lý do thay đổi**. Nếu đổi định dạng JSON buộc phải sửa điều kiện cấp chứng chỉ, ranh giới HTTP đang bị vượt qua. Nếu sửa chính sách cấp chứng chỉ buộc phải sửa câu lệnh ở nhiều controller và job nền, logic nghiệp vụ đang bị phân tán.

Tuy vậy, **không phải mỗi class đều cần một interface**. Chỉ tạo boundary khi thật sự có sự khác biệt về trách nhiệm, môi trường kiểm thử, tính bất định hoặc nhu cầu thay thế. Tạo hàng chục lớp “pass-through” cho một quy trình đơn giản cũng làm hệ thống khó đọc.

## 6. Quy trình tái cấu trúc một chức năng đang ghép chặt

1. **Viết lại quy tắc bằng ngôn ngữ nghiệp vụ.** Ví dụ: “Chỉ cấp chứng chỉ khi hoàn thành mọi bài bắt buộc và vượt qua đánh giá cuối”.
2. **Xác định chi tiết bên ngoài.** Ghi rõ HTTP route, ORM/SQL, email, hàng đợi, cache, cấu hình runtime đang xuất hiện trong logic.
3. **Tách domain policy trước.** Chuyển biểu thức quyết định điều kiện vào đối tượng hoặc hàm domain thuần; kiểm thử các trường hợp biên.
4. **Tách một use case điều phối.** Đặt tên theo hành vi nghiệp vụ; để lớp này gọi policy và mô tả dữ liệu cần lấy/ghi.
5. **Định nghĩa port từ nhu cầu của use case.** Ưu tiên các thao tác có nghĩa như *loadProgress* hoặc *issueOnce* thay vì lộ API tổng quát của ORM.
6. **Đưa I/O sang adapter và wiring ở composition root.** Giữ chuyển đổi dữ liệu và xử lý giao thức phía ngoài, thay trực tiếp phụ thuộc cụ thể bằng injection.
7. **Kiểm tra lại hành vi cũ.** Chạy unit test cho policy/use case, integration test cho adapter và một số luồng đầu-cuối quan trọng.

Trong quá trình chuyển đổi, nên thực hiện theo từng use case để giảm phạm vi tác động. Một adapter tạm thời có thể bao quanh repository cũ; không nhất thiết phải viết lại toàn bộ database layer ngay từ đầu.

## 7. Những giới hạn và đánh đổi cần hiểu đúng

**Boundary bảo vệ mã nguồn, không tự động giải quyết mọi vấn đề runtime.** Ví dụ, đọc tiến độ rồi ghi chứng chỉ có thể gặp race condition hoặc dữ liệu thay đổi giữa hai thao tác. Thiết kế production cần xem xét transaction, isolation, idempotency, unique constraint hoặc cơ chế nhất quán phù hợp. Những bảo đảm đó thuộc việc phối hợp giữa use case và hợp đồng của adapter, không thể chỉ dựa vào việc tạo interface.

**Không “đẩy ra ngoài” mọi thứ hay thay đổi thường xuyên.** Quy định tính học phí, tiêu chí cấp chứng chỉ và kiểm tra quyền nghiệp vụ đều có thể thay đổi. Vì chúng mang ý nghĩa nghiệp vụ, hãy đóng gói rõ và quản lý phiên bản hoặc policy nếu cần. Chỉ nên đưa phần phụ thuộc nền tảng, hình thức lưu trữ/giao tiếp ra ngoài.

**Không biến entity thành kho dữ liệu vô hành vi.** Nếu tất cả phương thức kiểm tra điều kiện đều nằm ở controller hoặc SQL, Entity có nguy cơ trở thành cấu trúc dữ liệu thuần, còn quy tắc rải rác khắp hệ thống. Ngược lại, entity cũng không nên tự gửi email hay mở kết nối database.

**Cân bằng chi phí trừu tượng hóa.** Mỗi port và adapter có chi phí thêm file, mapping và wiring. Với một script nhỏ, vòng đời ngắn hoặc thao tác CRUD đơn giản, tách quá nhiều lớp có thể không mang lại lợi ích. Hãy ưu tiên phần nghiệp vụ có giá trị, nguy cơ thay đổi công nghệ hoặc nhu cầu kiểm thử độc lập thực sự.

## 8. Tự kiểm tra và thực hành

### Câu hỏi tự kiểm tra

1. Nếu đổi REST sang xử lý message queue, *LearningProgress* và *IssueCertificate* có bắt buộc thay đổi không? Vì sao?
2. Vì sao *ProgressReader* được đặt ở phía application trong khi *PostgresProgressReader* thuộc phía ngoài?
3. Nếu thay quy tắc cấp chứng chỉ thành “phải đạt ít nhất 80% điểm bài đánh giá”, bạn sửa phần nào và cần thêm những kiểm thử gì?
4. Vì sao việc use case import trực tiếp ORM model vi phạm Dependency Rule dù chức năng vẫn chạy đúng?
5. Interface có tự động khiến thiết kế trở thành Clean Architecture không? Điều kiện nào chứng tỏ boundary thực sự hữu ích?

### Bài tập thực hành

Một HTTP controller hiện đang: đọc JSON, truy vấn bảng tiến độ, kiểm tra điều kiện cấp chứng chỉ, chèn bản ghi chứng chỉ và trả HTTP 201. Hãy:

- Vẽ các thành phần thuộc **domain**, **application**, **adapter** và **framework**.
- Viết interface tối thiểu cho thao tác lấy tiến độ và cấp chứng chỉ.
- Chuyển logic đủ điều kiện vào domain, rồi viết ba kiểm thử: đủ điều kiện, thiếu bài bắt buộc, trượt đánh giá.
- Giải thích nơi cần bảo đảm không tạo chứng chỉ trùng khi hai yêu cầu đến đồng thời.

**Tiêu chí hoàn thành:** việc thay PostgreSQL hoặc HTTP framework chỉ buộc thay adapter và composition root; chính sách nghiệp vụ vẫn được kiểm chứng bằng unit test chạy độc lập với các hệ thống bên ngoài.

---

**Ghi nhớ:** Trong Clean Architecture, phần ổn định là những chính sách mà hệ thống cần bảo vệ. Các chi tiết dễ biến động được nối vào qua port và adapter để những quyết định kỹ thuật có thể thay thế mà không kéo theo sửa đổi logic cốt lõi. Quy tắc phụ thuộc hướng vào trong là cơ chế giúp sự tách biệt đó có hiệu lực trong mã nguồn.
