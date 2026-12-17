# Vai trò của dbt trong biến đổi dữ liệu và Analytics Engineering

Một nền tảng dữ liệu không chỉ cần đưa dữ liệu từ ứng dụng vào kho. Nó còn phải biến các bảng có cách đặt tên và quy ước của nguồn thành những mô hình mà người dùng có thể phân tích nhất quán: một đơn hàng là gì, trạng thái nào được tính, số liệu thuộc ngày nào và dữ liệu được kiểm chứng tới đâu.

dbt giúp tổ chức phần biến đổi đó thành một dự án có mã nguồn, phụ thuộc, kiểm tra và tài liệu. Nó tạo điều kiện áp dụng cách làm phần mềm vào mô hình dữ liệu, đồng thời giữ định nghĩa nghiệp vụ đủ rõ để người tiêu thụ sử dụng và nhóm vận hành điều tra.

Bài học giải thích vị trí của dbt trong nền tảng, các thành phần cơ bản và trách nhiệm của Analytics Engineering. Ví dụ tập trung vào mô hình SQL và dữ kiện học tập; bài không báo cáo đã cài đặt hoặc thực thi dbt, một adapter hay một hệ quản trị cụ thể.

## 1. Vấn đề mà một lớp biến đổi cần giải quyết

Giả sử một nhóm có các truy vấn rời rạc:

- Dashboard A cộng tất cả hàng có status PAID.
- Dashboard B lấy phiên bản mới nhất của đơn rồi mới lọc PAID.
- Báo cáo C khử trùng theo order ID, nhưng nguồn có nhiều thay đổi hợp lệ của cùng đơn.
- Một job khác đổi tên cột hoặc schema nguồn, làm một số truy vấn hỏng và một số truy vấn tiếp tục chạy với ý nghĩa sai.

Các truy vấn có thể dùng cùng dữ liệu nhưng trả những con số khác nhau. Vấn đề không chỉ là cú pháp SQL. Cần nơi quản lý định nghĩa, tái sử dụng logic, kiểm tra giả định và theo dõi phụ thuộc khi thay đổi.

Một dự án biến đổi có tổ chức cần trả lời:

```text
Model nào tạo tập đơn hàng có thẩm quyền?
Một hàng của model đó đại diện cho gì?
Nó phụ thuộc nguồn và model nào?
Kiểm tra nào phát hiện bản sao hoặc xung đột phiên bản?
Thay đổi định nghĩa tác động các bảng/báo cáo nào?
Ai chịu trách nhiệm dữ liệu và khi nào kết quả được công bố?
```

dbt cung cấp những cơ chế để thể hiện nhiều câu trả lời trong cùng dự án. Tuy nhiên, định nghĩa đúng vẫn do con người và hợp đồng nguồn quyết định; công cụ không tự hiểu “doanh thu” hay “đơn hàng hợp lệ” theo ý nghĩa của từng tổ chức.

## 2. dbt nằm ở đâu trong nền tảng dữ liệu?

### 2.1. Biến đổi trên dữ liệu đã có thể truy cập

Trong mô hình ELT thông dụng, dữ liệu được trích xuất và tải vào một nền tảng lưu trữ/tính toán, sau đó được biến đổi thành các mô hình phân tích. dbt thường tham gia phần tổ chức và thực thi biến đổi ở giai đoạn sau.

```mermaid
flowchart LR
    A[Ứng dụng, cơ sở dữ liệu, file hoặc sự kiện] --> B[Thu thập, CDC và lưu raw]
    B --> C[Nền tảng dữ liệu và quyền truy cập]
    C --> D[Model biến đổi được dbt quản lý]
    D --> E[Fact, dimension và bảng metric]
    E --> F[Phân tích, báo cáo và ứng dụng dữ liệu]
    G[Mã nguồn, kiểm tra và tài liệu] --> D
    H[Điều phối và quan sát] --> B
    H --> D
    H --> E
```

Sơ đồ thể hiện trách nhiệm, không yêu cầu mỗi hộp là một sản phẩm riêng. Một hệ thống có thể kết hợp nhiều thành phần, nhưng vẫn cần phân biệt việc dữ liệu đã được thu nhận với việc mô hình nghiệp vụ đã được tính và công bố.

### 2.2. dbt và nền tảng thực thi là hai thành phần

Với các model SQL trong bài, dbt biên dịch logic dự án và làm việc với nền tảng dữ liệu thông qua adapter phù hợp. Công việc đọc, join, tổng hợp và ghi dữ liệu được thực hiện theo khả năng của hệ thống tính toán/lưu trữ đích.

Vì vậy, chi phí và hiệu năng còn phụ thuộc SQL, dữ liệu, cách bố trí bảng, mức song song, quota và cơ chế nền tảng. Đưa một truy vấn vào dbt không tự làm nó nhanh hơn hoặc loại bỏ một join sai cardinality.

Adapter và phiên bản môi trường quyết định các khả năng cụ thể. Bài trình bày các khái niệm và mẫu SQL/Jinja nền tảng; khi thực hành cần chọn adapter được môi trường hỗ trợ và xác nhận cấu hình tương ứng.

### 2.3. Source declaration không thực hiện ingestion

Khai báo một source giúp dự án tham chiếu tới tài nguyên nguồn và metadata liên quan. Nó không tự đọc binlog, tạo connector CDC hoặc sao chép dữ liệu từ một ứng dụng vào raw.

Pipeline thu thập vẫn phải giữ dữ liệu đủ, có danh tính/tiến độ và xử lý schema theo hợp đồng. Nếu raw thiếu một bản xóa hoặc mất lịch sử, một model SQL đúng chưa chắc có đủ dữ kiện để dựng trạng thái mong muốn.

Tương tự, job biến đổi kết thúc không có nghĩa mọi dashboard hoặc cache bên ngoài đã cập nhật. Giao thức công bố và độ mới tới người tiêu thụ vẫn cần được thiết kế.

### 2.4. dbt trong một nền tảng có batch và streaming

Một tổ chức có thể dùng Kafka/CDC để thu thay đổi, một engine streaming để xử lý trạng thái độ trễ thấp và dbt để quản lý các mô hình trong kho dữ liệu/lakehouse. Các thành phần cần thống nhất danh tính, version và định nghĩa metric.

Model SQL theo batch không tự có ngữ nghĩa watermark, timer và state của một engine xử lý sự kiện liên tục. Ngược lại, một luồng thời gian thực không tự cung cấp tài liệu metric và mô hình phân tích dùng chung.

Có thể dùng phần biến đổi theo lô để đối soát hoặc dựng lại kết quả từ raw đã lưu. Cần cùng mốc đầu vào và hợp đồng số học, không chỉ cùng tên cột.

## 3. Analytics Engineering tập trung vào điều gì?

### 3.1. Chuyển dữ liệu kỹ thuật thành giao diện phân tích

Analytics Engineering kết hợp hiểu dữ liệu/nghiệp vụ với cách xây dựng và duy trì mô hình có kiểm soát. Công việc có thể gồm:

- Định nghĩa grain, khóa, dimension, fact và metric dùng chung.
- Tổ chức các lớp staging, intermediate và phục vụ theo trách nhiệm.
- Đưa logic vào mã nguồn có review, kiểm tra và lineage.
- Làm rõ dữ liệu thiếu, dữ liệu muộn, sửa hồi tố và mức hoàn tất.
- Phối hợp với nhóm nguồn, nền tảng và người tiêu thụ để giải quyết chất lượng dữ liệu.

Đây là một tập trách nhiệm, không bắt buộc là một chức danh hoặc cách chia đội cố định. Ở nhóm nhỏ, một người có thể làm cả ingestion, mô hình hóa và phân tích; ở nhóm lớn, trách nhiệm có thể được chia theo miền.

### 3.2. Tư duy sản phẩm dữ liệu

Một bảng không chỉ là kết quả query. Nó là giao diện mà bên khác dựa vào. Cần có tên/định nghĩa trường, grain, ví dụ sử dụng, độ mới, quyền truy cập và cách thông báo thay đổi.

Ví dụ “paid_order_amount” cần nói rõ tính trạng thái hiện tại hay mọi lần thanh toán, nhóm theo ngày tạo hay ngày thanh toán, dùng đơn vị gì và có sửa sau khi đơn bị hủy không.

Một tài liệu chỉ ghi `amount: số tiền` chưa đủ giúp hai nhóm viết cùng metric. dbt giúp gắn mô tả vào mô hình và phụ thuộc, nhưng nội dung hợp đồng phải được viết chính xác.

### 3.3. Áp dụng cách làm phần mềm cho biến đổi

Một thay đổi mô hình có thể được đặt trong phiên bản mã nguồn, review diff, thực thi trên môi trường phát triển, kiểm tra đầu ra rồi triển khai theo quy trình. Metadata và kết quả chạy hỗ trợ truy vết những gì đã được thực hiện.

Kiểm tra pass không tự đồng nghĩa định nghĩa nghiệp vụ đúng. Nếu cả model và test đều lặp cùng một giả định sai, chúng vẫn có thể cùng đạt. Cần expected độc lập, hợp đồng nguồn và đối soát theo các tình huống có ý nghĩa.

Việc tự động hóa giúp lặp lại quy trình; nó không thay trách nhiệm quyết định metric và xử lý ngoại lệ.

## 4. Các thành phần cơ bản của một dự án dbt

### 4.1. Model

Một model SQL mô tả một phép biến đổi tạo ra một relation hoặc được dùng trong phép tính tiếp theo, tùy cách materialize. Tên model, SQL và cấu hình biểu diễn một node trong đồ thị phụ thuộc.

Không nhất thiết mỗi model tương ứng một bảng vật lý riêng. View, table, incremental hoặc cách nội tuyến có vòng đời và chi phí khác nhau. Chọn theo mục đích, khả năng nền tảng và mức kiểm chứng cần thiết.

Một model nên có grain và nhiệm vụ rõ: chuẩn hóa một nguồn, chọn sự kiện chuẩn, dựng trạng thái hiện tại hoặc tính một metric. Chia SQL thành nhiều file không có ý nghĩa nếu ranh giới vẫn không giải thích được.

### 4.2. Source và ref

`source()` tham chiếu tài nguyên nguồn đã khai báo; `ref()` tham chiếu model trong dự án/hệ model theo cơ chế được cấu hình. Chúng giúp dbt biết phụ thuộc thay vì chỉ nhìn những tên bảng được gõ cứng trong SQL.

```sql
SELECT *
FROM {{ source('checkout', 'order_changes') }};
```

```sql
SELECT *
FROM {{ ref('int_orders_current') }};
```

Các biểu thức Jinja này được xử lý trong quá trình biên dịch dự án. Chuỗi SQL chứa chúng chưa phải câu lệnh đã sẵn sàng gửi nguyên văn tới một database không có bước biên dịch đó.

`ref()` giúp giải quyết quan hệ và phụ thuộc theo cấu hình, nhưng không tự kiểm chứng grain, logic version hoặc tính đúng của phép join.

### 4.3. Materialization

Materialization quyết định cách model được hiện thực và cập nhật trên nền tảng đích. Một table hoặc view có hành vi khác incremental model; khả năng và cấu hình cụ thể cần phù hợp adapter.

Incremental materialization không tự phát hiện mọi thay đổi, khử trùng mọi key hoặc xử lý hard delete. Người thiết kế vẫn phải định nghĩa cursor/phạm vi, unique key, nội dung cần thay và hành vi retry/late data.

Một cấu hình tên `unique_key` trong mô hình tăng dần không tự tương đương một unique constraint được database cưỡng chế trong mọi nền tảng. Cần kiểm tra dữ liệu và cơ chế ghi thực tế.

### 4.4. Kiểm tra dữ liệu và tài liệu

Các kiểm tra có thể xác nhận key không null/không trùng, quan hệ tham chiếu, miền trạng thái hoặc một bất biến nghiệp vụ. Một kiểm tra SQL riêng có thể trả các hàng vi phạm để dbt đánh giá theo cấu hình.

Tài liệu và metadata mô tả model, cột, source và quan hệ phụ thuộc. Chúng giúp người dùng tìm đúng mô hình và đánh giá tác động khi logic đổi.

Không coi lineage kỹ thuật là bằng chứng rằng nguồn đã đủ mọi sự kiện hoặc metric đã được phê duyệt. Lineage cho biết quan hệ đã được biểu diễn; nội dung, mức đầy đủ và thẩm quyền vẫn cần kiểm tra.
## 5. Bộ dữ liệu thực hành

Nguồn `checkout` đã được tải vào bảng raw có thể truy cập qua nền tảng dữ liệu. Cấu trúc fixture đã có version số nguyên, amount số và ngày tạo đơn kiểu ngày UTC; status là chuỗi cần chuẩn hóa.

Một hàng raw là một lần giao, không phải một order duy nhất. Event ID ổn định qua retry, version tăng theo order và mỗi thay đổi mang ảnh giá trị thay thế. Mọi amount dùng cùng một đơn vị học tập; không gán loại tiền.

| Delivery | Event | Order | Version | Created date UTC | Status nguồn | Amount |
|---|---|---|---:|---|---|---:|
| r01 | E1 | O1 | 1 | 2026-05-01 | `created` | 100 |
| r02 | E2 | O1 | 2 | 2026-05-01 | `paid` | 120 |
| r03 | E2 | O1 | 2 | 2026-05-01 | `paid` | 120 |
| r04 | E3 | O2 | 1 | 2026-05-01 | `paid` | 80 |
| r05 | E4 | O3 | 1 | 2026-05-02 | ` paid ` | 50 |
| r06 | E5 | O2 | 2 | 2026-05-01 | `cancelled` | 80 |

r03 là lần giao lại cùng E2 và cùng nội dung với r02. E1/E2 là hai trạng thái hợp lệ khác nhau của O1, không được loại một sự kiện chỉ vì cùng order ID ở lớp lịch sử.

Hợp đồng status nguồn cho phép trim hai đầu và đổi chữ ASCII sang hoa, tạo CREATED, PAID, CANCELLED. Không tự dùng quy tắc đó cho các ID nếu miền định danh không cho phép.

### 5.1. Định nghĩa đầu ra nghiệp vụ

Cần tạo:

```text
Current order fact:
    một hàng cho mỗi source/order
    giữ version cao nhất có thẩm quyền và trạng thái thay thế đầy đủ

Metric:
    đếm các order có trạng thái hiện tại PAID
    cộng amount hiện tại của các order đó
    nhóm theo ngày tạo đơn UTC
```

Đây là metric trạng thái hiện tại theo snapshot đã chốt. Nó không tự là số giao dịch thanh toán, doanh thu đã thu hoặc lịch sử mọi lần đơn chuyển PAID.

Nguồn của fixture không có delete, cùng version khác payload hay amount lỗi. Khi nguồn thật có những trường hợp đó, phải mở rộng hợp đồng và kiểm tra tương ứng, không giả định ví dụ đã bao phủ mọi loại CDC.

### 5.2. Đề tự thực hành

Trước khi xem đáp án, tính số delivery, số Event ID duy nhất, số order hiện tại và metric cuối. Xác định điều gì sai nếu lọc PAID trước khi chọn version của từng order.

Sau đó gắn mỗi bước vào model/phụ thuộc, và chọn các kiểm tra có thể phát hiện bản sao, payload xung đột hoặc metric không khớp fact.

## 6. Từ fixture tới đồ thị model

Một thiết kế minh họa:

```mermaid
flowchart LR
    A[source checkout.order_changes] --> B[stg_checkout__order_changes]
    B --> C[int_order_events]
    C --> D[int_orders_current]
    D --> E[fct_orders_current]
    E --> F[mart_paid_orders_by_created_day]
```

Grain của từng model:

| Model | Một hàng là gì? | Trách nhiệm |
|---|---|---|
| Staging | Một delivery nguồn | Tên/kiểu/miền status rõ, giữ metadata nguồn |
| Order events | Một sự kiện logic | Khử lần giao lặp sau kiểm tra nội dung |
| Orders current | Một source/order | Chọn ảnh state mới nhất theo version |
| Current fact | Một source/order theo contract công khai | Trường và định nghĩa ổn định cho consumer |
| Mart theo ngày | Một ngày tạo có đơn PAID | Aggregate theo metric đã công bố |

Không phải mọi dự án đều cần đúng các node này. Có thể gộp một bước đơn giản nếu không cần ranh giới riêng, hoặc giữ model công khai làm view. Điều quan trọng là ý nghĩa các grain không bị đổi ngầm.

### 6.1. Khai báo source minh họa

Một tài liệu YAML của dự án có thể mô tả source đã tồn tại:

```yaml
version: 2

sources:
  - name: checkout
    schema: raw_checkout
    tables:
      - name: order_changes
        description: Các lần giao thay đổi đơn hàng đã được tải từ checkout.
```

Tên schema chỉ là ví dụ. Khi thực hành, cấu hình phải trỏ đúng môi trường và quyền truy cập; không suy từ tên logic source rằng dữ liệu đã được tải, đủ lịch sử hoặc đã có chất lượng.

Source declaration giúp các model dùng `source('checkout', 'order_changes')` thay một đường dẫn hard-code rải rác. Quyền đọc relation nguồn vẫn do nền tảng dữ liệu cưỡng chế.

### 6.2. Staging làm rõ quy ước nguồn

Ví dụ file model `stg_checkout__order_changes.sql`:

```sql
SELECT
    'checkout' AS source_system,
    delivery_id,
    event_id,
    order_id,
    order_version,
    order_created_date,
    UPPER(TRIM(status)) AS order_status,
    amount
FROM {{ source('checkout', 'order_changes') }}
```

Fixture đã có kiểu đúng nên ví dụ không cố minh họa mọi phép parse. Với nguồn thực, cần xử lý lỗi kiểu/ngày/số, giữ raw reference và chính sách công bố. Không cast thất bại thành 0 để làm báo cáo có số.

Staging vẫn có sáu hàng, vì grain là delivery. Nó chưa chọn một order hoặc loại mọi state không PAID.

### 6.3. Khử lần giao cùng sự kiện

Sau khi xác nhận cùng source/Event ID có cùng nội dung nghiệp vụ, model `int_order_events.sql` có thể là:

```sql
WITH ranked_deliveries AS (
    SELECT
        source_system,
        delivery_id,
        event_id,
        order_id,
        order_version,
        order_created_date,
        order_status,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, event_id
            ORDER BY delivery_id
        ) AS delivery_rank
    FROM {{ ref('stg_checkout__order_changes') }}
)
SELECT
    source_system,
    event_id,
    order_id,
    order_version,
    order_created_date,
    order_status,
    amount,
    delivery_id AS representative_delivery_id
FROM ranked_deliveries
WHERE delivery_rank = 1
```

Delivery ID là định danh kỹ thuật duy nhất của fixture, chỉ chọn một lineage đại diện giữa các payload đã biết giống nhau. Nó không có quyền chọn nội dung đúng giữa hai payload khác nhau cùng Event ID.

Kết quả có năm sự kiện logic E1–E5; r03 không làm E2 thành hai sự kiện. Lịch sử E1/E2 của O1 và E3/E5 của O2 vẫn còn ở lớp này.

### 6.4. Chọn trạng thái mới nhất

Model `int_orders_current.sql`:

```sql
WITH ranked_states AS (
    SELECT
        source_system,
        order_id,
        order_version,
        order_created_date,
        order_status,
        amount,
        event_id,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, order_id
            ORDER BY order_version DESC, event_id
        ) AS state_rank
    FROM {{ ref('int_order_events') }}
)
SELECT
    source_system,
    order_id,
    order_version,
    order_created_date,
    order_status,
    amount,
    event_id AS latest_event_id
FROM ranked_states
WHERE state_rank = 1
```

Cần kiểm tra cùng order/version không có nội dung nghiệp vụ xung đột. Tie-breaker Event ID không thay việc kiểm tra đó; fixture hiện không có trường hợp xung đột.

Không đặt `WHERE order_status = 'PAID'` trước ROW_NUMBER. CANCELLED version 2 của O2 phải được xem xét để loại trạng thái PAID cũ khỏi current-state metric.

### 6.5. Giao diện fact và mart

`fct_orders_current` có thể chọn các cột contract từ current-state model, bổ sung mô tả và kiểm tra cần cho người dùng. Nó vẫn giữ trạng thái CANCELLED nếu contract là mọi order hiện tại.

Một mart minh họa:

```sql
SELECT
    order_created_date,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS paid_order_amount
FROM {{ ref('fct_orders_current') }}
WHERE order_status = 'PAID'
GROUP BY order_created_date
```

`ref()` biểu diễn rằng mart phụ thuộc fact, fact phụ thuộc mô hình current state theo cách dự án khai báo. SQL nghiệp vụ vẫn quyết định bảng có giữ CANCELLED đúng và metric dùng ngày nào.

Nếu fact chỉ là projection đơn giản, không cần lưu thêm một bản table để chứng minh nó có contract. Cách materialize và mức ổn định giao diện là hai quyết định có liên quan nhưng khác nhau.

## 7. Tự đối chiếu kết quả và vai trò của từng bước

### 7.1. Trạng thái cuối của order

| Order | Version có thẩm quyền | Status | Amount |
|---|---:|---|---:|
| O1 | 2 | PAID | 120 |
| O2 | 2 | CANCELLED | 80 |
| O3 | 1 | PAID | 50 |

Các lớp có số hàng khác nhau vì grain khác nhau:

```text
6 raw delivery
    -> 6 staging delivery đã chuẩn hóa
    -> 5 sự kiện logic
    -> 3 current order
    -> 2 order thỏa PAID
    -> 2 nhóm ngày có đóng góp
```

Hai order PAID và hai dòng ngày tình cờ có cùng số lượng trong fixture; đó không phải một bất biến chung. Một ngày có thể có nhiều order, hoặc một tập dữ liệu khác chỉ có một ngày.

### 7.2. Metric đúng theo hợp đồng

| Ngày tạo UTC | Paid order count | Paid order amount |
|---|---:|---:|
| 2026-05-01 | 1 | 120 |
| 2026-05-02 | 1 | 50 |

Toàn tập có hai order PAID với amount 170. O2 không tham gia vì trạng thái mới nhất là CANCELLED.

Nếu khử giao lặp nhưng cộng mọi sự kiện PAID trước khi chọn current state, các sự kiện E2/E3/E4 cho tổng 250. Nó bao gồm PAID cũ của O2 và không trả lời cùng metric.

Nếu còn tính cả delivery r03, amount của các hàng PAID thô sau chuẩn hóa là 370. Những phép tính đó có thể chạy không exception nhưng không đúng định nghĩa current-order metric.

### 7.3. dbt hỗ trợ điều gì trong kết quả này?

Dự án biểu diễn các bước trong model có tên, liên kết qua ref/source, cấu hình cách lưu và đặt kiểm tra/tài liệu cùng code. Điều đó giúp review, tái sử dụng và xem tác động khi đổi quy tắc.

Chính hợp đồng source, quy tắc khử trùng, thứ tự chọn version và bộ lọc metric tạo kết quả 170. Chỉ thay đường dẫn bảng bằng `ref()` trong một truy vấn sai không làm phép tính tự đúng.
## 8. Kiểm tra dữ liệu phải gắn với grain và bất biến

### 8.1. Kiểm tra ở đúng lớp

Một raw Event ID lặp không nhất thiết là lỗi nếu raw có grain delivery. Cùng Event ID lặp trong `int_order_events` lại vi phạm cam kết một hàng mỗi sự kiện. Kiểm tra phải đi cùng nghĩa của model.

| Lớp | Điều cần kiểm tra trong ví dụ | Lý do |
|---|---|---|
| Staging | Delivery ID duy nhất; trường bắt buộc hợp lệ; status trong miền đã biết | Phát hiện lỗi cấu trúc và chuyển đổi nguồn |
| Trước khử sự kiện | Cùng source/Event ID có cùng payload nghiệp vụ | Không chọn ngẫu nhiên giữa các nội dung khác nhau |
| Sự kiện chuẩn | Source/Event ID duy nhất | Chặn cùng sự kiện đóng góp hai lần |
| Trước chọn state | Cùng source/order/version không xung đột nội dung | Version bằng nhau phải có một ý nghĩa có thẩm quyền |
| Current fact | Source/order duy nhất; trường contract đủ | Bảo vệ grain người tiêu thụ sử dụng |
| Mart | Count/sum khớp tập current order PAID theo ngày | Bảo vệ định nghĩa metric xuyên lớp |

Không áp kiểm tra order ID duy nhất lên bảng sự kiện trong fixture: O1 và O2 có hai phiên bản hợp lệ. Làm vậy sẽ báo lỗi cho dữ liệu đúng hoặc khiến người viết loại mất lịch sử chỉ để test đạt.

### 8.2. Một kiểm tra SQL trả các trường hợp vi phạm

Một kiểm tra riêng có thể phát hiện cùng Event ID khác payload. Giả định các trường bắt buộc đã được chuẩn hóa và kiểm tra null theo hợp đồng:

```sql
WITH payload_variants AS (
    SELECT
        source_system,
        event_id,
        order_id,
        order_version,
        order_created_date,
        order_status,
        amount
    FROM {{ ref('stg_checkout__order_changes') }}
    GROUP BY
        source_system,
        event_id,
        order_id,
        order_version,
        order_created_date,
        order_status,
        amount
)
SELECT
    source_system,
    event_id,
    COUNT(*) AS payload_variant_count
FROM payload_variants
GROUP BY source_system, event_id
HAVING COUNT(*) > 1
```

Với fixture, query không trả hàng vi phạm. r02/r03 cùng payload nên chỉ tạo một biến thể nội dung, không phải xung đột.

Trong một SQL data test theo mô hình này, các hàng trả về biểu thị những trường hợp cần đánh giá theo cấu hình kiểm tra. Phải xác định mức cảnh báo/lỗi và hành vi workflow tương ứng, không chỉ đặt file test rồi giả định mọi bước công bố tự bị chặn đúng ý.

Bước chọn đại diện chỉ có ý nghĩa khi điều kiện payload nhất quán đã được xác nhận. Một test chạy sau lúc model đã được ghi không tự ngăn mọi consumer đọc output đó trước khi test kết thúc. Cần thiết kế môi trường candidate và cổng công bố nếu yêu cầu không phục vụ dữ liệu chưa đạt kiểm tra.

### 8.3. Kiểm tra expected độc lập cho ví dụ nhỏ

Fixture cho phép đối chiếu trực tiếp:

```text
Current order:
    O1 -> version 2, PAID, amount 120
    O2 -> version 2, CANCELLED, amount 80
    O3 -> version 1, PAID, amount 50

Mart:
    2026-05-01 -> count 1, amount 120
    2026-05-02 -> count 1, amount 50
```

Một phép so theo key/nội dung có thể chỉ ra order sai dù tổng tình cờ khớp. Các expected được tính từ dữ kiện, không lấy output của model rồi dùng nó làm tham chiếu cho chính model đó.

Không cần hard-code số order của fixture thành quy tắc sản xuất. Trong vận hành, thay bằng invariant về key, quan hệ, metric và phạm vi nguồn; giữ fixture nhỏ để kiểm chứng các tình huống có ý nghĩa.

### 8.4. Kiểm tra không thay hợp đồng nguồn

Một model có key duy nhất vẫn có thể thiếu dữ liệu. Một bảng có status hợp lệ vẫn có thể chọn trạng thái cũ. Một tổng khớp toàn kỳ vẫn có thể phân bổ sai ngày.

Cần kết hợp cấu trúc, nội dung, độ mới và đối soát. Nếu ingestion bỏ mất E5 CANCELLED, mọi test chỉ dựa trên những hàng đã có có thể không biết O2 đáng lẽ phải đổi trạng thái. Muốn phát hiện thiếu, cần tiến độ nguồn, expected hoặc một nguồn tham chiếu phù hợp.

Kiểm tra nguồn mới có dữ liệu cũng chưa chứng minh nguồn đã gửi đủ mọi thay đổi. Phân biệt freshness của dữ liệu quan sát được với completeness của tập nghiệp vụ.

## 9. Tài liệu và lineage làm cho model có thể sử dụng

### 9.1. Mô tả grain và metric đủ cụ thể

Một mô tả có ích cho `fct_orders_current` có thể là:

> Mỗi hàng là trạng thái có version cao nhất đã được chấp nhận của một đơn checkout trong phạm vi đầu vào đã xử lý. Amount là giá trị thay thế hiện tại; các đơn CANCELLED vẫn có hàng nhưng không thuộc metric PAID.

Mô tả `paid_order_amount` cần bổ sung ngày nhóm UTC, đơn vị, thời điểm snapshot và chính sách sửa lịch sử. Nếu trạng thái thay đổi sau ngày tạo, metric ngày cũ có thể được tính lại.

Không chỉ ghi mô tả loại “bảng fact order” hoặc “tổng tiền”. Người tiêu thụ cần biết nên join, đếm và lọc như thế nào để không đổi grain.

### 9.2. Đồ thị phụ thuộc hỗ trợ đánh giá thay đổi

Khi sửa `int_orders_current`, nhóm có thể xem các model phụ thuộc đã được khai báo, như fact và mart. Điều này giúp xác định phần cần kiểm tra và trao đổi với consumer.

Lineage chỉ bao phủ những quan hệ đã được biểu diễn hoặc thu thập qua cơ chế tương ứng. Một file SQL ngoài dự án, một người dùng copy bảng hoặc một dashboard gõ tên relation trực tiếp có thể không tự xuất hiện trong cùng đồ thị.

Nếu tên bảng được tạo động mà không khai báo phụ thuộc rõ, hệ thống có thể không hiểu đầy đủ luồng dữ liệu. Cần thiết kế cách tham chiếu và metadata phù hợp, không coi hình DAG là bản đồ tuyệt đối của mọi hoạt động trong tổ chức.

### 9.3. Chủ sở hữu và khả năng giải quyết sự cố

Một model công khai nên có bên chịu trách nhiệm, nơi báo vấn đề và thông tin về phạm vi chất lượng/độ mới. Khi metric PAID đổi, người dùng cần biết đó là cập nhật trạng thái nguồn, một lần sửa logic hay một sự cố.

Có thể liên kết run metadata với snapshot nguồn, version code và kết quả kiểm tra. Không phải mọi thông tin đều phải nằm trong cột của mart; một bảng audit hoặc artifact phù hợp có thể giữ lineage kỹ thuật.

Compiled SQL và kết quả chạy giúp điều tra code đã được xử lý/thực thi theo cấu hình nào. Chúng không tự chứa toàn bộ dữ liệu nguồn hoặc thay một snapshot có thể tái tạo. Cần giữ input/reference version riêng nếu muốn tái lập chính xác kết quả lịch sử.

## 10. Những thành phần hỗ trợ và giới hạn của chúng

### 10.1. Macro và Jinja

Macro giúp tái sử dụng logic biên dịch, chẳng hạn tạo một biểu thức SQL lặp lại hoặc xử lý khác biệt cú pháp có kiểm soát. Jinja trong model được dùng để tạo SQL/configuration theo ngữ cảnh dự án.

Không coi một vòng lặp Jinja là vòng lặp xử lý từng hàng dữ liệu tại warehouse. Thời điểm tạo câu lệnh và thời điểm engine thực thi câu lệnh là hai lớp khác nhau.

Trừu tượng hóa có thể giảm lặp, nhưng một macro quá phức tạp cũng có thể làm người review khó thấy SQL thật sự được tạo ra. Giữ mục đích rõ, tài liệu và khả năng xem compiled output khi cần.

### 10.2. Seed cho dữ liệu nhỏ có kiểm soát

Một dự án có thể giữ các tập dữ liệu nhỏ như bảng ánh xạ được review cùng code và nạp chúng theo cơ chế seed. Cần xác định chủ sở hữu, khóa và ý nghĩa của mapping, giống mọi bảng tham chiếu khác.

Seed không nên được coi là kênh ingestion mặc định cho dữ liệu giao dịch lớn, cập nhật liên tục hoặc chứa bí mật. Việc một file nằm trong repository cũng không tự làm nội dung của nó đúng nghiệp vụ hoặc đủ quyền sử dụng.

Nếu mapping thay đổi làm báo cáo quá khứ đổi, cần version/phạm vi hiệu lực và kế hoạch tính lại phù hợp. Một lần chạy model mới không tự giải thích thay đổi phân loại nếu thiếu lineage.

### 10.3. Snapshot lịch sử quan sát

Một cơ chế snapshot có thể giúp theo dõi các thay đổi trạng thái được quan sát qua các lần thực thi theo cấu hình. Nó không tự thu lại mọi trạng thái trung gian đã biến mất giữa hai lần quan sát.

Cũng cần phân biệt thời gian hệ thống quan sát một thay đổi với thời điểm nghiệp vụ bắt đầu có hiệu lực. Snapshot không tự biến một bảng overwritten hiện tại thành lịch sử nguồn đầy đủ hoặc thay thế CDC trong mọi yêu cầu.

Nếu metric cần delete hoặc một loại sửa cụ thể, phải kiểm tra cách cơ chế snapshot/nguồn được cấu hình xử lý nó. Không suy bảo đảm từ tên gọi snapshot mà bỏ qua hợp đồng dữ liệu.

### 10.4. Cấu hình kết nối và môi trường

Dự án cần một cách xác định target, thông tin kết nối và quyền của workload để làm việc với nền tảng đích. Cấu hình cụ thể phụ thuộc môi trường triển khai và adapter.

Giữ credential ngoài mã nguồn được chia sẻ và cấp quyền phù hợp từng môi trường. Job phát triển không cần mặc định quyền thay mọi bảng sản xuất; quyền đọc raw, ghi candidate và công bố serving có thể được tách theo thiết kế.

Một target dùng schema phát triển riêng giúp review output, nhưng không tự bảo vệ nếu credential vẫn có quyền rộng và code có thể ghi cứng vào production. Kiểm soát quyền tại nền tảng cần cùng phù hợp với quy trình.

## 11. Từ mã nguồn tới kết quả được phát hành

### 11.1. Biên dịch khác thực thi và kiểm tra

Có thể phân biệt ba trách nhiệm:

```text
Biên dịch:
    xử lý logic dự án/Jinja và tạo biểu diễn SQL theo môi trường.

Thực thi model:
    tạo/cập nhật relation theo materialization và adapter.

Kiểm tra dữ liệu:
    đánh giá các điều kiện trên nguồn/model theo phạm vi chọn.
```

Một model biên dịch được chưa chứng minh relation nguồn tồn tại, quyền hợp lệ hoặc số liệu đúng. Một model chạy được chưa chứng minh các kiểm tra dữ liệu đã được thực hiện và đạt.

Trong quy trình thực hành, cần chọn đúng công việc/tài nguyên và thứ tự phù hợp với môi trường. Không coi việc chạy một lệnh riêng lẻ là đã hoàn tất mọi trách nhiệm của một release dữ liệu.

### 11.2. Review một thay đổi theo tác động nghiệp vụ

Một thay đổi từ lọc PAID trước rank sang lọc sau rank không chỉ là dọn SQL. Nó làm O2 không còn thuộc metric khi CANCELLED version mới nhất được tính đúng.

Mô tả thay đổi nên nêu trigger và kết quả trước/sau, phạm vi model/consumer bị ảnh hưởng, kiểm chứng và cách cập nhật lịch sử nếu cần. Nếu bảng incremental đã có dữ liệu sai, sửa code chưa chắc tự sửa mọi hàng cũ mà bộ lọc tăng dần không đọc lại.

Một lần full refresh hoặc backfill có thể cần thiết trong phạm vi đã xác định, nhưng phải tính chi phí, dữ liệu đầu vào, quyền ghi và công bố. Không chạy lại toàn bộ nguồn một cách mặc định chỉ vì một file model thay đổi.

### 11.3. Candidate và cổng công bố

Có thể thực thi phiên bản mới trong schema/snapshot candidate, chạy các kiểm tra có ý nghĩa và so diff với tham chiếu trước khi chuyển consumer sang kết quả mới.

Nếu model được ghi trực tiếp vào relation mà consumer đang đọc, một kiểm tra thất bại sau đó không tự rollback mọi bảng đã thay đổi hoặc mọi lần đọc đã xảy ra. Tính nguyên tử và vòng đời release cần dựa vào khả năng nền tảng và cơ chế triển khai thực tế.

Có thể dùng transaction trong đúng phạm vi được hỗ trợ, chuyển view/tham chiếu snapshot hoặc một giao thức khác. Mục tiêu là biết bản nào đã được kiểm chứng và bản nào người dùng thật sự đang đọc.

### 11.4. Điều phối với ingestion và dữ liệu tham chiếu

Đồ thị model giúp tổ chức phụ thuộc biến đổi. Workflow toàn nền tảng còn có thể phải chờ raw đã đủ phạm vi, dimension/reference đúng version, quota sẵn sàng và các bước công bố sau dbt.

Orchestrator hoặc cơ chế điều phối được chọn cần gắn run với mốc đầu vào và trạng thái từng bước. Giờ job ingestion thành công không tự thay độ mới mart đã phát hành.

Khi retry, giữ danh tính dữ liệu, phạm vi và phụ thuộc cần thiết. Một lookup tham chiếu đã đổi giữa hai attempt có thể làm kết quả khác dù source event không đổi; nếu yêu cầu tái lập, phải chốt bản tham chiếu.
## 12. Phân định trách nhiệm trong một nền tảng dữ liệu

Một ranh giới trách nhiệm có thể được mô tả như sau. Cách chia đội cụ thể tùy tổ chức; điều quan trọng là không có phần việc bị bỏ trống vì mọi bên đều nghĩ một công cụ đã tự xử lý nó.

| Trách nhiệm | Bằng chứng cần có | dbt đóng góp trong phạm vi bài |
|---|---|---|
| Thu nhận thay đổi nguồn | Raw, vị trí nguồn, schema và phạm vi đầy đủ | Tham chiếu dữ liệu đã có; không tự thay connector ingestion |
| Cung cấp nền tảng | Storage/compute, quyền, quota, khả năng commit/restore | Làm việc qua adapter và cấu hình phù hợp |
| Mô hình hóa nghiệp vụ | Grain, khóa, quy tắc version và metric | Biểu diễn logic trong model có phụ thuộc |
| Kiểm chứng dữ liệu | Invariant, expected, kết quả kiểm tra và ngoại lệ | Quản lý/thực thi kiểm tra theo cấu hình |
| Tài liệu và tác động thay đổi | Định nghĩa, chủ sở hữu, lineage và consumer | Gắn metadata, mô tả và phụ thuộc vào dự án |
| Phát hành và vận hành | Candidate đạt, snapshot được công bố, độ mới và xử lý sự cố | Cung cấp kết quả chạy/model; phối hợp với workflow và nền tảng |

Nếu dashboard metric sai, cần tìm lớp bắt đầu sai. Raw đã thiếu bản CANCELLED thì điều tra ingestion; raw đủ mà model chọn PAID cũ thì điều tra quy tắc biến đổi; candidate đúng nhưng consumer đọc bản cũ thì điều tra công bố/phục vụ.

Đưa mọi sự cố vào một nhãn “dbt lỗi” có thể làm nhóm sửa sai chỗ. Ngược lại, một log dbt không có exception cũng không đủ để miễn kiểm tra mô hình, độ phủ nguồn hoặc bản dữ liệu thực sự được tiêu thụ.

### 12.1. Những quyết định cần có người chịu trách nhiệm

Ai xác nhận metric PAID của bài là snapshot trạng thái? Ai quyết định dùng ngày tạo đơn UTC? Ai phân giải cùng order/version khác payload? Ai có quyền phát hành một bản sửa lịch sử?

Các câu hỏi đó cần trách nhiệm và bằng chứng, không chỉ cấu hình công cụ. Analytics Engineering thường đóng vai trò nối chúng vào model, tài liệu và quy trình có thể thực hiện lặp lại.

Một dự án tốt giúp các bên thảo luận trên cùng code và dữ kiện. Nó không loại bỏ nhu cầu phối hợp với chủ nguồn hoặc người dùng metric khi ngữ nghĩa chưa rõ.

### 12.2. Dấu hiệu dự án đang tạo giá trị

Có thể đánh giá qua những hành vi cụ thể: hai mart dùng cùng state chuẩn; một thay đổi có thể truy ra consumer bị ảnh hưởng; một key trùng tạo bằng chứng rõ; một metric được giải thích tới event và raw; một phiên bản mới có thể được kiểm chứng trước khi phát hành.

Không dùng riêng số model, số dòng SQL hoặc số test làm thước đo chất lượng. Một dự án nhiều tầng vẫn có thể nhân fact, còn một mô hình ngắn với grain và kiểm chứng rõ có thể đáp ứng tốt một nhu cầu đơn giản.

## 13. Bài tập củng cố

Sử dụng đúng sáu lần giao trong mục 5. Các tình huống bổ sung là độc lập; không cộng thêm dữ liệu vào expected của fixture.

### Bài 1: Đặt dbt vào kiến trúc

Nguồn có thay đổi đơn hàng trong database ứng dụng; kho dữ liệu chưa có raw. Chỉ khai báo một source trong dự án có đưa được các thay đổi vào kho không? Những trách nhiệm nào phải có trước khi model SQL có thể đọc và biến đổi dữ liệu?

### Bài 2: Grain và kết quả

Ghi số hàng cùng đơn vị ở raw/staging, sự kiện chuẩn, current order và mart của ví dụ. Nêu state cuối của O1/O2/O3 và metric PAID theo từng ngày. Vì sao raw Event ID lặp và current fact order ID lặp không có cùng ý nghĩa?

### Bài 3: Thứ tự chọn trạng thái

Nếu lọc PAID trước khi chọn version của từng order, O2 được nhìn nhận ra sao? Tính amount PAID của các sự kiện đã khử giao lặp nhưng chưa chọn current state, rồi so với metric đúng 170. dbt có tự sửa được thứ tự logic sai này không?

### Bài 4: Source và ref

Phân biệt hai biểu thức `source('checkout', 'order_changes')` và `ref('int_orders_current')`. Việc dùng chúng hỗ trợ phụ thuộc và cấu hình ở đâu? Chúng có tự chứng minh uniqueness, tính đầy đủ của source hoặc ngữ nghĩa metric không?

### Bài 5: Kiểm tra đúng lớp

Một người đặt kiểm tra order ID duy nhất lên bảng `int_order_events`. Vì sao dữ liệu đúng của bài có thể bị báo lỗi? Hãy chọn key thích hợp cho lớp sự kiện và lớp current order, rồi nêu kiểm tra cần có trước khi chọn một hàng cho Event ID lặp.

### Bài 6: Materialization và tính đúng

Một model được đổi thành incremental và cấu hình một unique key. Có thể từ đó kết luận mọi update, delete, dữ liệu muộn và retry đều đã được bảo vệ không? Nêu các quyết định vẫn cần thiết kế ngoài cấu hình materialization.

### Bài 7: Snapshot và lịch sử

Một bảng nguồn overwritten thay ba trạng thái giữa hai lần job snapshot chạy. Có thể mặc định snapshot đã giữ đủ ba trạng thái trung gian không? Thời điểm job quan sát thay đổi có tự là thời điểm nghiệp vụ có hiệu lực không?

### Bài 8: Từ chạy thành công tới công bố

Model đã ghi relation mới nhưng data test phát hiện xung đột. Có thể giả định mọi relation đã thay đều rollback và consumer chưa đọc được dữ liệu mới không? Nếu yêu cầu chỉ phục vụ dữ liệu đã kiểm chứng, cần thiết kế thêm ranh giới nào?

### Bài 9: Analytics Engineering

Người dùng gọi amount 170 là doanh thu thực thu. Theo hợp đồng fixture, cách gọi này đã được chứng minh chưa? Nêu nội dung cần làm rõ với chủ nghiệp vụ và cách thể hiện nó trong mô hình/tài liệu thay vì chỉ đổi tên một cột.

### Bài 10: Cùng code nhưng kết quả khác

Một lần replay dùng bảng phân loại hiện tại đã khác bản trước. Source event không đổi nhưng các nhóm báo cáo đổi. Vì sao chỉ giữ Git commit chưa đủ để tái lập? Những version hoặc mốc dữ liệu nào còn cần giữ theo phép tính thực tế?

## 14. Tự đối chiếu

**Bài 1.** Source declaration không tự thực hiện ingestion. Cần một đường thu thập/tải bền vững, dữ liệu/schema có thể truy cập, quyền đúng và hợp đồng về nguồn/phạm vi. Sau đó dbt có thể tham chiếu và tổ chức các phép biến đổi trên nền tảng đích theo cấu hình phù hợp.

**Bài 2.** Có sáu delivery ở raw/staging, năm sự kiện chuẩn, ba current order và hai dòng nhóm ngày. O1 v2 PAID/120; O2 v2 CANCELLED/80; O3 v1 PAID/50. Metric ngày 01-05 count 1/sum 120, ngày 02-05 count 1/sum 50. Raw cho phép nhiều lần giao cùng sự kiện; current fact đã cam kết một state mỗi order nên key lặp ở đó vi phạm grain.

**Bài 3.** O2 có thể bị giữ PAID version 1 vì CANCELLED version 2 đã bị loại trước rank. Cộng các sự kiện PAID chuẩn E2/E3/E4 cho 250, khác 170 của trạng thái hiện tại. Công cụ thực thi logic được viết; cần sửa mô hình và kiểm chứng định nghĩa, không chỉ chuyển SQL vào dự án.

**Bài 4.** Source trỏ tới tài nguyên nguồn đã khai báo, còn ref trỏ tới model theo cơ chế giải quyết quan hệ/phụ thuộc của dự án. Chúng giảm tên relation gõ cứng và giúp thể hiện DAG theo cấu hình. Chúng không tự chứng minh key duy nhất, nguồn đủ hoặc metric đúng; các điều đó cần hợp đồng và kiểm tra riêng.

**Bài 5.** O1 và O2 có hai sự kiện phiên bản khác nhau hợp lệ nên order ID lặp ở lớp sự kiện. Key sự kiện là source/Event ID; key current state là source/order ID. Trước khử giao lặp cần xác nhận cùng Event ID có cùng nội dung nghiệp vụ, không chọn một payload bằng delivery ID nếu có xung đột.

**Bài 6.** Không. Cần thiết kế cách phát hiện thay đổi, biên đọc, version/key, cập nhật/xóa, phạm vi nhóm bị ảnh hưởng, xử lý dữ liệu muộn và ranh giới sink/checkpoint hoặc retry. Unique-key configuration không tự là unique constraint trên mọi hệ và không tự làm payload xung đột trở nên hợp lệ.

**Bài 7.** Không mặc định giữ đủ các trạng thái không được quan sát. Cơ chế snapshot theo lần chạy không tự thay log đầy đủ mọi thay đổi. Thời gian quan sát và hiệu lực nghiệp vụ khác nhau; nếu cần cả hai phải có dữ kiện và mô hình temporal tương ứng.

**Bài 8.** Không. Hành vi transaction/rollback và thời điểm consumer nhìn thấy relation phụ thuộc nền tảng và quy trình. Cần candidate, kiểm tra và giao thức công bố/snapshot hoặc ranh giới tương đương để biết dữ liệu nào được phép phục vụ. Test chạy sau ghi không tự thu hồi mọi lần đọc đã xảy ra.

**Bài 9.** Chưa được chứng minh. Số 170 là amount hiện tại của hai order có state PAID theo snapshot và ngày tạo UTC. Cần làm rõ giao dịch thanh toán, thu tiền, hủy/hoàn, đơn vị và kỳ báo cáo nếu muốn metric doanh thu thực thu. Ghi grain, điều kiện và tên metric phản ánh hợp đồng thật, rồi hiện thực/kiểm chứng theo dữ kiện cần thiết.

**Bài 10.** Git commit chỉ cố định code, chưa cố định mọi đầu vào/phụ thuộc. Cần snapshot hoặc vị trí nguồn, version bảng tham chiếu/dimension, cấu hình, timezone/đơn vị và metadata môi trường ảnh hưởng kết quả. Run/attempt lineage hỗ trợ truy vết nhưng không tự thay việc giữ nội dung có thể đọc lại.

## 15. Bản thiết kế khởi đầu cho dự án biến đổi

Một dự án nhỏ có thể bắt đầu bằng một source đã hiểu rõ và một metric có người sử dụng cụ thể. Trước khi mở rộng, nên viết được các quyết định sau:

```text
Nguồn:
    dữ liệu nào đã được tải, grain delivery/event và phạm vi đầy đủ
    schema, namespace, version và lịch sử cần giữ

Mô hình:
    staging chuẩn hóa nguồn
    intermediate tạo sự kiện/state có thẩm quyền
    fact/mart cung cấp giao diện và metric được định nghĩa

Phụ thuộc:
    source/ref được dùng có chủ đích
    dữ liệu tham chiếu và môi trường được quản lý theo hợp đồng

Chất lượng:
    key, payload nhất quán, version, cardinality và đối soát metric
    lỗi nào chặn công bố, lỗi nào được giữ để xử lý tiếp

Vận hành:
    target/quyền phù hợp, candidate và giao thức phát hành
    input coverage, logic version, kết quả kiểm tra và lineage
    cách xử lý late data, replay và thay đổi lịch sử
```

Trong fixture, dbt giúp biểu diễn đường đi từ source qua các model có grain rõ, kiểm tra và tài liệu. Việc loại một delivery E2 lặp, giữ CANCELLED mới của O2 và nhóm đúng ngày tạo làm metric hội tụ về 170. Các quyết định đó trở thành code và hợp đồng có thể review, thay vì nằm rải rác trong những truy vấn dashboard.

Vai trò cốt lõi của dbt trong Analytics Engineering là giúp đội ngũ phát triển và duy trì lớp biến đổi như một hệ thống có cấu trúc. Giá trị của hệ thống được thể hiện ở dữ liệu mà người dùng có thể hiểu, kiểm chứng và truy vết, cùng khả năng thay đổi mô hình mà vẫn kiểm soát ý nghĩa nghiệp vụ.