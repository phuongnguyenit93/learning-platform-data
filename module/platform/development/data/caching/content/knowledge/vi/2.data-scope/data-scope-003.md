# Đánh giá độ lệch truy cập và tập dữ liệu được đọc nhiều

## Mục tiêu học tập

Sau bài học thuộc chương **Phạm vi dữ liệu**, bạn có thể:

- Giải thích **độ lệch truy cập** (access skew), phân biệt tập key được đọc nhiều (**hot set**) với toàn bộ dữ liệu có thể được truy cập.
- Thu thập và phân tích tần suất truy cập theo **cache key**, khoảng thời gian và nhóm người dùng/ngữ cảnh nghiệp vụ.
- Tính mức độ tập trung lượt đọc của **top-K key** và ước lượng dung lượng cache, tải nguồn gốc có thể giảm.
- Nhận diện sự thay đổi của hot set theo thời gian, tác động của kích thước giá trị, cập nhật dữ liệu, TTL và eviction.
- Đưa ra quyết định có căn cứ về dữ liệu cần cache trong hệ thống dùng **Caffeine, Redis hoặc Spring Cache**, rồi thiết kế phép đo để xác minh hiệu quả.

## 1. Vấn đề: không phải dữ liệu nào cũng được đọc như nhau

Một hệ thống có thể lưu hàng triệu sản phẩm, nhưng phần lớn lượt xem hôm nay chỉ tập trung vào một số sản phẩm đang khuyến mãi. Ngược lại, dịch vụ tra cứu mã đơn hàng có thể nhận vô số truy vấn cho các mã khác nhau, mỗi mã chỉ xuất hiện một lần.

Hai hệ thống có cùng số lượng dữ liệu nhưng **tiềm năng cache rất khác nhau**:

- Nếu nhiều yêu cầu lặp lại cùng một key, giữ bản sao kết quả có thể giảm đáng kể số lần truy cập database/API gốc.
- Nếu gần như mỗi yêu cầu dùng một key mới, dữ liệu được nạp vào cache có thể không được dùng lại trước khi hết hạn hoặc bị đẩy ra.
- Nếu một số key nhận lưu lượng rất cao trong thời gian ngắn, cache vừa có cơ hội giảm tải lớn vừa phải đối mặt với nguy cơ **hot key** và **cache stampede**.

**Độ lệch truy cập (access skew)** là mức độ phân bố lượt đọc không đồng đều giữa các key. Mức độ lệch càng lớn thì một nhóm key nhỏ thường chiếm tỷ trọng lượt đọc càng cao.

Ví dụ trực quan:

| Phân bố lượt đọc | Quan sát | Hàm ý ban đầu |
| --- | --- | --- |
| Gần đồng đều | 10.000 key nhận lượng đọc gần bằng nhau | Cache nhỏ khó bao phủ nhiều request; cần kiểm tra khả năng tái sử dụng trong thời gian ngắn |
| Lệch mạnh | 100 key nhận phần lớn lượt đọc của 10.000 key | Có thể có một hot set nhỏ, phù hợp thử cache có giới hạn dung lượng |
| Lệch theo thời điểm | Sản phẩm A rất phổ biến buổi sáng, B phổ biến buổi tối | Phải xét cửa sổ đo và chính sách thích ứng |
| Lệch theo nhóm | Mỗi tenant hoặc khu vực có danh sách key phổ biến riêng | Phải tách đúng ngữ cảnh trong key và khi phân tích |

Độ lệch có thể gần với phân bố dạng **Zipf** (tần suất thường giảm theo thứ hạng), nhưng đây chỉ là mô hình tham khảo. **Không mặc định quy tắc 80/20 hay một số mũ Zipf cố định** nếu chưa có số liệu thực tế.

## 2. Phân biệt toàn bộ dữ liệu, tập làm việc và hot set

Trước khi đặt kích thước cache, hãy phân biệt ba tập dữ liệu:

| Khái niệm | Cách hiểu | Ví dụ |
| --- | --- | --- |
| **Tập dữ liệu toàn phần** | Mọi bản ghi có thể được tra cứu | 5 triệu sản phẩm |
| **Tập làm việc (working set)** | Những key thực sự được đọc trong một cửa sổ thời gian | 60.000 sản phẩm được xem trong một giờ |
| **Hot set** | Nhóm key có tần suất hoặc chi phí đọc nổi bật trong cửa sổ đó | 500 sản phẩm đóng góp 70% lượt xem |

Hot set là một **khái niệm phụ thuộc cửa sổ đo và tiêu chí chọn**, không phải thuộc tính cố định của dữ liệu. “Top 100 theo số lượt đọc trong 5 phút” có thể khác “top 100 trong 30 ngày”. Key có số lần đọc lớn trên cả ngày đôi khi chỉ tập trung trong một phút cao điểm.

Cũng cần phân biệt:

- **Hot key:** một key đơn lẻ nhận lượng request rất cao, có thể tạo nút thắt hoặc gây stampede khi hết hạn.
- **Hot set:** tập nhiều key được đọc nhiều; độ lớn của tập này là dữ liệu đầu vào để cân nhắc dung lượng cache.
- **Độ tái sử dụng (reuse):** số lần một giá trị được yêu cầu lại khi nó còn nằm trong cache. Key “phổ biến trong cả tháng” chưa chắc có nhiều hit nếu TTL chỉ 10 giây.
- **Độ mới (freshness):** giá trị còn phù hợp với trạng thái nguồn gốc đến đâu. Một key được đọc liên tục nhưng cũng đổi liên tục có thể khó cache an toàn.

**Mục tiêu đánh giá phạm vi dữ liệu:** chọn nhóm dữ liệu mà lợi ích đọc lại đủ lớn, có kích thước kiểm soát được và đáp ứng yêu cầu đúng đắn/độ mới.

## 3. Đo đúng “một lượt đọc” và “một key”

### 3.1. Chọn ranh giới đo trước cache

Để tìm phân bố nhu cầu thật, nên đếm các **yêu cầu đọc logic đủ điều kiện cache** tại điểm vào luồng đọc, trước khi ứng dụng quyết định hit hay miss. Nếu chỉ đếm truy vấn xuống database hoặc số lần cache miss, những key đã được cache tốt sẽ xuất hiện ít hơn và phân tích bị lệch.

Một sự kiện đo tối thiểu có thể chứa:

| Trường | Ý nghĩa |
| --- | --- |
| `timestamp` | Thời điểm request logic được thực hiện |
| `operation` | Loại thao tác: đọc chi tiết sản phẩm, đọc danh mục, tra cứu cấu hình... |
| `logical_key` | Định danh chuẩn hóa của kết quả được yêu cầu |
| `scope` | Bối cảnh ảnh hưởng kết quả: tenant, locale, vùng, phiên bản... khi phù hợp |
| `result_type` | Thành công, không tìm thấy, lỗi; để lọc đúng loại truy cập |
| `size_bytes` | Kích thước giá trị sau biểu diễn/serialization sẽ đưa vào cache |
| `origin_latency_ms` | Chi phí đọc nguồn gốc khi cần, đo trên mẫu miss hoặc giai đoạn chưa cache |
| `cache_hit` | Hit/miss sau khi cache được triển khai, dùng đo hiệu quả thực tế |

Hãy **chuẩn hóa key theo dữ liệu thực sự quyết định kết quả**. Ví dụ `product:v2:tenant-42:SKU-8:vi` và `product:v2:tenant-42:SKU-8:en` phải được phân biệt nếu nội dung khác ngôn ngữ. Không gộp hai người dùng/tenant vào cùng một giá trị cache khi điều kiện truy cập hoặc kết quả khác nhau.

Ngược lại, nếu một URL có các tham số theo dõi không ảnh hưởng kết quả, việc giữ chúng trong cache key sẽ tạo ra nhiều key khác nhau cho cùng một dữ liệu và làm giảm tỷ lệ tái sử dụng.

Khi ghi telemetry, **không cần lưu ID cá nhân hay token bí mật ở dạng thô**. Có thể ghi các trường phân nhóm không nhạy cảm, định danh đã băm bằng cơ chế phù hợp hoặc dữ liệu tổng hợp. Quy tắc bảo mật/giữ log vẫn áp dụng cho hệ thống quan sát cache.

### 3.2. Chọn các khoảng thời gian đại diện

Một phép đo duy nhất dễ bỏ sót đỉnh tải và sự thay đổi hành vi. Nên so sánh các cửa sổ, ví dụ:

- **1–5 phút:** nhận diện hot key đột biến, các đợt traffic dồn vào một thời điểm.
- **15–60 phút:** tìm tập key được lặp lại trong khoảng gần với TTL và nhu cầu vận hành.
- **1–7 ngày hoặc dài hơn khi cần:** nhận diện chu kỳ ngày/đêm, ngày làm việc và sự kiện định kỳ.

Mỗi cửa sổ nên có **thời gian bắt đầu/kết thúc rõ ràng**; tách traffic theo endpoint, tenant, khu vực hay nhóm nghiệp vụ khi các nhóm có phân bố hoặc SLA khác nhau. Tránh lấy trung bình cả tuần rồi kết luận cache chịu được một đợt flash sale kéo dài 10 phút.

### 3.3. Các sai lệch đo thường gặp

1. **Chỉ đếm miss:** bỏ qua các lượt đã được cache phục vụ, đánh giá sai thứ hạng hot key.
2. **Đếm request HTTP thay cho lookup logic:** một request có thể tạo nhiều lượt đọc; ngược lại, một request có thể không tra cứu gì.
3. **Gộp key không cùng ý nghĩa:** trộn ngôn ngữ, tenant, phân quyền hoặc phiên bản kết quả, dẫn đến kỳ vọng hit cao nhưng không an toàn.
4. **Chỉ lấy traffic trung bình:** che khuất thời gian cao điểm và đổi nhóm key phổ biến.
5. **Mẫu không đại diện:** phân tích một instance, một tenant lớn hoặc một giờ thấp điểm rồi suy rộng toàn hệ thống.
6. **Bỏ qua thay đổi dữ liệu:** key rất nhiều lượt đọc nhưng cứ vài giây lại cập nhật, gây nhiều invalidation và miss.

Ở quy mô lớn, không nhất thiết ghi từng lookup thành log chi tiết vĩnh viễn. Có thể tổng hợp theo phút, dùng lấy mẫu có kiểm soát hoặc các cấu trúc thống kê như **heavy hitters/Top-K**, **Count-Min Sketch**, **HyperLogLog** để giảm chi phí; cần nhớ chúng có sai số, đặc biệt ở nhóm key ít truy cập.

## 4. Những chỉ số mô tả độ lệch truy cập

Giả sử một cửa sổ có `N` lượt đọc đủ điều kiện, `U` key phân biệt. Key thứ `i` được yêu cầu `f_i` lần; sắp xếp các key từ nhiều lượt đọc nhất xuống ít nhất.

### 4.1. Tần suất, tỷ trọng và độ phủ top-K

- **Tần suất key:** `f_i` lượt đọc trong cửa sổ.
- **Tỷ trọng key:** `p_i = f_i / N`.
- **Độ phủ top-K (top-K request coverage):**

```text
Coverage(K) = (f_1 + f_2 + ... + f_K) / N
```

Ví dụ, `Coverage(100) = 0,70` nghĩa là 100 key phổ biến nhất đóng góp **70% số lượt đọc quan sát được**. Điều này rất hữu ích để so sánh kích thước tập cache cần thiết với tỷ lệ request có khả năng tái sử dụng.

**Độ phủ top-K chưa phải cache hit ratio.** Ngay cả khi cache chỉ giữ đúng top-K key, lần đọc đầu vẫn có thể miss; TTL, invalidation, eviction, biến động hot set và lỗi cache còn khiến tỷ lệ hit thực tế thấp hơn.

Một số điểm thường cần tính: `Coverage(1)`, `Coverage(10)`, `Coverage(100)`, `Coverage(1.000)`, cùng **tỷ lệ key được đọc đúng một lần**. Nhóm key chỉ xuất hiện một lần thường tạo áp lực dung lượng nhưng ít lợi ích khi cache đọc lặp lại.

### 4.2. Tải nguồn gốc và lợi ích theo chi phí

Khi triển khai cache, hãy đo riêng:

- **Hit ratio theo request:** `hits / (hits + misses)`.
- **Origin read rate:** số lần thực sự gọi database/API gốc mỗi giây; có thể giảm ít hơn hoặc nhiều hơn dự kiến tùy có gộp các lần nạp cùng key hay không.
- **Độ trễ p50/p95/p99:** cache có giảm độ trễ ở các phân vị quan trọng không?
- **Dung lượng, tỷ lệ eviction, số lần hết hạn/invalidation:** hot set có vừa cache và được giữ đủ lâu không?
- **Chi phí nguồn gốc tránh được:** số lượt tra cứu được loại bỏ nhân với chi phí tương ứng, có xét overhead của cache.

Không phải key nhiều request nhất luôn đáng cache nhất. Ví dụ giả định: nhóm A có 40.000 lượt đọc với chi phí nguồn gốc 5 ms/lượt; nhóm B có 15.000 lượt nhưng mỗi lượt đọc nguồn gốc tốn 100 ms. Nếu có thể tránh hoàn toàn các lượt đọc đó, tổng thời gian xử lý tại nguồn ước tính được tiết kiệm là **200 giây** cho A, trong khi B là **1.500 giây**. Vì vậy, ngoài tần suất còn cần đo chi phí xử lý, cập nhật và mức quan trọng của thao tác.

## 5. Ví dụ phân tích: một nhóm key nhỏ chiếm phần lớn lượt đọc

Giả sử trong **một giờ**, dịch vụ đọc thông tin sản phẩm có:

- **100.000** lượt đọc logic đủ điều kiện cache.
- **10.000** key phân biệt.
- Mỗi giá trị đưa vào cache chiếm trung bình **4 KiB** dữ liệu thuần; chưa tính key, cấu trúc chỉ mục, metadata và chi phí quản lý bộ nhớ.

Kết quả sắp xếp theo tần suất đọc:

| Nhóm key | Số key | Lượt đọc trong một giờ | Tỷ trọng lượt đọc | Độ phủ lũy kế |
| --- | ---: | ---: | ---: | ---: |
| Top 1–20 | 20 | 45.000 | 45% | **45%** |
| Hạng 21–200 | 180 | 30.000 | 30% | **75%** |
| 9.800 key còn lại | 9.800 | 25.000 | 25% | **100%** |
| **Tổng** | **10.000** | **100.000** | **100%** | |

Các con số nói lên điều gì?

1. Chỉ **0,2% số key** (20/10.000) đã tạo ra **45% lượt đọc**.
2. **2% số key** (200/10.000) tạo ra **75% lượt đọc**. Đây là hot set đáng thử nghiệm.
3. Nếu chỉ chọn 200 key phổ biến và có thể giữ chúng trong cache, **75% là độ phủ theo nhu cầu đọc của nhóm đó**, không phải tỷ lệ hit được bảo đảm.
4. Dung lượng dữ liệu thuần cho 200 key là `200 × 4 KiB = 800 KiB ≈ 0,78 MiB`; giữ 10.000 key là khoảng `39,1 MiB`. Số liệu bộ nhớ thực tế sẽ cao hơn do overhead, biến thiên kích thước value và bản sao trên các node.

Trong một tình huống lý tưởng khác, nếu không nạp sẵn 200 key, mỗi key hot được đọc ít nhất một lần, nạp đúng một lần và không hết hạn/evict trong cửa sổ, nhóm này có tối đa `75.000 - 200 = 74.800` hit. So với 100.000 lượt đọc, tỷ lệ hit tổng là **74,8%**. Đây là **cận trên theo các giả định rất cụ thể** của ví dụ, chưa tính cơ chế cache thực tế.

Nếu chạy thử và đo được **60% hit ratio**, lượng lookup tới nguồn gốc có thể giảm xấp xỉ `100.000 × 0,60 = 60.000` trong giờ đó, với điều kiện mỗi hit thay thế đúng một lần gọi nguồn. Các lookup nguồn còn lại khoảng **40.000**, trước khi tính các lượt làm mới nền, retry hay truy cập phát sinh khác.

Lưu ý: bảng top-K **chỉ đo tần suất**. Để biết cache 200 key có phù hợp, vẫn cần kiểm tra dữ liệu có đổi quá nhanh không, key nóng có duy trì đủ lâu không và mỗi entry thực tế chiếm bao nhiêu bộ nhớ.

## 6. Hot set thay đổi ra sao theo thời gian?

Một key bán chạy do sự kiện quảng cáo có thể giảm lượt xem rất nhanh. Nếu dùng toàn bộ số liệu tháng để chọn hot set cho cache hiện tại, ta có thể giữ các key từng nổi tiếng nhưng không còn được đọc.

Hãy so sánh danh sách top-K ở các cửa sổ liên tiếp:

| Cửa sổ | Top key quan sát được | Điều cần kiểm tra |
| --- | --- | --- |
| 09:00–09:15 | Sản phẩm khuyến mãi sáng | Nhóm key này còn được đọc sau 09:15 không? |
| 09:15–09:30 | Sản phẩm do thông báo đẩy giới thiệu | Có chuyển dịch hot set theo chiến dịch không? |
| 09:30–09:45 | Danh mục bán chạy thường ngày | Cache đã đẩy hết key cũ và chấp nhận nhóm key mới chưa? |

Một cách mô tả độ ổn định là so **giao** và **hợp** của hai danh sách top-K:

```text
Jaccard(A, B) = |A ∩ B| / |A ∪ B|
```

Nếu hai top-20 chỉ có **5 key** trùng nhau, độ tương đồng là `5 / (20 + 20 - 5) ≈ 14,3%`. Số thấp cho thấy top-20 thay đổi mạnh. Tuy nhiên, metric này không phân biệt key đứng đầu hay cuối danh sách; khi cần, hãy theo dõi cả lượng request của từng key và thời gian nó duy trì phổ biến.

**Recency và frequency** cung cấp hai góc nhìn:

- **Recency:** một key vừa được truy cập gần đây có khả năng sớm được truy cập lại hay không?
- **Frequency:** một key thường xuyên được truy cập trong khoảng thời gian quan sát có tiếp tục phổ biến không?

Với traffic bùng nổ rồi đổi nhanh, **LRU** (ưu tiên giữ giá trị truy cập gần đây) có thể thích ứng hữu ích. Với hot set tương đối bền vững, chính sách theo tần suất như **LFU**, nhất là có cơ chế giảm trọng số lịch sử, có thể giữ những key được dùng lặp lại. Không có thuật toán eviction luôn tốt nhất; cần kiểm chứng bằng workload thực tế hoặc replay truy cập.

### 6.1. Đọc nhiều nhưng cập nhật cũng nhiều

Hãy đo thêm **tần suất cập nhật nguồn dữ liệu theo key** và mức độ được phép cũ. Một danh sách tin tức có 2.000 lượt đọc/phút và chỉ làm mới mỗi 10 phút có thể là ứng viên tốt. Một giá trị tồn kho cũng có 2.000 lượt đọc/phút nhưng thay đổi liên tục có thể đòi hỏi invalidation chính xác hoặc không phù hợp phục vụ từ bản sao cũ.

Vì vậy, hot set theo request cần được giao với **tập dữ liệu đủ điều kiện về tính đúng đắn, TTL và giới hạn độ mới**. Chỉ chọn theo tần suất có thể tạo ra cache rất nhanh nhưng trả dữ liệu sai.

### 6.2. Đừng để tenant lớn che khuất tenant nhỏ

Giả sử tenant A phát sinh 90% request, tenant B phát sinh 10%. Top-K toàn hệ thống sẽ chủ yếu phản ánh tenant A. Nếu mỗi tenant có hạn mức cache riêng, hoặc hiệu quả cache của tenant B cũng quan trọng, cần phân tích **coverage theo từng tenant**, đồng thời xem tải tổng để phân bổ tài nguyên. Tương tự với region, locale, API operation và nhóm quyền truy cập.

## 7. Quy đổi dữ liệu quan sát thành quyết định thiết kế cache

Sau khi đo phân bố và hot set, hãy làm từng bước:

### Bước 1. Chọn đơn vị cache đúng

Xác định cái gì được lưu: một sản phẩm, danh sách sản phẩm theo bộ lọc, cấu hình, hay kết quả một phép tính. Một key cần chứa các tham số **có ảnh hưởng đến kết quả**, bao gồm phiên bản biểu diễn, tenant hoặc locale nếu cần.

Ví dụ, cache toàn bộ một danh sách theo `category=phone` có thể có tập key nhỏ; cache kết quả của mọi tổ hợp `category + search + sort + page + user` có thể có số key rất lớn và ít trùng lặp. “Cùng endpoint” không có nghĩa “cùng cache key”.

### Bước 2. Ước tính dữ liệu cần giữ, theo **byte** chứ không chỉ số key

Dùng phân bố kích thước value thực, nên xem trung bình và p95/p99. Cần cộng chi phí key, metadata, allocator, serialization, nhân bản và khoảng trống an toàn cho biến động lưu lượng.

```text
Dung lượng thô của hot set ≈ tổng kích thước các value được chọn

Dung lượng cần cấp > dung lượng thô
                     + key/metadata
                     + overhead của provider
                     + phần dự phòng vận hành
```

Một số key chứa giá trị nhiều megabyte có thể chiếm ngân sách lớn hơn hàng nghìn key nhỏ. Nếu cache chứa quá ít so với working set, eviction liên tục làm giảm khả năng hit.

### Bước 3. Đối chiếu độ tái sử dụng với TTL và chính sách cập nhật

TTL nên được chọn từ yêu cầu về độ mới và đặc tính cập nhật, không suy trực tiếp từ top-K. Nếu một key được đọc 20 lần/ngày nhưng TTL chỉ 5 giây và các lần đọc cách nhau hàng giờ, cache có thể gần như không đem lại hit. Ngược lại, key được đọc 20 lần/giây trong 5 phút có cơ hội tái sử dụng cao ngay cả với TTL ngắn.

Khi dữ liệu thay đổi, cần cân nhắc **invalidation** hoặc làm mới có kiểm soát. Khi hot key hết hạn và nhiều request cùng miss, cần tránh **cache stampede** bằng cơ chế gộp nạp cho cùng key, tải lại sớm, hoặc phân tán thời điểm hết hạn tùy ứng dụng.

### Bước 4. Chọn tầng cache phù hợp với phạm vi đọc

| Tình huống | Hướng cân nhắc | Lưu ý |
| --- | --- | --- |
| Một ứng dụng Java, hot set vừa bộ nhớ từng instance | **Caffeine** cache nội bộ | Rất nhanh, nhưng mỗi instance có thống kê và bản sao riêng; phân tích request theo instance nếu lệch tuyến |
| Nhiều instance cần chia sẻ tập key | **Redis** cache phân tán | Giảm trùng dữ liệu giữa instance, nhưng thêm network hop và chi phí hạ tầng; tránh hot key dồn tải |
| Ứng dụng Spring muốn tách logic nghiệp vụ khỏi thao tác cache | **Spring Cache** với Caffeine hoặc Redis | `@Cacheable` mô tả việc cache phương thức; TTL, dung lượng và eviction vẫn phụ thuộc provider |
| Có L1 nội bộ và L2 chia sẻ | **Caffeine + Redis** khi thực sự có ích | Phải đo hit từng tầng và có cơ chế làm mất hiệu lực đủ nhất quán |

Những lựa chọn trên là **ứng viên để thử**, chưa thể kết luận chỉ từ độ phủ top-K. Kiến trúc cache còn phụ thuộc độ mới, chi phí mạng, tình huống lỗi và đặc tính tải.

### Bước 5. Kiểm nghiệm trên workload đại diện

Có thể replay luồng key đã ẩn danh hoặc chạy thử trên một nhóm traffic, bảo đảm so sánh cùng cách tính request và điều kiện tải. Quan sát đồng thời **hit ratio**, số lượt đọc nguồn, **p95/p99**, eviction, mức dùng RAM, kích thước value, số lần làm mới và lỗi/dữ liệu cũ. Phân tích cả cold start lẫn thời gian cache đã ấm.

Đặc biệt, nếu chỉ nhìn hit ratio mà không đo nguồn gốc và độ đúng đắn, có thể tối ưu sai mục tiêu.

## 8. Ví dụ truy vấn phân tích top-K từ telemetry

Giả sử hệ thống phân tích có bảng sự kiện `logical_read_events`; mỗi dòng là **một lookup logic trước khi kiểm tra cache** và đã có `logical_key` chuẩn hóa an toàn. Ví dụ truy vấn theo cú pháp gần với PostgreSQL:

~~~sql
WITH frequency AS (
    SELECT
        logical_key,
        COUNT(*) AS read_count
    FROM logical_read_events
    WHERE event_time >= :from_time
      AND event_time <  :to_time
      AND operation = 'READ'
      AND cache_eligible = TRUE
    GROUP BY logical_key
),
ranked AS (
    SELECT
        logical_key,
        read_count,
        ROW_NUMBER() OVER (
            ORDER BY read_count DESC, logical_key
        ) AS key_rank,
        SUM(read_count) OVER (
            ORDER BY read_count DESC, logical_key
            ROWS UNBOUNDED PRECEDING
        ) AS cumulative_reads,
        SUM(read_count) OVER () AS total_reads
    FROM frequency
)
SELECT
    key_rank,
    logical_key,
    read_count,
    ROUND(
        100.0 * cumulative_reads / NULLIF(total_reads, 0),
        2
    ) AS cumulative_coverage_percent
FROM ranked
WHERE key_rank <= 100
ORDER BY key_rank;
~~~

Truy vấn trả về thứ hạng, số lượt đọc và **độ phủ lũy kế** của 100 key đứng đầu. `:from_time` và `:to_time` là tham số do ứng dụng phân tích cung cấp. Nếu chưa có cache, vẫn có thể ghi sự kiện ở điểm đọc logic, với điều kiện không làm thay đổi hành vi nghiệp vụ.

Các lưu ý khi áp dụng:

- Đọc sự kiện từ hệ thống phân tích hoặc bảng tổng hợp phù hợp; tránh chạy truy vấn nặng lên database giao dịch ở giờ cao điểm.
- Quyết định có tính “không tìm thấy” vào workload eligible hay không dựa trên việc có dùng **negative caching**; không trộn lỗi kỹ thuật với dữ liệu thành công.
- Kết hợp thống kê kích thước value, thời gian cập nhật, cache hit/miss và latency qua cùng một định danh logic đã bảo vệ thông tin nhạy cảm.
- Chạy cùng truy vấn ở nhiều cửa sổ và nhóm traffic, rồi biểu diễn đường **coverage theo K** để nhìn thấy lợi ích tăng thêm khi tăng dung lượng.

Một biểu đồ hữu ích là trục ngang **K = số key được giữ**, trục dọc **Coverage(K)**. Nếu đường cong tăng rất nhanh ở vài chục key rồi gần như phẳng, cache nhỏ có thể nắm phần lớn cơ hội. Nếu đường tăng chậm và đều, cần thử kỹ hơn trước khi cấp nhiều RAM.

## 9. Bài tập tình huống

Một dịch vụ đọc cấu hình của các cửa hàng ghi nhận **200.000 lượt đọc** trong một giờ, đến **8.000 key** khác nhau. Thống kê như sau:

| Nhóm | Số key | Lượt đọc |
| --- | ---: | ---: |
| Top 1–50 | 50 | 120.000 |
| Hạng 51–500 | 450 | 50.000 |
| 7.500 key còn lại | 7.500 | 30.000 |

Mỗi giá trị cache có kích thước dữ liệu thuần trung bình **3 KiB**; một số cấu hình thay đổi mỗi ngày, số khác đổi nhiều lần mỗi phút.

**Câu hỏi:**

1. Tính `Coverage(50)` và `Coverage(500)`. Điều gì làm hai tỷ lệ này khác hit ratio thực tế?
2. Nếu chỉ xét dữ liệu thuần, 500 key chiếm khoảng bao nhiêu bộ nhớ? Còn thiếu những chi phí nào khi tính tổng RAM cần cấp?
3. Tại sao không nên tự động cache cả 500 key nếu một phần trong số đó được cập nhật liên tục?
4. Nếu top-50 đổi gần như hoàn toàn sau mỗi 5 phút, nên kiểm tra thêm chỉ số nào trước khi chọn eviction và TTL?
5. Nếu dịch vụ chạy trên bốn instance, hãy nêu một lý do chọn Caffeine và một lý do chọn Redis; điều gì cần đo để so sánh?

**Gợi ý đối chiếu:**

- `Coverage(50) = 120.000 / 200.000 = 60%`; `Coverage(500) = 170.000 / 200.000 = 85%`. Hit thực tế phụ thuộc warmup, TTL, invalidation, eviction và traffic theo thời gian.
- `500 × 3 KiB = 1.500 KiB ≈ 1,46 MiB` dữ liệu thuần; cần cộng key, metadata, overhead và dự phòng.
- Cần phân loại dữ liệu theo **mức cho phép cũ** và tần suất cập nhật; có thể loại khỏi cache hoặc chủ động invalidation những key không an toàn.
- Nên xem độ giao nhau giữa top-50 ở các cửa sổ, thời gian giữa hai lượt đọc cùng key, tỷ lệ eviction và hit theo cửa sổ nhỏ.
- Caffeine có lợi thế truy cập nội bộ rất nhanh; Redis chia sẻ dữ liệu giữa instance. Phải đo latency, hit, origin load, bộ nhớ và ảnh hưởng của tầng mạng, đồng thời xác nhận yêu cầu nhất quán.

## Ghi nhớ

**Số lượng dữ liệu lớn không đồng nghĩa cache phải lớn.** Điều cần tìm là tỷ trọng request tập trung vào tập key nào, tập đó **ổn định và được tái sử dụng trong bao lâu**, kích thước thực tế bao nhiêu, và giá trị lưu tạm có còn hợp lệ hay không. Dùng top-K coverage để nhìn thấy cơ hội; dùng thống kê về thời gian, cập nhật, dung lượng và chi phí nguồn gốc để chọn ứng viên; sau đó dùng số liệu vận hành thực tế để quyết định cache bằng Caffeine, Redis hoặc Spring Cache có đem lại lợi ích mong muốn hay không.
