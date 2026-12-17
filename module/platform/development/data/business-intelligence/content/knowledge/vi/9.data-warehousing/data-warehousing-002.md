# Lựa chọn kiến trúc theo khối lượng, độ trễ và ngân sách

## 1. Kiến trúc kho dữ liệu là một quyết định kinh doanh

Trong Business Intelligence (BI), doanh nghiệp có thể có cùng yêu cầu “xem doanh thu theo ngày” nhưng cần kiến trúc hoàn toàn khác nhau. Báo cáo quản trị cập nhật vào 08:00 mỗi sáng có thể chạy tốt trên dữ liệu nạp theo lô. Bảng điều khiển theo dõi giao dịch phát sinh với độ trễ vài phút cần cơ chế cập nhật thường xuyên hơn. Cả hai vẫn phải thống nhất chỉ số, đối soát nguồn và kiểm soát chi phí.

**Lựa chọn kiến trúc** là chọn cách nhận, lưu, xử lý, mô hình hóa và cung cấp dữ liệu sao cho đạt yêu cầu **khối lượng (volume), độ trễ (latency), khả năng truy vấn, độ tin cậy và ngân sách**. Không thể suy ra kiến trúc tốt nhất chỉ từ tên công nghệ hoặc dung lượng lưu trữ.

Mục tiêu bài này thuộc chương **Kho dữ liệu** của module BUSINESS_INTELLIGENCE: người học sẽ biết cách ước lượng tải, đặt mục tiêu cập nhật dữ liệu, so sánh các cách triển khai, lập dự toán chi phí và đưa ra lựa chọn có thể giải thích cho báo cáo trong **Excel, Power BI, Tableau hoặc Looker**.

Một số nguyên tắc xuyên suốt:

- **Bắt đầu từ quyết định và SLA báo cáo**: “kịp lúc nào, cho ai, để quyết định gì?” quan trọng hơn chọn thương hiệu công cụ trước.
- **Tách lưu trữ khỏi sức xử lý**: dữ liệu nhiều chưa chắc truy vấn nặng; dữ liệu ít nhưng nhiều người truy vấn cùng lúc vẫn có thể gây nghẽn.
- **Tính chi phí vận hành lâu dài**: giá lưu trữ chỉ là một phần của tổng chi phí sở hữu.
- **Giữ một định nghĩa KPI**: thay đổi công cụ lưu dữ liệu không được làm mỗi dashboard tính doanh thu theo cách riêng.

## 2. Thu thập yêu cầu thành những con số có thể kiểm thử

Một phiếu yêu cầu kiến trúc nên ghi các mục dưới đây trước khi thiết kế sơ đồ.

| Nhóm yêu cầu | Cần đo và xác nhận | Vì sao ảnh hưởng lựa chọn |
|---|---|---|
| **Khối lượng đầu vào** | GB/ngày, triệu sự kiện/ngày, kích thước bản ghi, mức nén, số bảng, số dòng cập nhật/xóa | Quyết định tốc độ nạp, phân vùng, chi phí mạng và lưu trữ. |
| **Lịch sử lưu trữ** | Bao nhiêu tháng/năm, dữ liệu chi tiết hay tổng hợp, yêu cầu truy vết | Quyết định dung lượng tăng dần, phân tầng lưu trữ và lưu bản chụp. |
| **Tải cao điểm** | Sự kiện/giây lúc cao điểm, tỷ lệ tăng mùa vụ, thời điểm đóng sổ | Tải đỉnh có thể lớn gấp nhiều lần trung bình ngày. |
| **Độ mới/độ trễ** | P95 từ nghiệp vụ phát sinh đến lúc số liệu xuất hiện trên dashboard; giờ chốt báo cáo | Phân biệt nạp lô đêm, nạp mỗi giờ và cập nhật gần thời gian thực. |
| **Năng lực truy vấn** | Số người dùng đồng thời, số query/phút, P95 thời gian phản hồi, dữ liệu mỗi truy vấn quét | Quyết định compute, cache, mô hình tổng hợp và giới hạn tài nguyên. |
| **Độ tin cậy** | Tần suất thành công, thời gian khôi phục, quy trình nạp bù, có cần truy vấn lại trạng thái quá khứ không | Quyết định kiến trúc lưu lịch sử, giám sát và phương án dự phòng. |
| **Chất lượng dữ liệu** | Ngưỡng đầy đủ, sai khác đối soát, dữ liệu đến muộn, bảng nguồn có thay đổi schema không | Quyết định lớp kiểm tra, quarantine và chính sách phát hành. |
| **Chi phí** | Trần chi phí hằng tháng, chi phí triển khai một lần, dự phòng tăng trưởng, nhân sự vận hành | Phân biệt giải pháp mua dịch vụ và tự quản lý. |
| **Môi trường và quản trị** | Quyền truy cập, vùng lưu dữ liệu, bảo mật, kỹ năng đội vận hành | Quyết định vị trí triển khai và chi phí tổ chức. |

Một phát biểu có thể kiểm thử: “Trong giờ làm việc, báo cáo bán hàng phải có **P95 độ trễ từ giao dịch thành công đến dữ liệu hiển thị không quá 2 giờ**, **P95 truy vấn không quá 8 giây** với **ít nhất 25 người truy vấn đồng thời**, và **chi phí vận hành định kỳ không vượt 5.000 USD/tháng**”. Cần xác định khoảng đo, thời điểm bắt đầu/kết thúc và cách tính P95; nếu không, các bên có thể hiểu cùng chữ “nhanh” theo cách khác nhau.

**Độ trễ dữ liệu** và **thời gian phản hồi truy vấn** là hai đại lượng riêng. Một kho dữ liệu trả kết quả trong 2 giây vẫn có thể đang trả số từ 12 giờ trước.

## 3. Hiểu đúng khối lượng dữ liệu và nhu cầu tính toán

### 3.1. Tính lượng nạp và dung lượng lịch sử

Có thể bắt đầu bằng các công thức dự toán:

~~~text
Dung lượng dữ liệu mới mỗi ngày
  = số bản ghi/ngày × byte/bản ghi sau định dạng/nén sử dụng

Dung lượng thô giữ lại ở trạng thái ổn định
  ≈ dữ liệu mới mỗi tháng × số tháng lưu

Dung lượng logic phục vụ BI
  ≈ dung lượng thô + dữ liệu làm sạch + bảng tổng hợp/snapshot

Dung lượng thực được tính phí
  = dung lượng logic điều chỉnh theo cơ chế nén, phiên bản,
    bản sao và quy tắc tính phí của nền tảng cụ thể
~~~

Ví dụ, nếu nạp **300 GB dữ liệu thô đã nén mỗi tháng**, giữ **12 tháng**, dữ liệu thô ổn định khoảng **3.600 GB = 3,6 TB** (giả định đơn vị thập phân 1 TB = 1.000 GB). Nếu lớp dữ liệu sạch, tổng hợp và snapshot cần thêm dung lượng bằng **50% dữ liệu thô**, tổng dung lượng logic khoảng **5,4 TB**. Đây mới là *ước lượng sơ bộ*: thực tế còn lịch sử phiên bản, metadata, bản sao, staging tạm thời, thời gian lưu theo tầng và cách nền tảng tính tiền.

**Đừng nhầm số byte trong file nguồn với số byte tính phí:** CSV thường có kích thước khác định dạng cột nén; thay đổi mã hóa, partition, clustering hoặc chính sách snapshot có thể tăng/giảm đáng kể dung lượng. Khi làm dự toán, phải ghi rõ số liệu nào đã nén và tránh nhân hệ số nén hai lần.

### 3.2. Đo tải trung bình và tải đỉnh

Giả sử 300 GB/tháng và mỗi tháng lấy 30 ngày để tính sơ bộ, tốc độ đầu vào trung bình là **10 GB/ngày**. Nhưng hệ thống có thể phát sinh **40% dữ liệu ngày trong một giờ cao điểm**: riêng giờ đó có thể có khoảng **4 GB**, tương đương 4 GB/giờ, cao hơn nhiều tốc độ trung bình 10/24 ≈ **0,417 GB/giờ**.

Hệ thống nạp mỗi giờ phải chịu được **đỉnh trong cửa sổ tải** và thời gian xử lý tiếp theo. Với nguồn CDC hoặc streaming, cần thêm số sự kiện/giây đỉnh, kích thước sự kiện, số partition, độ trễ phát hành và tỷ lệ retry. Con số GB/ngày không đủ để thiết kế riêng hàng đợi hoặc worker streaming.

### 3.3. Tính toán và mức dùng truy vấn

Compute phụ thuộc vào **khối lượng dữ liệu thực được quét và biến đổi**, độ phức tạp join/aggregation, mức dữ liệu nóng, cache, mức đồng thời và thời gian tài nguyên hoạt động. Ví dụ: 25 người cùng mở trang dashboard có thể tạo nhiều hơn 25 query nếu mỗi trang gồm nhiều biểu đồ hoặc filter. Nên đo từ một tập truy vấn đại diện:

- Query điển hình: doanh thu theo ngày/kênh, tăng trưởng so với kỳ trước, tồn cuối ngày.
- Query nặng: nối fact lớn với dimension, phân tích chi tiết nhiều năm, DISTINCTCOUNT nhiều khóa.
- Lịch chạy biến đổi và tải dữ liệu: có trùng với giờ cao điểm truy vấn không?
- P50/P95 phản hồi, tỷ lệ timeout, bytes scanned, CPU/compute time, queue time và số người dùng đồng thời.

**Partition pruning, bảng tổng hợp, incremental model, kiểu dữ liệu đúng và mô hình sao** thường làm giảm compute trước khi phải tăng kích thước cụm máy. Tuy nhiên, bảng tổng hợp làm tăng phần dữ liệu cần duy trì và có thể làm dữ liệu cập nhật chậm hơn; luôn đo trên cùng khối lượng và yêu cầu độ mới.

## 4. Độ trễ từ sự kiện tới dashboard gồm nhiều chặng

Một nghiệp vụ xuất hiện trên báo cáo sau khi vượt qua nhiều bước:

~~~mermaid
flowchart LR
    A["Nghiệp vụ phát sinh"] --> B["Nguồn ghi/phát hành"]
    B --> C["BI nhận dữ liệu"]
    C --> D["Chuẩn hóa và đối soát"]
    D --> E["Bảng fact/dimension sẵn sàng"]
    E --> F["Semantic model / cache làm mới"]
    F --> G["Dashboard hiển thị"]
~~~

**End-to-end latency** là khoảng từ thời điểm nghiệp vụ xảy ra đến khi **người dùng có thể truy vấn dữ liệu tương ứng** trong báo cáo theo phạm vi đã chốt. Nên đo bằng timestamp UTC và khóa giao dịch để xác nhận cùng một bản ghi qua các chặng.

Ví dụ minh họa một đường đi:

| Chặng | Thời lượng |
|---|---:|
| Nguồn phát hành sau khi giao dịch xảy ra | 3 phút |
| Truyền và nạp vào tầng landing | 7 phút |
| Chờ lịch xử lý | 30 phút |
| Biến đổi và đối soát | 10 phút |
| Làm mới mô hình/đệm báo cáo | 8 phút |
| **Tổng cho giao dịch này** | **58 phút** |

Số **58 phút** chỉ là tổng của **một giao dịch** trong điều kiện minh họa. **Không cộng các P95 của từng chặng rồi gọi đó là P95 toàn tuyến**: các phân vị không cộng tuyến tính như thời lượng của một quan sát. Muốn cam kết P95 toàn tuyến, phải đo các cặp mốc đầu-cuối **trên từng giao dịch** rồi tính P95 của tập quan sát.

Những thuật ngữ cần tách:

| Khái niệm | Ví dụ |
|---|---|
| **Freshness** | Dashboard mới nhất đã bao gồm giao dịch đến 09:30 hay chỉ đến 08:00? |
| **Ingestion delay** | Từ sự kiện nguồn đến khi bản ghi tới landing. |
| **Transformation delay** | Từ landing đến khi bảng fact sạch sẵn sàng. |
| **Refresh/cache delay** | Từ fact sẵn sàng đến khi mô hình/visual dùng phiên bản mới. |
| **Query response time** | Người dùng bấm bộ lọc tới lúc nhận kết quả. |
| **Completeness / close lag** | Mất bao lâu để một kỳ có đủ dữ liệu và được chốt, kể cả bản ghi đến muộn. |

Một nguồn không có giao dịch mới không nhất thiết lỗi; phải kết hợp watermark, heartbeat, số dữ liệu kỳ vọng và lịch hoạt động. Ngược lại, dashboard vừa refresh thành công vẫn có thể dùng bảng nguồn chưa được nạp đủ.

**Độ trễ P95 không phải giới hạn tuyệt đối:** nếu 95% sự kiện đến trong 2 giờ, 5% còn lại vẫn có thể trễ hơn. Báo cáo tài chính cần kỳ chốt có độ đầy đủ được đối soát, ngay cả khi dashboard điều hành chấp nhận dữ liệu tạm tính.

## 5. Những mẫu kiến trúc đáng cân nhắc

Không có ranh giới cứng tuyệt đối giữa kho dữ liệu, data lake và lakehouse: nhiều nền tảng kết hợp cả ba khả năng. Điều cần so sánh là **đường đi dữ liệu, cách lưu trữ, khả năng query và phần vận hành phải tự chịu trách nhiệm**.

### 5.1. A — Lưu trữ đối tượng + xử lý lô + lớp báo cáo

~~~mermaid
flowchart LR
    A["CSDL / API / File"] --> B["Lưu raw theo ngày trên object storage"]
    B --> C["Batch ETL / SQL theo lịch"]
    C --> D["Bảng sạch + tổng hợp"]
    D --> E["Query engine / bảng phục vụ BI"]
    E --> F["Dashboard / Excel"]
~~~

**Hợp với:** báo cáo cuối ngày hoặc vài lần/ngày, biến đổi không cần đáp ứng tức thời, đội có thể quản lý lịch nạp và lỗi pipeline. Lưu trữ đối tượng thường phù hợp giữ dữ liệu lịch sử với chi phí đơn vị hợp lý; có thể dùng file theo định dạng cột và công cụ truy vấn tương thích.

**Giới hạn:** lịch nạp theo lô tạo độ trễ phụ thuộc chu kỳ; dữ liệu được xử lý chậm khi khối lượng biến đổi tăng; nhiều người query trực tiếp dữ liệu raw có thể phát sinh chi phí quét và truy vấn thất thường. Nếu không có lớp mô hình phục vụ chung, từng dashboard có thể tự định nghĩa KPI.

### 5.2. B — Kho dữ liệu được quản lý + ELT/biến đổi định kỳ

~~~mermaid
flowchart LR
    A["CSDL / API / File / CDC"] --> B["Landing + kiểm tra nguồn"]
    B --> C["Managed data warehouse"]
    C --> D["Incremental SQL / mô hình sao / datamart"]
    D --> E["Semantic layer và KPI chuẩn"]
    E --> F["Power BI / Tableau / Looker / Excel"]
~~~

**Hợp với:** nhiều bộ phận truy vấn cùng lúc, cần SQL và mô hình dữ liệu thống nhất, lịch làm mới theo giờ hoặc thường xuyên hơn với cơ chế incremental, ưu tiên giảm gánh nặng tự quản lý hạ tầng.

**Ưu điểm:** thường có công cụ mở rộng compute, phân quyền, hỗ trợ SQL, quản lý tài nguyên và kết nối BI thuận lợi. **Giới hạn:** chi phí compute có thể tăng mạnh với query nặng, cấu hình luôn chạy, nhiều lần refresh; giá/khả năng từng nhà cung cấp khác nhau, cần đo bằng workload thật.

ELT là cách đưa dữ liệu vào nền tảng lưu trữ/phân tích rồi xử lý biến đổi ở đó. Nó không miễn trừ kiểm tra dữ liệu; vẫn phải quản lý raw/staging, loại trùng, thay đổi schema và đối soát theo phiên bản.

### 5.3. C — Luồng sự kiện + xử lý tăng dần + tầng phục vụ

~~~mermaid
flowchart LR
    A["Ứng dụng / CDC / sự kiện"] --> B["Message bus / event stream"]
    B --> C["Stream processing: chuẩn hóa và trạng thái"]
    C --> D["Kho/lakehouse hoặc serving store"]
    D --> E["Datamart + semantic layer"]
    E --> F["Dashboard gần thời gian thực"]
    B --> G["Lưu event log / raw để phát lại"]
    G --> D
~~~

**Hợp với:** cảnh báo vận hành, giám sát gian lận, tồn kho cần phản ứng trong vài phút hoặc luồng sự kiện liên tục có tải đỉnh lớn.

**Ưu điểm:** giảm thời gian chờ giữa sự kiện và cập nhật; có thể cung cấp dữ liệu theo từng vi lô hoặc liên tục. **Đổi lại:** phải quản lý event time, out-of-order events, checkpoint, retry, idempotency, trạng thái tính toán, lịch sử và cách khôi phục sau lỗi. Streaming không bảo đảm tất cả báo cáo cuối kỳ đã đầy đủ; vẫn cần quy trình chốt và đối soát.

**Một biến thể thực dụng** là giữ **nạp lô làm đường dữ liệu chính xác phục vụ chốt kỳ**, đồng thời dùng streaming cho số liệu điều hành tạm tính. Khi đó cần làm rõ báo cáo nào dùng số tạm tính, báo cáo nào là số đã đối soát, và tránh cộng hai đường dữ liệu như hai nguồn doanh thu độc lập.

### 5.4. Bảng quyết định nhanh

| Tiêu chí | A — Batch/object storage | B — Managed warehouse | C — Streaming + serving |
|---|---|---|---|
| Mức cập nhật phù hợp | Giờ dài/ngày | Thường theo giờ; có thể ngắn hơn | Phút hoặc giây nếu thiết kế đáp ứng |
| Tập truy vấn BI nhiều chiều | Cần engine/tầng phục vụ phù hợp | Thường thuận lợi với SQL và datamart | Cần tầng phục vụ; stream không thay warehouse |
| Chi phí hạ tầng ban đầu | Có thể thấp | Theo mức sử dụng và cấu hình | Thường thêm bus, processor, trạng thái |
| Phần vận hành tự làm | Lịch batch, file, partition, kiểm tra | Pipeline, mô hình, chi phí, SLA | Tất cả phần dữ liệu cùng retry, checkpoint, trạng thái |
| Dễ khôi phục/đối soát | Có thể nạp lại theo lô | Phụ thuộc lịch sử và snapshot | Cần thiết kế replay, ordering, idempotency |
| Rủi ro phổ biến | Chậm cập nhật và query raw | Compute/query phát sinh ngoài dự toán | Phức tạp, sai số khi sự kiện đến muộn |

Đây là **so sánh đặc tính điển hình**, không phải bảo đảm hiệu năng hay báo giá. Cùng một nền tảng có thể được cấu hình để chạy nhiều kiểu kiến trúc.

## 6. Lập mô hình ngân sách và tổng chi phí sở hữu (TCO)

**Không chọn phương án chỉ theo giá lưu trữ/GB.** Một kiến trúc phải được đánh giá bằng chi phí vận hành để duy trì độ trễ, truy vấn, chất lượng và khả năng khôi phục.

~~~text
TCO vận hành/tháng
  = lưu trữ + compute xử lý/query + nạp/truyền dữ liệu
    + giám sát + công sức vận hành + các khoản phí khác nếu có

Ngân sách có dự phòng
  = chi phí cơ sở + dự phòng biến động tải/giá và sự cố
~~~

| Nhóm chi phí | Ví dụ cách phát sinh | Cách kiểm soát |
|---|---|---|
| **Storage** | GB lưu dữ liệu nóng/lạnh, bản sao, phiên bản, snapshot, backup | Retention, nén, partition, vòng đời dữ liệu. |
| **Compute/Query** | Worker/warehouse hoạt động, lượng quét, chạy SQL, transform, refresh | Autosuspend/auto-scale phù hợp, tối ưu query, aggregate, quota. |
| **Ingestion/Network** | Connector, API, CDC, event bus, số bản ghi, truyền dữ liệu ra ngoài | Nạp tăng dần, giảm chuyển dữ liệu không cần thiết, quản lý lịch. |
| **Orchestration/Monitoring** | Lịch chạy, log, cảnh báo, lưu lịch sử vận hành | Thiết kế mục tiêu quan sát, tránh giữ log vô hạn. |
| **BI/Licensing** | Người dùng, dung lượng/compute của công cụ BI, gateway | Đối chiếu license đang có; tính chi phí tăng người dùng. |
| **Con người** | Xây dựng và vận hành pipeline, xử lý sự cố, kiểm tra số liệu | Tự động hóa, runbook, lựa chọn managed service phù hợp đội. |
| **Rủi ro/khôi phục** | Nạp lại, lưu bản chụp, chạy bổ sung, năng lực dự phòng | Diễn tập backfill và kiểm soát phần ngân sách dự phòng. |

Giá triển khai ban đầu, migration, đào tạo và thay đổi báo cáo thường là **chi phí một lần**. Nên trình bày **riêng** với chi phí định kỳ và nêu rõ khi nào lãnh đạo muốn phân bổ chi phí một lần vào TCO theo 12 hoặc 24 tháng. Nếu ngân sách tính cả chi phí một lần được phân bổ, phương án tối ưu có thể khác phương án tối ưu theo hóa đơn hằng tháng.

### Vì sao cần phân tích độ nhạy?

Chi phí thay đổi khi số query, dung lượng, lịch chạy, thời gian warehouse không nghỉ và dữ liệu lịch sử tăng. Hãy thử ít nhất ba trường hợp: **cơ sở**, **tải cao hơn dự kiến** và **sự cố phải chạy lại dữ liệu**. Một giải pháp vừa khít ngân sách cơ sở nhưng không còn tiền xử lý tăng trưởng có thể tạo rủi ro phát hành báo cáo.

Khi so sánh dịch vụ thật, kiểm tra bảng giá/điều kiện tại thời điểm mua và chạy thử workload. Các con số trong các ví dụ dưới đây là **giả định học tập để tập ra quyết định**, tuyệt đối không phải đơn giá hay cam kết của bất kỳ nhà cung cấp nào.

## 7. Bài toán mẫu: chọn kiến trúc cho dashboard bán hàng

### 7.1. Dữ kiện và mục tiêu

Giả sử công ty có website và cửa hàng, muốn lập báo cáo doanh thu, đơn hàng và backlog cho quản lý trên Power BI hoặc Looker. Quy ước nghiệp vụ về doanh thu, giao dịch hợp lệ và ngày chốt đã được nhóm BI thống nhất.

| Đầu vào bài toán | Giá trị giả định |
|---|---|
| Dữ liệu thô mới, đã nén | **300 GB/tháng**, phân bố không đều |
| Giữ lịch sử dữ liệu thô | **12 tháng** |
| Dữ liệu sạch/tổng hợp bổ sung | **50%** dung lượng thô |
| P95 độ trễ giao dịch → dashboard | **≤ 120 phút** |
| P95 thời gian phản hồi truy vấn | **≤ 8 giây** |
| Người dùng đồng thời cần phục vụ | **≥ 25** |
| Trần vận hành định kỳ | **5.000 USD/tháng** |
| Phạm vi trần | Hạ tầng, pipeline, monitoring và nhân công vận hành giả định; **không gồm** chi phí triển khai một lần và license BI sẵn có |

Ước lượng sơ bộ ở trạng thái lưu trữ ổn định: **3.600 GB thô + 1.800 GB lớp sạch/tổng hợp = 5.400 GB (5,4 TB)**. Khối lượng nạp trung bình theo 30 ngày là **10 GB/ngày**. Cần đo bổ sung tải đỉnh theo giờ và phân bố truy vấn thực tế; không dùng số 10 GB/ngày làm căn cứ duy nhất.

Ba phương án được nhóm kỹ thuật ước lượng bằng workload **minh họa** (P95 dự kiến cần xác nhận qua thử nghiệm):

| Tiêu chí | A: Batch + object storage | B: Managed warehouse, ELT mỗi giờ | C: Stream + kho phục vụ |
|---|---:|---:|---:|
| P95 độ trễ đầu-cuối dự kiến | 9 giờ | **80 phút** | 7 phút |
| P95 phản hồi query dự kiến | 14 giây | **4 giây** | 2 giây |
| Số người dùng đồng thời thiết kế | 10 | **30** | 50 |
| Chi phí storage/tháng | 400 USD | 650 USD | 750 USD |
| Chi phí compute/tháng | 700 USD | 2.000 USD | 2.700 USD |
| Chi phí nạp/truyền/stream/tháng | 250 USD | 600 USD | 1.800 USD |
| Monitoring/tháng | 150 USD | 300 USD | 550 USD |
| Công sức vận hành/tháng | 700 USD | 850 USD | 1.300 USD |
| **Tổng định kỳ/tháng** | **2.200 USD** | **4.400 USD** | **7.100 USD** |

### 7.2. Loại phương án không đạt ràng buộc

- **A** rẻ nhất nhưng không đạt cả độ trễ 120 phút, query 8 giây và mức đồng thời 25 người trong giả định này. Có thể tối ưu hoặc đổi mức phục vụ rồi đo lại, nhưng **không nên chọn cấu hình A đang khảo sát** để đáp ứng SLA.
- **B** đạt 80 ≤ 120 phút, 4 ≤ 8 giây, 30 ≥ 25 người; chi phí 4.400 ≤ 5.000 USD/tháng. Đây là **ứng viên phù hợp nhất trong ba cấu hình mẫu**.
- **C** đạt các yêu cầu tốc độ nhưng 7.100 > 5.000 USD/tháng, vượt ngân sách **2.100 USD**. Chỉ xem lại nếu yêu cầu đổi thành gần thời gian thực hoặc được duyệt ngân sách mới.

**Khoảng ngân sách còn lại của B**: 5.000 − 4.400 = **600 USD**, bằng **12% trần ngân sách**. Dù đúng yêu cầu cơ sở, phương án này còn ít dư địa nếu compute tăng. Cần thực hiện thử nghiệm có đại diện cho giờ cao điểm và phân tích độ nhạy.

### 7.3. Kiểm tra độ nhạy đối với compute

Giữ các chi phí khác của B ở **2.400 USD/tháng** (650 + 600 + 300 + 850). Compute cơ sở 2.000 USD. Khi compute tăng:

| Kịch bản compute | Compute/tháng | Tổng chi phí B | So với trần 5.000 USD |
|---|---:|---:|---|
| Cơ sở | 2.000 USD | **4.400 USD** | Còn 600 USD |
| Tăng 25% | 2.500 USD | **4.900 USD** | Còn 100 USD |
| Tăng 50% | 3.000 USD | **5.400 USD** | **Vượt 400 USD** |

Như vậy, **quyết định có điều kiện** là chạy thử B, bật cảnh báo ngân sách, tối ưu các query lớn, đặt hạn mức/quy tắc chạy compute, và giám sát tăng trưởng. Nếu mức tăng tải 50% là kịch bản thường xuyên, cần cải tiến workload hoặc điều chỉnh trần ngân sách **trước khi cam kết SLA**.

Giả sử triển khai B còn tốn một lần **12.000 USD**, nếu doanh nghiệp muốn phân bổ đều 12 tháng thì thêm **1.000 USD/tháng** về mặt phân tích TCO, thành **5.400 USD/tháng tương đương** trong năm đầu. Phương án B khi đó **vượt trần 5.000 USD** nếu trần được định nghĩa bao gồm phần chi phí triển khai phân bổ. Bài toán ban đầu đã quy định trần chỉ cho vận hành định kỳ, nên **không được âm thầm đổi phạm vi ngân sách** khi kết luận.

### 7.4. Kiến trúc đề xuất và điều kiện đi vào vận hành

~~~mermaid
flowchart LR
    A["Nguồn đơn hàng / thanh toán / cửa hàng"] --> B["CDC hoặc batch connector"]
    B --> C["Landing/raw bất biến + ingest watermark"]
    C --> D["Kiểm tra schema, khử lặp, chuẩn hóa"]
    D --> E["Managed warehouse: fact, dimension, datamart"]
    E --> F["Semantic layer: KPI được duyệt"]
    F --> G["Power BI / Looker / Tableau / Excel"]
    C --> H["Đối soát nguồn và lưu sự kiện đến muộn"]
    H --> E
~~~

Lịch nạp và biến đổi theo giờ phải được **đo end-to-end**, kể cả thời gian chờ lịch, pipeline, mô hình BI refresh và cache. Cần một chế độ phát hành số liệu **tạm tính trong ngày** và **đã chốt sau đối soát**. Mặc dù ví dụ chọn B theo SLA, không có nghĩa cấu hình mặc định của một sản phẩm thương mại sẽ tự đạt P95 80 phút hoặc 30 người dùng đồng thời.

## 8. Các quyết định kỹ thuật ảnh hưởng độ trễ và chi phí

### 8.1. Full refresh hay incremental load?

**Full refresh** đọc và tính lại toàn bộ dữ liệu trong mỗi lần chạy, đơn giản về logic nhưng ngày càng tốn thời gian và chi phí khi lịch sử lớn. **Incremental load** chỉ xử lý dữ liệu mới hoặc được thay đổi, giảm tải nhưng cần khóa, dấu watermark, CDC, vùng thời gian dự phòng và khả năng chạy lại an toàn.

Ví dụ minh họa cách chọn phạm vi biến đổi theo **thời điểm nhận** (PostgreSQL; bảng và tên cột chỉ dùng để học):

~~~sql
-- Hai mốc UTC là biên đã được lưu sau một lần chạy thành công.
-- Khoảng nửa mở [start, end) ngăn cùng một bản ghi thuộc hai lô liền nhau.
SELECT
    source_event_id,
    order_id,
    event_type,
    event_at_utc,
    ingested_at_utc,
    source_version
FROM landing_order_events
WHERE ingested_at_utc >= TIMESTAMPTZ '2026-06-03 08:00:00+00'
  AND ingested_at_utc <  TIMESTAMPTZ '2026-06-03 09:00:00+00';
~~~

Đây chỉ là **bước chọn dữ liệu đầu vào**, chưa phải toàn bộ pipeline. Phải xác minh watermark của nguồn được bảo toàn, bản ghi được ghi vào landing trước khi đóng mốc, có thể xử lý lại khi job thất bại, và dùng **MERGE/upsert hoặc cơ chế idempotent** phù hợp. Những bản ghi đến muộn có event_at cũ nhưng ingested_at mới vẫn được thu nhận nhờ lọc theo ingested_at; sau đó logic nghiệp vụ phải quyết định kỳ nào được điều chỉnh. Với nguồn có cập nhật/xóa, cần xử lý CDC và phiên bản, không chỉ APPEND.

Với các hệ thống có khả năng ghi chậm hoặc xảy ra trường hợp watermark không phản ánh đủ bản ghi, có thể tái xử lý một khoảng thời gian chồng lặp rồi khử trùng bằng khóa và phiên bản. Không tự khẳng định tăng tần suất chạy là đã giải quyết mọi vấn đề đến muộn.

### 8.2. ELT, phân tầng và mô hình dữ liệu

Một cấu trúc dễ kiểm soát:

| Tầng | Dữ liệu lưu | Mục tiêu |
|---|---|---|
| **Raw / landing** | Bản ghi gần nguồn nhất, khóa sự kiện, event time, ingestion time | Truy vết, nạp lại, đối soát thay đổi. |
| **Clean / validated** | Loại trùng có kiểm soát, chuyển kiểu, mã hóa chuẩn, nhãn lỗi | Dùng chung định nghĩa dữ liệu đáng tin. |
| **Curated / mart** | Fact, dimension, snapshot và bảng tổng hợp theo grain | Tăng hiệu năng query, chuẩn KPI và dữ liệu dashboard. |
| **Semantic / reporting** | Measure, lọc nghiệp vụ, lịch dữ liệu và phân quyền | Excel/Power BI/Tableau/Looker dùng chỉ số nhất quán. |

Raw cần giữ đủ thông tin để kiểm toán nhưng không có nghĩa được quyền lưu mọi dữ liệu cá nhân vô hạn. Phải áp dụng chính sách bảo mật, quyền hạn, thời gian lưu và xóa dữ liệu phù hợp quy định đã được tổ chức phê duyệt.

Một bảng fact được chia partition theo business_date giúp giảm quét khi xem một tháng, nhưng việc nạp bản ghi có business_date cũ sau giờ chốt cần khả năng cập nhật phân vùng cũ. Truy vấn theo trường không ăn theo partition có thể vẫn quét rộng. Cần xác minh **plan thực tế** trước khi khẳng định chi phí giảm.

### 8.3. Lớp phục vụ BI có thể là điểm nghẽn

Power BI có chế độ lưu dữ liệu nhập vào mô hình, truy vấn trực tiếp hoặc kết hợp; Tableau và Looker cũng có những cách truy vấn/lưu kết quả khác nhau. Quyết định dùng cache, import, extract hay truy vấn trực tiếp ảnh hưởng cả **độ mới, chi phí, quyền truy cập và P95 query**. Mỗi cơ chế cần được cấu hình/đo cụ thể, tránh giả định “warehouse cập nhật là dashboard đã thấy ngay”.

Nếu cần đồng thời độ mới vài phút và phân tích nhiều năm, có thể dùng **lớp nóng cho kỳ gần đây** và **lớp lịch sử đã tổng hợp**; khi kết hợp phải bảo đảm không đếm trùng ranh giới ngày/tháng và có một quy tắc KPI duy nhất.

## 9. Kiểm thử kiến trúc trước khi quyết định mua hoặc triển khai

### 9.1. Proof of concept (PoC) cần kiểm tra gì?

PoC chỉ có giá trị khi có dữ liệu và tải đại diện. Một thử nghiệm ngắn có thể dùng dữ liệu đã được ẩn thông tin nhạy cảm hoặc bộ dữ liệu kiểm thử có phân bố tương tự, bao gồm:

1. **Khối lượng đúng:** thử phần dữ liệu đủ lớn, giữ hình dạng schema và tỷ lệ cập nhật/xóa; kiểm tra cả tháng cao điểm và lịch sử.
2. **Truy vấn thật:** chạy các dashboard quan trọng, filter phổ biến, truy vấn nặng, đồng thời ở mức dự kiến và lịch refresh của công cụ BI.
3. **Độ trễ:** gắn dấu thời gian cho cùng giao dịch tại nguồn, landing, mart và dashboard; đo P50/P95 và tỷ lệ đúng SLA theo toàn tuyến.
4. **Chất lượng:** so số đơn, số tiền, trạng thái và ngày nghiệp vụ với nguồn có thẩm quyền; thử bản ghi trùng, đến muộn, schema thay đổi.
5. **Khôi phục:** mô phỏng job thất bại giữa chừng, mất kết nối, nạp lại cùng lô, điều chỉnh kỳ đã chốt; xác minh không mất/ghi đôi.
6. **Chi phí:** ghi storage, compute, nạp/truyền, mỗi lượt refresh và công vận hành; chuẩn hóa về một tháng theo lịch chạy dự kiến.
7. **Bảo mật:** xác minh người dùng chỉ thấy dữ liệu theo quyền, nguồn có thể truy vết và lịch sử không bị mất khi đổi phiên bản.

**Không tuyên bố đạt SLA chỉ vì trung bình nhanh.** Ví dụ P95 query 4 giây phải được đo từ một mẫu truy vấn đủ đại diện, ở đúng mức đồng thời; đồng thời cần báo các truy vấn thất bại/timeouts, thay vì loại chúng khỏi kết quả khiến phân vị trông đẹp hơn.

### 9.2. Bộ chỉ số theo dõi sau khi triển khai

| Nhóm | Chỉ số vận hành | Cách sử dụng |
|---|---|---|
| Độ mới | P95 event-to-dashboard, mốc sự kiện cuối đã có trong mart và BI | Xác nhận nguồn và dashboard đồng bộ đúng hạn. |
| Tải | Ingest GB/giờ, events/giây đỉnh, queue backlog, compute time | Phát hiện nghẽn, lập kế hoạch năng lực. |
| Truy vấn | P95 response, concurrency, failure rate, bytes scanned/query | Điều chỉnh mô hình và giới hạn chi phí. |
| Chất lượng | Tỷ lệ đầy đủ, trùng ID, lỗi schema, chênh số tiền đối soát | Ngăn phát hành khi số liệu không tin cậy. |
| Ổn định | Tỷ lệ job đúng giờ, thời gian xử lý sự cố, lần nạp lại | Đánh giá tính vận hành lâu dài. |
| Chi phí | Cost theo nguồn/dashboard/workload, chi phí ngày, dự báo cuối tháng | Cảnh báo trần, tìm query hoặc lịch chạy bất thường. |

Mỗi chỉ số cần **mốc đo, định nghĩa mẫu số, lịch cảnh báo, owner và đường xử lý**. Với KPI tài chính, cần phân biệt trạng thái tạm tính và kỳ được phê duyệt sau chốt. Nếu một bản ghi đến muộn khiến số tháng cũ thay đổi, giữ lịch sử phiên bản hoặc snapshot để giải thích.

## 10. Quy trình ra quyết định kiến trúc theo từng bước

Có thể dùng trình tự dưới đây như một cuộc họp thiết kế giữa BI, Data, hạ tầng và đại diện nghiệp vụ:

1. **Chốt mục tiêu:** danh sách quyết định mà báo cáo phục vụ, chỉ số, kỳ nghiệp vụ, số người dùng và độ trễ chấp nhận được.
2. **Đo hiện trạng:** dung lượng raw, tỷ lệ nén, lịch sử cần giữ, điểm nóng truy vấn, tải đỉnh và số liệu đến muộn.
3. **Loại theo ràng buộc cứng:** không đưa phương án trượt SLA hoặc vượt trần ngân sách vào danh sách đáp ứng, trừ khi có thay đổi yêu cầu được duyệt.
4. **Đánh giá TCO và vận hành:** so sánh chi phí định kỳ, chi phí một lần, kỹ năng cần có, công nạp lại, độ tin cậy và khả năng mở rộng.
5. **Chạy PoC có thước đo:** kiểm chứng P95 toàn tuyến, P95 truy vấn, concurrency, đối soát, khôi phục và hóa đơn mô phỏng.
6. **Đặt điều kiện phát hành:** định nghĩa chất lượng tối thiểu, trạng thái tạm tính, giờ chốt, owner, giám sát và cảnh báo chi phí.
7. **Quyết định và ghi giả định:** lưu kiến trúc được chọn, các phương án đã loại, số liệu nền, ngân sách dự phòng, tác nhân có thể làm thay đổi quyết định và kỳ đánh giá lại.

**Quyền chọn công nghệ nên đi sau quyền chốt nghiệp vụ.** Nếu mục tiêu là dashboard bán hàng theo ngày, cơ chế gần thời gian thực có thể tăng độ phức tạp mà không giúp ra quyết định tốt hơn. Nếu hệ thống phục vụ cảnh báo rủi ro trong vài phút, chờ báo cáo đêm dù tiết kiệm có thể khiến sản phẩm không đáp ứng yêu cầu.

## 11. Bài tập thực hành và tự đối chiếu

Một đội BI đang chọn kiến trúc cho báo cáo đơn hàng. Dữ liệu thô đã nén tăng **500 GB/tháng**, cần giữ **18 tháng**, dữ liệu sạch và tổng hợp bổ sung bằng **40% dung lượng thô**. Yêu cầu: **P95 độ trễ đầu-cuối ≤ 4 giờ**, **P95 query ≤ 10 giây**, phục vụ **ít nhất 20 người dùng đồng thời**, ngân sách vận hành định kỳ **≤ 6.000 USD/tháng**. Chưa tính chi phí triển khai một lần và license BI. Số liệu ba cấu hình sau là **giả định minh họa**, phải đo lại trước khi triển khai thật:

| Phương án | P95 dữ liệu lên dashboard | P95 query | Đồng thời | Chi phí/tháng |
|---|---:|---:|---:|---:|
| **X: Batch** | 6 giờ | 12 giây | 15 | 2.500 USD |
| **Y: Warehouse + incremental** | 90 phút | 6 giây | 25 | 5.200 USD |
| **Z: Streaming + serving** | 12 phút | 3 giây | 60 | 7.800 USD |

Riêng Y, chi phí compute là **1.800 USD/tháng**, phần chi phí khác là **3.400 USD/tháng**.

**Yêu cầu:**

1. Ước lượng dung lượng raw ở trạng thái lưu trữ ổn định và tổng dung lượng logic raw + dữ liệu sạch/tổng hợp.
2. Chọn phương án đáp ứng đủ **bốn** ràng buộc và giải thích vì sao hai phương án còn lại không phù hợp cấu hình hiện tại.
3. Tính khoảng dự phòng tiền và tỷ lệ so với trần 6.000 USD của phương án được chọn.
4. Nếu compute Y tăng **30%** rồi **50%**, tổng chi phí tương ứng là bao nhiêu, có vượt trần không?
5. Nêu hai kiểm tra phải chạy trong PoC để kết luận phương án đáp ứng báo cáo BI đáng tin.

### Đáp án tự đối chiếu

| Nội dung | Phép tính và kết quả |
|---|---|
| Dữ liệu raw giữ 18 tháng | 500 × 18 = **9.000 GB = 9 TB**. |
| Dữ liệu sạch/tổng hợp bổ sung | 9.000 × 40% = **3.600 GB = 3,6 TB**. |
| Tổng dung lượng logic | 9.000 + 3.600 = **12.600 GB = 12,6 TB**. |
| Phương án đáp ứng ràng buộc | **Y**: 90 phút ≤ 4 giờ, 6 giây ≤ 10 giây, 25 ≥ 20, 5.200 ≤ 6.000 USD. |
| Vì sao loại X/Z | **X** trượt độ trễ, thời gian query và concurrency; **Z** vượt trần 1.800 USD/tháng. |
| Dự phòng Y | 6.000 − 5.200 = **800 USD**, tương đương **13,33%** trần ngân sách. |
| Compute Y tăng 30% | 3.400 + 1.800 × 1,30 = **5.740 USD**, còn **260 USD**. |
| Compute Y tăng 50% | 3.400 + 1.800 × 1,50 = **6.100 USD**, **vượt 100 USD**. |

Hai kiểm tra PoC có thể chọn: (a) đo P95 từ sự kiện nguồn tới lúc dashboard dùng dữ liệu đó ở **tải cao điểm và đúng mức đồng thời**; (b) đối soát tổng số đơn/doanh thu với nguồn chuẩn sau khi thử trùng bản ghi, dữ liệu đến muộn và nạp lại. Cũng cần xác minh hóa đơn theo workload thử nghiệm; chỉ số P95 và chi phí trong bảng bài tập không phải cam kết hiệu năng/giá của một sản phẩm.

## 12. Ghi nhớ

Để chọn kiến trúc kho dữ liệu hiệu quả, hãy biến yêu cầu thành **khối lượng mới/lịch sử, tải đỉnh, P95 độ trễ dữ liệu, P95 truy vấn, mức đồng thời và trần chi phí có phạm vi rõ ràng**. Phương án batch, managed warehouse hoặc streaming đều có chỗ đứng khi đáp ứng đúng nhu cầu. Kết quả chọn lựa phải đi kèm mô hình dữ liệu, quy tắc kiểm soát chất lượng, cơ chế nạp lại, theo dõi ngân sách và thử nghiệm bằng dữ liệu thực tế. Nhờ đó, các báo cáo trong Excel, Power BI, Tableau hoặc Looker có thể đủ nhanh, nhất quán và duy trì được trong ngân sách đã duyệt.
