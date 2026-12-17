# Điều phối phụ thuộc, lịch chạy và kiểm tra sau khi nạp

Một hệ thống **Business Intelligence (BI)** không chỉ cần công thức KPI đúng: báo cáo còn phải sử dụng **dữ liệu đúng kỳ, đã nạp đủ và đã kiểm tra**. Nếu dashboard được làm mới trước khi nhận dữ liệu hoàn tiền, doanh thu có thể bị ghi cao hơn. Nếu job được chạy lại bằng cách nối thêm dữ liệu, giao dịch có thể bị đếm hai lần. Nếu đối soát thất bại mà dữ liệu vẫn được công bố, quyết định kinh doanh có thể dựa trên số liệu sai.

Bài thuộc chương **Tích hợp dữ liệu** của module **BUSINESS_INTELLIGENCE**, tập trung vào **phụ thuộc giữa các tác vụ**, **điều kiện sẵn sàng của nguồn**, **lịch chạy**, **quality gate sau nạp**, **cơ chế retry/backfill** và **phát hành dữ liệu** cho Excel, Power BI, Tableau hoặc Looker. Các ví dụ là **tình huống giả định**, không đại diện cho dữ liệu hoặc cam kết vận hành của doanh nghiệp cụ thể.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **kích hoạt theo lịch**, **phụ thuộc tác vụ** và **điều kiện dữ liệu thực sự sẵn sàng**.
2. Vẽ đồ thị điều phối có hướng không chu trình (*DAG*) từ nguồn đến báo cáo và chỉ rõ điều kiện hoàn tất của từng công việc.
3. Xây dựng lịch chạy theo **ngày nghiệp vụ, múi giờ, mốc chốt, độ trễ và hạn báo cáo**.
4. Kiểm tra dữ liệu sau nạp ở nhiều lớp: schema, khóa, grain, độ bao phủ, đối soát và KPI.
5. Chạy lại, retry, backfill an toàn; tránh ghi đè hoặc công bố dữ liệu chưa đạt yêu cầu.
6. Xác minh dữ liệu ở công cụ BI và thiết lập cảnh báo, nhật ký, người xử lý sự cố.

## 1. Ba câu hỏi cốt lõi của điều phối

| Khái niệm | Câu hỏi | Đầu ra phải xác định |
|---|---|---|
| **Dependency — phụ thuộc** | Bước B chỉ được chạy sau những bước nào? | Tập công việc, dữ liệu và quyền cần được xác nhận |
| **Schedule — lịch chạy** | Khi nào hệ thống thử chạy công việc? | Lịch ngày/giờ, múi giờ, hạn chờ và cơ chế kích hoạt |
| **Post-load validation — kiểm tra sau nạp** | Sau khi nạp, dữ liệu có đủ tin cậy để sử dụng? | Quy tắc kiểm thử, kết quả đối soát và quyết định phát hành |

Một lệnh “chạy lúc 06:30” chỉ có nghĩa là **đến giờ kích hoạt**. Nó không chứng minh nguồn đã hoàn tất xuất file. Thông báo “nạp file thành công” không chứng minh file chứa đủ giao dịch hoặc có khóa duy nhất. Và “bảng mart đã cập nhật” không chứng minh dashboard đã refresh xong: mô hình BI hoặc extract có thể đang dùng bản trước.

Một pipeline BI đáng tin trả lời được: **báo cáo kỳ nào, tính theo nguồn và mốc chốt nào, đã qua bài kiểm tra nào, được xuất bản từ lượt chạy nào?**

## 2. Thiết kế đồ thị phụ thuộc (DAG)

### 2.1. Mỗi tác vụ có đầu vào, đầu ra và điều kiện hoàn tất

**DAG (*Directed Acyclic Graph*)** gồm các tác vụ kết nối bằng cạnh có hướng, không tạo vòng lặp. Tác vụ phía sau chỉ chạy khi các điều kiện phía trước đạt.

~~~mermaid
flowchart TD
    A["Nguồn orders sẵn sàng"] --> D["Nạp staging"]
    B["Nguồn payments sẵn sàng"] --> D
    C["Snapshot refunds đến mốc T sẵn sàng"] --> D
    D --> E["Kiểm tra cấu trúc, khóa và độ bao phủ"]
    E --> F["Chuẩn hóa và tính KPI"]
    F --> G["Đối soát với nguồn kiểm soát"]
    G --> H["Phát hành mart/partition chính thức"]
    H --> I["Làm mới semantic model / extract"]
    I --> J["Kiểm tra hiển thị và thông báo"]
~~~

Ba nguồn A, B, C có thể được kiểm tra **song song**. D là điểm hội tụ, cần xác nhận **đủ cả ba nguồn bắt buộc**. Khi E hoặc G thất bại, các bước H–J phải bị chặn; không tự coi trạng thái upstream “đã chạy” là “đã đạt”.

Có thể triển khai DAG bằng Apache Airflow, Prefect, Dagster hoặc công cụ điều phối khác. Công cụ chỉ thực hiện quy tắc đã khai báo; chính nhóm BI/data phải quyết định **“đủ dữ liệu”** và **“qua kiểm soát”** nghĩa là gì.

### 2.2. Các loại phụ thuộc cần ghi nhận

| Phụ thuộc | Ví dụ | Bằng chứng trước khi cho bước sau chạy |
|---|---|---|
| **Công việc** | Tạo mart sau nạp staging | Upstream thành công cho **đúng kỳ và phiên bản** |
| **Dữ liệu** | Tính doanh thu sau khi có hoàn tiền | Manifest, watermark, số lượng và phạm vi đủ |
| **Schema/hợp đồng** | Chỉ nhận nguồn có các cột và kiểu hợp lệ | Kiểm tra hợp đồng dữ liệu và khóa |
| **Nghiệp vụ** | Xuất bản sau khi đối soát tiền | Rule KPI được chấp thuận, chênh lệch trong ngưỡng đã duyệt |
| **Môi trường** | Làm mới semantic model cần kết nối còn hiệu lực | Tài khoản dịch vụ, quyền và cấu hình được kiểm tra |
| **Phê duyệt** | Thay công thức KPI chính thức | Người sở hữu KPI duyệt phiên bản và ngày hiệu lực |

Phân biệt **phụ thuộc bắt buộc** với **phụ thuộc tùy chọn**. Nếu báo cáo doanh thu không sử dụng dữ liệu tiếp thị, sự cố ở dữ liệu tiếp thị không nhất thiết phải chặn báo cáo doanh thu. Danh sách điều kiện phải gắn với **từng sản phẩm dữ liệu**.

### 2.3. Hợp đồng đầu vào/đầu ra của tác vụ

Mỗi tác vụ nên ghi rõ:

- **Đầu vào:** source ID, partition, ngày nghiệp vụ, phiên bản schema, mốc snapshot.
- **Đầu ra:** tên bảng/file, grain, partition và phiên bản.
- **Điều kiện thành công:** số dòng, khóa duy nhất, khoảng thời gian bao phủ, kết quả kiểm thử.
- **Quy tắc khi lỗi:** timeout, retry, chặn downstream, cảnh báo ai.
- **Quy tắc chạy lại:** ghi đè partition, upsert hay xử lý event theo khóa?
- **Chủ sở hữu:** ai nhận sự cố và có quyền cho phép phát hành ngoại lệ?

Không nên gộp nhận nguồn, tính KPI, đối soát và refresh dashboard thành một bước duy nhất không có mốc trung gian. Khi thất bại, người vận hành phải biết lỗi ở **nguồn, biến đổi, đối soát hay tiêu thụ báo cáo**.

## 3. Kiểm tra điều kiện dữ liệu sẵn sàng (*readiness*)

### 3.1. Vì sao “file đã có” chưa đủ?

Một file có thể xuất hiện khi hệ nguồn mới ghi một nửa. Một partition có thể có số dòng nhưng thiếu kênh APP. Một watermark theo thời gian nạp có thể tiến lên trong khi sự kiện xảy ra trước đó vẫn gửi đến muộn.

Các tín hiệu readiness thường dùng:

1. **Manifest/marker hoàn tất:** nguồn xác nhận đã xuất đủ file/partition và phạm vi tương ứng.
2. **Watermark được định nghĩa:** thời gian sự kiện hoặc mốc dữ liệu đã được phủ đến đâu, áp dụng chính sách late arrival nào.
3. **Đối soát với nguồn kiểm soát:** số bản ghi, giao dịch, số tiền hoặc checksum theo cùng phạm vi.
4. **Schema và khóa:** đúng cột, kiểu, grain, quy tắc duy nhất và khóa liên kết.
5. **Phạm vi đầy đủ:** kênh, khu vực, trạng thái và ngày cần cho KPI đều hiện diện hoặc có giải thích.
6. **Kỳ dữ liệu được chốt:** không nhầm lẫn số liệu đang mở với số chính thức.

Với nguồn file, có thể xuất ra vị trí tạm và chỉ phát marker hoàn tất khi ghi xong. Với API hoặc luồng sự kiện, cần chính sách nhận đủ đến watermark và xử lý độ trễ. **Ngủ chờ cố định vài phút** không thay thế một tín hiệu hoàn tất đáng tin.

### 3.2. Không coi dữ liệu thiếu là số không

**Không nhận được khoản hoàn tiền** khác với **đã xác nhận không có hoàn tiền**. Trong báo cáo, giá trị 0 hợp lệ chỉ khi đã chứng minh nguồn/partition đủ theo quy tắc. Nếu chưa đủ, phải thể hiện **đang chờ/chưa xác nhận**.

Có thể phát hành số **tạm thời** nếu có chính sách đã duyệt: ghi rõ phạm vi, thời điểm chốt, nguồn còn thiếu, người được sử dụng và cách đính chính. Nếu không, hãy giữ bản chính thức gần nhất và hiển thị cảnh báo dữ liệu cũ, thay vì đổi số chính thức bằng một bản chưa qua kiểm tra.

## 4. Lịch chạy phải tách thời gian kỹ thuật và nghiệp vụ

### 4.1. Những mốc thời gian dễ nhầm

| Mốc | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| **Business date D** | Kỳ mà KPI đo lường | 01/12/2026 theo UTC+07 |
| **Scheduled at** | Thời điểm thử kích hoạt pipeline | 06:40 ngày D+1 |
| **Cutoff / as-of T** | Mốc chốt các sự kiện được tính | 06:30 ngày D+1 |
| **Source complete at** | Nguồn xác nhận đã nạp đủ kỳ theo hợp đồng | Manifest sẵn sàng |
| **Loaded at** | Thời điểm dữ liệu được ghi vào staging/mart | 06:50 |
| **Published at** | Thời điểm bản đã kiểm thử được công bố | 07:10 |
| **Report refreshed at** | Thời điểm mô hình/extract BI cập nhật thành công | 07:25 |
| **Decision deadline** | Thời hạn người dùng cần báo cáo | Trước cuộc họp 08:00 |

Đến giờ scheduled không có nghĩa đã đạt cutoff; loaded không đồng nghĩa published; published trong kho không đồng nghĩa report đã refresh. Lưu timestamp kỹ thuật theo một quy ước nhất quán (thường UTC), chuyển sang múi giờ nghiệp vụ được chốt khi xác định ngày KPI. Ví dụ dùng **Asia/Ho_Chi_Minh (UTC+07)**.

### 4.2. Kích hoạt theo thời gian, sự kiện hoặc kết hợp

| Kiểu kích hoạt | Khi phù hợp | Điều kiện bổ sung |
|---|---|---|
| **Theo giờ cố định** | Nguồn ổn định, báo cáo chốt ngày/tuần | Sau trigger vẫn phải kiểm tra readiness |
| **Theo sự kiện/manifest** | Nguồn phát tín hiệu hoàn tất đáng tin | Xử lý event lặp, thất lạc, sai kỳ |
| **Chờ điều kiện/sensor** | Cần nhiều nguồn hoàn tất | Timeout, nhịp kiểm, cảnh báo và giới hạn tài nguyên |
| **Kết hợp** | Vừa có hạn báo cáo vừa phụ thuộc nhiều nguồn | Schedule + kiểm tra nguồn + cơ chế escalation |

Cron mô tả **khi nào hệ thống thử chạy**, không tự bảo đảm dữ liệu đã đủ. Lịch nên lập ngược từ thời hạn họp, tính thời lượng nhận nguồn, biến đổi, test, công bố, refresh BI và biên độ chậm.

### 4.3. Lịch chạy mẫu

Giả sử báo cáo cần trước **08:00**:

| Thời điểm kế hoạch (UTC+07) | Kết quả mong muốn |
|---|---|
| **06:00** | Orders kỳ D có manifest hoàn tất |
| **06:10** | Payments kỳ D có manifest hoàn tất |
| **06:30** | Refunds snapshot đủ tới mốc T |
| **06:40** | Gate nguồn đạt, staging nạp và kiểm tra |
| **07:00** | Tính KPI, đối soát nghiệp vụ |
| **07:10** | Phát hành partition hợp lệ |
| **07:25** | BI model/extract được làm mới và xác minh |
| **08:00** | Báo cáo sẵn để ra quyết định |

Đây là **lịch mục tiêu giả định**, không phải lời bảo đảm. Nếu nguồn chưa sẵn sàng lúc 06:40 thì chưa cho downstream chạy, kể cả khi có nguy cơ không đạt SLA.

## 5. Điều phối retry, backfill và chạy song song an toàn

### 5.1. *Idempotency* chống nhân dữ liệu

Một tác vụ **idempotent** cho cùng đầu vào, kỳ và phiên bản logic sẽ cho **cùng trạng thái kết quả** dù chạy lặp. Điều này cần thiết khi điều phối gửi lại trigger hoặc job timeout.

Cơ chế thực hiện:

- Dùng khóa sự kiện duy nhất, source ID và ngày nghiệp vụ để nhận diện bản ghi.
- Ghi vào **staging tách biệt theo run ID**, rồi chỉ xuất bản khi kiểm tra đạt.
- Với kết quả theo ngày, dùng **replace partition** hoặc **upsert theo khóa chính** nếu nền tảng hỗ trợ; không append lại toàn bộ khi retry.
- Ghi **run ID, business date, source version, transform version, cutoff** để phân biệt chạy lại cùng input với bản sửa lịch sử.
- Có cơ chế tránh **hai job cùng ghi một partition chính thức**.

Không gọi một pipeline là “chạy lại an toàn” chỉ vì có nút Run. Nếu job xóa bản chính trước rồi lỗi giữa chừng, dashboard có thể mất dữ liệu tốt gần nhất.

### 5.2. Xử lý lỗi theo nguyên nhân

| Loại lỗi | Xử lý đề xuất |
|---|---|
| Mất kết nối thoáng qua, lỗi API tạm thời | Retry có giới hạn, giãn cách/backoff và log |
| Hết quota hoặc rate limit | Giảm song song, retry theo giới hạn nguồn |
| Thiếu cột bắt buộc, schema đổi | Dừng, cập nhật hợp đồng nguồn và kiểm thử |
| Khóa trùng, tiền lệch, orphan | Quarantine/chặn partition, điều tra nguồn hoặc join |
| Thiếu file hoặc watermark chưa đạt | Chờ tới hạn, báo chủ nguồn, không suy ra số 0 |
| Refresh BI lỗi sau khi mart đã công bố | Retry công đoạn refresh, không bắt buộc chạy lại ETL |
| Lỗi quyền | Chặn và chuyển người có thẩm quyền, không tự nới quyền |

Retry phải có **giới hạn số lần, thời gian tối đa và người nhận cảnh báo**. Không retry vô hạn những lỗi nghiệp vụ hoặc schema không thể tự lành.

### 5.3. Backfill và các kỳ quá khứ

**Backfill** là xử lý lại dữ liệu lịch sử vì sự kiện đến muộn, sửa nguồn hoặc thay logic. Trước khi backfill:

1. Xác định kỳ, nguồn, snapshot và phiên bản KPI liên quan.
2. Lưu revision/snapshot cũ theo chính sách để có thể tái hiện số đã công bố.
3. Kiểm tra đầu ra idempotent và phụ thuộc tới các KPI/báo cáo khác.
4. Điều phối khóa ghi theo partition để tránh hai job tranh chấp.
5. Đối soát dữ liệu mới trước khi thay bản chính thức.
6. Công bố revision mới và thông báo nếu số liệu đã báo cáo trước đó thay đổi.

Cho phép các kỳ độc lập chạy song song khi thật sự không chia sẻ trạng thái ghi. Chỉ có run ID **không tự giải quyết** xung đột hoặc race condition.

## 6. Kiểm tra sau nạp (*post-load validation*) theo nhiều cổng

### 6.1. Các cổng chất lượng

| Cổng | Kiểm tra | Nếu không đạt |
|---|---|---|
| **A. Landing → Staging** | Đúng source/partition, manifest, schema, file đọc được, khóa bắt buộc | Cách ly batch, không đẩy vào transform |
| **B. Staging → Mart** | Grain, uniqueness, khóa ngoại, trạng thái nghiệp vụ, độ phủ, tổng tiền, đối soát | Không thay mart chính thức |
| **C. Mart → Báo cáo BI** | Metric version, ngày nghiệp vụ, cutoff, quyền xem, trạng thái refresh và con số hiển thị | Giữ hoặc gắn nhãn bản hiện có; cảnh báo |

Thực tế có thể bổ sung phê duyệt nghiệp vụ và bảo mật. Cổng **đạt** phải có bằng chứng và liên kết tới lượt chạy, không chỉ là ô checkbox trống.

### 6.2. Những nhóm phép thử cần áp dụng

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| **Schema** | Cột, kiểu và cấu trúc có đúng? | Số tiền là kiểu số; ngày không bị parse sai |
| **Uniqueness** | Khóa có duy nhất tại grain? | Payment ID và Refund ID không trùng |
| **Validity** | Giá trị có đúng quy tắc nghiệp vụ? | Payment SUCCESS có Order ID hợp lệ |
| **Referential integrity** | Dòng con có thuộc thực thể cha? | Refund tham chiếu đơn thuộc phạm vi |
| **Coverage** | Kênh, ngày, trạng thái và nguồn cần thiết có đủ? | Đủ WEB/APP, kỳ D |
| **Freshness** | Watermark đã phủ tới cutoff? | Refunds đã chốt tới T |
| **Reconciliation** | Tổng số lượng/tiền khớp nguồn có thẩm quyền? | Thanh toán SUCCESS theo ngày/kênh |
| **Aggregation** | Join có nhân tiền, tỷ lệ có lấy sai trung bình? | Hoàn tiền tổng hợp về Order ID trước khi join |
| **Business metric** | KPI có đúng bộ lọc, thời điểm ghi nhận, quy tắc hủy/hoàn? | Đơn hủy không tính vào tiền đã thanh toán |
| **Anomaly** | Dao động khác thường có cần điều tra? | Doanh thu giảm mạnh sau đổi source |

Tín hiệu biến động bất thường **không tự chứng minh dữ liệu sai**: có thể là sự kiện kinh doanh thật. Ngưỡng chấp nhận cần do chủ nguồn và Metric Owner thống nhất. Với số tiền quan trọng, có thể cần đối soát tuyệt đối thay vì dung sai tùy ý.

### 6.3. Ví dụ kiểm tra bằng SQL

Giả sử bảng **stg_orders** có **một dòng/đơn** và Order ID duy nhất trong hệ nguồn đang xét. Kiểm tra khóa trùng và rỗng cho kỳ D:

~~~sql
SELECT order_id, COUNT(*) AS n
FROM stg_orders
WHERE business_date = DATE '2026-12-01'
GROUP BY order_id
HAVING order_id IS NULL OR COUNT(*) > 1;
~~~

Kết quả kỳ vọng: **không có dòng**. Với nhiều hệ nguồn, thêm **source_system** vào khóa ghép và GROUP BY. Không suy rằng không trùng khóa đồng nghĩa đã đủ đơn; cần kiểm tra coverage riêng.

Kiểm tra thanh toán SUCCESS tham chiếu đơn không tồn tại:

~~~sql
SELECT p.order_id, COUNT(*) AS orphan_payment_events
FROM stg_payments AS p
LEFT JOIN stg_orders AS o
  ON p.order_id = o.order_id
WHERE p.status = 'SUCCESS'
  AND o.order_id IS NULL
GROUP BY p.order_id;
~~~

Đây là SQL minh họa cho nguồn có Order ID duy nhất toàn hệ. Trong môi trường nhiều nguồn, cần join thêm **source_system**; phải giới hạn đúng snapshot và phạm vi để tránh phân loại nhầm giao dịch đến muộn thành lỗi khóa.

### 6.4. Kiểm tra cả số lượng, số tiền và phân bổ

Một batch có **cùng số dòng** với nguồn kiểm soát vẫn có thể thiếu một giao dịch lớn và thừa giao dịch nhỏ. Do đó, nên kiểm:

- Tổng dòng và số khóa duy nhất **theo partition, trạng thái và kênh**.
- Tổng tiền và đơn vị tiền tệ **theo cùng cách ghi nhận**.
- Dòng/partition thiếu, bản ghi null hoặc sai quy tắc.
- Thời điểm chốt, manifest và **trạng thái hoàn tất** của nguồn.
- Quy tắc join giữa fact ở grain khác nhau và các trường hợp một đơn nhiều hoàn.
- Tỷ lệ chênh lệch so với nguồn chuẩn, có mẫu số và mức độ nghiêm trọng.

Khi lỗi, ghi **rule ID, mức độ, giá trị thực tế/kỳ vọng, phạm vi, run ID, người nhận và quyết định chặn hay cho phép ngoại lệ**.

## 7. Tình huống thực hành: báo cáo doanh thu mỗi sáng

### 7.1. Phạm vi dữ liệu giả định

Một doanh nghiệp cần báo cáo cho cuộc họp **08:00 (UTC+07)**. Chỉ số đo các đơn **thanh toán trong kỳ D**, và tiền hoàn **đã xác nhận tính đến cutoff T** được gắn về chính các đơn đó.

- **D = 01/12/2026**, tính theo Asia/Ho_Chi_Minh.
- **T = 02/12/2026 06:30 UTC+07**.
- Mỗi Order ID duy nhất trong bộ mẫu; mọi số tiền đều là VND.
- Các nguồn có thể đối soát, không có giao dịch ngoài phạm vi được giả định.

| Nguồn | Grain và phạm vi | Số liệu tại snapshot T |
|---|---|---|
| **Orders** | Một dòng/đơn tạo trong D | **1.000 đơn**, gồm 900 đơn thanh toán trong D và 100 đơn hủy chưa thanh toán |
| **Payments** | Một dòng/sự kiện thanh toán; Payment ID duy nhất | **900 payment SUCCESS** ứng với 900 Order ID khác nhau, tổng **450.000.000 VND** |
| **Refunds** | Một dòng/sự kiện hoàn; Refund ID duy nhất | **20 hoàn CONFIRMED**, tổng **10.000.000 VND**, gắn với các đơn thanh toán trong D, đã xác nhận đến T |

Giả định bộ dữ liệu mẫu **mỗi đơn đã thanh toán có đúng một payment SUCCESS**, không có event trùng; các hoàn tiền không vượt tổng đã thanh toán. Trong đời thực, một đơn có thể có nhiều lần thanh toán hoặc hoàn; phải tổng hợp và xác định quy tắc nghiệp vụ trước khi tính.

**Định nghĩa minh họa**:

- **Paid Orders** = số Order ID riêng biệt thanh toán thành công trong D.
- **Gross Paid Amount** = tổng tiền thanh toán thành công của các đơn đó.
- **Refunds As-of T** = tổng hoàn xác nhận đến T gắn về các đơn thanh toán D.
- **Net After Refund** = Gross Paid Amount − Refunds As-of T.

Cách quy hoàn về kỳ thanh toán gốc và mốc T là **quy ước thực hành**, không mặc nhiên là cách ghi doanh thu kế toán bắt buộc.

### 7.2. DAG của ví dụ và điều kiện từng bước

| Mã | Tác vụ | Phụ thuộc | Điều kiện thành công |
|---|---|---|---|
| **P1** | Xác nhận manifest orders kỳ D | Nguồn orders | Đủ phạm vi, schema, watermark |
| **P2** | Xác nhận manifest payments kỳ D | Nguồn payments | Payment SUCCESS đầy đủ, khóa hợp lệ |
| **P3** | Xác nhận snapshot refunds tới T | Nguồn refunds | Có chứng cứ đã phủ tới cutoff T |
| **P4** | Nạp staging và khử trùng theo khóa | P1, P2, P3 | Đúng grain/partition và run ID |
| **P5** | Tổng hợp tiền theo Order ID | P4 | Mỗi đơn có một dòng tổng thanh toán/hoàn |
| **P6** | Tính KPI và đối soát nguồn | P5 | Số đơn, số tiền, phạm vi đều đạt |
| **P7** | Xuất bản partition chính thức | P6 | Chuyển revision an toàn, lưu metadata |
| **P8** | Làm mới mô hình BI/extract | P7 | Refresh thành công trên revision mới |
| **P9** | Xác minh hiển thị và thông báo | P8 | Dashboard đúng kỳ, cutoff, phiên bản |

P1–P3 có thể diễn ra song song; **P4 phải đợi đủ cả ba**. Một job nạp bảng refunds có thể thành công về kỹ thuật nhưng P3 vẫn chưa đạt nếu snapshot chưa bao phủ tới T.

### 7.3. Tính và đối soát KPI

| Chỉ số | Cách tính | Giá trị đúng theo bộ mẫu |
|---|---|---:|
| Tổng đơn có trong Orders | 900 PAID + 100 CANCELLED | **1.000 đơn** |
| Paid Orders | Order ID thanh toán thành công | **900 đơn** |
| Gross Paid Amount | Tổng 900 payment SUCCESS | **450.000.000 VND** |
| Refunds As-of T | Tổng 20 hoàn CONFIRMED đến T | **10.000.000 VND** |
| **Net After Refund** | 450.000.000 − 10.000.000 | **440.000.000 VND** |

Kiểm tra không chỉ dừng ở phép trừ: **900 đơn PAID** phải khớp **900 Order ID thanh toán thành công** trong dữ liệu giả định. Tiền hoàn phải tham chiếu đúng các đơn thuộc cohort D. Nên đối soát theo kênh và tổng để tránh một kênh thiếu được bù bởi kênh khác.

Một hệ thống thật không nên hard-code số 900 hay 450 triệu trong gate; ngưỡng và số kỳ vọng cần được lấy từ **nguồn kiểm soát cùng kỳ và cutoff**.

### 7.4. Pseudocode điều phối

Đoạn sau mô tả logic tổng quát, **không phải API có thể chạy nguyên văn** của một sản phẩm điều phối:

~~~text
business_date = "2026-12-01"
cutoff = "2026-12-02T06:30:00+07:00"
run_id = "daily-net-20261201-r1"

wait_complete("orders", business_date)
wait_complete("payments", business_date)
wait_complete("refunds", as_of=cutoff)

if not all_source_contracts_pass():
    mark("BLOCKED")
    alert_responsible_owners()
    STOP_BEFORE_PUBLISH

load_isolated_staging(run_id, business_date, cutoff)
check_schema_keys_grain_coverage()
aggregate_payments_and_refunds_by_order()
check_reconciliation_and_kpi()
publish_partition_if_all_required_gates_pass()
refresh_semantic_model_or_extract()
verify_report_revision_date_and_cutoff()
mark("PUBLISHED")
~~~

Từng bước chờ cần timeout, trạng thái lỗi và người chịu trách nhiệm. **Bản phát hành chính thức chỉ được thay sau khi đối soát đạt**.

### 7.5. Trường hợp refunds đến trễ

Giả sử orders và payments về đúng giờ nhưng **manifest refunds chỉ hoàn tất lúc 07:45**, muộn hơn kế hoạch 06:30. Nếu P4 bỏ qua P3, hệ thống có thể tự dùng tiền hoàn = 0 và tính:

**450.000.000 − 0 = 450.000.000 VND**.

Số này **cao hơn 10.000.000 VND** so với **440.000.000 VND** đã được xác nhận trong bộ dữ liệu của snapshot T. Lỗi xảy ra vì **điều kiện readiness/coverage bị bỏ qua**, không phải vì tính trừ sai.

Quy trình phù hợp:

1. P4 giữ trạng thái chờ/chặn; **không công bố 450 triệu như số chính thức**.
2. Hệ thống cảnh báo nguồn refund trễ và nguy cơ không đạt hạn 08:00.
3. Dashboard tiếp tục hiển thị kỳ đã công bố gần nhất với nhãn ngày/chốt rõ.
4. Khi nguồn về, phải chứng minh snapshot đã phủ đến **T**, chạy lại quality gate và đối soát.
5. Nếu vượt hạn, ghi sự cố/SLA và thông báo người dùng; chỉ phát hành số tạm nếu có chính sách nghiệp vụ phê duyệt.
6. Hoàn tiền đến sau T được xử lý theo **quy tắc late arrival/backfill/restatement**, không tự thay số lịch sử.

Việc hoàn tất P1/P2 không đủ để đánh dấu **toàn DAG thành công**.

## 8. Xuất bản an toàn và kiểm tra kết quả ở BI

### 8.1. Staging → Validate → Publish

Một quy trình đáng tin nên:

1. Nạp vào **khu vực staging riêng** theo kỳ và run ID.
2. Kiểm tra schema, khóa, grain, completeness, coverage, tổng tiền và phiên bản KPI.
3. Khi thất bại, giữ/cách ly staging để điều tra, **không thay bản mart chính thức**.
4. Khi thành công, dùng cơ chế phát hành an toàn theo nền tảng, như **đổi tham chiếu đến phiên bản đã kiểm thử** hoặc **thay partition nguyên tử** nếu hệ thống hỗ trợ.
5. Làm mới lớp tiêu thụ và xác minh dữ liệu hiển thị trước khi thông báo sẵn sàng.

Không phải mọi hệ quản trị đều hỗ trợ cùng mức giao dịch nguyên tử; cần thiết kế theo khả năng của nền tảng. Tránh việc người dùng đọc bảng đang được xóa và nạp lại dở dang.

### 8.2. Metadata của một lần công bố

| Trường | Mục đích |
|---|---|
| **Run ID** | Truy vết lượt thực thi |
| **Business date** | Kỳ được xử lý |
| **Source manifest / version** | Phạm vi nguồn đã chứng minh đủ |
| **Cutoff / as-of** | Mốc dữ liệu được tính |
| **Transform/Metric version** | Phiên bản quy tắc tính |
| **Source/target counts** | Đối soát số dòng và grain |
| **Validation results** | Rule đạt/trượt, số tiền chênh và ngoại lệ |
| **Published revision** | Phiên bản partition được công bố |
| **Published at** | Thời điểm mart chính thức được cập nhật |
| **BI refresh at** | Thời điểm báo cáo cập nhật thành công |
| **Status / owner / incident** | Trạng thái, người xử lý và thông tin sự cố |

**Published at** không giống **cutoff**. Một dashboard hiển thị “cập nhật 07:25” có thể sử dụng dữ liệu chỉ đến cutoff 06:30. Cần thể hiện hai mốc theo cách người xem hiểu được.

### 8.3. Phối hợp với công cụ báo cáo

| Công cụ/lớp | Việc cần làm sau phát hành | Điểm kiểm soát |
|---|---|---|
| **Excel / Power Query** | Làm mới truy vấn hoặc file nguồn được phân phối | Đúng snapshot, workbook version, bộ lọc và công thức |
| **Power BI** | Refresh semantic model hoặc partition theo cấu hình | Refresh hoàn tất, measure và report dùng đúng revision |
| **Tableau** | Cập nhật nguồn trực tiếp hoặc refresh extract | Extract đúng thời điểm và quyền |
| **Looker** | Kiểm tra query, bộ nhớ đệm hoặc bảng trung gian theo mô hình | Dữ liệu, metric version và quyền truy cập đúng |
| **Kho dữ liệu/pipeline** | Giữ nhật ký, watermark, chất lượng và lineage | Mart đã công bố trùng bản mà lớp BI đang dùng |

Các nền tảng không có cùng API hay cơ chế refresh. Trong từng triển khai cần kiểm tra công cụ cụ thể, tránh coi một lệnh “refresh requested” là bằng chứng người dùng đã nhìn thấy dữ liệu mới.

## 9. Theo dõi sức khỏe pipeline và xử lý sự cố

### 9.1. Chỉ số vận hành hữu ích

| Nhóm | Chỉ số | Lợi ích |
|---|---|---|
| **Đúng hạn** | Thời gian chờ nguồn, độ trễ so với SLA, thời lượng job | Biết báo cáo vì sao chậm |
| **Chất lượng** | Số rule trượt, partition thiếu, khóa trùng, chênh lệch đối soát | Biết dữ liệu có đáng tin |
| **Phục hồi** | Số lần retry, tần suất backfill, thời gian khôi phục | Nâng độ ổn định |
| **Tiêu thụ** | Số refresh BI lỗi, độ trễ mart → dashboard | Biết người dùng đang xem bản nào |
| **Tác động** | Dashboard/KPI/nhóm người dùng bị ảnh hưởng | Ưu tiên sự cố theo hậu quả |

Ngưỡng cảnh báo và SLA phải được chốt cùng chủ nghiệp vụ, chủ nguồn và vận hành; không tự chọn một ngưỡng chung rồi coi mọi loại báo cáo đều đạt.

### 9.2. Bảng xử lý sự cố

| Sự cố | Phát hiện | Hành động |
|---|---|---|
| Nguồn chưa đủ kỳ | Thiếu manifest/watermark | Giữ gate, liên hệ chủ nguồn, thông báo chậm |
| Trùng bản ghi | Duplicate event/khóa | Cách ly, sửa idempotency, đối soát lại |
| Số tiền lệch | Test reconciliation thất bại | Chặn publish, truy nguồn/chênh lệch theo nhóm |
| Sai version KPI | Report và mart không đồng nhất | Chặn/gắn nhãn, kiểm lại phê duyệt và mốc hiệu lực |
| Refresh dashboard thất bại | Mart mới nhưng report cũ | Retry bước refresh, xác minh kết quả trước thông báo |
| Backfill đổi số lịch sử | Revision hoặc snapshot thay đổi | Theo chính sách restatement và thông báo |
| Quyền xem sai | Người dùng thấy dữ liệu ngoài phạm vi | Hạn chế truy cập, chuyển người có thẩm quyền xử lý |

### 9.3. Runbook tối thiểu

1. Xác định **run ID, kỳ, cutoff, phiên bản và bước hỏng**.
2. Tìm nguồn nào đã hoàn tất và nguồn nào còn thiếu; không suy luận từ giờ hiện tại.
3. Xem **rule bị trượt**, số dòng, số tiền và partition bị ảnh hưởng.
4. Kiểm tra bản công bố gần nhất có còn đủ tin cậy cho mục đích sử dụng không.
5. Chọn **retry, khôi phục tại bước lỗi, backfill hoặc dừng/escalate** theo nguyên nhân.
6. Chạy lại gate cần thiết, xác minh báo cáo và lưu nhật ký để tránh lặp sự cố.

Cảnh báo nên cung cấp **hậu quả thực tế**. Ví dụ: “Refunds kỳ D chưa xác nhận cutoff T; báo cáo 08:00 có nguy cơ dùng kỳ cũ” rõ ràng hơn “Task 17 failed”.

## 10. Hợp đồng vận hành và người chịu trách nhiệm

Một tài liệu vận hành ngắn cần ghi:

| Trường | Cần chốt |
|---|---|
| **Sản phẩm đầu ra** | KPI, báo cáo, nhóm quyết định được hỗ trợ |
| **Ngày nghiệp vụ** | Timezone, kỳ và cutoff |
| **Nguồn bắt buộc** | Hệ nguồn, manifest, grain, độ bao phủ |
| **Phụ thuộc DAG** | Các bước và điều kiện chuyển |
| **Lịch và SLA** | Giờ trigger, hạn báo cáo, chính sách trễ |
| **Kiểm thử** | Quy tắc schema/khóa/số tiền/coverage/KPI |
| **Retry và backfill** | Timeout, idempotency, khóa ghi, chính sách lịch sử |
| **Phát hành** | Điều kiện publish, revision, refresh BI |
| **Người phụ trách** | Chủ nguồn, data integration, Metric Owner, BI, vận hành |
| **Hồ sơ kiểm toán** | Run ID, manifest, kết quả kiểm tra, log sự cố |

Trách nhiệm cụ thể:

- **Chủ nguồn dữ liệu** xác nhận phạm vi, chất lượng, thời điểm giao và phản hồi khi thiếu.
- **Nhóm tích hợp dữ liệu** thiết kế DAG, nạp, kiểm tra kỹ thuật, retry và quản lý partition.
- **Metric Owner** phê duyệt định nghĩa KPI, chính sách dữ liệu trễ, ngưỡng đối soát và điều chỉnh số đã công bố.
- **Nhóm BI** đảm bảo công thức hiển thị, quyền truy cập, refresh/cache và nhãn thời điểm đúng.
- **Người vận hành** tiếp nhận cảnh báo, chạy runbook, điều phối khôi phục và ghi kết quả.

Một người có thể kiêm nhiều vai trò nhưng vẫn cần **đầu mối chịu trách nhiệm cuối cùng cho từng quyết định**.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Tin rằng đến 06:30 thì dữ liệu chắc chắn đầy đủ | Nạp thiếu nguồn | Kiểm manifest, watermark và coverage |
| Thấy file là cho downstream chạy | Đọc file đang ghi dở | Marker hoàn tất hoặc hợp đồng giao dữ liệu |
| Không chặn downstream khi gate trượt | Công bố KPI sai | Failure propagation theo DAG |
| Retry bằng append | Nhân đôi tiền và số đơn | Idempotent upsert/replace partition |
| Chỉ kiểm số dòng | Không phát hiện sai tiền/kênh | Kiểm số tiền, phân bổ, khóa và nguồn đối soát |
| Join nhiều fact một-nhiều rồi SUM | Nhân dòng thanh toán/hoàn | Tổng hợp về grain chung trước khi join |
| Không lưu revision khi backfill | Không tái hiện số lịch sử | Snapshot, version và restatement |
| Coi NULL hoặc thiếu nguồn là 0 | Sai quyết định | Hiển thị chờ/chưa xác nhận |
| Chỉ kiểm kho mà không kiểm report | Dashboard vẫn dùng cache cũ | Xác minh lớp tiêu thụ |
| Hai job cùng ghi một ngày | Ghi đè xung đột | Concurrency control theo partition |
| Cảnh báo không có người nhận | Sự cố kéo dài | Owner, mức độ, runbook và hậu kiểm |

## 12. Bài tập áp dụng

Sử dụng **duy nhất dữ liệu giả định mục 7**: D = 01/12/2026; T = 02/12/2026 06:30 UTC+07; 1.000 đơn (900 đã thanh toán, 100 hủy); 900 thanh toán thành công tổng 450.000.000 VND; 20 hoàn tiền đã xác nhận tới T tổng 10.000.000 VND; cuộc họp 08:00.

**Câu 1.** Vẽ quan hệ giữa ba nguồn orders, payments, refunds và các bước staging, đối soát, publish, refresh BI. Tác vụ nào phải đợi cả ba nguồn?

**Câu 2.** Tính Paid Orders, Gross Paid Amount, Refunds As-of T và Net After Refund. Vì sao không thể gán refunds = 0 khi chưa đủ nguồn?

**Câu 3.** Refund snapshot chỉ có manifest hoàn tất lúc **07:45**. Nếu hệ thống tự publish lúc 06:40 sẽ sai thế nào? Đề xuất ít nhất ba hành động phục hồi.

**Câu 4.** Job nạp payments timeout sau khi đã ghi 500 giao dịch. Nêu cách thiết kế lần retry để không nhân đôi 500 bản ghi.

**Câu 5.** Mart đã xuất bản revision mới nhưng dashboard Power BI, Tableau hoặc Looker vẫn hiển thị số của kỳ trước. Nên kiểm tra khâu nào trước khi quyết định nạp lại nguồn?

**Câu 6.** Có khoản hoàn hợp lệ đến sau cutoff T. Điều gì cần được chốt trước khi thay số kỳ D đã công bố?

### Gợi ý tự đối chiếu

1. Ba nguồn xác minh song song; **staging và tính KPI** phải chờ đủ nguồn bắt buộc. Sau đó đi qua validation → publish → refresh BI → verify.
2. Paid Orders = **900**; Gross Paid Amount = **450.000.000 VND**; Refunds As-of T = **10.000.000 VND**; Net After Refund = **440.000.000 VND**. Chưa nhận refunds là **chưa biết**, khác với đã xác nhận bằng 0.
3. Nếu coi refunds = 0 thì kết quả **450.000.000 VND**, cao hơn số theo snapshot T **10.000.000 VND**. Cần giữ gate, cảnh báo nguồn trễ, giữ bản chính thức gần nhất có nhãn, xác minh snapshot và test khi nguồn đến, ghi vi phạm SLA nếu quá hạn.
4. Dùng **Payment ID** làm khóa sự kiện, upsert/replace partition hoặc nạp staging riêng rồi publish sau đối soát, lưu run ID và khóa xung đột. Append 900 bản ghi lên 500 bản ghi có sẵn có thể tạo trùng.
5. Kiểm **refresh status, extract/cache/semantic model, quyền kết nối và revision nguồn đang đọc**. Có thể phục hồi riêng bước tiêu thụ; chạy lại ETL không giải quyết được mọi lỗi refresh và có nguy cơ làm trùng.
6. Xác nhận chính sách **late arrival, khóa kỳ, snapshot, restatement, version KPI**, người phê duyệt, báo cáo bị ảnh hưởng và kế hoạch thông báo/revision mới.

### Checklist trước khi vận hành pipeline BI

- [ ] DAG nêu rõ **đầu vào, đầu ra, phụ thuộc và trạng thái thất bại** của từng tác vụ.
- [ ] Lịch phân biệt **business date, trigger time, cutoff, publish time và hạn quyết định**.
- [ ] Nguồn bắt buộc có điều kiện readiness và coverage có bằng chứng.
- [ ] Sau nạp kiểm tra schema, khóa, grain, độ bao phủ, tiền và logic KPI.
- [ ] Retry có timeout, backoff phù hợp, **idempotent** và kiểm soát chạy đồng thời.
- [ ] Có chính sách xử lý late data, backfill, snapshot, revision và restatement.
- [ ] Bản chính thức chỉ đổi sau **quality gate**, trừ ngoại lệ được phê duyệt rõ ràng.
- [ ] Đã kiểm tra cả **BI refresh, KPI hiển thị và quyền**, không chỉ bảng mart.
- [ ] Báo cáo nêu kỳ dữ liệu, mốc chốt và trạng thái chính thức/tạm thời.
- [ ] Có log run ID, người nhận cảnh báo, runbook và hồ sơ phục hồi.

**Ghi nhớ:** **Lịch chạy** xác định thời điểm thử bắt đầu. **Phụ thuộc** xác định khi nào được phép tiếp tục. **Kiểm tra sau nạp và xác minh lớp báo cáo** mới xác nhận người dùng BI đang xem dữ liệu đủ tin cậy để ra quyết định.
