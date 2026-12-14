# Những loại vấn đề có thể phát hiện trước khi chạy chương trình

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích kiểm thử tĩnh và phân biệt nó với kiểm thử động; (2) nhận diện các loại vấn đề có thể tìm thấy khi xem xét yêu cầu, thiết kế, mã nguồn, cấu hình và tài liệu kiểm thử mà không thực thi chương trình; (3) phân biệt review thủ công với phân tích tĩnh tự động và chọn cách phù hợp; (4) tổ chức hoạt động review có mục tiêu, vai trò và tiêu chí rõ; (5) đọc kết quả static analysis, đánh giá false positive/false negative và ưu tiên xử lý theo rủi ro; (6) đưa kiểm thử tĩnh vào quy trình phát triển và CI; và (7) hiểu giới hạn của kiểm thử tĩnh, biết khi nào cần bổ sung kiểm thử động.

Bài thuộc chương **Kiểm thử tĩnh và động** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài học này trả lời câu hỏi: **Trước khi chạy chương trình, chúng ta có thể phát hiện những vấn đề nào trong yêu cầu, thiết kế, mã nguồn và các sản phẩm công việc khác?**

## 1. Kiểm thử tĩnh là gì?

**Kiểm thử tĩnh (static testing)** là hoạt động đánh giá sản phẩm công việc mà không cần thực thi chương trình đang được kiểm tra. Đối tượng có thể là yêu cầu, user story, acceptance criteria, kiến trúc, thiết kế, mã nguồn, cấu hình, script kiểm thử, tài liệu vận hành hoặc mô hình dữ liệu.

Kiểm thử tĩnh thường được thực hiện theo hai cách bổ trợ:

- **Review thủ công:** con người đọc, phân tích, đặt câu hỏi và trao đổi về sản phẩm công việc.
- **Phân tích tĩnh tự động (static analysis):** công cụ kiểm tra cấu trúc, quy tắc, luồng dữ liệu hoặc mẫu nguy hiểm trong sản phẩm công việc mà không cần chạy ứng dụng theo luồng sử dụng thực tế.

Ví dụ, trước khi chạy ứng dụng đặt hàng, reviewer có thể phát hiện yêu cầu “đơn đủ điều kiện được giảm giá” chưa định nghĩa ngưỡng tối thiểu có bao gồm giá trị bằng ngưỡng hay không. Công cụ phân tích mã có thể cảnh báo biến không được sử dụng, nhánh điều kiện không thể tới hoặc dữ liệu đầu vào chưa được kiểm tra trước khi dùng.

**Không thực thi chương trình** là đặc điểm cốt lõi. Việc phân tích cú pháp, kiểu, lint, quét mã nguồn hoặc review không cần chạy hành vi ứng dụng để quan sát đầu ra. Một số bước như build có thể tạo artifact, nhưng nếu hoạt động chỉ phân tích cấu trúc mà không thực thi chương trình đang được kiểm tra thì vẫn thuộc nhóm kiểm tra tĩnh theo mục tiêu của nó.

### 1.1. Kiểm thử tĩnh và kiểm thử động khác nhau thế nào?

| Khía cạnh | Kiểm thử tĩnh | Kiểm thử động |
|---|---|---|
| Có thực thi chương trình cần kiểm tra? | Không | Có |
| Đối tượng thường gặp | Yêu cầu, thiết kế, code, cấu hình, test script, tài liệu | Ứng dụng hoặc thành phần đang chạy |
| Cách tìm vấn đề | Review, phân tích cú pháp/kiểu/luồng, quy tắc và mẫu | Cung cấp input, thực hiện thao tác, quan sát output/state/side effect |
| Phát hiện tốt | Mơ hồ, thiếu nhất quán, vi phạm chuẩn, code smell, một số lỗi luồng và mẫu bảo mật | Sai hành vi khi chạy, lỗi tích hợp, timeout, race, hiệu năng và trải nghiệm thực tế |
| Thời điểm có thể thực hiện | Ngay khi sản phẩm công việc được tạo, kể cả trước khi code hoàn tất | Khi có phần mềm hoặc thành phần có thể thực thi |
| Ví dụ | Review acceptance criteria; phân tích code tìm dereference nguy hiểm | Chạy test API với dữ liệu null; đo thời gian phản hồi |

Hai cách không thay thế nhau. Review yêu cầu có thể phát hiện quy tắc thiếu trước khi code; test động có thể xác nhận hệ thống thực tế xử lý đúng khi input đạt điều kiện đó. Static analysis có thể cảnh báo một luồng có nguy cơ lỗi, nhưng chỉ test trong môi trường phù hợp mới cho biết hành vi thực tế của hệ thống trong điều kiện cụ thể.

### 1.2. Kiểm thử tĩnh không chỉ dành cho lập trình viên

Các sản phẩm công việc ở nhiều giai đoạn đều có thể được xem xét:

- **Yêu cầu:** user story, acceptance criteria, quy tắc nghiệp vụ, yêu cầu phi chức năng.
- **Thiết kế:** kiến trúc, sơ đồ luồng, mô hình dữ liệu, API contract, state machine.
- **Mã nguồn:** source code, migration, script, cấu hình.
- **Sản phẩm kiểm thử:** test plan, test case, test data, automation script, expected result.
- **Vận hành:** runbook, hướng dẫn triển khai, rollback, monitoring rule.
- **Tài liệu người dùng:** nội dung thông báo, hướng dẫn, trợ giúp, chính sách hiển thị.

Nếu nhóm chỉ review code mà không review yêu cầu và test case, nhiều vấn đề có thể đã được đưa vào từ trước khi lập trình bắt đầu.

## 2. Vì sao kiểm thử tĩnh có giá trị?

Một sai sót trong yêu cầu có thể lan sang thiết kế, code, test và tài liệu. Nếu phát hiện khi review yêu cầu, nhóm có thể sửa một ví dụ hoặc câu mô tả. Nếu chỉ phát hiện sau khi phát hành, việc sửa có thể ảnh hưởng dữ liệu, người dùng, tích hợp và quy trình vận hành.

Kiểm thử tĩnh giúp:

1. **Phát hiện sớm:** tìm vấn đề ngay khi sản phẩm công việc còn dễ sửa.
2. **Ngăn lỗi lan truyền:** làm rõ yêu cầu và thiết kế trước khi chúng trở thành code và test sai.
3. **Tăng khả năng bảo trì:** phát hiện cấu trúc khó hiểu, trùng lặp, phụ thuộc không cần thiết.
4. **Cải thiện khả năng kiểm thử:** phát hiện thiếu trạng thái quan sát, dữ liệu khó setup hoặc phụ thuộc khó thay thế.
5. **Tăng tính nhất quán:** kiểm tra chuẩn code, hợp đồng, naming, tài liệu và quy tắc bảo mật.
6. **Giảm chi phí điều tra:** reviewer có thể chỉ ra vị trí và lý do của vấn đề trước khi có failure phức tạp.
7. **Hỗ trợ tuân thủ:** tạo bằng chứng rằng các yêu cầu review hoặc kiểm soát đã được thực hiện.

Lợi ích không chỉ nằm ở số defect được tìm ra. Một review có thể ngăn cả nhóm xây sai chức năng, hoặc giúp tester viết test oracle đúng ngay từ đầu.

### 2.1. Phát hiện sớm không có nghĩa mọi vấn đề đều rẻ hoặc dễ sửa

Một vấn đề kiến trúc có thể được phát hiện sớm nhưng vẫn cần thay đổi lớn. Một cảnh báo bảo mật có thể cần chuyên gia xác nhận. Một yêu cầu mơ hồ có thể cần nhiều stakeholder làm rõ. Kiểm thử tĩnh tạo cơ hội xử lý sớm; nó không bảo đảm mọi vấn đề đều đơn giản.

## 3. Những loại vấn đề có thể phát hiện trong yêu cầu và đặc tả

Review yêu cầu là một trong những hình thức kiểm thử tĩnh có tác động cao, vì nó giúp nhóm xác định đúng điều cần xây và điều cần kiểm chứng.

### 3.1. Yêu cầu mơ hồ hoặc có nhiều cách hiểu

Ví dụ:

> “Hệ thống phải xử lý thanh toán nhanh và an toàn.”

Các từ “nhanh”, “an toàn” chưa có tiêu chí đo. Người phát triển có thể hiểu thời gian phản hồi là 2 giây, người khác hiểu là 10 giây; “an toàn” có thể được hiểu là chỉ dùng HTTPS, trong khi yêu cầu còn cần phân quyền, bảo vệ dữ liệu và chống gửi trùng.

Câu hỏi review:

- Nhanh trong điều kiện tải và loại thao tác nào?
- Đo từ thời điểm nào đến thời điểm nào?
- Ai được phép xem hoặc thay đổi giao dịch?
- Khi timeout, hệ thống phải thông báo và lưu trạng thái ra sao?
- Có yêu cầu về audit, lưu trữ hoặc dữ liệu nhạy cảm không?

### 3.2. Yêu cầu thiếu hoặc bỏ sót trường hợp biên

Ví dụ:

> “Coupon áp dụng cho đơn hàng từ 500.000 đồng.”

Chưa rõ:
- Đơn đúng 500.000 đồng có đủ điều kiện không?
- Giá trị đơn được tính trước hay sau phí vận chuyển?
- Coupon hết hạn đúng thời điểm hiện tại được chấp nhận hay từ chối?
- Nếu khách đã dùng hết lượt thì sao?
- Nếu hai request cùng áp mã gần như đồng thời thì sao?

Một reviewer có kinh nghiệm có thể đề xuất bảng quyết định và ví dụ biên trước khi nhóm viết code.

### 3.3. Yêu cầu mâu thuẫn hoặc không nhất quán

Ví dụ:
- Một phần tài liệu nói đơn đã hủy không được thanh toán.
- Một API contract khác cho phép payment callback chuyển đơn đã hủy thành PAID.
- Chính sách nghiệp vụ nói chỉ nhân viên hỗ trợ được hoàn tiền, nhưng acceptance criteria lại cho phép khách tự hoàn trong mọi trạng thái.

Review cần phát hiện mâu thuẫn giữa tài liệu, phiên bản, nhóm người dùng và quy trình. Nếu chưa có người có thẩm quyền giải quyết, ghi rõ câu hỏi mở; không tự chọn một quy tắc để tiếp tục.

### 3.4. Yêu cầu không thể kiểm chứng

Ví dụ:
- “Giao diện thân thiện.”
- “Dữ liệu luôn chính xác.”
- “Hệ thống không bao giờ bị lỗi.”
- “Tìm kiếm phải rất tốt.”

Cần chuyển thành tiêu chí quan sát được, có phạm vi và phương pháp đánh giá. Không phải mọi yêu cầu đều có một con số đơn giản; một tiêu chí usability có thể dùng tác vụ, nhóm người dùng, phương pháp quan sát và điều kiện chấp nhận.

### 3.5. Yêu cầu thiếu nguồn và người xác nhận

Một acceptance criterion có thể được viết rõ nhưng không có người nghiệp vụ xác nhận. Khi đó test có thể kiểm rất nhất quán một quy tắc chưa được phê duyệt.

Review cần hỏi:
- Quy tắc đến từ hợp đồng, chính sách hay quyết định nào?
- Ai là chủ sở hữu nghiệp vụ?
- Ví dụ expected đã được xác nhận chưa?
- Nếu hai tài liệu mâu thuẫn, nguồn nào có thẩm quyền?
- Phiên bản yêu cầu nào áp dụng cho release?

### 3.6. Ví dụ review yêu cầu theo checklist

| Tiêu chí | Câu hỏi | Dấu hiệu vấn đề |
|---|---|---|
| Đầy đủ | Có luồng chính, ngoại lệ và trạng thái lỗi? | Chỉ mô tả happy path. |
| Rõ ràng | Thuật ngữ và điều kiện có một cách hiểu? | “Nhanh”, “hợp lệ”, “thành công” không định nghĩa. |
| Nhất quán | Có mâu thuẫn với yêu cầu/API/chính sách khác? | Cùng trạng thái có hai định nghĩa. |
| Kiểm chứng được | Có thể xác định pass/fail hoặc cách đánh giá? | Không có expected hoặc tiêu chí quan sát. |
| Khả thi | Có phụ thuộc, dữ liệu hoặc giới hạn chưa xác nhận? | Dựa vào API đối tác chưa có contract. |
| Truy vết được | Có ID, nguồn và người xác nhận? | Không biết ai duyệt hoặc áp dụng bản nào. |
| Theo rủi ro | Có đề cập hậu quả nếu sai? | Bỏ qua dữ liệu, tiền, quyền hoặc an toàn. |

## 4. Những vấn đề có thể phát hiện trong thiết kế và kiến trúc

Review thiết kế giúp phát hiện lỗ hổng logic hoặc rủi ro tích hợp trước khi các quyết định trở nên khó thay đổi.

### 4.1. Luồng nghiệp vụ và trạng thái chưa đầy đủ

Ví dụ state machine của thanh toán chỉ có PENDING và PAID, không mô tả:
- FAILED,
- UNKNOWN/PENDING_REVIEW khi timeout,
- callback đến lặp,
- callback sai thứ tự,
- hoàn tiền,
- hủy đơn trong khi thanh toán đang xử lý.

Reviewer có thể đặt câu hỏi: nếu provider đã capture nhưng callback bị chậm, hệ thống sẽ làm gì? Nếu callback đến hai lần thì state có đổi hai lần? Nếu đơn đã hủy thì callback cũ có được phép đánh dấu đã thanh toán không?

Đây là những vấn đề thiết kế có thể được phát hiện trước khi chạy ứng dụng.

### 4.2. Hợp đồng tích hợp thiếu hoặc không thống nhất

Các điểm cần xem xét:
- Request/response schema và version.
- Quy tắc authentication/authorization.
- Mã lỗi và ý nghĩa từng trạng thái.
- Timeout, retry, idempotency.
- Thứ tự và khả năng giao message lặp.
- Quy tắc pagination, sorting, filtering.
- Version compatibility và cách xử lý field mới/thiếu.
- Dữ liệu nhạy cảm được truyền hoặc lưu như thế nào.

Một API contract không định nghĩa rõ timeout và retry có thể khiến client và server xử lý cùng một tình huống theo hai cách khác nhau.

### 4.3. Rủi ro về dữ liệu và bất biến

Review mô hình dữ liệu để tìm:
- Thiếu khóa ngoại hoặc ràng buộc duy nhất.
- Trường trạng thái có thể nhận giá trị không hợp lệ.
- Kiểu dữ liệu/độ chính xác tiền không phù hợp.
- Quan hệ dữ liệu không phản ánh quy tắc nghiệp vụ.
- Migration không tương thích với dữ liệu cũ.
- Không có cách lưu lịch sử hoặc truy vết thay đổi cần thiết.

Ví dụ nếu một ý định thanh toán phải duy nhất, thiết kế cần có cơ chế bảo vệ invariant đó ở nơi phù hợp. Chỉ dựa vào việc client “hứa không gửi lặp” là giả định yếu.

### 4.4. Thiết kế khó kiểm thử hoặc khó quan sát

Dấu hiệu:
- Không có cách kiểm trạng thái cuối mà không truy cập trực tiếp nội bộ.
- Clock được lấy trực tiếp từ hệ thống khiến test ngày hết hạn khó tái lập.
- Dịch vụ ngoài không có sandbox hoặc adapter để thay thế trong test.
- Không có correlation ID để nối request, event và callback.
- Logic nghiệp vụ trộn với I/O, khó test độc lập.
- Dữ liệu dùng chung khiến test song song xung đột.

Review có thể đề xuất dependency injection, clock abstraction, contract rõ, test seam và telemetry phù hợp. Khả năng kiểm thử nên được xem như một thuộc tính thiết kế.

### 4.5. Ví dụ: review sơ đồ luồng thanh toán

~~~mermaid
flowchart TD
  A["Client gửi yêu cầu thanh toán"] --> B["Order service tạo PaymentRequest"]
  B --> C["Payment provider xử lý"]
  C --> D{"Có phản hồi?"}
  D -- "Thành công" --> E["Cập nhật trạng thái Paid"]
  D -- "Thất bại" --> F["Cập nhật Failed"]
  D -- "Timeout" --> G["Chưa có trạng thái xử lý"]
~~~

Reviewer phát hiện nhánh timeout không có bước tra cứu/đối soát và không xác định đơn được giữ hay hủy. Câu hỏi cần đặt:
- Hệ thống có thể tra cứu provider theo mã giao dịch không?
- Client có được retry ngay không?
- Có nguy cơ tạo giao dịch mới trong khi giao dịch cũ vẫn đang xử lý?
- Ai chịu trách nhiệm xử lý trạng thái không xác định?
- Có thông báo nào được gửi cho khách trong lúc chờ không?

Một review có thể làm rõ các câu hỏi này trước khi code, sau đó nhóm bổ sung test động cho các trạng thái đã thống nhất.

## 5. Những vấn đề có thể phát hiện trong mã nguồn

Review code và static analysis có thể phát hiện nhiều dạng defect hoặc dấu hiệu rủi ro.

### 5.1. Lỗi cú pháp, kiểu dữ liệu và cấu trúc

Một số vấn đề được phát hiện bởi parser, compiler hoặc type checker:
- Thiếu dấu ngoặc hoặc cú pháp không hợp lệ.
- Gọi hàm với số lượng/kiểu tham số sai.
- Dùng biến chưa khai báo.
- Trả về kiểu không phù hợp.
- Không xử lý một nhánh enum hoặc kiểu dữ liệu có thể null trong ngôn ngữ hỗ trợ kiểm tra kiểu.

Các lỗi này thường được phát hiện sớm, trước khi chạy test chức năng.

### 5.2. Biến, nhánh và mã không cần thiết

Static analyzer/linter có thể cảnh báo:
- Biến hoặc import không sử dụng.
- Mã không thể tới (unreachable code).
- Nhánh điều kiện luôn đúng hoặc luôn sai.
- Biểu thức không có tác dụng.
- Hàm quá phức tạp hoặc lặp logic.
- Biến bị ghi đè trước khi sử dụng.
- API hoặc thư viện đã lỗi thời.

Không phải mọi cảnh báo đều là defect. Ví dụ biến chưa dùng có thể là phần code đang phát triển hoặc một lỗi bị bỏ sót; cần xem ngữ cảnh và quy ước dự án.

### 5.3. Lỗi xử lý null, trạng thái và ngoại lệ

Ví dụ pseudocode:

~~~ts
function getCustomerEmail(order: Order): string {
  return order.customer.email.toLowerCase();
}
~~~

Nếu customer hoặc email có thể null/undefined theo dữ liệu thực tế, code có nguy cơ dereference giá trị không tồn tại. Review có thể yêu cầu:
- Xác định invariant dữ liệu.
- Validate trước khi dùng.
- Trả domain error phù hợp.
- Xử lý dữ liệu legacy nếu hợp đồng cho phép.

Một công cụ phân tích luồng có thể cảnh báo đường đi có khả năng dereference null. Tuy nhiên, kết luận phụ thuộc vào khả năng phân tích và giả định về dữ liệu; test động vẫn cần xác minh các trường hợp input liên quan.

### 5.4. Điều kiện logic và lỗi biên

Ví dụ:

~~~ts
if (subtotal > minimumAmount) {
  applyCoupon();
}
~~~

Nếu yêu cầu là “từ ngưỡng trở lên”, điều kiện có thể phải là >=. Review yêu cầu và review code có thể phát hiện sự không khớp mà không cần chạy ứng dụng, nếu người review biết quy tắc nghiệp vụ.

Các vấn đề logic khác:
- Dùng AND thay vì OR.
- So sánh sai đơn vị hoặc precision.
- Đảo thứ tự điều kiện.
- Nhánh xử lý không bao phủ một trạng thái.
- So sánh chuỗi không đúng quy tắc locale/case.
- Dùng giá trị mặc định sai khi trường thiếu.

### 5.5. Lỗi tài nguyên và xử lý lỗi

Có thể phát hiện dấu hiệu:
- File/stream/connection không được đóng trong một số đường đi.
- Exception bị nuốt hoặc chỉ log chung chung.
- Retry không giới hạn.
- Không có timeout cho lời gọi phụ thuộc.
- Cleanup không chạy khi có exception.
- Dữ liệu nhạy cảm bị ghi vào log.
- Thao tác có side effect xảy ra trước khi validation hoàn tất.

Một số lỗi tài nguyên chỉ xảy ra ở runtime hoặc phụ thuộc framework; static analysis có thể phát hiện mẫu đáng ngờ nhưng không chứng minh toàn bộ hành vi.

### 5.6. Rủi ro bảo mật trong mã

Các công cụ và reviewer có thể tìm:
- Secret/token/credential bị hard-code.
- Truy vấn SQL ghép chuỗi từ input không tin cậy.
- Output chưa được encode đúng ngữ cảnh.
- Thiếu kiểm tra quyền ở một đường gọi.
- Sử dụng thuật toán hoặc API mật mã không phù hợp.
- Cấu hình debug hoặc CORS quá rộng.
- Thư viện phụ thuộc có lỗ hổng đã biết.

Ví dụ truy vấn nguy hiểm:

~~~ts
const sql = "SELECT * FROM users WHERE email = '" + inputEmail + "'";
db.query(sql);
~~~

Review có thể nhận ra việc nối input trực tiếp vào câu SQL tạo nguy cơ injection. Hướng xử lý là dùng parameterized query hoặc cơ chế an toàn tương ứng của nền tảng. Sau sửa, cần kiểm thử động phù hợp để xác minh hành vi và kiểm soát thực tế.

### 5.7. Code smell và vấn đề bảo trì

Một số dấu hiệu:
- Hàm quá dài, nhiều trách nhiệm.
- Lớp phụ thuộc quá nhiều thành phần.
- Lặp logic nghiệp vụ ở nhiều nơi.
- Tên biến/hàm không thể hiện ý nghĩa.
- Magic number không có giải thích.
- Nhiều cờ boolean làm luồng khó hiểu.
- Abstraction không cần thiết hoặc quá phức tạp.
- Comment đã lỗi thời so với code.

Code smell không tự động là defect. Nó là tín hiệu về khả năng hiểu, thay đổi, kiểm thử và bảo trì; cần đánh giá trong bối cảnh thay vì refactor mọi cảnh báo.

## 6. Vấn đề trong test artifact và dữ liệu kiểm thử cũng có thể được phát hiện tĩnh

Kiểm thử tĩnh không chỉ đánh giá sản phẩm. Bản thân kế hoạch và test case cũng là sản phẩm công việc cần review.

### 6.1. Test plan thiếu phạm vi hoặc tiêu chí

Review có thể phát hiện:
- Mục tiêu không gắn với quyết định.
- In-scope/out-of-scope không rõ.
- Thiếu rủi ro trọng yếu.
- Không có entry/exit criteria.
- Không dự kiến thời gian triage, retest và regression.
- Không xác định ai chuẩn bị dữ liệu/môi trường.
- Không ghi phần chưa thể kiểm.

### 6.2. Test case có expected sai hoặc không thể kiểm

Ví dụ:
- Test nói “đặt hàng thành công” nhưng expected chỉ là HTTP 200.
- Không mô tả trạng thái trước.
- Dữ liệu không đáp ứng tiền điều kiện.
- Expected được tính bằng chính hàm đang kiểm thử.
- Không có kiểm tra side effect bị cấm.
- Bước test phụ thuộc thứ tự hoặc dữ liệu của test khác.
- Không có cách thu bằng chứng khi fail.

Review có thể phát hiện những vấn đề này trước khi test được thực thi, giúp giảm false positive và false negative.

### 6.3. Dữ liệu và script có rủi ro

Có thể tìm:
- ID cố định dễ trùng.
- Fixture chứa dữ liệu cá nhân hoặc secret.
- Seed không tương thích schema mới.
- Cleanup thiếu.
- Script có thể chạy nhầm môi trường thật.
- Test automation dùng wait cố định, selector mong manh hoặc assertion yếu.
- Script phá dữ liệu dùng chung khi chạy song song.

Review script và cấu hình môi trường đặc biệt quan trọng vì một test có thể tự tạo tác động ngoài ý muốn nếu chạy nhầm endpoint hoặc tài khoản thật.

## 7. Các kỹ thuật kiểm thử tĩnh phổ biến

### 7.1. Review không chính thức (informal review)

Người viết nhờ đồng nghiệp đọc nhanh một đoạn yêu cầu, thiết kế hoặc code. Không nhất thiết có quy trình hoặc biểu mẫu chính thức.

Phù hợp:
- Thảo luận sớm một giả định.
- Làm rõ đoạn code nhỏ.
- Xin góc nhìn chuyên môn.
- Phát hiện vấn đề nhanh trong quá trình làm việc.

Giới hạn:
- Có thể bỏ sót nếu không có mục tiêu.
- Không bảo đảm truy vết hoặc độ bao phủ.
- Dễ phụ thuộc người review và thời gian.

### 7.2. Walkthrough – tác giả dẫn dắt người xem qua sản phẩm

Tác giả trình bày yêu cầu, thiết kế, code hoặc test case theo một luồng; người tham gia đặt câu hỏi và nêu vấn đề.

Phù hợp:
- Chia sẻ hiểu biết nghiệp vụ.
- Kiểm tra luồng phức tạp.
- Review test scenario hoặc runbook.
- Thu nhận phản hồi từ nhiều vai trò.

Tác giả nên giải thích mục đích và giả định; người tham gia chuẩn bị câu hỏi. Walkthrough không nên biến thành buổi tác giả chỉ trình diễn và mọi người im lặng.

### 7.3. Technical review – review kỹ thuật

Người có chuyên môn đánh giá sản phẩm công việc theo tiêu chí kỹ thuật. Có thể xem:
- Kiến trúc và ranh giới thành phần.
- API contract và mô hình dữ liệu.
- Hiệu năng, khả năng mở rộng.
- Bảo mật, quyền và dữ liệu.
- Khả năng kiểm thử, vận hành và phục hồi.

Cần xác định reviewer có chuyên môn phù hợp và tiêu chí đánh giá rõ.

### 7.4. Inspection – kiểm tra chính thức

Inspection là dạng review có cấu trúc cao, thường có vai trò, quy tắc chuẩn bị, ghi nhận defect và theo dõi sửa chữa rõ. Một quy trình tham khảo:

1. **Planning:** chọn sản phẩm, mục tiêu, phạm vi, người tham gia.
2. **Overview:** tác giả giới thiệu bối cảnh và tiêu chí.
3. **Preparation:** mỗi reviewer đọc độc lập, ghi vấn đề.
4. **Review meeting:** nhóm phân loại vấn đề, không tập trung tranh luận giải pháp quá sớm.
5. **Rework:** tác giả sửa sản phẩm công việc.
6. **Follow-up:** xác minh vấn đề đã xử lý và ghi kết quả.

Các vai trò thường gặp:
- **Author:** người tạo sản phẩm công việc.
- **Moderator/Facilitator:** điều phối quy trình, giữ cuộc họp đúng mục tiêu.
- **Reviewer:** tìm vấn đề dựa trên chuyên môn.
- **Recorder/Scribe:** ghi nhận defect và quyết định.
- **Manager/owner:** bảo đảm nguồn lực và theo dõi hành động khi cần.

Không phải mọi review đều cần đủ vai trò hoặc nghi thức inspection. Dùng mức chính thức tương xứng với rủi ro, quy mô và yêu cầu truy vết.

### 7.5. Static analysis tự động

Công cụ có thể kiểm tra:
- Syntax, type, lint và quy tắc code style.
- Control flow, data flow và một số đường đi có rủi ro.
- Security patterns trong source code (SAST).
- Dependency và lỗ hổng đã biết (SCA).
- Secret bị lộ trong repository.
- Cấu hình hạ tầng dưới dạng mã (IaC).
- Schema, API contract và tính nhất quán tài liệu ở mức công cụ hỗ trợ.

Mỗi công cụ có phạm vi, quy tắc và giới hạn khác nhau. Không nên nói “đã chạy static analysis” như thể mọi loại vấn đề đều được kiểm tra. Cần nêu công cụ/nhóm kiểm tra, phiên bản, cấu hình, phạm vi và ngoại lệ.

## 8. Static analysis hoạt động như thế nào?

Một công cụ phân tích tĩnh có thể xử lý sản phẩm công việc qua nhiều bước:

1. Đọc file và phân tích cú pháp thành cấu trúc có thể xử lý.
2. Xây dựng biểu diễn như abstract syntax tree (AST), control-flow graph hoặc data-flow graph tùy công cụ.
3. Áp dụng quy tắc: kiểu dữ liệu, luồng biến, mẫu nguy hiểm, độ phức tạp hoặc policy.
4. Tạo cảnh báo gồm vị trí, loại vấn đề, mức độ và giải thích.
5. Người phát triển/reviewer xem xét, xác minh và xử lý.

Ví dụ, một phân tích luồng dữ liệu có thể theo dõi input từ HTTP request đến truy vấn SQL và cảnh báo nếu dữ liệu không được tham số hóa hoặc kiểm soát phù hợp. Một linter đơn giản có thể chỉ kiểm tra naming, unused variable hoặc format.

### 8.1. Các nhóm công cụ và mục tiêu

| Nhóm kiểm tra | Tập trung | Ví dụ vấn đề |
|---|---|---|
| **Compiler/type checker** | Cú pháp, kiểu, hợp đồng ở mức ngôn ngữ | Gọi hàm sai kiểu, biến không tồn tại |
| **Linter** | Quy tắc code, cấu trúc và mẫu đáng ngờ | Import thừa, nhánh không cần, style vi phạm |
| **Static application security testing (SAST)** | Mẫu code có nguy cơ bảo mật | Injection, xử lý secret, luồng dữ liệu nguy hiểm |
| **Software composition analysis (SCA)** | Thư viện và thành phần phụ thuộc | Dependency có lỗ hổng đã công bố hoặc license cần xem xét |
| **Secret scanning** | Dấu vết credential trong repository | API key hoặc token bị commit |
| **IaC/config scanning** | Cấu hình triển khai và hạ tầng | Storage public, quyền quá rộng, cấu hình mã hóa thiếu |
| **Complexity/maintainability analysis** | Khả năng đọc và thay đổi | Hàm quá phức tạp, duplication cao |
| **Contract/schema validation** | Cấu trúc và tính tương thích giao tiếp | Field bắt buộc thiếu, kiểu hoặc version không khớp |

Một cảnh báo từ SCA hoặc secret scanner không nhất thiết nằm trong source code ứng dụng, nhưng vẫn là kiểm tra tĩnh một sản phẩm công việc hoặc thành phần phụ thuộc. Cần xử lý theo chính sách và mức rủi ro.

### 8.2. Ví dụ cảnh báo và cách đánh giá

Giả sử công cụ báo:
- Possible null dereference ở dòng xử lý khách hàng.
- Hard-coded credential trong file cấu hình.
- High complexity ở hàm tính phí.
- Dependency vulnerability trong thư viện.

Người xử lý cần hỏi:
1. Cảnh báo áp dụng cho phiên bản và đường code nào?
2. Có dữ liệu hoặc điều kiện nào khiến nó xảy ra?
3. Có thể xác nhận bằng review hoặc test không?
4. Severity có phù hợp bối cảnh sử dụng?
5. Có cách sửa hoặc giảm thiểu?
6. Nếu không xử lý, ai có thẩm quyền chấp nhận rủi ro và ghi lý do?

Không nên tự động đóng mọi cảnh báo vì số lượng lớn; cũng không nên coi mọi cảnh báo là defect nghiêm trọng.

## 9. False positive và false negative trong kiểm thử tĩnh

### 9.1. False positive

Công cụ hoặc reviewer báo có vấn đề nhưng sau khi kiểm tra, hành vi/đường code không có lỗi như cảnh báo mô tả trong bối cảnh đó.

Ví dụ:
- Công cụ báo biến có thể null, nhưng invariant được bảo đảm ở tầng trước và công cụ không hiểu contract.
- Linter báo code không dùng, nhưng đoạn code được tham chiếu qua reflection hoặc framework convention.
- Scanner cảnh báo dependency dễ bị ảnh hưởng, nhưng thành phần dễ tổn thương không được sử dụng trong cấu hình triển khai cụ thể.

Cần xác minh và có thể:
- Sửa code để rõ ràng hơn.
- Bổ sung annotation/contract mà công cụ hiểu.
- Điều chỉnh rule hoặc suppression có kiểm soát.
- Ghi lý do, owner, phạm vi và thời hạn review lại nếu rủi ro thay đổi.

### 9.2. False negative

Công cụ hoặc review không phát hiện một defect thực sự tồn tại.

Ví dụ:
- Công cụ không hiểu logic nghiệp vụ “đơn đúng ngưỡng được giảm”.
- Review bỏ sót callback đến lặp.
- SAST không phát hiện lỗi phân quyền do kiểm tra quyền thiếu ở một nhánh phức tạp.
- Reviewer không nhận ra test expected được tính bằng chính implementation.

Giảm false negative bằng cách:
- Chọn rule/công cụ phù hợp với ngôn ngữ và kiến trúc.
- Review theo checklist và rủi ro.
- Mời reviewer có chuyên môn miền nghiệp vụ.
- Kiểm thử động các hành vi, trạng thái và điều kiện môi trường.
- Phân tích defect production để cập nhật rule, checklist và test.

### 9.3. Quản lý suppression/waiver

Nếu nhóm cần bỏ qua một cảnh báo:
- Ghi mã rule, file/phạm vi và lý do.
- Chứng minh vì sao cảnh báo không áp dụng hoặc đã có kiểm soát bù.
- Ghi người phê duyệt theo chính sách.
- Đặt ngày hết hạn hoặc điều kiện review lại khi phù hợp.
- Không tạo suppression rộng khiến các cảnh báo tương lai bị che.

Một ngoại lệ không có owner và lý do là nợ kiểm soát khó truy vết.

## 10. Quy trình review có hiệu quả

### 10.1. Chuẩn bị

- Chọn mục tiêu: tìm defect, làm rõ yêu cầu, đánh giá kiến trúc hay kiểm tra tuân thủ?
- Chọn phạm vi vừa đủ: tài liệu, commit, module, test case hoặc cấu hình.
- Chia sản phẩm thành phần có thể review.
- Gửi test basis, tiêu chí và bối cảnh cho reviewer.
- Chọn người có chuyên môn phù hợp.
- Dành thời gian đọc độc lập trước buổi họp đối với review chính thức.

### 10.2. Trong review

- Tập trung vào sản phẩm công việc và tiêu chí, không phán xét tác giả.
- Nêu vị trí, điều kiện và lý do của vấn đề.
- Phân biệt defect, câu hỏi, đề xuất cải tiến và sở thích cá nhân.
- Ghi nhận vấn đề có thể tái hiện hoặc xác minh.
- Không cố giải quyết mọi tranh luận thiết kế trong lúc đang lập danh sách defect.
- Đặt câu hỏi trung lập nếu thông tin chưa đủ.

### 10.3. Sau review

- Tác giả xử lý defect và câu hỏi mở.
- Reviewer hoặc owner xác minh các điểm quan trọng đã sửa.
- Ghi trạng thái, người phụ trách và ngoại lệ.
- Cập nhật test basis/test case nếu quy tắc thay đổi.
- Đưa bài học vào checklist hoặc quy trình khi phát hiện mẫu lặp lại.

### 10.4. Review theo rủi ro

Không phải mọi dòng code hoặc tài liệu đều cần cùng mức review. Ưu tiên:
- Logic tiền, quyền, dữ liệu cá nhân và trạng thái giao dịch.
- Thay đổi API contract hoặc schema.
- Migration và xử lý dữ liệu cũ.
- Mã xử lý retry, concurrency, callback và lỗi phụ thuộc.
- Cấu hình production, secret, quyền và network exposure.
- Thành phần có lịch sử defect hoặc độ phức tạp cao.

Review có thể nhẹ hơn với thay đổi văn bản nhỏ, có phạm vi hẹp và rủi ro thấp, nhưng vẫn tuân theo yêu cầu quản trị của tổ chức.

## 11. Kết hợp kiểm thử tĩnh vào SDLC và CI

### 11.1. Từ yêu cầu đến vận hành

~~~mermaid
flowchart TD
  A["Yêu cầu / User story"] --> B["Review yêu cầu và acceptance criteria"]
  B --> C["Thiết kế / API / mô hình dữ liệu"]
  C --> D["Review thiết kế"]
  D --> E["Mã nguồn / cấu hình / test script"]
  E --> F["Review code + static analysis"]
  F --> G["Kiểm thử động: unit / integration / system"]
  G --> H["UAT / release readiness"]
  H --> I["Vận hành / incident / feedback"]
  I --> B
~~~

Kiểm thử tĩnh có thể diễn ra nhiều lần khi sản phẩm công việc thay đổi. Nếu review phát hiện yêu cầu mơ hồ, cập nhật test basis; nếu static analysis tìm nguy cơ trong code, sửa trước hoặc song song với test động.

### 11.2. Pipeline tham khảo

~~~mermaid
flowchart LR
  A["Commit / Pull request"] --> B["Format / Lint / Type check"]
  B --> C["SAST / Secret / Dependency scan"]
  C --> D["Code review"]
  D --> E["Build"]
  E --> F["Unit tests"]
  F --> G["Integration / Contract tests"]
  G --> H["Review kết quả và merge"]
~~~

Thứ tự thực tế có thể khác. Một số kiểm tra chạy tại máy trước commit; một số chạy trong CI; một số yêu cầu reviewer chuyên môn. Không nên để pipeline chặn mọi thay đổi bởi cảnh báo không liên quan hoặc false positive chưa được triage.

### 11.3. Quality gate

**Quality gate** là tập tiêu chí phải đạt trước khi chuyển bước, ví dụ:
- Không còn lỗi cú pháp/type check.
- Không có secret mới bị phát hiện.
- Không còn cảnh báo bảo mật nghiêm trọng chưa được xử lý hoặc chấp nhận hợp lệ.
- Code review bắt buộc hoàn tất.
- Unit test liên quan đạt.
- Test report và artifact được lưu.

Gate phải:
- Gắn với rủi ro và policy.
- Có owner xử lý khi fail.
- Có quy trình exception minh bạch.
- Được theo dõi false positive và thời gian xử lý.
- Không dùng số lượng cảnh báo thô làm mục tiêu duy nhất.

### 11.4. Không làm pipeline chậm hoặc nhiễu một cách không cần thiết

- Chạy kiểm tra nhanh ở pull request; kiểm tra toàn bộ định kỳ hoặc trước release nếu phù hợp.
- Dùng cache và incremental analysis khi kết quả vẫn đáng tin.
- Tách cảnh báo mới khỏi baseline cũ, nhưng không quên kế hoạch xử lý baseline.
- Gắn cảnh báo với file, rule, severity và hướng sửa.
- Có quy trình cập nhật rule và phiên bản công cụ.
- Đo queue time, execution time và triage time.
- Giữ log và kết quả đủ để tái hiện.

## 12. Chọn review hay static analysis?

Hai cách có thế mạnh khác nhau.

| Tình huống | Review thủ công | Phân tích tĩnh tự động |
|---|---|---|
| Yêu cầu nghiệp vụ mơ hồ | Rất phù hợp | Không thay thế được trao đổi nghiệp vụ |
| Mâu thuẫn giữa tài liệu | Phù hợp, cần người hiểu ngữ cảnh | Có thể hỗ trợ kiểm tra liên kết/schema nếu có cấu trúc |
| Lỗi cú pháp/kiểu | Compiler/tool thường nhanh và nhất quán | Rất phù hợp |
| Code smell/độ phức tạp | Có thể đánh giá ý nghĩa và kiến trúc | Có thể đo và cảnh báo mẫu |
| Luồng dữ liệu nguy hiểm | Reviewer có thể nhận diện theo ngữ cảnh | SAST/data-flow tool có thể tìm mẫu ở quy mô lớn |
| Logic nghiệp vụ đặc thù | Reviewer nghiệp vụ/QA/developer cần phối hợp | Công cụ chung thường khó hiểu ý nghĩa quy tắc |
| Khả năng vận hành/rollback | Review với SRE/operations | Có thể scan cấu hình nhưng cần người đánh giá quy trình |
| Mã thay đổi lớn | Review trọng điểm, chia nhỏ | Automation giúp quét nhất quán trên diện rộng |

Cách hiệu quả thường là **công cụ tìm mẫu và con người đánh giá ngữ cảnh**. Công cụ xử lý tốt quy tắc lặp lại; con người hiểu mục tiêu, ngoại lệ, rủi ro và trade-off.

## 13. Ví dụ thực hành: review trước khi chạy chương trình

### 13.1. Yêu cầu

Một coupon có quy tắc:
- Giảm 10% cho đơn đủ điều kiện từ 500.000 VND.
- Chỉ dùng khi coupon còn hạn.
- Mỗi khách dùng tối đa một lần.
- Khi không đủ điều kiện, không thay đổi tổng tiền và không ghi nhận lượt dùng.

### 13.2. Đoạn mã cần review

~~~ts
type Coupon = {
  minimumVnd: number;
  rate: number;
  expiresAt: string;
  maxUsesPerCustomer: number;
};

function applyCoupon(
  subtotalVnd: number,
  coupon: Coupon,
  customerUsageCount: number,
  now: string
) {
  if (subtotalVnd > coupon.minimumVnd) {
    if (customerUsageCount <= coupon.maxUsesPerCustomer) {
      if (now <= coupon.expiresAt) {
        return {
          accepted: true,
          discount: subtotalVnd * coupon.rate
        };
      }
    }
  }

  return { accepted: false, discount: 0 };
}
~~~

### 13.3. Những vấn đề có thể nhận ra bằng review tĩnh

1. **Sai điều kiện ngưỡng:** yêu cầu “từ 500.000 trở lên” nhưng code dùng dấu lớn hơn, bỏ sót giá trị bằng 500.000.
2. **Sai giới hạn lượt:** nếu tối đa một lần, khách đã dùng một lần vẫn được chấp nhận vì code dùng điều kiện nhỏ hơn hoặc bằng; cần xác nhận cách đếm và quy tắc trước khi đổi điều kiện.
3. **Biên hết hạn:** điều kiện now nhỏ hơn hoặc bằng expiresAt có thể chấp nhận đúng thời điểm hết hạn; cần thống nhất thời điểm hiệu lực và timezone.
4. **Kiểu tiền:** number và phép nhân số thực có thể gây sai số; cần xác định biểu diễn tiền và rounding.
5. **Validation thiếu:** không kiểm tra rate nằm trong miền hợp lệ, subtotal không âm hoặc coupon có cấu trúc hợp lệ.
6. **Kiểu thời gian:** so sánh chuỗi chỉ đáng tin khi format chuẩn hóa, timezone rõ và thứ tự từ điển phù hợp; nên dùng kiểu thời gian đã parse/chuẩn hóa.
7. **Thiếu side effect contract:** hàm trả accepted nhưng chưa nói khi nào ghi lượt dùng, bảo vệ cạnh tranh đồng thời và đảm bảo không ghi khi bị từ chối.
8. **Thiếu bằng chứng test:** chưa có bảng ví dụ biên và expected độc lập.

Review có thể phát hiện các điểm trên mà không chạy chương trình. Một số điểm là defect chắc chắn khi đối chiếu quy tắc; một số là câu hỏi cần làm rõ với nghiệp vụ trước khi kết luận.

### 13.4. Chuyển review finding thành test condition

| Finding/câu hỏi | Test condition sau khi làm rõ |
|---|---|
| Giá trị đúng ngưỡng | 499.999 bị từ chối; 500.000 và 500.001 được chấp nhận nếu điều kiện khác đúng. |
| Đã dùng hết lượt | Khách có 0 lượt đã dùng được chấp nhận; khách đã dùng 1 lần bị từ chối. |
| Coupon hết hạn | Trước thời điểm hết hạn được chấp nhận; tại/sau thời điểm hết hạn theo quy tắc đã chốt bị từ chối. |
| Tiền và rounding | Kết quả giảm giá đúng theo đơn vị và quy tắc làm tròn được duyệt. |
| Hai request đồng thời | Không vượt giới hạn một lần dùng cho cùng khách. |
| Từ chối | Không thay tổng tiền, không tăng usage count, không phát event áp mã thành công. |

Sau review, nhóm vẫn cần kiểm thử động để xác nhận implementation và các hiệu ứng khi chạy thực tế.

## 14. Những giới hạn của kiểm thử tĩnh

Kiểm thử tĩnh rất hữu ích nhưng không thể chứng minh toàn bộ chất lượng của hệ thống.

### 14.1. Không quan sát trực tiếp hành vi runtime

Static analysis không thể tự xác nhận:
- Thời gian phản hồi thực tế dưới tải.
- Hệ thống có timeout khi mạng chậm.
- Callback thực tế đến đúng thứ tự hay không.
- UI có dễ sử dụng với người thật.
- Cấu hình production có đúng như giả định.
- Tương tác giữa dịch vụ có tạo state nhất quán khi sự cố xảy ra.

Cần test động, UAT, performance/reliability test và quan sát vận hành phù hợp.

### 14.2. Phụ thuộc chất lượng quy tắc và công cụ

- Rule set không bao phủ mọi loại defect.
- Công cụ có thể không hiểu framework hoặc pattern đặc thù.
- Dynamic language hoặc reflection làm phân tích khó hơn.
- Phân tích luồng có thể tạo false positive.
- Logic nghiệp vụ thường cần người xác nhận.
- Cấu hình scan sai có thể bỏ qua file hoặc dependency quan trọng.

### 14.3. Review có thể bỏ sót do con người

Reviewer có thể mệt, thiếu bối cảnh, bị neo vào ý kiến đầu tiên hoặc chỉ tập trung style mà bỏ qua logic. Review quá dài hoặc quá nhiều file cùng lúc làm giảm chất lượng chú ý.

Cải thiện bằng cách:
- Chia change set nhỏ.
- Gửi context và mục tiêu rõ.
- Có checklist theo rủi ro.
- Giới hạn thời lượng review hợp lý.
- Mời đúng chuyên gia cho vùng nhạy cảm.
- Không coi số comment là thước đo chất lượng review.

### 14.4. Không thể kết luận “không có defect” chỉ vì không có cảnh báo

Không có cảnh báo có thể nghĩa là:
- Không có vấn đề thuộc phạm vi rule.
- Tool chưa phân tích được file.
- Rule chưa được bật.
- Baseline/suppression che cảnh báo.
- Defect thuộc logic nghiệp vụ mà tool không hiểu.

Kết luận chính xác hơn là: **“Các kiểm tra tĩnh đã cấu hình hoàn tất trên phạm vi và phiên bản nêu rõ, không có cảnh báo chưa xử lý thuộc ngưỡng đã định.”** Điều này không đồng nghĩa không còn defect.

## 15. Bài thực hành: tìm vấn đề trước khi chạy chương trình

### Bối cảnh

Một nhóm chuẩn bị triển khai API cập nhật hồ sơ khách hàng. Tài liệu và code được đưa ra review:

**Yêu cầu:**
- Người dùng có thể cập nhật tên hiển thị và số điện thoại của chính mình.
- Nhân viên hỗ trợ có thể cập nhật hồ sơ khi được cấp quyền.
- Hệ thống phải ghi lịch sử thay đổi.
- “Cập nhật nhanh chóng và an toàn.”

**Code minh họa:**

~~~ts
function updateProfile(user, targetUserId, input) {
  const profile = db.findProfile(targetUserId);

  if (profile) {
    profile.displayName = input.displayName;
    profile.phone = input.phone;
    db.save(profile);
    logger.info("Updated profile", {
      userId: targetUserId,
      phone: input.phone
    });
    return { status: "success" };
  }

  return { status: "not_found" };
}
~~~

### 15.1. Nhiệm vụ

1. Chỉ ra ít nhất năm vấn đề có thể phát hiện khi review yêu cầu.
2. Chỉ ra ít nhất sáu rủi ro trong code mà không cần chạy chương trình.
3. Phân loại mỗi finding thành defect đã rõ hay câu hỏi cần làm rõ.
4. Đề xuất các test condition sau khi yêu cầu được làm rõ.
5. Nêu những vấn đề nào cần kiểm thử động để xác nhận.
6. Viết một finding theo cấu trúc: vị trí, điều kiện, vấn đề, tác động, đề xuất.
7. Đề xuất quality gate tĩnh phù hợp trước khi merge.

### 15.2. Gợi ý phân tích

**Vấn đề yêu cầu:**
- “Nhanh chóng” chưa có ngưỡng, tải và phép đo.
- “An toàn” chưa xác định policy, role, audit và dữ liệu nhạy cảm.
- Chưa rõ nhân viên hỗ trợ cần quyền nào, có giới hạn tenant/đơn vị không.
- Chưa định nghĩa cập nhật một phần khi chỉ gửi một trường.
- Chưa rõ số điện thoại cần xác thực hoặc xác minh không.
- Chưa định nghĩa lịch sử thay đổi lưu trường nào và ai được đọc.
- Chưa có expected khi target user không tồn tại hoặc người gọi không có quyền.

**Rủi ro code:**
- Không thấy kiểm tra user có hợp lệ.
- Không thấy xác thực quyền sở hữu hoặc quyền hỗ trợ trước khi cập nhật.
- Không kiểm tra input hoặc trường bắt buộc.
- Không có validation format số điện thoại.
- Log số điện thoại có thể làm lộ dữ liệu cá nhân.
- Không thấy ghi audit history dù yêu cầu bắt buộc.
- Trả success ngay sau save nhưng chưa thể hiện xử lý lỗi persistence.
- Có thể ghi đè trường bằng undefined khi input thiếu.
- Không có concurrency/version check nếu hai lần cập nhật đồng thời.
- Không thể hiện kiểm soát dữ liệu theo tenant.

Một số finding là **rủi ro dựa trên đoạn code được cung cấp**, không khẳng định toàn hệ thống chắc chắn thiếu kiểm soát. Có thể các kiểm tra nằm ở middleware hoặc repository; reviewer cần kiểm tra ranh giới và contract trước khi kết luận.

**Test condition sau khi làm rõ:**
- Người dùng cập nhật hồ sơ của chính mình.
- Người dùng A cố cập nhật hồ sơ B.
- Nhân viên có quyền và không có quyền.
- Target không tồn tại.
- Input thiếu/sai định dạng.
- Cập nhật một phần và cập nhật đồng thời.
- Audit history ghi đúng actor/field/time.
- Log không chứa dữ liệu nhạy cảm không được phép.
- Persistence lỗi thì output/state không báo thành công giả.

**Cần kiểm thử động:** authorization qua API, state database, xử lý lỗi khi save, concurrency, logging/audit, performance và kiểm tra dữ liệu thật trong môi trường thử.

**Finding mẫu:**

~~~text
ID: STATIC-SEC-01
Vị trí: updateProfile(), trước db.save(profile)
Loại: Thiếu kiểm soát truy cập (cần xác minh middleware/guard)
Điều kiện: Người dùng A gửi targetUserId của người dùng B
Vấn đề: Đoạn code không thể hiện kiểm tra quyền sở hữu hoặc quyền hỗ trợ
Tác động: Có nguy cơ sửa hồ sơ người khác nếu không có kiểm soát ở tầng trước
Bằng chứng: Đoạn code và contract API được review
Đề xuất: Xác định ranh giới authorization; bảo đảm policy được thực thi và có test cho cả cho phép/từ chối
Trạng thái: Open – chờ xác minh guard/middleware
~~~

**Quality gate tĩnh mẫu:**
- Type/lint và quy tắc code cơ bản đạt.
- Không có secret được commit.
- Không có cảnh báo bảo mật nghiêm trọng chưa được xử lý/chấp nhận hợp lệ.
- Pull request được review theo policy.
- Các finding về authorization, logging dữ liệu nhạy cảm và audit có owner/decision.
- Báo cáo scan lưu kèm commit/build và phạm vi.

### Câu hỏi tự kiểm tra

1. Kiểm thử tĩnh khác kiểm thử động ở đặc điểm cốt lõi nào?
2. Vì sao review yêu cầu có thể ngăn lỗi trước khi code được viết?
3. Nêu bốn dạng vấn đề trong thiết kế có thể phát hiện tĩnh.
4. Static analysis có thể phát hiện những vấn đề nào trong mã nguồn?
5. Phân biệt false positive và false negative trong static analysis.
6. Khi nào nên dùng walkthrough, technical review hoặc inspection?
7. Vì sao không thể kết luận không có defect chỉ vì scanner không báo cảnh báo?
8. Tại sao review test case cũng là một phần của kiểm thử tĩnh?
9. Một cảnh báo SAST có phải luôn là lỗ hổng khai thác được không?
10. Những vấn đề nào vẫn cần kiểm thử động dù đã review và scan?

**Định hướng trả lời:** (1) Static không thực thi chương trình cần kiểm; dynamic thực thi và quan sát hành vi. (2) Làm rõ expected, ngoại lệ và mâu thuẫn trước khi chúng lan sang code/test. (3) State thiếu, contract mâu thuẫn, dữ liệu/invariant sai, thiết kế khó quan sát hoặc khó kiểm. (4) Syntax/type, null, dead code, logic pattern, resource handling và một số rủi ro security. (5) False positive là cảnh báo không áp dụng; false negative là bỏ sót vấn đề thật. (6) Chọn theo mục tiêu, rủi ro, quy mô và mức chính thức. (7) Tool chỉ kiểm phạm vi rule và file được cấu hình; logic/runtime có thể nằm ngoài phạm vi. (8) Test case là sản phẩm công việc có thể chứa expected sai, thiếu precondition hoặc assertion yếu. (9) Không; cần xác minh điều kiện, đường khai thác và ngữ cảnh. (10) Runtime, tích hợp, concurrency, performance, UX, cấu hình và side effect.

## 16. Checklist kiểm thử tĩnh trước khi chuyển sang thực thi

- [ ] Yêu cầu có rõ, đầy đủ, nhất quán và kiểm chứng được?
- [ ] Acceptance criteria có ví dụ, biên và ngoại lệ quan trọng?
- [ ] Thiết kế có mô tả state transition, dependency, timeout và retry?
- [ ] API/data contract có version, error semantics và quyền rõ?
- [ ] Invariant dữ liệu và migration có được review?
- [ ] Code đã được review theo rủi ro, không chỉ format?
- [ ] Static analysis chạy trên đúng phạm vi/commit và cấu hình phù hợp?
- [ ] Finding được phân loại, xác minh và có owner?
- [ ] False positive/suppression có lý do, người phê duyệt và phạm vi?
- [ ] Test plan, test case và test oracle có được review?
- [ ] Test data/script có thể chạy an toàn, cô lập và cleanup?
- [ ] Các rủi ro cần kiểm thử động đã được chuyển thành test condition?
- [ ] Giới hạn của review/công cụ đã được ghi rõ?
- [ ] Có bằng chứng và liên kết tới phiên bản sản phẩm công việc?

---

**Ghi nhớ:** Kiểm thử tĩnh giúp phát hiện vấn đề trước khi thực thi chương trình bằng cách review yêu cầu, thiết kế, mã nguồn, cấu hình và sản phẩm kiểm thử; phân tích tự động bổ sung khả năng tìm quy tắc và mẫu lỗi ở quy mô lớn. Nó đặc biệt hữu ích với sự mơ hồ, mâu thuẫn, thiếu trường hợp, lỗi cấu trúc, một số lỗi luồng và rủi ro bảo mật. Tuy nhiên, cảnh báo cần được xác minh, công cụ có giới hạn và review có thể bỏ sót. **Kết hợp kiểm thử tĩnh với kiểm thử động theo rủi ro** mới tạo được bằng chứng đáng tin về cả sản phẩm công việc lẫn hành vi khi hệ thống chạy.
