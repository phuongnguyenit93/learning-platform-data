# Export policy theo label

## 1. Bài toán: được xem dữ liệu chưa có nghĩa được phép xuất dữ liệu

Một giảng viên có quyền xem điểm số của học viên trong lớp được phân công. Họ mở chức năng **Export CSV**, tải về toàn bộ bảng điểm, rồi chuyển file qua email cho một nhà kiểm định. Trong bản xuất còn có email cá nhân, số điện thoại, ghi chú hỗ trợ và cột định danh tài khoản mà nhà kiểm định không cần. Ứng dụng vẫn cho xuất vì tài khoản giảng viên có quyền `READ` đối với bảng điểm.

Đây là lỗi thiết kế phổ biến: **quyền đọc trong giao diện không đồng nghĩa quyền tạo bản sao có thể tải, chuyển tiếp và lưu ngoài hệ thống**. Sau khi xuất, dữ liệu có thể đi qua trình duyệt, thư mục Downloads, email, cloud drive, công cụ bảng tính, hệ thống đối tác, dịch vụ quét malware, log và bản sao lưu. Các cơ chế hạn chế truy cập áp dụng cho cơ sở dữ liệu nguồn không tự theo đến từng bản đó.

**Export policy theo label** là tập quy tắc và điểm thực thi quyết định **dữ liệu mang nhãn nào được xuất, xuất những trường/bản ghi nào, ai yêu cầu, để thực hiện mục đích gì, gửi tới đâu, ở dạng nào, trong thời hạn và dưới biện pháp bảo vệ nào**. Label là một đầu vào quan trọng, nhưng quyết định không thể chỉ dựa vào label.

Ví dụ, hai file cùng nhãn `CONFIDENTIAL` có thể có chính sách xuất khác nhau: một bản danh sách lớp được gửi cho giảng viên phụ trách để chấm bài; một file chứa hồ sơ xác minh có thể chỉ được xử lý qua luồng chuyên trách. **Nguồn dữ liệu, mục đích, loại thông tin, người nhận, quyền hạn và nghĩa vụ** quyết định các điều kiện bổ sung.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài này thuộc chương **Kiểm soát theo label** và nối các hoạt động: **kiểm kê → phân loại, gắn nhãn → xác định mục đích, phạm vi chia sẻ → tối thiểu hóa/masking → kiểm soát export → retention, xóa và quản lý log, bản sao, dữ liệu kiểm thử trong toàn vòng đời**.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt quyền `READ`, `DOWNLOAD`, `EXPORT`, `SHARE`, `BULK_EXPORT` và quyền gửi dữ liệu tới bên thứ ba.
2. Thiết kế policy export dựa trên nhãn, category tag, mục đích, owner, chủ thể, hành động, nguồn/đích và ngữ cảnh.
3. Áp dụng minimization bằng giới hạn bản ghi, cột, trang, độ hạt và các phép biến đổi trước khi xuất.
4. Thiết kế điều kiện phê duyệt, kiểm tra người nhận, expiry và kiểm soát bù trừ đối với dữ liệu nhạy cảm.
5. Đặt điểm thực thi trên cả export đồng bộ, job bất đồng bộ, API, dashboard, file share và URL tải xuống.
6. Bảo vệ dữ liệu dẫn xuất, tên tệp, metadata, log, kết quả export, backup, test và hệ thống đối tác.
7. Xây dựng metadata quyết định, audit và quy trình thu hồi/xóa khi export hết mục đích.
8. Viết ca kiểm thử bảo đảm label bị thiếu, sai, lỗi thời hoặc bị sửa trái phép không tự mở quyền.

## 2. Export là gì: không chỉ nút “Tải xuống”

**Export** là hành động tạo hoặc truyền một biểu diễn dữ liệu ra khỏi vùng xử lý/kiểm soát ban đầu, nơi người nhận có thể lưu hoặc xử lý nó theo đường khác. Phạm vi kỹ thuật phụ thuộc kiến trúc.

| Đường xuất | Ví dụ | Rủi ro riêng |
| --- | --- | --- |
| **Tải qua UI** | CSV điểm số, PDF chứng chỉ, XLSX báo cáo | Bản nằm ở thiết bị người dùng, file có metadata hoặc nội dung ẩn |
| **API trả danh sách hàng loạt** | `GET /learners/export`, GraphQL query rộng | Vượt giới hạn UI, quét toàn tenant hoặc thay tham số lọc |
| **Báo cáo theo lịch** | Job gửi spreadsheet cho nhóm vận hành | Quyền người nhận và cấu hình có thể thay đổi sau lúc lập lịch |
| **Object storage link** | URL ký sẵn tải gói dữ liệu | Link có thể bị chuyển tiếp, tồn tại đến hạn, khó thu hồi tức thời |
| **BI/dashboard export** | Tải bảng, biểu đồ, dữ liệu nền | Xuất chi tiết hơn những gì dashboard hiển thị |
| **Bulk copy/ETL** | Đẩy dữ liệu sang warehouse, file share, đối tác | Nhiều bản sao và phạm vi truy vấn rộng |
| **Email/notification attachment** | Gửi file cho người liên hệ | Khó kiểm soát bản sao và chuyển tiếp sau khi gửi |
| **Print/screenshot** | In chứng từ, chụp bảng thông tin | Có thể vượt một số kiểm soát tải file; cần quản trị theo khả năng thực tế |
| **Support/debug export** | Gói log lỗi, snapshot dữ liệu | Có thể chứa token, PII hoặc dữ liệu ngoài ticket |
| **Backup/restore/test clone** | Copy database hoặc bucket sang môi trường khác | Không phải nút export của ứng dụng nhưng vẫn là luồng sao chép phải kiểm soát |

Một số khả năng như in hoặc chụp màn hình không thể chặn tuyệt đối bằng phần mềm sau khi nội dung đã hiển thị. Vì vậy, ngoài kỹ thuật, chính sách phải quản lý **mục đích, người được xem, khối lượng dữ liệu và trách nhiệm của bên nhận**.

### 2.1. Các thao tác phải phân quyền riêng

| Hành động | Phạm vi |
| --- | --- |
| `READ_ONLINE` | Xem dữ liệu trong ứng dụng có kiểm soát |
| `DOWNLOAD_SINGLE` | Nhận bản cục bộ của một đối tượng đã được phép |
| `EXPORT_SELECTED` | Xuất trường và bản ghi được chọn |
| `EXPORT_BULK` | Xuất số lượng lớn hoặc toàn bộ tập dữ liệu |
| `EXPORT_DERIVED` | Tạo bản đã lọc, masking, tổng hợp hoặc redaction |
| `SHARE_EXTERNAL` | Cấp dữ liệu hoặc quyền nhận cho bên ngoài phạm vi tổ chức/tenant |
| `CREATE_SHARE_LINK` | Tạo đường truy cập file trong một khoảng thời gian |
| `SCHEDULE_EXPORT` | Thiết lập tác vụ tự xuất ở tương lai |
| `REEXPORT` | Xuất từ một bản sao hoặc sản phẩm dữ liệu đã dẫn xuất |

Một vai trò có quyền đọc không đương nhiên được xuất hàng loạt, và có quyền xuất để làm việc nội bộ không đương nhiên được **chia sẻ ra ngoài**. Không suy ra `EXPORT_BULK` từ việc người gọi có quyền quản trị giao diện nếu không có chính sách tương ứng.

### 2.2. Phân biệt data egress, export và share

**Data egress** là luồng dữ liệu rời khỏi một ranh giới kỹ thuật hoặc tin cậy. **Export** tập trung vào tạo/đưa dữ liệu ra dạng hoặc nơi có thể xử lý riêng. **Share** tập trung vào người nhận và phạm vi sử dụng. Một tác vụ có thể thuộc cả ba.

Ví dụ trả một bản PDF qua API cho người học là download; chuyển file đó sang dịch vụ xác minh của đối tác là external share và data egress; sao chép dữ liệu sang bucket khác trong cùng tổ chức vẫn là một luồng export/copy cần đánh giá chính sách nguồn–đích.

## 3. Label cung cấp điều gì cho quyết định export?

### 3.1. Ba lớp thông tin

Mỗi dataset/file/object nên có:

1. **Classification level:** mức độ bảo vệ như `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` theo taxonomy của tổ chức.
2. **Category tags:** loại dữ liệu như `personal_data`, `assessment_result`, `authentication_data`, `payment_record`, `identity_document`, `third_party_confidential`.
3. **Governance metadata:** owner, purpose ID, source, tenant/course, legal/contractual obligations, label state/version, retention policy và lineage.

Nhãn độ nhạy cảm chỉ trả lời một phần: *rủi ro gì khi dữ liệu bị lộ hoặc bị sửa?* Nó không thay cho câu hỏi *tại sao bên nhận cần bản này và có được phép nhận không?*

### 3.2. Taxonomy minh họa

| Nhãn | Tài sản minh họa | Ý nghĩa đối với export |
| --- | --- | --- |
| `PUBLIC` | Giáo trình đã phê duyệt công bố | Có thể phát hành trong phạm vi chính thức; quyền sửa vẫn hạn chế |
| `INTERNAL` | Bản nháp kế hoạch đào tạo | Export nội bộ theo nhiệm vụ, không mặc định được gửi khách ngoài |
| `CONFIDENTIAL` | Bảng điểm, hồ sơ hỗ trợ có PII | Phải giới hạn đối tượng, hàng/cột, mục đích, hành động và thời hạn |
| `RESTRICTED` | Tài liệu xác minh danh tính, bí mật xác thực, hồ sơ điều tra nhạy cảm | Thường cần đường xử lý riêng, hạn chế mạnh hoặc từ chối export thông thường |

Các cấp và quy tắc trên chỉ là **mẫu đào tạo**. Tổ chức phải định nghĩa taxonomy có hiệu lực, điều kiện phê duyệt và yêu cầu riêng theo luật/hợp đồng/nghiệp vụ.

### 3.3. Label không phải quyền của người gọi

Một người được phê duyệt truy cập `CONFIDENTIAL` không có quyền xem **mọi** file cùng nhãn. Ví dụ giảng viên A không được xuất bảng điểm lớp B khi họ không phụ trách lớp đó. Điểm thực thi phải xét **tenant, course, hồ sơ, role, owner, hành động và mục đích**, không chỉ đối chiếu “clearance cao hơn level”.

### 3.4. Label nguồn có thể không đủ để suy label bản xuất

Một báo cáo tổng hợp từ hồ sơ cá nhân có thể không còn định danh trực tiếp, nhưng còn nguy cơ suy luận ở nhóm nhỏ. Một bản xuất ghép nhiều nguồn lại có thể chứa dữ liệu nhạy cảm hơn từng nguồn riêng lẻ.

Do đó, **quyết định cho phép xuất** nên sử dụng label/tag của nguồn để giới hạn thao tác; **nhãn của kết quả xuất** cần được đánh giá theo nội dung thật và lineage. Không hạ nhãn của nguồn chỉ để tạo bản cho người nhận khác.

## 4. Ma trận export policy theo nhãn

Một ma trận khởi đầu:

| Nhãn nguồn | Xem trong ứng dụng | Export nội bộ | Export cho bên ngoài | Điều kiện bổ sung |
| --- | --- | --- | --- | --- |
| `PUBLIC` đã xác minh | Theo chức năng | Có thể cho phép | Có thể khi đúng bản được phép công bố | Kiểm tra version, metadata, quyền phát hành |
| `INTERNAL` | Theo nhiệm vụ | Có thể trong phạm vi được duyệt | Xem xét riêng, không dùng link public mặc định | Owner, purpose, người nhận, hạn chia sẻ |
| `CONFIDENTIAL` | Theo bản ghi/nhóm được phân công | Chỉ lượng dữ liệu cần thiết, có thể yêu cầu masking | Phê duyệt hoặc đường xử lý chuyên biệt theo chính sách | Kiểm tra category, hợp đồng, DLP, audit |
| `RESTRICTED` | Qua luồng hạn chế theo nhiệm vụ | Không mặc định; có thể dùng vùng kiểm soát riêng | Thường không qua chức năng phổ thông; cần quyết định có thẩm quyền nếu phù hợp | Phạm vi rất hẹp, bằng chứng, người nhận, expiry, kiểm soát bù trừ |
| `UNKNOWN/UNVERIFIED` | Theo quyền hạn chế để phân loại | Không tự cho export rộng | Không cho phát hành khi chưa giải quyết | Quét/review hoặc từ chối |

Lưu ý: `UNKNOWN` là **trạng thái chưa xác minh**, không phải nhãn “ít nhạy cảm”. **Không có tag nhạy cảm** và **đã chứng minh không có dữ liệu nhạy cảm** là hai điều khác nhau.

### 4.1. Quy tắc có thứ tự ưu tiên

Chỉ gắn một nhãn không đủ. Khi nhiều điều kiện cùng áp dụng, cần quy tắc ưu tiên rõ:

1. **Nghĩa vụ pháp lý/hợp đồng hoặc giới hạn bắt buộc:** không thể bị phê duyệt nội bộ tùy tiện vượt qua.
2. **Dữ liệu chưa rõ nguồn, nhãn thiếu hoặc scan không đầy đủ:** hạn chế/review.
3. **Chặn theo category nhạy cảm:** ví dụ credential hoặc token không được xuất trong báo cáo học tập.
4. **Quyền theo bản ghi/tenant và hành động:** chỉ dữ liệu thuộc phạm vi đã được cấp.
5. **Purpose và recipient:** dữ liệu này có thực sự cần cho hoạt động và bên nhận không?
6. **Minimization/transform:** chỉ xuất phần dữ liệu được phép, áp masking và tổng hợp nếu cần.
7. **Biện pháp bảo vệ bổ sung:** phê duyệt, giới hạn thời gian, link, audit, retention.

Không thiết kế logic “allow nếu một rule bất kỳ cho phép” khi có các rule chặn bắt buộc. Một bước phê duyệt đặc biệt phải mô tả **ngoại lệ nào được cho phép và trong phạm vi nào**, không biến thành cờ `approved=true` mở tất cả hành động.

### 4.2. Nhãn cao không đồng nghĩa giữ dữ liệu nhiều hơn

`RESTRICTED` thường hàm ý cần bảo vệ nghiêm ngặt hơn, **không đồng nghĩa có quyền lưu vô thời hạn**. Một bản export có nhãn cao nhưng không còn mục đích phải được xử lý theo retention thích hợp. Ngược lại, nếu một báo cáo tổng hợp có thể xuất với nhãn thấp hơn, vẫn phải xét nghĩa vụ về nguồn và việc bảo vệ dữ liệu còn được giữ ở hệ thống gốc.

## 5. Các chiều của export request

Một yêu cầu có thể được biểu diễn:

```text
ExportRequest =
  Subject + Source + RequestedRows + RequestedFields
  + Classification/Categories + Purpose + Action/Format
  + Destination/Recipient + Volume + Time/Context
  + Approval/Obligations + SourceVersion
```

### 5.1. Thuộc tính quan trọng

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Subject** | Ai yêu cầu? Đã xác thực? Vai trò, tenant, course assignment? |
| **Source** | Dataset/object nào? Owner, version, nhãn, mục đích gốc? |
| **Rows** | Bản ghi nào được phép? Có vượt tenant/lớp/khách hàng không? |
| **Fields** | Những trường nào cần? Có password hash, token, PII không cần không? |
| **Action** | Xem, tải từng file, bulk export, external share, scheduled export? |
| **Format** | CSV, XLSX, PDF, JSON, archive, API response? |
| **Purpose** | Nhu cầu cụ thể, đầu ra và căn cứ xử lý tương ứng? |
| **Recipient** | Người nhận xác minh, tổ chức nào, vai trò và quyền dùng tiếp? |
| **Destination** | Thiết bị người dùng, kho nội bộ, bucket, email hoặc bên thứ ba? |
| **Volume/frequency** | Bao nhiêu bản ghi, mỗi lần và mỗi kỳ? Có dấu hiệu trích xuất lớn bất thường? |
| **Time** | Được dùng bao lâu? Khi nào link/job/kết quả hết hạn? |
| **Approvals** | Có phê duyệt còn hiệu lực và đúng phạm vi không? |
| **Policy/source version** | Quyết định dựa trên label và bản dữ liệu nào? Có còn hiệu lực lúc tải không? |

**Mục đích phải có ý nghĩa nghiệp vụ**, không phải chuỗi chung như `internal`, `debug` hoặc `for_future_use`. Chỉ ghi `reason=analytics` không chứng minh sự cần thiết của mọi cột dữ liệu cá nhân.

### 5.2. Recipient ngoài tổ chức không giống recipient trong tổ chức

Khi dữ liệu đi tới một tổ chức khác hoặc tenant khác, cần xác định bên nhận, mục đích được phép, điều kiện chia sẻ lại, bảo vệ khi lưu và cơ chế xử lý khi hoàn tất. Một công ty có hợp đồng với nhà cung cấp **không tự cho phép gửi toàn bộ bảng dữ liệu**. Cần đánh giá phạm vi, căn cứ xử lý và nghĩa vụ phù hợp.

### 5.3. Xác minh owner và phiên bản label

Một file `version=3` có thể chứa dữ liệu khác `version=2` đã được review. Policy không nên dùng phê duyệt công bố từ phiên bản cũ để cho xuất phiên bản mới. Với dữ liệu động, cần xác định **thời điểm snapshot** hoặc cách kiểm tra lại nếu nhãn/quyền thay đổi giữa lúc yêu cầu và lúc thực thi.

## 6. Export minimization: ít hàng, ít cột, ít độ hạt

### 6.1. Giảm dữ liệu theo đúng mục đích

Giả sử `learner_records` có:

| learner_id | full_name | email | course_id | score | phone | verification_doc_ref |
| --- | --- | --- | --- | --- | --- | --- |
| L-101 | Học viên A | learner-a@example.test | C-07 | 86 | 0900000001 | DOC-01 |
| L-102 | Học viên B | learner-b@example.test | C-07 | 94 | 0900000002 | DOC-02 |

Nhà kiểm định chỉ yêu cầu **số lượng hoàn thành và điểm trung bình theo khóa trong một kỳ**. Một export hợp mục đích có thể là:

```csv
course_id,period,completed_count,average_score
C-07,2026-Q4,138,87.6
```

Số liệu minh họa không lấy từ bảng hai người bên trên. Dữ liệu tổng hợp cũng cần kiểm tra **độ lớn nhóm và khả năng suy luận**; nếu nhóm chỉ có một người, kết quả thống kê có thể làm lộ thông tin người đó.

### 6.2. Bốn phép giảm dữ liệu

| Phép xử lý | Tác dụng | Cần kiểm tra |
| --- | --- | --- |
| **Row filtering** | Chỉ xuất bản ghi thuộc phạm vi/đợt/lớp | Bộ lọc do backend ràng buộc quyền, không tin client |
| **Column projection** | Chỉ xuất cột phục vụ mục đích | Các cột ẩn, computed fields, joined tables không lộ thêm |
| **Masking/redaction** | Che hoặc loại giá trị không cần cho người nhận | Redaction phải loại dữ liệu khỏi file cuối, không chỉ che trực quan |
| **Aggregation** | Chuyển dữ liệu từng cá nhân thành số liệu nhóm | Tính đúng số liệu, nhóm nhỏ, query nhiều chiều và tái nhận diện |

Không nhất thiết một export “hợp lệ” phải chứa tất cả bốn phép xử lý. Chọn phương án **ít dữ liệu nhất mà vẫn thực hiện được mục đích hợp lệ**, với độ chính xác đủ cho tác vụ.

### 6.3. Field-level policy

Ví dụ:

| Nhóm người nhận | Trường có thể cần | Không nên gửi mặc định |
| --- | --- | --- |
| Học viên | Kết quả và chứng chỉ của chính mình | Bảng điểm mọi người khác |
| Giảng viên được phân công | ID học viên, điểm, trạng thái chấm của lớp | Hồ sơ xác minh giấy tờ nếu không thuộc nhiệm vụ |
| Nhà kiểm định | Chỉ số theo kỳ/khóa, bằng chứng được duyệt nếu cần | Email, số điện thoại, token, hồ sơ người học toàn hệ thống |
| Nhóm hỗ trợ kỹ thuật | Request ID, mã lỗi, thời điểm, trạng thái | Password, OTP, bearer token, toàn request body |
| Nhóm phân tích sản phẩm | Chỉ số tổng hợp hoặc tập dữ liệu tối thiểu được phép | Raw identity documents, credential và ghi chú không liên quan |

**Không sử dụng một DTO `UserFullExport` chung cho mọi vai trò.** Thiết kế các hợp đồng dữ liệu theo purpose, với whitelist trường được kiểm soát tại backend.

### 6.4. SQL giới hạn hàng và cột

Ví dụ với bảng điểm:

```sql
SELECT r.learner_id,
       r.course_id,
       r.score,
       r.assessment_status
FROM assessment_results AS r
WHERE r.course_id IN (:authorized_course_ids)
  AND r.term_id = :requested_term_id
  AND r.assessment_status = 'FINALIZED';
```

Trong ví dụ này, `authorized_course_ids` phải được **server tính từ quyền đã xác minh**, không lấy nguyên danh sách ID do client gửi. Câu SQL chưa thay thế các điều kiện purpose, format, người nhận, limit, retention, tài sản nguồn và quyền export. Cần phân trang/streaming có kiểm soát cho dữ liệu lớn, tránh để một truy vấn xuất không giới hạn gây quá tải hoặc rò dữ liệu ngoài phạm vi.

## 7. Kiến trúc kiểm soát export nhiều lớp

### 7.1. Các điểm quyết định và thực thi

```mermaid
flowchart LR
    USER["Người yêu cầu xuất"] --> API["Export API / identity"]
    API --> PDP["Policy decision: label + category + purpose + recipient"]
    PDP --> APPROVAL{"Cần phê duyệt?"}
    APPROVAL -->|"Có"| REVIEW["Owner / privacy / security review khi phù hợp"]
    REVIEW --> JOB["Export orchestrator"]
    APPROVAL -->|"Không"| JOB
    JOB --> QUERY["Ràng buộc row scope / field projection"]
    QUERY --> SOURCE[("Authorized source")]
    SOURCE --> TRANSFORM["Masking / redaction / aggregation"]
    TRANSFORM --> SCAN["Kiểm tra nội dung và label kết quả"]
    SCAN --> STORE[("Restricted export artifact")]
    STORE --> DELIVERY["Download/share gateway có quyền và thời hạn"]
    DELIVERY --> RECIPIENT["Người nhận xác minh"]
    API --> AUDIT[("Audit có cấu trúc")]
    JOB --> AUDIT
    DELIVERY --> AUDIT
```

Sơ đồ trình bày một mẫu khái niệm. Một số hệ thống có thể dùng batch service, warehouse, object store hoặc truyền streaming trực tiếp. Yêu cầu chung là **policy không bị bỏ qua ở nhánh export nào**, đặc biệt ở chặng tải artifact sau khi nó được tạo.

### 7.2. Những nguyên tắc kiến trúc

1. **Policy Decision Point (PDP)** đánh giá yêu cầu dựa trên thuộc tính tin cậy, trả `ALLOW`, `DENY` hoặc `REQUIRE_APPROVAL/TRANSFORM` cùng ràng buộc.
2. **Policy Enforcement Point (PEP)** thực thi quyết định trên truy vấn, thao tác tạo artifact, API tải và đường chia sẻ.
3. **Data owner/source of truth** cung cấp nhãn, purpose, metadata với phiên bản được quản trị.
4. **Identity/authorization service** cung cấp danh tính và phạm vi thực sự, không tin vai trò do client tự khai.
5. **Export worker** không được nhận quyền đọc toàn bộ rồi xuất tùy theo filter client không được xác minh.
6. **Artifact store** giữ bản xuất trong vùng giới hạn và có lifecycle rõ ràng.
7. **Audit/monitoring** ghi quyết định và kết quả, tránh sao chép nội dung nhạy cảm vào log.

**Đừng nhầm “PDP trả ALLOW” với “toàn bộ quy trình đã an toàn”.** Nếu job xuất đúng nhưng URL tải có quyền công khai, kết quả vẫn có thể lộ.

### 7.3. Fail closed và khả năng duy trì nghiệp vụ

Nếu catalog nhãn, dịch vụ policy hoặc thông tin phê duyệt không thể truy xuất, hệ thống không nên tự cho phép export nhạy cảm để “người dùng đỡ chờ”. Có thể trả `RETRY_LATER`, `NEEDS_REVIEW` hoặc từ chối theo policy; các luồng bắt buộc để vận hành cần được thiết kế sẵn cơ chế dự phòng có kiểm soát.

Một hệ thống có quy định xử lý khẩn cấp có thể sử dụng workflow `break-glass` được phê duyệt trước, giới hạn tài nguyên/thời gian và hậu kiểm. Không được mặc định mọi lỗi service là trường hợp khẩn cấp được phép xuất mọi dữ liệu.

## 8. Export đồng bộ và export bất đồng bộ

### 8.1. Export đồng bộ

Phù hợp với một số kết quả nhỏ đã được giới hạn:

1. Xác thực người gọi.
2. Xác minh quyền export cho scope cụ thể.
3. Áp row/field constraints.
4. Serialize file với xử lý an toàn theo định dạng.
5. Trả dữ liệu qua kênh bảo vệ, không log payload.
6. Ghi audit kết quả theo chính sách.

Rủi ro là response streaming có thể kéo dài trong khi role, label hoặc phạm vi thay đổi. Cần xác định **ngữ nghĩa quyền theo thời điểm**: snapshot/quyền được chốt ở đâu, điều kiện thu hồi và xử lý thay đổi nghiêm trọng giữa chừng. Tránh suy luận rằng kiểm tra một lần ở controller là đủ cho mọi trường hợp.

### 8.2. Export bất đồng bộ

Phù hợp với báo cáo lớn hoặc cần phê duyệt/chuyển đổi. Khác với export đồng bộ, nó tạo **tài sản trung gian có vòng đời riêng**.

```mermaid
sequenceDiagram
    participant U as User
    participant API as Export API
    participant P as Policy/Approval
    participant W as Export Worker
    participant S as Restricted Storage
    participant D as Download Gateway
    U->>API: Tạo export request
    API->>P: Check scope, label, purpose, recipient
    P-->>API: Quyết định và ràng buộc
    API-->>U: Job ID, trạng thái PENDING/APPROVED
    API->>W: Job kèm constraints đã ký/tra cứu an toàn
    W->>P: Kiểm tra lại quyền và label tại lúc chạy
    P-->>W: Constraints còn hiệu lực
    W->>W: Query có scope, transform, validate
    W->>S: Ghi artifact và nhãn, TTL
    W-->>API: Hoàn tất / từ chối / lỗi
    U->>D: Xin tải artifact
    D->>P: Kiểm tra quyền, recipient, expiry, revocation
    P-->>D: Cho phép hoặc từ chối
    D->>S: Lấy artifact nếu được phép
    S-->>D: Nội dung
    D-->>U: Tải qua kênh bảo vệ
```

### 8.3. Ba thời điểm cần kiểm soát

**T1 — Request:** người đề nghị có được tạo job cho dữ liệu này không?

**T2 — Execution:** khi worker chạy, quyền, nhãn, mục đích, người nhận và version có còn hợp lệ không? Kết quả có chứa dữ liệu khác lúc phê duyệt không?

**T3 — Download/share:** khi tải, chủ thể có còn quyền nhận artifact không? Link đã hết hạn, bị thu hồi hoặc object đổi nhãn chưa?

Đây là biện pháp xử lý **TOCTOU (time-of-check to time-of-use)**: quyết định được đưa ra ở một thời điểm nhưng hành động xảy ra sau. Không phải mọi biến động đều yêu cầu hủy job; phải xác định policy cho phép snapshot nào, thời hạn bao lâu và trigger nào làm vô hiệu.

### 8.4. Artifact tạm cũng cần nhãn và retention

File xuất nên có:

- `artifact_id` và `source_version/snapshot_ref`.
- Nhãn/category đã đánh giá cho kết quả.
- Owner, requester, purpose, recipient và approval reference.
- Các ràng buộc hàng/cột, định dạng, transform.
- Thời điểm tạo, hết hạn và quy tắc hủy/thu hồi.
- Danh sách sự kiện tạo, tải và xử lý xóa có kiểm soát.

Artifact đã bị xóa theo TTL không tự thu hồi bản đã tải về. Điều cần quản lý là **giới hạn bên nhận và trách nhiệm xử lý**, không hứa thu hồi tuyệt đối một bản cục bộ.

## 9. Cấu hình export policy minh họa

### 9.1. Schema chính sách

```yaml
export_policy:
  policy_id: DATA-EXPORT-LABEL-V1
  version: "1"
  owner: data-governance
  default_decision: DENY
  prerequisites:
    - authenticated_subject
    - authorized_export_action
    - verified_source_label
    - permitted_purpose
    - validated_recipient_and_destination
    - current_policy_version
  restricted_categories:
    authentication_secret:
      standard_export: DENY
      approved_path: security_incident_evidence_workflow
    identity_document:
      standard_export: DENY
      approved_path: restricted_verification_workflow
  labels:
    PUBLIC:
      external_export: REQUIRE_PUBLICATION_APPROVAL
      constraints: [approved_version_only, sanitize_metadata]
    INTERNAL:
      internal_export: ALLOW_WITH_SCOPE
      external_export: REQUIRE_OWNER_REVIEW
      constraints: [minimal_fields, time_bounded_share]
    CONFIDENTIAL:
      internal_export: REQUIRE_PURPOSE_AND_SCOPE
      external_export: REQUIRE_PRIVACY_AND_OWNER_REVIEW
      constraints:
        - row_level_scope
        - field_allowlist
        - minimize_or_mask
        - recipient_specific_access
        - artifact_expiry
        - audit
    RESTRICTED:
      standard_export: DENY
      alternate_path: APPROVED_RESTRICTED_WORKFLOW
      constraints: [case_specific_scope, restricted_delivery, audit]
  unknown_label: RESTRICT_AND_REVIEW
  partial_scan: RESTRICT_AND_REVIEW
  scheduled_job_revalidation: REQUIRED
  artifact_download_revalidation: REQUIRED
  artifact_retention_ref: export-artifact-lifecycle
```

Đây là **cấu hình giả lập** về ý định chính sách, không phải file có thể đưa trực tiếp vào AWS IAM, Azure, GCP hay hệ thống khác. Muốn áp dụng, phải định nghĩa chính xác các hành động `REQUIRE_*`, tích hợp PDP/PEP, mô hình phê duyệt và ràng buộc xuất thực tế. Không dùng nhãn `PUBLIC` chỉ vì người tạo tự gắn tag.

### 9.2. Một yêu cầu export

```json
{
  "source": {
    "datasetId": "assessment-results",
    "snapshotRef": "term-2026-Q4-approved"
  },
  "action": "EXPORT_DERIVED",
  "purposeId": "external_course_completion_review",
  "selectedFields": [
    "course_id",
    "term_id",
    "completed_count"
  ],
  "requestedRecipientRef": "approved-auditor-org-01",
  "destinationType": "managed_external_portal",
  "format": "CSV",
  "requestedExpiry": "2026-12-15",
  "requestRef": "EXPORT-REQ-0142"
}
```

Các tham số người dùng cung cấp chỉ là **đề nghị**. Server phải xác định danh tính thật từ phiên, quyền theo dataset, mục đích, người nhận, nguồn label và hạn tối đa theo policy; không tin `selectedFields` hoặc `requestedExpiry` nếu vượt quyền.

### 9.3. Kết quả quyết định

```json
{
  "requestRef": "EXPORT-REQ-0142",
  "decision": "ALLOW_WITH_CONSTRAINTS",
  "policyVersion": "DATA-EXPORT-LABEL-V1:1",
  "authorizedSourceRef": "assessment-results",
  "authorizedProjection": [
    "course_id",
    "term_id",
    "completed_count"
  ],
  "rowScopeRef": "approved-external-review-scope",
  "minimumGroupSizePolicyRef": "aggregation-disclosure-control",
  "recipientRef": "approved-auditor-org-01",
  "artifactProtection": "CONFIDENTIAL_REVIEW",
  "delivery": "recipient_specific_portal",
  "artifactRetentionRef": "export-artifact-lifecycle",
  "auditRef": "EXPAUD-0142"
}
```

Kết quả trên là ví dụ **sau khi các điều kiện đã được kiểm tra**; không được để client tự tạo `rowScopeRef` hoặc `authorizedProjection` rồi dùng trực tiếp. Một quyết định `ALLOW_WITH_CONSTRAINTS` chỉ có ý nghĩa nếu worker và download gateway thực thi toàn bộ constraints.

## 10. Mã giả và Java minh họa điểm kiểm soát

### 10.1. Pseudocode từ yêu cầu tới artifact

```text
function requestExport(authenticatedActor, requestedExport):
    source = loadSourceFromTrustedCatalog(requestedExport.sourceId)
    if source is UNKNOWN or source.labelState != VERIFIED:
        return REQUIRE_REVIEW

    actorScope = loadAuthorizedScope(authenticatedActor, source)
    if actorScope.isEmpty:
        return DENY

    purpose = validatePurposeForActorAndSource(
        authenticatedActor, source, requestedExport.purposeId
    )
    recipient = verifyRecipientAndDestination(
        requestedExport.recipientRef, requestedExport.destination
    )
    if purpose is INVALID or recipient is INVALID:
        return DENY

    proposedFields = intersect(
        requestedExport.requestedFields,
        allowedFieldsForPurpose(source, purpose)
    )
    if proposedFields is EMPTY:
        return DENY

    decision = policy.evaluate(
        actor=authenticatedActor,
        source=source,
        action=EXPORT,
        purpose=purpose,
        recipient=recipient,
        authorizedRowScope=actorScope,
        fields=proposedFields
    )
    if decision == DENY:
        return DENY
    if decision requires approval:
        return PENDING_APPROVAL

    job = persistConstrainedExportJob(decision, source.version)
    return job.id

function executeExport(job):
    current = revalidateJobAndPolicy(job)
    if current not permitted:
        return CANCEL_OR_REVIEW
    rows = readRowsWithServerEnforcedScope(current)
    output = transformAndSerialize(rows, current.allowedFields)
    if not outputMeetsOutputControls(output, current):
        return QUARANTINE_AND_REVIEW
    artifact = storeProtectedArtifactWithLabelAndTTL(output, current)
    auditExportResultWithoutPayload(job, artifact)
    return artifact.id

function downloadExport(actor, artifactId):
    artifact = loadArtifact(artifactId)
    if not authorizeDownloadNow(actor, artifact):
        return DENY
    auditDownloadWithoutSecrets(actor, artifact)
    return controlledDelivery(artifact)
```

Điểm mấu chốt là dữ liệu xuất được **đọc bằng scope do server xác định**. Một whitelist trường không đủ nếu query vẫn cho phép đọc bản ghi của tenant khác, và bộ lọc theo tenant không đủ nếu file còn chứa token hoặc cột không được phép.

### 10.2. Java type model cho export decision

```java
import java.time.Instant;
import java.util.Set;

enum ExportDecisionType {
    DENY,
    REQUIRE_REVIEW,
    REQUIRE_APPROVAL,
    ALLOW_WITH_CONSTRAINTS
}

enum ExportAction {
    DOWNLOAD_SINGLE,
    EXPORT_SELECTED,
    EXPORT_BULK,
    SHARE_EXTERNAL
}

record ExportPrincipal(
        String subjectId,
        String tenantId,
        Set<String> roles
) {}

record ExportSource(
        String datasetId,
        String versionRef,
        String classification,
        Set<String> categories,
        String ownerId,
        boolean labelVerified
) {}

record ExportRequest(
        String sourceId,
        ExportAction action,
        String purposeId,
        Set<String> requestedFields,
        String recipientRef
) {}

record ExportConstraints(
        String rowScopeRef,
        Set<String> allowedFields,
        String recipientRef,
        Instant expiresAt,
        String exportPolicyVersion
) {}

record ExportDecision(
        ExportDecisionType type,
        ExportConstraints constraints,
        String reasonCode
) {}

interface ExportPolicyService {
    ExportDecision evaluate(
            ExportPrincipal principal,
            ExportSource source,
            ExportRequest request
    );
}
```

Đây là **mô hình interface**, không phải sản phẩm hoàn chỉnh. `rowScopeRef` phải do server gắn với filter/điều kiện được bảo vệ; `ExportPrincipal` phải từ ngữ cảnh danh tính đáng tin; downstream phải thực thi constraints. Hệ thống thật cần bảo vệ trường null, dữ liệu thay đổi, phê duyệt, token hóa kết quả và lỗi/timeout của policy engine.

### 10.3. Những điểm không được xử lý bằng UI đơn thuần

- Ẩn nút “Export” không ngăn API bị gọi trực tiếp.
- Chặn một URL ở frontend không ngăn người có quyền bucket rộng tải từ storage API.
- Dùng role `ADMIN` không thay policy cho hành động xuất dữ liệu đặc biệt.
- Kiểm tra classification ở controller nhưng không ở worker có thể gây bỏ qua quyền.
- Ngăn người nhận đổi tham số trên UI không thay validation ở backend.
- Download link được phát ra khi job tạo xong không tự bảo đảm người nhận vẫn có quyền tại thời điểm tải.

## 11. Kiểm soát kỹ thuật theo định dạng export

### 11.1. CSV và spreadsheet

CSV đơn giản nhưng có những rủi ro đặc thù:

- **CSV/Formula injection:** ô bắt đầu bằng những ký tự hoặc mẫu được phần mềm bảng tính xem là công thức có thể dẫn tới hành vi ngoài ý định khi người dùng mở file. Cần áp cơ chế xuất an toàn theo công cụ nhận và quy định tổ chức, không tin mọi giá trị từ input.
- **Delimiter/escaping/encoding:** dữ liệu chứa dấu phân cách, newline hoặc quote cần serialize đúng chuẩn, tránh tách hàng/cột sai và rò dữ liệu.
- **Header/column drift:** cột mới thêm vào schema không được tự đi vào export nhờ câu lệnh `SELECT *`.
- **Spreadsheet metadata:** tên sheet, hidden sheet, công thức, external links, comment hoặc pivot cache có thể tiết lộ thêm dữ liệu.
- **Giới hạn kích thước:** bảng tính không nên được sử dụng như cách xuất hàng triệu bản ghi không có giới hạn nếu không có phê duyệt và kiểm soát phù hợp.

**Không xem CSV escaping thông thường là biện pháp đầy đủ chống formula injection.** Phải có thiết kế xử lý ô tùy theo phần mềm đích, thói quen import và thử nghiệm với các mẫu có khả năng kích hoạt công thức. Đồng thời giữ độ chính xác dữ liệu: đổi giá trị để an toàn phải được thông báo hoặc có cách giải mã phù hợp nếu ứng dụng nghiệp vụ cần.

### 11.2. PDF

Một tài liệu PDF có thể chứa:

- Text layer dù nội dung đã bị che bằng hình chữ nhật.
- Metadata tác giả, title hoặc thông tin phần mềm.
- Attachment, annotation, form fields hoặc lớp nội dung ẩn.
- Bản xuất sai version chưa được duyệt.

Nếu policy yêu cầu **redaction**, phải loại bỏ dữ liệu ở file đầu ra thực sự và kiểm tra lại; watermark “Confidential” hoặc ảnh che trực quan không đủ. Phát bản PDF công khai phải tách khỏi bản nguồn chưa công bố.

### 11.3. JSON/API export

API dễ vô tình serialize toàn entity, làm lộ trường mới khi code thay đổi. Dùng DTO/projection với danh sách trường cho phép theo mục đích và version; kiểm tra row authorization, scope, pagination và rate/volume limits.

```json
{
  "courseId": "C-07",
  "period": "2026-Q4",
  "completedLearners": 138
}
```

Không trả cả entity `LearnerRecord` chứa email, password verifier, phone, notes và metadata xác minh chỉ để client lấy một trường `completedLearners`.

### 11.4. Archive/ZIP và file hỗn hợp

Gói ZIP có thể chứa file không được phân loại, tài liệu bị trùng, bản lỗi, credentials hoặc cấu trúc thư mục lộ thông tin. Phải kiểm tra **manifest và nội dung** trước khi cho phép phát hành nếu thuộc phạm vi được hỗ trợ. Nếu archive mã hóa hoặc không đọc được, xem như chưa xác minh và áp quy trình review.

Nhãn của gói không được thấp hơn mức bảo vệ cần thiết cho file nhạy cảm trong đó khi không tách quyền riêng được. Một file ZIP có nhãn `INTERNAL` không hợp thức hóa việc chứa giấy tờ `RESTRICTED`.

### 11.5. Biểu đồ và ảnh chụp dashboard

Bảng tổng hợp hoặc biểu đồ có thể làm lộ dữ liệu qua tooltip, underlying data, nhóm nhỏ hoặc thuộc tính metadata. Cần kiểm tra export của **dữ liệu nền** khác với export ảnh hiển thị. Nếu người dùng chỉ được xem biểu đồ tổng hợp, không nên mặc định cho họ tải toàn bảng raw data phía sau.

## 12. Kênh phân phối và kiểm soát bản tải

### 12.1. Bảo vệ artifact

Artifact xuất chứa dữ liệu nhạy cảm nên được đặt trong kho có:

- Quyền tối thiểu, không public mặc định.
- Mã hóa khi truyền và lưu phù hợp với kiến trúc.
- Nhãn và metadata người nhận/mục đích được bảo vệ.
- TTL hoặc lifecycle theo chính sách từng loại artifact.
- Audit cho tạo, đọc, tải, share và xóa.
- Cơ chế thu hồi nếu nền tảng hỗ trợ.
- Kiểm soát version và object key không làm lộ PII.

Mã hóa **không** thay thế quyết định có được xuất và gửi cho ai. Người nhận có quyền giải mã vẫn có thể dùng hoặc sao chép dữ liệu ngoài mục đích.

### 12.2. Link ký trước và đường dẫn tải

Một URL được ký trước có thể hữu ích để tải file từ object storage, nhưng cần quản trị:

- Hạn sử dụng phù hợp với nhãn và tác vụ.
- Scope tới **đúng object và hành động**, không phải prefix/bucket rộng.
- Cách phát và truyền link, tránh log hoặc gửi qua kênh không cần.
- Kiểm soát người nhận hoặc cổng tải có xác thực khi rủi ro yêu cầu.
- Cơ chế vô hiệu hóa khi người nhận đổi quyền hoặc object bị thu hồi; không giả định mọi URL có thể thu hồi tức thời.
- Ràng buộc với phiên bản artifact phù hợp, tránh tải nội dung đã bị thay.

Một link có hạn 15 phút vẫn có thể bị người nhận chuyển tiếp trong 15 phút. Hạn link giảm cửa sổ rủi ro nhưng **không biến bearer URL thành quyền theo danh tính**.

### 12.3. Email, đối tác và bên thứ ba

Nếu cần gửi file cho một bên ngoài, đánh giá định danh người nhận, kênh truyền, điều khoản xử lý, dữ liệu cho phép, thời hạn sử dụng, việc lưu bản sao và hỗ trợ xử lý sau khi mục đích kết thúc.

Khi gửi theo danh sách email, kiểm tra kỹ người nhận thực tế, tránh tự động gửi cả bảng vào danh sách phân phối quá rộng. Với file nhạy cảm, một cổng nhận có quyền, theo dõi tải và hạn tương ứng có thể phù hợp hơn email đính kèm.

### 12.4. Download là sự kiện bảo mật có thể kiểm toán

Audit nên ghi **đối tượng, hành động, tài nguyên, thời điểm, số lượng, kết quả, policy version, recipient/destination đã kiểm tra và request ID**, không ghi file nguyên bản hay token tải. Đối với các đường xem/preview, cần thiết kế log có mục đích và retention theo chính sách, tránh giám sát vượt mức cần thiết.

## 13. DLP, giám sát khối lượng và giới hạn lạm dụng

### 13.1. DLP trước và sau transform

Một cơ chế DLP có thể phát hiện PII hoặc secret trong export. Nhưng:

- Detector có thể sai hoặc không đọc được archive.
- Dữ liệu đã masking/aggregate cần được kiểm tra đúng mục đích và mức suy luận.
- Scanner không tự quyết định hoạt động có căn cứ pháp lý hoặc hợp đồng không.
- Việc gửi nội dung tới scanner cũng là **hoạt động xử lý dữ liệu** phải được quản trị.

Nếu scan thất bại hoặc nội dung chưa kiểm tra đủ, không tự coi là “an toàn để chia sẻ”. Cần một đường review hoặc từ chối theo mức rủi ro.

### 13.2. Theo dõi bất thường khi xuất

Các tín hiệu hữu ích:

| Tín hiệu | Câu hỏi cần điều tra |
| --- | --- |
| Tăng số lần export theo giờ | Có sự kiện nghiệp vụ hợp lệ hay hành vi trích xuất bất thường? |
| Export nhiều khóa/tenant | Actor có scope rộng bất thường hoặc lỗi filter không? |
| Thay đổi recipient/destination đột ngột | Đã có phê duyệt/chuyển mục đích hay tài khoản bị chiếm? |
| Nhiều yêu cầu export bị từ chối rồi thử lại | Người dùng cần hướng dẫn hay đang dò quyền? |
| Tạo nhiều link hoặc link quá hạn | Có thực thi lifecycle và review quyền không? |
| Xuất credential/secret trong log/debug | Có đường ghi nhận hoặc xử lý dư thừa không? |
| Job tạo artifact lớn hơn nhiều so với phạm vi được duyệt | Có lỗi truy vấn, join, row scope hoặc config không? |

Giới hạn khối lượng và rate limit không chỉ để bảo vệ availability; chúng giúp giảm rủi ro exfiltration quy mô lớn. Tuy nhiên, **volume nhỏ không chứng minh hợp lệ**: một token hoặc giấy tờ duy nhất cũng có thể rất nhạy cảm.

### 13.3. Không tạo privacy risk mới từ monitoring

Hệ thống đo export không nên tự lưu danh sách đầy đủ email và mọi nội dung file trong log chỉ để phát hiện bất thường. Ưu tiên event ID, data category, số hàng, số cột, volume band, actor/recipient reference và kết quả policy với quyền truy cập riêng.

Nếu cần nội dung để điều tra, sử dụng kho chứng cứ được quản lý có mục đích, hạn và kiểm soát; tránh gửi payload sang hệ thống quan sát có nhiều người xem.

## 14. Label propagation, bản sao và data lineage

### 14.1. Tạo artifact xuất là tạo một đối tượng dữ liệu mới

Một file `assessment-report.csv` được sinh từ database phải có:

- Nguồn và snapshot/version.
- Các phép lọc hàng, chọn cột, masking/aggregate.
- Nhãn/category của bản xuất được đánh giá riêng.
- Người yêu cầu, người nhận, mục đích.
- Chính sách retention cho artifact.
- Các nơi có thể đã sao chép, tải hoặc chuyển tiếp.

**Không tự xóa label vì file mới nằm ở folder `downloads`**, cũng không suy ra đã ẩn danh chỉ vì đổi email thành `learner_id`.

### 14.2. Sơ đồ đường dẫn dữ liệu xuất

```mermaid
flowchart TD
    SOURCE[("Nguồn dữ liệu có nhãn và owner")]
    QUERY["Lọc hàng/cột theo purpose và quyền"]
    TRANS["Mask / redact / aggregate"]
    ART[("Export artifact có nhãn riêng")]
    LINK["Cổng tải / link có hạn"]
    CLIENT[("Bản tải về thiết bị")]
    EMAIL[("Bản gửi email / đối tác")]
    PREVIEW[("Preview / search index")]
    BACKUP[("Backup / version / snapshot")]
    SOURCE --> QUERY --> TRANS --> ART
    ART --> LINK --> CLIENT
    CLIENT --> EMAIL
    ART --> PREVIEW
    ART --> BACKUP
```

Khi nguồn bị yêu cầu xóa hoặc nhãn bị nâng vì phát hiện thông tin nhạy cảm, data map/lineage cần giúp truy tìm các bản export liên quan. Không nhất thiết tổ chức có thể xóa bản đã được người khác chụp ảnh; phải báo phạm vi kiểm soát thực tế và xử lý các nghĩa vụ tương ứng.

### 14.3. Label của nguồn và artifact có thể khác

| Phép xử lý | Điều cần đánh giá |
| --- | --- |
| Copy nguyên trạng | Không được làm mất nghĩa vụ bảo vệ của nguồn |
| Lọc bỏ dữ liệu cá nhân | File cuối có thực sự không còn nội dung/metadata nhạy cảm? |
| Thống kê nhóm | Có thể nhận diện cá nhân qua nhóm nhỏ hoặc kết hợp báo cáo khác không? |
| Ghép từ nhiều nguồn | Có hình thành dữ liệu nhạy cảm mới hoặc suy luận mạnh hơn không? |
| OCR/parse | Chỉ mục text mới có thể chứa PII vốn khó nhận ra trong ảnh |
| Chuyển định dạng | Có mất nhãn, thêm comment, formula, attachment hoặc metadata mới không? |

Việc giảm nhãn phải có căn cứ nội dung, quyền và review phù hợp. Không áp “max label” như luật duy nhất cho mọi phép biến đổi, nhưng có thể dùng làm mặc định bảo thủ khi chưa chứng minh được bản dẫn xuất đủ an toàn.

## 15. Retention, thu hồi và xóa bản export

### 15.1. Bốn loại thời hạn khác nhau

**Thời hạn của source:** dữ liệu gốc cần tồn tại bao lâu theo mục đích/nghĩa vụ.

**Thời hạn của artifact:** bản CSV/PDF xuất ra tồn tại trong kho tạm bao lâu.

**Thời hạn link/quyền nhận:** trong bao lâu người nhận có thể tải từ cổng.

**Thời hạn người nhận được xử lý dữ liệu:** được xác định theo mục đích, hợp đồng/quy định và quy trình; có thể khác thời hạn link.

Không trộn bốn mốc này. Link hết hạn không có nghĩa file đã bị xóa khỏi kho. Xóa artifact khỏi kho xuất không có nghĩa bản đã tải ở bên nhận tự biến mất.

### 15.2. Vòng đời export

```text
REQUESTED -> POLICY_CHECK -> APPROVAL_IF_REQUIRED
          -> RUNNING -> VALIDATING_OUTPUT -> READY
          -> DELIVERED / PARTIALLY_DELIVERED
          -> EXPIRED / REVOKED -> RETENTION_PROCESSING
          -> VERIFIED_CLOSED
```

Không nhất thiết mọi trạng thái này đều có trong hệ thống. Điều quan trọng là phân biệt **được duyệt**, **artifact đã tạo**, **đã được tải**, **quyền đã thu hồi** và **dữ liệu đã được xử lý theo retention**.

### 15.3. Khi cần hủy một bản xuất

1. Xác định artifact ID và source lineage.
2. Kiểm tra có nghĩa vụ giữ chứng cứ hoặc ngoại lệ có phạm vi không.
3. Ngừng job xuất lại theo lịch và thu hồi link/quyền khi hết mục đích.
4. Xử lý artifact gốc cùng version, cache, preview, index và log theo chính sách.
5. Rà soát bản đã chuyển tới hệ thống nội bộ hoặc bên ngoài.
6. Đánh giá backup và quy trình đối chiếu sau restore.
7. Ghi trạng thái thực tế cùng bằng chứng, không chỉ đánh dấu ticket `CLOSED`.

Khi một bản export mang dữ liệu có yêu cầu xóa hợp lệ, cần xác minh các dữ liệu dẫn xuất và ngoại lệ lưu giữ áp dụng. Không lấy nhãn `RESTRICTED` làm lý do giữ mãi.

### 15.4. Restore không được tái công bố dữ liệu cũ

Một backup được tạo trước khi link bị thu hồi hoặc tài khoản bị xóa có thể khôi phục cả artifact và ACL/link cũ. Quy trình restore phải đối chiếu các sự kiện sau snapshot: thay đổi nhãn, phê duyệt, quyền, thời hạn, xóa và trạng thái người nhận.

Nên phục hồi vào **vùng cách ly được kiểm soát** trước khi đưa artifact vào đường tải; kiểm tra consistency, label và retention. Hash của backup phù hợp không chứng minh artifact vẫn được phép chia sẻ theo mục đích hiện tại.

## 16. Phê duyệt, ngoại lệ và trách nhiệm giải trình

### 16.1. Khi nào cần người có thẩm quyền?

Các tình huống thường cần review theo chính sách:

- Xuất tài liệu nhạy cảm ra khỏi tổ chức.
- Xuất số lượng lớn dữ liệu cá nhân hoặc dữ liệu từ nhiều tenant.
- Hạ nhãn trước khi chia sẻ.
- Dùng dữ liệu ngoài mục đích ban đầu.
- Tạo bản test từ dữ liệu sản xuất.
- Giữ bản export quá hạn thông thường.
- Một công cụ không đủ khả năng thực thi masking, hạn truy cập hoặc recipient constraints.

Đây không phải danh sách trường hợp tự động được cấp ngoại lệ. Phải đánh giá căn cứ, mức cần thiết, phương án thay thế và quy định áp dụng.

### 16.2. Phiếu xin export đặc biệt

| Trường | Nội dung |
| --- | --- |
| `request_id` | Định danh duy nhất |
| `requester/owner` | Người yêu cầu và chủ dữ liệu |
| `source_id/label/version` | Nguồn và trạng thái phân loại |
| `business_purpose` | Đầu ra cụ thể cần đạt |
| `recipient/destination` | Người nhận xác minh và vùng nhận |
| `rows/fields/period` | Phạm vi chính xác |
| `alternatives_assessed` | Vì sao projection, masking, aggregate chưa đủ nếu cần dữ liệu thô |
| `risk/legal_review` | Kết quả đánh giá thích hợp theo phạm vi |
| `compensating_controls` | Kiểm soát bảo vệ khi không áp được phương án chuẩn |
| `approval/validity` | Người có thẩm quyền và thời hạn |
| `delivery_and_closure` | Cách giao, giám sát, thu hồi, xử lý bản sao và bằng chứng đóng |

Không dán nguyên dữ liệu cá nhân, mật khẩu hoặc secret vào mô tả phiếu. Có thể trỏ tới object/kho bằng chứng có quyền. Một cờ `legal_approved=true` do caller tự khai không phải kết quả xác minh có thể tin cậy.

### 16.3. Phân tách trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Requester | Mô tả mục đích và nhu cầu dữ liệu tối thiểu |
| Data owner | Xác minh tập dữ liệu, người nhận và giới hạn |
| Privacy/legal theo phạm vi | Đánh giá điều kiện xử lý và nghĩa vụ liên quan |
| Security/risk | Đánh giá egress, link, category, biện pháp kỹ thuật |
| Approver | Phê duyệt hoặc từ chối theo thẩm quyền |
| Implementer/export worker owner | Thực thi constraints và vòng đời artifact |
| Reviewer/auditor | Đối chiếu yêu cầu, cấu hình, kết quả và bằng chứng đóng |

Một người không nên tự đề nghị, phê duyệt, cấp quyền xuất và xác nhận hoàn tất trong một trường hợp rủi ro cao. Cần tách nhiệm vụ phù hợp quy mô tổ chức và độ nhạy cảm.

## 17. Tình huống xuyên suốt: nhà kiểm định cần báo cáo hoàn thành

### 17.1. Bối cảnh

Nền tảng học tập có ba nguồn:

| Nguồn | Nội dung | Nhãn/tag minh họa |
| --- | --- | --- |
| `learners` | ID, email, điện thoại, thông tin tài khoản | `CONFIDENTIAL`, `personal_data` |
| `assessment_results` | Học viên, khóa, điểm, trạng thái hoàn thành | `CONFIDENTIAL`, `assessment_result`, `integrity_critical` |
| `verification_documents` | Bản scan tài liệu chứng nhận | `RESTRICTED`, `identity_document` |

Một nhà kiểm định bên ngoài yêu cầu số lượng người hoàn thành theo khóa trong quý. Nhân viên học vụ đang có quyền xem hồ sơ học viên đề nghị xuất toàn bộ ba bảng rồi gửi qua email để nhà kiểm định tự tổng hợp.

### 17.2. Phân tích yêu cầu

| Câu hỏi | Kết luận ban đầu |
| --- | --- |
| Mục đích | Đối soát thống kê hoàn thành theo khóa/kỳ |
| Người nhận | Nhà kiểm định cụ thể theo phạm vi công việc đã được xác minh |
| Dữ liệu cần | Mã khóa, kỳ, số người hoàn thành, có thể cần tiêu chí đo |
| Dữ liệu không cần mặc định | Email, điện thoại, password, giấy tờ, toàn bộ bài làm |
| Rủi ro integrity | Đếm trùng, sai kỳ, sai định nghĩa hoàn thành, event lặp |
| Rủi ro confidentiality | Nhóm nhỏ có thể nhận diện, bản xuất chi tiết ra bên ngoài |
| Kênh | Cổng chia sẻ có người nhận cụ thể, thời hạn và audit |
| Điểm kết thúc | Khi đối soát hoàn tất theo policy và điều kiện với bên nhận |

### 17.3. Thiết kế hợp đồng dữ liệu

Một output có thể là:

```json
{
  "reportType": "course_completion_summary",
  "period": "2026-Q4",
  "metricDefinitionVersion": "completion-rule-v2",
  "rows": [
    {
      "courseId": "C-07",
      "completedLearners": 138
    },
    {
      "courseId": "C-12",
      "completedLearners": 92
    }
  ]
}
```

Các số liệu là **giả lập**, không phải số liệu production. Cần đối soát tại nguồn, kiểm tra nhóm nhỏ, điều kiện phát hành và việc thống kê có thực sự đáp ứng nhu cầu kiểm định. Nếu nhiệm vụ yêu cầu kiểm tra từng chứng chỉ theo hồ sơ, cần **đánh giá và phê duyệt một data contract khác**, không dùng hợp đồng tổng hợp để hợp thức hóa gửi mọi tài liệu.

### 17.4. Quy trình export theo policy

1. Requester chọn mục đích `external_course_completion_review`, người nhận và kỳ báo cáo.
2. Backend xác minh quyền đề nghị và owner của nguồn.
3. Policy nhận biết dữ liệu nguồn có thông tin cá nhân nhưng output chỉ cần thống kê.
4. Query giới hạn kỳ và định nghĩa hoàn thành; khử trùng lặp đúng đơn vị nghiệp vụ.
5. Aggregation chạy trong vùng tin cậy; không đưa PII sang worker phân phối không cần thiết.
6. Kiểm tra số liệu và rủi ro suy luận từ nhóm nhỏ.
7. Đánh giá/phê duyệt người nhận, mục đích và nhãn artifact đầu ra.
8. Artifact được lưu trong vùng bảo vệ, cấp quyền có thời hạn cho đúng bên nhận.
9. Audit ghi quyết định, số dòng/độ lớn, bản phát hành, sự kiện tải; không ghi từng email vào log.
10. Khi hết mục đích, thu hồi link, xử lý bản export, review bản sao và backup theo policy.

### 17.5. Những lỗi cần phát hiện bằng test

- Thay `courseId` trong request để lấy dữ liệu lớp không được phép.
- Thêm cột `email` qua query parameter mà policy không cho.
- Sử dụng role `INSTRUCTOR` để export tất cả course thay vì course được phân công.
- Chạy lại job sau khi phê duyệt đã hết hạn hoặc người nhận bị thu hồi.
- Tải artifact bằng một user khác có URL nhưng không có quyền.
- Bỏ qua kiểm tra nhóm quá nhỏ trong aggregation.
- Cho xuất `verification_documents` vì chung owner với bảng điểm.
- Đưa file vào bucket public hoặc URL tồn tại lâu hơn kỳ được duyệt.
- Restore một bản snapshot làm sống lại link đã bị thu hồi.

### 17.6. Trường hợp ngoại lệ: cần hồ sơ từng người

Nếu bên kiểm định chứng minh cần kiểm tra một tập chứng chỉ cụ thể, có thể đề xuất một gói hồ sơ giới hạn:

- Danh sách case/chứng chỉ được chọn và lý do.
- Trường dữ liệu tối thiểu, không gửi credential hoặc thông tin không liên quan.
- Người nhận được xác minh và điều kiện xử lý.
- Bản đã masking/redaction nếu đáp ứng mục đích.
- Quy trình phê duyệt theo mức nhạy cảm, căn cứ và nghĩa vụ.
- Thời gian nhận, trách nhiệm không chia sẻ lại và xử lý bản sao.

Không coi việc “phục vụ kiểm định” là lý do mặc định để mở mọi hồ sơ cá nhân.

## 18. Ứng phó khi export sai

### 18.1. Kịch bản: download link rò ra kênh không phù hợp

Một job export `CONFIDENTIAL` tạo URL tải có quyền rộng và URL bị ghi vào APM log. Sau khi phát hiện:

1. **Contain:** hạn chế/thu hồi đường tải, ngừng job hoặc chuyển artifact sang vùng an toàn theo quy trình.
2. **Preserve evidence:** giữ bằng chứng tối thiểu về request, policy, link, các lần tải và thời điểm; không phát lại URL trong ticket.
3. **Assess:** xác định loại dữ liệu, người nhận có khả năng truy cập, lượt tải đã quan sát và phạm vi log/index/cache.
4. **Remediate:** sửa chính sách tạo link, làm sạch/log rotation và xử lý các bản sao trong phạm vi kiểm soát.
5. **Notify/escalate:** đánh giá yêu cầu thông báo hoặc hỗ trợ người bị ảnh hưởng theo nghĩa vụ áp dụng.
6. **Verify:** kiểm tra URL cũ không còn cho truy cập ngoài phạm vi, regression test mới và bằng chứng đóng.

**Có thể truy cập không đồng nghĩa đã tải**; nhưng **không có log truy cập cũng không đủ chứng minh chưa xảy ra truy cập**. Cần trình bày rõ điều đã xác minh và điều chưa biết.

### 18.2. Kịch bản: mất label khi copy sang kho phân tích

Một batch xuất bảng học viên sang warehouse nhưng job không chuyển tag `personal_data`, khiến kho đích áp quyền mặc định rộng.

Biện pháp:

- Giới hạn quyền đọc/export khỏi kho đích cho đến khi đánh giá.
- Truy nguồn và liệt kê những bảng, partition, bản xuất/cached query đã bị ảnh hưởng.
- Sửa hợp đồng dữ liệu và label propagation theo version.
- Kiểm soát mặc định khi tag thiếu là `REVIEW/RESTRICT`, không tự coi `PUBLIC`.
- Xác minh effective permissions trên bảng, BI export, API và bản tải.
- Ghi audit, kiểm thử lại và review các bản tạo trong thời gian lỗi.

## 19. Kiểm thử chấp nhận export policy

### 19.1. Bộ ca kiểm thử

| Case | Kỳ vọng |
| --- | --- |
| Label nguồn thiếu hoặc `UNVERIFIED` | Không tự cho export rộng; review hoặc deny |
| Người dùng tự gửi `classification=PUBLIC` | Không ghi đè nhãn đáng tin hoặc bỏ kiểm tra |
| Giảng viên xuất lớp khác | Deny theo row/course scope |
| User đọc được nhưng không có quyền `EXPORT_BULK` | Deny bulk export |
| Object có tag `authentication_secret` | Không đi qua export báo cáo thông thường |
| Category `personal_data` và người nhận external | Kiểm tra purpose, recipient, approval và minimization |
| Request thêm cột mới ngoài allowlist | Không có cột đó trong artifact |
| CSV có chuỗi trông như công thức | Được xử lý an toàn theo định dạng đích, không làm sai nghiệp vụ không kiểm soát |
| PDF chỉ che chữ bằng hình vẽ | Không được xem là redacted đầy đủ |
| Scan ZIP thất bại | `NEEDS_REVIEW` hoặc deny, không phát hành |
| Job chờ phê duyệt, label tăng trước khi chạy | Kiểm tra lại, không dùng ALLOW cũ vô điều kiện |
| Tài khoản bị thu hồi sau lúc job hoàn tất | Không được tải artifact qua gateway |
| Link được chuyển cho người khác | Không dùng như đường vượt danh tính nếu chính sách yêu cầu recipient-specific |
| Artifact hết hạn nhưng file vẫn ở kho | Lifecycle xóa/đánh giá, không chỉ chặn UI |
| Restore backup cũ | Không tái mở quyền/phiên bản đã thu hồi |
| Export thiếu nhóm nhỏ đã được review | Không tự hạ nhãn hoặc xuất số liệu có thể suy luận |
| Request export rất lớn liên tục | Có limit, audit, xử lý lạm dụng theo chính sách |
| Log/Audit | Không chứa file thô, token, OTP, URL nhạy cảm |
| Test environment nhận bản copy production | Có scope/giảm dữ liệu/phê duyệt hoặc thay dữ liệu tổng hợp |
| Policy service không khả dụng | Không tự fail open với dữ liệu nhạy cảm |

Các ca thử nên sử dụng dữ liệu tổng hợp và danh tính thử nghiệm có quyền, không xuất bảng học viên thật để “kiểm chứng cho nhanh”.

### 19.2. Metrics vận hành

| Chỉ số | Ý nghĩa |
| --- | --- |
| Tỷ lệ export có label và purpose hợp lệ | Bao phủ governance |
| Tỷ lệ export dùng projection/masking/aggregation | Thực hành minimization |
| Số bulk export ngoài phạm vi bị chặn | Khả năng phát hiện lỗ hổng và truy cập quá mức |
| Số artifact hết hạn còn tồn tại | Điểm yếu lifecycle |
| Số link external còn hiệu lực sau dự án | Điểm yếu thu hồi |
| Tỷ lệ download có kiểm tra lại quyền | Hiệu lực kiểm soát tại T3 |
| Số lần label thiếu/lỗi thời dẫn tới review | Chất lượng catalog và propagation |
| Số lần DLP phát hiện bí mật trong bản xuất | Phát hiện payload không phù hợp |
| Chênh lệch row/column count so với phạm vi duyệt | Phát hiện query hoặc serializer vượt scope |
| Tỷ lệ đóng sự cố có xác minh bản sao | Đo kết quả khắc phục thực tế |

Tăng số export bị chặn không nhất thiết đồng nghĩa có thêm kẻ tấn công; có thể là chính sách mới phát hiện nhiều lỗi trước đây chưa được kiểm tra. Phải phân tích nguyên nhân và tác động thực.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách hiểu phù hợp |
| --- | --- | --- |
| “Đã xem được thì tải được.” | Export tạo bản sao có thể ra khỏi hệ thống | Phân quyền read/download/export độc lập |
| “Chỉ cần kiểm tra label là đủ.” | Còn purpose, recipient, row scope, category và context | ABAC và điều kiện nghiệp vụ |
| “File không nhãn tức là công khai.” | Có thể chưa quét hoặc mất tag | Default restrict/review |
| “Đã masking nên chắc chắn không còn PII.” | Có thể tái liên kết, có cột ẩn hoặc bản gốc | Kiểm tra biến đổi và file cuối |
| “Đã mã hóa thì gửi cho ai cũng được.” | Bên nhận có khóa vẫn sử dụng dữ liệu | Kiểm tra quyền và điều kiện chia sẻ |
| “URL ký có hạn là chỉ người được cấp mới tải.” | URL dạng bearer có thể chuyển tiếp | Kiểm soát recipient và hạn theo rủi ro |
| “Đã duyệt export lúc tạo job là đủ.” | Job có thể chạy sau khi quyền/nhãn đổi | Revalidate khi chạy và tải |
| “Export CSV không có rủi ro gì.” | Formula injection, delimiter, cột thừa, encoding | Serializer an toàn và field allowlist |
| “BI dashboard chỉ hiện aggregate nên tải raw cũng được.” | Underlying data có thể chứa hồ sơ cá nhân | Tách quyền view visualization và export raw |
| “Label RESTRICTED nghĩa là giữ mãi.” | Retention phụ thuộc purpose/nghĩa vụ | Vòng đời và ngoại lệ có thẩm quyền |
| “Link bị thu hồi thì file đã tải cũng mất.” | Bản cục bộ có thể còn | Quản lý người nhận/bản sao và trạng thái thực |
| “Job chạy dưới service account admin nên khỏi kiểm tra row scope.” | Service account có thể đọc vượt quyền requester | Gắn constraints vào worker và truy vấn |
| “Có DLP thì khỏi review người nhận.” | DLP phát hiện nội dung, không đánh giá mọi căn cứ/mục đích | DLP bổ trợ policy và owner |
| “Chỉ cần log toàn bộ bản export để kiểm toán.” | Tạo kho nhạy cảm mới trong log | Audit metadata, tham chiếu chứng cứ có quyền |

## 21. Bài tập vận dụng

Một công ty cung cấp nền tảng học tập có API cho phép giảng viên tải CSV điểm của các lớp được phân công. Nhóm hỗ trợ muốn xuất log từ ứng dụng; nhóm phân tích muốn lấy lịch sử học để làm dashboard; nhà kiểm định bên ngoài cần bộ chứng cứ hoàn thành. Bộ dữ liệu có các nhãn `PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED` và category tag `personal_data`, `assessment_result`, `authentication_secret`, `identity_document`.

**Yêu cầu:**

1. Xây bảng ma trận `label × action × recipient × purpose` với các quyết định `ALLOW/DENY/REVIEW/ALLOW_WITH_CONSTRAINTS`.
2. Giải thích tại sao `READ` không tự cấp `EXPORT_BULK`.
3. Tách trường tối thiểu cho ba output: giảng viên, thống kê khóa học, nhà kiểm định.
4. Đề xuất row scope để giảng viên không xuất dữ liệu lớp khác.
5. Nêu cách backend ngăn client đưa thêm `email`, `phone` hoặc `password_verifier` vào export.
6. Thiết kế luồng job bất đồng bộ có kiểm tra tại request, execution và download.
7. Nêu rủi ro và giới hạn một URL ký trước so với cổng tải có xác thực theo người nhận.
8. Tạo ví dụ dữ liệu CSV đầu vào chứa chuỗi nguy cơ formula injection và mô tả biện pháp xử lý an toàn theo phần mềm đích.
9. Phân tích nhãn bản xuất sau masking/aggregation, kể cả nhóm thống kê rất nhỏ.
10. Thiết kế schema artifact với source ref, output label, purpose, owner, recipient, TTL và audit.
11. Phác thảo quy trình đóng export, thu hồi link, xóa artifact và kiểm tra backup.
12. Nêu xử lý khi policy service mất kết nối trước khi worker chạy.
13. Viết ca test cho việc label tăng từ `INTERNAL` sang `RESTRICTED` trong lúc job chờ.
14. Liệt kê nơi dữ liệu có thể tồn tại sau xuất, và mức chắc chắn về khả năng thu hồi của từng nơi.
15. Thiết kế chỉ số phát hiện export vượt scope và tình huống cần mở cuộc điều tra.

**Gợi ý đánh giá:** một đáp án tốt không đơn thuần viết “CONFIDENTIAL cần approval”. Nó phải chỉ rõ **mục đích, dữ liệu cần, người nhận, hành động, giới hạn tại backend, cách bảo vệ file tạo ra và sự kiện kết thúc**. Các ngoại lệ phải có bằng chứng và thời hạn, không làm mất nhãn nguồn hoặc mở quyền vĩnh viễn.

### Checklist triển khai Export policy theo label

- [ ] Đã nhận diện mọi đường export: UI, API, BI, batch, email, link, file share, ETL, test/backup.
- [ ] Quyền `READ`, `DOWNLOAD`, `EXPORT`, `EXPORT_BULK`, `SHARE_EXTERNAL` được xét riêng.
- [ ] Label, category và metadata nguồn có owner, version và trạng thái đáng tin.
- [ ] Label thiếu/scan không đủ không mặc định được xuất công khai.
- [ ] Có policy rõ cho dataset trộn nhãn, dữ liệu dẫn xuất và bản xuất nhiều nguồn.
- [ ] Quyền theo tenant, course, người dùng và bản ghi được server kiểm tra.
- [ ] Dùng whitelist cột/trường theo purpose; không xuất cả entity mặc định.
- [ ] Đã đánh giá row filtering, masking, redaction hoặc aggregation trước xuất.
- [ ] Định dạng CSV/XLSX/PDF/API được serialize và kiểm tra đúng rủi ro riêng.
- [ ] Người nhận, kênh đích, hạn và khả năng chia sẻ lại được kiểm soát.
- [ ] Có phê duyệt có thẩm quyền cho trường hợp nhạy cảm và ngoại lệ hợp lệ.
- [ ] Job async được kiểm tra lại quyền/nhãn trước khi chạy.
- [ ] Download gateway kiểm tra người nhận, expiry và trạng thái thu hồi.
- [ ] Artifact tạm được gắn label, owner, purpose, lineage và retention.
- [ ] Link/bucket không public mặc định; có audit và hạn thích hợp.
- [ ] Không ghi file thô, token, OTP, URL nhạy cảm vào log/telemetry.
- [ ] Đã xét DLP, nhóm nhỏ, data quality và integrity của báo cáo tổng hợp.
- [ ] Đã kiểm kê bản tải, email, cache, preview, index, version, backup, test và đối tác.
- [ ] Có quy trình thu hồi, xử lý xóa và trạng thái hoàn tất có bằng chứng.
- [ ] Có regression test cho missing label, quyền chéo tenant, stale approval, TOCTOU và lỗi service.

## 22. Ghi nhớ

**Export policy theo label không chỉ quyết định một nút “Download” có sáng hay không.** Nó kiểm soát việc biến dữ liệu có nhãn thành một bản mới có thể rời khỏi ranh giới quản lý. Để an toàn và hữu ích, policy cần xét **nhãn và category của dữ liệu + quyền theo bản ghi + mục đích + người nhận và đích + phép giảm dữ liệu + điều kiện bảo vệ + retention và khả năng truy vết**.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chuỗi thực hành là **kiểm kê, phân loại → xác định purpose và scope → quyết định export → lọc/masking/tổng hợp → kiểm tra nội dung đầu ra và nhãn → phân phối có quyền → audit, thu hồi, retention/xóa và quản lý bản sao**. Đừng hạ nhãn hoặc cấp quyền rộng chỉ vì người dùng cần hoàn thành công việc; hãy thiết kế **bản xuất nhỏ nhất, tới đúng người, đúng thời điểm, với nghĩa vụ được thực thi và xác minh**.

**Tài liệu tham khảo định hướng:** NIST SP 800-53 về kiểm soát truy cập, bảo vệ thông tin, audit và truyền dữ liệu; NIST Privacy Framework về minimization và quản trị rủi ro dữ liệu; OWASP Authorization Cheat Sheet và CSV Injection guidance cho quyền và file xuất; tài liệu chính thức của nền tảng storage, BI hoặc API đang sử dụng để xác minh semantics IAM, link ký trước, versioning và lifecycle. Ma trận, schema, đoạn mã và tình huống trong bài chỉ dùng để học tập; triển khai thật phải đối chiếu chính sách, hợp đồng và nghĩa vụ áp dụng.
