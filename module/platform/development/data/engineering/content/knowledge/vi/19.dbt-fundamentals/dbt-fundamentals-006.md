# Chạy compile, run, test và build theo mục đích

Một model có thể biên dịch được nhưng truy vấn không chạy được trên nền tảng đích. Nó có thể chạy thành công và tạo một bảng chứa dữ liệu sai. Một kiểm tra có thể thất bại vì gặp hàng vi phạm hoặc báo lỗi vì bảng cần đọc chưa tồn tại. Các kết quả đó cần những hành động khác nhau.

Bốn lệnh compile, run, test và build hỗ trợ các bước khác nhau trong vòng đời dự án dbt. Chọn đúng lệnh đòi hỏi biết tài nguyên nào được chọn, phụ thuộc nào cần cập nhật, kiểm tra nào được thực hiện và khi nào dữ liệu được phép công bố.

Bài học sử dụng các model SQL, seed và SQL data test để minh họa. Các lệnh là ví dụ dành cho môi trường thử đã cấu hình dbt và adapter phù hợp; bài không thực thi chúng, không báo cáo một run thật đã thành công và không giả định mọi phiên bản/runtime có toàn bộ khả năng giống nhau.

## 1. Bốn lệnh trả lời bốn câu hỏi

| Lệnh | Câu hỏi chính | Công việc trong phạm vi bài | Điều chưa thể suy chỉ từ lệnh thành công |
|---|---|---|---|
| `dbt compile` | SQL/configuration được tạo ra từ dự án là gì? | Xử lý dự án, Jinja và tham chiếu để tạo biểu diễn đã biên dịch | Query có thể chạy, dữ liệu đủ hoặc metric đúng |
| `dbt run` | Các model được chọn có tạo/cập nhật được đầu ra không? | Thực thi model theo materialization và adapter | Data test đã chạy hoặc mọi đầu ra đã đạt chất lượng |
| `dbt test` | Các điều kiện kiểm tra được chọn có đạt trên dữ liệu đang có không? | Thực thi các test theo selection/configuration | Model/seed/snapshot đã được làm mới trước đó |
| `dbt build` | Tập tài nguyên được chọn có được thực thi và kiểm tra theo đồ thị không? | Kết hợp xây dựng model, seed, snapshot và test được chọn theo phụ thuộc trong ví dụ | Toàn hệ thống có transaction chung hoặc mọi consumer chỉ thấy dữ liệu đạt |

Một lệnh có thể thành công trên một tập tài nguyên rất nhỏ. Vì vậy, kết luận luôn cần kèm selection, target, cấu hình và phạm vi dữ liệu đã được dùng.

### 1.1. Không bắt buộc chạy mọi lệnh theo một chuỗi máy móc

Build có thể bao gồm việc tạo SQL, thực thi và kiểm tra của các tài nguyên được chọn; không cần mặc định chạy compile, run, test rồi build thêm lần nữa cho mọi thay đổi.

Có thể compile để review SQL trước, test một relation đã có để điều tra hoặc build một nhánh ứng viên để kiểm chứng. Chọn theo câu hỏi hiện tại và bằng chứng còn thiếu, tránh lặp lại tác vụ tốn tài nguyên mà không tạo thông tin mới.

### 1.2. Thành công ở một lớp không thay lớp kế tiếp

```text
Biên dịch hợp lệ:
    dự án tạo được biểu diễn SQL theo ngữ cảnh đã chọn.

Model chạy thành công:
    thao tác thực thi trên nền tảng đạt theo giao thức của nó.

Kiểm tra đạt:
    những điều kiện thực sự được kiểm tra không phát hiện vi phạm theo cấu hình.

Công bố hoàn tất:
    consumer được chuyển tới một bản kết quả đã xác nhận theo quy trình.
```

Bốn mốc có liên quan nhưng không tự đồng nhất. Đặc biệt, test pass không chứng minh một điều kiện chưa từng được viết, và run success không chứng minh nguồn đã gửi đầy đủ mọi thay đổi nghiệp vụ.

## 2. Bộ dữ liệu và đồ thị thực hành

Nguồn `checkout.payments` đã được ingestion tải vào một schema raw của môi trường thử. Grain là một sự kiện thanh toán logic; Event ID duy nhất trong namespace checkout theo dữ kiện ban đầu.

Amount là kiểu số, dùng cùng đơn vị học tập và không chỉ định loại tiền. Mọi ngày là UTC năm 2026. Hợp đồng của fixture chỉ cho phép amount dương; quy tắc này không áp dụng tự động cho các nguồn có hoàn tiền hoặc delta âm hợp lệ.

### 2.1. Bốn hàng nguồn hợp lệ

| Event ID | Event date UTC | Raw status | Amount |
|---|---|---|---:|
| P1 | 2026-05-01 | paid | 100 |
| P2 | 2026-05-01 | settled | 60 |
| P3 | 2026-05-02 | cancelled | 40 |
| P4 | 2026-05-02 | paid | 30 |

Seed `payment_status_map` chứa một hàng cho mỗi code:

| Source status | Canonical status | Include in paid metric |
|---|---|---|
| paid | PAID | true |
| settled | PAID | true |
| cancelled | CANCELLED | false |

Mapping này là hợp đồng của fixture, không phải định nghĩa chung của mọi dịch vụ thanh toán. Tập đầu vào được chốt cho bài; không trộn thêm dữ liệu nhận sau đó vào expected.

### 2.2. Model và kiểm tra

```mermaid
flowchart LR
    A[source checkout.payments] --> B[stg_checkout_payments]
    C[seed payment_status_map] --> D[int_payments_classified]
    B --> D
    D --> E[mart_payment_daily]
    B --> T1[Test hàng staging hợp lệ]
    B --> T2[Test key staging duy nhất]
    D --> T3[Test trạng thái đã ánh xạ]
    D --> T4[Test mart khớp fact]
    E --> T4
```

Các test được vẽ để thấy tài nguyên chúng đọc. Cách build điều phối và chặn tài nguyên phía sau còn dựa trên quan hệ test, selection và cấu hình hiệu lực, không chỉ vị trí vẽ của một hộp trên sơ đồ.

Bài dùng các tên model/test:

```text
stg_checkout_payments
int_payments_classified
mart_payment_daily
assert_stg_payment_rows_valid
assert_stg_payment_keys_unique
assert_payment_statuses_mapped
assert_daily_totals_match_facts
```

Ba model có grain lần lượt là một sự kiện đã chuẩn hóa, một sự kiện đã phân loại và một nhóm ngày có đóng góp vào metric PAID. Seed có grain một code nguồn.

### 2.3. Expected của đầu vào hợp lệ

Fact có bốn hàng với tổng amount 230. Metric chỉ tính P1, P2 và P4:

| Ngày UTC | Paid event count | Paid amount |
|---|---:|---:|
| 2026-05-01 | 2 | 160 |
| 2026-05-02 | 1 | 30 |

Toàn tập có ba sự kiện thuộc metric, tổng amount 190. P3 vẫn ở lớp fact nhưng không góp vào metric vì mapping xác nhận CANCELLED.

### 2.4. Ca lỗi độc lập

Để so ý nghĩa các lệnh, xét một input snapshot thử khác, chỉ đổi amount của P4 từ 30 thành -30. Kiểu dữ liệu và cú pháp SQL vẫn hợp lệ, nhưng điều kiện nghiệp vụ amount dương bị vi phạm.

Ca lỗi là một tình huống kiểm chứng riêng, không được cộng cùng đầu vào gốc. Expected chính vẫn là 160 và 30. Khi chạy ca lỗi trong môi trường thử, phải giữ bản dữ liệu riêng để phân biệt actual của hai trường hợp.

## 3. Các model được dùng để hiểu lệnh

Giả định source declaration đã trỏ đúng relation raw và seed được quản lý trong dự án. Các tên bảng/cột sau là schema logic của ví dụ.

### 3.1. Staging

```sql
SELECT
    'checkout' AS source_system,
    event_id,
    event_date,
    LOWER(TRIM(raw_status)) AS status_lookup_key,
    amount
FROM {{ source('checkout', 'payments') }}
```

Chuẩn hóa status được nguồn cho phép theo hợp đồng. Không lọc amount âm trong staging chỉ để che ca lỗi; giữ nó để kiểm tra phát hiện và ngăn công bố theo chính sách.

### 3.2. Phân loại bằng seed

```sql
SELECT
    p.source_system,
    p.event_id,
    p.event_date,
    p.status_lookup_key,
    p.amount,
    m.canonical_status,
    m.include_in_paid_metric,
    CASE
        WHEN m.source_status IS NULL THEN 'MISSING'
        ELSE 'MATCHED'
    END AS status_mapping_state
FROM {{ ref('stg_checkout_payments') }} p
LEFT JOIN {{ ref('payment_status_map') }} m
    ON p.status_lookup_key = m.source_status
```

Seed phải có key duy nhất và cờ boolean hợp lệ để join giữ một hàng mỗi sự kiện. Một test chỉ kiểm amount không tự phát hiện mapping trùng; cần các kiểm tra phù hợp với tài nguyên tham chiếu khi triển khai.

### 3.3. Mart theo ngày

```sql
SELECT
    event_date,
    COUNT(*) AS paid_event_count,
    SUM(amount) AS paid_amount
FROM {{ ref('int_payments_classified') }}
WHERE include_in_paid_metric = TRUE
GROUP BY event_date
```

Phép aggregate tự nó vẫn có thể tính ra một số cho ca lỗi amount âm. Điều đó cho thấy query chạy được không đồng nghĩa dữ liệu đáp ứng hợp đồng công bố.

Các model dùng materialization phù hợp với môi trường thử. Khi phân tích hành vi lệnh, cần biết view được đánh giá lúc đọc còn table lưu một kết quả theo lần chạy. Test đọc view có thể nhìn dữ liệu nguồn khác nếu nguồn tiếp tục đổi sau run.

## 4. Compile để hiểu SQL được tạo

### 4.1. Mục đích chính

Ví dụ:

```shell
dbt compile --select +mart_payment_daily --target dev
```

Lệnh yêu cầu biên dịch phạm vi được chọn trong target dev. `source()` và `ref()` được giải quyết theo cấu hình, các biểu thức Jinja được xử lý để tạo SQL phù hợp ngữ cảnh.

Có thể dùng compiled SQL để kiểm tra tên relation, điều kiện join/filter và những nhánh logic sinh bởi cấu hình. Nếu một model dùng logic tăng dần hoặc macro, cần hiểu ngữ cảnh biên dịch đang có; một compiled output không tự đại diện mọi nhánh mà các trạng thái target khác nhau có thể tạo ra.

### 4.2. Compile phát hiện được gì?

Một số lỗi dự án, tham chiếu tài nguyên hoặc Jinja có thể xuất hiện trong giai đoạn xử lý/biên dịch. Đây là tín hiệu hữu ích trước khi tạo/cập nhật model.

Nhưng compiled SQL không tự là một xác nhận đầy đủ của nền tảng rằng mọi cột tồn tại hoặc query thực thi được với quyền hiện tại. Một câu SQL sai ngữ nghĩa trên database vẫn có thể chỉ lộ lỗi khi thực thi, tùy adapter và logic biên dịch đã dùng.

Ca P4 amount -30 không nhất thiết làm compile thất bại: nó là dữ liệu không hợp lệ theo hợp đồng, không phải lỗi tạo SQL. Muốn phát hiện cần một kiểm tra thực sự đọc/đánh giá dữ liệu.

### 4.3. Compile không phải cam kết không chạm database

Quá trình biên dịch có thể dùng metadata/introspection hoặc macro thực hiện truy vấn qua adapter. Nếu dự án chứa logic biên dịch có tác động, không thể suy chỉ từ tên compile rằng mọi việc đều là thao tác đọc file cục bộ không có kết nối.

Dùng credential/target phù hợp, review macro và cấu hình của dự án. Không chạy một dự án chưa được hiểu với quyền quản trị sản xuất chỉ vì muốn xem compiled SQL.

Điều này cũng không có nghĩa compile mặc định materialize mọi model. Nó nhắc rằng hành vi thực tế phụ thuộc code và môi trường, trong khi mục đích lệnh vẫn là xử lý/biên dịch dự án.

### 4.4. Compile không phải bước bắt buộc riêng trước run

Run/build cần xử lý SQL của các tài nguyên chúng thực thi. Một lần compile riêng có ích khi cần review hoặc điều tra, nhưng không cần lặp compile chỉ để thêm một dấu thành công nếu nó không cung cấp bằng chứng mới.

Khi code, vars hoặc target thay đổi sau compile, phải kiểm tra ngữ cảnh của lần thực thi. Không lấy compiled output cũ làm bằng chứng cho một run dùng cấu hình khác.
## 5. Run để tạo hoặc cập nhật các model được chọn

### 5.1. Phạm vi công việc

Ví dụ:

```shell
dbt run --select +mart_payment_daily --target dev
```

Dấu `+` phía trước model chọn thêm các phụ thuộc phía trước theo đồ thị. Trong ví dụ, run thực thi các model SQL cần thiết của nhánh: staging, intermediate và mart, theo quan hệ mà dự án biểu diễn.

Run không tự nạp seed hoặc thực thi snapshot chỉ vì tài nguyên đó được tham chiếu trong đồ thị. Nếu `payment_status_map` chưa có ở target, model phân loại có thể lỗi khi đọc nó. Nếu relation seed đã có nhưng còn phiên bản cũ, run có thể dùng bản cũ và vẫn kết thúc thành công.

Cần xác nhận các phụ thuộc không thuộc phạm vi thực thi model đã sẵn sàng. Không dùng tên lệnh run như một từ viết tắt cho toàn bộ quy trình ingestion, nạp reference, model, test và công bố.

### 5.2. Run thực thi đúng SQL vẫn có thể tạo dữ liệu sai hợp đồng

Với input hợp lệ, kỳ vọng mart có ngày 01-05 tổng 160 và ngày 02-05 tổng 30. Với ca lỗi độc lập P4 amount -30, cùng SQL aggregate có thể tạo:

| Ngày UTC | Paid event count | Paid amount trong ca lỗi |
|---|---:|---:|
| 2026-05-01 | 2 | 160 |
| 2026-05-02 | 1 | -30 |

Đây là đầu ra số học của dữ liệu không hợp lệ, không phải expected được phép công bố. Query không nhất thiết phát sinh exception vì database hoàn toàn có thể cộng số âm.

Run thành công chỉ xác nhận các thao tác model được chọn đã thực thi theo giao thức và trả kết quả thành công. Nó không thay kiểm tra amount dương, uniqueness, mapping hoặc định nghĩa metric.

### 5.3. Materialization ảnh hưởng tác động của run

Một view có thể lưu định nghĩa truy vấn, còn một table lưu kết quả ở target. Incremental model có thể chỉ chọn một phần nguồn và cập nhật relation hiện có theo cấu hình/SQL của nó.

Với incremental model, chạy lại không tự đồng nghĩa tính lại toàn lịch sử. Một bản sửa logic có thể cần backfill hoặc một phạm vi dựng lại được xác định. Tên unique key không tự bảo đảm payload nhất quán hoặc hard delete đã được xử lý.

Trước khi dùng các tùy chọn làm lại relation, đánh giá input đủ để dựng lại, quyền ghi và phạm vi consumer. Một thao tác rebuild có thể tốn tài nguyên hoặc thay dữ liệu đã materialize; không dùng nó như bước kiểm tra mặc định cho mọi thay đổi nhỏ.

### 5.4. Run một model không tự chạy upstream

Ví dụ khác:

```shell
dbt run --select mart_payment_daily --target dev
```

Nếu không chọn các model cha, mart đọc những relation upstream đang có theo cấu hình. Nếu upstream là table cũ, mart có thể được tạo từ dữ liệu cũ. Nếu upstream chưa tồn tại, thực thi có thể lỗi.

Nếu upstream là view, query có thể đọc dữ liệu mới hơn bên dưới tại lúc thực thi. Điều đó không tương đương mọi upstream đã được chạy, kiểm tra hoặc cùng chốt ở một snapshot.

Chọn riêng model phù hợp khi đã có bằng chứng các phụ thuộc đáp ứng nhu cầu hiện tại. Không thêm hoặc bỏ `+` theo thói quen mà không xem tập tài nguyên cần được làm mới.

## 6. Test để đánh giá các điều kiện đã viết

### 6.1. Data test đọc dữ liệu đang có

Bài dùng SQL data test trả ra những hàng vi phạm điều kiện. Ví dụ `tests/assert_stg_payment_rows_valid.sql`:

```sql
SELECT
    source_system,
    event_id,
    event_date,
    amount
FROM {{ ref('stg_checkout_payments') }}
WHERE event_id IS NULL
   OR event_date IS NULL
   OR amount IS NULL
   OR amount <= 0
```

Với input hợp lệ của bài, query cần không có hàng vi phạm. Với ca P4 amount -30, query trả P4 nếu staging relation đang phản ánh ca lỗi đó.

Ví dụ chạy riêng kiểm tra:

```shell
dbt test --select assert_stg_payment_rows_valid --target dev
```

Lệnh không làm mới staging, seed hoặc mart trước khi kiểm tra. Nếu staging table còn bản cũ hợp lệ, test có thể đạt dù source hiện tại đã có P4 âm nhưng chưa được đưa vào bảng đang kiểm. Nếu staging là view trên source mới, kết quả có thể phản ánh dữ liệu mới tại lúc đọc.

Vì vậy, ghi rõ relation/snapshot nào được test và input coverage của nó. Không lấy test pass trên một bảng cũ làm bằng chứng cho candidate mới chưa tạo.

### 6.2. Không chỉ kiểm tra số lượng null hoặc dữ liệu âm

Kiểm tra uniqueness của grain sự kiện:

```sql
SELECT
    source_system,
    event_id,
    COUNT(*) AS row_count
FROM {{ ref('stg_checkout_payments') }}
GROUP BY source_system, event_id
HAVING COUNT(*) > 1
```

Kiểm tra trạng thái đã có mapping:

```sql
SELECT
    source_system,
    event_id,
    status_lookup_key
FROM {{ ref('int_payments_classified') }}
WHERE status_mapping_state <> 'MATCHED'
   OR canonical_status IS NULL
   OR include_in_paid_metric IS NULL
```

Hai test phục vụ hai điều kiện khác nhau. Một seed trùng key có thể nhân fact; một status mới chưa được mapping có thể làm metric thiếu đóng góp. Cần kiểm tra seed/cardinality theo hợp đồng, không chỉ kiểm amount đầu vào.

Model của fixture có grain một sự kiện; do đó key duy nhất là yêu cầu phù hợp ở staging này. Với raw có grain delivery và cho phép giao lại, cùng test uniqueness trên Event ID có thể không phù hợp. Đừng sao chép test sang model khác mà bỏ qua grain.

### 6.3. Pass, fail, warn, error và skipped khác nhau

| Trạng thái quan sát | Cách hiểu cần xác minh | Bước điều tra điển hình |
|---|---|---|
| Pass | Không đạt điều kiện thất bại theo cấu hình test trên dữ liệu đã đọc | Xác nhận test đúng phạm vi/candidate và bao phủ điều cần biết |
| Fail | Test đã đánh giá và phát hiện mức vi phạm bị coi là lỗi | Xem hàng vi phạm, hợp đồng và quyết định công bố |
| Warn | Điều kiện được đánh giá như cảnh báo theo cấu hình | Xem chính sách chấp nhận/cảnh báo; không tự coi dữ liệu hoàn toàn sạch |
| Error | Test không hoàn tất đúng, ví dụ SQL, quyền hoặc relation có vấn đề | Sửa điều kiện thực thi rồi kiểm tra lại, không suy không có vi phạm |
| Skipped | Node không được thực hiện trong run này, thường do phụ thuộc/điều kiện điều phối | Xác định lý do; không coi như pass |

Các trạng thái và chi tiết có thể được biểu diễn khác giữa giao diện/kết quả chạy, nhưng ý nghĩa không nên bị gộp thành “đã test”. Một node không chạy không cung cấp bằng chứng về dữ liệu của nó.

Theo cấu hình thông dụng của SQL data test, có hàng vi phạm có thể tạo lỗi; dự án có thể thay severity, biểu thức tính failure hoặc ngưỡng. Do đó, test pass không luôn có nghĩa query vi phạm tuyệt đối trả 0 hàng. Cần review cả SQL lẫn cấu hình hiệu lực nếu kết luận yêu cầu không có vi phạm nào.

Với các điều kiện bắt buộc của fixture, mục tiêu là không có hàng vi phạm và lỗi phải được xem là lỗi chặn. Không giảm severity hoặc nới ngưỡng chỉ để ca P4 âm chuyển sang màu xanh.

### 6.4. Test không sửa dữ liệu

Nếu P4 vi phạm, test cung cấp bằng chứng để điều tra. Nó không tự đổi amount thành dương, xóa P4 hoặc biết đó là lỗi nguồn hay lỗi adapter.

Giữ raw/reference và phân loại nguyên nhân. Nếu cần sửa dữ liệu nguồn hoặc logic, thực hiện theo hợp đồng; sau đó làm mới đúng model và kiểm tra phạm vi bị ảnh hưởng. Không sửa expected cho khớp output đang sai.

### 6.5. Test dữ liệu khác kiểm tra độ mới nguồn

Một bảng có thể duy nhất và amount hợp lệ nhưng đã cũ nhiều ngày. SQL test trong bài không tự đánh giá mọi yêu cầu độ mới.

Nếu dự án có kiểm tra source freshness hoặc các phép kiểm độ mới khác, cần cấu hình trường thời gian/ranh giới và thực thi chúng theo mục tiêu riêng. Không suy một lệnh test hoặc build đã tự thực hiện mọi kiểm tra freshness ngoài tập được chọn và hỗ trợ.

Tương tự, nguồn có một hàng mới chưa chứng minh nó đã gửi đủ mọi giao dịch trước đó. Freshness, completeness và tính đúng metric là các chiều kiểm chứng khác nhau.

## 7. Build để thực thi tài nguyên và test theo đồ thị

### 7.1. Phạm vi tích hợp của build

Ví dụ:

```shell
dbt build --select +mart_payment_daily --target dev
```

Trong đồ thị của bài, khi selection và cấu hình chọn đủ các tài nguyên liên quan, build có thể nạp seed mapping, thực thi các model và các test được chọn theo phụ thuộc. Nó giúp tổ chức việc kiểm chứng với công việc tạo dữ liệu trong cùng một lần invocation.

Một source vẫn là tài nguyên đầu vào do bên cấp dữ liệu tạo; build không tự thay ingestion. Một snapshot không nằm trong đồ thị/selection cần thiết của nhánh mart cũng không tự được cập nhật chỉ vì tồn tại trong cùng dự án.

Nếu một model phụ thuộc snapshot qua ref và snapshot được chọn trong phạm vi build, cần đánh giá chu kỳ quan sát và khả năng snapshot tương ứng. Không xem build của một nhánh bất kỳ như lịch thu snapshot cho toàn dự án.

### 7.2. Thất bại của test upstream có thể chặn downstream

Giả định `assert_stg_payment_rows_valid` được chọn, là test chỉ có staging làm parent và được cấu hình lỗi chặn. Với ca P4 âm:

```text
staging được tạo/cập nhật
    -> test staging đánh giá P4 là vi phạm
    -> test thất bại
    -> các tài nguyên downstream bị phụ thuộc chặn có thể bị skipped
```

Trong nhánh minh họa, mục tiêu là không cho intermediate/mart mới tiếp tục được xây dựng từ staging vi phạm. Cần xác nhận selection/test dependencies thực tế trong log/kết quả chạy thay vì chỉ mong đợi tên build tự bảo đảm mọi test đã có mặt.

Một test có nhiều parent, ví dụ so mart với fact, có quan hệ điều phối khác một test đơn-parent trên staging. Nó cần cả relation đầu vào để kiểm tra và thường chỉ đánh giá được sau khi những tài nguyên đó đã có. Không suy nó có thể chặn việc tạo chính mart trước khi mart tồn tại.

Test với severity cảnh báo hoặc một test không được chọn không tự tạo cùng hành vi chặn như test lỗi bắt buộc. Cấu hình nâng cảnh báo thành lỗi, nếu có, cũng cần được kiểm soát rõ trong workflow.

### 7.3. Build không phải transaction cho toàn DAG

Tại lúc test staging thất bại, seed hoặc staging có thể đã được cập nhật. Các model khác đã thành công trước đó không tự biến mất hoặc quay về phiên bản cũ trên mọi nền tảng.

Một relation mart cũ có thể vẫn còn ở target nếu mart mới bị skipped. Consumer đọc relation cũ không tự biết nó chưa được làm mới. Cần publication/quality status và độ mới rõ, không gắn giờ invocation mới lên mart cũ như thể nó vừa được xác nhận.

Trong trường hợp test chỉ phát hiện lỗi sau mart được tạo, relation mart mới có thể đã tồn tại trước khi test trả fail. Build không tự bảo đảm consumer không thể đọc mọi đầu ra chưa đạt trong suốt run.

Nếu yêu cầu chỉ phục vụ dữ liệu đã kiểm chứng, cần candidate/schema/snapshot và giao thức công bố thích hợp với nền tảng. Chạy build là một phần của quy trình đó, không thay toàn bộ ranh giới release.

### 7.4. Build thành công cũng cần đọc đúng coverage

Build chỉ đánh giá tài nguyên và test được chọn theo cấu hình. Nó không tự kiểm tra logic chưa có test, consumer ngoài đồ thị hoặc mọi partition lịch sử của một incremental model.

Một input hợp lệ có expected 160 và 30. Muốn kết luận build của fixture đã đạt, cần có bằng chứng actual từ đúng nguồn/seed/target, các test bắt buộc đã chạy và đầu ra khớp contract. Bài chỉ cung cấp expected, không giả lập một log success đã thực thi.
## 8. Chọn đúng tài nguyên trước khi chọn lệnh

### 8.1. Selection là một phần của ý định công việc

Các ví dụ sau minh họa phạm vi khác nhau:

```shell
dbt run --select mart_payment_daily --target dev
```

Chọn model mart, dùng những relation phụ thuộc đã có. Hữu ích khi chỉ cần tạo lại đầu ra từ các upstream đã được xác nhận phù hợp.

```shell
dbt run --select +mart_payment_daily --target dev
```

Chọn thêm các model upstream của mart theo đồ thị, nhưng run vẫn không tự trở thành lệnh nạp seed hoặc chạy test.

```shell
dbt build --select +mart_payment_daily --target dev
```

Thực thi phạm vi tài nguyên và test được build chọn theo đồ thị/cấu hình. Trong ví dụ, seed mapping là một parent qua ref; cần xem selection hiệu lực để biết nó và các test có thực sự nằm trong run không.

Dấu `+` phía sau một tài nguyên có thể mở rộng lựa chọn tới các node downstream. Điều đó hữu ích khi một model thay đổi ảnh hưởng nhiều bên tiêu thụ, nhưng có thể mở phạm vi công việc lớn hơn nhu cầu. Không thêm cả hai chiều nếu chưa xem đồ thị.

### 8.2. Liệt kê trước khi thực thi một phạm vi chưa rõ

Ví dụ:

```shell
dbt ls --select +mart_payment_daily --output name --target dev
```

Danh sách giúp review tập tài nguyên được giải quyết theo selector. Nếu cần đánh giá từng loại, xem cả resource type và quan hệ phụ thuộc bằng cách hiển thị/metadata phù hợp của môi trường.

`ls` không tạo/cập nhật các model để chứng minh chất lượng dữ liệu. Nó giúp xác nhận phạm vi công việc, không thay run/test/build.

Nếu đổi từ run sang build, không mặc định danh sách thao tác cuối giống hệt. Cùng selector nhưng các lệnh hỗ trợ các loại tài nguyên khác nhau; test có thể được chọn gián tiếp từ model theo chính sách indirect selection của dự án/lệnh.

### 8.3. Test được chọn gián tiếp cần được hiểu

Khi chọn model, dbt có thể đưa các test liên quan vào phạm vi theo cơ chế indirect selection. Với một test chỉ đọc staging, việc chọn staging và các điều kiện selection thường dễ hình dung hơn một test đọc cả mart lẫn fact.

Với test nhiều parent, kiểm tra tài nguyên nào được chọn, tài nguyên nào chỉ được tham chiếu từ relation có sẵn và lúc nào test đủ điều kiện thực thi. Các chế độ lựa chọn gián tiếp hoặc selector cấu hình có thể làm phạm vi khác nhau.

Không khẳng định một build đã kiểm tra mọi quan hệ chỉ vì tên model nằm trong selection. Xem node test thực tế có được thực thi, bị loại hay skipped. Nếu một test là điều kiện bắt buộc để phát hành, đưa điều kiện đó vào workflow/selector được quản lý thay vì dựa vào phỏng đoán.

### 8.4. Biên target và source cũng cần kiểm chứng

`--target dev` lựa chọn ngữ cảnh kết nối/cấu hình theo môi trường. Nó không tự chứng minh source schema, var, đường dẫn hoặc quyền đang trỏ đúng tập dữ liệu thử.

Một job có thể ghi schema dev nhưng đọc raw sản xuất nếu source declaration được cấu hình như vậy. Điều đó có thể được cho phép theo thiết kế, nhưng phải là quyết định rõ về quyền và dữ liệu nhạy cảm.

Kiểm tra relation cuối của source/model/seed, adapter và định danh kết nối. Không ghi credential vào ví dụ lệnh, log hoặc artifact để tiện điều tra. Quyền tại nền tảng cần giới hạn phạm vi thực sự có thể đọc/ghi, không chỉ dựa vào tên target.

## 9. Test nhiều parent để so mart với fact

Model chạy đúng cú pháp nhưng metric có thể khác fact do điều kiện lọc hoặc group sai. Một test riêng có thể so kết quả tính từ `int_payments_classified` với relation mart đang có.

Ví dụ `tests/assert_daily_totals_match_facts.sql`:

```sql
WITH expected AS (
    SELECT
        event_date,
        COUNT(*) AS paid_event_count,
        SUM(amount) AS paid_amount
    FROM {{ ref('int_payments_classified') }}
    WHERE include_in_paid_metric = TRUE
    GROUP BY event_date
), actual AS (
    SELECT
        event_date,
        paid_event_count,
        paid_amount
    FROM {{ ref('mart_payment_daily') }}
)
SELECT
    COALESCE(e.event_date, a.event_date) AS event_date,
    e.paid_event_count AS expected_count,
    a.paid_event_count AS actual_count,
    e.paid_amount AS expected_amount,
    a.paid_amount AS actual_amount
FROM expected e
FULL OUTER JOIN actual a
    ON e.event_date = a.event_date
WHERE e.event_date IS NULL
   OR a.event_date IS NULL
   OR e.paid_event_count IS DISTINCT FROM a.paid_event_count
   OR e.paid_amount IS DISTINCT FROM a.paid_amount
```

Cú pháp FULL OUTER JOIN và null-safe comparison cần điều chỉnh nếu hệ quản trị đích không hỗ trợ dạng này. Test giả định event_date không null, mart duy nhất theo ngày và không có nhóm rỗng bắt buộc ngoài tập đóng góp của fixture. Những điều kiện đó cần kiểm tra riêng.

### 9.1. Test này chứng minh sự nhất quán, chưa chứng minh mọi quy tắc đầu vào

Nếu P4 âm đã đi vào fact và mart cùng cộng -30 đúng số học, query đối chiếu có thể không trả vi phạm. Hai bên nhất quán với nhau nhưng cùng chứa dữ liệu trái hợp đồng amount dương.

Đó là lý do `assert_stg_payment_rows_valid` vẫn cần thiết. Không viết một test aggregate rồi coi nó bao phủ mọi kiểm tra của từng fact.

Ngược lại, test amount dương có thể đạt trong khi mart dùng nhầm ngày nhóm. Cần test phụ thuộc có khả năng phát hiện kết quả mart không khớp contract.

Với fixture nhỏ, bảng expected độc lập 160 và 30 là một lớp kiểm tra bổ sung, giúp phát hiện lỗi mà cả fact và query đối chiếu có thể cùng mắc.

### 9.2. Test chạy khi đủ relation, không trước mọi tác động

Query trên đọc cả fact và mart. Nếu mart chưa tồn tại, test có thể error thay vì fail do dữ liệu. Nếu mart đã tồn tại từ run cũ, test có thể phát hiện mismatch do chưa làm mới, không nhất thiết do công thức mart mới sai.

Trong build, test cần các relation theo đồ thị của nó. Dù test cuối thất bại, mart có thể đã được ghi. Nếu muốn tránh người dùng thấy candidate chưa được kiểm, cần ranh giới công bố ngoài kết luận của query test.

## 10. Đọc kết quả của đúng invocation

### 10.1. Xác nhận ngữ cảnh trước khi đọc trạng thái

Một biên bản chạy nên có:

```text
invocation/run identity
Git/code revision và phiên bản dbt/adapter đã dùng
command, selection, target và các override/vars có ý nghĩa
source/input snapshot hoặc coverage đã chốt
seed/reference version thực sự đã nạp
tài nguyên được chọn và kết quả từng node
candidate/publication reference nếu có
```

Không chỉ chụp một dòng `PASS` mà bỏ tên test, target và thời điểm. Một kết quả pass trên staging cũ hoặc schema khác không chứng minh candidate đang review đã được kiểm.

### 10.2. Compiled SQL và kết quả thực thi có vai trò khác nhau

Trong một cấu hình dự án thông dụng, output được lưu dưới thư mục target đã cấu hình. Có thể xem SQL được biên dịch, metadata đồ thị như manifest và artifact kết quả chạy mà lệnh/môi trường sinh ra.

Đối với những invocation tạo kết quả tài nguyên như run, test hoặc build, `run_results.json` có thể cung cấp trạng thái node, thông tin thời gian, message và số failure khi phù hợp. `manifest.json` mô tả tài nguyên/phụ thuộc/cấu hình đã được giải quyết theo ngữ cảnh dự án.

Không ghép manifest của code mới với run results cũ rồi coi là cùng một lần chạy. Các lần thực thi có thể ghi đè artifact trong cùng đường output; cần lưu/reference theo invocation khi muốn review, so sánh hoặc điều tra lâu dài.

Artifact không tự là snapshot toàn bộ dữ liệu nguồn/đích. Nó hỗ trợ truy vết những gì đã được cấu hình và thực hiện, nhưng tái lập số liệu còn cần input/reference version và dữ liệu có thể đọc lại.

### 10.3. Đọc nguyên nhân của node không thành công

Nếu model error, xem compiled/executed SQL, quyền, relation, schema và thông tin nền tảng. Nếu test fail, xem query điều kiện và tập vi phạm theo phạm vi có quyền truy cập.

Nếu node skipped, tìm node/điều kiện phía trước đã chặn nó. Không chạy thêm mỗi node skipped một cách mù quáng trước khi xử lý nguyên nhân upstream; việc đó có thể bỏ qua cổng chất lượng mà build vừa áp dụng.

Nếu warning được phép tiếp tục, ghi rõ policy và trách nhiệm xử lý. Không để hệ thống báo run success khiến mọi warning quan trọng biến mất khỏi báo cáo chất lượng.

### 10.4. Bằng chứng của data failure khác SQL error

Ca P4 âm có thể cho một test fail với key P4 làm bằng chứng. Một lỗi `relation does not exist` không phải bằng chứng rằng P4 hợp lệ hoặc không hợp lệ; test chưa đánh giá được dữ liệu.

Lỗi quyền cũng cần phân biệt với không có dữ liệu. Không mở quyền quản trị rộng để chữa một lần test thiếu quyền đọc một relation cụ thể. Xác định principal, tài nguyên và thao tác thực sự cần cho công việc.

## 11. Chọn quy trình theo câu hỏi đang giải quyết

### 11.1. Chỉ cần review SQL sinh ra

Dùng compile trên phạm vi và target phù hợp, xem relation/biểu thức được tạo và ngữ cảnh vars. Không gọi đó là đã kiểm chứng output dữ liệu.

Nếu dự án có macro gọi database ở compile time, xem tác động trước khi thực thi. Dùng môi trường và quyền phù hợp với cả code đang được review, không chỉ với tên lệnh.

### 11.2. Điều tra một kiểm tra trên relation đã tồn tại

Dùng test theo tên hoặc selection đã xác nhận. Ghi rõ relation/snapshot đang được kiểm tra. Nếu relation chưa có hoặc quá cũ, cần tạo/làm mới đúng phần trước khi xem kết quả như bằng chứng cho dữ liệu mới.

Không nhất thiết build cả dự án để kiểm một điều kiện cục bộ trên dữ liệu đã chốt. Chọn phạm vi đủ để trả lời câu hỏi và các kiểm tra liên quan cần thiết.

### 11.3. Làm mới model khi upstream/reference đã sẵn sàng

Run một nhánh hoặc một model phù hợp với nhu cầu. Nếu còn cần xác nhận chất lượng, chạy những test được quản lý cho candidate hoặc chọn build thay vì coi run success là đủ.

Với model có nguồn ngoài dự án, kiểm tra ingestion đã đạt mốc cần thiết. Source declaration và đồ thị ref không tự làm một file chưa đến hoặc một partition thiếu trở nên sẵn sàng.

### 11.4. Kiểm chứng thay đổi của một nhánh end-to-end

Build trên nhánh có selection được review giúp kết hợp nạp/thực thi và test các tài nguyên phù hợp. Giữ expected hoặc các invariant độc lập để bảo vệ metric, nhất là khi thay đổi công thức.

Không tự thêm một run sau build thành công rồi test lại mọi thứ nếu không có thay đổi hoặc mối lo chưa giải quyết. Lần ghi thêm còn có thể thay dữ liệu nếu source đã đổi, khiến bằng chứng trước đó không còn mô tả cùng candidate.

### 11.5. Phát hành dữ liệu đã kiểm chứng

Workflow có thể chờ nguồn/phụ thuộc, tạo candidate, chạy build/test đúng phạm vi, kiểm tra diff và công bố snapshot/view theo giao thức của nền tảng.

Cần xác định điểm thất bại nào giữ bản đang phục vụ trước đó, cách hiển thị độ mới và cách retry. Một candidate lỗi không được tự gắn nhãn đã công bố chỉ vì run ingestion của cùng workflow thành công.

Nếu build trực tiếp vào nơi phục vụ là lựa chọn của hệ thống, phải hiểu các relation có thể được nhìn thấy trong quá trình chạy và giới hạn rollback. Đó là một quyết định release cần được ghi rõ, không phải một bảo đảm ngầm của build.

## 12. Tự đối chiếu bốn lệnh trên ca dữ liệu âm

Giả định source đã chuyển sang snapshot thử có P4 = -30, seed đúng phiên bản và staging/ref được giải quyết đúng target. Các kết quả dưới là hành vi có thể dự kiến theo thiết kế, không phải log thực thi.

| Công việc | Kết quả có thể có | Cách diễn giải |
|---|---|---|
| Compile model | Thành công | SQL tạo được; dữ liệu âm chưa được kiểm tra bởi bước này |
| Run các model | Thành công, mart ngày 02-05 = -30 | Nền tảng tính đúng câu lệnh trên input sai hợp đồng |
| Test row-validity trên staging mới | Fail do P4 | Điều kiện amount dương đã phát hiện vi phạm |
| Build nhánh với test upstream bắt buộc được chọn | Fail và có downstream bị skipped theo phụ thuộc | Chất lượng upstream chặn việc xây tiếp nhánh theo đồ thị/cấu hình |
| Test đối chiếu mart/fact sau khi cả hai đã dùng dữ liệu âm | Có thể pass | Hai đầu ra nhất quán số học, chưa chứng minh input hợp lệ |
| Test trên staging table cũ vẫn có P4 = 30 | Có thể pass | Chứng minh dữ liệu cũ đang đọc, không chứng minh source/candidate mới |

Một kiểu lỗi không cần khiến mọi lệnh đều thất bại. Sự khác biệt giữa chúng chính là thông tin giúp chọn đúng bước tiếp theo: xem code, sửa thực thi, phân giải dữ liệu hay kiểm soát công bố.
## 13. Bài tập củng cố

Dùng đúng bốn sự kiện, seed và đồ thị ở mục 2. Ca P4 âm là một input snapshot độc lập, không được cộng thêm vào dữ liệu hợp lệ ban đầu.

### Bài 1: Chọn lệnh theo câu hỏi

Chọn lệnh phù hợp nhất để: xem SQL sau Jinja; tạo lại một model với upstream đã xác nhận; đánh giá một SQL data test trên relation đang có; và thực thi/kiểm tra một nhánh tài nguyên theo đồ thị. Có bắt buộc chạy đủ bốn lệnh nối tiếp trong mọi trường hợp không?

### Bài 2: Compile thành công chứng minh gì?

Vì sao ca P4 amount -30 có thể compile thành công? Có thể từ compile success kết luận mọi cột nguồn tồn tại, quyền thực thi đủ và metric hợp lệ không? Compile có phải lời hứa không bao giờ kết nối hoặc truy vấn nền tảng đích không?

### Bài 3: Run có đọc seed mới chưa?

File CSV mapping vừa được sửa nhưng relation seed còn bản cũ. Chỉ chạy `dbt run --select +mart_payment_daily` có tự nạp lại file CSV không? Model có thể vẫn chạy thành công với mapping cũ ra sao?

### Bài 4: Phạm vi selector

So sánh chọn `mart_payment_daily` với `+mart_payment_daily` khi dùng run. Vì sao thêm dấu `+` không tự làm run thực thi data test hoặc mọi loại tài nguyên? Trước một selector chưa rõ, có thể dùng công việc nào để review danh sách?

### Bài 5: Test trên dữ liệu nào?

Source đã có P4 âm nhưng staging là table chưa làm mới và vẫn có P4 = 30. Nếu row-validity test đạt, nó chứng minh điều gì và chưa chứng minh điều gì? Nếu test error vì staging không tồn tại thì có thể coi đó là không có vi phạm không?

### Bài 6: Test metric không thay test input

Trong ca lỗi, fact và mart đều dùng P4 = -30 và cùng công thức lọc PAID. Vì sao test so mart với fact có thể đạt? Tính tổng PAID của ca lỗi và nêu kiểm tra nào trực tiếp phát hiện điều kiện amount dương bị vi phạm.

### Bài 7: Build bị chặn

Giả định test row-validity trên staging được chọn và cấu hình lỗi bắt buộc. Khi nó fail, downstream bị skipped có nghĩa đã test pass hay chưa chạy? Có thể mặc định seed/staging đã thành công đều rollback và mart cũ biến mất không?

### Bài 8: Test nhiều parent

Test so mart với fact cần đọc cả hai relation. Vì sao không dùng riêng test đó làm bằng chứng mart chưa bao giờ được ghi trước khi lỗi được phát hiện? Nếu muốn consumer chỉ thấy bản đạt kiểm tra, cần ranh giới nào ngoài việc chạy build?

### Bài 9: Đọc artifact

Một người lấy run_results từ lần test hôm qua và manifest của code vừa sửa hôm nay để báo candidate mới đã đạt. Thông tin nào cần khớp theo invocation, target, input và logic để dùng các artifact như bằng chứng? Artifact có tự chứa toàn bộ dữ liệu cần tái lập không?

### Bài 10: Quy trình phát hành

Build một nhánh đã thành công với input hợp lệ, không có thay đổi hoặc nghi ngờ mới. Có cần tự chạy thêm run rồi test lại toàn dự án để làm kết quả đáng tin hơn không? Nếu source đã thay đổi giữa hai bước, điều gì xảy ra với phạm vi bằng chứng trước đó?

## 14. Tự đối chiếu

**Bài 1.** Compile để xem SQL/ngữ cảnh được tạo; run để thực thi model; test để đánh giá các test được chọn; build để phối hợp tài nguyên và test được chọn theo phụ thuộc. Không bắt buộc lặp cả bốn. Chọn bước giải quyết câu hỏi còn thiếu và các phụ thuộc thực sự cần thiết.

**Bài 2.** -30 vẫn là một số hợp lệ đối với SQL nên không nhất thiết tạo lỗi biên dịch. Compile không tự kiểm dữ liệu hoặc đảm bảo query thực thi được trong mọi điều kiện. Quá trình compile có thể dùng metadata hoặc macro truy vấn qua adapter, nên không mặc định hoàn toàn không chạm nền tảng đích; vẫn cần target/quyền và code phù hợp.

**Bài 3.** Không. Run thực thi model, không tự cập nhật seed CSV. Nếu relation seed cũ tồn tại và có schema mà model đọc được, các model có thể dùng nó rồi kết thúc thành công. Cần nạp đúng version reference hoặc chọn một workflow/build có phạm vi tài nguyên và điều kiện kiểm chứng đúng.

**Bài 4.** Chọn riêng mart dùng các relation cha đang có; dấu `+` phía trước mở thêm upstream theo DAG. Lệnh vẫn giới hạn loại công việc mà run thực thi. Dùng `dbt ls` với selector phù hợp và xem resource type/phụ thuộc để review phạm vi, rồi xác nhận các test được chọn gián tiếp trong workflow thực tế.

**Bài 5.** Test đạt trên staging table cũ mà nó đọc, chưa chứng minh input source hoặc candidate mới hợp lệ. Nếu test error do relation không tồn tại, nó chưa hoàn tất đánh giá điều kiện; không được coi là pass hoặc không có vi phạm. Cần đúng target, relation và input coverage khi báo kết quả.

**Bài 6.** Hai bên có thể cùng tính đúng số học từ một đầu vào trái hợp đồng nên không có mismatch. Tổng PAID là `100 + 60 - 30 = 130`, thay vì 190 của input hợp lệ. `assert_stg_payment_rows_valid` với điều kiện amount <= 0 trực tiếp trả P4 làm hàng vi phạm. Test metric và test input có vai trò bổ sung.

**Bài 7.** Skipped nghĩa node không được thực hiện trong invocation đó, không có bằng chứng pass. Build không phải transaction toàn DAG; seed/staging đã ghi có thể còn, còn mart cũ có thể vẫn tồn tại nếu mart mới chưa chạy. Cần nhìn trạng thái từng node và bản dữ liệu thực sự đang được phục vụ.

**Bài 8.** Test cần mart tồn tại để đọc, nên mart có thể đã được tạo trước khi test cho kết quả. Cần candidate/schema/snapshot hoặc giao thức công bố phù hợp để chỉ chuyển consumer sang bản đã xác nhận. Test sau ghi không tự thu hồi dữ liệu mà consumer đã đọc.

**Bài 9.** Cần invocation/run identity, code revision, phiên bản dbt/adapter, command/selection, target/vars, source/seed/input coverage và candidate references nhất quán. Hai artifact khác lần chạy không tự ghép thành bằng chứng cho candidate mới. Artifact hỗ trợ mô tả/thực thi/phụ thuộc, không tự lưu toàn bộ source và reference data để tái tạo số liệu.

**Bài 10.** Không cần lặp tác vụ nếu không có thay đổi, lỗi hoặc mối lo chưa giải quyết. Chuyển sang công bố/hoàn tất theo quy trình đã định. Một run thêm có thể dùng source mới, tạo candidate khác; khi đó test trước không còn tự chứng minh dữ liệu vừa được ghi lại đã đạt trên cùng phạm vi.

## 15. Hợp đồng cho một công việc dbt

Trước khi thực thi, có thể ghi ý định ngắn gọn:

```text
Mục tiêu:
    review SQL, làm mới model, điều tra test hay kiểm chứng/phát hành một nhánh?

Ngữ cảnh:
    project/code version, dbt/adapter, target và source/reference scope

Lựa chọn:
    selector, loại tài nguyên, upstream/downstream và test liên quan
    các relation có sẵn nào được phép dùng thay vì làm mới?

Kết quả cần đọc:
    node thực sự chạy, status, failure/error/skipped và bằng chứng dữ liệu
    artifact/reference của đúng invocation

Công bố:
    candidate nào đã đạt, đầu vào nào được bao phủ
    điều kiện chuyển bản phục vụ và hành vi khi có lỗi
```

Trong fixture, compile giúp xem SQL; run có thể tạo mart; test đánh giá những điều kiện cụ thể; build gắn các công việc được chọn với đồ thị và kiểm tra. Ca amount âm cho thấy vì sao bốn mức đó không được đánh đồng.

Chọn lệnh theo mục đích và xác nhận đúng phạm vi giúp tiết kiệm thao tác mà vẫn giữ bằng chứng rõ. Kết luận đáng tin phải nói được tài nguyên nào đã được tạo, dữ liệu nào đã được kiểm và bản nào đã được công bố, thay vì chỉ ghi một lệnh dbt đã kết thúc thành công.