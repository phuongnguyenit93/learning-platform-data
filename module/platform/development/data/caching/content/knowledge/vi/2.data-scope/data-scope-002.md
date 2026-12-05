# Nhận diện dữ liệu thường xuyên được đọc và ít thay đổi

> **Chương:** Phạm vi dữ liệu  
> **Chủ đề:** Nhận diện dữ liệu thường xuyên được đọc và ít thay đổi  
> **Module:** DATA_CACHING

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt dữ liệu có **lượng đọc lớn** với dữ liệu có **khả năng tái sử dụng cache cao**.
- Đo số lần đọc, tần suất cập nhật, số lượng khóa truy cập, chi phí truy vấn và yêu cầu độ mới của một nhóm dữ liệu.
- Nhận ra các dữ liệu phù hợp, phù hợp có điều kiện hoặc chưa nên đưa vào cache.
- Lập danh sách ứng viên cache có bằng chứng và điều kiện kiểm chứng trước khi triển khai bằng Caffeine, Redis hoặc Spring Cache.

Cache giúp giảm độ trễ và số lần truy cập nguồn dữ liệu, nhưng không phải dữ liệu được đọc nhiều nào cũng đáng cache. Bài này tập trung vào bước đầu tiên của thiết kế cache: **xác định đúng phạm vi dữ liệu** trước khi chọn cache key, TTL, eviction hay cơ chế invalidation.

## 1. Khi nào một nhóm dữ liệu đáng được xem xét để cache?

Hãy hình dung API trả về danh sách quốc gia: hàng nghìn người dùng cùng yêu cầu danh sách này mỗi giờ, trong khi nội dung chỉ cập nhật rất hiếm. Nếu mỗi request đều đọc lại cơ sở dữ liệu và tạo cùng một kết quả, hệ thống đang lặp lại công việc không cần thiết. Cache có thể giữ kết quả trong một khoảng thời gian để phục vụ những request tiếp theo.

Một ứng viên cache tốt thường có bốn đặc điểm:

1. **Đọc lặp lại:** cùng một khóa dữ liệu hoặc cùng một kết quả được yêu cầu nhiều lần.
2. **Giá trị tương đối ổn định:** dữ liệu thay đổi ít so với số lần nó được đọc, hoặc có cách phát hiện và xử lý cập nhật tin cậy.
3. **Tái sử dụng đủ lớn:** các lần đọc về sau có khả năng trúng mục đã lưu, thay vì mỗi request sử dụng một khóa duy nhất.
4. **Đúng đắn có thể kiểm soát:** độ trễ cập nhật (staleness), quyền truy cập và chi phí tài nguyên nằm trong giới hạn nghiệp vụ chấp nhận được.

Hai yếu tố đầu tạo ra cơ hội; hai yếu tố sau quyết định cơ hội đó có thực sự an toàn và hiệu quả hay không.

**Ví dụ đối chiếu:**

| Dữ liệu | Đặc tính truy cập | Đánh giá ban đầu |
| --- | --- | --- |
| Mã quốc gia, tên hiển thị theo ngôn ngữ | Nhiều người đọc lại cùng một bộ giá trị, ít cập nhật | Ứng viên mạnh; kiểm tra ngôn ngữ và chính sách độ mới |
| Danh mục sản phẩm | Đọc thường xuyên, thỉnh thoảng chỉnh sửa cây danh mục | Có thể cache nếu xóa/cập nhật đúng phạm vi khi thay đổi |
| Quy tắc vận chuyển theo vùng | Nhiều request dùng chung, nhưng thay đổi chính sách cần có hiệu lực nhanh | Có điều kiện; cần cơ chế invalidation phù hợp |
| Tồn kho tại thời điểm đặt hàng | Đọc nhiều nhưng cũng ghi liên tục; sai lệch có hậu quả | Không dùng bản cache cũ làm nguồn quyết định cuối cùng |
| Feed cá nhân hóa theo người dùng | Tổng số lượt đọc cao nhưng nhiều kết quả chỉ được đọc một lần | Cần đo mức tái sử dụng theo người dùng và tham số |
| Số dư giao dịch | Có thể đọc nhiều, đòi hỏi tính đúng đắn rất cao | Không chọn TTL cache đơn thuần cho quyết định tài chính |

Một dữ liệu **ít thay đổi** vẫn có thể không phù hợp để cache nếu một lần cập nhật phải được nhìn thấy ngay. Ngược lại, dữ liệu thay đổi tương đối thường xuyên vẫn có thể cache một phần nếu hệ thống xử lý invalidation và kiểm tra tính nhất quán đúng yêu cầu.

## 2. Đo “đọc nhiều” ở mức khóa, không chỉ ở mức API

Giả sử hai endpoint đều nhận 100.000 request/ngày:

- Endpoint A chỉ truy cập 200 mã danh mục; trung bình mỗi mã được đọc 500 lần/ngày.
- Endpoint B truy cập 95.000 tổ hợp người dùng/bộ lọc khác nhau; phần lớn tổ hợp chỉ được đọc một lần.

Tổng số request gần giống nhau, nhưng A có nhiều cơ hội tạo cache hit hơn B. Vì vậy cần xác định **đơn vị có thể cache** trước khi đo.

Một đơn vị có thể là bản ghi theo ID, danh sách theo nhóm, cấu hình theo tenant, hoặc kết quả truy vấn theo tập tham số. Ví dụ:

- `country:{code}:{locale}` cho tên quốc gia theo mã và ngôn ngữ.
- `categories:{tenantId}:{locale}` cho danh mục theo tenant và ngôn ngữ.
- `shipping-rule:{region}:{customerTier}` cho quy tắc vận chuyển theo vùng và hạng khách hàng.

Các mẫu trên chỉ minh họa **phạm vi khóa**. Key cuối cùng cần bao gồm mọi yếu tố làm thay đổi kết quả, kể cả phạm vi quyền truy cập nếu có; hệ thống vẫn phải kiểm tra quyền trước khi trả dữ liệu.

### Những chỉ số cần thu thập

| Chỉ số | Câu hỏi cần trả lời | Lưu ý |
| --- | --- | --- |
| Read requests | Nhóm dữ liệu được đọc bao nhiêu lần mỗi phút/giờ/ngày? | Phân tích cả giờ cao điểm và ngày thông thường |
| Distinct read keys | Có bao nhiêu khóa thực sự khác nhau được đọc? | Nhiều khóa chỉ đọc một lần làm giảm khả năng tái sử dụng |
| Reads per key | Mỗi khóa được đọc lại trung bình bao nhiêu lần? | Giá trị trung bình có thể che giấu phân bố lệch |
| Read/write ratio | Số lần đọc lớn hơn số lần thay đổi bao nhiêu? | Phải tính write ảnh hưởng đến **kết quả cache**, kể cả bảng phụ thuộc |
| Write frequency per key | Một khóa cụ thể thay đổi bao nhiêu lần? | Tốt hơn số ghi tổng cộng của cả bảng |
| p50/p95 read latency | Đọc nguồn dữ liệu tốn bao lâu, đặc biệt ở đuôi phân phối? | Có thể đo cả thời gian DB và thời gian xử lý tại ứng dụng |
| Payload size & key count | Cache sẽ tiêu tốn khoảng bao nhiêu bộ nhớ? | Cộng thêm overhead, bản sao và chênh lệch kích thước |
| Freshness requirement | Sau khi nguồn thay đổi, tối đa bao lâu người dùng được thấy dữ liệu cũ? | Yêu cầu nghiệp vụ, không suy ra từ tần suất ghi |

Chỉ số *reads per key* có thể tính sơ bộ:

\[
\text{Reads per key} = \frac{\text{Số lần đọc}}{\text{Số khóa khác nhau được đọc}}
\]

Chỉ số *read/write ratio*:

\[
\text{Read/write ratio} = \frac{\text{Số lần đọc}}{\text{Số lần cập nhật ảnh hưởng tới kết quả}}
\]

Nếu không có cập nhật trong cửa sổ đo, tỉ lệ thứ hai không xác định theo nghĩa toán học. Có thể hiển thị “không ghi nhận write” thay vì kết luận dữ liệu bất biến. Cả hai chỉ số chỉ dùng để **sàng lọc**, không dự đoán trực tiếp hit rate.

### Quan sát phân bố, không chỉ lấy số trung bình

Một nhóm gồm 10.000 khóa có thể có 20 khóa “nóng” chiếm 85% lượt đọc. Khi đó cache 20 khóa nóng có thể đem lại lợi ích lớn ngay cả khi phần lớn khóa còn lại hầu như không được đọc lại. Nên xem thêm:

- Tỉ trọng lượt đọc của top 10/top 100 khóa (hot-key concentration).
- Số khóa được đọc ít nhất 2, 5, 10 lần trong khoảng đo.
- Khoảng cách giữa những lần đọc cùng khóa; nếu các lần đọc cách nhau dài hơn TTL dự kiến, khả năng hit thấp.
- Thay đổi phân bố theo tenant, địa lý, giờ cao điểm và sau khi có chiến dịch/triển khai mới.

Dữ liệu đo nên bao phủ chu kỳ nghiệp vụ thực tế, ví dụ ngày thường, cuối tuần, thời điểm đồng bộ dữ liệu và đợt cao điểm. Không nên quyết định dựa trên một vài phút tải bất thường.

## 3. “Ít thay đổi” cần được hiểu theo toàn bộ phụ thuộc dữ liệu

Đếm số lệnh `UPDATE` trên bảng chính thường chưa đủ. Một response có thể thay đổi khi bất kỳ nguồn phụ thuộc nào thay đổi.

Ví dụ, API trả về thông tin sản phẩm gồm:

```text
product_detail
  ├── product.name          (hiếm thay đổi)
  ├── category.display_name (thỉnh thoảng thay đổi)
  ├── price.current         (có thể thay đổi theo đợt)
  └── inventory.available   (thay đổi liên tục)
```

Dù bảng `product` rất ổn định, **response tổng hợp** không ổn định vì phụ thuộc vào giá và tồn kho. Một cách xác định phạm vi tốt hơn là cân nhắc cache phần mô tả/tên/danh mục và đọc giá, tồn kho bằng cơ chế phù hợp với yêu cầu tại thời điểm sử dụng.

Để đánh giá độ ổn định của một ứng viên, ghi rõ:

1. **Nguồn tạo dữ liệu:** bảng DB, hệ thống upstream, API thứ ba, tệp cấu hình, phép tính hay kết quả tổng hợp.
2. **Điểm thay đổi:** thao tác quản trị, sự kiện giao dịch, job đồng bộ, batch import, update từ bên ngoài.
3. **Phạm vi ảnh hưởng:** thay đổi một bản ghi, một tenant, mọi locale hay toàn bộ danh sách.
4. **Độ trễ cho phép:** được cũ trong vài giờ hay phải phản ánh trong vài giây? Có trường hợp tuyệt đối không được sử dụng dữ liệu cũ.
5. **Khả năng nhận biết thay đổi:** ứng dụng có nắm được mọi đường ghi và có thể invalidate sau khi cập nhật thành công không?

“Chỉ có 3 lần cập nhật/ngày” không đảm bảo an toàn. Ba lần đó có thể là đợt sửa bảng giá cần áp dụng đồng loạt trong vài giây; khi ấy TTL dài đơn thuần có thể vi phạm nghiệp vụ.

## 4. Thu thập bằng chứng trong hệ thống thực tế

Bắt đầu từ endpoint hoặc luồng xử lý đang chậm hay tạo nhiều tải DB. Kết hợp nhiều nguồn quan sát:

- **APM/tracing:** endpoint nào gọi DB nhiều lần, truy vấn nào đóng góp nhiều vào độ trễ và tần suất.
- **Thông tin DB:** query shape, số lần thực thi, thời gian truy vấn, các truy vấn lặp. Với PostgreSQL, `pg_stat_statements` giúp quan sát truy vấn tổng hợp, nhưng **không cho biết** số lần đọc cùng một giá trị key.
- **Log/metric tại ứng dụng:** ánh xạ request sang *nhóm dữ liệu* và *khóa logic* sau khi chuẩn hóa tham số; ghi nhận các đường thay đổi dữ liệu.
- **Kiểm kê nghiệp vụ:** chủ dữ liệu giải thích mức độ chấp nhận dữ liệu cũ và hậu quả nếu trả sai.

Ví dụ, hệ thống có bảng quan sát nội bộ `cache_access_events` với các cột `event_at`, `group_name`, `key_token`, `action` (`READ`/`WRITE`), `duration_ms`. Với PostgreSQL, có thể lập báo cáo sàng lọc như sau:

```sql
WITH activity AS (
    SELECT
        group_name,
        COUNT(*) FILTER (WHERE action = 'READ') AS reads,
        COUNT(*) FILTER (WHERE action = 'WRITE') AS writes,
        COUNT(DISTINCT key_token)
            FILTER (WHERE action = 'READ') AS distinct_read_keys,
        percentile_cont(0.95)
            WITHIN GROUP (ORDER BY duration_ms)
            FILTER (WHERE action = 'READ') AS p95_read_ms
    FROM cache_access_events
    WHERE event_at >= NOW() - INTERVAL '7 days'
    GROUP BY group_name
)
SELECT
    group_name,
    reads,
    writes,
    distinct_read_keys,
    ROUND(
        reads::numeric / GREATEST(distinct_read_keys, 1), 1
    ) AS reads_per_key,
    ROUND(p95_read_ms::numeric, 1) AS p95_read_ms
FROM activity
ORDER BY reads DESC;
```

Đây là ví dụ với **schema telemetry giả định**, không phải bảng có sẵn của PostgreSQL hay Spring. Khi xây dựng hệ thống đo:

- Sử dụng định danh khóa đã chuẩn hóa hoặc token một chiều có bảo vệ phù hợp (ví dụ HMAC) để tránh lưu khóa chứa thông tin cá nhân trực tiếp.
- Tránh gắn nguyên ID người dùng hoặc khóa hàng triệu giá trị làm *label* cho hệ thống metric; dùng log/tracing có lấy mẫu hoặc bảng tổng hợp cho phân tích cardinality cao.
- Đếm write ở mọi đường cập nhật có ảnh hưởng đến kết quả, bao gồm cập nhật hàng loạt và hệ thống khác; telemetry thiếu write sẽ làm ứng viên trông ổn định giả tạo.
- Nếu có sampling, ghi nhận tỷ lệ lấy mẫu và không diễn giải số lần quan sát như số lần thực tế khi chưa hiệu chỉnh.

Báo cáo gộp theo `group_name` chỉ giúp phát hiện ứng viên. Cần phân tích tiếp **theo key và theo thời gian**, vì 1.000 write tập trung trên một key và 1.000 write trên 1.000 key dẫn đến hành vi cache rất khác nhau.

## 5. Đánh giá ứng viên bằng ví dụ số

Giả sử trong 24 giờ, một hệ thống thương mại điện tử có số liệu **minh họa** dưới đây (không phải số liệu đo của một hệ thống cụ thể):

| Nhóm dữ liệu | Reads/ngày | Writes/ngày | Khóa đọc khác nhau | Reads/key TB | Độ mới yêu cầu |
| --- | ---: | ---: | ---: | ---: | --- |
| Tên quốc gia theo locale | 80.000 | 2 | 250 | 320 | Có thể trễ đến 24 giờ |
| Quy tắc vận chuyển | 60.000 | 60 | 40 | 1.500 | Thay đổi phải áp dụng trong 5 giây |
| Tồn kho sản phẩm | 90.000 | 60.000 | 8.000 | 11,25 | Phải xác thực khi đặt hàng |
| Feed cá nhân hóa | 70.000 | 2.000 | 65.000 | 1,08 | Cho phép trễ đến 1 phút |

**Tên quốc gia theo locale:** ít write, nhiều lần đọc trên cùng key, độ mới tương đối rộng. Đây là ứng viên tốt để thử cache. Nếu có 250 key và mỗi payload trung bình 1,5 KiB, riêng payload có kích thước khoảng `250 × 1,5 = 375 KiB`. Dung lượng thực tế còn tính metadata, cấu trúc lưu, bản sao, overhead JVM/Redis và thiết kế triển khai.

**Quy tắc vận chuyển:** nhiều lượt đọc lặp lại nên có tiềm năng lớn, nhưng chỉ được phép cũ tối đa 5 giây. Cần kiểm tra liệu mọi đường cập nhật có thể phát sự kiện/invalidating đáng tin cậy sau khi giao dịch ghi thành công hay không. TTL dài mà không invalidation không đáp ứng ràng buộc này.

**Tồn kho sản phẩm:** tần suất ghi cao và hậu quả của dữ liệu cũ lớn. Có thể cache hiển thị số lượng ước tính nếu nghiệp vụ cho phép, nhưng không dùng nó thay cho kiểm tra tồn kho và cơ chế ghi nhất quán khi xác nhận đơn hàng.

**Feed cá nhân hóa:** tổng reads cao, nhưng mỗi key chỉ được đọc khoảng 1,08 lần. Nếu gần như mỗi request tạo một key mới, cache kết quả cuối có thể tốn bộ nhớ mà ít hit. Hãy xem liệu có phần chung như danh mục gợi ý, cấu hình hay metadata có thể tái sử dụng không.

Các con số này chưa đủ để quyết định TTL hay chọn Caffeine/Redis: cần thêm latency nguồn, đường ghi, kích thước payload, phân bố hot key và dữ liệu truy cập tuần tự.

## 6. Độ mới và tính đúng đắn là điều kiện bắt buộc

Phạm vi cache phải đi kèm **freshness contract**: sau khi nguồn thay đổi, hệ thống được phép tiếp tục trả dữ liệu cũ trong bao lâu và ở hành động nào?

Phân biệt ba tình huống:

| Tình huống | Ví dụ | Cách nhìn nhận |
| --- | --- | --- |
| Có thể cũ một khoảng đáng kể | Danh sách quốc gia để hiển thị | TTL có thể là công cụ phù hợp, tùy mức độ chấp nhận |
| Cần thấy cập nhật rất nhanh | Chính sách giá/khuyến mãi đang áp dụng | Cần invalidation/phiên bản hóa đáng tin cậy và kiểm thử độ trễ lan truyền |
| Không được quyết định dựa trên dữ liệu cũ | Trừ số dư, chốt tồn kho/đơn hàng | Thực hiện kiểm tra và ghi nhất quán ở nguồn có thẩm quyền |

Cần làm rõ hai khái niệm:

- **TTL** quy định thời gian tồn tại của mục cache theo cơ chế sử dụng. TTL không thay thế cam kết nghiệp vụ nếu cache có refresh bất đồng bộ, stale fallback hoặc nhiều tầng cache.
- **Invalidation** là cơ chế khiến giá trị cũ không còn được dùng sau một thay đổi. Một event phát ra trước khi giao dịch DB commit, event bị mất hoặc xóa thiếu các key liên quan đều có thể dẫn đến dữ liệu cũ.

Để xác định một nhóm có phù hợp hay không, hãy viết điều kiện cụ thể: “Khi quản trị viên đổi chính sách vận chuyển thành công, các request mới phải thấy chính sách mới trong tối đa 5 giây ở mọi instance.” Điều kiện đó có thể đo và kiểm thử; câu “dữ liệu ít đổi nên cache được” thì không.

## 7. Xác định ranh giới dữ liệu và cache key trước khi chấm điểm

Giả sử endpoint `GET /catalog/categories?locale=vi-VN` phục vụ nhiều tenant. Nếu danh mục khác nhau theo tenant, cache chung theo `locale` sẽ trả sai dữ liệu.

Một phạm vi khóa có thể là:

```text
catalog:categories:{tenantId}:{locale}
```

Nếu kết quả còn phụ thuộc cấp quyền hay trạng thái xuất bản, những yếu tố đó cũng phải được bảo vệ bằng phân vùng cache phù hợp và kiểm tra phân quyền đúng cách. Việc thêm một trường vào key không tự động bảo đảm an toàn truy cập.

Ngoài *key*, phải nhận diện **đơn vị invalidation**:

- Sửa tên một danh mục có thể ảnh hưởng cả danh mục chi tiết và danh sách chứa nó.
- Sửa bản dịch có thể chỉ ảnh hưởng một locale hoặc nhiều locale tùy cách quản lý.
- Đổi quy tắc toàn tenant có thể yêu cầu xóa/tăng phiên bản toàn bộ key của tenant đó.

Có thể mô tả quan hệ giữa phạm vi dữ liệu và các quyết định tiếp theo như sau:

```mermaid
flowchart TD
    A["Xác định nhóm dữ liệu và kết quả cần cache"] --> B{"Cùng một key có được đọc lại đủ nhiều?"}
    B -- "Không" --> X["Tìm phần dữ liệu chung hoặc tối ưu cách khác"]
    B -- "Có" --> C{"Giá trị có ổn định hoặc biết cách xử lý thay đổi?"}
    C -- "Không" --> X
    C -- "Có" --> D{"Đảm bảo được độ mới, quyền truy cập và tính đúng đắn?"}
    D -- "Không" --> Y["Thiết kế lại phạm vi hoặc cơ chế nhất quán"]
    D -- "Có" --> E{"Lợi ích dự kiến đủ lớn so với chi phí?"}
    E -- "Không" --> X
    E -- "Có" --> F["Đưa vào danh sách thử nghiệm cache"]
```

**Lưu ý:** sơ đồ nhằm sàng lọc ứng viên; kết luận cuối cùng cần số liệu trước/sau triển khai thử. Không có ngưỡng “reads/key lớn hơn N” đúng cho mọi hệ thống.

## 8. Ước tính lợi ích và chi phí trước khi triển khai

Sau khi chọn được ứng viên sơ bộ, ước tính theo ba nhóm:

**Lợi ích truy cập nguồn.** Nếu một ngày có `N` lượt đọc ứng viên và hit rate thực tế là `H`, số lần đọc nguồn tránh được có thể xấp xỉ `N × H`, trước khi tính các trường hợp refresh, prefetch, request đồng thời và cách tổ chức tầng cache. **Không** suy hit rate từ read/write ratio; nên phát lại trace truy cập theo thời gian với key và TTL dự kiến hoặc chạy thử có đo cache hit/miss.

**Chi phí lưu trữ.** Ước tính `số key đang tồn tại × dung lượng mỗi giá trị`, rồi cộng overhead, cấu trúc metadata, bản sao và số instance giữ cache riêng. Ví dụ Caffeine cục bộ trên bốn instance có thể giữ nhiều bản sao của cùng dữ liệu; Redis dùng chung có đặc điểm chi phí và đường truyền khác. Không chọn công nghệ chỉ từ tần suất đọc.

**Chi phí vận hành và rủi ro.** Cần dự kiến cách warm-up, eviction, phối hợp cập nhật giữa instance, cache stampede nếu nhiều request cùng miss một key nóng, hoạt động khi Redis/DB lỗi, và khả năng quan sát sai lệch dữ liệu. Các chủ đề này sẽ được xử lý sâu hơn ở phần thiết kế và vận hành cache; ở bước chọn phạm vi, chúng là điều kiện để đánh giá tính khả thi.

Một bảng quyết định ngắn nên có dạng:

| Trường | Ví dụ cho danh mục |
| --- | --- |
| Nhóm và key logic | `categories:{tenantId}:{locale}` |
| Nguồn/phụ thuộc | Bảng category và bản dịch |
| Tải đọc | 120.000 reads/ngày; top 100 key chiếm 80% |
| Tần suất thay đổi | Khoảng 3 đợt chỉnh sửa/ngày, gồm cả batch |
| Độ mới tối đa | 1 phút sau khi quản trị viên lưu thành công |
| Phạm vi invalidation | Các danh sách của tenant/locale liên quan |
| Dung lượng ước tính | Số key × payload + overhead/bản sao |
| Rủi ro | Trả nhầm danh mục giữa tenant, thiếu event cập nhật |
| Kiểm chứng | Replay trace và thử tải, đối chiếu kết quả với DB |

Mỗi con số cần ghi nguồn đo, khoảng thời gian và giả định. Nếu không biết yêu cầu độ mới hoặc không biết đầy đủ đường ghi, đánh dấu ứng viên **chưa đủ điều kiện** thay vì tự gán TTL.

## 9. Quy trình thực hành: lập danh sách ứng viên có bằng chứng

Áp dụng quy trình sau cho một dịch vụ có tải đọc cao:

1. **Chọn phạm vi có ý nghĩa:** xác định endpoint, dữ liệu trả về và nguồn tạo kết quả; tách phần ổn định khỏi phần biến động nhanh nếu response hỗn hợp.
2. **Thu thập truy cập thật:** đo request, key, phân bố top key, p95 latency, dung lượng giá trị trong một cửa sổ đại diện.
3. **Kiểm kê mọi đường ghi:** thay đổi trực tiếp, job, cập nhật hàng loạt, hệ thống upstream và các bảng phụ thuộc.
4. **Làm rõ freshness contract:** hỏi người sở hữu nghiệp vụ thời gian dữ liệu cũ được phép tồn tại và hành động nào cần đọc nguồn có thẩm quyền.
5. **Định nghĩa key và phạm vi vô hiệu hóa:** liệt kê tenant, locale, bộ lọc, quyền và mọi trường làm kết quả khác nhau.
6. **Ước tính lợi ích/chi phí:** mô phỏng cache hit từ trace, ước lượng giảm truy vấn DB, bộ nhớ, chi phí invalidation và rủi ro.
7. **Phân loại ứng viên:** *ưu tiên thử nghiệm*, *chỉ thử nếu có cơ chế cập nhật phù hợp*, hoặc *chưa phù hợp*; ghi rõ lý do.
8. **Đo sau thử nghiệm:** hit/miss, eviction, số lần truy cập DB trên cùng tải, latency p50/p95, mức dùng bộ nhớ và độ trễ phản ánh cập nhật.

### Ví dụ áp dụng: danh mục theo tenant

Một API danh mục được đọc hàng nghìn lần mỗi phút. Phân tích trace cho thấy số tenant đang hoạt động nhỏ, nhiều người dùng cùng một tenant/locale đọc cùng danh sách. Quản trị viên chỉ sửa danh mục vài lần mỗi ngày.

Nhóm này có dấu hiệu tốt về **tái sử dụng và độ ổn định**, nhưng kết luận chỉ đúng sau khi xác nhận:

- Truy vấn có bị phân biệt bởi quyền xem danh mục ẩn hay không?
- Cập nhật danh mục qua giao diện quản trị, API import và batch job có cùng cơ chế thông báo thay đổi không?
- Độ mới cho phép sau chỉnh sửa là bao nhiêu và có thể đo từ lúc transaction commit không?
- Khi xóa hoặc đổi tên một category, những key danh sách/chi tiết nào bị ảnh hưởng?

Nếu các câu hỏi đã có câu trả lời, nhóm có thể được đưa vào thử nghiệm với Spring Cache kết hợp Caffeine hoặc Redis tùy yêu cầu chia sẻ giữa instance và vận hành. So sánh số lần gọi DB và p95 latency ở mức tải tương đương, đồng thời kiểm thử rằng danh mục được cập nhật đúng tenant/locale trong thời hạn đã cam kết.

## 10. Các lỗi nhận diện phổ biến

- **“Read nhiều thì cache”:** quên kiểm tra số key khác nhau và tỷ lệ truy cập lặp.
- **“Write ít thì dữ liệu an toàn”:** bỏ qua yêu cầu phải phản ánh ngay một lần thay đổi quan trọng.
- **Chỉ đếm write ở bảng chính:** không theo dõi phụ thuộc, thay đổi ngoài ứng dụng hay batch job.
- **Cache cả response hỗn hợp:** gộp thuộc tính ổn định với giá/tồn kho liên tục biến động.
- **Dùng key thiếu tenant/locale/quyền:** tạo lỗi trả sai dữ liệu, đôi khi thành rò rỉ thông tin.
- **Dùng TTL làm lời hứa tuyệt đối:** bỏ qua refresh, stale fallback, invalidation và nhiều tầng cache.
- **Chỉ nhìn hit rate:** không kiểm chứng tổng tải nguồn, latency thực tế, bộ nhớ và sai lệch dữ liệu.

## 11. Bài thực hành tự kiểm chứng

Cho ba nhóm dữ liệu với các thông tin giả định:

- **A — Danh sách phương thức thanh toán:** 40.000 reads/ngày, 10 key, mỗi tuần đổi một lần; hiển thị cho người dùng và cho phép cũ tối đa 30 phút.
- **B — Báo giá tức thời:** 75.000 reads/ngày, 300 key; thay đổi mỗi vài giây, đơn hàng phải dùng giá hiện hành.
- **C — Cấu hình nhãn giao diện theo tenant/locale:** 20.000 reads/ngày, 150 key; đổi vài lần/tháng, nhưng sau khi lưu phải hiển thị bản mới trong 10 giây.

Hãy ghi cho mỗi nhóm: (1) số reads/key trung bình, (2) rủi ro độ mới, (3) có nên thử cache hay không, (4) cơ chế cập nhật hoặc bước xác minh bắt buộc.

**Gợi ý đối chiếu:**

- A có khoảng 4.000 reads/key/ngày và độ mới tương đối rộng; thường là ứng viên tốt sau khi xác nhận phạm vi key và độ lớn dữ liệu.
- B có khoảng 250 reads/key/ngày nhưng thay đổi nhanh; dữ liệu cache có thể hữu ích cho hiển thị trong một số thiết kế, còn chốt đơn bắt buộc xác minh giá ở nguồn có thẩm quyền.
- C có khoảng 133,3 reads/key/ngày và thay đổi hiếm, nhưng yêu cầu lan truyền 10 giây đòi hỏi invalidation hoặc phiên bản hóa phù hợp. Chỉ chọn khi kiểm chứng được mọi đường cập nhật.

### Kết quả mong đợi

Khi kết thúc bước khảo sát, nhóm triển khai phải có **danh sách ứng viên cache kèm dữ liệu đo, ranh giới key, nguồn/phụ thuộc, yêu cầu độ mới, cơ chế cập nhật dự kiến và tiêu chí kiểm chứng**. Đây là đầu vào để thiết kế TTL, eviction, invalidation, chống cache stampede và lựa chọn Caffeine, Redis hoặc Spring Cache một cách có căn cứ.
