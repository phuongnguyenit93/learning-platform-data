# Phân tích ảnh hưởng trước khi thay đổi bảng hoặc cột

Trong phần **Nguồn gốc dữ liệu** (*data lineage*) của module **DATA_ENGINEERING**, phân tích ảnh hưởng (*impact analysis*) là bước xác định những thành phần nào sẽ bị tác động khi một bảng, cột hoặc ý nghĩa dữ liệu thay đổi. Đây là kỹ năng thiết yếu khi thiết kế kho dữ liệu và lakehouse, xây dựng pipeline batch/streaming, biến đổi bằng dbt hoặc Spark, cũng như vận hành chất lượng dữ liệu và DataOps.

**Sau bài này, người học có thể:** dựng phạm vi phụ thuộc trực tiếp và gián tiếp từ lineage; phân biệt ảnh hưởng ở mức bảng, cột và ngữ nghĩa; đánh giá rủi ro của một thay đổi schema; lập phương án triển khai, kiểm thử, giám sát và quay lui dựa trên bằng chứng.

## 1. Vì sao một thay đổi nhỏ có thể gây lỗi lớn?

Giả sử nhóm dữ liệu muốn đổi kiểu cột `customer_id` trong bảng `stg_customers` từ `BIGINT` sang `VARCHAR(64)` để nhận mã khách hàng chứa cả chữ và số. Lệnh thay đổi schema có thể chạy thành công, nhưng:

- Mô hình dbt phía sau vẫn giả định `customer_id` là số, nên phép `CAST`, điều kiện `JOIN` hoặc kiểm thử khóa có thể lỗi.
- Job Spark đọc schema cố định có thể không tương thích khi nhận kiểu mới; với streaming, trạng thái và cơ chế tiến hóa schema còn cần được xem xét riêng.
- Dashboard truy vấn dữ liệu tổng hợp có thể vẫn chạy nhưng sai kết quả do các bản ghi không ghép được với bảng chiều.
- Đặc trưng phục vụ mô hình máy học có thể đổi tập khách hàng được tính toán, dù tên cột đầu ra không đổi.
- Người tiêu thụ ngoài kho dữ liệu (ứng dụng, tệp xuất, API) có thể phụ thuộc vào hợp đồng dữ liệu cũ.

Điểm quan trọng: **lệnh DDL thành công không chứng minh thay đổi an toàn**. Cần kiểm tra cả cấu trúc, ý nghĩa, các phụ thuộc và hành vi tiêu thụ thực tế.

Phân tích ảnh hưởng trả lời bốn câu hỏi:

1. **Thay đổi gì?** Tên, kiểu, khả năng null, khóa, giá trị, đơn vị, ý nghĩa, tần suất cập nhật, vị trí lưu trữ hay chính sách truy cập?
2. **Ai phụ thuộc?** Những bảng/view, pipeline, tác vụ điều phối, báo cáo, API, mô hình ML và người sở hữu nào đọc dữ liệu đó?
3. **Điều gì có thể hỏng?** Lỗi biên dịch/chạy, mất dòng, nhân bản bản ghi, sai chỉ tiêu, trễ SLA, rò rỉ dữ liệu nhạy cảm hay tăng chi phí?
4. **Đổi an toàn thế nào?** Cần thử nghiệm gì, thứ tự chuyển đổi ra sao, ai xác nhận, theo dõi gì và quay lui bằng cách nào?

## 2. Dùng lineage để tìm phạm vi tác động

### 2.1. Đọc đúng chiều quan hệ

Hãy coi hệ thống dữ liệu là một đồ thị có hướng `G = (V, E)`, trong đó nút `V` là tập dữ liệu, cột hoặc công việc; cạnh `A → B` biểu thị `B` tiêu thụ hoặc phụ thuộc vào `A`.

- **Upstream (thượng nguồn):** nguồn và phép biến đổi tạo ra thành phần đang xét. Dùng để xác minh nguồn gốc, giả định và cách tạo dữ liệu.
- **Downstream (hạ nguồn):** những thành phần tiêu thụ dữ liệu đang xét. Đây là phạm vi chính để tìm tác động do thay đổi.
- **Phụ thuộc trực tiếp:** nút nối ngay với thành phần thay đổi.
- **Phụ thuộc gián tiếp:** nút có thể đi tới qua nhiều cạnh; một thay đổi có thể truyền qua nhiều tầng biến đổi.
- **Lineage mức bảng:** mô tả bảng nào đọc bảng nào; thường dễ thu thập nhưng có thể đánh dấu dư các cột không liên quan.
- **Lineage mức cột:** mô tả cột đầu ra phụ thuộc vào những cột đầu vào nào; giúp thu hẹp phạm vi nhưng khó đầy đủ hơn, nhất là với SQL động, UDF, công việc bên ngoài và phụ thuộc phi dữ liệu.

Ví dụ kiến trúc đơn giản:

```mermaid
flowchart LR
    A["raw.crm_customers"] --> B["stg_customers"]
    B --> C["dim_customers"]
    C --> E["mart_revenue_by_segment"]
    D["fct_orders"] --> E
    E --> F["Dashboard doanh thu"]
    C --> G["feature_customer_value"]
    D --> G
    G --> H["Mô hình dự báo"]
```

Nếu đổi `stg_customers.customer_id`, `dim_customers` là đối tượng hạ nguồn trực tiếp. `mart_revenue_by_segment`, dashboard, `feature_customer_value` và mô hình dự báo là các đối tượng hạ nguồn gián tiếp **cần đánh giá**. Không được mặc định tất cả đều sẽ hỏng: cần kiểm tra từng phép biến đổi có thực sự sử dụng cột và giả định bị thay đổi hay không. `raw.crm_customers` là nguồn thượng nguồn để kiểm tra dữ liệu đầu vào, dù bản thân nó không tự động bị tác động ngược.

Ở mức bảng, toàn bộ nhánh dưới `dim_customers` là tập ứng viên. Ở mức cột, đường đi có thể chi tiết hơn:

```text
stg_customers.customer_id
  → dim_customers.customer_id
  → mart_revenue_by_segment (điều kiện JOIN với fct_orders.customer_id)
  → dashboard doanh thu theo phân khúc

stg_customers.customer_id
  → dim_customers.customer_id
  → feature_customer_value (khóa nhóm khách hàng)
  → mô hình dự báo
```

Cả `JOIN`, `GROUP BY`, `WHERE`, quy tắc kiểm tra chất lượng và điều kiện phân quyền đều có thể phụ thuộc vào một cột **mà không cần đưa cột đó ra kết quả cuối**. Do đó, chỉ tìm tên cột trong danh sách `SELECT` là chưa đủ.

### 2.2. Xác định tập ảnh hưởng

Với nút được thay đổi `x`:

- `Direct(x)`: các nút tiêu thụ trực tiếp `x`.
- `Impact(x)`: mọi nút hạ nguồn đi tới được từ `x` theo cạnh phụ thuộc, bao gồm các tầng trung gian. Đây là **tập ứng viên bị ảnh hưởng**, chưa phải danh sách lỗi đã xác nhận.
- `Upstream(x)`: các nguồn đi tới `x`, phục vụ kiểm tra dữ liệu đầu vào và nguyên nhân thay đổi.

Có thể duyệt theo chiều downstream bằng BFS/DFS: bắt đầu tại `x`, đưa từng nút tiêu thụ chưa thăm vào hàng đợi, tiếp tục đến khi hết cạnh. Đánh dấu nút đã thăm để tránh lặp hoặc chu trình trong metadata. Với đồ thị đã có sẵn, việc duyệt có độ phức tạp xấp xỉ `O(V + E)` trên phần đồ thị cần xét. Sau bước duyệt, phải **lọc thủ công hoặc tự động theo cách cột thực sự được sử dụng**.

**Giới hạn của kết quả lineage:** nếu metadata thiếu job bên ngoài, truy vấn BI, pipeline ad hoc, thao tác qua API, bảng vật hóa chưa được ghi nhận hoặc UDF không phân tích được, tập `Impact(x)` sẽ thiếu. Gắn nhãn mức tin cậy cho từng liên kết và bổ sung bằng lịch sử truy vấn, cấu hình điều phối, mã nguồn, tài liệu hợp đồng và xác nhận của owner. Không kết luận “không có consumer” chỉ vì công cụ lineage không hiện consumer.

## 3. Phân loại thay đổi và nguy cơ tương ứng

Một schema diff chỉ cho biết cấu trúc; phân tích ảnh hưởng còn phải hiểu **hợp đồng dữ liệu** (*data contract*): tên và kiểu trường, khóa, miền giá trị, tính duy nhất, nullability, đơn vị, ý nghĩa nghiệp vụ, độ mới, quyền truy cập và cam kết tương thích.

| Thay đổi dự kiến | Tình huống dễ phát sinh lỗi | Cần xác minh |
| --- | --- | --- |
| Xóa hoặc đổi tên bảng/cột | SQL, view, dbt model, dashboard hoặc API còn dùng tên cũ | Tham chiếu trực tiếp và gián tiếp, consumer ngoài catalog |
| Đổi kiểu `BIGINT → VARCHAR` | `JOIN`, `CAST`, thư viện đọc schema, sắp xếp và so sánh thay đổi | Kiểu ở các lớp, mã có số 0 đầu, giá trị chữ/số, dữ liệu lỗi |
| Thắt chặt `NULL → NOT NULL` | Dữ liệu cũ có null; ingestion và CDC đưa bản ghi thiếu thuộc tính | Tỷ lệ null lịch sử, quy tắc mặc định, luồng dữ liệu trễ |
| Đổi khóa hoặc quy tắc duy nhất | Bảng chiều nhân bản bản ghi sau join, số liệu cộng dồn tăng | Uniqueness, cardinality join, logic incremental, idempotency |
| Đổi ý nghĩa hoặc đơn vị `amount` | Chỉ tiêu vẫn có kiểu số nhưng sai, ví dụ đồng → nghìn đồng | Định nghĩa metric, lịch sử so sánh, nhãn hiển thị, phiên bản contract |
| Đổi cách phân vùng, đường dẫn hoặc định dạng bảng | Job không tìm được partition; chi phí và thời gian đọc tăng | Cấu hình đọc, retention, đường dẫn, khả năng tương thích engine |
| Đổi tần suất hoặc cách cập nhật batch/CDC/stream | Dashboard trễ; job incremental bỏ sót hoặc cập nhật lại dữ liệu | Watermark, khóa cập nhật, late-arriving data, SLA |
| Đổi masking, phân quyền hoặc phân loại nhạy cảm | Consumer mất quyền hoặc dữ liệu lộ ra ngoài phạm vi được phép | Quyền theo vai trò, chính sách cột, luồng dữ liệu xuất ra |

Không phải thêm cột luôn tương thích: consumer dùng `SELECT *`, ánh xạ theo thứ tự cột, schema cố định hoặc ghi dữ liệu sang hệ thống khác vẫn có thể lỗi. Ngược lại, đổi tên có thể an toàn cho consumer chỉ dùng view ổn định, nhưng phải kiểm chứng chứ không suy đoán.

Cần tách ba lớp rủi ro:

1. **Kỹ thuật:** compile, chạy job, tương thích schema, phân vùng, hiệu năng.
2. **Dữ liệu:** số dòng, tính đầy đủ, tính duy nhất, độ chính xác join, trễ cập nhật, định nghĩa chỉ tiêu.
3. **Vận hành và tiêu thụ:** lịch điều phối, SLA, dashboard, ML, API, owner, bảo mật và khả năng quay lui.

## 4. Quy trình phân tích ảnh hưởng trước khi triển khai

### Bước 1 — Viết rõ thay đổi và hợp đồng trước/sau

Ghi tên tài sản, môi trường, phạm vi thời gian và trạng thái trước/sau:

| Thuộc tính | Trước | Dự kiến sau |
| --- | --- | --- |
| Tài sản | `stg_customers.customer_id` | Vẫn cùng cột về mặt nghiệp vụ |
| Kiểu | `BIGINT` | `VARCHAR(64)` |
| Miền giá trị | Chỉ mã biểu diễn bằng số | Có thể chứa cả chữ và số |
| Vai trò | Khóa kết nối khách hàng | Vẫn là khóa kết nối khách hàng |
| Tiêu chí chấp nhận | Join đúng, không thiếu khách hàng | Join đúng cả mã cũ/mới, uniqueness vẫn bảo đảm |

Cần quyết định thêm: mã `"0012"` có khác `"12"` không? Có thể xuất hiện chữ hoa/chữ thường, khoảng trắng hoặc tiền tố không? Nếu đổi từ kiểu số, các số 0 đầu **đã mất trong dữ liệu cũ** không thể khôi phục chỉ bằng `CAST`. Những quyết định về định dạng và so khớp này phải được thống nhất với chủ dữ liệu trước khi viết pipeline.

### Bước 2 — Thu thập bằng chứng lineage từ nhiều nguồn

Kết hợp các nguồn phù hợp với hệ thống đang dùng:

- **Catalog/lineage:** quan hệ bảng–bảng, cột–cột, nhãn phân loại dữ liệu, chủ sở hữu và độ mới của metadata.
- **dbt:** `ref()`, `source()`, `manifest.json` và các khai báo model/test cung cấp phụ thuộc ở mức model. `manifest.json` không mặc nhiên là lineage cột đầy đủ.
- **Spark và hệ thống điều phối:** mã transform, cấu hình đọc/ghi, kế hoạch truy vấn có thể quan sát, các tác vụ Airflow/Dagster hoặc công cụ tương tự, lịch batch và luồng streaming.
- **Runtime và consumer:** lịch sử truy vấn, dashboard, notebook, công việc xuất dữ liệu, API, feature store, registry schema và sự kiện lineage được thu thập (ví dụ qua OpenLineage nếu hệ thống có tích hợp).

Chốt *thời điểm* chụp metadata. Một lineage graph được tạo tuần trước có thể không phản ánh job mới chạy hôm nay.

### Bước 3 — Lần theo consumer và kiểm tra cách sử dụng

Đi theo cạnh downstream đến hết chuỗi, nhưng với mỗi consumer phải trả lời: cột xuất hiện ở đâu, phụ thuộc kiểu/ý nghĩa nào, owner là ai, tần suất chạy bao nhiêu, có phụ thuộc tiếp ở ngoài catalog không?

Bảng ghi nhận cho ví dụ:

| Consumer | Cách dùng `customer_id` | Rủi ro cần kiểm tra | Kiểm chứng |
| --- | --- | --- | --- |
| `dim_customers` | Tạo khóa và kiểm tra duy nhất | Ép kiểu, null, trùng khóa | Build model; uniqueness, not-null, miền giá trị |
| `mart_revenue_by_segment` | Join với `fct_orders` | Không ghép được đơn hàng; sai doanh thu | Số dòng trước/sau, tỷ lệ unmatched, tổng doanh thu |
| Dashboard phân khúc | Đọc mart và bộ lọc | Chỉ tiêu hoặc bộ lọc mất giá trị | Chạy lại truy vấn/dashboard trọng yếu |
| `feature_customer_value` | Nhóm sự kiện theo khóa khách hàng | Mất nhóm hoặc lệch feature | Đối chiếu số feature theo khách hàng |
| Mô hình dự báo | Nhận feature từ pipeline | Phân phối feature thay đổi | Kiểm tra schema, missing rate và thống kê feature |

Nên lưu cả **owner, mức độ quan trọng, thời gian chạy, môi trường, bằng chứng mã/truy vấn và mức tin cậy**. Các nhánh không có owner hoặc không quan sát được không được xem là không có rủi ro.

### Bước 4 — Phân tầng rủi ro và quyết định có cần migration

Một cách đánh giá thực dụng:

- **Cao:** xóa/đổi tên cột đang dùng, đổi kiểu/ý nghĩa khóa hoặc metric, ảnh hưởng hệ thống phục vụ khách hàng, pipeline không thể chạy lại hoặc không có phương án quay lui.
- **Trung bình:** có consumer bị ảnh hưởng nhưng kiểm soát được, có kiểm thử và có thể chuyển đổi theo phiên bản hoặc chạy song song.
- **Thấp:** thay đổi đã chứng minh không ảnh hưởng consumer hiện hữu, có bằng chứng runtime/cấu hình và kiểm thử phù hợp.

Độ ưu tiên phải tăng nếu dữ liệu nhạy cảm, thiếu lineage, SLA chặt, số người tiêu thụ lớn hoặc lỗi khó phát hiện (ví dụ metric sai nhưng job vẫn xanh). Không dùng một con số điểm rủi ro tùy ý thay cho bằng chứng.

### Bước 5 — Dựng bản thử và kiểm chứng cả hành vi

Thử trong môi trường cô lập với dữ liệu đại diện cho trường hợp bình thường, null, khóa trùng, dữ liệu trễ và mã mới có ký tự chữ. Khi đang chuyển từ khóa số sang khóa chuỗi, có thể tạo cột mới để so sánh mà chưa phá contract cũ:

```sql
-- SQL minh họa; điều chỉnh kiểu VARCHAR và cú pháp theo engine.
SELECT
    customer_id,                              -- BIGINT hiện tại
    CAST(customer_id AS VARCHAR(64)) AS customer_id_v2,
    customer_name
FROM stg_customers;
```

Với tập dữ liệu chỉ có mã số, một truy vấn kiểm tra chuyển đổi cơ bản:

```sql
WITH candidate AS (
    SELECT
        customer_id,
        CAST(customer_id AS VARCHAR(64)) AS customer_id_v2
    FROM stg_customers
)
SELECT
    COUNT(*) AS total_rows,
    SUM(
        CASE WHEN customer_id IS NOT NULL
             AND customer_id_v2 IS NULL THEN 1 ELSE 0 END
    ) AS lost_ids,
    COUNT(DISTINCT customer_id) AS distinct_old_ids,
    COUNT(DISTINCT customer_id_v2) AS distinct_new_ids
FROM candidate;
```

Kỳ vọng `lost_ids = 0`, và số khóa phân biệt không giảm trong tập chuyển đổi được kiểm thử. Đây mới là **điều kiện cần**, không chứng minh đủ: cần thêm kiểm thử định dạng mã mới, tính duy nhất theo business key, va chạm sau chuẩn hóa và khả năng ghép với khóa của bảng fact.

Ví dụ kiểm tra tỷ lệ không ghép được sau khi dựng `dim_customers_v2` với khóa chuỗi:

```sql
SELECT
    COUNT(*) AS order_rows,
    SUM(CASE WHEN d.customer_id_v2 IS NULL THEN 1 ELSE 0 END)
        AS unmatched_order_rows
FROM fct_orders AS o
LEFT JOIN dim_customers_v2 AS d
    ON CAST(o.customer_id AS VARCHAR(64)) = d.customer_id_v2;
```

Trước khi tin vào `order_rows` hoặc doanh thu sau join, phải xác nhận `dim_customers_v2.customer_id_v2` **duy nhất**, để một đơn hàng không bị nhân bản thành nhiều dòng. So sánh cùng kỳ dữ liệu và cùng snapshot trước/sau; nếu nguồn vẫn phát sinh thay đổi trong khi đo, phải cố định mốc quan sát hoặc giải thích sai khác.

Kiểm thử nên phủ:

- **Build và contract:** biên dịch mô hình dbt, chạy job Spark, tương thích schema đọc/ghi, SQL của view và consumer quan trọng.
- **Chất lượng:** số dòng, khóa duy nhất, null, quan hệ tham chiếu, tổng metric, phân phối giá trị và bản ghi cập nhật muộn.
- **Vận hành:** thời gian chạy, khả năng chạy lại, watermark/incremental merge, schema evolution, SLA, chi phí đọc và quyền truy cập.
- **Đầu cuối:** tải dashboard, API, dữ liệu xuất và pipeline feature/ML thực tế; một job chuyển đổi thành công không thay được bước này.

### Bước 6 — Triển khai theo giai đoạn tương thích

Với thay đổi có khả năng phá vỡ contract như `BIGINT → VARCHAR`, nên dùng mô hình **expand → migrate → contract**:

1. **Expand:** thêm `customer_id_v2` kiểu chuỗi hoặc xuất bản view/bảng phiên bản `v2`. Giữ đường đọc cũ trong giai đoạn chuyển tiếp; ban đầu chỉ chuyển đổi mã số cũ mà không đưa mã chữ vào cột `BIGINT`.
2. **Migrate:** cập nhật lần lượt consumer và phép join sang `v2`; kiểm thử cả pipeline lẫn kết quả nghiệp vụ, ghi nhận xác nhận của owner. Khi tất cả consumer bắt buộc hỗ trợ chuỗi, mới cho phép mã chữ xuất hiện từ nguồn và bảo đảm chúng được truyền đúng qua các tầng.
3. **Contract:** sau khi hết thời hạn tương thích, kiểm tra không còn truy vấn dùng contract cũ, công bố ngừng hỗ trợ, rồi mới xóa cột/view cũ trong một thay đổi riêng có kiểm soát.

Ví dụ nếu mã nguồn tương lai là `"C-0241"`, **không** thể bảo đảm quay lui về `BIGINT` bằng ép kiểu. Phương án quay lui phải được thiết kế trước: duy trì consumer cũ chỉ đọc nhóm mã có biểu diễn số, tạm dừng phát sinh mã không tương thích khi có thể, hoặc dùng ánh xạ khóa được nghiệp vụ phê duyệt. Không dùng `CAST` mù để loại bỏ mã không đổi được.

Đối với streaming, cần đánh giá thêm cách producer/consumer phối hợp phiên bản schema, schema registry nếu có, checkpoint, stateful processing, replay và định dạng ghi trên lakehouse. Một thay đổi tương thích ở kho dữ liệu không mặc nhiên tương thích với consumer streaming đang chạy.

### Bước 7 — Theo dõi sau triển khai và chuẩn bị quay lui

Trong khoảng theo dõi đã thống nhất, quan sát cả tín hiệu lỗi và sai lệch âm thầm:

| Tín hiệu | Ví dụ điều kiện bất thường | Phản ứng |
| --- | --- | --- |
| Job và truy vấn | Build fail, exception ép kiểu, tăng retry | Dừng rollout, giữ tuyến dữ liệu tương thích |
| Chất lượng khóa | Tăng unmatched join, trùng hoặc null ngoài dự kiến | Kiểm tra bản ghi nguồn và logic chuẩn hóa |
| Chỉ tiêu nghiệp vụ | Doanh thu phân khúc lệch khỏi đối chiếu có lý do | So sánh snapshot, truy tìm nhánh lineage bị tác động |
| SLA/độ mới | Job kéo dài, dữ liệu chậm vào dashboard | Điều chỉnh lịch/tài nguyên hoặc trở về đường xử lý cũ |
| Consumer | Dashboard/API/feature pipeline lỗi hoặc thiếu dữ liệu | Chuyển lại contract cũ nếu còn tương thích, mở sự cố với owner |

Thiết lập ngưỡng chấp nhận **trước khi triển khai**, ví dụ `unmatched_order_rows = 0` đối với tập dữ liệu có ràng buộc mọi đơn đều phải có khách hàng, hoặc mức chênh doanh thu đã được business phê duyệt. Không mặc định mọi hệ thống đều có ngưỡng bằng 0. Cần lưu version mã nguồn, snapshot dữ liệu, artifact dbt, schema, kết quả kiểm thử và kế hoạch backfill để có thể tái hiện.

## 5. Cách đọc kết quả từ dbt, Spark và công cụ lineage

Không có một công cụ nào tự động trả lời toàn bộ câu hỏi ảnh hưởng:

- **dbt:** cấu trúc `ref()` và `source()` cho biết mô hình hạ nguồn, giúp chọn các model cần build/test. Chỉ từ `depends_on.nodes` không thể chắc chắn cột `customer_id` được dùng như thế nào; phải xem SQL đã biên dịch, macro và cách join. Các dashboard ngoài dbt thường cần kiểm tra riêng.
- **Spark:** xem DataFrame transform, SQL, schema đầu vào/đầu ra, cách xử lý null và cast; `explain` hỗ trợ hiểu truy vấn cụ thể nhưng không thay thế catalog liên hệ toàn hệ thống. Với stateful streaming, kiểm tra tương thích checkpoint và hành vi khởi động lại theo công nghệ đang dùng.
- **OpenLineage hoặc catalog tích hợp:** có thể cung cấp sự kiện job, input/output dataset và đôi khi thông tin cột tùy tích hợp và khả năng thu thập. Không mặc định tất cả nguồn dữ liệu, cột, truy vấn BI hay job ad hoc đều được ghi nhận.
- **Hệ điều phối/DataOps:** cho biết lịch chạy và thứ tự công việc; cạnh “A chạy trước B” chưa chắc là cạnh dữ liệu “B dùng A”. Cần phân biệt phụ thuộc điều phối với phụ thuộc dữ liệu khi chốt phạm vi tác động.

Một báo cáo đáng tin nên nêu **nguồn bằng chứng và phần chưa biết**: “lineage dbt cho thấy 4 model phụ thuộc, lịch sử truy vấn phát hiện thêm 2 dashboard, chưa xác minh consumer API” hữu ích hơn tuyên bố “chỉ có 4 consumer”.

## 6. Biểu mẫu quyết định thay đổi

Một *impact assessment* đủ để người khác review có thể gói trong bảng sau:

| Mục | Nội dung cần có |
| --- | --- |
| Thay đổi | Tài sản, cột/bảng, trước → sau, lý do nghiệp vụ, thời điểm áp dụng |
| Lineage | Upstream kiểm tra nguồn; downstream trực tiếp/gián tiếp; mức bảng/cột; bằng chứng và khoảng trống metadata |
| Hợp đồng | Kiểu, khóa, null, đơn vị, miền giá trị, tần suất, phân quyền, SLA |
| Consumer/owner | Tác vụ batch/stream, dbt/Spark, BI, API, ML, người xác nhận |
| Rủi ro | Khả năng lỗi kỹ thuật, sai dữ liệu, ảnh hưởng nghiệp vụ; mức độ và lý do |
| Thử nghiệm | Kiểm thử schema, số dòng, uniqueness, join, metric, SLA và kết quả đã chạy |
| Kế hoạch | Thứ tự expand/migrate/contract, thời gian chuyển tiếp, tiêu chí dừng, truyền thông |
| Giám sát/quay lui | Chỉ số, ngưỡng, người trực, snapshot, backfill, giới hạn rollback |
| Quyết định | Người phê duyệt, điều kiện triển khai, bằng chứng chưa hoàn tất |

**Điều kiện để phê duyệt:** tất cả consumer quan trọng đã được nhận diện hoặc rủi ro thiếu lineage được chấp nhận rõ; các giả định nghiệp vụ được xác nhận; kiểm thử bao phủ các lỗi có thể xảy ra; có cách khôi phục phù hợp với khả năng tương thích thực tế. Nếu chỉ xác minh được ảnh hưởng mức bảng, ghi rõ độ bất định thay vì tuyên bố an toàn ở mức cột.

## 7. Bài tập tự kiểm tra

Một nhóm định đổi cột `amount` của `stg_payments` từ `DECIMAL(18,2)` (đơn vị **đồng**) sang `BIGINT` (đơn vị **xu**) mà vẫn giữ tên `amount`. Lineage ghi nhận:

```text
raw.payment_events → stg_payments → fct_payments
                                        ├→ mart_daily_revenue → dashboard tài chính
                                        └→ feature_risk_30d → mô hình phát hiện rủi ro
```

`fct_payments` dùng `amount` để tính `net_amount`; dashboard cộng `net_amount` theo ngày; `feature_risk_30d` tính trung bình giá trị thanh toán. Nhóm đề xuất chỉ kiểm tra SQL compile thành công rồi đổi cột trực tiếp.

**Yêu cầu:**

1. Kể các consumer trực tiếp/gián tiếp cần kiểm tra và nêu vì sao đổi kiểu số vẫn nguy hiểm.
2. Đề xuất ít nhất ba phép đối chiếu dữ liệu, bao gồm phép kiểm tra đơn vị và một consumer đầu cuối.
3. Nêu phương án chuyển đổi tương thích và một điều kiện buộc dừng rollout.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- `fct_payments` là consumer trực tiếp; mart, dashboard, feature và mô hình là downstream gián tiếp. `raw.payment_events` cần kiểm tra để xác minh đơn vị và lịch sử phát sinh, nhưng không phải downstream.
- Nguy cơ lớn nhất là **đổi ngữ nghĩa cùng tên cột**: ví dụ `120000` đồng thành `12000000` xu nếu quy ước 100 xu = 1 đồng; mọi phép tổng hợp có thể tăng 100 lần mà SQL vẫn chạy. Đồng thời kiểm tra cách làm tròn, overflow, null và kết quả mô hình ML. Quy ước 100 xu = 1 đồng chỉ là giả định của bài tập, cần được ghi trong contract; không áp dụng máy móc cho đơn vị tiền tệ khác.
- Đối chiếu số dòng/khóa giữa hai phiên bản, thử phép quy đổi trên cùng các giao dịch, so sánh tổng doanh thu đã chuẩn hóa cùng đơn vị và kết quả truy vấn dashboard; kiểm tra phân phối `feature_risk_30d` trước/sau.
- Xuất bản `amount_v2` và đơn vị công khai, chuyển consumer theo phiên bản, rồi mới loại bỏ contract cũ. Dừng rollout nếu dashboard chênh số liệu vượt ngưỡng đã duyệt, có chuyển đổi tràn số hoặc consumer quan trọng chưa xác nhận.

</details>

## 8. Ghi nhớ khi vận hành thực tế

- Lineage cho biết **nơi cần điều tra**; kiểm chứng mã, dữ liệu và hành vi consumer mới cho biết **ảnh hưởng thực sự**.
- Đổi tên, kiểu, khóa và **ý nghĩa** có thể nguy hiểm như nhau. Lỗi nguy hiểm nhất đôi khi là chỉ tiêu sai nhưng pipeline vẫn thành công.
- Luôn lần theo downstream **đến consumer cuối**, đồng thời xem upstream để hiểu nguồn gốc và quy tắc dữ liệu.
- Kết quả phân tích phải nêu phần metadata chưa bao phủ, người sở hữu, bằng chứng kiểm thử, phương án phát hành và giới hạn quay lui.
- Với thay đổi phá vỡ contract, dùng phiên bản chuyển tiếp và loại bỏ phiên bản cũ khi đã có bằng chứng consumer chuyển xong.