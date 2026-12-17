# Quản lý múi giờ, thời điểm giao dịch và ngày chốt báo cáo

## 1. Vì sao quy ước thời gian quyết định độ tin cậy của báo cáo?

Trong Business Intelligence (BI), cùng một giao dịch có thể được ghi nhận vào **hai ngày khác nhau** nếu một báo cáo dùng ngày UTC, còn báo cáo khác dùng giờ địa phương. Một giao dịch cũng có thể xuất hiện trong báo cáo mới nhất nhưng vắng mặt ở bản báo cáo đã gửi hôm trước nếu dữ liệu đến muộn. Những sai lệch này ảnh hưởng trực tiếp đến doanh thu theo ngày, tỷ lệ chuyển đổi, đối soát tài chính và quyết định kinh doanh.

Chẳng hạn, một khoản thanh toán xảy ra lúc **2026-04-30 17:10 UTC** tương đương **2026-05-01 00:10 tại Việt Nam** (Asia/Ho_Chi_Minh). Nếu lấy phần ngày từ dấu thời gian UTC, khoản này vào **30/04**; nếu lấy ngày kinh doanh theo lịch Việt Nam, nó vào **01/05**. Hai cách đều có thể phù hợp với một mục đích riêng, nhưng không thể trộn chúng trong cùng KPI.

Để chuẩn hóa chỉ số, xây dựng mô hình dữ liệu và triển khai báo cáo trong Excel, Power BI, Tableau hoặc Looker, cần thống nhất ba câu hỏi:

1. **Sự kiện nào tạo ra chỉ số?** Ví dụ, tạo đơn, thanh toán thành công, ghi sổ hay tiền thực sự về tài khoản?
2. **Sự kiện được xếp vào ngày nào?** Ngày UTC, ngày lịch tại cửa hàng, hay ngày kinh doanh theo giờ đóng ca?
3. **Báo cáo biết đến dữ liệu tại thời điểm nào?** Báo cáo đang cập nhật liên tục, tạm chốt hay đã đóng kỳ và phát hành một phiên bản cố định?

Một báo cáo đáng tin phải trả lời được cả ba, ngoài việc có công thức tính đúng.

## 2. Phân biệt các mốc thời gian của một giao dịch

Một đơn hàng không có duy nhất một “ngày giao dịch”. Các hệ thống bán hàng, cổng thanh toán, kho dữ liệu và kế toán thường ghi nhiều mốc khác nhau:

| Trường thời gian | Ý nghĩa nghiệp vụ | Khi nào nên sử dụng |
|---|---|---|
| **created_at** | Khách tạo đơn | Lượng đơn đặt, phễu mua hàng, thời gian từ tạo đến thanh toán. |
| **paid_at / captured_at** | Thanh toán được chấp nhận hoặc thu tiền thành công theo định nghĩa hệ thống | Doanh thu theo thanh toán, tỷ lệ đơn thanh toán; cần nêu rõ trạng thái nào đủ điều kiện. |
| **fulfilled_at / delivered_at** | Giao hàng hoàn tất | Hiệu suất thực hiện đơn, SLA vận chuyển; đôi khi phục vụ điều kiện ghi nhận doanh thu. |
| **posted_at / accounting_date** | Nghiệp vụ được hạch toán trong sổ kế toán hoặc gắn với kỳ kế toán | Báo cáo kế toán, đối soát sổ cái, kỳ tài chính. |
| **settled_at** | Cổng thanh toán hoặc ngân hàng hoàn tất quyết toán tiền | Quản trị dòng tiền và đối soát thanh toán. |
| **refunded_at** | Khoản hoàn tiền được xử lý theo định nghĩa đã chốt | Báo cáo hoàn tiền, điều chỉnh doanh thu. |
| **source_event_at** | Thời điểm nguồn phát sinh hoặc ghi nhận sự kiện | Phân tích sự kiện; cần đánh giá độ đúng của đồng hồ hệ thống nguồn. |
| **ingested_at / loaded_at** | Kho dữ liệu nhận bản ghi | Độ trễ pipeline, xác định dữ liệu đã có trước giờ chốt. |
| **updated_at** | Thời điểm bản ghi bị cập nhật | Phát hiện thay đổi; không tự động được xem là ngày giao dịch. |
| **report_as_of_at** | Điểm thời gian mà phiên bản báo cáo phản ánh dữ liệu đã biết | Tái tạo báo cáo ở một lần phát hành cụ thể. |

**Ví dụ:** đơn được tạo lúc 23:40 ngày 30/04, thanh toán lúc 00:10 ngày 01/05, giao hàng ngày 03/05 và hạch toán ngày 04/05. Chỉ số “số đơn tạo trong tháng 4” có thể tính đơn này vào tháng 4; “doanh thu theo ngày thanh toán” tính vào tháng 5; “doanh thu kế toán” phụ thuộc chính sách ghi nhận và kỳ kế toán đã được duyệt. Không có một ngày nào đúng cho mọi chỉ số.

Điểm cần chốt là **quy tắc nghiệp vụ**, không phải thói quen lấy trường thời gian có sẵn. Chẳng hạn, với “doanh thu theo thanh toán”, hãy xác định liệu chỉ ghi nhận sự kiện thanh toán thành công đầu tiên, có tính thanh toán từng phần hay không, xử lý hoàn tiền thế nào và có bao gồm thuế/phí vận chuyển hay không.

## 3. Chuẩn hóa múi giờ từ nguồn đến mô hình dữ liệu

### 3.1. Phân biệt instant, giờ hiển thị và ngày báo cáo

- **Thời điểm tuyệt đối (instant)**: một điểm trên trục thời gian, có thể biểu diễn bằng UTC, chẳng hạn 2026-04-30T17:10:00Z. Đây là cách thích hợp để so sánh thứ tự các sự kiện từ nhiều hệ thống.
- **Giờ địa phương (local datetime)**: cách hiển thị thời điểm đó tại một múi giờ, chẳng hạn 2026-05-01 00:10 ở Asia/Ho_Chi_Minh.
- **Ngày lịch địa phương (local calendar date)**: phần ngày 2026-05-01 sau khi chuyển đổi sang múi giờ đã chọn.
- **Ngày kinh doanh (business date)**: nhãn ngày do chính sách vận hành quyết định, đôi khi khác ngày lịch vì ca kinh doanh kết thúc sau nửa đêm.
- **Kỳ báo cáo (reporting period)**: tuần/tháng/quý mà ngày kinh doanh hoặc ngày hạch toán được ánh xạ vào.

Múi giờ nên được lưu bằng **tên vùng IANA** như Asia/Ho_Chi_Minh, Asia/Tokyo hay America/New_York, kèm theo quy tắc chọn vùng (theo cửa hàng, giao dịch, pháp nhân hay múi giờ tập đoàn). Dấu giờ lệch cố định như UTC+07:00 chỉ cho biết chênh lệch tại một thời điểm; nó không mô tả mọi thay đổi lịch sử hoặc quy tắc giờ mùa hè của một vùng.

**Nguyên tắc triển khai:** giữ timestamp nguồn cùng thông tin xuất xứ; chuẩn hóa instant sang UTC; sau đó tạo các trường dẫn xuất theo múi giờ và chính sách báo cáo. Với hệ thống nhiều cửa hàng, lưu hoặc liên kết được múi giờ áp dụng tại thời điểm giao dịch. Nếu cấu hình cửa hàng có thể thay đổi theo thời gian, cần có lịch sử hiệu lực của cấu hình.

~~~mermaid
flowchart LR
    A["Nguồn: event time + zone/offset + transaction ID"] --> B["Chuẩn hóa instant UTC"]
    B --> C["Xác định local datetime theo vùng đã chọn"]
    C --> D["Sinh calendar date / business date"]
    D --> E["Fact + ngày báo cáo + phiên bản dữ liệu"]
    E --> F["Excel / Power BI / Tableau / Looker"]
    B --> G["Ghi nhận ingested_at UTC"]
    G --> E
~~~

### 3.2. Trường hợp có giờ mùa hè (DST)

Một số vùng đổi độ lệch UTC theo mùa. Trong lần **lùi đồng hồ**, giờ địa phương như 01:30 có thể xảy ra **hai lần**, tương ứng hai thời điểm UTC khác nhau. Trong lần **tiến đồng hồ**, một số giờ địa phương không tồn tại. Vì vậy:

- Không đổi tất cả thời điểm toàn cầu bằng cách cộng hoặc trừ một số giờ cố định.
- Không coi chuỗi “2026-11-01 01:30” không có múi giờ/offset là một instant duy nhất nếu vùng quan sát có thể đổi giờ.
- Khi chỉ nhận thời gian địa phương từ hệ thống nguồn, yêu cầu thêm timezone, offset hoặc quy tắc xử lý thời gian mơ hồ/không tồn tại; nếu chưa đủ dữ liệu, đánh dấu bản ghi để xử lý thay vì tự suy đoán.
- Không tính thời lượng thực bằng cách trừ hai chuỗi giờ địa phương quanh thời điểm đổi DST; hãy trừ hai instant UTC.

Ở Việt Nam, Asia/Ho_Chi_Minh hiện dùng UTC+07:00 và không áp dụng DST. Tuy vậy, cách thiết kế lưu UTC kết hợp tên vùng vẫn phù hợp khi dữ liệu mở rộng ra thị trường khác.

### 3.3. Chuẩn hợp đồng dữ liệu thời gian

Một hợp đồng dữ liệu tối thiểu cho giao dịch có thể quy định:

| Trường | Kiểu/định dạng đề xuất | Quy tắc |
|---|---|---|
| transaction_id | Khóa duy nhất | Không được trùng theo phiên bản sự kiện; phục vụ chống ghi kép. |
| paid_at_utc | UTC timestamp có chỉ báo vùng | Thời điểm thành công theo hệ thống thanh toán, ví dụ 2026-04-30T17:10:00Z. |
| source_timezone | Tên vùng IANA | Múi giờ cửa hàng hoặc pháp nhân dùng để gán ngày báo cáo. |
| paid_local_at | Dẫn xuất để trình bày | Chuyển từ paid_at_utc sang source_timezone; tránh nhập tay. |
| business_date | Date, không kèm giờ | Sinh bằng quy tắc cutover của ngày kinh doanh. |
| ingested_at_utc | UTC timestamp | Ghi khi dữ liệu đến lớp sử dụng cho báo cáo. |
| accounting_date | Date theo kỳ kế toán | Do quy tắc kế toán quyết định; không tự suy từ paid_at. |
| record_version / event_id | ID phiên bản hoặc sự kiện | Giúp tái dựng thay đổi và truy vết số liệu. |

Trong các cơ sở dữ liệu, ý nghĩa kiểu TIMESTAMP, TIMESTAMP WITH TIME ZONE và datetimeoffset có thể khác nhau tùy hệ quản trị. Phải kiểm tra cách lưu, chuyển đổi và hiển thị thực tế; tên kiểu dữ liệu tự nó không đảm bảo ứng dụng đã bảo tồn múi giờ gốc.

## 4. Quy định ngày kinh doanh và mốc chuyển ngày

**Ngày lịch** thường đổi lúc 00:00 theo múi giờ được chọn. Nhưng nhà hàng, rạp chiếu phim, cửa hàng hoạt động qua đêm hoặc ca sản xuất có thể quy định **ngày kinh doanh đổi lúc 04:00**.

Với cửa hàng dùng Asia/Ho_Chi_Minh và mốc chuyển ngày 04:00:

| Thời điểm địa phương | Ngày lịch | Ngày kinh doanh |
|---|---|---|
| 2026-04-30 23:30 | 30/04 | 30/04 |
| 2026-05-01 02:30 | 01/05 | **30/04** |
| 2026-05-01 04:00 | 01/05 | **01/05** |
| 2026-05-01 10:15 | 01/05 | 01/05 |

Quy tắc ví dụ: nếu giờ địa phương **nhỏ hơn 04:00**, gán ngày kinh doanh là ngày lịch trước đó; từ **04:00 trở đi**, gán ngày hiện tại. Do đó dữ liệu lúc 02:30 ngày 01/05 vẫn thuộc kỳ kinh doanh tháng 4 nếu kỳ báo cáo được xác định theo business_date.

Mốc 04:00 chỉ là **giả định minh họa**, không mặc định áp dụng cho mọi doanh nghiệp. Cần lưu cả timezone, mốc chuyển ngày và thời hạn hiệu lực của quy tắc. Khi thay đổi chính sách, phải quyết định rõ lịch sử có được tính lại hay không. Đối với vùng có DST, hãy xác định ngày kinh doanh dựa trên giờ địa phương và quy tắc đã được phê duyệt, rồi kiểm thử cả ngày đổi giờ.

Đừng trộn dữ liệu theo ngày lịch của khách, ngày kinh doanh cửa hàng và ngày hạch toán kế toán vào cùng một biểu đồ nếu không có nhãn phân biệt. Với tổ chức đa quốc gia, cần quyết định báo cáo tập đoàn được tổng hợp theo **múi giờ chung** hay theo **ngày kinh doanh từng đơn vị**; hai chính sách tạo ra biên kỳ khác nhau.

## 5. Ngày chốt báo cáo: ba mốc khác nhau

“Chốt tháng 4” là câu nói chưa đủ rõ. Nên tách:

1. **Kết thúc kỳ nghiệp vụ (period_end):** ranh giới giữa tháng 4 và tháng 5 theo quy tắc ngày đã thống nhất. Ví dụ: mọi giao dịch có business_date từ 01/04 đến 30/04.
2. **Giờ chốt dữ liệu (data_cutoff / as_of):** thời điểm dừng nhận thêm bản ghi hoặc phiên bản mới cho một lần tính báo cáo. Ví dụ: 08:00 ngày 02/05 theo giờ Việt Nam.
3. **Giờ phát hành/khóa phiên bản (published_at / locked_at):** lúc báo cáo được phê duyệt và phân phối. Mốc này có thể muộn hơn giờ chốt dữ liệu.

Ví dụ, dữ liệu tháng 4 kết thúc ngày 30/04, đội dữ liệu chờ thêm đến 08:00 ngày 02/05 để nhận các giao dịch gửi muộn, sau đó chạy đối soát và phát hành báo cáo lúc 14:00 cùng ngày. **Giờ phát hành 14:00 không đồng nghĩa dữ liệu đã bao gồm các cập nhật lúc 13:00**: phải hiển thị as_of = 08:00.

### Chính sách xử lý dữ liệu đến muộn và chỉnh sửa sau chốt

Hai tình huống cần phân biệt:

- **Late arrival:** giao dịch thực sự xảy ra trong tháng 4 nhưng hệ thống BI chỉ nhận bản ghi vào tháng 5.
- **Late correction:** dữ liệu tháng 4 đã từng được tính, nhưng sau đó bị cập nhật trạng thái, giảm giá, hoàn tiền hoặc đối soát sai lệch.

Trước khi chốt, báo cáo có thể đánh dấu **tạm tính** và cho phép kết quả tháng 4 thay đổi. Sau khi chốt, cần chọn một chính sách rõ ràng: **(a)** giữ nguyên bản phát hành tháng 4 và ghi điều chỉnh trong kỳ tiếp theo; hoặc **(b)** phát hành một bản tháng 4 được điều chỉnh (restatement) với số phiên bản mới. Một số tổ chức áp dụng kết hợp tùy loại nghiệp vụ và quy định tài chính. Không tự động cộng cùng khoản điều chỉnh vào cả tháng 4 đã restate và tháng 5, vì sẽ ghi đúp ở báo cáo cộng dồn.

Để tái tạo báo cáo, chỉ lọc theo ingested_at chưa chắc đã đủ: nếu bản ghi cũ bị ghi đè sau chốt, truy vấn chạy lại có thể khác kết quả gốc. Cần **snapshot bất biến**, lịch sử phiên bản hoặc khả năng truy vấn dữ liệu tại thời điểm (time travel), cùng phiên bản công thức, bộ lọc và cấu hình múi giờ tương ứng.

## 6. Ví dụ số liệu: giao dịch xuyên ranh giới tháng

Giả định một website bán hàng tại Việt Nam, mọi giao dịch đều thuộc Asia/Ho_Chi_Minh, ngày kinh doanh đổi lúc **00:00**, và KPI minh họa là **tổng khoản thanh toán thành công** theo ngày thanh toán, trước các khoản hoàn tiền phát sinh sau đó. Mỗi dòng là một sự kiện thanh toán riêng, đơn vị tiền VND; không có sự kiện trùng lặp.

| Giao dịch | Thời điểm thanh toán UTC | Thời điểm thanh toán tại Việt Nam | Thời điểm dữ liệu đến BI (giờ VN) | Số tiền |
|---|---|---|---|---:|
| P101 | 2026-04-30 16:50Z | 30/04 23:50 | 01/05 00:05 | 400.000 |
| P102 | 2026-04-30 17:10Z | **01/05 00:10** | 01/05 00:12 | 500.000 |
| P103 | 2026-04-30 15:58Z | 30/04 22:58 | **03/05 09:10** | 200.000 |

Các giả định trên cho kết quả:

| Câu hỏi | Kết quả | Giải thích |
|---|---:|---|
| Tổng thanh toán tháng 4 theo giờ VN, tính tại **02/05 08:00** | **400.000 VND** | P101 đã có dữ liệu; P103 chưa đến; P102 thuộc tháng 5. |
| Tổng thanh toán tháng 5 theo giờ VN, tính tại **02/05 08:00** | **500.000 VND** | P102 chuyển sang ngày 01/05 sau đổi UTC sang giờ VN. |
| Tổng thanh toán tháng 4, tính lại tại **04/05 10:00** | **600.000 VND** | Bổ sung P103 = 200.000 VND đến muộn. |
| Chênh lệch giữa bản tháng 4 tính lại và bản chốt 02/05 | **200.000 VND** | Chênh do bản dữ liệu đến muộn, không phải thêm giao dịch xảy ra trong tháng 5. |

Nếu tổ chức **đã khóa số tháng 4** tại 02/05 08:00 và áp dụng chính sách không mở lại kỳ, bản phát hành chính thức vẫn là 400.000 VND; 200.000 VND của P103 phải được xử lý theo quy tắc điều chỉnh được phê duyệt. Nếu tổ chức chọn **restatement**, bản tháng 4 phiên bản mới là 600.000 VND và phải ghi rõ phiên bản, thời điểm chốt và việc ảnh hưởng đến số liệu kỳ tiếp theo.

Phân tích chỉ đúng khi **mẫu số và tử số cùng định nghĩa ngày**. Ví dụ, tỷ lệ đơn đã thanh toán/số đơn tạo theo cohort ngày tạo đơn khác với số đơn thanh toán trong ngày/số đơn tạo trong ngày. Cần đặt tên KPI và sử dụng tập dữ liệu đúng với mục đích thay vì gọi cả hai là “tỷ lệ chuyển đổi ngày”.

## 7. Đưa quy tắc vào SQL và công cụ BI

### 7.1. Mẫu truy vấn PostgreSQL

Giả sử bảng fact_payment_events chứa từng sự kiện thanh toán bất biến, với transaction_id, paid_at_utc và ingested_at_utc có kiểu timestamptz, amount_vnd là số tiền thanh toán, event_type phân biệt thanh toán thành công. Truy vấn dưới đây tính khoản thanh toán **trong tháng 4 theo giờ Việt Nam**, dựa vào bản ghi đã đến trước **02/05/2026 lúc 08:00 giờ Việt Nam**.

~~~sql
WITH bounds AS (
    SELECT
        TIMESTAMP '2026-04-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS start_utc,
        TIMESTAMP '2026-05-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS end_utc,
        TIMESTAMP '2026-05-02 08:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS as_of_utc
)
SELECT
    (p.paid_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS paid_business_date,
    COUNT(DISTINCT p.transaction_id) AS payment_count,
    SUM(p.amount_vnd) AS paid_amount_vnd
FROM fact_payment_events p
CROSS JOIN bounds b
WHERE p.event_type = 'payment_captured'
  AND p.paid_at_utc >= b.start_utc
  AND p.paid_at_utc < b.end_utc
  AND p.ingested_at_utc <= b.as_of_utc
GROUP BY 1
ORDER BY 1;
~~~

Điểm quan trọng:

- **Đổi hai ranh giới ngày địa phương sang UTC**, rồi lọc khoảng nửa mở **[start, end)**. Cách này tránh lỗi dùng 23:59:59.999 hoặc cộng cứng 7 giờ khi áp dụng cho vùng có DST.
- Điều kiện ingested_at_utc <= as_of_utc chọn những sự kiện đã được tiếp nhận trước giờ chốt. Với dữ liệu sự kiện bất biến, bước này hỗ trợ tái lập phiên bản cơ bản; để tái tạo số liệu sau chỉnh sửa hoặc xóa vật lý, vẫn cần snapshot/lịch sử đầy đủ.
- Trong một bảng nguồn có thể có sự kiện gửi lặp, **COUNT DISTINCT không tự bảo đảm SUM không bị nhân đôi**. Phải khử trùng lặp bằng khóa sự kiện hoặc quy tắc idempotency đã xác nhận trước khi cộng tiền.
- Truy vấn này đo **khoản thanh toán thành công**. Doanh thu kế toán, tiền ròng sau hoàn, hay dòng tiền quyết toán cần chính sách ghi nhận và các luồng sự kiện riêng.

Nếu ngày kinh doanh của một cửa hàng đổi lúc 04:00, có thể tạo trường tương ứng từ giờ địa phương:

~~~sql
WITH localized AS (
    SELECT
        transaction_id,
        paid_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh' AS paid_local_at
    FROM fact_payment_events
)
SELECT
    transaction_id,
    CASE
        WHEN paid_local_at::time < TIME '04:00:00'
            THEN paid_local_at::date - 1
        ELSE paid_local_at::date
    END AS business_date
FROM localized;
~~~

Các ví dụ SQL dùng cú pháp **PostgreSQL**. Khi dùng SQL Server, BigQuery, Snowflake hoặc một engine khác, cần dùng hàm chuyển múi giờ của chính engine và kiểm thử kiểu timestamp trước khi triển khai.

### 7.2. Thiết kế bảng ngày, snapshot và màn hình báo cáo

Nên chuẩn bị tại lớp dữ liệu dùng chung:

| Thành phần | Vai trò |
|---|---|
| **Fact giao dịch** | Một hạt dữ liệu được mô tả rõ: một thanh toán, một đơn hoặc một dòng hạch toán; giữ khóa, timestamp UTC và lịch sử phiên bản thích hợp. |
| **DimDate / DimBusinessDate** | Ánh xạ ngày kinh doanh sang tháng, quý, tuần, ngày nghỉ và kỳ tài chính theo một quy tắc duy nhất. |
| **DimStore / DimLegalEntity** | Múi giờ, pháp nhân, lịch hoạt động và phiên bản quy tắc chuyển ngày áp dụng đúng thời điểm. |
| **ReportSnapshot / DataVersion** | Kỳ dữ liệu, as_of_utc, trạng thái tạm tính/chốt, phiên bản chỉ số và bản phát hành. |
| **Data-quality log** | Sự kiện đến muộn, bản ghi thiếu timezone, giao dịch trùng, lỗi đồng hồ và sai lệch đối soát. |

Trong **Excel**, nên đưa vào Power Query dữ liệu đã chuẩn hóa timestamp và business_date tại kho dữ liệu hoặc ETL, rồi PivotTable theo business_date. Trong **Power BI**, dùng DimDate thống nhất và measure có ngữ cảnh bộ lọc rõ; tránh chuyển ngày chỉ bằng cách lấy phần Date của timestamp UTC. Trong **Tableau/Looker**, thiết lập timezone, date dimension và logic kỳ chốt tập trung tại mô hình dữ liệu để dashboard có cùng số liệu. Nếu mỗi workbook tự cộng một offset hoặc tự chọn trường ngày, rất khó bảo đảm đối soát giữa các báo cáo.

Trên dashboard, hiển thị rõ ít nhất **kỳ báo cáo**, **múi giờ/ngày kinh doanh**, **as-of**, **trạng thái dữ liệu** (tạm tính, đã chốt, điều chỉnh) và **phiên bản**. Biểu đồ so sánh theo ngày cần chú thích khi chính sách ngày kinh doanh hoặc lịch hạch toán thay đổi.

## 8. Vận hành lịch chốt và kiểm thử chất lượng

Một quy trình cập nhật báo cáo định kỳ có thể triển khai theo chu trình:

1. **Thống nhất định nghĩa:** người sở hữu KPI xác nhận sự kiện phát sinh, múi giờ áp dụng, giờ chuyển ngày, kỳ tài chính, đơn vị tiền và quy tắc hoàn tiền.
2. **Làm mới dữ liệu:** pipeline nạp dữ liệu, đánh dấu watermark đến đâu, kiểm tra hàng đợi và số giao dịch thiếu/đến muộn.
3. **Đối soát:** so sánh giao dịch và số tiền với nguồn thanh toán hoặc sổ cái theo **cùng quy tắc thời gian**; khoanh vùng chênh lệch thay vì sửa tổng số thủ công.
4. **Chốt as-of:** lưu timestamp UTC của thời điểm chốt, phiên bản dữ liệu và phiên bản định nghĩa chỉ số; tạo snapshot hoặc đảm bảo cơ chế thời gian thực có thể tái tạo.
5. **Phê duyệt và phát hành:** xác định trạng thái “đã chốt”, người xác nhận, thời điểm phát hành và các ngoại lệ còn mở.
6. **Quản lý điều chỉnh:** khi nhận dữ liệu muộn, ghi rõ giao dịch gốc, kỳ gốc, kỳ điều chỉnh hoặc bản restatement và ảnh hưởng đến chỉ số cộng dồn.

### Bộ kiểm thử nên có

| Tình huống | Dấu hiệu cần bắt | Cách xác minh |
|---|---|---|
| Giao dịch cận 00:00 UTC và 00:00 địa phương | Lệch ngày, lệch tháng | So sánh timestamp UTC, local date và business_date ở hai phía ranh giới. |
| Ca qua đêm, mốc đổi ngày 04:00 | Lệch kỳ kinh doanh | Kiểm thử ngay trước và tại 04:00. |
| Vùng có DST | Trùng giờ 01:30 hoặc giờ không tồn tại | Dùng instant UTC + vùng IANA, kiểm thử hai lần chuyển giờ. |
| Mất timezone/offset của nguồn | Không chuyển đổi được chính xác | Đưa vào danh sách dữ liệu thiếu và yêu cầu bổ sung nguồn xác thực. |
| Dữ liệu đến sau as-of | Số kỳ cũ tăng trong dashboard mới | So sánh snapshot gốc với bản tính lại; ghi log late arrival. |
| Sự kiện gửi lại nhiều lần | Nhân đôi số tiền | Kiểm tra event_id/transaction_id và quy tắc khử trùng lặp. |
| Bản ghi bị sửa sau khi chốt | Không tái tạo được số đã phát hành | Truy vấn snapshot hoặc lịch sử phiên bản tại as-of. |
| Dữ liệu giao dịch và sổ cái dùng mốc khác nhau | Chênh đối soát | Tách các báo cáo theo paid_at, posted_at, settled_at và lập bảng cầu nối. |

Những chỉ số vận hành có thể theo dõi: **độ trễ từ paid_at đến ingested_at**, số tiền đến muộn theo kỳ, tỷ lệ bản ghi thiếu thông tin thời gian, số lần phải restate và chênh lệch đối soát cuối kỳ. Các ngưỡng cảnh báo do đội nghiệp vụ và dữ liệu thống nhất dựa trên SLA thực tế.

## 9. Bài tập thực hành và tự đối chiếu

**Dữ kiện:** một cửa hàng tại Việt Nam dùng múi giờ Asia/Ho_Chi_Minh, ngày kinh doanh đổi lúc **04:00**, KPI là số tiền thanh toán thành công, không có hoàn tiền hay sự kiện trùng. Báo cáo ngày kinh doanh **30/04/2026** được chốt lúc **02/05/2026 08:00** theo giờ Việt Nam.

| Sự kiện | Thời điểm thanh toán UTC | Thời điểm BI nhận (giờ Việt Nam) | Số tiền |
|---|---|---|---:|
| A | 2026-04-30 15:30Z | 30/04 23:00 | 300.000 VND |
| B | 2026-04-30 19:30Z | 01/05 03:40 | 250.000 VND |
| C | 2026-04-30 21:30Z | 01/05 05:00 | 400.000 VND |
| D | 2026-04-30 16:00Z | 03/05 10:00 | 150.000 VND |

**Yêu cầu:** (a) đổi từng dấu thời gian UTC sang giờ Việt Nam; (b) xác định business_date của từng sự kiện; (c) tính tổng thanh toán của ngày kinh doanh 30/04 trong bản chốt 02/05 08:00; (d) tính tổng nếu được phép tính lại sau 03/05 10:00 và nêu cách lưu lịch sử báo cáo.

### Đáp án tự đối chiếu

- A: 30/04 22:30 giờ Việt Nam → business_date **30/04**, có dữ liệu trước giờ chốt.
- B: 01/05 02:30 giờ Việt Nam → business_date **30/04** vì trước 04:00, có dữ liệu trước giờ chốt.
- C: 01/05 04:30 giờ Việt Nam → business_date **01/05**, không thuộc ngày kinh doanh 30/04.
- D: 30/04 23:00 giờ Việt Nam → business_date **30/04**, nhưng chỉ được nhận ngày 03/05 nên **không có trong bản chốt 02/05**.
- Tổng ngày kinh doanh 30/04 tại giờ chốt: **300.000 + 250.000 = 550.000 VND**.
- Tổng tính lại sau khi nhận D: **550.000 + 150.000 = 700.000 VND**. Nếu tổ chức phát hành restatement, ghi bản mới 700.000 VND, giữ bản cũ 550.000 VND và dấu as-of tương ứng. Nếu không mở kỳ, giữ bản chính thức 550.000 VND và xử lý D theo quy tắc kỳ điều chỉnh.

## 10. Ghi nhớ

Một báo cáo BI có thể tính đúng phép cộng nhưng vẫn sai nghiệp vụ nếu **dùng nhầm mốc giao dịch**, **gán nhầm ngày theo múi giờ**, hoặc **quên phiên bản dữ liệu tại thời điểm chốt**. Hãy chuẩn hóa instant UTC và vùng IANA, định nghĩa business_date có hiệu lực, phân biệt ngày thanh toán với ngày kế toán, đồng thời công bố cả **reporting period** và **as-of**. Khi quy tắc này được lưu tập trung trong mô hình dữ liệu, Excel, Power BI, Tableau và Looker có thể tạo ra những báo cáo nhất quán, có thể đối soát và tái hiện.
