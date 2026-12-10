# Xác định mức nghiêm trọng và hành động khi quy tắc thất bại

**Chương:** Quy tắc chất lượng  
**Module:** `DATA_QUALITY`

Một bản ghi đơn hàng thiếu mã khách hàng có thể chỉ làm chậm thao tác chăm sóc khách hàng, nhưng một bản ghi thanh toán thiếu mã giao dịch có thể khiến hệ thống ghi nhận sai hoặc xử lý lặp tiền. Hai bản ghi đều vi phạm quy tắc chất lượng dữ liệu, song **tác động và cách xử lý không giống nhau**. Nếu pipeline chặn toàn bộ dữ liệu mỗi khi xuất hiện một lỗi nhỏ, dịch vụ có thể gián đoạn không cần thiết. Nếu mọi lỗi đều được phép đi tiếp, dữ liệu sai có thể lan đến báo cáo, quyết định tự động hoặc hệ thống thanh toán.

Trong `DATA_QUALITY`, sau khi thiết lập quy tắc cho các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, cần xác định **mức nghiêm trọng của vi phạm** (*severity*) và **hành động khi quy tắc thất bại** (*failure action*). Việc này đòi hỏi hiểu mục đích sử dụng, tác động nghiệp vụ, phạm vi lỗi, khả năng phục hồi, dữ liệu đầu vào có thể tin cậy đến đâu và mức rủi ro được phép chấp nhận.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mức nghiêm trọng (severity)**, **mức ưu tiên xử lý (priority)**, **trạng thái đánh giá (rule result)** và **hành động vận hành (action)**.
2. Xác định severity theo tác động lên quyết định nghiệp vụ, phạm vi ảnh hưởng, tính cấp thiết và khả năng sửa/khôi phục.
3. Thiết kế quy tắc chọn hành động: ghi log, cảnh báo, cách ly bản ghi, dừng một phần pipeline, chặn xuất bản dữ liệu hoặc mở sự cố.
4. Xử lý riêng các trường hợp `PASS`, `FAIL`, `NOT_APPLICABLE`, `EXEMPTED`, `UNKNOWN_CONTEXT` và **lỗi thực thi phép kiểm tra**.
5. Viết SQL/Java để gắn mã vi phạm, mức nghiêm trọng, hành động và tổng hợp chỉ số theo nguồn/thời gian.
6. Thiết lập bằng chứng, người phụ trách, ngưỡng cảnh báo, điều kiện khôi phục và giám sát hiệu quả kiểm soát.

## 1. Phải xác định mức nghiêm trọng trước khi tự động phản ứng

Xét ba tình huống trên cùng hệ thống bán hàng:

| Tình huống | Điều cần biết | Hành động có thể phù hợp |
| --- | --- | --- |
| Đơn đã xác nhận thanh toán thiếu `payment_id`. | Nếu vẫn ghi vào sổ, có thể không đối soát hoặc xử lý trùng. | **Cách ly bản ghi**, không cho đi vào bảng sổ cái đã chốt; cảnh báo nhóm thanh toán. |
| Trường `customer_note` không có giá trị. | Đây có phải thuộc tính tùy chọn không? Người dùng nào phụ thuộc? | Nếu tùy chọn thì **không coi là lỗi**; nếu bắt buộc theo ngữ cảnh, có thể cảnh báo và xử lý bù. |
| Sự kiện chống gian lận đến muộn hơn giới hạn đã cam kết. | Giao dịch đã diễn ra chưa; hệ thống có thể ra quyết định dự phòng không? | Ghi vi phạm **timeliness**, cảnh báo luồng thời gian thực và xử lý theo thiết kế dự phòng; việc gửi lại dữ liệu không khiến sự kiện cũ trở nên đúng hạn. |

Nhìn riêng các điều kiện `IS NULL`, `NOT IN` hoặc `COUNT(DISTINCT)` không đủ để chọn hành động. Quy tắc cần gắn với **quy trình sử dụng dữ liệu**, **mức hậu quả nếu dùng sai** và **thời điểm cần phản ứng**.

### Bốn khái niệm không được đánh đồng

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Kết quả quy tắc** (*result*) | Bản ghi có vi phạm điều kiện đã định không? | `FAIL` vì thiếu khóa đơn hàng. |
| **Mức nghiêm trọng** (*severity*) | Nếu vi phạm ảnh hưởng đến mục đích sử dụng, hậu quả có thể lớn đến đâu? | `CRITICAL` nếu thiếu khóa khiến thanh toán không được kiểm soát. |
| **Mức ưu tiên** (*priority*) | Việc nào cần điều tra/sửa trước trong nguồn lực hiện có? | `P1` nếu lỗi đang ảnh hưởng giao dịch trực tiếp. |
| **Hành động** (*action*) | Pipeline và người vận hành làm gì với dữ liệu/sự cố? | `QUARANTINE_RECORD` và tạo cảnh báo cho owner. |

Severity và action có liên quan nhưng **không phải ánh xạ một-một**. Một lỗi nghiêm trọng có thể chỉ cần cách ly **một bản ghi** thay vì dừng mọi dữ liệu sạch. Ngược lại, lỗi nhỏ theo từng dòng nhưng tăng đột biến trên hàng triệu dòng có thể khiến cả **một phân vùng dữ liệu** phải tạm dừng xuất bản.

## 2. Xây dựng thang mức nghiêm trọng theo tác động nghiệp vụ

Không có một thang severity phổ quát cho mọi hệ thống. Ví dụ sau dùng bốn mức; tổ chức phải định nghĩa và phê duyệt theo rủi ro thực tế, mục đích sử dụng và trách nhiệm vận hành.

| Mức minh họa | Định nghĩa hậu quả | Ví dụ chất lượng dữ liệu | Kỳ vọng phản ứng |
| --- | --- | --- | --- |
| **CRITICAL** | Có thể gây quyết định hoặc giao dịch trọng yếu sai; không thể chấp nhận dữ liệu đi vào điểm sử dụng quan trọng. | Khóa thanh toán không xác định; chứng từ tiền bị gắn nhầm giao dịch; lỗi nhất quán có nguy cơ giải ngân hoặc thu hai lần. | Cách ly/chặn ở ranh giới liên quan, thông báo đội chịu trách nhiệm và xử lý sự cố theo quy trình đã duyệt. |
| **HIGH** | Có ảnh hưởng đáng kể đến báo cáo/vận hành quan trọng, hoặc làm mất khả năng tuân thủ SLA nghiệp vụ. | Số tiền không khớp nguồn có thẩm quyền; luồng chống gian lận đến trễ quá giới hạn. | Cảnh báo ưu tiên cao, hạn chế sử dụng dữ liệu liên quan và điều tra theo thời hạn. |
| **MEDIUM** | Gây suy giảm ở chức năng hoặc nhóm dữ liệu có thể khắc phục, chưa có bằng chứng về hậu quả trọng yếu ngay. | Thiếu trường phân nhóm trong báo cáo nội bộ, làm giảm khả năng phân tích theo khu vực. | Ghi lỗi, cảnh báo theo ngưỡng, xử lý bù và theo dõi xu hướng. |
| **LOW** | Ít ảnh hưởng tới mục đích chính hoặc thuộc tính không trọng yếu; sửa theo lịch. | Chuỗi mô tả hiển thị sai chuẩn viết hoa, nếu hợp đồng cho phép dữ liệu vẫn sử dụng. | Theo dõi và xử lý theo kế hoạch; không ngăn các bản ghi hợp lệ đi tiếp. |

**Lưu ý:** các ví dụ chỉ minh họa. Lỗi định dạng chuỗi có thể là CRITICAL nếu đó là định danh giao dịch; sai số tiền rất nhỏ có thể là CRITICAL khi tạo ra quyết định tự động không thể đảo ngược. Severity phải dựa trên **ngữ cảnh sử dụng** chứ không dựa vào tên trường hoặc chiều chất lượng đơn thuần.

### 2.1. Những yếu tố cần xem xét

1. **Hậu quả của dữ liệu sai:** có thể gây mất tiền, giao dịch lặp, kết luận quản trị sai hoặc không thể phục vụ khách hàng?
2. **Điểm sử dụng:** bản ghi đang ở staging, bảng phân tích, báo cáo đã xuất bản hay đầu vào của tác vụ tự động thời gian thực?
3. **Phạm vi ảnh hưởng (*blast radius*):** một bản ghi, một tenant, một nguồn, một giờ, hay mọi dữ liệu trong kỳ? Có phụ thuộc downstream nào?
4. **Khả năng phát hiện và phục hồi:** có dữ liệu gốc, khóa nhận diện, lịch sử phiên bản và khả năng nạp lại/idempotency không?
5. **Khẩn cấp theo thời gian:** quyết định được đưa ra ngay hay có khoảng đệm để đối soát và khắc phục?
6. **Mức chắc chắn của bằng chứng:** điều kiện vi phạm đã xác nhận hay chỉ là chỉ số bất thường cần kiểm chứng?

Có thể lập **severity mặc định theo quy tắc**, rồi **nâng mức** theo ngữ cảnh đã được nghiệp vụ xác nhận, chẳng hạn giao dịch đã ghi tiền, tenant quan trọng hoặc nhóm sự kiện phục vụ chống gian lận. Nếu muốn giảm severity, phải có lý do và quyền phê duyệt; không giảm tự động chỉ vì tổng tỷ lệ lỗi thấp.

### 2.2. Severity khác priority

**Severity** mô tả hậu quả nếu xảy ra vi phạm. **Priority** xác định thứ tự và thời gian xử lý dựa vào severity, số người/sự kiện ảnh hưởng, tình trạng đang diễn ra, mức độ khẩn cấp, khả năng khắc phục và các cam kết nghiệp vụ.

Ví dụ, 1 sự kiện thanh toán lỗi khóa có thể ở mức `CRITICAL` nhưng được **cách ly thành công** và đang chờ điều tra; một nguồn gửi 300.000 bản ghi thiếu trường phân nhóm có thể ở mức `MEDIUM` theo từng dòng nhưng cần ưu tiên khắc phục cao vì khiến toàn bộ báo cáo tuần không sử dụng được.

Không dùng mỗi “số lỗi” hoặc “tỷ lệ lỗi” để tự suy severity. Điểm ưu tiên là phương tiện điều phối; nó không thay thế đánh giá hậu quả.

## 3. Kết quả phép kiểm tra và lỗi vận hành cần được phân loại riêng

Một pipeline không nên ghi tất cả tình huống vào một cột Boolean `passed`.

| Trạng thái | Ý nghĩa | Hành động xử lý |
| --- | --- | --- |
| `PASS` | Đã kiểm tra và thỏa quy tắc. | Cho tiếp tục theo chính sách, lưu chỉ số kết quả. |
| `FAIL` | Đã kiểm tra, quy tắc áp dụng nhưng bị vi phạm. | Gắn severity và action từ chính sách, lưu bằng chứng. |
| `NOT_APPLICABLE` | Quy tắc không áp dụng cho ngữ cảnh này. | Ghi số lượng, tiếp tục xét quy tắc khác; không tính là PASS. |
| `EXEMPTED` | Có vi phạm nhưng có miễn trừ có căn cứ, được duyệt, đúng phạm vi và còn hiệu lực. | Báo riêng, giữ bằng chứng/risks, kiểm tra thời hạn, chỉ tiếp tục theo giới hạn phê duyệt. |
| `UNKNOWN_CONTEXT` | Không đủ thông tin tin cậy để xác định quy tắc có áp dụng hoặc kết luận không. | Cảnh báo lỗi ngữ cảnh, đánh giá theo chính sách an toàn của điểm sử dụng, có thể cách ly. |
| `CHECK_ERROR` | Bộ máy kiểm tra không chạy được, truy vấn timeout, nguồn tham chiếu tạm thời không sẵn sàng hoặc lỗi hạ tầng. | Mở sự cố kiểm soát, thử lại có giới hạn hoặc tạm dừng xuất bản; **không coi là PASS**. |

**Sai dữ liệu** (`FAIL`) và **không kiểm tra được dữ liệu** (`CHECK_ERROR`) là hai vấn đề khác nhau. Ví dụ kết nối đến sổ cái thất bại thì không thể tuyên bố tiền thanh toán khớp; cần trạng thái **chưa được xác minh** và kế hoạch thử lại.

### Chọn hành vi khi phép kiểm tra không chạy được

- **Fail-closed ở ranh giới rủi ro cao:** chưa đối soát được tiền thì không cho dữ liệu chưa xác minh vào bảng dùng để quyết định chi tiền. Có thể giữ sự kiện trong staging và tiếp tục xử lý phần dữ liệu đã được xác thực.
- **Tiếp tục có kiểm soát ở mục đích rủi ro thấp:** tạm thời hiển thị số liệu với cờ “chưa kiểm chứng” nếu nghiệp vụ đã chấp nhận, có thời hạn và không gây quyết định không thể đảo ngược.
- **Không mất bằng chứng:** ghi nguyên nhân kiểm tra không chạy, thời điểm, phiên bản, phạm vi, số bản ghi và trạng thái retry; không tự đổi thành `PASS` khi hết thời gian chờ.

Chính sách này nên do **Data Owner và chủ sở hữu dịch vụ sử dụng dữ liệu** thống nhất, được lưu cùng version quy tắc.

## 4. Bảng quyết định: chọn hành động theo loại vi phạm và điểm kiểm soát

Một hệ thống có thể kết hợp nhiều hành động. Tên dưới đây là ví dụ thiết kế, không phải một bộ chuẩn bắt buộc.

| Hành động | Ý nghĩa và nơi áp dụng | Khi phù hợp |
| --- | --- | --- |
| `LOG_ONLY` | Ghi vi phạm và số liệu, không thay đổi luồng dữ liệu. | Lỗi mức thấp không ảnh hưởng mục đích sử dụng; theo dõi giai đoạn khảo sát. |
| `WARN_CONTINUE` | Cho dữ liệu đi tiếp kèm cờ chất lượng, cảnh báo và hạn chế được công bố. | Lỗi có thể chấp nhận tạm thời ở tác vụ không trọng yếu. |
| `QUARANTINE_RECORD` | Cách ly bản ghi lỗi, giữ bản gốc và lý do; cho các dòng sạch đi tiếp nếu không có phụ thuộc. | Thiếu khóa, amount không hợp lệ, xung đột không thể sửa tự động. |
| `HOLD_PARTITION` | Tạm dừng sử dụng một nhóm nguồn/tenant/cửa sổ/batch. | Lỗi lan rộng trong một phân vùng, dữ liệu giữa các dòng phụ thuộc nhau. |
| `BLOCK_PUBLISH` | Ngăn xuất bản tập dữ liệu/phiên bản đến người dùng phụ thuộc. | Đối soát chưa đạt hoặc tập dữ liệu cần tính nhất quán toàn kỳ. |
| `RETRY_CHECK` | Thử lại kiểm tra vì lỗi tạm thời, có giới hạn và theo dõi thời gian. | API đối soát/DB mất kết nối ngắn hạn; không dùng cho giá trị không hợp lệ cố hữu. |
| `ALERT_INCIDENT` | Tạo cảnh báo hoặc sự cố cho người phụ trách. | Rủi ro cao, mức độ lan rộng lớn, không có dữ liệu hoặc SLA bị vi phạm. |
| `REPROCESS_AFTER_FIX` | Kiểm tra lại, nạp bù hoặc phát lại sau khi nguyên nhân đã được xử lý. | Dữ liệu gốc sửa được, có khóa idempotency và hợp đồng nguồn phù hợp. |

Không nên coi `RETRY_CHECK` là cách chữa dữ liệu sai: thử lại cùng một bản ghi có `order_id` rỗng thường không làm khóa xuất hiện. Ngược lại, lỗi timeout khi đọc nguồn đối soát có thể khôi phục sau retry. Cần phân biệt **lỗi cố định của bản ghi**, **lỗi tạm thời của hệ thống** và **lỗi do sự kiện chưa đến đúng hạn**.

### 4.1. Nguyên tắc giảm phạm vi chặn đến mức cần thiết

Nếu một bản ghi độc lập bị lỗi, cách ly dòng đó có thể bảo vệ bảng đích và cho dữ liệu sạch tiếp tục. Nếu báo cáo đòi tổng số tiền **đúng toàn kỳ**, thiếu 1 phần dữ liệu vẫn có thể làm sai số liệu, nên phải tạm dừng **xuất bản báo cáo** dù các dòng hợp lệ vẫn có thể xử lý trong staging.

Ba cấp kiểm soát thường gặp:

1. **Cấp bản ghi:** kiểm tra điều kiện, gắn mã lỗi và cách ly từng dòng.
2. **Cấp nhóm/batch:** tính tổng số và tỷ lệ lỗi theo nguồn, tenant, cửa sổ thời gian; quyết định giữ lại nhóm.
3. **Cấp tập dữ liệu/điểm dùng:** kiểm tra đối soát số lượng, tính nhất quán, tính hoàn tất và điều kiện công bố trước khi đẩy downstream.

Severity cao không tự động đồng nghĩa **phải dừng toàn pipeline**. Mỗi hành động phải chỉ rõ **đơn vị bị tác động** và cách giảm thiểu rủi ro cho các dữ liệu khác.

### 4.2. Ma trận minh họa cho sáu chiều chất lượng

| Chiều | Ví dụ quy tắc thất bại | Tác động cần xác minh | Severity và hành động minh họa |
| --- | --- | --- | --- |
| **Đầy đủ** | Bản ghi thanh toán thiếu `order_id`. | Không thể gắn đúng giao dịch, đối soát và xử lý trùng. | `CRITICAL`; cách ly bản ghi và cảnh báo. |
| **Hợp lệ** | `currency` không thuộc miền hỗ trợ của phép tính tiền. | Có thể đổi tỷ giá hoặc tính tiền sai. | `HIGH`; cách ly dữ liệu liên quan, xác minh danh mục. |
| **Chính xác** | Số tiền đã thu không khớp sổ cái có thẩm quyền. | Báo cáo doanh thu và quyết định tài chính có thể sai. | `CRITICAL` hoặc `HIGH` tùy điểm sử dụng; chặn công bố phần ảnh hưởng, đối soát. |
| **Nhất quán** | Đơn `PAID` nhưng thanh toán nguồn xác nhận `FAILED` sau thời gian đồng bộ cho phép. | Giao hàng hoặc hoàn tiền sai. | `HIGH`; giữ trạng thái, điều tra và đối chiếu nguồn. |
| **Duy nhất** | Một `payment_event_id` được xử lý hai lần để ghi sổ. | Nguy cơ thu hoặc ghi nhận tiền trùng. | `CRITICAL`; ngăn xử lý lại và điều tra idempotency. |
| **Kịp thời** | Sự kiện gian lận chỉ sẵn sàng sau hạn ra quyết định. | Cảnh báo không còn kịp ngăn giao dịch. | `HIGH` hoặc `CRITICAL` theo hậu quả; cảnh báo vận hành, kích hoạt dự phòng. |

**Các mức trên là ví dụ giả định.** Quy tắc giá trị âm có thể hoàn toàn hợp lệ với giao dịch hoàn tiền; trạng thái thanh toán có thể tạm khác nhau trong cửa sổ đồng bộ; một khóa `event_id` trùng chưa chắc đã gây xử lý trùng nếu downstream idempotent. Phải xác nhận hợp đồng dữ liệu và bằng chứng nghiệp vụ trước khi gắn nhãn lỗi.

## 5. Đặc tả quy tắc phải gắn cả mức nghiêm trọng và hành động

Một rule registry hoặc hồ sơ quy tắc nên có cấu trúc tối thiểu:

| Trường | Ví dụ | Tác dụng |
| --- | --- | --- |
| `rule_id` / `version` | `KEY-PAY-001 / v1.0` | Nhận diện logic và lịch sử thay đổi. |
| `dataset` / `grain` / `business_key` | `stg_payment_events`; một sự kiện logic; `(tenant_id, source_system, event_id)` | Đo đúng đối tượng, tránh đếm retry như giao dịch mới. |
| `purpose` / `downstream` | Đối soát thanh toán trước khi ghi sổ. | Xác định rủi ro thực tế nếu dữ liệu sai. |
| `applicability` / `condition` | Áp dụng cho sự kiện thanh toán; `payment_id` bắt buộc. | Xác định bản ghi phải kiểm tra và điều kiện đạt. |
| `default_severity` | `CRITICAL` | Mức theo tác động khi rule thất bại. |
| `row_action` | `QUARANTINE_RECORD` | Xử lý bản ghi vi phạm. |
| `aggregate_gate` | Không xuất bản batch khi không đối soát đủ giao dịch. | Bảo vệ tính đúng đắn toàn bộ tập dữ liệu. |
| `threshold` / `window` | Mức chịu lỗi được duyệt, theo 15 phút hoặc ngày. | Gắn kết quả vào cảnh báo/decision; không dùng ngưỡng tùy tiện. |
| `owner` / `approver` | Data Engineering + chủ sở hữu thanh toán. | Quyết định và điều tra có người chịu trách nhiệm. |
| `failure_evidence` / `retention` | `ingest_id`, giờ, mã lỗi, tham chiếu bản gốc an toàn. | Tái hiện, đối soát, sửa và đo lại. |
| `recovery` / `expiry` | Nạp lại sau sửa nguồn, kiểm tra idempotency; thời hạn xử lý. | Lỗi được khắc phục có kiểm soát. |

### 5.1. Phân biệt ngưỡng lỗi của bản ghi và ngưỡng chặn tổng hợp

**Quy tắc cấp bản ghi:** một sự kiện thanh toán không có định danh vẫn là `FAIL` dù trong 1 triệu sự kiện chỉ có đúng một dòng như vậy.

**Quy tắc cấp tập:** có thể cho phép một tỷ lệ nhỏ lỗi ở một trường tùy chọn, nhưng phải thống nhất **mẫu số**, phạm vi, nhóm rủi ro và thời gian. Ví dụ ngưỡng “tối đa 1% thiếu trường tham chiếu phụ” chỉ có ý nghĩa nếu biết trường đó dùng ở đâu và việc thiếu có chấp nhận được không.

**Quy tắc cần đủ toàn bộ:** báo cáo tài chính cần đối soát tổng, trạng thái cuối và dữ liệu nguồn chốt ngày. Một batch có 99,9% dòng hợp lệ chưa đủ để xuất bản nếu 0,1% lỗi mang số tiền trọng yếu hoặc một nguồn chưa đến.

Không được dùng **ngưỡng cảnh báo** để thay đổi kết quả từng dòng từ `FAIL` sang `PASS`. Ngưỡng chỉ quyết định thời điểm kích hoạt hành động **ở cấp nhóm/tập**.

## 6. Ví dụ xuyên suốt: luồng sự kiện thanh toán

Giả sử PostgreSQL có bảng `stg_payment_events` chứa **các lần tiếp nhận vật lý**:

~~~text
ingest_id BIGINT          -- khóa tiếp nhận kỹ thuật, không NULL
tenant_id TEXT
source_system TEXT
event_id TEXT
order_id TEXT
event_type TEXT           -- PAYMENT_CAPTURED, REFUND, ...
paid_amount NUMERIC(14,2)
currency TEXT
event_at TIMESTAMPTZ
ingested_at TIMESTAMPTZ
~~~

Trong bài này, ta khảo sát **ngày 01/11/2026 theo UTC+07**, theo thời điểm `ingested_at`. Giả định `ingest_id` luôn tồn tại để bảo toàn đường dẫn truy vết; nếu `ingested_at` thiếu, cần ghi lỗi ngay ở bước đầu tiếp nhận hoặc một nguồn log ngoài bảng.

Đặc tả thử nghiệm:

| Rule | Điều kiện áp dụng | Phép kiểm tra | Severity mặc định | Action của dòng |
| --- | --- | --- | --- | --- |
| `KEY-EVENT-01` | Mọi lần tiếp nhận thuộc phạm vi. | `tenant_id`, `source_system`, `event_id` hiện diện. | `CRITICAL` khi ghi sổ cần idempotency. | `QUARANTINE_RECORD` |
| `VAL-CAPTURE-01` | `event_type = PAYMENT_CAPTURED`. | `paid_amount > 0` và `currency` thuộc danh mục hỗ trợ. | `HIGH` | `QUARANTINE_RECORD` |
| `TIM-CAPTURE-01` | `event_type = PAYMENT_CAPTURED`, luồng cần xử lý trong 2 phút. | `event_at` tồn tại; `ingested_at >= event_at`; độ trễ không quá 2 phút. | `HIGH` | `WARN_AND_ESCALATE`, kết hợp đánh giá khả năng sử dụng dữ liệu quá hạn. |

**Ngoại lệ nghiệp vụ:** `REFUND` có thể biểu diễn số tiền âm theo hợp đồng, nên **không dùng `VAL-CAPTURE-01` để kết luận refund lỗi**. Cần rule hoàn tiền riêng, không miễn trừ tùy tiện. **Kiểm tra uniqueness:** sự kiện gửi lại cần kiểm tra theo khóa `(tenant_id, source_system, event_id)` và payload trước khi kết luận trùng xử lý; không tự đếm mọi lần tiếp nhận lặp là giao dịch tiền trùng.

### 6.1. SQL gắn sự kiện thất bại với severity và hành động

Truy vấn PostgreSQL sau chỉ xuất ra **các vi phạm**, mỗi lần tiếp nhận có thể có nhiều dòng kết quả nếu vi phạm nhiều rule. Nó **không thực hiện** gửi cảnh báo hay di chuyển dữ liệu; đó là công việc của pipeline sau khi nhận kết quả.

~~~sql
WITH scoped AS (
    SELECT
        ingest_id,
        tenant_id, source_system, event_id, order_id,
        event_type, paid_amount, currency, event_at, ingested_at
    FROM stg_payment_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
), classified AS (
    SELECT
        *,
        (
            tenant_id IS NULL OR BTRIM(tenant_id) = ''
            OR source_system IS NULL OR BTRIM(source_system) = ''
            OR event_id IS NULL OR BTRIM(event_id) = ''
        ) AS bad_event_key,
        (
            event_type = 'PAYMENT_CAPTURED'
            AND (
                paid_amount IS NULL OR paid_amount <= 0
                OR currency IS NULL
                OR currency NOT IN ('VND', 'USD')
            )
        ) AS bad_capture_values,
        (
            event_type = 'PAYMENT_CAPTURED'
            AND (
                event_at IS NULL OR ingested_at < event_at
                OR ingested_at > event_at + INTERVAL '2 minutes'
            )
        ) AS bad_capture_timeliness
    FROM scoped
)
SELECT
    c.ingest_id, c.tenant_id, c.source_system, c.event_id,
    rules.rule_id,
    rules.severity,
    rules.suggested_action,
    'FAIL' AS result
FROM classified AS c
CROSS JOIN LATERAL (
    VALUES
        ('KEY-EVENT-01', 'CRITICAL', 'QUARANTINE_RECORD',
         c.bad_event_key),
        ('VAL-CAPTURE-01', 'HIGH', 'QUARANTINE_RECORD',
         c.bad_capture_values),
        ('TIM-CAPTURE-01', 'HIGH', 'WARN_AND_ESCALATE',
         c.bad_capture_timeliness)
) AS rules(rule_id, severity, suggested_action, violated)
WHERE rules.violated IS TRUE
ORDER BY c.ingest_id, rules.rule_id;
~~~

**Các giả định và giới hạn:**

- `bad_capture_values` và `bad_capture_timeliness` chỉ có ý nghĩa với `PAYMENT_CAPTURED`. Nếu `event_type` NULL hoặc ngoài miền, phải có **rule riêng về tính hợp lệ của loại sự kiện**; trạng thái chưa đủ ngữ cảnh không được hiểu là PASS.
- Câu truy vấn dùng mốc `ingested_at` để xác định phạm vi; thiếu thời điểm nạp **không thuộc tập quan sát ở đây**. Cần bước kiểm tra trước đó/đối soát nguồn để tránh bỏ sót.
- Rule thời gian đo **độ trễ tiếp nhận**, không nhất thiết là thời điểm sẵn sàng cho quyết định chống gian lận. Nếu SLA yêu cầu `ready_at`, phải đo đúng cột đó và có chính sách cho dữ liệu chưa sẵn sàng.
- Truy vấn chưa đo accuracy so với sổ cái, chưa phát hiện **idempotency** hay duplicate trên nhiều dòng; phải bổ sung phép đối soát và kiểm tra khóa nghiệp vụ ở bước riêng.
- Severity và action trong `VALUES` chỉ là **cấu hình học tập**. Trong production nên dùng rule registry có version và được phê duyệt.

### 6.2. Tổng hợp số lỗi theo nhóm và đánh giá khả năng chặn tập

Giả sử hệ thống lưu mỗi kết quả đánh giá trong `dq_rule_results`:

~~~text
run_id TEXT
ingest_id BIGINT
source_system TEXT
rule_id TEXT
severity TEXT
result TEXT
action TEXT
assessed_at TIMESTAMPTZ
~~~

Để xác định **nguồn nào cần ưu tiên**, kết hợp kết quả lỗi với số lượng đầu vào của cùng kỳ. Truy vấn dưới giả định các lỗi đã được ghi vào `dq_rule_results` với `run_id = 'dq-run-20261101'` và mỗi cặp `(run_id, ingest_id, rule_id)` xuất hiện tối đa một lần:

~~~sql
WITH source_volume AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''),
                 '__UNKNOWN_SOURCE__') AS source_group,
        COUNT(*) AS input_rows
    FROM stg_payment_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
    GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                      '__UNKNOWN_SOURCE__')
), errors_by_source AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''),
                 '__UNKNOWN_SOURCE__') AS source_group,
        COUNT(DISTINCT ingest_id) AS affected_input_rows,
        COUNT(*) AS failed_checks,
        COUNT(*) FILTER (
            WHERE severity = 'CRITICAL'
        ) AS critical_checks
    FROM dq_rule_results
    WHERE run_id = 'dq-run-20261101'
      AND result = 'FAIL'
    GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                      '__UNKNOWN_SOURCE__')
)
SELECT
    v.source_group, v.input_rows,
    COALESCE(e.affected_input_rows, 0) AS affected_input_rows,
    COALESCE(e.failed_checks, 0) AS failed_checks,
    COALESCE(e.critical_checks, 0) AS critical_checks,
    ROUND(
        100.0 * COALESCE(e.affected_input_rows, 0)
        / NULLIF(v.input_rows, 0), 2
    ) AS affected_rows_pct
FROM source_volume AS v
LEFT JOIN errors_by_source AS e
    ON e.source_group = v.source_group
ORDER BY affected_rows_pct DESC, v.input_rows DESC;
~~~

**`failed_checks` khác `affected_input_rows`:** một dòng có thể vi phạm nhiều quy tắc. Mẫu số phải là **đúng tập đã được kiểm tra trong run**; khi có thêm loại trừ, batch khác hoặc thất bại kiểm tra, không được dùng một tập nguồn rộng hơn để tính tỷ lệ. Truy vấn `source_volume` chỉ là ví dụ khi bảo đảm input và run có cùng phạm vi. Nếu cần phân tích theo **sự kiện logic**, phải xác minh khóa và khử lặp trước, thay mẫu số tương ứng.

Tỷ lệ theo nguồn giúp phát hiện lỗi cục bộ. Ví dụ nguồn POS có 20/100 bản ghi lỗi (20%) có thể đáng điều tra hơn tỷ lệ toàn hệ thống 0,5%, nhất là khi phục vụ giao dịch tại quầy. Việc chỉ nhìn tỷ lệ tổng thể có thể che khuất một nguồn nhỏ nhưng rủi ro cao.

## 7. Java: tách phát hiện vi phạm khỏi quyết định định tuyến

Java có thể triển khai quy tắc chất lượng **tại thời điểm tiếp nhận**. Thiết kế nên tách:

- **Phát hiện lỗi:** trả về mã rule, mức nghiêm trọng và chi tiết có thể truy vết.
- **Chính sách phản ứng:** quyết định bản ghi được đưa đi đâu và thông báo cho ai, dựa vào nhiều lỗi đồng thời và ngữ cảnh sử dụng.

Ví dụ Java 17+:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

enum Severity { CRITICAL, HIGH, MEDIUM, LOW }
enum Route { ACCEPT, WARN_AND_ACCEPT, QUARANTINE }

record PaymentEvent(
        String eventId, String orderId, String eventType,
        BigDecimal paidAmount, String currency,
        Instant eventAt, Instant ingestedAt) {}

record Violation(String ruleId, Severity severity, String reason) {}
record Decision(Route route, List<Violation> violations) {}

final class PaymentQualityPolicy {
    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    static Decision evaluate(PaymentEvent e) {
        List<Violation> errors = new ArrayList<>();
        if (e == null) {
            errors.add(new Violation(
                    "INPUT-STRUCTURE-01", Severity.CRITICAL,
                    "Missing event object"));
            return new Decision(Route.QUARANTINE, List.copyOf(errors));
        }

        if (blank(e.eventId()) || blank(e.orderId())) {
            errors.add(new Violation(
                    "KEY-PAY-01", Severity.CRITICAL,
                    "Missing event or order identifier"));
        }

        if (blank(e.eventType())
                || !Set.of("PAYMENT_CAPTURED", "REFUND")
                       .contains(e.eventType())) {
            errors.add(new Violation(
                    "VAL-EVENT-TYPE-01", Severity.HIGH,
                    "Unknown event type"));
        } else if ("PAYMENT_CAPTURED".equals(e.eventType())) {
            if (e.paidAmount() == null
                    || e.paidAmount().signum() <= 0
                    || e.currency() == null
                    || !Set.of("VND", "USD").contains(e.currency())) {
                errors.add(new Violation(
                        "VAL-CAPTURE-01", Severity.HIGH,
                        "Invalid captured amount or currency"));
            }
            if (e.eventAt() == null || e.ingestedAt() == null) {
                errors.add(new Violation(
                        "TIM-CAPTURE-01", Severity.HIGH,
                        "Missing timestamp"));
            } else {
                Duration lag = Duration.between(
                        e.eventAt(), e.ingestedAt());
                if (lag.isNegative()
                        || lag.compareTo(Duration.ofMinutes(2)) > 0) {
                    errors.add(new Violation(
                            "TIM-CAPTURE-01", Severity.HIGH,
                            "Unexpected or excessive ingestion delay"));
                }
            }
        }

        boolean needsQuarantine = errors.stream().anyMatch(v ->
                v.ruleId().startsWith("KEY-")
                || v.ruleId().startsWith("VAL-"));

        Route route = needsQuarantine ? Route.QUARANTINE
                : errors.isEmpty() ? Route.ACCEPT
                : Route.WARN_AND_ACCEPT;

        return new Decision(route, List.copyOf(errors));
    }
}
~~~

**Cách đọc:** một sự kiện `PAYMENT_CAPTURED` vừa thiếu `event_id` vừa đến muộn có **hai vi phạm**; kết quả định tuyến là **QUARANTINE** vì lỗi khóa khiến không thể nhận diện giao dịch an toàn. Sự kiện chỉ trễ được gắn **WARN_AND_ACCEPT** trong ví dụ; downstream vẫn phải quyết định có được dùng cho chức năng yêu cầu đúng hạn không. Severity `HIGH` không có nghĩa luôn cách ly; action tùy cơ chế bảo vệ điểm sử dụng.

**Hạn chế của mã minh họa:** chỉ kiểm tra một bản ghi, chưa chứng minh uniqueness, accuracy hoặc consistency với nguồn bên ngoài. Với `REFUND`, cần viết rule số tiền riêng. Mã Java kiểm tra thiếu `order_id` trong khi SQL ví dụ kiểm tra khóa `tenant_id/source_system/event_id`: **đây là hai rule và hai điểm kiểm soát khác nhau**; khi triển khai cùng một `rule_id`, phải thống nhất đúng điều kiện trong rule registry và bộ ca kiểm thử chung.

### Ca kiểm thử quyết định hành động

| Ca | Vi phạm | Severity theo ví dụ | Route mong đợi |
| --- | --- | --- | --- |
| A | Sự kiện thanh toán hợp lệ, timestamp hợp lệ. | Không có. | `ACCEPT` |
| B | Thanh toán thiếu `order_id`. | `CRITICAL`. | `QUARANTINE` |
| C | Currency ngoài danh mục cho `PAYMENT_CAPTURED`. | `HIGH`. | `QUARANTINE` |
| D | Chỉ đến trễ hơn 2 phút. | `HIGH`. | `WARN_AND_ACCEPT`, kèm cảnh báo và hạn chế ở downstream. |
| E | Vừa thiếu khóa vừa trễ. | `CRITICAL` và `HIGH`. | `QUARANTINE`; giữ cả hai mã vi phạm. |
| F | `event_type` không biết. | `HIGH`. | `QUARANTINE` cho tới khi xác định được ngữ cảnh. |

## 8. Chính sách gộp nhiều lỗi, nâng cấp mức nghiêm trọng và chặn xuất bản

Một bản ghi có thể vi phạm nhiều rule cùng lúc. Không nên lấy **trung bình severity** để hạ mức nguy hiểm của lỗi trọng yếu. Một hướng tiếp cận minh bạch là:

1. **Lưu tất cả vi phạm** với mã rule và bằng chứng.
2. Chọn **severity cao nhất** cho mục đích điều phối bản ghi, nếu cùng thang mức đã phê duyệt.
3. Hợp nhất **các hành động cần thực hiện** theo ràng buộc nghiệp vụ: cách ly bản ghi, cảnh báo, dừng xuất bản, thử lại kiểm tra; không để một hành động nhẹ ghi đè hành động an toàn hơn.
4. Đánh giá **hành động cấp tập** từ số lượng, tỷ lệ, nhóm ảnh hưởng, mức độ hoàn tất, lỗi đối soát và phụ thuộc downstream.
5. Ghi cả **quyết định tự động** và **quyết định thủ công**, người thực hiện và lý do thay đổi.

### Ví dụ về ngưỡng giám sát

Giả sử trong cửa sổ 15 phút có **2.000 lần tiếp nhận**:

| Rule | Số lần tiếp nhận vi phạm | Tỷ lệ trên lần tiếp nhận | Minh họa hướng xử lý |
| --- | ---: | ---: | --- |
| Thiếu khóa nhận diện sự kiện thanh toán | 6 | 0,30% | Cách ly **cả 6**, cảnh báo ngay vì ảnh hưởng idempotency; không chờ vượt 1%. |
| Amount/currency không hợp lệ | 14 | 0,70% | Cách ly **14**, kiểm tra nguồn phát sinh và sai khác theo loại sự kiện. |
| Độ trễ vượt ngưỡng 2 phút | 230 | 11,50% | Cảnh báo hệ thống thời gian thực; xem mức ảnh hưởng của luồng tại điểm ra quyết định. |

Một dòng có thể thuộc nhiều nhóm lỗi. Vì vậy **6 + 14 + 230 = 250** chỉ là tổng **số lần vi phạm được ghi** theo ba rule, **không chứng minh có 250 dòng khác nhau bị ảnh hưởng**.

Chỉ số cảnh báo phải báo rõ **mẫu số đã đánh giá**, cửa sổ, nguồn, rule version, trạng thái xử lý và số dòng đã cách ly. Ngưỡng là **ví dụ**, cần được Data Owner duyệt trước khi áp dụng thực tế.

### Dữ liệu nguồn không gửi cũng có thể là sự cố

Một pipeline ngừng nhận sự kiện có thể báo tỷ lệ `FAIL = 0%` chỉ vì **không có bản ghi nào để kiểm tra**. Cần đo thêm:

- Số sự kiện/lần tiếp nhận theo **nguồn kỳ vọng** và cửa sổ thời gian.
- Số lượng kỳ vọng từ manifest, sequence hoặc hệ thống nguồn.
- Độ trễ từ nguồn đến điểm sử dụng, trạng thái retry/dead-letter và số bản ghi chờ.
- Trạng thái `NO_DATA`, `CHECK_ERROR`, `UNKNOWN_CONTEXT`, số lần miễn trừ và bản ghi bị cách ly.

Không tự động kết luận **đạt 100%** khi mẫu số bằng 0, hoặc coi một nguồn không có dữ liệu là không liên quan khi nguồn đó đáng lẽ phải phát sinh sự kiện.

## 9. Khôi phục sau vi phạm: từ cách ly đến nạp lại có kiểm soát

Quyết định `QUARANTINE_RECORD` chỉ là bước đầu của vòng đời xử lý vấn đề. Nếu bản ghi lỗi tồn tại mãi trong vùng cách ly, chất lượng downstream có thể trông tốt nhưng **tập dữ liệu vẫn thiếu**.

~~~mermaid
flowchart TD
    A[Nhận dữ liệu và lưu bản gốc] --> B[Áp dụng rule theo mục đích sử dụng]
    B --> C{Kết quả?}
    C -->|PASS| D[Đi tiếp theo chính sách]
    C -->|FAIL/UNKNOWN_CONTEXT| E[Định severity và action]
    C -->|CHECK_ERROR| F[Thử lại có giới hạn / giữ trạng thái chưa xác minh]
    E --> G{Có nguy cơ ảnh hưởng dữ liệu phục vụ?}
    G -->|Có| H[Cách ly/giữ batch/chặn xuất bản đúng phạm vi]
    G -->|Không| I[Ghi cảnh báo và tiếp tục có điều kiện]
    F --> H
    H --> J[Điều tra nguồn + sửa dữ liệu/quy tắc]
    I --> J
    J --> K[Nạp lại idempotent, chạy kiểm tra]
    K --> L[Đối soát đủ số lượng + chứng minh điều kiện khôi phục]
    L --> M[Đóng issue và theo dõi tái phát]
    D --> N[Giám sát các chỉ số liên tục]
    M --> N
~~~

Các bước khôi phục quan trọng:

1. **Bảo toàn bản gốc:** lưu tham chiếu bất biến, nguồn, khóa vật lý, thời gian, phiên bản rule, mã lỗi; tránh sửa đè khiến không thể truy vết.
2. **Phân loại nguyên nhân:** dữ liệu nguồn sai, mapping/transform sai, mất dữ liệu, đồng hồ lệch, lỗi retry, hay kiểm tra không chạy được.
3. **Chọn nơi sửa:** ưu tiên sửa tại nguồn hoặc quy tắc chuyển đổi nếu có thể; không tự điền `0`, `UNKNOWN` hay xoá dòng để làm đẹp tỷ lệ.
4. **Nạp lại có idempotency:** dùng khóa sự kiện và quy tắc phiên bản; kiểm tra để backfill không tạo xử lý trùng, nhất là ở luồng thanh toán.
5. **Đối soát độ đầy đủ sau khắc phục:** so số dòng/quy mô nghiệp vụ với manifest, snapshot nguồn và báo cáo phụ thuộc.
6. **Xác nhận điều kiện mở chặn:** owner chấp thuận, rule được chạy lại, số lỗi trọng yếu đã xử lý; công bố rõ phần còn hạn chế.

Độ trễ đã xảy ra **không thể được xóa khỏi lịch sử** bằng việc nạp lại: một sự kiện đến quá muộn vẫn vi phạm SLA ở kỳ cũ, dù dữ liệu cuối cùng đã có mặt. Theo dõi riêng **phục hồi tính đầy đủ** và **kết quả timeliness gốc**.

## 10. Giám sát, ghi sự cố và quyền quyết định

Một bản ghi lỗi nên có tối thiểu:

~~~text
run_id               : dq-20261101-001
rule_id / version    : KEY-EVENT-01 / v1.0
dataset / scope      : stg_payment_events / 2026-11-01, UTC+07
source / ingest_id   : WEB / <tham chiếu nội bộ an toàn>
result               : FAIL
severity             : CRITICAL
action               : QUARANTINE_RECORD
detected_at          : <thời điểm>
evidence             : <tham chiếu bản gốc và điều kiện vi phạm>
owner                : Data Engineering + Payment Owner
ticket / decision    : <mã sự cố / trạng thái xử lý>
reprocess_attempts   : 0
resolved_at          : <chưa có>
~~~

Khi dùng dữ liệu thật, không đặt thông tin nhạy cảm hoặc toàn bộ payload thanh toán vào log phổ biến; nên lưu tham chiếu và áp dụng quyền truy cập phù hợp.

| Chủ thể | Trách nhiệm chính |
| --- | --- |
| **Data Owner / nghiệp vụ sử dụng** | Chốt mức rủi ro, điểm sử dụng trọng yếu, ngưỡng, quyền miễn trừ và điều kiện chấp nhận xuất bản. |
| **Data Engineering** | Triển khai rule, ghi bằng chứng, cách ly, retry, idempotency và nạp bù. |
| **Service/Platform Operations** | Giám sát sức khỏe pipeline, điều phối sự cố, cảnh báo và kiểm tra khả năng phục hồi. |
| **Nguồn dữ liệu / chủ sở hữu hệ thống nguồn** | Điều tra giá trị sai, sửa dữ liệu ở nguồn, xác nhận định danh và hợp đồng giao nhận. |
| **Người phụ trách báo cáo/downstream** | Xác nhận tác động và kiểm tra kết quả sau khi nạp lại; chỉ mở chặn khi dữ liệu phù hợp mục đích sử dụng. |

Dashboard nên thể hiện **tỷ lệ FAIL theo rule**, số bản ghi ảnh hưởng **phân biệt**, số lỗi **CRITICAL/HIGH**, tỷ lệ `CHECK_ERROR`, số bản ghi `QUARANTINE`, thời gian tồn đọng và khả năng đối soát sau backfill. Luôn phân nhóm theo **nguồn, tenant, loại giao dịch, phiên bản, thời gian**; một nhóm nhỏ có thể có lỗi nghiêm trọng dù tỷ lệ tổng thể đẹp.

## 11. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mọi rule `FAIL` đều dừng toàn pipeline. | Gián đoạn diện rộng vì lỗi không trọng yếu. | Định hành động theo **điểm sử dụng, severity và cấp bản ghi/nhóm/tập**. |
| Lỗi trọng yếu được bỏ qua vì tỷ lệ dưới 1%. | Một giao dịch nghiêm trọng có thể gây quyết định sai. | Ràng buộc **zero tolerance** theo nghiệp vụ khi cần, không áp mọi ngưỡng cho mọi rule. |
| Lỗi query/timeout được coi là PASS. | Dữ liệu chưa kiểm chứng đi vào hệ thống quan trọng. | Dùng `CHECK_ERROR` riêng và chính sách thử lại/chặn phù hợp. |
| Cộng số lỗi của nhiều rule để ra số dòng lỗi. | Một dòng vi phạm nhiều rule bị tính nhiều lần. | Đếm `DISTINCT` theo khóa và grain đúng; báo số lần vi phạm riêng. |
| `NOT_APPLICABLE` hoặc `EXEMPTED` được tính là PASS. | Chỉ số chất lượng tăng giả tạo. | Báo riêng trạng thái và tỷ lệ trên mẫu số rõ ràng. |
| Xóa dữ liệu cách ly rồi báo pipeline hết lỗi. | Mất bản ghi, mất bằng chứng và sai đầy đủ dữ liệu. | Bảo toàn raw, quản lý quarantine, đối soát và nạp lại. |
| Luôn retry dữ liệu sai định dạng/khóa thiếu. | Tăng tải và tạo vòng lỗi không kết thúc. | Retry **lỗi tạm thời**, sửa dữ liệu cố định ở nguồn. |
| Thấy trùng event ID là xóa bản ghi ngay. | Có thể mất payload xung đột và không biết có xử lý tiền trùng. | Kiểm tra khóa, payload, idempotency và log downstream. |
| Chỉ báo tỷ lệ lỗi toàn hệ thống. | Lỗi nghiêm trọng ở một nguồn bị che khuất. | Theo nhóm và điểm sử dụng, có số lượng/tỷ lệ và ngưỡng riêng. |
| Sau backfill, đánh dấu sự kiện cũ là “đúng hạn”. | Làm sai lịch sử SLA. | Giữ timestamp gốc, đo riêng tính kịp thời và phục hồi đầy đủ. |

## 12. Bài tập thực hành

Một pipeline có **2.000 sự kiện thanh toán** trong cửa sổ 15 phút đã chốt. Giả sử các phép kiểm tra đều áp dụng đúng phạm vi, nguồn và khóa. Profiling ghi nhận:

- **6 sự kiện** thiếu khóa nhận diện thanh toán; chủ sở hữu nghiệp vụ xác định không được đưa các sự kiện đó vào quá trình ghi sổ.
- **14 sự kiện** `PAYMENT_CAPTURED` có `paid_amount <= 0` hoặc currency ngoài danh mục được phép.
- **230 sự kiện** đến muộn hơn giới hạn thời gian thực **2 phút**.
- Trong 6 sự kiện thiếu khóa, có **4 sự kiện cũng đến muộn**; chưa biết các nhóm lỗi còn lại có giao nhau không.
- Nguồn POS là nguồn trọng yếu và có **100 sự kiện**, trong đó **40 sự kiện đến muộn**.
- Một yêu cầu đối soát với sổ cái bị **timeout**, chưa biết tiền của nhóm liên quan có khớp hay không.

**Câu hỏi:**

1. Tính tỷ lệ thiếu khóa, tỷ lệ giá trị không hợp lệ và tỷ lệ đến muộn trên 2.000 sự kiện.
2. Có thể khẳng định có \(6+14+230=250\) sự kiện **phân biệt** lỗi không? Vì sao?
3. Đề xuất severity và action **ở cấp bản ghi** cho ba loại vi phạm, chỉ rõ những điểm cần chủ sở hữu nghiệp vụ xác nhận.
4. Tính tỷ lệ đến muộn của riêng POS. Vì sao phải đưa kết quả này vào bảng nhóm ngay cả khi tỷ lệ toàn hệ thống không quá lớn?
5. Timeout đối soát phải là `FAIL` hay `CHECK_ERROR`? Có thể công bố dữ liệu thanh toán “đã đối soát” không?
6. Sau khi nạp lại thành công 230 sự kiện trễ, có thể sửa lại chỉ số timeliness của kỳ cũ thành 100% không?
7. Đề xuất **điều kiện mở chặn và đóng sự cố**, bao gồm bằng chứng kiểm tra lại và chủ sở hữu phê duyệt.

### Gợi ý đáp án

1. Thiếu khóa: \(6/2.000=0{,}30\%\). Giá trị sai: \(14/2.000=0{,}70\%\). Đến muộn: \(230/2.000=11{,}50\%\). Các tỷ lệ này sử dụng **cùng mẫu số sự kiện** theo giả định bài tập; hệ thống thật phải xác nhận số sự kiện logic và điều kiện áp dụng.
2. **Không.** Ít nhất bốn sự kiện nằm trong cả hai nhóm thiếu khóa và trễ. Có thể còn giao nhau với lỗi giá trị nên tổng số sự kiện phân biệt không thể suy ra chỉ bằng cộng số vi phạm.
3. Ví dụ: thiếu khóa `CRITICAL → QUARANTINE_RECORD`; giá trị sai `HIGH → QUARANTINE_RECORD`; trễ `HIGH → ALERT_INCIDENT` và hạn chế chức năng yêu cầu thời gian thực. Nếu luồng ghi tiền vẫn có thể xử lý dữ liệu trễ một cách đúng đắn, hành động có thể là cảnh báo thay vì cách ly; phải dựa trên rủi ro thực tế.
4. POS đến muộn \(40/100=40\%\), cao hơn tỷ lệ toàn hệ thống \(11{,}50\%\). Nhóm POS cần được xem xét độc lập vì lỗi cục bộ có thể ảnh hưởng mạnh đến giao dịch tại quầy.
5. **CHECK_ERROR** vì chưa chạy xong phép đối soát. Chưa được khẳng định “đã đối soát thành công”; cần retry giới hạn hoặc giữ dữ liệu ở trạng thái chưa xác minh theo mức rủi ro.
6. **Không.** Nạp bù cải thiện **tính đầy đủ của dữ liệu đã nhận**, không làm thay đổi sự kiện đã trễ so với thời hạn ban đầu; cần giữ nguyên các mốc thời gian và kết quả đánh giá lịch sử.
7. Cần xác nhận dữ liệu gốc đã sửa, mọi bản ghi liên quan được kiểm tra lại, các khóa idempotency hợp lệ, số lượng và tiền được đối soát, kết quả công bố có phạm vi và as-of rõ ràng; chủ sở hữu nghiệp vụ liên quan phê duyệt mở chặn và tiếp tục giám sát lỗi tái phát.

## Ghi nhớ

- **Severity** mô tả hậu quả; **priority** mô tả thứ tự xử lý; **action** là hành động đối với bản ghi, nhóm hoặc tập dữ liệu. Không đồng nhất ba khái niệm.
- `FAIL`, `UNKNOWN_CONTEXT` và `CHECK_ERROR` là những tình huống khác nhau; **không kiểm tra được** không có nghĩa **đạt**.
- Hành động phù hợp phải dựa trên **mục đích sử dụng và mức rủi ro**, có thể từ log/cảnh báo đến cách ly bản ghi, giữ nhóm hoặc chặn xuất bản.
- Dữ liệu lỗi phải được **bảo toàn, truy vết, sửa tại nguồn khi có thể, nạp lại idempotent và đối soát**, không xóa im lặng để tăng tỷ lệ PASS.
- Báo **tử số, mẫu số, số bản ghi ảnh hưởng phân biệt, số lần vi phạm, severity và nhóm nguồn** để không che khuất lỗi cục bộ.
- Một bộ kiểm soát `DATA_QUALITY` tốt gắn sáu chiều chất lượng với **quy tắc đo bằng SQL/Java**, cảnh báo, trách nhiệm vận hành, giám sát pipeline và điều kiện sử dụng dữ liệu đáng tin cậy.
