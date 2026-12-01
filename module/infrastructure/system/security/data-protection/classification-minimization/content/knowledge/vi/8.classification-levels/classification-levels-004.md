# Restricted: Mức phân loại dữ liệu hạn chế truy cập cao

> **Chương:** Phân loại mức độ  
> **Phạm vi:** Phân loại và tối thiểu hóa dữ liệu xuyên suốt việc kiểm kê, xác định mục đích, gắn nhãn, thu thập, xử lý, chia sẻ, masking, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa của **Restricted** trong một hệ thống phân loại thông tin và lý do mức này thường yêu cầu bảo vệ nghiêm ngặt.
2. Phân biệt **mức nhạy cảm** với **loại dữ liệu**, **mục đích xử lý**, **căn cứ xử lý** và **quyền truy cập**.
3. Đề xuất tiêu chí phân loại dữ liệu Restricted dựa trên tác động khi lộ, bị sửa đổi hoặc bị sử dụng trái phép.
4. Thiết kế kiểm soát theo toàn bộ vòng đời: thu thập, lưu trữ, sử dụng, truyền, hiển thị, log, backup, thử nghiệm, lưu giữ và xóa.
5. Áp dụng nguyên tắc **need-to-know**, quyền tối thiểu, giới hạn mục đích, masking và hạn chế sao chép ở ranh giới API/service.
6. Xây dựng metadata, quy trình rà soát, kiểm thử và bằng chứng để chứng minh dữ liệu Restricted được xử lý đúng chính sách.
7. Phân tích tình huống khi dữ liệu nhạy cảm đi qua nhiều thành phần, xác định lỗi và đề xuất cách khắc phục có thể kiểm chứng.

## 1. Restricted là gì?

Trong nhiều hệ thống phân loại nội bộ, **Restricted** (hạn chế nghiêm ngặt) chỉ nhóm thông tin mà việc **truy cập, tiết lộ, thay đổi hoặc sử dụng trái phép** có thể gây ảnh hưởng lớn đến cá nhân, tổ chức hoặc hệ thống; vì vậy việc xử lý cần có **mục đích rõ ràng, quyền truy cập chặt chẽ và kiểm soát bổ sung**.

Các nhãn thường gặp trong một mô hình minh họa gồm:

```text
Public < Internal < Confidential < Restricted
```

Dấu `<` ở đây chỉ **thứ tự tăng dần về mức hạn chế trong ví dụ**, không phải một chuẩn bắt buộc. Có tổ chức dùng `Highly Confidential`, `Secret`, `Critical` hoặc các bậc khác. **Không có quy tắc phổ quát rằng Restricted phải là mức cao nhất**, cũng không có danh mục trường Restricted áp dụng giống nhau cho mọi doanh nghiệp.

Điều quan trọng là **định nghĩa mức, tiêu chí xếp loại và các kiểm soát có thể kiểm tra** trong chính sách của tổ chức. Nhãn Restricted không tự mã hóa dữ liệu, không tự cấp/từ chối truy cập và không tự xác định thời hạn lưu.

### 1.1. Ví dụ có thể thuộc mức Restricted

Các ví dụ phụ thuộc vào bối cảnh, quy định và tác động thực tế:

- Khóa riêng dùng để ký hoặc giải mã, khóa bí mật/credential có đặc quyền cao, recovery secret và tài liệu truy cập hệ thống trọng yếu.
- Dữ liệu xác minh danh tính hoặc tài liệu định danh nhạy cảm, đặc biệt khi gắn với đầy đủ thông tin cá nhân và có khả năng bị lạm dụng.
- Một số thông tin sức khỏe, sinh trắc học, tài chính cá nhân hoặc thông tin của nhóm đối tượng dễ bị tổn thương khi chính sách đánh giá tác động cao.
- Bộ dữ liệu kết hợp có khả năng định danh, theo dõi hoặc suy luận thông tin riêng tư, dù từng cột riêng lẻ có thể có mức thấp hơn.
- Dữ liệu thương mại hoặc tài sản trí tuệ đặc biệt quan trọng mà việc lộ/sửa có thể gây tổn thất nghiêm trọng.

Ví dụ ngược lại: một mã vùng chung dùng để tính phí vận chuyển thường không cần mức Restricted chỉ vì nó xuất hiện trong hệ thống khách hàng. Tuy nhiên, khi mã vùng được kết hợp với các thuộc tính và bản ghi nhận diện cụ thể, **mức rủi ro của tập dữ liệu kết hợp có thể tăng**.

## 2. Phân biệt Restricted với các thuộc tính khác

| Thuộc tính | Trả lời câu hỏi | Ví dụ | Sai lầm cần tránh |
| --- | --- | --- | --- |
| **Classification level** | Nếu bị lộ/sửa/dùng sai, mức tác động ra sao? | `restricted` | Coi nhãn này là giấy phép thu thập |
| **Data category** | Nội dung thuộc loại nào? | `personal.identity.document` | Coi mọi dữ liệu cùng loại luôn có cùng mức |
| **Processing purpose** | Dữ liệu được xử lý để làm gì? | `identity_verification` | Chuyển tiếp dữ liệu cho mục đích khác |
| **Legal/policy basis** | Điều kiện nào cho phép/yêu cầu xử lý? | Tham chiếu hồ sơ đánh giá đã duyệt | Tự gán căn cứ mà chưa xác minh |
| **Access authorization** | Ai được làm gì với tài nguyên cụ thể? | Nhân viên xác minh được quyền đọc trong nhiệm vụ được giao | Role chung trở thành quyền xem tất cả |
| **Retention** | Cần giữ đến khi nào? | Quy tắc theo sự kiện, mục đích và ngoại lệ | Đặt thời hạn vô hạn chỉ vì nhãn cao |
| **Data state** | Dữ liệu ở dạng nào và nằm ở đâu? | Thô, masked, tokenized, tổng hợp, trong cache | Xem dữ liệu đã mask là tự động vô danh |

**Restricted là kết quả phân loại độ nhạy cảm/rủi ro**, không phải căn cứ pháp lý và cũng không trả lời dữ liệu có thực sự cần cho một tác vụ không. Hai câu hỏi phải được giải quyết song song:

1. **Có cần xử lý dữ liệu này để đạt mục đích đã xác định không?**
2. **Nếu cần, phải bảo vệ và giới hạn nó ở mức nào?**

Nếu dữ liệu không cần thiết, giải pháp ưu tiên là **không thu thập, không truyền hoặc loại bỏ đúng cách**; không nên xem mã hóa hay masking như lý do để tiếp tục giữ dữ liệu thừa.

## 3. Tiêu chí quyết định mức Restricted

Tổ chức cần có **quy tắc phân loại dựa trên tác động** và nguồn thông tin xác thực, thay vì chỉ tìm các tên cột như `password` hoặc `id_number`.

### 3.1. Các chiều rủi ro cần xem xét

| Chiều đánh giá | Câu hỏi | Tín hiệu gợi ý mức hạn chế cao |
| --- | --- | --- |
| **Confidentiality (bí mật)** | Lộ dữ liệu gây hại tới ai và như thế nào? | Mất quyền riêng tư nghiêm trọng, chiếm quyền, gian lận hoặc tiết lộ bí mật trọng yếu |
| **Integrity (toàn vẹn)** | Nếu dữ liệu bị sửa trái phép, hậu quả gì? | Thay đổi kết quả xác minh, quyền truy cập, danh tính hoặc quyết định quan trọng |
| **Availability (sẵn sàng)** | Nếu dữ liệu bị mất hoặc không dùng được, tác động ra sao? | Cản trở khả năng khôi phục hệ thống hoặc hoàn thành nhiệm vụ trọng yếu |
| **Khả năng liên kết/nhận diện** | Dữ liệu có thể được ghép để xác định hoặc suy luận về cá nhân không? | Nhiều thuộc tính riêng tư kết hợp thành hồ sơ chi tiết |
| **Quy mô và mức tập trung** | Bao nhiêu cá nhân/tài sản bị ảnh hưởng nếu một kho bị lộ? | Kho dữ liệu diện rộng hoặc chứa khóa truy cập có phạm vi lớn |
| **Khả năng thu hồi/khắc phục** | Có thể vô hiệu hóa/thay đổi giá trị bị lộ không? | Mẫu sinh trắc học hoặc dữ liệu không dễ thay mới |
| **Bên nhận và điều kiện áp dụng** | Có ràng buộc đặc biệt về xử lý/chia sẻ không? | Luồng chỉ dành cho một nhóm vai trò hoặc tình huống được kiểm soát |
| **Mức độ chi tiết và trạng thái** | Giá trị gốc hay kết quả dẫn xuất? | Dữ liệu nguyên bản cho phép nhận diện hoặc thao tác trái phép |

Khả năng bị tác động tới **tính toàn vẹn** có thể đặc biệt quan trọng với các bản ghi dùng để quyết định quyền truy cập hoặc xác minh danh tính. Vì vậy, phân loại không chỉ dựa trên việc “người ngoài đọc được thì có sao không”.

### 3.2. Đặt tiêu chí có thể dùng lại

Một chính sách minh họa có thể quy định:

- Khi tài sản chứa bí mật có thể cấp quyền cao hoặc khóa điều khiển hệ thống trọng yếu, chuyển để đánh giá mức hạn chế cao.
- Khi dữ liệu cá nhân bị tiết lộ có thể gây hậu quả nghiêm trọng, đánh giá Restricted theo mức ảnh hưởng và điều kiện pháp lý/chính sách.
- Khi nhiều thuộc tính được ghép lại làm tăng khả năng nhận diện hoặc lạm dụng, đánh giá **tập dữ liệu kết hợp** thay vì chỉ từng cột.
- Khi thông tin được giảm chi tiết hoặc tổng hợp, chỉ hạ mức bảo vệ **sau khi đánh giá rủi ro thực tế** và khả năng liên kết ngược.

Không nên đưa một ngưỡng định lượng cứng như “trên 1.000 bản ghi chắc chắn Restricted” vào tài liệu học khi không có chính sách riêng xác lập ngưỡng và cách đo tác động.

## 4. So sánh mức phân loại qua các tình huống

Bảng sau dùng **một mô hình phân loại ví dụ**, không đại diện cho mọi tổ chức:

| Dữ liệu | Nhãn gợi ý ban đầu | Vì sao cần đánh giá kỹ |
| --- | --- | --- |
| Trang hướng dẫn sử dụng đã công bố | Public | Có thể chia sẻ rộng theo ý định công bố |
| Sơ đồ xử lý đơn hàng không chứa bí mật | Internal hoặc Confidential | Phụ thuộc mức tiết lộ kiến trúc và nguy cơ lạm dụng |
| Email liên lạc của khách | Confidential hoặc mức khác theo chính sách | Có thể định danh, bị lạm dụng khi ghép với dữ liệu khác |
| Bản scan giấy tờ định danh của khách | Có thể Restricted | Nguy cơ gian lận và tác động nếu bị lộ hoặc bị sử dụng sai |
| Khóa riêng hoặc recovery secret có đặc quyền cao | Thường là ứng viên Restricted | Lộ hoặc thay đổi có thể dẫn tới chiếm quyền hoặc mất khả năng bảo vệ |
| Bộ dữ liệu gồm địa chỉ, lịch sử giao dịch, hồ sơ sức khỏe | Có thể Restricted | Tập hợp làm tăng mức độ riêng tư và khả năng suy luận |
| Số đơn hàng theo tháng được tổng hợp | Có thể Internal | Cần kiểm tra nhóm quá nhỏ và khả năng suy ra thông tin từ nguồn khác |
| Tokenized ID có bảng ánh xạ hoạt động | Không tự động hạ mức | Vẫn có thể liên kết hoặc khôi phục với quyền/phương tiện phù hợp |

Trong một số bối cảnh, dữ liệu thuộc loại đặc biệt theo quy định pháp luật. **Nhãn Restricted của doanh nghiệp và loại dữ liệu được điều chỉnh theo pháp luật là hai lớp khác nhau**: phải tuân thủ yêu cầu áp dụng riêng, ngay cả khi taxonomy nội bộ dùng tên nhãn khác.

## 5. Từ phân loại tới nguyên tắc tối thiểu hóa

Một hệ thống có thể phân loại đúng mọi dữ liệu mà vẫn thu thập quá mức. Mức Restricted khiến việc **giảm lượng và phạm vi dữ liệu** càng có ý nghĩa, nhưng mục đích cụ thể vẫn là điểm xuất phát.

Giả sử dịch vụ kiểm tra điều kiện độ tuổi cần đưa ra kết quả `eligible = true/false`. Trong một số quy trình được thiết kế phù hợp, các thành phần phía sau chỉ cần **kết quả xác minh**, không cần nhận ảnh giấy tờ hoặc ngày sinh chính xác. Tuy nhiên, nếu một nghĩa vụ hoặc yêu cầu kiểm toán có căn cứ đòi hỏi lưu chứng cứ, phải xác định rõ chứng cứ nào thực sự cần, ai được truy cập và lưu đến khi nào.

| Tác vụ | Dữ liệu có thể đủ | Dữ liệu tránh truyền mặc định |
| --- | --- | --- |
| Hiển thị trạng thái xác minh | Mã yêu cầu + kết quả/ trạng thái | Ảnh giấy tờ, dữ liệu sinh trắc học nguyên bản |
| Xác nhận một thao tác đặc quyền | Kết quả xác thực/ủy quyền hợp lệ | Mật khẩu, khóa riêng hoặc recovery secret trong log |
| Thống kê số hồ sơ được duyệt | Số lượng theo kỳ và nhóm đủ lớn | Hồ sơ định danh từng cá nhân |
| Điều tra lỗi xác minh | Mã tương quan, loại lỗi, thời điểm | Raw document, toàn bộ request hoặc ảnh cá nhân |
| Xuất báo cáo được phê duyệt | Chỉ trường và khoảng thời gian được phép | Bản sao toàn bộ kho chỉ vì thuận tiện |

**Kiểm soát quan trọng:** mọi trường Restricted phải liên kết được với một mục đích, điều kiện cần thiết, người nhận, hệ thống lưu và chính sách vòng đời. Không có nhu cầu nghiệp vụ phù hợp thì cần loại bỏ việc xử lý hoặc chuyển sang đánh giá riêng.

## 6. Ma trận chính sách cho dữ liệu Restricted

Một chính sách hữu ích trả lời rõ **được phép làm gì**, **với điều kiện nào** và **ai chịu trách nhiệm**.

| Hoạt động | Kiểm soát tham khảo | Bằng chứng có thể kiểm tra |
| --- | --- | --- |
| Thu thập | Chỉ nhập trường cần thiết, điều kiện kích hoạt rõ, validation tại server | API schema, form, ma trận trường và mục đích |
| Lưu trữ | Quyền tối thiểu, mã hóa phù hợp, quản lý khóa/bí mật riêng, theo dõi truy cập | Cấu hình dữ liệu, quyền, thông tin khóa và audit |
| Truy vấn | Authorization theo bản ghi/tác vụ, projection chọn trường | Kiểm thử truy cập khác tenant, truy vấn và DTO |
| Hiển thị | Mặc định rút gọn/che giá trị khi người dùng chỉ cần nhận diện một phần | Kiểm thử UI và API response |
| Chia sẻ nội bộ | Need-to-know, hợp đồng dữ liệu, người nhận có mục đích | ACL, chính sách dịch vụ và dữ liệu truyền thực tế |
| Chia sẻ ra ngoài | Thẩm định đích nhận, tập trường, căn cứ và điều kiện sử dụng | Quy trình duyệt và hợp đồng API |
| Log/trace/metrics | Không ghi payload thô hoặc secret, dùng schema log | Kiểm tra log từ cả đường thành công và lỗi |
| Cache/session/event | Giảm trường, giới hạn TTL, replication và người nhận | Kiểm tra message/cache schema, retention |
| Dữ liệu test | Ưu tiên dữ liệu tổng hợp hoặc giả lập, không tự copy production | Quy trình cấp dữ liệu test, kiểm tra artifact |
| Backup/restore | Quyền, mã hóa, vòng đời, kiểm tra truy cập và xử lý sau restore | Cấu hình backup, lịch giữ và diễn tập khôi phục |
| Retention/xóa | Có mốc hết hạn và ngoại lệ được duyệt, kiểm tra bản sao | Job evidence, báo cáo sai lệch và dấu vết quyết định |

Không có kiểm soát kỹ thuật nào thay thế được bước quyết định rằng **có nên giữ dữ liệu ở nơi đó hay không**.

## 7. Đăng ký Restricted trong inventory

Metadata cho tài sản Restricted cần phục vụ đánh giá, automation và audit. Một bản ghi có thể gồm:

| Metadata | Câu hỏi | Ví dụ |
| --- | --- | --- |
| `asset_id` | Dữ liệu ở đâu, trong môi trường nào? | `prod/identity/verification/document_ref` |
| `data_category` | Dữ liệu thuộc loại nào? | `personal.identity.document` |
| `classification` | Mức phân loại đã xác nhận? | `restricted` |
| `classification_reason` | Vì sao mức này? | Rủi ro chiếm đoạt danh tính và tác động đến cá nhân |
| `purpose_id` | Xử lý để thực hiện việc gì? | `IDENTITY_VERIFICATION` |
| `necessary_fields` | Cần trường nào, độ chi tiết nào? | Theo hợp đồng xác minh được duyệt |
| `owner` | Ai phê duyệt nhu cầu và nhãn? | Chủ quy trình xác minh |
| `authorized_recipients` | Dịch vụ/vai trò nào có quyền nhận? | Nhóm xác minh được phân quyền |
| `storage_and_copies` | Có bao nhiêu nơi giữ, sao chép? | Kho chính, backup được kiểm soát |
| `retention_rule_ref` | Khi nào hết cần và xóa thế nào? | Tham chiếu lịch được duyệt |
| `review_state` | Nhãn đã được xác nhận chưa? | `confirmed` / `needs_review` |
| `evidence_ref` | Nguồn đánh giá và phiên bản? | Mã hồ sơ rà soát metadata |

### 7.1. Ví dụ YAML metadata

Ví dụ này là **minh họa cấu trúc**, không phải cấu hình bắt buộc của một nền tảng:

```yaml
asset_id: prod/identity/verification/document_ref
data_category: personal.identity.document
classification:
  level: restricted
  reason: high_identity_misuse_impact
  state: confirmed
  reviewed_by: identity_data_owner
processing:
  purpose_id: IDENTITY_VERIFICATION
  required_data_contract: approved_verification_fields
  recipients:
    - identity_verification_service
  purpose_review_required_on_change: true
controls:
  require_record_level_authorization: true
  restrict_raw_export: true
  redact_in_operational_logs: true
  use_synthetic_data_in_tests: true
  limit_cache_to_required_derived_results: true
lifecycle:
  retention_policy_ref: identity_verification_schedule
  review_legal_exceptions: true
  copies_inventory_required: true
```

Các giá trị này không xác định một số ngày giữ bắt buộc, căn cứ pháp lý hay thẩm quyền truy cập cụ thể. Các yếu tố đó phải được chính sách và người chịu trách nhiệm xác minh theo hệ thống thực.

## 8. Kiến trúc kiểm soát theo ranh giới xử lý

```mermaid
flowchart LR
    U[Người dùng] --> A[Ingress: schema, mục đích, quyền]
    A --> S[Service xử lý có phân quyền]
    S --> R[(Kho Restricted)]
    S --> D[Kết quả dẫn xuất tối thiểu]
    D --> C[Consumer được phép]
    S --> L[Log / trace đã loại giá trị nhạy cảm]
    R --> B[Backup: quyền, mã hóa, vòng đời]
    D --> O[Output theo hợp đồng]
```

Hệ thống phía sau nên nhận **kết quả hoặc subset dữ liệu cần thiết**, không mặc nhiên nhận đối tượng Restricted nguyên bản. Mỗi ranh giới cần một cơ chế kiểm soát thực tế: schema, authorization, data mapping, encryption, logging policy, quyền hạ tầng và lịch retention.

**Điểm dễ nhầm:** nếu một API chỉ trả dữ liệu masked nhưng service đã lưu raw request vào log, việc tối giản chưa được bảo đảm. Cần rà soát **toàn bộ dòng dữ liệu**, kể cả đường lỗi và các bản sao vô tình.

## 9. Thu thập và kiểm tra đầu vào

Một endpoint yêu cầu xác minh chỉ nên nhận các trường đúng cho quy trình đang thực hiện; trường có điều kiện chỉ cần khi trường hợp tương ứng xuất hiện.

Các kiểm soát tham khảo:

1. **Mục đích trước:** xác định bước xác minh nào cần loại dữ liệu Restricted nào, căn cứ và người nhận được duyệt.
2. **Schema allowlist:** chấp nhận tập trường được phép; từ chối hoặc xử lý rõ input ngoài hợp đồng.
3. **Kiểm tra quyền và đối tượng:** xác thực người gọi, đối tượng được thao tác và trạng thái workflow.
4. **Giới hạn upload:** định dạng, kích thước, số lượng file, thời gian tồn tại của file tạm.
5. **Không phản chiếu input:** thông báo validation không trả lại tài liệu, secret hoặc giá trị nhạy cảm.
6. **Thu thập từng giai đoạn:** chỉ yêu cầu dữ liệu khi bước nghiệp vụ thực sự cần.
7. **Đường lỗi:** kiểm soát request logging, exception handlers, middleware và file upload tạm.

Ví dụ phản hồi lỗi phù hợp:

```json
{
  "code": "INVALID_DOCUMENT_FORMAT",
  "requestRef": "REQ-DEMO-012",
  "message": "Định dạng tài liệu không được hỗ trợ"
}
```

Tránh trả nguyên body hoặc ảnh tài liệu trong `error.details`. Mã tham chiếu cũng cần được bảo vệ nếu có thể liên kết tới một hồ sơ cá nhân.

## 10. Lưu trữ, mã hóa và quản lý khóa

Với dữ liệu Restricted, thiết kế thường cần kiểm soát lưu trữ và khóa chặt hơn theo đánh giá rủi ro:

- **Mã hóa khi truyền và khi lưu** bằng cơ chế phù hợp với nền tảng, loại dữ liệu và chính sách. Phải kiểm tra đường truyền giữa service và dịch vụ quản lý lưu trữ, không chỉ từ trình duyệt tới gateway.
- **Quản lý khóa/bí mật riêng** qua công cụ và quy trình có kiểm soát, tách nhiệm vụ quản trị dữ liệu với quản trị khóa khi phù hợp. Không đặt khóa mã hóa hoặc secret trong source, Docker image, file cấu hình công khai, log hay ticket.
- **Quyền đọc/ghi tối thiểu**, có phân biệt người quản trị hạ tầng và người được phép xem nội dung dữ liệu.
- **Chính sách rotate/thu hồi** được thiết kế theo loại secret/khóa, tác động khả dụng và yêu cầu khôi phục; không đặt chu kỳ ngẫu nhiên cho mọi trường.
- **Bảo vệ bản sao và chỉ mục phụ**: cache, snapshot, search index, kho archive và bản sao đồng bộ đều cần được xem xét.
- **Audit truy cập và thay đổi** với metadata đủ để điều tra mà không chép giá trị Restricted vào log.

Mã hóa không loại bỏ yêu cầu tối thiểu hóa: service vẫn có thể giải mã để sử dụng, và dữ liệu sau giải mã có thể bị sao chép vào RAM, log hoặc payload. Các trường secret dùng để xác thực cần cơ chế xử lý chuyên biệt; ví dụ mật khẩu thông thường nên dùng giải pháp lưu xác thực có khả năng chống dò đoán phù hợp thay vì mã hóa có thể đảo ngược khi không cần giải mã.

### 10.1. Giảm bản sao trong bộ nhớ

Hạn chế việc đưa dữ liệu Restricted vào global state, session dài hạn, `toString()`, exception message, tracing baggage hoặc context được truyền sang các worker không cần. Giải phóng tham chiếu trong ứng dụng quản lý bộ nhớ **không bảo đảm xóa ngay tất cả bản sao trong RAM hoặc heap dump**; phải kết hợp API an toàn, giới hạn thời gian sống, cơ chế vùng nhớ phù hợp và hạn chế tạo bản sao ngay từ đầu.

## 11. Authorization cho dữ liệu Restricted

**Need-to-know** nghĩa là ngay cả người dùng đã xác thực và thuộc nội bộ chỉ được xem thông tin **cần để thực hiện nhiệm vụ được phép**.

Có thể triển khai nhiều lớp:

| Lớp | Quyết định |
| --- | --- |
| Xác thực | Ai đang yêu cầu? Thông tin xác thực có đáng tin? |
| RBAC | Vai trò hiện tại có khả năng thực hiện thao tác không? |
| ABAC/context | Tài nguyên, tenant, trạng thái hồ sơ, mục đích và điều kiện có phù hợp? |
| Field-level authorization | Người gọi cần xem giá trị gốc, giá trị che hay chỉ kết quả suy ra? |
| Row/resource authorization | Người gọi có quyền với bản ghi cụ thể nào? |
| Separation of duties | Có thao tác cần hai bước hoặc vai trò khác nhau để duyệt? |
| Access review | Quyền vẫn cần sau khi nhiệm vụ hoặc vị trí công việc thay đổi? |

Ví dụ: một nhân viên hỗ trợ cần biết hồ sơ “đã xác minh hay chưa”, nhưng không cần xem ảnh giấy tờ. Nhân viên xác minh được giao việc có thể được quyền xem ảnh trong phiên xử lý hợp lệ, với việc ghi nhận truy cập đúng mức. Quyền `support` chung không nên cho phép tải toàn bộ kho Restricted.

### 11.1. Truy cập khẩn cấp (*break-glass*)

Tình huống khẩn cấp có thể cần cơ chế truy cập đặc biệt nhưng phải được thiết kế trước: người có thẩm quyền, điều kiện kích hoạt, giới hạn thời gian, phạm vi tài sản, thông báo/ghi audit và kiểm tra sau sự kiện. Break-glass không nên là tài khoản dùng chung thường trực để mọi người bỏ qua kiểm soát.

## 12. API, event, export và phạm vi chia sẻ

Dữ liệu có nhãn Restricted phải được xử lý dựa trên **mục đích thực tế của bên nhận**. Không nên serialize nguyên entity hoặc gửi toàn bộ request gốc giữa các dịch vụ chỉ vì cùng mạng nội bộ.

Ví dụ một dịch vụ thông báo chỉ cần:

```json
{
  "verificationRef": "VERIFY-DEMO-001",
  "status": "APPROVED",
  "completedAt": "2026-01-01T10:00:00Z"
}
```

Tập này có thể đủ để thông báo một kết quả, trong khi ảnh giấy tờ, thông tin định danh và dữ liệu xác minh nguyên bản vẫn được quản lý riêng. Cần đánh giá quyền và nguy cơ liên kết đối với `verificationRef`; mã tham chiếu không đương nhiên ẩn danh.

### 12.1. Event bất đồng bộ cũng là bản sao

Bản event có thể tồn tại ở broker, retry, dead-letter queue, consumer storage và hệ thống replay. Nếu sự kiện chỉ thông báo trạng thái, tránh đưa raw document hoặc secret vào payload.

- Có schema/contract riêng cho event, field allowlist và versioning.
- Xác định consumer nào cần trường nào.
- Giới hạn TTL và quyền với message, retry và DLQ.
- Không đưa giá trị Restricted vào message headers hay tracing baggage.
- Kiểm tra dữ liệu sau khi consumer lưu hoặc export tiếp.
- Khi thêm consumer mới, đánh giá mục đích và quyền dù schema event không đổi.

### 12.2. Chia sẻ ra ngoài tổ chức

Cần xác định nguồn cho phép, mục đích, người nhận, loại dữ liệu, kênh truyền, biện pháp bảo vệ, điều kiện tiếp tục chia sẻ và thời hạn giữ. Một đối tác vận hành nghiệp vụ có thể cần một phần dữ liệu; điều đó không đồng nghĩa họ được dùng toàn bộ dữ liệu Restricted cho hoạt động khác.

Không dùng một bảng `authorizedPartners` chung làm bằng chứng rằng **mọi đối tác** có thể nhận **mọi trường Restricted**. Phải có chính sách theo tác vụ và đúng tập dữ liệu.

## 13. Masking, tokenization và dữ liệu dẫn xuất

Masking có ích khi người dùng chỉ cần một phần thông tin, nhưng phải hiểu rõ vị trí áp dụng và giới hạn.

| Kỹ thuật | Ví dụ | Cần nhớ |
| --- | --- | --- |
| **Display masking** | `******1234` trên giao diện | Chỉ bảo vệ phần hiển thị; API hoặc kho dữ liệu có thể vẫn giữ giá trị gốc |
| **Field redaction** | Loại bỏ field khỏi payload hoặc log | Giảm khả năng dữ liệu đi tới bên không cần |
| **Tokenization** | Thay giá trị bằng token có bảng ánh xạ | Có thể tái liên kết/khôi phục; token không mặc nhiên vô danh |
| **Hashing** | Dùng hàm băm cho nhu cầu phù hợp | Rủi ro liên kết/dò đoán tùy miền dữ liệu, salt, thiết kế và ngữ cảnh |
| **Aggregation** | Tổng hợp số lượng theo nhóm | Nhóm nhỏ hoặc kết hợp nguồn vẫn có thể suy ra thông tin |
| **Access-controlled reveal** | Chỉ một workflow được mở giá trị thô | Cần kiểm tra quyền, mục đích, thời hạn và audit |

Nên **loại bỏ trường khỏi đường xử lý** nếu thành phần không cần nó. Nếu trường cần cho một bước có thẩm quyền, có thể giữ trong phạm vi đó với kiểm soát phù hợp, đồng thời chỉ chuyển **kết quả dẫn xuất** cho bước sau.

Không tự hạ nhãn Restricted sau một phép biến đổi mà chưa đánh giá khả năng định danh, liên kết, tái tạo hoặc tác động nếu dữ liệu dẫn xuất bị lộ.

## 14. Log, trace, metrics và xử lý lỗi

Nhiều sự cố xảy ra vì dữ liệu Restricted đã được bảo vệ ở database nhưng bị đưa ra các luồng quan sát hệ thống.

| Nguồn | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Application log | `log(request)`, `log(entity)` ghi nguyên thông tin | Log có schema allowlist, không chép dữ liệu gốc |
| Gateway/proxy | URL/query/header chứa dữ liệu nhạy cảm | Tránh đưa bí mật vào URL, giới hạn capture |
| Tracing/APM | Span attribute, baggage hoặc request body | Loại field Restricted trước khi gửi; hạn chế cấu hình tự thu |
| Error tracking | Exception có ảnh/secret/giá trị đầu vào | Mã lỗi và correlation ID; tránh message chứa dữ liệu thô |
| Metrics | User ID, email, số hồ sơ làm label | Nhãn tổng hợp/phân loại phù hợp, tránh rò rỉ và cardinality quá cao |
| Audit | Lưu bản sao giao dịch để chứng minh có truy cập | Lưu metadata hành động, đối tượng và quyết định ở mức cần thiết |
| Heap dump/crash report | Chứa giá trị đang ở RAM | Hạn chế tạo, bảo vệ kho, quyền đọc, lịch xóa |
| Debug tạm thời | Bật raw logging rồi quên tắt | Có quyền duyệt, thời điểm hết hạn và kiểm tra sau sự cố |

Ví dụ log chẩn đoán ít dữ liệu hơn:

```json
{
  "event": "verification.process.failed",
  "correlationId": "CORR-DEMO-014",
  "errorCategory": "UPSTREAM_TIMEOUT",
  "requestType": "DOCUMENT_CHECK",
  "retryable": true
}
```

Ngay cả `correlationId` vẫn cần được quản lý phù hợp nếu có thể truy tìm hồ sơ nguồn. Tránh ghi số định danh, ảnh hoặc dữ liệu sinh trắc học vào log “để hỗ trợ debug”.

**Nguyên tắc quan trọng:** che dữ liệu chỉ ở giao diện xem log là quá muộn nếu collector và hệ thống bên thứ ba đã nhận giá trị gốc. Kiểm soát tối ưu ở **điểm phát log hoặc trước khi dữ liệu rời vùng xử lý được phép**.

## 15. Cache, session, backup và môi trường test

### 15.1. Cache và session

Để một dịch vụ hiển thị kết quả xác minh, cache có thể chỉ cần `verificationRef`, `status` và thời hạn hiệu lực. Không mặc nhiên cache ảnh giấy tờ hoặc toàn bộ `IdentityRecord`.

Cần xác minh: cache key có chứa giá trị cá nhân không, quyền truy cập theo tenant/bản ghi, TTL, replication, persistence, invalidation khi quyền thay đổi và việc phục hồi từ snapshot.

### 15.2. Backup và phục hồi

Backup Restricted cần có **quyền quản trị tách biệt phù hợp, bảo vệ khóa, mã hóa, kiểm tra phục hồi, thời hạn lưu và xử lý các bản sao ngoại tuyến**. Một tài khoản quản trị backup không mặc nhiên nên được phép xem nội dung từng hồ sơ.

Khi dữ liệu chính bị xóa, backup bất biến có thể không xóa từng record ngay lập tức. Phải có vòng đời và quy trình bảo đảm **dữ liệu quá hạn hoặc bị hạn chế không tự quay lại sử dụng sau restore**. Không tuyên bố xóa hoàn toàn khỏi mọi bản sao nếu cơ chế thực tế chưa bảo đảm.

### 15.3. Môi trường phát triển và kiểm thử

Ưu tiên dữ liệu tổng hợp/giả lập cho các ca kiểm thử, ví dụ ảnh tài liệu giả, tên giả, mã tham chiếu demo và tình huống lỗi được thiết kế. Không tự đồng bộ dữ liệu Restricted từ production tới dev hoặc staging.

Nếu một bài kiểm thử đặc biệt thực sự cần dữ liệu thực, phải có mục đích cụ thể, phê duyệt, giảm thông tin, quyền truy cập, quy trình bảo vệ, giám sát và xóa bản sao theo lịch được duyệt. Pseudonymization/thay tên giả không tự tạo dữ liệu vô danh khi còn khóa liên kết hoặc thuộc tính nhận diện.

### 15.4. Xuất file thủ công và công cụ hỗ trợ

File CSV tải xuống, email nội bộ, ticket hỗ trợ, clipboard và screenshot có thể trở thành bản sao chứa dữ liệu Restricted. Quy trình xuất phải xác định ai được xuất, phạm vi trường, nơi lưu an toàn, thời hạn, và việc xử lý bản sao sau khi công việc kết thúc.

## 16. Retention, xóa và hạn chế xử lý

Nhãn Restricted **không phải lý do giữ dữ liệu lâu hơn**. Thời hạn phải dựa trên mục đích, điều kiện nghiệp vụ, quy định và nghĩa vụ áp dụng, ngoại lệ hợp lệ và nơi đang lưu.

Thiết kế một chính sách vòng đời cần:

1. Nhận diện bản ghi, trường dữ liệu và hệ thống chứa dữ liệu gốc/bản sao.
2. Nêu mục đích của từng bản sao và thời điểm bắt đầu tính thời hạn.
3. Xác định điều kiện kết thúc và các ngoại lệ hợp lệ, chẳng hạn một yêu cầu giữ chứng cứ được xác nhận.
4. Định nghĩa hành động tương ứng: xóa, giảm chi tiết, hạn chế quyền, hết hạn cache hoặc chuyển dạng khác theo chính sách.
5. Triển khai job hoặc workflow có kiểm soát và cơ chế phát hiện lỗi.
6. Kiểm tra kho dữ liệu phụ, event, export, log, backup và test theo khả năng kỹ thuật và quy định áp dụng.
7. Lưu bằng chứng xử lý mà không sao chép nội dung Restricted vào log kiểm toán.

Một nhóm dữ liệu Restricted có thể phải tiếp tục lưu theo nghĩa vụ hợp lệ, nhưng vẫn có thể **ngừng sử dụng cho mục đích giao dịch đã kết thúc**, hạn chế quyền và loại bỏ các bản sao không cần thiết.

## 17. Tự động gắn nhãn và lan truyền classification

Automation giúp phát hiện dữ liệu có khả năng Restricted khi bảng, API, pipeline hoặc event thay đổi, nhưng cần quy trình kiểm soát độ tin cậy và đánh giá lại.

```mermaid
flowchart TD
    A[Kiểm kê tài sản và luồng dữ liệu] --> B[Phát hiện trường nhạy cảm]
    B --> C{Đủ tín hiệu và ngữ cảnh?}
    C -->|Chưa| D[Đánh dấu needs_review, hạn chế theo rủi ro]
    C -->|Có| E[Owner xác nhận classification]
    D --> E
    E --> F[Ánh xạ chính sách theo mục đích và nơi nhận]
    F --> G[Thực thi tại API/DB/log/export/backup]
    G --> H[Đối soát và kiểm thử]
    H --> I[Schema, dữ liệu hoặc mục đích thay đổi]
    I --> B
```

### 17.1. Tín hiệu phát hiện và độ tin cậy

- Tên trường/metadata: `private_key`, `document_image`, `credential`.
- Cấu trúc dữ liệu và mẫu nội dung được quét an toàn.
- Nhãn đã được chủ dữ liệu phê duyệt trên nguồn.
- Lineage tới trường Restricted và phép biến đổi.
- Điều kiện xử lý: bộ dữ liệu kết hợp, phân quyền, nhóm người bị tác động.

Regex và phát hiện tên trường có thể gây **dương tính giả** và **âm tính giả**. Quét để phân loại cũng là hoạt động xử lý dữ liệu, do đó phải giới hạn quyền, phạm vi, mẫu và tránh lưu giá trị thô vào công cụ quét ngoài nhu cầu.

### 17.2. Quy tắc lan truyền và hạ nhãn

| Phép biến đổi | Đánh giá |
| --- | --- |
| Sao chép nguyên dữ liệu Restricted sang file/export | Duy trì yêu cầu bảo vệ tương ứng và kiểm tra nơi nhận |
| Đổi tên cột | Không làm thay đổi bản chất dữ liệu |
| Nối Restricted với bảng khác | Đánh giá rủi ro kết hợp, không tự hạ mức |
| Tokenize với bảng ánh xạ còn hoạt động | Vẫn có thể liên kết, cần kiểm soát token và mapping |
| Mask một phần | Kiểm tra giá trị còn lại và khả năng suy ra |
| Tạo cờ đã xác minh | Có thể là dạng ít chi tiết hơn; đánh giá ngữ cảnh và quyền truy hồi |
| Tổng hợp theo nhóm | Kiểm tra nhóm nhỏ và kết hợp nguồn trước khi giảm mức bảo vệ |
| Xóa field khỏi payload | Xác minh field không còn ở payload cụ thể; kiểm tra log/cache/bản sao |

Một công cụ lineage có thể không phát hiện export thủ công hoặc code tùy chỉnh. **Không thấy nhánh trong catalog không chứng minh nhánh đó không tồn tại**.

## 18. Thực thi chính sách theo mục đích và ngữ cảnh

Ví dụ pseudo policy sau chỉ minh họa **điều kiện đánh giá**; không thể chạy trực tiếp trên một sản phẩm:

```yaml
policy_id: restricted_identity_data
asset_match:
  classification: restricted
  data_category: personal.identity.document
rules:
  - operation: read_raw
    require:
      - authenticated_actor
      - authorized_verification_role
      - assigned_active_case
      - approved_processing_purpose
    audit: metadata_only
  - operation: status_lookup
    output_fields:
      - verification_ref
      - verification_status
  - operation: external_export
    require:
      - approved_recipient
      - verified_purpose_and_scope
      - field_allowlist
  - operation: operational_log
    deny_fields:
      - raw_document
      - identity_number
      - authentication_secret
  - operation: test_data
    default: synthetic
lifecycle:
  rule_ref: approved_identity_data_retention
  review_exceptions: true
```

Để hoạt động trong hệ thống thật, engine phải nhận **identity/role từ nguồn đáng tin**, có cách kiểm tra vụ việc đang được giao, đối tượng được phép và trạng thái workflow. Không tin tuyệt đối vào header `X-Purpose` do client tự đặt.

### 18.1. Hành vi khi metadata thiếu hoặc công cụ lỗi

Nếu classification chưa xác minh, policy engine không sẵn sàng hoặc request đi qua luồng chưa có enforcement, phải có chiến lược đã được phê duyệt theo rủi ro, ví dụ giới hạn các thao tác export nhạy cảm, yêu cầu duyệt hoặc trả lỗi rõ ràng. Không có một quy tắc fail-open/fail-closed phù hợp mọi hệ thống; mục tiêu là tránh **mở đường truy cập rộng ngoài dự kiến** mà vẫn xử lý đúng tác vụ thiết yếu.

## 19. Kiểm thử và bằng chứng tuân thủ

Kiểm thử nên khẳng định **hành vi thật** qua DB, service, API, logger, event và kho phụ, không chỉ kiểm tra một object có `classification=restricted`.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Nhân viên hỗ trợ xem trạng thái xác minh | Chỉ nhận status/mã tham chiếu, không nhận ảnh giấy tờ |
| Nhân viên xác minh được giao vụ việc hợp lệ | Được quyền truy cập đúng hồ sơ và đúng thời điểm, có audit đủ |
| Người thuộc tenant khác yêu cầu hồ sơ | Bị từ chối theo policy |
| API nhận field ngoài hợp đồng | Không lưu/chuyển trái phép trường thừa |
| Logger bắt exception chứa document | Log/trace không ghi giá trị Restricted |
| Service phát event trạng thái | Event không chứa raw document, secret hoặc trường khác ngoài hợp đồng |
| Cache giữ kết quả | Đúng TTL, quyền và phạm vi tenant; không lưu toàn bộ hồ sơ |
| Dữ liệu production được đề xuất cho test | Bị chặn hoặc đi qua quy trình đánh giá riêng; ưu tiên synthetic |
| Backup phục hồi bản cũ | Hệ thống áp dụng lại quy tắc xóa/hạn chế dữ liệu liên quan |
| Trường mới được thêm vào schema | Kích hoạt classification review và kiểm tra egress |
| Quyền nhân viên hết hiệu lực | Không tiếp tục đọc giá trị gốc và log kiểm tra phù hợp |

Một kiểm thử hành vi có thể mô tả:

```text
Given:
  - hồ sơ xác minh gồm dữ liệu Restricted và kết quả trạng thái
  - actor là nhân viên hỗ trợ chỉ cần xem trạng thái
When:
  - actor gọi endpoint kiểm tra trạng thái
Then:
  - response chỉ chứa verification_ref + status
  - không có raw_document, identity_number, biometric_template
  - log và trace không chứa các trường Restricted
  - endpoint dùng authorization theo đúng hồ sơ/tenant
```

Cần kiểm thử đường **thành công, validation error, timeout, retry, debug, export**. Một hệ thống có thể đạt ở response bình thường nhưng rò rỉ ở exception handler hoặc APM.

### 19.1. Chỉ số nên theo dõi

- Tỷ lệ tài sản có nhãn Restricted đã được owner xác nhận và có mục đích xử lý.
- Số đường dữ liệu Restricted chưa được đăng ký trong inventory hoặc thiếu lineage.
- Số vai trò/người dùng có quyền xem raw value, kết quả review quyền và trường hợp break-glass.
- Số API/event/export truyền trường Restricted ngoài allowlist đã được phê duyệt.
- Số log, trace, artifact CI hoặc bản sao test chứa dữ liệu không phù hợp.
- Số bản sao quá hạn retention, job xóa thất bại và ngoại lệ giữ còn mở.
- Tỷ lệ kiểm thử truy cập trái phép, field filtering và xử lý vòng đời đạt yêu cầu.

Đừng dùng chỉ số “100% trường đã gắn nhãn Restricted” làm minh chứng đủ: **nhãn đúng nhưng đường xuất, quyền và retention sai vẫn là lỗ hổng thực thi**.

## 20. Quy trình phản ứng khi phát hiện rò rỉ dữ liệu Restricted

Khi phát hiện dữ liệu Restricted xuất hiện ở nơi không phù hợp (ví dụ log collector ngoài phạm vi hoặc file CSV tải xuống), nên có quy trình xử lý rõ trách nhiệm:

1. **Xác minh sự kiện:** loại dữ liệu, mức nhạy cảm, đường phát sinh, phạm vi hệ thống và nguồn bằng chứng tối thiểu.
2. **Khoanh vùng:** ngăn tiếp tục xuất/ghi dữ liệu, thu hồi hoặc hạn chế quyền truy cập ở nơi nhận khi có thể.
3. **Đánh giá tác động:** số đối tượng, khả năng xem/tải, thời gian, nơi nhận và khả năng lạm dụng; phối hợp người có trách nhiệm chuyên môn.
4. **Xử lý bản sao:** theo quyền và khả năng thực tế, thu hồi, xóa, giảm chi tiết hoặc bảo vệ bản sao chưa thể loại bỏ ngay.
5. **Khắc phục nguyên nhân:** sửa serializer, DTO, logger, proxy, policy, quyền hoặc pipeline.
6. **Kiểm chứng:** tái hiện bằng dữ liệu giả, kiểm tra đường thành công/lỗi và các nơi có thể còn bản sao.
7. **Giải trình:** ghi kết quả, người chịu trách nhiệm và nghĩa vụ thông báo/phản ứng áp dụng nếu có, tránh chép dữ liệu gốc vào tài liệu điều tra.

Nghĩa vụ báo cáo sự cố có thể thay đổi theo pháp luật và điều kiện thực tế; không suy ra một thời hạn thông báo chung chỉ từ nhãn Restricted.

## 21. Bài tập tình huống có hướng giải

Một nền tảng cung cấp dịch vụ số yêu cầu người dùng tải tài liệu xác minh. Hệ thống gắn nhãn `restricted` cho ảnh giấy tờ và một số thông tin định danh. Nhưng API trả nguyên đối tượng `VerificationRecord` cho trang hỗ trợ; middleware ghi request/response body vào log; event `VerificationCompleted` chứa ảnh gốc; QA lấy snapshot production sang staging; backup giữ lâu hơn lịch đã phê duyệt. Nhóm phát triển cho rằng dữ liệu đã được mã hóa trong database nên các đường này an toàn.

**Yêu cầu:** Xác định vấn đề theo mục đích, nhãn, quyền, phạm vi sao chép và vòng đời. Đề xuất kiểm soát đủ cụ thể để kiểm chứng.

### 21.1. Phân tích

| Quan sát | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| Giao diện hỗ trợ nhận toàn bộ record | Dữ liệu Restricted vượt nhu cầu hiển thị | Dùng DTO trạng thái, phân quyền theo nghiệp vụ; trường thô chỉ cho workflow xác minh được phép |
| Middleware ghi body | Rò rỉ qua log, kể cả lỗi | Tắt body capture mặc định; logger allowlist, rà soát collector/APM |
| Event chứa ảnh gốc | Nhân bản vượt nhu cầu consumer | Event chỉ mang kết quả và tham chiếu phù hợp; khi cần truy vấn thêm phải kiểm tra quyền |
| Snapshot production sang staging | Bản sao nhạy cảm ở môi trường có kiểm soát khác | Dữ liệu giả/tổng hợp; kiểm soát riêng nếu bắt buộc dùng dữ liệu thật |
| Backup giữ quá lịch | Sai lệch retention và phạm vi lưu | Đối soát policy, cấu hình lifecycle, restore và ngoại lệ hợp lệ |
| Mã hóa DB được coi là đủ | Không kiểm soát dữ liệu sau giải mã | Tăng kiểm soát tại API/service/egress, truy cập, cache/log và vòng đời |

### 21.2. Thiết kế kết quả tối thiểu

Dịch vụ hỗ trợ chỉ nhận:

```json
{
  "verificationRef": "VERIFY-DEMO-001",
  "status": "REVIEW_REQUIRED",
  "updatedAt": "2026-01-01T10:00:00Z"
}
```

Nếu nhân viên xác minh cần xem tài liệu, dùng endpoint/workflow riêng có kiểm tra quyền với hồ sơ được giao, truy cập có thời hạn và audit metadata. Không chuyển raw document trong event trạng thái hoặc thông báo hỗ trợ.

### 21.3. Tiêu chí hoàn thành

- API support không còn trả trường raw identity trong đường bình thường hoặc lỗi.
- Không có dữ liệu định danh/ảnh gốc trong log, trace, event và file test xuất từ đường xử lý đã rà soát.
- Quyền xem raw document được giới hạn cho vai trò và vụ việc hợp lệ; test khác tenant bị từ chối.
- Cache, DLQ, file tạm, snapshot và backup được kiểm kê, có lịch lưu và người chịu trách nhiệm.
- Bằng chứng sau sửa gồm schema, kiểm thử, cấu hình và kết quả đối soát; không đính kèm hồ sơ thật vào ticket.

### Câu hỏi tự kiểm tra

1. Vì sao một trường dữ liệu có thể là Restricted trong hệ thống này nhưng chỉ Confidential ở hệ thống khác?
2. Dữ liệu đã mã hóa trong database có bảo đảm an toàn nếu middleware log body sau giải mã không?
3. Khi nào cần trả dữ liệu gốc, khi nào chỉ cần một cờ trạng thái?
4. Tokenization có luôn khiến dữ liệu không còn nhạy cảm không? Vì sao?
5. Nhãn Restricted có tự quyết định thời hạn giữ dữ liệu không?
6. Nếu UI mask số định danh nhưng API response vẫn gửi nguyên giá trị, kiểm soát nào bị thiếu?
7. Có thể xem một bản backup bất biến đã xóa toàn bộ dữ liệu khi xóa ở DB chính không?
8. Kết quả nào chứng minh policy thực sự được thực thi ở runtime?

## 22. Điểm ghi nhớ

**Restricted là một mức phân loại dựa trên tác động và quy tắc quản trị của tổ chức**, thường dùng cho dữ liệu cần kiểm soát nghiêm ngặt. Việc áp dụng phải có tiêu chí, chủ sở hữu và khả năng giải trình; không được suy đoán từ tên trường hoặc sao chép nguyên mức của tổ chức khác.

Để bảo vệ hiệu quả, hãy đi theo chuỗi **xác định mục đích → giới hạn trường và độ chi tiết → phân loại mức độ → cấp quyền theo nhu cầu → kiểm soát sử dụng/chia sẻ/log/bản sao → retention và xóa → kiểm thử và rà soát**. Dữ liệu Restricted thực sự được bảo vệ khi mọi đường xử lý liên quan có kiểm soát phù hợp và hệ thống không thu thập, nhân bản hoặc giữ những gì không cần thiết.

