# Nhận diện adapter chứa quá nhiều nghiệp vụ hoặc phụ thuộc ngược vào nhau

Trong một ứng dụng xuất bản nội dung, cùng một thao tác **xuất bản bài viết** có thể bắt đầu từ HTTP controller, công cụ CLI hoặc tác vụ nền. Ở một hệ thống thiếu ranh giới rõ, controller có thể tự kiểm tra nội dung, quyết định quyền, sửa trạng thái bằng ORM rồi gửi email. Để “tái sử dụng”, lớp SQL repository lại gọi thẳng email adapter; email adapter truy cập controller để lấy thông tin người dùng. Chỉ cần thay framework HTTP, đổi nhà cung cấp email hoặc sửa quy tắc duyệt bài, hàng loạt lớp hạ tầng sẽ bị ảnh hưởng.

Đây là hai dấu hiệu quan trọng cần nhận diện:

1. **Adapter chứa quá nhiều nghiệp vụ:** chính sách về điều kiện xuất bản, quyền quyết định, tính phí, hạn mức hoặc trạng thái được thực hiện ngay trong mã HTTP/SQL/SDK thay vì entity, domain service hoặc use case.
2. **Adapter phụ thuộc lẫn nhau sai ranh giới:** HTTP controller gọi trực tiếp SQL adapter, SQL adapter điều phối email adapter, email adapter import controller; hoặc các phụ thuộc tạo thành chu trình khiến nhiều công nghệ và quy trình bị cột vào nhau.

Trong **Clean Architecture**, adapter có nhiệm vụ **chuyển đổi giữa thế giới bên ngoài và các hợp đồng thuộc vòng trong**. Entity giữ bất biến; use case điều phối một mục tiêu nghiệp vụ; input/output port mô tả hợp đồng; adapter hiện thực giao thức và I/O; composition root nối các thành phần. **Dependency Rule** yêu cầu mã vòng trong không phụ thuộc mã vòng ngoài. Mục tiêu không phải cấm mọi câu lệnh `if` trong adapter hay cấm mọi adapter dùng helper chung, mà là **đặt quyết định đúng nơi và kiểm soát chiều phụ thuộc**.

Bài thuộc chương **Interface Adapter**, tập trung vào kỹ năng đọc một thiết kế hiện có, nhận ra nguyên nhân sai lệch và tái cấu trúc theo từng bước. Sau bài học, bạn có thể:

- Phân biệt **logic ánh xạ/kỹ thuật hợp lệ trong adapter** với **chính sách nghiệp vụ bị đặt sai tầng**.
- Nhận diện coupling giữa adapter, import cycle, implicit workflow, rò rỉ HTTP/ORM/SDK và hậu quả của chúng.
- Phân tích **đồ thị phụ thuộc mã nguồn** riêng với **luồng gọi lúc chạy** để tránh hiểu nhầm Dependency Rule.
- Thiết kế lại chức năng xuất bản bài viết bằng entity, input boundary, output port, SQL adapter, HTTP adapter và composition root.
- Hiểu vì sao cập nhật database và gửi thông báo cần một cam kết nhất quán, chẳng hạn **transactional outbox**, thay vì giấu lời gọi email trong repository.
- Viết unit test, adapter contract test và architecture test để ngăn logic nghiệp vụ trôi về hạ tầng.

## 1. Adapter có trách nhiệm gì và không có trách nhiệm gì?

**Interface adapter** là nơi biến thông tin của một giao thức hoặc công nghệ thành dữ liệu/hành vi mà ứng dụng hiểu, hoặc biến kết quả ứng dụng thành dữ liệu của giao thức bên ngoài. Một adapter có thể chứa code đáng kể, nhưng loại code đó phải phù hợp với **ranh giới mà nó đại diện**.

| Thành phần | Nhiệm vụ chính | Ví dụ công việc phù hợp |
| --- | --- | --- |
| **HTTP input adapter** | Nhận request, xác thực và parse dữ liệu, gọi input boundary, map kết quả thành HTTP. | Đọc path parameter, validate JSON shape, ánh xạ `FORBIDDEN` thành `403`. |
| **CLI input adapter** | Đọc tham số/cấu hình, xác minh actor, gọi use case, trả thông báo/exit code. | Chuyển `--article-id` thành input DTO. |
| **Database/output adapter** | Hiện thực port đọc/ghi, map row/ORM thành entity/DTO, transaction và concurrency. | `UPDATE ... WHERE version = ?`, commit, khôi phục aggregate. |
| **SDK/integration adapter** | Chuyển mô hình ứng dụng sang API ngoài và ngược lại, xử lý lỗi kỹ thuật. | Đổi trạng thái nhà cung cấp thành enum miền, timeout/retry có giới hạn. |
| **Presenter/output adapter** | Chuyển kết quả ứng dụng thành cấu trúc dùng cho UI, HTTP, CLI. | Chuẩn hóa response JSON, định dạng ngày giờ để hiển thị. |
| **Composition root** | Tạo concrete classes, cung cấp cấu hình và nối dependency. | Inject `SqlArticlePublicationStore` vào `PublishArticleInteractor`. |

Adapter **không nên tự sở hữu** quy tắc như “bài viết chưa được duyệt nội dung thì không được xuất bản”, “người lập phiếu không thể tự duyệt” hay “đơn chưa thanh toán không được giao”. Những quy tắc này cần đúng cho tất cả con đường gọi, không phải chỉ cho một controller hoặc driver cụ thể.

### 1.1. Có `if` trong adapter không có nghĩa là sai

Những nhánh sau thường hợp lệ:

~~~ts
// HTTP adapter: kiểm tra cấu trúc giao thức.
if (typeof req.params.articleId !== "string") {
  res.status(400).json({ code: "INVALID_INPUT" });
  return;
}

// SQL adapter: kiểm tra kết quả công nghệ.
if (affectedRows === 0) return "CONFLICT";

// SDK adapter: chuyển mã nhà cung cấp.
if (reply.status_code === "TEMPORARILY_UNAVAILABLE") {
  throw new ProviderUnavailable();
}
~~~

Ngược lại, các nhánh sau thường là dấu hiệu cần xem lại quyền sở hữu:

~~~ts
// HTTP adapter: quy tắc nghiệp vụ chỉ tồn tại ở controller.
if (article.body.length < 100 || !article.reviewedForPublication) {
  res.status(409).send("Không thể xuất bản");
  return;
}

// SQL adapter: nhét chính sách nghiệp vụ vào câu truy vấn cho một luồng.
if (actor.role === "EDITOR" && article.status === "DRAFT") {
  await db.updateArticleStatus(article.id, "PUBLISHED");
}
~~~

**Câu hỏi chẩn đoán:** nếu ngày mai HTTP được thay bằng CLI hoặc queue, quy tắc ấy có vẫn phải đúng không? Nếu có, khả năng cao nó thuộc domain/use case, còn adapter chỉ **thực thi cơ chế** cần thiết ở ranh giới.

### 1.2. Một quyết định có thể được kiểm tra ở nhiều tầng, nhưng sở hữu phải rõ

Ví dụ, HTTP adapter có thể từ chối body rỗng trước khi gọi use case để trả lỗi nhanh. Entity vẫn phải từ chối xuất bản nội dung không đạt điều kiện. Đó là **kiểm tra phòng vệ ở nhiều ranh giới**, không phải sao chép hai **nguồn sự thật** về chính sách.

Khi quy tắc thay đổi từ 100 lên 120 ký tự, **một thành phần domain** phải là nơi có thẩm quyền. Nếu HTTP và SQL mỗi nơi hard-code một con số, chúng có thể phân kỳ.

## 2. Hai nhóm dấu hiệu: logic nghiệp vụ bị rò và coupling giữa adapter

### 2.1. Bảng nhận diện nhanh

| Dấu hiệu khi đọc mã | Nguyên nhân cần nghi ngờ | Hậu quả | Hướng sửa thường phù hợp |
| --- | --- | --- | --- |
| Controller kiểm tra trạng thái, tính phí, chiết khấu hoặc quyết định duyệt. | Chính sách nằm trong input adapter. | CLI/job bỏ qua quy tắc; đổi route làm ảnh hưởng nghiệp vụ. | Đưa invariant vào entity/domain service; điều phối vào use case. |
| SQL repository kiểm tra role/eligibility rồi quyết định hành động. | Quy tắc nghiệp vụ bị giấu trong persistence. | Mock repository có hành vi khác DB thật. | Application/domain sở hữu quyết định; adapter giữ bảo đảm ghi nguyên tử. |
| Repository gọi email/SMS/payment adapter sau `save`. | Workflow nằm trong output adapter. | Lưu thành công nhưng gửi lỗi; retry gây tác động trùng. | Use case điều phối; outbox/transaction khi cần cam kết. |
| Email adapter truy vấn trực tiếp database để chọn người nhận. | Chính sách audience bị đẩy vào adapter. | Thay email provider kéo theo sửa nghiệp vụ chọn người nhận. | Use case/domain policy và các output port rõ nghĩa. |
| HTTP controller khởi tạo `new SqlRepository(...)`. | Composition/DI nằm lẫn trong input adapter. | Không thay adapter cho test/CLI được dễ dàng. | Khởi tạo ở composition root; controller nhận input boundary. |
| Adapter A import Adapter B, B lại import A. | Chu trình phụ thuộc mã nguồn. | Khó build, khó khởi tạo, lỗi import/lazy initialization. | Rút hợp đồng vào phía trong hoặc tách collaborator phù hợp. |
| Domain import `PrismaClient`, `Express.Request` hoặc SDK types. | Vi phạm hướng phụ thuộc. | Đổi công nghệ buộc đổi chính sách. | Port/DTO của vòng trong, mapping ở adapter. |
| Use case test phải khởi động web server hoặc database chỉ để kiểm tra luật. | Phụ thuộc hạ tầng rò vào use case. | Test chậm, dễ nhiễu và khó xác định nguyên nhân. | Fake port/clock; domain test thuần. |
| Cùng điều kiện xuất bản tồn tại tại HTTP, SQL và worker. | Không có chủ sở hữu chính sách. | Kết quả khác theo kênh. | Một phương thức domain hoặc domain policy chung. |
| Adapter chứa nhiều `switch` theo loại khách/hạng đơn hàng. | Thuật toán miền có biến thể bị đặt sai. | Adapter quá nhiều lý do thay đổi. | Domain strategy/policy và test riêng. |
| Presenter gọi lại repository để tính kết quả. | Trình bày đang thực hiện quy trình mới. | Truy vấn ngầm, dữ liệu có thể lệch giữa các bước. | Use case trả output DTO đủ nghĩa, hoặc yêu cầu read use case riêng. |
| Adapter gọi controller khác thay vì gọi input boundary. | Lạm dụng tầng giao thức như API nội bộ. | Phụ thuộc request lifecycle/HTTP status. | Gọi use case phù hợp qua boundary; trừ khi hai dịch vụ độc lập thật. |

Một dấu hiệu riêng lẻ **chưa đủ chứng minh thiết kế sai**. Ví dụ, database adapter dùng câu `WHERE status='DRAFT'` để ngăn race condition có thể là **phòng vệ nhất quán đúng**; cái sai là để SQL trở thành **nơi duy nhất** định nghĩa điều kiện xuất bản.

### 2.2. Adapter “phình to” thường có ba nguồn khác nhau

- **Phức tạp của giao thức:** parse, mapping, pagination token, status codes, retries, rate limit. Đây có thể là công việc đúng của adapter; cải thiện bằng module mapper/helper và contract test.
- **Phức tạp nghiệp vụ:** phê duyệt, trạng thái, mức giảm, giới hạn và quyền hành động. Nên đẩy vào domain/application.
- **Phức tạp điều phối liên hệ thống:** ghi DB, gọi payment, gửi email, phát sự kiện, retry. Nên xem lại use case, port và transaction/saga/outbox. Adapter chỉ thực hiện cơ chế phần mình.

Không nên thấy một lớp adapter dài 500 dòng rồi vội chuyển **mọi dòng** vào use case. Mục tiêu là tách theo **trách nhiệm và lý do thay đổi**, không phải san đều số dòng.

## 3. “Phụ thuộc ngược” cần hiểu chính xác theo Dependency Rule

Clean Architecture nói về **hướng phụ thuộc mã nguồn**: thành phần ở vòng ngoài được phép biết và import hợp đồng ở vòng trong; vòng trong không được biết framework, ORM, SDK hoặc lớp adapter cụ thể.

| Phụ thuộc mã nguồn | Đánh giá thông thường | Giải thích |
| --- | --- | --- |
| `HttpArticleController → PublishArticleInputBoundary` | Đúng | Adapter phụ thuộc application contract. |
| `SqlArticleStore → ArticlePublicationStore` | Đúng | Output adapter hiện thực port thuộc phía trong. |
| `PublishArticleInteractor → Article` | Đúng | Application dùng domain. |
| `PublishArticleInteractor → SqlArticleStore` | Sai hướng | Use case phụ thuộc cơ chế lưu cụ thể. |
| `Article → Express.Request` | Sai hướng | Domain biết HTTP framework. |
| `SqlArticleStore → HttpArticleController` | Rất đáng nghi | Persistence phụ thuộc giao diện; dễ tạo chu trình. |
| `HttpController → SqlArticleStore` trực tiếp | Đáng nghi | Input adapter bypass use case/port; khó thay và test. |
| `SqlAdapter → SqlRowMapper` | Có thể đúng | Helper của chính ranh giới persistence. |
| `EmailAdapter → SharedHttpClient` | Có thể đúng | Đây là cộng tác kỹ thuật, miễn không tạo phụ thuộc vòng trong hoặc policy ẩn. |

**Không có lệnh cấm tuyệt đối “adapter không được import adapter”.** Một adapter có thể chia sẻ helper, codec hoặc một wrapper hạ tầng nếu quan hệ một chiều, rõ vai trò và không giấu chính sách. Vấn đề xuất hiện khi các adapter **điều phối nghiệp vụ thay cho use case**, phụ thuộc lẫn nhau theo chu trình hoặc khiến vòng trong phải biết concrete adapter.

### 3.1. Phân biệt ba loại quan hệ

1. **Source dependency:** file/lớp A import hoặc tham chiếu kiểu của B. Đây là quan hệ mà Dependency Rule điều chỉnh trực tiếp.
2. **Runtime call:** khi use case gọi interface port, lời gọi thực tế chạy vào adapter do composition root cung cấp. Điều đó **không** có nghĩa mã use case import adapter.
3. **Data flow:** request, entity, DTO hay sự kiện đi từ bước này sang bước khác. Luồng dữ liệu có thể đi ra ngoài rồi quay về, nhưng không bắt buộc tạo import ngược.

Không nên vẽ cùng một mũi tên và kết luận nó đồng thời là import, call stack và luồng dữ liệu. Khi review, hãy xác định rõ đang xét loại quan hệ nào.

### 3.2. Chu trình adapter-to-adapter

~~~mermaid
flowchart LR
    HTTP["ArticleHttpController"]
    SQL["SqlArticleRepository"]
    MAIL["EmailAdapter"]
    HTTP -->|"import/gọi trực tiếp"| SQL
    SQL -->|"import/gửi email"| MAIL
    MAIL -->|"import formatter/đọc actor"| HTTP
~~~

Thiết kế minh họa này tạo **cycle**: HTTP → SQL → Email → HTTP. Những nguy cơ thường gặp:

- Module initialization gặp vòng tham chiếu, có thể nhận giá trị chưa khởi tạo.
- Khó thay SQL adapter bằng fake mà không kéo theo email và controller.
- Không thể dùng riêng email adapter trong worker nếu nó import HTTP controller.
- Quy trình “sau khi lưu thì gửi email” bị giấu ở nơi chỉ được kỳ vọng làm persistence.
- Sửa một adapter làm nhiều adapter không liên quan phải build/test lại.

Ngay cả khi bỏ import cuối và **không còn cycle**, chuỗi `HTTP → SQL → Email` vẫn có thể sai quyền sở hữu nếu controller đang quyết định chính sách và SQL adapter đang điều phối tác động ngoài.

## 4. Nhận diện logic miền, logic ứng dụng và logic hạ tầng

Ba dạng logic có thể đều dùng `if`, `for`, `try/catch`. Cần phân loại theo **lý do thay đổi**:

| Quy tắc/thuật toán | Chủ sở hữu thích hợp | Vì sao |
| --- | --- | --- |
| Bài viết phải được review và có tối thiểu 100 ký tự trước khi xuất bản. | `Article` entity hoặc domain policy. | Bất biến nghiệp vụ, áp dụng mọi kênh. |
| Người gọi cần quyền `article:publish`. | Use case/authorization policy. | Cần ngữ cảnh actor và mục tiêu ứng dụng. |
| Lấy bài từ repository, gọi `publish`, lưu, trả kết quả. | Use case/interactor. | Điều phối một tác vụ ứng dụng. |
| HTTP `articleId` phải là chuỗi, body không vượt giới hạn. | HTTP adapter. | Cấu trúc và giới hạn giao thức. |
| Xác minh session/token để dựng actor đáng tin. | Input/auth adapter. | Cơ chế xác thực bên ngoài. |
| SQL `UPDATE WHERE version = ?`, transaction và commit. | SQL output adapter. | Bảo đảm cạnh tranh và persistence. |
| Lưu sự kiện vào outbox cùng giao dịch ghi bài. | Application định nghĩa cam kết; SQL adapter hiện thực. | Cam kết nguyên tử qua ranh giới dữ liệu. |
| Email SDK trả HTTP 429 thì backoff. | Email adapter/worker vận hành. | Chính sách kỹ thuật khi gọi nhà cung cấp. |
| Ai nhận thông báo xuất bản bài viết? | Use case/domain notification policy. | Quyết định nghiệp vụ về đối tượng nhận. |
| `NOT_READY` được map thành HTTP 409. | HTTP presenter/adapter. | Quy ước giao thức. |

### 4.1. Hai tầng cùng kiểm tra trạng thái có phải trùng lặp sai?

Entity `Article.publish()` bảo vệ “chỉ bài `DRAFT` đã review mới được xuất bản”. SQL adapter có thể thêm `WHERE status = 'DRAFT' AND version = ?` để chống lost update. Đây không phải hai thuật toán ra chính sách khác nhau:

- **Entity:** quyết định trạng thái nào hợp lệ với đối tượng đang thao tác.
- **SQL:** kiểm tra bản ghi chưa bị sửa từ lúc use case đọc đến lúc commit.

Nếu SQL có thêm điều kiện nội dung để phòng vệ, nó phải **tương thích với chính sách domain** và không tự thay đổi ngưỡng khác. Có thể chọn không lặp điều kiện nội dung trong SQL, miễn mọi cập nhật liên quan dùng version và các đường ghi đều đi qua domain policy.

### 4.2. Xác thực khác phân quyền

HTTP middleware có thể xác thực token và cung cấp `actor.subjectId`, `actor.permissions` đã được xác minh. Use case vẫn cần quyết định actor có được thực hiện **hành động cụ thể** không. Trường quyền trong request body do client tự gửi không phải bằng chứng được cấp quyền.

CLI và worker có cơ chế xác thực khác, nhưng cùng use case phải giữ chính sách cấp ứng dụng. Không đưa phép phân quyền duy nhất vào HTTP controller rồi giả định những kênh khác “đã được bảo vệ”.

## 5. Ví dụ xuyên suốt: xuất bản bài viết và gửi thông báo

Giả định nghiệp vụ của bài học:

1. Bài viết có trạng thái `DRAFT`, `PUBLISHED` hoặc `ARCHIVED`.
2. Chỉ bài `DRAFT` được chuyển thành `PUBLISHED`.
3. Bài phải có tiêu đề không rỗng, nội dung sau `trim()` dài ít nhất **100 ký tự UTF-16 theo quy ước ví dụ** và cờ `reviewedForPublication = true`.
4. Chỉ actor đã xác thực có quyền `article:publish` được gửi lệnh xuất bản.
5. Cần ghi `publishedAtEpochMs` khi xuất bản; thời gian được lấy qua `Clock` port.
6. Cùng một bài chỉ được xuất bản một lần theo vòng đời ví dụ; gọi lại khi đã `PUBLISHED` trả kết quả `ALREADY_PUBLISHED`, không ghi sự kiện lần nữa.
7. Khi xuất bản thành công, hệ thống tạo **ArticlePublished** vào transactional outbox cùng transaction lưu bài, để worker xử lý thông báo độc lập.
8. Mọi sửa đổi trên cùng bản ghi đều kiểm tra và tăng `version` để chống ghi đè.

Đây là yêu cầu minh họa, không phải quy định của một nền tảng xuất bản cụ thể. Một hệ thống thật có thể hỗ trợ bản nháp nhiều phiên bản, xuất bản theo lịch, thu hồi hoặc xuất bản lại; khi đó vòng đời và idempotency cần được đặc tả riêng.

### 5.1. Bảng tách trách nhiệm

| Bước | Thành phần sở hữu | Điều không nên làm |
| --- | --- | --- |
| Lấy ID từ URL và verified actor từ middleware. | HTTP input adapter. | Truyền nguyên `Request` vào entity. |
| Kiểm tra quyền xuất bản. | Application/use case. | Phụ thuộc vào route duy nhất để giữ quyền. |
| Kiểm tra trạng thái, review và độ dài bài. | Domain entity. | Lặp hard-code ngưỡng ở cả HTTP và SQL. |
| Lấy current time. | `Clock` port + system clock adapter. | Đọc thời gian trực tiếp trong entity. |
| Tạo event mang ý nghĩa đã xuất bản. | Domain/application contract sau khi chuyển hợp lệ. | Đưa thư viện Kafka/SendGrid vào entity. |
| Lưu bài và outbox nguyên tử, kiểm tra version. | Output port xác định cam kết; SQL adapter thực thi. | `save()` rồi gọi email SDK trực tiếp trong repository. |
| Đọc outbox, retry và chuyển tới notification workflow. | Worker input adapter và use case liên quan. | Đặt toàn bộ lịch retry/email vào HTTP controller. |
| Xác định người nhận theo quy tắc miền. | Notification policy/use case. | Email adapter tự truy vấn mọi bảng và quyết định người nhận. |
| Gửi email qua nhà cung cấp. | Notification output port + email adapter. | Cho SQL adapter import SendGrid SDK. |

## 6. Domain entity: chính sách không biết HTTP, SQL hay email

Ví dụ sử dụng TypeScript. Các đoạn mã ở `domain` không import framework hoặc thư viện I/O.

~~~ts
// domain/article.ts
export type ArticleStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";

export type ArticleSnapshot = Readonly<{
  id: string;
  title: string;
  body: string;
  reviewedForPublication: boolean;
  status: ArticleStatus;
  publishedAtEpochMs: number | null;
}>;

export type ArticlePublishedEvent = Readonly<{
  eventId: string;
  articleId: string;
  actorId: string;
  occurredAtEpochMs: number;
}>;

export class InvalidArticle extends Error {}

export class PublicationRuleViolation extends Error {
  constructor(
    public readonly code:
      | "ALREADY_PUBLISHED"
      | "INVALID_STATE"
      | "NOT_READY",
  ) {
    super(code);
  }
}

export class Article {
  private constructor(
    public readonly id: string,
    public readonly title: string,
    public readonly body: string,
    public readonly reviewedForPublication: boolean,
    private state: ArticleStatus,
    private publishedAtValue: number | null,
  ) {}

  static restore(data: ArticleSnapshot): Article {
    if (!data ||
        typeof data.id !== "string" || !data.id.trim() ||
        typeof data.title !== "string" ||
        typeof data.body !== "string" ||
        typeof data.reviewedForPublication !== "boolean" ||
        !["DRAFT", "PUBLISHED", "ARCHIVED"].includes(data.status)) {
      throw new InvalidArticle("Snapshot bài viết không hợp lệ");
    }

    // Trong ví dụ: bài DRAFT chưa có ngày xuất bản;
    // PUBLISHED/ARCHIVED phải có thời điểm đã xuất bản.
    if (data.status === "DRAFT") {
      if (data.publishedAtEpochMs !== null) {
        throw new InvalidArticle("DRAFT không được có ngày xuất bản");
      }
    } else if (typeof data.publishedAtEpochMs !== "number" ||
               !Number.isSafeInteger(data.publishedAtEpochMs) ||
               data.publishedAtEpochMs < 0) {
      throw new InvalidArticle("Thiếu thời điểm xuất bản hợp lệ");
    }

    return new Article(
      data.id, data.title, data.body, data.reviewedForPublication,
      data.status, data.publishedAtEpochMs,
    );
  }

  get status(): ArticleStatus {
    return this.state;
  }

  get publishedAtEpochMs(): number | null {
    return this.publishedAtValue;
  }

  publish(nowEpochMs: number): void {
    if (!Number.isSafeInteger(nowEpochMs) || nowEpochMs < 0) {
      throw new InvalidArticle("Thời gian xuất bản không hợp lệ");
    }
    if (this.state === "PUBLISHED") {
      throw new PublicationRuleViolation("ALREADY_PUBLISHED");
    }
    if (this.state !== "DRAFT") {
      throw new PublicationRuleViolation("INVALID_STATE");
    }
    if (!this.title.trim() ||
        !this.reviewedForPublication ||
        this.body.trim().length < 100) {
      throw new PublicationRuleViolation("NOT_READY");
    }

    // Mọi điều kiện được kiểm tra trước khi thay đổi state.
    this.state = "PUBLISHED";
    this.publishedAtValue = nowEpochMs;
  }

  snapshot(): ArticleSnapshot {
    return {
      id: this.id,
      title: this.title,
      body: this.body,
      reviewedForPublication: this.reviewedForPublication,
      status: this.state,
      publishedAtEpochMs: this.publishedAtValue,
    };
  }
}
~~~

**Điều đáng chú ý:** `Article.publish()` là nơi có thẩm quyền về trạng thái và điều kiện sẵn sàng. Nó không gọi email adapter hoặc repository, cũng không biết bài được yêu cầu qua HTTP hay worker. `restore()` kiểm tra snapshot, tránh để ORM row lỗi lọt thẳng thành entity hợp lệ.

Trong JavaScript, `String.length` đếm **UTF-16 code units**, không phải số ký tự người đọc nhìn thấy. Ví dụ cố ý định nghĩa tiêu chí này để có hợp đồng xác định; nếu doanh nghiệp cần đếm grapheme, từ, hoặc loại bỏ markup HTML, hãy thay điều kiện tại domain và cập nhật test cùng mô tả nghiệp vụ. Không đặt thuật toán đếm khác trong mỗi controller.

### 6.1. Domain event không đồng nghĩa đã gửi email

`ArticlePublishedEvent` là một **kiểu dữ liệu diễn đạt điều đã xảy ra**; nó không phải một `SendGridMessage`. Việc tạo event sau khi `publish()` hợp lệ chưa chứng minh cập nhật đã commit. Application cần yêu cầu lưu **state và event cùng transaction**, còn worker xử lý giao tin sau commit.

## 7. Application port: mô tả bảo đảm cần thiết, không sao chép SQL API

~~~ts
// application/publish-article-contract.ts
export type VerifiedActor = Readonly<{
  subjectId: string;
  permissions: readonly string[];
}>;

export type PublishArticleInput = Readonly<{
  articleId: string;
  actor: VerifiedActor;
}>;

export type PublishArticleResult =
  | Readonly<{
      ok: true;
      articleId: string;
      outcome: "PUBLISHED" | "ALREADY_PUBLISHED";
      publishedAtEpochMs: number;
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "FORBIDDEN"
        | "NOT_FOUND"
        | "NOT_READY"
        | "INVALID_STATE"
        | "CONFLICT";
    }>;

export interface PublishArticleInputBoundary {
  execute(input: PublishArticleInput):
    Promise<PublishArticleResult>;
}
~~~

~~~ts
// application/publish-article-ports.ts
import type {
  Article, ArticlePublishedEvent,
} from "../domain/article";

export type LoadedArticle = Readonly<{
  article: Article;
  version: number;
}>;

export interface ArticlePublicationStore {
  loadForPublication(articleId: string): Promise<LoadedArticle | null>;

  /**
   * Cập nhật DRAFT -> PUBLISHED có điều kiện version và lưu event
   * vào outbox trong CÙNG một database transaction.
   * SAVED chỉ sau khi toàn bộ transaction commit thành công.
   */
  commitPublishedWithOutbox(
    article: Article,
    expectedVersion: number,
    event: ArticlePublishedEvent,
  ): Promise<"SAVED" | "CONFLICT">;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EventIdGenerator {
  next(): string;
}

export class ArticleStoreUnavailable extends Error {}
~~~

**Port này phục vụ nhu cầu của use case:** đọc bài với version và commit cập nhật kèm outbox. Nó **không** nhận `Prisma.TransactionClient` hay trả `AxiosResponse`. Tên phương thức nói rõ cam kết, tránh một `save(article)` mơ hồ không biết có outbox hay không.

Sự kiện ở đây chứa ID, bài, actor và thời điểm; không chứa SDK email, SMTP headers hoặc connection. `Clock` và `EventIdGenerator` là các port nhỏ có thể dùng fake trong unit test.

### 7.1. Không tạo interface cho mọi class

`Article` là entity với quy tắc cụ thể, không nhất thiết phải có `IArticle` chỉ để lặp lại các phương thức của nó. `ArticlePublicationStore` có lý do tồn tại vì application cần **đảo chiều phụ thuộc với persistence** và cần một hợp đồng có thể kiểm thử. Khác biệt không nằm ở số lượng class mà ở **ranh giới thật**.

## 8. Interactor: điều phối một mục tiêu, không có framework

~~~ts
// application/publish-article.ts
import { PublicationRuleViolation } from "../domain/article";
import type { ArticlePublishedEvent } from "../domain/article";
import type {
  PublishArticleInput, PublishArticleInputBoundary,
  PublishArticleResult,
} from "./publish-article-contract";
import type {
  ArticlePublicationStore, Clock, EventIdGenerator,
} from "./publish-article-ports";

export class PublishArticleInteractor
  implements PublishArticleInputBoundary {

  constructor(
    private readonly articles: ArticlePublicationStore,
    private readonly clock: Clock,
    private readonly eventIds: EventIdGenerator,
  ) {}

  async execute(input: PublishArticleInput):
    Promise<PublishArticleResult> {
    if (!input ||
        typeof input.articleId !== "string" ||
        !input.articleId.trim() ||
        !input.actor ||
        typeof input.actor.subjectId !== "string" ||
        !input.actor.subjectId.trim() ||
        !Array.isArray(input.actor.permissions)) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    if (!input.actor.permissions.includes("article:publish")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    const loaded = await this.articles.loadForPublication(input.articleId);
    if (loaded === null) {
      return { ok: false, code: "NOT_FOUND" };
    }

    const now = this.clock.nowEpochMs();
    try {
      loaded.article.publish(now);
    } catch (error) {
      if (error instanceof PublicationRuleViolation) {
        if (error.code === "ALREADY_PUBLISHED") {
          const previousTime = loaded.article.publishedAtEpochMs;
          if (previousTime === null) {
            throw new Error("Bài đã xuất bản nhưng thiếu thời điểm");
          }
          return {
            ok: true,
            articleId: loaded.article.id,
            outcome: "ALREADY_PUBLISHED",
            publishedAtEpochMs: previousTime,
          };
        }
        return { ok: false, code: error.code };
      }
      throw error; // Lỗi dữ liệu hỏng không giả thành INVALID_INPUT.
    }

    const event: ArticlePublishedEvent = {
      eventId: this.eventIds.next(),
      articleId: loaded.article.id,
      actorId: input.actor.subjectId,
      occurredAtEpochMs: now,
    };

    const result = await this.articles.commitPublishedWithOutbox(
      loaded.article, loaded.version, event,
    );
    if (result === "CONFLICT") {
      // Một request khác vừa thay đổi record: không báo đã commit.
      return { ok: false, code: "CONFLICT" };
    }

    return {
      ok: true,
      articleId: loaded.article.id,
      outcome: "PUBLISHED",
      publishedAtEpochMs: now,
    };
  }
}
~~~

Use case:

1. Kiểm tra hợp đồng và quyền actor.
2. Lấy entity đã khôi phục qua output port.
3. Lấy thời gian qua clock.
4. Gọi hành vi domain.
5. Nếu thay đổi hợp lệ, tạo event và yêu cầu lưu cùng outbox nguyên tử.
6. Chỉ báo `PUBLISHED` khi port cam kết đã commit.

**Interactor không biết** route, HTTP status, SQL syntax, email SDK hay broker. Nếu ngày mai có CLI thực hiện cùng mục tiêu, nó gọi đúng input boundary này.

### 8.1. Idempotency của thao tác xuất bản

Trong phạm vi bài, một bài đã `PUBLISHED` sẽ trả `ALREADY_PUBLISHED` và không ghi event lần hai. Điều này bảo vệ trạng thái và outbox khi một request được gửi lại **sau commit**. Nếu hai request cùng đọc `DRAFT`, chỉ một request được ghi thành công nhờ version; request còn lại nhận `CONFLICT` và có thể tải lại để phát hiện `ALREADY_PUBLISHED`.

**Idempotency về trạng thái không tự bảo đảm gửi email đúng một lần.** Worker có thể crash sau khi gửi email nhưng trước khi ghi nhận ACK. Cần thiết kế riêng cơ chế chống lặp cho delivery.

## 9. HTTP adapter mỏng: parse, gọi boundary, trình bày kết quả

Một controller thích hợp có thể dài vài chục dòng vì xử lý giao thức, nhưng không tự kiểm tra `body.length >= 100` hoặc gửi email.

~~~ts
// infrastructure/http/publish-article-route.ts (mã minh họa)
import type {
  PublishArticleInputBoundary,
} from "../../application/publish-article-contract";

export function registerPublishArticleRoute(
  router: Router,
  useCase: PublishArticleInputBoundary,
): void {
  router.post(
    "/articles/:articleId/publish",
    requireVerifiedEditor,
    async (req, res, next) => {
      try {
        const result = await useCase.execute({
          articleId: req.params.articleId,
          actor: {
            subjectId: req.auth.subjectId,
            permissions: req.auth.permissions,
          },
        });

        if (result.ok) {
          res.status(200).json({
            articleId: result.articleId,
            outcome: result.outcome,
            publishedAtEpochMs: result.publishedAtEpochMs,
          });
          return;
        }

        const statusByCode = {
          INVALID_INPUT: 400,
          FORBIDDEN: 403,
          NOT_FOUND: 404,
          NOT_READY: 409,
          INVALID_STATE: 409,
          CONFLICT: 409,
        } as const;

        res.status(statusByCode[result.code]).json({
          code: result.code,
        });
      } catch (error) {
        next(error); // Middleware lỗi xử lý dependency failure.
      }
    },
  );
}
~~~

`Router`, `requireVerifiedEditor` và `req.auth` giả định do framework và middleware ở vòng ngoài cung cấp. **Actor phải được xác thực**; không xây `permissions` từ `req.body.permissions`. Với request chưa đăng nhập, middleware có thể trả `401`; với actor hợp lệ nhưng thiếu quyền, use case trả `FORBIDDEN` để HTTP adapter map thành `403`.

Controller có thể có validation shape và rate limit, nhưng domain policy về điều kiện xuất bản không phụ thuộc vào việc HTTP adapter được gọi trước.

## 10. SQL adapter: ánh xạ và cam kết lưu, không điều phối email

Một database adapter cần đủ phức tạp để thực hiện **hợp đồng bền vững**. Transaction, kiểm tra số hàng cập nhật, mapping, phiên bản và xử lý lỗi database là trách nhiệm hợp lệ. Điều đó khác với việc adapter quyết định ai được xuất bản và ai nhận email.

### 10.1. Mapper và cấu trúc database minh họa

~~~ts
// infrastructure/sql/sql-article-publication-store.ts
import {
  Article, type ArticleStatus,
  type ArticlePublishedEvent,
} from "../../domain/article";
import type {
  ArticlePublicationStore, LoadedArticle,
} from "../../application/publish-article-ports";

type ArticleRow = Readonly<{
  id: unknown;
  title: unknown;
  body: unknown;
  reviewed_for_publication: unknown;
  status: unknown;
  published_at_epoch_ms: unknown;
  version: unknown;
}>;

interface ArticleTransaction {
  markPublishedIfVersion(args: {
    id: string;
    expectedVersion: number;
    publishedAtEpochMs: number;
  }): Promise<0 | 1>;

  insertOutbox(args: {
    eventId: string;
    type: "ArticlePublished";
    payloadJson: string;
  }): Promise<void>;
}

interface ArticleDatabase {
  readArticle(id: string): Promise<ArticleRow | null>;
  transaction<T>(
    work: (tx: ArticleTransaction) => Promise<T>,
  ): Promise<T>;
  // transaction() chỉ resolve sau khi COMMIT thành công;
  // callback throw -> rollback và reject.
}

function isArticleStatus(value: unknown): value is ArticleStatus {
  return value === "DRAFT" ||
         value === "PUBLISHED" ||
         value === "ARCHIVED";
}

export class SqlArticlePublicationStore
  implements ArticlePublicationStore {

  constructor(private readonly db: ArticleDatabase) {}

  async loadForPublication(id: string):
    Promise<LoadedArticle | null> {
    const row = await this.db.readArticle(id);
    if (row === null) return null;

    if (!isArticleStatus(row.status) ||
        typeof row.version !== "number" ||
        !Number.isSafeInteger(row.version) || row.version < 0 ||
        (row.published_at_epoch_ms !== null &&
         (typeof row.published_at_epoch_ms !== "number" ||
          !Number.isSafeInteger(row.published_at_epoch_ms)))) {
      throw new Error("Dữ liệu bài viết từ DB không hợp lệ");
    }

    const article = Article.restore({
      id: row.id as string,
      title: row.title as string,
      body: row.body as string,
      reviewedForPublication: row.reviewed_for_publication as boolean,
      status: row.status,
      publishedAtEpochMs: row.published_at_epoch_ms as number | null,
    });
    return { article, version: row.version };
  }

  async commitPublishedWithOutbox(
    article: Article,
    expectedVersion: number,
    event: ArticlePublishedEvent,
  ): Promise<"SAVED" | "CONFLICT"> {
    const snapshot = article.snapshot();
    if (snapshot.status !== "PUBLISHED" ||
        snapshot.publishedAtEpochMs === null ||
        event.articleId !== snapshot.id ||
        event.occurredAtEpochMs !== snapshot.publishedAtEpochMs ||
        !event.eventId.trim() || !event.actorId.trim()) {
      throw new Error("Yêu cầu lưu xuất bản không hợp lệ");
    }

    return this.db.transaction(async (tx) => {
      const affected = await tx.markPublishedIfVersion({
        id: snapshot.id,
        expectedVersion,
        publishedAtEpochMs: snapshot.publishedAtEpochMs as number,
      });
      if (affected === 0) return "CONFLICT" as const;

      await tx.insertOutbox({
        eventId: event.eventId,
        type: "ArticlePublished",
        payloadJson: JSON.stringify(event),
      });
      return "SAVED" as const;
    });
  }
}
~~~

Trong đoạn mã này, `ArticleDatabase` và `ArticleTransaction` là abstraction **nội bộ adapter** để minh họa driver. Không dùng chúng làm output port của application. Trong thực tế, tên cột, kiểu dữ liệu epoch và API transaction sẽ tùy database/ORM.

**Lưu ý về các ép kiểu `as`:** chúng chỉ hỗ trợ TypeScript, không xác minh runtime. `Article.restore()` là lớp kiểm tra dữ liệu domain, còn adapter cần kiểm tra rõ các representation của driver (ví dụ epoch ms ở dạng `bigint` hoặc `Date`). Không được giả định mọi database driver đều trả đúng `number` mà không mất chính xác.

### 10.2. Cập nhật nguyên tử và outbox

Một implementation của `markPublishedIfVersion` có thể dùng:

~~~sql
UPDATE articles
SET status = 'PUBLISHED',
    published_at_epoch_ms = :publishedAtEpochMs,
    version = version + 1
WHERE id = :id
  AND status = 'DRAFT'
  AND version = :expectedVersion;
~~~

Sau khi cập nhật đúng một hàng, adapter chèn outbox event trong **cùng transaction**. Chỉ khi cả hai thao tác commit thành công mới trả `SAVED`. Nếu không khớp version/trạng thái, trả `CONFLICT` và **không tạo outbox event**. Nếu chèn outbox lỗi thì phải **rollback cập nhật bài**.

Điều kiện quan trọng: **mọi đường sửa bài** phải cập nhật version theo cùng quy tắc, kể cả job và công cụ quản trị. Nếu một code path sửa body/review mà không tăng version, check `WHERE version = ?` không còn chống được lost update.

SQL adapter **không có quyền tự phát event** theo bất kỳ cập nhật nào; application xác định event nghiệp vụ cần đi cùng thao tác và port mô tả cam kết nguyên tử. Có thể đặt logic tạo event trong entity hoặc interactor tùy thiết kế, nhưng event phải phản ánh một chuyển trạng thái thành công.

### 10.3. Vì sao không gửi email trực tiếp trong repository?

Hãy xét một repository làm:

~~~ts
await db.updateArticle(article);
await emailAdapter.sendArticlePublished(article.id);
return "SAVED";
~~~

Ba tình huống khó xử lý:

- **DB đã commit, email lỗi:** repository ném lỗi nhưng state đã thay đổi. Retry có thể tạo email trùng hoặc trả kết quả khó hiểu.
- **Email đã gửi, transaction rollback:** người nhận được thông báo về bài chưa xuất bản.
- **Request bị timeout sau email:** caller retry; nếu không có dedup, email có thể gửi nhiều lần.

**Transactional outbox** ghi một sự kiện cần giao cùng transaction với thay đổi bài. Worker đọc outbox sau commit và gửi thông báo qua một workflow riêng. Điều này giải quyết tính nguyên tử **giữa trạng thái DB và ý định phát sự kiện**, nhưng **không tự bảo đảm exactly-once email delivery**. Worker vẫn cần retry, tracking, deduplication hoặc idempotency theo khả năng của bên nhận.

## 11. Email adapter không nên chọn người nhận hoặc quyết định nghiệp vụ

Một email adapter chỉ nên biết cách biến một yêu cầu gửi thông báo **đã được ứng dụng xác định** thành lời gọi SMTP/SDK, cùng xử lý lỗi, timeout, rate limit và metadata hạ tầng.

### 11.1. Một port khác cho quy trình thông báo

~~~ts
// application/notification-ports.ts
export type PublicationNotification = Readonly<{
  eventId: string;
  articleId: string;
  recipientId: string;
}>;

export interface PublicationAudienceReader {
  recipientIdsForArticle(articleId: string):
    Promise<readonly string[]>;
}

export interface PublicationNotificationSender {
  send(notification: PublicationNotification): Promise<void>;
}
~~~

Một use case xử lý event có thể:

1. Nhận `ArticlePublishedEvent` từ worker sau khi xác minh event schema.
2. Xác định người nhận qua `PublicationAudienceReader` và quy tắc thông báo.
3. Yêu cầu `PublicationNotificationSender` gửi theo từng recipient.
4. Ghi nhận trạng thái xử lý/dedup trên một port phù hợp.

`EmailSdkAdapter` hiện thực `PublicationNotificationSender`; nó **không cần import `SqlArticlePublicationStore` hoặc `ArticleHttpController`**. Nếu phải tải địa chỉ email thực tế, có thể định nghĩa port/capability phù hợp và xác định nơi giữ quyền truy cập dữ liệu; đừng đưa toàn bộ lựa chọn người nhận vào SDK adapter.

### 11.2. Luồng sau khi tách

~~~mermaid
sequenceDiagram
  participant HTTP as HTTP Adapter
  participant UC as PublishArticle
  participant Domain as Article Entity
  participant Store as PublicationStore Port
  participant SQL as SQL + Outbox Adapter
  participant Worker as Outbox Worker
  participant Notify as Notification Use Case
  participant Mail as Email Adapter

  HTTP->>UC: execute(input)
  UC->>Store: loadForPublication(id)
  Store->>SQL: thực thi qua adapter
  SQL-->>UC: Article + version
  UC->>Domain: publish(now)
  Domain-->>UC: state PUBLISHED
  UC->>Store: commitPublishedWithOutbox(...)
  Store->>SQL: transaction
  SQL-->>UC: SAVED sau commit
  UC-->>HTTP: PUBLISHED
  Worker->>Notify: xử lý ArticlePublished
  Notify->>Mail: send(notification)
  Mail-->>Notify: kết quả kỹ thuật
~~~

Sơ đồ thể hiện **tương tác lúc chạy**, không phải chiều import: application import `ArticlePublicationStore` (interface), còn SQL adapter hiện thực nó. Trong mã nguồn không cần có dependency từ use case đến `SqlArticlePublicationStore`.

### 11.3. Worker có thể nhận lại event nhiều lần

Outbox polling hoặc broker delivery thường mang ngữ nghĩa **at-least-once**. Nếu mail provider đã nhận request nhưng worker mất kết nối trước khi ghi ACK, lần gửi lại có thể tạo email trùng. Các hướng xử lý:

- Lưu khóa `(eventId, recipientId)` và trạng thái gửi/đã xử lý.
- Sử dụng idempotency key của provider khi có cam kết hỗ trợ tương ứng.
- Có backoff, giới hạn retry, dead-letter, tracing và đối soát khi kết quả không chắc chắn.
- Nêu rõ yêu cầu “không mất thông báo” và giới hạn của “không trùng thông báo”; không hứa exactly once nếu cơ chế không bảo đảm.

Các quyết định này thuộc thiết kế **notification workflow** và cơ chế adapter, không phải lý do để SQL repository gọi email adapter trực tiếp.

## 12. Composition root: nơi được phép biết concrete adapters

Sau khi tách, bootstrap chịu trách nhiệm nối các thành phần:

~~~ts
// infrastructure/bootstrap.ts (mã minh họa)
const publicationStore = new SqlArticlePublicationStore(database);
const clock: Clock = new SystemClock();
const eventIds: EventIdGenerator = new UuidEventIdGenerator();

const publishArticle: PublishArticleInputBoundary =
  new PublishArticleInteractor(publicationStore, clock, eventIds);

registerPublishArticleRoute(router, publishArticle);

// Một process khác có thể khởi tạo:
// const notificationSender = new EmailSdkAdapter(emailSdk);
// const notifyPublication = new NotifyArticlePublication(...);
// registerOutboxWorker(notifyPublication, ...);
~~~

**Composition root ở vòng ngoài được phép import** use case, domain policy và các adapter để gắn dependency. Controller chỉ phụ thuộc `PublishArticleInputBoundary`; interactor chỉ phụ thuộc `ArticlePublicationStore`, `Clock` và `EventIdGenerator`. Không có cycle giữa controller, SQL và email.

Các process HTTP và worker không bắt buộc dùng cùng một instance. “Cùng chính sách” có nghĩa chúng dùng cùng module/hợp đồng nghiệp vụ, còn mỗi process khởi tạo dependency riêng.

### 12.1. Đồ thị phụ thuộc mã nguồn sau refactor

~~~mermaid
flowchart TB
  subgraph INF["Vòng ngoài"]
    HTTP["HTTP Controller"]
    SQL["SqlArticlePublicationStore"]
    WORKER["Outbox Worker"]
    EMAIL["EmailSdkAdapter"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    IB["PublishArticleInputBoundary"]
    UC["PublishArticleInteractor"]
    STORE["ArticlePublicationStore Port"]
    NOTIFY["Notification Use Case / Ports"]
  end
  subgraph DOMAIN["Domain"]
    ARTICLE["Article Entity"]
    EVENT["ArticlePublishedEvent"]
  end

  HTTP --> IB
  UC -. "implements" .-> IB
  UC --> STORE
  UC --> ARTICLE
  UC --> EVENT
  SQL -. "implements" .-> STORE
  WORKER --> NOTIFY
  EMAIL -. "implements" .-> NOTIFY
  ROOT --> HTTP
  ROOT --> UC
  ROOT --> SQL
  ROOT --> WORKER
  ROOT --> EMAIL
~~~

**Các đường nét** ở sơ đồ này biểu thị quan hệ phụ thuộc/hiện thực abstraction. Adapter có thể dùng utility chung trong hạ tầng nhưng không import ngược controller hoặc buộc domain biết SDK.

## 13. Cách kiểm tra codebase để tìm adapter đang làm quá việc

Không chỉ nhìn tên file. Một class đặt trong `infrastructure` vẫn có thể chứa chính sách; một class mang tên `Service` vẫn có thể chỉ là wrapper kỹ thuật.

### 13.1. Đọc trách nhiệm theo “lý do thay đổi”

Chọn một adapter và liệt kê các lý do khiến nó phải sửa:

| Lý do thay đổi | Có nên buộc sửa `SqlArticlePublicationStore`? | Có nên buộc sửa `PublishArticleInteractor` hoặc domain? |
| --- | --- | --- |
| Đổi Prisma sang SQL driver khác. | Có. | Không, nếu port giữ hợp đồng. |
| Đổi table/column hoặc transaction API. | Có. | Không nếu semantics không đổi. |
| Tăng ngưỡng nội dung đủ điều kiện xuất bản. | Không. | Entity/domain policy có thể cần sửa. |
| Cho quản trị viên xuất bản bài không cần review. | Không chỉ SQL. | Domain/authorization policy cần quyết định rõ. |
| Thay email provider. | Không. | Notification email adapter thay đổi; use case có thể giữ nguyên. |
| Đổi format HTTP response. | Không. | HTTP presenter/adapter thay đổi. |
| Yêu cầu lưu event cùng commit. | Có, để thực hiện transaction. | Application port/use case phải diễn đạt cam kết. |

Nếu một adapter thường xuyên phải sửa vì **cả yêu cầu nghiệp vụ lẫn thay đổi công nghệ không liên quan**, đó là tín hiệu trách nhiệm đang bị trộn.

### 13.2. Truy vết một thao tác từ đầu vào đến hiệu ứng

Với `POST /articles/:id/publish`, vẽ:

1. Controller nhận và xác thực input.
2. Use case xử lý authorization và trình tự.
3. Domain quyết định trạng thái hợp lệ.
4. Output port mô tả lưu và outbox.
5. SQL adapter thực hiện transaction.
6. Worker/notification workflow xử lý tác động ngoài.

Đối chiếu code thật: nhánh nghiệp vụ nằm ở đâu? Quy tắc có bị lặp ở hai kênh? Repository có gửi network request? Có phần nào gọi trực tiếp controller khác? Khi một lớp đã thuộc vòng ngoài thì **nó không nên là nơi duy nhất bảo vệ chính sách áp dụng cho mọi kênh**.

### 13.3. Tìm dấu hiệu qua import graph

Những truy vấn/thao tác kiểm tra có thể thực hiện bằng IDE, static analysis hoặc dependency linter:

- **Từ domain:** tìm import chứa `express`, `nestjs`, `prisma`, `sequelize`, `axios`, `aws-sdk`, thư viện email.
- **Từ application:** tìm import từ `infrastructure`, `controllers`, `database-adapters` và các class SDK cụ thể.
- **Từ adapter:** tìm import qua lại giữa `http`, `sql` và `email` không có lý do kỹ thuật rõ.
- **Trong class adapter:** tìm `discount`, `approval`, `eligible`, `threshold`, `businessStatus`, `role` hoặc nhiều câu `switch` theo loại khách/đơn.
- **Trong test:** tìm use case test phải dựng `Request`, `Response`, ORM session hoặc email SDK.

Các từ khóa chỉ giúp **điều tra**, không phải bằng chứng tự động. Ví dụ, adapter kiểm tra `status` để map enum hoặc chống concurrent update có thể hoàn toàn đúng. Cần review **ngữ nghĩa và owner** trước khi di chuyển code.

### 13.4. Mô hình hóa bằng ma trận phụ thuộc

| Từ → Đến | Domain | Application | HTTP Adapter | SQL Adapter | Email Adapter |
| --- | :---: | :---: | :---: | :---: | :---: |
| **Domain** | ✓ | Không | Không | Không | Không |
| **Application** | Có | ✓ | Không | Không | Không |
| **HTTP Adapter** | Khi cần type | Có | ✓ | Tránh trực tiếp | Tránh trực tiếp |
| **SQL Adapter** | Có | Có | Tránh | ✓ | Tránh nếu điều phối nghiệp vụ |
| **Email Adapter** | Khi cần type | Có | Tránh | Tránh nếu điều phối nghiệp vụ | ✓ |

**Không suy ra rằng mọi import giữa adapter đều bị cấm**; ma trận nhấn mạnh chỗ cần review. Helper thuần của hạ tầng có thể là dependency hợp lệ. Vòng trong import ra vòng ngoài mới là vi phạm trực tiếp Dependency Rule.

### 13.5. Chu trình có hai dạng

**Chu trình mã nguồn**: A import B, B import C, C import A. Có thể phát hiện bằng công cụ phân tích module graph, dependency rule hoặc kiểm tra thành phần liên thông mạnh.

**Chu trình gọi lúc chạy**: A gọi B, B lại gọi A qua callback hoặc message. Điều này không nhất thiết sai (ví dụ các cơ chế event-driven), nhưng cần xem xét reentrancy, idempotency và trách nhiệm. **Không đánh đồng cycle trong call graph với vi phạm Dependency Rule**.

## 14. Kiểm thử để giữ business logic ngoài adapter

Kiểm thử nên được chia theo ranh giới; nếu chỉ có end-to-end test, khó biết policy sai hay adapter mapping sai.

### 14.1. Unit test entity không dùng HTTP/database

~~~ts
// domain/article.test.ts (minh họa)
import { strict as assert } from "node:assert";
import {
  Article, PublicationRuleViolation,
} from "./article";

const makeDraft = (body: string, reviewed: boolean) =>
  Article.restore({
    id: "article-42",
    title: "Tựa đề",
    body,
    reviewedForPublication: reviewed,
    status: "DRAFT",
    publishedAtEpochMs: null,
  });

const notReady = makeDraft("Nội dung ngắn", true);
assert.throws(() => notReady.publish(10_000), PublicationRuleViolation);
assert.equal(notReady.status, "DRAFT");
assert.equal(notReady.publishedAtEpochMs, null);

const notReviewed = makeDraft("A".repeat(100), false);
assert.throws(
  () => notReviewed.publish(10_000),
  PublicationRuleViolation,
);
assert.equal(notReviewed.status, "DRAFT");

const valid = makeDraft("A".repeat(100), true);
valid.publish(10_000);
assert.equal(valid.status, "PUBLISHED");
assert.equal(valid.publishedAtEpochMs, 10_000);
assert.throws(() => valid.publish(10_001), PublicationRuleViolation);
~~~

Test này không cần SQL client hoặc mail SDK. Nếu đổi cơ chế gửi thông báo, unit test của `Article` không có lý do phải sửa.

### 14.2. Unit test use case bằng fake port

~~~ts
// application/publish-article.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { Article } from "../domain/article";
import { PublishArticleInteractor } from "./publish-article";
import type {
  ArticlePublicationStore, Clock, EventIdGenerator,
} from "./publish-article-ports";

const commits: Array<{
  articleId: string;
  expectedVersion: number;
  eventId: string;
}> = [];

const store: ArticlePublicationStore = {
  async loadForPublication() {
    return {
      article: Article.restore({
        id: "article-42",
        title: "Tựa đề",
        body: "A".repeat(120),
        reviewedForPublication: true,
        status: "DRAFT",
        publishedAtEpochMs: null,
      }),
      version: 7,
    };
  },
  async commitPublishedWithOutbox(article, expectedVersion, event) {
    commits.push({
      articleId: article.id, expectedVersion,
      eventId: event.eventId,
    });
    return "SAVED";
  },
};

const clock: Clock = { nowEpochMs: () => 10_000 };
const ids: EventIdGenerator = { next: () => "event-1" };
const publish = new PublishArticleInteractor(store, clock, ids);

const result = await publish.execute({
  articleId: "article-42",
  actor: {
    subjectId: "editor-1",
    permissions: ["article:publish"],
  },
});

assert.deepEqual(result, {
  ok: true,
  articleId: "article-42",
  outcome: "PUBLISHED",
  publishedAtEpochMs: 10_000,
});
assert.deepEqual(commits, [{
  articleId: "article-42",
  expectedVersion: 7,
  eventId: "event-1",
}]);
~~~

Fake chứng minh use case **gọi đúng port và map kết quả hợp đồng**; nó **không chứng minh** SQL adapter thực sự commit state và outbox nguyên tử. Để kiểm chứng điều ấy, cần integration test database thật.

### 14.3. Ma trận test theo chủ sở hữu

| Vấn đề | Test phù hợp | Điều phải chứng minh |
| --- | --- | --- |
| Nội dung 99, 100, 101 ký tự; review false/true. | Domain unit test. | Đúng ngưỡng, sai thì state không đổi. |
| Không thể xuất bản `ARCHIVED`. | Domain unit test. | `INVALID_STATE`, không đổi publishedAt. |
| Actor thiếu `article:publish`. | Use case unit test. | `FORBIDDEN`, không gọi repository. |
| Bài đã xuất bản. | Use case unit test. | `ALREADY_PUBLISHED`, không tạo outbox mới. |
| SQL trả `CONFLICT`. | Use case unit test. | Không báo `PUBLISHED` khi chưa commit. |
| HTTP path param sai, token thiếu. | HTTP adapter/auth test. | Parse và xác thực đúng, không đưa request thô vào use case. |
| `InvalidArticle` từ row hỏng. | SQL mapper test. | Không âm thầm coi row hỏng là `NOT_FOUND`. |
| Hai yêu cầu cùng version. | SQL integration test. | Chỉ một commit thành công; không ghi đè state mới. |
| Outbox insert thất bại sau update. | SQL transaction integration test. | Rollback cả cập nhật article; không có trạng thái nửa vời. |
| Email provider trả 429/timeout. | Email adapter/worker test. | Backoff, phân loại lỗi, không giả đã gửi. |
| Worker giao event hai lần. | Notification workflow test. | Dedup theo ID/event và recipient theo hợp đồng. |
| Domain import ORM hoặc use case import SQL concrete. | Architecture/static test. | Dependency Rule được bảo vệ tự động. |

### 14.4. Kiểm thử adapter bằng fake input boundary

Để kiểm tra HTTP adapter, không cần chạy thật policy nội dung. Có thể cung cấp:

~~~ts
const fakeBoundary: PublishArticleInputBoundary = {
  async execute(input) {
    assert.equal(input.articleId, "article-42");
    assert.equal(input.actor.subjectId, "editor-1");
    return {
      ok: true,
      articleId: "article-42",
      outcome: "PUBLISHED",
      publishedAtEpochMs: 10_000,
    };
  },
};
~~~

HTTP adapter test chứng minh **request → DTO**, verified actor, result → HTTP response. Domain unit test kiểm tra quy tắc xuất bản; không copy lại bài toán 100 ký tự vào test của route.

## 15. Những trường hợp ranh giới không hoàn toàn trắng/đen

### 15.1. SQL có thể kiểm tra điều kiện nghiệp vụ để bảo vệ atomicity?

**Có thể**, nếu đó là việc thực thi bảo đảm mà application yêu cầu và **không trở thành nơi duy nhất** giữ chính sách. Ví dụ `UPDATE ... WHERE status='DRAFT' AND version=?` giúp không ghi đè một bài vừa được xuất bản/hủy. Entity vẫn quyết định điều kiện có thể xuất bản, use case vẫn điều phối.

Khi điều kiện thay đổi phức tạp (ví dụ phải có hai người review), không nên viết một công thức khác trong SQL rồi cho nó cạnh tranh với domain. Có thể dùng version của snapshot, constraint phù hợp hoặc một policy được tái tổ chức để mọi đường cập nhật giữ cùng bất biến.

### 15.2. Controller có được gọi repository trực tiếp?

Với một **read-only query rất đơn giản**, đôi khi kiến trúc chọn một query handler/read model riêng và controller gọi abstraction ấy. Nhưng controller tự import `SqlRepository` rồi quyết định quyền, lọc dữ liệu, commit thay đổi thường khiến input adapter kiêm application service. Hãy kiểm tra **có mục tiêu ứng dụng và policy cần sở hữu không**, không máy móc yêu cầu một class cho mọi thao tác.

### 15.3. Adapter A được dùng helper của Adapter B?

Một utility hạ tầng như JSON serializer, HTTP client wrapper, retry decorator hoặc một mapper thuần có thể được nhiều adapter dùng mà không vi phạm Domain Rule. Vấn đề là quan hệ có **một chiều và mang tính kỹ thuật** hay đang làm dependency qua lại, tạo vòng import và chứa business workflow.

### 15.4. Repository cần transaction và audit log thì sao?

Nếu audit là **bản ghi bắt buộc phải tồn tại cùng commit**, application port nên diễn đạt cam kết và SQL adapter có thể ghi hai bảng trong cùng transaction. Nếu audit là **thông báo ra hệ thống khác** hoặc monitoring log best-effort, cần phân biệt tính bền vững và chính sách thất bại. Không đồng nhất mọi `logger.info` với domain event, cũng không giấu thay đổi nghiệp vụ vào một database trigger không được mô tả.

### 15.5. Có cần domain service mới cho mọi `if`?

Không. Một invariant của `Article` nên nằm trong `Article.publish()`, một chính sách áp dụng nhiều entity có thể thuộc domain service, còn phân quyền và trình tự thuộc use case. Thêm lớp chỉ vì muốn “rút code khỏi adapter” mà không xác định chủ sở hữu sẽ dẫn tới abstraction rỗng.

### 15.6. Tất cả adapter có phải là class?

Không. Adapter có thể là một hàm ánh xạ, một factory tạo handler, hoặc một module chứa implementation. Điều quan trọng là **hợp đồng, hướng import và trách nhiệm**, không phải áp dụng pattern class cứng nhắc.

### 15.7. Thay email bằng queue có cần sửa domain?

Nếu chính sách “khi xuất bản, cần phát sự kiện để xử lý thông báo” không đổi, domain và `PublishArticle` có thể giữ nguyên nếu port/outbox contract vẫn đúng. Worker/integration adapter và composition root có thể thay đổi. Nếu nghiệp vụ thay đổi đối tượng nhận hoặc thời điểm gửi, notification use case/domain policy sẽ cần sửa.

### 15.8. Adapter chứa nhiều dòng map dữ liệu có phải logic nghiệp vụ?

Không nhất thiết. Một mapper chuyển nhiều trường SDK, kiểm tra định dạng và chuẩn hóa đơn vị có thể dài nhưng vẫn đúng vai trò adapter. Nên tách thành helper, kiểm thử schema và quản lý phiên bản SDK, **không đẩy kiểu SDK vào entity chỉ để làm adapter ngắn hơn**.

### 15.9. Tách adapter có tự giải quyết coupling không?

Không. Nếu chia `FatController` thành `ControllerA` và `ControllerB` nhưng cả hai vẫn import `SqlStore`, tự viết business rule và gọi email SDK thì coupling vẫn còn. Phải **di chuyển quyền sở hữu policy và phụ thuộc** chứ không chỉ di chuyển các dòng code.

## 16. Quy trình tái cấu trúc một adapter đang chứa nghiệp vụ

Có thể thực hiện từng bước với hệ thống đang chạy:

1. **Vẽ đường đi của một use case:** từ HTTP/CLI/job đến domain, persistence, external calls và kết quả.
2. **Ghi lại behavior hiện tại:** điều kiện nghiệp vụ, mã lỗi, trạng thái, transaction, thông báo và retry.
3. **Viết test đặc tả trước khi sửa:** đặc biệt kiểm tra trạng thái biên, actor thiếu quyền và trường hợp cập nhật đồng thời.
4. **Phân loại từng trách nhiệm:** transport, authentication, authorization, invariant, orchestration, persistence, notification.
5. **Định nghĩa input boundary và DTO trung lập:** không dùng `Request` hoặc SDK response trong application.
6. **Đưa invariant về entity/domain policy:** phương thức có tên theo ý định, bảo đảm lỗi không để lại trạng thái dở dang.
7. **Đưa orchestration vào interactor:** permission, load, call domain, commit, map application result.
8. **Thiết kế output port theo cam kết:** version, transaction, idempotency và outbox nếu cần; không chỉ copy CRUD method.
9. **Thu gọn adapter:** HTTP chỉ map protocol, SQL chỉ mapping/transaction, email chỉ gửi theo yêu cầu được định nghĩa.
10. **Xóa dependency trực tiếp giữa các adapter sai ranh giới:** chuyển việc nối concrete sang composition root; helper hạ tầng có thể giữ nếu hợp lý.
11. **Bảo đảm hiệu ứng ngoài:** dùng outbox/saga/retry/dedup đúng yêu cầu, không gọi network bên trong DB transaction một cách tùy tiện.
12. **Kiểm tra import graph:** domain/application không import `infrastructure`, SQL/email không import controller, không có cycle đáng ngờ.
13. **Chạy unit, contract và integration test:** cùng kết quả nghiệp vụ qua nhiều kênh; adapter thật đáp ứng lời hứa port.
14. **Xóa đường cũ sau khi xác minh:** tránh vừa có quy tắc trong controller vừa có quy tắc mới trong entity.

### 16.1. Refactor và thay đổi nghiệp vụ phải được phân biệt

Nếu đồng thời tăng ngưỡng nội dung, đổi trạng thái và thay email provider, rất khó xác định một khác biệt do tái cấu trúc hay do chính sách mới. Nên tách **giữ nguyên hành vi cũ** và **thay chính sách** thành hai thay đổi có test rõ, trừ khi được chỉ định thực hiện migration nghiệp vụ có chủ đích.

### 16.2. Những chỉ số dùng để theo dõi tiến triển

Không nên đặt mục tiêu “giảm tất cả adapter xuống dưới 100 dòng”. Hãy đánh giá:

- Số quy tắc nghiệp vụ **chỉ tồn tại ở adapter** còn bao nhiêu.
- Use case có thể unit test **không khởi động framework** hay không.
- Domain/application có import `infrastructure` hay không.
- Có bao nhiêu **adapter-to-adapter business calls** và import cycles.
- Thay SDK/DB có buộc sửa entity/use case không, khi hợp đồng nghiệp vụ không đổi.
- Có integration test chứng minh transaction, outbox và concurrency theo port không.
- Các kênh HTTP/CLI/worker có cùng ngữ nghĩa trả kết quả hay không.

Đây là những phép đo chất lượng ranh giới, không phải chỉ số “càng nhiều abstraction càng tốt”.

## 17. Bài tập thực hành

### Bài tập A — Phân loại câu lệnh trong HTTP controller

Controller nhận `articleId`, kiểm tra cookie, kiểm tra `body.length >= 100`, gọi database, trả `409` khi bài chưa sẵn sàng.

**Yêu cầu:** phần nào được giữ ở HTTP adapter và phần nào cần chuyển?

**Gợi ý:** Parse ID, xác thực session, map lỗi sang HTTP nằm ở adapter. Quy tắc độ dài/review/trạng thái vào entity; quyền hành động và trình tự đọc/sửa/lưu vào use case; SQL được truy cập qua output port.

### Bài tập B — Phân biệt logic chống race và logic domain

Entity đã kiểm tra `status === "DRAFT"` trước khi publish. SQL adapter vẫn dùng `UPDATE ... WHERE status='DRAFT' AND version=:version`.

**Yêu cầu:** đây có phải trùng lặp sai không?

**Gợi ý:** Không nhất thiết. Entity bảo vệ chuyển trạng thái trên snapshot, SQL kiểm tra snapshot chưa bị thay đổi trước commit. Cần mọi đường ghi cùng version policy và SQL không tự phát minh ngưỡng nghiệp vụ khác.

### Bài tập C — Chu trình giữa ba adapter

`HttpController` import `SqlArticleRepository`, repository import `EmailAdapter`, email adapter import `HttpController` để dùng helper format.

**Yêu cầu:** vẽ đồ thị source dependencies, chỉ ra cycle và đề xuất ranh giới mới.

**Gợi ý:** HTTP → SQL → Email → HTTP là cycle. HTTP phụ thuộc input boundary; use case phụ thuộc publication port; SQL adapter hiện thực port; notification flow dùng port khác; formatting thuần có thể tách thành helper riêng nếu thực sự cần.

### Bài tập D — Vì sao gửi email trong repository gây lỗi?

Repository commit bài thành công, gửi email thất bại và ném exception. HTTP client retry toàn bộ request.

**Yêu cầu:** mô tả rủi ro và đề xuất cơ chế bền vững hơn.

**Gợi ý:** DB và email không cùng transaction; client có thể hiểu nhầm lần commit thành thất bại, retry gây email trùng. Dùng transactional outbox để lưu ý định phát sự kiện cùng commit, worker gửi với retry/dedup có chủ đích.

### Bài tập E — Tìm chủ sở hữu cho một chính sách nhiều biến thể

`ShippingSdkAdapter` chứa `if (tier === "GOLD") fee *= 0.8`, còn `SqlOrderRepository` chứa giới hạn phí tối đa.

**Yêu cầu:** đánh giá cách tổ chức và nơi đưa mỗi quy tắc.

**Gợi ý:** Giảm theo tier và giới hạn phí là domain policy; adapter chỉ chuyển mã/đơn vị, gọi SDK hoặc lưu dữ liệu. Use case lấy tier và các facts qua port, gọi policy rồi yêu cầu lưu/trả kết quả.

### Bài tập F — Kết quả test fake có đủ không?

`PublishArticleInteractor` unit test thành công với fake `ArticlePublicationStore` trả `SAVED`, nhưng SQL adapter thực hiện hai lệnh update/article insert/outbox không có transaction.

**Yêu cầu:** xác định điều còn thiếu.

**Gợi ý:** Unit test chỉ chứng minh use case xử lý hợp đồng đúng. Adapter vi phạm cam kết nguyên tử; cần integration test ép lỗi outbox insert và kiểm tra rollback bài, đồng thời test concurrent version.

### Bài tập G — Khi adapter được phép gọi helper khác

`EmailSdkAdapter` import `HttpRetryUtility` và `JsonCodec` từ một package hạ tầng dùng chung, không có import ngược và không chứa business rule.

**Yêu cầu:** có nhất thiết vi phạm Clean Architecture không?

**Gợi ý:** Không. Đây có thể là cộng tác kỹ thuật giữa các module vòng ngoài. Kiểm tra helper không kéo business policy vào adapter, không tạo source cycle và không khiến domain/application biết công nghệ.

### Bài tập H — Chẩn đoán bằng import graph và test

Một use case muốn test trạng thái xuất bản phải dựng `Express.Request`, fake ORM transaction và email SDK. Đồng thời có import `application/publish-article.ts → infrastructure/sql`.

**Yêu cầu:** nêu tối thiểu ba dấu hiệu sai và thiết kế lại test.

**Gợi ý:** Use case phụ thuộc HTTP request, SQL concrete, email SDK; Dependency Rule bị vi phạm. Tạo input DTO, `ArticlePublicationStore`/`Clock`/`EventIdGenerator` ports. Unit test bằng fake; adapter tests riêng cho HTTP mapping, SQL transaction và email SDK.

## 18. Checklist review adapter và hướng phụ thuộc

- [ ] Mỗi adapter có ranh giới rõ: HTTP, SQL/ORM, SDK, presenter hoặc worker.
- [ ] Các quy tắc bất biến/trạng thái có **owner** trong domain, không chỉ ở controller/repository.
- [ ] Use case sở hữu điều phối và authorization cần thiết, không để adapter tự ra quyết định nghiệp vụ.
- [ ] HTTP adapter chỉ parse, xác thực, map input/output; không truyền nguyên `Request` vào lõi.
- [ ] Persistence adapter chỉ map và thực thi hợp đồng I/O; không tự chọn ai nhận email hoặc tính giảm giá.
- [ ] SDK adapter không trả raw SDK response hoặc kiểu nhà cung cấp qua port.
- [ ] Entity/domain không import framework, ORM, email client hay module infrastructure.
- [ ] Use case chỉ phụ thuộc domain và port/contract thuộc vòng trong.
- [ ] Adapter hiện thực output port và composition root là nơi gắn concrete dependency.
- [ ] Không có import cycle giữa controller, SQL adapter và notification adapter.
- [ ] Mọi adapter-to-adapter dependency có lý do kỹ thuật một chiều, không giấu workflow.
- [ ] Ghi có version/transaction khi cần; port mô tả cam kết rõ ràng.
- [ ] Gửi sự kiện sau commit có cơ chế outbox/độ bền phù hợp khi nghiệp vụ yêu cầu.
- [ ] Retry/duplicate message được xem xét theo hiệu ứng thật, không mặc định exactly once.
- [ ] Actor/quyền được xác thực qua trust boundary, không tin dữ liệu tự khai.
- [ ] Domain unit test không cần DB hoặc HTTP; use case test dùng fake port.
- [ ] Adapter contract/integration tests kiểm tra mapping, concurrency và transaction thật.
- [ ] Có static architecture tests bảo vệ import direction và phát hiện cycle cần xử lý.
- [ ] Không làm adapter “ngắn” bằng cách đẩy SDK/ORM types hoặc chi tiết giao thức vào domain.
- [ ] Khi refactor, không duy trì hai nguồn sự thật cho cùng chính sách nghiệp vụ.

## Kết luận

**Adapter chứa nhiều mã chưa chắc đã sai; adapter sở hữu quá nhiều chính sách và phụ thuộc chéo không kiểm soát mới là vấn đề.** Hãy phân loại từng dòng theo lý do thay đổi: parse/map/transaction/retry là công việc của adapter; bất biến và phép tính thuộc domain; quyền và trình tự thuộc use case; lắp ghép thuộc composition root.

Khi nhìn đồ thị phụ thuộc, cần phân biệt source import, runtime call và data flow. **Dependency Rule** cho phép SQL/HTTP/email adapter phụ thuộc vào port phía trong, nhưng không cho entity/use case import ngược adapter cụ thể. Một adapter có thể dùng helper kỹ thuật khác, song không nên tạo chu trình hoặc giấu business workflow sau những lời gọi giữa controller, repository và email service.

Qua ví dụ xuất bản bài viết, việc chuyển `publish()` vào entity, `PublishArticleInteractor` vào application, bảo đảm `commitPublishedWithOutbox` vào port/SQL adapter và gửi thông báo sang worker giúp chính sách đúng ở mọi kênh, transaction có thể kiểm chứng và thay công nghệ mà không phải viết lại lõi nghiệp vụ. Đó là giá trị thực tế của Clean Architecture: **ranh giới rõ, phụ thuộc đúng chiều, kiểm thử theo hợp đồng và dễ thay đổi khi yêu cầu tiến hóa**.
