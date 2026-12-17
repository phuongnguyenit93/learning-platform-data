# Đánh giá chi phí, SLO và giá trị của nền tảng sau vận hành

## Mục tiêu bài học

Một nền tảng dữ liệu không được đánh giá chỉ bằng việc tác vụ Spark chạy thành công, số bảng dbt đã tạo hay dung lượng lakehouse đã tăng. Sau một thời gian vận hành, cần trả lời ba câu hỏi cùng lúc:

1. Nền tảng tiêu tốn bao nhiêu nguồn lực để cung cấp một đơn vị dịch vụ dữ liệu?
2. Dữ liệu có đáp ứng cam kết về độ đúng, độ mới và khả năng sử dụng không?
3. Người dùng và hoạt động kinh doanh nhận được giá trị gì, với bằng chứng nào?

Bài thực hành tổng hợp này kết nối thu thập dữ liệu theo lô và thời gian thực, kho dữ liệu/lakehouse, điều phối tác vụ, kiểm tra chất lượng, lineage và vận hành DataOps. Kết quả cuối cùng là một báo cáo đủ để quyết định tiếp tục đầu tư, ưu tiên sửa độ tin cậy hay tối ưu chi phí.

Sau bài học, bạn có thể:

- Lập phạm vi đo và đối chiếu chi phí theo sản phẩm dữ liệu.
- Định nghĩa SLI, SLO và ngân sách lỗi từ trải nghiệm sử dụng dữ liệu.
- Tính chi phí đơn vị, TCO và giá trị mà không cộng trùng lợi ích.
- Phân tích đánh đổi giữa chi phí, chất lượng dịch vụ và giá trị.
- Đưa ra kế hoạch cải thiện có chủ sở hữu, tiêu chí chấp nhận và bằng chứng kiểm chứng.

> Mọi dữ liệu và mức tiền trong tình huống dưới đây đều là số liệu học tập giả định. Bài học không cung cấp báo giá nhà cung cấp và không yêu cầu tạo tài nguyên hay thao tác trên hệ thống cloud thực.

## 1. Xác định điều gì đang được đánh giá

### 1.1. Đánh giá sản phẩm dữ liệu, không chỉ công cụ

Một chuỗi cung cấp dữ liệu có thể gồm:

```text
Nguồn giao dịch / sự kiện
        │
        ▼
Thu thập → Raw/Bronze → Spark → Curated/Silver → dbt → Mart/Gold
        │                  │                       │
        └──── Điều phối, kiểm tra chất lượng, lineage, giám sát ────┘
                                                        │
                                                        ▼
                                             Báo cáo / ứng dụng
```

Từng tác vụ có thể đều báo thành công nhưng người dùng vẫn nhận dữ liệu trễ, sai hoặc không truy vấn được. Vì vậy, điểm đo cuối cùng phải bao gồm dữ liệu đã được công bố cho bên sử dụng, không dừng ở việc ghi xong file vào vùng raw.

Chọn một đơn vị đánh giá cụ thể, chẳng hạn:

- Một bản dữ liệu doanh số theo giờ đã được kiểm tra và công bố.
- Một sự kiện hợp lệ đã có mặt trong bảng phục vụ theo đúng thời hạn.
- Một sản phẩm dữ liệu được một nhóm kinh doanh sử dụng cho quyết định xác định.

Không gom mọi pipeline vào một chỉ số trung bình nếu chúng có người dùng, cam kết hoặc mức quan trọng khác nhau.

### 1.2. Chốt hợp đồng đo trước khi tính

Bản hợp đồng đo cần ghi rõ:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Phạm vi | Môi trường, sản phẩm, miền dữ liệu và người sử dụng nào được tính? |
| Kỳ đo | Bắt đầu, kết thúc, múi giờ, thời điểm chốt số liệu là gì? |
| Khối lượng | Đếm sự kiện duy nhất, byte nguồn hay byte đã nhân bản? |
| Chất lượng | Kiểm tra nào là điều kiện bắt buộc để công bố? |
| Độ trễ | Tính từ thời điểm sự kiện phát sinh, đến nguồn, hay kết thúc cửa sổ? |
| Ngoại lệ | Những trường hợp nào được loại, ai duyệt và có bằng chứng gì? |
| Chi phí | Gồm khoản nào, phân bổ tài nguyên dùng chung ra sao? |
| Giá trị | Ai xác nhận kết quả, đâu là quan sát và đâu là giả định? |

Đối với streaming, độ trễ từ lúc hệ thống nhận sự kiện chỉ phản ánh một phần trải nghiệm. Nếu cam kết tính từ thời điểm sự kiện phát sinh tại nguồn, thời gian bị chậm trước khi tới bộ thu thập cũng thuộc độ trễ đầu cuối.

Đối với batch, lịch chạy thành công không thay thế được thời hạn dữ liệu sẵn sàng. Cần tính cả việc kiểm tra dbt và công bố bảng hoặc snapshot cho người sử dụng.

## 2. Tình huống thực hành và dữ kiện

Một nhóm đã đưa nền tảng bán lẻ vào vận hành. Cần đánh giá một kỳ hiện tại B so với kỳ cơ sở A.

### 2.1. Điều kiện so sánh

- Mỗi kỳ dài 30 ngày, dùng UTC; kỳ B có 720 cửa sổ theo giờ.
- Cả hai kỳ có cùng phạm vi sản phẩm, môi trường và cách phân loại chi phí.
- Số liệu B được chốt sau khi mọi thời hạn trong kỳ đã qua và sổ chi phí đã đối soát.
- Khối lượng là dữ liệu nguồn hợp lệ, đã loại bản gửi lặp; dùng TB thập phân, tức 1 TB = 10^12 byte.
- Kỳ A xử lý 1,5 TB; kỳ B xử lý 2,4 TB. Không dùng dung lượng nén trong lakehouse thay cho đại lượng này.
- Chưa có đủ bằng chứng để quy toàn bộ thay đổi chi phí đơn vị cho tối ưu kỹ thuật. Tăng tải có thể làm phân bổ chi phí cố định hiệu quả hơn.

### 2.2. Chi phí vận hành

Đơn vị tiền trong toàn bộ bảng là **triệu đồng Việt Nam**, không phải nghìn đồng.

| Nhóm chi phí dịch vụ | Kỳ A | Kỳ B |
|---|---:|---:|
| Thu thập và truyền dữ liệu | 10 | 8 |
| Lưu trữ | 8 | 10 |
| Biến đổi dữ liệu | 22 | 14 |
| Truy vấn và phục vụ dữ liệu | 12 | 9 |
| Giám sát, chất lượng và catalog | 4 | 4 |
| Điều phối tác vụ | 4 | 3 |
| **Tổng chi phí dịch vụ trực tiếp** | **60** | **48** |

Các khoản trong bảng đã gồm phần chi phí dùng chung được phân bổ và dùng cùng cách xử lý thuế, ưu đãi ở cả hai kỳ. Không cộng thêm chi phí dùng chung một lần nữa.

Thông tin nguồn lực khác:

| Đại lượng | Kỳ A | Kỳ B | Cách hiểu |
|---|---:|---:|---|
| Giờ kỹ sư vận hành | 120 giờ | 75 giờ | Hai nhóm công việc được ghi nhận cùng phạm vi |
| Đơn giá nguồn lực kỹ sư | 0,2 triệu/giờ | 0,2 triệu/giờ | Chi phí quy đổi nội bộ |
| Giờ chuẩn bị báo cáo của chuyên viên | 160 giờ | 60 giờ | Nhóm người khác, không trùng giờ kỹ sư |
| Đơn giá nguồn lực chuyên viên | 0,2 triệu/giờ | 0,2 triệu/giờ | Giá trị năng lực được giải phóng |

Đội ngũ vẫn được giữ nguyên và không có khoản giảm chi tiền nhân sự đã được xác nhận. Do đó, giảm giờ lao động tạo thêm năng lực làm việc, chưa tự động tạo tiết kiệm tiền mặt.

Chi phí đầu tư chuyển đổi một lần là **60 triệu đồng**, chưa nằm trong bảng vận hành. Khoản này không bao gồm lại các giờ vận hành hoặc giờ chuyên viên nêu trên. Để dự phóng TCO 12 tháng trong bài, giả định mỗi tháng bằng kỳ B; không xét chiết khấu, thay đổi giá, tăng trưởng tiếp theo hay thuế bổ sung.

### 2.3. SLO cho dữ liệu doanh số theo giờ

Sản phẩm `sales_hourly` có SLO:

> Ít nhất 99% cửa sổ theo giờ đủ điều kiện phải được công bố cho người dùng trong vòng 45 phút từ lúc cửa sổ kết thúc, đồng thời vượt qua toàn bộ kiểm tra chất lượng quan trọng của bản công bố đó.

Một cửa sổ được coi là tốt khi **cùng một bản công bố** vừa truy vấn được vừa có kết quả kiểm tra đạt trước hoặc đúng hạn. Không được lấy thời gian truy vấn của bản cũ ghép với kết quả kiểm tra của bản mới.

Số liệu kỳ B:

- 720 cửa sổ được dự kiến cung cấp.
- 714 cửa sổ đạt cả hai điều kiện đúng hạn.
- 4 cửa sổ công bố muộn và 2 cửa sổ không đạt kiểm tra tại thời hạn. Hai nhóm này không giao nhau.
- Các tác vụ điều phối có 719 lần chạy thành công trên 720 lần chạy chính. Đây là chỉ số tác vụ, không phải tử số SLI của sản phẩm dữ liệu.
- Việc chạy lại thành công sau thời hạn giúp phục hồi dữ liệu nhưng không biến cửa sổ đã vi phạm thành cửa sổ tốt.

### 2.4. SLO cho luồng sự kiện

Sản phẩm `retail_events` có SLO:

> Ít nhất 99% sự kiện nguồn đủ điều kiện phải có bản ghi phục vụ truy vấn, vượt qua kiểm tra bắt buộc, trong vòng 120 giây từ thời điểm phát sinh tại nguồn.

Số liệu kỳ B:

- Có 120.000.000 sự kiện nguồn duy nhất, đủ điều kiện.
- Có 118.560.000 sự kiện đáp ứng cam kết.
- Các sự kiện còn lại không đáp ứng cam kết.
- Tổng sự kiện nguồn được xác nhận độc lập bằng đối soát nguồn, không suy từ số sự kiện đã ghi thành công vào bảng đích.
- Quy tắc đủ điều kiện đã được chốt trước kỳ đo. Bản gửi lặp không tạo thêm sự kiện; sự kiện bị mất tại đích vẫn nằm trong mẫu số.

Dữ liệu sai hợp đồng nguồn được cách ly và theo dõi bằng chỉ số riêng. Không được thay đổi định nghĩa hợp lệ sau khi biết kết quả để loại các sự kiện khó xử lý ra khỏi SLO.

### 2.5. Bằng chứng giá trị kinh doanh

- Một thử nghiệm có nhóm so sánh phù hợp đã xác nhận **10 triệu đồng lợi nhuận đóng góp tăng thêm** trong kỳ B từ ứng dụng sử dụng dữ liệu này.
- Con số 10 triệu đã trừ chi phí biến đổi kinh doanh liên quan, nhưng chưa trừ chi phí nền tảng được trình bày ở trên.
- Trong tình huống học tập, phần lợi nhuận này độc lập với lợi ích tiết kiệm thời gian, nên không trùng nhau.
- Chưa có bằng chứng đủ mạnh để định giá tiền cho các sự cố tránh được hoặc cho tất cả bảng dữ liệu đã tạo.

Không suy lợi nhuận từ doanh thu tăng thêm nếu chưa trừ giá vốn, hoàn trả và chi phí biến đổi liên quan.

## 3. Thiết kế phép đo có thể kiểm toán

### 3.1. Thu thập bằng chứng ở các lớp

| Lớp | Bằng chứng nên giữ | Mục đích |
|---|---|---|
| Nguồn và thu thập | Tổng bản ghi nguồn, khóa sự kiện, thời gian nguồn, offset hoặc manifest | Phát hiện mất dữ liệu, xác định mẫu số |
| Điều phối | Lịch dự kiến, lần chạy, retry, thời gian bắt đầu/kết thúc | Điều tra chậm trễ, không thay thế SLI đầu cuối |
| Spark/lakehouse | Phiên bản xử lý, snapshot, số bản ghi, byte đọc/ghi | Theo dõi biến đổi và chi phí |
| dbt/chất lượng | Phiên bản model, kết quả kiểm tra, bản dữ liệu được kiểm tra | Xác nhận điều kiện công bố |
| Phục vụ | Thời điểm truy vấn được, độ trễ truy vấn, người sử dụng | Đo trải nghiệm thực tế |
| Tài chính | Khoản phí, kỳ sử dụng, nhãn, quy tắc phân bổ | Đối soát chi phí |
| Kinh doanh | Quyết định sử dụng dữ liệu, thời gian thao tác, kết quả thử nghiệm | Xác nhận giá trị |

Lineage giúp nối một sự cố hoặc khoản phí với các sản phẩm phụ thuộc. Lineage cho biết quan hệ phụ thuộc, không tự chứng minh một thay đổi kinh doanh là do nền tảng gây ra.

Giữ các khóa nối như `product_id`, `window_id`, `release_id`, `run_id`, `source_event_id`, phiên bản mã và phiên bản dữ liệu. Tránh lưu dữ liệu cá nhân thô trong log chỉ để phục vụ đo lường.

### 3.2. Bắt đầu từ danh sách được kỳ vọng

Nếu chỉ đếm những cửa sổ có bản ghi xuất bản, cửa sổ bị mất hoàn toàn sẽ biến mất khỏi mẫu số và làm chỉ số đẹp giả tạo.

Ví dụ SQL dưới đây là truy vấn đọc minh họa theo cú pháp PostgreSQL, trên hai bảng bằng chứng giả định:

- `expected_windows`: đúng một dòng cho mỗi cửa sổ dự kiến, gồm `window_id`, `product_id`, `deadline_at`.
- `window_service_facts`: tối đa một dòng cho mỗi cửa sổ; `first_qualified_at` là thời điểm đầu tiên một bản công bố vừa truy vấn được vừa đạt kiểm tra bắt buộc. Trường này có thể rỗng.
- Hai bảng đã được lọc theo cùng kỳ đánh giá và sản phẩm trong truy vấn. Thời điểm chốt số liệu phải sau mọi deadline của kỳ.

```sql
WITH observed AS (
    SELECT
        e.window_id,
        CASE
            WHEN f.first_qualified_at <= e.deadline_at THEN 1
            ELSE 0
        END AS is_good
    FROM expected_windows AS e
    LEFT JOIN window_service_facts AS f
        ON f.window_id = e.window_id
    WHERE e.product_id = 'sales_hourly'
      AND e.deadline_at >= :period_start
      AND e.deadline_at < :period_end
      AND e.deadline_at <= :as_of
)
SELECT
    COUNT(*) AS eligible_windows,
    SUM(is_good) AS good_windows,
    COUNT(*) - SUM(is_good) AS bad_windows,
    100.0 * SUM(is_good) / NULLIF(COUNT(*), 0) AS sli_percent
FROM observed;
```

Ở ví dụ này, kỳ được gán theo `deadline_at`. Nếu hợp đồng thực tế gán theo `window_end`, phải lọc theo trường đó và chờ mọi deadline tương ứng kết thúc. Không trộn hai cách cắt kỳ.

Trước khi dùng kết quả:

- Kiểm tra tính duy nhất của khóa; một phép join nhân bản dòng sẽ làm sai tỷ lệ.
- Không đánh dấu tốt cho cửa sổ mất telemetry.
- Không tự loại cửa sổ không có bản ghi đích.
- Khi mẫu số bằng 0, báo không có quan sát đủ điều kiện, không báo 100%.
- Lưu phiên bản định nghĩa SLI, dữ liệu bằng chứng và thời điểm chốt.

Với streaming, dùng đối soát từ nguồn để tìm sự kiện không có ở đích. Nếu chỉ có log thành công của consumer, chưa đủ dữ liệu để kết luận đạt SLO.

### 3.3. Xử lý thiếu dữ liệu và sửa số liệu

Khoảng trống giám sát không phải bằng chứng dịch vụ tốt. Nếu thiếu dữ liệu đo, báo rõ tỷ lệ quan sát và trạng thái chưa xác định theo quy tắc đã thống nhất; không lặng lẽ cho điểm tốt hoặc bỏ khỏi mẫu số.

Một kiểm tra chất lượng đạt chỉ phản ánh bộ kiểm tra được định nghĩa, không bảo đảm mọi sai sót nghiệp vụ đã được phát hiện. Khi phát hiện lỗi muộn:

1. Xác định bản công bố và cửa sổ bị ảnh hưởng qua lineage.
2. Áp dụng chính sách điều chỉnh SLI đã thống nhất.
3. Nếu phải sửa kết quả kỳ trước, giữ cả bản cũ, bản mới và lý do.
4. Bổ sung phép kiểm tra còn thiếu và đánh giá lại mức bao phủ.

Phân biệt sửa dữ liệu phục vụ người dùng với sửa lịch sử bằng chứng vận hành. Không ghi đè lịch sử chỉ để báo cáo trông tốt hơn.

## 4. Đánh giá chi phí và hiệu quả sử dụng

### 4.1. Tách ba cách nhìn về chi phí

**Chi phí dịch vụ trực tiếp** gồm các khoản tài nguyên và dịch vụ dùng để vận hành, như compute, storage, truyền dữ liệu, truy vấn, điều phối và giám sát.

**Chi phí nguồn lực đầy đủ** bổ sung công sức vận hành, hỗ trợ, quản trị và các khoản liên quan trong phạm vi đã chọn. Chi phí nhân sự quy đổi hữu ích cho quyết định sử dụng năng lực, nhưng không nhất thiết là khoản tiền có thể cắt ngay.

**Tổng chi phí sở hữu (TCO)** xem xét cả vòng thời gian, gồm đầu tư ban đầu và chi phí vận hành. Phải nêu rõ phạm vi, thời hạn và giả định.

Với dữ kiện bài học:

```text
Chi phí nguồn lực vận hành mỗi tháng
    = Chi phí dịch vụ trực tiếp
    + Giờ kỹ sư vận hành × Đơn giá nguồn lực

TCO 12 tháng của phương án mới
    = Đầu tư chuyển đổi một lần
    + 12 × Chi phí nguồn lực vận hành kỳ B
```

Ở đây, giờ chuyên viên chuẩn bị báo cáo là lợi ích cho bên sử dụng, không được cộng vào chi phí vận hành kỹ thuật rồi lại tính toàn bộ là lợi ích riêng mà không giải thích phạm vi.

Không vừa cộng nguyên khoản đầu tư 60 triệu vào TCO, vừa cộng thêm khoản phân bổ của cùng khoản đó cho từng tháng trong cùng phép tính.

### 4.2. Dùng chi phí đơn vị cùng chi phí tổng

```text
Chi phí đơn vị theo TB nguồn
    = Chi phí dịch vụ trực tiếp / TB nguồn hợp lệ đã xử lý

Mức thay đổi (%)
    = (Giá trị kỳ B - Giá trị kỳ A) / Giá trị kỳ A × 100%
```

Các đơn vị khác có thể phù hợp hơn với từng sản phẩm:

- Đồng trên một triệu sự kiện duy nhất.
- Đồng trên một cửa sổ dữ liệu tốt.
- Đồng trên một truy vấn có ích hoặc một báo cáo được sử dụng.
- Đồng trên một miền dữ liệu đang được phục vụ.

Không so sánh hai chi phí đơn vị có mẫu số khác nhau. TB nguồn, TB nén lưu trữ và TB quét truy vấn đo ba hoạt động khác nhau.

Chi phí trên một đơn vị tốt giúp lộ chi phí của retry, thất bại hoặc dữ liệu không sử dụng được. Tuy nhiên, đừng lấy toàn bộ 48 triệu chi phí của hai sản phẩm chia cho 714 cửa sổ doanh số rồi gọi đó là chi phí riêng của `sales_hourly`. Phải có phân bổ theo sản phẩm trước.

### 4.3. Phân bổ chi phí dùng chung

Có thể dùng:

- Compute: thời gian sử dụng hoặc tài nguyên thực tế theo job.
- Storage: byte-ngày theo vùng và sản phẩm.
- Query: byte quét, thời gian xử lý hoặc mức sử dụng đã đo.
- Orchestrator, catalog: tiêu thức được thống nhất theo tải hoặc số sản phẩm.

Tiêu thức là một mô hình phân bổ, không phải chân lý tuyệt đối. Một sản phẩm có nhiều truy vấn nhẹ không nhất thiết gây chi phí cao hơn sản phẩm có ít truy vấn rất nặng.

Mỗi kỳ phải bảo đảm:

```text
Tổng chi phí đã phân bổ cho các sản phẩm
    + Chi phí chưa phân bổ
    = Tổng chi phí trong sổ đối soát
```

Giữ riêng phần chưa phân bổ để xử lý, không bỏ nó khỏi báo cáo. Các khoản cam kết trả trước, tín dụng tạm thời và phí phát sinh muộn cần được xử lý nhất quán giữa các kỳ.

### 4.4. Giải thích thay đổi, không chỉ báo phần trăm

Chi phí có thể thay đổi do:

- Tăng hoặc giảm khối lượng dữ liệu.
- Thay đổi cơ cấu workload và truy vấn.
- Tối ưu model dbt, partition pruning, xử lý incremental.
- Thay đổi mức song song Spark, shuffle hoặc số lượng file nhỏ.
- Thay đổi lưu giữ dữ liệu, số bản sao và chính sách snapshot.
- Retry, backfill hoặc sự cố làm tăng lượng xử lý không tạo giá trị.
- Thay đổi giá hoặc cách phân bổ.

Trong tình huống này, storage tăng trong khi tổng chi phí giảm. Cần xem đây là thay đổi cơ cấu thay vì kết luận mọi lớp đều được tối ưu. So sánh thêm cùng loại workload và cùng yêu cầu dịch vụ sẽ giúp phân biệt hiệu ứng tăng quy mô với cải thiện kỹ thuật thực sự.

## 5. Đánh giá SLO và ngân sách lỗi

### 5.1. SLI, SLO và SLA

- **SLI** là phép đo thực tế, như tỷ lệ cửa sổ dữ liệu tốt.
- **SLO** là mục tiêu cho phép đo đó trong một kỳ xác định.
- **SLA** là cam kết có điều khoản giữa các bên, có thể gồm hệ quả khi vi phạm. Không tự gọi một mục tiêu nội bộ là SLA.

Với tỷ lệ quan sát tốt:

```text
SLI = Số đơn vị tốt / Số đơn vị đủ điều kiện

Số đơn vị lỗi = Số đơn vị đủ điều kiện - Số đơn vị tốt

Ngân sách lỗi = (1 - SLO) × Số đơn vị đủ điều kiện

Tỷ lệ ngân sách đã dùng = Số đơn vị lỗi / Ngân sách lỗi
```

Nếu SLO là 99%, dùng 0,99 trong công thức. Không dùng số 99.

Đơn vị của ngân sách lỗi phải đi theo SLI. SLI theo cửa sổ tạo ngân sách theo cửa sổ; SLI theo sự kiện tạo ngân sách theo sự kiện. Không tự đổi chúng thành số phút downtime.

### 5.2. Đánh giá từng cam kết riêng

Không lấy SLI doanh số và SLI sự kiện cộng lại rồi chia hai để quyết định nền tảng đạt hay không. Hai cam kết có đơn vị khác nhau và người dùng khác nhau.

Tương tự, với các phân vùng có lượng sự kiện khác nhau:

```text
SLI tổng = Tổng sự kiện tốt của mọi phân vùng
          / Tổng sự kiện đủ điều kiện của mọi phân vùng
```

Không lấy trung bình không trọng số của các tỷ lệ phân vùng.

Số trung bình độ trễ hoặc p95 tốt cũng không chứng minh mục tiêu “99% trong 120 giây” đã đạt. Phải đếm trực tiếp tỷ lệ đáp ứng đúng ngưỡng đã cam kết.

### 5.3. Sử dụng ngân sách lỗi để ra quyết định

Ngân sách còn dương cho biết kỳ đo chưa vượt mức lỗi cho phép, không phải lời mời chủ động gây thêm lỗi.

Khi ngân sách gần cạn hoặc đã vượt:

- Ưu tiên nguyên nhân ảnh hưởng người dùng nhiều nhất.
- Hạn chế thay đổi làm tăng rủi ro cho đúng sản phẩm bị ảnh hưởng.
- Giữ khả năng triển khai bản sửa lỗi và phục hồi an toàn.
- Đặt điều kiện phục hồi và người chịu trách nhiệm.
- Không dừng mọi dự án không liên quan chỉ vì một sản phẩm vi phạm.

Đối với cảnh báo trong kỳ, đo tốc độ lỗi ở các cửa sổ ngắn và dài. Với SLI theo sự kiện, tỷ lệ tiêu hao phụ thuộc lượng sự kiện và tỷ lệ lỗi, không đơn thuần phụ thuộc thời gian đồng hồ. Dữ liệu tải thấp cần được xử lý để tránh cảnh báo từ một mẫu quá nhỏ.

SLO cũ không được hạ xuống sau sự cố chỉ để đổi kết quả của kỳ đã chốt. Nếu cần đổi dịch vụ, thương lượng mục tiêu mới cho kỳ sau cùng bên sử dụng và lưu phiên bản hợp đồng.

## 6. Đánh giá giá trị mà không phóng đại

### 6.1. Lập chuỗi bằng chứng

```text
Sản phẩm dữ liệu
    → Một nhóm thực sự sử dụng
    → Thao tác hoặc quyết định thay đổi
    → Kết quả đo được
    → Phần kết quả có thể quy cho thay đổi
```

Số bảng, số pipeline và số người được cấp quyền mới là đầu ra hoặc khả năng tiếp cận. Cần thêm số người dùng hoạt động, tác vụ thực sự hoàn tất và kết quả nghiệp vụ để nói về giá trị.

Ví dụ:

| Quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Thời gian chuẩn bị báo cáo giảm | Giải phóng thời gian theo phép đo | Tiền lương đã giảm |
| Nhiều dashboard được tạo | Tăng số sản phẩm phân tích | Lợi nhuận đã tăng |
| Đối soát sai lệch ít hơn | Cải thiện theo chỉ số đối soát | Mọi tổn thất được tránh đều có thể quy tiền |
| Thử nghiệm có nhóm so sánh cho kết quả tốt hơn | Có bằng chứng về tác động trong phạm vi thử nghiệm | Kết quả sẽ giữ nguyên ở mọi mùa và mọi nhóm |

### 6.2. Tách lợi ích tiền mặt và năng lực được giải phóng

Trong bài này:

- Giảm phí dịch vụ là tiết kiệm tiền chi trực tiếp.
- Giảm giờ kỹ sư và chuyên viên là giá trị năng lực, chưa xác nhận thành giảm tiền chi.
- Lợi nhuận đóng góp tăng thêm được xem là lợi ích tiền mặt cho phép tính tình huống, với giả định đã nêu.
- Không định giá các sự cố tránh được vì chưa đủ bằng chứng.

Nếu đưa thời gian giải phóng vào một kịch bản giá trị kinh tế, phải nói rõ đó là quy đổi nguồn lực và ai sẽ sử dụng năng lực ấy. Không gọi tổng này là tiết kiệm ngân sách.

### 6.3. Payback và ROI chỉ có ý nghĩa khi cùng cơ sở

Với lợi ích tiền mặt định kỳ ổn định:

```text
Lợi ích tiền mặt ròng mỗi tháng
    = Tiết kiệm tiền chi
    + Lợi nhuận đóng góp tăng thêm được xác nhận
    - Chi phí tăng thêm chưa tính ở nơi khác

Thời gian hoàn vốn đơn giản
    = Đầu tư ban đầu / Lợi ích tiền mặt ròng mỗi tháng

ROI đơn giản 12 tháng
    = (12 × Lợi ích tiền mặt ròng mỗi tháng - Đầu tư ban đầu)
      / Đầu tư ban đầu
```

Nếu lợi ích ròng không dương, không báo một thời gian hoàn vốn hữu hạn bằng công thức trên. Nếu lợi ích theo mùa hoặc tăng dần, dùng dòng tiền từng kỳ thay vì nhân thẳng một tháng lên 12.

Cần công bố mức tin cậy và thử kịch bản thận trọng. Không cộng phần giảm giờ lao động vào lợi ích tiền mặt khi tiền chi nhân sự chưa giảm.

## 7. Đề bài thực hành

Dùng duy nhất dữ kiện trong mục 2. Các câu hỏi này không yêu cầu chạy SQL, cloud, Spark hay dbt thực tế.

### Phần A: Chi phí

1. Tính thay đổi tổng chi phí dịch vụ trực tiếp và thay đổi khối lượng nguồn.
2. Tính chi phí dịch vụ trên TB nguồn của hai kỳ và mức thay đổi.
3. Tính chi phí nguồn lực vận hành mỗi tháng, có thêm giờ kỹ sư.
4. Tính TCO 12 tháng cho phương án mới; so với duy trì mức nguồn lực kỳ A trong 12 tháng.
5. Giải thích vì sao chưa thể tuyên bố toàn bộ cải thiện chi phí/TB là do tối ưu Spark hoặc dbt.

### Phần B: Chất lượng dịch vụ

1. Tính SLI, số lỗi, ngân sách lỗi và tỷ lệ ngân sách đã dùng của mỗi sản phẩm.
2. Kết luận đạt hoặc không đạt từng SLO.
3. Với `sales_hourly`, trong mẫu số 720 không đổi, có thể có tối đa bao nhiêu cửa sổ lỗi mà vẫn đạt 99%? Có thể thêm bao nhiêu lỗi nữa?
4. Vì sao tỷ lệ tác vụ thành công không thay thế được SLI đầu cuối?
5. Nếu một sự kiện nguồn không có tại bảng đích, phép đo nào bảo đảm nó vẫn bị tính là lỗi?

### Phần C: Giá trị và quyết định

1. Tính giá trị năng lực kỹ sư và chuyên viên được giải phóng, trình bày tách khỏi tiền mặt.
2. Tính lợi ích tiền mặt ròng tháng B, hoàn vốn và ROI 12 tháng theo giả định lợi ích lặp lại.
3. Tính lại hoàn vốn và ROI nếu chỉ chấp nhận tiết kiệm phí dịch vụ, chưa chấp nhận lợi nhuận tăng thêm.
4. Đưa ra ba hành động tiếp theo, mỗi hành động có chủ sở hữu theo vai trò, thời hạn tương đối, phép đo và điều kiện dừng hoặc hoàn tác.
5. Viết kết luận ngắn cho người phụ trách nền tảng. Không dùng từ “thành công” chung chung nếu vẫn có SLO vi phạm.

## 8. Tự đối chiếu kết quả

### 8.1. Chi phí

**Chi phí dịch vụ trực tiếp:**

```text
Thay đổi = 48 - 60 = -12 triệu đồng
Tỷ lệ thay đổi = -12 / 60 = -20%

Khối lượng tăng = 2,4 - 1,5 = 0,9 TB
Tỷ lệ tăng = 0,9 / 1,5 = 60%
```

**Chi phí dịch vụ theo TB nguồn:**

```text
Kỳ A: 60 / 1,5 = 40 triệu đồng/TB
Kỳ B: 48 / 2,4 = 20 triệu đồng/TB

Thay đổi = (20 - 40) / 40 = -50%
```

Tổng chi phí giảm 20% khi tải tăng 60%; chi phí đơn vị giảm 50%. Các kết quả này mô tả hiệu quả quan sát được. Muốn xác nhận nguyên nhân kỹ thuật, cần phân rã chi phí cố định, chi phí theo tải, cấu trúc workload và thay đổi triển khai.

**Chi phí nguồn lực vận hành:**

```text
Kỳ A: 60 + 120 × 0,2 = 84 triệu đồng/tháng
Kỳ B: 48 + 75 × 0,2 = 63 triệu đồng/tháng
Giảm theo mô hình nguồn lực: 84 - 63 = 21 triệu đồng/tháng
```

Khoản 21 triệu gồm 12 triệu giảm phí dịch vụ và 9 triệu quy đổi năng lực kỹ sư. Không có bằng chứng giảm 21 triệu tiền chi thực tế.

**TCO theo phạm vi nguồn lực trong 12 tháng:**

```text
Phương án mới: 60 + 12 × 63 = 816 triệu đồng
Duy trì mức A: 12 × 84 = 1.008 triệu đồng
Chênh lệch: 1.008 - 816 = 192 triệu đồng
```

Đây là kịch bản TCO có quy đổi nhân sự theo giả định mỗi tháng giữ nguyên. Chênh lệch 192 triệu không phải toàn bộ là tiền mặt tiết kiệm được.

### 8.2. SLO doanh số theo giờ

```text
SLI = 714 / 720 = 99,1667%
Số cửa sổ lỗi = 720 - 714 = 6
Ngân sách lỗi = 1% × 720 = 7,2 cửa sổ
Ngân sách đã dùng = 6 / 7,2 = 83,33%
Ngân sách còn lại theo phép tính = 1,2 cửa sổ
```

Kết luận: **đạt SLO 99% trong kỳ B**.

Ngân sách tính ra có thể là số thập phân, nhưng cửa sổ lỗi là số nguyên:

- Tối đa 7 cửa sổ lỗi: 713/720 = 99,0278%, vẫn đạt.
- 8 cửa sổ lỗi: 712/720 = 98,8889%, không đạt.
- Từ trạng thái 6 lỗi, chỉ thêm được 1 cửa sổ lỗi với cùng mẫu số 720.

Con số 1,2 không có nghĩa hệ thống được phép làm lỗi một phần cửa sổ hoặc đã chắc chắn còn dư năng lực cho một kỳ khác.

Tỷ lệ tác vụ thành công 719/720 không phản ánh việc công bố trễ và kiểm tra dữ liệu không đạt. Nó không thể thay thế 714/720 trong báo cáo SLO.

### 8.3. SLO sự kiện

```text
SLI = 118.560.000 / 120.000.000 = 98,8%
Số sự kiện lỗi = 1.440.000
Ngân sách lỗi = 1% × 120.000.000 = 1.200.000
Ngân sách đã dùng = 1.440.000 / 1.200.000 = 120%
Vượt ngân sách = 240.000 sự kiện
```

Kết luận: **không đạt SLO 99% trong kỳ B**, thấp hơn mục tiêu 0,2 điểm phần trăm.

Để đạt 99% với mẫu số này phải có ít nhất 118.800.000 sự kiện tốt. Dữ kiện hiện tại thiếu 240.000 sự kiện tốt so với ngưỡng đó. Chạy bù sau thời hạn phục hồi dữ liệu nhưng không hồi tố thời gian đáp ứng.

Phép đối soát nguồn-đích theo khóa sự kiện bảo đảm sự kiện không xuất hiện ở đích vẫn nằm trong mẫu số và được phân loại lỗi. Chỉ đọc bảng đích sẽ không làm được điều này.

Không lấy việc batch đạt SLO để che việc streaming không đạt.

### 8.4. Giá trị

**Năng lực được giải phóng, chưa phải tiền mặt:**

```text
Kỹ sư: (120 - 75) × 0,2 = 9 triệu đồng/tháng
Chuyên viên: (160 - 60) × 0,2 = 20 triệu đồng/tháng
Tổng quy đổi năng lực: 29 triệu đồng/tháng
```

Hai khoản không trùng nhóm người và công việc theo dữ kiện. Khoản 9 triệu đã xuất hiện trong chênh lệch chi phí nguồn lực vận hành; nếu dùng chênh lệch đó trong báo cáo tổng giá trị, không cộng thêm 9 triệu lần nữa.

**Kịch bản tiền mặt có lợi nhuận tăng thêm đã xác nhận:**

```text
Tiết kiệm phí dịch vụ = 12 triệu đồng/tháng
Lợi nhuận đóng góp tăng thêm = 10 triệu đồng/tháng
Lợi ích tiền mặt ròng = 12 + 10 = 22 triệu đồng/tháng

Hoàn vốn đơn giản = 60 / 22 ≈ 2,73 tháng
Lợi ích tiền mặt ròng 12 tháng trước đầu tư = 22 × 12 = 264 triệu
Lợi ích sau đầu tư = 264 - 60 = 204 triệu
ROI đơn giản = 204 / 60 = 340%
```

Kết quả trên là dự phóng, không phải lợi ích 12 tháng đã thực thu. Nó giả định khoản tiết kiệm và lợi nhuận lặp lại, không phát sinh chi phí tăng thêm chưa tính.

**Kịch bản thận trọng chỉ tính tiết kiệm phí dịch vụ:**

```text
Hoàn vốn = 60 / 12 = 5 tháng
ROI 12 tháng = (12 × 12 - 60) / 60 = 140%
```

Sự khác nhau giữa hai kịch bản cho thấy mức phụ thuộc vào giả định giá trị kinh doanh. Nếu cần bỏ thêm tiền để khắc phục SLO streaming, phải cập nhật dự phóng sau khi có ước lượng được duyệt.

## 9. Chuyển kết quả thành kế hoạch vận hành

Một kết luận hữu ích cần nối chỉ số với hành động, thay vì chỉ gắn màu xanh hoặc đỏ cho dashboard.

### 9.1. Ưu tiên theo rủi ro và giá trị

| Ưu tiên | Hành động đề xuất | Vai trò chịu trách nhiệm | Thời hạn tương đối | Bằng chứng và điều kiện chấp nhận |
|---|---|---|---|---|
| 1 | Điều tra phần streaming không đáp ứng 120 giây; phân đoạn theo nguồn, khóa, thời gian và phiên bản | Kỹ sư streaming cùng SRE dữ liệu | Trong tuần đầu | Đối soát đủ mẫu số; xác định nhóm nguyên nhân, không chỉ nhìn độ trễ trung bình |
| 2 | Thử bản sửa có kiểm soát, như xử lý lệch tải hoặc giảm nút thắt phục vụ, sau khi có bằng chứng | Chủ sản phẩm dữ liệu và kỹ sư Spark | Trong hai tuần tiếp theo | Canary hoặc replay dữ liệu đã khử nhạy cảm; đạt ngưỡng chất lượng, độ trễ và trần chi phí thử nghiệm đã duyệt |
| 3 | Rà tài nguyên nhàn rỗi, truy vấn quét dư, retry và lưu giữ; không giảm cam kết dịch vụ khi chưa thống nhất | Chủ nền tảng và người phụ trách chi phí | Trong kỳ đánh giá kế tiếp | Tiết kiệm được đối soát; SLI không suy giảm; có khả năng hoàn tác |

Đây là kế hoạch đề xuất, không phải thao tác được thực hiện bởi bài học. Vai trò, hạn mức và lịch triển khai thực tế cần được nhóm sở hữu xác nhận.

Với thử nghiệm sửa streaming:

- Đặt giả thuyết có thể bác bỏ, ví dụ một nhóm khóa gây nghẽn chiếm phần lớn vi phạm.
- Giới hạn phạm vi và thời lượng thử nghiệm; giữ số liệu trước/sau trên tải so sánh được.
- Dừng hoặc hoàn tác khi kiểm tra chất lượng quan trọng thất bại, SLI xấu đi hoặc vượt trần chi phí đã duyệt.
- Kiểm tra cả tính đúng của bản ghi, không chỉ tốc độ.
- Sau canary thành công, theo dõi cửa sổ vận hành phù hợp; một mẫu thử ngắn không chứng minh cả kỳ 30 ngày đã đạt.

Không bật song song tối đa hoặc giữ mọi cluster chạy liên tục chỉ để “bảo đảm SLO” mà không đo hiệu quả. Ngược lại, gom batch lớn để giảm chi phí có thể làm tăng độ trễ và phải được đánh giá theo hợp đồng dịch vụ hiện hành.

### 9.2. Mẫu kết luận quản trị

> Trong kỳ B, chi phí dịch vụ giảm từ 60 xuống 48 triệu đồng khi lượng dữ liệu nguồn tăng từ 1,5 lên 2,4 TB; chi phí/TB giảm 50%. Sản phẩm doanh số đạt 99,1667% so với SLO 99%, nhưng đã dùng 83,33% ngân sách lỗi. Luồng sự kiện chỉ đạt 98,8%, dùng 120% ngân sách lỗi, nên chưa đáp ứng cam kết. Lợi ích tiền mặt ước tính là 22 triệu đồng/tháng nếu lợi nhuận tăng thêm tiếp tục lặp lại; 29 triệu đồng giá trị năng lực được báo riêng, không gọi là tiền tiết kiệm. Tiếp tục khai thác nền tảng, ưu tiên khắc phục streaming và chỉ triển khai tối ưu chi phí sau khi kiểm chứng không làm giảm dịch vụ.

Kết luận này không tuyên bố nền tảng đạt mọi mục tiêu chỉ vì chi phí giảm. Nó cũng không phủ nhận toàn bộ giá trị chỉ vì một SLO vi phạm.

## 10. Hồ sơ bàn giao và tiêu chí hoàn thành capstone

Báo cáo đánh giá nên kèm:

1. **Hợp đồng đo:** sản phẩm, kỳ, múi giờ, mẫu số, ngưỡng, ngoại lệ và phiên bản SLO.
2. **Sổ chi phí:** bảng chi phí, cách phân bổ, khoản chưa phân bổ và đối soát tổng.
3. **Bằng chứng dịch vụ:** lịch cửa sổ dự kiến, đối soát sự kiện, bản công bố và kết quả kiểm tra chất lượng.
4. **Liên kết lineage:** đường đi từ nguồn đến sản phẩm, phiên bản job/model và phạm vi ảnh hưởng sự cố.
5. **Phân tích giá trị:** tiết kiệm tiền mặt, năng lực được giải phóng và tác động kinh doanh, tách rõ mức tin cậy.
6. **Quyết định:** giữ, sửa, tối ưu hoặc đổi phạm vi, với người sở hữu và phép đo chấp nhận.
7. **Nhịp đánh giá tiếp theo:** cảnh báo độ tin cậy liên tục, kiểm tra xu hướng ngắn hạn và đối soát kỳ chi phí định kỳ.

### Checklist trước khi chốt

- [ ] Chi phí tổng và chi phí đơn vị dùng cùng phạm vi, cùng đơn vị đo.
- [ ] Không loại sự kiện mất hoặc cửa sổ không xuất bản khỏi mẫu số.
- [ ] SLI đầu cuối bao gồm điều kiện chất lượng và khả năng truy vấn.
- [ ] Retry và backfill không xóa vi phạm deadline đã xảy ra.
- [ ] Các SLO khác đơn vị được kết luận riêng.
- [ ] Ngân sách lỗi được tính từ số đếm chưa làm tròn.
- [ ] Phần thiếu telemetry và điều chỉnh lịch sử được công khai.
- [ ] Chi phí dùng chung, khoản đầu tư và công sức không bị cộng hai lần.
- [ ] Năng lực được giải phóng không bị gọi là tiết kiệm tiền mặt.
- [ ] ROI và hoàn vốn ghi rõ giả định, phạm vi và kịch bản thận trọng.
- [ ] Hành động tối ưu có chủ sở hữu, bằng chứng, trần thử nghiệm và cách hoàn tác.

Đích đến của đánh giá sau vận hành là một quyết định có thể giải thích và kiểm chứng: nền tảng đang phục vụ ai, đáng tin đến đâu, tốn bao nhiêu và cần thay đổi điều gì tiếp theo.
