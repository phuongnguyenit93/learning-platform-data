# Tác động của việc quét một lần qua tập dữ liệu lớn

## 1. Một lượt đọc nhiều dữ liệu có thể làm cache chậm hơn

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải lên nguồn dữ liệu chuẩn, nhưng dung lượng cache hữu hạn. Khi bộ nhớ đã đầy, hệ thống phải quyết định **mục nào được giữ lại** và **mục nào bị loại bỏ (eviction)** để nhường chỗ cho dữ liệu mới.

Hãy hình dung API tra cứu sản phẩm có 300 sản phẩm thường xuyên được xem. Caffeine hoặc Redis đang giữ những bản sao đó, nên yêu cầu thông thường có tỷ lệ **cache hit** cao. Một tác vụ xuất báo cáo bắt đầu đọc **20.000 sản phẩm khác nhau**, mỗi sản phẩm chỉ cần **một lần**. Nếu mọi dữ liệu đọc được đều đưa vào cùng cache, luồng xuất báo cáo có thể đẩy các sản phẩm được đọc thường xuyên ra khỏi bộ nhớ. Sau khi tác vụ kết thúc, người dùng quay lại xem sản phẩm quen thuộc nhưng gặp cache miss và phải đợi đọc database.

Hiện tượng này thường gọi là **cache pollution** do **one-time scan** hoặc **sequential scan**: tập dữ liệu chỉ xuất hiện thoáng qua chiếm chỗ của **working set** hữu ích. Tác vụ quét có thể phục vụ đúng chức năng, nhưng chính sách cache đã cho phép một loại tải ít có giá trị tái sử dụng làm giảm hiệu quả của tải thường xuyên.

> **Ý chính:** Truy cập một lần qua tập dữ liệu lớn là bài toán **dung lượng và chọn mục được giữ**, không đơn thuần là bài toán TTL. Tăng cache hoặc giảm TTL có thể thay đổi triệu chứng; cần hiểu tính tái sử dụng trước khi quyết định.

Trong bài này, **quét một lần** nghĩa là ứng dụng đọc nhiều key khác nhau với xác suất đọc lại thấp trong khoảng thời gian cache còn giữ chúng. Đây là kiểu truy cập của tác vụ export, quét toàn bộ catalog, đồng bộ định kỳ, kiểm kê hoặc một lượt phân tích. Nó không có nghĩa lệnh **SCAN** của Redis, vốn là lệnh duyệt keyspace với mục đích và cơ chế riêng.

## 2. Ba khái niệm cần tách bạch: working set, admission và eviction

### Working set: dữ liệu thực sự cần giữ nóng

**Working set** là tập dữ liệu được truy cập đủ thường xuyên trong một cửa sổ thời gian để việc giữ bản sao đem lại lợi ích. Tập này không nhất thiết gồm các key mới nhất. Một sản phẩm được đọc 1.000 lần mỗi phút có thể xứng đáng được giữ hơn 1.000 sản phẩm chỉ xuất hiện một lần.

Có thể chia một trace truy cập thành hai nhóm:

- **Hot keys:** key được tái sử dụng nhiều lần khi còn có khả năng nằm trong cache.
- **Cold hoặc one-hit keys:** key chỉ được đọc một lần hoặc hầu như không được đọc lại trước khi hết hạn.

Đây là cách phân nhóm theo hành vi, không phải thuộc tính vĩnh viễn. Một key từng lạnh có thể trở nên nóng sau khi được quảng bá; một key từng rất nóng có thể hết giá trị theo thời gian.

### Admission: có nên nhận một mục mới vào cache?

**Admission policy** quyết định có nên cho mục vừa tải từ nguồn chuẩn chiếm dung lượng cache hay không, đặc biệt khi phải so sánh với một mục đã nằm trong cache. Với cache-aside đơn giản, ứng dụng thường nạp mọi cache miss vào cache; do đó một lượt quét có thể đưa hàng nghìn key chỉ dùng một lần vào bộ nhớ.

Một chính sách có khả năng **từ chối admission** có thể giữ mục cũ có giá trị hơn. Tuy nhiên việc từ chối lưu cache **không loại bỏ truy vấn nguồn ban đầu**: dữ liệu được yêu cầu vẫn phải lấy từ nguồn chuẩn và trả cho bên gọi.

### Eviction: phải loại mục nào khi bộ nhớ không đủ?

**Eviction policy** chọn mục bị loại khi cần nhường dung lượng. Cơ chế này khác với **expiration**: TTL hết hạn theo thời gian, còn eviction có thể loại mục **trước khi TTL kết thúc** do áp lực dung lượng.

| Cơ chế | Quyết định | Liên hệ với one-time scan |
| --- | --- | --- |
| Cache key | Bản sao nào được coi là cùng dữ liệu? | Quét có thể tạo rất nhiều key khác nhau theo ID, bộ lọc hoặc trang |
| Admission | Mục vừa đọc có đáng vào cache? | Tránh để mọi key chỉ đọc một lần chiếm chỗ |
| Eviction | Khi không đủ chỗ, mục nào phải rời cache? | Có thể loại nhầm key nóng để chứa key quét |
| TTL / expiration | Một bản sao được phép tồn tại trong bao lâu? | Quét có thể gây eviction trước TTL; TTL ngắn có thể giảm thời gian ô nhiễm nhưng tăng miss |
| Invalidation | Khi nguồn chuẩn đổi, bản sao nào không còn đúng? | Vẫn cần sau khi ghi; không giải quyết chuyện key lạnh đẩy key nóng |

Đặc biệt, **tỷ lệ hit cao trước khi quét** không bảo đảm cache đủ sức chịu một workload khác thường. Hiệu quả phụ thuộc phân bố truy cập theo thời gian và vào cách cache đối xử với key mới.

## 3. Từng bước: một lần quét phá vỡ cache LRU như thế nào?

**LRU (Least Recently Used)** thường ưu tiên giữ các mục được truy cập gần đây. Khi cache đầy, mục **ít được dùng gần đây nhất** sẽ rời cache. LRU có thể rất phù hợp cho nhiều mẫu truy cập thông thường, nhưng gặp khó khăn khi một lượng lớn key mới xuất hiện liên tiếp.

Giả sử cache chỉ chứa được **3 mục**, đã lưu A, B, C. Bảng dưới ghi thứ tự **ít dùng gần đây nhất → mới dùng gần đây nhất**. Không key nào hết hạn vì TTL trong ví dụ.

| Bước | Key đọc | Hit / miss | Cache sau thao tác | Mục bị loại |
| --- | --- | --- | --- | --- |
| Ban đầu | — | — | A, B, C | — |
| 1 | A | **HIT** | B, C, A | — |
| 2 | X1 | MISS | C, A, X1 | B |
| 3 | X2 | MISS | A, X1, X2 | C |
| 4 | X3 | MISS | X1, X2, X3 | A |
| 5 | A | **MISS** | X2, X3, A | X1 |

X1, X2 và X3 là ba mục trong tác vụ quét; mỗi mục chỉ xuất hiện một lần. Dù A vừa được dùng ở bước 1, sau ba lần nạp key mới nó bị đẩy khỏi cache. Bước 5 phải tải lại A từ nguồn chuẩn.

~~~mermaid
flowchart TD
    H["Working set nóng: A, B, C"] --> C["Cache LRU: 3 chỗ"]
    S["Lượt quét: X1 → X2 → X3 → ..."] --> C
    C --> E["Các key nóng bị eviction"]
    E --> M["Lượt đọc bình thường sau quét bị MISS"]
    M --> D["Tăng truy vấn DB / API nguồn"]
    D --> L["Độ trễ và khả năng quá tải tăng"]
~~~

Nếu cache dùng **LRU thuần**, mọi key mới đều được nhận vào và không có truy cập nóng nào chen giữa, một chuỗi ít nhất **C key mới phân biệt** sau trạng thái ban đầu có thể loại hết các mục trước đó khỏi cache sức chứa **C mục**. Trong thực tế, các lượt đọc nóng xen kẽ, TTL, admission policy và cách thuật toán xấp xỉ LRU sẽ làm kết quả thay đổi.

### Quét lớn hơn dung lượng: ví dụ thực tế hơn

Xét các giả định:

- Dung lượng: **1.000 key**, mỗi key có kích thước gần tương đương.
- Working set nóng: **300 key** đã nằm trong cache.
- Một lượt quét đọc **20.000 key riêng biệt**; các key này ít có cơ hội được đọc lại.
- Các lượt đọc quét nối tiếp và đều được nhận vào cache; trong khoảng quét không có lượt truy cập lại working set nóng.

Với LRU thuần, sau khoảng **1.000 lần nạp key quét mới**, các key nóng đã nằm trong cache trước đó có thể bị loại hết. Kết thúc quét, cache chủ yếu chứa **1.000 key cuối của tác vụ**. Nếu 300 key nóng tiếp tục được đọc lại, có thể phát sinh thêm tới **300 lượt miss để nạp lại working set** trong lượt đọc đầu, bên cạnh **20.000 lượt đọc nguồn cần thiết để thực hiện quét**.

Điểm quan trọng của phép so sánh: **bỏ qua cache cho lượt quét không khiến 20.000 bản ghi tự xuất hiện**. Tác vụ vẫn cần đọc nguồn chuẩn một lần cho mỗi dữ liệu cần xử lý. Lợi ích của bypass là **không làm mất các bản sao nóng**, qua đó tránh các lượt tải lại không cần thiết của traffic thường ngày.

## 4. Khi nào quét một lần gây hại nghiêm trọng?

Tác động không chỉ phụ thuộc tổng số bản ghi quét. Cần nhìn các tỷ lệ và tính chất truy cập sau:

| Yếu tố | Khi rủi ro cao | Giải thích |
| --- | --- | --- |
| Kích thước lượt quét so với cache | Số key riêng biệt được nạp lớn hơn nhiều dung lượng | Key mới có thể thay thế phần lớn cache hiện có |
| Tần suất tái sử dụng của dữ liệu quét | Gần như không đọc lại trong TTL | Mục mới chiếm chỗ nhưng không tạo hit tiếp theo |
| Thời gian và mật độ truy cập | Quét nhanh, nhiều key liên tục | Key nóng không có cơ hội được chạm lại để duy trì recency |
| Working set nóng so với ngân sách bộ nhớ | Bộ nhớ vừa đủ giữ hot keys | Một lượng nhỏ mục quét cũng có thể tạo eviction gây hại |
| Kích thước value | Một số value rất lớn | Cache tính theo số mục có thể bị ngốn phần lớn byte bởi vài entry |
| Chi phí miss | Đọc nguồn rất tốn thời gian hoặc giới hạn QPS | Eviction key nóng làm p95/p99 và tải nguồn tăng mạnh |
| Số instance / tầng cache | Mỗi node cùng chạy quét và cùng làm nóng cache | Có thể nhân bản nhiều dữ liệu quét và làm nghẽn tầng dùng chung |

### Reuse distance giúp giải thích LRU

**Reuse distance** của một key là số key *phân biệt* được truy cập từ lần dùng trước tới lần dùng sau của key đó. Với cache LRU lý tưởng chứa **C mục** và không xét TTL, nếu có ít nhất **C key khác** được truy cập giữa hai lần dùng của một key, key đó không thể còn nằm trong cache tại lần truy cập sau.

Ví dụ cache chứa 1.000 mục; một sản phẩm được đọc lại sau khi hệ thống đã tra 5.000 sản phẩm mới phân biệt. Reuse distance lớn hơn sức chứa khiến sản phẩm có khả năng bị loại dù trước đây nó rất phổ biến.

Mặt khác, nếu toàn bộ quét chỉ gồm 200 key và cache còn 5.000 vị trí trống, quét có thể không gây bất kỳ eviction nào. **Không phải cứ truy vấn nhiều bản ghi là cache pollution**: vấn đề là việc nhận bản sao có giá trị tái sử dụng thấp làm mất bản sao có giá trị cao hơn.

### Vấn đề tính theo byte, không chỉ đếm key

Dung lượng cache có thể giới hạn theo **số mục** hoặc **trọng số/kích thước**. Nếu một mục của tác vụ export chứa danh sách lớn 2 MiB, còn mục sản phẩm bình thường chỉ 2 KiB, việc coi cả hai là “một entry” có thể dẫn tới ngân sách bộ nhớ sai lệch nghiêm trọng.

Với cache hỗ trợ eviction theo trọng số, có thể ước lượng kích thước entry. Tuy nhiên trọng số do ứng dụng tính có thể chưa gồm overhead của object, key, cấu trúc nội bộ và serializer. Hãy đo dung lượng thực tế, áp giới hạn số mục/kích thước và tránh cache payload quá lớn không có khả năng dùng lại.

## 5. So sánh eviction policy dưới workload quét

Các thuật toán khác nhau chọn mục được giữ bằng tín hiệu khác nhau:

| Thuật toán / chính sách | Tín hiệu chính | Hành vi với quét một lần | Đánh đổi |
| --- | --- | --- | --- |
| **FIFO** | Thời điểm mục được đưa vào | Mục lâu nhất có thể bị loại dù đang được đọc nhiều | Đơn giản nhưng thiếu tín hiệu tái sử dụng |
| **LRU** | Mức độ mới được truy cập | Lượt quét dày có thể đẩy key nóng vì các key quét đều mới | Phù hợp locality theo thời gian; nhạy với scan |
| **LFU** | Tần suất được truy cập | Key nóng lâu dài có cơ hội tồn tại trước key một lần | Tần suất cũ có thể làm key từng nóng chiếm chỗ nếu không có aging |
| **LRU/LFU xấp xỉ** | Thống kê lấy mẫu hoặc bộ đếm gần đúng | Thường giảm overhead nhưng quyết định có thể khác LRU/LFU chính xác | Cần quan sát hành vi trên workload thực |
| **Window TinyLFU** | Cửa sổ recency + ước lượng frequency để xét admission | Thường hạn chế key chỉ đọc một lần lấn át tập key đã có giá trị | Cần thời gian “học” key mới; vẫn có eviction và tình huống không tối ưu |
| **Bypass/không admission cho bulk scan** | Ngữ nghĩa workload do ứng dụng xác định | Không đưa key quét vào cache nóng | Mất cơ hội hit nếu key quét được đọc lại; phải nhận diện đúng luồng |

### Vì sao LRU bị ảnh hưởng bởi scan?

LRU trả lời “mục nào được dùng **gần đây**?” chứ không trả lời “mục nào có khả năng được dùng **lặp lại**?”. Trong một lượt quét, X1, X2, X3 vừa được đọc đều trông “mới”, dù khả năng đọc lại rất thấp.

### LFU có chống quét tốt hơn không?

LFU sử dụng tần suất thay vì chỉ recency. Nếu A được đọc 500 lần và X1 vừa được đọc một lần, giữ A thường hợp lý hơn. Nhưng LFU không hoàn hảo: key từng nóng từ tuần trước có thể cản key mới đang trở nên phổ biến, trừ khi bộ đếm có cơ chế **aging/decay** theo thời gian. Với các thuật toán xấp xỉ, số lần truy cập ghi nhận cũng không nhất thiết bằng số lần đọc thật.

### Window TinyLFU của Caffeine

Khi cấu hình giới hạn kích thước, **Caffeine** sử dụng chính sách eviction dựa trên **Window TinyLFU**: một phần không gian phản ứng với truy cập gần đây, còn cơ chế ước lượng tần suất giúp quyết định ứng viên nào xứng đáng ở vùng lưu lâu hơn.

Tư tưởng có thể diễn đạt đơn giản:

1. Mục mới có cơ hội được lưu trong một **cửa sổ** dành cho các mục mới truy cập.
2. Khi phải nhường chỗ, thuật toán cân nhắc ứng viên mới với mục ở vùng chính theo tín hiệu tần suất sử dụng gần đây.
3. Nhiều mục chỉ được đọc một lần có thể không đủ giá trị để thay thế các mục được tái sử dụng thường xuyên.

Chính sách này thường có **scan resistance** tốt hơn LRU thuần, nhưng không có nghĩa mọi key nóng sẽ được giữ vô điều kiện. Mục quét vẫn có thể vào cửa sổ ngắn hạn, key mới thật sự có giá trị vẫn cần được học, và kết quả phụ thuộc kích thước cache, biến động tải và phân bố request.

**Lưu ý kiến trúc:** admission policy và eviction policy có thể được phối hợp; không nên mặc định mọi cache có tên “LRU” hay “LFU” đều thực thi thuật toán chính xác, hoặc mặc định backend hỗ trợ từ chối admission ở cùng mức như Caffeine.

## 6. Những biện pháp bảo vệ working set nóng

### 6.1. Không đưa dữ liệu quét một lần vào cache phục vụ người dùng

Nếu hệ thống **biết trước** một endpoint làm việc trên dữ liệu hàng loạt và không có ý định tái sử dụng các bản sao đó, lựa chọn rõ ràng là **đọc trực tiếp nguồn chuẩn** hoặc một nguồn chuyên cho phân tích, thay vì đi qua cùng hàm cache-aside dùng cho API tương tác.

~~~mermaid
flowchart LR
    I["API tương tác"] --> C["Cache sản phẩm nóng"]
    C -->|"miss"| D["Nguồn dữ liệu chuẩn"]
    E["Export / batch scan"] -->|"stream hoặc đọc theo batch; không populate cache nóng"| D
~~~

**Bypass cần áp dụng cả việc đọc và thao tác nạp cache của luồng bulk.** Nếu export liên tục gọi một phương thức được chú thích **@Cacheable**, việc không chủ động “warm cache” trong code export chưa đủ: các cache miss của phương thức đó vẫn có thể tự nạp dữ liệu vào cache.

Cần xác định lý do quét. Một tác vụ xuất toàn bộ dữ liệu nên dùng stream/cursor hoặc đọc phân trang có kiểm soát, thay vì tải hết kết quả vào heap; tránh giữ transaction quá lâu và hạn chế QPS để không đẩy tải trực tiếp lên nguồn chuẩn quá mạnh.

### 6.2. Tách cache cho kiểu truy cập khác nhau

Nếu dữ liệu quét có thể được dùng lại trong một thời gian ngắn nhưng ít giá trị với API nóng, có thể tạo:

- **Cache tương tác:** dung lượng dành cho key được người dùng truy cập lặp lại, TTL và eviction theo độ mới phù hợp.
- **Cache phân tích/batch:** ngân sách riêng, TTL ngắn hoặc hạn mức entry nhỏ, tránh chiếm chỗ của cache tương tác.

Hai Caffeine cache với **maximumSize/maximumWeight riêng** có thể giảm việc cạnh tranh số vị trí trong từng cache, dù chúng vẫn dùng chung heap JVM. Hai tên cache Spring hoặc hai tiền tố Redis **không tự tạo hạn mức bộ nhớ riêng** nếu cùng một Redis instance và cùng chính sách maxmemory; cần tách instance/tài nguyên hoặc thiết kế quota thực sự nếu muốn cách ly ngân sách ở hạ tầng.

### 6.3. Chọn chính sách admission/eviction phù hợp

Khi dữ liệu được truy cập qua cùng API mà không thể phân biệt rõ scan ở tầng nghiệp vụ, một chính sách có khả năng hạn chế **one-hit wonders** như Window TinyLFU có thể hữu ích. Với Redis, cân nhắc chính sách **LFU** khi dữ liệu có độ lệch tần suất truy cập lớn.

Tuy nhiên, **LFU khi eviction** không giống **bỏ qua admission trước khi ghi**: key quét vẫn có thể được ghi vào Redis rồi bị loại khi thiếu chỗ. Nếu workload bulk được xác định rõ, bypass thường trực tiếp và dễ giải thích hơn.

### 6.4. Giảm tính “đồng loạt” và kiểm soát tải nguồn

Nếu nhiều batch worker cùng thực hiện một lượt quét, có thể giảm tác động bằng cách:

1. Giới hạn số worker và tốc độ truy vấn nguồn.
2. Chia lô theo kích thước vừa đủ; tránh đồng thời nạp hàng loạt key chưa có trong cache.
3. Áp admission riêng hoặc bypass cho những kết quả ít tái sử dụng.
4. Đo các đợt miss của traffic tương tác trong và sau quét, không chỉ đo thời gian hoàn tất batch.

**TTL jitter** có thể giảm việc nhiều mục hết hạn cùng lúc, nhưng không ngăn các key quét *mới* được nạp làm eviction key nóng. **Single-flight** giúp chống nhiều request cùng nạp một key nóng, nhưng cũng không tự giải quyết tình huống 20.000 key khác nhau chiếm cache.

## 7. Áp dụng với Caffeine: giới hạn dung lượng và theo dõi eviction

Một cache cục bộ trong Java có thể tạo bằng Caffeine:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductDto> interactiveCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();
~~~

**maximumSize(10_000)** giới hạn kích thước danh nghĩa theo số entry; chính sách eviction của Caffeine sẽ xử lý việc duy trì giới hạn. Đây không phải giới hạn chính xác theo byte và kích thước ước lượng có thể dao động ngắn hạn do hoạt động bảo trì nội bộ. **expireAfterWrite** giới hạn tuổi kể từ lần nạp/ghi; nó không bảo đảm mục không bị loại sớm hơn do áp lực dung lượng.

Với chính sách có trọng số, có thể dùng **maximumWeight** và **weigher** thay cho giới hạn đơn thuần theo entry. Ví dụ, nếu value là byte array:

~~~java
Cache<String, byte[]> payloadCache = Caffeine.newBuilder()
        .maximumWeight(100L * 1024 * 1024)
        .weigher((String key, byte[] value) -> value.length)
        .recordStats()
        .build();
~~~

Ví dụ đặt ngân sách **100 MiB cho tổng trọng số payload do weigher báo**; không phải cam kết heap JVM chỉ tốn đúng 100 MiB. Weigher cần ổn định theo giá trị được lưu; nếu sửa byte array tại chỗ sau khi cache đã cân, trọng số sẽ không tự được tính lại như một lần ghi mới. Để tránh lỗi logic và đo lường, nên cache giá trị bất biến hoặc thay entry bằng một lần put có quản lý.

### Chỉ số cần lấy từ Caffeine

~~~java
var stats = interactiveCache.stats();
double hitRate = stats.hitRate();
long evictions = stats.evictionCount();
long estimatedEntries = interactiveCache.estimatedSize();
~~~

Để nhìn rõ tác động của scan, đo **chênh lệch các bộ đếm** trong một cửa sổ xác định, phân tách lượt gọi tương tác và batch nếu có thể. Con số eviction lớn không phải lúc nào cũng xấu; điều đáng lo là **eviction làm mất các mục có tần suất tái sử dụng cao**, khiến miss và tải nguồn của API thường tăng.

Một ứng dụng có nhiều JVM sẽ có nhiều Caffeine cache riêng. Khi quét chạy trên tất cả instance, ngân sách bộ nhớ bị tiêu thụ và working set có thể bị thay đổi **ở từng JVM**. Bản sao ở các instance cũng có thể có tuổi TTL khác nhau, vì vậy phải xem metric theo node, không chỉ tổng cụm.

## 8. Áp dụng với Redis: chính sách bộ nhớ ảnh hưởng toàn instance

Redis thường đóng vai trò cache chia sẻ qua nhiều instance. Khi dùng làm cache có giới hạn bộ nhớ, cần xác định **maxmemory** và **maxmemory-policy**. Ví dụ cấu hình minh họa **cho một Redis chuyên dùng làm cache**:

~~~text
maxmemory 512mb
maxmemory-policy allkeys-lfu
~~~

Các tùy chọn quen thuộc:

| Chính sách | Những key có thể bị loại | Điều cần biết khi gặp scan |
| --- | --- | --- |
| **allkeys-lru** | Các key trong dataset | LRU **xấp xỉ**, key quét gần đây vẫn có khả năng thay thế key hữu ích |
| **allkeys-lfu** | Các key trong dataset | LFU **xấp xỉ**, thường thuận lợi hơn khi key nóng có tần suất cao và key quét chỉ xuất hiện một lần |
| **volatile-lru** | Chỉ key có TTL | Key không TTL không thuộc tập ứng viên; có thể không đủ key để giải phóng bộ nhớ |
| **volatile-lfu** | Chỉ key có TTL | Phụ thuộc việc key nào được gắn TTL; không bảo vệ toàn bộ bộ nhớ nếu có nhiều key không TTL |
| **volatile-ttl** | Chỉ key có TTL | Ưu tiên key có thời hạn còn lại gần hơn, không trực tiếp xét tần suất |
| **allkeys-random** | Các key trong dataset | Loại ngẫu nhiên, không bảo vệ working set nóng |
| **noeviction** | Không chủ động eviction theo chính sách này | Khi chạm giới hạn, các lệnh cần tăng bộ nhớ có thể bị lỗi thay vì loại key |

**Lưu ý:** LFU và LRU của Redis được triển khai theo cơ chế ước lượng/lấy mẫu, không phải cấu trúc LRU/LFU chính xác cho mọi key. Redis LFU có cơ chế suy giảm thông tin tần suất theo thời gian; hiệu quả phụ thuộc cách truy cập, giới hạn bộ nhớ và cấu hình.

Nếu Redis đang lưu cả session, queue hoặc trạng thái có thẩm quyền, **không được tùy tiện bật eviction cho mọi key** vì key quan trọng có thể bị loại. Cache và dữ liệu cần độ bền khác nhau nên được cô lập về ngân sách/tài nguyên và chính sách phù hợp. Trong Redis Cluster, việc quản lý bộ nhớ/eviction cần được hiểu theo node/shard; không thể giả định một giá trị maxmemory cho mỗi node tương đương ngân sách chính xác của cả cụm.

### Xem tác động qua metric Redis

Các nhóm số liệu hữu ích có thể lấy bằng lệnh quản trị đọc:

~~~redis
INFO memory
INFO stats
INFO commandstats
~~~

Quan sát **used_memory**, **maxmemory**, **evicted_keys**, **expired_keys**, **keyspace_hits**, **keyspace_misses**, latency và số lệnh GET/SET trong cùng cửa sổ. **evicted_keys** khác **expired_keys**: eviction do áp lực dung lượng không phải hết TTL thông thường. Bộ đếm Redis thường tích lũy, nên lấy chênh lệch giữa hai mốc, và đo theo node nếu dùng cluster.

Không dựa riêng vào hit rate báo bởi Redis để quyết định: tỷ lệ đó có thể phản ánh nhiều loại key và nhiều ứng dụng, không tách được lưu lượng bulk với API người dùng. Cần bổ sung metric ở tầng dịch vụ cho các endpoint quan trọng và phân nhóm theo workload.

## 9. Spring Cache: đừng để endpoint export vô tình làm nóng cache tương tác

Spring Cache cung cấp trừu tượng **@Cacheable**, nhưng thao tác này không hiểu rằng một lượt gọi đang thuộc tác vụ export và sẽ không được truy cập lại. Nếu export gọi hàng nghìn lần một phương thức **@Cacheable** cho từng sản phẩm, cache provider có thể nhận hàng nghìn key mới.

Ví dụ về sự khác biệt giữa hai đường đọc:

~~~java
@Service
public class ProductReader {
    private final ProductRepository repository;

    public ProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    // Đường đọc tương tác: key có khả năng được nhiều request tái sử dụng.
    @Cacheable(
        cacheNames = "interactiveProduct",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductDto getForDetail(String tenantId, long productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
                .map(ProductDto::from)
                .orElse(null);
    }

    // Đường export: không đi qua @Cacheable trên từng sản phẩm.
    @Transactional(readOnly = true)
    public void exportTenant(String tenantId, Consumer<ProductDto> sink) {
        try (Stream<Product> rows = repository.streamForTenant(tenantId)) {
            rows.map(ProductDto::from).forEach(sink);
        }
    }
}
~~~

Đây là phác thảo kiến trúc Java/Spring: repository cần khai báo phương thức stream tương ứng, import các kiểu và bảo đảm vòng đời kết nối/giao dịch, phân trang hoặc cursor đúng với database thực tế. **@Transactional(readOnly = true)** không tự bảo đảm việc giữ một transaction dài khi export rất lớn là tối ưu; với workload dài, cần cân nhắc batch, giới hạn thời gian và phương án truy cập dữ liệu riêng.

Điểm cần giữ là **endpoint export có đường đọc rõ ràng, không vô tình đi qua cache tương tác cho từng key chỉ đọc một lần**. Nếu API đọc sản phẩm được sử dụng bởi cả hai luồng, có thể tách phương thức truy vấn nguồn khỏi phương thức có cache, hoặc tạo hai cache có chính sách khác nhau.

**Không nên giả định việc đổi tên cache trong annotation sẽ cách ly bộ nhớ Redis.** Nếu hai cache name dùng chung một Redis instance với cùng giới hạn maxmemory, luồng export vẫn có thể làm eviction key tương tác trừ khi dữ liệu export không được lưu hoặc ngân sách thật sự được cô lập.

### Nếu chỉ có một endpoint chung thì sao?

Khi không biết request nào sẽ được tái sử dụng, cân nhắc chính sách admission của backend, giới hạn cache theo dung lượng, TTL phù hợp và theo dõi trace. Một số nội dung có thể cache theo trang hoặc theo truy vấn tổng hợp, nhưng cần xem tính ổn định của bộ lọc và số biến thể key; tạo key cho mọi tổ hợp filter có thể làm cache phình to nhanh hơn lợi ích.

Luồng cache-aside vẫn phải tuân thủ **invalidation sau cập nhật nguồn chuẩn**. Chọn admission/eviction đúng chỉ giúp phân bổ dung lượng; nó không bảo đảm giá trị cache là phiên bản mới nhất.

## 10. Tăng dung lượng cache có giải quyết được vấn đề?

Giả sử có **H key nóng** và **S key quét riêng biệt** cùng được nạp, mỗi key có trọng số trung bình **w**. Để **giữ đồng thời tất cả** trong một cache không có eviction, dung lượng tối thiểu theo payload đơn giản là:

\[
C_{\text{required}} \ge (H+S)\times w
\]

Với **H = 300**, **S = 20.000**, **w = 2 KiB**, tổng payload lý tưởng khoảng **39,6 MiB**; overhead của cache, key, serializer và bộ nhớ runtime chưa được tính.

Nhưng nếu 20.000 key quét chỉ được dùng một lần, tăng dung lượng để giữ tất cả tới khi TTL hết hạn có thể không đem lại hit đáng kể. Hệ thống sẽ tiêu tốn bộ nhớ và chi phí vận hành để lưu dữ liệu không được tái sử dụng.

Thay vì hỏi “cần cache chứa bao nhiêu bản ghi của mọi request?”, hãy đo:

1. **Working set nóng thực tế** lớn bao nhiêu theo key, theo byte và theo cửa sổ thời gian?
2. **Reuse distance** và tần suất truy cập lặp lại của key như thế nào?
3. **Bao nhiêu phần trăm key chỉ được đọc một lần** trước khi bị eviction hoặc expiration?
4. **Miss do scan** có chiếm dung lượng đáng kể, và bao nhiêu miss sau scan đến từ key nóng bị đẩy ra?
5. Thêm bộ nhớ có **giảm tải nguồn và độ trễ người dùng** đủ để bù chi phí không?

Nếu working set tự nó lớn hơn ngân sách, tăng dung lượng có thể hợp lý. Nếu vấn đề là một lượt quét cực lớn không tái sử dụng, **bypass, admission hoặc tách nguồn tải** thường giải quyết đúng mục tiêu hơn.

## 11. Phân biệt scan pollution với các vấn đề khác

Các hiện tượng sau đều tạo cache miss, nhưng cơ chế khắc phục khác nhau:

| Hiện tượng | Dấu hiệu | Giải pháp cần xem xét |
| --- | --- | --- |
| **Scan pollution** | Nhiều key mới chỉ đọc một lần; eviction tăng; hit của traffic nóng giảm sau batch | Bypass, admission chống scan, tách pool |
| **Cache stampede** | Nhiều request cùng miss **một key**; có lượt tải trùng cùng dữ liệu | Single-flight, loader đồng bộ, refresh-ahead, khóa phù hợp |
| **Hết hạn đồng loạt** | Nhiều key hết TTL gần cùng mốc; miss tăng theo chu kỳ | TTL jitter, điều phối refresh, phân nhóm TTL |
| **Working set lớn hơn cache** | Hit rate thấp ổn định cả khi không có batch; các key đều có lượt dùng lại | Tăng dung lượng có chọn lọc, phân vùng hoặc tối ưu key |
| **Key cardinality quá cao** | Mỗi biến thể locale/filter/page/user sinh một key ít tái sử dụng | Chuẩn hóa key, cân nhắc nơi cache, giảm biến thể không cần thiết |
| **Cache invalidation thường xuyên** | Key bị xóa ngay sau mỗi lần cập nhật; ít cơ hội hit | Xem lại tính phù hợp của đối tượng cache, TTL và đường ghi |
| **Eviction do value quá lớn** | Tổng số key thấp nhưng bộ nhớ vẫn đầy | Dùng maximumWeight, hạn chế kích thước value, tránh cache kết quả lớn |

Ví dụ, hai nghìn request đồng thời đọc **cùng sản phẩm 42** là vấn đề miss trùng của một key; một request đọc **hai nghìn sản phẩm khác nhau** là vấn đề chiếm dung lượng hoặc tải nguồn theo tập key. Hai trường hợp có thể cùng xuất hiện, nhưng chỉ thêm single-flight cho key 42 sẽ không chặn việc hai nghìn key quét làm eviction.

## 12. Bài thực hành kiểm chứng scan resistance

Mục tiêu của thực hành là **đo xem lượt quét ảnh hưởng tới các key nóng như thế nào**, thay vì chỉ xem tổng hit rate sau khi chạy. Có thể thực hiện với Caffeine trong JVM và lặp lại với Redis cache ở môi trường thử nghiệm.

### 12.1. Thiết kế workload

Giả định để thực hành:

- Cache chứa tối đa **1.000 key** có kích thước tương đương.
- **300 hot keys** được truy cập lặp lại theo phân bố lệch: một số key có tần suất cao hơn các key còn lại.
- Một **scan** đọc **10.000 cold keys** phân biệt, mỗi key chỉ đọc một lần.
- TTL đủ dài để không hết hạn trong thời gian thử; cố định dữ liệu nguồn và giới hạn tổng số request để so sánh.

Chạy ba giai đoạn:

1. **Warm-up:** truy cập các hot keys đủ để tạo working set ổn định; đo hit rate, eviction và tải nguồn ban đầu.
2. **Scan:** giữ một lượng traffic tương tác có kiểm soát, đồng thời đọc lần lượt 10.000 cold keys; đo sự thay đổi cache trong khi quét.
3. **Recovery:** dừng scan nhưng tiếp tục traffic tương tác; đo số lượt miss cần để nạp lại hot keys và khoảng thời gian tới khi hit rate phục hồi.

### 12.2. Ba cấu hình so sánh

| Kịch bản | Cách cache hoạt động | Giả thuyết kiểm tra |
| --- | --- | --- |
| **A — LRU thuần trong mô phỏng** | Mọi miss được nhận; loại theo recency | Hot keys dễ bị đẩy ra khi chuỗi cold keys đủ dài |
| **B — Caffeine có maximumSize** | Window TinyLFU hỗ trợ quyết định admission/eviction | Có thể giữ hot keys tốt hơn khi cold keys chỉ đọc một lần |
| **C — Bypass scan** | Chỉ traffic tương tác được populate cache | Hạn chế eviction của hot keys do batch, nhưng scan vẫn phải đọc nguồn |

Không nên coi B luôn thắng trong mọi điều kiện: hệ thống Caffeine vẫn có chi phí nạp và cập nhật metadata, còn pattern truy cập hoặc kích thước cửa sổ có thể làm kết quả thay đổi. Mục tiêu là **đo hành vi cụ thể**, không xác nhận trước một kết luận.

### 12.3. Metric và tiêu chí đánh giá

| Metric | Trong lúc quét | Sau khi quét |
| --- | --- | --- |
| Hit rate **riêng của API tương tác** | Có giảm khi cold keys đi qua cache không? | Phục hồi nhanh hay chậm? |
| Miss của hot keys | Bao nhiêu mục từng hit chuyển sang miss? | Bao nhiêu lần phải nạp lại? |
| Eviction count/weight | Có tăng theo số key quét? | Có tiếp tục churn khi hot keys được tái nạp? |
| DB/API nguồn QPS | Lượt quét tạo tải cần thiết và tải phát sinh ra sao? | Tải dư do cache bị ô nhiễm còn lại bao nhiêu? |
| p95/p99 của API người dùng | Có spike khi cache miss nhiều hơn? | Người dùng còn chịu độ trễ cao không? |
| Bộ nhớ cache và kích thước working set | Cold keys chiếm tỷ lệ dung lượng nào? | Hot keys quay về chiếm chỗ ở tốc độ nào? |

**Không gộp tất cả request thành một hit rate duy nhất.** Nếu batch đọc 10.000 cold keys và không có lần lặp, tổng hit rate chắc chắn giảm trong giai đoạn scan, ngay cả khi hot keys vẫn được giữ hoàn toàn. Chỉ số chính để kết luận cache pollution là **hệ quả lên traffic cần giữ nóng**: hot key miss, eviction và độ trễ phục hồi.

Một chỉ số tự thiết kế để phân tích thêm là:

\[
\text{Hot retention ratio} =
\frac{\text{số hot keys còn tồn tại ngay sau scan}}
{\text{số hot keys trước scan}}
\]

Chỉ số này chỉ có ý nghĩa khi tập hot keys được xác định trước và phép kiểm tra tồn tại không vô tình làm thay đổi thứ tự truy cập/recency của cache. Nếu cache API không hỗ trợ kiểm tra không ảnh hưởng chính sách, có thể sử dụng sự kiện eviction hoặc đo miss trong lần đọc phục hồi theo một trình tự đã cố định.

### 12.4. Kết quả kỳ vọng và diễn giải

Nếu workload đúng là **một lượt scan không có tái sử dụng**, bypass thường giúp giữ hot keys và tránh tải lại sau scan. Nếu dữ liệu scan thực ra được đọc lặp lại trong thời gian ngắn, bypass có thể làm mất hit hữu ích; khi ấy cache riêng cho batch hoặc chính sách admission khác có thể tốt hơn.

Nếu thay LRU bằng LFU/Window TinyLFU mà thấy số eviction giảm nhưng **p99 không cải thiện**, hãy xem việc miss có thật sự nằm trên đường đáp ứng người dùng hay không, hoặc nguồn chuẩn có đang nghẽn vì chính lượt quét dù không cache. Cache chỉ tác động tới truy cập lặp; nó không tự giảm chi phí phải đọc mỗi bản ghi mới lần đầu.

## 13. Chú ý tính đúng đắn và vận hành khi thay đổi chính sách

Trong hệ thống phân tán, việc thay đổi eviction hay admission cần giữ đúng các cam kết dữ liệu:

- **Nguồn dữ liệu chuẩn:** cache là bản sao. Nếu mục bị eviction, hệ thống phải có đường tải lại dữ liệu hợp lệ; không được đặt dữ liệu không thể khôi phục vào cache có thể bị loại tự do.
- **TTL và invalidation:** giữ key nóng lâu hơn không có nghĩa được giữ phiên bản cũ sau khi dữ liệu chuẩn thay đổi. Vẫn cần invalidation sau commit hoặc kiểm tra phiên bản/độ mới theo yêu cầu.
- **Cache đa tầng:** bypass Caffeine nhưng vẫn ghi vào Redis có thể làm ô nhiễm Redis L2. Muốn bảo vệ cả hai tầng, phải kiểm tra đường đọc/ghi của từng tầng; ngược lại có thể cố ý chỉ dùng L2 cho một loại dữ liệu nếu đã đo lợi ích.
- **Tenant và quyền truy cập:** việc gom key hoặc dùng chung cache để tăng hit rate không được xóa chiều phân biệt tenant, user, locale, phiên bản hay quyền nếu chúng làm kết quả khác nhau.
- **Kiểm soát lỗi:** khi cache bị eviction hàng loạt và nguồn chuẩn phải gánh tải, timeout, circuit breaker và giới hạn concurrency có thể ngăn lan truyền sự cố; các biện pháp này không thay thế chọn chính sách cache phù hợp.
- **Định tuyến traffic batch:** tách riêng pool hoặc cơ sở dữ liệu đọc nếu hệ thống có khả năng, nhưng phải biết độ mới của replica và hiệu lực giao dịch. Đừng mặc định chuyển batch sang một replica là không có chi phí.

Đối với Spring Cache, cần xác minh cache manager, TTL, chính sách eviction và tên cache thực sự đang được sử dụng. Với Redis, **maxmemory** và policy gắn với cấp tài nguyên; với Caffeine, **maximumSize/maximumWeight** gắn với cache tại từng JVM. Việc thay đổi tên cache hoặc thêm annotation không tự phân bổ lại bộ nhớ vật lý.

## 14. Tình huống thiết kế: export toàn bộ catalog vào giờ cao điểm

Một hệ thống bán hàng chạy **6 instance Spring Boot** với Caffeine L1 và Redis L2. API xem sản phẩm đọc nhiều, trong khi tác vụ export hằng ngày đọc mọi bản ghi sản phẩm một lần. Cụm có **4.000 hot keys** và tác vụ export đọc **120.000 cold keys**.

**Triệu chứng:** trong và sau export, hit rate của API sản phẩm giảm; Redis báo eviction tăng, Caffeine các node phát sinh nhiều lượt tải mới, DB QPS tăng và độ trễ p99 của API tăng dù lưu lượng người dùng gần như không đổi.

Quy trình điều tra và sửa:

1. **Khoanh vùng:** phân tách metric giữa API tương tác và tác vụ export, kiểm tra thời điểm bắt đầu export có trùng với biến động eviction/miss không.
2. **Kiểm tra tuyến cache:** xác định export có gọi cùng phương thức **@Cacheable** mà API dùng hay không; kiểm tra cả Caffeine và Redis, vì bỏ qua L1 chưa chắc bỏ qua L2.
3. **Đo độ tái sử dụng:** xác nhận cold keys của export có được truy cập lại trong TTL không. Nếu chỉ đọc một lần, cache những kết quả này có giá trị rất thấp.
4. **Đổi đường export:** dùng đọc theo batch hoặc stream trực tiếp nguồn phù hợp, kiểm soát concurrency/QPS và tránh populate cache tương tác.
5. **Kiểm tra policy cho phần traffic không phân loại được:** cân nhắc Window TinyLFU/Redis LFU và kích thước cache theo working set nóng thay vì tổng số bản ghi.
6. **Chạy lại cùng workload:** so sánh hot-key miss sau export, evictions, DB QPS, p95/p99 API và thời gian export. Đánh giá cả tổng tải nguồn, không chỉ hit rate.
7. **Đảm bảo đúng dữ liệu:** đọc sau cập nhật vẫn phải được invalidation theo nguồn chuẩn. Bypass không được bỏ kiểm tra quyền, tenant hoặc điều kiện nhất quán của export.

**Kết quả mong muốn:** dữ liệu quét vẫn được xử lý đầy đủ, trong khi cache giữ được những mục có giá trị tái sử dụng cao và API người dùng ít bị ảnh hưởng. Mức cải thiện thực tế cần được chứng minh bằng trace và metric; không thể suy ra một tỷ lệ tăng hit cố định chỉ từ kích thước batch.

## 15. Bộ câu hỏi tự kiểm tra

1. Một cache LRU chứa 500 key, sau đó nhận 2.000 key riêng biệt chưa từng thấy. Nếu không có lần truy cập xen giữa, điều gì xảy ra với các key đã nằm trong cache? TTL có ngăn được không?
2. Vì sao một lượt export trực tiếp từ database vẫn tạo tải nguồn, ngay cả khi dùng bypass để bảo vệ cache?
3. Nếu sau export, **tổng hit rate** giảm nhưng hit rate riêng API người dùng giữ nguyên, có thể khẳng định đã có cache pollution gây hại không?
4. Vì sao LFU hoặc Window TinyLFU thường chống quét tốt hơn LRU thuần? Những trường hợp nào vẫn khiến chúng gặp khó?
5. Tại sao tạo hai tên cache trong Spring Cache nhưng dùng chung một Redis instance **không** tự cách ly ngân sách bộ nhớ?
6. Dữ liệu quét gồm vài key rất lớn thay vì nhiều key nhỏ: giới hạn theo **maximumSize** có thể bỏ sót rủi ro nào?
7. Lượt truy cập theo batch đi qua **Caffeine L1 → Redis L2 → database**. Nếu chỉ bỏ nạp vào L1, tầng nào vẫn có thể bị ô nhiễm?
8. Hãy đề xuất metric để phân biệt cache stampede của một hot key, làn sóng TTL hết hạn và scan pollution của hàng nghìn cold keys.

## 16. Nguyên tắc cần mang vào vận hành

Một hợp đồng cache ngắn cho dữ liệu tương tác có thể ghi lại những quyết định chính:

~~~yaml
# Minh họa thiết kế, không phải cấu hình Spring/Redis chạy trực tiếp
cache: interactive-product
sourceOfTruth: product-service
expectedWorkingSet: hot-product-keys
scope: per-JVM-L1-and-shared-L2
keyDimensions: [schemaVersion, tenantId, productId, locale]
admission:
  interactiveReads: enabled
  oneTimeExportScan: bypass
capacity:
  caffeine: bounded-by-size-or-weight
  redis: dedicated-cache-budget-and-eviction-policy
expiration: data-specific-ttl
invalidation: after-source-commit
observability:
  - interactive-hit-rate
  - hot-key-misses-after-batch
  - evictions-per-minute
  - source-qps
  - request-p99
~~~

**Không phải mọi lần đọc đều xứng đáng để lại một bản sao.** Lượt quét một lần qua tập dữ liệu lớn có thể làm cache đầy những key khó được tái sử dụng, đẩy working set nóng ra khỏi bộ nhớ và khiến traffic thông thường phải truy vấn nguồn chuẩn trở lại. Lựa chọn **admission**, **eviction**, **ngân sách dung lượng** và **đường truy cập cho batch** quyết định mức độ ảnh hưởng này.

Trong thực hành **DATA_CACHING**, hãy dùng **Caffeine** và các chỉ số eviction/hit để quan sát working set trong JVM; xem **maxmemory-policy** và metric của **Redis** để hiểu phạm vi chia sẻ; kiểm tra **Spring Cache** có đang vô tình nạp kết quả của export hay không. Dù chọn chiến lược nào, mục tiêu cuối cùng vẫn là **giảm độ trễ và tải nguồn dữ liệu mà không hy sinh tính đúng đắn, độ mới và ngân sách bộ nhớ**.
