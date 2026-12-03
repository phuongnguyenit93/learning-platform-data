# Không trao quá nhiều quyền cho library

Một ứng dụng có thể thực hiện đúng nguyên tắc đặc quyền tối thiểu với tài khoản người dùng nhưng lại trao cho thư viện bên thứ ba khả năng đọc toàn bộ biến môi trường, truy cập tệp cấu hình, gọi mạng đến mọi địa chỉ hoặc gửi dữ liệu khách hàng ra ngoài. Khi thư viện chứa lỗi, bị chiếm quyền phát hành hoặc bị thay thế trong chuỗi cung ứng, những đặc quyền đó có thể bị lạm dụng mà không cần vượt qua thêm một bước xác thực nào.

Bài học **“Không trao quá nhiều quyền cho library”** thuộc chương **Dependency trust** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Trọng tâm là thiết kế ranh giới tin cậy giữa mã ứng dụng và mã phụ thuộc để vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi an toàn** và **giảm bề mặt tấn công** trước khi triển khai. Mục tiêu không chỉ là chọn thư viện “uy tín”, mà là giới hạn hậu quả nếu một thành phần được tin tưởng hôm nay hoạt động sai hoặc không còn đáng tin ngày mai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao việc cài đặt một dependency có thể tạo ra ranh giới tin cậy mới ở thời điểm build, cài đặt và chạy ứng dụng.
2. Phân biệt quyền của **ứng dụng**, **tiến trình**, **workload**, **thư viện** và **plugin**; biết khi nào không thể cô lập một thư viện bằng kiểm tra API thông thường.
3. Xác định tài sản, dữ liệu, credential, tệp, mạng và API mà một thư viện thật sự cần để hoàn thành nhiệm vụ.
4. Thiết kế interface hẹp, capability-based API, bộ trung gian (broker) và cơ chế cô lập phù hợp thay cho trao quyền toàn cục.
5. Giới hạn đặc quyền trong CI/CD, script cài đặt, môi trường runtime, trình duyệt và tác vụ plugin không đáng tin.
6. Xây dựng chính sách lỗi, giám sát, kiểm thử âm tính, phương án thu hồi quyền và quy trình cập nhật dependency có thể đánh giá được.

## 2. Hiểu chính xác “quyền của library”

Trong nhiều ngôn ngữ, thư viện được import và chạy **trong cùng tiến trình** với ứng dụng. Khi đó, thư viện có thể thừa hưởng những gì tiến trình có thể sử dụng: môi trường, quyền hệ điều hành, mạng, bộ nhớ, quyền gọi API và các tham chiếu đối tượng mà ứng dụng truyền vào. Một hàm được khai báo là `renderPdf(data)` không bảo đảm mã bên trong chỉ đọc đối số `data`.

Một số dạng phụ thuộc cần phân biệt:

| Loại phụ thuộc | Thời điểm chạy | Bề mặt quyền đáng chú ý |
| --- | --- | --- |
| Library trong tiến trình backend | Khi request/job thực thi | Bộ nhớ tiến trình, tệp, biến môi trường, mạng, credential của workload |
| Package cài đặt hoặc build tool | Khi cài, sinh mã, build/test | Workspace, token CI, biến môi trường, tệp bí mật, mạng build |
| Plugin hoặc extension do người dùng thêm | Khi nạp plugin hoặc thực hiện callback | Dữ liệu và thao tác của ứng dụng chủ; có thể là mã có đặc quyền nếu không cô lập |
| Browser SDK hoặc thư viện giao diện | Trong origin của trang | DOM, dữ liệu trang, các API trình duyệt được cấp trong origin, request mạng theo chính sách |
| Dependency bắc cầu (transitive) | Theo đường gọi của package khác | Có thể thừa hưởng cùng quyền với package trực tiếp |
| Thư viện native/FFI | Trong không gian tiến trình hoặc tiến trình phụ | Bộ nhớ, syscall và tài nguyên hệ điều hành; lỗi có thể ảnh hưởng nghiêm trọng |
| Mã chạy trong sandbox/worker riêng | Trong ranh giới được thiết kế | Chỉ những capability mà sandbox/broker và hạ tầng thực sự cung cấp |

**Tin cậy** không phải thuộc tính chỉ có hai mức “an toàn” và “không an toàn”. Một thư viện có thể đáng tin về chất lượng xử lý JSON nhưng không có lý do gì cần được truy cập bí mật thanh toán hoặc khóa ký. Đánh giá tin cậy phải gắn với **một khả năng cụ thể** và **mức hậu quả nếu bị lạm dụng**.

## 3. Phân biệt interface hẹp và cô lập quyền thực sự

Đây là điểm dễ sai nhất khi thiết kế. Việc truyền vào một object chỉ chứa ba phương thức cho thư viện giúp **thu hẹp hợp đồng chức năng**, nhưng không tự tạo ra một sandbox bảo mật nếu mã thư viện vẫn có thể dùng API toàn cục hoặc import module hệ điều hành trong cùng tiến trình.

Ví dụ một hàm Node.js minh họa:

```ts
// Giao diện nhỏ giúp giảm những quyền được CHỦ ĐỘNG trao qua API.
type PdfInput = { invoiceId: string; lines: Array<{ name: string; amount: number }> };
const result = thirdPartyPdf.renderPdf(publicInvoiceProjection);
```

Giả sử `thirdPartyPdf` thực thi như mã Node.js thông thường trong cùng tiến trình, nó có thể có khả năng import API đọc tệp hoặc môi trường theo quyền của tiến trình. Dù ứng dụng chỉ truyền `publicInvoiceProjection`, **interface hẹp ở đây chưa chứng minh quyền hệ điều hành bị giới hạn**.

Có ba mức cần phân biệt rõ:

1. **Giảm dữ liệu truyền vào:** ứng dụng cung cấp đúng trường cần thiết thay vì toàn bộ hồ sơ; hữu ích với thư viện được tin ở mức phù hợp.
2. **Tách quyền ứng dụng:** chuyển công việc sang tiến trình/workload có credential, filesystem, network, quyền IAM và quota riêng; giảm khả năng truy cập tài sản không cần thiết.
3. **Cô lập mã không đáng tin:** dùng sandbox hoặc runtime có thực thi capability, bộ trung gian kiểm tra mỗi yêu cầu, cùng biện pháp hardening phù hợp với mô hình đe dọa; cần xác minh tính hiệu quả của ranh giới.

Mức phù hợp phụ thuộc vào việc thư viện do ai kiểm soát, tài sản có giá trị gì, các lỗ hổng có thể bị khai thác ra sao và hậu quả của việc mất quyền điều khiển thư viện. Trong cùng tiến trình, nguyên tắc thực tế là **giới hạn quyền toàn tiến trình**, vì không nên giả định có thể cấp hệ điều hành quyền khác nhau cho từng module thuần túy chỉ qua API nội bộ.

## 4. Threat model: thư viện có thể làm gì khi sai hoặc bị chiếm?

Trước khi thêm dependency, hãy lập bảng **quyền cần dùng**, **quyền đang có** và **quyền có thể bị lạm dụng**. Không chỉ hỏi thư viện làm gì trong happy path; hãy hỏi điều gì xảy ra khi nó bị thay bằng bản độc hại.

| Tài sản hoặc ranh giới | Quyền dễ bị trao quá mức | Hậu quả có thể xảy ra | Nguyên tắc giới hạn |
| --- | --- | --- | --- |
| Biến môi trường/secret | Đọc mọi token, DSN, khóa ký | Rò credential, chiếm dịch vụ khác | Không đưa secret không liên quan vào workload; dùng credential phạm vi hẹp |
| Tệp hệ thống/workspace | Đọc/ghi toàn bộ thư mục | Rò cấu hình, sửa code, ghi đè dữ liệu | Read-only filesystem, mount tối thiểu, thư mục tạm riêng |
| Mạng ra Internet | Kết nối mọi đích | Gửi dữ liệu ra ngoài, SSRF, liên lạc C2 | Egress policy, proxy có kiểm tra đích, không cấp mạng khi không cần |
| Cơ sở dữ liệu | Dùng connection quyền cao | Đọc hoặc sửa hồ sơ ngoài phạm vi | Service credential, query/API được giới hạn, policy tại dữ liệu |
| Cloud metadata/IAM | Kế thừa workload identity rộng | Lấy credential ngắn hạn, thao tác cloud | Role riêng, policy tối thiểu, chặn metadata không cần thiết |
| Audit/log | Xóa hoặc sửa bằng chứng | Che hành vi trái phép | Đẩy audit đến vùng độc lập, quyền ghi bổ sung theo chính sách |
| Trình duyệt | Đọc DOM hoặc gửi request cùng origin | Đọc token/dữ liệu trang, thao tác thay người dùng | Không đặt dữ liệu nhạy cảm không cần thiết; cô lập nội dung/plugin |
| CI/CD | Dùng token phát hành hoặc deploy | Thay artifact, đọc secret, chiếm pipeline | Phân tách bước build, token ngắn hạn, approval và bảo vệ provenance |

Cần xem xét ít nhất bốn nguồn rủi ro: **lỗi vô tình** trong thư viện; **đầu vào độc hại** khai thác parser hoặc decoder; **bản cập nhật bị cài mã độc**; và **sử dụng sai mục đích** do chức năng của thư viện tự thu thập/truyền dữ liệu nhiều hơn dự kiến.

Ví dụ thư viện chuyển đổi ảnh nhận một tệp do người dùng tải lên. Nếu parser bị khai thác, kẻ tấn công có thể chuyển từ điều khiển đầu vào sang thực thi mã trong tiến trình xử lý ảnh. Nếu tiến trình đó chứa khóa ký JWT, quyền DB và kết nối mạng toàn cục, tác động sẽ lớn hơn nhiều so với việc chỉ làm hỏng một ảnh.

## 5. Ranh giới tin cậy trong kiến trúc

Một luồng thiết kế hạn chế quyền nên tách ứng dụng cốt lõi, bộ trung gian kiểm soát và tiến trình xử lý thư viện:

```mermaid
flowchart LR
    U[Người dùng] --> API[API có xác thực và phân quyền]
    API --> P[Chuẩn hóa, giảm dữ liệu và kiểm tra yêu cầu]
    P --> Q[Hàng đợi / IPC đã kiểm soát]
    Q --> W[Worker quyền tối thiểu]
    W --> L[Library chuyển đổi tài liệu]
    W --> B[Broker cho thao tác được phép]
    B --> O[(Kho object có phạm vi)]
    W --> R[Đầu ra giới hạn kích thước và định dạng]
    R --> API
    API --> A[(Audit bảo mật riêng)]
    B --> A
```

Trong ví dụ này, worker **không cần** khóa thanh toán, quyền đọc database giao dịch hoặc mạng ra Internet nếu nhiệm vụ chỉ là chuyển một tài liệu đã được chuẩn hóa. Broker là thành phần đáng tin cậy kiểm tra định danh công việc, quyền, kích thước, đường dẫn và đích lưu; không cho worker tự chọn bất kỳ URL hoặc bucket nào.

Sơ đồ là mô hình tham khảo, chưa tự bảo đảm cô lập. Tính hiệu quả còn phụ thuộc sandbox, hệ điều hành, container runtime, IAM, cấu hình mạng, quyền socket, mount và cơ chế IPC. Một “worker riêng” chạy trên cùng máy với quyền root và chia sẻ toàn bộ secret sẽ không đạt mục tiêu.

### 5.1. Vẽ đường dữ liệu và khả năng

Đối với từng mũi tên:

- Ai đã xác thực nguồn gửi? Thông điệp có thể bị giả mạo hoặc phát lại không?
- Dữ liệu nào thật sự cần qua ranh giới? Có thể truyền tham chiếu ngắn hạn thay vì toàn bộ hồ sơ?
- Có được gửi path/URL tùy ý hay chỉ một tài nguyên đã định danh và kiểm tra quyền?
- Thao tác nào được phép: đọc, ghi, xóa, gửi mạng, gọi KMS, thực thi tiến trình?
- Thời hạn, số lần gọi, kích thước payload, quota CPU/RAM và khả năng hủy là gì?
- Bằng chứng nào cho thấy request bị từ chối theo mặc định khi thiếu thông tin?

## 6. Nguyên tắc thiết kế capability-based API

**Capability** là một quyền thao tác cụ thể được trao cho một chủ thể, thường thông qua tham chiếu hoặc token có phạm vi xác định. Thay vì cho thư viện nhận toàn bộ `appContext` chứa client DB, logger, cloud SDK và secret, chỉ cấp các thao tác mà nhiệm vụ yêu cầu.

### 6.1. Ví dụ giao diện nhiều quyền

```ts
// Minh họa thiết kế dễ cấp quá quyền.
async function generatePreview(documentId: string, appContext: AppContext) {
  return importedPreviewLibrary.render(documentId, appContext);
}

// AppContext có thể chứa dbAdmin, paymentKeys, fileSystem, emailClient...
```

Đường gọi này làm thư viện phụ thuộc vào một object bao trùm, khó chứng minh quyền tối thiểu và khó thu hồi quyền trong tương lai. Nếu `AppContext` là đối tượng có quyền thực, một lỗi trong library có thể gọi các phương thức không liên quan đến tạo bản xem trước.

### 6.2. Giao diện theo nhiệm vụ

```ts
type PreviewRequest = {
  jobId: string;
  sourceRef: string; // Tham chiếu đã được backend cấp quyền.
  maxPages: number;
};

type PreviewResult = {
  thumbnailRefs: string[];
  pageCount: number;
};

interface PreviewBroker {
  readApprovedSource(sourceRef: string, maxBytes: number): Promise<Uint8Array>;
  saveThumbnail(jobId: string, bytes: Uint8Array): Promise<string>;
}

async function runPreview(
  request: PreviewRequest,
  broker: PreviewBroker
): Promise<PreviewResult> {
  // Library chỉ nhận dữ liệu cần xử lý và API có ý nghĩa nghiệp vụ.
  // Broker xác minh job, tenant, kích thước, số lần gọi và nơi lưu.
  return renderWithLibrary(request, broker);
}
```

Thiết kế này hữu ích vì phạm vi có thể audit và test. Tuy nhiên, **một interface TypeScript không ngăn thư viện Node.js import `fs` hoặc gọi mạng** nếu tiến trình vẫn có quyền đó. Khi thư viện có rủi ro cao hoặc nhận dữ liệu không đáng tin, cần chạy trong tiến trình cô lập với chính sách quyền hạ tầng tương ứng. Không nhầm *quy ước lập trình* với *ranh giới bảo mật đã được hệ điều hành thực thi*.

### 6.3. Broker cần xác minh thay vì làm proxy mù

Broker phải tự kiểm tra quyết định, không tin lời khai của worker:

1. Xác minh caller/workload và job được cấp từ nguồn đáng tin.
2. Ràng buộc job với tenant, chủ thể khởi tạo, mục đích, tài nguyên và thời hạn.
3. Chỉ cho các operation được liệt kê; từ chối thao tác khác.
4. Kiểm tra giới hạn dữ liệu, kích thước, số lần gọi, đích lưu, TTL và chính sách logging.
5. Ghi audit cho hành động nhạy cảm, không ghi bí mật hoặc toàn bộ nội dung tệp vào log.
6. Thu hồi hoặc cho hết hạn capability sau khi job kết thúc, bị hủy hoặc vi phạm chính sách.

Nếu broker nhận `url` tùy ý và fetch với quyền mạng nội bộ mạnh, nó có thể trở thành **confused deputy**: thư viện yếu quyền khiến một thành phần mạnh quyền thực hiện hành động sai. Vì vậy, broker chỉ chấp nhận tham chiếu tài nguyên hợp lệ và thực thi giới hạn điểm đích tại chính nơi gọi.

## 7. Chọn mức cô lập phù hợp với rủi ro

| Mức | Cơ chế | Khi hữu ích | Giới hạn |
| --- | --- | --- | --- |
| Cấu trúc code và interface hẹp | Dependency injection, data projection, API ít phương thức | Thư viện nội bộ/đáng tin; giảm lỗi sử dụng và dữ liệu truyền vào | Không thực thi quyền OS khác nhau giữa các module cùng tiến trình |
| Tiến trình phụ quyền hạn chế | OS user riêng, filesystem hẹp, resource limits, IPC | Parser, converter, công việc xử lý đầu vào bất kỳ | Phải cấu hình đúng syscall, mạng, mount, secret và quyền tiến trình |
| Container/workload riêng | Service identity riêng, network policy, mount read-only, quota | Worker không cần quyền ứng dụng cốt lõi | Container không tự là ranh giới đủ mạnh; phụ thuộc runtime và cấu hình |
| Sandbox thực thi mã | Runtime theo capability, WASM sandbox với host API giới hạn, policy sandbox | Plugin/mã bên ngoài cần chạy theo hợp đồng | Phải xác minh API host, tài nguyên, khả năng thoát sandbox và cập nhật bản vá |
| Service độc lập | API xác thực, role riêng, mạng hạn chế, chỉ nhận tác vụ đã kiểm tra | Nhu cầu cách ly dữ liệu và vận hành cao | Tăng độ trễ, chi phí, độ phức tạp và bề mặt giao tiếp |
| Hạ tầng cô lập mạnh hơn | VM/microVM hoặc môi trường chuyên biệt | Đầu vào hoặc mã có mức tin cậy thấp, hậu quả lớn | Chi phí tài nguyên và vận hành cao; vẫn cần giới hạn dữ liệu và quyền |

**Không có sandbox mặc định nào phù hợp cho mọi trường hợp.** Một trình xử lý markdown với dữ liệu không nhạy cảm có thể dùng mô hình nhẹ; một parser nhận tài liệu mật của nhiều khách hàng cần đánh giá cô lập mạnh hơn. Trong mọi trường hợp, phải xác định hậu quả khi sandbox bị vượt và kiểm soát bảo vệ tài sản ở lớp ngoài.

## 8. Không trao quyền mạng rộng cho library

Mạng là một đường thoát dữ liệu quan trọng. Một dependency xử lý PDF có thể cần tải font từ một nguồn xác định; điều đó **không có nghĩa** nó cần egress đến mọi IP, truy cập metadata endpoint hoặc liên hệ cơ sở dữ liệu nội bộ.

Thiết kế nên:

- Mặc định chặn egress đối với worker không cần mạng; chỉ mở dịch vụ và giao thức cần thiết.
- Nếu cần tải nội dung, đặt download broker kiểm tra danh sách đích, chuyển hướng HTTP, DNS, địa chỉ sau phân giải, mạng nội bộ và kích thước tải.
- Chỉ định đích cụ thể ở backend; không để thư viện chọn URL dựa trên đầu vào không tin cậy.
- Giới hạn DNS, proxy, timeout, số lần retry và lượng byte được trao đổi để giảm lạm dụng/tấn công từ chối dịch vụ.
- Giám sát kết nối ra ngoài không mong đợi và thay đổi các policy mạng.

Quy tắc mạng phải được **thực thi trên workload**. Chẳng hạn, một chính sách egress trên nền tảng điều phối chỉ hiệu quả nếu hạ tầng mạng thực sự áp dụng nó và những đường đi phụ (proxy, DNS, host network) đã được kiểm tra. Giới hạn domain đơn giản không đủ chống mọi biến thể SSRF khi dịch vụ có thể theo redirect hoặc truy cập IP nội bộ.

### Ví dụ: thư viện tạo thumbnail

Nếu input là ảnh đã tải lên, ứng dụng nên lưu ảnh vào vùng tạm đã kiểm tra rồi cung cấp dữ liệu hoặc tham chiếu có phạm vi cho worker xử lý. Worker không cần được quyền tự fetch URL do client cung cấp. Nếu sản phẩm thực sự hỗ trợ fetch URL, cần một dịch vụ fetch riêng có chống SSRF và policy đích; phần tạo ảnh chỉ nhận kết quả tải đã được kiểm soát.

## 9. Tách secret, credential và quyền cloud khỏi thư viện

Nhiều ứng dụng giữ toàn bộ cấu hình trong biến môi trường: thông tin kết nối DB, khóa thanh toán, thông tin đăng nhập hệ thống quan sát, token gửi email và credential cloud. Nếu một dependency thực thi trong tiến trình đó, nó có thể có cơ hội đọc những bí mật không liên quan đến nhiệm vụ. Việc truyền vào một biến `apiToken` duy nhất qua đối số không ngăn thư viện cùng tiến trình tìm cách đọc các biến khác khi quyền runtime cho phép.

### 9.1. Thiết kế theo workload identity

Thay vì cấp cho một tiến trình quyền cloud tổng quát, mỗi workload chỉ có vai trò cần thiết:

| Workload | Nhiệm vụ | Quyền thích hợp | Quyền cần loại bỏ |
| --- | --- | --- | --- |
| API giao dịch | Xác thực, định tuyến và tạo yêu cầu | Gọi các dịch vụ được phép; tạo job có kiểm tra quyền | Không trực tiếp cấp quyền truy cập toàn bộ kho tài liệu |
| Worker chuyển đổi | Xử lý tệp đầu vào thành tệp kết quả | Đọc nguồn đã được cấp, ghi đầu ra tại vùng hẹp | Không đọc secrets thanh toán, không gọi mạng tùy ý |
| Service gửi thông báo | Gửi thông báo đã được xét duyệt | Gửi qua provider trong phạm vi định nghĩa | Không đọc database khách hàng bằng quyền admin |
| Service phân tích | Tính toán số liệu tổng hợp | Đọc dữ liệu đã lọc theo mục đích | Không đọc kho định danh trực tiếp |
| Công cụ triển khai | Phát hành artifact được phê duyệt | Quyền deploy ngắn hạn, đúng môi trường | Không nắm credential sản xuất thường trực |

Đặc quyền tối thiểu gồm ba chiều: **đối tượng** (tài nguyên cụ thể), **hành động** (đọc/ghi/xóa/đăng ký) và **thời gian** (chỉ khi tác vụ cần). Credential ngắn hạn, scope hẹp và khả năng thu hồi giảm hậu quả khi bị lộ nhưng không loại trừ mọi nguy cơ; mã độc vẫn có thể sử dụng credential khi chúng còn hiệu lực.

### 9.2. Mẫu “đưa dữ liệu đến thư viện”

Nếu thư viện chỉ cần tạo báo cáo về ba đơn hàng, ứng dụng nên kiểm tra quyền và trích xuất đúng ba bản ghi trước khi gọi. Nó không cần nhận DB connection có thể truy vấn toàn bộ bảng `orders`.

```text
1. API xác thực người dùng và kiểm tra quyền trên tập đơn hàng.
2. API lấy đúng trường được phép, giới hạn số bản ghi và kích thước.
3. Dữ liệu được chuyển cho worker quyền hẹp qua kênh đã kiểm soát.
4. Worker chuyển đổi dữ liệu, không tự kết nối database.
5. Output được kiểm tra, lưu trong vùng đúng tenant và có TTL.
```

Hạn chế dữ liệu đầu vào vừa giảm khả năng lộ thông tin, vừa giảm tác động nếu thư viện ghi nhầm dữ liệu vào log hoặc gửi thông tin chẩn đoán ngoài ý muốn.

## 10. Giới hạn filesystem, hệ điều hành và tài nguyên

Một bộ parser, trình render hoặc thư viện native có thể cần đọc tệp tạm nhưng không cần đọc `~/.ssh`, cấu hình cloud hoặc thư mục code triển khai. Các quyền cần kiểm soát gồm:

- **Filesystem:** chỉ mount thư mục đầu vào/đầu ra; ưu tiên root filesystem chỉ đọc, vùng tạm độc lập và quyền file hạn chế. Không mount socket Docker hoặc các thư mục host nhạy cảm nếu nhiệm vụ không cần.
- **Quyền người dùng:** chạy bằng tài khoản không có quyền quản trị; không thêm Linux capability hoặc quyền tương đương nếu không có yêu cầu đã chứng minh.
- **Process/syscall:** hạn chế quyền thực thi tiến trình, truy cập thiết bị, namespace và syscall khi môi trường hỗ trợ; không cho thư viện chạy lệnh hệ điều hành tùy ý nếu chỉ cần xử lý dữ liệu.
- **Resource:** giới hạn CPU, RAM, thời gian xử lý, số process, số file, dung lượng output và concurrency để giảm tác động của vòng lặp vô hạn, zip bomb hoặc file phức tạp.
- **Đầu ra:** kiểm tra tên file, đường dẫn, kiểu, dung lượng và số lượng tệp; tránh path traversal, ghi đè tệp và xuất dữ liệu ra ngoài vùng cho phép.

Ví dụ, cho thư viện nhận đường dẫn `../../secrets/config.json` rồi tin rằng nó chỉ đọc trong thư mục tạm là sai nếu không chuẩn hóa đường dẫn và kiểm tra giới hạn tại thành phần có thẩm quyền. Ngay cả sau khi chuẩn hóa, symbolic link và thay đổi trạng thái filesystem có thể khiến đường dẫn trỏ ra ngoài vùng dự định. Khi cần bảo đảm mạnh, ưu tiên descriptor đã mở an toàn, storage API có phạm vi và giới hạn ở cấp OS/container thay vì kiểm tra chuỗi đơn thuần.

### 10.1. Hạn chế quyền toàn tiến trình là cách dễ kiểm chứng hơn

Với thư viện chạy chung process, nếu toàn process không có quyền đọc thư mục bí mật và không có credential cloud, thư viện cũng không thể sử dụng các quyền không tồn tại đó qua API thông thường. Nhưng các quyền còn lại của process vẫn có thể bị thư viện sử dụng; vì vậy, tách công việc rủi ro sang tiến trình khác thường cho khả năng kiểm soát rõ hơn so với chạy mọi chức năng trong một ứng dụng nguyên khối quyền rộng.

### 10.2. Hạn chế tác động của đầu vào độc hại

Library xử lý XML, JSON, archive, ảnh, video, font hoặc tài liệu thường nhận dữ liệu từ bên ngoài. Không mặc định rằng một định dạng được parser chấp nhận sẽ an toàn để xử lý. Nên đặt giới hạn kích thước, độ sâu lồng nhau, mức mở rộng khi giải nén, thời gian xử lý và số lần truy cập tài nguyên ngoài. Các chức năng xử lý entity hoặc liên kết ngoài cần được tắt hoặc kiểm soát nếu không phục vụ nghiệp vụ, đặc biệt khi có khả năng đọc tệp hoặc gọi mạng ngoài ý muốn.

## 11. Giảm dữ liệu cá nhân và quyền quan sát của SDK

Thư viện analytics, logging, crash reporting và hỗ trợ khách hàng thường được cấp dữ liệu rộng vì tiện tích hợp: cả request, response, user profile và các trường không kiểm soát. Điều này có thể biến hệ thống quan sát thành nơi chứa thông tin nhạy cảm, hoặc tạo luồng dữ liệu sang bên thứ ba không tương xứng với mục đích.

**Nguyên tắc:** trước khi giao dữ liệu cho SDK, xác định mục đích, trường cần thiết, chủ thể có liên quan và quyền truy cập của bên nhận. Ví dụ, để thống kê số lần xem sản phẩm, SDK có thể chỉ cần `event_type`, nhãn sản phẩm và thời điểm; nó không cần họ tên, email, token, số thẻ hoặc toàn bộ payload của request.

| Nhiệm vụ của SDK | Dữ liệu tối thiểu có thể đủ | Dữ liệu tránh trao nếu không có lý do được phê duyệt |
| --- | --- | --- |
| Đo hiệu năng | Loại thao tác, thời lượng, mã trạng thái, phiên bản | Authorization header, body giao dịch |
| Thống kê sử dụng | Loại sự kiện và thuộc tính sản phẩm đã lọc | Thông tin định danh, nội dung trao đổi riêng |
| Crash reporting | Stack trace đã lọc, phiên bản, mã lỗi | Secret, đường dẫn chứa dữ liệu cá nhân, bản chụp bộ nhớ tùy ý |
| Render biểu đồ | Tập số liệu đã tổng hợp | Quyền truy cập trực tiếp kho dữ liệu gốc |
| Gửi thông báo | Địa chỉ người nhận hợp lệ và nội dung được duyệt | Toàn bộ hồ sơ khách hàng hoặc credential nguồn |

Nếu SDK chạy trong cùng browser origin, nó có thể tiếp xúc với dữ liệu trang theo quyền trình duyệt. Cơ chế `track("event", data)` nhận dữ liệu tối thiểu là biện pháp giảm lộ theo hợp đồng; nếu cần **cô lập một script không đáng tin**, phải xem xét ranh giới thực thi như iframe sandbox có origin tách biệt và giao tiếp `postMessage` được kiểm tra. Không coi `Content-Security-Policy` tự nó là sandbox phân quyền độc lập giữa các script chạy cùng origin.

## 12. Quyền của dependency trong giai đoạn cài đặt và build

Một rủi ro dễ bị bỏ sót là package có thể thực thi script khi cài đặt hoặc sinh mã, trước cả khi ứng dụng chạy. Trong hệ sinh thái package, các lifecycle script, plugin build, code generator và workflow kiểm thử có thể đọc workspace hoặc biến môi trường của tiến trình build. Một thư viện nhỏ khi chạy production với quyền thấp vẫn có thể đã được cài trong pipeline chứa token phát hành hoặc deploy.

### 12.1. Tách vùng build khỏi vùng phát hành

Mô hình phù hợp:

```mermaid
flowchart TD
    SRC[Source và lockfile được review] --> CI[Build với credential tối thiểu]
    CI --> DEP[Dependency install có kiểm soát]
    DEP --> TEST[Test và kiểm tra artifact]
    TEST --> ART[Artifact registry có kiểm soát]
    ART --> APP[Triển khai ứng dụng]
    AUTH[Quy trình phê duyệt phát hành] --> APP
    SEC[Secret deploy ngắn hạn] --> APP
```

Không để bước cài dependency có khả năng tự động dùng credential sản xuất nếu nó không cần. Có thể tách bước build không có secret và mạng giới hạn khỏi bước ký/phát hành cần credential chuyên dụng. Quy trình cần xác minh artifact nào được tạo ra và artifact nào được triển khai, tránh việc build lại bằng dependency thay đổi sau khi đã được kiểm chứng.

### 12.2. Những điều cần review khi đưa package mới vào

- Package yêu cầu script cài đặt hoặc quyền mạng nào? Có thể tránh hoặc hạn chế không?
- Build có chạy mã plugin do bên ngoài kiểm soát không?
- Những file cấu hình, biến môi trường và token nào có mặt tại thời điểm đó?
- Dependency bắc cầu nào được kéo vào, có mã native hay bước tải binary từ đích bên ngoài không?
- Có lockfile, checksum/integrity, nguồn package và cơ chế build tái lập ở mức phù hợp không?
- Khi build thất bại hoặc package không tải được, pipeline có tự tìm bản thay thế không được duyệt không?

Một số hệ sinh thái hỗ trợ tắt lifecycle scripts trong những trường hợp phù hợp, nhưng không nên áp dụng máy móc nếu package hợp lệ cần bước build riêng. Hãy xác định và kiểm soát ngoại lệ; chạy bước bắt buộc trong môi trường ít quyền với nguồn artifact đã được xét duyệt.

## 13. Supply-chain hygiene hỗ trợ, nhưng không thay thế giới hạn quyền

Các biện pháp như đánh giá nhà phát hành, lock version, xác minh integrity, theo dõi bản vá, SBOM và provenance giúp giảm nguy cơ dùng dependency bị thay thế hoặc có lỗ hổng đã biết. Tuy nhiên, một package có chữ ký hợp lệ vẫn có thể chứa lỗi hoặc mã có chức năng thu thập dữ liệu rộng; chữ ký giúp xác minh nguồn gốc/tính toàn vẹn theo cơ chế triển khai, **không tự chứng minh hành vi an toàn**.

### 13.1. Quy trình lựa chọn dependency

1. Xác định chức năng thực sự cần. Có thể giảm khối lượng mã bên ngoài bằng thư viện nhỏ hơn hoặc khả năng có sẵn của nền tảng không?
2. Xem xét lịch sử bảo trì, chính sách phát hành, phản ứng với lỗ hổng và quyền được yêu cầu trong runtime và build.
3. Ghi lại dependency trực tiếp và bắc cầu ở phạm vi phù hợp, cùng license, nguồn, phiên bản và cách kiểm chứng artifact.
4. Phân loại theo mức hậu quả khi bị xâm nhập, không chỉ theo số CVE hiện có.
5. Thiết kế quyền hẹp cho workload chứa dependency trước khi tích hợp.
6. Xác định khả năng cập nhật, tắt hoặc thay thế dependency khi cần xử lý sự cố.

### 13.2. Cập nhật không nên âm thầm mở quyền

Một bản cập nhật từ thư viện parse CSV sang thư viện hỗ trợ tải URL có thể đưa thêm network access và đường xử lý mới. Diff review nên xét:

- Lifecycle scripts, binary native và dependency bắc cầu mới.
- Endpoint mạng mới, chức năng gửi telemetry hoặc thay đổi quyền tệp.
- Các API được thêm có thể thực thi lệnh hoặc diễn giải template.
- Thay đổi ngữ nghĩa đọc/ghi dữ liệu, xử lý lỗi, retry và logging.
- Mối quan hệ với policy đã cấu hình ở runtime.

Việc pin version và áp dụng bản vá cần cân bằng. Pin giúp tính tái lập và review, nhưng pin mãi một phiên bản dễ kéo dài lỗ hổng; cần quy trình cập nhật có kiểm soát, kiểm thử lại quyền và kế hoạch xử lý khẩn cấp.

## 14. Library, plugin và extension có mô hình tin cậy khác nhau

Một thư viện được đóng gói trong artifact của đội phát triển có vòng đời khác plugin mà người dùng có thể tải lên lúc runtime. **Không nên cho mã plugin không đáng tin chạy trong process chứa khóa ký hoặc kết nối DB quyền cao** nếu sản phẩm không có sandbox thực thi tương xứng.

### 14.1. Ví dụ plugin tính phí vận chuyển

Một plugin chỉ cần nhận trọng lượng, vùng giao hàng và danh mục dịch vụ, rồi trả về bảng giá. Thay vì truyền vào toàn bộ đơn hàng (gồm tên, địa chỉ chi tiết, số điện thoại và thông tin thanh toán), ứng dụng cung cấp dữ liệu đã giảm và một API tra cứu chính sách vận chuyển có quota.

Nếu plugin cần gọi nhà vận chuyển, broker chỉ cho phép endpoint đã duyệt hoặc thực hiện gọi thay plugin sau khi kiểm tra tham số. Kết quả được validate kiểu, giới hạn dung lượng, gắn với đúng request và không được tự động thực hiện thao tác tài chính khác. Plugin không có quyền thay đổi chính sách chia sẻ dữ liệu hoặc tự cấp credential cloud.

### 14.2. Browser và nội dung nhúng

Một thư viện JavaScript được nạp trực tiếp vào trang cùng origin với ứng dụng có thể tương tác với DOM và nhiều API cùng origin theo chính sách browser. Ngay cả khi script chỉ để hiển thị widget, đặt nó trên trang có dữ liệu tài chính hoặc token truy cập làm tăng bề mặt phơi lộ.

Cách giảm rủi ro tùy bối cảnh:

- Tránh nạp script từ nguồn không cần thiết trên trang nhạy cảm.
- Đưa nội dung không đáng tin vào iframe có sandbox phù hợp và origin tách biệt khi có thể.
- Kiểm tra `postMessage` theo origin, cấu trúc payload, loại thao tác và nonce/correlation ID khi cần.
- Áp dụng CSP và các header bảo vệ hỗ trợ giảm đường tấn công; hiểu rằng chúng không tạo đặc quyền độc lập cho từng script trong cùng origin.
- Không để plugin nhận dữ liệu nhạy cảm rồi tin hoàn toàn vào lời hứa “chỉ dùng cho hiển thị”.

### 14.3. WASM và sandbox

WASM có thể giúp thực thi logic bị giới hạn trong một host phù hợp, nhưng sandbox có khả năng nào hoàn toàn phụ thuộc vào runtime và các host function được đưa vào. Nếu host cấp một hàm `readAnyFile(path)` hoặc `httpFetch(url)` không có kiểm tra, mã trong sandbox vẫn có thể lạm dụng chúng. Tính an toàn nằm ở chính sách capability được thực thi, cơ chế giới hạn tài nguyên và cách cập nhật runtime.

## 15. Hành vi mặc định và xử lý lỗi khi dependency gặp sự cố

Thiết kế có nhiều lớp quyền cần định nghĩa cách ứng dụng phản ứng khi library timeout, crash, trả kết quả sai định dạng hoặc không còn được phép gọi một API.

| Tình huống | Hành vi cần tránh | Cách xử lý theo hướng bảo vệ hệ thống |
| --- | --- | --- |
| Library xác minh dữ liệu gặp lỗi | Bỏ bước xác minh để xử lý tiếp | Từ chối thao tác cần xác minh; ghi lý do và cho phép thử lại phù hợp |
| Broker không xác minh được tenant | Mặc định `tenant=ALL` | Từ chối hoặc hoãn thao tác nhạy cảm |
| Worker không truy cập được object được cấp | Cấp quyền toàn bucket để chữa lỗi | Xác minh tham chiếu và cấp lại quyền hẹp nếu đủ điều kiện |
| Phân tích dữ liệu từ thư viện timeout | Retry vô hạn, tạo nhiều job | Timeout, quota, idempotency và trạng thái có thể kiểm tra |
| Thư viện cần endpoint mới sau cập nhật | Mở egress toàn mạng | Review đích và nhu cầu, thay đổi policy có kiểm chứng |
| Kết quả từ plugin thiếu trường bắt buộc | Gán giá trị mặc định dễ dãi cho giá tiền/quyền | Validate schema, từ chối hoặc chọn nhánh xử lý đã được phê duyệt |
| Thư viện bị xác định có rủi ro nghiêm trọng | Giữ vận hành vì khó gỡ | Cô lập, tắt chức năng ảnh hưởng, cập nhật/thay thế và điều tra theo mức rủi ro |

**Fail secure** không có nghĩa phải làm sập toàn bộ ứng dụng. Chẳng hạn, dịch vụ có thể tiếp tục cho đọc thông tin công khai khi worker xử lý tài liệu bị tắt, trong khi các chức năng xuất tài liệu mật tạm ngừng. Mức giảm chức năng cần được xác định trước, có thông báo cho người dùng và bảo toàn các bất biến quyền.

### 15.1. Thu hồi quyền có hiệu lực thật

Vô hiệu hóa một flag gọi library chưa chắc ngăn được tác vụ nền đang chạy hoặc credential đã cấp trước đó. Khi phát hiện thư viện có hành vi bất thường, cần cân nhắc:

1. Chặn nhận job mới và kiểm soát trạng thái những job đang xử lý.
2. Thu hồi credential, token, quyền bucket hoặc IAM liên quan khi phù hợp.
3. Chặn egress không cần thiết và cô lập workload bị ảnh hưởng.
4. Bảo toàn audit, telemetry và bằng chứng liên quan.
5. Kiểm tra dữ liệu đã được gửi, file đã tạo và các hoạt động bị lạm dụng trước đó.
6. Triển khai phiên bản đã kiểm chứng hoặc thiết kế thay thế rồi kiểm tra lại ranh giới.

Tắt tính năng là một bước ứng cứu, không đủ để chứng minh dữ liệu đã an toàn nếu mã có quyền đã thực thi trước đó.

## 16. Ví dụ xuyên suốt: thêm library tạo bản xem trước hợp đồng

### 16.1. Bối cảnh

Một nền tảng quản lý hợp đồng cho nhiều tổ chức sử dụng thư viện bên thứ ba để chuyển PDF thành ảnh xem trước. Tài liệu chứa tên, địa chỉ, điều khoản thương mại và có thể có thông tin cá nhân. Ứng dụng chính chạy với quyền truy cập database, object storage, hệ thống xác thực và dịch vụ gửi thông báo.

Đội phát triển dự định import trực tiếp `pdfPreviewLib` vào backend, sau đó truyền cho nó URL tệp do trình duyệt gửi lên. Cách làm này thuận tiện nhưng tạo các rủi ro:

- Một URL tùy ý có thể khiến thư viện truy cập mạng nội bộ hoặc endpoint chứa credential.
- Parser nhận tài liệu do người dùng cung cấp có thể gặp lỗ hổng thực thi mã.
- Nếu thư viện có quyền của backend, mã bị khai thác có thể đọc biến môi trường, secret hoặc database.
- Tệp preview có thể được ghi vào vùng lưu không ràng buộc tenant.
- Thư viện có thể xuất log chứa nội dung tài liệu hoặc đường dẫn ký tạm.
- Nếu tạo ảnh quá tốn bộ nhớ, một file độc hại có thể ảnh hưởng toàn bộ API.

### 16.2. Phương án thiết kế

Tách dịch vụ xử lý tài liệu thành worker chuyên dụng. API kiểm tra quyền trên tài liệu trước khi yêu cầu xử lý, tạo job có thời hạn và sử dụng tham chiếu đã được cấp. Worker chỉ có quyền đọc đối tượng nguồn của job, ghi tệp preview vào vùng đích hẹp, không có kết nối database nghiệp vụ, không giữ khóa ký/khóa thanh toán và không có egress Internet khi không cần.

Một hợp đồng job minh họa:

```json
{
  "job_id": "preview_job_204",
  "tenant_ref": "tenant_17",
  "source_ref": "approved_document_ref_981",
  "operation": "preview.render",
  "max_pages": 12,
  "max_output_bytes": 15000000,
  "expires_at": "2026-12-03T10:30:00Z",
  "schema_version": 1
}
```

Đây là dữ liệu giả định; các giới hạn chỉ có tính minh họa. Worker không tin `tenant_ref` hay `source_ref` do client tự gửi. Broker xác thực nguồn job, kiểm tra tham chiếu với quyền đã được cấp và bảo đảm vùng xuất phù hợp. Tham chiếu cần hết hạn và được bảo vệ khỏi replay hoặc dùng cho nhiệm vụ khác.

Một mô hình chính sách broker bằng giả mã:

```text
read_approved_document(job, source_ref):
    require(authenticated_worker_identity(job.worker))
    require(job.status == ACTIVE and now() < job.expires_at)
    require(job.operation == "preview.render")
    require(source_ref == job.authorized_source_ref)
    require(job.read_count < job.read_quota)

    source = load_object_by_server_authorized_reference(source_ref)
    require(source.tenant == job.authorized_tenant)
    require(source.size <= job.max_input_bytes)

    audit("preview.source_read", job.id, source.id, decision="allow")
    return bounded_stream(source)

save_preview(job, output):
    require(job.status == ACTIVE and output.size <= job.max_output_bytes)
    require(output.type in APPROVED_OUTPUT_TYPES)
    dest = compute_server_side_destination(job.authorized_tenant, job.id)
    return write_scoped_object(dest, output, short_retention_policy)
```

Giả mã mô tả điểm kiểm soát chứ không phải cách triển khai cụ thể. Trong thực tế, cần thiết kế transaction, cập nhật bộ đếm đồng thời, kiểm soát trạng thái job, xác thực định dạng đầu ra và bảo vệ khỏi link tải bị chia sẻ. Một broker kiểm tra quyền ở mọi lời gọi nhưng lại chạy với credential có thể bị lộ cho worker sẽ không đạt mục đích.

### 16.3. Giới hạn thực thi

Đội vận hành áp dụng những rào chắn phù hợp:

| Thành phần | Ràng buộc | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| API chính | Chỉ tạo job cho tài liệu thuộc phạm vi quyền | Test truy cập chéo tenant và log quyết định |
| Queue | Chỉ API/broker được publish job, worker được consume đúng queue | Chính sách principal và kiểm thử message giả |
| Preview worker | Danh tính riêng, quyền tối thiểu, không có secret không liên quan | IAM, environment, mounts và egress thực tế |
| Filesystem | Vùng tạm, quota, timeout, output path giới hạn | Test path traversal, zip bomb/file phức tạp |
| Broker | Read/write theo job, tenant, loại dữ liệu, thời hạn | Test yêu cầu ngoài scope và audit deny |
| Storage | Preview được ràng buộc người nhận, có thời gian lưu | Test URL bị phát lại, truy cập chéo tenant |
| Observability | Ghi metadata cần thiết, không ghi nội dung hợp đồng | Kiểm tra log, trace và sự kiện lỗi |

### 16.4. Diễn tập khi thư viện bị chiếm

Giả sử trong môi trường thử nghiệm, một phiên bản giả lập của thư viện cố:

1. Đọc tệp chứa secret của backend.
2. Gửi nội dung tài liệu đến một domain ngoài.
3. Đọc tài liệu của tenant khác bằng source reference tự đoán.
4. Ghi đè tệp không thuộc thư mục preview.
5. Chiếm CPU/bộ nhớ bằng request xử lý rất lớn.

Kết quả mong đợi là quyền hệ điều hành hoặc IAM chặn truy cập tệp/secret, policy mạng chặn đích ngoài, broker từ chối source khác, storage giới hạn đường ghi và runtime kết thúc job vượt tài nguyên. Cần kiểm chứng từng ràng buộc bằng hành vi quan sát được, không chỉ bằng việc xem cấu hình trên giấy. Ngay cả khi một lớp thất bại, các lớp còn lại phải giảm được hậu quả.

## 17. Quan sát và kiểm toán quyền mà thư viện sử dụng

Để điều tra hành vi bất thường, đội vận hành cần biết dependency nào nằm trong workload nào, version nào chạy, quyền của workload và những thao tác nhạy cảm đã được thực hiện. Không nhất thiết ghi log mỗi syscall, nhưng phải quan sát được các ranh giới quan trọng.

Một audit event về lời gọi broker có thể chứa:

```json
{
  "event_type": "capability.access_decision",
  "occurred_at": "2026-12-03T08:30:14Z",
  "workload": "preview-worker",
  "job_id": "preview_job_204",
  "tenant_ref": "tenant_17",
  "operation": "object.read",
  "resource_class": "contract_document",
  "policy_version": "preview-policy-3",
  "decision": "deny",
  "reason_code": "RESOURCE_OUT_OF_SCOPE",
  "correlation_id": "trace_72c9"
}
```

Sự kiện minh họa không cần chứa nội dung hợp đồng hoặc credential. Danh tính workload và thuộc tính quyền phải được lấy từ nguồn đã xác thực, không tin header hoặc trường do worker tự khai. Nếu workload bị chiếm, log do chính nó ghi có thể bị giả mạo hoặc vô hiệu hóa; audit ở broker và tầng hạ tầng độc lập giúp bảo toàn bằng chứng hơn.

### 17.1. Chỉ số vận hành tham khảo

| Chỉ số | Điều muốn biết | Giới hạn khi diễn giải |
| --- | --- | --- |
| Tỷ lệ dependency có owner và inventory phiên bản | Có biết thành phần nào đang được vận hành không? | Danh sách đầy đủ chưa chứng minh quyền tối thiểu |
| Số workload có credential quản trị toàn cục | Có quyền quá rộng khó cô lập không? | Cần xem cả quyền kế thừa và tài nguyên thực tế |
| Số endpoint egress không được duyệt | Có đường gửi dữ liệu ngoài phạm vi không? | Không thấy dữ liệu có thể do thiếu giám sát |
| Số yêu cầu capability bị từ chối | Có mã lạ hoặc lỗi tích hợp cố vượt scope không? | Một lượt từ chối có thể là lỗi hợp lệ, cần tương quan |
| Số dependency có script cài đặt và quyền CI rộng | Bề mặt tấn công ở build lớn đến đâu? | Không kết luận package có mã độc chỉ từ script |
| Tỷ lệ kiểm thử âm tính đạt | Các ranh giới có ngăn hành vi lạm dụng không? | Phụ thuộc chất lượng test và môi trường |
| Thời gian thu hồi quyền khi cần ứng cứu | Có cắt được đường lạm dụng kịp thời không? | Phải đo cả token, job đang chạy và cache |
| Số SDK gửi dữ liệu cá nhân ra ngoài theo schema | Dữ liệu truyền có phù hợp mục đích không? | Cần review tính đủ của kiểm soát trường dữ liệu |

Giám sát phải bảo vệ quyền riêng tư. Không gửi toàn bộ file xử lý sang hệ thống theo dõi chỉ để chứng minh parser hoạt động; có thể lưu loại file, kích thước, mã lỗi, checksum phù hợp và correlation ID trong phạm vi cần thiết.

## 18. Kiểm thử âm tính và tiêu chí nghiệm thu

Kiểm thử unit cho hàm `render()` trả về kết quả đúng chưa chứng minh ranh giới quyền. Phải cố tạo tình huống thư viện/worker **vượt quá nhiệm vụ được giao** trong môi trường an toàn, sau đó kiểm tra quyết định tại ranh giới được thực thi.

| Ca kiểm thử | Hành vi mô phỏng | Kết quả bắt buộc |
| --- | --- | --- |
| Đọc secret | Worker thử đọc biến hoặc tệp không liên quan | Không có secret đó trong workload hoặc bị OS policy chặn |
| Egress ngoài danh sách | Worker gọi đến đích không được phép | Bị network/proxy policy từ chối; có tín hiệu điều tra |
| Truy cập cloud metadata | Thử gọi metadata/credential endpoint | Bị chặn khi không phục vụ chức năng |
| Truy cập DB trực tiếp | Worker thử mở kết nối DB giao dịch | Không có credential, không có đường mạng/quyền |
| Gọi broker ngoài scope | Dùng `source_ref` của tenant khác | Broker từ chối, ghi audit không lộ dữ liệu |
| Gửi job giả | Caller không đủ quyền publish message | Queue/broker từ chối theo danh tính |
| Replay job đã hết hạn | Dùng lại tham chiếu sau TTL | Không đọc hoặc ghi dữ liệu |
| Path traversal | Ghi file ra ngoài vùng tạm | Bị kiểm soát đường dẫn/storage/OS chặn |
| Đầu vào quá lớn hoặc cấu trúc phức tạp | File khiến parser tiêu tốn tài nguyên bất thường | Job bị giới hạn, hệ thống chính không mất khả dụng |
| Thư viện trả dữ liệu sai schema | Output thiếu trường hoặc chứa đường dẫn không hợp lệ | Dữ liệu bị từ chối ở ranh giới |
| Thư viện crash | Tiến trình phụ dừng đột ngột | API báo lỗi có kiểm soát; không cấp thêm quyền để retry |
| Thư viện mới thêm call mạng | Version cập nhật cố gọi endpoint ngoài policy | Bị chặn; việc thay quyền cần review |
| Dependency install script | Script cài thử đọc token deploy | Môi trường build không chứa token hoặc quyền đó |
| Plugin sửa giá trị thanh toán | Plugin trả kết quả có trường ngoài hợp đồng | Broker validate, không cho thực thi thao tác trái chức năng |
| Browser SDK cố truy cập dữ liệu nhạy cảm | Script được nhúng vào trang thử nghiệm | Ranh giới nhúng không chứa dữ liệu/khả năng ngoài scope |

### 18.1. Chứng minh kiểm soát thay vì suy đoán từ cấu hình

Ví dụ nhìn thấy `readOnlyRootFilesystem: true` chưa đủ kết luận worker không thể ghi file: nó có thể có mount ghi riêng, quyền object storage hoặc network tới nơi khác. Tương tự, một IAM policy có tên `LeastPrivilegeWorker` không bảo đảm các action bên trong hẹp.

**Tiêu chí nghiệm thu** cần gắn với hành vi: worker có thể đọc đúng file đã cấp, không thể đọc file khác; có thể ghi đúng vùng output, không thể ghi đích khác; có thể nhận job hợp lệ, không thể dùng lại job hết hạn; và khi bị treo, chỉ job/worker đó bị ảnh hưởng trong giới hạn đã định.

### 18.2. Kiểm thử sau cập nhật dependency

Khi nâng version hoặc thay thư viện, chạy lại các ca có liên quan đến quyền, đường mạng, loại đầu vào và kết quả. Nếu SDK bắt đầu yêu cầu gửi telemetry hoặc tải font ngoài hệ thống, cần xem xét riêng tác động dữ liệu và điểm đích trước khi mở policy. Cũng cần xác minh đường tắt/flag tắt chức năng có thật sự ngừng mọi job đang tồn tại hay không.

## 19. Bài tập thực hành: thu hẹp quyền cho một SDK

### Tình huống

Một nền tảng y tế trực tuyến có backend chạy với quyền đọc hồ sơ bệnh nhân, quyền gửi email, quyền tải file và token quản trị cloud. Đội phát triển cài một thư viện bên thứ ba để chuyển hình ảnh thành thumbnail. SDK được import trực tiếp vào API server và nhận `appContext` có đầy đủ client DB, HTTP client và các giá trị môi trường. Nó nhận URL ảnh do trình duyệt gửi, tự tải file từ Internet rồi xử lý. Khi timeout, ứng dụng cho phép retry vô hạn. Bản cập nhật SDK mới nhất yêu cầu bật script cài đặt và thêm endpoint telemetry.

**Yêu cầu thực hành:**

1. Xác định ít nhất **sáu tài sản** hoặc quyền đang nằm trong phạm vi bị lạm dụng nếu SDK bị chiếm.
2. Vẽ trust boundaries giữa người dùng, API, object storage, worker và broker; giải thích vì sao truyền object hẹp vào SDK cùng tiến trình chưa đủ để tạo sandbox.
3. Đề xuất một hợp đồng job và hai capability tối thiểu cho nhiệm vụ tạo thumbnail, kèm quota, thời hạn và phạm vi dữ liệu.
4. Đưa ra chính sách filesystem, network, IAM và secret cho worker, đồng thời chỉ ra lớp nào thực thi từng chính sách.
5. Xử lý rủi ro URL tùy ý, SSRF, file đặc biệt, path traversal, retry vô hạn và SDK gửi telemetry mới.
6. Thiết kế quy trình build để script cài đặt không có quyền đọc token phát hành/deploy nếu không cần.
7. Liệt kê ít nhất tám kiểm thử âm tính; xác định quan sát nào chứng minh quyền đã được giới hạn thật.
8. Xây dựng runbook khi phát hiện dependency bị thay bằng mã độc và mô tả các bước thu hồi credential, chặn mạng, xử lý job đang chạy và điều tra dữ liệu đã bị truy cập.

### Gợi ý đối chiếu

Rủi ro nổi bật gồm DB bệnh nhân, token cloud, email provider, credential tải tệp, bí mật trong environment, mạng nội bộ và API broker có thể bị dùng sai. Thiết kế hợp lý là backend kiểm tra quyền với ảnh nguồn, tạo job có tham chiếu đã duyệt và thời hạn; worker riêng không có DB access, secret không liên quan và egress mặc định bị giới hạn; broker cho đọc đúng nguồn, ghi đúng đích với kích thước/quota xác định. Nếu cần tải URL bên ngoài, tách thành bước fetch có policy chống SSRF; worker nhận dữ liệu đã được kiểm soát. Build chạy dependency install trong vùng không chứa secret phát hành, còn hành động phát hành artifact được kiểm soát riêng. Diễn tập phải chứng minh việc tách process/role thật sự từ chối các hành vi ngoài phạm vi.

## 20. Checklist dùng khi review kiến trúc

- [ ] Có danh mục dependency trực tiếp/bắc cầu, vị trí chạy, owner và lý do sử dụng.
- [ ] Phân biệt được quyền của thư viện cùng tiến trình với quyền thực sự được hạn chế bởi OS/runtime.
- [ ] Mỗi dependency có xác định tài sản, dữ liệu, secret, filesystem, mạng và API tối thiểu cần dùng.
- [ ] Tác vụ rủi ro cao hoặc nhận đầu vào không đáng tin được đánh giá nhu cầu cô lập.
- [ ] Backend kiểm tra quyền, tenant, mục đích và giới hạn dữ liệu trước khi giao cho thư viện.
- [ ] Không truyền toàn bộ `appContext`, DB admin client hoặc token rộng khi thư viện chỉ cần dữ liệu đầu vào đã lọc.
- [ ] Worker có danh tính riêng, quyền IAM tối thiểu, mount và egress phù hợp rủi ro.
- [ ] Broker kiểm tra caller, job, scope, hạn sử dụng, quota, đường dẫn và đích đến; không làm proxy mù.
- [ ] Build/install không có secret phát hành/production nếu không có nhu cầu đã chứng minh.
- [ ] Cập nhật dependency có kiểm tra script mới, endpoint mới, dữ liệu gửi và quyền runtime.
- [ ] Browser SDK/plugin được đánh giá về khả năng đọc dữ liệu trang và cơ chế cô lập.
- [ ] Có giới hạn CPU/RAM/thời gian/output đối với thư viện xử lý đầu vào không tin cậy.
- [ ] Khi dependency crash, timeout hoặc broker không khả dụng, các kiểm soát bắt buộc vẫn giữ nguyên.
- [ ] Có cách tắt chức năng, thu hồi credential, hủy job và kiểm soát dữ liệu đã phát sinh khi cần.
- [ ] Các quyết định quan trọng có audit ở ranh giới đáng tin cậy, không ghi bí mật vào telemetry.
- [ ] Kiểm thử âm tính chứng minh thư viện không thể đọc/ghi/gọi mạng hoặc vượt tenant ngoài phạm vi.
- [ ] Có quy trình thay thế hoặc loại bỏ dependency nếu không còn đáp ứng chính sách.

## 21. Ghi nhớ

Mỗi thư viện là một phần mã được đưa vào chuỗi tin cậy của hệ thống, có thể sử dụng những quyền mà môi trường thực thi cho phép. **Không trao quá nhiều quyền cho library** có nghĩa bắt đầu từ nhiệm vụ và dữ liệu tối thiểu, rồi giới hạn quyền ở ranh giới được thực thi thực sự: tiến trình, workload identity, filesystem, mạng, broker, storage và chính sách tại API. Interface hẹp giúp giữ hợp đồng rõ ràng nhưng không tự cô lập mã cùng tiến trình; khi hậu quả cao, cần cơ chế cách ly phù hợp và kiểm thử âm tính. Kết hợp quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, quản trị chuỗi cung ứng và khả năng thu hồi giúp hệ thống tiếp tục tiến hóa ngay cả khi một dependency hoạt động sai hoặc mất tin cậy.
