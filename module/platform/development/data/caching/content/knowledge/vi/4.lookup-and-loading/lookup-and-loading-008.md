# Xử lý khóa không tồn tại bằng cache kết quả âm

## Mục tiêu học tập

Trong chương **Tra cứu và nạp** của module **DATA_CACHING**, bài này giúp bạn:

- Hiểu **negative caching** (cache kết quả âm) và phân biệt **cache miss** với **kết quả tra cứu xác nhận dữ liệu không tồn tại**.
- Nhận diện trường hợp nên cache kết quả âm và trường hợp tuyệt đối không được nhầm lỗi nguồn, lỗi phân quyền hoặc timeout thành “không tìm thấy”.
- Thiết kế biểu diễn kết quả âm, cache key, TTL, giới hạn dung lượng và invalidation khi dữ liệu được tạo mới hoặc khôi phục.
- Đánh giá nguy cơ cache stampede, cache penetration, race condition và việc một kết quả âm cũ che mất dữ liệu vừa xuất hiện.
- Thực hành cách triển khai với **Caffeine, Redis và Spring Cache** và chọn chỉ số đo độ trễ, tải nguồn dữ liệu, độ mới, tính đúng đắn.

## 1. Vấn đề: dữ liệu không tồn tại vẫn có thể bị hỏi lặp lại

Giả sử API tra cứu sản phẩm nhận nhiều request tới mã `SKU-999`. Database trả về **không có bản ghi**. Nếu chỉ cache những sản phẩm tìm thấy, thì mỗi lượt hỏi `SKU-999` lại thực hiện cùng một truy vấn:

```text
Request 1 -> Cache miss -> Database: NOT_FOUND
Request 2 -> Cache miss -> Database: NOT_FOUND
Request 3 -> Cache miss -> Database: NOT_FOUND
...
```

Trong khi đó, tình huống mã không tồn tại có thể lặp lại rất nhiều:

- Người dùng nhập sai ID hoặc đường dẫn cũ được chia sẻ trên mạng.
- Một mã sản phẩm chưa được tạo, nhưng giao diện liên tục thử tải.
- Bot hoặc hệ thống tích hợp gửi cùng một mã không hợp lệ.
- Một resource vừa bị xóa, trong khi client cũ vẫn truy cập URL trước đây.
- Một mã định danh không tồn tại bị dò hỏi với tần suất cao.

**Negative caching** là kỹ thuật lưu tạm kết luận nghiệp vụ **“không có dữ liệu cho key này theo phạm vi tra cứu hiện tại”**. Khi key được hỏi lại trong khoảng còn hiệu lực, hệ thống có thể trả kết quả không tìm thấy mà không phải truy vấn nguồn gốc lần nữa.

Ví dụ:

```text
Request 1 -> Cache miss -> Database: NOT_FOUND
          -> Lưu {state: NOT_FOUND} với TTL 20 giây

Request 2 -> Cache hit: NOT_FOUND -> Trả kết quả không tồn tại
Request 3 -> Cache hit: NOT_FOUND -> Trả kết quả không tồn tại
```

Kỹ thuật này có thể giảm độ trễ và tải database/API nguồn, nhưng đổi lại có khả năng **che khuất dữ liệu mới được tạo** trong thời gian bản ghi âm còn hiệu lực. Vì thế, kiểm soát **tính đúng đắn, độ mới và dung lượng** quan trọng không kém hiệu năng.

## 2. Ba trạng thái cần phân biệt tuyệt đối

Một phép đọc cache và một phép đọc nguồn trả lời hai câu hỏi khác nhau:

1. **Cache có entry dùng được cho key này không?**
2. **Nguồn dữ liệu có bản ghi đáp ứng yêu cầu hay không?**

Không nên biểu diễn mọi câu trả lời bằng cùng một `null` rồi suy diễn.

| Trạng thái | Ý nghĩa | Cách xử lý thường gặp |
| --- | --- | --- |
| **CACHE_MISS** | Trong cache chưa có thông tin hợp lệ về key | Gọi nguồn dữ liệu |
| **FOUND** | Nguồn hoặc cache có kết quả hợp lệ | Trả dữ liệu; có thể cache với TTL theo domain |
| **NOT_FOUND** | Một lần tra cứu nguồn thành công xác nhận không có kết quả trong phạm vi key | Có thể cache marker âm với TTL thích hợp |
| **LOOKUP_ERROR** | Không biết dữ liệu có tồn tại không vì timeout, mất kết nối hoặc lỗi xử lý | Xử lý lỗi/retry/fallback theo chính sách; **không ghi NOT_FOUND** |
| **NOT_AUTHORIZED** | Người yêu cầu không được phép truy cập | Kiểm tra phân quyền; không tự biến thành kết quả âm chia sẻ chung |
| **INVALID_REQUEST** | Đầu vào không hợp lệ về cú pháp hoặc quy tắc nghiệp vụ | Trả lỗi đầu vào; thường xử lý trước cache |

**Điểm quan trọng:** “cache không có entry” (**CACHE_MISS**) khác hẳn “cache chứa một entry có giá trị **NOT_FOUND**” (**negative cache hit**).

### 2.1. Phân biệt các kiểu “rỗng” ở tầng nghiệp vụ

| Kết quả nguồn | Có nên coi là negative cache? | Lý do |
| --- | --- | --- |
| Không có sản phẩm cho ID hợp lệ | **Có thể** | Kết luận “ID này hiện không tồn tại” là một dữ liệu có thể tái sử dụng |
| Danh sách tìm kiếm trả `[]` | **Tùy hợp đồng** | Danh sách rỗng có thể là kết quả hợp lệ, được cache như một giá trị bình thường |
| Giá trị của trường được phép là `null` | **Không tự suy thành NOT_FOUND** | Bản ghi vẫn tồn tại nhưng một thuộc tính không có giá trị |
| Lỗi 500, timeout, DB không phản hồi | **Không** | Chưa biết dữ liệu có tồn tại; cache âm có thể biến lỗi tạm thời thành sai lệch kéo dài |
| Trả 403 do thiếu quyền | **Không mặc định** | Trạng thái quyền có thể khác giữa người dùng và thay đổi theo thời gian |
| Trả 404 vì API cố ý che giấu resource bị cấm | **Rất thận trọng** | Không được chia sẻ kết luận đó sang người dùng có quyền |
| Resource bị xóa, có trạng thái xóa đáng tin | **Có thể** | Cần cơ chế làm mới nếu được khôi phục và xem xét thời hạn giữ |

Ở tầng HTTP, `404` có thể được cache theo quy tắc HTTP trong một số trường hợp. Điều này **không có nghĩa** mọi response 404 đều phù hợp đưa vào cache ứng dụng hoặc CDN: cần kiểm tra ngữ nghĩa, quyền truy cập và các chỉ thị `Cache-Control`. Response nhạy cảm có thể cần `private` hoặc `no-store` theo yêu cầu.

## 3. Luồng cache-aside có kết quả âm

Một cache-aside lookup có thể được thiết kế như sau:

```mermaid
flowchart TD
    A[Nhận yêu cầu đọc key] --> B{Cache có entry hợp lệ?}
    B -->|FOUND| C[Trả dữ liệu]
    B -->|NOT_FOUND| D[Trả không tìm thấy]
    B -->|MISS| E[Đọc nguồn dữ liệu]
    E -->|Tìm thấy| F[Ghi FOUND theo TTL dữ liệu]
    F --> C
    E -->|Không tồn tại| G[Ghi NOT_FOUND với TTL ngắn]
    G --> D
    E -->|Lỗi hoặc không xác định| H[Trả lỗi hoặc fallback theo chính sách]
```

Ở bước “đọc nguồn”, chỉ **kết quả tra cứu được xác nhận thành công** mới được chuyển thành `FOUND` hay `NOT_FOUND`. Một lỗi kỹ thuật không phải là kết luận nghiệp vụ.

Có hai kiểu tổ chức value phổ biến:

**Một cache chứa kết quả có trạng thái tường minh:**

```json
{
  "state": "NOT_FOUND",
  "checkedAt": "2026-12-05T03:15:00Z",
  "sourceVersion": null
}
```

Hoặc khi tìm thấy:

```json
{
  "state": "FOUND",
  "checkedAt": "2026-12-05T03:15:00Z",
  "data": {
    "sku": "SKU-123",
    "title": "Chuột không dây"
  }
}
```

**Hai cache tách riêng:** một cache giữ value có thật, một cache giữ marker âm. Cách này tiện khi muốn đặt TTL hoặc hạn mức dung lượng khác nhau cho từng loại.

Dù theo cách nào, cần biết chính xác **trạng thái được lưu là gì**. Redis trả `nil` cho key không tồn tại, nhưng có thể trả chuỗi JSON `{"state":"NOT_FOUND"}` khi key tồn tại và chứa kết quả âm. Hai tình huống đó không giống nhau.

### 3.1. Có cần lưu nhiều metadata không?

Thông thường, marker âm chỉ cần trạng thái rõ ràng và TTL. Khi có yêu cầu truy vết hoặc kiểm tra độ mới, có thể thêm:

- `checkedAt`: lần cuối nguồn được kiểm tra thành công;
- `scope` hoặc phiên bản hợp đồng key nếu không được biểu diễn đầy đủ bằng key;
- `sourceVersion` hoặc sequence/tombstone nếu nguồn có cơ chế phiên bản cho trạng thái tồn tại/không tồn tại.

Không giả định mỗi lần NOT_FOUND đều có `sourceVersion`: nhiều database không cung cấp phiên bản cho một bản ghi **chưa từng tồn tại**. Timestamp `checkedAt` chỉ chứng minh **đã kiểm tra vào thời điểm đó**, không chứng minh key vẫn chưa được tạo sau thời điểm kiểm tra.

## 4. Khi nào negative caching mang lại lợi ích?

Hãy đánh giá **tần suất lặp lại key không tồn tại**, chi phí mỗi lần tra cứu nguồn và khả năng giá trị mới xuất hiện trong lúc cache âm đang sống.

### 4.1. Ví dụ định lượng

Giả sử API nhận **10.000 lượt đọc/phút**:

- **6.000 lượt** dành cho key có tồn tại.
- **4.000 lượt** dành cho key không tồn tại.
- Nếu không cache âm, 4.000 lượt không tồn tại đều dẫn tới một truy vấn nguồn.
- Sau khi triển khai, **70% số lần yêu cầu key không tồn tại** được phục vụ bởi negative cache hit.

Khi đó:

```text
Negative cache hits = 4.000 x 70% = 2.800 / phút

Lần tra nguồn cho key không tồn tại = 4.000 - 2.800
                                       = 1.200 / phút

Lần đọc nguồn tránh được = 2.800 / phút
```

Nếu **không có positive cache** và mỗi yêu cầu còn lại tương ứng một truy vấn nguồn, tổng số truy vấn giảm từ 10.000 xuống khoảng **7.200/phút**: giảm **28%**. Đây chỉ là tính toán theo giả định; hệ thống thực tế còn có retry, refresh, miss đồng thời và các truy vấn khác.

Ngược lại, nếu 4.000 lượt không tồn tại là **4.000 key hoàn toàn khác nhau** trong một phút, gần như không có cơ hội negative hit ngay trong cửa sổ đó. Cache marker sẽ tốn bộ nhớ nhưng ít giảm tải nguồn.

### 4.2. Tình huống nên cân nhắc

| Tình huống | Tiềm năng | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Một đường dẫn cũ được gọi lặp lại | Cao | Resource có thể được khôi phục hay tạo lại không? |
| Mã tham chiếu thường xuyên bị nhập nhầm giống nhau | Cao | TTL âm và giới hạn số key có phù hợp? |
| Tra cứu cấu hình tùy chọn hiếm khi được tạo | Có thể cao | Khi phát hành cấu hình mới có invalidation không? |
| Truy vấn ID ngẫu nhiên khác nhau mỗi lần | Thấp | Tính lặp lại ít; cần biện pháp rate limiting/validation |
| Key đang được tạo trong luồng ghi bất đồng bộ | Có rủi ro | Cache âm có thể cản khả năng nhìn thấy dữ liệu mới |
| Dữ liệu tồn kho, phân quyền hoặc trạng thái giao dịch | Phải đánh giá riêng | Sai lệch có thể gây hậu quả lớn dù TTL ngắn |

Đối với request truy cập key thật sự không hợp lệ về định dạng, cách tốt hơn thường là **kiểm tra đầu vào trước khi chạm database/cache**, thay vì tạo vô số marker âm cho những key mà hệ thống chắc chắn không chấp nhận.

## 5. Thiết kế cache key để không chia sẻ nhầm kết quả âm

Một kết luận “không tồn tại” luôn có **phạm vi tra cứu**. Ví dụ sản phẩm `SKU-999` có thể không tồn tại trong tenant A nhưng có trong tenant B. Nếu hai request dùng cùng cache key, negative hit của A sẽ che mất dữ liệu hợp lệ của B.

Mẫu minh họa:

```text
<application>:<environment>:<domain>:<version>:<scope>:<identity>
```

Ví dụ:

```text
catalog:prod:product-lookup:v1:tenant-42:sku-SKU-999
catalog:prod:product-lookup:v1:tenant-99:sku-SKU-999
```

Nếu kết quả tra cứu khác theo ngôn ngữ, vùng, quyền hoặc loại phiên bản, phải thêm các chiều ảnh hưởng kết quả. Dùng cùng **hàm chuẩn hóa key** cho đọc cache, ghi cache và invalidation.

Điều cần tránh:

- Gộp tenant hoặc nhóm quyền có kết quả khác nhau vào cùng key.
- Dùng nguyên token đăng nhập, email hay dữ liệu nhạy cảm làm key.
- Tạo key trực tiếp từ input tùy ý không giới hạn độ dài hoặc số lượng.
- Nối các tham số không có quy tắc phân cách/mã hóa, gây va chạm key.
- Để một response `404` do người dùng không có quyền xem được cache như “resource không tồn tại” dùng chung cho mọi người.

**Cảnh báo bảo mật:** negative cache có thể khiến thời gian phản hồi khác biệt giữa các nhóm key, tạo tín hiệu cho việc dò đoán dữ liệu. Cần kết hợp xác thực, phân quyền, giới hạn tốc độ và logging an toàn phù hợp ngữ cảnh.

## 6. TTL âm: giảm tải nhưng không che dữ liệu mới quá lâu

**TTL của kết quả âm** là khoảng thời gian hệ thống sẵn sàng sử dụng lại kết luận “không tồn tại” mà chưa hỏi nguồn. Không có một TTL đúng cho mọi domain.

Ví dụ thời gian:

| Thời điểm | Sự kiện |
| --- | --- |
| 10:00:00 | Tra cứu `SKU-999`: database trả NOT_FOUND; cache âm TTL 30 giây |
| 10:00:08 | Tác vụ quản trị tạo `SKU-999` thành công trong database |
| 10:00:10 | Request mới hit entry NOT_FOUND và bị trả không tìm thấy |
| 10:00:30 | Entry âm có thể hết hạn; request kế tiếp có cơ hội đọc lại nguồn |

Nếu không invalidation sau khi tạo, **độ trễ hiển thị của key mới** có thể gần bằng phần TTL âm còn lại, chưa tính replica lag, các tầng cache khác hoặc xử lý bất đồng bộ.

### 6.1. Những yếu tố để chọn TTL âm

| Yếu tố | TTL âm cần cân nhắc |
| --- | --- |
| Key vắng mặt gần như vĩnh viễn | Có thể dài hơn, nếu có cơ chế xử lý lúc được tạo/khôi phục |
| Key có thể được tạo ngay sau lần tra cứu | Nên ngắn hoặc có invalidation đáng tin cậy |
| Lưu lượng lặp lại và chi phí DB cao | TTL quá ngắn gây nhiều miss; cân đối với độ mới |
| Nguồn là replica có độ trễ đồng bộ | Cần cảnh giác NOT_FOUND do replica lag |
| Nhiều key giả có cardinality rất lớn | Giới hạn số entry, kiểm soát admission và TTL |
| Dịch vụ có SLA nhìn thấy dữ liệu mới nghiêm ngặt | Cần cơ chế nhất quán/kiểm chứng thay vì chỉ tăng TTL |

Ví dụ bắt đầu thử nghiệm có thể là **10–30 giây** cho NOT_FOUND và **5 phút** cho FOUND, nhưng đây là số giả định để đo, **không phải mặc định phổ quát**. Với một số nghiệp vụ, kể cả 1 giây dữ liệu âm cũ cũng không chấp nhận được.

Có thể phân tán TTL (*jitter*) khi nhiều key được tạo hoặc hết hạn cùng lúc. Tuy nhiên TTL quá dài vẫn không giải quyết được bằng jitter; cần thiết kế độ mới và invalidation.

### 6.2. Đừng dùng TTL âm để che sự cố nguồn

Một exception, timeout, circuit breaker mở hoặc backend trả lỗi không nên bị chuyển thành `NOT_FOUND` rồi cache 30 giây. Điều này dễ biến sự cố ngắn thành sai lệch dữ liệu kéo dài, khó chẩn đoán.

Khi nguồn lỗi, lựa chọn tùy domain có thể là trả lỗi, retry có giới hạn, fallback tới dữ liệu hợp lệ đã có hoặc báo trạng thái tạm thời. Nếu cache lỗi ngắn hạn một cách có chủ đích, đó là **error caching** với hợp đồng riêng, không phải negative caching và không được gắn nhãn NOT_FOUND.

## 7. Invalidation khi dữ liệu được tạo mới, xóa hoặc khôi phục

Negative caching tạo một dạng dữ liệu cũ đặc biệt: trước đây key không tồn tại, nhưng **bây giờ đã tồn tại**.

Khi có thay đổi nguồn, cần xét:

| Thao tác nguồn | Ảnh hưởng cache cần kiểm tra |
| --- | --- |
| **Create** | Xóa marker NOT_FOUND liên quan; có thể nạp FOUND sau commit |
| **Update** | Xóa/làm mới FOUND; nếu thay đổi phạm vi truy cập, có thể ảnh hưởng cả marker âm |
| **Delete** | Xóa FOUND; chỉ cache trạng thái không tồn tại sau khi biết xóa thành công theo hợp đồng |
| **Restore** | Xóa marker NOT_FOUND và nạp lại nếu cần |
| **Đổi tenant/phân vùng/định danh** | Invalidation cả key cũ và mới trong các phạm vi liên quan |

### 7.1. Invalidation sau commit

Nếu phát sự kiện “resource đã được tạo” trước khi transaction commit, consumer có thể invalidation quá sớm. Ngay sau đó, một request cache miss đọc database trước commit, vẫn thấy NOT_FOUND rồi ghi lại marker âm. Vì vậy, nên phát invalidation **sau commit**, hoặc dùng cơ chế outbox/transactional messaging phù hợp khi cần độ tin cậy cao.

Tuy nhiên, chỉ “xóa sau commit” vẫn chưa ngăn được mọi race condition. Xem tình huống:

```text
T1: Request A đọc nguồn -> NOT_FOUND, bị chậm trước khi ghi cache
T2: Transaction B tạo sản phẩm, commit
T3: B invalidation key âm (lúc này chưa có marker)
T4: A ghi NOT_FOUND vào cache
T5: Request C thấy NOT_FOUND dù sản phẩm đã tồn tại
```

Đây là lỗi **ghi lại kết quả âm cũ sau sự kiện tạo mới**. Cách giảm rủi ro gồm TTL ngắn; phối hợp loading theo key; dùng **version/generation/fencing token** từ nguồn và ghi có điều kiện khi có hợp đồng phiên bản phù hợp; hoặc kiểm tra lại nguồn ở điểm cần bảo đảm tính đúng đắn. Chỉ khóa trong một JVM không giải quyết race trên mọi instance.

Nếu nguồn không cung cấp phiên bản cho một key đang không tồn tại, không thể tự so sánh version cũ/mới bằng cách nhìn mỗi marker NOT_FOUND; cần cơ chế riêng (chẳng hạn generation theo identity, tombstone hoặc kiểm chứng lại).

### 7.2. Nhiều tầng cache

Một ứng dụng có thể có:

- **L1:** Caffeine tại từng instance.
- **L2:** Redis dùng chung.
- **Nguồn:** database hoặc API sở hữu dữ liệu.

Xóa marker ở Redis chưa đủ nếu L1 tại một instance vẫn chứa NOT_FOUND. Nếu cache hai tầng, phải định nghĩa rõ sự kiện invalidation được truyền đến từng tầng, mức độ chấp nhận trễ và chính sách fallback. Với hệ thống yêu cầu nhìn thấy dữ liệu tạo mới tức thời, có thể cần tránh lưu negative tại L1 cho một số domain.

## 8. Chống cache stampede và cache penetration

Hai hiện tượng dễ bị nhầm:

- **Cache penetration:** nhiều yêu cầu nhằm vào các key không tồn tại, khiến lookup đi xuyên qua cache xuống nguồn. Negative caching có thể giảm tải **nếu những key âm được hỏi lại**.
- **Cache stampede:** nhiều request đồng thời cùng miss một key khi cache trống hoặc hết hạn, rồi cùng tải lại từ nguồn. Cả key **FOUND** lẫn **NOT_FOUND** đều có thể bị stampede.

Ví dụ: 2.000 request cùng hỏi `SKU-999` trong một khoảnh khắc. Nếu tất cả đọc cache trước khi request đầu tiên hoàn thành truy vấn nguồn và lưu marker âm, chúng vẫn có thể tạo 2.000 lượt đọc database.

Các biện pháp tùy kiến trúc:

1. **Single-flight / gộp tải theo key:** chỉ một thao tác nguồn chạy cho cùng key trong một phạm vi điều phối, những request khác chờ hoặc nhận kết quả theo chính sách.
2. **Điều phối phân tán khi cần:** nếu nhiều instance, phải đánh giá khóa phân tán hoặc một luồng refresh chia sẻ; khóa cục bộ chỉ gộp request trong một instance.
3. **TTL jitter:** giảm khả năng nhiều key cùng hết hạn ở một mốc.
4. **Rate limiting và input validation:** ngăn một client tạo vô số truy vấn mới; đặc biệt hữu ích khi key ngẫu nhiên không được hỏi lặp lại.
5. **Bloom filter như lớp hỗ trợ:** nếu nạp và duy trì đúng tập key đang tồn tại, bộ lọc có thể nhanh chóng loại bỏ một số truy vấn chắc chắn không có. Bloom filter chuẩn có thể báo **có thể tồn tại** cho key không có (false positive), và không nên được dùng nếu dữ liệu mới tạo không được cập nhật vào bộ lọc đúng hạn. Bloom filter không thay thế negative caching, kiểm tra quyền hoặc nguồn thẩm quyền.

**Không có một giải pháp duy nhất:** negative caching xử lý yêu cầu lặp lại cho key vắng mặt; single-flight xử lý đồng thời cùng key; validation/rate limit xử lý lưu lượng vô hạn key khác nhau.

## 9. Ví dụ Caffeine: hai cache với TTL riêng

Caffeine **không chấp nhận giá trị `null` làm entry**. Nếu loader trả `null`, không nên mặc định hệ thống đã lưu một negative entry. Một thiết kế minh họa là dùng hai cache:

- `foundCache`: lưu `Product` đã tìm thấy với TTL 5 phút.
- `missingCache`: lưu marker `Boolean.TRUE` với TTL 20 giây.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;

public class ProductLookupService {
    private final ProductRepository repository;

    private final Cache<String, Product> foundCache =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofMinutes(5))
                    .build();

    private final Cache<String, Boolean> missingCache =
            Caffeine.newBuilder()
                    .maximumSize(2_000)
                    .expireAfterWrite(Duration.ofSeconds(20))
                    .build();

    public ProductLookupService(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<Product> find(String tenantId, String sku) {
        // Key builder thực tế phải chuẩn hóa và kiểm tra input.
        String key = "catalog:prod:product-lookup:v1:tenant-"
                + tenantId + ":sku-" + sku;

        Product product = foundCache.getIfPresent(key);
        if (product != null) {
            return Optional.of(product);       // Positive hit
        }

        if (Boolean.TRUE.equals(missingCache.getIfPresent(key))) {
            return Optional.empty();          // Negative hit
        }

        // Chỉ Optional.empty() từ một lookup thành công mới là NOT_FOUND.
        // Timeout hoặc lỗi DB phải phát sinh exception, không bị đổi thành empty.
        Optional<Product> loaded =
                repository.findByTenantAndSku(tenantId, sku);

        if (loaded.isPresent()) {
            missingCache.invalidate(key);
            foundCache.put(key, loaded.get());
        } else {
            foundCache.invalidate(key);
            missingCache.put(key, Boolean.TRUE);
        }
        return loaded;
    }

    public void invalidateAfterChange(String tenantId, String sku) {
        String key = "catalog:prod:product-lookup:v1:tenant-"
                + tenantId + ":sku-" + sku;
        foundCache.invalidate(key);
        missingCache.invalidate(key);
    }
}
```

`ProductRepository` và `Product` là các thành phần nghiệp vụ giả định. `invalidateAfterChange` chỉ nên được gọi **sau khi thay đổi nguồn thành công** theo chính sách transaction/event của hệ thống.

**Giới hạn của ví dụ:** hai lệnh `getIfPresent` và các lệnh ghi/xóa không tạo thành một transaction xuyên hai cache. Nhiều request hoặc event có thể chạy đồng thời và ghi kết quả cũ sau khi có kết quả mới. Code chỉ minh họa cách phân biệt trạng thái và TTL; nếu tính đúng đắn đòi hỏi cao, phải thêm cơ chế điều phối theo key, kiểm chứng phiên bản, chống ghi lùi hoặc đổi cách lưu. Ngoài ra, tên môi trường `prod` cần lấy từ cấu hình triển khai tin cậy khi triển khai thực tế.

**Lựa chọn khác:** dùng `Cache<String, Optional<Product>>` để cache cả `Optional.of(product)` và `Optional.empty()` dưới dạng **đối tượng không null**. Cách đó gọn nhưng cả hai trạng thái thường có cùng chính sách TTL nếu không dùng cơ chế expiration theo value hoặc tách cache.

## 10. Ví dụ Redis: lưu marker âm tường minh

Redis `GET` trả `nil` khi key không tồn tại. Vì vậy, để phân biệt **miss** với **negative hit**, cần lưu một value rõ nghĩa và đặt TTL.

Ví dụ:

```redis
SET catalog:prod:product-lookup:v1:tenant-42:sku-SKU-999 "{\"state\":\"NOT_FOUND\",\"checkedAt\":\"2026-12-05T03:15:00Z\"}" EX 20
GET catalog:prod:product-lookup:v1:tenant-42:sku-SKU-999
TTL catalog:prod:product-lookup:v1:tenant-42:sku-SKU-999
```

Trong ứng dụng thật, hãy serialize value bằng thư viện phù hợp và áp dụng kiểm soát lỗi; cú pháp chuỗi trong ví dụ nhằm minh họa một JSON được lưu. Nếu `GET` trả JSON với `state=NOT_FOUND`, đó là **negative hit**; nếu trả `nil`, đó là **cache miss** và ứng dụng cần xử lý tại nguồn.

Với kết quả FOUND, có thể lưu vào cùng key một value có `state=FOUND` và `data`, nhưng đặt TTL khác theo kết quả. Khi giá trị chuyển từ NOT_FOUND sang FOUND, phải ghi **trọn value hợp lệ cùng TTL tương ứng**, tránh để entry FOUND thừa hưởng thời hạn quá ngắn hoặc entry âm tồn tại quá lâu.

### 10.1. Redis không tự loại trừ ghi đè cũ

`SET` thông thường áp dụng “ghi sau thắng”. Một request chậm nhận NOT_FOUND có thể ghi đè bản FOUND mới hơn. Nếu nguồn hỗ trợ version/generation theo key, có thể dùng thao tác so sánh và ghi nguyên tử (Lua script hoặc cơ chế tương đương) và ngăn phiên bản cũ thay thế mới. Nếu chưa có hợp đồng version, TTL âm ngắn và invalidation sau commit chỉ **giảm rủi ro**, không chứng minh nhất quán tuyệt đối.

Cache nhiều instance cần tính cả tải mạng, bộ nhớ, serialization, giới hạn key và cách xử lý khi Redis không khả dụng. Redis namespace giúp phân nhóm, nhưng không phải biện pháp phân quyền tự động.

## 11. Ví dụ Spring Cache: nên trả về kết quả có trạng thái rõ ràng

Với Spring Cache, trả `null` hoặc `Optional.empty()` có thể tương tác với cách adapter/provider xử lý giá trị rỗng. Cách an toàn để diễn đạt **kết quả âm có chủ đích** là một kiểu trả về **không null**, có trạng thái rõ ràng.

```java
public record ProductLookup(boolean found, Product data) {
    public static ProductLookup from(Optional<Product> result) {
        return result
                .map(value -> new ProductLookup(true, value))
                .orElseGet(() -> new ProductLookup(false, null));
    }
}

@Cacheable(
    cacheNames = "product-lookup",
    key = "#p0 + ':' + #p1"
)
public ProductLookup lookup(String tenantId, String sku) {
    Optional<Product> result =
            repository.findByTenantAndSku(tenantId, sku);
    return ProductLookup.from(result);
}
```

`cacheNames` và `key` giúp Spring xác định entry cần lưu; `ProductLookup(found=false, data=null)` là một value **không null** có thể được provider cache theo cấu hình. Dù vậy:

- **Không mặc định Spring Cache biết kết quả FOUND và NOT_FOUND phải có TTL khác nhau**. TTL thường được cấu hình ở cấp cache name/provider. Muốn khác TTL theo trạng thái, có thể tách cache name hoặc dùng provider/chính sách tùy biến hỗ trợ TTL theo entry.
- Cần thêm application, environment và mọi chiều nghiệp vụ vào cache name/prefix và key thực tế; ví dụ chỉ dùng tenant và sku khi chúng đã biểu diễn đầy đủ kết quả.
- `@Cacheable` không tự đảm bảo invalidation sau create hay chống stampede giữa nhiều instance.
- Với cơ chế Spring proxy mặc định, lời gọi nội bộ trong cùng bean có thể không đi qua interceptor cache. Phải kiểm tra hành vi thực tế khi tích hợp.

Khi dữ liệu được tạo mới hoặc khôi phục, `@CacheEvict` hoặc API cache có thể giúp xóa đúng entry, nhưng việc xóa cần xảy ra theo hợp đồng **sau commit** và được truyền tới các tầng liên quan.

## 12. Các lỗi thường gặp và cách phát hiện

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Xem `null` từ cache là “nguồn không có” | Không phân biệt được miss và negative hit | Dùng marker/kiểu kết quả tường minh |
| Cache timeout hoặc lỗi DB như NOT_FOUND | Lỗi tạm thời trở thành lỗi “không tồn tại” kéo dài | Phân loại kết quả nghiệp vụ và lỗi kỹ thuật |
| Dùng chung key âm giữa tenant/quyền | Che giấu dữ liệu hợp lệ hoặc rò rỉ trạng thái | Key đúng phạm vi và kiểm tra phân quyền |
| TTL âm quá dài | Resource mới tạo vẫn bị báo không có | TTL theo mức độ mới và invalidation tin cậy |
| Quên invalidation sau create/restore | Negative cache tồn tại cho đến khi TTL hết | Invalidation sau commit ở mọi tầng |
| Quét/xóa quá rộng trên Redis | Ảnh hưởng cache của domain khác | Thiết kế namespace và xóa đúng key |
| Không xử lý request nạp đồng thời | Cache stampede, truy vấn DB tăng đột biến | Single-flight, điều phối và giới hạn tải |
| Cache mọi ID ngẫu nhiên | Cardinality/memory cao, hit thấp | Validate input, rate limit, giới hạn cache và admission |
| Cho phép response NOT_FOUND cũ ghi đè FOUND mới | Đảo ngược trạng thái dữ liệu | Version/fencing nếu nguồn hỗ trợ, hoặc xác minh lại |
| Chỉ theo dõi hit ratio chung | Không phát hiện negative hit thấp hay dữ liệu tạo mới bị che | Đo tách positive/negative và độ trễ nhìn thấy dữ liệu mới |

### 12.1. Ma trận kiểm thử

Nên kiểm chứng tối thiểu:

1. **Lần đầu key không tồn tại:** cache miss → nguồn xác nhận NOT_FOUND → ghi marker có TTL.
2. **Lần thứ hai trong TTL:** negative hit → không gọi nguồn.
3. **Sau khi hết TTL:** request có thể tra nguồn lại; nếu key mới tồn tại thì trả FOUND.
4. **Create trước TTL hết:** sự kiện sau commit invalidation marker; request kế tiếp thấy dữ liệu mới theo hợp đồng nhất quán.
5. **DB timeout:** trả lỗi/fallback thích hợp và không lưu NOT_FOUND.
6. **Hai tenant cùng ID:** marker âm của một tenant không ảnh hưởng tenant khác.
7. **Nhiều request đồng thời đến key âm vừa hết hạn:** tải nguồn không vượt ngưỡng thiết kế.
8. **Request NOT_FOUND cũ về sau khi create:** không ghi lùi hoặc chỉ chấp nhận độ trễ đã được công bố.
9. **Cache tràn dung lượng:** eviction không gây bùng nổ tải nguồn.
10. **Nhiều instance/L1 + L2:** invalidation âm tới các tầng hoặc có giới hạn stale rõ ràng.

## 13. Đo negative caching có thực sự hữu ích

Hãy đo trước và sau triển khai trên workload tương đương, có đủ thời gian cache lạnh, cache đã ấm và các giai đoạn tạo/xóa dữ liệu.

| Chỉ số | Cách đọc |
| --- | --- |
| **Negative cache hits** | Số lần marker NOT_FOUND được phục vụ từ cache |
| **Origin-confirmed NOT_FOUND** | Số lookup phải hỏi nguồn rồi được xác nhận không tồn tại |
| **Negative hit ratio** | `negativeHits / (negativeHits + originNotFound)` trong nhóm truy cập âm được quan sát, khi cách đếm nhất quán |
| **Positive hit ratio** | Khả năng cache dữ liệu có thật được tái sử dụng |
| **Origin QPS và p95/p99** | Lợi ích thực đối với nguồn và độ trễ request |
| **Negative entry count/bytes/eviction** | Chi phí dung lượng và mức độ biến động của nhóm key vắng mặt |
| **Create-to-visible latency** | Thời gian từ lúc dữ liệu được tạo thành công tới lúc API trả FOUND |
| **Stale negative served** | Số lần cache trả NOT_FOUND khi nguồn đã có dữ liệu; cần đối chứng hoặc lấy mẫu đáng tin |
| **Stampede/duplicate loads** | Số lượt cùng tải một key khi cache miss/hết hạn |

Có thể định nghĩa tỷ lệ âm như trên để so sánh, nhưng phải lưu ý: khi hit cache, ứng dụng không hỏi nguồn nên **không biết chắc trạng thái nguồn có còn vắng mặt**. Vì vậy tỷ lệ âm cao chưa chứng minh dữ liệu đúng; nên kiểm thử create/restore và lấy mẫu đối chiếu nguồn khi cần.

### 13.1. Bài toán lựa chọn TTL

Giả sử một hệ thống có nhiều negative hit, nhưng khách hàng phản ánh “tạo sản phẩm xong phải chờ 60 giây mới xem được”. Việc **tăng TTL âm** có thể giảm vài truy vấn database, song khiến sự cố độ mới tệ hơn. Cần:

- Đo tần suất tạo/khôi phục và yêu cầu nhìn thấy dữ liệu mới.
- Xác minh invalidation sau commit có đến mọi instance không.
- Đo request NOT_FOUND ghi trễ sau create, và replica lag.
- Giảm TTL âm hoặc bỏ negative caching cho những miền không thể đảm bảo tính đúng đắn.
- Kiểm tra liệu lợi ích giảm origin QPS có xứng đáng với bộ nhớ và độ phức tạp mới không.

Đây là quá trình đánh đổi có số liệu giữa **độ trễ, tải nguồn, độ mới và dung lượng**, chứ không phải tối ưu một tỷ lệ hit duy nhất.

## 14. Bài tập tình huống

Dịch vụ quản lý phiếu hỗ trợ `ticket` có API `GET /tickets/{id}`. Trong một phút:

- Có **2.000 request** tới ticket tồn tại.
- Có **3.000 request** tới ticket không tồn tại; nhiều request lặp lại cùng một ID.
- Mỗi truy vấn database đến ID không có tốn trung bình **25 ms**.
- Nhóm muốn cache NOT_FOUND 30 giây, FOUND 5 phút.
- Người dùng có thể tạo ticket mới với chính ID mà trước đó chưa tồn tại.

**Câu hỏi:**

1. Vì sao `null` trả về từ cache chưa đủ để kết luận ticket không tồn tại? Cần thêm trạng thái gì?
2. Nếu **80%** trong số 3.000 request tới key không tồn tại được phục vụ bằng negative hit, khoảng bao nhiêu lần tra nguồn được tránh trong một phút?
3. Với cache âm 30 giây, ticket vừa tạo có thể bị che giấu trong trường hợp nào?
4. Nếu API có nhiều tenant, key cần phân biệt những chiều tối thiểu nào?
5. Khi database timeout, có nên ghi marker NOT_FOUND không?
6. Hai request cùng đọc NOT_FOUND, sau đó một request create ticket thành công: loại race condition nào có thể xảy ra?
7. Nếu số ID sai tăng liên tục và gần như không trùng, nên áp dụng biện pháp nào ngoài negative caching?
8. Khi dùng Spring Cache với Redis, cần cấu hình gì để FOUND và NOT_FOUND có TTL khác nhau?

**Gợi ý đối chiếu:**

- **CACHE_MISS** phải khác **negative cache hit**; sử dụng marker `NOT_FOUND` hoặc kiểu kết quả tường minh.
- Số lần tra nguồn tránh được là `3.000 × 80% = 2.400/phút`, tương đương tiết kiệm khoảng `2.400 × 25 ms = 60.000 ms = 60 giây` tổng thời gian xử lý truy vấn nguồn mỗi phút theo giả định đơn giản; không đồng nghĩa giảm 60 giây độ trễ cho một request.
- Nếu ticket được tạo trong lúc marker NOT_FOUND còn TTL hoặc có request cũ ghi âm trễ, người dùng có thể chưa nhìn thấy ticket mới; cần invalidation sau commit và xử lý race theo hợp đồng.
- Key ít nhất phải phân biệt **ứng dụng, môi trường, domain, tenant và ID**, cộng các chiều khác khi ảnh hưởng quyền/kết quả.
- Timeout không xác nhận sự vắng mặt nên **không** cache NOT_FOUND.
- Request NOT_FOUND có thể hoàn tất và ghi cache **sau khi create đã commit và invalidation đã chạy**; TTL một mình chỉ hạn chế thời gian sai lệch.
- Dùng validation, rate limiting, giới hạn số marker, kiểm soát admission; cân nhắc bộ lọc tiền kiểm nếu dữ liệu phù hợp.
- TTL khác nhau cần cấu hình **theo trạng thái** bằng provider/chính sách tùy biến hoặc tách cache; annotation `@Cacheable` đơn lẻ không tự phân biệt hai TTL.

## Ghi nhớ

**Negative caching lưu tạm kết luận “không có dữ liệu”, chứ không phải lưu sự vắng mặt của một entry cache.** Nó đặc biệt hữu ích khi nhiều request hỏi lại cùng key không tồn tại, giúp giảm độ trễ và tải nguồn. Thiết kế đúng phải phân biệt **MISS, FOUND, NOT_FOUND và ERROR**, dùng cache key đúng phạm vi, TTL âm có giới hạn, invalidation khi tạo/khôi phục dữ liệu và cơ chế xử lý request đồng thời. Caffeine, Redis và Spring Cache đều có thể triển khai kỹ thuật này, nhưng cần kiểm tra rõ khả năng lưu marker, chính sách TTL, eviction và nhất quán giữa các instance. Thành công phải được đo bằng **origin QPS, latency, dung lượng, tỷ lệ negative hit và thời gian dữ liệu mới có thể được nhìn thấy**; một tỷ lệ hit cao không bù được việc trả kết quả “không tồn tại” khi resource thực sự đã có.
