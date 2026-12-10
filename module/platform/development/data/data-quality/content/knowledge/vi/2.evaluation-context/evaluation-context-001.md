# Xác định người sử dụng dữ liệu và quyết định cần hỗ trợ

## Mục tiêu học tập

Trong đánh giá chất lượng dữ liệu (Data Quality – DQ), câu hỏi đầu tiên không phải là “cột này có đúng định dạng hay không?” mà là **“ai sẽ dùng dữ liệu này để quyết định điều gì, vào thời điểm nào, và hậu quả ra sao nếu dữ liệu sai?”**. Một tập dữ liệu có thể hợp lệ về cú pháp nhưng vẫn không đủ tin cậy để điều hành, phân tích hoặc tự động hóa.

Sau bài học, người học có thể:

- Phân biệt **người tạo dữ liệu**, **người sở hữu dữ liệu**, **người sử dụng dữ liệu** và **người chịu trách nhiệm khi chất lượng không đạt**.
- Mô tả một quyết định cụ thể theo người ra quyết định, thời điểm, lựa chọn hành động, đơn vị phân tích và dữ liệu cần thiết.
- Chuyển nhu cầu ra quyết định thành các **yêu cầu chất lượng tới hạn (Critical to Quality – CTQ)**, thước đo, ngưỡng chấp nhận và cách xử lý khi vi phạm.
- Dùng SQL để khảo sát chất lượng dữ liệu, hiểu những giới hạn của profiling và biết khi nào cần đối soát với nguồn đáng tin cậy.
- Gắn kết quy tắc kiểm tra bằng SQL/Java với việc phân loại bản ghi lỗi, giám sát pipeline và thông báo cho đúng người.

> **Nguyên tắc cốt lõi:** Chất lượng dữ liệu phải được đánh giá theo **mức độ phù hợp với mục đích sử dụng (fitness for purpose)**. “Đạt 99%” không có ý nghĩa nếu chưa nói rõ 99% của chỉ số nào, trong phạm vi nào và liệu 1% còn lại có làm hỏng quyết định quan trọng hay không.

## 1. Từ dữ liệu đến quyết định kinh doanh

Giả sử hệ thống bán hàng ghi nhận trạng thái thanh toán. Tất cả giá trị trong cột trạng thái đều thuộc tập cho phép `PAID`, `PENDING`, `FAILED`. Báo cáo kiểm tra định dạng cho kết quả 100% hợp lệ. Tuy nhiên, có đơn hàng được ghi `PAID` nhưng không có mã giao dịch để xác minh với cổng thanh toán; một số sự kiện cập nhật trễ 20 phút; một mã đơn hàng xuất hiện hai lần trong bảng trạng thái hiện tại.

Ba người sử dụng có thể đánh giá cùng tập dữ liệu theo ba cách khác nhau:

| Người sử dụng | Quyết định cần hỗ trợ | Dữ liệu lỗi gây hại thế nào? | Yêu cầu nổi bật |
|---|---|---|---|
| Nhân viên vận hành đơn hàng | Có cho phép chuyển đơn sang bước giao hàng ngay không? | Giao hàng khi chưa xác thực thanh toán; xử lý trùng đơn | **Chính xác, duy nhất, kịp thời** ở từng đơn hàng |
| Chuyên viên BI | Tỷ lệ đơn thanh toán thành công hôm qua tăng hay giảm? | Lệch mẫu số, trùng sự kiện, báo cáo chưa đủ dữ liệu | **Đầy đủ, nhất quán** theo cửa sổ báo cáo; độ trễ có giới hạn |
| Kế toán đối soát | Tổng tiền ghi nhận có khớp với giao dịch thực không? | Sai doanh thu, bỏ sót hoặc ghi nhận hai lần | **Chính xác, nhất quán, duy nhất** theo mã giao dịch |

Do đó, không nên kết luận “dữ liệu đơn hàng đạt chất lượng” chỉ dựa trên một chỉ số chung. Phải gắn tiêu chí vào **quyết định cần được bảo vệ**.

Có thể hình dung chuỗi phụ thuộc:

~~~mermaid
flowchart LR
    A["Hệ thống nguồn<br/>Đơn hàng, thanh toán"] --> B["Pipeline và kho dữ liệu"]
    B --> C["Sản phẩm dữ liệu<br/>Bảng, API, dashboard"]
    C --> D["Người/hệ thống sử dụng"]
    D --> E["Quyết định"]
    E --> F["Hành động và kết quả"]
    Q["Quy tắc DQ + giám sát"] -. "Kiểm tra, cảnh báo" .-> B
    Q -. "Chỉ ra dữ liệu không đủ tin cậy" .-> C
~~~

**Điểm cần truy vết ngược:** từ hành động có rủi ro về dữ liệu, xác định quyết định, trường dữ liệu, phép biến đổi và hệ thống nguồn đã ảnh hưởng đến quyết định đó.

## 2. Xác định đúng người sử dụng và trách nhiệm

### 2.1. “Người dùng” gồm cả con người và hệ thống tự động

Không chỉ người mở dashboard mới là data consumer. Một dịch vụ Java đọc bảng để tự động duyệt đơn, một hệ thống machine learning lấy đặc trưng để chấm điểm hoặc một API phục vụ đối tác đều là người tiêu thụ dữ liệu theo nghĩa nghiệp vụ.

| Vai trò | Trách nhiệm / câu hỏi tiêu biểu |
|---|---|
| **Data consumer** (người/hệ thống sử dụng) | Dùng sản phẩm dữ liệu để quyết định hoặc thực hiện hành động nào? |
| **Business decision owner** (chủ quyết định) | Ai chịu trách nhiệm kết quả nghiệp vụ, xác nhận mức rủi ro có thể chấp nhận? |
| **Data owner** (chủ sở hữu dữ liệu) | Ai phê duyệt định nghĩa dữ liệu, chính sách truy cập và ưu tiên khắc phục? |
| **Data producer** (bên tạo dữ liệu) | Hệ thống hay đội nào phát sinh và cập nhật giá trị gốc? |
| **Data engineer / pipeline operator** | Ai duy trì dòng xử lý, quan sát độ trễ và sửa lỗi kỹ thuật? |
| **Data steward / DQ owner** | Ai quản lý định nghĩa chỉ số, quy tắc, ngoại lệ và bằng chứng đánh giá? |

Một cá nhân có thể giữ nhiều vai trò, nhưng trong tài liệu yêu cầu chất lượng cần ghi rõ **đầu mối chịu trách nhiệm**, thay vì chỉ ghi chung “đội dữ liệu”.

### 2.2. Tìm người sử dụng bằng bằng chứng thực tế

Bắt đầu từ danh mục bảng, API, báo cáo và các công việc đã chạy:

1. Xem các hệ thống đọc dữ liệu, dashboard đang dùng, lịch job, luồng API và phụ thuộc downstream.
2. Đối chiếu lịch sử các sự cố: ai bị ảnh hưởng, quyết định nào phải hoãn hoặc bị đảo ngược?
3. Phỏng vấn các nhóm vận hành, phân tích, kế toán, kiểm soát và chủ sản phẩm; xác nhận cả cách sử dụng ngoài quy trình chính thức.
4. Ghi lại người phụ trách và mức độ quan trọng của từng use case. Với consumer chưa xác định, đánh dấu **“cần xác minh”**; không mặc nhiên xem dữ liệu là không có người dùng.

Nên hỏi về **hành động cụ thể**, thay vì chỉ hỏi “anh/chị cần dữ liệu nào?”. Bộ câu hỏi gợi mở:

- Vào tình huống nào anh/chị phải quyết định? Có hạn chót bao lâu?
- Có những phương án nào: chấp thuận, từ chối, giữ lại để kiểm tra, hay báo cáo với ghi chú?
- Quyết định áp dụng cho **từng bản ghi**, từng khách hàng, từng ngày hay một nhóm tổng hợp?
- Trường nào bắt buộc? Giá trị nào cần đối soát với hệ thống gốc?
- Nếu một bản ghi sai, tác động là bao nhiêu và có thể hoàn tác không?
- Dữ liệu có thể chậm tối đa bao lâu? Có phân khúc nào phải ưu tiên hơn không?
- Khi không thể tin dữ liệu, ai có quyền dừng quy trình và dùng phương án dự phòng?
- Ai xác nhận yêu cầu, ngưỡng cảnh báo và thời hạn khắc phục?

Ví dụ, câu “Tôi cần dữ liệu thanh toán theo thời gian thực” chưa đủ rõ. Sau phỏng vấn, có thể chuyển thành: “Dịch vụ giao hàng phải biết **trạng thái đã được xác minh** của mỗi đơn trước khi phát lệnh giao; nếu sự kiện thanh toán chậm hơn 5 phút hoặc thiếu tham chiếu giao dịch thì giữ đơn để xác minh”.

## 3. Mô tả quyết định trước khi đặt chỉ số DQ

Mỗi nhu cầu quan trọng nên có một **bản ghi quyết định (decision record)** tối thiểu gồm các thuộc tính sau:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Quyết định và chủ quyết định | Ai chọn hành động gì? | Nhân viên vận hành quyết định cho phép giao đơn |
| Thời điểm và tần suất | Khi nào cần dữ liệu? | Trong vòng 5 phút từ lúc thanh toán đổi trạng thái |
| Các phương án hành động | Chấp thuận, chờ, từ chối, kiểm tra tay? | Cho giao / giữ đơn để xác minh |
| Đơn vị dữ liệu (grain) | Mỗi dòng đại diện điều gì? | 1 dòng cho **1 đơn hàng** trong bảng trạng thái hiện tại |
| Dữ liệu thiết yếu | Trường, phép tính, nguồn nào? | Mã đơn, trạng thái, mã giao dịch, số tiền, thời điểm cập nhật |
| Chi phí của lỗi | Sai theo hướng nào nguy hiểm hơn? | Giao hàng khi thanh toán chưa hợp lệ |
| Ngưỡng và cách xử lý | Lỗi đến mức nào phải chặn/cảnh báo? | Không phát lệnh giao nếu đơn chưa xác minh được |

**Grain là điều kiện tiên quyết để định nghĩa duy nhất.** Với bảng trạng thái hiện tại, một mã đơn có thể chỉ được phép có một dòng. Trong bảng lịch sử sự kiện, cùng mã đơn xuất hiện nhiều lần là bình thường; khóa duy nhất có thể là `(order_id, event_id)`. Áp quy tắc “một mã đơn chỉ xuất hiện một lần” lên bảng lịch sử sẽ tạo cảnh báo giả.

Để tránh đánh giá quá rộng, gắn từng quyết định với **data product cụ thể** (bảng, view, chủ đề Kafka, API hoặc phiên bản dashboard) và vẽ đường đi từ nguồn đến nơi tiêu thụ. Khi đó có thể hỏi: “Nếu quy tắc này lỗi, quyết định nào bị ảnh hưởng trực tiếp?”.

## 4. Chuyển quyết định thành tiêu chí chất lượng đo được

Sáu chiều chất lượng thường dùng trong module DATA_QUALITY là **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Mỗi chiều cần có định nghĩa vận hành, đơn vị đo và bằng chứng kiểm chứng.

| Chiều chất lượng | Ý nghĩa theo quyết định | Ví dụ quy tắc / phép đo |
|---|---|---|
| **Đầy đủ (Completeness)** | Có đủ bản ghi và trường bắt buộc để hành động không? | Tỷ lệ đơn có `customer_id`; đối chiếu tổng số sự kiện kỳ vọng và thực nhận |
| **Hợp lệ (Validity)** | Giá trị có tuân thủ kiểu, miền giá trị và quy tắc nghiệp vụ không? | Trạng thái thuộc danh sách cho phép; số tiền không âm |
| **Chính xác (Accuracy)** | Dữ liệu có phản ánh đúng sự thật cần dùng không? | Trạng thái `PAID` khớp kết quả xác nhận từ cổng thanh toán đáng tin cậy |
| **Nhất quán (Consistency)** | Các trường, bảng, hệ thống có cùng cách hiểu và không mâu thuẫn không? | Tổng tiền đơn khớp tổng tiền dòng hàng theo quy tắc làm tròn đã thống nhất |
| **Duy nhất (Uniqueness)** | Có bản ghi nghiệp vụ bị lặp ngoài dự kiến không? | Không quá một dòng cho mỗi `order_id` trong bảng snapshot |
| **Kịp thời (Timeliness)** | Dữ liệu đến và sẵn sàng trước hạn ra quyết định không? | Sự kiện được tiếp nhận trong 5 phút; dashboard hoàn tất trước 08:00 |

### 4.1. Mỗi phép đo phải nêu rõ mẫu số

Ví dụ:

- **Completeness theo trường:** số bản ghi có giá trị bắt buộc / số bản ghi thuộc phạm vi áp dụng.
- **Validity:** số bản ghi thỏa tất cả quy tắc tương ứng / số bản ghi phải kiểm tra.
- **Accuracy:** số mục đối soát đúng với nguồn kiểm chứng / tổng số mục đã đối soát, kèm tỷ lệ bao phủ mẫu.
- **Uniqueness:** số khóa nghiệp vụ xuất hiện đúng một lần / tổng số khóa nghiệp vụ quan sát được; có thể đo thêm số **dòng dư do trùng lặp**. Hai cách đo trả lời hai câu hỏi khác nhau.
- **Timeliness:** số sự kiện có độ trễ từ 0 đến hạn cho phép / tổng số sự kiện cần xét trong cửa sổ quan sát.

Một quy tắc **đầy đủ có điều kiện** là: “Nếu `payment_status = PAID`, phải có `payment_reference`”. Mẫu số chính xác là **số bản ghi PAID**, không phải mọi đơn hàng. Bản ghi PENDING không cần tham chiếu thanh toán không phải lỗi.

**Accuracy không thể được suy ra chỉ từ dữ liệu tự kiểm tra chính nó.** Một mã giao dịch không rỗng và đúng pattern chứng minh tính hợp lệ, chưa chứng minh giao dịch đó tồn tại hoặc thuộc đúng đơn. Cần nguồn đối soát có độ tin cậy cao, chứng từ hoặc kiểm tra mẫu độc lập. Nếu chưa có nguồn kiểm chứng, ghi rõ **“chưa đo được độ chính xác trực tiếp”**, không tự đổi tên tỷ lệ hợp lệ thành tỷ lệ chính xác.

### 4.2. Đừng nhầm tính kịp thời và độ mới

- **Độ trễ bản ghi:** `ingested_at - event_at`. Ví dụ, 95% sự kiện đến trong vòng 5 phút.
- **Độ mới sản phẩm dữ liệu (freshness):** khoảng thời gian từ bản cập nhật thành công gần nhất đến thời điểm sử dụng. Có thể có bản ghi đến nhanh nhưng pipeline dừng 2 giờ khiến dashboard cũ.
- **Tính đúng thời điểm nghiệp vụ:** bản ghi có sẵn **trước lúc ra quyết định** hay không; báo cáo trễ 10 phút có thể chấp nhận cho phân tích tuần nhưng không cho hệ thống tự duyệt theo phút.

Thời gian phải thống nhất múi giờ và nguồn đồng hồ. Dấu thời gian phát sinh sau dấu thời gian tiếp nhận thường là tín hiệu lỗi đồng hồ hoặc ánh xạ, không nên tính thành “đến nhanh hơn 0 phút”.

### 4.3. Ngưỡng là quyết định nghiệp vụ, không phải hằng số chung

Chọn ngưỡng dựa trên mức hại khi quyết định sai, tần suất, khả năng sửa sai, thời gian có sẵn và dữ liệu lịch sử. Ví dụ: một bản ghi thanh toán thiếu đối soát có thể buộc **giữ riêng đơn đó**, trong khi một tỷ lệ lỗi nhỏ trên báo cáo xu hướng tuần có thể chỉ cần chú thích. Không có quy tắc rằng mọi dữ liệu đều phải đạt cùng một mức 99%.

Mỗi chỉ số cần ghi ít nhất: **tên, điều kiện áp dụng, tử số/mẫu số, phân khúc, cửa sổ thời gian, ngưỡng, mức độ nghiêm trọng, chủ sở hữu và hành động khi vượt ngưỡng**. Khi tính trung bình toàn hệ thống, vẫn phải kiểm tra từng vùng, nguồn, nhóm khách hàng hoặc luồng ưu tiên vì tỷ lệ chung có thể che lỗi tập trung.

## 5. Ví dụ: hợp đồng chất lượng cho dữ liệu đơn hàng

Giả định một hệ thống có bảng **order_snapshot** (mỗi đơn một dòng), nguồn cập nhật thanh toán và dashboard BI. Các ngưỡng dưới đây **chỉ minh họa** cách chuyển rủi ro nghiệp vụ thành kiểm soát; ngưỡng thực tế cần được chủ quyết định chấp thuận.

| ID | Quyết định được bảo vệ | Yêu cầu CTQ và cách đo | Ngưỡng minh họa | Khi không đạt |
|---|---|---|---|---|
| DQ-01 | Cho phép giao từng đơn | Với đơn PAID, có tham chiếu thanh toán và được nguồn thanh toán xác thực | **100% với từng đơn sắp giao** | Giữ đơn có lỗi, gửi kiểm tra; không tự suy ra đã thanh toán |
| DQ-02 | Cho phép giao từng đơn | Không có mã đơn trùng trong snapshot sau khi hợp nhất | **0 khóa trùng** trong tập xử lý | Cách ly các dòng xung đột, không phát lệnh giao hai lần |
| DQ-03 | Cho phép giao từng đơn | Thời gian tiếp nhận sự kiện trạng thái hợp lệ | **≤ 5 phút** cho đơn sắp xử lý | Kiểm tra lại nguồn trước khi quyết định; cảnh báo độ trễ |
| DQ-04 | Báo cáo tỷ lệ thanh toán ngày | Tỷ lệ bản ghi có các trường bắt buộc theo cấu trúc báo cáo | **≥ 99,5%** trong ngày, theo kênh bán | Gắn trạng thái “chưa đủ tin cậy”, sửa/bù và tính lại |
| DQ-05 | Đối soát kế toán | Tổng tiền và giao dịch khớp nguồn thanh toán theo khóa giao dịch | **100% số chênh lệch phải được điều tra** | Mở danh sách sai lệch; chưa xác nhận số liệu cuối kỳ |

Không được xem DQ-01 là kiểm tra tự động “nếu có `payment_reference` thì đã thanh toán thật”: bước **xác thực với nguồn thanh toán** là một ràng buộc riêng. Với nguồn đối soát tạm thời không khả dụng, quyết định nghiệp vụ phải có phương án dự phòng đã duyệt, ví dụ chuyển đơn sang trạng thái chờ thay vì tự động cho giao.

### 5.1. Mẫu hồ sơ yêu cầu có thể lưu cùng tài liệu thiết kế

~~~yaml
decision_id: SHIP_ORDER
consumer: "Dịch vụ và nhân viên điều phối giao hàng"
decision_owner: "Trưởng bộ phận vận hành"
decision: "Cho giao hay giữ đơn để kiểm tra"
data_product: "order_snapshot"
grain: "Một dòng cho một order_id tại trạng thái hiện tại"
required_by: "Trước khi phát lệnh giao"
checks:
  - id: PAID_REFERENCE
    dimension: "completeness"
    applies_to: "payment_status = PAID"
    measure: "PAID có payment_reference / tổng PAID"
    threshold: "100% đối với đơn được cho giao"
    on_failure: "Quarantine đơn lỗi; yêu cầu xác minh nguồn thanh toán"
  - id: SNAPSHOT_UNIQUE
    dimension: "uniqueness"
    applies_to: "Tất cả order_id trong snapshot"
    measure: "Số order_id có count(*) > 1"
    threshold: "0"
    on_failure: "Chặn quyết định trên các order_id xung đột"
owner_of_remediation: "Nhóm vận hành dữ liệu đơn hàng"
escalation: "Cảnh báo trực ca khi lỗi ảnh hưởng luồng giao hàng"
~~~

Trong triển khai thật, cần bổ sung phiên bản quy tắc, hệ thống nguồn chính thức, lịch kiểm tra, thời hạn xử lý và bằng chứng duyệt ngưỡng. Hồ sơ trên là **ví dụ nội dung**, không phải cấu hình tự động áp dụng cho mọi pipeline.

## 6. Thực hành profiling: tìm dấu hiệu lỗi bằng SQL

SQL dưới đây sử dụng cú pháp **PostgreSQL** và dữ liệu giả lập. Bảng thể hiện snapshot, vì vậy một `order_id` trùng là bất thường. Mẫu cố ý có thiếu tham chiếu thanh toán, khách hàng rỗng, số tiền âm và một sự kiện chậm.

~~~sql
CREATE TEMP TABLE order_snapshot (
    order_id           text,
    customer_id        text,
    payment_status     text,
    payment_reference  text,
    total_amount       numeric(12, 2),
    status_updated_at  timestamptz,
    ingested_at        timestamptz
);

INSERT INTO order_snapshot VALUES
('O-01', 'C-01', 'PAID',    'P-01', 120000, '2026-01-15 08:00+07', '2026-01-15 08:01+07'),
('O-02', 'C-02', 'PAID',    NULL,   250000, '2026-01-15 08:01+07', '2026-01-15 08:03+07'),
('O-02', 'C-02', 'PAID',    NULL,   250000, '2026-01-15 08:01+07', '2026-01-15 08:04+07'),
('O-03', NULL,   'PENDING', NULL,   90000, '2026-01-15 08:00+07', '2026-01-15 08:20+07'),
('O-04', 'C-04', 'PAID',    'P-04', -50000, '2026-01-15 08:10+07', '2026-01-15 08:11+07');
~~~

**Bước A – Tính chỉ số theo phạm vi và mẫu số đúng:**

~~~sql
WITH profile AS (
    SELECT
        count(*) AS total_rows,
        count(*) FILTER (
            WHERE customer_id IS NOT NULL AND btrim(customer_id) <> ''
        ) AS rows_with_customer,
        count(*) FILTER (WHERE payment_status = 'PAID') AS paid_rows,
        count(*) FILTER (
            WHERE payment_status = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        ) AS paid_with_reference,
        count(*) FILTER (
            WHERE payment_status IS NULL
               OR payment_status NOT IN ('PAID', 'PENDING', 'FAILED')
        ) AS invalid_payment_status,
        count(*) FILTER (
            WHERE total_amount IS NULL OR total_amount < 0
        ) AS invalid_amount,
        count(*) FILTER (
            WHERE status_updated_at IS NOT NULL
              AND ingested_at IS NOT NULL
              AND ingested_at >= status_updated_at
              AND ingested_at - status_updated_at <= interval '5 minutes'
        ) AS events_within_five_minutes
    FROM order_snapshot
)
SELECT
    total_rows,
    round(100.0 * rows_with_customer / nullif(total_rows, 0), 2)
        AS pct_customer_complete,
    round(100.0 * paid_with_reference / nullif(paid_rows, 0), 2)
        AS pct_paid_with_reference,
    invalid_payment_status,
    invalid_amount,
    round(100.0 * events_within_five_minutes / nullif(total_rows, 0), 2)
        AS pct_events_within_five_minutes
FROM profile;
~~~

Kết quả mong đợi từ **5 dòng mẫu**: đầy đủ `customer_id` = **80%**; tỷ lệ PAID có tham chiếu = **50%** (2/4); trạng thái không hợp lệ = **0**; số tiền không hợp lệ = **1**; sự kiện đến trong 5 phút = **80%** (4/5). Với mẫu số bằng 0, phép chia trả về `NULL` thay vì 100%; cần ghi trạng thái **không có dữ liệu để đánh giá**, không kết luận quy tắc đã đạt.

**Bước B – Phát hiện khóa nghiệp vụ lặp:**

~~~sql
SELECT order_id, count(*) AS row_count
FROM order_snapshot
WHERE order_id IS NOT NULL
GROUP BY order_id
HAVING count(*) > 1
ORDER BY row_count DESC, order_id;
~~~

Kết quả có `O-02` với hai dòng. Trong snapshot đó là lỗi duy nhất; nếu dữ liệu đến từ **event log**, phải thay khóa kiểm tra theo `event_id` hoặc tổ hợp định danh sự kiện. SQL chỉ chỉ ra ứng viên bất thường; không tự ý xóa một bản ghi trước khi hiểu nguyên nhân và quy tắc chọn bản đúng.

**Bước C – Đưa kết quả về đúng quyết định:** đơn O-02 cần bị giữ lại vì thiếu tham chiếu và trùng; đơn O-03 có khách hàng rỗng và sự kiện đến chậm; đơn O-04 có số tiền âm, cần xác định đây là lỗi hay một nghiệp vụ hoàn trả được thiết kế riêng. Không phải mọi số tiền âm đều sai ở mọi bảng: quy tắc phải dựa trên định nghĩa sản phẩm dữ liệu.

Khi chạy profiling trên dữ liệu thật, cần lọc đúng khoảng thời gian, nhóm đơn, phiên bản snapshot và nguồn dữ liệu. Đếm tổng trước/sau các bước pipeline để phát hiện bản ghi mất hẳn: truy vấn chỉ trên các dòng đã tới đích **không thể tự phát hiện** sự kiện chưa từng được tiếp nhận.

## 7. Kiểm tra trong Java và đưa bản ghi lỗi vào luồng xử lý

SQL thường phù hợp để đo chất lượng một tập dữ liệu. Java hữu ích khi kiểm tra ngay lúc đọc sự kiện hoặc trước khi quyết định. Ví dụ Java 17 sau phân loại lỗi của **một bản ghi**:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class OrderQualityCheck {
    public record OrderRow(
            String orderId,
            String paymentStatus,
            String paymentReference,
            BigDecimal totalAmount,
            Instant statusUpdatedAt,
            Instant ingestedAt) {}

    public static List<String> validate(OrderRow row) {
        List<String> issues = new ArrayList<>();

        if (row.orderId() == null || row.orderId().isBlank()) {
            issues.add("MISSING_ORDER_ID");
        }
        if (row.paymentStatus() == null ||
                !List.of("PAID", "PENDING", "FAILED").contains(row.paymentStatus())) {
            issues.add("INVALID_PAYMENT_STATUS");
        }
        if ("PAID".equals(row.paymentStatus()) &&
                (row.paymentReference() == null || row.paymentReference().isBlank())) {
            issues.add("PAID_WITHOUT_REFERENCE");
        }
        if (row.totalAmount() == null ||
                row.totalAmount().compareTo(BigDecimal.ZERO) < 0) {
            issues.add("INVALID_AMOUNT_FOR_ORDER_SNAPSHOT");
        }
        if (row.statusUpdatedAt() == null || row.ingestedAt() == null ||
                row.ingestedAt().isBefore(row.statusUpdatedAt()) ||
                Duration.between(row.statusUpdatedAt(), row.ingestedAt())
                        .compareTo(Duration.ofMinutes(5)) > 0) {
            issues.add("INVALID_OR_LATE_EVENT_TIME");
        }

        return issues;
    }
}
~~~

Đoạn mã chỉ phát hiện các lỗi **có thể kiểm tra trên một bản ghi**. Kiểm tra duy nhất đòi hỏi trạng thái tập dữ liệu hoặc ràng buộc khóa/idempotency; kiểm tra chính xác trạng thái PAID đòi hỏi đối soát với cổng thanh toán hoặc nguồn đáng tin cậy. Không cho phép dùng `validate(row).isEmpty()` làm chứng cứ duy nhất rằng đơn đã đủ điều kiện giao.

Gợi ý triển khai trong pipeline:

1. **Nhận bản ghi** và gắn metadata: nguồn, thời gian nhận, phiên bản schema, định danh sự kiện.
2. **Kiểm tra quy tắc** theo use case; trả về các **mã lỗi ổn định** (ví dụ `PAID_WITHOUT_REFERENCE`), không chỉ một thông báo tự do.
3. **Phân loại mức độ ảnh hưởng:** lỗi quyết định cần xác thực đơn phải giữ; lỗi nhỏ trên dashboard có thể ghi nhận cảnh báo nếu chủ quyết định cho phép.
4. **Quarantine** bản ghi không an toàn, lưu lý do và thông tin đủ để xử lý lại theo quyền truy cập; tránh ghi thông tin khách hàng nhạy cảm vào log.
5. **Giám sát và xử lý:** gửi thông báo đến người phụ trách, tái chạy có kiểm soát sau khi dữ liệu gốc được sửa và bảo đảm xử lý lặp không phát sinh hành động trùng.
6. **Ghi nhận bằng chứng:** lượng bản ghi bị giữ, thời gian phát hiện, thời gian khắc phục, số quyết định bị ảnh hưởng.

Không nên tự động “sửa” số tiền, điền mã giao dịch giả hoặc xóa trùng chỉ để tỷ lệ DQ đẹp hơn. Việc sửa cần có nguồn tham chiếu, quy tắc chọn bản ghi, log và khả năng truy vết.

## 8. Giám sát theo mức ảnh hưởng của quyết định

Một dashboard DQ hữu ích không dừng ở tỷ lệ chung. Tối thiểu nên hiển thị: **chỉ số và mẫu số**, cửa sổ thời gian, phân khúc, xu hướng/baseline, ngưỡng, số quyết định bị ảnh hưởng, người sở hữu và trạng thái xử lý.

| Tình huống | Cách theo dõi phù hợp | Phản ứng theo quyết định |
|---|---|---|
| Một đơn PAID không có xác nhận giao dịch | Kiểm tra theo từng đơn trước lệnh giao | Giữ đơn đó, mở yêu cầu xác minh |
| Độ trễ tăng trên một kênh bán | Tỷ lệ vượt SLA, p95 độ trễ theo kênh trong cửa sổ 15 phút | Cảnh báo vận hành; chuyển luồng đang ảnh hưởng sang xác minh |
| Dashboard sáng nay chưa nhận đủ sự kiện | Đếm nguồn–đích, thời điểm cập nhật thành công gần nhất, độ bao phủ từng ngày | Dán nhãn số liệu tạm thời; trì hoãn công bố số liệu cuối |
| Đối soát tiền xuất hiện chênh lệch | Số bản ghi lệch và tổng giá trị chênh lệch | Tạo danh sách kiểm tra và khóa bước chốt số liệu liên quan |

Để phát hiện bất thường, có thể so sánh tỷ lệ lỗi hoặc độ trễ với đường cơ sở theo **giờ trong ngày, ngày trong tuần, nguồn và phân khúc**. Tuy nhiên, ngưỡng thống kê không thay thế quy tắc nghiệp vụ: một giao dịch sai có tác động lớn vẫn có thể cần xử lý ngay dù tỷ lệ lỗi toàn cục thấp.

Tránh cảnh báo quá mức bằng cách đặt cửa sổ đo phù hợp, yêu cầu cỡ mẫu đủ lớn cho cảnh báo tỷ lệ và gom lỗi cùng nguyên nhân. Ngược lại, không đặt ngưỡng cỡ mẫu khiến sự cố nghiêm trọng ở một đơn hàng bị bỏ qua. Trong thiết kế cảnh báo, cần phân biệt **cảnh báo theo từng bản ghi quan trọng** với **cảnh báo xu hướng tổng hợp**.

### Quy trình phản ứng tối thiểu

- **Phát hiện:** quy tắc nào lỗi, ở đâu, từ khi nào, có bao nhiêu bản ghi/đơn vị quyết định liên quan?
- **Khoanh vùng:** tạm dừng hoặc cô lập **phần bị ảnh hưởng** theo chính sách đã duyệt; giữ bằng chứng gốc.
- **Thông báo:** liên hệ chủ quyết định để xác nhận tác động và người quản lý dữ liệu để xử lý nguồn.
- **Khắc phục:** đối soát, sửa nguồn, backfill/replay an toàn và kiểm tra lại chỉ số cùng quyết định nghiệp vụ.
- **Đóng sự cố:** xác nhận đầu ra đã được sửa, dashboard/bản ghi đã được tính lại nếu cần, lưu nguyên nhân và hành động phòng ngừa.

## 9. Bài tập tình huống và tự kiểm tra

**Tình huống:** Dùng 5 dòng trong bảng `order_snapshot` ở mục 6. Đội giao hàng muốn phát lệnh cho tất cả đơn PAID lúc 08:25; đội BI muốn xuất báo cáo tỷ lệ thanh toán lúc 09:00.

**Yêu cầu:**

1. Chỉ ra hai consumer và quyết định của mỗi bên; xác định grain phù hợp cho báo cáo và việc phát lệnh.
2. Tính tỷ lệ đầy đủ `customer_id`, tỷ lệ PAID có mã tham chiếu, tỷ lệ đến trong 5 phút và số khóa đơn bị trùng.
3. Đề xuất phản ứng đối với O-02, O-03 và O-04. Giải thích tại sao không được suy ra **accuracy** bằng phép đo trạng thái hợp lệ.
4. Cho biết cần hỏi business owner câu gì trước khi chốt ngưỡng lỗi chấp nhận được cho báo cáo lúc 09:00.

**Gợi ý đối chiếu:**

- Consumer thứ nhất ra quyết định **theo từng đơn** trước khi giao; consumer thứ hai ra quyết định **công bố chỉ số tổng hợp**. Cả hai cần làm rõ tập đơn, kỳ báo cáo và trạng thái cuối kỳ.
- Kết quả profiling: **80%** đầy đủ khách hàng, **50%** PAID có mã tham chiếu, **80%** sự kiện trong SLA 5 phút; **1 khóa** bị trùng (O-02, gồm 2 dòng).
- O-02 cần chặn giao và xác minh; O-03 chậm và thiếu khách hàng, cần xác định có thuộc luồng giao hay chỉ ảnh hưởng báo cáo; O-04 số tiền âm cần kiểm tra định nghĩa nghiệp vụ và nguồn trước khi chấp nhận.
- Trạng thái thuộc tập cho phép chỉ chứng minh tính **hợp lệ**, chưa chứng minh ngân hàng/cổng thanh toán đã thu tiền. Đối với báo cáo, cần hỏi về **mức chậm có thể chấp nhận, sai lệch doanh thu/tỷ lệ được phép, cách ghi chú số liệu tạm và điều kiện tính lại**.

## 10. Checklist trước khi tuyên bố dữ liệu “đủ chất lượng”

- [ ] Đã nêu rõ **consumer**, chủ quyết định và hành động sẽ được thực hiện.
- [ ] Đã nêu **data product, grain, nguồn gốc, trường thiết yếu** và thời điểm cần dữ liệu.
- [ ] Đã chọn chiều chất lượng theo **rủi ro quyết định**, không chỉ theo danh sách kiểm tra định dạng.
- [ ] Từng quy tắc có **tử số/mẫu số, điều kiện áp dụng, ngưỡng, phân khúc, cửa sổ đo** và cách xác minh.
- [ ] Có cơ chế **đối soát độc lập** nếu cần khẳng định độ chính xác.
- [ ] Có người sở hữu, cách xử lý dữ liệu lỗi, phương án khi dữ liệu không đáng tin và kênh cảnh báo.
- [ ] Đã xác nhận ngưỡng cùng business owner và kiểm tra bằng dữ liệu thực tế/sự cố mẫu.

**Kết luận:** Một chương trình DATA_QUALITY hiệu quả bắt đầu từ **người sử dụng và quyết định cần hỗ trợ**, sau đó mới chọn thước đo, viết kiểm tra SQL/Java và thiết kế giám sát. Khi biết quyết định nào có thể sai vì dữ liệu, ta mới định nghĩa được “đạt chất lượng” theo cách có thể đo, kiểm chứng và chịu trách nhiệm.
