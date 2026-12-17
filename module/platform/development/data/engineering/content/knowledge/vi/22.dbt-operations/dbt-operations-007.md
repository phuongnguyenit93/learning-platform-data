# Triển khai thay đổi model theo phụ thuộc của sản phẩm dữ liệu

Một model dbt có thể phục vụ đồng thời dashboard, tệp xuất tài chính, ứng dụng nội bộ và các model của nhóm khác. Vì vậy, triển khai một thay đổi không kết thúc ở việc SQL chạy thành công. Người vận hành cần đưa từng sản phẩm sang trạng thái mới theo đúng phụ thuộc, dữ liệu và cam kết đã thống nhất.

Bài học đặt việc triển khai trong phạm vi kỹ thuật dữ liệu: biến đổi dữ liệu trong kho hoặc lakehouse, kiểm soát chất lượng, giữ dấu vết nguồn gốc và điều phối các bước phát hành. Các ví dụ dùng dbt và PostgreSQL để làm rõ cơ chế; quy trình sản phẩm vẫn cần được điều chỉnh theo nền tảng và hệ thống tiêu thụ thực tế.

Sau bài học, người học có thể:

- Lập bản đồ ảnh hưởng từ model thay đổi đến sản phẩm dữ liệu và người chịu trách nhiệm.
- Phân biệt thứ tự build trong DAG với thứ tự phát hành sản phẩm.
- Dùng model versions, contract và exposure để hỗ trợ một quá trình chuyển đổi có kiểm soát.
- Triển khai theo các bước mở rộng, chuyển người dùng rồi thu hẹp; chuẩn bị hoàn tác và ngừng phiên bản cũ.
- Thu bằng chứng cho dữ liệu, consumer và từng giai đoạn phát hành.

## 1. Đơn vị phát hành là trạng thái sử dụng được của sản phẩm

Trong bài này, một **sản phẩm dữ liệu** là đầu ra được một nhóm người dùng hoặc hệ thống sử dụng với ý nghĩa, chất lượng và lịch cập nhật xác định. Ví dụ: dashboard doanh thu ngày, bộ dữ liệu đối soát tài chính hoặc bảng đặc trưng phục vụ dự đoán.

Model là một thành phần của sản phẩm. Sản phẩm có thể còn phụ thuộc:

| Thành phần | Ví dụ | Điều cần xác nhận khi triển khai |
|---|---|---|
| Dữ liệu | Bảng fact và dimension | Đủ cửa sổ dữ liệu, đúng grain và khóa |
| Ngữ nghĩa | Doanh thu gốc hay doanh thu sau hoàn tiền | Công thức và nhãn hiển thị thống nhất |
| Giao diện | Tên cột, kiểu dữ liệu, relation | Consumer truy vấn được cấu trúc dự kiến |
| Vận hành | Lịch nạp, job BI, hạn hoàn thành | Thứ tự, độ mới và cơ chế thử lại |
| Quyền truy cập | Vai trò đọc dashboard hoặc bảng xuất | Đúng tài khoản đọc được đầu ra |
| Tài liệu | Owner, định nghĩa chỉ số, hướng dẫn chuyển đổi | Người dùng biết phiên bản nào đang được phục vụ |

Một lượt `dbt build` thành công là bằng chứng về các tài nguyên được chọn trong lượt đó. Nó chưa chứng minh dashboard đã đổi nhãn, tệp đã được chuyển cho consumer hoặc job bên ngoài đã đọc phiên bản mới.

Ví dụ: đổi từ tổng tiền trước hoàn sang tiền thuần mà vẫn giữ nhãn “doanh thu” có thể làm người dùng so sánh hai kỳ bằng hai định nghĩa khác nhau. Cột vẫn là số và SQL vẫn chạy, nhưng sản phẩm chưa được chuyển đổi đầy đủ.

## 2. Phụ thuộc cần nhiều hơn một đồ thị SQL

Có bốn loại quan hệ nên ghi rõ:

1. **Phụ thuộc xây dựng**: model B dùng `ref('A')`, cần đầu ra A.
2. **Phụ thuộc chất lượng**: B chỉ được công bố khi kiểm tra của A và kiểm tra đối soát đạt.
3. **Phụ thuộc tiêu thụ**: dashboard, API hoặc tệp xuất đang đọc relation cụ thể.
4. **Phụ thuộc thời gian**: nguồn phải đến trước giờ đóng kỳ; consumer chỉ chạy sau khi dữ liệu được xác nhận.

DAG dbt thể hiện tốt các phụ thuộc được khai báo trong dự án. Một truy vấn hard-code tên bảng bên ngoài dbt, tệp được tải thủ công hoặc cache của công cụ BI có thể không xuất hiện đầy đủ trong DAG. Những phần này cần được bổ sung từ danh mục sản phẩm, người sở hữu và bằng chứng sử dụng phù hợp.

| Nguồn thông tin | Giá trị sử dụng | Giới hạn |
|---|---|---|
| Manifest và ref | Quan hệ giữa node trong dự án | Không tự biết mọi truy vấn ngoài dự án |
| Exposure khai báo | Nối model với một đầu ra tiêu thụ | Có thể thiếu hoặc đã lỗi thời |
| Log truy vấn và lịch job | Dấu hiệu sử dụng và thời điểm chạy | Cửa sổ quan sát không bảo đảm bao hết consumer |
| Owner sản phẩm | Quy tắc nghiệp vụ và mức sẵn sàng chuyển đổi | Cần xác nhận cụ thể, có thời điểm |
| Đối soát dữ liệu | Khác biệt kết quả giữa hai phiên bản | Không thay thế việc kiểm tra cấu hình consumer |

Không có dấu hiệu sử dụng trong một khoảng log ngắn không đủ để kết luận một bảng không còn consumer. Một báo cáo quý có thể không chạy trong khoảng đó.

## 3. Tình huống: ba sản phẩm không chuyển cùng lúc

Dùng một tình huống học tập tự tạo với dữ liệu đơn hàng:

- **Dashboard bán hàng** cần chuyển từ doanh thu gốc sang doanh thu sau hoàn tiền.
- **Tệp tài chính** tiếp tục dùng định nghĩa gốc trong giai đoạn đóng kỳ theo thỏa thuận của tình huống.
- **Báo cáo hỗ trợ** chỉ đếm đơn theo trạng thái và không cần đổi định nghĩa.

Đây là giả định của bài thực hành, không phải hướng dẫn về chuẩn mực kế toán.

Đồ thị ban đầu:

```mermaid
flowchart LR
    S[stg_orders] --> V1[fct_revenue v1]
    V1 --> A[mart_sales_daily]
    V1 --> F[mart_finance_export]
    S --> U[mart_support_status]
    A --> EA[Dashboard bán hàng]
    F --> EF[Tệp tài chính]
    U --> EU[Báo cáo hỗ trợ]
```

Đích sau lần chuyển dashboard:

```mermaid
flowchart LR
    S[stg_orders] --> V1[fct_revenue v1]
    S --> V2[fct_revenue v2]
    V2 --> P[mart_sales_daily_candidate]
    V2 --> A[mart_sales_daily]
    V1 --> F[mart_finance_export]
    S --> U[mart_support_status]
    A --> EA[Dashboard bán hàng: net]
    F --> EF[Tệp tài chính: gross]
    U --> EU[Báo cáo hỗ trợ]
```

`v1` và `v2` cùng tồn tại trong cửa sổ chuyển đổi. Mục tiêu là chuyển đúng sản phẩm đã sẵn sàng, đồng thời giữ các consumer khác ở phiên bản có cam kết rõ.

Ma trận phát hành:

| Sản phẩm | Trước | Sau lần triển khai | Bằng chứng cần có |
|---|---|---|---|
| Bán hàng | v1, gross | v2, net | Tổng tiền mới, nhãn mới, consumer đọc được |
| Tài chính | v1, gross | Vẫn v1, gross | Ref được ghim v1, tổng không đổi |
| Hỗ trợ | Đếm trạng thái từ staging | Giữ hành vi | Số đếm và dữ liệu đầu vào không đổi |
| Bản xem trước bán hàng | Chưa có | v2, net, chưa phục vụ chính thức | Chất lượng và chênh lệch đã giải thích |

## 4. Phân loại thay đổi trước khi chọn cách triển khai

| Thay đổi | Khả năng ảnh hưởng | Hướng triển khai |
|---|---|---|
| Thêm cột mới | Có thể tương thích, nhưng consumer dùng SELECT * vẫn có thể bị ảnh hưởng | Kiểm tra consumer và contract trước |
| Đổi tên hoặc bỏ cột | Consumer cũ có thể lỗi ngay | Giữ giao diện cũ và cung cấp phiên bản mới |
| Đổi kiểu dữ liệu | Có thể lỗi truy vấn, cast hoặc xuất tệp | Kiểm tra contract và consumer thực tế |
| Đổi công thức, giữ tên/kiểu | Dễ vượt kiểm tra cấu trúc nhưng đổi kết quả | Kiểm tra ngữ nghĩa, đối soát và chuyển nhãn |
| Đổi grain hoặc khóa | Có thể nhân bản khi join, sai tổng | Kiểm tra khóa, phép join và lịch sử |
| Đổi lịch hoặc cửa sổ nạp | Có thể vi phạm độ mới dù dữ liệu đúng khi hoàn tất | Điều phối lại các job phụ thuộc |
| Đổi quyền hoặc vị trí relation | Consumer có thể không truy cập được | Kiểm tra bằng vai trò tiêu thụ |

Không phải thay đổi nào cũng cần model version mới. Quyết định phụ thuộc mức ổn định của giao diện và khả năng phối hợp consumer. Khi có consumer cần tiếp tục sử dụng giao diện cũ trong khi giao diện mới thay đổi đáng kể, phiên bản song song tạo một đường chuyển đổi rõ ràng. [Mục đích model versions](https://docs.getdbt.com/docs/mesh/govern/model-versions).

Trong lab, v2 đổi tên cột giá trị tiền và định nghĩa doanh thu. Tách phiên bản giúp consumer tài chính tiếp tục đọc `revenue_amount` của v1 thay vì bị buộc chuyển cùng dashboard.

## 5. Vai trò của contract, version và exposure

**Contract** kiểm soát cấu trúc đầu ra đã khai báo như tên cột, kiểu dữ liệu và một số constraint theo khả năng materialization/nền tảng. Nó không chứng minh công thức “doanh thu thuần” phù hợp nghiệp vụ; cần test và đối soát giá trị. [Cấu hình contract](https://docs.getdbt.com/reference/resource-configs/contract).

**Model versions** cho phép tham chiếu rõ `ref('fct_revenue', v=1)` hoặc `v=2`. Các phiên bản dùng chung tên logic nhưng có relation riêng. Lab theo quy ước mặc định `fct_revenue_v1`, `fct_revenue_v2`. [Thuộc tính versions](https://docs.getdbt.com/reference/resource-properties/versions).

**Exposure** mô tả đầu ra tiêu thụ và các node mà đầu ra phụ thuộc. Khai báo exposure không tự tạo dashboard, chạy tệp xuất hoặc thay cấu hình BI. Nó là một điểm nối cho tài liệu, lineage và lựa chọn tài nguyên. [Khai báo exposure](https://docs.getdbt.com/docs/build/exposures).

Khi tham chiếu không ghim phiên bản, `latest_version` quyết định phiên bản được giải quyết; nếu không khai báo, mặc định chọn phiên bản lớn nhất theo quy tắc dbt. Vì vậy lab giữ `latest_version: 1` khi mới bổ sung v2. Việc đưa v2 vào dự án chưa phải quyết định chuyển mọi ref không ghim. [Ý nghĩa latest_version](https://docs.getdbt.com/reference/resource-properties/latest_version).

Ba bước triển khai:

```mermaid
flowchart LR
    E[Mở rộng: thêm v2 và bản xem trước] --> G[Kiểm tra chất lượng và consumer]
    G --> M[Chuyển từng sản phẩm đã sẵn sàng]
    M --> O[Quan sát và giữ đường hoàn tác]
    O --> C[Thu hẹp: ngừng v1 khi không còn phụ thuộc]
```

Không gộp việc tạo v2, chuyển tất cả consumer và xóa v1 vào một hành động nếu consumer có lịch chuyển khác nhau.

## 6. Chuẩn bị lab tự chứa

Các lệnh dưới đây là hướng dẫn thực hành và kết quả kỳ vọng, chưa được khẳng định đã chạy trong một môi trường cụ thể.

Môi trường tham chiếu: dbt Core `1.10.13`, `dbt-postgres 1.9.1`, PostgreSQL `16`. Người học cần một môi trường dbt đã cài đặt với các phụ thuộc tương thích được khóa, cùng database thử nghiệm.

Điều kiện:

- Một schema mới, trống, dành riêng cho lab: `dbt_product_release`.
- Tài khoản lab được tạo bảng và đọc dữ liệu trong schema đó.
- Không có job khác cùng ghi các relation của lab.
- Các lệnh PowerShell chạy từ thư mục gốc dự án.
- Truy vấn đối soát chạy bằng SQL client kết nối đúng database lab.
- Không dùng schema sản xuất. Không tự coi lệnh build là giao dịch nguyên tử cho cả sản phẩm.

Cấu trúc ban đầu, chưa tạo file v2 hoặc candidate:

```text
product_release_lab/
├── dbt_project.yml
├── profiles.yml
└── models/
    ├── stg_orders.sql
    ├── fct_revenue_v1.sql
    ├── mart_sales_daily.sql
    ├── mart_finance_export.sql
    ├── mart_support_status.sql
    ├── schema.yml
    └── exposures.yml
```

Nội dung `dbt_project.yml`:

```yaml
name: product_release_lab
version: '1.0.0'
config-version: 2
profile: product_release_lab
model-paths: ["models"]
test-paths: ["tests"]
models:
  product_release_lab:
    +materialized: table
```

Nội dung `profiles.yml` đặt tại gốc lab:

```yaml
product_release_lab:
  target: lab
  outputs:
    lab:
      type: postgres
      host: "{{ env_var('PRODUCT_PGHOST') }}"
      port: 5432
      user: "{{ env_var('PRODUCT_PGUSER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_PRODUCT_PGPASSWORD') }}"
      dbname: "{{ env_var('PRODUCT_PGDATABASE') }}"
      schema: dbt_product_release
      threads: 2
```

Cấp giá trị biến môi trường theo dịch vụ PostgreSQL lab. Không ghi mật khẩu trong mã nguồn. Giữ quy tắc schema và alias mặc định của dbt trong bài này để tên relation trùng ví dụ.

Ở quy trình thật, kiểm tra trước trong môi trường thử nghiệm rồi áp dụng cùng revision được chốt vào môi trường triển khai. Lab dùng một schema riêng để quan sát tuần tự trạng thái cũ, mở rộng và chuyển consumer; không mô phỏng đầy đủ quyền, lịch và mức đồng thời của production.

## 7. Tạo dữ liệu và các model ban đầu

Bộ dữ liệu giả lập có một ngày nghiệp vụ. Các giá trị tiền dùng đơn vị quy ước có hai chữ số thập phân:

| order_id | order_date | status | gross_amount | refund_amount |
|---:|---|---|---:|---:|
| 501 | 2026-11-30 | paid | 150.00 | 0.00 |
| 502 | 2026-11-30 | paid | 90.00 | 15.00 |
| 503 | 2026-11-30 | pending | 60.00 | 0.00 |
| 504 | 2026-11-30 | paid | 40.00 | 5.00 |

Quy tắc:

- Chỉ đơn `paid` đóng góp vào fact doanh thu.
- v1 trả `revenue_amount = gross_amount`.
- v2 trả `net_revenue_amount = gross_amount - refund_amount`.
- Dashboard mới dùng v2; tệp tài chính tạm giữ v1.
- Báo cáo hỗ trợ đếm tất cả đơn theo trạng thái.

Nội dung `models/stg_orders.sql`:

```sql
select
    order_id::integer as order_id,
    order_date::date as order_date,
    status::text as status,
    gross_amount::numeric(12, 2) as gross_amount,
    refund_amount::numeric(12, 2) as refund_amount
from (
    values
        (501, '2026-11-30', 'paid',    150.00,  0.00),
        (502, '2026-11-30', 'paid',     90.00, 15.00),
        (503, '2026-11-30', 'pending',  60.00,  0.00),
        (504, '2026-11-30', 'paid',     40.00,  5.00)
) as t(order_id, order_date, status, gross_amount, refund_amount)
```

Nội dung `models/fct_revenue_v1.sql`:

```sql
select
    order_id,
    order_date,
    gross_amount::numeric(12, 2) as revenue_amount
from {{ ref('stg_orders') }}
where status = 'paid'
```

Nội dung **ban đầu** của `models/mart_sales_daily.sql`:

```sql
select
    order_date,
    count(*)::integer as paid_order_count,
    'gross'::text as metric_basis,
    sum(revenue_amount)::numeric(12, 2) as revenue_amount
from {{ ref('fct_revenue', v=1) }}
group by order_date
```

Nội dung `models/mart_finance_export.sql`:

```sql
select
    order_id,
    order_date,
    revenue_amount
from {{ ref('fct_revenue', v=1) }}
```

Nội dung `models/mart_support_status.sql`:

```sql
select
    status,
    count(*)::integer as order_count
from {{ ref('stg_orders') }}
group by status
```

Hai mart doanh thu đều ghim `v=1` ngay từ đầu. Không dùng `ref('fct_revenue_v1')`: tên logic của model versioned là `fct_revenue`, phiên bản được chỉ định trong tham số ref.

## 8. Khai báo contract, test và các sản phẩm tiêu thụ

Nội dung ban đầu của `models/schema.yml`:

```yaml
version: 2

models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique

  - name: fct_revenue
    latest_version: 1
    config:
      contract:
        enforced: true
    versions:
      - v: 1
        columns:
          - name: order_id
            data_type: integer
            data_tests:
              - not_null
              - unique
          - name: order_date
            data_type: date
          - name: revenue_amount
            data_type: numeric(12, 2)
            data_tests:
              - not_null

  - name: mart_sales_daily
    columns:
      - name: order_date
        data_tests:
          - not_null
          - unique
      - name: revenue_amount
        data_tests:
          - not_null

  - name: mart_finance_export
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique

  - name: mart_support_status
    columns:
      - name: status
        data_tests:
          - not_null
          - unique
```

Tất cả cột của fact có contract đều được khai báo kiểu dữ liệu. SQL cũng cast cột tiền rõ ràng. Contract không thay thế test `unique` và `not_null`; các test này kiểm tra dữ liệu theo truy vấn riêng.

Nội dung `models/exposures.yml`:

```yaml
version: 2

exposures:
  - name: sales_dashboard
    label: Dashboard bán hàng
    type: dashboard
    maturity: high
    depends_on:
      - ref('mart_sales_daily')
    owner:
      name: Nhóm sản phẩm bán hàng

  - name: finance_export
    label: Tệp xuất tài chính
    type: application
    maturity: high
    depends_on:
      - ref('mart_finance_export')
    owner:
      name: Nhóm sản phẩm tài chính

  - name: support_report
    label: Báo cáo hỗ trợ
    type: dashboard
    maturity: medium
    depends_on:
      - ref('mart_support_status')
    owner:
      name: Nhóm sản phẩm hỗ trợ
```

Các owner là vai trò giả lập trong lab. Khai báo này tạo metadata phụ thuộc; không gửi thông báo và không tạo các ứng dụng mang tên trên.

Exposure cho phép lựa chọn phần đầu vào bằng `+exposure:<tên>`. Dấu cộng phía trước thu thập tổ tiên; dấu cộng phía sau một model thu thập hậu duệ. [Toán tử chọn theo đồ thị](https://docs.getdbt.com/reference/node-selection/graph-operators).

Phân biệt hai câu hỏi:

```powershell
# Những model nào cấp dữ liệu cho sản phẩm bán hàng?
dbt ls --profiles-dir . --target lab --select '+exposure:sales_dashboard' --resource-type model --output name --target-path target/list_sales_before

# Các exposure nào ở phía sau fact phiên bản 1?
dbt ls --profiles-dir . --target lab --select 'fct_revenue.v1+' --resource-type exposure --output name --target-path target/list_impact_v1
```

Trong dự án ban đầu, câu thứ nhất dự kiến có staging, fact v1 và mart bán hàng. Câu thứ hai dự kiến có hai exposure bán hàng và tài chính. Thứ tự dòng in ra không quan trọng; tập node mới là bằng chứng cần đối chiếu.

Những lệnh liệt kê này chưa chạy model hoặc làm mới sản phẩm ngoài dbt.

## 9. Xây và ghi lại trạng thái trước triển khai

Kiểm tra phiên bản, kết nối và xây dự án ban đầu:

```powershell
dbt --version

dbt debug --profiles-dir . --target lab
if ($LASTEXITCODE -ne 0) { throw 'Kết nối lab không hợp lệ' }

dbt build --profiles-dir . --target lab --indirect-selection eager --target-path target/release_r1
if ($LASTEXITCODE -ne 0) { throw 'Build R1 thất bại; chưa có trạng thái nền hợp lệ' }
```

`dbt build` xử lý tài nguyên được chọn theo thứ tự DAG và tạo artifact kết quả chung cho lượt chạy. Test lỗi ở thượng nguồn có thể khiến node phụ thuộc bị skip; cần đọc cả kết quả skip, không chỉ tìm model success. [Hành vi dbt build](https://docs.getdbt.com/reference/commands/build).

Truy vấn xác nhận R1:

```sql
select order_date, paid_order_count, metric_basis, revenue_amount
from dbt_product_release.mart_sales_daily;

select count(*) as exported_orders, sum(revenue_amount) as finance_total
from dbt_product_release.mart_finance_export;

select status, order_count
from dbt_product_release.mart_support_status
order by status;
```

Kỳ vọng:

| Đầu ra | Giá trị |
|---|---|
| mart_sales_daily | 2026-11-30; 3 đơn; gross; 280.00 |
| mart_finance_export | 3 hàng; tổng 280.00 |
| mart_support_status | paid = 3; pending = 1 |

Tự tính: tổng gốc của đơn paid là `150 + 90 + 40 = 280`; tiền hoàn là `0 + 15 + 5 = 20`; tổng thuần đích là `260`. Đơn pending có số tiền 60 nhưng không được cộng vào doanh thu.

Lưu lại bằng chứng của R1:

- Revision mã nguồn và phiên bản Core/adapter thực tế.
- Database/schema, thời điểm và dữ liệu fixture.
- `target/release_r1/manifest.json`, `run_results.json` và log liên quan.
- Kết quả ba truy vấn trên.
- Cấu hình consumer đang ghim v1 hoặc đang đọc mart ổn định.

Mỗi giai đoạn phía sau dùng target-path riêng để không vô tình ghi đè artifact của R1. Trong hệ thống thật, giữ gói mã và artifact bất biến theo mã phát hành, có chính sách lưu trữ phù hợp.

## 10. Mở rộng: thêm v2 và bản xem trước

Chưa sửa `mart_sales_daily.sql` ở bước này. Dashboard chính vẫn ở trạng thái gross và tài chính vẫn ghim v1.

Thêm `models/fct_revenue_v2.sql`:

```sql
select
    order_id,
    order_date,
    (gross_amount - refund_amount)::numeric(12, 2) as net_revenue_amount
from {{ ref('stg_orders') }}
where status = 'paid'
```

Trong `models/schema.yml`, thay **riêng mục model `fct_revenue`** bằng khối sau; giữ các mục model khác:

```yaml
  - name: fct_revenue
    latest_version: 1
    config:
      contract:
        enforced: true
    versions:
      - v: 1
        columns:
          - name: order_id
            data_type: integer
            data_tests:
              - not_null
              - unique
          - name: order_date
            data_type: date
          - name: revenue_amount
            data_type: numeric(12, 2)
            data_tests:
              - not_null
      - v: 2
        columns:
          - name: order_id
            data_type: integer
            data_tests:
              - not_null
              - unique
          - name: order_date
            data_type: date
          - name: net_revenue_amount
            data_type: numeric(12, 2)
            data_tests:
              - not_null
```

Không đổi `latest_version` thành 2 trong lần mở rộng này. Model v1, contract v1 và SQL v1 được giữ nguyên.

Thêm `models/mart_sales_daily_candidate.sql`:

```sql
select
    order_date,
    count(*)::integer as paid_order_count,
    'net'::text as metric_basis,
    sum(net_revenue_amount)::numeric(12, 2) as revenue_amount
from {{ ref('fct_revenue', v=2) }}
group by order_date
```

Thêm mục model candidate vào danh sách `models:` hiện có trong `schema.yml`:

```yaml
  - name: mart_sales_daily_candidate
    columns:
      - name: order_date
        data_tests:
          - not_null
          - unique
      - name: revenue_amount
        data_tests:
          - not_null
```

Thêm exposure bản xem trước vào danh sách `exposures:` hiện có:

```yaml
  - name: sales_dashboard_preview
    label: Xem trước doanh thu thuần
    type: dashboard
    maturity: low
    depends_on:
      - ref('mart_sales_daily_candidate')
    owner:
      name: Nhóm sản phẩm bán hàng
```

Cuối cùng tạo thư mục `tests/` trong lab và file `tests/sales_candidate_expected.sql`:

```sql
with observed as (
    select
        count(*) as row_count,
        min(order_date) as first_day,
        min(paid_order_count) as paid_order_count,
        min(metric_basis) as metric_basis,
        min(revenue_amount) as revenue_amount
    from {{ ref('mart_sales_daily_candidate') }}
)
select *
from observed
where row_count <> 1
   or first_day is distinct from date '2026-11-30'
   or paid_order_count is distinct from 3
   or metric_basis is distinct from 'net'
   or revenue_amount is distinct from 260.00::numeric
```

Đây là test fixture cho lab, chỉ thích hợp với dữ kiện đã nêu. Không mang tổng tiền cố định `260.00` sang dữ liệu production biến động. Trong hệ thống thật, thay bằng assertion được thiết kế theo cửa sổ, nguồn đối soát và quy tắc của sản phẩm.

## 11. Chọn đúng phạm vi và build bản xem trước

Trước tiên xem tập model cấp dữ liệu cho preview:

```powershell
dbt ls --profiles-dir . --target lab --select '+exposure:sales_dashboard_preview' --resource-type model --output json --output-keys unique_id name version original_file_path --target-path target/list_expand_models
if ($LASTEXITCODE -ne 0) { throw 'Không xác định được phạm vi mở rộng' }

dbt ls --profiles-dir . --target lab --select '+exposure:sales_dashboard_preview' --resource-type test --indirect-selection eager --output name --target-path target/list_expand_tests
if ($LASTEXITCODE -ne 0) { throw 'Không xác định được phạm vi test preview' }
```

Tập model kỳ vọng:

- `stg_orders`.
- `fct_revenue`, phiên bản 2, file `fct_revenue_v2.sql`.
- `mart_sales_daily_candidate`.

Trong artifact, phiên bản 2 có unique_id `model.product_release_lab.fct_revenue.v2`. Không chỉ nhìn tên logic `fct_revenue` rồi bỏ qua trường version.

Tập trên không bao gồm fact v1, mart bán hàng chính, mart tài chính hoặc mart hỗ trợ. Dấu `+` ở trước exposure thu thập đầu vào của sản phẩm được chỉ định; nó không yêu cầu xây mọi nhánh khác cũng dùng chung staging.

Biên dịch và đọc SQL của preview:

```powershell
dbt compile --profiles-dir . --target lab --select '+exposure:sales_dashboard_preview' --indirect-selection eager --target-path target/expand_compile
if ($LASTEXITCODE -ne 0) { throw 'Compile preview thất bại' }

Get-ChildItem -LiteralPath 'target/expand_compile/compiled/product_release_lab' -Recurse -Filter '*.sql' |
    Select-String -Pattern 'fct_revenue_v1|fct_revenue_v2|stg_orders'
```

Mở đầy đủ các file SQL liên quan trong thư mục compiled để xác nhận:

- Fact v2 lọc đơn paid và trừ refund.
- Candidate đọc `dbt_product_release.fct_revenue_v2`.
- Candidate có nhãn `metric_basis = 'net'`.

Sau đó build:

```powershell
dbt build --profiles-dir . --target lab --select '+exposure:sales_dashboard_preview' --indirect-selection eager --target-path target/expand_build
if ($LASTEXITCODE -ne 0) { throw 'Mở rộng thất bại; chưa chuyển dashboard chính' }
```

Trong lab, dấu `+` bao gồm cả staging và được dùng có chủ đích. Dự án thật có thể đã có đầu vào hợp lệ và cần một tập chọn hẹp hơn để giữ cùng cửa sổ dữ liệu. Khi đó phải ghi rõ relation và watermark được dùng, không thu hẹp selector chỉ vì muốn giảm thời gian.

Thứ tự DAG giúp chạy model cha trước model con trong phạm vi chọn. Nó không làm cả dự án trở thành một lần đổi nguyên tử. Nếu một node lỗi giữa chừng, một số relation khác có thể đã được cập nhật.

## 12. Kiểm tra trước khi chuyển sản phẩm chính

### Kiểm tra dữ liệu candidate và chênh lệch

```sql
select 'current' as output_name,
       order_date, paid_order_count, metric_basis, revenue_amount
from dbt_product_release.mart_sales_daily
union all
select 'candidate',
       order_date, paid_order_count, metric_basis, revenue_amount
from dbt_product_release.mart_sales_daily_candidate;
```

Kỳ vọng:

| output_name | order_date | paid_order_count | metric_basis | revenue_amount |
|---|---|---:|---|---:|
| current | 2026-11-30 | 3 | gross | 280.00 |
| candidate | 2026-11-30 | 3 | net | 260.00 |

Chênh lệch `-20.00` được giải thích bằng tiền hoàn của đơn 502 và 504. Số đơn không đổi. Không đặt điều kiện “tổng hai bản phải bằng nhau” khi chính mục tiêu phát hành là đổi định nghĩa chỉ số.

Kiểm tra chi tiết fact v2:

```sql
with expected(order_id, expected_net) as (
    values
        (501, 150.00::numeric),
        (502,  75.00::numeric),
        (504,  35.00::numeric)
)
select
    e.order_id as expected_order_id,
    a.order_id as actual_order_id,
    e.expected_net,
    a.net_revenue_amount
from expected e
full outer join dbt_product_release.fct_revenue_v2 a
    on a.order_id = e.order_id
where e.order_id is null
   or a.order_id is null
   or a.net_revenue_amount is distinct from e.expected_net
   or a.order_date is distinct from date '2026-11-30';
```

Kỳ vọng không có hàng sai lệch. Kiểm tra unique đã khai báo vẫn cần chạy để phát hiện trùng khóa; phép so sánh giá trị không tự thay thế mọi kiểm tra chất lượng.

### Kiểm tra consumer chưa chuyển

```sql
select count(*) as exported_orders, sum(revenue_amount) as finance_total
from dbt_product_release.mart_finance_export;

select status, order_count
from dbt_product_release.mart_support_status
order by status;
```

Kỳ vọng tài chính vẫn có 3 hàng, tổng 280.00; hỗ trợ vẫn paid = 3 và pending = 1. Đối với một bộ dữ liệu lớn, so sánh thêm khóa, kiểu dữ liệu và phân bố cần thiết; chỉ một tổng bằng nhau có thể che giấu hàng sai bù trừ nhau.

Xác nhận lineage từ mã và manifest: `mart_finance_export` tiếp tục phụ thuộc `fct_revenue.v1`, `mart_support_status` tiếp tục phụ thuộc staging. Tên bảng còn tồn tại chưa chứng minh consumer vẫn đọc đúng nó.

### Kiểm tra điều kiện sử dụng sản phẩm

Trước khi chuyển dashboard chính, cần có bằng chứng phù hợp cho:

| Điều kiện | Bằng chứng trong lab | Bổ sung khi triển khai thật |
|---|---|---|
| Cấu trúc fact v2 | Contract đạt | Kiểu xuất, consumer SQL và quyền đọc |
| Quy tắc tiền thuần | Test fixture và đối soát chi tiết | Nguồn đối soát, trường hợp hoàn tiền trễ |
| Nhãn chỉ số | Candidate có basis net | Tiêu đề, mô tả, tooltip, cache BI |
| Độ mới | Cùng fixture cố định | Watermark, cửa sổ dữ liệu và SLA |
| Consumer cũ | Tài chính ghim v1 và giữ kết quả | Xác nhận owner, lịch chạy và hợp đồng xuất |
| Hoàn tác | v1 và mã mart cũ còn khả dụng | Quyền thao tác, thời gian khôi phục đã đánh giá |

Lab không có dashboard thực. Người học đánh dấu phần kiểm tra BI là mô phỏng hoặc chưa thực hiện; không ghi đã xác nhận một ứng dụng không có trong môi trường.

## 13. Chuyển dashboard theo thứ tự đã chuẩn bị

Chỉ thực hiện giai đoạn này khi preview hợp lệ và sản phẩm bán hàng đã sẵn sàng dùng định nghĩa net theo tình huống.

Thay `models/mart_sales_daily.sql` bằng:

```sql
select
    order_date,
    count(*)::integer as paid_order_count,
    'net'::text as metric_basis,
    sum(net_revenue_amount)::numeric(12, 2) as revenue_amount
from {{ ref('fct_revenue', v=2) }}
group by order_date
```

Giữ `mart_finance_export.sql` ghim v1. Giữ `latest_version: 1`. Exposure chính vẫn trỏ đến `mart_sales_daily` nên không phải đổi tên exposure; đường lineage phía trước nó đổi theo ref mới.

Trong lab, fact v2 đã được build và xác minh ở giai đoạn mở rộng. Do đó có thể chọn riêng mart bán hàng để chuyển:

```powershell
dbt ls --profiles-dir . --target lab --select 'mart_sales_daily' --resource-type model --output name --target-path target/list_cutover
if ($LASTEXITCODE -ne 0) { throw 'Không liệt kê được model chuyển đổi' }

dbt build --profiles-dir . --target lab --select 'mart_sales_daily' --indirect-selection eager --target-path target/cutover_build
if ($LASTEXITCODE -ne 0) { throw 'Chuyển mart bán hàng thất bại' }
```

Lệnh này không tự thêm model cha. Nó dựa vào fact v2 đã tồn tại và phù hợp trong cùng schema. Nếu chạy ở môi trường mới hoặc v2 chưa được áp dụng, phải build đúng phụ thuộc trước. Không dùng thành công của preview ở schema khác để suy ra v2 đã có ở nơi triển khai.

Kiểm tra mart chính bằng assertion sau, kỳ vọng không hàng:

```sql
with observed as (
    select
        count(*) as row_count,
        min(order_date) as first_day,
        min(paid_order_count) as paid_order_count,
        min(metric_basis) as metric_basis,
        min(revenue_amount) as revenue_amount
    from dbt_product_release.mart_sales_daily
)
select *
from observed
where row_count <> 1
   or first_day is distinct from date '2026-11-30'
   or paid_order_count is distinct from 3
   or metric_basis is distinct from 'net'
   or revenue_amount is distinct from 260.00::numeric;
```

Đọc lại đầu ra tài chính và hỗ trợ sau cutover. Trạng thái mong muốn cuối giai đoạn:

| Sản phẩm | Đầu vào chính | Kết quả fixture |
|---|---|---|
| Bán hàng chính | Fact v2 | 3 đơn, net, 260.00 |
| Bản xem trước | Fact v2 | 3 đơn, net, 260.00 |
| Tài chính | Fact v1 | 3 đơn, gross, 280.00 |
| Hỗ trợ | Staging | paid 3, pending 1 |

Trong hệ thống có BI thật, công bố chỉ số mới theo một thứ tự đã thiết kế: đầu ra dữ liệu sẵn sàng → nhãn và truy vấn consumer phù hợp → làm mới/cache phù hợp → kiểm tra bằng vai trò người dùng → xác nhận sản phẩm sẵn sàng. Cách giảm khoảng thời gian nhãn và dữ liệu không đồng bộ phụ thuộc khả năng công bố, alias, release slot hoặc cửa sổ bảo trì của hệ thống.

Không giả định việc thay một model và việc phát hành một dashboard thuộc cùng transaction. Nếu yêu cầu sản phẩm không được nhìn thấy trạng thái hỗn hợp, cần một cơ chế công bố phù hợp nền tảng và một điểm chuyển đã được kiểm chứng.

## 14. Điều phối khi có nhiều job và nhiều nhóm

DAG trong một lần dbt invocation không tự tạo phụ thuộc giữa mọi job ở các hệ thống khác nhau. Nếu fact, mart và dashboard được chạy bởi ba lịch độc lập, cần nối trạng thái giữa chúng.

Một chuỗi điều phối hợp lý:

```mermaid
flowchart TD
    S[Nguồn đạt watermark yêu cầu] --> F[Xây fact phiên bản cần thiết]
    F --> Q[Contract và chất lượng đạt]
    Q --> M[Xây mart sản phẩm]
    M --> R[Đối soát và quyền đọc đạt]
    R --> C[Làm mới hoặc công bố consumer]
    C --> V[Kiểm tra đầu ra sản phẩm]
    V --> D[Đánh dấu phát hành hoàn tất]
```

Mỗi bước nên nhận một ngữ cảnh phát hành gồm revision, môi trường, phiên bản model, cửa sổ dữ liệu và mã lần chạy. Nếu chỉ nhận một tín hiệu “job A đã xanh”, job B có thể đọc nhầm kết quả của lần chạy trước hoặc một revision khác.

Các quy tắc điều phối cần cụ thể:

- Chỉ một tiến trình phát hành được ghi cùng nhóm relation tại một thời điểm, hoặc có cơ chế khóa/phân vùng xung đột được thiết kế rõ.
- Ngăn lịch thường lệ chạy chồng trong khoảng thay đổi giao diện nếu chúng có thể ghi đè kết quả phát hành.
- Đặt điều kiện thành công theo tài nguyên và kiểm tra cần thiết; không coi `skipped` là đã xác minh.
- Lưu checkpoint trước khi chuyển consumer để có thể tiếp tục hoặc hoàn tác có kiểm soát.
- Khi thử lại, xác nhận đầu vào và revision vẫn đúng; không dùng một artifact mới có cùng tên nhưng nội dung đã khác.
- Phân biệt lỗi kỹ thuật cần chạy lại với lỗi dữ liệu hoặc lỗi định nghĩa cần sửa trước.

Nếu một công đoạn xuất tệp đã gửi dữ liệu cho hệ thống ngoài, xây lại mart không tự thu hồi tệp đó. Quy trình cần biết trạng thái giao nhận, khả năng chống gửi trùng và cách thông báo sửa dữ liệu theo hợp đồng của consumer.

## 15. Hoàn tác phải khôi phục cả hành vi sản phẩm

Giả sử sau khi chuyển, nhóm phát hiện dashboard chưa xử lý đúng nhãn hoặc một trường hợp hoàn tiền chưa được mô hình hóa. Quyết định có thể là khôi phục sản phẩm bán hàng về gross trong khi tiếp tục phân tích v2.

Đường hoàn tác của lab:

1. Dừng các tác vụ có thể tiếp tục công bố kết quả không phù hợp.
2. Xác nhận v1 vẫn tồn tại và đúng dữ liệu cần phục vụ.
3. Khôi phục mart bán hàng về SQL cũ ghim v1.
4. Build mart và kiểm tra lại giá trị.
5. Khôi phục nhãn/cấu hình consumer tương ứng rồi xác nhận sản phẩm sử dụng được.
6. Ghi nhận trạng thái và giữ bằng chứng sự cố.

SQL cần khôi phục cho `models/mart_sales_daily.sql`:

```sql
select
    order_date,
    count(*)::integer as paid_order_count,
    'gross'::text as metric_basis,
    sum(revenue_amount)::numeric(12, 2) as revenue_amount
from {{ ref('fct_revenue', v=1) }}
group by order_date
```

Trong lab với fixture chưa thay đổi:

```powershell
dbt build --profiles-dir . --target lab --select 'mart_sales_daily' --indirect-selection eager --target-path target/rollback_build
if ($LASTEXITCODE -ne 0) { throw 'Khôi phục mart bán hàng chưa thành công' }
```

Kết quả mong đợi: mart bán hàng lại có 3 đơn, basis gross và tổng 280.00. Tài chính vẫn v1; preview v2 có thể giữ lại phục vụ chẩn đoán. Việc hoàn tác lab là tùy chọn; nếu thực hiện, báo cáo cuối phải ghi đang ở trạng thái rollback, không ghi nhầm đã phục vụ net.

Trong production, một bảng v1 còn tồn tại nhưng đã ngừng cập nhật có thể không đủ mới để phục vụ trở lại. Cần xác định có phải chạy bù v1 với cùng cửa sổ dữ liệu hay không. Nếu consumer mới đã phụ thuộc cột chỉ có ở v2, chuyển relation về v1 có thể gây lỗi; phải khôi phục consumer tương thích hoặc chọn cách sửa tiến.

Phân biệt các đối tượng cần khôi phục:

| Đối tượng | Quay lại Git có tự khôi phục không? | Hành động cần xác định |
|---|---|---|
| Định nghĩa SQL | Có thể khôi phục mã | Build lại hoặc trỏ về đầu ra phù hợp |
| Nội dung bảng đã bị ghi lại | Không | Xây lại, phục hồi hoặc chạy bù theo khả năng nền tảng |
| Lịch sử snapshot | Không | Phương án riêng theo lịch sử và chính sách sửa dữ liệu |
| Cache/dashboard | Không | Làm mới, đổi cấu hình và xác minh người dùng |
| Tệp đã giao cho consumer | Không | Quy trình thu hồi/sửa/giao lại có nhận diện phiên bản |
| Quyền và lịch job | Không mặc nhiên | Khôi phục cấu hình đã chốt, tránh chạy chồng |

Không đặt mục tiêu hoàn tác chỉ là “commit cũ đã merge lại”. Mục tiêu là sản phẩm quay về hành vi và dữ liệu đã xác định, với thời gian khôi phục phù hợp.

## 16. Khi dữ liệu có lịch sử hoặc model chạy tăng dần

Lab dùng bảng đầy đủ và nguồn cố định. Một phát hành thật thường có lịch sử dài, dữ liệu đến trễ hoặc model incremental. Khi đó cần thêm một kế hoạch dữ liệu.

Những câu hỏi phải trả lời:

- Định nghĩa net áp dụng cho toàn bộ lịch sử hay chỉ từ một ngày hiệu lực?
- Khoản hoàn phát sinh tháng sau điều chỉnh ngày đơn hàng hay ngày hoàn tiền?
- Hoàn nhiều lần có làm trừ trùng không?
- Hàng đã xử lý cần được cập nhật lại theo khóa nào?
- Consumer có yêu cầu hai phiên bản dùng cùng watermark để so sánh không?
- Thời gian chạy bù có ảnh hưởng lịch phục vụ hiện tại không?

Ví dụ mở rộng tình huống: đơn 502 được hoàn thêm 5.00. Theo giả định nguồn lưu **tổng tiền hoàn hiện tại**, refund chuyển từ 15.00 thành 20.00, không phải thêm một hàng hoàn để cộng lần nữa. Net của đơn 502 còn 70.00 và tổng net của ba đơn còn 255.00.

Nếu triển khai incremental chỉ xử lý đơn mới, đơn 502 có thể không được cập nhật và tổng vẫn 260.00. Build thành công không phát hiện lỗi này nếu không có kiểm tra dữ liệu sửa đổi.

Một kiểm tra tăng dần có ích cần ít nhất:

1. Dựng trạng thái ban đầu có các đơn đã được xử lý.
2. Đưa vào một thay đổi hàng cũ hoặc dữ liệu trễ đã xác định.
3. Chạy nhánh tăng dần như môi trường thật.
4. Kiểm tra giá trị cập nhật, hàng thêm mới, số hàng và khóa không trùng.
5. Kiểm tra mart và consumer chịu ảnh hưởng được làm mới đúng.

Không dùng `--full-refresh` như một giải pháp mặc định cho mọi thay đổi. Xác định chi phí, thời gian, dữ liệu cần xây lại và khả năng khôi phục trước khi chọn chiến lược. Snapshot, dữ liệu streaming và các bảng phục vụ theo thời gian có điều kiện lịch sử riêng; phiên bản model mới không tự tái tạo lịch sử hợp lệ.

## 17. Giữ bằng chứng theo giai đoạn phát hành

Manifest mô tả tài nguyên, cấu hình và phụ thuộc của dự án; nó có thể chứa cả node không thực thi trong lần chọn hẹp. Có mặt trong manifest không đồng nghĩa đã build thành công. [Manifest artifact](https://docs.getdbt.com/reference/artifacts/manifest-json).

Run results gắn kết quả với unique_id, trạng thái và thời gian của invocation. Đọc artifact của đúng lệnh build, không dùng kết quả compile để chứng minh bảng đã được tạo. [Run results artifact](https://docs.getdbt.com/reference/artifacts/run-results-json).

Sau cutover, xem phụ thuộc:

```powershell
$manifest = Get-Content -LiteralPath 'target/cutover_build/manifest.json' -Raw | ConvertFrom-Json

$manifest.nodes.'model.product_release_lab.mart_sales_daily'.depends_on.nodes
$manifest.nodes.'model.product_release_lab.mart_finance_export'.depends_on.nodes
$manifest.nodes.'model.product_release_lab.mart_support_status'.depends_on.nodes

$manifest.exposures.'exposure.product_release_lab.sales_dashboard'.depends_on.nodes
```

Kỳ vọng:

- Mart bán hàng phụ thuộc `model.product_release_lab.fct_revenue.v2`.
- Mart tài chính phụ thuộc `model.product_release_lab.fct_revenue.v1`.
- Mart hỗ trợ phụ thuộc `model.product_release_lab.stg_orders`.
- Exposure bán hàng phụ thuộc mart bán hàng.

Đọc kết quả cutover:

```powershell
$results = Get-Content -LiteralPath 'target/cutover_build/run_results.json' -Raw | ConvertFrom-Json

$results.metadata.invocation_id
$results.results |
    Select-Object unique_id, status, execution_time, message
```

Chỉ mart bán hàng và các test được chọn cho nó cần xuất hiện trong phạm vi thực thi của lệnh cutover đã nêu. Fact v2 có trong manifest nhưng bằng chứng nó đã được áp dụng nằm ở `target/expand_build/run_results.json` cùng truy vấn xác nhận relation.

Ma trận bằng chứng:

| Giai đoạn | Mã và phạm vi | Bằng chứng dữ liệu | Bằng chứng consumer |
|---|---|---|---|
| R1 | Revision ban đầu; 5 model | Sales 280, finance 280, support 3/1 | Ghim v1, cấu hình cũ |
| Mở rộng | Thêm fact v2 và candidate | Candidate 260; các sản phẩm cũ giữ kết quả | Preview chưa công bố chính thức |
| Chuyển bán hàng | Mart chính ghim v2 | Sales 260 và basis net | Nhãn/truy vấn/cache đã xác minh hoặc ghi chưa làm |
| Hoàn tác nếu có | Mart chính trở lại v1 | Sales 280 và basis gross trong fixture | Consumer quay lại định nghĩa cũ |
| Thu hẹp tương lai | Chỉ sau khi consumer v1 đã chuyển | Các sản phẩm mới đạt chất lượng | Không còn phụ thuộc cần v1 |

Cần ghi cả thời điểm dữ liệu và thời điểm phát hành. Thời gian job chạy nhanh không chứng minh dữ liệu đủ mới; dashboard tải thành công cũng không chứng minh đã đổi chỉ số.

Trong tài liệu vận hành, tách rõ “đã thiết kế”, “đã chạy” và “đã quan sát”. Chỉ điền kết quả thực nghiệm sau khi có artifact hoặc phép kiểm tra thực tế.

## 18. Ngừng v1 khi các phụ thuộc đã được xử lý

Trong trạng thái đích của lab, tài chính **vẫn cần v1**. Vì vậy chưa được bỏ v1, ngừng lịch cập nhật v1 hoặc xóa relation của nó.

Một kế hoạch ngừng phiên bản cũ cần:

- Danh sách consumer trong và ngoài dbt, người sở hữu và ngày chuyển dự kiến.
- Phiên bản thay thế cùng hướng dẫn khác biệt cột, grain và ngữ nghĩa.
- Bằng chứng consumer đã chuyển, bao gồm các lịch chạy ít thường xuyên.
- Chính sách cập nhật v1 trong thời gian chuyển đổi.
- Khoảng quan sát và điểm kết thúc khả năng hoàn tác đã thống nhất.
- Kế hoạch dừng job, loại mã, dọn relation và cập nhật tài liệu theo từng bước.

`deprecation_date` hỗ trợ thông báo vòng đời. Nó không tự dừng build hoặc xóa bảng khi đến ngày; việc ngừng tài nguyên vẫn cần quy trình riêng. [Thuộc tính deprecation_date](https://docs.getdbt.com/reference/resource-properties/deprecation_date).

Khi muốn kiểm tra consumer trong DAG còn phụ thuộc v1, có thể liệt kê:

```powershell
dbt ls --profiles-dir . --target lab --select 'fct_revenue.v1+' --resource-type model --output json --output-keys unique_id name version --target-path target/list_retirement_models

dbt ls --profiles-dir . --target lab --select 'fct_revenue.v1+' --resource-type exposure --output name --target-path target/list_retirement_exposures
```

Sau cutover bán hàng thành công, tập exposure phía sau v1 trong lab dự kiến còn `finance_export`. Nếu đã thực hiện rollback bán hàng, `sales_dashboard` cũng quay lại phía sau v1. Dùng trạng thái mã thực tế để giải thích danh sách.

Danh sách dbt rỗng vẫn cần được đối chiếu với consumer ngoài dự án. Không xóa bảng chỉ vì một selector không tìm thấy dashboard hard-code tên relation.

Khi tài chính thật sự chuyển sang v2, việc đổi `latest_version` là quyết định riêng ảnh hưởng các ref không ghim. Rà soát những ref đó trước khi thay mặc định. Model access ở dbt cũng không thay thế quyền đọc bảng của người dùng hoặc service account trong warehouse; kiểm soát hai lớp này theo mục tiêu của từng lớp. [Phạm vi model access](https://docs.getdbt.com/docs/mesh/govern/model-access).

## 19. Xử lý các sai lệch thường gặp

| Dấu hiệu | Giả thuyết cần kiểm tra | Hành động dựa trên bằng chứng |
|---|---|---|
| Thêm v2 làm consumer đổi phiên bản ngoài ý muốn | Ref không ghim và latest_version bị đổi hoặc bỏ | Rà ref, khôi phục mặc định phù hợp, kiểm tra lại lineage |
| Chạy mart trước khi có fact v2 | Tập chọn không bao gồm cha và chưa có bước mở rộng | Xây đúng phụ thuộc, kiểm tra relation tại môi trường đích |
| Fact v2 contract fail | Tên hoặc kiểu cột SQL không khớp YAML | Đối chiếu SQL biên dịch và toàn bộ cột đã khai báo |
| Contract đạt nhưng tiền sai | Công thức, lọc trạng thái hoặc hoàn tiền sai | Đối soát chi tiết, kiểm tra trường hợp biên và lịch sử |
| Preview đúng nhưng dashboard vẫn gross | Mart chính, kết nối BI hoặc cache chưa chuyển | Kiểm tra từng lớp từ relation đến đầu ra người dùng |
| Tài chính đổi theo bán hàng | Ref v1 bị đổi, SQL đọc sai relation hoặc consumer dùng chung mart | Khôi phục ranh giới, xác minh giao diện sản phẩm |
| Build một phần thành công rồi lỗi | Các relation có thể ở trạng thái khác nhau | Đọc kết quả từng node, xác định điểm tiếp tục hoặc hoàn tác |
| Job sau nhận sai dữ liệu | Chỉ phụ thuộc theo giờ hoặc tín hiệu job xanh cũ | Truyền revision, watermark, phiên bản và mã lần chạy |
| Rollback mã xong nhưng số liệu chưa quay lại | Bảng chưa xây lại hoặc v1 quá cũ | Khôi phục dữ liệu và consumer theo kế hoạch |
| V1 vẫn bị dùng sau ngày dự kiến ngừng | Danh mục consumer thiếu hoặc lịch ít thường xuyên chưa được kiểm tra | Mở lại xác nhận owner, đo sử dụng và điều chỉnh kế hoạch |

Khi gỡ lỗi, đi theo đường consumer đang đọc: ứng dụng → kết nối/relation → mart → fact phiên bản nào → nguồn và cửa sổ dữ liệu. Đối chiếu đường đó với manifest và kế hoạch phát hành. Một tên cột giống nhau ở hai relation không chứng minh chúng có cùng định nghĩa.

## 20. Bài tập và tự đối chiếu

### Đề bài

1. Nếu đổi trực tiếp `revenue_amount` ở v1 thành số tiền sau hoàn mà không tạo v2, những sản phẩm nào trong tình huống có nguy cơ đổi kết quả?
2. Tính độc lập tổng gross, tổng refund và tổng net của các đơn paid. Vì sao đơn 503 không đóng góp?
3. Sau bước mở rộng nhưng trước cutover, bốn đầu ra sales chính, preview, finance và support phải có giá trị gì?
4. Vì sao cần giữ `latest_version: 1` khi mới bổ sung v2? Consumer ghim v1 có bị tự chuyển khi latest đổi không?
5. Hãy giải thích sự khác nhau giữa `+exposure:sales_dashboard_preview` và `fct_revenue.v1+`.
6. Preview pass và contract pass có đủ để công bố dashboard không? Liệt kê ba kiểm tra sản phẩm còn cần.
7. Nếu build mart chính thành công nhưng dashboard vẫn hiển thị gross, hãy nêu thứ tự kiểm tra.
8. Nếu hoàn tác về v1 sau một tuần mà v1 không được cập nhật trong tuần đó, rủi ro là gì?
9. Với giả định refund lưu tổng hiện tại, đơn 502 được hoàn thêm 5.00. Net đơn đó và tổng net mới là bao nhiêu? Thiết kế một kiểm tra incremental có thể phát hiện bỏ sót cập nhật này.
10. Sau cutover bán hàng, có được xóa v1 không? Bằng chứng nào còn thiếu?
11. Viết một báo cáo phát hành ngắn. Mọi bước chưa chạy phải được ghi “chưa thực hiện”.

### Tự đối chiếu

1. Bán hàng và tài chính đều đọc v1 nên đều có thể đổi số liệu. Trong tình huống, tài chính chưa sẵn sàng chuyển. Hỗ trợ đọc staging và chỉ đếm trạng thái nên không phụ thuộc phép tính này, nhưng vẫn cần kiểm tra dữ liệu/lịch dùng chung.
2. Gross `150 + 90 + 40 = 280.00`; refund `0 + 15 + 5 = 20.00`; net `260.00`. Đơn 503 là pending nên bị lọc khỏi fact doanh thu.
3. Sales chính: 3 đơn, gross, 280.00. Preview: 3 đơn, net, 260.00. Finance: 3 hàng, 280.00. Support: paid 3 và pending 1.
4. Giữ latest để chưa chuyển các ref không ghim ngoài dự kiến. Ref ghim `v=1` vẫn yêu cầu v1 khi v1 còn hợp lệ và được duy trì; đổi latest không tự chuyển ref này sang v2.
5. Lệnh đầu thu thập tổ tiên của sản phẩm preview để xây đầu vào của nó. Lệnh sau thu thập hậu duệ của fact v1 để phân tích tác động. Chúng trả lời hai câu hỏi khác nhau.
6. Chưa đủ. Cần kiểm tra consumer đọc đúng relation, nhãn/ngữ nghĩa phù hợp, độ mới/cửa sổ dữ liệu, quyền đọc và khả năng hoàn tác theo yêu cầu cụ thể.
7. Kiểm tra mart chính thực tế, schema/database của kết nối BI, truy vấn hoặc dataset được dùng, trạng thái làm mới/cache và nhãn hiển thị. Không sửa công thức v2 khi chưa biết dashboard đang đọc gì.
8. Có thể đưa người dùng về dữ liệu cũ dù giao diện tương thích. Cần cập nhật hoặc phục hồi v1 đến cửa sổ dữ liệu cần thiết trước khi phục vụ trở lại.
9. Net đơn 502 là `90 - 20 = 70.00`; tổng net mới là `255.00`. Tạo trạng thái đầu, sửa refund, chạy tăng dần, kiểm tra order_id 502 được cập nhật một lần, không trùng khóa, và mart ra tổng mới.
10. Chưa. Finance vẫn ghim v1. Cần chuyển consumer đó, kiểm tra consumer ngoài dự án, duy trì cửa sổ hỗ trợ và đáp ứng điều kiện ngừng đã thống nhất.
11. Báo cáo phải nêu trạng thái hiện tại là trước chuyển, đã chuyển hay đã rollback, kèm bằng chứng và phần chưa kiểm tra.

Mẫu báo cáo thực hành:

```text
Mã phát hành / revision:
Môi trường và phiên bản runtime:
Thay đổi giao diện và ngữ nghĩa:
Sản phẩm chịu ảnh hưởng, owner và trạng thái chuyển:
Phiên bản model mỗi sản phẩm đang dùng:
Cửa sổ dữ liệu / watermark:
Phạm vi mở rộng và kết quả:
Phạm vi cutover và kết quả:
Đối soát dữ liệu, contract và test:
Kiểm tra consumer thực tế hoặc phần chưa thực hiện:
Artifact và mã invocation:
Đường hoàn tác và trạng thái v1:
Điều kiện còn thiếu để ngừng phiên bản cũ:
Trạng thái sản phẩm hiện tại:
```

Một triển khai hoàn tất khi sản phẩm được chọn đã sử dụng đúng phiên bản và dữ liệu đã xác minh, các consumer chưa chuyển vẫn được phục vụ theo cam kết, và trạng thái đó có bằng chứng để vận hành tiếp.