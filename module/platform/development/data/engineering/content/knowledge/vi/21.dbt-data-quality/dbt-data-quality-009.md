# Thiết kế chiến lược kiểm thử khi có thay đổi model hoặc nguồn

## 1. Bắt đầu từ điều có thể sai, không bắt đầu từ số lượng test

Một thay đổi nhỏ trong dbt có thể tác động nhiều hơn file vừa sửa. Đổi tên một cột nguồn làm staging không đọc được dữ liệu; sửa điều kiện trạng thái làm số tiền thay đổi; thêm một dimension làm join nhân dòng; đổi materialization làm lần incremental không còn tương đương lần rebuild.

Chiến lược kiểm thử phải nối được bốn phần:

```text
Thay đổi cụ thể
→ rủi ro đối với hợp đồng dữ liệu
→ kiểm tra có thể phát hiện rủi ro
→ bằng chứng và điều kiện chấp nhận
```

Mục tiêu không phải chạy toàn bộ test ở mọi lần sửa. Mục tiêu là kiểm tra đủ những hành vi có thể bị thay đổi, trong điều kiện giúp kết luận có ý nghĩa. Một bộ test chạy nhanh nhưng đọc sai môi trường hoặc so hai cutoff khác nhau có thể cho bằng chứng gây hiểu nhầm.

Bài này dùng một tình huống tự chứa về đơn hàng: nguồn chuyển sang cấu trúc mới, đồng thời nhóm cần thay cách tính chỉ tiêu từ số tiền gốc sang số tiền sau giảm giá. Người học sẽ tách hai loại thay đổi, dựng oracle nhỏ, chọn phạm vi theo DAG và tổ chức kiểm tra từ logic tới sản phẩm tiêu thụ.

Ví dụ SQL hướng đến PostgreSQL và dbt. Với Spark, lakehouse hoặc một warehouse khác, các câu kiểm tra, materialization và khả năng unit test phải theo adapter/phiên bản thực tế.

## 2. Xác định loại thay đổi và hợp đồng cần giữ

### 2.1. Những thay đổi có cùng số dòng diff nhưng khác mức rủi ro

| Loại thay đổi | Ví dụ | Rủi ro cần kiểm tra |
|---|---|---|
| Cấu trúc nguồn | Đổi cột/tên bảng/kiểu | SQL không chạy, mất định dạng, cast sai |
| Ngữ nghĩa nguồn | Một dòng đổi từ đơn sang dòng hàng | Join/tổng bị nhân dù cột vẫn đủ |
| Miền giá trị | Thêm trạng thái mới | Dòng bị loại hoặc phân loại nhầm |
| Logic model | Trừ giảm giá thay vì dùng tổng gốc | Số liệu đổi ngoài phạm vi dự kiến |
| Khóa/grain | Đổi khóa đơn thành khóa đơn+dòng | Trùng, mất dòng, incremental khớp sai |
| Quan hệ join | Thêm dimension hoặc đổi kiểu join | Rơi dòng, nhân dòng, giá trị unknown |
| Trạng thái incremental | Đổi filter, unique key hoặc strategy | Bỏ cập nhật cũ, replay trùng, sai delete |
| Vật lý/nền tảng | Đổi view thành table, nâng adapter | Quyền, DDL/DML, chi phí và commit thay đổi |
| Metadata/selection | Đổi tag, exposure hoặc selector | Job kiểm tra thiếu/thừa phạm vi |
| Consumer | Dashboard đổi join/filter | Dữ liệu model đúng nhưng sản phẩm sai |

Một thay đổi không sửa SQL vẫn có thể làm kết quả sai. Nguồn có thêm mã, bảng tham chiếu đổi nghĩa hoặc cấu hình môi trường thay đổi đều cần được xét.

### 2.2. Viết rõ điều giữ nguyên và điều thay đổi có chủ đích

Trước khi so baseline với candidate, cần phân biệt:

- **Bất biến:** grain, khóa, đơn vị, số dòng thuộc phạm vi, chính sách loại trạng thái, hoặc ý nghĩa cột không được đổi.
- **Chênh lệch có chủ đích:** chỉ tiêu mới sẽ tăng/giảm những dòng nào, vì quy tắc nào.
- **Chưa biết:** dữ kiện hoặc chính sách cần xác nhận, chưa được biến thành kỳ vọng.
- **Ngoài phạm vi:** các tính năng không được thay trong lần này.

Nếu mục tiêu là refactor giữ nguyên hành vi, khác biệt dữ liệu cần được giải thích hoặc chặn. Nếu mục tiêu là sửa một công thức sai, buộc output bằng baseline sẽ ngăn chính sửa lỗi mong muốn.

Không dùng “mọi tổng phải giống production” như tiêu chí mặc định cho một thay đổi nghiệp vụ.

### 2.3. Mức độ kiểm tra theo ảnh hưởng và khả năng phục hồi

Xem xét:

1. Model có những downstream/consumer nào?
2. Có ảnh hưởng chỉ tiêu hoặc giao diện ổn định không?
3. Có thay dữ liệu lịch sử hoặc chỉ dữ liệu mới?
4. Có trạng thái persisted/incremental khó dựng lại không?
5. Có nguồn đầy đủ cho rebuild không?
6. Có thể kiểm tra trên vùng riêng và chuyển publication không?
7. Lỗi có thể được phát hiện trước khi người dùng thấy kết quả không?

Các câu trả lời định hướng độ sâu của kiểm tra. Không đánh giá rủi ro chỉ bằng số dòng code.

## 3. Fixture: chuyển nguồn và sửa công thức có kiểm soát

### 3.1. Hợp đồng đầu ra chuẩn hóa

Staging `stg_orders` phải trả:

```text
order_id          text
customer_id       text
order_date        date
order_status      text
gross_amount_vnd  bigint
discount_vnd      bigint
```

Grain một dòng/đơn. Các khóa không null/duy nhất; tiền là số nguyên theo **đồng Việt Nam**, không phải nghìn đồng. Discount không null, không âm và không lớn hơn gross.

Các trạng thái chuẩn được cho phép là paid, pending và refunded. Không có thuế, tỷ giá, hoàn tiền một phần hoặc nhiều dòng hàng trong fixture.

Chỉ paid được đưa vào fact `fct_recognized_sales`. Từ “recognized” ở đây là tên chỉ tiêu học tập, không khẳng định một chuẩn ghi nhận doanh thu kế toán.

### 3.2. Nguồn S0 trước chuyển đổi

Bảng logic orders ở nguồn cũ có các trường:

| order_id | customer_id | ordered_on | status | gross_vnd | coupon_vnd |
|---|---|---|---|---:|---:|
| O1 | C1 | 2026-09-01 | paid | 120000 | 10000 |
| O2 | C1 | 2026-09-01 | pending | 80000 | 0 |
| O3 | C2 | 2026-09-02 | paid | 200000 | 20000 |
| O4 | C2 | 2026-09-02 | refunded | 50000 | 5000 |
| O5 | C3 | 2026-09-02 | paid | 100000 | 0 |

S0 giữ đủ 5 đơn, tổng gross 550000 đồng và tổng discount 35000 đồng. Các tổng này là tổng nguồn của mọi trạng thái, không phải chỉ tiêu paid.

### 3.3. Nguồn S1 sau chuyển đổi

Nguồn mới giữ cùng grain và ý nghĩa tiền, đổi tên cột và bộ mã:

| order_key | buyer_key | business_date | state | gross_amount_vnd | discount_amount_vnd |
|---|---|---|---|---:|---:|
| O1 | C1 | 2026-09-01 | CAPTURED | 120000 | 10000 |
| O2 | C1 | 2026-09-01 | WAITING | 80000 | 0 |
| O3 | C2 | 2026-09-02 | CAPTURED | 200000 | 20000 |
| O4 | C2 | 2026-09-02 | REFUNDED | 50000 | 5000 |
| O5 | C3 | 2026-09-02 | CAPTURED | 100000 | 0 |

Quy tắc tương đương nguồn được xác nhận cho fixture:

```text
CAPTURED → paid
WAITING  → pending
REFUNDED → refunded
```

Mã khác phải bị phát hiện, không tự thành paid hoặc “other” để job chạy tiếp.

Hai tập S0/S1 biểu diễn cùng một snapshot nghiệp vụ **K17**, đủ đúng 5 order_id đã liệt kê. K17 là nhãn dữ liệu giả định của bài, không phải tính năng tự có khi chạy dbt. Nguồn được giữ cố định để phép so không lẫn dữ liệu phát sinh mới.

### 3.4. Khách hàng dùng để kiểm tra enrichment

| customer_id | region |
|---|---|
| C1 | north |
| C2 | south |
| C3 | north |
| C4 | south |

Dimension có grain một dòng/khách, khóa duy nhất. C4 không có đơn trong fixture.

Model enriched giữ grain một dòng/đơn paid. Nó không tạo dòng fact cho C4.

### 3.5. Hai phiên bản logic

- **M0:** recognized_amount_vnd bằng gross_amount_vnd cho đơn paid.
- **M1:** recognized_amount_vnd bằng gross_amount_vnd trừ discount_vnd cho đơn paid.

Đổi từ M0 sang M1 là thay đổi nghiệp vụ có chủ đích. Chuyển S0 sang S1 là thay đổi giao diện nguồn cần giữ tương đương sau staging.

Đầu ra fact:

| order_id | Gross | Discount | M0 | M1 | M1 trừ M0 |
|---|---:|---:|---:|---:|---:|
| O1 | 120000 | 10000 | 120000 | 110000 | -10000 |
| O3 | 200000 | 20000 | 200000 | 180000 | -20000 |
| O5 | 100000 | 0 | 100000 | 100000 | 0 |

Cả hai có 3 đơn paid. M0 tổng **420000 đồng**; M1 tổng **390000 đồng**. Chênh lệch -30000 đúng bằng tổng discount của các đơn paid. Discount 5000 của O4 refunded không được trừ vào chỉ tiêu này.

### 3.6. Ma trận đối chiếu tách hai nguyên nhân

| Nguồn | Logic M0 | Logic M1 |
|---|---:|---:|
| S0 qua staging cũ | 3 đơn / 420000 | 3 đơn / 390000 |
| S1 qua staging mới | 3 đơn / 420000 | 3 đơn / 390000 |

Ma trận chỉ có ý nghĩa khi cùng snapshot K17 và các đầu vào khách hàng tương đương.

Cách đọc:

1. Giữ M0, đổi S0→S1: đầu ra chuẩn hóa và kết quả M0 phải bằng nhau.
2. Giữ một nguồn chuẩn hóa, đổi M0→M1: chỉ có chênh lệch -10000/-20000/0 trên ba khóa.
3. Chạy S1+M1: kết quả cuối phải đúng oracle M1 và các bất biến.

Không gộp hai thay đổi rồi chỉ xem tổng cuối. Một lỗi nguồn tăng số tiền có thể bù với lỗi công thức giảm số tiền, làm tổng cuối tình cờ đúng.

## 4. DAG và phạm vi ảnh hưởng

### 4.1. Những tài nguyên của fixture

| Mã | Model | Cha trực tiếp |
|---|---|---|
| A | stg_orders | source:shop.orders |
| B | stg_customers | source:shop.customers |
| C | fct_recognized_sales | A |
| D | dim_customers | B |
| E | fct_sales_enriched | C và D |
| F | mart_daily_sales | E |
| G | mart_region_sales | E |

Hai sản phẩm khai báo bằng exposure:

- `daily_sales_dashboard` đọc F.
- `region_sales_dashboard` đọc G.

```mermaid
flowchart LR
    SO["source: shop.orders"] --> A["A: stg_orders"]
    SC["source: shop.customers"] --> B["B: stg_customers"]
    A --> C["C: fct_recognized_sales"]
    B --> D["D: dim_customers"]
    C --> E["E: fct_sales_enriched"]
    D --> E
    E --> F["F: mart_daily_sales"]
    E --> G["G: mart_region_sales"]
    F --> X["daily_sales_dashboard"]
    G --> Y["region_sales_dashboard"]
```

Bảy model của bài không bao gồm source/test/exposure. Những model này có 6 cạnh model-to-model.

### 4.2. Thay đổi C không có nghĩa chỉ kiểm tra C

C thay công thức ảnh hưởng E, F, G và cả hai sản phẩm. E còn cần D, dù D không phải hậu duệ của C.

Các tập model:

```text
C+  = {C, E, F, G}
+C+ = {A, C, E, F, G}
@C  = {A, B, C, D, E, F, G}
```

Trên schema thử mới, cần chọn đủ đầu vào hoặc dùng cơ chế defer có điều kiện rõ. Không coi một bảng dimension đã tồn tại ở schema local là bằng chứng kiểm thử có thể dựng lại từ đầu.

### 4.3. Nguồn đổi mà mã dbt không đổi vẫn cần kiểm tra

Nếu source bổ sung state mới hoặc thay grain ngoài quy trình, file dự án có thể giữ nguyên. Một cơ chế phát hiện mã sửa đổi không thể tự chứng minh dữ liệu nguồn vẫn thỏa hợp đồng.

Cần chủ động chọn nhánh nguồn chịu tác động:

```bash
dbt ls --resource-type model --select "source:shop.orders+" --output name
```

Trong fixture, tập là A, C, E, F, G. B/D là đầu vào ngoài nhánh đó nhưng E vẫn cần.

Phân tích tác động cần cả DAG đã khai báo và hiểu biết về thay đổi nguồn, bảng tham chiếu, macro, cấu hình, consumer chưa được phản ánh đầy đủ trong graph.

## 5. Một ma trận kiểm thử theo rủi ro

| Rủi ro của lần thay đổi | Kiểm tra cụ thể | Điều kiện chấp nhận |
|---|---|---|
| Tên/kiểu cột S1 sai | Parse/compile và truy vấn schema trong vùng thử | Staging có đủ cột chuẩn, kiểu/đơn vị đúng |
| Mã CAPTURED ánh xạ sai | Unit fixture cho ba state và unknown | Đúng paid/pending/refunded; unknown bị phát hiện |
| Nguồn S1 đổi grain | Khóa order, số dòng theo khóa, so với K17 | Không trùng/mất đơn; một dòng/order |
| Discount null/âm/vượt gross | Data tests đầu vào | Không có dòng vi phạm trong phạm vi chấp nhận |
| Logic M1 trừ sai | Unit test và oracle theo O1/O3/O5 | 110000/180000/100000 |
| Refactor làm rơi trạng thái | So tập khóa đã chọn, cả pending/refunded | Chỉ O1/O3/O5 ở fact |
| Join E nhân dòng | Unique order ở D/C/E và đối chiếu tổng | E có 3 dòng, tổng M1 390000 |
| Phân bổ ngày/vùng sai | Đối chiếu từng nhóm | Đúng bảng oracle, không chỉ đúng tổng |
| Model persisted còn dữ liệu cũ | Rebuild/backfill theo kế hoạch | Toàn phạm vi bị tác động dùng công thức mới |
| CI đọc lẫn dữ liệu | Kiểm tra Relation/cutoff/ref được giải | So sánh trên K17 hoặc ghi rõ giới hạn |
| BI vẫn dùng số tiền cũ | Đối chiếu dataset/refresh/visual | Hai sản phẩm đọc output mới đúng nghĩa |
| Runtime/adapter không tương thích | Integration build theo bộ phiên bản triển khai | DDL/DML, quyền, thời gian phù hợp |

Ma trận nối rủi ro với kiểm tra có mục tiêu. Không cần một test độc lập cho mọi ô nếu một kiểm tra bao phủ nhiều rủi ro, nhưng phải biết bằng chứng nào hỗ trợ kết luận nào.

## 6. Chuẩn bị candidate và các oracle có thể kiểm tra

### 6.1. Source YAML phản ánh đúng bảng thử

Trong dự án thực hành, giả sử nguồn S1 được đặt ở bảng `landing_shop.orders_v2_k17` đã khóa nội dung theo fixture:

```yaml
version: 2

sources:
  - name: shop
    schema: landing_shop
    tables:
      - name: orders
        identifier: orders_v2_k17
      - name: customers
        identifier: customers_k17
```

Định danh có K17 chỉ là cách minh họa một nguồn thử cố định. Nó không thay thế cơ chế chụp snapshot/đóng băng nguồn thực tế.

Giữ alias nguồn logic orders để model không cần biết tên bảng vật lý. Vẫn phải kiểm tra profile, database/schema, quyền và nội dung thật của bảng được trỏ tới.

### 6.2. Staging S1 giữ hợp đồng chuẩn

`stg_orders.sql` của candidate:

```sql
{{ config(materialized='view') }}

select
    cast(order_key as text) as order_id,
    cast(buyer_key as text) as customer_id,
    cast(business_date as date) as order_date,
    case upper(trim(state))
        when 'CAPTURED' then 'paid'
        when 'WAITING' then 'pending'
        when 'REFUNDED' then 'refunded'
        else null
    end as order_status,
    cast(gross_amount_vnd as bigint) as gross_amount_vnd,
    cast(discount_amount_vnd as bigint) as discount_vnd
from {{ source('shop', 'orders') }}
```

Unknown được biểu diễn thành null để một kiểm tra miền/not_null phát hiện. Không tự đưa unknown vào paid hoặc loại khỏi nguồn mà không có bằng chứng.

Nếu nguồn có chuỗi tiền không cast được, model có thể lỗi trước khi data test chạy. Đây là một dạng lỗi đầu vào cần phát hiện ở lớp raw/quy trình nạp hoặc vùng kiểm tra kiểu phù hợp, không có nghĩa mọi dữ liệu sai đều sẽ xuất hiện trong test sau staging.

Staging S0 trước đó chỉ đổi tên các cột theo hợp đồng chuẩn và giữ status paid/pending/refunded. Khi so tương đương nguồn, hai staging phải trả cùng 5 dòng chuẩn hóa.

### 6.3. Fact M1 thể hiện thay đổi tối thiểu

`fct_recognized_sales.sql`:

```sql
{{ config(materialized='table') }}

select
    o.order_id,
    o.customer_id,
    o.order_date,
    o.gross_amount_vnd,
    o.discount_vnd,
    o.gross_amount_vnd - o.discount_vnd
        as recognized_amount_vnd
from {{ ref('stg_orders') }} as o
where o.order_status = 'paid'
```

M0 có cùng grain/filter nhưng recognized_amount_vnd là gross_amount_vnd. Việc thay công thức không đổi chính sách chọn trạng thái.

Không dùng coalesce(discount_vnd,0) nếu hợp đồng yêu cầu discount có giá trị. Làm vậy có thể che sự thiếu trường ở nguồn mới và báo quá số tiền.

Công thức M1 tạo net sau giảm giá trong bài; tên/description của chỉ tiêu và tài liệu consumer phải được cập nhật cho đúng ý nghĩa.

### 6.4. Các output downstream cần được định nghĩa đủ rõ

- D đọc bốn khách hiện tại từ B, giữ customer_id/region, một dòng/khách.
- E left join C với D theo customer_id, giữ toàn bộ cột C và thêm region.
- F group E theo order_date, lấy count(*) và sum(recognized_amount_vnd).
- G group E theo region, lấy count(*) và sum(recognized_amount_vnd).

Oracle cuối của M1:

| Output F theo ngày | Số đơn | Số tiền, đồng |
|---|---:|---:|
| 2026-09-01 | 1 | 110000 |
| 2026-09-02 | 2 | 280000 |

| Output G theo vùng | Số đơn | Số tiền, đồng |
|---|---:|---:|
| north | 2 | 210000 |
| south | 1 | 180000 |

Tổng F/G đều 3 đơn và 390000 đồng. Kiểm tra từng nhóm giúp phát hiện ngày/vùng bị gán nhầm mà tổng chung không đổi.

## 7. Unit tests cho logic và data tests cho hợp đồng

### 7.1. Unit test bảo vệ công thức và tập trạng thái

Nếu bộ dbt/adapter hỗ trợ unit test tích hợp, một YAML dưới models có thể viết:

```yaml
version: 2

unit_tests:
  - name: recognized_sales_net_policy
    model: fct_recognized_sales
    given:
      - input: ref('stg_orders')
        rows:
          - {order_id: O1, customer_id: C1, order_date: '2026-09-01', order_status: paid, gross_amount_vnd: 120000, discount_vnd: 10000}
          - {order_id: O2, customer_id: C1, order_date: '2026-09-01', order_status: pending, gross_amount_vnd: 80000, discount_vnd: 0}
          - {order_id: O3, customer_id: C2, order_date: '2026-09-02', order_status: paid, gross_amount_vnd: 200000, discount_vnd: 20000}
          - {order_id: O4, customer_id: C2, order_date: '2026-09-02', order_status: refunded, gross_amount_vnd: 50000, discount_vnd: 5000}
          - {order_id: O5, customer_id: C3, order_date: '2026-09-02', order_status: paid, gross_amount_vnd: 100000, discount_vnd: 0}
    expect:
      rows:
        - {order_id: O1, customer_id: C1, order_date: '2026-09-01', gross_amount_vnd: 120000, discount_vnd: 10000, recognized_amount_vnd: 110000}
        - {order_id: O3, customer_id: C2, order_date: '2026-09-02', gross_amount_vnd: 200000, discount_vnd: 20000, recognized_amount_vnd: 180000}
        - {order_id: O5, customer_id: C3, order_date: '2026-09-02', gross_amount_vnd: 100000, discount_vnd: 0, recognized_amount_vnd: 100000}

  - name: recognized_sales_full_discount
    model: fct_recognized_sales
    given:
      - input: ref('stg_orders')
        rows:
          - {order_id: B1, customer_id: C1, order_date: '2026-09-03', order_status: paid, gross_amount_vnd: 50000, discount_vnd: 50000}
    expect:
      rows:
        - {order_id: B1, customer_id: C1, order_date: '2026-09-03', gross_amount_vnd: 50000, discount_vnd: 50000, recognized_amount_vnd: 0}
```

Ca B1 độc lập với fixture K17, không làm tăng số đơn/tổng của K17. Nó bảo vệ ranh giới discount bằng gross: kết quả 0 hợp lệ, không được loại dòng vì số tiền không dương.

Unit test dùng fixture tĩnh để kiểm tra SQL; phải có phiên bản/adapter và metadata parent phù hợp. Nó không xác nhận dữ liệu production hiện tại thỏa hợp đồng. [Tài liệu unit tests](https://docs.getdbt.com/docs/build/unit-tests).

Không tạo unit test chỉ sao chép cùng công thức vào expected bằng một macro. Các giá trị 110000/180000/100000/0 được tính theo hợp đồng đã nêu.

### 7.2. Kiểm tra ánh xạ nguồn ở đúng ranh giới

Unit test của C mock A nên không tự kiểm tra CASE state trong A. Cần một ca cho chính `stg_orders`, mock `source('shop','orders')` theo cột S1:

- CAPTURED trả paid.
- WAITING trả pending.
- REFUNDED trả refunded.
- Một state chưa biết trả null để cổng dữ liệu phát hiện.
- Khóa/ngày/tiền được đổi tên đúng, không đổi đơn vị.

Nếu một unit test stage unknown trả null pass, điều đó chỉ chứng minh hành vi phân loại đã định. Nó không cho phép unknown đi vào output chính thức. Data test/cổng chấp nhận vẫn phải chặn nó.

Với nguồn đổi tên/kiểu thật, cần thêm integration build trên relation S1. Mock đầy đủ cột không chứng minh hệ thống nguồn thực tế đang cung cấp các cột đó.

### 7.3. Properties kiểm tra những giả định quan trọng

```yaml
version: 2

models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: customer_id
        data_tests:
          - not_null
      - name: order_date
        data_tests:
          - not_null
      - name: order_status
        data_tests:
          - not_null
      - name: gross_amount_vnd
        data_tests:
          - not_null
      - name: discount_vnd
        data_tests:
          - not_null

  - name: dim_customers
    columns:
      - name: customer_id
        data_tests:
          - not_null
          - unique

  - name: fct_recognized_sales
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: recognized_amount_vnd
        data_tests:
          - not_null

  - name: fct_sales_enriched
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: region
        data_tests:
          - not_null
```

Singular data test cho hợp đồng miền/tiền của staging:

```sql
select *
from {{ ref('stg_orders') }}
where
    order_status is null
    or order_status not in ('paid', 'pending', 'refunded')
    or gross_amount_vnd is null
    or gross_amount_vnd < 0
    or discount_vnd is null
    or discount_vnd < 0
    or discount_vnd > gross_amount_vnd
```

Test phải trả 0 dòng cho dữ liệu được chấp nhận. Data tests tìm các bản ghi vi phạm những assertions cụ thể; không tự tạo bằng chứng nguồn hoàn tất. [Hướng dẫn data tests](https://docs.getdbt.com/docs/build/data-tests).

Với fixture, discount không null là quy tắc nguồn. Nếu muốn đổi null thành 0 ở một nghiệp vụ khác, phải xác nhận rồi cập nhật hợp đồng và tests, không sửa ngầm để tránh lỗi.

### 7.4. Kiểm tra join không chỉ bằng số tiền cuối

Một truy vấn tìm khách thiếu:

```sql
select
    f.order_id,
    f.customer_id
from {{ ref('fct_recognized_sales') }} as f
left join {{ ref('dim_customers') }} as d
    on f.customer_id = d.customer_id
where d.customer_id is null
```

Cần đồng thời kiểm tra uniqueness của dimension. Anti-join không phát hiện một customer_id có hai dòng hợp lệ nhưng làm E nhân đôi.

Sau enrichment:

- C có 3 dòng, E có 3 dòng.
- order_id ở cả hai không trùng.
- Tổng gross/discount/recognized giữ đúng theo cùng ba khóa.
- Region đúng với từng khách.

Nếu một join tạo 4 dòng và làm tổng tăng, không dùng DISTINCT trên tổng hợp cuối để che vấn đề grain.

## 8. So baseline với candidate trên cùng dữ liệu

### 8.1. Baseline gồm mã, cấu hình và đầu vào

Để tái hiện phép so, ghi lại:

```text
Baseline:
  revision M0 và cấu hình/adapter đã dùng
  nguồn S0 snapshot K17
  dimension khách hàng snapshot tương ứng
  relation đầu ra và bằng chứng build/test

Candidate:
  revision chứa staging S1 và logic M1
  nguồn S1 snapshot tương đương K17
  cùng phạm vi khách hàng
  relation đầu ra và bằng chứng build/test
```

Nếu baseline chạy hôm qua trên ít đơn hơn và candidate chạy hôm nay trên dữ liệu mới, chênh lệch không chỉ đại diện thay đổi mã.

Giữ baseline/candidate ở schema hoặc môi trường riêng. Không ghi đè baseline rồi mới cố so. Khi chỉ có nguồn đang chuyển động, cần snapshot/cutoff hoặc một phương pháp so sánh có giới hạn được ghi rõ.

Một timestamp “max updated_at” không tự chứng minh hai tập đầu vào bằng nhau. Cần kiểm tra tập khóa, số lượng và hợp đồng completeness theo nguồn.

### 8.2. So staging để cô lập thay đổi nguồn

Giả sử hai vùng thử đã có:

- `baseline_k17.stg_orders` từ S0.
- `candidate_k17.stg_orders` từ S1.

Trước so, khóa đã được xác minh không null/duy nhất. Một truy vấn PostgreSQL:

```sql
select
    coalesce(b.order_id, c.order_id) as order_id,
    b.customer_id as baseline_customer,
    c.customer_id as candidate_customer,
    b.order_status as baseline_status,
    c.order_status as candidate_status
from baseline_k17.stg_orders as b
full outer join candidate_k17.stg_orders as c
    on b.order_id = c.order_id
where
    b.order_id is null
    or c.order_id is null
    or row(
        b.customer_id,
        b.order_date,
        b.order_status,
        b.gross_amount_vnd,
        b.discount_vnd
    ) is distinct from row(
        c.customer_id,
        c.order_date,
        c.order_status,
        c.gross_amount_vnd,
        c.discount_vnd
    )
```

Kết quả mong đợi 0 dòng. `IS DISTINCT FROM` giúp so cả trường hợp null theo nghĩa của PostgreSQL. Hai schema là tên của fixture; không sao chép chúng vào job thật nếu chưa xác định môi trường.

Nếu có duplicate key, full join có thể nhân kết quả và không còn là phép so một-một. Đó là lý do kiểm tra khóa đứng trước phép đối chiếu.

### 8.3. So công thức theo chênh lệch được cho phép

Với cùng tập đơn paid, candidate M1 phải giữ khóa/khách/ngày/gross/discount và đổi recognized đúng bằng trừ discount.

Một điều kiện kiểm tra từng khóa có thể là:

```sql
c.recognized_amount_vnd
    is distinct from
    (b.recognized_amount_vnd - b.discount_vnd)
```

Điều kiện này chỉ có nghĩa khi b là M0 theo hợp đồng đã biết, khóa/nguồn đã đối chiếu và b.recognized bằng gross. Không dùng một baseline không rõ công thức làm chuẩn.

Cần kiểm tra cả khóa chỉ có ở một phía và các cột bất biến. Nếu chỉ inner join rồi tính chênh lệch, một đơn bị rơi ở candidate có thể không xuất hiện trong báo cáo so.

Bảng chênh lệch được chấp nhận của fixture:

```text
O1: -10000
O3: -20000
O5:      0
Không có khóa thêm hoặc mất.
```

Tổng -30000 là kiểm tra bổ sung, không thay bảng theo khóa.

### 8.4. Phân loại chênh lệch để ra quyết định

| Loại | Ví dụ | Hành động |
|---|---|---|
| Đúng chủ đích | O1 giảm 10000 vì discount | Ghi nhận cùng căn cứ nghiệp vụ |
| Không tương thích ngoài dự định | O3 đổi customer_id | Chặn và điều tra |
| Khác dữ liệu đầu vào | Candidate có thêm order không thuộc K17 | Tạo lại điều kiện so hoặc giới hạn kết luận |
| Khác môi trường/kiểu | Mã/string/date được parse khác | Sửa cấu hình/cast hoặc xác định chính sách |
| Chưa đủ bằng chứng | Không biết baseline đọc cutoff nào | Không tuyên bố tương đương |
| Sai số đã được định nghĩa | Một chỉ tiêu có quy tắc làm tròn cụ thể | So theo dung sai có căn cứ, không dùng tùy ý |

Tiền nguyên trong fixture không có dung sai làm tròn. Đừng cho phép sai 1% chỉ để một chênh lệch chưa hiểu được vượt qua.

## 9. Chọn phạm vi kiểm thử bằng DAG và state

### 9.1. Xem trước tập model và tập test riêng

Khi sửa C:

```bash
dbt ls --resource-type model --select "fct_recognized_sales+" --output name
dbt ls --resource-type test --select "fct_recognized_sales+" --output name
```

Tập model là C/E/F/G. Tập tests phụ thuộc những kiểm tra đã khai báo và chính sách lựa chọn; không suy nó chỉ có đúng bốn test vì có bốn model.

Nếu cần đủ đầu vào trên schema mới:

```bash
dbt ls --resource-type model --select "@fct_recognized_sales" --output name
```

Tập phải có cả A/B/C/D/E/F/G trong fixture.

Một model không được chọn để xây vẫn có thể được SQL/test đọc từ một relation đã tồn tại. Phải biết relation đó ở đâu và có phù hợp dữ liệu so sánh không.

### 9.2. State selection so dự án với một trạng thái đã lưu

Một workflow CLI có thể lưu artifact manifest của baseline ở một thư mục riêng, rồi chọn tài nguyên mới/sửa cùng downstream:

```bash
dbt ls --target ci --resource-type model --select "state:modified+" --state "./work/state/baseline" --output name
```

Thư mục baseline phải được chuẩn bị từ revision/lần chạy được xác định trước và giữ riêng với output của lệnh hiện tại. Không dùng cùng thư mục target đang bị ghi lại để làm nơi giữ manifest baseline.

State selection dùng metadata/artifact để so tài nguyên dự án; nó hỗ trợ phạm vi kiểm tra theo thay đổi mã/cấu hình được nhận diện. [Tài liệu local state](https://docs.getdbt.com/reference/node-selection/state-selection).

Không khẳng định luôn chỉ A và C được đánh modified trong fixture. Tập thực tế còn phụ thuộc loại thay đổi, macro, cấu hình, artifact và phiên bản. Dùng ls rồi đối chiếu với phân tích tác động bằng tay.

### 9.3. Những gì state:modified không tự chứng minh

State comparison không phải một phép so toàn bộ dữ liệu warehouse:

- Source thêm state mới nhưng YAML/SQL không đổi có thể không làm model được đánh modified.
- Một relation bị sửa ngoài dbt không được coi là đã kiểm tra chỉ vì code giữ nguyên.
- Thay giá trị biến, metadata, macro hoặc seed có những quy tắc nhận diện riêng theo cơ chế/phiên bản.
- Một manifest chứa địa chỉ relation không tự đóng băng nội dung của relation đó.

Tài liệu dbt có nêu các giới hạn của state comparison, gồm artifact bị ghi đè và những thay đổi không được nhận diện giống nhau. [Các lưu ý khi so state](https://docs.getdbt.com/reference/node-selection/state-comparison-caveats).

Vì vậy cần bổ sung những node/kiểm tra bắt nguồn từ thay đổi dữ liệu hoặc quy trình, không chỉ dùng một selector như một định nghĩa đầy đủ của rủi ro.

Một thay đổi tag có thể làm job chọn phạm vi khác. Dù cơ chế state có đánh dấu model hay không, bản thân selector/job vẫn cần được kiểm tra.

### 9.4. Defer giúp đọc upstream đã có, không tạo ra dữ liệu thử độc lập

Một lệnh CI minh họa:

```bash
dbt build --target ci --select "state:modified+" --defer --state "./work/state/baseline"
```

Nó giả định có artifact phù hợp và quyền đọc những relation được defer. Candidate phải ghi vào vùng CI riêng.

Defer có thể giải ref của node không được chọn về relation trong state khi đáp ứng điều kiện của dbt. Nếu relation local đã tồn tại, nó có thể được ưu tiên theo hành vi mặc định; lựa chọn favor-state có ý nghĩa khác và phải dùng có chủ đích. Ephemeral không được defer như một relation độc lập. [Tài liệu defer](https://docs.getdbt.com/reference/node-selection/defer).

Cần kiểm tra SQL/Relation được giải tên, không chỉ câu lệnh có cờ defer.

Defer không tự:

- Clone mọi bảng thành snapshot bất biến.
- Đổi source sang snapshot K17.
- Giữ các đầu vào production không thay đổi trong lúc CI chạy.
- Chứng minh candidate dùng cùng bộ dữ liệu như baseline.
- Cấp quyền hoặc ngăn mã CI ghi production nếu credential quá rộng.

Đặc biệt, nguồn S1 thay cấu trúc phải được kiểm thử qua staging candidate. Đọc lại staging baseline cũ có thể làm ca CI pass nhưng bỏ qua chính giao diện nguồn cần kiểm tra.

### 9.5. Tests nhiều cha có thể đọc qua nhiều môi trường

Giả sử C được build trong CI, D không được chọn và defer về baseline. Test giữa E/C/D có thể đọc một tập dữ liệu trộn giữa CI và môi trường state.

Nếu C dùng mẫu 5 đơn K17 còn D chỉ có mẫu 2 khách khác, test quan hệ có thể fail vì dữ liệu không cùng phạm vi. Nếu D production rất rộng, một test có thể pass mà chưa xác nhận bản dimension candidate đang cần triển khai.

Không tự loại toàn bộ relationships tests để job xanh. Chọn bộ đầu vào tương thích, mở rộng phạm vi hoặc nêu rõ giới hạn của test cross-environment.

Các chế độ indirect selection ảnh hưởng những data tests được thêm theo tài nguyên đã chọn:

- Eager có thể lấy test khi một cha được chọn.
- Cautious chỉ lấy test gián tiếp khi các cha đều thuộc tập chọn.
- Buildable xét tập chọn và tổ tiên theo cơ chế của nó.
- Empty không thêm tests bằng lựa chọn gián tiếp.

Đây là chính sách selection, không phải chính sách tự dựng mọi relation còn thiếu. Test được chọn trực tiếp bởi tên hoặc toán tử đồ thị vẫn phải được phân biệt. [Tài liệu test selection](https://docs.getdbt.com/reference/node-selection/test-selection-examples).

Kiểm tra tập test với đúng cờ sẽ dùng khi chạy, và ghi nhận test không được chọn là chưa chạy.

## 10. Kiểm thử trạng thái khi model là incremental

### 10.1. Công thức mới không tự cập nhật dòng cũ

Fixture chính dùng table để dễ đối chiếu toàn phạm vi. Nếu C là incremental và chỉ chọn order có updated_at mới, O1/O3 cũ có thể không được tính lại.

Sau thay M0→M1, đích có thể trộn:

```text
Đơn cũ: recognized_amount theo gross.
Đơn mới: recognized_amount theo gross - discount.
```

Schema vẫn hợp lệ và những dòng mới có thể pass unit test. Cần xác định phạm vi backfill/rebuild để mọi dòng chịu ảnh hưởng dùng đúng công thức.

Đổi on_schema_change không giải quyết việc thay công thức mà cột/kiểu không đổi. Ngay cả thêm cột bằng schema evolution cũng không tự backfill nội dung lịch sử. [Hướng dẫn incremental models](https://docs.getdbt.com/docs/build/incremental-models).

### 10.2. Bộ kiểm thử cần bao gồm quá trình chuyển trạng thái

| Tình huống | Câu hỏi |
|---|---|
| Chưa có đích | Nhánh khởi tạo có dựng đủ trạng thái không? |
| Đích có dữ liệu M0 | Kế hoạch M1 có sửa đủ những dòng cũ không? |
| Khóa mới | Có thêm đúng một dòng/khóa không? |
| Khóa cũ thay tiền/trạng thái | Có cập nhật hoặc xóa đúng theo hợp đồng không? |
| Dữ liệu đến muộn | Filter có bỏ sót phạm vi cũ không? |
| Replay cùng batch | Có trùng hoặc cộng hai lần không? |
| Tombstone/delete | Có làm sạch trạng thái và tránh hồi sinh cũ không? |
| Lỗi sau ghi | Có biết phần nào đã commit và cách chạy lại không? |
| Full refresh | Nguồn có đủ lịch sử/bootstrap không? |
| Hai writer | Có cơ chế ngăn cập nhật chồng nhau không? |

Không phải dự án nào cũng có mọi loại event. Chọn các hàng theo khả năng nguồn và strategy thực tế; nếu delete không tồn tại, ghi rõ giả định thay vì ngầm bỏ.

### 10.3. Unit test nhánh SQL không thay integration test phần ghi

Unit test có thể kiểm tra nhánh is_incremental true/false, mock this và xác nhận tập dòng model trả ra. Expected trong ca incremental mô tả delta chuẩn bị ghi, không mặc nhiên là toàn bảng sau merge/insert.

Muốn biết adapter áp dụng đúng vào bảng hiện hữu, cần chạy một chuỗi integration trong schema riêng:

1. Khởi tạo một trạng thái nhỏ đã biết.
2. Áp dụng một batch có insert/update/trường hợp biên phù hợp.
3. Query bảng sau ghi và đối chiếu từng khóa.
4. Chạy lại batch để kiểm tra replay.
5. So với một rebuild đầy đủ trên cùng cutoff.
6. Thử sự cố được kiểm soát nếu thiết kế dựa vào rollback/commit cụ thể.

Không chạy thử lỗi phá hủy trên production. Tạo vùng thử có dữ liệu tổng hợp hoặc dữ liệu được phép sử dụng.

### 10.4. Backfill có tiêu chí chấp nhận riêng

Với M1 áp dụng cho toàn bộ lịch sử trong phạm vi nghiệp vụ:

- Xác định tất cả đơn paid có discount hoặc các partition/khóa liên quan.
- Tính lại từ nguồn đầy đủ theo mã M1.
- Dùng strategy phù hợp để thay đúng grain.
- Làm mới E/F/G đã lưu kết quả.
- Đối chiếu số dòng, số tiền và metadata phiên bản nếu có.
- Xác nhận consumer không còn đọc hỗn hợp output cũ/mới.

Nếu dùng overwrite partition, đầu ra cần là ảnh cuối đầy đủ của partition thay, không chỉ vài dòng delta.

Một backfill chỉ sửa C nhưng giữ mart persisted F/G cũ chưa hoàn thành mục tiêu đổi chỉ tiêu cho sản phẩm.

## 11. Môi trường, dữ liệu thử và chi phí

### 11.1. Đường kiểm tra nên dùng bộ phiên bản gần triển khai

Ghi nhận dbt engine, adapter, warehouse/runtime và table format/catalog nếu có. Một phép so trên DuckDB/local không tự chứng minh MERGE, kiểu dữ liệu hoặc quyền của lakehouse production hoạt động giống nhau.

Có thể dùng một vòng phản hồi nhanh cho logic, rồi một vòng integration trên nền tảng triển khai. Không cần chạy mọi kiểm tra trên dữ liệu lớn nếu fixture đã đủ để bắt lỗi logic, nhưng cần thử phần phụ thuộc engine ở đúng môi trường.

### 11.2. Mẫu dữ liệu cần giữ các quan hệ, không chỉ lấy LIMIT

Nếu chỉ lấy 100 đơn đầu và 100 khách đầu độc lập, có thể tạo orphan giả. Một mẫu thời gian gần đây cũng có thể bỏ hết mã hiếm, hoàn tiền, khách mới hoặc dữ liệu đến muộn.

Một tập kiểm tra đại diện nên có:

- Các nhánh nghiệp vụ và trường hợp biên đã xác định.
- Khóa quan hệ đủ cho các join cần kiểm tra.
- Null/sai dữ liệu ở những ca kiểm tra cổng từ chối riêng.
- Nhóm dữ liệu lớn/nhỏ hoặc phân bố dễ gây sai kế hoạch khi cần đánh giá hiệu năng.
- Những trường hợp từng gây lỗi thật, đã được ẩn danh/tổng hợp phù hợp.

Tách fixture hợp lệ kiểm tra công thức khỏi fixture vi phạm kiểm tra cổng đầu vào. Không để một test “happy path” ngầm dùng dữ liệu sai hợp đồng rồi kết luận model phải xử lý theo ý đoán.

### 11.3. Không đưa dữ liệu nhạy cảm vào repository để tiện CI

Dùng dữ liệu tổng hợp như K17 khi đủ đại diện. Với mẫu thật, phải theo quyền, chính sách bảo vệ và retention của tổ chức.

Log fail có thể chứa dòng dữ liệu vi phạm. Chỉ xuất cột tối thiểu cần điều tra, quản lý quyền artifact và không đưa credential vào YAML hoặc fixture.

CI cần quyền ghi vùng riêng và đọc đúng đầu vào được phép; không dùng tài khoản quản trị để làm các test integration dễ chạy hơn.

### 11.4. Chi phí là một phần của điều kiện kiểm thử

Một candidate đúng số liệu nhưng làm quét toàn bộ lịch sử mỗi giờ có thể không đáp ứng yêu cầu vận hành.

Đo có mục đích:

- Thời gian đọc/biến đổi/ghi.
- Lượng dữ liệu quét hoặc tài nguyên engine tương ứng.
- Phạm vi partition/file bị thay.
- Thời gian đường phụ thuộc quan trọng.
- Khả năng hoàn tất trong cửa sổ của sản phẩm.

Chỉ mở rộng thử tải khi thay đổi có thể ảnh hưởng những yếu tố đó. Không lặp lại toàn bộ benchmark sau mỗi chỉnh sửa mô tả nếu không có rủi ro thực thi mới.

## 12. Trình tự kiểm thử và điều kiện chấp nhận

### 12.1. Một chuỗi có mục đích rõ

```mermaid
flowchart TD
    A["Mô tả thay đổi và rủi ro"] --> B["Chốt hợp đồng và oracle"]
    B --> C["Parse/compile và unit tests phù hợp"]
    C --> D["Kiểm tra nguồn/metadata đầu vào"]
    D --> E["Build candidate trong vùng riêng"]
    E --> F["Data tests và so cùng snapshot"]
    F --> G["Integration/backfill/hiệu năng theo rủi ro"]
    G --> H["Đối chiếu sản phẩm và chấp nhận"]
    H --> I["Triển khai, công bố, theo dõi"]
```

Đây là trình tự khái niệm. Chẳng hạn có kiểm tra nguồn phải chạy trước unit metadata hoặc một build chuẩn bị schema; điều phối thực tế phải tuân thủ điều kiện của từng bước.

Không coi test sau build là cổng trước ghi. Nếu dữ liệu sai không được phép làm thay đổi đầu ra đang phục vụ, cần chạy trong vùng candidate hoặc có giao thức publication tương ứng.

### 12.2. Lệnh tham khảo cho môi trường thực hành

Khi phiên bản/adapter và fixture đã sẵn sàng:

```bash
dbt parse --target ci
dbt ls --target ci --resource-type model --select "@fct_recognized_sales" --output name
dbt test --target ci --select "fct_recognized_sales,test_type:unit"
dbt build --target ci --select "@fct_recognized_sales"
```

Parents/schema cho unit test phải tồn tại theo yêu cầu phiên bản; có thể chuẩn bị bằng empty build trong vùng CI được cấp nếu được hỗ trợ. Source bị thiếu không tự được tạo chỉ bằng empty build.

Lệnh parse không xác nhận dữ liệu/permissions warehouse; compile không thay việc build; ls không chứng minh relation đã được cập nhật. Các lệnh chỉ là một phần của bằng chứng.

Bài viết không khẳng định đã chạy các lệnh trên một warehouse thật.

### 12.3. Tiêu chí chấp nhận của fixture

Candidate S1+M1 được chấp nhận khi:

1. Hai staging S0/S1 tương đương 5 khóa/cột chuẩn trên K17.
2. Các kiểm tra khóa, trạng thái và gross/discount đều đạt.
3. C/E có đúng O1/O3/O5, một dòng/đơn.
4. M1 theo khóa là 110000/180000/100000.
5. Tổng 390000; chênh lệch M1−M0 đúng -30000 theo ba khóa.
6. F đúng 110000 và 280000 theo ngày.
7. G đúng north 210000, south 180000.
8. Không có join orphan/nhân dòng trong phạm vi.
9. Các thao tác ghi/backfill và chi phí cần thiết được kiểm chứng theo kiểu triển khai.
10. Consumer dùng đúng đơn vị, trường chỉ tiêu mới và output đã chấp nhận.

Nếu một mục chưa được chạy do môi trường hoặc giới hạn công cụ, ghi nhận rõ phần chưa xác minh. Không đổi nó thành pass.

### 12.4. Fail, error, skip và warn cần được phân biệt

| Trạng thái | Ý nghĩa để xử lý |
|---|---|
| Pass | Kiểm tra đã chạy và thỏa điều kiện trong phạm vi đó |
| Fail | Điều kiện kiểm tra không đạt |
| Error | Không thực hiện được kiểm tra hoặc thao tác vì lỗi |
| Skip/chưa chọn | Chưa có bằng chứng từ kiểm tra đó |
| Warn | Có tín hiệu được cấu hình là cảnh báo; vẫn cần xử lý theo chính sách |

Không giảm severity hoặc loại một test chỉ để đạt màu xanh nếu hợp đồng chưa đổi. Nếu phát hiện một test sai/không còn phù hợp, sửa nó cùng lý do và giữ bằng chứng rằng rủi ro vẫn được kiểm tra bằng cách đúng hơn.

### 12.5. Bản ghi kết quả ngắn nhưng đủ đánh giá

```text
Thay đổi:
  S0→S1: đổi giao diện nguồn, giữ hợp đồng chuẩn.
  M0→M1: trừ discount cho đơn paid.

Dữ liệu/điều kiện:
  Snapshot K17; cùng dimension khách hàng.
  Revision baseline/candidate và bộ phiên bản thực tế.

Đã kiểm tra:
  Phạm vi model/test và các ca đã thực thi.
  So staging, tập khóa, chênh lệch theo khóa, ngày và vùng.
  Integration/backfill/consumer nếu thuộc phạm vi.

Kết quả:
  Expected 3 đơn, 390000 đồng; delta -30000.
  Các bất biến và ngoại lệ đã được giải thích.

Chưa kiểm chứng:
  Các giới hạn còn lại, nếu có.

Quyết định:
  Chấp nhận hoặc chặn, kèm căn cứ và bước tiếp theo.
```

Một người đánh giá không cần đọc toàn bộ log để biết việc gì được kiểm tra và kết luận dựa trên bằng chứng nào. Log/artifact chi tiết vẫn được lưu theo quy trình và quyền phù hợp.

## 13. Sau triển khai: theo dõi và phục hồi

### 13.1. Kiểm tra ở nơi người dùng nhận dữ liệu

Sau khi triển khai:

- Xác nhận source identifier/schema và mã đang chạy đúng revision.
- Xác nhận các output đã được cập nhật/backfill theo phạm vi.
- Kiểm tra counts, unknown/null, phân bố trạng thái và tổng theo nhóm quan trọng.
- Xác nhận dashboard/consumer đã refresh đúng bộ đầu ra, trường/đơn vị/công thức.
- Theo dõi thời gian và tài nguyên trong những lần chạy đại diện.

Không đánh dấu hoàn tất chỉ vì model C pass trong CI. Sản phẩm có thể vẫn dùng một field gross cũ hoặc extract chưa cập nhật.

### 13.2. Rollback mã không tự đảo mọi thay đổi dữ liệu

Nếu S1 đã là nguồn duy nhất, quay lại mã S0 có thể không chạy được vì cột cũ không còn. Nếu backfill M1 đã thay dữ liệu lịch sử, checkout M0 không tự khôi phục toàn bộ bảng/mart/consumer.

Kế hoạch phục hồi cần biết:

- Nguồn cũ còn truy cập được không?
- Có snapshot/backup/bảng versioned nào được chấp nhận?
- Có thể tính lại bằng mã trước không?
- Những model/consumer nào cần làm mới lại?
- Có dữ liệu mới sau cutoff cần giữ không?
- Ai quyết định chuyển người đọc về bộ nào?

Giữ output cũ phục vụ trong lúc candidate chưa đạt là một phương án khi nền tảng/quy trình hỗ trợ. Không giả định một lệnh build lỗi tự rollback mọi model và test của cả job.

### 13.3. Một lỗi đã tìm thấy nên trở thành kiểm tra có ý nghĩa

Nếu phát hiện CAPTURED bị map thành pending, thêm/giữ một ca kiểm tra đúng ánh xạ nguồn. Nếu lỗi nằm ở join BI, thêm kiểm tra tầng consumer tương ứng thay vì chỉ tăng số unit test của fact.

Mỗi bài học nên bổ sung bằng chứng vào đúng ranh giới nơi lỗi có thể tái xuất hiện. Không sao chép một bộ fixture lớn vào mọi model nếu nó không kiểm tra thêm rủi ro nào.

## 14. Bài tập

Các bài dùng fixture K17, trừ ca B1 được ghi riêng. Không cộng các ca độc lập.

### Bài 1 — Tách chủ đích thay đổi

1. S0→S1 cần giữ những điều gì?
2. M0→M1 được phép đổi những giá trị nào?
3. Vì sao yêu cầu M1 phải bằng tổng M0 là sai tiêu chí?
4. Vì sao chỉ so S1+M1 với S0+M0 bằng một tổng cuối chưa đủ?
5. Nêu ma trận bốn tổ hợp và kết quả mong đợi.

### Bài 2 — Tính oracle và nhóm báo cáo

1. Liệt kê ba order_id vào fact.
2. Tính recognized_amount M1 theo khóa.
3. Tính tổng M0, M1 và chênh lệch.
4. Tính F theo ngày và G theo vùng.
5. Discount của O4 có được trừ vào delta chỉ tiêu paid không?
6. Vì sao cần so theo nhóm và khóa ngoài tổng?

### Bài 3 — Chọn đúng loại kiểm tra

Chọn kiểm tra phù hợp:

1. CAPTURED phải thành paid.
2. Discount production không null/âm/vượt gross.
3. Dimension không nhân dòng E.
4. Adapter thật áp dụng incremental replay đúng.
5. Nguồn đủ snapshot K17.
6. Dashboard dùng net thay vì field gross cũ.
7. Candidate runtime tăng từ 5 phút lên 50 phút.

Phân biệt unit, data, integration, đối chiếu snapshot, consumer và hiệu năng.

### Bài 4 — Chọn phạm vi

Theo DAG:

1. Model của C+ là gì?
2. Model của +C+ là gì?
3. Model của @C là gì?
4. Vì sao B/D không có trong C+ nhưng vẫn cần để E chạy?
5. Nếu nguồn orders thay dữ liệu nhưng code giữ nguyên, chỉ chạy state:modified có đủ không?
6. Hai exposure nào chịu tác động khi C đổi?

### Bài 5 — Phát hiện phép so sai

Một kỹ sư so baseline hôm qua với candidate hôm nay. Baseline có 5 đơn, candidate có thêm đơn mới. Họ chỉ inner join order_id rồi so tổng.

1. Phép so trộn những nguyên nhân nào?
2. Inner join có thể che loại sai lệch gì?
3. Cần chuẩn bị baseline/candidate thế nào?
4. Vì sao cần kiểm tra unique key trước full join?
5. Với fixture tiền nguyên, có nên tự cho phép sai 1% không?

### Bài 6 — State và defer

Đánh giá:

1. Manifest baseline tự giữ một bản sao dữ liệu nguồn.
2. state:modified tự phát hiện mọi mã nguồn nghiệp vụ mới trong bảng raw.
3. --defer luôn đọc state relation dù local relation đã tồn tại.
4. Defer có thể khiến test nhiều cha đọc dữ liệu qua nhiều môi trường.
5. Đặt baseline manifest trong cùng target đang bị ghi là một cách lưu an toàn.
6. Dùng ls và xem Relation được giải tên giúp đánh giá phạm vi thật.

### Bài 7 — Incremental khi đổi công thức

C là incremental và chỉ đọc đơn có updated_at mới. O1/O3 đã có ở đích M0 và không cập nhật nguồn sau khi chuyển mã.

1. Chỉ chạy job tiếp theo có bảo đảm hai đơn dùng M1 không?
2. on_schema_change có tự sửa công thức của dòng cũ không?
3. Cần kế hoạch dữ liệu nào?
4. Cần kiểm tra gì cho replay và rebuild cùng cutoff?
5. Nếu chỉ backfill C mà F/G là table cũ, mục tiêu sản phẩm đã hoàn tất chưa?

### Bài 8 — Viết điều kiện chấp nhận

Thiết kế một bản kiểm thử ngắn cho S1+M1, gồm:

- Snapshot/baseline.
- Bất biến và chênh lệch được phép.
- Phạm vi model/tests/consumer.
- Oracle theo khóa và nhóm.
- Lỗi dữ liệu phải chặn.
- Integration/backfill/chi phí khi cần.
- Những phần chưa kiểm chứng.
- Điều kiện công bố và phương án phục hồi.

Không cần chạy trên hệ thống thật để trả lời.

## 15. Hướng dẫn tự đối chiếu

### Đáp án bài 1

S0→S1 giữ grain một dòng/đơn, tập khóa, khách/ngày, đơn vị/giá trị gross-discount và trạng thái chuẩn sau ánh xạ.

M0→M1 chỉ đổi recognized của đơn paid từ gross sang gross−discount; không thay tập trạng thái/khóa.

M1 có chủ đích giảm 30000 đồng nên bắt nó bằng M0 sẽ chặn đúng thay đổi cần làm. So tổng của hai thay đổi gộp có thể che lỗi bù nhau hoặc mất khóa.

| Tổ hợp | Kỳ vọng |
|---|---|
| S0+M0 | 3 đơn, 420000 |
| S1+M0 | 3 đơn, 420000 |
| S0+M1 | 3 đơn, 390000 |
| S1+M1 | 3 đơn, 390000 |

Cần cùng snapshot K17 và cấu hình/đầu vào tương đương.

### Đáp án bài 2

Fact chứa O1/O3/O5. M1 tương ứng 110000/180000/100000 đồng.

Tổng M0 420000, M1 390000; delta -30000.

F:

| Ngày | Số đơn | M1 |
|---|---:|---:|
| 2026-09-01 | 1 | 110000 |
| 2026-09-02 | 2 | 280000 |

G:

| Vùng | Số đơn | M1 |
|---|---:|---:|
| north | 2 | 210000 |
| south | 1 | 180000 |

O4 refunded bị loại khỏi fact nên discount 5000 của nó không thuộc delta paid. Theo khóa/nhóm giúp phát hiện phân bổ sai hoặc sai lệch bù nhau mà tổng không thấy.

### Đáp án bài 3

| Mục tiêu | Kiểm tra phù hợp |
|---|---|
| Ánh xạ CAPTURED | Unit test của staging, thêm integration với source thật |
| Discount hợp lệ | Data test/cổng đầu vào |
| Join không nhân dòng | Data tests khóa, đối chiếu grain/tổng C–E |
| Ghi incremental/replay | Integration test trên adapter/strategy thật |
| Snapshot hoàn tất | Bằng chứng ingestion/completeness và đối chiếu phạm vi |
| BI dùng net | Kiểm tra dataset/field/refresh và trường hợp hiển thị |
| Runtime tăng mạnh | Kiểm tra hiệu năng/plan/tài nguyên theo môi trường |

Một kiểm tra có thể bao phủ nhiều rủi ro; không loại nào tự chứng minh tất cả.

### Đáp án bài 4

`C+ = {C,E,F,G}`; `+C+ = {A,C,E,F,G}`; `@C = {A,B,C,D,E,F,G}`.

B/D là nhánh khách hàng, không phải tổ tiên/hậu duệ C nhưng E cần D. @ mở thêm các tổ tiên cần cho downstream trong fixture.

Nguồn thay nội dung ngoài mã không được bảo đảm tự xuất hiện qua state:modified. Cần chọn nhánh nguồn và kiểm tra hợp đồng thực tế.

C tác động cả daily_sales_dashboard và region_sales_dashboard theo exposures đã khai báo. Consumer chưa được khai báo cần được kiểm kê riêng.

### Đáp án bài 5

Phép so trộn thay đổi mã với dữ liệu mới theo thời gian. Inner join có thể bỏ những khóa chỉ có ở baseline hoặc candidate, che mất/thêm dòng.

Chuẩn bị cùng snapshot/cutoff hoặc một phép so có phạm vi cố định và giới hạn rõ. Giữ revision, cấu hình, schema output và đầu vào có thể tái hiện.

Unique key cần trước full join để so một-một, tránh nhân kết quả và nhầm ý nghĩa chênh lệch.

Không có dung sai 1% tùy ý cho tiền nguyên trong fixture. Mọi chênh lệch phải bằng oracle hoặc có căn cứ đã xác nhận.

### Đáp án bài 6

1. Sai. Manifest là metadata; không tự sao chép hay khóa dữ liệu nguồn.
2. Sai. Thay nội dung raw không tự là thay mã/tài nguyên dự án.
3. Sai. Hành vi còn phụ thuộc node có được chọn, relation local và các cờ liên quan.
4. Đúng; cần kiểm tra phạm vi/cutoff để diễn giải kết quả.
5. Sai; lệnh hiện tại có thể ghi đè artifact cần làm baseline.
6. Đúng trong phạm vi xác minh selection và tên relation; vẫn cần bằng chứng dữ liệu/runtime.

Không dùng những khả năng này như lời cam kết CI đã kiểm tra đầy đủ mọi thay đổi.

### Đáp án bài 7

Không bảo đảm O1/O3 được tính lại nếu filter chỉ lấy updated_at mới. Schema giữ nguyên nên on_schema_change cũng không tự sửa các giá trị cũ.

Cần backfill/rebuild đủ khóa/partition bị ảnh hưởng, từ nguồn đầy đủ, bằng strategy ghi đúng grain. Kiểm tra trạng thái sau ghi, chạy lại batch không trùng/sai, và đối chiếu với rebuild cùng mã/cutoff.

F/G đã lưu số cũ cũng cần làm mới; chỉ sửa C chưa hoàn tất mục tiêu sản phẩm. E và consumer cũng cần được xét theo materialization và cách refresh.

### Đáp án bài 8

Một bản điều kiện chấp nhận phù hợp:

```text
Dữ liệu:
  K17 cố định cho baseline/candidate; cùng khách hàng.

Thay đổi:
  S0→S1 giữ tương đương staging.
  M0→M1 trừ discount chỉ cho paid.

Phạm vi:
  A–G và các tests được chọn có chủ đích.
  Hai dashboard dùng F/G.

Oracle:
  Fact O1/O3/O5; M1 110000/180000/100000.
  Tổng 390000; delta -30000.
  Ngày 110000/280000; vùng north210000/south180000.

Cổng dữ liệu:
  Không trùng/null khóa; status đúng miền.
  Discount không null, không âm, không vượt gross.
  Join không orphan/nhân dòng.

Kiểm tra thêm:
  Adapter/quyền/ghi thật, replay/backfill và chi phí theo cách triển khai.
  Consumer đọc đúng field/output sau refresh.

Bằng chứng:
  Revision, bộ phiên bản, selector/test đã chạy, log và kết quả so.
  Phần chưa kiểm chứng được ghi rõ.

Chấp nhận/công bố:
  Không còn chênh lệch ngoài chủ đích.
  Output và consumer đáp ứng hợp đồng.
  Có cách phục hồi nguồn/mã/dữ liệu đã xác định.
```

Không cần cùng một mẫu dài cho mọi thay đổi. Cần đủ để người đánh giá hiểu rủi ro nào đã được kiểm tra và vì sao kết quả đáp ứng mục tiêu.

## 16. Câu hỏi tự kiểm tra trước khi kết luận thay đổi đã an toàn

- Có tách điều giữ nguyên với điều thay đổi có chủ đích không?
- Các rủi ro bắt nguồn từ nguồn, logic, trạng thái, môi trường và consumer đã được xét chưa?
- Baseline/candidate có cùng dữ liệu hoặc giới hạn so sánh được ghi rõ không?
- Có kiểm tra khóa/grain và từng nhóm thay vì chỉ tổng?
- Unit tests, data tests và integration tests đang kiểm tra đúng ranh giới nào?
- State/selection có bỏ sót thay đổi ngoài mã hoặc consumer chưa khai báo không?
- Defer có làm trộn relation hoặc cutoff ngoài dự định không?
- Dòng lịch sử và downstream persisted có cần backfill không?
- Test đã chạy hay chỉ được chọn, bị skip hoặc lỗi môi trường?
- Người dùng sẽ nhận đúng output đã chấp nhận bằng cơ chế nào?
- Nếu phải phục hồi, có đủ nguồn và bằng chứng để thực hiện không?

Một chiến lược kiểm thử tốt làm rõ mối liên hệ giữa thay đổi, rủi ro và bằng chứng. Nhờ vậy, nhóm có thể thu hẹp công việc ở những nơi phù hợp mà vẫn giữ đủ khả năng phát hiện lỗi logic, dữ liệu và vận hành trước khi chúng trở thành kết quả sai cho người sử dụng.
