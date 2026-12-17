# Truy nguyên lỗi chất lượng và tìm các sản phẩm bị ảnh hưởng

Một cảnh báo **doanh thu ròng bất thường** trong kho dữ liệu thường chỉ cho biết *nơi phát hiện vấn đề*, chưa cho biết *vấn đề bắt đầu ở đâu* và *đã lan tới đâu*. Trong Data Engineering, cần kết hợp **data lineage (nguồn gốc và luồng phụ thuộc dữ liệu)** với bằng chứng về lần chạy, phân vùng và phép biến đổi để đưa ra hai kết luận riêng:

1. **Root-cause tracing – truy nguyên nguyên nhân:** lần ngược các nguồn và phép biến đổi để tìm **điểm đầu tiên dữ liệu trở nên sai** hoặc không đáp ứng hợp đồng dữ liệu.
2. **Impact analysis – phân tích phạm vi ảnh hưởng:** đi xuôi từ tài sản hoặc cột lỗi tới các đầu ra phụ thuộc, rồi xác minh tài sản nào **đã tiêu thụ dữ liệu lỗi**, tài sản nào **có nguy cơ** và tài sản nào **không bị ảnh hưởng**.

Đây là kỹ năng của module **DATA_ENGINEERING**: thiết kế kho dữ liệu và lakehouse, xây dựng luồng batch/streaming, xử lý bằng Spark và dbt, điều phối tác vụ, kiểm soát chất lượng, theo dõi nguồn gốc dữ liệu và vận hành theo DataOps. Lineage giúp nhóm vận hành ưu tiên khôi phục những sản phẩm dữ liệu quan trọng thay vì kiểm tra ngẫu nhiên từng bảng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **upstream** với **downstream**, lineage ở mức bảng/cột với lineage ở mức lần chạy/phân vùng, và **có quan hệ phụ thuộc** với **đã thực sự bị ảnh hưởng**.
- Truy tìm lỗi từ cảnh báo tại bảng gold hoặc dashboard về dữ liệu nguồn, phép biến đổi và lần chạy gây lỗi.
- Dùng đồ thị lineage để lập danh sách ứng viên bị ảnh hưởng, sau đó thu hẹp bằng **cột**, **khoảng thời gian**, **phiên bản**, **điều kiện lọc** và **lịch thực thi**.
- Xác định hành động cô lập, sửa lỗi, chạy bù và xác minh lại theo nhóm trách nhiệm trong vận hành dữ liệu.
- Đề xuất metadata, nhật ký chạy và kiểm thử đủ để thực hiện điều tra có bằng chứng.

## 2. Hiểu đúng data lineage trong điều tra sự cố

**Data lineage** mô tả dữ liệu đến từ nguồn nào, đi qua phép biến đổi nào và tạo ra đầu ra nào. Có thể xem lineage là một **đồ thị có hướng**:

- **Nút (node):** hệ thống nguồn, bảng, view, cột, model dbt, job Spark, topic streaming, data product hoặc dashboard.
- **Cạnh (edge):** quan hệ đọc/ghi hoặc phụ thuộc biến đổi từ một nút sang nút khác.
- **Thuộc tính:** cách biến đổi, khóa join, cột được dùng, môi trường, phiên bản mã, lần chạy, cửa sổ dữ liệu, thời điểm xử lý và nguồn ghi nhận lineage.

Ví dụ, bảng gold dùng cột **refund_amount_usd** từ silver để tính doanh thu. Lỗi ở cột này có thể làm sai **net_revenue_usd**, nhưng thường không làm sai một bảng khác chỉ đếm đơn hàng và không dùng số tiền hoàn.

### 2.1. Chiều truy nguyên và chiều tìm tác động

| Hướng | Xuất phát từ | Câu hỏi | Ví dụ |
|---|---|---|---|
| **Upstream traversal** | Nơi phát hiện lỗi, ngược chiều lineage | Những nguồn và bước xử lý nào có thể tạo giá trị sai? | Dashboard → mart → dbt gold → Spark silver → raw |
| **Downstream traversal** | Nơi nghi ngờ/xác nhận phát sinh lỗi, cùng chiều lineage | Những sản phẩm nào phụ thuộc đầu ra sai? | Spark silver → dbt gold → mart → dashboard |
| **Column-level tracing** | Cột hoặc biểu thức nghi vấn | Cột đích nào thực sự sử dụng cột nguồn lỗi? | refund_amount_usd → net_revenue_usd |
| **Run/partition tracing** | Lần chạy và lát dữ liệu | Đầu ra nào đã đọc **phiên bản/phân vùng lỗi**? | Lô ngày 14/12 đã được gold dùng lúc 02:30 chưa? |

**Quan trọng:** một cạnh lineage từ A đến B chỉ chứng minh **B có thể phụ thuộc A**. Để kết luận B đã sai, còn phải biết B có đọc đúng cột, bản ghi, phiên bản, khoảng thời gian và lần xuất bản bị lỗi hay không.

### 2.2. Các mức lineage và giới hạn

| Mức | Thông tin nhận được | Giới hạn khi điều tra |
|---|---|---|
| Hệ thống/dataset | Warehouse, lakehouse, topic hoặc bảng nào kết nối | Quá rộng để biết cột nào tác động |
| Bảng/model | Model nào đọc và tạo ra bảng nào | Có thể đánh dấu cả nhánh dù chỉ một cột sai |
| Cột/biểu thức | Cột đích suy ra từ những cột nguồn nào | Khó phân tích SQL động, UDF hoặc logic runtime |
| Lần chạy (**run lineage**) | Job cụ thể đọc/ghi dữ liệu nào, lúc nào | Cần log và metadata thực thi đáng tin cậy |
| Phân vùng/phiên bản/bản ghi | Snapshot, batch ID, offset, phạm vi sự kiện được đọc/ghi | Có thể tốn chi phí; không phải nền tảng nào hỗ trợ tới mức bản ghi |

Lineage tĩnh từ mã SQL/dbt phản ánh **quan hệ có thể xảy ra**. Lineage thực thi cho biết **quan hệ thực sự xảy ra trong một lần chạy**. Kết luận đầy đủ thường phải kết hợp cả hai và nêu rõ nơi thiếu thông tin.

## 3. Tình huống xuyên suốt: lỗi chuyển đổi đơn vị hoàn tiền

Giả sử lakehouse có luồng dữ liệu cho báo cáo kinh doanh. Hệ thống thanh toán phát sự kiện hoàn tiền ở đơn vị **cent**, trong khi silver và gold biểu diễn tiền bằng **USD**. Theo quy ước của bài tập: **100 cent = 1 USD**; mọi bản ghi trong ví dụ đều có currency USD.

Tại **09:00 ngày 15/12/2026** theo múi giờ **Asia/Ho_Chi_Minh**, nhóm BI phát hiện báo cáo doanh thu ròng của **ngày nghiệp vụ 14/12/2026** âm bất thường. Dữ kiện dưới đây hoàn toàn **giả định để học tập**.

| Thông tin | Dữ kiện |
|---|---|
| Nguồn | **raw.payment_refunds**, cột **refund_amount_cents** |
| Bước chuẩn hóa | Job Spark **normalize_refunds** ghi **silver.refunds_normalized.amount_usd** |
| Lỗi | Phiên bản mới của job bỏ phép chia **refund_amount_cents / 100** |
| Lô xử lý | Sự kiện ngày **14/12/2026**, chạy lúc **02:10 ngày 15/12/2026** |
| Quy mô | **120** bản ghi hoàn tiền trong lô lỗi |
| Bản ghi mẫu | **RF-42**: nguồn **1250 cent**, kỳ vọng **12,50 USD**, thực tế silver **1250,00 USD** |
| Tính toán downstream | **net_revenue_usd = gross_revenue_usd − refund_amount_usd** |
| Phát hiện | Chỉ số doanh thu ròng ngày **14/12** vượt ngưỡng kiểm tra nghiệp vụ |

~~~mermaid
flowchart LR
    R["raw.payment_refunds<br/>refund_amount_cents"] --> S["Spark: normalize_refunds"]
    S --> N["silver.refunds_normalized<br/>amount_usd"]
    O["silver.orders_normalized"] --> G["dbt: gold.revenue_daily"]
    N --> G
    G --> M["mart.finance_overview"]
    M --> D["BI: Revenue Overview"]
    N --> F["features.customer_refund_ratio_30d"]
    F --> ML["ml.risk_score_daily"]
    O --> V["mart.orders_volume_daily"]
    V --> DV["BI: Order Volume"]
~~~

Sơ đồ chỉ thể hiện **đường phụ thuộc có thể có**. Chưa thể kết luận model ML đã bị lỗi nếu lần chấm điểm cuối cùng chạy trước lúc feature sai được ghi. Ta cần cả metadata theo lần chạy.

## 4. Quy trình truy nguyên nguyên nhân từ nơi phát hiện lỗi

### Bước 1 – Ghi nhận hiện tượng và đóng khung lát dữ liệu

Trước khi truy ngược, lưu các thông tin:

- **Asset ID:** **gold.revenue_daily** hoặc dashboard **Revenue Overview**.
- **Cột/chỉ số:** **net_revenue_usd**, phân biệt với những cột khác.
- **Dấu hiệu:** âm bất thường, vượt ngưỡng, thiếu hàng, trễ, sai khóa hoặc trùng hàng.
- **Phạm vi:** **business_date = 2026-12-14**, USD và múi giờ nghiệp vụ.
- **Bằng chứng:** test thất bại, truy vấn mẫu, dashboard, thời điểm phát hiện **09:00 ngày 15/12**.
- **Ảnh hưởng nghiệp vụ:** báo cáo tài chính, API, ML hoặc người dùng đang chờ dữ liệu nào?

Không dùng duy nhất **thời điểm phát hiện** làm ngày dữ liệu lỗi. **Event time/business date**, **processing time** và **publish time** là ba khái niệm khác nhau. Dữ liệu đến muộn hoặc chạy bù hôm nay có thể làm thay đổi báo cáo của nhiều ngày trước.

### Bước 2 – Đi ngược lineage, ưu tiên đúng cột và biểu thức

Từ **gold.revenue_daily.net_revenue_usd**, kiểm tra định nghĩa như sau:

~~~sql
-- Logic minh họa; tên cột/bảng tùy hệ thống thực tế.
SELECT
    business_date,
    SUM(gross_amount_usd) - SUM(refund_amount_usd) AS net_revenue_usd
FROM finance_events
GROUP BY business_date;
~~~

Truy ngược **gross_amount_usd** và **refund_amount_usd** riêng. Nếu tổng đơn hàng bình thường nhưng tổng hoàn tiền cao bất thường khoảng 100 lần, ưu tiên kiểm tra nhánh **refund_amount_usd**. Không mặc định lỗi ở bảng gold thì nằm trong câu SQL tính gold.

Đi từ **mart.finance_overview** về model dbt **gold.revenue_daily**, tiếp tới **silver.refunds_normalized**, rồi **raw.payment_refunds**. Tại mỗi chặng:

1. Giá trị đã sai ở nút này chưa? Cần đối chiếu cùng khóa, ngày, trạng thái và đơn vị.
2. Đầu vào của nút sai sẵn, hay phép biến đổi của nút làm sai?
3. Run ID, phiên bản code, tham số, input snapshot và thời điểm nào tạo giá trị?

**Điểm đầu tiên sai** là nơi dữ liệu chuyển từ hợp lệ sang không hợp lệ theo data contract/định nghĩa hiện hành. Ở ví dụ, raw chứa **1250 cent** đúng; silver lại ghi **1250,00 USD** sai. Vấn đề phát sinh tại phép chuyển đổi trong **normalize_refunds**, không phải do giá trị raw quá lớn.

### Bước 3 – Kiểm định raw với silver bằng phép đối chiếu tái lập được

Định nghĩa bất biến cho dữ liệu USD:

\[
\text{amount\_usd} = \frac{\text{refund\_amount\_cents}}{100}
\]

Ví dụ SQL dưới đây giả định raw và silver có khóa **refund_id** duy nhất cho lát dữ liệu được kiểm tra và có cột **event_date** kiểu DATE:

~~~sql
SELECT
    r.refund_id,
    r.refund_amount_cents,
    s.amount_usd AS actual_usd,
    CAST(r.refund_amount_cents AS DECIMAL(18, 2)) / 100
        AS expected_usd
FROM raw.payment_refunds AS r
JOIN silver.refunds_normalized AS s
    ON r.refund_id = s.refund_id
WHERE r.event_date = DATE '2026-12-14'
  AND s.event_date = DATE '2026-12-14'
  AND ABS(
      s.amount_usd
      - CAST(r.refund_amount_cents AS DECIMAL(18, 2)) / 100
  ) > 0.01;
~~~

Với bản ghi **RF-42**, sai lệch bằng **1.237,50 USD** (**1.250,00 − 12,50**). Để xác nhận **120 bản ghi** đều lỗi, cần kiểm đếm các bản ghi vi phạm so với tổng bản ghi của lô, xử lý trường hợp số tiền bằng 0, duplicate, sự kiện đã hủy hoặc dữ liệu đã được cập nhật. Không suy từ một bản ghi rằng cả bảng đều sai.

Với CDC, nhiều phiên bản, hoàn tiền điều chỉnh hoặc nhiều loại tiền tệ, phải đối chiếu theo **khóa nghiệp vụ + phiên bản/trạng thái + thời điểm hiệu lực + currency**. Join đơn thuần bằng ID có thể nhân bản hoặc so sánh sai phiên bản.

### Bước 4 – Đối chiếu bằng chứng triển khai và thực thi

| Bằng chứng | Câu hỏi cần trả lời |
|---|---|
| Nhật ký điều phối, job ID, run ID | Job **normalize_refunds** chạy lúc nào, trên partition/offset nào? |
| Commit, image, cấu hình, tham số | Có thay đổi phép chia 100, currency, kiểu dữ liệu hoặc nhánh code nào? |
| Input/output snapshot hoặc table version | Lần chạy đã đọc/ghi chính xác phiên bản nào? |
| Data quality và metric | Phân phối tiền hoàn, tổng tiền, số hàng, tỷ lệ NULL bắt đầu lệch từ run nào? |
| Lịch chạy downstream | Gold, mart, feature, dashboard chạy trước hay sau khi silver lỗi được ghi? |

Một job báo **SUCCESS** chỉ xác nhận thực thi hoàn tất theo tiêu chí của engine/orchestrator; không bảo đảm chất lượng nghiệp vụ. Nếu raw trước/sau run hợp lệ và chỉ silver sau run sai, ta có bằng chứng khoanh vùng bước đưa lỗi vào hệ thống.

## 5. Tìm sản phẩm downstream có thể bị ảnh hưởng

Khi xác nhận **silver.refunds_normalized.amount_usd** lỗi, chuyển sang **duyệt xuôi**. Tách rõ bốn trạng thái:

| Trạng thái | Tiêu chí | Hành động |
|---|---|---|
| **CONFIRMED – đã ảnh hưởng** | Có bằng chứng đầu ra đọc phiên bản/cột/lát dữ liệu lỗi và chỉ số hoặc hợp đồng đầu ra bị vi phạm | Cảnh báo, cô lập và khôi phục ưu tiên |
| **AT RISK – có nguy cơ** | Có phụ thuộc phù hợp nhưng chưa xác minh đọc/ghi, hoặc job chưa chạy lại | Điều tra và ngăn phát tán ở lần chạy tới |
| **NOT AFFECTED – chưa ảnh hưởng trong phạm vi xác minh** | Có bằng chứng không dùng cột/lát dữ liệu lỗi hoặc đã dùng snapshot trước lỗi | Ghi căn cứ và giới hạn thời gian kết luận |
| **UNKNOWN – thiếu bằng chứng** | Thiếu log đọc, lineage cột, snapshot hoặc lịch refresh | Tiếp tục xác minh; không tự gắn nhãn an toàn |

Một đường lineage **không đồng nghĩa** mọi hàng của sản phẩm downstream đều sai. Một partition ngày 14/12 lỗi có thể không ảnh hưởng dashboard chỉ xem ngày 13/12; nhánh chỉ dùng refund_id để đếm sự kiện có thể không bị lỗi đơn vị tiền. Ngược lại, join, aggregate, incremental merge hoặc window 30 ngày có thể làm sai **nhiều partition đầu ra** vì chỉ một ngày đầu vào lỗi.

### 5.1. Thu hẹp ứng viên theo sáu điều kiện

1. **Reachability:** từ cột/tài sản lỗi có đường đi tới sản phẩm không?
2. **Column use:** sản phẩm đọc **amount_usd** hay chỉ dùng **refund_id**?
3. **Data scope:** truy vấn đọc ngày **2026-12-14**, hoặc window/merge bao gồm ngày này?
4. **Run/version:** lần chạy đã đọc phiên bản silver ghi lúc **02:10** hay một snapshot trước lỗi?
5. **Transformation:** biểu thức, filter, join, aggregate, window có đưa giá trị sai vào kết quả không?
6. **Publication/consumption:** đầu ra đã được công bố, cache/API cập nhật hoặc dashboard refresh chưa?

Các điều kiện từ (2) đến (6) cần bằng chứng từ SQL, model definition, log, thông tin version, lịch thực thi và đối soát kết quả. Nếu chỉ có lineage bảng, phải để trạng thái **UNKNOWN/AT RISK** cho những kết luận chưa kiểm chứng.

### 5.2. Phân loại theo timeline giả định

Tất cả thời điểm dưới đây cùng ngày **15/12/2026**, theo **Asia/Ho_Chi_Minh**:

| Tài sản hoặc tác vụ | Thời điểm | Bằng chứng giả định | Đánh giá |
|---|---|---|---|
| **silver.refunds_normalized** | 02:10 | Spark ghi 120 hoàn tiền lỗi ngày 14/12 | **CONFIRMED** |
| **gold.revenue_daily** | 02:30 | dbt tính doanh thu ngày 14/12 từ bản silver lỗi | **CONFIRMED** |
| **mart.finance_overview** | 02:35 | Tải dữ liệu gold ngày 14/12 bị sai | **CONFIRMED** |
| **Revenue Overview** | 02:45 | Dashboard refresh từ mart có số tiền sai | **CONFIRMED** |
| **features.customer_refund_ratio_30d** | 03:20 | Tính cửa sổ 30 ngày có ngày 14/12, dùng amount_usd lỗi | **AT RISK** cho đến khi xác minh giá trị feature thực sự thay đổi |
| **ml.risk_score_daily** | 01:40 | Lần chạy gần nhất trước khi feature lỗi được xuất bản, chưa chạy lại | **NOT AFFECTED** ở phiên bản score hiện tại; **AT RISK** ở lần tới |
| **mart.orders_volume_daily** | 03:00 | Chỉ đếm đơn hàng từ **silver.orders_normalized** | **NOT AFFECTED** bởi sai đơn vị tiền hoàn |
| API truy vấn silver trực tiếp | Chưa xác định | Không có log đọc đủ chi tiết | **UNKNOWN** |

Với feature, việc đọc đầu vào lỗi tạo ra rủi ro rõ ràng, nhưng **giá trị đầu ra có thay đổi hay không** còn phụ thuộc logic của tỷ lệ, filter, làm tròn và ngưỡng. Không nên kết luận **CONFIRMED** chỉ vì job chạy sau 02:10. Trạng thái ở bảng là **kết luận tại một thời điểm**, có thể thay đổi khi có bằng chứng mới.
## 6. Duyệt đồ thị lineage và tránh bỏ sót

Một catalog có thể lưu quan hệ **source_asset → target_asset**. Duyệt xuôi bằng BFS/DFS tạo danh sách ứng viên downstream; duyệt cạnh đảo chiều cho danh sách upstream. Nên lưu cả đường đi từ nút lỗi tới từng sản phẩm để nhóm điều tra dễ giải thích vì sao sản phẩm xuất hiện trong danh sách.

Ví dụ Python dưới đây minh họa **reachability ở mức tài sản**. Đây là phép tính trên đồ thị giả định, không truy cập production:

~~~python
from collections import defaultdict, deque


def downstream_candidates(
    start_asset: str,
    edges: list[tuple[str, str]],
) -> list[str]:
    graph = defaultdict(list)
    for source, target in edges:
        graph[source].append(target)

    visited = {start_asset}
    queue = deque([start_asset])
    result = []

    while queue:
        current = queue.popleft()
        for target in graph[current]:
            if target not in visited:
                visited.add(target)
                result.append(target)
                queue.append(target)

    return result


edges = [
    ("silver.refunds_normalized", "gold.revenue_daily"),
    ("gold.revenue_daily", "mart.finance_overview"),
    ("mart.finance_overview", "bi.revenue_overview"),
    ("silver.refunds_normalized", "features.customer_refund_ratio_30d"),
    ("features.customer_refund_ratio_30d", "ml.risk_score_daily"),
]

print(downstream_candidates("silver.refunds_normalized", edges))
~~~

Danh sách trả về có **ml.risk_score_daily** dù model ML chưa chạy lại vì thuật toán chỉ biết quan hệ phụ thuộc. Bộ nhớ **visited** ngăn lặp vô hạn khi có cạnh trùng/chu trình. Trong hệ thống lớn, cần kiểm soát độ sâu, phân trang, phiên bản đồ thị, quyền đọc metadata và các node ngoài hệ thống.

Muốn nâng cấp từ **danh sách ứng viên** thành **phân tích tác động có bằng chứng**, nên liên kết cạnh/tác vụ với:

- **source_column/target_column** và biểu thức biến đổi nếu thu thập được;
- **run_id**, **code_version**, **input_snapshot_id**, **output_version**;
- **event-time range**, **partition keys**, **offset range** hoặc **watermark**;
- **started_at**, **completed_at**, **published_at** với múi giờ rõ ràng;
- **filter, join, aggregation, window** và điều kiện tạo ra đầu ra;
- **lineage provenance/confidence**: từ parser tĩnh, log runtime hay nhập thủ công.

Một sơ đồ đầy đủ nút nhưng thiếu phiên bản/lần chạy vẫn chưa thể xác minh đầu ra có tiêu thụ đúng dữ liệu lỗi hay không.

### 6.1. Dấu vết tại mức cột

Giả sử có quan hệ:

~~~text
raw.payment_refunds.refund_amount_cents
    -- Spark: /100 USD -->
silver.refunds_normalized.amount_usd
    -- dbt: SUM(refund_amount_usd) -->
gold.revenue_daily.total_refund_usd
    -- dbt: gross - refund -->
gold.revenue_daily.net_revenue_usd
    -- projection -->
mart.finance_overview.net_revenue_usd
    -- dashboard metric -->
BI.Revenue Overview / Net Revenue
~~~

Nếu cùng bảng silver có cột **refund_status** và một dashboard chỉ đếm sự kiện theo status, lineage ở mức bảng sẽ xếp dashboard vào ứng viên, nhưng mức cột có thể giúp loại trừ ảnh hưởng của **sai đơn vị tiền**. Tuy nhiên, cần thận trọng: cột sai cũng có thể đi vào **điều kiện WHERE/HAVING**, ngưỡng lọc, join hoặc kiểm tra phân nhánh, dù không xuất hiện trực tiếp trong SELECT. Hệ thống phân tích lineage cột phải tính cả **phụ thuộc điều khiển kết quả** khi cần.

### 6.2. Dấu vết tại mức dữ liệu và lần chạy

Hai model cùng đọc **silver.refunds_normalized** vẫn có thể cho hai kết quả khác nhau:

- Model A đọc snapshot **trước 02:10 ngày 15/12**, nên chưa gặp lô lỗi.
- Model B đọc snapshot **sau 02:10** và lọc ngày sự kiện **14/12**, nên nhiều khả năng dùng các hàng lỗi.
- Model C chạy sau 02:10 nhưng chỉ đọc ngày **13/12**, nên lỗi ngày 14/12 có thể không đi vào đầu ra.
- Model D dùng cửa sổ 30 ngày kết thúc ngày 20/12 nên vẫn có thể đọc hàng lỗi từ ngày 14/12, ngay cả khi partition đầu ra là ngày 20/12.

Vì vậy, đừng chỉ so sánh **thời gian chạy**. Cần đối chiếu **phiên bản đọc thực tế, lát dữ liệu, tham số chạy và phép biến đổi**. Nếu thiếu snapshot ID hoặc query audit, ghi trạng thái **UNKNOWN** và tìm bằng chứng bổ sung.

## 7. Kết hợp dbt, Spark, điều phối và catalog

### 7.1. Phần DAG do dbt quản lý

Quan hệ **ref()** và **source()** giúp dbt dựng DAG ở mức model/source trong phạm vi project. Ví dụ các lệnh chỉ liệt kê tài sản:

~~~bash
# Model được chọn và các node downstream mà dbt biết.
dbt ls --select fct_revenue_daily+

# Model được chọn và các node upstream mà dbt biết.
dbt ls --select +fct_revenue_daily
~~~

Trong ví dụ, model **fct_revenue_daily** có thể materialize thành bảng **gold.revenue_daily** qua cấu hình schema/alias. Kết quả **dbt ls** cho biết quan hệ mô hình trong project hiện tại; nó **không cho biết model đã thực thi trên snapshot đầu vào nào**. Những Spark job, topic streaming, dashboard, API và truy vấn không được dbt quản lý phải được liên kết thông qua công cụ ngoài hoặc catalog tập trung.

Các artifact như **manifest.json**, kết quả kiểm thử, job logs và bản ghi orchestration hữu ích để đối chiếu đồ thị với **phiên bản mã** và **lần chạy**. Trước khi chạy lại dbt, nên lưu phiên bản đầu ra, kết quả kiểm thử và run ID hiện tại nếu cần điều tra: việc build lại có thể thay thế dữ liệu lỗi khiến không còn bằng chứng để so sánh.

### 7.2. Phần Spark và lakehouse

Trong **normalize_refunds**, ghi tối thiểu **run_id**, bảng và phiên bản đầu vào, partition/event-time range, phiên bản đầu ra, code commit, số hàng đọc/ghi, thời gian chạy và kết quả quality checks. Với batch hoặc micro-batch, thêm **batch ID/offset range/checkpoint**; với stream, ghi **watermark** và cách xử lý dữ liệu đến muộn.

Nếu lakehouse hỗ trợ versioning/time travel như Delta Lake hoặc Iceberg, có thể đối chiếu snapshot trước và sau lỗi và điều tra bản mà downstream đã đọc, tùy khả năng lưu nhật ký của công cụ. Time travel hỗ trợ so sánh/khôi phục **khi phiên bản cũ còn được giữ theo retention**; không mặc định luôn có thể quay về mọi thời điểm.

### 7.3. Điều phối tác vụ và phát sự kiện lineage

Workflow orchestration, chẳng hạn Airflow hoặc công cụ tương tự, mô tả **thứ tự và trạng thái task**. Cạnh **task A → task B** không tự chứng minh B đã đọc **cột nào** từ A. Cần liên kết task/run với input/output dataset, query, partition, status kiểm thử và phiên bản mã.

Hệ thống có thể phát sự kiện theo chuẩn như **OpenLineage** để ghi run, input và output, sau đó hiển thị trên catalog. Mức chi tiết thực tế phụ thuộc integration và các metadata/facets được gửi; không được mặc định mọi connector đều hỗ trợ column lineage, snapshot, commit hoặc phạm vi offset.

## 8. Khôi phục theo đúng thứ tự phụ thuộc

Truy nguyên nguyên nhân mới giải quyết **vì sao sai**. Đóng sự cố đòi hỏi khắc phục **dữ liệu sai đã ghi** và **các sản phẩm đã tiêu thụ dữ liệu sai**.

### 8.1. Quy trình xử lý

1. **Ghi nhận và cô lập:** tạo incident ID, đóng băng bằng chứng, phân loại các asset/partition theo tác động; thông báo Finance/BI và chủ sản phẩm. Theo chính sách tổ chức, có thể tạm dừng refresh hoặc gắn cảnh báo “dữ liệu không tin cậy” để tránh công bố số liệu lỗi mới.
2. **Sửa nguyên nhân:** khôi phục phép đổi **cent → USD** trong job Spark; viết kiểm thử với các giá trị thường gặp, 0, hoàn tiền một phần, điều chỉnh, dữ liệu âm nếu nghiệp vụ cho phép và loại currency.
3. **Lập phạm vi chạy bù:** xác định run/batch/partition bị ghi sai, các sản phẩm downstream đã materialize và những cửa sổ dữ liệu có chứa ngày 14/12. Lưu metadata về phạm vi trước khi thay đổi.
4. **Khôi phục silver:** sử dụng backfill **idempotent** theo khóa và partition, hoặc restore phiên bản theo cơ chế và retention của nền tảng; xác minh output trước khi cho downstream tiếp tục.
5. **Tái tính theo DAG:** cập nhật gold → mart → dashboard; chạy bù feature store, các lần chấm điểm ML và API cache nếu bằng chứng cho thấy chúng đã dùng dữ liệu sai.
6. **Đối soát chất lượng:** kiểm tra giá trị tiền, tổng hàng, uniqueness, partition, độ mới và kết quả chỉ số; xác minh sản phẩm được xuất bản sau sửa.
7. **Đóng và phòng tái diễn:** cập nhật impact register, thông báo kết quả, bổ sung quality gate, data contract, cảnh báo và nhật ký lineage.

Không phải chạy lại tất cả tài sản toàn nền tảng. Cần chạy những nhánh **đã ảnh hưởng** và các nhánh **có nguy cơ nhưng buộc phải xử lý trước khi tiêu thụ tiếp**. Với nhánh có trạng thái UNKNOWN, cần xác minh hoặc áp dụng biện pháp phòng ngừa phù hợp.

### 8.2. Vì sao cần idempotency?

Nếu chỉ sửa **silver.refunds_normalized** mà không tái tính **gold.revenue_daily** đã materialize, bảng gold vẫn có thể chứa số sai. Nếu chạy lại gold trước khi silver được sửa, số sai sẽ tiếp tục được lan truyền.

**Idempotent backfill** nghĩa là thực hiện lại cùng thao tác với cùng đầu vào và khóa xác định không tạo thêm hàng trùng hoặc cộng số tiền nhiều lần. Trong streaming/CDC cần tính tới offset, checkpoint, replay, deduplication, upsert/merge, watermark và late-arriving events. Không tự ý xóa checkpoint production hoặc replay toàn bộ sự kiện khi chưa biết tác động tới chính xác một lần xử lý.

Với phép tính **30 ngày trượt**, ngày đầu vào lỗi 14/12 có thể ảnh hưởng tới **nhiều ngày xuất bản feature tiếp theo**. Phạm vi backfill phải dựa trên logic window và thời điểm hiệu lực, không dừng ở một partition đầu vào.

### 8.3. Xác minh sau khôi phục

| Tầng | Kiểm tra | Mục đích |
|---|---|---|
| **Raw → silver** | Với USD: **amount_usd = refund_amount_cents / 100**, kiểm tra sai số, NULL, duplicate và phiên bản | Bảo đảm phép chuẩn hóa đã đúng |
| **Silver → gold** | Đối soát tổng doanh thu, hoàn tiền và doanh thu ròng theo ngày, currency, sản phẩm | Bảo đảm chỉ số được tái tính từ dữ liệu đúng |
| **Gold → sản phẩm** | Kiểm tra mart, dashboard refresh time, feature version, API/cache và ML score nếu liên quan | Bảo đảm người dùng nhận bản đã sửa |

Với tiền tệ, nên dùng **DECIMAL**, có quy tắc làm tròn rõ ràng; tránh so sánh trực tiếp số thực mà không xét độ chính xác. Kiểm tra cả tổng số bản ghi, tính duy nhất của khóa, phạm vi partition và SLO độ mới. Nếu mã sửa tạo ra giá trị đúng tại silver nhưng dashboard vẫn sai, sự cố chưa hoàn tất.

## 9. Impact register: theo dõi sản phẩm và bằng chứng

Nhóm vận hành nên lưu danh sách sản phẩm có thể bị ảnh hưởng như một phần của incident, mỗi dòng gắn với **một sản phẩm hoặc phiên bản đầu ra**:

| Trường cần lưu | Ví dụ |
|---|---|
| Incident | **DQ-REFUNDS-20261215** (mã giả định) |
| Asset/column | **gold.revenue_daily.net_revenue_usd** |
| Lát dữ liệu/phiên bản | **business_date = 2026-12-14**, bản gold chạy 02:30 |
| Đường lineage | silver.refunds_normalized → gold.revenue_daily |
| Trạng thái | **CONFIRMED** |
| Bằng chứng | Run 02:30 đọc snapshot silver lỗi; tổng hoàn tiền không khớp raw |
| Đơn vị chịu trách nhiệm | Technical Owner, Data Steward và Owner nghiệp vụ |
| Hành động | Backfill gold sau khi silver được sửa |
| Xác minh | Quality test, reconciliation, version mới, thời điểm publish |

Phải giữ **lý do và bằng chứng** của từng trạng thái. Thay vì kết luận chung “mọi dashboard đã sửa”, ghi rõ dashboard nào, phiên bản/refresh nào, kiểm tra nào đã qua, còn API hoặc sản phẩm ML nào chưa xác minh.

### 9.1. Phân công trong điều tra

| Vai trò | Trách nhiệm |
|---|---|
| **Người phát hiện/Support Contact** | Tạo incident với asset ID, cột, thời điểm, lát dữ liệu và mức ảnh hưởng |
| **Data Engineering/Technical Owner** | Truy nguyên run/job/commit, sửa và khôi phục pipeline, backfill, cung cấp bằng chứng kỹ thuật |
| **Data Steward** | Xác nhận quy tắc chất lượng/đơn vị đo, khoanh vùng dữ liệu sai, cập nhật chú thích catalog |
| **Data Owner nghiệp vụ** | Quyết định ưu tiên, việc tạm dùng dữ liệu, thời điểm phát hành lại các chỉ số nghiệp vụ |
| **Chủ sản phẩm downstream (BI/ML/API)** | Xác minh lần refresh/tiêu thụ, chạy bù và xác nhận sản phẩm đã phục hồi |

Trong log hoặc ticket, ưu tiên mã tài sản, thông tin tổng hợp và liên kết bằng chứng có phân quyền. Không đính kèm thông tin khách hàng, secret hoặc token chỉ để minh họa sai lệch dữ liệu.

## 10. Bẫy thường gặp

| Bẫy | Vì sao không đủ? | Cách tránh |
|---|---|---|
| Xem mọi node downstream là đã lỗi | Lineage chỉ chứng minh khả năng phụ thuộc | Xác minh cột, partition, run, snapshot và thời điểm publish |
| Chỉ theo lineage bảng | Cột lỗi có thể không được dùng | Bổ sung column lineage và kiểm tra phép tính/filter |
| Chỉ nhìn DAG của orchestrator | Task dependency khác với dữ liệu thực sự đọc | Liên kết input/output dataset, run và log đọc/ghi |
| Đồng nhất ngày xử lý và ngày nghiệp vụ | Late events/backfill có thể làm thay đổi quá khứ | Lưu event time, processing time và publish time |
| Quy lỗi cho nguồn upstream đầu tiên | Lỗi cũng có thể xuất hiện tại join, mapping hoặc schema drift | Tìm điểm đầu tiên vi phạm invariant tại từng chặng |
| Job SUCCESS thì coi dữ liệu đúng | Thành công kỹ thuật khác với chất lượng nghiệp vụ | Dùng quality gates và reconciliation |
| Sửa silver rồi đóng incident | Gold/mart/dashboard materialized có thể vẫn sai | Tái tính và xác minh đúng thứ tự phụ thuộc |
| Không có lineage nghĩa là không ảnh hưởng | Metadata có thể thiếu hoặc quá cũ | Đánh dấu UNKNOWN, tra audit và query thực tế |
| Backfill làm mất dấu vết | Không chứng minh được trước/sau | Lưu snapshot, run, code version và bằng chứng trước khi sửa |
| Không kiểm tra idempotency | Replay có thể sinh trùng hoặc cộng số tiền nhiều lần | Thiết kế khóa, upsert/dedup và xác minh |

## 11. Bài thực hành: khoanh vùng lỗi và lập impact register

Sử dụng **đúng tình huống giả định** ở mục 3 và sơ đồ lineage. Dữ kiện bổ sung:

- Spark xử lý **120 hoàn tiền** của **event_date = 2026-12-14** lúc **02:10 ngày 15/12/2026**, bỏ phép chia 100.
- dbt gold chạy **02:30**, mart chạy **02:35**, dashboard Revenue Overview refresh **02:45**; cả ba đọc dữ liệu đã lỗi.
- Job feature dùng **amount_usd** trong cửa sổ 30 ngày, chạy **03:20**. Lần xuất bản ML score gần nhất là **01:40**, chưa chạy lại.
- **mart.orders_volume_daily** chỉ đọc dữ liệu đơn hàng; không có audit log đầy đủ cho API đọc trực tiếp silver.

**Yêu cầu:**

1. Liệt kê chuỗi **upstream** từ dashboard về raw; chỉ ra **điểm đầu tiên dữ liệu trở nên sai** và hai bằng chứng cần xác minh.
2. Liệt kê các **ứng viên downstream** của **silver.refunds_normalized.amount_usd** và phân loại theo **CONFIRMED, AT RISK, NOT AFFECTED, UNKNOWN** kèm lý do.
3. Tính giá trị USD kỳ vọng và sai lệch đối với bản ghi **RF-42 = 1250 cent**. Viết điều kiện kiểm thử phát hiện lỗi sai đơn vị.
4. Lập kế hoạch khôi phục theo **thứ tự phụ thuộc**. Nêu cách mở rộng phạm vi với cửa sổ 30 ngày và cách chứng minh dashboard hiện bản sửa.
5. Đề xuất **ba trường metadata theo lần chạy** cần bổ sung nếu catalog mới có lineage mức bảng.

### Tự đối chiếu sau khi tự làm

**Root cause:** Revenue Overview → mart.finance_overview → gold.revenue_daily → silver.refunds_normalized → Spark normalize_refunds → raw.payment_refunds. Giá trị nguồn **1250 cent = 12,50 USD** đúng; cột silver **1250,00 USD** sai. Sai lệch **1.237,50 USD**, số tiền silver lớn gấp **100 lần** kỳ vọng. Kiểm thử có thể dùng điều kiện **ABS(amount_usd − refund_amount_cents / 100) > 0,01**, sau khi join đúng khóa/phiên bản/currency.

**Impact:** Silver, gold, mart, Revenue Overview là **CONFIRMED** theo dữ kiện. Feature là **AT RISK** cho tới khi kiểm tra chính xác giá trị tính ra; nếu phép tính bị thay đổi bởi đầu vào lỗi và feature đã xuất bản, nâng lên **CONFIRMED**. ML score lúc 01:40 **chưa bị ảnh hưởng ở phiên bản đó**, nhưng **AT RISK** cho lần chạy sau. Bảng chỉ đếm đơn hàng là **NOT AFFECTED** bởi sai đơn vị hoàn tiền. API thiếu log là **UNKNOWN**.

**Recovery:** xác minh bản sửa và kiểm thử phép chia; sửa/chạy bù silver; tái tính gold → mart → dashboard; kiểm tra và tái tính feature/ML trong những cửa sổ, lần chạy bị ảnh hưởng. So sánh với raw, kiểm tra output version, run ID, tổng hoàn tiền, thời điểm dashboard refresh và giá trị truy vấn sau sửa. Ba trường metadata hữu ích: **input snapshot/version**, **run_id + code version**, **event-time/partition/offset range**; nên lưu thêm output version, publish time và test results.

## 12. Checklist ứng phó sự cố lineage

- [ ] Có **incident ID**, điểm phát hiện, cột lỗi, khoảng ngày và đơn vị đo.
- [ ] Đã đi ngược lineage tới **điểm đầu tiên sai**, phân biệt lỗi nguồn với lỗi biến đổi.
- [ ] Có bằng chứng **raw/silver** hoặc đầu vào/đầu ra tương đương, liên kết run và code version.
- [ ] Đã duyệt downstream, phân loại **CONFIRMED / AT RISK / NOT AFFECTED / UNKNOWN**.
- [ ] Đã kiểm tra column lineage, filter, window, snapshot, run time và thời điểm publish.
- [ ] Có danh sách sản phẩm/đầu mối bị ảnh hưởng, thông báo và ưu tiên xử lý.
- [ ] Đã sửa nguyên nhân, chạy bù các đầu ra materialized theo **đúng thứ tự phụ thuộc**.
- [ ] Đã kiểm soát idempotency, partition, late data và phạm vi backfill.
- [ ] Đã kiểm tra chất lượng tại **nguồn → xử lý → sản phẩm xuất bản**, kể cả BI/API/ML nếu có.
- [ ] Có bằng chứng trước/sau, trạng thái từng sản phẩm và hành động **phòng tái diễn**.

Lineage là **bản đồ những đường lỗi có thể lan truyền**; bằng chứng về **cột, phiên bản, lát dữ liệu và lần chạy** mới cho phép kết luận phạm vi ảnh hưởng thực tế. Kết hợp hai chiều truy nguyên với đối soát sau khôi phục giúp nhóm Data Engineering xác định đúng nguyên nhân và đóng sự cố bằng kết quả kiểm chứng được.
