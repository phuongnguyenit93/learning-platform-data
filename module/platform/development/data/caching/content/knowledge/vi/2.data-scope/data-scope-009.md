# Đánh giá giá trị của cache theo chi phí tái tạo dữ liệu

> **Chương:** Phạm vi dữ liệu  
> **Module:** DATA_CACHING

Một thao tác truy vấn mất 200 ms có vẻ là ứng viên hấp dẫn để cache. Nhưng nếu mỗi yêu cầu tạo ra một kết quả riêng, không bao giờ được dùng lại, cache chỉ làm tăng chi phí đọc, ghi và bộ nhớ. Ngược lại, một phép tổng hợp mất 20 ms nhưng được gọi hàng nghìn lần mỗi phút có thể tạo ra lợi ích lớn nếu nhiều yêu cầu dùng chung kết quả. Vì vậy, khi quyết định **dữ liệu nào nên được cache**, hãy đánh giá **chi phí tái tạo kết quả** cùng với **khả năng tái sử dụng kết quả trong khoảng thời gian còn hợp lệ**.

Bài học thuộc phạm vi **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Các ví dụ liên hệ cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và cách chọn Caffeine, Redis hoặc Spring Cache; trọng tâm là **đánh giá lợi ích trước khi triển khai**, sau đó xác minh bằng số liệu vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân rã chi phí tái tạo một kết quả thành độ trễ, CPU, I/O, truy vấn database, lời gọi dịch vụ ngoài và chi phí vận hành.
2. Phân biệt **kết quả đắt để tạo** với **kết quả đáng để cache** dựa trên số lần tái sử dụng theo key, thời gian hợp lệ và tần suất cập nhật.
3. Ước tính lợi ích từ hit rate và chi phí đọc/ghi cache bằng một mô hình định lượng đơn giản.
4. Xác định khi nào rủi ro dữ liệu cũ, dung lượng hoặc cache stampede lớn hơn phần lợi ích tiết kiệm được.
5. Đề xuất phép đo trước/sau để quyết định giữ, điều chỉnh hoặc loại bỏ cache trong hệ thống thực tế.

## 2. “Chi phí tái tạo dữ liệu” là gì?

**Tái tạo dữ liệu** là thực hiện lại công việc cần thiết để có được kết quả mà cache đang lưu: truy vấn database, gọi API, tính toán báo cáo, kết hợp nhiều nguồn hoặc tuần tự hóa một đối tượng lớn. Nguồn dữ liệu có thẩm quyền vẫn quyết định kết quả đúng; cache chỉ giúp tránh làm lại công việc trong những trường hợp được phép.

Ví dụ một API trả tổng doanh thu của cửa hàng trong ngày phải:

```text
Nhận yêu cầu
    |
    +--> Xác thực phạm vi cửa hàng
    |
    +--> Đọc hàng nghìn giao dịch từ database
    |
    +--> Tính tổng và nhóm theo loại giao dịch
    |
    +--> Ghép thông tin tiền tệ
    |
    +--> Serialize JSON và trả kết quả
```

Nếu nhiều người dùng trong cùng cửa hàng truy vấn cùng báo cáo, mỗi lần tính lại có thể lãng phí tài nguyên. Tuy nhiên, **chi phí** ở đây không chỉ là thời gian chờ của một request:

| Thành phần | Cách quan sát | Vì sao quan trọng |
| --- | --- | --- |
| **Độ trễ tái tạo** | Thời gian từ lúc bắt đầu nạp đến khi có kết quả, gồm p50/p95/p99 | Quyết định mức cải thiện tốc độ cho người dùng. |
| **CPU** | CPU time của ứng dụng và database | Phép tính nặng có thể hạn chế throughput dù độ trễ không cao. |
| **I/O database** | Lượt query, số hàng đọc, logical/physical reads | Nhiều kết quả được tính lại có thể làm nghẽn database. |
| **Mạng và dịch vụ ngoài** | Lượt gọi RPC/API, bytes truyền, timeout | Tái tạo có thể tạo tải lên service khác và chạm rate limit. |
| **Chi phí trực tiếp** | Số lượt API bị tính phí, tài nguyên bổ sung cần cấp | Một lượt nạp lại có thể tốn tiền ngay cả khi độ trễ nhỏ. |
| **Độ biến thiên và lỗi** | Tỷ lệ thất bại, retry, thời gian chờ ở đuôi phân phối | Tránh tái tạo giúp giảm phụ thuộc vào nguồn đang quá tải, nhưng cache cũng có thể lỗi. |

Không nên cộng trực tiếp “40 ms độ trễ + 8 ms CPU + 2 lượt DB” thành một con số duy nhất: chúng có **đơn vị và ý nghĩa khác nhau**. Hãy chọn thước đo phù hợp với mục tiêu, ví dụ *độ trễ trung bình tiết kiệm*, *truy vấn database tránh được* hoặc *chi phí vận hành thực tế*. Khi cần so sánh tiền, phải quy đổi bằng mô hình chi phí đã được xác nhận, không tự xem 1 ms tiết kiệm là một số tiền cố định.

## 3. Hai câu hỏi quyết định giá trị của cache

### Câu hỏi A: Nếu cache miss, tạo lại kết quả tốn bao nhiêu?

Một câu SQL dùng index và trả một dòng có thể chỉ mất vài mili giây. Một báo cáo cần đọc nhiều bảng, gọi thêm API và tổng hợp dữ liệu có thể tốn hàng trăm mili giây. Kết quả thứ hai thường có **tiềm năng tiết kiệm trên mỗi hit** cao hơn.

### Câu hỏi B: Trước khi kết quả không còn hợp lệ, sẽ có bao nhiêu lần đọc lại **cùng key**?

Giả sử hai tác vụ đều tốn 100 ms để tạo kết quả:

- **Tác vụ A:** 100 request trong 5 phút đều đọc cùng báo cáo `report:tenant-7:today`. Lần đầu có thể miss, nhiều lần sau có thể hit.
- **Tác vụ B:** 100 request trong 5 phút đều dùng bộ lọc ngẫu nhiên khác nhau, sinh ra 100 key duy nhất. Mỗi lần đọc có thể là miss.

Chi phí tái tạo của từng request giống nhau, nhưng **giá trị cache khác hẳn**. Cache mang lại lợi ích khi công việc đắt đỏ **được tái sử dụng đủ nhiều**, đồng thời kết quả còn đáp ứng yêu cầu độ mới.

> **Nguyên tắc chọn phạm vi dữ liệu:** Ưu tiên kết quả vừa tốn tài nguyên để tạo, vừa thường xuyên được truy cập lại với cùng key trong một khoảng thời gian mà nghiệp vụ chấp nhận sử dụng bản sao.

## 4. Hiểu yếu tố quyết định khả năng tái sử dụng

Một hệ thống có 10.000 request/phút chưa chắc có cache hit rate cao. Cần xem **phân bố truy cập trên các key**, không chỉ tổng lưu lượng.

| Yếu tố | Tác động lên hit rate tiềm năng | Cần kiểm tra |
| --- | --- | --- |
| **Số lượng key khác nhau (cardinality)** | Nhiều key dùng một lần làm tỷ lệ miss cao. | Bao nhiêu key mới xuất hiện mỗi phút/giờ? |
| **Độ lệch truy cập (hot keys)** | Một nhóm key được đọc liên tục thường tạo nhiều hit. | Bao nhiêu phần trăm lưu lượng dồn vào nhóm key phổ biến? |
| **TTL và thời gian có hiệu lực** | TTL quá ngắn khiến key hết hạn trước lần tái sử dụng. | Khoảng cách giữa các lần đọc của cùng key là bao lâu? |
| **Tần suất cập nhật/invalidation** | Mỗi lần xóa key tạo nhu cầu nạp lại. | Một key bị thay đổi bao nhiêu lần so với số lần đọc? |
| **Kích thước và giới hạn bộ nhớ** | Eviction sớm làm giảm hit rate thực tế. | Working set có vừa dung lượng cache không? |
| **Phạm vi cache** | Cache cục bộ chia lưu lượng qua nhiều instance; cache dùng chung gom nhu cầu. | Có bao nhiêu instance và request được phân phối ra sao? |
| **Cấu trúc key** | Key quá chi tiết làm phân mảnh lượt đọc; key thiếu ngữ cảnh trả sai dữ liệu. | Key có đủ tenant, quyền, bộ lọc, locale và phiên bản khi cần không? |

**Ví dụ đơn giản:** trong thời gian một key còn hiệu lực, có 12 lần đọc tuần tự cùng kết quả, không có eviction hoặc invalidation. Nếu lần đầu miss và 11 lần sau hit, hit rate của nhóm 12 lượt đó là `11 / 12 ≈ 91,7%`. Đây chỉ là minh họa một key; hit rate thực tế của toàn dịch vụ phải được đo trên nhiều key và trong thời gian đủ dài.

Key cần phân tách đúng quyền truy cập. Ví dụ dữ liệu riêng từng tenant không thể cache chung dưới `dashboard:today`; tối thiểu phải xét `dashboard:<tenant-id>:today` và mọi biến đầu vào có ảnh hưởng đến dữ liệu được phép thấy. **Không được tăng hit rate bằng cách gộp các yêu cầu vốn phải trả kết quả khác nhau.**

## 5. Mô hình ước tính lợi ích trước khi cache

Đặt các biến trong **cùng một khoảng đo**:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `Q` | Số lượt đọc mỗi giây cần kết quả. |
| `h` | Tỷ lệ đọc trúng cache, từ `0` đến `1`. |
| `C_source` | Chi phí tái tạo một kết quả từ nguồn, đo bằng một đơn vị thống nhất. |
| `C_lookup` | Chi phí tra cache trên **mọi** lượt đọc, dù hit hay miss. |
| `C_fill` | Chi phí bổ sung để đưa kết quả vào cache sau một miss. |
| `C_maint` | Chi phí refresh, invalidation, bộ nhớ và vận hành được quy về mỗi giây, nếu định lượng được. |

Với mô hình cache-aside đơn giản, bỏ qua những yếu tố không đo được và giả định một miss dẫn đến một lần tái tạo:

```text
Không cache:
  Chi phí/giây ≈ Q × C_source

Có cache:
  Chi phí/giây ≈ Q × C_lookup
                 + Q × (1 − h) × (C_source + C_fill)
                 + C_maint

Lợi ích ròng/giây ≈ Q × h × C_source
                   − Q × C_lookup
                   − Q × (1 − h) × C_fill
                   − C_maint
```

**Điều kiện hòa vốn gần đúng:**

\[
h\,C_{source} > C_{lookup} + (1-h)\,C_{fill} + \frac{C_{maint}}{Q}
\]

Chỉ áp dụng phép cộng/trừ khi **mọi `C` đều đo cùng loại chi phí**. Ví dụ, dùng mili giây thời gian xử lý để ước lượng độ trễ trung bình hoặc dùng chi phí CPU đã đo để ước lượng tải; không dùng độ trễ request để suy trực tiếp chi phí hóa đơn. Mô hình cũng chưa tính việc nhiều request có thể miss đồng thời và làm tăng số lần tái tạo nếu thiếu cơ chế gộp tải.

Nếu đang tối ưu **độ trễ trung bình**, thay `C` bằng thời gian tương ứng với một đường đi và có thể ước tính:

\[
E[T_{cache}] \approx T_{lookup} + (1-h)(T_{source}+T_{fill})
\]

Đây là mô hình trung bình lý tưởng hóa. **Không áp dụng phép tính tương tự cho p95/p99 bằng cách lấy trung bình các percentile**, bởi percentile của hỗn hợp hit/miss phụ thuộc phân phối và đuôi độ trễ thực tế.

### Ví dụ tính toán với một API báo cáo

Giả sử đã đo được ở tải ổn định:

- `Q = 200` request/giây, mỗi request cần cùng loại báo cáo của một tenant/khoảng thời gian.
- Không có cache, thời gian tái tạo trung bình `T_source = 40 ms`.
- Tra cache mất `T_lookup = 2 ms` trên cả hit và miss.
- Ghi kết quả vào cache khi miss mất thêm `T_fill = 1 ms`.
- Thử nghiệm cho thấy `h = 80%` sau khi cache được làm nóng.

Khi chưa tính tải refresh/invalidation riêng:

```text
Lượt đọc nguồn trước cache = 200 lần/giây
Lượt đọc nguồn sau cache   = 200 × (1 − 0,80) = 40 lần/giây
Lượt đọc nguồn tránh được  = 160 lần/giây (80%)

Độ trễ trung bình trước    ≈ 40 ms
Độ trễ trung bình sau     ≈ 2 + 0,20 × (40 + 1) = 10,2 ms
Mức giảm trung bình        ≈ 29,8 ms/request (74,5%)
```

Nếu thêm giả định **mỗi lần tái tạo dùng 6 ms CPU của database**, số CPU time dành cho loại truy vấn này giảm từ khoảng `200 × 6 = 1.200 ms CPU/giây` xuống `40 × 6 = 240 ms CPU/giây`: tiết kiệm khoảng `960 ms CPU/giây`. Đây là CPU time ước tính cho workload đã cho, chưa trừ CPU của cache, refresh hoặc công việc khác. Không đồng nhất nó với một mức giảm hóa đơn máy chủ chắc chắn.

Kết quả trên chỉ đáng tin nếu **hit rate, chi phí đọc cache và chi phí nạp** được đo trên lưu lượng có tính đại diện. Nếu các key bị invalidation liên tục hoặc `h` giảm mạnh khi thêm instance, lợi ích thực có thể thấp hơn nhiều.

## 6. Chi phí tái tạo cao nhưng vẫn không nên cache khi nào?

### 6.1. Kết quả gần như không được tái sử dụng

Một API tìm kiếm có hàng chục điều kiện và tham số sắp xếp có thể mất 150 ms/lần. Nếu hầu hết truy vấn tạo key mới và không lặp lại trong TTL, cache phải lưu rất nhiều kết quả nhưng gần như không tránh được lần nạp nào. Khi đó hãy cân nhắc **tối ưu truy vấn, index, batch, phân trang hoặc giới hạn truy vấn** trước.

### 6.2. Dữ liệu đổi nhanh hơn khoảng tái sử dụng

Giả sử kết quả tổng hợp phải cập nhật mỗi giây, trong khi cùng key chỉ được truy vấn lại mỗi 20 giây. TTL theo yêu cầu độ mới chỉ khoảng 1 giây, nên key thường hết hạn trước lần đọc kế tiếp. Kéo TTL thành 30 giây có thể tăng hit rate nhưng vi phạm yêu cầu kết quả mới. Cần giữ giới hạn độ mới đúng trước khi tối ưu cache.

### 6.3. Giá trị sai gây hậu quả lớn

Cache tồn kho có thể phục vụ **hiển thị tham khảo** nếu sản phẩm chấp nhận số liệu cũ trong vài giây. Nhưng bước **xác nhận và trừ tồn kho** phải sử dụng cơ chế kiểm tra và cập nhật có kiểm soát đồng thời ở nguồn có thẩm quyền. Cũng cần cẩn trọng với hạn mức tín dụng, quyền truy cập, trạng thái thanh toán và mọi dữ liệu cần tính đúng đắn mạnh. Cache không thay thế giao dịch hoặc cơ chế kiểm soát cạnh tranh.

### 6.4. Giá trị quá lớn so với mức tiết kiệm

Một key chiếm 5 MB nhưng chỉ được đọc hai lần mỗi giờ có thể làm eviction hàng nghìn key nhỏ đang được dùng thường xuyên. Bởi vậy, phải đánh giá **lợi ích trên mỗi byte bộ nhớ**, không chỉ số mili giây tiết kiệm trên một lần hit.

### 6.5. Chi phí truy cập cache không thấp hơn truy cập nguồn

Một phép tính nhỏ ngay trong tiến trình có thể rẻ hơn round trip đến Redis, tuần tự hóa và giải tuần tự hóa dữ liệu. Caffeine cục bộ có thể phù hợp hơn Redis trong trường hợp này, nhưng còn phụ thuộc bộ nhớ và nhu cầu đồng bộ giữa các instance. Đôi khi lựa chọn tốt nhất là **không cache**.

## 7. Giá trị thực bị giới hạn bởi TTL, invalidation và eviction

Giả sử một báo cáo tốn 80 ms để tái tạo và được đọc nhiều lần. TTL dài làm tăng số lần hit tiềm năng, nhưng cũng kéo dài thời gian dữ liệu có thể cũ nếu nguồn đổi mà không có invalidation. TTL ngắn giảm rủi ro cũ nhưng tạo thêm miss. Để ra quyết định, cần đặt **giới hạn độ mới nghiệp vụ** trước rồi mới tối ưu hit rate.

| Cơ chế | Khi nào làm phải tái tạo? | Ảnh hưởng lên giá trị cache |
| --- | --- | --- |
| `expireAfterWrite` / TTL sau ghi | Sau một khoảng từ lúc ghi/nạp giá trị. | Cho phép dùng lại trong cửa sổ thời gian hữu hạn; lượt đọc không tự kéo dài cửa sổ. |
| `expireAfterAccess` / hết hạn sau truy cập | Sau khoảng không có truy cập. | Key nóng có thể sống lâu; phải cân nhắc nếu cần giới hạn độ cũ tuyệt đối. |
| **Invalidation** | Khi ứng dụng biết dữ liệu nguồn thay đổi. | Giảm số hit nhưng giúp tránh dùng bản sao không còn đúng. |
| **Eviction** | Khi cache bị giới hạn bộ nhớ/số mục. | Key bị đẩy ra trước TTL, làm hit rate thực thấp hơn ước tính. |
| **Refresh** | Khi chủ động nạp lại để giữ kết quả mới. | Giảm miss cho người dùng nhưng vẫn tốn nguồn để làm mới. |

Khi so sánh, hãy tính **lượt tái tạo chủ động** do refresh và các bản cập nhật liên quan, không chỉ lượt miss mà người dùng nhìn thấy. Một cache có hit rate 99% nhưng cứ 10 ms phải refresh một tập dữ liệu lớn vẫn có thể gây tải nguồn rất cao.

### Mô hình chi phí cho một key

Trong một cửa sổ hiệu lực, giả sử key có `n` lượt đọc tuần tự, được nạp đúng một lần, không bị invalidation/eviction và không có refresh. Số lần gọi nguồn tránh được xấp xỉ `n − 1`; hit rate tương ứng là `(n − 1) / n`. Nhưng nếu key bị cập nhật ba lần trong cửa sổ đó, có thể có thêm các lần nạp; **số hit phải được đo từ vòng đời thực tế**, không suy trực tiếp từ tổng lượt gọi.

Khi nhiều key hết hạn cùng lúc, một key đắt để nạp có thể bị hàng trăm request cùng gọi nguồn (**cache stampede**). Khi đó, chi phí thực của miss lớn hơn mô hình “một miss = một lần tái tạo”. Có thể giảm rủi ro bằng gộp tác vụ nạp theo key, refresh có kiểm soát, jitter TTL và giới hạn số lần nạp đồng thời. Trong hệ thống nhiều instance, cơ chế gộp cục bộ **không phối hợp** được các instance khác.

## 8. Chi phí lưu giữ: dung lượng, số key và bộ nhớ dự phòng

Cache chiếm chỗ để giữ key, value, metadata quản lý, cấu trúc dữ liệu và trong nhiều hệ thống cả chi phí phân mảnh/serialization. Ví dụ, 100.000 kết quả, mỗi payload trung bình 1,5 KiB, đã cần khoảng:

```text
100.000 × 1,5 KiB = 150.000 KiB ≈ 146,5 MiB payload thô
```

Số này **chưa gồm** key, cấu trúc quản lý, allocator, replication và phần bộ nhớ dự phòng. Nếu hệ thống có bốn instance Caffeine và mỗi instance giữ một working set giống nhau, tổng bộ nhớ dành cho bản sao có thể gấp nhiều lần so với một cache dùng chung; đổi lại mỗi instance đọc tại bộ nhớ nội bộ với độ trễ thấp.

Khi working set vượt dung lượng cho phép, cache bắt đầu đẩy mục ra sớm. Những key có chi phí tái tạo lớn nhưng ít được đọc có thể cạnh tranh bộ nhớ với key nhỏ được đọc liên tục. Vì vậy, nên ước lượng:

1. Số key duy nhất có thể còn sống trong TTL thực tế.
2. Phân phối kích thước key/value (đặc biệt p95 và payload lớn bất thường).
3. Mức bộ nhớ dành cho metadata, overhead, replication và headroom.
4. Tỷ lệ eviction, tỷ lệ miss do thiếu dung lượng và tác động lên nguồn dữ liệu.

Redis có cơ chế giới hạn bộ nhớ và các chính sách eviction; Caffeine có `maximumSize` và `maximumWeight` theo cấu hình. **`maximumSize` giới hạn số mục, không trực tiếp giới hạn số byte**: nếu kích thước value chênh lệch lớn, mô hình theo trọng số hoặc cách tách nhóm cache có thể hợp lý hơn.

## 9. Lựa chọn đặt cache dựa trên chi phí tái tạo

Chọn nơi đặt cache làm thay đổi các biến `C_lookup`, `C_fill`, `h` và `C_maint`.

| Lựa chọn | Điểm mạnh về chi phí | Phần chi phí cần đưa vào phép so sánh | Phù hợp để thử khi |
| --- | --- | --- | --- |
| **Caffeine cục bộ** | Đọc trực tiếp trong tiến trình, tránh round trip mạng. | Bộ nhớ nhân theo instance; cache được làm nóng riêng; invalidation liên instance khó hơn. | Dữ liệu tương đối ổn định, kết quả nhỏ/vừa, có nhiều lần đọc lặp trên từng instance. |
| **Redis dùng chung** | Nhiều instance có thể dùng cùng key; dễ thống nhất việc đọc/xóa key. | Network hop, serialization, vận hành Redis, bộ nhớ, khả năng lỗi và eviction. | Nhiều instance cùng dùng lại kết quả đắt để tái tạo, cần chia sẻ working set. |
| **Spring Cache** | Chuẩn hóa cách gọi cache quanh phương thức nghiệp vụ qua `@Cacheable`, `@CacheEvict`, `@CachePut`. | Chi phí thực phụ thuộc provider được cấu hình, không phải annotation. | Ứng dụng Spring cần thay đổi/thử nghiệm provider theo cùng một lớp trừu tượng. |

Ví dụ cách dùng Spring Cache cho báo cáo đã được xác định là ứng viên tốt:

```java
@Service
public class RevenueService {
    private final RevenueRepository repository;

    public RevenueService(RevenueRepository repository) {
        this.repository = repository;
    }

    // Chỉ các request cùng tenant và cùng ngày mới dùng chung kết quả.
    @Cacheable(cacheNames = "dailyRevenue", key = "#p0 + ':' + #p1")
    public RevenueSummary getDailyRevenue(String tenantId, LocalDate day) {
        return repository.aggregateRevenue(tenantId, day);
    }
}
```

`@Cacheable` thể hiện khả năng tái sử dụng kết quả theo key; **TTL, dung lượng và eviction phải cấu hình ở provider/CacheManager tương ứng**. Giá trị tổng hợp doanh thu của ngày đang diễn ra cần có kế hoạch refresh/invalidation sau khi dữ liệu nguồn đổi; dữ liệu lịch sử đã chốt có thể có cửa sổ hợp lệ khác. Ví dụ mã chỉ minh họa thao tác đọc, không bao gồm thiết kế cập nhật đồng bộ sau giao dịch.

Khi dữ liệu dùng chung giữa nhiều instance, so sánh **tỷ lệ hit sau warm-up** của từng cách, không tự giả định Redis luôn có hit rate cao hơn hoặc Caffeine luôn rẻ hơn trong mọi workload. Nếu origin query rẻ và Redis round trip tốn hơn, cache phân tán có thể làm độ trễ tăng.

## 10. Ma trận ưu tiên ứng viên cache

Đây là một bảng khảo sát **giả định**, dùng để định hướng đo thử; không thay thế benchmark:

| Dữ liệu/kết quả | Tái tạo từ nguồn | Tái sử dụng trong TTL hợp lệ | Yêu cầu độ mới | Ưu tiên thử cache |
| --- | --- | --- | --- | --- |
| Tổng doanh thu hôm trước đã chốt | Cao: quét và tổng hợp nhiều bản ghi | Cao: nhiều người cùng mở dashboard | Thấp: dữ liệu đã chốt | **Cao** — phần tiết kiệm lớn, ít invalidation. |
| Cấu hình danh mục dùng chung | Vừa | Rất cao | Có thể làm mới theo sự kiện cấu hình | **Cao** — nhiều hit và chi phí giữ thường nhỏ. |
| Chi tiết sản phẩm | Thấp/vừa | Cao ở nhóm sản phẩm phổ biến | Giá, tồn kho thay đổi theo nghiệp vụ | **Có điều kiện** — cache phần ít biến động, invalidate đúng key. |
| Kết quả tìm kiếm với bộ lọc độc nhất | Cao | Rất thấp | Tùy nghiệp vụ | **Thấp** — hit ít, bộ nhớ phình; tối ưu truy vấn trước. |
| Số dư cần xác nhận để chuyển tiền | Bất kỳ | Có thể cao | Phải chính xác tại bước giao dịch | **Không dùng bản sao làm quyết định cuối** — xác minh và cập nhật tại nguồn. |

Có thể dùng thang điểm sơ bộ cho từng ứng viên theo **lượt đọc nguồn tránh được × chi phí mỗi lượt tái tạo**, rồi trừ chi phí cache và gắn **điều kiện độ mới/tính đúng đắn**. Không nên biến bảng ưu tiên thành một công thức cộng điểm đơn giản khiến dữ liệu sai được xem là chấp nhận chỉ vì cải thiện tốc độ lớn.

```mermaid
flowchart TD
    A[Chọn một kết quả và cache key cụ thể] --> B{Kết quả có thể dùng lại an toàn?}
    B -- Không --> X[Tối ưu nguồn hoặc truy vấn]
    B -- Có --> C{Có đủ lần đọc lặp trong cửa sổ hợp lệ?}
    C -- Không --> X
    C -- Có --> D[Đo chi phí tái tạo và chi phí tra cache]
    D --> E{Tiết kiệm dự kiến vượt chi phí cache?}
    E -- Không --> X
    E -- Có --> F[Chạy thử cache giới hạn phạm vi]
    F --> G[Đo hit rate, tải nguồn, độ trễ, độ mới, bộ nhớ]
    G --> H{SLO và tính đúng đắn đều đạt?}
    H -- Có --> I[Giữ và theo dõi chính sách]
    H -- Không --> J[Điều chỉnh TTL, key, capacity hoặc bỏ cache]
```

## 11. Đo hiệu quả vận hành trước và sau khi triển khai

**Một thử nghiệm cache có giá trị cần trả lời được hai câu:** hệ thống tiết kiệm bao nhiêu công việc tái tạo, và đổi lại phải trả bao nhiêu tài nguyên/rủi ro?

### 11.1. Thiết lập đường cơ sở

Đối với từng nhóm API/key được cân nhắc, ghi nhận ở mức tải có tính đại diện:

- **Lưu lượng:** request/giây, số key khác nhau, tỷ lệ hot keys, phân bố tenant và kích thước payload.
- **Nguồn dữ liệu:** lượt query, thời gian truy vấn, CPU, I/O, external API calls, timeout và rate limit.
- **Người dùng:** response time p50/p95/p99, error rate và SLO hiện hành.
- **Nghiệp vụ:** tần suất cập nhật, độ cũ chấp nhận, yêu cầu invalidation và mức chấp nhận kết quả cũ.

### 11.2. Bật cache ở một phạm vi kiểm soát được

Chọn một nhóm key hoặc phần trăm lưu lượng phù hợp, định nghĩa TTL theo độ mới cho phép, giới hạn dung lượng và có phương án khi cache không hoạt động. Quan sát riêng **warm-up**, khi nhiều key còn cold, và giai đoạn **steady state**, khi chính sách TTL/eviction đã ổn định. Tránh so sánh “sau khi cache” trong giờ thấp điểm với “trước cache” trong giờ cao điểm.

### 11.3. Theo dõi chỉ số trước/sau

| Nhóm chỉ số | Mục đích |
| --- | --- |
| Hit rate, miss rate theo cache và loại key | Xác thực có tái sử dụng thật, phát hiện key phân mảnh. |
| Load count, load latency, load failures | Thấy số lần tái tạo và chi phí mỗi lần miss. |
| Origin QPS, CPU, DB reads, external API calls | Kiểm chứng lượng công việc nguồn tránh được. |
| p50/p95/p99 response time, error rate | Kiểm chứng cải thiện thực tế và phát hiện tác động đuôi độ trễ. |
| Memory bytes, entries, eviction rate | Biết cache có đủ chỗ và chi phí bộ nhớ có hợp lý không. |
| Refresh/invalidation rate, stale-result incidents | Kiểm chứng chi phí bảo trì và tính đúng đắn/độ mới. |
| Redis RTT, timeout, network và chi phí vận hành | Đo phần chi phí mới do cache phân tán tạo ra. |

Caffeine có thể cung cấp cache statistics khi bật `recordStats()`. Với Spring Cache, tùy CacheManager, Micrometer/Actuator và provider thực tế, có thể xuất các chỉ số liên quan. Với Redis, cần kết hợp số liệu ứng dụng (hit/miss theo nghiệp vụ, load count, latency) với metrics phía Redis. **Không dùng raw cache key, user ID hoặc tenant ID làm nhãn metric có cardinality cao**; nên tổng hợp theo cache name và nhóm nghiệp vụ, đồng thời bảo vệ thông tin nhạy cảm trong log.

Ví dụ báo cáo thử nghiệm, ghi cả trước và sau:

```text
Ứng viên: dailyRevenue theo tenant + day
Thời điểm: cùng khung giờ, workload tương đương

                         Không cache     Có cache
Request/giây                200             200
Origin loads/giây           200              40
Cache hit rate                -              80%
Mean latency                40 ms          10,2 ms (ước tính)
DB CPU time/giây           1200 ms          240 ms (ước tính)

Cần bổ sung khi đo thật: p95/p99, lỗi, refresh/invalidation,
memory, eviction, chi phí Redis/Caffeine và kết quả kiểm tra độ mới.
```

Số liệu ví dụ là dữ liệu giả định từ mục 5. Sau thử nghiệm, chỉ chấp nhận đánh giá tốt khi **độ trễ và tải nguồn có cải thiện**, **chi phí cache hợp lý**, đồng thời **SLO, tính đúng đắn và giới hạn độ mới** vẫn được đáp ứng. Nếu không, điều chỉnh key/TTL, giảm nhóm key được lưu, thay provider hoặc bỏ cache cho nhóm dữ liệu đó.

## 12. Bài tập áp dụng

### Tình huống 1: Cùng chi phí tái tạo, khác số lần dùng lại

Hai kết quả đều mất 60 ms khi lấy từ nguồn. Với TTL phù hợp, A có 1.000 lượt đọc và 900 hit, B có 1.000 lượt đọc và 20 hit. Bỏ qua chi phí ghi/cache, nhóm nào tiết kiệm nhiều lượt tải nguồn hơn? Vì sao không thể chọn chỉ dựa vào 60 ms?

**Gợi ý:** A tránh khoảng 900 lần tái tạo; B tránh khoảng 20 lần. Chi phí mỗi lần nạp không cho biết bao nhiêu lần nạp được tránh.

### Tình huống 2: Tính lợi ích và nhận ra điều còn thiếu

Một API nhận `Q = 500` request/giây, dự kiến hit rate 75%, lần đọc nguồn trung bình 30 ms, cache lookup 1 ms, cache fill 2 ms. Bỏ qua refresh và contention, hãy ước tính lượt gọi nguồn sau cache và độ trễ trung bình.

```text
Origin loads/giây ≈ 500 × 0,25 = 125
Độ trễ trung bình ≈ 1 + 0,25 × (30 + 2) = 9 ms
```

Kết quả này chưa đủ để quyết định triển khai: còn cần biết độ trễ p95/p99, dung lượng, chi phí duy trì, tỷ lệ cập nhật và mức độ cũ cho phép.

### Tình huống 3: Key có lợi nhưng cần đúng dữ liệu

Dashboard báo số đơn hàng hôm nay có thể dùng dữ liệu trễ 30 giây và được đọc mỗi giây. Trong khi đó, thao tác xác nhận thanh toán cần trạng thái hiện hành. Bạn có thể cache cả hai không, và dùng kết quả ở bước nào?

**Gợi ý:** Có thể thử cache dashboard với TTL/invalidation phù hợp rồi đo; trạng thái giao dịch được cache có thể hỗ trợ hiển thị nếu được phép, nhưng quyết định cuối phải dựa trên nguồn và quy trình xác thực trạng thái có thẩm quyền.

### Tình huống 4: Hiệu năng tốt nhưng dung lượng tăng nhanh

Cache Redis có hit rate 92% nhưng eviction tăng đều, số key mới rất lớn, chi phí bộ nhớ cao. Hãy nêu ba phép đo hoặc thay đổi cần cân nhắc trước khi tăng RAM.

**Gợi ý:** Đo phân phối kích thước value và key cardinality, nhóm key có hit thấp/TTL dài, tỷ lệ miss do eviction; cân nhắc không lưu kết quả ít dùng, điều chỉnh TTL, giới hạn payload, thiết kế key và tối ưu chính sách eviction theo workload.

## Tổng kết

Giá trị của cache đến từ **công việc tái tạo được tránh đi**, chứ không tự sinh ra từ việc thêm Redis, Caffeine hay annotation `@Cacheable`. Một kết quả đáng cache thường có chi phí tái tạo đáng kể, được dùng lại nhiều lần theo cùng một key, tồn tại đủ lâu trong giới hạn độ mới cho phép và có chi phí lưu giữ/duy trì thấp hơn phần tiết kiệm. Hãy đo **hit rate thực tế, tải nguồn, độ trễ, chi phí bộ nhớ, eviction và tính đúng đắn** để kiểm chứng trước khi mở rộng. Một hệ thống cache tốt chỉ lưu những bản sao mang lại lợi ích ròng cho ứng dụng.
