# Thiết kế luồng ETL hoặc ELT phục vụ báo cáo

## 1. Luồng dữ liệu là nền tảng vận hành báo cáo BI

Một dashboard chỉ hữu ích khi dữ liệu **đúng, đủ, nhất quán và có mặt đúng thời điểm ra quyết định**. Với Business Intelligence (BI), dữ liệu thường đến từ nhiều nguồn: POS ghi nhận đơn hàng, ERP quản lý kế toán và kho, CRM quản lý khách hàng, các tệp Excel lưu kế hoạch hoặc chỉ tiêu. Mỗi nguồn có cấu trúc, mã định danh, lịch cập nhật và cách hiểu chỉ số riêng. Nếu người phát triển nối trực tiếp từng nguồn vào từng biểu đồ, hai dashboard rất dễ cho ra hai con số “doanh thu” khác nhau.

**ETL** (*Extract – Transform – Load*) và **ELT** (*Extract – Load – Transform*) là hai cách tổ chức quy trình đưa dữ liệu từ nguồn đến nơi phục vụ phân tích:

- **Extract:** đọc dữ liệu từ nguồn bằng truy vấn, tệp, API, sự kiện hoặc cơ chế đồng bộ.
- **Transform:** chuẩn hóa kiểu, mã, thời gian, quan hệ, quy tắc nghiệp vụ; kiểm tra và tính toán dữ liệu chuẩn.
- **Load:** ghi dữ liệu vào bảng/lớp lưu trữ phục vụ bước tiếp theo.

Điểm cốt lõi không phải chữ viết tắt nào “hiện đại” hơn, mà là **chọn chỗ thực hiện biến đổi, cách duy trì lịch sử và cơ chế kiểm soát chất lượng** phù hợp với yêu cầu báo cáo.

Sau bài này, người học có thể thiết kế một luồng dữ liệu đầu cuối cho báo cáo sử dụng Excel, Power BI, Tableau hoặc Looker; lựa chọn ETL/ELT theo bối cảnh; xác định grain, khóa, lịch nạp, kiểm tra đối soát, xử lý lỗi, vận hành và nghiệm thu bằng số liệu cụ thể.

## 2. Bắt đầu từ quyết định kinh doanh và hợp đồng đầu ra

Đừng thiết kế pipeline chỉ bằng việc liệt kê “cần kéo những bảng nào”. Hãy bắt đầu bằng câu hỏi: **ai cần quyết định gì, xem chỉ số nào, theo kỳ nào và chấp nhận dữ liệu trễ/sai lệch ở mức nào?**

Giả sử một chuỗi bán lẻ muốn trưởng vùng quyết định điều chỉnh khuyến mại mỗi sáng. Hợp đồng đầu ra tối thiểu có thể như sau (tất cả là **giả định cho bài học**):

| Mục | Định nghĩa minh họa |
|---|---|
| Người sử dụng | Ban điều hành, trưởng vùng, quản lý cửa hàng |
| Câu hỏi | Cửa hàng/kênh nào đang có doanh thu thuần giảm? |
| KPI | Doanh thu thuần bán hàng **chưa VAT** = doanh thu gộp trước giảm giá và hoàn tiền − giảm giá − hoàn tiền đã được duyệt |
| Mức phân tích | Ngày kinh doanh, cửa hàng, kênh, nhóm sản phẩm |
| Ngày nghiệp vụ | `Asia/Ho_Chi_Minh`; cần phân biệt ngày hoàn tất bán với ngày ghi nhận hoàn tiền |
| Nguồn ban đầu | POS, website, dữ liệu hoàn tiền, danh mục cửa hàng/sản phẩm |
| Lịch cung cấp | Báo cáo cho dữ liệu đến hết ngày D sẵn sàng trước 08:00 ngày D+1 |
| Chất lượng | Tổng tiền đã xử lý đối soát được với nguồn cùng phạm vi và quy tắc; ngưỡng sai lệch do chủ KPI duyệt |
| Phân quyền | Người dùng chỉ xem cửa hàng/vùng được phân công |
| Chú thích | Hiển thị thời điểm cập nhật, phạm vi dữ liệu, trạng thái kiểm tra và ngoại lệ |

**Phải chốt nghĩa KPI trước khi viết logic ETL/ELT.** Một công thức thiếu quy tắc VAT, hoàn một phần, hủy đơn, chiết khấu và ngày ghi nhận có thể đúng về cú pháp nhưng sai với quyết định kinh doanh.

Các đầu ra cần ghi nhận thành hợp đồng: **schema** của bảng chuẩn, grain, khóa, chất lượng bắt buộc, phiên bản định nghĩa KPI, thời hạn xuất bản và người sở hữu. Thiết kế phải trả lời được “sau một lần nạp lại, có thể giải thích vì sao số liệu hôm nay khác hôm qua không?”.

## 3. ETL và ELT khác nhau ở đâu?

```mermaid
flowchart TB
    subgraph ETL["ETL: biến đổi trước khi nạp vào kho đích"]
      A1[Nguồn] --> B1[Extract]
      B1 --> C1[Transform và kiểm tra]
      C1 --> D1[Load bảng báo cáo]
    end
    subgraph ELT["ELT: nạp dữ liệu trước, biến đổi trong nền tảng đích"]
      A2[Nguồn] --> B2[Extract]
      B2 --> C2[Load raw / staging]
      C2 --> D2[Transform trong kho dữ liệu]
      D2 --> E2[Bảng báo cáo]
    end
```

| Tiêu chí | ETL | ELT |
|---|---|---|
| Vị trí xử lý chính | Trong công cụ/xử lý trung gian trước khi ghi vào đích | Trong kho dữ liệu/lakehouse sau khi dữ liệu được nạp |
| Dữ liệu gốc tại đích | Có thể chỉ giữ dữ liệu đã biến đổi nếu không thiết kế vùng raw riêng | Thường có vùng raw hoặc staging để tái xử lý |
| Phù hợp khi | Cần chuyển đổi trước khi lưu đích; đích có khả năng tính toán hạn chế; có yêu cầu lọc/che dữ liệu tại nguồn | Kho đích xử lý truy vấn tốt; muốn biến đổi tập trung, có lịch sử raw và dễ tái tính |
| Tổ chức kiểm tra | Kiểm tra trước khi load; vẫn cần kiểm tra sau load | Kiểm tra khi ingest và giữa các lớp biến đổi |
| Chi phí/rủi ro | Chi phí năng lực tính toán trung gian; có thể khó tái tính nếu không lưu raw | Chi phí lưu trữ và xử lý ở đích; cần quản trị quyền trên dữ liệu raw |

**Không có lựa chọn thắng tuyệt đối.** Một quy trình thực tế thường là **lai**: kiểm tra định dạng, ẩn danh hoặc loại trường không được phép lưu trước khi nạp; nạp raw đã được phép; sau đó dùng SQL/Power Query để làm sạch và mô hình hóa. ETL/ELT không tự quyết định tốc độ: nạp mỗi ngày hay gần thời gian thực là một **quyết định kiến trúc riêng**.

### Cách lựa chọn theo bối cảnh

| Bối cảnh | Thiết kế có thể phù hợp | Điều cần đánh giá |
|---|---|---|
| Một vài tệp Excel/CSV nhỏ, báo cáo tuần | Power Query làm ETL ở phạm vi có kiểm soát | Người giữ tệp, phiên bản, lỗi nhập kiểu, cách đối soát |
| Nhiều hệ thống, kho dữ liệu SQL đã có | ELT với raw → staging → curated → semantic | Quyền raw, chi phí chạy truy vấn, phân tách môi trường |
| Nguồn có dữ liệu nhạy cảm không được đưa lên đích | Biến đổi/giảm thiểu dữ liệu **trước** load | Phân quyền, quy định giữ dữ liệu, khả năng truy vết hợp lệ |
| Dashboard cập nhật trong ngày | Nạp tăng dần/CDC hoặc vi lô; sau đó ETL/ELT theo kiến trúc | Độ trễ nguồn, khả năng chịu tải, độ đúng khi sự kiện đến muộn |
| Nền tảng BI tự kết nối trực tiếp nguồn | Có thể làm bản mẫu, nhưng cần đánh giá rủi ro | KPI lặp lại, tải vào nguồn giao dịch, thiếu lịch sử và kiểm tra tập trung |

## 4. Kiến trúc dữ liệu theo các lớp

Một thiết kế có thể mở rộng nên tách chức năng của từng lớp và đường đi của dữ liệu:

```mermaid
flowchart LR
    S[POS / WEB / ERP / CRM / Excel] --> I[Ingestion: batch / API / CDC]
    I --> R[Raw: dữ liệu gốc và metadata]
    R --> T[Staging: ép kiểu, chuẩn hóa, khử trùng]
    T --> Q{Kiểm tra hợp đồng}
    Q -->|Đạt| C[Curated: fact / dimension]
    Q -->|Sai| X[Quarantine và xử lý lỗi]
    X --> T
    C --> M[Semantic: KPI / định nghĩa dùng chung]
    M --> D[Excel / Power BI / Tableau / Looker]
    I -.-> O[Giám sát, nhật ký, cảnh báo]
    Q -.-> O
    C -.-> O
    D -.-> O
```

| Lớp | Mục đích | Tối thiểu phải có |
|---|---|---|
| **Ingestion** | Đọc/nhận dữ liệu | Nguồn, phương pháp đọc, cửa sổ dữ liệu, trạng thái batch, lần thử lại |
| **Raw** | Giữ dấu vết dữ liệu đã nhận | Giá trị nguồn, `source_system`, `batch_id`, `ingested_at_utc`, vị trí tệp hoặc phiên bản nguồn |
| **Staging** | Parse kiểu, chuyển timezone, chuẩn hóa mã/giá trị, loại bản sao hợp lệ | Quy tắc chuyển đổi, cột gốc khi cần, định danh ổn định, lỗi có thể xem lại |
| **Curated** | Dữ liệu nghiệp vụ đã kiểm tra | Grain, khóa, bảng fact/dimension, quy tắc lịch sử, kiểm tra đối soát |
| **Semantic** | KPI và phép tổng hợp nhất quán | Từ điển KPI, measure, quyền xem, thời điểm hiệu lực |
| **Presentation** | Dashboard, bảng tính, báo cáo định kỳ | Câu hỏi kinh doanh, bộ lọc, thời điểm cập nhật và diễn giải số liệu |

Ở quy mô nhỏ, một số lớp có thể cùng nằm trong workbook hoặc hệ quản trị SQL, nhưng **trách nhiệm logic vẫn nên phân biệt**. Tệp gốc cần được giữ hợp pháp và an toàn để kiểm tra lại khi nguồn sửa dữ liệu. Không nên để mỗi dashboard tự thực hiện tất cả bước từ mã nguồn đến KPI mà không có một quy tắc dùng chung.

## 5. Kiểm kê nguồn và thiết kế hợp đồng đầu vào

Trước khi kết nối, lập bảng danh mục nguồn. Ví dụ:

| Nguồn | Dữ liệu dùng cho BI | Kiểu truy cập | Khóa/độ chi tiết | Tần suất và rủi ro |
|---|---|---|---|---|
| POS | Đơn và dòng hàng hoàn tất | Xuất CSV hoặc API | Đơn/dòng hàng; mã chỉ duy nhất trong POS | Theo lô; có thể gửi lại file, sửa đơn sau khi xuất |
| Website | Đơn, giảm giá, kênh | API theo `updated_at` | ID đơn/dòng hàng của WEB | Phân trang, giới hạn API, dữ liệu thay đổi |
| Hệ thống hoàn tiền | Giao dịch hoàn, trạng thái duyệt | API hoặc tệp | Một giao dịch hoàn; một đơn có thể có nhiều lần hoàn | Hoàn sau ngày bán, hủy duyệt hoặc chỉnh tiền |
| Danh mục cửa hàng | Mã cửa hàng, vùng, ngày hiệu lực | Bảng master | Cửa hàng, có thể có lịch sử vùng | Đổi tên/chuyển vùng; mã nguồn khác nhau |
| Tệp chỉ tiêu Excel | Mục tiêu doanh thu theo tháng/vùng | Tệp có kiểm soát | Một tháng × một vùng | Người dùng sửa công thức hoặc thay phiên bản |

Cần hỏi chủ dữ liệu tối thiểu:

1. Nguồn lưu **bản hiện hành**, lịch sử sự kiện hay cả hai? Có xuất được dữ liệu bị xóa/hủy không?
2. Trường nào định danh duy nhất một bản ghi? Có thể trùng qua hệ thống hoặc qua lần nạp không?
3. `created_at`, `updated_at` và **thời điểm nghiệp vụ** khác nhau thế nào? Có timezone/độ chính xác nào?
4. Bản ghi có thể sửa sau mấy ngày? Có xóa mềm, thay trạng thái hay hoàn tiền muộn không?
5. Nguồn có thể cung cấp theo lịch nào? Khi thất bại, có cho tải lại cửa sổ cũ không?
6. Ai phê duyệt ý nghĩa trường, chuẩn giá trị và giới hạn quyền truy cập?

Tạo **data contract** cho mỗi nguồn: danh sách trường bắt buộc, kiểu/đơn vị, miền hợp lệ, khóa, grain, thời gian cập nhật, cách báo lỗi và chủ sở hữu. Trường mới, kiểu mới hoặc thay cách tính ở nguồn phải được đánh giá như **schema change**; không để pipeline âm thầm biến dữ liệu lỗi thành `NULL` rồi công bố dashboard.

## 6. Chọn phương pháp nạp: toàn bộ, tăng dần hay CDC

### 6.1. Nạp toàn bộ (full refresh)

Mỗi lần lấy toàn bộ phạm vi nguồn rồi xây lại bảng đích tương ứng. Phù hợp với danh mục nhỏ hoặc nguồn không cung cấp trường thay đổi đáng tin cậy. Ưu điểm là logic đơn giản; nhược điểm là đọc nhiều, tốn tài nguyên và có thể mất dấu thay đổi nếu không lưu snapshot lịch sử.

**Không xóa bảng đang được dashboard đọc rồi mới nạp** nếu có thể tránh; sử dụng staging và chuyển bản công bố sau khi kiểm tra đạt để người dùng không nhìn thấy dữ liệu nửa chừng.

### 6.2. Nạp tăng dần (incremental)

Chỉ lấy bản ghi mới hoặc đã thay đổi theo watermark, ví dụ `updated_at`. Một quy trình an toàn:

1. Lưu **watermark đã hoàn tất** của lần chạy thành công, không dựa vào thời gian máy đang chạy.
2. Đọc lại một **cửa sổ chồng lấn** phù hợp khả năng nguồn giao dữ liệu muộn, ví dụ 48 giờ nếu thực tế và SLA nguồn cho phép.
3. Phân trang và đọc nhất quán; lưu thời gian/ngưỡng trên và định danh các trang đã nhận.
4. Dedupe theo **khóa nghiệp vụ + phiên bản/thời điểm sửa nguồn**, không xóa bản có cùng ngày nhưng thuộc đơn khác.
5. **Upsert** vào bảng hiện hành hoặc ghi sự kiện vào bảng lịch sử theo đúng grain; xử lý xóa mềm/hủy bằng quy tắc riêng.
6. Chỉ cập nhật watermark sau khi nạp, kiểm tra và công bố hoàn tất.

Ví dụ watermark thành công là `2026-12-12T00:00:00Z`, cửa sổ chồng lấn 48 giờ. Lần tiếp theo đọc các thay đổi từ `2026-12-10T00:00:00Z` đến một **giới hạn trên cố định**; các bản ghi đã xử lý sẽ xuất hiện lại. Vì vậy, pipeline phải **idempotent**: chạy lại cùng dữ liệu không được nhân đôi kết quả. Cửa sổ 48 giờ chỉ là giả định minh họa; nếu nguồn sửa đơn sau nhiều tuần, cần CDC hoặc quy trình tái đối soát kỳ cũ, không tin rằng 48 giờ đủ mọi trường hợp.

### 6.3. Change Data Capture (CDC)

CDC ghi các thao tác chèn/sửa/xóa từ log giao dịch hoặc sự kiện thay đổi. Hữu ích khi cần đồng bộ nhiều lần trong ngày, lưu lịch sử và phát hiện xóa. Tuy nhiên, phải thiết kế **thứ tự sự kiện, bản cập nhật trùng lặp, sự kiện đến không theo thứ tự, thao tác xóa và cách khôi phục từ snapshot**. Không tự xem CDC là “đúng tuyệt đối thời gian thực”; nguồn và nền tảng truyền vẫn có độ trễ.

| Cách nạp | Điều kiện sử dụng | Điều kiện cần kiểm tra |
|---|---|---|
| Full refresh | Dữ liệu vừa phải, có snapshot đầy đủ | Độ đầy đủ snapshot, thời gian chạy, cách đổi bản công bố |
| Incremental theo `updated_at` | Nguồn có cột sửa đáng tin cậy và có thể đọc lại | Watermark, chồng lấn, dedupe, cập nhật muộn, xóa mềm |
| CDC | Có quyền/log thay đổi, yêu cầu lịch sử hoặc độ trễ thấp | Thứ tự event, snapshot ban đầu, xử lý delete, tái phát và trễ |
| Tệp được đẩy theo lô | Nguồn chỉ cung cấp file | Tên/đường dẫn, checksum, mã batch, phát hiện file thiếu/trùng, phiên bản |

### Ba thời điểm không được nhầm

- **Event time / business time:** thời điểm sự kiện nghiệp vụ thực sự diễn ra.
- **Source update time:** thời điểm hệ thống nguồn ghi bản sửa/trạng thái mới.
- **Ingestion time:** thời điểm pipeline tiếp nhận dữ liệu.

Một đơn bán ngày 10/12 có thể được điều chỉnh ngày 12/12 và nạp vào kho ngày 13/12. Nếu chỉ dùng ngày nạp để tính doanh thu, biểu đồ doanh thu theo ngày sẽ sai nghĩa. Cần ghi rõ quy tắc ghi nhận KPI và hỗ trợ cập nhật lại kỳ đã công bố khi có sự kiện muộn.

## 7. Thiết kế phép biến đổi và khóa để không nhân số liệu

Quy trình biến đổi nên tuân theo thứ tự có thể kiểm tra:

1. **Kiểm tra schema:** đủ cột, đúng tên/phiên bản, đọc được file và dữ liệu nguồn.
2. **Chuyển kiểu có locale:** mã đơn là Text, tiền là số thập phân chính xác, ngày theo định dạng nguồn xác nhận, timestamp có múi giờ.
3. **Chuẩn hóa mã:** ánh xạ cửa hàng/kênh/sản phẩm, giữ cả giá trị nguồn để truy vết.
4. **Giải quyết bản trùng:** phân biệt file gửi lại, bản sửa hợp lệ và hai giao dịch khác nhau.
5. **Quản lý bản ghi không hợp lệ:** quarantine với mã lỗi và người xử lý; không âm thầm loại rồi báo số liệu đầy đủ.
6. **Tạo fact/dimension:** xác nhận grain, khóa liên kết và thời điểm hiệu lực.
7. **Kiểm tra phép nối:** số dòng và tổng tiền trước/sau; phát hiện many-to-many ngoài dự kiến.
8. **Đối soát và công bố:** so sánh số liệu đã biến đổi với nguồn theo cùng quy tắc và kỳ, ghi phiên bản dữ liệu/KPI.

### Grain là cam kết quan trọng nhất

Một bảng `fact_sales_line` có grain **mỗi dòng sản phẩm của một đơn bán**. Một đơn có ba dòng hàng sẽ có ba dòng, vì vậy `order_id` không là khóa duy nhất ở bảng này; khóa có thể là (`source_system`, `source_order_id`, `line_id`). Nếu bảng `fact_refund` có grain **mỗi lần hoàn được phê duyệt**, một đơn có thể có nhiều giao dịch hoàn. Nối trực tiếp hai bảng ở mức đơn rồi cộng doanh thu sẽ có nguy cơ nhân tiền bán theo số lần hoàn.

**Giải pháp:** giữ hai fact theo grain riêng; đưa về **dòng sự kiện có dấu** hoặc tổng hợp từng fact theo khóa/ngày trước khi kết hợp. Nếu cần phân tích hoàn theo sản phẩm, phải có liên kết hoàn đến dòng hàng và quy tắc phân bổ được nghiệp vụ xác nhận; không tự chia đều cho các dòng.

### Khóa và chiều dùng chung

- Giữ cặp (`source_system`, `source_order_id`) để phân biệt cùng mã đơn ở POS và WEB.
- Dùng bảng ánh xạ mã nguồn → `store_id`/`product_id` chuẩn với ngày hiệu lực nếu có thay đổi.
- Nếu bảng `dim_store` lưu lịch sử chuyển vùng (SCD Type 2), tạo `store_sk` cho từng phiên bản và nối dòng fact tới phiên bản đúng thời điểm kinh doanh. Không nối chỉ bằng `store_id` rồi làm nhân dữ liệu.
- Kiểm soát bản ghi không tìm thấy dimension bằng ngoại lệ hoặc thành viên “chưa xác định” có quy ước; không tự gán sang cửa hàng gần giống tên.

## 8. Ví dụ đầu cuối: doanh thu thuần có hoàn tiền muộn

Xét doanh nghiệp bán lẻ giả định có POS và website. Dữ liệu bán hàng đã được chuẩn hóa, toàn bộ giá trị **VND chưa VAT**, đã xác định giao dịch bán hoàn tất và không có phí vận chuyển. Doanh thu gộp và giảm giá ở **grain dòng hàng**; hoàn tiền là sự kiện độc lập, có thể xảy ra ngày sau.

### 8.1. Nguồn bán hàng

| Ngày bán (VN) | Nguồn | Mã đơn | Dòng hàng | Cửa hàng | Gộp (VND) | Giảm giá (VND) |
|---|---|---|---|---|---:|---:|
| 2026-12-10 | POS | P-101 | 1 | ST-01 | 800.000 | 70.000 |
| 2026-12-10 | POS | P-101 | 2 | ST-01 | 400.000 | 30.000 |
| 2026-12-10 | POS | P-102 | 1 | ST-02 | 600.000 | 0 |
| 2026-12-10 | WEB | W-301 | 1 | ST-01 | 900.000 | 50.000 |
| **Tổng** | | | | | **2.700.000** | **150.000** |

Bảng hoàn tiền được phê duyệt:

| Mã hoàn | Mã đơn gốc | Ngày hoàn (VN) | Số tiền hoàn (VND) |
|---|---|---|---:|
| R-001 | POS / P-102 | 2026-12-11 | 100.000 |

Quy tắc KPI cho ví dụ: **doanh thu thuần theo ngày sự kiện** = giá trị dòng bán hoàn tất **sau giảm giá** vào ngày bán, trừ các khoản hoàn **được phê duyệt** vào ngày hoàn. Hệ thống cần giữ liên kết hoàn với đơn nguồn để kiểm tra, nhưng **không nối từng dòng bán với từng giao dịch hoàn** trước khi cộng tổng.

Kết quả:

| Ngày VN | Bán sau giảm giá | Hoàn đã duyệt | Doanh thu thuần theo ngày sự kiện |
|---|---:|---:|---:|
| 2026-12-10 | 2.550.000 | 0 | 2.550.000 |
| 2026-12-11 | 0 | 100.000 | −100.000 |
| **Cả hai ngày** | **2.550.000** | **100.000** | **2.450.000** |

Kiểm tra thủ công: `2.700.000 − 150.000 − 100.000 = 2.450.000 VND`. Số âm ở ngày hoàn tiền **có thể đúng theo quy tắc ngày sự kiện**; không nên mặc định mọi doanh thu ngày âm đều là lỗi. Nếu nghiệp vụ muốn gán hoàn về **ngày bán gốc**, lịch sử ngày 10/12 sẽ thay đổi và cần định nghĩa KPI/phiên bản riêng.

### 8.2. Tạo bảng sự kiện phục vụ tổng hợp

Sau khi đã chuẩn hóa và đối soát từng fact, một truy vấn SQL minh họa có thể hợp nhất các giá trị có dấu bằng `UNION ALL`:

```sql
-- Giả định hai bảng đã chuẩn hóa và có kiểu DECIMAL chính xác.
-- fact_sales_line: một dòng hàng bán hoàn tất hoặc đã có status.
-- fact_refund: một sự kiện hoàn; có thể có nhiều lần hoàn/đơn.
WITH signed_events AS (
    SELECT
        business_date,
        store_id,
        gross_amount_vnd - discount_amount_vnd AS net_amount_vnd
    FROM fact_sales_line
    WHERE sale_status = 'completed'

    UNION ALL

    SELECT
        refund_business_date AS business_date,
        store_id,
        -refund_amount_vnd AS net_amount_vnd
    FROM fact_refund
    WHERE refund_status = 'approved'
)
SELECT
    business_date,
    store_id,
    SUM(net_amount_vnd) AS net_sales_amount_vnd
FROM signed_events
GROUP BY business_date, store_id
ORDER BY business_date, store_id;
```

Trong thiết kế này, `store_id` của dòng hoàn phải được xác định theo **quy tắc quy thuộc cửa hàng được duyệt**, ví dụ cửa hàng của đơn bán gốc, và phải kiểm tra được bằng khóa đơn nguồn. Truy vấn chỉ minh họa một KPI; nếu dữ liệu có hoàn phí vận chuyển, nhiều loại thuế, ngoại tệ, hoàn khuyến mại hoặc trạng thái phức tạp, phải mở rộng hợp đồng và kiểm thử trước khi dùng để phát hành.

Ưu điểm của `UNION ALL` là không nhân dòng bán bởi số lần hoàn. Nó **không tự xử lý** trường hợp hoàn bị lặp khi nạp, hoàn bị hủy duyệt, hay một bản ghi bán được sửa sau đó; những vấn đề này phải giải quyết trong từng fact và cơ chế nạp trước khi tổng hợp.

## 9. Idempotency, chạy lại và xử lý dữ liệu đến muộn

Một pipeline vận hành tốt phải có thể chạy lại khi mạng lỗi, file được gửi lại hoặc người vận hành yêu cầu tính lại. Ba khái niệm cần tách:

- **Retry:** thử lại thao tác lỗi tạm thời (mạng/API), với giới hạn và thời gian giãn phù hợp.
- **Rerun/backfill:** xử lý lại một batch hay một khoảng lịch sử đã xác định.
- **Idempotency:** thực hiện lại cùng đầu vào không làm thay đổi kết quả ngoài kết quả đúng mong muốn; đặc biệt không nhân bản ghi và tiền.

Ví dụ API trả lại dòng `POS / P-102 / line 1` hai lần do lần chạy trước timeout sau khi đã nạp. Nếu pipeline **chỉ append** dữ liệu, 600.000 VND có thể bị cộng đôi. Thay vào đó, dùng khóa (`source_system`, `source_order_id`, `line_id`), mã phiên bản nguồn hoặc `updated_at` để chỉ giữ **bản hiện hành đúng**. Với dữ liệu lịch sử sự kiện, cần định danh **sự kiện** để không xóa mất hai cập nhật hợp lệ của cùng một đơn.

Đường xử lý có thể:

```text
1. Tạo run_id, batch_id, upper_bound và bộ tham số cửa sổ.
2. Đọc nguồn, lưu raw và dấu vết trang/file đã nhận.
3. Chuyển đổi và phân loại bản ghi.
4. Khử bản sao theo khóa + version, áp dụng thay đổi vào staging.
5. Kiểm tra chất lượng, đối soát, tạo bảng/partition công bố mới.
6. Công bố chỉ khi đạt ngưỡng và điều kiện nghiệm thu.
7. Ghi trạng thái SUCCESS và watermark mới.
8. Nếu lỗi: lưu nguyên nhân, không tiến watermark; rerun an toàn.
```

**Xóa, hoàn, hủy và sửa muộn** là các sự kiện quan trọng. Nếu nguồn không có CDC hoặc không cho đọc lịch sử thay đổi, chỉ dựa vào các dòng tạo mới hôm nay sẽ bỏ sót sửa ở kỳ trước. Có thể kết hợp cửa sổ chồng lấn, đối soát snapshot, tái xử lý các kỳ chưa chốt và quy trình mở lại kỳ đã chốt với phê duyệt.

### Không dùng thời điểm nạp để quyết định ngày báo cáo

Ví dụ hoàn của `P-102` diễn ra 11/12 nhưng API cung cấp ngày 13/12. Khi nạp ngày 13/12, pipeline vẫn gán `refund_business_date = 2026-12-11` nếu hợp đồng là ngày hoàn. Dashboard ngày 11/12 cần cập nhật lại có dấu vết; không ghi khoản hoàn vào ngày 13/12 chỉ vì đó là ngày nạp.

Thiết kế nên ghi **`event_at`, `updated_at`, `ingested_at`, `batch_id`, phiên bản nguồn** để hỗ trợ tái hiện trạng thái số liệu tại một thời điểm phát hành khi cần.

## 10. Chất lượng, đối soát và cổng công bố dữ liệu

Trong BI, “job chạy thành công” mới nói rằng chương trình không báo lỗi. **Dữ liệu đạt để dùng** còn đòi hỏi kiểm tra hợp đồng và KPI.

| Loại kiểm tra | Ví dụ | Biện pháp khi không đạt |
|---|---|---|
| **Schema** | Cột `order_id` bị đổi kiểu, trường tiền bị xóa | Chặn biến đổi bị ảnh hưởng, thông báo chủ nguồn |
| **Đầy đủ** | Mất dữ liệu của 1/12 cửa hàng trong ngày | Cảnh báo thiếu phạm vi, không coi không có dữ liệu là doanh thu bằng 0 |
| **Duy nhất** | Trùng khóa dòng hàng hiện hành | Dedupe đúng version hoặc đưa ngoại lệ |
| **Hợp lệ** | Mã trạng thái chưa ánh xạ; parse tiền thất bại | Quarantine với nguyên nhân |
| **Tham chiếu** | `store_id` không tồn tại ở dimension đúng ngày | Kiểm tra mapping/lịch sử dimension |
| **Nhất quán** | Giảm giá vượt gộp mà không có trường hợp nghiệp vụ hợp lệ | Điều tra với chủ KPI |
| **Kịp thời** | Không có snapshot nguồn đến thời điểm chốt | Báo dữ liệu trễ; không công bố như đã cập nhật |
| **Đối soát** | Số đơn, tổng gộp, giảm giá, hoàn không khớp nguồn | Phân tích khác grain, kỳ, VAT, trạng thái, bản trùng hoặc thiếu |

Đặt cổng kiểm soát tại **raw → staging**, **staging → curated** và **curated → semantic**:

1. **Raw → staging:** đúng định dạng/kiểu và metadata nguồn, xác định dòng lỗi.
2. **Staging → curated:** khóa hợp lệ, mapping đầy đủ theo chính sách, dedupe có giải thích, số dòng hợp lý.
3. **Curated → semantic:** số tổng đối soát theo **cùng kỳ, nguồn, đơn vị và định nghĩa**; chất lượng đủ để phát hành KPI.

Một mẫu nhật ký kiểm tra:

| batch_id | source_rows | accepted_rows | quarantine_rows | duplicate_retries | sum_source_vnd | sum_accepted_vnd | gate |
|---|---:|---:|---:|---:|---:|---:|---|
| B-20261210-01 | 5 | 4 | 0 | 1 | 2.700.000 (sau khử bản gửi lặp) | 2.700.000 | PASS |

Bảng này minh họa **5 bản ghi đầu vào gồm 4 dòng hàng duy nhất và 1 bản gửi lặp**, không nói rằng một bản ghi bất kỳ có thể bị bỏ mà không kiểm tra khóa/phiên bản. Nếu nguồn có 5 **giao dịch thực** thì không được dedupe còn 4. `sum_source_vnd` phải định nghĩa là tổng sau khi loại **bản gửi lại thực sự**, không cộng cả bản lặp rồi dùng làm chuẩn đối soát.

**Ngưỡng đối soát** phải được chủ KPI/phụ trách dữ liệu chấp thuận. Chẳng hạn một báo cáo tiền có ngưỡng minh họa sai lệch ≤ 0,1% đồng thời yêu cầu không có lỗi nghiêm trọng về sai đơn vị, lộ dữ liệu hoặc mất cửa hàng. Tuy nhiên, không lấy ngưỡng phần trăm để bỏ qua sai lệch tuyệt đối lớn hoặc để chia cho mẫu số bằng 0. Khi chênh lệch cần xử lý, lưu **giá trị VND, tỷ lệ (nếu định nghĩa được), nhóm bị ảnh hưởng và người xác nhận**.

### Phát hành an toàn

Không công bố dữ liệu đang nạp dở. Có thể biến đổi ra bảng/partition phiên bản mới, chạy kiểm tra, sau đó chuyển con trỏ hoặc thực hiện thay thế nguyên tử theo khả năng nền tảng. Nếu gate không đạt, giữ bản đã được duyệt trước đó và **hiển thị rõ dữ liệu đang cũ**; chủ động gửi thông báo sự cố theo quy trình. Đừng gắn nhãn “cập nhật hôm nay” khi batch hôm nay chưa đạt.

## 11. Điều phối, lịch cập nhật và giám sát

Một báo cáo làm mới trước 08:00 cần **lịch pipeline tính ngược** từ thời điểm người dùng cần số liệu:

| Chặng | Mốc minh họa theo giờ Việt Nam | Điều kiện để qua bước |
|---|---|---|
| Nguồn POS/WEB/hoàn tiền chốt dữ liệu D | 06:00 ngày D+1 | Có đủ phạm vi nguồn theo quy ước |
| Nạp raw và kiểm tra đầu vào | 06:00–06:20 | Đủ file/API/page, có batch log |
| Staging, mapping, dedupe | 06:20–06:40 | Không còn lỗi bắt buộc chưa xử lý |
| Mô hình fact/dimension và đối soát | 06:40–07:20 | KPI/khóa/giá trị đạt gate |
| Công bố semantic và làm mới dashboard | 07:20–07:45 | Refresh thành công, quyền và phiên bản đúng |
| Kiểm tra sau công bố, dự phòng | 07:45–08:00 | Chấp nhận nghiệp vụ hoặc trạng thái vận hành rõ ràng |

Đây là **lịch giả định**, không phải cam kết tốc độ có thể đạt ở mọi công cụ. Nếu nguồn thực tế chỉ chốt lúc 09:00, thiết kế trên bất khả thi và phải thương lượng lại lịch hoặc đưa ra báo cáo tạm với chú thích riêng. Không thể “tối ưu ETL” để làm dữ liệu xuất hiện trước khi nguồn tạo ra.

### Theo dõi ít nhất năm nhóm tín hiệu

| Tín hiệu | Ví dụ chỉ số | Ý nghĩa |
|---|---|---|
| **Freshness** | Thời điểm sự kiện mới nhất, độ trễ so với giờ chốt | Dữ liệu có mới đúng kỳ yêu cầu? |
| **Completeness** | Số nguồn/cửa hàng có dữ liệu, số batch thiếu | Có đủ phạm vi hay không? |
| **Quality** | Số dòng quarantine, lỗi khóa, sai số đối soát | Dữ liệu có đáng tin? |
| **Reliability** | Tỷ lệ chạy thành công, thời gian chạy, lần retry, số sự cố | Pipeline có ổn định? |
| **Consumption** | Dashboard refresh/semantic load thành công, người dùng đọc được | Dữ liệu đã đến đích báo cáo? |

Thiết lập **run log** gồm `run_id`, `batch_id`, nguồn, khoảng watermark, số bản ghi nhận/đạt/lỗi, thời gian bắt đầu/kết thúc, phiên bản mã, trạng thái và nguyên nhân. Cảnh báo cần có **người nhận, mức ưu tiên, cách xử lý và thời hạn phản hồi**, tránh chỉ gửi thông báo thành công/thất bại không thể hành động.

Đối với trường hợp phải chạy lại, lưu **quy trình runbook**: kiểm tra nguồn, xác định batch/cửa sổ, kiểm tra khóa, chạy lại không nhân số, đối soát và xác nhận phát hành. Phân quyền người vận hành và người duyệt sửa số liệu nên rõ ràng.

## 12. Tổ chức mô hình dữ liệu và vòng đời lịch sử

### Fact, dimension và semantic layer

Tùy mục tiêu, một sơ đồ hình sao có thể gồm:

| Bảng | Grain | Nội dung | Khóa liên kết |
|---|---|---|---|
| `fact_sales_line` | Một dòng hàng của một lần bán | Số lượng, doanh thu gộp, giảm giá, trạng thái | `store_sk`, `product_sk`, ngày, mã đơn nguồn |
| `fact_refund` | Một sự kiện hoàn được ghi nhận | Giá trị hoàn, trạng thái, ngày hoàn, tham chiếu đơn | Mã hoàn, mã đơn nguồn, khóa cửa hàng/ngày theo quy tắc |
| `dim_store` | Một cửa hàng hoặc một phiên bản lịch sử cửa hàng | Tên, vùng, ngày hiệu lực | `store_sk` / `store_id` |
| `dim_product` | Một sản phẩm hoặc phiên bản sản phẩm | SKU, nhóm hàng | `product_sk` |
| `dim_date` | Một ngày lịch | Ngày, tuần, tháng, quý | `date_key` |

Chọn **grain trước**, rồi chọn bảng và khóa. Doanh thu bán theo dòng và hoàn theo sự kiện có thể tổng hợp riêng rồi kết hợp thành KPI. Nếu nhóm cần lợi nhuận, tồn kho hoặc dự báo, đó là những fact và quy tắc riêng; không nên thêm cột vào fact bán hàng rồi làm mất ý nghĩa grain.

### Quản lý thay đổi lịch sử dimension

Nếu cửa hàng `ST-01` chuyển từ Vùng A sang Vùng B vào 01/01/2027, báo cáo phải quyết định:

- **Theo vùng tại thời điểm bán:** giao dịch cũ trước ngày chuyển vẫn thuộc Vùng A; cần lưu phiên bản lịch sử (chẳng hạn SCD Type 2) hoặc khóa thuộc vùng theo thời điểm.
- **Theo vùng hiện hành:** mọi giao dịch của cửa hàng hiển thị theo Vùng B; có thể sử dụng thuộc tính hiện tại khi báo cáo cần cách nhìn này.

Hai kiểu phân tích đều có thể hợp lệ, nhưng trả lời **câu hỏi khác nhau**. Nên đặt tên rõ và ghi trong hợp đồng KPI. ETL/ELT phải bảo toàn dấu vết phiên bản để báo cáo lịch sử không tự đổi mà người dùng không được giải thích.

## 13. Công cụ triển khai và ranh giới trách nhiệm

Thiết kế nên xuất phát từ nhu cầu, không bắt đầu bằng yêu cầu dùng một công cụ cụ thể:

| Thành phần | Lựa chọn có thể gặp | Cần đảm bảo |
|---|---|---|
| Trích xuất/nạp | Job chạy theo lịch, API/CSV, dịch vụ đồng bộ, CDC | Quyền nguồn, watermark/batch, retry, idempotency |
| Biến đổi | SQL trong kho dữ liệu, Power Query, công cụ xử lý ETL, mô hình ELT | Kiểu chính xác, mapping, grain, mã phiên bản |
| Lưu trữ | SQL database, kho dữ liệu, lakehouse, workbook nhỏ | Tách raw/curated, quyền, lịch sử và khả năng tái tính |
| Semantic/KPI | Mô hình BI, view/measure chung, lớp metric | Một định nghĩa KPI được quản lý và đối soát |
| Trình bày | Excel, Power BI, Tableau, Looker | Cập nhật, phân quyền, thời điểm dữ liệu và hướng dẫn sử dụng |
| Orchestration/giám sát | Scheduler, workflow/DAG, nhật ký và cảnh báo | Thứ tự phụ thuộc, kiểm tra sau chạy và khôi phục |

**Excel/Power Query:** phù hợp để bắt đầu từ các tệp có cấu trúc và nguồn nhỏ; đặt kiểu bằng quy tắc locale, duy trì workbook/tệp chuẩn và lịch refresh có chủ sở hữu. Khi nhiều người dùng hoặc tệp thường xuyên bị sửa, cần cơ chế phiên bản và tập trung hóa.

**Power BI:** mô hình semantic, Power Query, DAX và refresh hỗ trợ phân tích, nhưng phần nạp/kiểm tra nguồn nên được tổ chức rõ. Nếu có kho dữ liệu, nên dùng các bảng chuẩn đã qua kiểm tra; thử phân quyền theo vai trò và thời gian refresh thực tế.

**Tableau:** có thể dùng nguồn dữ liệu chuẩn và các phép tính trình bày; cần kiểm tra kiểu join/relationship, extract, lịch refresh và quyền truy cập. Không biến mỗi workbook thành một nguồn sự thật KPI độc lập.

**Looker:** lớp mô hình và các phép tính cần dựa trên fact/dimension có grain đúng; kiểm tra định nghĩa measure, quan hệ join, cache, quyền Explore và thời điểm dữ liệu nguồn. Việc dashboard tải thành công không thay thế kiểm tra đối soát upstream.

Khi số lượng nguồn, người dùng hoặc tần suất cập nhật tăng, cần xem xét dịch chuyển các bước chuẩn hóa dùng chung ra **pipeline và kho dữ liệu trung tâm**, để cùng KPI phục vụ nhiều công cụ báo cáo.

## 14. Bảo mật, nguồn gốc và chi phí vận hành

Thiết kế dữ liệu phục vụ BI cần trả lời những câu hỏi ngoài logic tính toán:

- **Quyền đọc nguồn:** chỉ cấp quyền tối thiểu để truy cập bảng/trường cần thiết; không để mật khẩu, token trong workbook hay file mã được chia sẻ.
- **Dữ liệu cá nhân:** xác định có cần trường định danh khách hàng ở lớp báo cáo không; che/giảm thiểu dữ liệu theo chính sách, phân quyền raw và curated khác nhau khi cần.
- **Nguồn gốc (*lineage*):** mỗi KPI phải truy ngược được tới bảng nguồn, phiên bản biến đổi và các kiểm tra đã chạy.
- **Retention:** giữ raw, log và bản snapshot trong thời hạn đủ để đối soát/tái xử lý và phù hợp quy định; không mặc định giữ mọi dữ liệu vĩnh viễn.
- **Chi phí:** cân đối chu kỳ refresh, số lần quét toàn bảng, lưu trữ raw, tính toán lại lịch sử và truy vấn dashboard. Một yêu cầu đổi từ cập nhật ngày sang 5 phút có thể thay đổi đáng kể chi phí.
- **Phân quyền theo ngữ nghĩa:** người dùng thấy đúng cửa hàng/vùng, đồng thời các bản xuất Excel hoặc CSV không vượt quyền truy cập được phép.

Khi dữ liệu đã phát hành được điều chỉnh ở kỳ cũ, cần có **changelog** nêu kỳ, lý do, KPI, số liệu bị ảnh hưởng, người duyệt và phiên bản có hiệu lực. Chỉ số “doanh thu đã chốt” phải được thống nhất cách mở lại kỳ và kiểm tra.

## 15. Bài thực hành thiết kế ETL/ELT và tính kết quả

**Bối cảnh giả định:** Nhóm BI nhận dữ liệu bán từ POS/WEB và dữ liệu hoàn tiền. Cần phát hành doanh thu thuần theo **ngày sự kiện giờ Việt Nam** trước 08:00 ngày hôm sau. Giá trị là **VND chưa VAT**, không có phí vận chuyển; giảm giá đã tách khỏi số gộp. Chỉ tính đơn có trạng thái `completed`, hoàn có trạng thái `approved`. Bảng đích `fact_sales_line` có grain **một dòng hàng bán hiện hành**; `fact_refund` có grain **một sự kiện hoàn duy nhất**.

### Dữ liệu đầu vào

Các mã đơn cùng nguồn và `line_id` định danh duy nhất dòng bán; POS gửi lại một dòng do retry:

| Bản raw | Nguồn | Đơn | Dòng | Cửa hàng | Thời điểm bán | Trạng thái | Gộp | Giảm giá |
|---:|---|---|---|---|---|---|---:|---:|
| 1 | POS | P-100 | 1 | ST-01 | `2026-12-12 09:00+07:00` | `completed` | 1.000.000 | 100.000 |
| 2 | POS | P-101 | 1 | ST-02 | `2026-12-12 09:20+07:00` | `completed` | 500.000 | 0 |
| 3 | WEB | W-020 | 1 | ST-01 | `2026-12-12T03:00:00Z` | `completed` | 700.000 | 50.000 |
| 4 | POS | P-101 | 1 | ST-02 | `2026-12-12 09:20+07:00` | `completed` | 500.000 | 0 |

Hệ thống hoàn tiền cung cấp:

| refund_id | Đơn nguồn | Thời điểm hoàn | Trạng thái | Tiền hoàn |
|---|---|---|---|---:|
| R-100 | POS / P-100 | `2026-12-13 08:00+07:00` | `approved` | 200.000 |

Giả định dòng 4 được **xác minh là bản gửi lại giống hệt dòng 2**, không phải giao dịch mới hay phiên bản sửa. `ST-01` và `ST-02` là các mã cửa hàng hợp lệ. Source WEB dùng UTC; nguồn POS/hoàn tiền dùng giờ Việt Nam.

**Yêu cầu:**

1. Vẽ sơ đồ các lớp từ nguồn đến dashboard; chọn ETL, ELT hoặc kết hợp và giải thích điều kiện lựa chọn.
2. Liệt kê ít nhất sáu trường metadata/kiểm soát cần lưu để nạp lại an toàn, xử lý dữ liệu đến muộn và truy vết số liệu.
3. Xác định khóa dedupe của dòng bán, khóa của fact hoàn và cách tránh nhân doanh thu khi nối hai fact.
4. Chuyển ngày của các giao dịch về **ngày nghiệp vụ Việt Nam**, tính tổng gộp, giảm giá, hoàn và **doanh thu thuần theo ngày sự kiện** cho 12/12, 13/12 và cả hai ngày.
5. Đề xuất ít nhất **năm phép kiểm tra** trước khi công bố và cách xử lý nếu không đủ dữ liệu một cửa hàng.
6. Vẽ thứ tự pipeline để sẵn sàng trước 08:00, với điều kiện nguồn có thể chốt đúng thời gian; mô tả hai tình huống cần rerun/backfill.

### Gợi ý tự đối chiếu

- Một luồng hợp lý: **POS/WEB/hoàn → raw có batch → staging chuẩn timezone/khóa/kiểu → dedupe và kiểm tra → fact bán + fact hoàn → semantic KPI → dashboard**. Với kho dữ liệu đủ năng lực, có thể nạp raw rồi ELT; nếu dữ liệu không được phép vào raw, phải lọc hoặc bảo vệ trước load.
- Khóa bán: (`source_system`, `order_id`, `line_id`) cho bảng hiện hành. Fact hoàn dùng `refund_id` có phạm vi nguồn rõ ràng, hoặc (`source_system`, `refund_id`). Nạp lại dòng 4 không tạo thêm 500.000 VND. Tổng hợp hai fact riêng hoặc tạo sự kiện có dấu rồi `UNION ALL`.
- Gợi ý metadata: `source_system`, `source_order_id`, `source_updated_at`/version, `event_at_utc`, `ingested_at_utc`, `batch_id`, `run_id`, trạng thái kiểm tra và phiên bản quy tắc biến đổi.
- Hai nguồn đều thuộc ngày **2026-12-12 theo giờ Việt Nam**: WEB lúc 03:00Z là 10:00+07. Dòng hoàn thuộc **2026-12-13**.
- Sau dedupe: **3 dòng bán duy nhất**, gộp `1.000.000 + 500.000 + 700.000 = 2.200.000 VND`; giảm giá `100.000 + 0 + 50.000 = 150.000 VND`; hoàn `200.000 VND`. Doanh thu thuần ngày 12/12 là **2.050.000 VND**; ngày 13/12 là **−200.000 VND**; cả hai ngày là **1.850.000 VND**.
- Kiểm tra: đủ nguồn/cửa hàng; khóa bán và hoàn duy nhất; trạng thái hợp lệ; số tiền parse đúng/không âm theo loại nghiệp vụ; ánh xạ cửa hàng; chênh số bản ghi/tổng tiền theo nguồn; lịch cập nhật đạt; quyền xem đúng vùng. Nếu thiếu cửa hàng, báo **chưa đủ phạm vi** và không tự coi doanh thu cửa hàng đó bằng 0.
- Tình huống chạy lại: nguồn gửi trùng batch sau timeout; hoàn được duyệt đến muộn nhưng thuộc ngày 13/12; hoặc bản bán của ngày cũ được sửa. Chạy lại theo cửa sổ/kỳ, bảo đảm idempotency và ghi dấu lịch sử sửa số liệu.

## 16. Checklist nghiệm thu thiết kế trước khi triển khai

- [ ] Đã xác định **quyết định kinh doanh, KPI, kỳ, grain, nguồn, quyền, lịch và tiêu chí nghiệm thu**.
- [ ] Mỗi nguồn có **owner, schema contract, khóa, cách đọc, giới hạn truy cập, timezone và khả năng sửa/xóa**.
- [ ] Đã lựa chọn **ETL/ELT hoặc lai** theo nguồn lực xử lý, bảo mật, chi phí và yêu cầu tái xử lý.
- [ ] Có phân lớp **raw, staging, curated, semantic và presentation** về trách nhiệm, dù triển khai trên ít công cụ.
- [ ] Đã thiết kế **full/incremental/CDC**, watermark, cửa sổ chồng lấn, dedupe, retry, rerun và backfill.
- [ ] Bảng fact/dimension có **grain, khóa, phạm vi duy nhất, cách xử lý lịch sử và sự kiện đến muộn**.
- [ ] Logic KPI xử lý đúng **VAT, giảm giá, hoàn tiền, trạng thái, tiền tệ và ngày nghiệp vụ** theo phạm vi đã duyệt.
- [ ] Có **quarantine, data quality checks, đối soát nguồn và gate công bố**; dữ liệu lỗi không âm thầm biến mất.
- [ ] Pipeline có **lịch phụ thuộc, nhật ký batch, chỉ số freshness/completeness/quality, cảnh báo và runbook**.
- [ ] Dashboard hiển thị **thời điểm dữ liệu, trạng thái cập nhật, định nghĩa chỉ số và quyền truy cập** đúng.
- [ ] Có kiểm thử lần chạy lại **không nhân bản ghi**, phép nối không nhân tiền, một batch lỗi không bị báo thành công.
- [ ] Người dùng nghiệp vụ và chủ dữ liệu đã nghiệm thu kết quả bằng **bộ số liệu mẫu, đối soát và kịch bản phát hành**.

Thiết kế ETL hoặc ELT thành công không được đo bằng số bước biến đổi hay số dashboard đã tạo. Giá trị của nó nằm ở chỗ **một dữ kiện có thể đi từ nguồn đến quyết định một cách đúng nghĩa, truy vết được, chạy lại an toàn và cập nhật đúng lịch**. Khi đáp ứng những điều kiện ấy, Excel, Power BI, Tableau và Looker có thể sử dụng cùng nền tảng dữ liệu và KPI đáng tin cậy để hỗ trợ quyết định kinh doanh.
