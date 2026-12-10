# Đánh giá ảnh hưởng của dữ liệu thiếu tới phép tổng hợp

## Mục tiêu và bối cảnh

Trong chương **Tính đầy đủ** của module **DATA_QUALITY**, phát hiện cột NULL hoặc một bản ghi bị mất mới chỉ là bước đầu. Người sử dụng dữ liệu còn cần biết **sự thiếu hụt đã làm thay đổi kết quả tổng hợp và quyết định nghiệp vụ như thế nào**.

Một dashboard có thể chạy thành công và hiển thị doanh thu 320 nghìn VND, nhưng dữ liệu nguồn thực tế chứa tới 1.200 nghìn VND doanh thu của cùng kỳ trong ví dụ của bài. Vấn đề không chỉ nằm ở tỷ lệ trường NULL: có thể thiếu cả đơn hàng và một kênh bán, khiến SUM, AVG, COUNT, tỷ lệ chuyển đổi và xu hướng đều bị sai lệch. Ngược lại, có trường thiếu nhưng không ảnh hưởng đến chỉ số đang xét nếu trường đó không thuộc điều kiện áp dụng.

Bài học gắn với phạm vi DATA_QUALITY: đánh giá chất lượng theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, có thực hành **data profiling, chỉ số và quy tắc, SQL/Java, xử lý bản ghi lỗi và giám sát pipeline**. Ở đây, trọng tâm là biến một phát hiện thiếu dữ liệu thành **đánh giá tác động có thể kiểm chứng** đối với phép tổng hợp.

Sau bài học, người học có thể:

1. Phân biệt ảnh hưởng của **thiếu giá trị**, **thiếu bản ghi** và **thiếu phạm vi** đối với các phép tính.
2. Dự đoán hành vi của COUNT, SUM, AVG, MIN, MAX, COUNT DISTINCT, GROUP BY và các tỷ lệ khi có NULL hoặc bản ghi biến mất.
3. Xác định **grain**, tập kỳ vọng, mẫu số và cửa sổ chốt trước khi tính mức ảnh hưởng.
4. Đối soát nguồn–đích bằng **PostgreSQL**, lượng hóa chênh lệch và phân tích theo kênh.
5. Dùng **phân tích độ nhạy / khoảng giá trị có điều kiện** khi chưa có đủ giá trị bị thiếu.
6. Áp dụng **Java 17** để thống kê mức độ thiếu và đánh dấu bản tổng hợp chưa đáng tin.
7. Thiết kế cơ chế cảnh báo, quarantine, backfill và công bố kết quả **tạm tính / chính thức**.

> **Câu hỏi trung tâm:** “Thiếu bao nhiêu dữ liệu?” phải được nối tiếp bằng “**Thiếu phần nào, lệch phép tính nào, mức sai lệch có thể lớn tới đâu và quyết định nào bị ảnh hưởng?**”

## 1. Vì sao chất lượng dữ liệu không thể chỉ đo trên các dòng đã nhận?

Giả sử một hệ thống lấy dữ liệu đơn hàng từ WEB, APP và STORE. Đích chỉ nhận WEB và một phần APP; STORE không gửi được dữ liệu. Toàn bộ số tiền của các dòng **đã tới đích** đều có thể đúng định dạng, nhưng doanh thu tổng hợp sẽ thấp đi vì không có số tiền của STORE.

Để thấy rủi ro, cần tách các tầng:

| Tầng cần kiểm soát | Câu hỏi | Hiện tượng có thể bị che khuất |
|---|---|---|
| **Phạm vi kỳ vọng** | Những kênh, ngày, vùng, loại giao dịch nào phải có? | Kênh STORE không xuất hiện nên GROUP BY không có dòng STORE |
| **Bản ghi kỳ vọng** | Có bao nhiêu đơn/sự kiện phải được nạp? | Đơn A02 có ở nguồn nhưng không đến warehouse |
| **Giá trị bắt buộc** | Trong các bản ghi đã tới, trường dùng tính toán có đầy đủ không? | Đơn W02 tới đích nhưng amount là NULL |
| **Tập áp dụng** | Bản ghi nào được đưa vào phép tổng hợp? | Doanh thu chỉ cộng đơn PAID, không cộng đơn PENDING |
| **Độ tin cậy giá trị** | Giá trị đã đến có đúng nguồn và quy tắc tiền tệ không? | Đầy đủ nhưng amount khác giá trị thanh toán thật |
| **Thời điểm đánh giá** | Bản ghi vắng mặt là do mất thật hay đến muộn? | Chốt báo cáo trước watermark/grace period |

Có ba khả năng cùng làm giảm tổng tiền được quan sát:

- **Thiếu giá trị:** đơn được nhận nhưng số tiền không được cung cấp.
- **Thiếu bản ghi:** cả đơn không có trong dữ liệu đích.
- **Thiếu phạm vi:** một nhóm/kênh đáng lẽ phải được nạp nhưng bị bỏ qua, có thể gồm nhiều bản ghi.

Chúng cần **phép đo riêng** vì cách khôi phục khác nhau: sửa giá trị theo nguồn, bổ sung bản ghi thiếu, hoặc khôi phục nguồn/partition chưa được nạp.

~~~mermaid
flowchart TD
    A["Hợp đồng phạm vi<br/>ngày + kênh + nguồn"] --> B["Danh sách bản ghi kỳ vọng"]
    B --> C["Bản ghi đã nhận ở đích"]
    C --> D["Giá trị đủ điều kiện để tổng hợp"]
    D --> E["SUM, AVG, COUNT, tỷ lệ,<br/>phân nhóm và xu hướng"]
    A -. "Thiếu phạm vi" .-> X["Nhóm không xuất hiện"]
    B -. "Thiếu bản ghi" .-> Y["Khóa nguồn không tới"]
    C -. "Thiếu giá trị" .-> Z["Trường NULL/blank"]
    X --> F["Sai lệch kết quả"]
    Y --> F
    Z --> F
    F --> G["Quyết định nghiệp vụ có rủi ro"]
~~~

## 2. Hiểu hành vi của các hàm tổng hợp với NULL

Trong SQL, **NULL có nghĩa là không có giá trị đã biết**, không mặc nhiên là số không. Hầu hết hàm tổng hợp thông thường bỏ qua các giá trị NULL trong đối số; COUNT(*) là ngoại lệ quan trọng.

| Phép tính PostgreSQL | Khi giá trị thuộc tính là NULL | Nguy cơ diễn giải |
|---|---|---|
| **COUNT(*)** | Đếm dòng kể cả khi các trường NULL | Thấy đủ số dòng nhưng không biết bao nhiêu dòng đủ giá trị |
| **COUNT(amount)** | Chỉ đếm dòng amount khác NULL | Số dòng có thể thấp hơn COUNT(*) |
| **SUM(amount)** | Cộng giá trị amount khác NULL; trả NULL nếu không có giá trị không NULL | Tổng bị thiếu đóng góp; NULL của nhóm có thể bị ép hiển thị 0 |
| **AVG(amount)** | Lấy tổng các amount khác NULL chia cho **số amount khác NULL** | Mẫu số co lại; trung bình có thể tăng **hoặc** giảm |
| **MIN/MAX(amount)** | Chỉ xét các giá trị khác NULL | Có thể bỏ mất cực trị thực |
| **COUNT(DISTINCT x)** | Đếm các giá trị x khác NULL và không lặp | Thiếu một nhóm/loại có thể làm giảm số hạng phân biệt |
| **GROUP BY channel** | Gộp các dòng có channel NULL thành một nhóm NULL; không tạo nhóm **vắng hoàn toàn** | Nhóm STORE biến mất khỏi bảng kết quả |
| **Tỷ lệ A/B** | Phụ thuộc tập áp dụng và phép đếm của cả A và B | Thiếu bản ghi có thể làm lệch tử số, mẫu số theo hai tốc độ khác nhau |

Hai truy vấn tưởng tương đương có thể khác biệt lớn:

~~~sql
SELECT count(*) AS received_paid_rows,
       count(amount) AS paid_rows_with_amount,
       sum(amount) AS observed_paid_sum,
       avg(amount) AS observed_paid_avg
FROM target_orders
WHERE payment_state = 'PAID';
~~~

Truy vấn minh họa dùng bảng được tạo ở mục 4. Nếu có 3 đơn PAID ở target, nhưng chỉ 2 đơn có amount, kết quả lần lượt là **3, 2, 320, 160** (đơn vị tiền ở ví dụ là nghìn VND). AVG dùng mẫu số **2**, không phải 3 hay toàn bộ đơn PAID kỳ vọng từ nguồn.

Các điểm dễ sai:

1. **SUM bỏ qua NULL không có nghĩa NULL = 0.** Giá trị chưa biết có thể là 80, 800 hoặc giá trị khác.
2. **COALESCE(amount, 0)** thay thế thiếu bằng 0 và gắn một giả định mới vào dữ liệu; chỉ hợp lệ khi nghiệp vụ quy định giá trị thiếu đồng nghĩa 0.
3. **COALESCE(SUM(amount), 0)** giúp hiển thị số nhưng che sự khác biệt giữa “không có doanh thu thực sự” và “không nhận được số tiền nào”. Cần trạng thái dữ liệu bên cạnh.
4. **AVG có thể bị lệch lên hoặc xuống** tùy nhóm giá trị nào bị mất; không thể mặc định “thiếu dữ liệu thì trung bình thấp hơn”.
5. **GROUP BY không sinh ra các nhóm vắng mặt**. Danh mục nhóm kỳ vọng phải được cung cấp độc lập nếu muốn kiểm tra bao phủ.

### 2.1. Thiếu dữ liệu làm lệch những loại chỉ số nào?

| Loại chỉ số | Ví dụ | Hướng sai lệch có thể xảy ra |
|---|---|---|
| **Tổng** | Tổng doanh thu đơn PAID | Thiếu số tiền dương làm tổng được quan sát thấp; nếu có hoàn tiền âm, hướng lệch có thể khác |
| **Số lượng** | Số đơn, số khách, số sự kiện | Bản ghi thiếu làm giảm số đếm; trùng lặp có thể làm tăng giả |
| **Trung bình** | Giá trị đơn hàng trung bình | Mất đơn lớn làm giảm; mất đơn nhỏ làm tăng |
| **Tỷ lệ** | Tỷ lệ đơn PAID/tổng đơn | Sai lệch tùy trạng thái nhóm bị mất và tác động đến cả tử số/mẫu số |
| **Cực trị** | Giao dịch lớn nhất/nhỏ nhất | Thiếu giao dịch cực trị làm MIN/MAX không đại diện toàn nguồn |
| **Phân vị** | P50/P95 thời gian xử lý | Nếu sự kiện chậm nhất bị mất, P95 có thể trông tốt hơn |
| **Số hạng phân biệt** | Số kênh/khách hàng | Nhóm bị mất hoàn toàn khiến số loại giảm |
| **Xu hướng** | So sánh doanh thu hôm nay/hôm qua | Khác độ bao phủ giữa hai ngày tạo tăng/giảm giả |

**Giá trị vẫn có thể chính xác trên những dòng đã quan sát được**, nhưng phép tổng hợp không đại diện cho toàn bộ phạm vi nghiệp vụ. Vì vậy, cần ghi nhãn rõ “tổng từ các dòng đã nhận” và “tổng toàn kỳ đã xác nhận” nếu hai khái niệm khác nhau.

## 3. Thiết kế phép đánh giá tác động

Trước khi lượng hóa tổn thất hoặc ước lượng, ghi lại hợp đồng của phép tổng hợp.

| Thành phần | Cần quyết định | Ví dụ trong bài |
|---|---|---|
| **Consumer / quyết định** | Ai dựa vào con số để hành động? | Kế toán chốt doanh thu ngày; vận hành theo dõi từng kênh |
| **Đơn vị đếm (grain)** | Một dòng đại diện điều gì? | Một bản ghi cho mỗi order_id trong snapshot ngày |
| **Khoảng thời gian** | Event date, ingestion date hay snapshot date? | Ngày nghiệp vụ 05/11/2026 theo Asia/Ho_Chi_Minh |
| **Phạm vi** | Những nhóm nào phải hiện diện? | WEB, APP, STORE |
| **Tập áp dụng** | Giao dịch nào đi vào doanh thu? | Chỉ đơn payment_state = PAID |
| **Giá trị/đơn vị** | Cộng trường nào và theo đơn vị nào? | amount, đơn vị **nghìn VND**, giả định cùng tiền tệ |
| **Nguồn kỳ vọng** | Ai có bản ghi/giá trị đủ tin cậy để đối soát? | Sổ đơn hàng nguồn và registry kênh |
| **Độ hoàn tất** | Khi nào coi kỳ báo cáo chốt? | Sau thời hạn nhận dữ liệu muộn đã được duyệt |
| **Xử lý thiếu** | Cho công bố, trì hoãn hay ghi tạm tính? | Giữ bản tạm và cảnh báo khi chưa đủ kênh |

Mỗi chỉ số completeness cần mẫu số riêng:

~~~text
Value completeness:
  D_value = số đơn PAID đã tới đích và phải có amount
  P_value = số đơn trong D_value có amount được cung cấp
  Rate    = P_value / D_value

Paid-record coverage:
  D_record = số khóa đơn PAID kỳ vọng ở nguồn
  P_record = số khóa PAID từ nguồn tìm thấy ở đích
  Rate     = P_record / D_record

Scope coverage:
  D_scope = số kênh/partition bắt buộc theo hợp đồng
  P_scope = số kênh/partition có bằng chứng đã giao đủ
  Rate    = P_scope / D_scope
~~~

Với một quy tắc “PAID phải có amount”, bản ghi **PENDING** là **NOT_APPLICABLE**. Bản ghi có trạng thái thanh toán NULL hoặc chưa xác định phải được tính vào nhóm **UNKNOWN_ELIGIBILITY** của quy tắc PAID, không tự xem là PENDING. Khi mẫu số bằng 0, trả **N/A**, không mặc định 100%.

**Tỷ lệ completeness không phải tỷ lệ sai của doanh thu.** Hai đơn PAID đều thiếu amount có thể chứa rất ít hoặc rất nhiều tiền. Để lượng hóa tác động tài chính cần **giá trị đối soát**, **thông tin giới hạn hợp lệ** hoặc một **mô hình ước lượng được công bố rõ giả định**.

## 4. Ví dụ xuyên suốt: thiếu dữ liệu làm lệch báo cáo doanh thu

Giả sử sổ đơn hàng đáng tin cậy ghi chín đơn vào ngày **05/11/2026**, tại ba kênh. Trong ví dụ, chỉ trạng thái PAID được tính vào doanh thu; các giá trị tiền tính bằng **nghìn VND**. Dữ liệu nguồn ở đây là **bằng chứng chuẩn giả lập** để người học có thể đối soát và kiểm tra phép tính.

| Đơn | Kênh | Trạng thái | Amount nguồn | Có ở đích? | Amount đích |
|---|---|---|---:|---|---:|
| W01 | WEB | PAID | 120 | Có | 120 |
| W02 | WEB | PAID | 80 | Có | **NULL** |
| W03 | WEB | FAILED | 60 | Có | 60 |
| A01 | APP | PAID | 200 | Có | 200 |
| A02 | APP | PAID | 150 | **Không** | — |
| A03 | APP | PENDING | 90 | Có | 90 |
| S01 | STORE | PAID | 300 | **Không** | — |
| S02 | STORE | PAID | 250 | **Không** | — |
| S03 | STORE | PAID | 100 | **Không** | — |

**Tập nguồn:** 9 đơn; 7 đơn PAID; tổng doanh thu PAID **1.200 nghìn VND**; doanh thu bình quân theo đơn PAID là **1.200/7 ≈ 171,43 nghìn VND**.

**Tập đích:** 5 đơn; 3 đơn PAID (W01, W02, A01), trong đó W02 thiếu amount; tổng các amount PAID **biết được** là **120 + 200 = 320 nghìn VND**. Hàm AVG(amount) trên đích chỉ thấy 2 giá trị, nên trả **320/2 = 160 nghìn VND**.

| Phép đo | Kết quả | Ý nghĩa |
|---|---:|---|
| Bao phủ bản ghi toàn kỳ | 5/9 = **55,56%** | Thiếu 4 đơn trong nguồn |
| Bao phủ đơn PAID | 3/7 = **42,86%** | Chỉ 3/7 đơn PAID tới đích |
| Đầy đủ amount trên đơn PAID đã đến | 2/3 = **66,67%** | Một đơn đến nhưng amount NULL |
| Bao phủ kênh có dữ liệu tại đích | 2/3 = **66,67%** | STORE vắng hoàn toàn |
| Tổng PAID đích quan sát | **320** | Chỉ là phần đóng góp đã biết |
| Tổng PAID nguồn | **1.200** | Chuẩn đối chiếu của ví dụ |
| Chênh tổng so với nguồn | **880**, tức **73,33%** tổng nguồn | Do 1 giá trị NULL và 4 đơn PAID chưa tới |
| AVG PAID trong đích | **160** | AVG chỉ chia cho 2 giá trị không NULL |
| AVG PAID toàn nguồn | **171,43** | Bình quân trên 7 đơn PAID |

Tổng chênh **880** gồm: W02 mất giá trị **80**, A02 thiếu bản ghi **150**, và toàn kênh STORE thiếu **300 + 250 + 100 = 650**. Như vậy:

~~~text
Ảnh hưởng do giá trị thiếu trên bản ghi đã tới:        80
Ảnh hưởng do đơn APP không tới:                       150
Ảnh hưởng do kênh STORE vắng toàn bộ:                 650
                                                   ------
Tổng chênh lệch so với nguồn đáng tin cậy:            880
Đóng góp đã quan sát ở đích:                          320
Tổng thực tế của ví dụ:                             1.200
~~~

**Cảnh báo về diễn giải:** Chênh lệch 880 có thể được gán toàn bộ cho sự thiếu dữ liệu **trong ví dụ này** vì những giá trị đã tới đều khớp nguồn, grain đúng và không có dòng trùng. Trong dự án thực tế, chênh lệch tổng còn có thể do giá trị sai, quy đổi tiền tệ, cửa sổ thời gian khác, hoàn tiền, JOIN nhân bản hoặc lỗi quy tắc tính. Phải kiểm chứng các khả năng đó trước khi quy kết nguyên nhân.

### 4.1. Cùng dữ liệu nhưng các tỷ lệ trả lời câu hỏi khác nhau

Tỷ lệ PAID trong tất cả đơn:

- Ở **nguồn**: 7/9 = **77,78%**.
- Ở **đích**: 3/5 = **60,00%**.

Đích mất một phần lớn đơn PAID từ STORE, nên tỷ lệ PAID bị kéo xuống. Nhưng nếu phần thiếu chủ yếu là đơn FAILED thì tỷ lệ PAID ở đích có thể **tăng**. Không có một hướng sai lệch cố định cho các tỷ lệ có tử số và mẫu số cùng bị ảnh hưởng.

AVG ở đích là **160**, thấp hơn mức **171,43** của nguồn, nhưng đó không phải quy luật chung. Nếu các đơn mất là đơn giá trị thấp, AVG trên phần quan sát có thể **cao hơn** AVG thật. Giá trị thiếu có thể tập trung theo kênh, sản phẩm hoặc khách hàng; đó là **thiên lệch chọn mẫu (selection bias)**.

## 5. Thực hành PostgreSQL: kiểm tra từng mức ảnh hưởng

Các ví dụ dưới đây sử dụng PostgreSQL và **bảng tạm**. Không cần quyền ghi trên bảng production. Trong dữ liệu thật, phải chốt cùng nguồn, snapshot, thời điểm, quy ước tiền tệ và khóa nghiệp vụ trước khi chạy đối soát.

### 5.1. Tạo bộ dữ liệu giả lập

~~~sql
CREATE TEMP TABLE required_channels (
    channel text PRIMARY KEY
);
INSERT INTO required_channels VALUES
('WEB'), ('APP'), ('STORE');

CREATE TEMP TABLE source_orders (
    order_id       text PRIMARY KEY,
    channel        text NOT NULL,
    payment_state  text NOT NULL,
    amount         numeric(12, 2)
);

CREATE TEMP TABLE target_orders (
    order_id       text PRIMARY KEY,
    channel        text NOT NULL,
    payment_state  text NOT NULL,
    amount         numeric(12, 2)
);

INSERT INTO source_orders VALUES
('W01', 'WEB',   'PAID',    120),
('W02', 'WEB',   'PAID',     80),
('W03', 'WEB',   'FAILED',   60),
('A01', 'APP',   'PAID',    200),
('A02', 'APP',   'PAID',    150),
('A03', 'APP',   'PENDING',  90),
('S01', 'STORE', 'PAID',    300),
('S02', 'STORE', 'PAID',    250),
('S03', 'STORE', 'PAID',    100);

INSERT INTO target_orders VALUES
('W01', 'WEB', 'PAID',    120),
('W02', 'WEB', 'PAID',    NULL),
('W03', 'WEB', 'FAILED',   60),
('A01', 'APP', 'PAID',    200),
('A03', 'APP', 'PENDING',  90);
~~~

Trường amount ở mẫu này có đơn vị **nghìn VND**, không phải giá trị VND thực. Trong hệ thống thật, tên và đơn vị phải được ghi trong hợp đồng để tránh cộng các loại tiền hoặc scale khác nhau.

### 5.2. Quan sát COUNT, SUM và AVG trước khi sửa

~~~sql
SELECT
    'SOURCE' AS dataset,
    count(*) AS total_rows,
    count(*) FILTER (WHERE payment_state = 'PAID') AS paid_rows,
    count(amount) FILTER (
        WHERE payment_state = 'PAID'
    ) AS paid_rows_with_amount,
    sum(amount) FILTER (
        WHERE payment_state = 'PAID'
    ) AS observed_paid_sum,
    round(avg(amount) FILTER (
        WHERE payment_state = 'PAID'
    ), 2) AS observed_paid_avg
FROM source_orders

UNION ALL

SELECT
    'TARGET',
    count(*),
    count(*) FILTER (WHERE payment_state = 'PAID'),
    count(amount) FILTER (WHERE payment_state = 'PAID'),
    sum(amount) FILTER (WHERE payment_state = 'PAID'),
    round(avg(amount) FILTER (
        WHERE payment_state = 'PAID'
    ), 2)
FROM target_orders;
~~~

Kết quả kỳ vọng:

| Dataset | total_rows | paid_rows | paid_rows_with_amount | observed_paid_sum | observed_paid_avg |
|---|---:|---:|---:|---:|---:|
| SOURCE | 9 | 7 | 7 | 1200 | 171,43 |
| TARGET | 5 | 3 | 2 | 320 | 160,00 |

Nếu chỉ xem bảng TARGET, người phân tích không thể suy ra tổng chuẩn **1200** hoặc bốn đơn bị mất. Query không bị lỗi cú pháp nhưng câu trả lời không đủ điều kiện đại diện cho toàn kỳ.

### 5.3. Tìm bản ghi vắng mặt và giá trị thiếu

**Bước A — Anti-join để tìm khóa có ở nguồn nhưng không ở đích:**

~~~sql
SELECT s.order_id, s.channel, s.payment_state, s.amount AS source_amount
FROM source_orders AS s
LEFT JOIN target_orders AS t
       ON t.order_id = s.order_id
WHERE t.order_id IS NULL
ORDER BY s.channel, s.order_id;
~~~

Kết quả: **A02, S01, S02, S03**. Nếu order_id chỉ duy nhất trong một kênh, dùng khóa ghép **(channel, order_id)**. Nếu dữ liệu nguồn và đích khác snapshot hoặc cửa sổ ngày, kết quả có thể là lỗi chênh thời điểm chứ không phải thiếu vĩnh viễn.

**Bước B — Tìm dòng đã đến nhưng thiếu amount bắt buộc:**

~~~sql
SELECT t.order_id, t.channel, t.payment_state, t.amount
FROM target_orders AS t
WHERE t.payment_state = 'PAID'
  AND t.amount IS NULL;
~~~

Kết quả: **W02**.

**Bước C — Kiểm tra giá trị đã đến có khớp nguồn:**

~~~sql
SELECT
    s.order_id,
    s.amount AS source_amount,
    t.amount AS target_amount
FROM source_orders AS s
JOIN target_orders AS t
  ON t.order_id = s.order_id
WHERE s.payment_state = 'PAID'
  AND t.amount IS NOT NULL
  AND t.amount IS DISTINCT FROM s.amount;
~~~

Không có dòng nào trong mẫu. Điều này giúp cô lập chênh tổng do **các đóng góp bị thiếu**; với dữ liệu thật, giá trị không khớp phải được phân loại thành vấn đề accuracy/consistency riêng.

### 5.4. Đối soát mức ảnh hưởng theo kênh

~~~sql
WITH paid_expected AS (
    SELECT
        s.order_id,
        s.channel,
        s.amount AS source_amount,
        t.order_id AS arrived_order_id,
        t.amount AS target_amount
    FROM source_orders AS s
    LEFT JOIN target_orders AS t
      ON t.order_id = s.order_id
    WHERE s.payment_state = 'PAID'
)
SELECT
    channel,
    count(*) AS expected_paid,
    count(arrived_order_id) AS arrived_paid,
    count(target_amount) AS known_paid_amounts,
    count(*) FILTER (
        WHERE arrived_order_id IS NULL
    ) AS missing_paid_orders,
    count(*) FILTER (
        WHERE arrived_order_id IS NOT NULL
          AND target_amount IS NULL
    ) AS missing_amount_on_arrived_order,
    sum(source_amount) AS reference_revenue,
    coalesce(sum(target_amount), 0) AS known_contribution,
    sum(source_amount) - coalesce(sum(target_amount), 0)
        AS difference_vs_reference
FROM paid_expected
GROUP BY channel
ORDER BY channel;
~~~

Kết quả kỳ vọng:

| Kênh | PAID kỳ vọng | PAID đã đến | Amount đã biết | Thiếu đơn PAID | Thiếu amount trên đơn đã đến | Doanh thu nguồn | Đóng góp đã biết | Chênh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| APP | 2 | 1 | 1 | 1 | 0 | 350 | 200 | 150 |
| STORE | 3 | 0 | 0 | 3 | 0 | 650 | 0 | 650 |
| WEB | 2 | 2 | 1 | 0 | 1 | 200 | 120 | 80 |
| **Tổng** | **7** | **3** | **2** | **4** | **1** | **1200** | **320** | **880** |

Ở bảng trên, **known_contribution = 0** tại STORE chỉ có nghĩa *không có amount nào đã quan sát để cộng*, **không có nghĩa doanh thu STORE bằng 0**. Cần hiển thị trạng thái **NO_OBSERVED_VALUES** hoặc **MISSING_SCOPE** cạnh số này. Khi không có nguồn tham chiếu chính xác, cột chênh lệch sẽ không thể tính đáng tin như trong ví dụ.

Lưu cả **số lượng** và **tỷ lệ**. Nếu chỉ quan sát tỷ lệ thiếu amount trên những đơn đã đến, STORE có thể bị loại hẳn khỏi mẫu số — chính nơi gây chênh lớn nhất.

### 5.5. Buộc các nhóm kỳ vọng xuất hiện trong kết quả

Truy vấn chỉ GROUP BY bảng đích sẽ không có dòng STORE. Để tránh thiếu một nhóm mà báo cáo không cảnh báo, tạo **khung nhóm kỳ vọng** từ registry:

~~~sql
WITH paid_target AS (
    SELECT
        channel,
        count(*) AS paid_rows,
        count(amount) AS paid_rows_with_amount,
        sum(amount) AS observed_sum
    FROM target_orders
    WHERE payment_state = 'PAID'
    GROUP BY channel
)
SELECT
    c.channel,
    coalesce(p.paid_rows, 0) AS observed_paid_rows,
    coalesce(p.paid_rows_with_amount, 0) AS known_amount_rows,
    p.observed_sum,
    CASE
        WHEN p.channel IS NULL THEN 'NO_PAID_ROWS_OBSERVED_CHECK_SOURCE'
        WHEN p.paid_rows_with_amount = 0 THEN 'NO_AMOUNTS_AVAILABLE'
        WHEN p.paid_rows_with_amount < p.paid_rows
             THEN 'PARTIAL_VALUE_COMPLETENESS'
        ELSE 'AMOUNTS_PRESENT_VERIFY_RECORD_COVERAGE'
    END AS dq_state
FROM required_channels AS c
LEFT JOIN paid_target AS p USING (channel)
ORDER BY c.channel;
~~~

Với bộ dữ liệu này, STORE xuất hiện có **observed_sum = NULL** và trạng thái cần kiểm tra nguồn. Một nhóm không có đơn PAID có thể là trường hợp hợp lệ; để khẳng định “thiếu phạm vi”, cần thêm **source manifest, expected count, source watermark** hoặc registry vận hành. Không áp yêu cầu “mỗi kênh luôn có đơn PAID” cho mọi ngành.

### 5.6. Phát hiện tỷ lệ PAID bị sai do mẫu số thay đổi

~~~sql
SELECT
    'SOURCE' AS dataset,
    count(*) AS all_orders,
    count(*) FILTER (WHERE payment_state = 'PAID') AS paid_orders,
    round(
        100.0 * count(*) FILTER (WHERE payment_state = 'PAID')
        / nullif(count(*), 0), 2
    ) AS paid_pct
FROM source_orders

UNION ALL

SELECT
    'TARGET',
    count(*),
    count(*) FILTER (WHERE payment_state = 'PAID'),
    round(
        100.0 * count(*) FILTER (WHERE payment_state = 'PAID')
        / nullif(count(*), 0), 2
    )
FROM target_orders;
~~~

Kết quả: SOURCE **77,78%**, TARGET **60,00%**. Tỷ lệ khác biệt vì **tử số mất 4 đơn PAID**, còn mẫu số tổng mất 4 đơn nói chung. Nếu trường trạng thái PAID bị NULL hoặc đổi mapping, cần bổ sung phép đo validity/unknown eligibility trước khi suy luận.

### 5.7. Phân biệt “không có dữ liệu” và “tổng bằng 0”

~~~sql
SELECT
    channel,
    count(*) AS paid_count,
    count(amount) AS known_amount_count,
    sum(amount) AS known_sum,
    CASE
        WHEN count(*) = 0 THEN 'NO_ELIGIBLE_ROWS'
        WHEN count(amount) = 0 THEN 'ALL_AMOUNTS_MISSING'
        WHEN count(amount) < count(*) THEN 'SOME_AMOUNTS_MISSING'
        ELSE 'ALL_AMOUNTS_PRESENT'
    END AS value_status
FROM target_orders
WHERE payment_state = 'PAID'
GROUP BY channel;
~~~

Lưu ý: STORE không xuất hiện vì không có dòng PAID ở target. Muốn hiển thị STORE, dùng LEFT JOIN với **required_channels** như mục 5.5. Khi dữ liệu thực sự có đơn PAID trị giá bằng **0**, SUM = 0 có ý nghĩa khác với không có đơn hoặc không có giá trị.

## 6. Lượng hóa tác động khi không biết giá trị các bản ghi bị thiếu

Không phải dự án nào cũng có sổ nguồn cung cấp **đầy đủ số tiền chuẩn** như ví dụ. Có thể biết **7 đơn PAID phải có** qua manifest, nhưng chỉ nhận được 2 amount. Khi đó, không có căn cứ để điền bừa các giá trị thiếu và báo doanh thu là 320.

Một cách hữu ích là **phân tích độ nhạy** dựa trên **miền giá trị được nghiệp vụ phê duyệt**.

### 6.1. Khoảng giá trị có điều kiện

Giả sử:

- Có **7 đơn PAID** phải tham gia tính doanh thu.
- Chỉ có **2 amount** được biết, tổng bằng **320**.
- Còn **5 amount chưa biết**, do một giá trị NULL và bốn bản ghi chưa tới.
- Mỗi amount của một đơn PAID được nghiệp vụ xác nhận nằm trong **[0, 500] nghìn VND**.
- Các amount đã biết là đúng, không trùng; không có điều chỉnh/hoàn tiền ngoài phạm vi.

Khi đó:

~~~text
Tổng tối thiểu = 320 + 5 × 0   =   320 (nghìn VND)
Tổng tối đa   = 320 + 5 × 500 = 2.820 (nghìn VND)

Bình quân tối thiểu trên 7 đơn = 320 / 7   ≈ 45,71
Bình quân tối đa trên 7 đơn    = 2820 / 7  ≈ 402,86
~~~

**Đây là biên theo giả định, không phải dự báo.** Nếu thực tế cho phép amount vượt 500, số âm, hoàn tiền hoặc source paid count chưa đáng tin, biên trên/dưới phải được sửa hoặc không thể xác lập. Với bộ dữ liệu nguồn giả lập, tổng thực **1.200** nằm trong khoảng.

SQL tính biên từ **khóa PAID kỳ vọng** và amount đích, cố ý không dùng amount nguồn:

~~~sql
WITH paid_expected AS (
    SELECT
        s.order_id,
        t.amount AS observed_amount
    FROM source_orders AS s
    LEFT JOIN target_orders AS t
      ON t.order_id = s.order_id
    WHERE s.payment_state = 'PAID'
),
summary AS (
    SELECT
        count(*) AS expected_paid,
        count(observed_amount) AS known_paid,
        coalesce(sum(observed_amount), 0) AS known_sum
    FROM paid_expected
)
SELECT
    expected_paid,
    known_paid,
    expected_paid - known_paid AS unknown_amount_count,
    known_sum,
    known_sum AS conditional_lower_total,
    known_sum + (expected_paid - known_paid) * 500
        AS conditional_upper_total,
    round(
        known_sum / nullif(expected_paid, 0), 2
    ) AS conditional_lower_avg,
    round(
        (known_sum + (expected_paid - known_paid) * 500)
        / nullif(expected_paid, 0), 2
    ) AS conditional_upper_avg
FROM summary;
~~~

Kết quả: expected_paid **7**, known_paid **2**, unknown_amount_count **5**, tổng trong **[320, 2820]** theo giả định. Nếu expected_paid = 0, cần trạng thái **N/A**; số 0 của known_sum chỉ là phần đóng góp đã biết, không tự khẳng định doanh thu thực bằng 0.

Nếu không có giới hạn trên đáng tin cậy, **không thể đưa ra biên trên hữu hạn** chỉ từ 2 giá trị đã quan sát. Nói rõ “chưa lượng hóa được” là kết luận hợp lệ hơn một con số ước lượng thiếu cơ sở.

### 6.2. Phân tích tình huống thay cho một số duy nhất

Khi muốn hỗ trợ người ra quyết định, có thể xây các giả định riêng biệt:

| Tình huống | Giả định cho 5 amount chưa biết | Tổng minh họa |
|---|---|---:|
| **Sàn** | Mỗi amount = 0, nếu hợp đồng cho phép | 320 |
| **Trung bình theo amount đã thấy** | Mỗi amount ≈ 160 | 320 + 5×160 = **1120** |
| **Trần theo hợp đồng** | Mỗi amount = 500 | 2820 |
| **Đối soát được nguồn** | Số tiền W02=80, A02=150, STORE=650 | **1200** |

Trung bình trên 2 dòng đã biết **không phải** ước lượng đáng tin cho STORE: STORE chưa có mẫu nào được quan sát, và khả năng thiếu có thể liên quan tới kênh. Bảng là **đánh giá độ nhạy**, không phải cách hợp thức hóa việc điền dữ liệu thiếu bằng mean.

### 6.3. Cơ chế thiếu dữ liệu và tính đại diện

Ba nhóm thuật ngữ thống kê thường dùng:

- **MCAR (Missing Completely At Random):** xác suất thiếu không phụ thuộc vào dữ liệu quan sát hoặc chưa quan sát; là giả định mạnh, hiếm khi mặc định.
- **MAR (Missing At Random, có điều kiện):** mức thiếu có thể được giải thích bởi biến **đã quan sát** sau khi điều kiện hóa, ví dụ một nguồn có tỷ lệ lỗi cao hơn theo kênh.
- **MNAR (Missing Not At Random):** xác suất thiếu còn phụ thuộc vào giá trị bị thiếu hoặc yếu tố chưa quan sát, ví dụ các giao dịch lớn bị chặn ở một quy trình riêng.

Không thể xác định chắc MCAR/MAR/MNAR chỉ từ tổng COUNT. Trong ví dụ, toàn kênh STORE vắng mặt là bằng chứng **thiếu có cấu trúc theo kênh**, nên giả định mọi amount bị thiếu giống hai đơn quan sát được là đặc biệt yếu.

Nếu cần ước lượng nâng cao, có thể cân nhắc phân tầng, trọng số theo xác suất quan sát, mô hình bù thiếu hoặc nhiều kịch bản; tất cả cần kiểm tra giả định, tính không chắc chắn và mục đích sử dụng. Đối với quyết định tài chính hoặc tự động hóa rủi ro cao, **khôi phục dữ liệu gốc và đối soát** thường đáng tin cậy hơn việc nội suy.

## 7. Sai lệch từ JOIN, chuẩn hóa và lựa chọn phạm vi

Dữ liệu thiếu có thể tương tác với phép biến đổi làm kết quả sai theo hướng khác. Đừng luôn cho rằng tổng giảm chỉ vì bản ghi bị mất.

### 7.1. INNER JOIN có thể làm mất bản ghi hợp lệ

Nếu đơn hàng JOIN với bảng thông tin khách hàng bằng **INNER JOIN**, đơn chưa có khóa khách hàng khớp sẽ biến mất trước khi tính doanh thu. Truy vấn cuối cùng vẫn chạy được, nhưng mất tổng tiền của những đơn bị loại.

~~~sql
-- Mẫu cần thận trọng (chỉ minh họa):
SELECT sum(o.amount)
FROM orders AS o
JOIN customers AS c
  ON o.customer_id = c.customer_id
WHERE o.payment_state = 'PAID';
~~~

Nếu mục tiêu là doanh thu của **mọi đơn PAID**, cần xác định liệu JOIN bảng khách có thật sự cần thiết. Một cách chẩn đoán là so sánh **danh sách order_id và tổng doanh thu trước/sau JOIN**, và cân nhắc LEFT JOIN khi ngữ nghĩa cho phép. Không thay JOIN chỉ để giữ dòng nếu nghiệp vụ có lý do loại trừ; phải làm rõ phạm vi trước.

### 7.2. JOIN một-nhiều có thể nhân tổng

Một đơn với 3 dòng sản phẩm sẽ xuất hiện 3 lần sau khi JOIN vào bảng line item. Nếu sau đó SUM lại **order_total** trên từng dòng, doanh thu bị nhân 3. Đây là lỗi **grain và duplication**, không phải phép khôi phục dữ liệu thiếu.

Giải pháp: xác định rõ grain đơn hàng hay dòng hàng, tổng hợp trước ở grain phù hợp hoặc dùng dữ liệu chi tiết đúng phép cộng. **SUM(DISTINCT order_total)** không phải cách sửa chung: hai đơn khác nhau có cùng số tiền sẽ bị gộp nhầm.

### 7.3. Chuẩn hóa sai làm mất hoặc tự tạo giá trị

- Dùng COALESCE(NULL, 0) có thể khiến completeness đo được tăng giả nếu chỉ kiểm tra NULL sau biến đổi.
- Parser loại bỏ chuỗi tiền không nhận dạng được làm bản ghi biến mất khỏi đích.
- Dùng fallback amount từ bảng khác có thể cải thiện coverage nhưng cần biết nguồn, timestamp, độ tin cậy và phiên bản mapping.
- Một bản ghi replay nhiều lần có thể làm tổng tăng, khiến đối soát tổng “khớp” tình cờ dù vừa thiếu vừa trùng những bản ghi khác nhau.

Cần lưu **raw, parsed, quarantined, transformed và published counts** cùng khóa nghiệp vụ để tách vấn đề thiếu dữ liệu khỏi các chiều **validity, accuracy, consistency và uniqueness**.

## 8. Kiểm tra mức ảnh hưởng bằng Java 17

Ví dụ Java dưới đây thực hiện phép đối soát ở grain **order_id** cho những đơn PAID. Nó chỉ tính phần doanh thu đích **đã có bằng chứng**, ghi nhận đơn vắng mặt và amount NULL, đồng thời đối chiếu các amount đã đến với nguồn.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Collection;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class AggregateCompletenessImpact {
    public record Order(
            String orderId,
            String channel,
            String paymentState,
            BigDecimal amount) {}

    public record Impact(
            long expectedPaid,
            long arrivedPaid,
            long knownPaidAmounts,
            long missingPaidOrders,
            long missingAmountsOnArrivedOrders,
            BigDecimal sourcePaidTotal,
            BigDecimal observedKnownContribution) {

        public Optional<BigDecimal> observedValueCompletenessPct() {
            return percent(knownPaidAmounts, arrivedPaid);
        }

        public Optional<BigDecimal> paidRecordCoveragePct() {
            return percent(arrivedPaid, expectedPaid);
        }

        public BigDecimal differenceAgainstSource() {
            return sourcePaidTotal.subtract(observedKnownContribution);
        }

        private static Optional<BigDecimal> percent(long part, long whole) {
            if (whole == 0) return Optional.empty();
            return Optional.of(BigDecimal.valueOf(part)
                .multiply(BigDecimal.valueOf(100))
                .divide(BigDecimal.valueOf(whole),
                        2, RoundingMode.HALF_UP));
        }
    }

    private static Map<String, Order> keyed(Collection<Order> orders) {
        Map<String, Order> result = new HashMap<>();
        for (Order order : orders) {
            if (order.orderId() == null || order.orderId().isBlank()
                    || result.putIfAbsent(order.orderId(), order) != null) {
                throw new IllegalArgumentException(
                    "Missing or duplicate order ID");
            }
        }
        return result;
    }

    public static Impact profile(
            Collection<Order> source, Collection<Order> target) {

        Map<String, Order> targetById = keyed(target);
        Map<String, Order> sourceById = keyed(source);
        long expectedPaid = 0, arrivedPaid = 0, known = 0;
        long missingOrders = 0, missingValues = 0;
        BigDecimal sourceTotal = BigDecimal.ZERO;
        BigDecimal observedKnown = BigDecimal.ZERO;

        for (Order src : sourceById.values()) {
            if (!"PAID".equals(src.paymentState())) continue;
            expectedPaid++;

            // Trong ví dụ, nguồn đã đối soát và đủ giá trị tiền.
            if (src.amount() == null) {
                throw new IllegalStateException(
                    "Source amount not verified: " + src.orderId());
            }
            sourceTotal = sourceTotal.add(src.amount());

            Order dest = targetById.get(src.orderId());
            if (dest == null) {
                missingOrders++;
                continue;
            }
            arrivedPaid++;

            if (!"PAID".equals(dest.paymentState())) {
                throw new IllegalStateException(
                    "Payment state mismatch: " + src.orderId());
            }

            if (dest.amount() == null) {
                missingValues++;
                continue;
            }

            if (dest.amount().compareTo(src.amount()) != 0) {
                throw new IllegalStateException(
                    "Amount mismatch: " + src.orderId());
            }

            known++;
            observedKnown = observedKnown.add(dest.amount());
        }

        if (expectedPaid != arrivedPaid + missingOrders
                || arrivedPaid != known + missingValues) {
            throw new IllegalStateException("Invalid count partition");
        }

        return new Impact(expectedPaid, arrivedPaid, known,
                missingOrders, missingValues,
                sourceTotal, observedKnown);
    }
}
~~~

Kết quả trên bộ dữ liệu mục 4:

~~~text
expectedPaid                   = 7
arrivedPaid                    = 3
knownPaidAmounts               = 2
missingPaidOrders              = 4
missingAmountsOnArrivedOrders  = 1
sourcePaidTotal                = 1200
observedKnownContribution      = 320

paidRecordCoveragePct          = 42.86%
observedValueCompletenessPct   = 66.67%
differenceAgainstSource        = 880
~~~

Code cố tình **ném lỗi nếu giá trị đã đến khác giá trị nguồn**, vì khi đó chênh lệch không còn chỉ do thiếu dữ liệu. Production nên phân loại riêng **VALUE_MISMATCH, MISSING_RECORD, MISSING_AMOUNT, UNKNOWN_SOURCE**, lưu mã lỗi và cho phép tiếp tục các phân khúc không ảnh hưởng theo chính sách. Code cũng cần lọc đúng **kỳ ngày, kênh, phiên bản snapshot**, kiểm soát khóa ngoài nguồn và tỷ giá/đơn vị trước khi chạy.

Ví dụ dùng BigDecimal để không đưa sai số biểu diễn số thực nhị phân vào phép đối soát tiền. Nếu có số lượng bản ghi rất lớn, nên làm theo partition hoặc SQL/distributed processing thay vì tải toàn bộ tập vào Map Java.

## 9. Khi nào có thể công bố phép tổng hợp?

Chất lượng đầu ra cần gắn với **quyết định được hỗ trợ**. Không nên chỉ dựa vào “tỷ lệ đủ trường 95%” để phát hành tất cả báo cáo.

| Tình huống | Hành động minh họa | Lý do |
|---|---|---|
| Báo cáo doanh thu kế toán thiếu STORE | Giữ trạng thái **PROVISIONAL** hoặc trì hoãn chốt số liệu; đối soát và backfill | Thiếu cả phạm vi ảnh hưởng trực tiếp đến tổng doanh thu |
| Dashboard khám phá đang trong thời hạn nhận dữ liệu muộn | Có thể hiển thị **partial observed total** kèm coverage, watermark và cảnh báo | Người đọc biết rõ đây chưa phải số cuối |
| Một đơn PAID thiếu amount trong quy trình giao/thu tiền | Quarantine hoặc giữ xử lý **đơn đó** theo chính sách | Một lỗi đơn lẻ có thể tạo quyết định tài chính sai |
| Chỉ tiêu không dùng trường đang thiếu | Kiểm tra phụ thuộc và cho tiếp tục nếu thật sự không ảnh hưởng | Thiếu một trường phụ không nhất thiết làm sai mọi phép tổng hợp |
| Không có nguồn đối soát record count | Không tuyên bố coverage đạt 100%; báo **UNKNOWN** | Không thể chứng minh đã có đủ các bản ghi kỳ vọng |
| Backfill bổ sung dữ liệu cho kỳ đã công bố | Tính lại kết quả, lưu phiên bản sửa và nguyên nhân | Đảm bảo truy vết được số đã công bố trước đó |

### 9.1. Chính sách theo độ nghiêm trọng và mức sai lệch

Một quy tắc nên lưu:

- **Tên metric và phiên bản**: ví dụ PAID_REVENUE_COMPLETENESS v1.
- **Tập đối tượng và cửa sổ**: order_id PAID, ngày 05/11/2026, cả 3 kênh.
- **Tử số/mẫu số**: record coverage, amount completeness, scope readiness.
- **Tác động**: chênh với nguồn, tỷ lệ chênh, biên nếu chưa biết giá trị; thông tin đầu vào có đủ tin cậy không.
- **Ngưỡng & hành động**: cảnh báo, chặn xuất báo cáo, chỉ chặn phân khúc, giữ giao dịch hoặc backfill.
- **Owner & deadline**: nhóm nguồn, nhóm dữ liệu, chủ báo cáo và thời hạn phục hồi.

Ví dụ, **một giao dịch thiếu số tiền lớn** có thể đáng ưu tiên hơn vài trăm giao dịch giá trị thấp. Ngược lại, một lỗi nhỏ nhưng lặp liên tục ở tất cả kỳ có thể là dấu hiệu pipeline hỏng. Nên theo dõi **số bản ghi, giá trị ảnh hưởng, phân khúc và xu hướng**, không chỉ một phần trăm.

### 9.2. Số liệu khi chưa chốt cửa sổ

Cần phân biệt:

- **Event time:** lúc giao dịch phát sinh.
- **Ingestion time:** lúc hệ thống nhận.
- **Evaluation time:** lúc chạy phép kiểm tra.
- **Watermark/cutoff:** mốc cho biết dữ liệu kỳ đã được coi hoàn tất theo chính sách.

Nếu dữ liệu STORE đang đến muộn trong grace period, 320 chỉ là **tổng quan sát tạm thời**. Sau khi dữ liệu được khôi phục, tính lại toàn kỳ **một cách idempotent**, lưu kết quả mới và lịch sử thay đổi. Không dùng ngày chạy backfill thay ngày nghiệp vụ của giao dịch.

## 10. Giám sát và phát hiện bất thường của phép tổng hợp

Một luồng giám sát nên theo dõi song song:

| Nhóm chỉ số | Ví dụ | Cách đọc |
|---|---|---|
| **Nguồn → đích** | Số khóa nguồn, số khóa đích khớp, số thiếu, số ngoài nguồn | Phát hiện bản ghi bị drop hoặc phát sinh bất thường |
| **Trường bắt buộc** | NULL/blank/sentinel trong nhóm PAID, số dòng bị quarantine | Phát hiện mất giá trị trên dòng đã tới |
| **Phạm vi** | Kênh/partition bắt buộc có manifest COMPLETED; kênh thiếu | Không để STORE biến mất khỏi bảng kết quả |
| **Tổng hợp** | SUM/AVG/COUNT theo kênh, chênh lệch với hệ thống nguồn | Chỉ ra tác động lượng hóa |
| **Độ kịp thời** | Watermark, freshness, số bản ghi đến trễ | Tránh kết luận thiếu khi kỳ vẫn chưa hoàn tất |
| **Sự ổn định** | Biến động so với cùng giờ/ngày tuần trước, độ bao phủ theo kênh | Nhận diện tình huống bất thường không bị tỷ lệ chung che |

Khi tính baseline, không chỉ so sánh tổng hôm nay với hôm qua. Doanh thu có thể biến động do mùa vụ, chương trình khuyến mãi hoặc thay đổi nhu cầu. Đặt **điều kiện chất lượng trước**: kỳ có đủ nguồn/kênh không, cùng definition metric không, đơn vị tiền có nhất quán không? Sau đó mới xem biến động nghiệp vụ có ý nghĩa gì.

~~~mermaid
flowchart TD
    A["Chốt scope, kỳ và tập nguồn kỳ vọng"] --> B["Profiling NULL + đối soát khóa và manifest"]
    B --> C["Tính coverage ở giá trị, bản ghi, phạm vi"]
    C --> D["Tính phần tổng hợp quan sát + đối soát nguồn"]
    D --> E{"Đã đủ bằng chứng công bố?"}
    E -->|Có| F["Ghi FINAL và phát hành"]
    E -->|Chưa| G["PROVISIONAL / chặn công bố"]
    G --> H["Cảnh báo owner, quarantine, khôi phục/backfill"]
    H --> I["Đánh giá lại cùng kỳ, lưu revision"]
    I --> E
~~~

### 10.1. Những sai lầm vận hành cần tránh

- Không **tự điền 0** vào amount thiếu chỉ để SUM không trả NULL.
- Không **lọc WHERE amount IS NOT NULL** rồi báo completeness 100%.
- Không **chỉ đếm bảng đích** để kết luận không có đơn bị mất.
- Không **trung bình các tỷ lệ từng kênh** nếu mục tiêu là tỷ lệ trên toàn bộ đơn; cần cộng tử số và mẫu số của các nhóm không trùng trước.
- Không **cộng SUM sau JOIN một-nhiều** nếu không giữ đúng grain.
- Không coi **COUNT nguồn = COUNT đích** là chứng cứ khóa khớp; cần đối soát tập khóa.
- Không kết luận **doanh thu thực bằng 0** vì cả kênh không có bản ghi đã nhận.
- Không dùng mô hình bù thiếu để thay thế một nguồn đối soát bắt buộc cho quyết định rủi ro cao.

## 11. Bài tập tự luyện

### Bài 1 — Giải thích đúng câu SQL

Bảng đơn PAID có 4 dòng với amount lần lượt là **100, 200, NULL, 500**. SQL trả gì cho COUNT(*), COUNT(amount), SUM(amount), AVG(amount)? Nếu giá trị bị thiếu thực tế là **400**, AVG đầy đủ của 4 đơn bằng bao nhiêu?

### Bài 2 — Đối soát ba tầng thiếu

Dùng bộ dữ liệu ở mục 4. Hãy tính **bao phủ bản ghi toàn nguồn**, **bao phủ đơn PAID**, **đầy đủ amount trên PAID đã tới**, và **bao phủ kênh có dữ liệu**. Phân loại W02, A02 và toàn bộ STORE.

### Bài 3 — Hướng lệch của trung bình

Có 5 đơn PAID thật với amount **10, 10, 10, 10, 100**. Chỉ 4 đơn amount 10 được nhận. AVG trên đích là bao nhiêu? AVG thật là bao nhiêu? Điều đó bác bỏ nhận định “thiếu dữ liệu luôn làm AVG thấp hơn” thế nào?

### Bài 4 — Khoảng tác động

Biết kỳ có 7 đơn PAID; 2 amount đã biết là 120 và 200; 5 amount chưa biết. Nếu hợp đồng xác nhận mỗi amount nằm trong **[0, 500]**, hãy tính khoảng có điều kiện của SUM và AVG. Nếu không có giới hạn trên, bạn có thể khẳng định tổng tối đa không?

### Bài 5 — Đánh giá một dashboard

Dashboard chỉ GROUP BY target_orders rồi báo tổng doanh thu theo kênh. STORE hoàn toàn không có dữ liệu và biến mất khỏi biểu đồ. Hãy thiết kế phép kiểm tra để nhận diện trường hợp này mà không tuyên bố mọi kênh có 0 đơn đều lỗi.

### Bài 6 — Đề xuất quy trình ứng cứu

Một bản báo cáo đã được công bố FINAL nhưng sau đó phát hiện 30% đơn PAID của ngày trước chưa được nạp. Bạn sẽ xử lý những dữ liệu/bản báo cáo nào và lưu thông tin gì để audit lại?

### Đáp án gợi ý

1. **COUNT(*) = 4**, **COUNT(amount) = 3**, **SUM = 800**, **AVG ≈ 266,67**. Nếu amount thiếu là 400, tổng đầy đủ **1200**, AVG trên 4 đơn **300**. SQL đã chia cho 3 giá trị hiện diện, nên AVG đã quan sát thấp hơn AVG thật trong tình huống này.
2. Toàn bộ bản ghi **5/9 = 55,56%**; PAID **3/7 = 42,86%**; amount **2/3 = 66,67%**; kênh **2/3 = 66,67%**. W02 thiếu giá trị, A02 thiếu bản ghi, STORE thiếu cả phạm vi nguồn/nhóm ở đích.
3. AVG quan sát **10**, AVG đầy đủ **(10+10+10+10+100)/5 = 28**. Thiếu đơn 100 làm AVG giảm. Ngược lại, nếu thiếu các đơn 10 và giữ lại 100, AVG quan sát có thể cao hơn AVG thật.
4. SUM **[320, 2820]**; AVG trên 7 đơn **[45,71; 402,86]** (đơn vị nghìn VND), có điều kiện mọi amount thuộc [0,500]. Không có trần đáng tin thì không có biên trên hữu hạn chỉ từ dữ liệu quan sát.
5. Dùng registry/manifest nguồn liệt kê tất cả kênh kỳ vọng, LEFT JOIN với kết quả theo kênh và hiển thị trạng thái **NO_DATA/NOT_READY/COMPLETE_ZERO**. Một kênh được nguồn xác nhận count=0 vẫn có thể hoàn tất hợp lệ.
6. Ghi lại phạm vi/kỳ/metric bị ảnh hưởng, thông báo consumer và owner, đánh dấu bản công bố cũ bị sửa, thực hiện khôi phục/backfill có idempotency, tính lại các metric, xuất bản revision mới và giữ bằng chứng giá trị trước/sau, nguồn, watermark, người duyệt và nguyên nhân.

## 12. Checklist đánh giá ảnh hưởng của dữ liệu thiếu

- [ ] Đã xác định **consumer, quyết định, grain, cửa sổ, đơn vị, quy tắc tính và scope**.
- [ ] Có **danh sách khóa/manifest nguồn** và **registry nhóm kỳ vọng** đủ tin cậy.
- [ ] Đã đo **thiếu giá trị, thiếu bản ghi và thiếu phạm vi** riêng với tử số/mẫu số rõ ràng.
- [ ] Đã phân biệt **NOT_APPLICABLE, UNKNOWN_ELIGIBILITY, NULL, zero và no data**.
- [ ] Đã kiểm tra COUNT(*), COUNT(column), SUM, AVG, MIN/MAX và GROUP BY theo đúng cách SQL xử lý NULL.
- [ ] Đã đánh giá ảnh hưởng lên **tổng, trung bình, tỷ lệ, phân khúc và xu hướng**, kể cả thay đổi mẫu số.
- [ ] Đã kiểm tra **JOIN làm rơi/nhân dòng, dedup, replay, parser reject và bản ghi bị quarantine**.
- [ ] Đã tách **chênh do thiếu dữ liệu** khỏi sai giá trị, sai đơn vị, sai thời gian và trùng bản ghi.
- [ ] Khi không có giá trị tham chiếu, đã ghi rõ **độ không chắc chắn và giả định của mọi biên/ước lượng**.
- [ ] Đã theo dõi **freshness, watermark, trạng thái PROVISIONAL/FINAL và khả năng backfill**.
- [ ] Có quy tắc **cảnh báo hoặc chặn báo cáo**, người chịu trách nhiệm và hướng khắc phục theo mức ảnh hưởng.
- [ ] Đã lưu **lịch sử chỉ số, phép tính, thời điểm, phiên bản và bằng chứng revision**.

**Kết luận:** Dữ liệu thiếu có thể làm tổng thấp đi, trung bình tăng hoặc giảm, tỷ lệ sai ở cả tử số lẫn mẫu số và biến mất toàn bộ một nhóm trong kết quả tổng hợp. Để đo đúng mức ảnh hưởng, cần xác định tập đối tượng kỳ vọng, theo dõi phần dữ liệu đã biết, đối soát khóa và phạm vi, và công bố rõ giới hạn của mọi kết luận. Kết hợp SQL/Java, quy tắc chất lượng và giám sát pipeline giúp DATA_QUALITY chuyển từ phát hiện NULL sang **bảo vệ độ tin cậy của phép tổng hợp và quyết định nghiệp vụ**.
