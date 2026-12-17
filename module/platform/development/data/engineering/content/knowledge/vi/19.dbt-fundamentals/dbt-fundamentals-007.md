# Chọn phạm vi chạy bằng selector, tag và quan hệ phụ thuộc

## 1. Chọn phạm vi chạy là quyết định về những gì cần cập nhật

Trong một dự án dbt nhỏ, chạy toàn bộ model có thể còn chấp nhận được. Khi dự án có nhiều nhánh nghiệp vụ, bảng lớn và các lịch cập nhật khác nhau, mỗi lần sửa một model mà xây lại toàn bộ sẽ tốn thời gian. Ngược lại, chọn quá hẹp có thể làm model cuối đọc đầu vào chưa được cập nhật hoặc thiếu relation trên schema mới.

Bài toán không chỉ là “viết một câu lệnh ngắn”. Người vận hành phải trả lời rõ:

1. Tài nguyên nào là mục tiêu trực tiếp?
2. Có cần xây lại upstream hay downstream không?
3. Những đầu vào không được chọn đã tồn tại và đáp ứng yêu cầu chưa?
4. Những test nào sẽ được chạy cùng phạm vi đó?
5. Có tài nguyên nào bị loại trừ, và việc loại trừ còn giữ được luồng dữ liệu hợp lệ không?

Trong dbt, **selector** là biểu thức hoặc định nghĩa dùng để xác định một tập tài nguyên. **Tag** là một thuộc tính có thể dùng làm điều kiện chọn. **Quan hệ phụ thuộc** cho phép mở rộng tập theo tổ tiên và hậu duệ trong DAG.

Sau bài này, người học cần dự đoán được tập model của một selector, nhận ra khác biệt giữa dấu cách và dấu phẩy, chọn đúng chiều `+`, dùng named selector để lưu logic tái sử dụng và kiểm tra phạm vi bằng `dbt ls` trước khi thực thi.

Các ví dụ tập trung vào biến đổi dữ liệu trong kho dữ liệu hoặc lakehouse có adapter dbt phù hợp. Selector không quyết định Spark hay warehouse nào thực thi SQL; nó quyết định những tài nguyên dbt tham gia lệnh đang chạy. Phần ingestion từ hệ thống nghiệp vụ, lịch bên ngoài dbt và cơ chế công bố dữ liệu vẫn cần được vận hành riêng.

## 2. Ba lớp cần phân biệt: tập chọn, lệnh thực thi và trạng thái môi trường

### 2.1. Tập chọn không phải thứ tự chạy

Giả sử ta chọn `fct_orders` và `mart_daily_sales`. Hai tên này xác định tài nguyên cần xử lý. DAG mới quyết định thứ tự hợp lệ giữa chúng, vì mart đọc fact.

Câu lệnh không yêu cầu dbt chạy theo thứ tự tên được gõ:

```bash
dbt run --select "mart_daily_sales fct_orders"
```

Nếu cạnh phụ thuộc đã được khai báo đúng, thứ tự topo phải tôn trọng fact trước mart. Đảo vị trí hai tên trên dòng lệnh không phải cách đổi quan hệ dữ liệu.

Ngược lại, selector không sửa được một DAG thiếu cạnh do SQL viết trực tiếp tên bảng thay vì dùng `ref()` hoặc `source()` thích hợp. Cần mô tả phụ thuộc đúng trước khi dựa vào toán tử đồ thị.

### 2.2. Cùng một biểu thức, lệnh khác nhau có thể thực thi loại tài nguyên khác nhau

| Lệnh | Mục đích trong phạm vi bài |
|---|---|
| `dbt ls` | Liệt kê tài nguyên được chọn để kiểm tra phạm vi |
| `dbt run` | Xây các model được chọn |
| `dbt test` | Thực thi các test được chọn trực tiếp hoặc gián tiếp |
| `dbt build` | Xử lý các tài nguyên được hỗ trợ như model, test, seed và snapshot theo phạm vi chọn |

Một selector có thể khớp nhiều loại tài nguyên, rồi lệnh giữ các loại phù hợp với nhiệm vụ của nó. Vì thế số model được chọn không luôn bằng tổng số tài nguyên trong log build. [Tổng quan cú pháp chọn tài nguyên](https://docs.getdbt.com/reference/node-selection/syntax).

Để học cách tính tập model một cách nhất quán, phần lớn lệnh liệt kê trong bài dùng:

```bash
dbt ls --resource-type model --select "..." --output name
```

Các dấu `...` trong đoạn trên là chỗ thay biểu thức, không phải một selector thực hành. Những ví dụ cụ thể phía sau sẽ ghi đầy đủ đối số.

### 2.3. Tài nguyên không được chọn vẫn có thể bị SQL đọc

Nếu `mart_daily_sales` đọc `fct_orders` nhưng lệnh chỉ chọn mart, dbt có thể dùng relation fact đã tồn tại. “Không xây fact trong lệnh này” không có nghĩa “SQL của mart không đọc fact”.

Ba trạng thái cần phân biệt:

| Trạng thái upstream không được chọn | Điều có thể xảy ra |
|---|---|
| Relation chưa tồn tại | Model đang chạy có thể lỗi khi truy vấn |
| Relation tồn tại nhưng dữ liệu cũ | Model cuối có thể chạy thành công với đầu vào cũ |
| Relation đã có và đúng kỳ dữ liệu yêu cầu | Chạy phạm vi hẹp có thể phù hợp |

Selector không tự kiểm chứng trạng thái này. Cần biết target, vị trí relation, dữ liệu đầu vào và bằng chứng của các lần chạy liên quan.

### 2.4. Phạm vi model không đồng nghĩa phạm vi dòng dữ liệu

`--select "fct_orders"` chọn model. Nó không có nghĩa chỉ xử lý đơn hàng hôm nay, chỉ một khách hàng hoặc chỉ partition mới nhất.

Phạm vi dòng phụ thuộc SQL, biến đầu vào được model sử dụng, materialization và chiến lược incremental. Một model được chọn vẫn có thể quét toàn bộ bảng nguồn. Không dùng số lượng model làm ước lượng duy nhất cho chi phí.

## 3. Dự án mẫu và DAG dùng xuyên suốt bài

### 3.1. Điều kiện của tình huống

Đây là ví dụ học tập tự chứa, không giả định người học đã đọc một bài khác.

Dự án tên `retail_ops` có ba source table do ingestion quản lý:

- `commerce.orders`: đơn hàng.
- `commerce.customers`: khách hàng.
- `payments.transactions`: giao dịch thanh toán.

Có 9 model đang được bật. Các model được materialize thành view hoặc table; không có model ephemeral trong ví dụ để tránh lẫn số model với relation được nhúng. Khi tính tập model, bỏ qua source, test, seed, snapshot, analysis và tài nguyên từ package khác.

Các tên nguồn trong bài là tên logic dbt, không phải chỉ dẫn kết nối tới một hệ thống bên ngoài. Bài tập chỉ yêu cầu suy ra tập tài nguyên, nên không cần giả định các giá trị tiền hoặc ngày phát sinh cụ thể.

### 3.2. Đường dẫn, tag và cha trực tiếp

| Mã ngắn | Model | Đường dẫn file | Tag có hiệu lực | Cha trực tiếp |
|---|---|---|---|---|
| A | `stg_orders` | `models/staging/commerce/stg_orders.sql` | `staging`, `daily` | `source:commerce.orders` |
| B | `stg_customers` | `models/staging/commerce/stg_customers.sql` | `staging`, `daily` | `source:commerce.customers` |
| C | `stg_payments` | `models/staging/payments/stg_payments.sql` | `staging`, `hourly`, `finance` | `source:payments.transactions` |
| D | `int_order_payments` | `models/intermediate/int_order_payments.sql` | `intermediate`, `hourly`, `finance` | A, C |
| E | `fct_orders` | `models/core/fct_orders.sql` | `core`, `hourly`, `finance` | D |
| F | `mart_daily_sales` | `models/marts/finance/mart_daily_sales.sql` | `mart`, `daily`, `finance` | E |
| G | `mart_customer_value` | `models/marts/finance/mart_customer_value.sql` | `mart`, `daily`, `finance`, `pii` | E, B |
| H | `int_order_quality` | `models/intermediate/int_order_quality.sql` | `intermediate`, `daily`, `quality` | A |
| I | `mart_data_quality` | `models/marts/quality/mart_data_quality.sql` | `mart`, `daily`, `quality` | H |

Các mã A–I chỉ giúp tính tập trong bài. Câu lệnh dbt luôn dùng tên model hoặc điều kiện thật.

Giả định các tag trong bảng là tập cuối sau khi dbt áp dụng cấu hình và kế thừa. Không có tag bổ sung ở cấp project, không có default selector và không có tài nguyên khác ngoài phạm vi đã nêu.

### 3.3. Sơ đồ quan hệ

```mermaid
flowchart LR
    SO["source: commerce.orders"] --> A["A: stg_orders"]
    SC["source: commerce.customers"] --> B["B: stg_customers"]
    SP["source: payments.transactions"] --> C["C: stg_payments"]
    A --> D["D: int_order_payments"]
    C --> D
    D --> E["E: fct_orders"]
    E --> F["F: mart_daily_sales"]
    E --> G["G: mart_customer_value"]
    B --> G
    A --> H["H: int_order_quality"]
    H --> I["I: mart_data_quality"]
```

Chỉ tính model, có 9 node và 8 cạnh model-to-model. Nếu tính thêm ba source và các cạnh vào staging, có 12 node và 11 cạnh.

Đồ thị có hai chỗ cần nhiều đầu vào: D đọc A và C; G đọc E và B. Hai chỗ này giúp thấy tại sao chọn downstream không luôn đủ cho schema mới.

Tập nhánh chất lượng H–I không đi vào báo cáo tài chính F–G. Không cần xây nhánh này chỉ vì nó cùng đọc staging đơn hàng A, trừ khi mục tiêu chạy có yêu cầu đó.

### 3.4. Các tập tag làm mốc đối chiếu

Theo bảng cấu hình:

```text
tag:finance = {C, D, E, F, G}
tag:daily   = {A, B, F, G, H, I}
tag:hourly  = {C, D, E}
tag:staging = {A, B, C}
tag:quality = {H, I}
tag:pii     = {G}
```

Tag `daily` trong ví dụ là nhãn về nhóm cập nhật dự định. Nó không tự tạo lịch mỗi ngày. Tương tự, tag `pii` không cấp hoặc thu hồi quyền truy cập dữ liệu; nó chỉ là metadata để nhóm sử dụng theo quy ước.

## 4. Chọn trực tiếp bằng tên, đường dẫn và thuộc tính

### 4.1. Chọn một model

```bash
dbt ls --resource-type model --select "fct_orders" --output name
```

Tập model: `{E}`.

Nếu muốn rõ phương thức chọn theo tên file:

```bash
dbt ls --resource-type model --select "file:fct_orders.sql" --output name
```

Trong dự án mẫu có đúng một file tên đó, kết quả vẫn là E. Không cần viết tên bảng vật lý hoặc alias để chọn model mang tên `fct_orders`.

### 4.2. Chọn theo đường dẫn

```bash
dbt ls --resource-type model --select "path:models/marts/finance" --output name
```

Tập model: `{F, G}`.

Chọn thư mục finance không tự chọn mọi upstream của F và G. Đường dẫn nói model nằm ở đâu trong dự án, không nói các relation đầu vào đã được xây chưa.

Nếu đổi cấu trúc folder, selector dùng `path:` có thể đổi kết quả dù SQL model giữ nguyên. Do đó một thay đổi di chuyển file cũng có thể tác động job.

### 4.3. Chọn theo tag hoặc cấu hình

```bash
dbt ls --resource-type model --select "tag:finance" --output name
dbt ls --resource-type model --select "tag:quality" --output name
```

Kết quả lần lượt là `{C, D, E, F, G}` và `{H, I}`.

Một số điều kiện khác như `config.materialized:incremental` có thể chọn theo cấu hình của node. Chỉ nên dùng khi mục tiêu thật sự gắn với cấu hình đó; đổi materialization có thể thay thành viên của tập. Các phương thức dùng dạng `method:value`; nêu phương thức tường minh giúp người đọc hiểu tiêu chí. [Tài liệu node selector methods](https://docs.getdbt.com/reference/node-selection/methods).

Trong bài này không giả định model nào incremental, nên không suy ra một tập cụ thể cho selector incremental.

### 4.4. Wildcard và dấu nháy của shell

Ví dụ:

```bash
dbt ls --resource-type model --select "stg_*" --output name
```

Trong dự án mẫu, biểu thức khớp A, B và C. Nếu sau này thêm `stg_refunds`, tập có thể mở rộng.

Dùng dấu nháy quanh cả biểu thức chọn để shell truyền đúng khoảng trắng, dấu phẩy, dấu sao và các ký tự toán tử cho dbt. Không dựa vào việc shell hiện tại tình cờ xử lý đúng một câu lệnh không có dấu nháy. Điều này đặc biệt hữu ích khi cùng một job được chạy từ terminal khác, CI hoặc hệ điều hành khác.

## 5. Gắn tag có chủ đích

### 5.1. Tag ở một model

Một model có thể khai báo tag trong cấu hình SQL:

```sql
{{ config(
    materialized='view',
    tags=['staging', 'hourly', 'finance']
) }}

select
    transaction_id,
    order_id,
    amount_vnd
from {{ source('payments', 'transactions') }}
```

Đây là phần minh họa của `stg_payments.sql`; các cột được đặt để biểu diễn một staging thanh toán. Trọng tâm là cấu hình tag và source, không phải logic đối soát giao dịch đầy đủ.

Có thể quản lý tập trung bằng properties YAML:

```yaml
version: 2

models:
  - name: mart_customer_value
    config:
      tags: ['mart', 'daily', 'finance', 'pii']
```

Nhóm nên chọn cách tổ chức thống nhất để người sửa biết phải tìm metadata ở đâu.

### 5.2. Tag kế thừa theo cấu hình không phải lan truyền theo DAG

Ví dụ bổ sung, độc lập với bảng tag cố định của tình huống:

```yaml
# Một phần dbt_project.yml
models:
  retail_ops:
    staging:
      +tags: ['landing_transform']
```

Các model dưới đường dẫn cấu hình `staging` có thể nhận tag đó theo hệ thống phân cấp cấu hình. Tag có tính cộng dồn qua các mức cấu hình; đặt thêm tag ở model không nên được hiểu là xóa mọi tag từ cấp trên. [Tài liệu cấu hình tags](https://docs.getdbt.com/reference/resource-configs/tags).

Điều này khác với quan hệ dữ liệu. Gắn tag `finance` cho E không tự gắn tag đó cho A, D, F hoặc G. Những node khác có tag nào phải được xác định từ cấu hình của chúng.

Trong ví dụ chính, A là upstream quan trọng của finance nhưng không có tag finance. B cũng cần cho G nhưng không có tag finance. Đây là lý do chọn tag không thể thay cho việc xét phụ thuộc.

### 5.3. Quy ước tag phục vụ vận hành

Một bộ tag dễ duy trì thường có ý nghĩa rõ:

| Nhóm ý nghĩa | Ví dụ của bài | Điều cần thống nhất |
|---|---|---|
| Lớp biến đổi | `staging`, `intermediate`, `mart` | Thế nào được coi là một lớp? |
| Nhóm nghiệp vụ | `finance`, `quality` | Ai quản lý thành viên của nhóm? |
| Nhóm lịch dự định | `hourly`, `daily` | Job nào thực sự dùng nhãn này? |
| Đặc điểm dữ liệu | `pii` | Có cơ chế quản trị nào sử dụng nhãn không? |

Không tự đặt tag chỉ để “làm cho câu lệnh hôm nay chạy được” nếu ý nghĩa của nó mâu thuẫn với quy ước chung. Khi đổi tag, cần xem các job và named selector đang dựa vào tag đó.

Tag là chuỗi, không phải một trường key-value tùy ý. Chẳng hạn `tags: ['finance', 'daily']` là danh sách nhãn; nếu cần metadata có cấu trúc khác, dùng cấu hình metadata phù hợp thay vì biến mỗi tag thành một dictionary.

## 6. Mở rộng tập bằng quan hệ phụ thuộc

### 6.1. Dấu cộng ở phía nào?

Với một model X:

| Biểu thức | Cách đọc |
|---|---|
| `X` | Chọn X |
| `+X` | Chọn X và tổ tiên của X |
| `X+` | Chọn X và hậu duệ của X |
| `+X+` | Chọn X, tổ tiên và hậu duệ của X |
| `1+X` | Chọn X và cha trực tiếp |
| `X+1` | Chọn X và con trực tiếp |

Toán tử có số giới hạn số cạnh đi qua, không giới hạn số model. `1+X` có thể thêm nhiều cha nếu X có nhiều đầu vào. [Tài liệu graph operators](https://docs.getdbt.com/reference/node-selection/graph-operators).

Với E là `fct_orders`:

| Selector | Tập model | Giải thích theo DAG mẫu |
|---|---|---|
| `fct_orders` | `{E}` | Chỉ fact |
| `+fct_orders` | `{A, C, D, E}` | Nhánh cần để tạo fact |
| `fct_orders+` | `{E, F, G}` | Fact và hai mart dùng fact |
| `+fct_orders+` | `{A, C, D, E, F, G}` | Thêm tổ tiên của E và hậu duệ của E |
| `1+fct_orders` | `{D, E}` | Chỉ thêm cha D |
| `2+fct_orders` | `{A, C, D, E}` | Thêm hai mức cha |
| `fct_orders+1` | `{E, F, G}` | Hai mart đều là con trực tiếp |

Các tập chỉ đếm model. Nếu hiển thị source/test, số tài nguyên có thể khác.

### 6.2. Vì sao +X+ chưa chắc đủ trên schema trống?

Trong `+fct_orders+`, G được chọn vì là hậu duệ của E. Tuy nhiên B không phải tổ tiên của E và cũng không phải hậu duệ của E. Do đó B không nằm trong tập.

G vẫn đọc B. Nếu staging khách hàng chưa tồn tại trên schema mới, việc có `+` ở cả hai phía E chưa đủ để bảo đảm mọi đầu vào cho G.

Lệnh khảo sát:

```bash
dbt ls --resource-type model --select "+fct_orders+" --output name
```

Phải trả ra 6 model như bảng. Không tự thêm B vào phép tính chỉ vì B cũng là cha của một model trong tập.

### 6.3. Toán tử @ cho các nhánh cần cả cha bổ sung

`@X` chọn X, hậu duệ của X và những tổ tiên cần thiết của các hậu duệ đó. Đây là cách mở rộng hữu ích khi xây một vùng downstream trên schema chưa có các nhánh đồng đầu vào. [Mô tả toán tử @](https://docs.getdbt.com/reference/node-selection/graph-operators).

```bash
dbt ls --resource-type model --select "@fct_orders" --output name
```

Tập model là:

```text
{A, B, C, D, E, F, G}
```

B được thêm vì G cần cả B và E. H–I không được thêm: chúng là nhánh khác từ A, không phải hậu duệ của E hay tổ tiên cần cho F/G.

So sánh:

```text
+fct_orders+ = {A, C, D, E, F, G}
@fct_orders = {A, B, C, D, E, F, G}
```

Ngay cả `@` cũng không xác nhận nguồn đã nạp xong, không tự tải raw và không tạo một transaction bao trùm mọi model. Nó chỉ mở rộng lựa chọn dựa trên DAG.

### 6.4. Áp dụng với tag và source

Có thể mở rộng từ cả một nhóm:

```bash
dbt ls --resource-type model --select "+tag:hourly" --output name
dbt ls --resource-type model --select "tag:hourly+" --output name
```

Với tập hourly ban đầu `{C, D, E}`:

- `+tag:hourly` cho `{A, C, D, E}`.
- `tag:hourly+` cho `{C, D, E, F, G}`.

`+tag:hourly+` cho `{A, C, D, E, F, G}`, vẫn thiếu B nếu cần xây G trên schema mới.

Nếu source đơn hàng vừa được ingestion cập nhật:

```bash
dbt ls --resource-type model --select "source:commerce.orders+" --output name
```

Tập model là `{A, D, E, F, G, H, I}`. C và B không nằm downstream của source đơn hàng; nhưng D cần C, G cần B. Một lựa chọn đúng về quan hệ tác động vẫn có thể đòi hỏi các relation ngoài tập đã sẵn sàng.

## 7. Kết hợp điều kiện bằng phép hợp và phép giao

### 7.1. Dấu cách là hợp: thỏa ít nhất một điều kiện

```bash
dbt ls --resource-type model --select "tag:finance tag:daily" --output name
```

Lựa chọn này lấy model có finance **hoặc** daily:

```text
finance = {C, D, E, F, G}
daily   = {A, B, F, G, H, I}

hợp     = {A, B, C, D, E, F, G, H, I}
```

Có 9 model. F và G nằm trong cả hai tập nhưng chỉ xuất hiện một lần trong tập kết quả; phép hợp không làm model chạy hai lần chỉ vì khớp hai điều kiện.

### 7.2. Dấu phẩy là giao: thỏa tất cả điều kiện

```bash
dbt ls --resource-type model --select "tag:finance,tag:daily" --output name
```

Kết quả chỉ có:

```text
{F, G}
```

Đây là các model vừa finance vừa daily.

Dùng dấu phẩy **không có khoảng trắng giữa các vế** để diễn đạt giao. Đừng viết `"tag:finance, tag:daily"` rồi giả định dbt hiểu giống hệt; khoảng trắng là thành phần cú pháp của phép hợp. [Tài liệu set operators](https://docs.getdbt.com/reference/node-selection/set-operators).

Bảng so sánh:

| Ý định | Biểu thức | Kết quả trên ví dụ |
|---|---|---|
| Finance hoặc daily | `tag:finance tag:daily` | 9 model |
| Finance và daily | `tag:finance,tag:daily` | F, G |
| Model trong folder finance và có tag daily | `path:models/marts/finance,tag:daily` | F, G |
| Finance hoặc quality | `tag:finance tag:quality` | C, D, E, F, G, H, I |

Một dấu cách thay một dấu phẩy có thể biến job chạy 2 model thành job chạy cả 9 model trong tình huống này.

### 7.3. Kết hợp hợp và giao

```bash
dbt ls --resource-type model --select "tag:finance,tag:daily tag:quality" --output name
```

Tính từng phần:

```text
finance giao daily = {F, G}
quality             = {H, I}

kết quả             = {F, G, H, I}
```

Mỗi phần ngăn bằng dấu cách được tính riêng, sau đó hợp các phần. Khi biểu thức có nhiều nhánh và loại trừ, nên viết thành named selector bằng YAML để người đọc dễ kiểm tra cấu trúc.

### 7.4. Mở rộng theo đồ thị trước, rồi kết hợp tập

Ví dụ:

```bash
dbt ls --resource-type model --select "stg_orders+,tag:finance" --output name
```

Tính từ DAG:

```text
stg_orders+ = {A, D, E, F, G, H, I}
finance     = {C, D, E, F, G}

giao        = {D, E, F, G}
```

A bị loại khỏi kết quả vì không mang tag finance. C bị loại vì không nằm downstream của A. Có dấu `+` trong một vế không làm mọi upstream bắt buộc được giữ lại sau phép giao.

Một ví dụ khác:

```bash
dbt ls --resource-type model --select "+mart_daily_sales,+mart_customer_value" --output name
```

Hai tập upstream tương ứng là `{A, C, D, E, F}` và `{A, B, C, D, E, G}`. Phần chung là `{A, C, D, E}`.

Đây là tập upstream chung, không phải tập đủ để xây cả hai mart vì chính F và G bị loại bởi phép giao. Nếu muốn xây cả hai báo cáo cùng mọi tổ tiên, phải hợp hai tập:

```bash
dbt ls --resource-type model --select "+mart_daily_sales +mart_customer_value" --output name
```

Kết quả hợp là `{A, B, C, D, E, F, G}`.

## 8. Loại trừ bằng --exclude và kiểm tra hậu quả

### 8.1. Loại bỏ khỏi tập đã chọn

```bash
dbt ls --resource-type model --select "tag:finance" --exclude "tag:pii" --output name
```

Tập finance ban đầu là `{C, D, E, F, G}`; loại G được `{C, D, E, F}`.

`--exclude` dùng biểu thức chọn để xác định phần bị bỏ khỏi tập lựa chọn. [Tài liệu exclude](https://docs.getdbt.com/reference/node-selection/exclude).

Câu lệnh này không xóa relation của G trong warehouse, không thu hồi quyền và không chứng minh các model còn lại không chứa dữ liệu nhạy cảm. Nó chỉ không chọn G cho lệnh hiện tại.

### 8.2. Loại một node không tự loại mọi downstream

Xét:

```bash
dbt ls --resource-type model --select "+mart_daily_sales" --exclude "stg_payments" --output name
```

Tính tập:

```text
+mart_daily_sales = {A, C, D, E, F}
loại C            → {A, D, E, F}
```

D vẫn được chọn dù đọc C. Nếu C đã có và đáp ứng yêu cầu, việc không xây lại C có thể là chủ đích. Nếu C thiếu hoặc cũ, D có thể lỗi hoặc đọc dữ liệu không phù hợp.

dbt không tự bù một node đã loại chỉ vì node khác cần nó. Cũng không nên giả định mọi con của C sẽ tự bị bỏ vì C nằm trong `--exclude`.

Nếu đổi phần loại trừ thành:

```bash
dbt ls --resource-type model --select "+mart_daily_sales" --exclude "stg_payments+" --output name
```

C cùng các hậu duệ D, E, F, G bị đưa vào tập loại trừ. G vốn không nằm trong tập chọn ban đầu; kết quả còn lại chỉ là `{A}`.

Phép tính đúng, nhưng mục tiêu xây mart F không còn được thực hiện. Vì vậy cần đối chiếu tập kết quả với mục tiêu vận hành, không chỉ kiểm tra biểu thức có hợp lệ.

### 8.3. Exclude không phải cơ chế cách ly dữ liệu

Giả sử nhóm gắn tag pii cho G rồi chạy:

```bash
dbt run --select "tag:finance" --exclude "tag:pii"
```

Điều này không ngăn model D hoặc E đọc một source có cột nhạy cảm. Tag và selection không thay thế grants, masking, chính sách truy cập hay việc phân loại dữ liệu ở đúng lớp.

Tương tự, loại một model để “tránh chi phí” không bảo đảm giảm truy vấn nguồn nếu các view downstream vẫn làm warehouse đọc dữ liệu tương ứng. Phải xem SQL và materialization để hiểu chi phí thực tế.

## 9. Lưu phạm vi tái sử dụng trong selectors.yml

### 9.1. Khi nào nên dùng named selector?

Một named selector phù hợp khi:

- Nhiều job dùng chung một định nghĩa phạm vi.
- Biểu thức có nhiều phép hợp, giao hoặc loại trừ.
- Nhóm muốn xem xét thay đổi phạm vi trong cùng quy trình version control với mã dbt.
- Tên job cần phản ánh mục tiêu rõ hơn một chuỗi điều kiện dài.

File `selectors.yml` đặt ở cấp gốc dự án dbt, không đặt trong thư mục `models/`. Mỗi selector có `name` và `definition`; có thể thêm `description`. [Tài liệu YAML selectors](https://docs.getdbt.com/reference/node-selection/yaml-selectors).

Các đoạn YAML bên dưới là nội dung minh họa cho dự án thực hành, không phải yêu cầu sửa các file khác của nền tảng học tập.

### 9.2. Ba định nghĩa có tập kết quả rõ ràng

```yaml
selectors:
  - name: finance_daily_outputs
    description: Chỉ các đầu ra có cả tag finance và daily.
    definition:
      intersection:
        - method: tag
          value: finance
        - method: tag
          value: daily

  - name: finance_reports_with_inputs
    description: Hai mart tài chính và mọi tổ tiên cần để xây chúng.
    definition:
      union:
        - method: fqn
          value: mart_daily_sales
          parents: true
        - method: fqn
          value: mart_customer_value
          parents: true

  - name: finance_daily_without_pii
    description: Các đầu ra finance daily, bỏ model gắn tag pii.
    definition:
      intersection:
        - method: tag
          value: finance
        - method: tag
          value: daily
        - exclude:
            - method: tag
              value: pii
```

Theo dự án mẫu, tập model của từng selector là:

| Named selector | Tập model | Số model |
|---|---|---:|
| `finance_daily_outputs` | F, G | 2 |
| `finance_reports_with_inputs` | A, B, C, D, E, F, G | 7 |
| `finance_daily_without_pii` | F | 1 |

Vế `parents: true` trong định nghĩa thứ hai tương đương lấy upstream cho mỗi mart. Dùng phép hợp để giữ đủ cả hai mart và các tổ tiên chung; tổ tiên chung không bị tính hai lần.

Định nghĩa thứ ba chỉ thay phạm vi model chạy. Tên “without_pii” ở đây được hiểu là “bỏ các model mang tag pii”, không phải một chứng nhận rằng mọi dữ liệu còn lại đã được kiểm tra và không chứa thông tin cá nhân.

### 9.3. Gọi named selector theo phiên bản dbt

Trong dbt v1.12 trở lên có hỗ trợ phương thức `selector:`, có thể kiểm tra và chạy:

```bash
dbt ls --resource-type model --select "selector:finance_reports_with_inputs" --output name
dbt build --select "selector:finance_reports_with_inputs"
```

Với những dự án dbt v1 dùng cú pháp `--selector`:

```bash
dbt ls --resource-type model --selector finance_reports_with_inputs --output name
dbt build --selector finance_reports_with_inputs
```

Kiểm tra `dbt --version` và trợ giúp của lệnh trong môi trường đang dùng. Không áp dụng một cú pháp mới chỉ vì nó xuất hiện trong tài liệu phiên bản khác.

Khi dùng `--selector`, không ghép thêm `--select` hoặc `--exclude` với kỳ vọng chúng sẽ được kết hợp. dbt dùng named selector và có thể bỏ qua các cờ đó; từ v1.12 có cảnh báo cho tình huống này. Nếu phiên bản hỗ trợ, dùng phương thức `selector:` trong biểu thức `--select` để kết hợp tường minh. [Tài liệu phương thức selector](https://docs.getdbt.com/reference/node-selection/methods#selector).

Ví dụ ở phiên bản hỗ trợ:

```bash
dbt ls --resource-type model --select "selector:finance_daily_outputs" --exclude "tag:pii" --output name
```

Kết quả là F. Với phiên bản cũ hơn, đưa điều kiện loại trừ vào định nghĩa YAML tương ứng thay vì trộn các cờ có hành vi bỏ qua.

### 9.4. Named selector là công thức được lưu, không phải danh sách đóng băng

`finance_daily_outputs` lấy F và G hôm nay vì chúng khớp tag. Nếu ngày mai thêm một mart finance/daily mới, selector có thể lấy thêm model đó. Tương tự, đổi tag hoặc đường dẫn có thể làm tập kết quả thay đổi dù tên selector giữ nguyên.

Những thay đổi sau cần kiểm tra lại tập:

- Thêm hoặc đổi tag ở model hoặc cấp cấu hình cha.
- Di chuyển file khi selector dùng đường dẫn.
- Thêm `ref()` làm thay đổi tổ tiên/hậu duệ.
- Bật/tắt model hoặc thay package khả dụng.
- Đổi định nghĩa named selector.
- Đổi cấu hình môi trường làm DAG có khác biệt.

Có thể định nghĩa selector mặc định bằng `default: true`, nhưng phải hiểu tác động đến những lệnh không nêu phạm vi. Ví dụ chính không đặt default selector. Khi điều tra một job “không ghi select mà vẫn chạy ít model”, cần kiểm tra default selector thay vì mặc định đó là lỗi.

## 10. Test có thể được chọn gián tiếp

### 10.1. Vì sao chỉ xem danh sách model chưa đủ?

`dbt ls --resource-type model` rất hữu ích để kiểm tra tập model. Tuy nhiên `dbt build` còn có thể chạy data tests. Một test có thể tham chiếu nhiều model, kể cả một model không được chọn để xây lại.

Thêm ba data test minh họa vào tình huống, không đổi các cạnh model-to-model:

| Test minh họa | Model mà test tham chiếu |
|---|---|
| `t_unique_orders` | E |
| `t_order_customer_links` | E và B |
| `t_order_amount_balance` | E và D |

Ví dụ `t_order_customer_links` kiểm tra khách hàng của fact có trong staging khách hàng. Dữ liệu cụ thể và cách viết test không phải trọng tâm của bài; cần biết rõ tập cha để tính lựa chọn.

Giả định lệnh chọn trực tiếp chỉ E bằng tên model `fct_orders`, không dùng `+`; ba test không được chọn trực tiếp bởi điều kiện khác.

### 10.2. Các chế độ indirect selection

Các chế độ lựa chọn gián tiếp khác nhau ở điều kiện lấy test theo model được chọn:

| Chế độ | Điều kiện khái quát với test được chọn gián tiếp |
|---|---|
| `eager` | Có ít nhất một cha được chọn |
| `cautious` | Mọi cha của test đều được chọn |
| `buildable` | Mọi cha của test thuộc tập được chọn hoặc các tổ tiên của tập đó |
| `empty` | Không thêm test bằng lựa chọn gián tiếp |

Đây là chính sách chọn test, không phải chính sách tự tạo các model cha còn thiếu. Test được chọn trực tiếp bằng tên, tag hoặc toán tử đồ thị cần được phân biệt với việc được thêm gián tiếp. [Tài liệu lựa chọn test](https://docs.getdbt.com/reference/node-selection/test-selection-examples).

Theo fixture và điều kiện chỉ chọn E:

| Test | eager | cautious | buildable | empty |
|---|---|---|---|---|
| `t_unique_orders`, cha E | Có | Có | Có | Không |
| `t_order_customer_links`, cha E và B | Có | Không | Không | Không |
| `t_order_amount_balance`, cha E và D | Có | Không | Có | Không |

D là tổ tiên của E; B không phải tổ tiên của E. Đây là lý do hai test nhiều cha có kết quả khác trong buildable.

Các con số model ở những phần trước không bao gồm ba test mới này.

### 10.3. Kiểm tra cả tập test trước một lần chạy hẹp

Ví dụ:

```bash
dbt ls --resource-type test --select "fct_orders" --indirect-selection cautious --output name
dbt ls --resource-type test --select "fct_orders" --indirect-selection buildable --output name
```

Trong tình huống mẫu, lệnh thứ nhất lấy `t_unique_orders`; lệnh thứ hai lấy `t_unique_orders` và `t_order_amount_balance`.

Nếu chọn eager, test tham chiếu B có thể cần relation B sẵn có dù B không được xây trong lệnh này. Điều đó có thể phù hợp trên môi trường đã chuẩn bị, nhưng sẽ gây lỗi hoặc đọc trạng thái ngoài dự định nếu B thiếu hoặc cũ.

Có thể dùng cùng ý định lựa chọn cho build:

```bash
dbt build --select "fct_orders" --indirect-selection cautious
```

Lệnh trên không làm E đủ đầu vào trên schema mới. E vẫn cần D; D và các upstream khác phải đã có hoặc được chọn theo nhu cầu. Giảm phạm vi test không sửa một phạm vi model thiếu đầu vào.

### 10.4. Không coi thiếu test là kiểm thử đã đạt

Nếu một test không được chọn, nó chưa được đánh giá trong lần chạy đó. Không ghi nhận “test pass” cho test bị loại hoặc không được lấy gián tiếp.

Khi báo cáo một lần chạy hẹp, nên nêu phạm vi model và test thực sự đã thực thi. Trạng thái thành công chỉ có ý nghĩa trong phạm vi được chọn và điều kiện môi trường của lần đó.

## 11. Chọn phạm vi theo mục tiêu vận hành

### 11.1. Sửa logic fact trên môi trường phát triển đã có đầu vào

Tình huống: chỉ sửa SQL của E, muốn cập nhật fact và các mart chịu ảnh hưởng. A, B, C và D đã tồn tại, dữ liệu của chúng phù hợp với mục tiêu kiểm tra.

Lựa chọn ứng viên:

```bash
dbt ls --resource-type model --select "fct_orders+" --output name
```

Tập model là `{E, F, G}`. Có thể dùng cùng biểu thức cho build sau khi kiểm tra cả test liên quan.

Đặt thêm dấu cộng phía trước sẽ mở rộng đến A, C và D. Việc đó có thể đúng nếu cần xây lại upstream, nhưng không phải yêu cầu mặc nhiên của mọi thay đổi SQL ở E.

B vẫn cần cho G dù không nằm trong tập. Phải giữ giả định “B đã có và phù hợp” trong quyết định, không chỉ nhớ con số 3 model.

### 11.2. Lần đầu xây hai mart tài chính trên schema mới

Tình huống: muốn xây F và G; mọi relation model ở schema phát triển đều chưa có. Ba source đã sẵn sàng và được cấu hình đúng.

Tập cần có là `{A, B, C, D, E, F, G}`.

Có thể diễn đạt bằng:

```bash
dbt ls --resource-type model --select "+mart_daily_sales +mart_customer_value" --output name
```

hoặc dùng named selector `finance_reports_with_inputs`.

Không cần H–I cho mục tiêu hai mart này. Tuy nhiên nếu chính sách phát hành yêu cầu chạy nhánh chất lượng trước khi chấp nhận dữ liệu tài chính, phải biểu diễn yêu cầu đó trong thiết kế kiểm tra/điều phối phù hợp. Một nhánh độc lập không tự trở thành cổng chất lượng chỉ vì tên nó chứa `quality`.

### 11.3. Nguồn thanh toán vừa được nạp lại

Tình huống: nguồn `payments.transactions` đã cập nhật. Muốn làm mới các model chịu tác động, còn hai nguồn commerce và các relation staging tương ứng đã có, đúng kỳ dữ liệu yêu cầu.

```bash
dbt ls --resource-type model --select "source:payments.transactions+" --output name
```

Tập model là `{C, D, E, F, G}`.

Nếu chạy trên schema chưa có A hoặc B, lựa chọn trên có thể chưa đủ. Một lựa chọn mở rộng theo downstream và các cha cần thiết là:

```bash
dbt ls --resource-type model --select "@stg_payments" --output name
```

Kết quả model là `{A, B, C, D, E, F, G}`.

H–I không bị thêm chỉ vì A được lấy như một tổ tiên bổ sung. `@` không có nghĩa lấy mọi nhánh trong toàn bộ thành phần liên thông của đồ thị.

### 11.4. Chỉ cập nhật báo cáo chất lượng

Nếu A đã có và còn phù hợp:

```bash
dbt ls --resource-type model --select "tag:quality" --output name
```

Tập là `{H, I}`.

Nếu cần tạo cả upstream của báo cáo chất lượng:

```bash
dbt ls --resource-type model --select "+mart_data_quality" --output name
```

Tập là `{A, H, I}`. Không cần C, D, E, F hoặc G cho quan hệ dữ liệu của nhánh này.

### 11.5. Bảng quyết định cho tình huống mẫu

| Mục tiêu | Biểu thức ứng viên | Model được chọn | Giả định quan trọng |
|---|---|---|---|
| Chạy lại riêng fact | `fct_orders` | E | D đã có và phù hợp |
| Fact thay đổi, cập nhật downstream | `fct_orders+` | E, F, G | D và B đã có, phù hợp |
| Xây fact cùng upstream | `+fct_orders` | A, C, D, E | Hai source tương ứng sẵn sàng |
| Xây hai mart tài chính cùng upstream | `+mart_daily_sales +mart_customer_value` | A, B, C, D, E, F, G | Ba source sẵn sàng |
| Làm mới theo nguồn thanh toán | `source:payments.transactions+` | C, D, E, F, G | A và B sẵn sàng |
| Xây downstream thanh toán trên schema mới | `@stg_payments` | A, B, C, D, E, F, G | Ba source sẵn sàng |
| Chạy báo cáo chất lượng cùng upstream | `+mart_data_quality` | A, H, I | Nguồn đơn hàng sẵn sàng |

Bảng đưa ra ứng viên theo giả định, không phải một lịch cố định cho mọi nền tảng. Muốn chọn đúng phải biết điều kiện thực tế của target.

## 12. Kiểm tra trước chạy và lưu bằng chứng phạm vi

### 12.1. Dùng ls để xem lựa chọn, không để đoán trạng thái database

`dbt ls` đọc dự án và profile để giải các logic liên quan target nhưng không kết nối database để chạy truy vấn. Nó giúp xác nhận tài nguyên nào khớp biểu thức, không xác nhận relation vật lý nào đang có hoặc đã cập nhật. [Tài liệu lệnh ls](https://docs.getdbt.com/reference/commands/list).

Một quy trình cho target `dev` đã được cấu hình:

```bash
dbt ls --target dev --resource-type model --select "fct_orders+" --output name
dbt ls --target dev --resource-type test --select "fct_orders+" --output name
dbt build --target dev --select "fct_orders+"
```

Lệnh test preview phải dùng cùng chính sách `--indirect-selection` và cấu hình liên quan với lệnh build nếu mục tiêu là đối chiếu phạm vi test.

Nếu dùng `fct_orders+`, một số test có thể được chạm tới trực tiếp qua toán tử đồ thị. Đừng lấy bảng của mục 10, vốn giả định chọn tên `fct_orders` không có `+`, áp nguyên xi cho mọi biểu thức khác.

### 12.2. Những điều phải giữ giống nhau giữa xem trước và chạy

Giữa lệnh liệt kê với lệnh thực thi, cố gắng giữ cùng:

- Phiên bản mã nguồn.
- Target và cấu hình môi trường.
- Các biến/giá trị cấu hình có thể làm thay đổi DAG.
- Selector và điều kiện exclude.
- Chính sách lựa chọn test.
- Phiên bản dbt cùng adapter liên quan.

Nếu đồng đội đổi tag hoặc model trong lúc đó, một chuỗi biểu thức giống nhau có thể cho tập khác. Lưu chỉ câu lệnh chưa đủ để tái hiện phạm vi nếu thiếu mã và cấu hình mà câu lệnh đã sử dụng.

### 12.3. Ghi nhận phạm vi dự kiến và phạm vi thực thi

Một bản ghi vận hành tối thiểu có thể trình bày trong ticket hoặc log nội bộ như sau:

```text
Mục tiêu:
  Cập nhật fact đơn hàng và các mart chịu tác động.

Môi trường:
  target=dev
  code_revision=<mã commit thực tế>

Lựa chọn:
  select=fct_orders+
  exclude=không có
  indirect_selection=<chế độ đã dùng>

Model dự kiến:
  fct_orders
  mart_daily_sales
  mart_customer_value

Đầu vào ngoài tập:
  int_order_payments đã có và đáp ứng kỳ dữ liệu yêu cầu
  stg_customers đã có và đáp ứng kỳ dữ liệu yêu cầu

Kết quả:
  Đối chiếu model/test thực sự chạy, lỗi hoặc bị bỏ qua theo log.
```

Các chuỗi trong dấu ngoặc nhọn phải được điền bằng dữ kiện thật khi dùng, không để lại trong bản ghi vận hành.

Đây là mô tả quyết định chạy. Nó không thay thế kết quả kiểm tra dữ liệu hoặc cơ chế xác nhận công bố hoàn tất.

### 12.4. Tập chọn đúng không bảo đảm mọi model đều được thực thi thành công

Một model có thể được chọn nhưng thất bại. Downstream có thể bị skip theo cách thực thi, lỗi, test và cấu hình của lần chạy. Không đánh đồng “được ls liệt kê” với “đã hoàn tất”.

Sau build, đọc log và kết quả thực thi để phân biệt:

- Đã được chọn.
- Đã bắt đầu.
- Hoàn tất thành công.
- Gặp lỗi.
- Bị skip hoặc chưa được thực hiện.

Nếu cần chạy lại sau lỗi, tính lại mục tiêu và trạng thái đầu vào. Không tự giả định lần chạy lại hẹp luôn tương đương một lần chạy đầy đủ đã thành công.

## 13. Các giới hạn cần nhớ khi tối ưu phạm vi

### 13.1. Thay đổi mã và thay đổi dữ liệu là hai tín hiệu khác nhau

Một model không đổi SQL vẫn có thể cần chạy vì source có dữ liệu mới. Ngược lại, sửa mô tả hoặc tag có thể đổi metadata/lựa chọn mà không tương đương việc đầu vào đã cập nhật.

Các phương thức nâng cao như `state:modified` dùng artifact trạng thái để so sánh dự án. Chúng cần ngữ cảnh state và cấu hình riêng; không thay thế tự động cho logic “dữ liệu nào vừa đến”. Bài này không giả định đã có artifact state hay cơ chế defer.

Trước khi dùng một selector nâng cao trong CI, người học cần hiểu nó chọn theo tín hiệu nào và những relation ngoài tập sẽ được giải về đâu.

### 13.2. Chạy ít model chưa chắc ít công việc

Một mart có thể đọc nhiều view lồng nhau. Chạy lại riêng mart vẫn làm engine thực hiện truy vấn phức tạp qua các view. Ngược lại, một model table đã có có thể làm downstream đọc nhanh hơn nhưng cần chiến lược cập nhật riêng.

Cần đánh giá thời gian, lượng dữ liệu quét, materialization và yêu cầu độ mới. Selector hỗ trợ giới hạn công việc ở cấp tài nguyên; nó không phải bộ tối ưu chi phí thay cho warehouse.

### 13.3. Full refresh là hành vi thực thi, không phải một phép chọn an toàn hơn

`--full-refresh` không có nghĩa “chọn đủ upstream”. Nó có thể làm thay đổi cách tái tạo các tài nguyên hỗ trợ hành vi đó trong tập đã chọn. Nếu một model incremental cần rebuild toàn bộ, phải hiểu chi phí và tác động của nó riêng.

Không thêm full refresh như một cách sửa việc chọn thiếu cha. Sửa phạm vi bằng selector phù hợp, rồi quyết định chiến lược materialization theo yêu cầu thực tế.

### 13.4. Không có một selector đúng cho mọi lần chạy

Một phạm vi hợp lệ trên schema lâu năm có thể thiếu đầu vào trên schema mới. Một phạm vi cho job làm mới hàng giờ có thể không đủ cho backfill nghiệp vụ. Một phạm vi bỏ model có tag pii có thể vẫn đọc source nhạy cảm.

Cách chọn nên xuất phát từ mục tiêu, DAG và trạng thái môi trường, sau đó kiểm tra tập cụ thể. Khi mục tiêu đổi, cần đánh giá lại phạm vi thay vì chỉ tái sử dụng một câu lệnh đã từng thành công.

## 14. Bài tập

Dùng đúng 9 model A–I, tag, đường dẫn và DAG đã cho. Các câu đếm model không tính source hoặc test. Chỉ mục bài tập về test dùng thêm ba test ở mục 10.

### Bài 1 — Phân biệt hợp và giao

Xác định tập model và số model của từng biểu thức:

1. `tag:finance`
2. `tag:daily`
3. `tag:finance tag:daily`
4. `tag:finance,tag:daily`
5. `tag:finance,tag:daily tag:quality`

Một job dự định chạy các model vừa finance vừa daily nhưng dùng biểu thức số 3. Phạm vi thực tế lớn hơn dự định bao nhiêu model?

### Bài 2 — Chọn chiều phụ thuộc

Tính tập model cho:

1. `+fct_orders`
2. `fct_orders+`
3. `+fct_orders+`
4. `1+fct_orders`
5. `2+fct_orders`
6. `@fct_orders`

Giải thích tại sao B có trong lựa chọn số 6 nhưng không có trong số 3. Vì sao H và I không xuất hiện ở cả hai?

### Bài 3 — Source mới và schema mới

Ingestion vừa cập nhật source thanh toán. Một kỹ sư chọn:

```bash
dbt build --select "source:payments.transactions+"
```

1. Liệt kê model được chọn.
2. D và G còn cần model nào ngoài tập?
3. Trong điều kiện nào phạm vi này có thể phù hợp?
4. Nếu mọi relation model ở schema mới đều chưa có, đề xuất một selector để xây downstream thanh toán cùng các cha cần thiết.
5. Selector đề xuất có cần lấy H–I không? Vì sao?

### Bài 4 — Hậu quả của exclude

Tính tập model cho hai lệnh:

```bash
dbt ls --resource-type model --select "+mart_daily_sales" --exclude "stg_payments" --output name
dbt ls --resource-type model --select "+mart_daily_sales" --exclude "stg_payments+" --output name
```

Trả lời thêm:

1. Ở lệnh thứ nhất, D có bị loại tự động vì C bị loại không?
2. Ở lệnh thứ hai, mục tiêu xây mart F còn được đáp ứng không?
3. Việc exclude một model có xóa relation đang tồn tại hoặc ngăn mọi truy vấn đọc nó không?

### Bài 5 — Định nghĩa named selector

Viết một named selector tên `finance_daily_only` chọn các model:

- Có cả tag finance và daily.
- Loại model gắn tag pii.

Sau đó:

1. Nêu tập model dự kiến.
2. Viết lệnh ls dùng `selector:` nếu phiên bản hỗ trợ.
3. Viết cách gọi với `--selector`.
4. Giải thích vì sao không nên ghép `--selector finance_daily_only` với `--exclude tag:pii` để tạo logic bổ sung.

### Bài 6 — Tag thay đổi, phạm vi thay đổi

Giữ nguyên DAG nhưng thêm tag finance cho H. Các tag khác giữ nguyên.

1. Tập `tag:finance` mới là gì?
2. Tập `tag:finance,tag:daily` mới là gì?
3. Tập `stg_orders+,tag:finance` mới là gì?
4. Việc H có thêm tag finance có tự làm I nhận tag finance không?
5. Vì sao job có thể chạy thêm model dù không sửa câu lệnh hoặc file selectors.yml?

### Bài 7 — Chọn test gián tiếp

Chỉ chọn model E bằng `--select "fct_orders"`, không dùng toán tử `+`. Không có test nào được chọn trực tiếp bằng tên/tag.

Ba test:

- `t_unique_orders` tham chiếu E.
- `t_order_customer_links` tham chiếu E và B.
- `t_order_amount_balance` tham chiếu E và D.

1. Liệt kê test được chọn theo eager, cautious, buildable và empty.
2. Vì sao buildable xử lý hai test nhiều cha khác nhau?
3. Chọn cautious có tự tạo D để E chạy trên schema trống không?
4. Test không được chọn có được ghi nhận là pass trong lần chạy này không?

### Bài 8 — Phát hiện một quyết định chạy chưa đủ bằng chứng

Một báo cáo ghi: “`dbt ls` cho ra 3 model E, F, G, vì vậy chắc chắn chỉ cần chạy 3 model này và mọi bảng đầu vào đã mới.”

1. Phần nào của kết luận được ls hỗ trợ?
2. Phần nào cần bằng chứng khác?
3. Nêu tối thiểu các thông tin phải biết trước khi build E–F–G trên target đã dùng.
4. Nếu đổi sang schema hoàn toàn mới nhưng giữ mục tiêu xây F và G, hãy đề xuất phạm vi model phù hợp.

## 15. Hướng dẫn tự đối chiếu

### Đáp án bài 1

| Câu | Tập model | Số model |
|---|---|---:|
| 1 | C, D, E, F, G | 5 |
| 2 | A, B, F, G, H, I | 6 |
| 3 | A, B, C, D, E, F, G, H, I | 9 |
| 4 | F, G | 2 |
| 5 | F, G, H, I | 4 |

Dự định là 2 model F–G, còn biểu thức số 3 chọn 9 model: lớn hơn **7 model**. Dấu cách tạo hợp; dấu phẩy không khoảng trắng tạo giao. F và G không bị lặp trong phép hợp.

### Đáp án bài 2

| Câu | Tập model |
|---|---|
| 1 | A, C, D, E |
| 2 | E, F, G |
| 3 | A, C, D, E, F, G |
| 4 | D, E |
| 5 | A, C, D, E |
| 6 | A, B, C, D, E, F, G |

B là cha của G. G là hậu duệ của E, nên `@fct_orders` lấy thêm B để các hậu duệ có đủ tổ tiên theo DAG. B không phải tổ tiên hay hậu duệ của E, vì vậy `+fct_orders+` không lấy B.

H–I là nhánh khác từ A. Chúng không phải hậu duệ của E và không tạo đầu vào cho F/G nên không thuộc các tập số 3 hoặc số 6.

### Đáp án bài 3

1. Chọn C, D, E, F và G.
2. D cần A; G cần B. Hai model đó ở ngoài tập chọn, nhưng các relation của chúng vẫn có thể được SQL đọc.
3. Phạm vi có thể phù hợp nếu các đầu vào ngoài tập đã tồn tại, đáp ứng cấu trúc, kỳ dữ liệu, quyền và yêu cầu độ mới của lần chạy. Source thanh toán cũng phải đã sẵn sàng.
4. Một lựa chọn là:

```bash
dbt ls --resource-type model --select "@stg_payments" --output name
```

Tập dự kiến A, B, C, D, E, F, G. Sau khi đối chiếu đúng mục tiêu và test, có thể dùng cùng selector cho build.

5. Không cần H–I cho quan hệ dữ liệu của downstream thanh toán. Chúng không là đầu vào của F/G; không mở rộng mọi con của một tổ tiên vừa được thêm.

### Đáp án bài 4

Tập ban đầu của `+mart_daily_sales` là A, C, D, E, F.

- Loại riêng C còn A, D, E, F.
- Loại C và downstream còn A.

Ở lệnh thứ nhất, D không tự bị loại. Nó vẫn cần relation C khi chạy. Nếu relation đó thiếu hoặc không đúng trạng thái, phạm vi có thể không đạt yêu cầu.

Ở lệnh thứ hai, F bị loại nên không còn thực hiện mục tiêu xây mart F.

Exclude thay đổi lựa chọn của lệnh; không phải DDL xóa bảng và không phải cơ chế cấm SQL đọc relation ngoài tập.

### Đáp án bài 5

Một định nghĩa đúng:

```yaml
selectors:
  - name: finance_daily_only
    description: Model finance và daily, bỏ model mang tag pii.
    definition:
      intersection:
        - method: tag
          value: finance
        - method: tag
          value: daily
        - exclude:
            - method: tag
              value: pii
```

Tập dự kiến chỉ có F.

Với phiên bản hỗ trợ `selector:`:

```bash
dbt ls --resource-type model --select "selector:finance_daily_only" --output name
```

Cách gọi bằng cờ named selector:

```bash
dbt ls --resource-type model --selector finance_daily_only --output name
```

Không ghép thêm `--select`/`--exclude` vào cách gọi `--selector` để trông chờ một phép kết hợp. Các cờ có thể bị bỏ qua khi named selector được dùng; đặt logic trong định nghĩa hoặc dùng phương thức `selector:` trên phiên bản hỗ trợ.

### Đáp án bài 6

1. Finance mới: `{C, D, E, F, G, H}`.
2. Finance giao daily: `{F, G, H}`.
3. `stg_orders+` vẫn là `{A, D, E, F, G, H, I}`. Giao finance mới được `{D, E, F, G, H}`.
4. Không. Tag không tự lan từ một model sang model downstream theo DAG. I chỉ nhận finance nếu cấu hình có hiệu lực của I cũng cho tag đó.
5. Selector dùng điều kiện trên metadata. Thành viên của điều kiện đã đổi khi tag đổi, nên giữ nguyên công thức vẫn có thể tạo tập khác.

### Đáp án bài 7

| Chế độ | Test được chọn gián tiếp |
|---|---|
| eager | Cả 3 test |
| cautious | `t_unique_orders` |
| buildable | `t_unique_orders`, `t_order_amount_balance` |
| empty | Không thêm test gián tiếp |

D là tổ tiên của E nên thỏa điều kiện buildable cho test E–D. B không phải tổ tiên của E và không được chọn, nên test E–B không được lấy bởi buildable trong điều kiện đề bài.

Cautious không xây D. Nó điều chỉnh lựa chọn test; E vẫn cần đầu vào tồn tại hoặc được chọn theo cách khác.

Test chưa được chọn chưa được thực thi, vì vậy không được báo là pass trong lần chạy này. Nếu đổi biểu thức thành `fct_orders+` hoặc chọn test trực tiếp, phải tính lại thay vì dùng nguyên bảng đáp án này.

### Đáp án bài 8

1. ls hỗ trợ kết luận rằng với mã, cấu hình, target và selector đã dùng, tập model được liệt kê là E, F, G.
2. Nó không xác nhận relation D hoặc B tồn tại, không đo độ mới dữ liệu, không chứng minh source đã nạp hoàn tất và không bảo đảm các model/test sẽ chạy thành công.
3. Cần biết đúng target, vị trí relation, trạng thái D và B, cấu trúc/độ mới của đầu vào, phạm vi test, quyền truy cập và mục tiêu cập nhật. Cũng cần giữ cùng mã/cấu hình khi thực thi.
4. Phạm vi phù hợp để xây hai mart cùng upstream là A, B, C, D, E, F, G. Ví dụ:

```bash
dbt ls --resource-type model --select "+mart_daily_sales +mart_customer_value" --output name
```

Hoặc dùng named selector `finance_reports_with_inputs` đã định nghĩa. Các source vẫn phải sẵn sàng; mở rộng model không tự tải raw.

## 16. Các câu hỏi tự kiểm tra trước một lần chạy hẹp

Trước khi thực thi, người học nên trả lời được:

- Biểu thức chọn thỏa đúng ý định “hoặc” hay “và” chưa?
- Dấu cộng đang mở upstream hay downstream?
- Có cha bổ sung nào của downstream nằm ngoài tập không?
- Những relation ngoài tập có tồn tại và phù hợp với kỳ dữ liệu cần dùng không?
- Exclude có loại mất đầu ra cần xây hoặc để lại một model cần đầu vào chưa có không?
- Test nào được chọn trực tiếp, test nào được thêm gián tiếp và test nào chưa được đánh giá?
- Named selector có thay đổi thành viên do tag, đường dẫn hoặc DAG mới không?
- Bằng chứng sau chạy có phân biệt tài nguyên được chọn với tài nguyên thật sự hoàn tất không?

Một lựa chọn phạm vi tốt gắn mục tiêu cập nhật với tập tài nguyên cụ thể và điều kiện đầu vào rõ ràng. Khi hiểu được cả biểu thức lẫn DAG, người vận hành có thể chạy đúng nhánh cần thiết và giải thích được vì sao phạm vi đó đáp ứng lần chạy đang thực hiện.
