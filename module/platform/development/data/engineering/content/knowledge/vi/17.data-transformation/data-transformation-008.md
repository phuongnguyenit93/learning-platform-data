# Thiết kế lớp staging, intermediate và dữ liệu phục vụ nghiệp vụ

Một phép biến đổi dữ liệu thường bắt đầu bằng định dạng và quy ước của hệ thống nguồn, nhưng kết thúc bằng các bảng mà người dùng có thể hiểu theo khái niệm nghiệp vụ. Nếu mọi bước được đặt trong một truy vấn lớn, việc tìm lỗi, thay đổi logic và đối soát kết quả trở nên khó khăn. Nếu chỉ chia thành nhiều bảng mà không xác định trách nhiệm, pipeline lại có thêm bản sao và phụ thuộc không cần thiết.

Staging, intermediate và lớp dữ liệu phục vụ nghiệp vụ là cách tổ chức trách nhiệm. Mỗi lớp cần có grain, hợp đồng đầu vào/đầu ra, quy tắc chất lượng và cách xử lý thay đổi rõ ràng. Tên thư mục hoặc tiền tố bảng không tự tạo ra các đặc tính đó.

Bài học xây dựng một luồng đơn hàng từ các lần giao nguồn tới trạng thái hiện tại và metric theo ngày tạo đơn. Các dữ kiện và SQL là ví dụ học tập, chưa được thực thi trên một hệ quản trị hoặc công cụ cụ thể.

## 1. Vai trò của từng lớp

### 1.1. Staging: làm rõ dữ liệu nguồn

Staging đưa dữ liệu của từng nguồn về cấu trúc có thể xử lý được: đổi tên cột có chủ đích, giải mã kiểu dữ liệu, chuẩn hóa miền mã theo hợp đồng và giữ metadata nguồn.

Một staging tốt giúp trả lời: hàng này từ đâu tới, trường nào đã được chuyển kiểu, trường nào không hợp lệ và thông tin nguồn nào còn giữ để điều tra.

Không có quy tắc bắt buộc mọi staging phải giữ nguyên số hàng trong mọi hệ thống. Tuy nhiên, cần xác định rõ phép biến đổi nào được cho phép. Trong ví dụ của bài, grain staging là một lần giao nguồn và mọi lần giao đều được giữ, kể cả bản sao hoặc bản có lỗi parse, cùng cờ chất lượng.

### 1.2. Intermediate: giải quyết logic có thể tái sử dụng

Intermediate kết hợp hoặc biến đổi staging thành các khái niệm trung gian: sự kiện chuẩn đã khử trùng, trạng thái mới nhất theo khóa, tập giao dịch đủ điều kiện hoặc các quan hệ đã được ghép đúng.

Đây là nơi logic nguồn bắt đầu chuyển thành quy tắc nghiệp vụ có thể kiểm chứng. Mỗi model nên có mục đích rõ, không chỉ chia truy vấn theo một số dòng SQL tùy ý.

Một intermediate có thể được nhiều bảng phục vụ sử dụng, giúp chúng dùng cùng quy tắc chọn phiên bản hoặc trạng thái. Nhưng không cần tạo một bảng trung gian dùng chung cho mọi trường hợp nếu grain và ý nghĩa của chúng khác nhau.

### 1.3. Lớp phục vụ: hợp đồng dữ liệu cho người tiêu thụ

Lớp phục vụ, có thể gọi là mart hoặc lớp nghiệp vụ, cung cấp bảng có tên gọi, grain, metric và chính sách cập nhật đủ ổn định để người dùng phân tích hoặc ứng dụng dùng tiếp.

Nó có thể gồm fact chi tiết, dimension, bảng snapshot, aggregate hoặc một view công bố. Không bắt buộc mọi bảng phục vụ đều đã tổng hợp; một fact một hàng mỗi đơn hàng cũng có thể là giao diện nghiệp vụ quan trọng.

Lớp này cần mô tả rõ dữ liệu có hiệu lực tại lúc nào, còn được sửa không, trường nào chưa đầy đủ và trạng thái chất lượng nào cho phép công bố.

### 1.4. Raw là bằng chứng đầu vào, không đồng nhất với staging

Raw giữ dữ liệu và metadata thu thập theo hợp đồng lưu trữ để truy vết hoặc tái tạo. Staging có thể đọc raw rồi cung cấp kiểu và tên trường dễ sử dụng hơn.

Nếu một hệ thống gọi dữ liệu đã parse là raw, cần ghi rõ mức biến đổi thực tế. Không suy ra độ nguyên bản hoặc khả năng tái tạo chỉ từ tên lớp.

| Lớp | Câu hỏi chính | Ví dụ đầu ra |
|---|---|---|
| Raw | Những lần giao nào đã được lưu? | Payload, delivery ID, vị trí nguồn |
| Staging | Mỗi trường nguồn được hiểu và kiểm tra ra sao? | Giá trị parse, raw value, cờ lỗi |
| Intermediate | Tập dữ liệu nghiệp vụ nào được suy ra từ nguồn? | Sự kiện chuẩn, trạng thái đơn theo version |
| Phục vụ | Người tiêu thụ dùng dữ liệu nào và theo hợp đồng nào? | Fact đơn hàng hiện tại, metric theo ngày |

Không mặc định staging/intermediate/mart tương ứng hoàn toàn với mọi cách đặt tên bronze/silver/gold. Cần đọc trách nhiệm và hợp đồng thực, không ghép các nhãn theo một bảng quy đổi cứng.

## 2. Bắt đầu từ grain và định nghĩa metric

### 2.1. Grain của các lớp có thể khác nhau

Một lần giao, một sự kiện thay đổi, một đơn hàng hiện tại và một dòng tổng hợp ngày là bốn đơn vị khác nhau. Đếm chúng rồi so như cùng số hàng sẽ tạo cảnh báo sai hoặc che dữ liệu bị nhân.

Mỗi model nên ghi:

```text
Một hàng đại diện cho gì?
Khóa nào xác định hàng?
Bản sao, bản sửa và xóa được xử lý thế nào?
Thời gian nào quyết định giá trị hoặc nhóm ngày?
Những phép lọc nào làm hàng không đi tiếp?
```

Khi grain đổi, cần một bảng đối soát giải thích. Không coi việc số hàng giảm là đương nhiên đúng chỉ vì model nằm ở lớp sâu hơn.

### 2.2. Metric của ví dụ

Bài sử dụng metric:

```text
Tại snapshot nguồn đã chốt:
    chọn trạng thái có version cao nhất của mỗi đơn hàng;
    chỉ tính các đơn có trạng thái hiện tại là PAID;
    nhóm theo ngày tạo đơn UTC;
    paid_order_count = số đơn thỏa điều kiện;
    paid_order_amount = tổng amount hiện tại của các đơn đó.
```

Đây là snapshot metric về trạng thái đơn hàng, không phải tổng mọi lần chuyển sang PAID trong lịch sử, cũng không tự là tiền đã thu hoặc doanh thu kế toán.

Một đơn bị CANCELLED ở phiên bản mới nhất không thuộc metric dù từng có bản PAID. Amount của upsert là giá trị thay thế, không được cộng mỗi lần thay đổi như các giao dịch độc lập.

Các amount trong ví dụ dùng cùng một đơn vị số tiền giả định; không gán loại tiền. Hệ thống thực có nhiều loại tiền/đơn vị cần đưa chúng vào grain hoặc áp quy tắc chuyển đổi có nguồn gốc rõ trước khi cộng.

## 3. Bộ dữ liệu thực hành

Nguồn duy nhất là `checkout`. Event ID ổn định qua giao lại; `order_id` định danh đơn trong nguồn này. Version số nguyên tăng theo từng đơn và mỗi thay đổi mang ảnh trạng thái đầy đủ theo dữ liệu được cung cấp.

Bảng ghi các lần giao đã được chốt vào một input snapshot cho bài, với mốc xử lý là 2026-05-04 00:00:00 UTC. Các ngày tạo đơn và ngày thay đổi đều dùng UTC. Không có các lần giao ngoài bảng trong phạm vi input snapshot này.

### 3.1. Chín lần giao raw

Các giá trị version và amount ban đầu là chuỗi nguồn. Bảng hiển thị raw status đúng như cần minh họa:

| Delivery | Event | Order | Version raw | Created date | Change date | Status raw | Amount raw |
|---|---|---|---|---|---|---|---|
| r01 | E01 | O1 | `1` | 2026-05-01 | 2026-05-01 | `created` | `100` |
| r02 | E02 | O1 | `2` | 2026-05-01 | 2026-05-02 | `paid` | `120` |
| r03 | E02 | O1 | `2` | 2026-05-01 | 2026-05-02 | `paid` | `120` |
| r04 | E03 | O2 | `1` | 2026-05-01 | 2026-05-01 | `paid` | `80` |
| r05 | E04 | O3 | `1` | 2026-05-02 | 2026-05-02 | ` paid ` | `50` |
| r06 | E05 | O2 | `2` | 2026-05-01 | 2026-05-03 | `cancelled` | `80` |
| r07 | E06 | O4 | `1` | 2026-05-02 | 2026-05-02 | `PAID` | `40` |
| r08 | E07 | O5 | `1` | 2026-05-02 | 2026-05-02 | `paid` | `bad` |
| r09 | E05 | O2 | `2` | 2026-05-01 | 2026-05-03 | `cancelled` | `80` |

r03 lặp cùng sự kiện/nội dung với r02; r09 lặp với r06. Hai sự kiện E01 và E02 của O1 khác nhau và hợp lệ, mô tả hai phiên bản của cùng đơn.

Quy tắc status của nguồn cho phép bỏ khoảng trắng hai đầu và chuẩn hóa chữ ASCII sang hoa, tạo các mã CREATED, PAID, CANCELLED. Không tự áp quy tắc này cho mọi cột ID hoặc mọi nguồn khác.

`bad` không phải số 0. Nó là lỗi chuyển kiểu amount của E07/O5 và cần giữ nguyên bằng chứng.

### 3.2. Chính sách chất lượng của bài

Staging giữ đủ chín lần giao và đánh cờ lỗi. Phần tính candidate được phép dùng các hàng hợp lệ để thấy rõ logic, nhưng một lần công bố metric đầy đủ phải bị chặn khi còn lỗi bắt buộc trong phạm vi đầu vào.

Vì O5 chưa có amount hợp lệ, không được khẳng định candidate từ phần còn lại là toàn bộ metric nguồn đã đầy đủ. Không tự bịa giá trị sửa cho O5 trong đáp án.

Một tổ chức có thể có bảng tạm cho phần dữ liệu đã chấp nhận cùng cờ độ phủ. Đó là một sản phẩm dữ liệu khác cần nhãn và hợp đồng riêng. Bài sử dụng quy tắc công bố đầy đủ nghiêm ngặt: lỗi r08 chưa giải quyết thì chưa phát hành candidate như kết quả hoàn chỉnh.

### 3.3. Đề thực hành

Thiết kế các model sao cho có thể giải thích:

1. Từ chín lần giao nguồn tới staging có các trường typed và cờ lỗi.
2. Từ các hàng hợp lệ tới tập sự kiện chuẩn, không nhân tác động từ r03/r09.
3. Từ sự kiện chuẩn tới trạng thái hiện tại của mỗi đơn đã chấp nhận.
4. Từ trạng thái hiện tại tới candidate metric PAID theo ngày tạo đơn.
5. Lý do candidate chưa đủ điều kiện công bố đầy đủ khi O5 còn lỗi.

Hãy viết grain, khóa, điều kiện loại và bảng đối soát cho từng bước trước khi xem phần tự đối chiếu.

## 4. Một DAG có trách nhiệm rõ ràng

```mermaid
flowchart LR
    A[raw_order_deliveries] --> B[stg_checkout_order_changes]
    B --> C[int_order_changes_valid]
    B --> Q[Hồ sơ lỗi giữ tham chiếu raw]
    C --> D[int_orders_latest]
    D --> E[fct_orders_current_candidate]
    E --> F[mart_paid_orders_by_created_day_candidate]
    Q --> G[Cổng chất lượng và công bố]
    F --> G
    G --> H[Snapshot hoặc view phục vụ được phát hành]
```

`int_order_changes_valid` trong thiết kế này bao gồm chọn sự kiện hợp lệ và khử lần giao lặp sau khi kiểm tra nội dung. `int_orders_latest` giữ trạng thái mới nhất, kể cả CANCELLED. Bộ lọc PAID nằm sau quyết định phiên bản.

`fct_orders_current_candidate` là giao diện nghiệp vụ có grain một đơn hiện tại; nó có thể giữ nhiều trạng thái để các metric dùng tiếp theo hợp đồng. Mart cuối có grain một ngày tạo đơn, không phải một sự kiện hay một đơn.

Các tiền tố chỉ giúp đọc DAG. Chúng không bắt buộc mọi node phải là một bảng vật lý và không yêu cầu tạo bản sao mới khi một view đã đáp ứng được hợp đồng.
## 5. Thiết kế staging theo hợp đồng nguồn

### 5.1. Giữ giá trị nguồn và kết quả chuyển kiểu

Schema logic có thể gồm:

```text
source_system
source_delivery_id
event_id, order_id
order_version_raw, order_version
amount_raw, amount
status_raw, order_status
created_date_raw, order_created_date
change_date_raw, change_date
row_is_valid
validation_error_codes
input_snapshot_id
raw_record_reference
```

Không phải mọi trường raw đều phải sao chép vào từng bảng phục vụ. Staging/raw cần đủ bằng chứng để tìm lại phép chuyển đổi đã áp dụng và lý do hàng không đi tiếp.

Với r08, có thể có `amount = null`, `amount_raw = 'bad'` và mã lỗi `AMOUNT_PARSE_FAILED`. Null ở cột typed chỉ là biểu diễn lỗi parse, không được xem như amount hợp lệ rỗng hoặc tự đổi thành 0.

### 5.2. Parse an toàn phải phân biệt thiếu và sai định dạng

Một adapter có thể trả cả giá trị và mã lỗi:

```text
parse_amount(raw_value):
    nếu không có giá trị bắt buộc:
        trả MISSING_REQUIRED_VALUE
    nếu không chuyển được theo định dạng số đã công bố:
        trả INVALID_NUMBER_FORMAT
    nếu ngoài miền số hoặc quy tắc nguồn cho phép:
        trả OUT_OF_DOMAIN
    trả giá trị typed hợp lệ
```

Đây là mã giả, không phải hàm có sẵn của một database. Khi hiện thực, chọn cơ chế chuyển kiểu có kiểm soát phù hợp với dialect; không để một hàng lỗi làm mất bằng chứng của cả batch hoặc tự nuốt mọi lỗi thành cùng một null.

Date/time cũng cần quy tắc timezone/định dạng rõ ràng. Không dùng mặc định locale của máy để phân tích chuỗi ngày nhập nhằng rồi coi staging đã chuẩn hóa đúng.

### 5.3. Phép chuẩn hóa nào thuộc staging?

Các phép thích hợp trong thiết kế này gồm đổi `status_raw` sang mã chuẩn của nguồn, đổi version/amount/date sang kiểu và gắn source namespace. Chúng làm rõ cách hiểu dữ liệu nguồn.

Quyết định chỉ lấy đơn PAID hoặc chọn trạng thái hiện tại chưa thuộc model staging của ví dụ. Đặt chúng quá sớm sẽ làm mất trạng thái CANCELLED cần để giải thích vì sao một đơn không còn được tính.

Nếu nguồn có nhiều mã tương đương cần bảng tham chiếu, nên quản lý mapping cùng version và lineage. Không đặt hàng loạt điều kiện thay mã không có chủ sở hữu trong nhiều model khác nhau.

### 5.4. Tự đối chiếu staging

| Delivery | Event | Version typed | Status typed | Amount typed | Kết quả kiểm tra |
|---|---|---:|---|---:|---|
| r01 | E01 | 1 | CREATED | 100 | Hợp lệ |
| r02 | E02 | 2 | PAID | 120 | Hợp lệ |
| r03 | E02 | 2 | PAID | 120 | Hợp lệ, vẫn là một lần giao riêng |
| r04 | E03 | 1 | PAID | 80 | Hợp lệ |
| r05 | E04 | 1 | PAID | 50 | Hợp lệ sau chuẩn hóa status |
| r06 | E05 | 2 | CANCELLED | 80 | Hợp lệ |
| r07 | E06 | 1 | PAID | 40 | Hợp lệ sau chuẩn hóa status |
| r08 | E07 | 1 | PAID | Không có giá trị typed hợp lệ | Lỗi parse amount, giữ raw `bad` |
| r09 | E05 | 2 | CANCELLED | 80 | Hợp lệ, vẫn là một lần giao riêng |

Staging có chín hàng: tám hợp lệ, một không hợp lệ. Khử giao lại chưa xảy ra trong lớp này theo grain đã chọn.

Hồ sơ lỗi r08 phải trỏ được về input snapshot và raw record. Một bộ đếm `invalid_count = 1` giúp quan sát nhưng không đủ để sửa đúng E07/O5 nếu không có tham chiếu.

## 6. Intermediate thứ nhất: sự kiện chuẩn

### 6.1. Tách hợp lệ và kiểm tra nội dung trước khi chọn đại diện

Từ staging, xét tám lần giao có `row_is_valid = true` để tính candidate. Đồng thời giữ hồ sơ lỗi riêng và trạng thái chặn công bố do r08.

Trước khi chọn một delivery cho mỗi Event ID, phải kiểm tra các lần cùng `(source_system, event_id)` có cùng nội dung nghiệp vụ: order ID, version, ngày tạo, trạng thái và amount theo hợp đồng.

Nếu một lần parse lỗi chia sẻ cùng Event ID với một lần khác, nó vẫn là một vấn đề đầu vào cần phân giải theo chính sách. Việc lọc hàng invalid khỏi candidate không được dùng để tuyên bố mọi bản giao của sự kiện đã nhất quán.

Trong fixture, các bản E02 và E05 lặp cùng nội dung sau chuẩn hóa. Không có xung đột giữa chúng.

### 6.2. Chọn một đại diện theo quy tắc kỹ thuật xác định

Sau kiểm tra nội dung, có thể dùng SQL:

```sql
WITH ranked_deliveries AS (
    SELECT
        source_system,
        source_delivery_id,
        event_id,
        order_id,
        order_version,
        order_created_date,
        change_date,
        order_status,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, event_id
            ORDER BY source_delivery_id
        ) AS delivery_rank
    FROM stg_checkout_order_changes
    WHERE row_is_valid = TRUE
)
SELECT
    source_system,
    event_id,
    order_id,
    order_version,
    order_created_date,
    change_date,
    order_status,
    amount,
    source_delivery_id AS representative_delivery_id
FROM ranked_deliveries
WHERE delivery_rank = 1;
```

Delivery ID chỉ chọn lineage đại diện giữa các payload đã chứng minh giống nhau. Nó không quyết định nội dung nghiệp vụ nào đúng nếu Event ID xung đột.

Một nguồn có nhiều namespace phải giữ chúng trong partition key của phép khử trùng. Hai hệ thống cùng dùng E02 chưa chắc phát cùng sự kiện.

### 6.3. Tự đối chiếu tập sự kiện chuẩn

| Event | Order | Version | Created date | Status | Amount | Đại diện |
|---|---|---:|---|---|---:|---|
| E01 | O1 | 1 | 2026-05-01 | CREATED | 100 | r01 |
| E02 | O1 | 2 | 2026-05-01 | PAID | 120 | r02 |
| E03 | O2 | 1 | 2026-05-01 | PAID | 80 | r04 |
| E04 | O3 | 1 | 2026-05-02 | PAID | 50 | r05 |
| E05 | O2 | 2 | 2026-05-01 | CANCELLED | 80 | r06 |
| E06 | O4 | 1 | 2026-05-02 | PAID | 40 | r07 |

Tám lần giao hợp lệ trở thành sáu sự kiện chuẩn. r03 và r09 không tạo thêm hàng chuẩn. O1 và O2 vẫn có hai sự kiện mỗi đơn vì đó là các phiên bản khác nhau, không phải bản sao của cùng trạng thái.

Không cộng amount của sáu sự kiện này rồi coi là tổng đơn hiện tại. Ví dụ O1 có hai ảnh amount 100 và 120; ý nghĩa đúng là nó đã đổi giá trị, không phải tạo hai đơn hoặc hai khoản thanh toán.

## 7. Intermediate thứ hai: trạng thái hiện tại theo version

### 7.1. Kiểm tra phạm vi version

Version tăng theo từng `(source_system, order_id)`. Cần xác nhận cùng order/version không có nhiều trạng thái nghiệp vụ khác nhau chưa được phân giải.

Hai Event ID khác nhau nhưng cùng order/version có thể là một cách nguồn phát lặp trạng thái theo hợp đồng riêng; nếu cho phép, phải kiểm tra payload nhất quán trước khi chọn một đại diện. Không dùng event ID làm thẩm quyền để quyết định giữa hai nội dung xung đột cùng version.

Fixture không có trường hợp hòa version khác payload. Mỗi version ở lớp sự kiện chuẩn xác định một trạng thái thay thế rõ ràng.

### 7.2. Chọn version trước, lọc trạng thái sau

```sql
WITH ranked_order_states AS (
    SELECT
        source_system,
        order_id,
        order_version,
        order_created_date,
        change_date,
        order_status,
        amount,
        event_id,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, order_id
            ORDER BY order_version DESC, event_id
        ) AS state_rank
    FROM int_order_changes_valid
)
SELECT
    source_system,
    order_id,
    order_version,
    order_created_date,
    change_date AS latest_change_date,
    order_status,
    amount,
    event_id AS latest_event_id
FROM ranked_order_states
WHERE state_rank = 1;
```

Tie-breaker event ID chỉ giúp kết quả kỹ thuật xác định khi cùng version đã được xác nhận cùng nội dung. Nó không thay bước kiểm tra xung đột.

Không đặt `WHERE order_status = 'PAID'` trước phép rank. Làm vậy sẽ loại CANCELLED version 2 của O2 và khiến PAID version 1 bị chọn thành trạng thái hiện tại sai.

### 7.3. Tự đối chiếu trạng thái đã chấp nhận

| Order | Version | Created date | Trạng thái hiện tại | Amount hiện tại | Event mới nhất |
|---|---:|---|---|---:|---|
| O1 | 2 | 2026-05-01 | PAID | 120 | E02 |
| O2 | 2 | 2026-05-01 | CANCELLED | 80 | E05 |
| O3 | 1 | 2026-05-02 | PAID | 50 | E04 |
| O4 | 1 | 2026-05-02 | PAID | 40 | E06 |

Đây là bốn đơn trong phần dữ liệu hợp lệ, không bao gồm O5 vì đầu vào của nó chưa đủ điều kiện. O2 không bị xóa khỏi model hiện tại: trạng thái CANCELLED được giữ để các bảng phục vụ hiểu đúng nó.

Tổng amount của cả bốn state là 290. Metric PAID sẽ không bao gồm 80 của O2, nên có tổng khác. Không dùng hai con số đó như cùng một phép đo.

Nếu nguồn có delete/tombstone thay vì chỉ các trạng thái này, cần bổ sung mô hình xóa và mốc version để replay cũ không làm sống lại bản ghi. Không tự giả định CANCELLED trong bài đồng nghĩa một delete vật lý hoặc tombstone của log.

## 8. Lớp phục vụ: từ state tới giao diện nghiệp vụ

### 8.1. Fact hiện tại là một hợp đồng riêng

`fct_orders_current_candidate` có thể công bố các trường đã được thống nhất: order key, ngày tạo UTC, version hiện tại, trạng thái, amount, event lineage và input snapshot ID. Tên trường không còn phụ thuộc raw formatting.

Nếu model chỉ chọn cột từ intermediate, nó vẫn có thể có giá trị như một giao diện công khai ổn định. Không cần materialize thêm một bản sao nếu view đáp ứng hiệu năng và vòng đời; nhưng cần có chủ sở hữu, tài liệu và kiểm tra contract.

Không để báo cáo truy cập trực tiếp mọi cột helper trong intermediate rồi coi chúng là cam kết lâu dài. Những cột phục vụ xử lý nội bộ có thể đổi mà không nên phá giao diện nghiệp vụ đã công bố.

### 8.2. Aggregate theo metric đã định nghĩa

```sql
SELECT
    order_created_date,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS paid_order_amount
FROM fct_orders_current_candidate
WHERE order_status = 'PAID'
GROUP BY order_created_date;
```

Kết quả candidate trên phần dữ liệu đã chấp nhận:

| Ngày tạo đơn UTC | Số đơn PAID hiện tại | Tổng amount các đơn đó |
|---|---:|---:|
| 2026-05-01 | 1 | 120 |
| 2026-05-02 | 2 | 90 |

Có ba đơn PAID với amount 210. Hai dòng mart không tương đương hai đơn: grain của chúng là ngày.

Ngày nhóm là ngày tạo đơn, không phải ngày thay đổi trạng thái. E05 thay đổi O2 ngày 2026-05-03 nhưng làm metric của nhóm ngày tạo 2026-05-01 thay đổi.

### 8.3. Candidate chưa được coi là đã công bố đầy đủ

Cổng chất lượng vẫn thấy E07/O5 amount lỗi. Nó phải giữ trạng thái chưa cho phát hành đầy đủ theo chính sách của bài.

Có thể lưu candidate 210 để review logic và phần được chấp nhận, với trạng thái rõ, nhưng không gọi đó là toàn bộ metric snapshot nguồn đã hoàn chỉnh. Không đổi `bad` thành 0 để cổng chất lượng đạt.

Nếu chọn một sản phẩm “sơ bộ trên dữ liệu hợp lệ”, cần đặt tên, độ phủ, danh sách loại trừ và hành vi cập nhật sau sửa riêng. Thay nhãn trong dashboard không thay yêu cầu kiểm soát dữ liệu phía sau.
## 9. Đối soát xuyên lớp bằng đúng đơn vị

### 9.1. Bảng chuyển đổi grain

| Bước | Số hàng | Đơn vị đếm | Giải thích |
|---|---:|---|---|
| Raw | 9 | Lần giao | Toàn bộ fixture đã chốt |
| Staging | 9 | Lần giao có kiểu/cờ kiểm tra | Giữ cả r08 lỗi parse |
| Nhánh hợp lệ | 8 | Lần giao hợp lệ | Loại khỏi candidate một lần giao không đủ amount |
| Sự kiện chuẩn | 6 | Event ID duy nhất hợp lệ | Bỏ tác động từ hai lần giao lặp |
| Trạng thái hiện tại | 4 | Đơn hàng trong phần đã chấp nhận | Hai state cũ nhường cho version cao hơn |
| Đơn PAID hiện tại | 3 | Đơn thỏa điều kiện metric | O2 CANCELLED không thuộc metric |
| Mart theo ngày | 2 | Ngày có đơn PAID trong candidate | Gom ba đơn thành hai nhóm ngày |

Sự giảm từ ba đơn xuống hai dòng ngày là phép tổng hợp, không phải mất một đơn. Ngược lại, sự giảm từ chín xuống tám là một lỗi đầu vào cần giải quyết trước công bố đầy đủ. Mỗi thay đổi số hàng cần được giải thích theo đúng trách nhiệm.

### 9.2. Không so tổng ở grain khác như một bất biến chung

Amount của các sự kiện thay thế có thể xuất hiện nhiều lần cho cùng đơn qua lịch sử. Cộng ở lớp sự kiện và cộng ở lớp state không trả lời cùng câu hỏi.

Staging còn có amount không parse được, nên một `SUM(amount)` bỏ qua null cũng không tự là tổng đầy đủ của nguồn. Cần có kiểm tra lỗi và phạm vi số liệu, không chỉ nhìn một hàm tổng trả về số.

Các bất biến phù hợp hơn trong ví dụ gồm:

```text
staging count = raw delivery count
valid delivery count + invalid delivery count = staging count
mỗi source/event có tối đa một payload chuẩn chưa xung đột
mỗi source/order có đúng một state hiện tại trong tập được chấp nhận
mart sum = sum(amount) của đúng các state PAID trong candidate
published status chỉ đạt khi các điều kiện công bố đều được xác nhận
```

Khi nguồn có dữ liệu hợp lệ cần xóa, nhiều–nhiều hoặc điều chỉnh, các bất biến phải được thiết kế theo mô hình đó. Không dùng một template kiểm tra chung để ép mọi pipeline giữ nguyên count/sum qua mọi lớp.

### 9.3. Lưu lý do không xuất hiện trong lớp sâu hơn

O5 chưa vào state vì lỗi amount. E01 không là latest state vì O1 có E02 mới hơn. O2 không vào mart PAID vì trạng thái mới nhất là CANCELLED. Ba trường hợp khác nhau cần được giải thích khác nhau.

Có thể lưu bảng quality/lineage theo input snapshot, delivery/event/order và reason code. Không nhất thiết mọi intermediate phải giữ mọi dòng đã loại, nhưng bằng chứng phải tìm lại được từ raw và metadata đã lưu.

Không chỉ đặt một cờ `dropped = true` chung rồi không biết đó là duplicate, version cũ, không đủ điều kiện metric hay lỗi dữ liệu chưa xử lý.

## 10. Ranh giới logic không bắt buộc trùng ranh giới lưu trữ

### 10.1. CTE hoặc model nội tuyến

Một bước nhỏ có thể chỉ là CTE hoặc model được ghép vào truy vấn khác. Điều này có thể tránh lưu bản sao, nhưng không tạo một checkpoint dữ liệu riêng để đọc lại hoặc điều tra.

Nếu logic dùng ở nhiều nơi, cần cân nhắc cách tái sử dụng và kiểm tra. Sao chép cùng một CTE vào năm mart có thể làm năm định nghĩa “latest order” lệch nhau sau các lần sửa riêng.

### 10.2. View

View cung cấp giao diện và có thể tái tính từ phụ thuộc khi truy vấn. Nó phù hợp khi chi phí, độ mới và mức nhất quán đáp ứng nhu cầu.

Một chuỗi view sâu có thể làm truy vấn phục vụ kéo theo nhiều join/rank đắt tiền. Cũng cần biết dữ liệu tham chiếu nào được đọc nếu các bảng phía dưới tiếp tục thay đổi; một view không tự cố định kết quả lịch sử.

### 10.3. Bảng hoặc snapshot được materialize

Bảng vật lý có thể giúp kiểm tra, tái sử dụng và phục vụ hiệu năng. Đổi lại, nó cần lịch làm mới, lưu trữ, xử lý lỗi và quy tắc công bố.

Nếu model B đọc phiên bản A mới còn model C vẫn đọc B cũ, các lớp có thể cùng tồn tại ở các mốc dữ liệu khác nhau. Cần theo dõi input snapshot và trạng thái run, thay vì chỉ nhìn giờ sửa file/bảng.

Một cổng công bố có thể chuyển view hoặc tham chiếu snapshot sau khi tập candidate đã đạt kiểm tra. Tính nguyên tử của thao tác chuyển phải dựa vào khả năng nền tảng; không mặc định mọi cách thay nhiều bảng đều có một transaction chung.

### 10.4. Incremental model

Tính tăng dần giúp tránh đọc lại toàn bộ lịch sử nhưng tăng trách nhiệm về phát hiện thay đổi, cập nhật/xóa và phục hồi. Một nhãn “incremental” không giải quyết bản cũ, dữ liệu muộn hoặc phạm vi aggregate bị ảnh hưởng.

Trong dbt hoặc một công cụ mô hình hóa khác, cấu hình materialization chỉ xác định một phần cách thực thi. Grain, unique key, điều kiện chọn version và giao thức phát hành vẫn phải có thiết kế đúng.

### 10.5. Chọn theo bằng chứng sử dụng

Có thể cân nhắc số bên dùng, chi phí tính, yêu cầu độ mới, khả năng kiểm tra, dung lượng và thời gian khôi phục. Không tạo một bảng vật lý cho mọi bước chỉ để sơ đồ có nhiều tầng.

Ngược lại, cũng không giữ tất cả trong một truy vấn duy nhất nếu cần đọc candidate, so diff hoặc phục hồi độc lập. Ranh giới logic cần rõ trước; cách materialize có thể thay khi tải và nhu cầu thay đổi.

## 11. Thiết kế cập nhật và replay xuyên lớp

### 11.1. Tìm dữ liệu mới bằng tiến độ nguồn

Ngày tạo đơn không phải trường luôn thay đổi khi có sự kiện mới. E05 cập nhật O2 vào ngày 2026-05-03 nhưng O2 vẫn thuộc nhóm ngày tạo 2026-05-01.

Nếu pipeline chỉ làm mới partition ngày 2026-05-03, metric ngày tạo 2026-05-01 có thể còn tính 80 của O2 sai. Cần tìm tập order bị ảnh hưởng, cập nhật state của chúng rồi tính lại các nhóm aggregate liên quan.

Vị trí nguồn, change tracking hoặc metadata thu thập có thể giúp phát hiện dữ liệu mới. Ngày nghiệp vụ quyết định vị trí dữ liệu được phân tích; không dùng hai vai trò thay nhau mà không có hợp đồng.

### 11.2. Bộ lọc incremental không được làm mất state cũ cần so sánh

Một batch chỉ có E05 không chứa toàn bộ lịch sử của O2. Nếu chỉ tính aggregate từ batch đó hoặc ghi đè toàn bộ state từ tập nhỏ, kết quả có thể thiếu hoặc làm mất các order khác.

Có thể hợp nhất thay đổi vào state theo khóa/version rồi tính lại vùng bị ảnh hưởng, hoặc đọc đủ lịch sử để tái tạo candidate cho phạm vi cần thay. Cần chống bản cũ có version thấp được gửi lại làm lùi state.

Nếu amount hoặc trạng thái cùng version khác nhau, không coi thời gian nhận mới nhất là cách tự giải quyết. Lỗi đầu vào cần được phân giải và giữ lineage.

### 11.3. Replay giữ danh tính, chốt phụ thuộc

Replay cùng input snapshot và cùng quy tắc cần tạo cùng kết quả nghiệp vụ. Giữ source/Event ID, version và ngày nghiệp vụ gốc; run ID mới chỉ mô tả lần tính, không tạo các đơn mới.

Các bảng tham chiếu hoặc dimension dùng trong intermediate cần mốc/version nếu ảnh hưởng kết quả. Một lần chạy lại với quy tắc mới có thể chủ đích tạo kết quả khác, nhưng phải được đặt tên và kiểm chứng như một thay đổi định nghĩa.

Không dùng state hiện tại cùng vị trí đọc đầu lịch sử rồi gọi đó là dựng lại sạch, trừ khi có giao thức đã xác định cho việc đó. State khởi đầu, phạm vi input và đầu ra thay thế phải khớp nhau.

### 11.4. Lỗi ở giữa nhiều lớp

Raw và staging có thể hoàn tất trong khi intermediate lỗi hoặc cổng công bố bị chặn. Không cần coi toàn run là “chưa thu được dữ liệu” nếu bằng chứng raw đã được giữ; nhưng cũng không báo phục vụ đã mới chỉ vì ingestion thành công.

Lưu trạng thái theo bước và input snapshot để có thể tiếp tục đúng phần. Chạy lại một bước phải có cách ghi lặp an toàn hoặc tạo candidate mới rồi công bố theo giao thức.

Nếu một batch đã ghi sink nhưng tiến độ/checkpoint chưa xác nhận, đọc lại có thể xảy ra. Khử trùng theo danh tính và điều kiện version tại nơi thích hợp vẫn cần thiết ngoài việc tách lớp.

### 11.5. Sửa E07 không được làm mất bằng chứng lỗi cũ

Bài không cung cấp amount đúng của O5 nên không tự tạo một kết quả đầy đủ mới. Khi thực hành thật, cần biết đó là lỗi giải mã của adapter hay payload nguồn thật sự sai.

Nếu sửa logic parse trên cùng raw hợp lệ, có thể dựng lại candidate với phiên bản logic mới và giữ liên kết tới lỗi cũ. Nếu nguồn sửa một sự kiện bất biến, cần mô hình điều chỉnh/version có thẩm quyền; không thay payload âm thầm rồi vẫn khẳng định cùng Event ID luôn có nội dung nhất quán.

Sau khi có dữ kiện hợp lệ, phải chạy lại đúng các lớp và metric bị ảnh hưởng, kiểm tra cổng chất lượng và công bố candidate mới. Không chỉ đổi nhãn lỗi thành resolved trong khi bảng phục vụ chưa được cập nhật.

## 12. Hợp đồng giữa các lớp

Một hợp đồng model nên có:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Grain và khóa | Một hàng là gì, key nào duy nhất trong namespace nào? |
| Schema và đơn vị | Kiểu dữ liệu, null, timezone, đơn vị amount được hiểu ra sao? |
| Phạm vi | Snapshot/tiến độ đầu vào nào đã được tính? |
| Quy tắc | Khử trùng, chọn version, join, lọc metric ở đâu? |
| Chất lượng | Kiểm tra nào chặn công bố, lỗi được giữ ở đâu? |
| Thay đổi | Late data, sửa hồi tố, xóa và replay được áp dụng thế nào? |
| Phục vụ | Ai dùng, độ mới và khả năng sửa kết quả ra sao? |
| Vận hành | Chủ sở hữu, lineage và cách tiếp tục sau lỗi là gì? |

Một trường `amount` có cùng tên ở nhiều model nhưng khác grain vẫn có thể có ý nghĩa tổng hợp khác nhau. Tài liệu cần giải thích measure cùng grain, không chỉ mô tả kiểu DECIMAL.

`created_date`, `change_date` và thời gian thu thập phải có tên rõ để người dùng không chọn nhầm trục ngày. Metric theo ngày tạo đơn trong bài có thể thay đổi khi trạng thái mới đến nhiều ngày sau.

### 12.1. Thay schema nguồn

Staging là ranh giới tốt để nhận diện và quản lý thay đổi từ nguồn: tên trường mới, kiểu mới hoặc enum mới. Không bắt mọi mart tự đoán cách parse phiên bản payload khác nhau.

Nếu nguồn đổi ngữ nghĩa trường, chỉ đổi tên ở staging chưa đủ. Cần đánh giá intermediate và metric liên quan. Một cột vẫn mang tên amount nhưng đổi từ giá trị thay thế sang delta là thay đổi hợp đồng lớn.

Giữ phiên bản adapter/schema và số lỗi theo nguồn giúp phát hiện thay đổi. Không tự thêm mọi field mới vào giao diện phục vụ nếu chưa xác định ý nghĩa và quyền truy cập.

### 12.2. Quyền truy cập theo lớp

Raw và staging có thể chứa payload nhạy cảm, trường lỗi và thông tin kỹ thuật mà người dùng nghiệp vụ không cần. Cấp quyền theo vai trò, chọn trường phục vụ và tránh coi tên mart/gold là bằng chứng dữ liệu đã được giảm nhạy cảm.

Một view phục vụ không ngăn người dùng đọc raw nếu họ vẫn được cấp quyền raw trực tiếp. Cần chính sách thực tế ở catalog/storage/query engine phù hợp với ranh giới thiết kế.

Lineage và hồ sơ lỗi cũng cần quản lý dữ liệu nhạy cảm; không đưa credential hoặc toàn bộ payload vào mọi log để điều tra cho tiện.

## 13. Kiểm tra và quan sát theo từng trách nhiệm

| Lớp | Kiểm tra hữu ích trong ví dụ | Không thay thế được điều gì? |
|---|---|---|
| Staging | Delivery ID, parse, enum, trường bắt buộc | Chưa chứng minh sự kiện không lặp |
| Sự kiện chuẩn | Unique source/Event ID, payload nhất quán | Chưa chứng minh đã chọn state hiện tại |
| State hiện tại | Unique order, version tối đa hợp lệ | Chưa quyết định điều kiện metric |
| Fact phục vụ | Grain, trường contract, snapshot và lineage | Chưa chứng minh mọi lỗi nguồn đã giải quyết |
| Mart | Count/sum khớp các state đủ điều kiện | Chưa tự chứng minh chất lượng đầy đủ của nguồn |
| Công bố | Tất cả cổng chất lượng và commit đạt | Chưa thay thế giám sát độ mới sau phát hành |

Các kiểm tra cần có khả năng phát hiện lỗi có ý nghĩa: bản sao không được làm tăng event count; CANCELLED mới phải thắng PAID cũ; parse lỗi không được biến thành amount 0; aggregate phải dùng ngày tạo đã định nghĩa.

Đây là tiêu chí để kiểm chứng trong môi trường phát triển/vận hành, không phải báo cáo rằng các job hoặc truy vấn của bài đã được thực thi.

Quan sát nên tách thời gian thu thập, độ mới staging, trạng thái candidate và snapshot đã công bố. Khi một lớp phục vụ đang giữ bản trước vì cổng chất lượng chưa đạt, cần hiển thị độ cũ và lý do, không gắn giờ chạy ingestion mới nhất lên báo cáo như thể dữ liệu nghiệp vụ đã mới tương ứng.

Lineage theo model, input snapshot và phiên bản logic giúp truy từ metric ngày tạo đơn về order state, event và raw delivery. Cần giữ đủ để giải thích sai lệch, thay vì chỉ một biểu đồ số hàng giảm qua các tầng.
## 14. Bài tập củng cố

Dùng đúng chín lần giao ở mục 3. Các câu hỏi về thay đổi hoặc lỗi là tình huống độc lập; không tự sửa amount `bad` của O5 bằng một số giả định.

### Bài 1: Phân công trách nhiệm

Đặt các thao tác sau vào lớp/model phù hợp với thiết kế của bài: parse amount, chuẩn hóa status nguồn, khử cùng Event ID, chọn version mới nhất theo order, lọc trạng thái PAID cho metric, nhóm theo ngày tạo và quyết định candidate được công bố đầy đủ hay chưa.

### Bài 2: Grain và số hàng

Ghi grain cùng số hàng ở raw, staging, nhánh hợp lệ, sự kiện chuẩn, trạng thái hiện tại, tập đơn PAID và mart theo ngày. Vì sao việc ba đơn trở thành hai dòng mart không phải mất một đơn?

### Bài 3: Hai loại cùng khóa

Vì sao r03 phải bỏ tác động lặp, nhưng E01 và E02 không được coi là cùng một sự kiện chỉ vì cùng O1? Hai sự kiện O1 còn cùng đóng góp amount vào state hiện tại không?

### Bài 4: Lọc PAID quá sớm

Nếu loại mọi sự kiện không PAID trước khi chọn version theo order, O2 sẽ được nhìn nhận ra sao? Tính count/sum candidate sai và so với count/sum đúng của phần dữ liệu đã chấp nhận.

### Bài 5: Lỗi amount và cổng chất lượng

Staging nên biểu diễn r08 thế nào để giữ bằng chứng? Có được dùng SUM bỏ qua null hoặc thay `bad` bằng 0 để báo đã có toàn metric snapshot nguồn không? Candidate 210 được hiểu là gì theo chính sách của bài?

### Bài 6: Aggregate theo thời gian nào?

E05 thay đổi O2 ngày 2026-05-03 nhưng ngày tạo đơn là 2026-05-01. Nếu model incremental chỉ làm mới nhóm ngày 03-05, metric nào có thể còn sai? Cần xác định tập khóa/phạm vi bị ảnh hưởng như thế nào?

### Bài 7: View hay bảng?

Có bắt buộc mọi node staging/intermediate/mart đều phải là một bảng vật lý không? Nêu những tiêu chí giúp quyết định và trách nhiệm vận hành xuất hiện khi materialize một bảng/snapshot.

### Bài 8: Candidate chỉ có dữ liệu mới nhận

Một batch chỉ chứa E05. Có thể dùng riêng batch này để ghi đè toàn bộ bảng đơn hiện tại hoặc toàn metric ngày tạo không? Nêu yêu cầu về state cũ hoặc đầu vào bổ sung trước khi thay kết quả.

### Bài 9: Replay và logic dùng chung

Hai mart tự viết hai truy vấn chọn latest order khác nhau. Một mart lọc PAID trước rank, mart còn lại lọc sau rank. Việc cùng dùng raw có đủ để bảo đảm thống nhất không? Intermediate nào có thể cung cấp một quy tắc chung và cần hợp đồng gì?

### Bài 10: Báo độ mới

Raw và staging của input snapshot mới đã hoàn tất nhưng candidate bị chặn bởi r08. Có nên lấy giờ ingestion mới làm giờ dữ liệu nghiệp vụ đã cập nhật trên dashboard không? Báo cáo vận hành cần tách những trạng thái nào?

## 15. Tự đối chiếu

**Bài 1.** Parse và chuẩn hóa định dạng/status nguồn thuộc staging. Khử sự kiện thuộc `int_order_changes_valid`; chọn state thuộc `int_orders_latest`. Fact công bố contract theo đơn hiện tại; mart lọc PAID và nhóm ngày tạo theo định nghĩa metric. Cổng chất lượng/công bố xác nhận cả lỗi đầu vào và đầu ra đã được bảo vệ, không chỉ xem aggregate có số.

**Bài 2.** Raw 9 lần giao; staging 9 lần giao có typed/error; hợp lệ 8 lần giao; chuẩn 6 sự kiện; state 4 đơn đã chấp nhận; PAID 3 đơn; mart 2 ngày. Aggregate đổi grain từ đơn sang ngày, nên số dòng giảm trong khi count metric vẫn cộng được ba đơn. Mỗi số phải đi cùng đơn vị.

**Bài 3.** r03 là lần giao thứ hai của E02 cùng nội dung. E01 và E02 là hai phiên bản khác nhau của O1: CREATED amount 100 rồi PAID amount 120. State hiện tại chỉ giữ version 2/120, không cộng 100 và 120 thành 220. Lịch sử sự kiện vẫn có thể giữ cả hai cho mục tiêu khác.

**Bài 4.** O2 có thể bị chọn từ PAID version 1 vì CANCELLED version 2 đã bị lọc mất. Candidate sai có bốn đơn PAID và tổng 290. Cách đúng chọn state trước rồi lọc có ba đơn, tổng 210 trên phần hợp lệ; việc candidate đó còn bị chặn bởi O5 là một điều kiện chất lượng riêng.

**Bài 5.** Giữ amount raw `bad`, giá trị typed không hợp lệ và mã lỗi/tham chiếu raw. Không dùng việc SUM bỏ qua null hoặc một số 0 tự gán để báo đầy đủ. Candidate 210 là kết quả logic trên phần đã chấp nhận, chưa được phát hành như toàn metric hoàn chỉnh của input snapshot khi lỗi O5 chưa giải quyết.

**Bài 6.** Nhóm ngày tạo 2026-05-01 có thể tiếp tục tính O2 80 dù trạng thái mới nhất đã CANCELLED. Cần tìm order O2 từ thay đổi nguồn, cập nhật state đúng version và làm mới nhóm ngày tạo liên quan. Ngày phát sinh thay đổi và ngày phân tích không được dùng thay nhau.

**Bài 7.** Không bắt buộc. Xem tái sử dụng, chi phí, độ mới, khả năng kiểm tra, nhất quán và phục hồi. Bảng vật lý có thêm lịch làm mới, storage, commit/công bố, xử lý candidate lỗi và cleanup; view có thể kéo chi phí/tính nhất quán xuống lúc truy vấn. Ranh giới logic vẫn cần rõ trong cả hai cách.

**Bài 8.** Không đủ để thay toàn phạm vi. Batch chỉ mô tả thay đổi của O2, không có các order khác hoặc mọi đóng góp của ngày tạo. Cần hợp nhất với state có thẩm quyền theo khóa/version rồi tính lại phạm vi ảnh hưởng, hoặc đọc đủ dữ liệu để tạo candidate đầy đủ cho phạm vi thay thế.

**Bài 9.** Không đủ: cùng raw nhưng khác semantics vẫn cho metric khác. `int_orders_latest` có thể cung cấp state thống nhất theo source/order/version và giữ CANCELLED. Contract phải ghi grain, payload/version xung đột, input snapshot và cách cập nhật; các mart dùng bộ lọc riêng sau state theo metric của mình.

**Bài 10.** Không nên, vì ingestion mới không có nghĩa snapshot phục vụ đã phát hành. Cần tách đã thu thập, staging hợp lệ/lỗi, intermediate/candidate đã tính, cổng chất lượng, commit công bố và độ mới bản đang phục vụ. Nếu giữ bản công bố trước, phải mô tả độ cũ và lý do thay vì gắn giờ mới lên nó.

## 16. Bản thiết kế tối thiểu có thể review

Một bản thiết kế nên cho người khác xem được DAG, hợp đồng của mỗi node và bằng chứng đối soát, không chỉ danh sách tên bảng. Có thể trình bày:

```text
Input:
    source, raw snapshot, schema/adapter version, phạm vi tiến độ

Staging:
    grain delivery; typed fields và raw reference
    quy tắc parse/enum/null, hồ sơ lỗi và số lượng

Intermediate:
    grain event; key và quy tắc khử trùng/xung đột
    grain current order; phạm vi version và xử lý trạng thái cũ

Serving:
    fact contract và metric definition
    ngày nhóm, điều kiện PAID, đơn vị, độ mới và khả năng sửa

Execution:
    view/table/incremental theo nhu cầu
    state khởi đầu, replay, vùng cập nhật và commit/công bố

Quality:
    kiểm tra từng lớp, cổng chặn, phần dữ liệu chưa giải quyết
    lineage từ metric về raw và chủ sở hữu xử lý lỗi
```

Trong ví dụ, staging làm rõ một amount không hợp lệ mà không xóa bằng chứng; intermediate loại hai lần giao lặp và chọn version đúng; lớp phục vụ tạo candidate metric hai ngày với ba đơn PAID và tổng 210 trên phần được chấp nhận. Cổng chất lượng vẫn ngăn gọi kết quả đó là đầy đủ khi O5 chưa được xử lý.

Việc tách lớp có ý nghĩa khi mỗi ranh giới giải thích được dữ liệu đã thay đổi thế nào, quy tắc nào đã áp dụng và điều kiện nào cho phép người dùng tin vào kết quả. Grain, hợp đồng và bằng chứng xuyên lớp tạo cơ sở để thay logic, tối ưu thực thi và phục hồi mà vẫn giữ đúng ý nghĩa nghiệp vụ.