# Tổ chức phân vùng, lưu trữ và tài nguyên truy vấn

Trong **Business Intelligence (BI)**, kho dữ liệu không chỉ là nơi tập hợp bảng từ POS, ERP, CRM và các tệp báo cáo. Kho còn phải cung cấp **số liệu đúng, có thể truy vết và đủ nhanh** để người sử dụng ra quyết định: báo cáo doanh thu buổi sáng cần hoàn tất trước giờ họp, dashboard vận hành phải phản hồi tốt khi nhiều người cùng truy cập, còn bộ phận phân tích cần khai thác lịch sử mà không làm gián đoạn giao dịch.

Một thiết kế có bảng và KPI chính xác vẫn có thể thất bại nếu mỗi lần mở dashboard phải quét toàn bộ dữ liệu nhiều năm, các lô ETL tranh tài nguyên với truy vấn của người dùng hoặc chi phí lưu trữ và xử lý tăng không kiểm soát.

Bài học này hướng dẫn ba nhóm quyết định khi thiết kế **kho dữ liệu phục vụ BI**:

1. **Phân vùng dữ liệu (partitioning):** chia dữ liệu thế nào để truy vấn chỉ cần đọc phần phù hợp?
2. **Tổ chức lưu trữ (storage layout):** dùng định dạng, mức chi tiết, phân lớp lưu trữ và quy tắc vòng đời nào?
3. **Quản lý tài nguyên truy vấn (query resource management):** phân bổ tính toán, bộ nhớ, I/O và độ đồng thời ra sao để báo cáo đáp ứng thời gian, chi phí và độ tin cậy đã cam kết?

Các nguyên tắc áp dụng cho kho dữ liệu quan hệ, cloud data warehouse, lakehouse và các mô hình dữ liệu dùng trong **Excel, Power BI, Tableau hoặc Looker**. Cú pháp cấu hình cụ thể tùy nền tảng và phiên bản; cần kiểm tra khả năng thực tế của hệ thống trước khi áp dụng.

## 1. Bắt đầu từ nhu cầu báo cáo và đặc điểm dữ liệu

Không nên quyết định phân vùng theo tháng hay theo ngày chỉ vì “thường người ta làm vậy”. Hãy ghi rõ **truy vấn nào là quan trọng**, dữ liệu tăng với tốc độ nào và thời hạn phục vụ người dùng.

Ví dụ một nhà bán lẻ cần:

- Báo cáo **doanh thu bán, hoàn và doanh thu thuần** theo ngày, cửa hàng và nhóm sản phẩm.
- Dashboard xem **7 ngày gần nhất** hoặc **tháng hiện tại**, có bộ lọc cửa hàng.
- Số liệu ngày D phải sẵn sàng trước **08:00 ngày D+1**, theo **Asia/Ho_Chi_Minh**.
- Truy vấn lịch sử đến **12 tháng** để phân tích xu hướng, thỉnh thoảng truy vấn **24 tháng** để đối soát.
- Dữ liệu mới có thể đến muộn hoặc phát sinh điều chỉnh kỳ cũ.

Giả sử fact_sales_event có **1.200.000 dòng sự kiện/ngày**, mỗi dòng trung bình **250 byte trước nén**, và hệ thống lưu dữ liệu dạng cột đạt **tỷ lệ nén giả định 3:1**.

| Phép tính ước lượng | Kết quả |
|---|---:|
| 1 ngày | 1.200.000 dòng |
| 7 ngày | 8.400.000 dòng |
| 365 ngày | 438.000.000 dòng |
| Dung lượng logic thô mỗi ngày | 1.200.000 × 250 = **300 MB** (đơn vị thập phân) |
| Dung lượng logic thô một năm | 438.000.000 × 250 = **109,5 GB** |
| Dung lượng nén một năm nếu đạt 3:1 | 109,5 ÷ 3 = **36,5 GB** |
| Phần dòng của 7 ngày so với 365 ngày | 7 ÷ 365 × 100% ≈ **1,92%** |

**Đây là mô hình tính toán minh họa, không phải thông số của một hệ thống thực.** Dung lượng vật lý còn phụ thuộc loại cột, mức nén, file metadata, chỉ mục, bản sao, lịch sử, snapshot và định dạng. Tỷ lệ 1,92% chỉ nói rằng một tuần có khoảng 1,92% số dòng của một năm trong giả định tăng đều; nó **không bảo đảm** hệ thống sẽ đọc đúng 1,92% số byte hoặc chạy nhanh hơn 52 lần.

### Hồ sơ truy vấn (workload profile)

Trước khi chọn cách lưu trữ, nên thu thập tối thiểu:

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| Grain của fact | Một dòng là đơn, dòng hàng, khoản thanh toán hay sự kiện bán/hoàn? |
| Bộ lọc phổ biến | Ngày kinh doanh, cửa hàng, mã sản phẩm, kênh, khu vực? |
| Độ rộng truy vấn | Thường đọc 7 ngày, 30 ngày hay toàn bộ lịch sử? |
| Độ đồng thời | Có bao nhiêu người và bao nhiêu biểu đồ cùng gọi truy vấn? |
| Dữ liệu đến muộn | Có sửa dữ liệu của ngày trước, tháng trước hoặc xa hơn không? |
| Thời gian trả kết quả | Truy vấn tương tác cần phản hồi trong mấy giây? |
| Lịch xử lý | Nạp/biến đổi và kiểm tra dữ liệu chạy vào giờ nào? |
| Quyền và lưu giữ | Có dữ liệu cá nhân, hạn lưu, vùng dữ liệu hoặc yêu cầu kiểm toán không? |

**Grain và định nghĩa KPI phải đúng trước khi tối ưu tốc độ.** Một JOIN làm nhân doanh thu không trở nên đúng chỉ vì đã dùng phân vùng và cache.

## 2. Phân vùng dữ liệu là gì?

**Partitioning** là cách chia một bảng hoặc tập dữ liệu thành các phần theo quy tắc, thường dựa trên **ngày/tháng, số nguyên, phạm vi giá trị hoặc hàm băm**. Hệ thống có thể quản lý phân vùng như đối tượng vật lý riêng, nhóm file hoặc metadata trỏ đến các phần dữ liệu.

Ví dụ bảng fact_sales_event được phân vùng theo **business_date**:

~~~text
fact_sales_event
  business_date = 2026-11-05  -> dữ liệu ngày 05/11
  business_date = 2026-11-06  -> dữ liệu ngày 06/11
  business_date = 2026-11-07  -> dữ liệu ngày 07/11
  ...
~~~

Nếu người dùng lọc từ ngày 05/11 đến hết 11/11, hệ thống hỗ trợ **partition pruning** có thể loại bỏ các phân vùng nằm ngoài khoảng cần đọc.

### Phân vùng không phải chỉ mục, clustering hay sharding

| Kỹ thuật | Bản chất | Tác dụng chính |
|---|---|---|
| **Partitioning** | Chia dữ liệu thành phần có ranh giới cụ thể | Bỏ qua phần dữ liệu không liên quan, quản lý vòng đời theo phần |
| **Clustering / sort / data organization** | Đặt các dòng có giá trị liên quan gần nhau trong vùng/file | Giảm khối dữ liệu phải đọc qua thống kê, locality hoặc cơ chế skip |
| **Index** | Cấu trúc hỗ trợ tìm bản ghi hoặc phạm vi giá trị | Tăng tốc một số truy vấn khi engine có và sử dụng chỉ mục phù hợp |
| **Sharding** | Phân dữ liệu lên các nút/hệ thống độc lập theo một quy tắc | Mở rộng phân tán hoặc phân tải, tăng yêu cầu điều phối |
| **Materialized view / bảng tổng hợp** | Lưu trước kết quả tính toán | Trả nhanh các phép tổng hợp lặp lại, đổi lại chi phí cập nhật |

Các công cụ có thể dùng tên khác nhau hoặc tự động tổ chức dữ liệu mà không cho người dùng khai báo partition theo cách truyền thống. Không nên suy rằng mọi hệ quản trị đều hỗ trợ đồng thời tất cả kỹ thuật trong bảng.

### Đơn vị phân vùng và granularity

Nếu dựa trên thời gian, hai thiết kế thông dụng là:

- **Theo tháng:** ít phân vùng hơn, thuận tiện báo cáo tháng và thao tác lưu trữ theo tháng. Truy vấn chỉ 1–2 ngày có thể vẫn phải đọc dữ liệu thuộc phân vùng của cả tháng nếu không có kỹ thuật loại trừ bổ sung.
- **Theo ngày:** hỗ trợ tốt truy vấn ngắn hạn và sửa một ngày cụ thể, nhưng tăng số lượng phân vùng và metadata. Khi dữ liệu rất ít mỗi ngày, cách chia này có thể tạo nhiều phần/file nhỏ.

Chọn đơn vị theo **khối lượng dữ liệu mỗi phần, mẫu truy vấn, cách nạp lại và khả năng quản lý metadata**. Không có một ngưỡng số ngày hoặc kích thước phù hợp với mọi sản phẩm.

## 3. Chọn khóa phân vùng đúng nghĩa nghiệp vụ

Với báo cáo doanh thu, ba loại ngày dễ bị nhầm:

- **event_at_utc:** thời điểm nghiệp vụ xảy ra, chuẩn UTC.
- **business_date:** ngày dùng để phân tích theo múi giờ và quy tắc doanh nghiệp.
- **ingest_date:** ngày hệ thống dữ liệu nhận hoặc nạp bản ghi.

Giả sử một đơn được thanh toán lúc **2026-11-05 18:30:00Z**, tương ứng **01:30 ngày 06/11/2026 tại Việt Nam**. Giao dịch này phải thuộc **business_date = 06/11/2026** nếu báo cáo quy định ngày kinh doanh theo Asia/Ho_Chi_Minh.

Nếu người quản lý thường lọc doanh thu theo **business_date**, có thể cân nhắc phân vùng fact phục vụ báo cáo theo trường đó. Tuy nhiên, dữ liệu nhận ngày 08/11 vẫn có thể là giao dịch thuộc ngày 06/11: **partition của curated fact theo ngày kinh doanh** và **partition của landing theo ngày nạp** có thể khác nhau hoàn toàn.

### So sánh các lựa chọn khóa

| Khóa phân vùng | Phù hợp khi | Nguy cơ khi chọn sai |
|---|---|---|
| **business_date** | BI thường lọc theo ngày kinh doanh, báo cáo D+1 | Nguồn và BI phải thống nhất múi giờ/cách cắt ngày |
| **event_at_utc** hoặc ngày UTC | Truy vấn kỹ thuật dùng khoảng thời gian UTC, stream theo sự kiện | Một ngày địa phương có thể trải qua hai ngày UTC |
| **ingest_date** | Vùng raw theo lượt nhận và cần phát hiện sự kiện về trễ | Truy vấn doanh thu theo ngày nghiệp vụ phải đọc nhiều ngày nạp |
| **store_id / customer_id** | Chỉ phù hợp trong một số kiến trúc và workload cụ thể | Giá trị có cardinality cao hoặc lệch phân bố tạo rất nhiều phần |
| **Hàm băm khóa** | Một số hệ thống cần phân bố dữ liệu/tải đồng đều | Không tự giúp truy vấn lọc theo ngày nếu ngày không nằm trong quy tắc |

**Không partition mỗi sản phẩm hoặc mỗi khách hàng chỉ vì dashboard có bộ lọc đó.** Số lượng giá trị lớn và không ổn định có thể tạo vô số phân vùng/file nhỏ. Khi thường lọc cửa hàng trong một khoảng ngày, lựa chọn hợp lý hơn có thể là **partition theo ngày, cluster/sort theo cửa hàng** nếu engine hỗ trợ và bằng chứng hiệu năng xác nhận.

## 4. Partition pruning: điều kiện để thực sự giảm quét

**Partition pruning** chỉ có hiệu quả khi optimizer hoặc cơ chế đọc file **nhận ra được điều kiện lọc** trên khóa phân vùng. Vì vậy, cách viết truy vấn là một phần của thiết kế lưu trữ.

Với bảng phân vùng theo **business_date**, truy vấn phù hợp:

~~~sql
SELECT
    business_date,
    store_id,
    SUM(net_amount_vnd) AS net_revenue_vnd
FROM fact_sales_event
WHERE business_date >= DATE '2026-11-06'
  AND business_date <  DATE '2026-11-13'
GROUP BY business_date, store_id;
~~~

Khoảng nửa mở **[06/11, 13/11)** bao phủ 7 ngày 06–12/11. Dùng mốc dưới bao gồm, mốc trên loại trừ giúp tránh nhầm lẫn ở ranh giới ngày/giờ.

Một truy vấn có thể khiến pruning kém hiệu quả trên một số hệ thống:

~~~sql
SELECT SUM(net_amount_vnd)
FROM fact_sales_event
WHERE EXTRACT(MONTH FROM business_date) = 11;
~~~

Truy vấn này **không xác định năm** và áp dụng hàm lên cột phân vùng. Nếu muốn tháng 11/2026, nên dùng điều kiện khoảng thời gian rõ ràng:

~~~sql
SELECT SUM(net_amount_vnd)
FROM fact_sales_event
WHERE business_date >= DATE '2026-11-01'
  AND business_date <  DATE '2026-12-01';
~~~

Một số engine vẫn tối ưu được biểu thức hoặc có partition expression chuyên biệt; đừng dựa vào phỏng đoán. **Kiểm tra execution plan, partition được đọc và bytes scanned** trên nền tảng đang dùng.

### Lưu ý khi dùng thời gian

- Nếu cột partition là DATE, nên lọc trực tiếp cột DATE bằng mốc tương thích.
- Nếu cột partition là TIMESTAMP, dùng khoảng bắt đầu/kết thúc theo **cùng múi giờ và kiểu dữ liệu**; hạn chế chuyển đổi ngầm định trong mệnh đề lọc.
- Không dùng **BETWEEN** với mốc cuối ngày dạng timestamp nếu dễ vô tình bao gồm cả 00:00 ngày hôm sau; khoảng nửa mở thường rõ hơn.
- Nếu report cho người Việt Nam nhưng nguồn có timestamp UTC, xây và kiểm tra **business_date theo Asia/Ho_Chi_Minh** ở lớp chuẩn hóa, không để mỗi dashboard tự chuyển múi giờ theo môi trường chạy.
- Nếu người dùng luôn lọc khoảng ngày, thêm filter này vào truy vấn mặc định hoặc mô hình semantic thay vì quét toàn bộ lịch sử.

## 5. Chọn phân vùng ngày hay tháng bằng phép ước lượng

Với ví dụ **1,2 triệu dòng/ngày** ở mục 1, giả sử dữ liệu trải đều và kích thước nén thực tế gần **100 MB/ngày**.

| Thiết kế | Số phần trong 365 ngày (ước lượng) | Lượng dữ liệu theo phần | Truy vấn 7 ngày |
|---|---:|---|---|
| Theo ngày | 365 phần | Khoảng 100 MB/phần | Có thể loại đến chỉ 7 phần, ~700 MB theo phép tính đơn giản |
| Theo tháng | 12 phần cho một năm đầy đủ | Khoảng 2,8–3,1 GB/tháng | Có thể phải đọc một phần của cả tháng, tùy engine và tổ chức file |
| Không có phân vùng hiệu dụng | Không loại theo ngày | Toàn bộ bảng ~36,5 GB nén | Có thể cần quét nhiều dữ liệu hơn |

**Phần đọc thực tế không thể suy ra hoàn toàn từ bảng này.** Clustering, zone map, bộ nhớ đệm, thống kê file, cách nén, khả năng lọc cột và công nghệ lưu trữ có thể làm bytes scanned khác lớn so với ước lượng. Một dashboard chỉ cần ba cột từ bảng cột cũng có thể không đọc toàn bộ 250 byte logic trên mỗi dòng.

### Quy tắc lựa chọn thực tế

1. Dùng **ngày** khi dữ liệu đủ lớn mỗi ngày, workload nhiều truy vấn ngắn hạn và thường phải nạp/sửa từng ngày.
2. Dùng **tháng** khi dữ liệu ngày rất nhỏ, báo cáo chủ yếu theo kỳ tháng và số lượng phân vùng/ngày gây chi phí metadata đáng kể.
3. Dùng phương thức **tổ chức tự động** của engine khi nó quản lý micro-partitions hoặc metadata và không cần/ngăn cản khai báo partition thủ công.
4. Chỉ tách thêm theo cửa hàng/khu vực khi có bằng chứng workload rõ ràng và kiểm tra không gây **skew**, quá nhiều phân vùng hoặc file nhỏ.
5. Kiểm thử trên dữ liệu và lịch sử đủ đại diện, không kết luận chỉ bằng bảng ước lượng.

### Phân bố lệch (skew)

Nếu cửa hàng CH01 tạo 40% giao dịch còn 99 cửa hàng khác chia nhau 60%, việc phân phối dữ liệu thuần theo store_id có thể khiến một phân vùng hoặc một nút tính toán quá tải. Cần quan sát **số dòng/byte mỗi partition, thời gian xử lý và tính đồng đều khi phân phối**, không chỉ đếm số phân vùng.

## 6. Thiết kế lưu trữ theo lớp dữ liệu và định dạng

Kho dữ liệu thường có nhiều lớp; phân vùng của mỗi lớp nên phục vụ mục đích riêng.

| Lớp | Mục tiêu | Cách tổ chức thường phù hợp |
|---|---|---|
| **Landing/Raw** | Giữ dữ liệu nhận được để đối chiếu và chạy lại | Theo source_system, thời điểm nạp, run_id, tệp/phiên bản; lưu dữ liệu gần nguyên bản |
| **Staging/Standardized** | Chuẩn kiểu, khóa, mã, thời gian, chất lượng | Theo ngày xử lý hoặc ngày sự kiện tùy workload; có trạng thái lỗi và metadata lineage |
| **Curated/Data mart** | Phục vụ KPI và truy vấn của người dùng | Partition phù hợp bộ lọc báo cáo; fact/dimension có grain rõ; chỉ số được phê duyệt |
| **Aggregate/Semantic serving** | Tăng tốc dashboard cần tổng hợp thường xuyên | Tổng hợp theo ngày/cửa hàng/nhóm hàng hoặc materialized view, có quản lý refresh |

**Raw không nhất thiết nên phân vùng theo business_date:** khi hệ thống nhận sự kiện của ngày cũ vào hôm nay, phân vùng theo ngày nạp giúp theo dõi **dữ liệu đến muộn** và lô nhận. Curated có thể phân vùng theo ngày nghiệp vụ để thuận tiện truy vấn báo cáo.

### Row-oriented, columnar và file mở

- **Row-oriented:** thuận tiện với một số tác vụ ghi, tìm dòng hoặc xử lý giao dịch. Có thể dùng cho kho phân tích nhỏ, nhưng khi tổng hợp nhiều dòng chỉ lấy vài cột thì hiệu quả phụ thuộc chỉ mục và engine.
- **Columnar storage:** lưu các giá trị cùng cột gần nhau, thường có lợi cho SUM, GROUP BY và việc chỉ đọc một số cột; hỗ trợ nén theo đặc điểm dữ liệu. Kết quả còn phụ thuộc phân vùng, thống kê và độ phân tán.
- **Parquet/ORC trong lake/lakehouse:** các định dạng cột phổ biến cho dữ liệu phân tích; có metadata theo file/nhóm dòng để hỗ trợ đọc chọn lọc tùy engine.
- **CSV/XLSX:** phù hợp nhập/xuất trao đổi hoặc bộ dữ liệu nhỏ, không nên mặc định là bố cục lưu trữ tối ưu của kho truy vấn quy mô lớn; cần kiểm soát kiểu và định dạng vùng.
- **Định dạng bảng có metadata giao dịch:** khi dùng một lakehouse hỗ trợ version, cập nhật/xóa và snapshot, cần quản lý cả metadata, compaction, retention và tương thích của công cụ đọc.

Nên so sánh **hiệu năng truy vấn, chi phí, độ tương thích và khả năng sửa dữ liệu**, không lựa chọn định dạng chỉ vì tệp nén nhỏ.

### Dữ liệu chủ và dimension

Không phải bảng nào cũng cần partition theo ngày. **dim_store** chỉ vài trăm dòng thường không cần nhiều phân vùng. **dim_product** chứa lịch sử SCD Type 2 phải có khóa phiên bản và khoảng hiệu lực, nhưng cách lưu vật lý có thể dựa trên nhu cầu JOIN, kích thước và engine. Không partition toàn bộ dimension theo ngày nếu điều đó làm phức tạp JOIN mà không có lợi ích đo được.

## 7. Quản lý file nhỏ, clustering và thống kê

Đối với dữ liệu dạng file, phân vùng quá mịn hoặc nạp liên tục bằng nhiều lô nhỏ có thể tạo **small-file problem**: mỗi file có ít dữ liệu, nhưng engine phải mở và xử lý metadata của rất nhiều file.

Ví dụ thay vì một số file hàng trăm MB, một ngày có thể tạo hàng nghìn file vài KB do ghi mỗi phút từ nhiều tiến trình. Khi đó chi phí liệt kê metadata, mở file và lên kế hoạch truy vấn có thể tăng.

Biện pháp cân nhắc:

1. **Compaction:** hợp nhất các file nhỏ thành file hợp lý với engine và workload, đồng thời bảo toàn dữ liệu.
2. **Điều chỉnh cỡ lô ghi:** cân bằng độ trễ cập nhật với số file sinh ra.
3. **Chọn mức phân vùng vừa đủ:** tránh đồng thời chia theo ngày, giờ, cửa hàng và sản phẩm nếu không cần.
4. **Clustering/sorting:** tổ chức dữ liệu theo các cột lọc phổ biến như store_id bên trong phân vùng ngày, nếu hệ thống hỗ trợ.
5. **Cập nhật metadata/thống kê:** thống kê số dòng, min/max, cardinality hoặc phân bố cột theo khả năng engine để optimizer ước lượng tốt hơn.
6. **Đo lại sau thay đổi:** compaction và reclustering cũng tiêu thụ tài nguyên; không chạy liên tục nếu lợi ích thấp.

Một số hệ thống tự quản lý file và micro-partition, số khác cần lập lịch bảo trì. Những con số như **128–512 MB/file** có thể là điểm tham khảo kỹ thuật trong một số hệ thống object storage, **không phải ngưỡng bắt buộc**; phải chọn theo công cụ, kích thước row group, tốc độ truy vấn và khối lượng nạp.

### Cảnh báo khi dùng clustering

Không chọn quá nhiều cột clustering chỉ vì dashboard có nhiều bộ lọc. Clustering có chi phí tạo, cập nhật và duy trì; khi số giá trị quá lớn hoặc thứ tự cột không phù hợp, lợi ích có thể nhỏ. Hãy dựa vào **query plan và bytes scanned trước/sau**.

## 8. Thiết kế bảng fact và truy vấn đúng grain

Phân vùng chỉ giải quyết việc **đọc ít phần dữ liệu hơn**. Nó không sửa được **JOIN một-nhiều không kiểm soát**, đếm số dòng thành số đơn, hoặc cộng trùng nhiều sự kiện.

Giả sử curated fact_sales_event lưu **một dòng sự kiện bán hoặc hoàn**:

| Trường | Ý nghĩa |
|---|---|
| event_key | Khóa duy nhất của dòng sự kiện |
| event_type | SALE hoặc RETURN |
| business_date | Ngày ghi nhận sự kiện theo giờ Việt Nam |
| store_id, product_key | Khóa phân tích cửa hàng và sản phẩm |
| order_id | Mã đơn gốc nếu có, không nhất thiết duy nhất trên fact |
| net_amount_vnd | Giá trị VND có dấu: dương cho bán, âm cho hoàn |
| ingested_at_utc | Thời điểm nạp vào hệ thống dữ liệu |
| source_event_id | Mã sự kiện gốc để truy vết và deduplicate |

Mọi khoản hoàn dùng quy tắc **ngày phát sinh hoàn** trong ví dụ. Nếu doanh nghiệp quy định hoàn điều chỉnh ngược về kỳ bán, mô hình và phân vùng phải phản ánh **quy tắc thời gian khác**, không tự chuyển đổi tùy tiện.

### Ví dụ số liệu

| event_key | business_date | event_type | store_id | net_amount_vnd |
|---|---|---|---|---:|
| E01 | 06/11/2026 | SALE | CH01 | +230.000 |
| E02 | 06/11/2026 | SALE | CH01 | +350.000 |
| E03 | 07/11/2026 | RETURN | CH01 | −115.000 |

- Doanh thu bán ngày 06/11 = **230.000 + 350.000 = 580.000 VND**.
- Giá trị hoàn ngày 07/11 = **115.000 VND**.
- Doanh thu thuần cả hai ngày = **580.000 − 115.000 = 465.000 VND**.

Truy vấn tổng hợp mẫu:

~~~sql
SELECT
    business_date,
    store_id,
    SUM(CASE WHEN event_type = 'SALE'
             THEN net_amount_vnd ELSE 0 END) AS sales_vnd,
    SUM(CASE WHEN event_type = 'RETURN'
             THEN -net_amount_vnd ELSE 0 END) AS refunds_vnd,
    SUM(net_amount_vnd) AS net_revenue_vnd
FROM fact_sales_event
WHERE business_date >= DATE '2026-11-06'
  AND business_date <  DATE '2026-11-08'
GROUP BY business_date, store_id
ORDER BY business_date, store_id;
~~~

Nếu fact được phân vùng theo business_date, truy vấn có điều kiện để hệ thống cân nhắc pruning. Nếu product_key nối vào dimension sản phẩm Type 2, phải dùng **surrogate key đã xác minh hoặc JOIN theo đúng khoảng hiệu lực**; không JOIN mọi phiên bản của cùng product_id rồi SUM net_amount_vnd.

## 9. Tải tăng dần, backfill và dữ liệu đến muộn

Một trong những sai lầm phổ biến là chỉ thiết kế partition cho truy vấn đọc mà không xét **cách ghi dữ liệu vào các partition**.

### Full refresh và incremental

| Chiến lược | Điểm phù hợp | Điều phải kiểm soát |
|---|---|---|
| **Full refresh** | Bảng nhỏ hoặc lô tổng hợp dễ tính lại | Chi phí đọc/ghi toàn bảng, thời gian công bố và tranh tài nguyên |
| **Append-only** | Sự kiện không bao giờ thay đổi và nguồn gửi duy nhất | Retry, bản ghi lặp, sự kiện đến muộn |
| **Incremental upsert** | Dòng có thể cập nhật, trạng thái thay đổi | Khóa, phiên bản, thứ tự cập nhật, xử lý xóa |
| **CDC** | Nguồn cung cấp log insert/update/delete | Offset, replay, schema, tính nhất quán lô |
| **Rebuild theo partition/kỳ** | Cần sửa một kỳ lịch sử sau thay đổi KPI/mapping | Phạm vi thay thế, nguyên tử, đối soát và version |

Ví dụ ngày **08/11/2026** mới nhận được sự kiện hoàn có **business_date = 06/11/2026**. Nếu curated fact phân vùng theo **ngày nghiệp vụ**, quy trình cần cập nhật **partition 06/11**, không tự chuyển sự kiện sang partition 08/11 chỉ vì đó là ngày nạp.

**Late-arriving data** phải được xử lý theo quy tắc nghiệp vụ:

- Giữ **event/business time** và **ingestion time** riêng.
- Xác định khoảng nhìn lại (*lookback window*) hoặc cơ chế CDC để không bỏ cập nhật kỳ trước.
- Dùng khóa sự kiện và upsert để chạy lại lô không tạo bản trùng.
- Tái đối soát những partition bị ảnh hưởng; công bố phiên bản hoặc giải thích điều chỉnh nếu báo cáo đã phát hành.
- Nếu nguồn cho phép sửa dữ liệu rất xa trong quá khứ, không chỉ dựa vào cửa sổ lấy lại 3–7 ngày mà cần quy trình **backfill theo yêu cầu**.

### Thay thế partition an toàn

Khi phải tính lại một tháng lịch sử, nên tính và kiểm thử bản thay thế **ở vùng tạm**, đối soát số dòng, khóa, tổng bán/hoàn và điều kiện KPI; chỉ sau đó mới công bố chuyển phiên bản theo khả năng giao dịch/snapshot của hệ thống.

Tránh xóa partition cũ trước rồi tính lại trong nhiều giờ khiến dashboard thấy khoảng trống. Nếu engine không hỗ trợ giao dịch nguyên tử xuyên bước, cần cơ chế staging, version/swap hoặc cửa sổ bảo trì có kiểm soát.

## 10. Tổ chức tài nguyên truy vấn

**Query resource management** quyết định việc nhiều truy vấn cùng sử dụng **CPU, bộ nhớ, I/O, băng thông mạng, slot/worker và giới hạn đồng thời**. Phân vùng tốt làm giảm lượng dữ liệu phải đọc nhưng **không thay thế** việc quản lý tài nguyên.

Cần phân loại workload:

| Nhóm công việc | Đặc điểm | Ưu tiên vận hành mẫu |
|---|---|---|
| **Dashboard tương tác** | Nhiều truy vấn ngắn, người dùng chờ trực tiếp | Phản hồi ổn định, ưu tiên độ trễ và tính đồng thời |
| **ETL/ELT theo lịch** | Nạp, chuẩn hóa, MERGE, tính lại fact/dimension | Đảm bảo hoàn tất trước hạn công bố, tránh tranh chấp giờ cao điểm |
| **Phân tích ad hoc** | Truy vấn dài, phạm vi không ổn định, có JOIN lớn | Có quota/giới hạn thời gian và giám sát chi phí |
| **Kiểm tra và đối soát** | Cần chạy trước khi xác nhận KPI chính thức | Phải đủ tài nguyên và được chạy đúng thứ tự phụ thuộc |
| **Backfill/bảo trì** | Recluster, compact, rebuild, sửa lịch sử | Hạn chế ảnh hưởng dashboard; có lịch và phương án dừng |

Một số hệ thống có **virtual warehouse, workload queue, resource group, slot reservation, concurrency scaling**; tên chức năng và cách tính tiền không đồng nhất. Khái niệm quan trọng là **không để truy vấn thử nghiệm quét toàn bộ lịch sử chiếm hết tài nguyên của dashboard điều hành**.

### Bốn tình trạng cần phân biệt

1. **Chậm do quét nhiều dữ liệu:** bytes scanned lớn, partition pruning không xảy ra.
2. **Chậm do JOIN/aggregate:** số dòng trung gian lớn, shuffle/sort nhiều hoặc spill ra đĩa.
3. **Chậm do chờ tài nguyên:** truy vấn xếp hàng khi lượng yêu cầu vượt năng lực chạy đồng thời.
4. **Chậm do nguồn/refresh:** dashboard truy vấn nhanh nhưng bảng chưa được nạp mới hoặc semantic cache vẫn cũ.

Tăng kích thước compute có thể giúp một số trường hợp, nhưng nếu truy vấn quét toàn bộ bảng do thiếu điều kiện ngày, **tối ưu layout và SQL thường phải được xem trước**. Nếu tất cả thời gian nằm trong hàng đợi, tăng tài nguyên mỗi truy vấn có thể làm ít truy vấn chạy đồng thời hơn; cần điều chỉnh chiến lược concurrency.

### Ngân sách thời gian cho báo cáo

Giả sử báo cáo ngày D cần sẵn sàng **08:00 D+1**:

| Mốc giờ Việt Nam (giả định) | Hoạt động | Điều kiện đạt |
|---|---|---|
| 01:30 | POS xác nhận snapshot đến hết ngày D | Dữ liệu nguồn đủ theo quy tắc |
| 02:00–04:00 | Nạp dữ liệu, chuẩn hóa, cập nhật partition | Chạy xong pipeline không nhân bản hoặc thiếu dữ liệu |
| 04:00–05:00 | Đối soát, kiểm tra khóa/KPI | Chất lượng được xác nhận |
| 05:00–07:30 | Làm mới semantic model, kiểm thử quyền và công bố | Bản đúng kỳ, đúng người có thể truy cập |
| **08:00** | **Hạn giao báo cáo** | **Có báo cáo đạt chất lượng** |

Đây là **kịch bản giả định** để phân chia thời gian; lịch thực tế phải dựa trên số đo và năng lực nguồn. Nếu ETL chạy đến 07:50, việc giảm truy vấn dashboard từ 10 giây còn 2 giây không giải quyết rủi ro nguồn chưa kịp được đối soát.

## 11. Tối ưu truy vấn, cache và bảng tổng hợp

Phân vùng thường là một phần trong chiến lược nhiều lớp.

### 11.1. Chọn đúng cột và giới hạn ngày

Với dữ liệu cột, truy vấn chỉ lấy **business_date, store_id, net_amount_vnd** thường ít I/O hơn khi lấy mọi cột, nếu engine hỗ trợ column pruning. Tránh SELECT * cho dashboard chỉ cần vài trường. Chỉ trả về những chiều và độ chi tiết phục vụ biểu đồ.

Giới hạn ngày không chỉ giúp tốc độ mà còn tránh việc người dùng vô tình truy vấn toàn bộ dữ liệu khi chưa chọn kỳ.

### 11.2. Bảng tổng hợp và materialized view

Một dashboard chỉ xem doanh thu theo **ngày và cửa hàng** có thể dùng bảng tổng hợp:

| Bảng | Grain | Mục đích |
|---|---|---|
| fact_sales_event | Một dòng sự kiện bán/hoàn | Chi tiết để đối soát và phân tích linh hoạt |
| agg_sales_daily_store | Một ngày kinh doanh × một cửa hàng | Phục vụ dashboard doanh thu theo ngày/cửa hàng |
| agg_sales_monthly_category | Một tháng × một nhóm hàng, theo quy tắc lịch sử đã duyệt | Phục vụ so sánh cơ cấu ngành hàng |

Ví dụ truy vấn bảng tổng hợp:

~~~sql
SELECT
    business_date,
    store_id,
    sales_vnd,
    refunds_vnd,
    net_revenue_vnd
FROM agg_sales_daily_store
WHERE business_date >= DATE '2026-11-06'
  AND business_date <  DATE '2026-11-13';
~~~

**Không tổng hợp sẵn quá nhiều chiều tùy tiện.** Số lượng kết hợp ngày × cửa hàng × SKU × kênh × khách hàng có thể lớn gần bảng fact gốc. Chọn mức tổng hợp theo truy vấn thực sự lặp lại và chi phí duy trì.

Khi sự kiện hoàn hoặc sửa mapping đến muộn, phải **tính lại các nhóm tổng hợp chịu ảnh hưởng**. Cache/materialized view không tự giải quyết định nghĩa KPI sai và có thể dẫn đến số liệu **cũ hơn** nếu lịch làm mới không đồng bộ với fact.

### 11.3. Cache và công cụ BI

- **Excel/Power Query:** khi tải dữ liệu vào workbook, dữ liệu trong file có thể cũ cho đến lần refresh. Nên lọc kỳ ở nguồn trước khi tải một lượng lớn dòng.
- **Power BI:** với mô hình import cần quản lý lịch làm mới và partition/incremental refresh theo khả năng cấu hình; với truy vấn trực tiếp cần xem hiệu năng nguồn và số visual gọi truy vấn.
- **Tableau:** extract giúp một số dashboard phản hồi nhanh hơn nhưng cần lịch cập nhật; kết nối live phụ thuộc khả năng xử lý của kho và cache.
- **Looker:** mô hình semantic, điều kiện lọc và cơ chế cache/tổng hợp cần nhất quán với grain và lịch nạp của kho.

**Dù sử dụng hình thức nào, phải hiển thị hoặc theo dõi mốc dữ liệu được xác nhận đầy đủ**, không chỉ thời điểm người dùng vừa nhấn nút refresh.

## 12. Chi phí tính toán và lưu trữ: tính trước khi tối ưu

Giả sử một nhóm BI thuê năng lực tính toán được tính theo **đơn vị tài nguyên mỗi giờ**, với giá một đơn vị là P (đơn vị tiền/giờ) do nhà cung cấp quy định. Đây chỉ là **mô hình tính để lập dự toán**, không phải bảng giá của một dịch vụ cụ thể.

Một workload chạy **8 giờ/ngày**, sử dụng trung bình **2 đơn vị tính toán/giờ**, trong **30 ngày**:

- Mức sử dụng = 8 × 2 × 30 = **480 đơn vị-tài nguyên-giờ**.
- Chi phí compute giả định = **480 × P**.
- Dữ liệu nén theo ví dụ là khoảng **36,5 GB** cho một năm, chưa tính bản sao, raw, staging, snapshot và log.
- Chi phí tổng còn có lưu trữ, truy vấn, ingest, mạng, backup, dịch vụ điều phối và công sức vận hành tùy hợp đồng.

Nếu có thể giảm giờ hoạt động xuống 4 giờ/ngày **mà vẫn đáp ứng SLA**, mức sử dụng mô hình sẽ là **240 đơn vị-tài nguyên-giờ**. Đây chỉ là thay đổi về **thời gian và công suất giả định**; thực tế có hệ thống tính giá theo khác biệt giữa compute bật/tắt, theo byte quét hoặc có chi phí tối thiểu.

### Tối ưu theo tổng chi phí

Đừng chỉ nhìn dung lượng nén. Chọn kiến trúc dựa trên:

- **Chi phí lưu trữ:** bản gốc, các lớp dữ liệu, phiên bản, backup, thời hạn giữ.
- **Chi phí cập nhật:** nạp, MERGE, compaction, re-cluster, tính lại lịch sử.
- **Chi phí truy vấn:** số lượt, bytes scanned, slot/warehouse time, độ đồng thời.
- **Chi phí phát hành:** làm mới semantic, extract/cache và vận hành dashboard.
- **Chi phí lỗi dữ liệu:** thời gian điều tra, mất niềm tin, họp lại và sửa các báo cáo đã gửi.

Một bảng tổng hợp tăng thêm dung lượng lưu có thể giúp giảm nhiều lần tính toán nặng; nhưng nếu chỉ được dùng mỗi quý, chi phí duy trì nó có thể vượt lợi ích.

## 13. Vòng đời dữ liệu: nóng, ấm, lạnh và xóa

**Storage lifecycle** cần gắn với tần suất truy cập và nghĩa vụ lưu trữ.

| Tầng lưu trữ | Cách dùng thường gặp | Ví dụ chính sách cần cân nhắc |
|---|---|---|
| **Nóng (hot)** | Dữ liệu đang dùng nhiều, cần truy vấn nhanh | Fact 3 tháng gần nhất phục vụ dashboard hằng ngày |
| **Ấm (warm)** | Đọc ít hơn nhưng vẫn cần phân tích | Lịch sử 4–24 tháng cho báo cáo tháng/quý |
| **Lạnh (cold/archive)** | Truy cập hiếm, chủ yếu kiểm toán hoặc tái xử lý | Bản gốc cũ hoặc snapshot theo thời hạn cho phép |
| **Xóa/loại bỏ** | Hết thời hạn lưu hoặc cần đáp ứng yêu cầu quản trị | Xóa an toàn, ghi nhận và kiểm soát các bản sao liên quan |

Bảng trên **không đặt ra thời hạn pháp lý**; thời hạn và phạm vi dữ liệu phải theo chính sách tổ chức và nghĩa vụ hiện hành.

### Những lưu ý khi di chuyển hoặc xóa partition

1. Phân biệt **partition logic trong bảng** với **vị trí vật lý hoặc storage tier**. Một số nền tảng tự quản lý chuyển tầng; không thể giả định đổi partition sẽ đổi tier.
2. Khi lưu lịch sử dưới dạng snapshot/backup, thực hiện chính sách **xóa và giới hạn truy cập** trên mọi bản sao theo quy định.
3. Nếu cần truy vấn năm cũ, xác định thời gian và chi phí **khôi phục** từ archive trước khi cam kết SLA.
4. Dữ liệu đến muộn có thể sửa partition cũ; phải có quy trình **mở lại hoặc backfill**, không mặc định mọi phần lịch sử đều bất biến.
5. Với hệ thống có time travel hoặc phiên bản bảng, cấu hình việc dọn snapshot/file không còn tham chiếu theo khả năng engine và thời hạn lưu; không xóa file thô bằng tay khi chưa kiểm tra liên kết phiên bản.

Lưu trữ chi phí thấp không có ý nghĩa nếu dữ liệu cũ mất khả năng đọc hoặc không có metadata để giải thích cách KPI đã được tính.

## 14. Theo dõi, kiểm thử và nghiệm thu tối ưu

Mỗi thay đổi như chuyển từ phân vùng tháng sang ngày, bổ sung clustering hoặc xây bảng tổng hợp phải có **đường cơ sở (baseline)** và **chỉ tiêu nghiệm thu**.

| Chỉ số | Cần quan sát |
|---|---|
| **Bytes scanned / partitions read** | Có giảm lượng dữ liệu đọc trong truy vấn 7 ngày không? |
| **Latency p50, p95** | Truy vấn trung vị và nhóm chậm có đạt mục tiêu không? |
| **Queue wait** | Bao nhiêu thời gian truy vấn chờ được cấp tài nguyên? |
| **CPU/memory/spill** | Có thiếu RAM, sắp xếp lớn hoặc ghi tạm ra đĩa không? |
| **Concurrency** | Khi nhiều dashboard đồng thời, thời gian phản hồi có còn đạt không? |
| **Chi phí theo workload** | Tổng compute, storage, nạp dữ liệu và bảo trì trước/sau |
| **Độ mới và đúng hạn** | Pipeline công bố dữ liệu kịp hạn, mốc bao phủ có đạt không? |
| **Chất lượng dữ liệu** | Tổng tiền, số dòng, khóa và phân bổ theo chiều có giữ nguyên không? |
| **Khả năng backfill** | Nạp lại partition cũ có đúng và không nhân bản không? |

Một **SLO minh họa**, cần được thống nhất với chủ nghiệp vụ, có thể là: *95% truy vấn dashboard 7 ngày có độ trễ không quá 5 giây trong giờ làm việc; báo cáo ngày D hoàn tất trước 08:00 D+1; không có chênh lệch tổng doanh thu không được giải thích*. SLO về tốc độ, độ mới và chất lượng **phải được đo riêng**.

### Cách chạy thử có ý nghĩa

1. Chọn tập truy vấn đại diện: một dashboard 7 ngày, một báo cáo tháng, một truy vấn ad hoc 12 tháng, một lô backfill.
2. Chạy trên dữ liệu có kích thước và phân bố gần thực tế; có cửa hàng lớn nhỏ, phân vùng cũ và giao dịch đến muộn.
3. Ghi lại plan, phần dữ liệu đọc, thời gian, queue wait, bytes spilled và chi phí.
4. Thay đổi **một nhóm thiết kế mỗi lượt** khi có thể (partition, clustering hoặc aggregate) để so sánh ảnh hưởng.
5. Kiểm tra kết quả số liệu giữa phương án cũ và mới. Không chấp nhận giải pháp nhanh hơn nhưng bỏ sót giao dịch.
6. Thử chạy đồng thời với job ETL hoặc nhiều dashboard, không chỉ chạy một truy vấn trong môi trường nhàn rỗi.
7. Lưu kết luận, phiên bản cấu hình, người phê duyệt và kế hoạch quay lại nếu hiệu năng/chi phí xấu hơn.

**Không tuyên bố “tăng tốc 20 lần”** nếu chưa có benchmark trên cùng phạm vi và điều kiện. Từ giả định 7/365 chỉ có thể ước lượng phần dữ liệu theo ngày, không suy được hệ số tăng tốc thực tế.

## 15. Quy trình thiết kế và bàn giao cho dự án BI

Một quy trình đề xuất gồm bảy bước:

### Bước 1 — Chốt mô hình nghiệp vụ

Xác định fact, dimension, grain, khóa liên kết, công thức KPI, ngày nghiệp vụ, quy tắc hoàn và dữ liệu đến muộn. Ghi rõ dashboard nào dùng từng KPI.

### Bước 2 — Đo dữ liệu nguồn và mẫu truy vấn

Thu thập số dòng/ngày, kích thước, mức nén dự kiến, độ lệch giữa cửa hàng, cửa sổ lọc phổ biến và lịch sử cần giữ. Với dữ liệu chưa có đủ lịch sử, ghi rõ những giả định cần xác minh.

### Bước 3 — Chọn khóa và đơn vị partition

Chọn business_date, event time hoặc ingest time theo mục đích của từng lớp; quyết định ngày/tháng và mức granular phù hợp. Kiểm tra khả năng partition pruning của engine/công cụ.

### Bước 4 — Thiết kế bố cục lưu trữ

Quyết định row/columnar, Parquet/ORC hoặc cấu trúc native của warehouse; cách clustering, kích thước file, thống kê, nén, metadata và vòng đời dữ liệu.

### Bước 5 — Phân chia tài nguyên và lịch vận hành

Xác định compute cho ETL, dashboard, ad hoc và bảo trì; lịch chạy, concurrency, quota, timeout, cơ chế cảnh báo và hạn báo cáo. Tính dự toán theo mô hình tính phí thực tế.

### Bước 6 — Triển khai kiểm soát nạp lại

Thiết kế incremental/CDC, khóa idempotent, điều chỉnh partition cũ, kiểm tra toàn vẹn và cơ chế công bố bản mới an toàn. Không chỉ thử tải ngày hiện tại.

### Bước 7 — Kiểm thử và nghiệm thu

Đo latency, bytes scanned, queue wait, chi phí và chất lượng; đối soát tổng tiền trên các khoảng ngày; thử quyền truy cập và các công cụ Excel, Power BI, Tableau, Looker theo thực tế sử dụng.

### Mẫu quyết định thiết kế

| Thuộc tính | Ví dụ phương án cho fact_sales_event |
|---|---|
| Grain | Một dòng sự kiện bán hoặc hoàn |
| Kỳ dữ liệu | business_date theo Asia/Ho_Chi_Minh |
| Khóa partition đề xuất | business_date |
| Đơn vị partition thử nghiệm | Ngày, cần benchmark với phương án tháng |
| Định dạng | Cột/nén hoặc định dạng native của engine phù hợp |
| Cột cluster thử nghiệm | store_id nếu lọc cửa hàng là workload quan trọng |
| Incremental | Upsert theo source_system + source_event_id và phiên bản nguồn |
| Dữ liệu đến muộn | Cập nhật đúng partition ngày sự kiện; đối soát, ghi version |
| Truy vấn chính | 7 ngày gần nhất, theo ngày và cửa hàng |
| Truy vấn phụ | Theo tháng, theo nhóm sản phẩm, đối soát 12–24 tháng |
| Báo cáo tổng hợp | agg_sales_daily_store nếu benchmark chứng minh cần |
| Chất lượng | Bảo toàn số dòng hợp lệ và tổng tiền sau JOIN/cập nhật |
| Hạn công bố | Trước 08:00 D+1, múi giờ Việt Nam, khi kiểm tra đạt |
| Giám sát | Bytes scanned, p95, queue wait, chi phí, freshness, lỗi nạp |
| Chủ phê duyệt | Chủ KPI kinh doanh, kiến trúc sư dữ liệu, vận hành kho |

Các lựa chọn trên là **đề xuất để thử nghiệm**, không phải câu lệnh áp dụng mặc định cho mọi nhà cung cấp.

## 16. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Partition theo ngày nạp nhưng dashboard lọc ngày nghiệp vụ | Không loại được nhiều dữ liệu khi xem doanh thu quá khứ | Phân biệt raw và curated; chọn khóa theo workload |
| Partition theo SKU hoặc customer_id không có kiểm chứng | Rất nhiều phần nhỏ và metadata lớn | Ưu tiên thời gian, dùng clustering khi phù hợp |
| Dùng hàm trên khóa ngày trong mọi điều kiện WHERE | Có thể giảm hiệu quả partition pruning | Lọc theo khoảng DATE/TIMESTAMP rõ ràng |
| Chỉ đo tốc độ một truy vấn | Không thấy hàng đợi khi nhiều dashboard truy cập | Benchmark concurrency và queue wait |
| Chỉ tăng compute khi dashboard chậm | Chi phí cao mà scan/JOIN vẫn không hợp lý | Xem execution plan và nguyên nhân trước |
| Nạp incremental chỉ append bản ghi sửa | Dòng và tiền bị nhân đôi khi retry | Khóa, CDC/upsert và replay idempotent |
| Giao dịch đến muộn bị ghi vào ngày nạp | KPI theo ngày nghiệp vụ sai | Giữ business_date, cập nhật partition đúng ngày |
| Tạo aggregate nhưng không quản lý refresh | Dashboard nhanh nhưng hiển thị dữ liệu cũ | Đồng bộ mốc nạp, mốc công bố và kiểm tra |
| Lưu mọi lớp và bản sao vô thời hạn | Chi phí, rủi ro dữ liệu cá nhân tăng | Retention, phân quyền, xóa và archive theo chính sách |
| Không đối soát trước/sau tối ưu | Query nhanh hơn nhưng số liệu thiếu/nhân | Đo số dòng, khóa, tiền và phạm vi trước/sau |

## 17. Bài tập thực hành và tự đối chiếu

### Bài 1 — Ước lượng kích thước và partition

Một bảng fact có **1.200.000 dòng/ngày**, mỗi dòng 250 byte trước nén, hệ số nén giả định 3:1 và chứa dữ liệu của 365 ngày. Người dùng thường xem **7 ngày**.

Hãy tính:

1. Số dòng của 365 ngày và 7 ngày.
2. Dung lượng logic trước nén và ước lượng sau nén của 365 ngày (theo GB thập phân).
3. Tỷ lệ số dòng của 7 ngày so với cả năm.
4. Vì sao tỷ lệ đó **không** phải cam kết số byte đọc hoặc hệ số tăng tốc?

### Bài 2 — Chọn phân vùng và viết điều kiện ngày

Một fact dùng business_date theo Asia/Ho_Chi_Minh; raw lưu theo ingest_date. Sự kiện xảy ra lúc **2026-11-05 18:30:00Z**, hệ thống BI nhận vào ngày **08/11/2026**.

1. business_date của giao dịch là ngày nào?
2. Raw và curated nên quản lý ngày nào theo từng mục tiêu của chúng?
3. Viết điều kiện WHERE theo khoảng nửa mở để lấy **toàn bộ tháng 11/2026** khi partition theo business_date.
4. Vì sao lọc chỉ bằng EXTRACT(MONTH FROM business_date) = 11 có thể sai cả về phạm vi lẫn hiệu năng?

### Bài 3 — Đối soát và đọc kết quả

Bảng fact có ba sự kiện E01, E02, E03 ở mục 8, cùng store_id CH01:

1. Tính giá trị bán ngày 06/11, tiền hoàn ngày 07/11 và doanh thu thuần gộp hai ngày.
2. Nếu khi JOIN sang dimension, E01 bị nhân đôi, tổng doanh thu thuần mới là bao nhiêu?
3. Việc giảm bytes scanned có giúp kết quả bị nhân đôi trở nên hợp lệ không?

### Bài 4 — Xử lý độ trễ và tài nguyên truy vấn

Báo cáo ngày D cần công bố lúc 08:00 D+1. Lúc 07:40, nguồn đã có dữ liệu nhưng một lô ETL dùng nhiều CPU khiến truy vấn kiểm tra và dashboard xếp hàng. Đồng thời ngày 08/11 nhận thêm một khoản hoàn thuộc business_date 06/11.

Hãy nêu:

1. Hai việc cần xử lý để báo cáo vừa **đúng** vừa **đúng hạn**.
2. Vì sao không chuyển ngày hoàn thành 08/11 chỉ để tránh sửa partition cũ?
3. Hai chỉ số cần đo để phân biệt quét dữ liệu quá nhiều với chờ tài nguyên.
4. Cách giảm ảnh hưởng của công việc backfill tới dashboard.

### Bài 5 — Quyết định giữa các phương án

Một nhóm muốn chia bảng theo **ngày × cửa hàng × sản phẩm** vì mọi dashboard đều có ba bộ lọc. Hãy đưa ra ít nhất **bốn câu hỏi/kiểm tra** trước khi chấp thuận phương án, và đề xuất một lựa chọn đơn giản hơn để benchmark.

### Gợi ý tự đối chiếu

- **Bài 1:** 365 ngày = **438.000.000 dòng**; 7 ngày = **8.400.000 dòng**. Dung lượng trước nén **109,5 GB**, ước lượng sau nén **36,5 GB**. Tỷ lệ 7/365 ≈ **1,92%**. Byte quét và tốc độ còn do column pruning, file layout, cache, phân bố dữ liệu, plan và mức đồng thời quyết định.
- **Bài 2:** 18:30 UTC 05/11 tương đương **01:30 ngày 06/11 tại Việt Nam**; business_date **06/11/2026**. Raw có thể lưu theo **08/11** là ngày nhận, curated theo **06/11** là ngày nghiệp vụ. Điều kiện WHERE: **business_date >= DATE '2026-11-01' AND business_date < DATE '2026-12-01'**. Chỉ lọc tháng 11 không giới hạn năm, đồng thời hàm trên cột có thể làm pruning kém hiệu quả trên một số engine.
- **Bài 3:** Bán ngày 06/11 = **580.000 VND**; hoàn ngày 07/11 = **115.000 VND**; thuần hai ngày = **465.000 VND**. Nếu E01 = 230.000 VND bị nhân đôi, tổng sai = **695.000 VND**. Hiệu năng không sửa lỗi JOIN.
- **Bài 4:** Cần giám sát/giải phóng tài nguyên cho ETL đối soát và truy vấn ưu tiên, đồng thời cập nhật đúng partition business_date 06/11 và phát hành sau kiểm tra hoặc thông báo bản sơ bộ theo chính sách. Ngày nhận khác ngày sự kiện. Đo **bytes scanned / partitions read** và **queue wait**, có thể thêm CPU/memory/spill. Lập lịch backfill ngoài giờ cao điểm hoặc dùng nhóm compute riêng/quota theo khả năng hệ thống.
- **Bài 5:** Cần hỏi số giá trị cửa hàng/SKU, số dòng/file mỗi phần, độ lệch giữa các cửa hàng/sản phẩm, tỷ lệ truy vấn thực sự lọc đủ ba cột, chi phí metadata/bảo trì, hỗ trợ pruning/clustering của engine và tác động đến backfill. Thử **partition theo business_date, cluster/sort theo store_id** nếu phù hợp, rồi so bytes scanned, latency, chi phí và đối soát.

**Ghi nhớ:** Thiết kế kho dữ liệu BI phải kết nối **nghĩa dữ liệu** với **bố cục vật lý và năng lực phục vụ truy vấn**. Phân vùng giúp loại dữ liệu không liên quan, định dạng và clustering giúp giảm I/O, còn quản lý tài nguyên giúp các workload không làm chậm lẫn nhau. Mọi tối ưu phải được chứng minh bằng **execution plan, bytes scanned, thời gian, chi phí và đối soát KPI**, đồng thời bảo đảm dữ liệu đến muộn, lịch sử và thời hạn công bố báo cáo được xử lý có kiểm soát.
