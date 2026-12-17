# Quản lý full refresh, backfill và khôi phục model lỗi

Một model incremental có thể chạy thành công mỗi ngày nhưng vẫn giữ dữ liệu lịch sử được tính bằng công thức cũ. Một lần chạy lại có thể sửa lỗi kết nối nhưng không sửa những dòng nằm ngoài bộ lọc incremental. Ngược lại, full refresh có thể làm lại nhiều dữ liệu hơn cần thiết, gây tải lớn hoặc làm mất phần lịch sử không còn ở nguồn.

Vận hành phục hồi bắt đầu bằng xác định trạng thái dữ liệu cần đạt, sau đó chọn phạm vi xử lý phù hợp. Lệnh chạy chỉ là một bước trong kế hoạch gồm đầu vào, mã nguồn, phạm vi ghi, kiểm tra kết quả, công bố và phương án quay lui.

Bài học thuộc chương **Vận hành dbt** của module **DATA_ENGINEERING**. Nội dung áp dụng cho luồng biến đổi dữ liệu theo lô trong warehouse và lakehouse, có liên hệ với điều phối, chất lượng, lineage và các tác vụ DataOps. Khi dbt cùng vận hành với Spark hoặc công cụ ingestion khác, phục hồi model phải thống nhất với snapshot nguồn, lịch tác vụ và quyền truy cập của cả pipeline.

Sau bài học, người học có thể:

- Chọn giữa chạy lại, backfill theo phạm vi, full refresh và phục hồi từ bản dữ liệu đã giữ.
- Hiểu tác động của incremental filter, unique key và chiến lược ghi khi xử lý lại dữ liệu.
- Thiết kế một backfill có thể chạy lặp mà không nhân đôi hoặc bỏ sót dữ liệu.
- Phân biệt trạng thái lệnh, trạng thái relation và trạng thái công bố dữ liệu.
- Lập một quy trình phục hồi có bằng chứng trước/sau và điểm tiếp tục rõ ràng.

> Toàn bộ lệnh, cấu hình, SQL, mã giả và số liệu trong bài là minh họa học tập, chưa được thực thi. Các ví dụ chính dùng cú pháp quen thuộc của dbt Core 1.x với PostgreSQL và giả định đã kiểm tra adapter hỗ trợ chiến lược được nêu. Chúng không phải script sẵn sàng chạy trong production. Tên relation, quyền, giao dịch, khả năng swap/restore và cờ CLI phải được đối chiếu theo đúng dbt engine, phiên bản adapter và nền tảng thực tế.

## 1. Bốn thao tác thường bị gọi chung là “chạy lại”

| Thao tác | Mục tiêu | Trạng thái được xử lý | Điều không tự xảy ra |
|---|---|---|---|
| Retry/chạy lại một bước | Hoàn thành công việc gặp lỗi | Phạm vi của lần chạy được chọn lại | Không tự sửa nguyên nhân hoặc mở rộng bộ lọc lịch sử |
| Backfill | Tính hoặc thay thế dữ liệu cho một phạm vi đã định nghĩa | Một khoảng ngày, tập khóa, partition hoặc toàn lịch sử theo kế hoạch | Không tự tồn tại chỉ vì truyền một cặp biến ngày |
| Full refresh | Xây dựng lại relation incremental từ truy vấn không chạy theo nhánh incremental thông thường | Toàn bộ kết quả mà model hiện tại thực sự trả về | Không khôi phục dữ liệu nguồn đã mất hoặc bỏ qua mọi bộ lọc trong SQL |
| Restore/phục hồi bản đã giữ | Đưa dữ liệu về một trạng thái có sẵn trước đó | Backup, snapshot vật lý hoặc phiên bản dữ liệu được nền tảng hỗ trợ | Không tự sửa lỗi logic khiến sự cố tái diễn |

Backfill là mục tiêu xử lý dữ liệu, không phải một lệnh dbt duy nhất có ngữ nghĩa giống nhau cho mọi dự án. Một backfill có thể dùng full refresh, upsert theo khóa, thay partition hoặc một cơ chế được thiết kế riêng. Cần nói rõ “backfill cái gì, từ nguồn nào, vào đâu và theo cách ghi nào”.

Full refresh không đồng nghĩa restore. Nếu công thức đã sửa và nguồn đầy đủ, xây lại có thể tạo trạng thái đúng hơn bản cũ. Nếu nguồn chỉ giữ bảy ngày còn bảng đích chứa ba năm, xây lại từ nguồn hiện tại có thể làm mất phần lịch sử; restore từ bản trước có thể cần thiết để giữ lịch sử trước khi lập kế hoạch sửa có chọn lọc.

## 2. Mô tả một sự cố bằng trạng thái, không chỉ bằng exit code

Một sự cố cần ít nhất ba góc nhìn:

1. **Trạng thái xử lý:** dbt đã biên dịch, thực thi, test hoặc bỏ qua tài nguyên nào?
2. **Trạng thái dữ liệu:** relation có tồn tại không, chứa phiên bản dữ liệu nào, có đầy đủ phạm vi cần thiết không?
3. **Trạng thái phục vụ:** consumer đang đọc relation nào và dữ liệu đó đã được chấp nhận hay chưa?

Một model có status success có thể đã ghi dữ liệu trước khi data test thất bại. Một model có status error có thể chưa chạm đích, đã thay đổi một phần hoặc đã hoàn thành ghi nhưng mất kết nối trước lúc nhận phản hồi, tùy adapter và giai đoạn lỗi. Một model skipped có thể còn bảng cũ từ lần trước; skipped không tự nghĩa là bảng rỗng hoặc đã bị xóa.

Do đó, câu “job đỏ nên dữ liệu chưa đổi” không đủ bằng chứng. Cần đọc artifact, log, lịch sử truy vấn và trạng thái relation tương ứng. Đặc điểm giao dịch của một database cũng không tự tạo giao dịch chung cho mọi model của cả DAG.

```mermaid
flowchart TD
    A["Phát hiện lỗi hoặc dữ liệu sai"] --> B["Giữ bằng chứng và xác định phạm vi"]
    B --> C["Kiểm tra mã, nguồn, đích và trạng thái đã ghi"]
    C --> D{"Dữ liệu cần đạt có thể tái tạo từ nguồn?"}
    D -- Không --> E["Tìm bản giữ / nguồn lịch sử và lập phương án phục hồi"]
    D -- Có --> F["Chọn retry, backfill có phạm vi hoặc rebuild"]
    E --> G["Thực hiện trong phạm vi kiểm soát"]
    F --> G
    G --> H["Kiểm tra dữ liệu và downstream"]
    H --> I["Công bố, tiếp tục lịch và theo dõi"]
```

Nếu chưa xác định được nguồn hay trạng thái đích, bước tiếp theo thường là thu thập bằng chứng, không phải lặp cùng lệnh full refresh cho đến khi thấy màu xanh.

## 3. Tình huống học tập: sửa công thức và nạp bù đơn đến muộn

### 3.1 Mã, nguồn và mô hình

Dự án giả định `orders_recovery` có luồng:

```mermaid
flowchart LR
    S["Nguồn snapshot S44"] --> A["stg_orders"]
    A --> B["fct_orders: incremental theo order_id"]
    B --> C["mart_daily_completed_orders"]
    C --> D["Báo cáo ngày"]
```

Revision cũ **R43** tính sai `net_amount = gross_amount`, chưa trừ discount. Revision mới **R44** sửa thành:

```text
net_amount = gross_amount - discount_amount
```

Trong bài, đơn vị tiền chỉ là **training_amount_unit**, không phải tiền tệ thực. Mọi ngày theo UTC; `order_date` có kiểu date. Không có null, refund, thuế hay shipping trong fixture. Không được tự suy doanh thu kế toán từ chỉ số net của bài.

Nguồn **S44** là một snapshot cố định, đầy đủ cho toàn bộ sáu đơn của tình huống học tập, mỗi `order_id` có đúng một dòng. `order_date` không đổi trong tình huống này. Không có hard delete hay bản ghi nguồn đã hết hạn trong S44. Các giả định này làm phép dựng lại có thể tính trước; dữ liệu production không được mặc định có các đặc tính đó.

### 3.2 Nguồn S44 sau khi đã sẵn sàng

| `order_id` | `order_date` | `status` | Gross | Discount | Net đúng theo R44 |
|---|---|---|---:|---:|---:|
| O801 | 2026-06-01 | COMPLETED | 120 | 20 | 100 |
| O802 | 2026-06-01 | CANCELLED | 80 | 0 | 80 |
| O803 | 2026-06-02 | COMPLETED | 200 | 20 | 180 |
| O804 | 2026-06-02 | OPEN | 50 | 5 | 45 |
| O805 | 2026-06-03 | COMPLETED | 90 | 0 | 90 |
| O806 | 2026-06-03 | COMPLETED | 70 | 10 | 60 |

O806 đến muộn so với lần xây đích cũ và chưa có trong đích đó. Bảng trên là trạng thái nguồn đã hoàn tất của S44, không phải một stream đang thay đổi trong lúc bài tập chạy.

Fact giữ mọi trạng thái; mart chỉ giữ COMPLETED và nhóm theo `order_date`. Hạt fact là một dòng mỗi order_id trong nguồn đơn này. Hạt mart là một dòng mỗi ngày có ít nhất một đơn COMPLETED.

### 3.3 Đích cũ T43 trước phục hồi

Đích cũ có năm đơn O801–O805, tính net theo công thức R43:

| `order_id` | `order_date` | `status` | `net_amount` cũ |
|---|---|---|---:|
| O801 | 2026-06-01 | COMPLETED | 120 |
| O802 | 2026-06-01 | CANCELLED | 80 |
| O803 | 2026-06-02 | COMPLETED | 200 |
| O804 | 2026-06-02 | OPEN | 50 |
| O805 | 2026-06-03 | COMPLETED | 90 |

T43 có **5 dòng**, tổng net cũ **540**. Mart cũ là:

| Ngày | Số đơn COMPLETED | Net cũ |
|---|---:|---:|
| 2026-06-01 | 1 | 120 |
| 2026-06-02 | 1 | 200 |
| 2026-06-03 | 1 | 90 |

Tổng mart cũ bằng **410**. Việc fact và mart đều chạy thành công dưới R43 không làm công thức đó đúng.

### 3.4 Trạng thái cần đạt T44

Từ S44 và R44, fact đúng có **6 dòng**, gross **610**, discount **55**, net **555**. Mart đúng là:

| Ngày | Số đơn COMPLETED | Net đúng |
|---|---:|---:|
| 2026-06-01 | 1 | 100 |
| 2026-06-02 | 1 | 180 |
| 2026-06-03 | 2 | 150 |

Tổng mart bằng **430**, số đơn COMPLETED bằng **4**. Chênh lệch tổng mart so với T43 là +20, gồm sửa discount của các đơn COMPLETED cũ làm giảm 40 và nạp O806 làm tăng 60.

Tổng fact tăng từ 540 lên 555, nhưng không phải vì “mọi dòng tăng 15”. Năm dòng cũ cần giảm tổng 45 và đơn mới cần thêm 60. Kiểm tra chỉ tổng số mà không kiểm tra từng khóa có thể bỏ lọt một sửa sai và một lỗi mới bù trừ nhau.

## 4. Full refresh thực sự làm gì?

### 4.1 Nhánh incremental và nhánh xây lại

Với một model incremental thông thường, truy vấn có thể có bộ lọc nằm trong `is_incremental()`. Khi model được xây lần đầu hoặc được full refresh theo cấu hình phù hợp, nhánh incremental không áp dụng như lần nạp tăng thường lệ. SQL phải hợp lệ ở cả hai đường xử lý.

Ví dụ minh họa, chưa thực thi:

```sql
{{ config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='delete+insert'
) }}

select
    order_id,
    order_date,
    status,
    gross_amount,
    discount_amount,
    gross_amount - discount_amount as net_amount,
    loaded_at
from {{ ref('stg_orders') }}
{% if is_incremental() %}
where loaded_at >= (
    select coalesce(max(loaded_at), timestamp '1900-01-01')
    from {{ this }}
)
{% endif %}
```

Đoạn này chỉ minh họa vị trí nhánh lọc, không phải thiết kế incremental hoàn chỉnh cho production. S44 không cấp giá trị loaded_at để thực thi đoạn này. Một watermark như trên có thể bỏ sót nếu loaded_at không phản ánh mọi sửa đổi, có null, nguồn không đầy đủ hoặc sự kiện đến trễ mang timestamp cũ. Unique key cũng cần thực sự không null và duy nhất; cấu hình không tự tạo một bằng chứng chất lượng về khóa.

Truy vấn SQL bên ngoài nhánh incremental vẫn có hiệu lực khi full refresh. Nếu model luôn có `where order_date >= date '2026-06-01'`, full refresh chỉ xây lại kết quả nằm trong điều kiện đó, không tự khôi phục các ngày trước. Các giới hạn ở upstream, source retention và tham số cũng vẫn ảnh hưởng đầu vào.

Tài liệu [Configure incremental models](https://docs.getdbt.com/docs/build/incremental-models) mô tả vai trò của `is_incremental()`, unique key và việc xây lại khi logic thay đổi. Khi vận hành, cần xem SQL đã biên dịch và cấu hình đã resolve của đúng phiên bản, không chỉ nhìn thấy cờ full refresh trên dòng lệnh.

### 4.2 Lệnh có phạm vi rõ ràng

Ví dụ chỉ xây lại model fact đã chọn:

```sh
dbt run --target recovery --select fct_orders --full-refresh
```

Đây là lệnh minh họa cho một target phục hồi đã được provision và xác minh. Nó không tạo target, không tự xác nhận nguồn đầy đủ và không có nghĩa mọi test hoặc downstream đã chạy.

Một lệnh rộng hơn:

```sh
dbt build --target recovery --select "fct_orders+" --full-refresh
```

Dấu cộng phía sau mở rộng lựa chọn về phía tài nguyên downstream theo đồ thị. Phạm vi thực tế còn phụ thuộc loại tài nguyên, lựa chọn test và cấu hình dự án. Nếu có incremental model downstream được chọn, cờ full refresh có thể áp dụng cho chúng theo cấu hình của từng tài nguyên, khiến chi phí và phạm vi lớn hơn dự kiến.

Dấu cộng phía trước, như `+fct_orders`, chọn thêm phía upstream. Không mặc định chạy thêm upstream ingestion hay mọi tác vụ Spark ngoài dbt: selector chỉ hoạt động trên các tài nguyên trong phạm vi mà dbt hiểu. Cần kiểm tra tập chọn bằng bước lập kế hoạch phù hợp trước thao tác ghi và lưu danh sách dự kiến cùng hồ sơ phục hồi.

### 4.3 Cấu hình `full_refresh` có thể ghi đè cờ CLI

| Giá trị cấu hình tài nguyên | Quan hệ với cờ `--full-refresh` |
|---|---|
| Không đặt hoặc để theo mặc định phù hợp | Hành vi full refresh theo cờ CLI |
| `true` | Buộc full refresh cho tài nguyên áp dụng, kể cả khi không truyền cờ |
| `false` | Không full refresh theo cờ này cho tài nguyên áp dụng |

Tài liệu [full_refresh](https://docs.getdbt.com/reference/resource-configs/full_refresh) mô tả thứ tự ưu tiên cấu hình với cờ dòng lệnh. Vì vậy một runbook không nên cam kết “đã truyền cờ thì chắc chắn dựng lại toàn bộ” mà không kiểm tra cấu hình cuối cùng.

`full_refresh: false` cũng không phải khóa quyền hoặc backup. Một relation chưa tồn tại vẫn cần được tạo theo materialization; một tài khoản có quyền mạnh hoặc custom macro vẫn có thể tác động dữ liệu theo đường khác. Chặn một chế độ chạy không thay thế kiểm soát thao tác xóa, ownership và quyền truy cập.
## 5. Khi full refresh phù hợp và khi cần một cách khác

### 5.1 Điều kiện để tái tạo toàn bộ

Trước khi chọn full refresh, cần có câu trả lời cho các câu hỏi sau:

- Nguồn có đủ lịch sử để dựng trạng thái cần đạt hay chỉ là phần dữ liệu còn được giữ gần đây?
- Model mới có hạt, khóa và công thức đã xác nhận chưa?
- Các phụ thuộc cần cho join, enrichment và quy tắc lịch sử có đúng phiên bản hoặc thời điểm không?
- Quyền, storage, compute và thời gian xử lý có đủ cho lần dựng lại không?
- Consumer có thể đọc bảng trong lúc xử lý hay cần một bước công bố riêng?
- Có bản dữ liệu trước thao tác hoặc phương án phục hồi tương ứng nếu lần dựng mới không đạt không?

Với S44, bài đã giả định nguồn đầy đủ và cố định, nên một lần dựng toàn bộ theo R44 có thể tạo T44. Với nguồn production chỉ còn một phần lịch sử, không thể kết luận như vậy.

Một bảng fact dựa trên dimension “hiện tại” có thể cho kết quả lịch sử khác với lần tính trước nếu dimension đã thay đổi. Nếu yêu cầu là tái tạo ý nghĩa tại thời điểm sự kiện, cần dimension lịch sử hoặc quy tắc thời gian phù hợp. Full refresh không tự tạo ra thông tin lịch sử đã không được lưu.

### 5.2 Phân biệt schema change với data backfill

Thêm một cột vào model incremental và cho phép đồng bộ schema không tự tính lại giá trị của cột đó cho mọi dòng cũ. Tương tự, đổi biểu thức của `net_amount` nhưng chỉ xử lý dòng mới sẽ để lịch sử ở công thức R43.

Trong kế hoạch cần tách:

1. Đích có cấu trúc đủ để nhận dữ liệu mới hay chưa?
2. Các giá trị lịch sử nào phải được tính lại?
3. Downstream nào đang lưu kết quả từ những giá trị cũ?

Cấu hình `on_schema_change` giải quyết một nhóm hành vi cấu trúc, không thay thế kế hoạch sửa dữ liệu. Chi tiết chiến lược ghi và khả năng nền tảng cần đối chiếu theo [About incremental strategy](https://docs.getdbt.com/docs/build/incremental-strategy), vì upsert theo khóa và thay partition không có cùng phạm vi tác động.

### 5.3 Snapshot không phải một fact có thể xóa rồi tính lại tùy ý

Snapshot theo dõi thay đổi của một nguồn có trạng thái; lịch sử đã thu thập có thể không còn tái tạo được từ nguồn hiện tại. Đừng xóa snapshot chỉ để “đồng bộ lại mọi thứ” cùng một lần full refresh fact.

Theo tài liệu [full_refresh](https://docs.getdbt.com/reference/resource-configs/full_refresh), snapshot bỏ qua cấu hình/cờ full refresh và chạy theo cơ chế snapshot thông thường, thay vì bị dựng lại như model incremental. Điều đó không làm snapshot miễn nhiễm với thao tác drop thủ công, thay đổi logic hoặc lỗi quyền. Khôi phục snapshot lỗi cần kế hoạch riêng cho dải hiệu lực, phiên bản khóa và dữ liệu lịch sử thực sự có thể phục hồi.

Seed, model table, model incremental, snapshot và custom materialization có vòng đời khác nhau. Một lệnh build chọn nhiều loại tài nguyên không làm chúng cùng có một nghĩa “rebuild toàn bộ”.

## 6. Định nghĩa một backfill có thể kiểm tra được

Một kế hoạch backfill nên mô tả ít nhất:

| Thuộc tính | Giá trị trong tình huống S44 |
|---|---|
| Mục tiêu | Áp công thức R44 cho lịch sử và thêm O806 |
| Nguồn | Snapshot S44 đã sẵn sàng và được giữ cố định |
| Đích | Fact phục hồi có trạng thái ban đầu T43 |
| Hạt và khóa | Một dòng mỗi order_id, khóa không null và duy nhất |
| Trục phạm vi | `order_date`, kiểu date theo UTC |
| Cửa sổ | Các khoảng nửa mở `[start, end)` |
| Cách ghi | Thay dòng theo order_id bằng chiến lược đã xác nhận |
| Downstream | Mart ngày cần tính lại từ fact sau sửa |
| Kiểm tra | Khóa, dòng trong/ngoài phạm vi, công thức, tổng và mart |
| Điểm hoàn tất | T44 đã kiểm tra và cơ chế công bố đã đạt yêu cầu |

Phạm vi theo ngày nghiệp vụ khác với phạm vi theo ngày tải. O806 có order_date 2026-06-03 nhưng đến muộn. Nếu backfill chọn ngày tải của lần đến mà mart nhóm order_date, cần chuyển đổi rõ tập sự kiện về những ngày mart bị ảnh hưởng.

Không tự cho rằng một khoảng ngày là tập khóa cố định. Với nguồn có order_date thay đổi hoặc đơn chuyển partition, việc chọn theo giá trị ngày hiện tại có thể không bao quát vùng cũ cần xóa. Bài S44 giả định order_date không đổi để phép backfill theo ngày đủ rõ; khi giả định đó không đúng, cần tập khóa và cả partition cũ/mới.

### 6.1 Dùng khoảng nửa mở

Chọn hai cửa sổ:

```text
W1 = [2026-06-01, 2026-06-03)
W2 = [2026-06-03, 2026-06-04)
```

W1 chứa ngày 1 và 2, W2 chứa ngày 3. Hai cửa sổ không chồng và không để hở ngày biên. SQL dạng tương ứng:

```sql
where order_date >= date '2026-06-01'
  and order_date <  date '2026-06-03'
```

Với timestamp, cần quy ước timezone và các mốc thời gian chính xác. Không dùng một mốc cuối ngày viết bằng 23:59:59 rồi giả định đã bao phủ mọi độ chính xác của timestamp. Cũng không ép cast timestamp sang date tùy phiên timezone mà không kiểm tra nghĩa dữ liệu.

### 6.2 W1 hoàn tất chưa có nghĩa toàn bộ lịch sử đã đúng

Từ T43, xử lý W1 theo R44 sẽ thay O801–O804. O805 nằm ngoài W1 nên vẫn giữ net 90; O806 nằm ngoài W1 và chưa được thêm.

| Đại lượng sau W1 | Kỳ vọng |
|---|---:|
| Dòng fact | 5 |
| Net trong W1 | 405 |
| Net toàn fact | 495 |
| Net mart ngày 2026-06-01 | 100 |
| Net mart ngày 2026-06-02 | 180 |
| Net mart ngày 2026-06-03 | 90 |
| Tổng mart sau khi tính lại | 370 |

Một báo cáo vận hành nên ghi “W1 đã đạt”, không ghi “phục hồi hoàn tất T44”. Sau W1, phần ngày 3 vẫn chưa chứa O806.

Sau W2, nguồn trong cửa sổ có O805 và O806 với tổng net 150. O805 được thay bằng giá trị tương đương và O806 được thêm. Fact đạt 6 dòng, tổng 555; mart đạt tổng 430 theo T44.

Nếu chạy lại W1 hoặc W2 với cùng S44, R44 và cách ghi đúng theo khóa, kết quả dữ liệu cần giữ nguyên. Đây là tính chạy lặp theo hợp đồng của tình huống, không phải bảo đảm tự động cho mọi incremental model.

## 7. Cách ghi quyết định việc backfill có đúng không

### 7.1 Append thường không phù hợp để sửa dòng đã có

Nếu chỉ append kết quả W1 vào T43, bốn đơn O801–O804 sẽ có thêm bản sao bên cạnh bản cũ. Tổng và số dòng đều sai, dù câu SELECT trả đúng bốn dòng của R44.

Với dữ liệu sự kiện bất biến được nhận diện bởi một event ID mới, append có thể phù hợp. Với mục tiêu thay giá trị của một order_id đã có, cần một chiến lược có ngữ nghĩa cập nhật/thay thế đúng khóa hoặc đúng phạm vi.

Đừng coi việc khai báo `unique_key` là một constraint vật lý tự ngăn duplicate. Nguồn một batch hoặc đích đã có trùng khóa có thể khiến merge lỗi, chọn kết quả không mong muốn hoặc có hành vi khác tùy nền tảng. Cần kiểm tra not null và uniqueness của cả batch nguồn lẫn trạng thái đích trước khi dùng chúng để sửa dữ liệu.

### 7.2 Upsert theo khóa có giới hạn về xóa

Chiến lược như merge hoặc delete+insert theo unique key có thể thay các khóa xuất hiện trong batch và thêm khóa mới theo ngữ nghĩa adapter. Nó không tự biết một khóa đã biến mất khỏi nguồn là hard delete cần xóa khỏi đích.

Ví dụ độc lập: nếu O804 đã bị xóa hoàn toàn khỏi nguồn, batch W1 không chứa O804. Cách ghi chỉ thay các khóa có trong batch có thể vẫn giữ O804 cũ ở đích. Nếu yêu cầu là đích phản ánh chính xác toàn bộ phạm vi W1 của nguồn, cần cơ chế xử lý delete hoặc thay thế đầy đủ phạm vi, không chỉ upsert các dòng còn tồn tại.

S44 của bài không có hard delete, nên ví dụ upsert theo khóa đủ cho mục tiêu đã nêu. Không mở rộng kết luận đó sang một nguồn chỉ giữ bản ghi hiện tại mà chưa có tombstone hay cơ chế đối chiếu xóa.

### 7.3 Thay partition cần đầy đủ dữ liệu của partition

Nếu chiến lược ghi thay toàn bộ partition ngày, đầu vào phải chứa toàn bộ dữ liệu đúng của ngày được thay. Chỉ đưa O806 như một dòng mới của ngày 2026-06-03 rồi thay partition sẽ có thể làm mất O805 đang tồn tại trong ngày đó.

W2 của bài đọc đầy đủ O805 và O806 từ S44, nên có thể là tập dữ liệu thay ngày nếu nền tảng và chiến lược được thiết kế cho việc đó. Phải kiểm tra cách engine xác định partition bị thay, đặc biệt khi cửa sổ trả 0 dòng. “Không có dữ liệu mới” và “ngày này phải trở thành rỗng” là hai tình huống khác nhau.

Với Spark/lakehouse, thao tác ghi overwrite, merge và quản lý file/transaction log phụ thuộc định dạng bảng cùng adapter. Không suy từ câu SELECT đúng sang kết luận thao tác ghi chỉ tác động những partition mong muốn.

### 7.4 Mart tổng hợp cần toàn bộ đầu vào của nhóm

Để tính lại mart ngày 2026-06-03, cần lấy cả O805 và O806 từ fact đúng rồi nhóm. Nếu chỉ tổng hợp dòng mới O806 và upsert mart với giá trị 60, kết quả sẽ ghi đè tổng 150 cần có bằng một phần dữ liệu.

Nếu một ngày từng có COMPLETED nhưng sau sửa không còn đơn COMPLETED nào, truy vấn group by không trả dòng cho ngày đó. Một upsert chỉ xử lý dòng được trả về có thể để lại dòng mart cũ. Cần chính sách xóa/thay phạm vi hoặc mô hình ngày có số 0 phù hợp với hợp đồng mart.

Bài S44 không có ngày trở thành rỗng và mart được giả định dựng lại toàn bộ trong các bước minh họa kết quả, nên các tổng trong bài không phụ thuộc vào cơ chế xóa nhóm rỗng. Khi làm mart incremental production, phải giải quyết trường hợp này rõ ràng.

## 8. Một mẫu lọc backfill có kiểm tra giới hạn

Ví dụ sau minh họa một phiên bản model phục vụ bài tập PostgreSQL, chưa thực thi. Nó dùng `delete+insert` theo order_id, đọc `stg_orders` từ S44 và có chế độ repair theo khoảng ngày. Khi không truyền khoảng ngày, mẫu cố ý trả toàn bộ nguồn; đây là lựa chọn đơn giản cho fixture sáu dòng, không phải bộ lọc nạp tăng hàng ngày tối ưu cho production.

```sql
{{ config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='delete+insert'
) }}

{% set repair_start = var('repair_start', none) %}
{% set repair_end = var('repair_end', none) %}
{% set has_range = repair_start is not none or repair_end is not none %}

{% if has_range %}
    {% if repair_start is none or repair_end is none %}
        {{ exceptions.raise_compiler_error('Cần đủ repair_start và repair_end') }}
    {% endif %}

    {% if flags.FULL_REFRESH or not is_incremental() %}
        {{ exceptions.raise_compiler_error(
            'Repair theo khoảng yêu cầu bảng đích tồn tại và không full refresh'
        ) }}
    {% endif %}

    {% set start_date = modules.datetime.datetime.strptime(
        repair_start, '%Y-%m-%d'
    ).date() %}
    {% set end_date = modules.datetime.datetime.strptime(
        repair_end, '%Y-%m-%d'
    ).date() %}

    {% if repair_start != start_date.isoformat()
          or repair_end != end_date.isoformat()
          or start_date >= end_date %}
        {{ exceptions.raise_compiler_error('Khoảng ngày ISO không hợp lệ') }}
    {% endif %}
{% endif %}

select
    order_id,
    order_date,
    status,
    gross_amount,
    discount_amount,
    gross_amount - discount_amount as net_amount
from {{ ref('stg_orders') }}
{% if has_range %}
where order_date >= date '{{ start_date.isoformat() }}'
  and order_date <  date '{{ end_date.isoformat() }}'
{% endif %}
```

Mẫu parse ngày theo định dạng xác định và chỉ đưa chuỗi ngày đã chuẩn hóa vào SQL. Các giá trị không phải chuỗi ngày hợp lệ có thể gây lỗi biên dịch khi parse; wrapper vận hành nên xác minh kiểu và định dạng trước invocation để thông báo rõ hơn. Không nhận tên schema, mệnh đề SQL hoặc tên cột tùy ý qua hai biến này.

Kiểm tra `flags.FULL_REFRESH` tránh sự kết hợp nguy hiểm “full refresh nhưng SQL chỉ trả W1”. Kiểm tra `is_incremental()` yêu cầu trạng thái đích hiện có cho đường repair. Nếu tạo mới bảng chỉ từ W1, phần lịch sử ngoài W1 sẽ không có chỗ để giữ lại; đó cần một kế hoạch khác, không phải âm thầm cho qua.

Các guard trong model chỉ bắt một nhóm lỗi cấu hình. Chúng chưa xác minh snapshot S44, quyền, uniqueness, hard delete, nguồn ngoài phạm vi, writer đồng thời hoặc bản dữ liệu để quay lui. Không dùng macro thay cho một kế hoạch backfill hoàn chỉnh.

Lệnh minh họa cho W1, cú pháp shell cần được điều chỉnh theo runtime:

```sh
dbt run --target recovery --select fct_orders --vars '{"repair_start": "2026-06-01", "repair_end": "2026-06-03"}'
```

Biến tên `repair_start` và `repair_end` không phải chức năng built-in của dbt. Chúng chỉ có tác dụng vì model ở trên đọc chúng. Nếu model thực tế không dùng biến hoặc vẫn áp một bộ lọc watermark loại các ngày cũ, truyền biến ngày trên dòng lệnh không tự tạo backfill.

Sau W1, cần kiểm tra fact rồi tính lại mart theo kế hoạch riêng. Không mở selector rộng với cùng cặp biến mà chưa biết mọi model được chọn đọc biến đó theo cùng ngữ nghĩa hay không. Một biến toàn cục có thể được nhiều model dùng cho các trục thời gian khác nhau.
## 9. Lập kế hoạch thực thi backfill

### 9.1 Giữ đầu vào ổn định hoặc ghi rõ chính sách thay đổi

Một lần backfill nhiều cửa sổ có thể kéo dài. Nếu nguồn thay đổi trong lúc xử lý, W1 và W2 có thể được tính từ hai trạng thái khác nhau. Tùy mục tiêu, điều này có thể chấp nhận được hoặc làm mất khả năng tái hiện kết quả.

Với S44, mọi cửa sổ dùng cùng snapshot cố định. Trong hệ thống thật, có thể dùng snapshot nguồn, bản xuất theo cutoff, phiên bản bảng được giữ hoặc một chính sách đọc đã xác định. Một timestamp `generated_at` của artifact không chứng minh dữ liệu nguồn được đóng băng tại timestamp đó.

Nếu mục tiêu là “đúng theo trạng thái mới nhất tại thời điểm kết thúc”, cần kế hoạch bắt kịp thay đổi phát sinh trong lúc backfill. Có thể phải chạy một đợt đối soát cuối, áp CDC từ một mốc hoặc tính lại phạm vi giao nhau. Không đánh dấu checkpoint cuối chỉ vì từng cửa sổ đã hoàn thành với một nguồn không được theo dõi.

### 9.2 Chọn cửa sổ theo dữ liệu và chi phí

Cửa sổ ngày dễ quản lý nhưng không bảo đảm chi phí đều nhau. Một ngày cao điểm có thể lớn hơn một tháng bình thường. Cần ước lượng số dòng, partition đọc, số khóa bị thay và ảnh hưởng downstream cho từng phần.

Có thể bắt đầu bằng một cửa sổ nhỏ đại diện để quan sát SQL, thời gian và mức tác động. Kết quả nhanh trên một cửa sổ không phải lời hứa về chi phí toàn lịch sử, nhất là khi join hoặc DML vẫn quét nhiều dữ liệu đích hơn phạm vi nguồn.

Nếu chia quá nhỏ, overhead và số lần ghi tăng. Nếu quá lớn, lỗi khó tiếp tục và lock dài hơn. Mục tiêu là cửa sổ có thể kiểm tra, theo dõi và chạy lại trong giới hạn tài nguyên thực tế, không phải một kích thước mặc định áp cho mọi model.

### 9.3 Tránh writer cạnh tranh

Không nên để một job incremental định kỳ và một backfill cùng cập nhật một relation mà chưa có quy tắc điều phối. Cùng khóa hoặc partition có thể bị xử lý chồng, lock, ghi đè bằng dữ liệu cũ hoặc có kết quả phụ thuộc thứ tự commit.

Các lựa chọn thiết kế gồm tạm ngừng lịch ghi vào relation trong thời gian sửa, dùng khóa điều phối đúng phạm vi, hoặc xây một bản riêng rồi công bố sau. Khả năng ghi đồng thời và isolation phụ thuộc nền tảng; không cho rằng hai cửa sổ nguồn không chồng nhau thì các thao tác vật lý chắc chắn không xung đột.

Nếu vẫn cần chạy song song, phải xác định rõ partition/khóa độc lập, nguồn ổn định, chiến lược ghi, mức khóa và quy tắc checkpoint. Một cơ chế fencing hoặc ownership của job có thể cần để worker cũ không tiếp tục ghi sau khi đã bị thay thế, tùy hệ thống điều phối.

### 9.4 Sổ theo dõi cửa sổ

Một bảng điều phối do hệ thống tự quản lý có thể lưu:

| Trường | Ví dụ |
|---|---|
| `repair_id` | `repair-R44-S44` |
| Revision | `R44` |
| Input snapshot | `S44` |
| Target/environment | Namespace phục hồi đã xác minh |
| Phạm vi | W1 hoặc W2 với hai mốc cụ thể |
| Attempt | Định danh lần thử của cửa sổ |
| Trạng thái xử lý | Planned, running, applied, validated, failed, indeterminate |
| Bằng chứng | Invocation, artifact, thống kê và liên kết truy vấn |
| Thời điểm | Bắt đầu, kết thúc ghi, kết thúc kiểm tra |

Đây là mô hình điều phối của bài, không phải artifact chuẩn dbt. Một cửa sổ **applied** nghĩa là có bằng chứng thao tác ghi đã hoàn tất; **validated** nghĩa là đã đạt kiểm tra dữ liệu cho phạm vi đó. Không gom cả hai vào một trạng thái “done” nếu cần phân biệt để phục hồi.

Nếu data write đã commit nhưng cập nhật sổ theo dõi thất bại, sổ có thể còn running dù dữ liệu đã đổi. Nếu sổ đánh dấu hoàn thành trước khi dữ liệu commit, sổ có thể nói quá mức. Cần thiết kế thứ tự và cách đối chiếu, không suy rằng hai hệ thống tự có giao dịch chung.

Tính chạy lặp an toàn giúp thu hẹp rủi ro khi không biết chắc attempt trước đã ghi hay chưa, nhưng phải được chứng minh với nguồn, mã và cách ghi cụ thể. Tự động chạy lại một append không có chống trùng sẽ chỉ nhân đôi vấn đề.

### 9.5 Watermark là một dạng trạng thái cần phục hồi

Một backfill lịch sử không nên làm checkpoint ingestion hoặc watermark vận hành nhảy đến một giá trị chưa phản ánh dữ liệu đã kiểm tra. Nếu watermark nằm trong bảng khác, cần xác định task nào sở hữu nó và thời điểm cập nhật hợp lệ.

Giả sử một job ghi watermark trước rồi lỗi lúc ghi fact; lần sau chọn dữ liệu sau watermark có thể bỏ qua phần chưa ghi. Ngược lại, job ghi fact rồi lỗi trước watermark cần có khả năng xử lý lại mà không nhân đôi. Cách xử lý này thuộc hợp đồng pipeline, không do tên model incremental tự giải quyết.

Với model lấy max timestamp từ chính đích, các thao tác sửa hoặc restore đích còn có thể làm thay đổi điểm bắt đầu lần chạy sau. Sau phục hồi, cần kiểm tra bộ lọc incremental sẽ chọn những gì trước khi bật lịch trở lại.

## 10. Khôi phục theo loại lỗi

### 10.1 Lỗi biên dịch hoặc cấu hình trước khi ghi

Ví dụ tham chiếu model không tồn tại, biến ngày sai định dạng hoặc đích không khớp môi trường. Cần sửa cấu hình/mã, lưu lại revision và chạy phạm vi phù hợp sau khi xác minh không có tác động ghi ở các bước trước.

Không mặc định lỗi biên dịch của một node xảy ra trước mọi node khác trong invocation. Một số model độc lập có thể đã thực thi. Hãy xem kết quả từng tài nguyên và thời điểm lỗi, thay vì suy trạng thái toàn DAG từ dòng lỗi cuối.

### 10.2 Lỗi kết nối, timeout hoặc mất phản hồi

Nếu kết nối mất trong một câu ghi, client có thể không biết chắc server đã commit hay chưa. Cần đối chiếu query ID, lịch sử thực thi và trạng thái relation trước khi quyết định chạy lại.

Không dùng retry vô hạn để che timeout. Cần phân biệt thiếu quyền, truy vấn quá nặng, lock, thiếu tài nguyên và sự cố tạm thời. Tăng timeout có thể phù hợp với một backfill được ước lượng, nhưng không làm một truy vấn sai phạm vi trở thành đúng.

Nếu quyết định retry, kiểm tra nguồn và cách ghi cho lần lặp. Cùng SQL với `current_timestamp`, hàm ngẫu nhiên, thứ tự deduplicate không xác định hoặc nguồn đang đổi có thể không tạo cùng kết quả.

### 10.3 Model success nhưng data test fail

Trường hợp này có bằng chứng rằng tác vụ model được báo thành công, nhưng chất lượng chưa đạt một điều kiện. Bảng mới có thể đã tồn tại. Không cho rằng test sẽ hoàn tác dữ liệu vừa ghi.

Nếu lỗi nằm ở dữ liệu nguồn, cần sửa hoặc cách ly nguồn rồi tính lại đúng phạm vi. Nếu lỗi nằm ở công thức R44, cần sửa mã và xem các dòng đã tính bằng bản sai. Chỉ chạy lại test mà không thay dữ liệu thường trả cùng kết quả; đổi severity để job xanh không phải phục hồi chất lượng.

Tài liệu [About dbt build command](https://docs.getdbt.com/reference/commands/build) mô tả việc build theo DAG và ảnh hưởng của một số test thất bại lên downstream. Khi điều tra, vẫn cần dùng kết quả thực tế và chính sách của phiên bản đang chạy, thay vì gán mọi downstream cùng một trạng thái theo phỏng đoán.

### 10.4 Downstream bị skipped hoặc còn dữ liệu cũ

Nếu fact được sửa nhưng mart chưa chạy, consumer mart có thể vẫn thấy tổng 410 cũ hoặc một trạng thái trung gian. Sửa fact không tự làm một bảng mart vật lý cập nhật.

Cần xác định downstream lưu dữ liệu vật lý hay chỉ là view, cách consumer truy cập và phạm vi test cần chạy lại. Với mart incremental, một lần chạy thông thường có thể chỉ chọn ngày gần đây và không nhận các thay đổi ngày 1–2. Phải đưa các ngày bị ảnh hưởng vào kế hoạch tính lại.

Một báo cáo “fact đã đúng” có ích nhưng không bằng “pipeline phục vụ đã phục hồi”. Tiêu chí kết thúc cần gắn với đầu ra mà sự cố đã ảnh hưởng.

### 10.5 Dữ liệu đích bị hỏng, trùng hoặc mất một phần

Trước hết giữ trạng thái hiện tại nếu cần điều tra hoặc còn chứa lịch sử không có nơi khác. Sau đó đánh giá có thể sửa theo tập khóa/partition hay cần dựng lại từ nguồn đầy đủ.

Nếu đích có trùng order_id, một chiến lược merge theo khóa có thể không sửa được hoặc có hành vi không xác định theo nền tảng. Có thể cần dựng bảng sạch trong namespace khác, kiểm tra đầy đủ rồi công bố. Không chọn một dòng ngẫu nhiên bằng row_number mà chưa có quy tắc ưu tiên nghiệp vụ và thứ tự quyết định.

Nếu mất dữ liệu nguồn lẫn dữ liệu đích, dbt không có chức năng suy lại những sự kiện chưa được giữ. Cần nguồn lịch sử, backup hoặc một cách đối soát ngoài dbt, đồng thời ghi rõ phần không thể phục hồi.

## 11. Sử dụng retry có điều kiện

### 11.1 Retry dựa vào lần chạy trước

`dbt retry` dùng kết quả invocation trước để xác định nơi tiếp tục theo cơ chế được phiên bản hỗ trợ. Nó không phải một lệnh “sửa dữ liệu sai”. Nếu không có node được ghi nhận trước lỗi ban đầu hoặc không còn artifact phù hợp, không được mặc định retry sẽ thực thi toàn bộ job cần thiết. Tham khảo [About dbt retry command](https://docs.getdbt.com/reference/commands/retry).

Ví dụ tối giản, chưa thực thi:

```sh
dbt retry
```

Lệnh chỉ có nghĩa trong runtime mà project, target, cấu hình và artifact trước đó đã được xác định. Các cờ override và cách chọn tài nguyên khác nhau giữa các dòng phiên bản; cần đọc `dbt retry --help` trong môi trường triển khai thật, không áp một tổ hợp cờ từ phiên bản khác.

### 11.2 Điều kiện để tiếp tục từ trạng thái trước

Retry phù hợp hơn khi nguyên nhân đã được giải quyết, phạm vi lần trước vẫn đúng, mã và nguồn tương thích với các kết quả đã hoàn tất, và các tác dụng phụ có thể xử lý khi lặp.

Nếu đã đổi công thức từ R43 sang R44 sau khi một số model thành công, tiếp tục riêng những model fail có thể để cả pipeline lẫn hai công thức. Cần lập lại phạm vi tính từ những tài nguyên chịu ảnh hưởng của thay đổi, không chỉ từ những node có status error.

Nếu nguồn đổi giữa hai attempt, phải biết kết quả nào thuộc snapshot nào. Test pass của bản fact trước không chứng minh bản fact vừa ghi lại đạt. Muốn tổng hợp bằng chứng qua nhiều attempt, cần một hợp đồng rõ về revision, dữ liệu và thứ tự; không ghép các mục màu xanh tùy ý thành một lần build tưởng tượng.

### 11.3 Giữ artifact trước khi lệnh khác ghi đè

Run results và manifest tại thư mục làm việc có thể bị lệnh tiếp theo ghi lại. Trước retry hoặc một lần chạy phục hồi mới, lưu bộ của attempt thất bại với đúng job/attempt/invocation. Bộ mới phải được lưu riêng, có quan hệ với sự cố và lần trước.

Không dùng run results của docs/compile hoặc của target khác như bằng chứng runtime cho job build cần phục hồi. Tệp JSON đọc được và có tên quen thuộc chưa đủ xác nhận đúng command, target hoặc revision.

Tài liệu [Run results JSON file](https://docs.getdbt.com/reference/artifacts/run-results-json) mô tả kết quả theo invocation và định danh tài nguyên. Việc nối kết quả với manifest giúp biết node nào thuộc tệp nào; bộ artifact không thay thế kiểm tra trạng thái vật lý khi lỗi xảy ra ở ranh giới commit không rõ.

### 11.4 Chạy lại có phạm vi là một lựa chọn riêng

Nếu retry không phù hợp hoặc đã cần thay phạm vi, có thể lập một invocation mới chọn tài nguyên cụ thể. Ví dụ rebuild fact rồi downstream cần một tập chọn và một chính sách rõ, kèm kiểm tra lại model/test liên quan.

Một lệnh mới không được trình bày như “resume nguyên trạng” nếu nó dùng revision khác, nguồn khác hoặc cờ full refresh mới. Hãy ghi rõ đây là attempt phục hồi mới với mục tiêu dữ liệu nào và bằng chứng nào kế thừa được từ lần trước.

## 12. Kiểm tra trước và sau thao tác

### 12.1 Trước khi ghi

Kiểm tra nguồn đủ và đúng snapshot; kiểm tra hạt/khóa; ghi lại trạng thái đích và tập phạm vi. Với W1, cần biết có bốn khóa O801–O804, dữ liệu ngoài W1 phải được giữ theo kế hoạch và O806 chưa thuộc cửa sổ.

Một bản thống kê trước có thể gồm số dòng, số khóa distinct, null key, min/max ngày, tổng tiền theo ngày và trạng thái. Với dữ liệu thật, cần thêm phân phối hoặc phép đối chiếu thích hợp; một checksum đơn giản không tự chứng minh mọi ngữ nghĩa đúng, và có thể phụ thuộc thứ tự/biểu diễn nếu thiết kế không cẩn thận.

Cần giữ bản phục hồi theo chính sách trước khi thao tác nếu dữ liệu không thể dựng lại dễ dàng hoặc công bố có tác động lớn. Thử khả năng đọc/restore của bản giữ quan trọng hơn chỉ thấy một thông báo backup đã khởi tạo.

### 12.2 Sau từng cửa sổ

Đối chiếu ít nhất bốn nhóm:

1. **Đủ phạm vi:** mọi khóa hoặc partition phải xử lý có kết quả đúng, kể cả trường hợp batch rỗng có chủ đích.
2. **Đúng giá trị:** công thức và phép tính theo khóa/hạt đạt kỳ vọng.
3. **Không trùng:** batch và đích đáp ứng uniqueness/null policy.
4. **Không lan ngoài kế hoạch:** vùng ngoài phạm vi không đổi ngoài những tác động đã xác định trước.

Với W1, số dòng vẫn là 5 không đủ chứng minh đúng: đích có thể đã thay sai O805 hoặc bỏ sót O803 nhưng tình cờ vẫn có năm dòng. So theo khóa và giá trị giúp phát hiện những lỗi đó.

Nếu nguồn có thay đổi ngoài W1 trong lúc chạy, phép kiểm tra “ngoài phạm vi không đổi” cần dựa trên trạng thái đích trước/sau và kế hoạch writer, không so bừa đích với nguồn mới nhất rồi gọi mọi khác biệt là tác động của backfill.

### 12.3 Sau toàn bộ phục hồi

Chỉ xác nhận T44 sau khi W1 và W2 cùng đạt, fact và mart đều được kiểm tra đúng trạng thái. Với fixture S44:

| Kiểm tra | Kỳ vọng cuối |
|---|---:|
| Dòng fact | 6 |
| Khóa fact distinct | 6 |
| Null order_id | 0 |
| Tổng gross | 610 |
| Tổng discount | 55 |
| Tổng net | 555 |
| Đơn COMPLETED | 4 |
| Tổng net COMPLETED | 430 |
| Dòng mart | 3 |
| Tổng count của mart | 4 |
| Tổng net của mart | 430 |

Các tổng là điều kiện cần cho fixture, chưa thay thế đối chiếu từng order_id và từng ngày. Cần kiểm tra cụ thể O806 xuất hiện một lần, O801/O803 đã trừ discount, O804 dù OPEN vẫn có net 45 trong fact nhưng không đi vào mart COMPLETED.

### 12.4 Một truy vấn đối chiếu theo khóa

Ví dụ PostgreSQL sau so nguồn đã biến đổi theo R44 với fact. Nó là truy vấn minh họa cho S44, chưa thực thi:

```sql
with expected as (
    select
        order_id,
        order_date,
        status,
        gross_amount - discount_amount as net_amount
    from {{ ref('stg_orders') }}
),
actual as (
    select order_id, order_date, status, net_amount
    from {{ ref('fct_orders') }}
)
select
    e.order_id as expected_id,
    a.order_id as actual_id,
    e.order_date as expected_date,
    a.order_date as actual_date,
    e.status as expected_status,
    a.status as actual_status,
    e.net_amount as expected_net,
    a.net_amount as actual_net
from expected e
full outer join actual a on a.order_id = e.order_id
where e.order_id is null
   or a.order_id is null
   or a.order_date is distinct from e.order_date
   or a.status is distinct from e.status
   or a.net_amount is distinct from e.net_amount
```

Kỳ vọng cuối là không có dòng khác biệt, cùng với các kiểm tra khóa riêng đã đạt. FULL OUTER JOIN giữ được khóa thiếu và khóa thừa; nó không tự thay thế test uniqueness nếu actual hoặc expected có duplicate cùng giá trị.

Để kiểm tra sau W1, giới hạn phép đối chiếu giá trị trong W1 và kiểm tra ngoài W1 theo bản T43 đã giữ. Đừng dùng truy vấn toàn S44 sau W1 rồi coi việc O806 còn thiếu là một lỗi ngoài dự kiến của W1; đó là công việc chưa thực hiện của W2.
## 13. Công bố dữ liệu và phương án quay lui

### 13.1 Xây trực tiếp hay xây một bản riêng?

Hai cách thiết kế thường gặp có đánh đổi khác nhau:

| Cách làm | Điểm thuận lợi | Điều cần giải quyết |
|---|---|---|
| Sửa trực tiếp relation đang phục vụ | Ít bản sao và đường triển khai ngắn hơn | Consumer có thể thấy trạng thái trung gian; cần kiểm soát writer, thời gian và khả năng phục hồi |
| Xây trong namespace/phiên bản riêng rồi công bố | Có thể kiểm tra trước khi chuyển consumer | Tốn thêm tài nguyên; phải xác định cơ chế chuyển, dependency, quyền và trạng thái incremental sau chuyển |

Không phải nền tảng nào cũng hỗ trợ swap hoặc rename nguyên tử cho tập relation mong muốn. Một thao tác đổi tên bảng thành công không tự chuyển mọi view, grant, task, metadata, external path hoặc consumer đã ghi cố định tên cũ.

Trong lakehouse, một commit bảng có thể có tính nguyên tử ở cấp một bảng theo định dạng sử dụng. Điều đó không tự biến lần cập nhật fact và nhiều mart thành một commit nguyên tử chung. Cần thiết kế thứ tự công bố hoặc một cơ chế phiên bản dữ liệu phù hợp nếu consumer cần đọc một bộ nhất quán.

### 13.2 Điểm công bố cần có điều kiện cụ thể

Với tình huống bài, một tiêu chí công bố có thể là:

```text
- Mã dùng để tạo dữ liệu: R44.
- Nguồn: S44 đã xác minh và được giữ cho toàn bộ lần sửa.
- W1 và W2: đã ghi, đã kiểm tra, không có phạm vi thiếu chưa giải thích.
- Fact: đạt 6 khóa và các đối chiếu theo khóa/công thức.
- Mart: đạt ba ngày với count 1, 1, 2 và net 100, 180, 150.
- Lịch writer: được điều phối, không có attempt cũ tiếp tục ghi.
- Đích consumer và quyền: đã xác minh sau bước công bố.
- Bản trước thao tác: còn đọc được trong thời hạn phục hồi đã định.
```

Đây là tiêu chí cho fixture, không phải tiêu chuẩn tổng tiền áp cho production. Một dataset sản xuất cần điều kiện tương ứng với hợp đồng của nó, có thể gồm freshness, đối soát với nguồn, khoảng biến động chấp nhận và việc cập nhật downstream ngoài dbt.

Nếu W1 đã đúng nhưng W2 chưa hoàn tất, có thể giữ dữ liệu ở vùng phục hồi hoặc công bố từng phần nếu sản phẩm cho phép và thông tin phạm vi được thể hiện rõ. Không tự gọi một bản có tổng mart 370 là T44 hoàn chỉnh.

### 13.3 Quay lui dữ liệu khác với quay lui mã

Đổi từ R44 về R43 không chắc khôi phục T43. Bảng đã có O806, một số cột có thể đã đổi và snapshot nguồn có thể không còn giống lúc T43 được tạo. Nếu cần quay về dữ liệu đã phục vụ trước đó, phải có một bản trước hoặc một kế hoạch tái tạo đủ thông tin.

Kế hoạch quay lui nên xác định:

- Trạng thái nào được xem là ổn định trước thao tác và giữ ở đâu.
- Có thể phục hồi những relation nào, trong bao lâu và với quyền nào.
- Các ghi mới phát sinh sau điểm giữ sẽ được bảo toàn hoặc xử lý lại ra sao.
- Consumer và downstream có phải chuyển lại cùng một bộ phiên bản không.
- Bằng chứng nào xác nhận phục hồi đã thành công trước khi mở lịch trở lại.

Restore một bảng fact về bản trước nhưng để mart ở bản mới có thể tạo một bộ dữ liệu không nhất quán. Tương tự, restore dữ liệu cũ mà vẫn để job chạy công thức lỗi sẽ tái tạo sự cố ngay lần kế tiếp.

### 13.4 Bật lịch trở lại sau phục hồi

Cần kiểm tra trạng thái incremental, watermark và phạm vi của lần định kỳ tiếp theo. Nếu job chọn ngày gần nhất, nó có thể chạy lại một phần W2; điều đó phải có ngữ nghĩa đúng khi lặp. Nếu job có một checkpoint bên ngoài đã được điều chỉnh trong sự cố, cần đối chiếu checkpoint với đích đã công bố.

Một lần chạy đầu sau phục hồi nên được theo dõi với đúng mức cần thiết: số dòng, khóa mới/thay đổi, test, runtime và đầu ra phục vụ. Theo dõi giúp phát hiện việc lịch thường lệ đưa dữ liệu trở lại công thức hoặc đích cũ; nó không thay thế các kiểm tra đã yêu cầu trước công bố.

## 14. Một runbook phục hồi có thể chuyển giao

Runbook nên đủ cụ thể để người vận hành khác hiểu mục tiêu và giới hạn mà không cần đoán từ lịch sử chat. Có thể tổ chức theo các bước sau.

### Bước 1: Chặn tác động tiếp tục và giữ bằng chứng

Xác định đầu ra nào đang sai hoặc chưa sẵn sàng; kiểm soát bước công bố hoặc writer liên quan theo quyền vận hành hiện có. Lưu artifact, log, query ID, revision, cấu hình và các snapshot/bản giữ trước khi lệnh mới ghi đè bằng chứng.

Không thay đổi toàn bộ lịch của hệ thống nếu sự cố chỉ ảnh hưởng một nhánh đã xác định. Ngược lại, nếu có nhiều writer cùng quan hệ đích, chỉ dừng một job có thể chưa đủ để ổn định trạng thái cần sửa.

### Bước 2: Xác định trạng thái cần đạt và khả năng tái tạo

Ghi rõ hạt, khóa, công thức, thời điểm nguồn và đầu ra consumer. Phân biệt dữ liệu sai đã ghi với dữ liệu chưa từng được ghi. Kiểm tra nguồn còn đủ, dimension lịch sử có đủ và deletion policy có được phản ánh không.

Nếu thiếu dữ kiện bắt buộc, dừng phần ghi phụ thuộc vào chúng và tiếp tục các điều tra độc lập. Không tự bịa một khoảng ngày hoặc quy tắc chọn dòng để hoàn thành runbook.

### Bước 3: Chọn chiến lược và phạm vi

Chọn retry khi phù hợp với sự cố tạm thời và trạng thái lần trước; chọn backfill có phạm vi khi biết vùng cần sửa và cách ghi giữ đúng phần còn lại; chọn dựng lại khi nguồn đủ và chi phí/tác động phù hợp; chọn restore khi cần quay về một trạng thái đã giữ.

Ghi tài nguyên upstream/downstream phải chạy, tài nguyên cố ý không chạy và lý do. Phạm vi cần xét cả đồ thị dbt lẫn những consumer hoặc tác vụ ngoài dbt liên quan đến dữ liệu được công bố.

### Bước 4: Chuẩn bị vùng thực thi và điểm quay lui

Xác minh target, principal, schema/relation, storage và quyền. Giữ bản trước thao tác theo khả năng nền tảng và yêu cầu lưu. Lập phương án compute, concurrency, cửa sổ thời gian và cách kiểm soát writer.

Một tên target `recovery` chỉ là nhãn cấu hình. Nó không tự tách vùng ghi khỏi production. Phải kiểm tra địa chỉ thực tế trước khi dùng lệnh có khả năng thay thế dữ liệu.

### Bước 5: Thử một phạm vi đại diện

Chạy trong vùng đã được xác minh theo kế hoạch, kiểm tra dữ liệu và tác động. Xem cách chiến lược ghi xử lý khóa cũ, khóa mới, batch rỗng và lỗi. Nếu kế hoạch phụ thuộc vào idempotence, kiểm tra tình huống chạy lặp có ý nghĩa với cơ chế đó.

Một thử nghiệm trên bảng mới không bao quát mọi hành vi của incremental trên bảng cũ. Cần giữ trạng thái trước thích hợp khi thử đường sửa lịch sử.

### Bước 6: Thực thi và checkpoint theo bằng chứng

Mỗi cửa sổ có revision, nguồn, mốc phạm vi và attempt riêng. Chỉ ghi validated khi kiểm tra tương ứng đạt. Nếu không rõ đã commit hay chưa, ghi trạng thái không xác định và đối chiếu trước khi tiếp tục, thay vì đoán một trong hai trạng thái.

Không nâng một lần chạy W1 thành “toàn bộ backfill đã xong” chỉ vì lệnh trả 0. Tổng hợp tiến độ cần dựa trên danh sách cửa sổ đầy đủ của kế hoạch.

### Bước 7: Tính lại downstream và đối soát toàn bộ

Xác định downstream nào cần rebuild toàn bộ, downstream nào có thể sửa đúng phạm vi và tác vụ bên ngoài nào phải chạy lại. Kiểm tra không chỉ số dòng fact mà cả đầu ra phục vụ theo hợp đồng.

Giữ phân biệt giữa test không chạy, test skipped, test pass và không có kết quả. Nếu thiếu artifact hoặc kiểm tra dữ liệu, chưa đủ bằng chứng để kết luận hoàn tất.

### Bước 8: Công bố, tiếp tục lịch và lưu hồ sơ

Chỉ thực hiện công bố theo cơ chế đã thiết kế sau khi tiêu chí đạt. Xác minh đích mà consumer đọc và điều kiện quyền. Bật lại lịch ghi với checkpoint đã đối chiếu, theo dõi lần chạy sau và giữ bản trước theo thời hạn.

Hồ sơ cuối nên nói rõ kết quả đã đạt, vùng dữ liệu đã sửa, giới hạn còn lại và nguyên nhân cần ngăn tái diễn. Hoàn thành phục hồi và hoàn thành sửa nguyên nhân là hai đầu việc có thể khác nhau; đừng đóng cả hai chỉ vì mart đã hiển thị đúng một lần.

## 15. Giảm nguy cơ tái diễn

### 15.1 Gắn thay đổi logic với kế hoạch dữ liệu lịch sử

Review một thay đổi model incremental nên hỏi “phần lịch sử cũ có cần thay đổi không?”. Nếu câu trả lời có, PR hoặc hồ sơ phát hành cần nêu cách sửa, phạm vi, dữ liệu nguồn và kiểm tra. Chỉ sửa biểu thức cho các dòng được chọn từ ngày mai có thể tạo hai định nghĩa chỉ số trong cùng một bảng.

Đổi khóa hoặc hạt dữ liệu còn đòi hỏi đánh giá lại cách merge/upsert và downstream. Một unique_key cũ không còn đại diện cho hạt mới có thể ghi đè hoặc nhân đôi bản ghi ngay cả khi SELECT đã đúng theo yêu cầu mới.

### 15.2 Kiểm thử cả xây mới và cập nhật có trạng thái

Môi trường kiểm thử chỉ có bảng mới thường chạy đường `is_incremental() = false`. Nó có thể pass trong khi đường incremental production fail vì schema drift, dữ liệu lịch sử, null key hoặc delete không được xử lý.

Một bài kiểm thử có trạng thái có thể dựng T43 giả định, cấp S44, chạy W1 rồi W2, kiểm tra từng trạng thái và chạy lặp một cửa sổ. Đó là một thiết kế kiểm thử đề xuất; bài học này không thực thi quy trình đó.

Không cần biến mọi sửa đổi nhỏ thành một chiến dịch full refresh. Cần chọn kiểm thử theo tác động, tập trung vào đường dữ liệu và trạng thái có thể thay đổi bởi sửa đổi.

### 15.3 Quản lý retention theo nhu cầu phục hồi

Nếu cần dựng lại ba năm nhưng nguồn raw chỉ giữ bảy ngày, kế hoạch dữ liệu đang thiếu một nguồn lịch sử hoặc một lớp lưu cần thiết. Thời hạn retention phải được xem cùng mục tiêu phục hồi, chi phí và quyền truy cập.

Việc có time travel hoặc snapshot không bảo đảm vô hạn. Cần biết thời hạn, quyền restore, ảnh hưởng của vacuum/cleanup hoặc lifecycle policy trên storage theo nền tảng. Kiểm tra khả năng phục hồi theo quy trình phù hợp trước lúc cần xử lý một sự cố thật.

### 15.4 Theo dõi độ trễ và đối soát lịch sử

Một lookback window giúp xử lý nhiều trường hợp đến muộn nhưng chỉ bao phủ cửa sổ đã chọn. Dữ liệu đến ngoài cửa sổ vẫn cần cơ chế phát hiện và xử lý. Không dùng một full refresh định kỳ như cách duy nhất để che một nguồn đang làm mất sự kiện hoặc một watermark sai.

Đối soát theo ngày, nguồn và tập khóa có thể phát hiện vùng lệch để lập backfill có phạm vi. Cảnh báo cần đủ ngữ cảnh để người vận hành phân biệt độ trễ đang chờ trong SLA với dữ liệu lịch sử đã bỏ sót.

## 16. Những sai lầm thường gặp

| Cách làm | Vấn đề | Nguyên tắc sửa |
|---|---|---|
| Lỗi nào cũng dùng full refresh | Có thể tốn kém hoặc mất lịch sử không còn ở nguồn | Xác định nguyên nhân, trạng thái đích và nguồn có thể tái tạo trước |
| Truyền biến ngày rồi coi đã backfill | Model có thể không đọc biến hoặc vẫn lọc loại ngày cũ | Kiểm tra SQL resolve và tập dữ liệu thực sự được xử lý |
| Full refresh cùng bộ lọc W1 ngoài nhánh incremental | Có thể dựng cả relation chỉ từ W1 | Tách chế độ sửa phạm vi và chế độ dựng toàn bộ, có guard phù hợp |
| Dùng append để sửa cùng order_id | Tạo bản sao và cộng tiền hai lần | Chọn cách thay theo khóa/phạm vi và kiểm tra uniqueness |
| Thay partition bằng chỉ dòng đến muộn | Có thể xóa những dòng hợp lệ khác trong partition | Đọc đủ dữ liệu của toàn partition cần thay |
| Retry sau khi đổi công thức mà không đổi phạm vi | Trộn dòng tính theo công thức cũ/mới | Lập lại kế hoạch ảnh hưởng của revision mới |
| Chỉ sửa fact | Mart vật lý hoặc consumer có thể còn dữ liệu cũ | Tính lại và kiểm tra downstream chịu tác động |
| Chỉ so một tổng cuối | Các lỗi bù trừ có thể không bị thấy | Đối chiếu khóa, hạt, giá trị và phạm vi ngoài thao tác |
| Mark checkpoint trước khi ghi/kiểm tra xong | Lần sau có thể bỏ qua phần chưa hoàn thành | Gắn trạng thái checkpoint với bằng chứng và cơ chế đối chiếu |
| Restore một bảng rồi bật lại job lỗi | Sự cố có thể tái diễn ngay | Sửa hoặc cách ly nguyên nhân và xác minh đường chạy tiếp theo |

## 17. Bài tập tự thực hành

Các bài dùng đúng S44, R43/R44 và T43 đã mô tả, trừ nơi đề ghi một tình huống độc lập. Không cần chạy dbt hoặc truy vấn hệ thống thật. Hãy viết kết luận cùng giới hạn bằng chứng, thay vì chỉ đưa một dòng lệnh.

### Bài 1: Tính trạng thái cuối

Từ S44 và công thức R44, hãy tính:

1. Số dòng fact, tổng gross, discount và net.
2. Số đơn COMPLETED cùng tổng net của chúng.
3. Mỗi dòng của mart theo ngày.
4. Chênh lệch tổng mart so với T43 và các thành phần gây chênh lệch.

Có thể dùng chênh lệch tổng fact +15 để kết luận rằng mọi dòng cũ đều được sửa đúng không? Vì sao?

### Bài 2: Kiểm tra W1 và W2

W1 = `[2026-06-01, 2026-06-03)`, W2 = `[2026-06-03, 2026-06-04)`. Đích bắt đầu là T43, nguồn luôn là S44 và cách ghi đúng theo order_id.

Hãy cho biết số dòng fact và tổng net sau W1, sau W2. Nếu mart được dựng lại toàn bộ sau mỗi bước, tổng mart tương ứng là bao nhiêu? O806 xuất hiện ở bước nào?

### Bài 3: Một lệnh đáng lo

Một model có điều kiện repair theo W1 nằm ngoài nhánh incremental. Người vận hành chạy full refresh với chính W1 đó, không có guard ngăn kết hợp.

Cờ full refresh có tự loại bỏ điều kiện ngày không? Nếu truy vấn chỉ trả W1, chuyện gì có thể xảy ra với dữ liệu ngoài W1 trong relation dựng lại? Cần kiểm tra và thiết kế giới hạn nào?

### Bài 4: Append và thay partition

Hai phương án độc lập:

- Phương án A append bốn dòng R44 của W1 vào T43.
- Phương án B dùng chỉ dòng O806 để thay toàn bộ partition ngày 2026-06-03.

Hãy chỉ ra lỗi tiềm tàng của từng phương án. Với phương án B, cần lấy thêm dữ liệu nào từ S44 để thay ngày đó đúng theo fixture?

### Bài 5: Lỗi mất phản hồi

Một câu DML sửa W2 bị mất kết nối trước khi client nhận kết quả. Sổ điều phối vẫn ghi running. Chưa có bằng chứng server đã commit hay rollback.

Có nên lập tức ghi failed và chạy lại một append không? Nêu những bằng chứng cần đối chiếu và thuộc tính của cách ghi giúp việc xử lý lặp an toàn hơn.

### Bài 6: Retry với revision mới

Một invocation R43 đã có vài model success rồi lỗi ở mart. Trong lúc xử lý, nhóm sửa công thức fact thành R44 và chỉ muốn chạy lại phần mart bị lỗi.

Tại sao việc chỉ chọn node lỗi có thể không đủ? Cần xác định những tài nguyên và phần dữ liệu nào bị ảnh hưởng bởi R44?

### Bài 7: Nguồn không còn lịch sử

Tình huống độc lập: fact giữ ba năm, raw hiện chỉ giữ bảy ngày và không có dữ kiện về backup hay snapshot lịch sử. Có người đề xuất full refresh để sửa toàn bộ ba năm.

Có đủ bằng chứng để kế hoạch đó tái tạo lịch sử không? Cần làm rõ hoặc tìm thêm những gì trước khi tác động lên relation đang giữ dữ liệu?

### Bài 8: Mart ngày trở thành rỗng

Tình huống độc lập: một ngày trước có một đơn COMPLETED, sau sửa trạng thái ngày đó không còn đơn COMPLETED. Mart incremental chỉ upsert các dòng mà truy vấn group by trả về, không có cơ chế xóa phạm vi.

Vì sao một lần chạy thành công có thể vẫn giữ dòng mart cũ? Đề xuất hai cách thiết kế phù hợp với một hợp đồng mart rõ ràng.

## 18. Gợi ý tự đối chiếu

### Đáp án 1

Fact có 6 dòng, gross 610, discount 55 và net 555 training_amount_unit. Bốn đơn COMPLETED là O801, O803, O805, O806 với net 100 + 180 + 90 + 60 = 430.

Mart có ngày 2026-06-01: count 1, net 100; ngày 2026-06-02: count 1, net 180; ngày 2026-06-03: count 2, net 150. So với tổng cũ 410, sửa discount của các đơn COMPLETED cũ làm giảm 40 và thêm O806 làm tăng 60, nên tổng tăng 20.

Fact tăng 15 vì năm đơn cũ giảm tổng 45 còn O806 thêm 60. Chỉ một tổng tăng 15 không chứng minh từng khóa đúng: một dòng sai tăng và một dòng sai giảm có thể triệt tiêu nhau. Cần đối chiếu theo khóa, công thức và phạm vi.

### Đáp án 2

Sau W1, O801–O804 đã dùng R44 nhưng O806 chưa được thêm. Fact có 5 dòng, tổng 100 + 80 + 180 + 45 + 90 = 495. Mart dựng lại từ fact có net ngày 1 là 100, ngày 2 là 180, ngày 3 là 90, tổng 370.

W2 đọc cả O805 và O806. O805 giữ giá trị 90, O806 được thêm 60. Fact đạt 6 dòng và tổng 555; mart đạt tổng 430. O806 xuất hiện sau W2. Chạy lặp cùng cửa sổ với cùng nguồn/mã và cách thay theo khóa đúng phải giữ kết quả ổn định theo hợp đồng bài.

### Đáp án 3

Full refresh không tự xóa một điều kiện ngày vẫn tồn tại trong SQL. Nếu model chỉ trả W1 và được dựng lại toàn relation theo kết quả đó, phần ngoài W1 có thể không còn trong bảng mới. Đây là rủi ro phạm vi truy vấn, không phải một phép backfill bảo toàn lịch sử.

Cần kiểm tra cấu hình full_refresh cuối cùng, SQL resolve, phạm vi nguồn, trạng thái đích và cơ chế materialization. Nên tách hai chế độ, từ chối kết hợp phạm vi repair với full refresh khi hợp đồng không cho phép, và giữ phương án quay lui phù hợp trước thao tác.

### Đáp án 4

Append W1 vào T43 có thể tạo bốn bản ghi bổ sung cho những order_id đã tồn tại. Kết quả có duplicate và trộn giá trị R43/R44.

Thay partition ngày 3 bằng chỉ O806 có thể làm mất O805. Theo S44, đầu vào thay đúng ngày phải có O805 net 90 và O806 net 60, tổng 150. Còn cần xác minh chiến lược overwrite thực tế và cách xử lý batch rỗng của nền tảng.

### Đáp án 5

Không có bằng chứng đủ để chọn chắc failed chưa ghi hoặc success đã ghi. Cần query ID/lịch sử truy vấn, trạng thái transaction nếu có, dữ liệu đích theo khóa và metadata/log của attempt. Sổ running có thể chỉ là cập nhật trạng thái chưa hoàn tất.

Append không chống trùng có thể nhân đôi nếu lần trước đã commit. Cách ghi có tính chạy lặp đúng theo khóa/phạm vi, nguồn ổn định và mã xác định giúp xử lý lại an toàn hơn, nhưng phải kiểm tra các giả định đó và tác dụng phụ liên quan. Không có một bảo đảm chung chỉ từ tên incremental.

### Đáp án 6

Fact success theo R43 vẫn có thể chứa lịch sử sai công thức. Chạy riêng mart theo R44 nhưng đọc fact R43 không tự sửa net của fact. Cần xác định mọi dòng lịch sử chịu tác động công thức, nguồn đủ để tính lại, cách ghi fact và các downstream lưu kết quả cũ.

Trong tình huống S44, mục tiêu là áp R44 cho các đơn cũ và thêm O806, rồi tính lại mart. Một kế hoạch retry chỉ theo status lỗi của invocation R43 không bao quát thay đổi logic đó.

### Đáp án 7

Chưa đủ. Raw bảy ngày không cung cấp ba năm lịch sử cần dựng. Trước khi thay relation hiện có, cần tìm nguồn lịch sử, snapshot/backup, bản xuất hoặc cách phục hồi hợp lệ khác; đánh giá dữ liệu hiện có nào không thể tái tạo; giữ bản trước theo chính sách; rồi chọn kế hoạch sửa có phạm vi hoặc phục hồi phù hợp.

Nếu không có nguồn bổ sung, phải nêu rõ phần lịch sử chưa thể tính lại thay vì hứa full refresh sẽ khôi phục. Một lần chạy SQL thành công trên bảy ngày không chứng minh đã bảo toàn ba năm.

### Đáp án 8

Group by không trả dòng cho ngày không còn COMPLETED. Upsert các dòng được trả về không tự gửi một lệnh xóa cho dòng ngày cũ, nên mart có thể còn giá trị trước sửa dù invocation thành công.

Một cách là thay/xóa đúng phạm vi ngày rồi ghi đầy đủ kết quả mới, với giao dịch và trường hợp phạm vi rỗng được xử lý đúng. Cách khác là định nghĩa mart có mọi ngày từ date spine và tạo rõ một dòng count 0, amount 0 cho ngày không có đơn, nếu đó là hợp đồng sản phẩm mong muốn. Hai cách có nghĩa dữ liệu khác nhau; cần chọn và kiểm thử theo yêu cầu, không pha trộn ngầm.

## 19. Thói quen vận hành cần giữ

Với mỗi thao tác sửa dữ liệu, hãy ghi rõ trạng thái đầu, trạng thái cần đạt, nguồn/mã và tập tác động. Chọn lệnh sau khi đã biết cách ghi sẽ xử lý khóa cũ, khóa mới, delete, nhóm rỗng và dữ liệu ngoài phạm vi như thế nào.

Kết quả phục hồi có thể chuyển giao khi người khác đọc được bằng chứng để xác nhận: phần nào đã áp dụng, phần nào đã kiểm tra, downstream nào đã cập nhật và consumer đang đọc phiên bản nào. Full refresh, backfill và retry khi đó là những công cụ có phạm vi rõ trong một kế hoạch phục hồi dữ liệu có thể giải thích lại.