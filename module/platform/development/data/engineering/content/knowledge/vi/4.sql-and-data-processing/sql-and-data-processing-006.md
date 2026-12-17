# Xây dựng biến đổi xác định, có thể kiểm thử và tái chạy

Một lần chạy pipeline bị gián đoạn không nên buộc người vận hành đoán dữ liệu nào đã được cộng vào báo cáo. Một thay đổi logic cũng không nên khiến nhóm mất khả năng giải thích kết quả của lần công bố trước. Muốn đạt được điều đó, cần thiết kế rõ đầu vào, tham số, logic và cách ghi đầu ra.

Trong Data Engineering, các nguyên tắc này áp dụng cho phép biến đổi trong kho dữ liệu hoặc lakehouse, cho luồng theo lô và những phần xử lý có trạng thái của luồng thời gian thực. dbt có thể giúp quản lý mô hình, phụ thuộc và kiểm tra; Spark có thể thực hiện tính toán phân tán; bộ điều phối và các thực hành DataOps quản lý vòng đời thực thi. Khả năng tái chạy phải được thiết kế xuyên qua các thành phần đó.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt tính xác định, tính idempotent và khả năng tái hiện kết quả.
- Nhận diện những phụ thuộc khiến cùng một truy vấn có thể cho kết quả khác.
- Xây phép biến đổi có tham số, mức chi tiết và thứ tự phiên bản rõ ràng.
- Thiết kế kiểm tra đầu vào, giá trị kỳ vọng và các thuộc tính quan trọng.
- Chọn cơ chế ghi phù hợp để thử lại không cộng lặp hoặc để lại đầu ra dở dang.
- Xử lý dữ liệu đến trễ, chạy lại và nạp bù mà không đánh đồng các mục đích này.

## 2. Ba khái niệm liên quan nhưng không đồng nghĩa

### 2.1. Tính xác định — determinism

Một phép biến đổi xác định tạo cùng kết quả có nghĩa khi nhận cùng đầu vào, tham số và môi trường ngữ nghĩa liên quan.

Có thể mô tả:

```text
Kết quả = f(
    phiên bản đầu vào,
    tham số nghiệp vụ,
    phiên bản logic,
    cấu hình và phụ thuộc có ảnh hưởng
)
```

Kết quả của một bảng SQL là một tập hoặc đa tập dòng theo nghĩa của phép biến đổi. Nếu không có `ORDER BY` khi đọc, thứ tự trình bày dòng không được bảo đảm. Thứ tự hiển thị thay đổi không tự chứng minh giá trị dữ liệu đã thay đổi.

Nếu yêu cầu là tạo tệp có thứ tự ổn định, cần chỉ định khóa sắp xếp đủ rõ. Nếu cần so kết quả theo giá trị, nên đối chiếu bằng khóa và cột thay vì dựa vào vị trí dòng ngẫu nhiên.

### 2.2. Tính idempotent

Một thao tác ghi là **idempotent** trong phạm vi đã định nghĩa nếu áp dụng lại cùng thao tác không tạo thêm hiệu ứng ngoài kết quả của lần áp dụng đầu tiên.

```text
Áp dụng một lần → trạng thái đích S
Áp dụng lại cùng dữ liệu và cùng phạm vi → vẫn là trạng thái S
```

Ví dụ:

- Thay thế toàn bộ kết quả của một ngày bằng kết quả đã tính và kiểm tra có thể idempotent nếu cơ chế công bố phù hợp.
- Hợp nhất theo khóa duy nhất với điều kiện phiên bản rõ có thể idempotent trong phạm vi thiết kế.
- `INSERT` nối tiếp cùng một tập dòng vào bảng không có chống trùng thường không idempotent.
- `amount = amount + incoming_amount` sẽ cộng lại khi thông điệp được thử lại, trừ khi có cơ chế xác định và ngăn áp dụng trùng.

Một hàm tính toán xác định nhưng ghi bằng phép cộng lặp vẫn có thể tạo đầu ra sai. Ngược lại, ghi đè cùng khóa không tự làm logic tính toán xác định nếu giá trị phụ thuộc thời điểm hiện tại.

### 2.3. Khả năng tái hiện — reproducibility

Để tái hiện một kết quả cũ, cần còn đầu vào và các điều kiện đã tạo ra nó: snapshot, phiên bản mã, tham số, dữ liệu tham chiếu và cấu hình liên quan.

Một phép biến đổi xác định vẫn không tái hiện được nếu bảng nguồn đã bị cập nhật và không còn lịch sử. Một bảng có tính năng lưu phiên bản cũng không bảo đảm tái hiện mãi: phiên bản có thể hết thời hạn lưu hoặc đã được dọn theo chính sách.

Ba mục tiêu cần được xem xét riêng: tính đúng của phép tính, an toàn khi thử lại và khả năng giải thích hoặc tạo lại kết quả trước đó.

## 3. Những nguồn gây không xác định thường gặp

| Nguồn phụ thuộc | Vấn đề có thể xảy ra | Hướng kiểm soát |
|---|---|---|
| Thời gian hiện tại | Nạp bù hôm nay chọn phạm vi khác hôm qua | Truyền mốc đánh giá và phạm vi như tham số |
| Thứ tự không đầy đủ | Chọn bản ghi đầu/cuối thay đổi giữa các lần chạy | Dùng thứ tự nguồn rõ; phát hiện xung đột |
| Dữ liệu nguồn thay đổi | Cùng câu SQL đọc hai trạng thái khác nhau | Snapshot hoặc phạm vi nguồn có tiến độ được xác nhận |
| Dữ liệu tham chiếu hiện tại | Chạy lại lịch sử dùng bảng phân loại mới | Quy định dùng hiện tại hay phiên bản có hiệu lực |
| Múi giờ và parse mặc định | Cùng timestamp được hiểu thành ngày khác | Chỉ định kiểu, múi giờ, đơn vị và quy tắc parse |
| Số ngẫu nhiên hoặc ID sinh mới | Khóa thay đổi sau mỗi lần chạy | Dùng khóa nghiệp vụ hoặc cơ chế định danh ổn định phù hợp |
| Dịch vụ bên ngoài | API trả trạng thái khác mà không lưu phiên bản | Tách lấy dữ liệu và tính toán; giữ đầu vào cần thiết theo chính sách |
| Phép cộng số thực | Thứ tự xử lý phân tán có thể tạo sai khác làm tròn | Chọn kiểu số và sai số chấp nhận theo nghiệp vụ |
| Cấu hình hoặc thư viện | Hành vi parse, sort hoặc tính toán thay đổi | Phiên bản hóa các phụ thuộc quan trọng |

Không phải mọi hệ thống đều cần kết quả giống từng byte. Một số bài toán phân tích số thực chấp nhận sai số nhỏ được định nghĩa; chỉ số tài chính thường cần quy tắc thập phân và làm tròn cụ thể. Mức yêu cầu phải có chủ sở hữu và bằng chứng, thay vì dùng một ngưỡng tùy tiện để bỏ qua sai khác.

### 3.1. Không sửa thiếu thứ tự bằng cách chọn ngẫu nhiên một dòng

```sql
ROW_NUMBER() OVER (
    PARTITION BY order_id
    ORDER BY updated_at DESC
)
```

Nếu hai dòng của một đơn có cùng `updated_at` nhưng giá trị khác nhau, thứ tự chưa đủ để quyết định đúng phiên bản. Thêm một mã ngẫu nhiên vào `ORDER BY` có thể làm lựa chọn ổn định hơn về kỹ thuật nhưng không chứng minh lựa chọn đúng nghiệp vụ.

Cần có số thứ tự thay đổi, phiên bản hoặc quy tắc có nghĩa được nguồn xác nhận. Nếu một phiên bản đáng lẽ duy nhất lại có hai payload xung đột, nên phát hiện và xử lý xung đột thay vì âm thầm giữ một bên.

## 4. Tách phép tính khỏi tác động ghi

Một thiết kế dễ kiểm tra thường có các bước:

```mermaid
flowchart LR
    A[Đầu vào có phạm vi rõ] --> B[Kiểm tra hợp đồng đầu vào]
    B --> C[Biến đổi theo tham số]
    C --> D[Đầu ra ứng viên]
    D --> E[Kiểm tra trước công bố]
    E --> F[Ghi và công bố nhất quán]
    F --> G[Metadata và đối soát]
```

Đầu ra ứng viên có thể là bảng tạm, bảng phiên bản mới hoặc một tập dữ liệu trong vùng staging. Nó cho phép kiểm tra trước khi thay thế dữ liệu đang phục vụ.

Không phải mọi trường hợp đều cần một bảng vật lý cho mỗi bước. Điều quan trọng là có ranh giới logic, biết đầu vào và kiểm tra được kết quả trước tác động quan trọng. Một CTE có thể giúp biểu đạt nhưng không tự tạo snapshot vật lý hay giao dịch công bố.

Tách gửi thông báo, ghi hệ thống ngoài hoặc cập nhật trạng thái nghiệp vụ khỏi phần tính lại cũng giúp tránh lặp hành động khi replay. Tái tính dữ liệu không đồng nghĩa được gửi lại mọi thông báo cũ.

## 5. Ví dụ xuyên suốt: trạng thái đơn tại mốc chốt

### 5.1. Yêu cầu và ngữ nghĩa

Bài toán cần tổng giá trị đặt hàng của các đơn `paid` theo ngày tạo đơn tại `Asia/Ho_Chi_Minh`. Trạng thái sử dụng là phiên bản nguồn mới nhất trong phần dữ liệu được nền tảng tiếp nhận trước mốc chốt.

Quy tắc học tập:

- `event_id` định danh một sự kiện. Nguồn có thể gửi lại cùng sự kiện.
- `source_version` tăng theo từng đơn và xác định thứ tự phiên bản của đơn đó.
- Cùng `event_id` phải có cùng payload nghiệp vụ. Cùng đơn và cùng phiên bản không được có payload xung đột.
- `ordered_at` là thời điểm tạo đơn, không đổi giữa các phiên bản trong bài.
- `ingested_at` là thời điểm nền tảng nhận dòng. Chỉ lấy dòng có `ingested_at < cutoff_at`.
- Một bản cập nhật trạng thái đến sau ngày tạo vẫn có thể ảnh hưởng kết quả theo ngày tạo nếu nằm trước mốc chốt.
- Tiền tính bằng VND, kiểu thập phân; trong fixture các giá trị đều đã biết và không âm.

Tên chỉ số trong bài là giá trị đặt hàng của đơn `paid` theo trạng thái tại mốc chốt, không phải doanh thu kế toán. Ví dụ không bao gồm hoàn tiền, thuế hoặc quy tắc ghi nhận kế toán.

### 5.2. Fixture đầu vào

Các ví dụ SQL dùng **PostgreSQL**. Fixture được khai báo bằng bảng tạm trong phiên học tập; không thao tác bảng sản xuất. Engine khác cần điều chỉnh kiểu thời gian, cú pháp giao dịch và cơ chế công bố.

```sql
CREATE TEMP TABLE input_snapshot (
    event_id VARCHAR(30) NOT NULL,
    order_id INTEGER NOT NULL,
    source_version INTEGER NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL,
    amount_vnd DECIMAL(18, 0) NOT NULL
);

INSERT INTO input_snapshot VALUES
    ('e101v1', 101, 1,
     TIMESTAMPTZ '2025-05-01 00:00:00+00',
     TIMESTAMPTZ '2025-05-01 00:01:00+00', 'paid', 100000),
    ('e101v2', 101, 2,
     TIMESTAMPTZ '2025-05-01 00:00:00+00',
     TIMESTAMPTZ '2025-05-02 01:00:00+00', 'canceled', 100000),
    ('e102v1', 102, 1,
     TIMESTAMPTZ '2025-05-01 02:00:00+00',
     TIMESTAMPTZ '2025-05-01 02:01:00+00', 'paid', 200000),
    ('e102v1', 102, 1,
     TIMESTAMPTZ '2025-05-01 02:00:00+00',
     TIMESTAMPTZ '2025-05-01 02:02:00+00', 'paid', 200000),
    ('e103v1', 103, 1,
     TIMESTAMPTZ '2025-05-01 03:00:00+00',
     TIMESTAMPTZ '2025-05-02 03:30:00+00', 'paid', 80000),
    ('e104v1', 104, 1,
     TIMESTAMPTZ '2025-05-01 04:00:00+00',
     TIMESTAMPTZ '2025-05-01 04:01:00+00', 'paid', 50000);
```

Có sáu dòng nhận, nhưng chỉ năm sự kiện khác nhau vì `e102v1` được gửi lại. Đơn 101 có hai phiên bản. Sự kiện của đơn 103 đến sau mốc chốt đầu tiên trong ví dụ.

Tên `input_snapshot` ở đây là fixture cố định. Trong dự án thực, cần một snapshot hoặc cơ chế đọc nhất quán thực sự; đặt tên một truy vấn là “snapshot” không làm dữ liệu nguồn ngừng thay đổi.

## 6. Kiểm tra hợp đồng trước khi chọn phiên bản

### 6.1. Phát hiện cùng event_id nhưng khác payload

```sql
SELECT event_id
FROM input_snapshot
WHERE ingested_at < TIMESTAMPTZ '2025-05-02 03:00:00+00'
GROUP BY event_id
HAVING COUNT(DISTINCT ROW(
    order_id, source_version, ordered_at, status, amount_vnd
)) > 1;
```

Với fixture, truy vấn trả không dòng nào. Thời điểm nhận có thể khác nhau do gửi lại, nên không nằm trong payload nghiệp vụ dùng để phát hiện xung đột ở ví dụ này.

### 6.2. Phát hiện cùng đơn và phiên bản nhưng khác trạng thái hoặc giá trị

```sql
SELECT order_id, source_version
FROM input_snapshot
WHERE ingested_at < TIMESTAMPTZ '2025-05-02 03:00:00+00'
GROUP BY order_id, source_version
HAVING COUNT(DISTINCT ROW(
    ordered_at, status, amount_vnd
)) > 1;
```

Truy vấn này cũng phải trả không dòng. Cần thêm kiểm tra `ordered_at` nhất quán giữa các phiên bản của cùng đơn theo hợp đồng bài:

```sql
SELECT order_id
FROM input_snapshot
WHERE ingested_at < TIMESTAMPTZ '2025-05-02 03:00:00+00'
GROUP BY order_id
HAVING COUNT(DISTINCT ordered_at) > 1;
```

Trong triển khai, kết quả vi phạm phải đi vào cổng kiểm tra có hành vi rõ ràng: chặn công bố, cách ly phạm vi hoặc xử lý theo chính sách được chấp nhận. Chỉ chạy một câu `SELECT` kiểm tra rồi bỏ qua kết quả không bảo vệ đầu ra.

Các kiểm tra cần đọc cùng phiên bản đầu vào với bước biến đổi. Nếu kiểm tra xong rồi nguồn thay đổi trước lúc biến đổi, kết quả kiểm tra cũ có thể không còn chứng minh điều kiện đầu vào đang dùng.

## 7. Phép biến đổi có tham số và đầu ra rõ ràng

### 7.1. Tính bảng ứng viên

Sau khi các kiểm tra đầu vào bắt buộc đạt, phép tính sau tạo một dòng cho ngày báo cáo. Hai mốc ngày được xác định theo múi giờ nghiệp vụ, còn mốc chốt là instant riêng biệt.

```sql
CREATE TEMP TABLE candidate_daily AS
WITH params AS (
    SELECT
        DATE '2025-05-01' AS report_date,
        TIMESTAMPTZ '2025-05-02 03:00:00+00' AS cutoff_at,
        TIMESTAMP '2025-05-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS day_start_at,
        TIMESTAMP '2025-05-02 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS day_end_at
),
eligible AS (
    SELECT s.*
    FROM input_snapshot AS s
    CROSS JOIN params AS p
    WHERE s.ingested_at < p.cutoff_at
),
versions AS (
    SELECT
        order_id,
        source_version,
        ordered_at,
        status,
        amount_vnd
    FROM eligible
    GROUP BY
        order_id, source_version, ordered_at, status, amount_vnd
),
ranked AS (
    SELECT
        v.*,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY source_version DESC
        ) AS version_rank
    FROM versions AS v
),
report_orders AS (
    SELECT r.*
    FROM ranked AS r
    CROSS JOIN params AS p
    WHERE r.version_rank = 1
      AND r.ordered_at >= p.day_start_at
      AND r.ordered_at <  p.day_end_at
)
SELECT
    p.report_date,
    p.cutoff_at,
    COUNT(r.order_id) AS order_count,
    COALESCE(SUM(
        CASE WHEN r.status = 'paid' THEN 1 ELSE 0 END
    ), 0) AS paid_order_count,
    COALESCE(SUM(
        CASE WHEN r.status = 'canceled' THEN 1 ELSE 0 END
    ), 0) AS canceled_order_count,
    COALESCE(SUM(
        CASE WHEN r.status = 'paid' THEN r.amount_vnd ELSE 0 END
    ), 0) AS paid_order_amount_vnd
FROM params AS p
LEFT JOIN report_orders AS r ON TRUE
GROUP BY p.report_date, p.cutoff_at;
```

`versions` gộp các payload giống nhau của cùng phiên bản. Nó không thay thế kiểm tra xung đột: nếu cùng phiên bản có hai payload khác nhau, cả hai vẫn còn và bước xếp hạng không được phép chọn tùy ý. Vì vậy cổng kiểm tra ở phần trước là điều kiện của phép tính.

`LEFT JOIN ... ON TRUE` với `params` một dòng giúp ngày không có đơn vẫn tạo một dòng chỉ số 0 theo quy ước bài. `COUNT(r.order_id)` đếm đơn thật, không đếm dòng được giữ từ phía tham số.

### 7.2. Kết quả kỳ vọng

Với mốc chốt `2025-05-02 03:00:00+00`:

| Ngày báo cáo | Số đơn đã biết | Đơn paid | Đơn canceled | Giá trị đơn paid |
|---|---:|---:|---:|---:|
| 2025-05-01 | 3 | 2 | 1 | 250.000 VND |

Giải thích:

- Đơn 101 chọn phiên bản 2 là `canceled`.
- Đơn 102 chỉ được tính một lần dù nhận cùng sự kiện hai lần.
- Đơn 104 đóng góp 50.000 VND.
- Đơn 103 chưa được nhận trước mốc chốt nên chưa thuộc phần dữ liệu đã biết.

250.000 là kết quả đúng trong phạm vi đầu vào và mốc chốt này. Nó không chứng minh đã thu đủ mọi đơn của ngày từ hệ thống nguồn. Muốn công bố mức đầy đủ, cần đối soát hoặc cơ chế xác nhận nguồn riêng.

### 7.3. Đổi mốc chốt là đổi yêu cầu đầu vào

Nếu giữ logic và fixture, đổi `cutoff_at` sang `2025-05-02 04:00:00+00`, đơn 103 được tính. Kết quả mới có 4 đơn, 3 đơn `paid`, 1 đơn `canceled`, tổng giá trị `paid` là **330.000 VND**.

Hai kết quả khác nhau không chứng minh phép biến đổi không xác định, vì tham số đã thay đổi. Cần phân biệt:

- **Tái hiện:** tạo lại kết quả tại mốc chốt cũ.
- **Điều chỉnh:** dùng dữ liệu biết muộn hơn để sửa kết quả của cùng ngày nghiệp vụ.
- **Tính lại với logic mới:** chủ đích áp quy tắc mới cho dữ liệu lịch sử.

Mỗi hoạt động cần lưu mục đích và phiên bản để người sử dụng hiểu vì sao kết quả đổi.

## 8. Thiết kế kiểm thử theo rủi ro và ngữ nghĩa

### 8.1. Kiểm tra giá trị kỳ vọng

Fixture nhỏ giúp đối chiếu được bằng tay. Với ví dụ, kiểm tra trực tiếp ngày, mốc chốt, số đơn và tổng tiền kỳ vọng. Các trường hợp nên bao gồm đúng ranh giới thời gian, nhiều phiên bản, bản sao và dữ liệu đến trễ.

Không nên chỉ chép lại cùng công thức SQL vào một truy vấn “kiểm tra”: cả hai có thể cùng mắc một lỗi. Giá trị kỳ vọng cần được suy ra độc lập từ dữ kiện và quy tắc.

### 8.2. Kiểm tra thuộc tính

Một số thuộc tính có thể kiểm tra trên nhiều bộ dữ liệu:

| Thuộc tính | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| Không phụ thuộc thứ tự nhận khi phiên bản nguồn không đổi | Đổi thứ tự vật lý các dòng | Đầu ra nghiệp vụ không đổi |
| Chống bản sao đúng phạm vi | Thêm bản gửi lại cùng payload trước mốc chốt | Chỉ số không tăng |
| Chọn phiên bản theo nguồn | Đưa phiên bản cũ đến sau phiên bản mới | Phiên bản cũ không ghi đè phiên bản mới |
| Giữ ranh giới thời gian | Thêm dòng đúng `cutoff_at` | Không thuộc phạm vi `< cutoff_at` |
| Phát hiện xung đột | Thêm payload khác cho cùng phiên bản | Cổng kiểm tra không đạt; không chọn tùy ý |
| Không thay đổi phạm vi khác | Công bố lại một ngày | Ngày khác không bị sửa |
| Idempotency khi ghi | Áp dụng lại cùng ứng viên | Không thêm dòng hoặc cộng lại số liệu |

Tính idempotent cần được kiểm tra ở bước ghi, không chỉ bằng việc hai câu `SELECT` cho cùng kết quả.

### 8.3. Kiểm tra tích hợp và lỗi giữa chừng

Cần kiểm chứng với đích thật trong môi trường phù hợp:

- Lỗi sau ghi nhưng trước xác nhận tiến độ.
- Lỗi sau xóa phạm vi cũ nhưng trước thêm phạm vi mới.
- Hai lần chạy cùng phạm vi diễn ra đồng thời.
- Một lần nạp bù cũ hoàn tất sau lần công bố mới.
- Kiểu thời gian, độ chính xác hoặc số tiền thay đổi qua kết nối.

Mục tiêu là xác định trạng thái người đọc và người vận hành nhìn thấy sau lỗi. Khởi động lại được không đủ nếu dữ liệu bị thiếu hoặc cộng lặp.

### 8.4. Kiểm tra quan hệ và hợp đồng đầu ra

Một dòng/ngày cần khóa ngày duy nhất theo phạm vi sản phẩm. Nếu thêm vùng hoặc kênh, khóa đầu ra phải bao gồm những chiều đó. Với bảng lịch sử nhiều lần chốt, khóa có thể gồm ngày, mốc chốt hoặc phiên bản; không dùng khóa của bảng hiện tại cho một bảng lịch sử mà không xem lại.

Các kiểm tra nên gắn với hợp đồng công bố: kiểu, mức chi tiết, miền trạng thái, giá trị thiếu, đối soát và dữ liệu chưa liên kết. Một số lượng kiểm tra lớn nhưng chỉ kiểm tra điều hiển nhiên không thay thế được một kiểm tra quan trọng về mức chi tiết.

## 9. Ghi đầu ra để tái chạy an toàn

### 9.1. Thay thế một phạm vi hữu hạn

Nếu đầu ra là bảng hiện tại một dòng/ngày, có thể thay thế ngày đã tính. Ví dụ PostgreSQL dưới đây giả định bảng đích đã tồn tại, ứng viên đã được kiểm tra và chỉ một bên được quyền công bố phạm vi đó tại thời điểm thực hiện.

```sql
BEGIN;

DELETE FROM daily_order_metrics
WHERE report_date = DATE '2025-05-01';

INSERT INTO daily_order_metrics (
    report_date,
    cutoff_at,
    order_count,
    paid_order_count,
    canceled_order_count,
    paid_order_amount_vnd
)
SELECT
    report_date,
    cutoff_at,
    order_count,
    paid_order_count,
    canceled_order_count,
    paid_order_amount_vnd
FROM candidate_daily
WHERE report_date = DATE '2025-05-01';

COMMIT;
```

Với cơ chế giao dịch phù hợp, hai thao tác cùng thành công hoặc cùng bị hủy, tránh công bố một phạm vi chỉ mới bị xóa. Cần khóa duy nhất và chính sách điều phối hoặc khóa phù hợp để xử lý các lần chạy đồng thời. Giao dịch không tự giải quyết mọi tranh chấp giữa hai phiên bản muốn công bố cùng ngày.

Thực thi lại cùng ứng viên thay thế cùng phạm vi, không cộng thêm. Tuy nhiên, một lần chạy với mốc chốt cũ không được ghi đè kết quả mới nếu chính sách chỉ cho phép mốc chốt tiến lên. Cần kiểm tra phiên bản công bố hoặc cơ chế điều phối tương ứng.

### 9.2. Hợp nhất theo khóa và phiên bản

Với bảng trạng thái mới nhất, có thể hợp nhất bằng khóa đơn và chỉ chấp nhận phiên bản nguồn mới hơn. Cần xử lý trường hợp cùng phiên bản nhưng payload khác như xung đột, không chỉ cập nhật tùy ý.

Nguồn hợp nhất phải có không quá một dòng ứng viên cho mỗi khóa theo quy tắc đích. Một lệnh `MERGE` hoặc `UPSERT` không tự giải quyết mọi bản sao, trạng thái đến sai thứ tự hoặc thiếu tín hiệu xóa.

Ngoài ra, hợp nhất chỉ các dòng đang có trong ứng viên không tự xóa dòng đích không còn thuộc phạm vi. Nếu cần phản ánh xóa hoặc thay thế toàn phạm vi, phải có semantics và thao tác tương ứng.

### 9.3. Ghi nối tiếp với sổ sự kiện

Một bảng sự kiện thêm nối tiếp có thể dùng định danh sự kiện hoặc cơ chế giao dịch để ngăn ghi trùng trong phạm vi thiết kế. Cần xác định định danh có ổn định, phạm vi duy nhất và thời hạn giữ thông tin chống trùng.

Nếu một sự kiện đã ghi nhưng bước xác nhận lỗi, lần thử lại cần nhận ra nó đã được áp dụng. Nhãn “exactly once” của một engine chỉ có ý nghĩa trong phạm vi bảo đảm của nguồn, trạng thái và đích liên quan; tác động ngoài phạm vi đó vẫn cần thiết kế riêng.

### 9.4. Lakehouse và công bố bảng

Trên lakehouse, định dạng bảng và engine có thể hỗ trợ commit, snapshot hoặc thay thế phạm vi. Cần dùng giao diện được hỗ trợ và kiểm tra phạm vi giao dịch. Xóa trực tiếp một thư mục tệp rồi ghi lại không tự tạo công bố nguyên tử ở cấp bảng.

Giao dịch một bảng không mặc nhiên bảo đảm nhiều bảng báo cáo được chuyển phiên bản đồng thời. Khi đầu ra gồm nhiều bảng liên quan, có thể cần mốc công bố chung, lớp view hoặc quy trình kiểm chứng và chuyển phiên bản phù hợp.

## 10. Tham số, metadata và điều phối

### 10.1. Hợp đồng thực thi

Một lần chạy nên nhận các tham số nghiệp vụ rõ ràng:

```text
report_date
business_timezone
day_start_at
day_end_at
cutoff_at
input_snapshot_id
logic_version
```

Không nhất thiết truyền đồng thời mọi trường nếu có thể suy ra nhất quán từ một nguồn cấu hình, nhưng cần kiểm tra chúng không mâu thuẫn. Ví dụ, ranh giới instant phải tương ứng ngày và múi giờ đã công bố.

Mã lần chạy phục vụ theo dõi không nên tự tham gia khóa nghiệp vụ nếu mỗi lần thử lại sinh một mã mới. Nếu dùng nó làm khóa chống trùng duy nhất, hai lần thử cùng dữ liệu có thể bị hiểu thành hai kết quả độc lập.

### 10.2. Bằng chứng để giải thích kết quả

Metadata hữu ích gồm phạm vi nguồn, phiên bản schema, mốc chốt, phiên bản logic, kiểm tra, thời điểm công bố và trạng thái phục hồi. Không cần sao chép dữ liệu nhạy cảm vào log để đạt khả năng truy vết.

Khi dùng dbt, cần quản lý tham số chạy và kiểm tra cùng mô hình. Khi dùng Spark, cần kiểm soát phiên bản mã, cấu hình thời gian, kết nối và trạng thái liên quan. Bộ điều phối cần truyền lại cùng tham số khi thử lại, thay vì tạo mốc nghiệp vụ mới theo đồng hồ hiện tại.

### 10.3. Nạp bù là một tác vụ có phạm vi

Backfill cần chỉ rõ khoảng lịch sử, phiên bản đầu vào, logic mong muốn và các đầu ra phụ thuộc. Nó có thể chạy song song theo các phạm vi độc lập, nhưng phải kiểm soát tranh chấp với lịch thường kỳ.

Trước khi công bố, cần đối soát và biết có cần cập nhật báo cáo dẫn xuất hay không. Sau công bố, lưu bằng chứng phạm vi đã thay đổi. Lineage giúp nhận diện các mô hình downstream phải được làm mới.

## 11. Bài tập thực hành

### 11.1. Đề bài

Dùng đúng fixture và quy tắc ở phần 5.

1. Dự đoán kết quả với mốc chốt 03:00 UTC ngày 02/05/2025 và với mốc 04:00 UTC cùng ngày.
2. Thêm một bản gửi lại của `e102v1` trước mốc 03:00, payload không đổi. Kết quả nào phải giữ nguyên?
3. Thêm một dòng cho đơn 101, phiên bản 2 nhưng trạng thái `paid` thay vì `canceled`, nhận trước mốc chốt. Pipeline nên chọn một dòng hay dừng qua cổng kiểm tra? Giải thích.
4. Vì sao `INSERT` nối tiếp cùng `candidate_daily` hai lần vào bảng không có chống trùng không an toàn?
5. Nếu một lần nạp bù mốc 03:00 hoàn tất sau lần công bố mốc 04:00, cần điều kiện nào để tránh làm dữ liệu hiện tại lùi về phiên bản cũ?
6. Nêu một kiểm tra tính xác định và một kiểm tra idempotency. Chúng kiểm tra hai tầng khác nhau như thế nào?

Các biến thể ở câu 2 và 3 là tình huống thử độc lập, không cộng dồn vào nhau.

### 11.2. Phần tự đối chiếu

**Câu 1:** Mốc 03:00 cho 3 đơn đã biết, 2 `paid`, 1 `canceled`, tổng `paid` 250.000 VND. Mốc 04:00 cho 4 đơn, 3 `paid`, 1 `canceled`, tổng 330.000 VND. Sự khác biệt do đơn 103 được tiếp nhận lúc 03:30.

**Câu 2:** Các chỉ số nghiệp vụ phải không đổi: bản sao không tạo đơn hay phiên bản mới. Metric số dòng nhận có thể tăng vì đó là số đo khác. Kiểm tra không nên đòi mọi metadata vận hành giống nhau khi số lần tiếp nhận thay đổi.

**Câu 3:** Đây là xung đột cùng đơn và phiên bản nhưng payload khác. Cổng kiểm tra phải phát hiện và áp chính sách đã thống nhất; theo ví dụ là không tiếp tục công bố. Chọn theo dòng nào đến sau hoặc sắp xếp chữ có thể tạo một kết quả ổn định nhưng chưa được chứng minh đúng.

**Câu 4:** Mỗi lần thực thi tạo thêm một dòng cho cùng ngày, làm vi phạm mức chi tiết và có thể nhân chỉ số ở truy vấn downstream. Cần cơ chế ghi theo phạm vi hoặc khóa phù hợp, kèm kiểm soát đồng thời. Tạo khóa duy nhất mà chỉ để lần thử lại lỗi không tự hoàn tất mục tiêu phục hồi; cần xử lý kết quả đã ghi một cách có chủ đích.

**Câu 5:** Bảng hiện tại cần chính sách phiên bản công bố, ví dụ chỉ chấp nhận mốc chốt hoặc thế hệ công bố hợp lệ theo quy tắc đã chọn. Có thể dùng điều phối một bên ghi, khóa phạm vi hoặc kiểm tra phiên bản khi commit. Nếu muốn giữ cả hai lần chốt để truy vết, dùng bảng lịch sử có khóa phù hợp và tách cách chọn phiên bản hiện tại.

**Câu 6:** Kiểm tra tính xác định có thể đảo thứ tự dòng trong cùng fixture, giữ tham số và đối chiếu đầu ra theo khóa. Kiểm tra idempotency phải áp dụng cùng ứng viên vào đích hai lần rồi xác nhận trạng thái nghiệp vụ không đổi. Kiểm tra thứ nhất tập trung phép tính; kiểm tra thứ hai bao gồm tác động ghi và cơ chế thử lại.

## 12. Câu hỏi tự kiểm tra

- Vì sao chọn tùy ý một bản ghi bằng `ROW_NUMBER` có thể xác định về kỹ thuật nhưng sai nghiệp vụ?
- Cùng SQL và cùng ngày báo cáo đã đủ để tái hiện kết quả chưa?
- Khi nào metadata thời điểm chạy được phép thay đổi mà kết quả nghiệp vụ vẫn được coi là idempotent?
- Làm thế nào phân biệt số 0 của một tập không có dữ liệu với dữ liệu thiếu chưa thể tính?
- Nếu dữ liệu tham chiếu chỉ giữ trạng thái hiện tại, cần làm rõ gì trước khi replay lịch sử?
- Khi công bố nhiều bảng liên quan, vì sao giao dịch một bảng chưa đủ bảo đảm nhất quán đầu cuối?

Một phép biến đổi dễ vận hành cần làm rõ nó đọc phiên bản nào, tính theo quy tắc nào và ghi trong phạm vi nào. Khi tính xác định, kiểm thử và tái chạy được thiết kế cùng nhau, nhóm có thể thử lại sau lỗi, sửa logic và tính lại lịch sử với bằng chứng rõ ràng thay vì dựa vào phỏng đoán.