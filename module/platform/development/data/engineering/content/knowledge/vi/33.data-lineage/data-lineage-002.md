# Phân biệt lineage cấp dataset, cột và lần thực thi

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **dataset lineage**, **column lineage** và **run lineage** bằng cùng một pipeline dữ liệu.
- Xác định đúng mức lineage cần dùng khi phân tích tác động thay đổi, truy lỗi số liệu và kiểm toán dữ liệu.
- Phân biệt **cột tạo ra giá trị** với **cột ảnh hưởng đến việc lọc, ghép hoặc nhóm dữ liệu**.
- Hiểu vì sao một đồ thị phụ thuộc được định nghĩa trong mã nguồn chưa đủ để chứng minh điều gì đã xảy ra ở một lần chạy thực tế.
- Đề xuất metadata tối thiểu để theo dõi lineage trong kho dữ liệu hoặc lakehouse vận hành bằng dbt, Spark và công cụ điều phối.

Trong phạm vi **DATA_ENGINEERING**, lineage kết nối việc thiết kế kho dữ liệu/lakehouse với các luồng thu thập, biến đổi theo lô hoặc thời gian thực, kiểm tra chất lượng, theo dõi nguồn gốc và vận hành DataOps. Lineage trả lời câu hỏi: **dữ liệu từ đâu đến, đã qua phép biến đổi nào, và kết quả nào thực sự được tạo ra?**

## 1. Ba góc nhìn về cùng một luồng dữ liệu

Giả sử một pipeline tạo bảng doanh thu theo ngày và khu vực từ hai bảng nguồn:

- `raw.orders`: đơn hàng, gồm `order_id`, `customer_id`, `ordered_at`, `quantity`, `unit_price`, `order_status`.
- `raw.customers`: thông tin khách hàng, gồm `customer_id`, `region`.
- `mart.daily_region_revenue`: kết quả, gồm `order_date`, `region`, `revenue`, `order_count`.

Một job tên `build_daily_region_revenue` đọc hai nguồn, lấy đơn có trạng thái `COMPLETED`, ghép khu vực khách hàng và tổng hợp theo ngày. Giả định `raw.customers.customer_id` là duy nhất; `ordered_at` đã được chuẩn hóa về cùng múi giờ trước khi lấy ngày. Ví dụ SQL dưới đây mô tả phép biến đổi; hệ thống điều phối chịu trách nhiệm ghi kết quả vào phân vùng tương ứng của bảng đích.

~~~sql
SELECT
    CAST(o.ordered_at AS DATE) AS order_date,
    COALESCE(c.region, 'UNKNOWN') AS region,
    SUM(o.quantity * o.unit_price) AS revenue,
    COUNT(DISTINCT o.order_id) AS order_count
FROM raw.orders AS o
LEFT JOIN raw.customers AS c
    ON o.customer_id = c.customer_id
WHERE o.order_status = 'COMPLETED'
  AND CAST(o.ordered_at AS DATE) = :biz_date
GROUP BY
    CAST(o.ordered_at AS DATE),
    COALESCE(c.region, 'UNKNOWN');
~~~

`:biz_date` tượng trưng cho tham số ngày nghiệp vụ do job truyền vào; cú pháp gắn tham số cụ thể phụ thuộc hệ quản trị dữ liệu.

Từ phép biến đổi này có thể mô tả ba góc nhìn:

| Góc nhìn | Đối tượng quan sát | Câu hỏi chính |
| --- | --- | --- |
| **Dataset lineage** (cấp tập dữ liệu) | Bảng, view, topic, file hoặc tập dữ liệu logic và mối phụ thuộc giữa chúng | `mart.daily_region_revenue` phụ thuộc những dataset nào? |
| **Column lineage** (cấp cột) | Cột đầu ra, cột nguồn và biểu thức hoặc điều kiện liên quan | Giá trị `revenue` được tính từ những cột nào? |
| **Run lineage** (cấp lần thực thi) | Một lần chạy cụ thể của job, đầu vào/đầu ra được quan sát, phiên bản dữ liệu, thời điểm và trạng thái | Lần chạy tạo phân vùng ngày 15/12 đã đọc những phiên bản nguồn nào? |

**Điểm mấu chốt:** cấp dataset và cấp cột thể hiện **độ chi tiết của phụ thuộc**; cấp lần thực thi bổ sung **ngữ cảnh thời gian và sự kiện thực tế**. Chúng không phải ba đồ thị loại trừ nhau. Một lần chạy có thể ghi nhận cả dataset lineage lẫn column lineage.

## 2. Dataset lineage: dataset nào phụ thuộc dataset nào?

Ở cấp dataset, đồ thị lineage của ví dụ có dạng:

~~~mermaid
flowchart LR
    O["raw.orders"] --> J["Job: build_daily_region_revenue"]
    C["raw.customers"] --> J
    J --> M["mart.daily_region_revenue"]
~~~

Có thể rút gọn thành hai quan hệ phụ thuộc:

- `raw.orders → mart.daily_region_revenue`.
- `raw.customers → mart.daily_region_revenue`.

Một cạnh trong đồ thị nói rằng **dữ liệu ở đích có quan hệ phụ thuộc với nguồn** thông qua job hoặc phép biến đổi. Nếu bảng `raw.orders` đổi schema, đồ thị giúp liệt kê các bảng hạ nguồn cần kiểm tra. Nếu bảng `mart.daily_region_revenue` có sai lệch, đồ thị giúp khoanh vùng các nguồn và job ở thượng nguồn.

Dataset lineage đặc biệt hữu ích khi:

1. **Phân tích tác động sơ bộ:** liệt kê bảng, dashboard hoặc dịch vụ có khả năng bị ảnh hưởng khi một dataset thay đổi.
2. **Điều tra sự cố:** lần ngược chuỗi phụ thuộc từ bảng báo cáo đến nguồn.
3. **Quản lý kiến trúc:** phát hiện nhánh biến đổi dài, luồng dữ liệu không còn người sử dụng và thành phần phụ thuộc tập trung.
4. **Quản trị dữ liệu:** nhận diện các hệ thống đang tiêu thụ một nguồn có giới hạn truy cập hoặc yêu cầu lưu giữ riêng.

Tuy nhiên, **biết hai bảng có cạnh nối không có nghĩa là mọi cột ở bảng đích đều phụ thuộc mọi cột ở bảng nguồn**. Đồ thị trên cũng chưa xác nhận một lần chạy vào ngày cụ thể đã thành công hay đã đọc phiên bản nguồn nào.

Dataset có thể là bảng logic, phân vùng, file vật lý hoặc topic streaming. Khi so sánh các đồ thị, cần thống nhất định danh và cấp độ: chẳng hạn `raw.orders` (bảng logic) khác `raw.orders/partition=2026-12-15` (một phân vùng cụ thể). Nếu công cụ chỉ quản lý bảng logic, không thể tự suy ra rằng tất cả các phân vùng đều đã được đọc trong mọi lần chạy.

## 3. Column lineage: cột đầu ra hình thành như thế nào?

Column lineage mô tả quan hệ giữa **cột đầu ra** và **cột đầu vào**, thường kèm biểu thức biến đổi. Với SQL trên:

| Cột đích | Cột nguồn tạo giá trị trực tiếp | Phép biến đổi |
| --- | --- | --- |
| `mart.daily_region_revenue.order_date` | `raw.orders.ordered_at` | `CAST(... AS DATE)` |
| `mart.daily_region_revenue.region` | `raw.customers.region` | `COALESCE(region, 'UNKNOWN')` |
| `mart.daily_region_revenue.revenue` | `raw.orders.quantity`, `raw.orders.unit_price` | `SUM(quantity * unit_price)` |
| `mart.daily_region_revenue.order_count` | `raw.orders.order_id` | `COUNT(DISTINCT order_id)` |

Cách đọc một quan hệ: `revenue ← quantity, unit_price` nghĩa là giá trị doanh thu được **tính trực tiếp** từ hai cột của `raw.orders`. Nếu đổi kiểu dữ liệu hoặc ý nghĩa nghiệp vụ của `unit_price`, đây là cột đích cần xem xét đầu tiên.

### 3.1. Không bỏ sót phụ thuộc gián tiếp

Chỉ liệt kê các cột trong biểu thức `SELECT` có thể gây hiểu nhầm. Một cột cũng có thể ảnh hưởng kết quả qua `WHERE`, `JOIN`, `GROUP BY` hoặc điều kiện nhánh.

| Loại ảnh hưởng | Minh họa | Ý nghĩa |
| --- | --- | --- |
| **Dẫn xuất giá trị** | `quantity` và `unit_price` tạo `revenue` | Thay đổi giá trị nguồn có thể thay đổi phép tính |
| **Lọc bản ghi** | `order_status = 'COMPLETED'` | Quyết định đơn hàng nào được đưa vào tổng hợp |
| **Ghép bản ghi** | `orders.customer_id = customers.customer_id` | Quyết định khách hàng/khu vực được nối với đơn hàng |
| **Nhóm dữ liệu** | `GROUP BY region, order_date` | Quyết định doanh thu được cộng vào nhóm nào |
| **Giá trị mặc định** | `COALESCE(region, 'UNKNOWN')` | Một số giá trị đầu ra đến từ hằng số, không đến từ cột nguồn |

Ví dụ, `raw.customers.region` **không trực tiếp tham gia phép nhân tính doanh thu**, nhưng thay đổi `region` có thể khiến doanh thu chuyển từ nhóm khu vực này sang nhóm khác. Tương tự, `raw.orders.order_status` không xuất hiện ở cột kết quả mà vẫn tác động đến tổng doanh thu qua điều kiện lọc.

Vì vậy, khi một catalog báo “column lineage”, cần kiểm tra nó hỗ trợ những loại phụ thuộc nào: chỉ **value lineage** (nguồn dùng tạo giá trị), hay còn mô hình hóa **filter/join/grouping dependencies** (nguồn chi phối việc xuất hiện hoặc phân nhóm bản ghi). Không nên khẳng định một cột “không ảnh hưởng” chỉ vì nó không có cạnh dẫn xuất trực tiếp.

### 3.2. Độ chi tiết và giới hạn

- Một cột đích có thể phụ thuộc nhiều cột nguồn: `revenue` có hai đầu vào trực tiếp; `COALESCE` hoặc `CASE` có thể có nhiều nhánh.
- Cột đích có thể mang hằng số, biến tham số hoặc giá trị sinh ra lúc chạy; không phải mọi giá trị đều truy ngược được đến cột nguồn.
- `SELECT *`, SQL tạo động, UDF, thao tác Spark phức tạp hoặc dữ liệu xử lý bên ngoài hệ thống có thể làm bộ phân tích SQL không nhận diện đầy đủ phụ thuộc.
- Column lineage không mặc nhiên là **row-level lineage**: biết `revenue` phụ thuộc `quantity` và `unit_price` không cho biết chính xác các dòng đơn hàng nào đã góp vào một ô kết quả, nếu thiếu thông tin lọc, phiên bản dữ liệu và khả năng truy vấn lại tập bản ghi.

Các trường hợp không thể xác định chính xác cần được đánh dấu **chưa biết/chưa thu thập**, không tự coi là “không có phụ thuộc”.

## 4. Run lineage: lần chạy nào đã tạo ra kết quả nào?

Định nghĩa job và đồ thị phụ thuộc cho biết pipeline **được thiết kế để làm gì**. Run lineage ghi nhận pipeline **đã thực thi như thế nào** ở một thời điểm cụ thể.

Một job `build_daily_region_revenue` có thể chạy hằng ngày, chạy lại khi sửa dữ liệu nguồn, hoặc được retry sau lỗi. Mỗi lần thực thi cần có định danh riêng; nhiều lần chạy có thể dùng cùng định nghĩa job nhưng đọc dữ liệu, tham số và phiên bản nguồn khác nhau.

Ví dụ bản ghi sau **hoàn toàn giả định** minh họa một lần chạy thành công:

~~~json
{
  "job": "build_daily_region_revenue",
  "run_id": "run-20261216-0105-attempt2",
  "attempt": 2,
  "status": "SUCCEEDED",
  "started_at": "2026-12-16T01:05:00+07:00",
  "ended_at": "2026-12-16T01:07:20+07:00",
  "parameters": {
    "biz_date": "2026-12-15"
  },
  "inputs": [
    {
      "dataset": "raw.orders",
      "snapshot": "orders-v129"
    },
    {
      "dataset": "raw.customers",
      "snapshot": "customers-v45"
    }
  ],
  "outputs": [
    {
      "dataset": "mart.daily_region_revenue",
      "partition": "order_date=2026-12-15",
      "snapshot": "revenue-v78"
    }
  ],
  "metrics": {
    "input_rows": 150000,
    "output_rows": 23
  }
}
~~~

Các ID, thời điểm, phiên bản và số dòng ở đây là **dữ liệu ví dụ**, không phải số liệu hệ thống thật. Trường `snapshot` chỉ có thể điền chính xác khi nguồn/đích cung cấp phiên bản hoặc ảnh chụp dữ liệu có thể kiểm chứng. Nếu chỉ biết tên bảng mà không biết phiên bản đã đọc, phải ghi nhận mức truy vết tương ứng.

Bản ghi này cho phép trả lời:

- **Ai/chương trình nào thực thi?** Job `build_daily_region_revenue`, với `run_id` riêng.
- **Chạy khi nào và kết quả ra sao?** Thời điểm bắt đầu/kết thúc, trạng thái `SUCCEEDED`.
- **Xử lý phạm vi nào?** Tham số `biz_date` và phân vùng đích `order_date=2026-12-15`.
- **Đã đọc/ghi dữ liệu nào?** Hai snapshot nguồn và một snapshot đích, nếu hệ thống thực sự thu thập được chúng.
- **Có dấu hiệu bất thường nào?** Số bản ghi đọc/ghi có thể so với các lần chạy trước hoặc kỳ vọng chất lượng dữ liệu.

### 4.1. Retry, chạy lại và tính tái lập

Giả sử lần chạy `attempt1` lỗi trước khi ghi kết quả, sau đó `attempt2` thành công. Cả hai lần chạy đều thuộc cùng job nhưng **không phải cùng sự kiện**. Khi truy vết bảng đích, cần xác định lần chạy nào thật sự commit dữ liệu, không lấy kết quả của một lần thất bại làm nguồn gốc của bảng đang được sử dụng.

Nếu nguồn thay đổi giữa hai lần thử, `attempt2` có thể đọc snapshot khác `attempt1`. Để có khả năng tái lập và điều tra sự cố, hệ thống thường cần thêm:

- Định danh job/run/attempt, mã phiên bản code hoặc phiên bản mô hình biến đổi.
- Tham số, khoảng thời gian dữ liệu, môi trường, thời điểm chạy và trạng thái kết thúc.
- Dataset/partition **thực sự được đọc và ghi**, snapshot/commit ID khi có thể lấy được.
- Liên kết tới log, lỗi, kiểm tra chất lượng, thống kê đầu vào/đầu ra và việc commit/rollback.

Một trạng thái `SUCCEEDED` chỉ cho biết job kết thúc theo tiêu chí của hệ thống vận hành; **nó không tự chứng minh kết quả đúng về mặt nghiệp vụ**. Chẳng hạn, nếu giá nguồn sai nhưng phép biến đổi chạy không lỗi, run vẫn có thể thành công trong khi `revenue` sai. Vì vậy cần kết hợp lineage với kiểm tra chất lượng dữ liệu.

### 4.2. Với pipeline streaming

Trong batch, một run thường tương ứng một phiên xử lý hoặc một khoảng dữ liệu. Với streaming, job có thể chạy liên tục, nên ngữ cảnh thực thi có thể dùng thêm checkpoint, offset đầu/cuối, micro-batch ID, watermark và thời điểm commit. Không nên ép mọi sự kiện streaming vào mô hình “mỗi ngày có đúng một run” nếu hệ thống không vận hành như vậy.

## 5. Kết hợp ba góc nhìn khi điều tra sự cố

Giả sử báo cáo cho ngày `2026-12-15` có tổng doanh thu bất thường.

**Bước 1 — Dataset lineage: khoanh vùng nguồn.** Từ `mart.daily_region_revenue`, lần ngược đồ thị thấy `raw.orders`, `raw.customers` và job `build_daily_region_revenue`. Đây là phạm vi ban đầu cần điều tra.

**Bước 2 — Column lineage: thu hẹp nguyên nhân.** Vì cột sai là `revenue`, kiểm tra `quantity` và `unit_price` (dẫn xuất trực tiếp); đồng thời xem `order_status`, điều kiện ngày, khóa ghép và `region` (ảnh hưởng lọc/ghép/nhóm). Các cột không liên quan được hạ ưu tiên, nhưng không loại trừ tùy tiện khi metadata chưa đầy đủ.

**Bước 3 — Run lineage: đối chiếu bằng chứng thực thi.** Tìm run đã ghi phân vùng `order_date=2026-12-15`, kiểm tra `run_id`, trạng thái commit, snapshot nguồn, tham số, phiên bản code, số dòng và kết quả data-quality. So sánh với run trước hoặc run chạy lại để xác định thời điểm thay đổi phát sinh.

Một chuỗi phụ thuộc có thể hợp lệ ở cấp dataset nhưng vẫn sinh kết quả khác vì **tham số khác, dữ liệu nguồn đã cập nhật, logic đổi phiên bản hoặc lần chạy thất bại/ghi một phần**. Ngược lại, có đủ log run nhưng thiếu column lineage sẽ khó xác định cột nguồn nào cần kiểm tra.

## 6. Chọn mức lineage theo câu hỏi nghiệp vụ

| Câu hỏi | Mức nên bắt đầu | Lý do |
| --- | --- | --- |
| Thay bảng nguồn `raw.orders` có thể ảnh hưởng những bảng báo cáo nào? | **Dataset** | Duyệt các dataset hạ nguồn và job liên quan |
| Đổi kiểu dữ liệu của `unit_price` ảnh hưởng cột kết quả nào? | **Column** | Truy các phép biến đổi sử dụng `unit_price` |
| Khu vực khách hàng đổi thì doanh thu theo vùng có đổi không? | **Column**, gồm quan hệ `GROUP BY` và `JOIN` | `region` chi phối cách phân nhóm dù không trực tiếp làm toán |
| Ai tạo phân vùng ngày `2026-12-15`, từ snapshot nào? | **Run** | Cần dấu vết thực thi, tham số, phiên bản và commit |
| Vì sao số liệu thay đổi sau khi chạy lại pipeline? | **Run + Column** | So sánh nguồn, code, tham số và phép biến đổi giữa các run |
| Một dữ liệu nhạy cảm có thể đi tới những đầu ra nào? | **Dataset + Column** | Cần lần theo luồng và phép biến đổi liên quan, kèm đánh giá độ đầy đủ metadata |

**Quy tắc chọn nhanh:** hỏi “**bảng nào?**” thì khởi đầu ở dataset; hỏi “**cột nào, tính ra sao?**” thì xuống column; hỏi “**lần chạy nào, dùng dữ liệu nào?**” thì tra run. Với sự cố sản xuất, thường cần kết hợp cả ba.

## 7. Thu thập lineage trong thực tế Data Engineering

Một hệ thống lineage hữu ích cần phân biệt **phụ thuộc suy ra từ định nghĩa** với **sự kiện được ghi nhận lúc chạy**.

| Nguồn metadata | Có thể cung cấp | Cần lưu ý |
| --- | --- | --- |
| SQL, mô hình dbt, DAG điều phối | Danh sách nguồn/đích, logic biến đổi, quan hệ mô hình | Thường mô tả thiết kế; chưa xác minh một run đã đọc hay ghi dữ liệu nào |
| Phân tích SQL/query plan của warehouse hoặc Spark | Nguồn/đích và có thể cả quan hệ cấp cột | Độ phủ phụ thuộc cách phân tích, UDF, SQL động và các thao tác không được hỗ trợ |
| Hook/sự kiện lúc thực thi, chẳng hạn tích hợp OpenLineage | ID job/run, trạng thái, dataset đầu vào/đầu ra, metadata sự kiện | Chỉ chính xác tới mức hệ thống instrument và metadata được phát ra |
| Catalog, log, data-quality, phiên bản bảng lakehouse | Ngữ cảnh quản trị, bằng chứng thực thi và khả năng đối chiếu dữ liệu | Cần ghép đúng định danh dataset/run, phiên bản và thời điểm |

**Gợi ý triển khai:**

1. Quy ước định danh dataset nhất quán (namespace, tên logic, môi trường) và định danh job ổn định.
2. Đăng ký quan hệ dataset từ DAG/mô hình/SQL; xác định rõ quan hệ được **khai báo** hay đã **quan sát**.
3. Thu thập column lineage kèm biểu thức và, nếu có thể, phân biệt phụ thuộc trực tiếp với điều kiện lọc/ghép/nhóm.
4. Phát sự kiện mỗi lần thực thi với `run_id` riêng, phạm vi dữ liệu, trạng thái, nguồn/đích quan sát được và phiên bản khi khả dụng.
5. Đối chiếu catalog với log và data-quality; cảnh báo thiếu cạnh, ID không khớp, nguồn không truy vết được hoặc run ghi kết quả không có thông tin commit.

Không phải công cụ nào cũng cung cấp đầy đủ ba góc nhìn. Ví dụ, một DAG đẹp trong giao diện điều phối có thể chỉ cho biết thứ tự tác vụ, trong khi người vận hành vẫn chưa biết cột `revenue` đến từ đâu. Tương tự, dòng log “job completed” không đủ để chứng minh chính xác phiên bản dữ liệu nào đã được xử lý.

### Những sai lầm cần tránh

- **Đồng nhất phụ thuộc tĩnh với thực thi thực tế:** tồn tại cạnh `A → B` không chứng minh run hôm nay đã đọc phiên bản mới nhất của `A`.
- **Từ column lineage suy ra toàn bộ dữ liệu bản ghi:** quan hệ cột không tự xác định các hàng nguồn tạo ra mỗi hàng đích.
- **Chỉ vẽ các cột ở `SELECT`:** bỏ sót `WHERE`, `JOIN`, `GROUP BY` có thể dẫn tới đánh giá thiếu tác động.
- **Gộp retry và backfill vào một sự kiện:** mất khả năng biết run nào đã commit dữ liệu nào.
- **Coi metadata thiếu là không có phụ thuộc:** đồ thị lineage thiếu cạnh cần được gắn mức độ tin cậy/độ phủ.
- **Coi lineage thay thế kiểm thử dữ liệu:** lineage cho biết đường đi và bối cảnh, còn tính đúng cần được kiểm tra bằng quy tắc chất lượng và đối chiếu nghiệp vụ.

## 8. Bài tập tự kiểm tra

**Tình huống A.** Nhóm dữ liệu đổi cách tính `unit_price` ở `raw.orders`. Hãy nêu một tác động có thể nhận ra bằng dataset lineage và một kết luận cụ thể hơn bằng column lineage.

**Tình huống B.** `raw.customers.region` được chỉnh từ `North` sang `Central` cho một khách hàng. Tại sao `revenue` theo khu vực có thể thay đổi mặc dù biểu thức `SUM(quantity * unit_price)` không chứa `region`?

**Tình huống C.** Hai lần chạy cùng job và cùng `biz_date` cho tổng doanh thu khác nhau. Cần thu thập thêm thông tin gì trước khi kết luận lỗi ở phép tính?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Cấp dataset cho biết `mart.daily_region_revenue` có quan hệ phụ thuộc với `raw.orders`; cấp cột chỉ rõ `revenue` dùng `unit_price` trực tiếp, trong khi `order_date` không trực tiếp tính từ cột này.
- **B:** `region` là khóa phân nhóm. Giá trị thay đổi có thể chuyển đơn hàng sang nhóm khác; tổng theo từng khu vực thay đổi dù doanh thu của đơn hàng không đổi.
- **C:** So sánh `run_id`/attempt, snapshot hoặc phiên bản nguồn, phiên bản code, tham số, phân vùng đích, điều kiện lọc/ghép, thời điểm commit, số bản ghi và kết quả kiểm tra chất lượng. Không thể quy lỗi cho phép `SUM` chỉ từ chênh lệch tổng.

</details>

**Ghi nhớ:** Dataset lineage cho biết **dữ liệu kết nối với nhau ở đâu**; column lineage cho biết **cột và phép biến đổi nào tạo hoặc chi phối kết quả**; run lineage cho biết **điều gì đã diễn ra trong một lần chạy cụ thể**. Ghép ba thông tin này mới hỗ trợ truy vết sự cố và phân tích tác động một cách có căn cứ.

