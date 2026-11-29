# Cache penetration, negative caching và bộ lọc thành viên

## 1. Vấn đề: truy vấn một khóa không tồn tại

Trong một hệ thống dùng Redis làm cache trước cơ sở dữ liệu, luồng đọc thông thường là **cache-aside**: ứng dụng tìm dữ liệu trong Redis, nếu không thấy thì truy vấn cơ sở dữ liệu (DB), sau đó lưu kết quả vào Redis để phục vụ lần đọc tiếp theo. Cách này hoạt động tốt với khóa có dữ liệu. Tuy nhiên, nếu một mã sản phẩm không tồn tại, cả Redis lẫn DB đều không có bản ghi tương ứng. Những lần yêu cầu kế tiếp lại tiếp tục đi tới DB.

Hiện tượng **cache penetration** xảy ra khi các yêu cầu dành cho dữ liệu không tồn tại xuyên qua lớp cache và liên tục chạm tới hệ thống lưu trữ phía sau. Nó có thể phát sinh tự nhiên từ liên kết cũ, ID nhập sai, bot quét ID, hoặc từ một đợt tấn công gửi nhiều khóa không hợp lệ. Tăng dung lượng Redis hay kéo dài TTL của các bản ghi *đang tồn tại* không giải quyết được các khóa *chưa từng có*.

Ví dụ: API `GET /products/p-999999` tìm một sản phẩm không có trong hệ thống. Nếu mỗi phút có 50.000 yêu cầu truy cập sản phẩm này thì, khi không cache kết quả vắng mặt, DB có thể nhận gần 50.000 lượt truy vấn mỗi phút dù kết quả luôn là “không tìm thấy”. Nếu các yêu cầu lần lượt dùng 50.000 ID ngẫu nhiên khác nhau, chỉ cache một ID không đủ bảo vệ DB.

Mục tiêu của bài học trong phần **Thiết kế bộ nhớ đệm** của module Redis là nhận diện hai kiểu truy vấn vắng mặt, lựa chọn **negative caching** hoặc **bộ lọc thành viên (membership filter)**, và kết hợp chúng với Redis, TTL, giới hạn lưu lượng cùng quy trình cập nhật dữ liệu. Các cơ chế này cũng cần xử lý chính xác lỗi DB, thay đổi dữ liệu và phân quyền truy cập.

### Phân biệt với các sự cố cache khác

| Hiện tượng | Đặc điểm | Biện pháp trọng tâm |
| --- | --- | --- |
| **Cache penetration** | Truy vấn lặp lại ID không tồn tại; Redis miss, DB trả không có bản ghi | Negative caching, kiểm tra đầu vào, bộ lọc thành viên, rate limit |
| **Cache breakdown / hot-key expiration** | Một khóa **có tồn tại**, rất nóng, hết hạn và nhiều request cùng truy vấn DB | Single-flight, mutex ngắn, gia hạn hoặc làm mới bất đồng bộ |
| **Cache stampede** | Nhiều request đồng thời cùng tái tạo dữ liệu sau cache miss | Gộp yêu cầu đồng thời, khóa tải lại, stale-while-revalidate khi phù hợp |
| **Cache avalanche** | Nhiều khóa cùng hết hạn hoặc Redis mất khả dụng, lưu lượng dồn xuống DB | TTL có jitter, phân tán thời gian làm mới, bảo vệ DB và dự phòng Redis |

Các hiện tượng có thể chồng lấn: một ID không tồn tại bị truy vấn đồng thời lần đầu có thể gây cả penetration và tải trùng lặp. Vì vậy negative caching giúp **các lần sau**, còn single-flight có thể giúp **đợt truy vấn đồng thời đầu tiên**.

## 2. Negative caching: cache cả kết quả “không tìm thấy”

**Negative caching** là lưu kết quả truy vấn vắng mặt với một giá trị đánh dấu (sentinel) và TTL ngắn. Nhờ đó, yêu cầu tiếp theo có cùng khóa không phải truy vấn lại DB ngay.

Ví dụ, trong Redis ta dành một namespace cho sản phẩm của tenant `t42`:

```redis
# Chỉ minh họa một khóa được DB xác nhận là không tồn tại.
SET cache:product:t42:p999 "__NOT_FOUND__" EX 45 NX
GET cache:product:t42:p999
# "__NOT_FOUND__"
TTL cache:product:t42:p999
```

`EX 45` đặt TTL 45 giây; `NX` chỉ tạo sentinel nếu khóa chưa tồn tại, giúp hạn chế thao tác ghi vắng mặt đè lên một kết quả dương tính đã được cache. Trong code, cần phân biệt ba trạng thái Redis:

| Kết quả `GET` | Ý nghĩa | Hành động |
| --- | --- | --- |
| Không có khóa (`nil`) | Cache miss, chưa biết dữ liệu có tồn tại hay không | Đi qua bộ lọc hoặc truy vấn DB |
| `__NOT_FOUND__` | DB đã xác nhận không tồn tại trong lần truy vấn trước | Trả kết quả không tìm thấy, chưa cần truy vấn DB |
| Dữ liệu sản phẩm được mã hóa | Positive cache hit | Giải mã và trả kết quả theo chính sách phân quyền |

**Không được dùng `nil` để biểu diễn đồng thời “cache miss” và “DB không có bản ghi”.** Cần sentinel riêng hoặc một cấu trúc biểu diễn kết quả có kiểu, ví dụ `{ "kind": "NOT_FOUND" }`. Sentinel không được trùng với dữ liệu hợp lệ. Một giá trị JSON `null` hợp lệ cũng cần được phân biệt với lỗi và cache miss.

### TTL và tính mới của dữ liệu

Negative cache luôn mang rủi ro một sản phẩm vừa được tạo mới vẫn bị trả về “không tìm thấy” cho tới khi sentinel hết hạn. Vì vậy:

- Chỉ ghi negative cache khi nguồn dữ liệu có thẩm quyền đã xác nhận **không tồn tại** (chẳng hạn DB trả không có bản ghi). Không ghi sentinel khi DB timeout, Redis lỗi, mạng đứt, hay hệ thống đang trả `5xx`.
- Dùng TTL ngắn theo nhu cầu nhất quán, ví dụ **30–60 giây** cho sản phẩm có thể được tạo bất kỳ lúc nào. Đây là cấu hình minh họa, không phải giá trị chuẩn cho mọi ứng dụng. Positive cache có thể dùng TTL dài hơn, ví dụ 5–15 phút.
- Thêm **jitter** nhỏ vào TTL nhằm giảm khả năng nhiều khóa hết hạn đồng thời. Ví dụ TTL âm tính ngẫu nhiên trong khoảng 30–60 giây.
- Khi tạo mới hoặc khôi phục sản phẩm, cần **xóa sentinel** của khóa tương ứng sau khi dữ liệu đã được ghi thành công; nếu đòi hỏi nhất quán chặt hơn, cần cơ chế điều phối ghi cache hoặc khóa theo phiên bản để tránh request cũ ghi lại sentinel sau khi xóa.
- Không cache nguyên nhân lỗi nhạy cảm: “không tồn tại”, “không được phép xem” và “DB lỗi” là ba kết quả khác nhau. Chỉ cache `404` khi ứng dụng thực sự kết luận nguồn dữ liệu không có bản ghi, đồng thời vẫn áp dụng kiểm tra quyền truy cập.

Negative caching phù hợp khi một số khóa sai bị lặp lại thường xuyên. Nếu bot gửi hàng triệu ID ngẫu nhiên không trùng nhau, mỗi request vẫn có thể đi tới DB trước khi được cache và Redis có thể tích lũy hàng triệu sentinel. Trường hợp đó cần thêm **lọc đầu vào, bộ lọc thành viên và rate limit**.

## 3. Bộ lọc thành viên: hỏi “ID này có thể tồn tại không?”

Bộ lọc thành viên là cấu trúc dữ liệu gọn nhẹ giúp trả lời câu hỏi một phần tử **có thể thuộc tập hợp** hay **chắc chắn không thuộc tập hợp**. Với Redis, ta thường gặp **Bloom filter** và **Cuckoo filter**.

Đặt bộ lọc giữa Redis cache và DB. Với bộ lọc Bloom được xây dựng, cập nhật và kiểm soát đúng cách:

- `mightContain(id) = false`: ID chắc chắn không có trong tập được bộ lọc đại diện; có thể bỏ qua DB.
- `mightContain(id) = true`: ID **có thể** tồn tại; vẫn phải kiểm tra cache/DB để có dữ liệu thực tế. Đây có thể là **false positive** (bộ lọc báo “có thể”, DB báo không tồn tại).

Bloom filter tiêu chuẩn **không tạo false negative do thuật toán** đối với một ID đã được thêm vào bộ lọc và chưa bị xử lý sai. Tuy nhiên, hệ thống thực có thể trả sai “không tồn tại” nếu thiếu dữ liệu khi dựng filter, thêm bản ghi vào DB mà chưa cập nhật filter, dùng sai namespace/thuật toán băm, hoặc chuyển filter giữa các phiên bản không đồng bộ. Vì vậy, chỉ dùng kết quả phủ định để chặn DB khi filter đã sẵn sàng và **đầy đủ** cho tập dữ liệu đang phục vụ. Nếu tính đầy đủ không được đảm bảo, phải cho truy vấn đi tiếp tới DB (*fail open*).

### Luồng đọc kết hợp

```mermaid
flowchart TD
    A["Request đọc theo ID"] --> B{"Đầu vào hợp lệ?"}
    B -- "Không" --> X["Trả lỗi đầu vào hoặc chặn theo chính sách"]
    B -- "Có" --> C{"Redis có cache?"}
    C -- "Dữ liệu" --> P["Trả dữ liệu sau kiểm tra quyền"]
    C -- "Sentinel âm tính" --> N["Trả không tìm thấy"]
    C -- "Cache miss / Redis lỗi" --> D{"Filter đã sẵn sàng và tin cậy?"}
    D -- "Có" --> E{"Filter: có thể tồn tại?"}
    E -- "Không" --> N
    E -- "Có" --> F["Truy vấn DB"]
    D -- "Không" --> F
    F --> G{"DB có bản ghi?"}
    G -- "Có" --> H["Ghi positive cache với TTL"]
    H --> P
    G -- "Không" --> I["Ghi negative cache với TTL ngắn"]
    I --> N
    F -- "Lỗi" --> J["Trả lỗi / áp dụng fallback được thiết kế"]
```

Filter có thể được kiểm tra trước cache để giảm truy cập Redis ở các khóa hoàn toàn vô lý, nhưng trong kiến trúc này ta kiểm tra **cache trước** để hỗ trợ dữ liệu nóng và sentinel đã có. Thứ tự chính xác phụ thuộc độ trễ và chi phí vận hành; điều không đổi là **không được hiểu “có thể tồn tại” là bản ghi thật**, và không dùng filter chưa sẵn sàng để quyết định `404`.

## 4. Bloom filter hoạt động như thế nào?

Bloom filter lưu trạng thái trong **mảng bit** gồm `m` bit cùng `k` hàm băm. Khi thêm một ID, thuật toán băm ID thành `k` vị trí và đặt các bit đó thành `1`. Khi kiểm tra ID, nếu **bất kỳ bit cần thiết nào là `0`**, ID chắc chắn chưa được thêm; nếu **mọi bit đều là `1`**, ID có thể đã được thêm hoặc các bit đã bị những ID khác chiếm trước.

Không thể liệt kê các ID gốc chỉ từ Bloom filter tiêu chuẩn. Nó không lưu giá trị sản phẩm, không thay thế DB, và **không hỗ trợ xóa phần tử an toàn bằng cách tự đặt bit về `0`** vì nhiều phần tử có thể chia sẻ bit.

Với `n` phần tử dự kiến và xác suất false positive mục tiêu `p`, tham số xấp xỉ tối ưu là:

\[
m = -\frac{n \ln p}{(\ln 2)^2}, \qquad k = \frac{m}{n}\ln 2
\]

Ví dụ cần lưu **1.000.000** ID với tỷ lệ false positive mục tiêu **1%**:

- `m` xấp xỉ **9,6 triệu bit**, tức **1,2 MB** phần bit (chưa tính metadata, overhead của Redis và cấp phát thực tế).
- `k` xấp xỉ **7** phép băm cho một ID.
- Khi số phần tử vượt quá mức thiết kế, tỷ lệ false positive sẽ tăng. Cần theo dõi quy mô, hoặc dùng Bloom có khả năng mở rộng phù hợp với công nghệ đã chọn.

False positive có **chi phí hiệu năng**, không trực tiếp làm mất dữ liệu: request bị chuyển tới DB dù ID vắng mặt. Trong khi đó, false negative do filter không đồng bộ là **lỗi tính đúng đắn**: ứng dụng có thể trả `404` cho một bản ghi thực sự tồn tại.

### Thử với RedisBloom

Nếu môi trường Redis có hỗ trợ các lệnh **RedisBloom** (qua module hoặc bản phân phối/tính năng tương ứng), có thể thực hành:

```redis
# error_rate = 0.01; capacity = 1000000 ID.
BF.RESERVE filter:product:t42 0.01 1000000

# Thêm ID đã được tính vào tập thành viên.
BF.ADD filter:product:t42 p100
BF.ADD filter:product:t42 p101

# 1 = có thể thuộc tập; 0 = chắc chắn chưa thuộc tập đã thêm.
BF.EXISTS filter:product:t42 p100
BF.EXISTS filter:product:t42 p999
```

`BF.RESERVE` tạo filter mới, nên khi chạy lại có thể báo khóa đã tồn tại; thực tế cần quản lý tên phiên bản và quy trình khởi tạo. Các lệnh `BF.*` **không có sẵn ở mọi bản cài Redis**; phải kiểm tra tính năng trước khi thiết kế phụ thuộc vào chúng. Một filter nạp thiếu ID không được phép dùng để loại bỏ request dựa trên kết quả `0`.

## 5. Cuckoo filter và lúc nào nên cân nhắc

**Cuckoo filter** lưu dấu vân tay (fingerprint) của phần tử trong các bucket; nó cũng có false positive và có thể hỗ trợ xóa phần tử, phù hợp với tập thành viên biến động. Đổi lại, quá trình chèn, mở rộng và quản lý dung lượng khác Bloom filter; việc chèn có thể thất bại hoặc cần tăng dung lượng theo cấu hình.

```redis
# Yêu cầu hỗ trợ RedisBloom Cuckoo commands.
CF.RESERVE filter:active-product:t42 100000
CF.ADD filter:active-product:t42 p100
CF.EXISTS filter:active-product:t42 p100
CF.DEL filter:active-product:t42 p100
```

**Chỉ xóa khi biết chắc phần tử thực sự đã được chèn vào filter.** Không nên gọi `CF.DEL` đơn thuần vì `CF.EXISTS` trả `1`: đó có thể là false positive và một lần xóa nhầm fingerprint có thể ảnh hưởng tới phần tử khác. Hệ thống phải có trạng thái thành viên đáng tin cậy, quản lý thao tác thêm/xóa và cả lỗi chèn.

| Tiêu chí | Bloom filter | Cuckoo filter |
| --- | --- | --- |
| Trả lời nhanh phần tử “chắc chắn không” / “có thể có” | Có | Có |
| False positive | Có | Có |
| Xóa từng phần tử | Bloom thông thường không hỗ trợ an toàn | Có hỗ trợ, nhưng cần biết thành viên thực và kiểm soát xóa |
| Phù hợp | Tập ID lớn, chủ yếu thêm, ít xóa; xây dựng lại theo phiên bản | Tập ID thay đổi thường xuyên, cần cập nhật cả thêm và xóa |
| Vận hành | Dễ ước lượng mảng bit; cần theo dõi số phần tử | Cần theo dõi sức chứa, chèn/xóa và mở rộng |

Lựa chọn dựa trên tần suất cập nhật, mức chấp nhận false positive, yêu cầu bộ nhớ, cơ chế đồng bộ và tính năng mà cụm Redis đang có. Không nên chọn chỉ dựa trên tên thuật toán.

## 6. Phác thảo triển khai ở tầng Java

Ví dụ dưới đây là **mã giả Java** nhằm minh họa phân nhánh và thứ tự gọi; các interface `cache`, `filter`, `repository` và hàm `encode/decode` cần được cài bằng Redis client (ví dụ Lettuce hoặc Spring Data Redis), kết nối DB và cơ chế serialize thống nhất của hệ thống.

```java
Optional<Product> getProduct(String tenantIdFromAuth, String productId) {
    // Chỉ cho phép ID theo định dạng chuẩn; tenant lấy từ ngữ cảnh xác thực.
    if (!productId.matches("[A-Za-z0-9_-]{1,64}")) {
        return Optional.empty(); // API có thể chọn HTTP 400 thay vì 404.
    }

    String key = "cache:product:" + tenantIdFromAuth + ":" + productId;
    String cached = cache.tryGet(key); // null nếu cache miss/lỗi Redis.

    if ("__NOT_FOUND__".equals(cached)) {
        return Optional.empty();
    }
    if (cached != null) {
        return Optional.of(decodeProduct(cached));
    }

    // ready chỉ true khi filter đầy đủ và đang đồng bộ với DB.
    if (filter.isTrustedFor(tenantIdFromAuth)) {
        Optional<Boolean> maybeExists = filter.tryMightContain(
            tenantIdFromAuth, productId
        );
        // Optional.empty() nghĩa là filter lỗi: tiếp tục DB.
        if (maybeExists.isPresent() && !maybeExists.get()) {
            return Optional.empty();
        }
    }

    Optional<Product> dbResult = repository.findByTenantAndId(
        tenantIdFromAuth, productId
    );
    if (dbResult.isPresent()) {
        cache.trySet(key, encodeProduct(dbResult.get()), positiveTtlWithJitter());
    } else {
        // Đảm bảo truy vấn DB kết thúc bình thường với kết luận NOT_FOUND.
        cache.trySetIfAbsent(key, "__NOT_FOUND__", negativeTtlWithJitter());
    }
    return dbResult;
}
```

Trong ví dụ này, `tryGet`, `trySet`, `trySetIfAbsent` và `tryMightContain` được thiết kế **fail open** khi thành phần cache/filter gặp lỗi: tiếp tục đường truy vấn DB thay vì tự kết luận dữ liệu vắng mặt. Lỗi DB phải được truyền thành lỗi thực sự, không được biến thành `Optional.empty()`. Quyền truy cập dữ liệu vẫn cần được kiểm tra ở lớp thích hợp ngay cả khi Redis trả positive hit.

Mỗi tenant cần namespace khóa và filter độc lập, hoặc một cách mã hóa khóa gộp tenant với ID an toàn. Dữ liệu được cache chung giữa các người dùng chỉ khi chính sách truy cập cho phép; tuyệt đối không xem kết quả filter là bằng chứng người gọi được phép xem tài nguyên.

### Đọc và ghi đồng thời

Giả sử request A truy vấn DB và thấy sản phẩm chưa tồn tại, trong khi request B vừa tạo sản phẩm đó. Nếu A đến bước `SET` sentinel sau khi B xóa cache, kết quả vắng mặt có thể được ghi lại. `SET ... NX` chỉ tránh ghi đè **khóa còn tồn tại tại thời điểm SET**; nó không giải quyết hoàn toàn cuộc đua khi khóa đã được xóa. Với hệ thống yêu cầu nhất quán mạnh, cần đồng bộ theo khóa, key có phiên bản hoặc kiểm tra version trước khi chấp nhận ghi cache. Với ứng dụng chấp nhận nhất quán cuối cùng, TTL âm tính ngắn và sự kiện vô hiệu hóa là cách giảm thời gian hiển thị sai.

## 7. Đồng bộ filter với thay đổi dữ liệu

Đây là điều kiện quyết định độ an toàn của việc dùng filter để **từ chối truy vấn DB**.

**Khởi tạo từ dữ liệu hiện có:** quét toàn bộ ID hiện hợp lệ trong DB theo một snapshot/ranh giới dữ liệu xác định; thêm vào một filter mới theo phiên bản, ví dụ `filter:product:t42:v5`. Trong lúc xây dựng, áp dụng các thay đổi phát sinh hoặc dùng nguồn sự kiện có thể phát lại. Chỉ chuyển `activeFilterVersion` sang `v5` khi đã chứng minh dữ liệu đầy đủ và đã bắt kịp thay đổi. Trước đó, các truy vấn phải đi qua DB khi cache miss.

**Khi tạo mới:** phải bảo đảm ID mới đã được thêm vào filter trước thời điểm hệ thống cho phép dùng kết quả phủ định của filter để chặn đọc ID đó. Có thể bổ sung ID vào filter trước khi bản ghi được công khai (nếu thao tác DB sau đó thất bại thì chỉ gây false positive tạm thời), hoặc dùng cơ chế phát sự kiện giao dịch và **tạm bỏ qua kết quả phủ định** trong cửa sổ đồng bộ. Chỉ đẩy sự kiện sau khi commit DB mà vẫn cho filter cũ chặn đọc có thể gây false negative về mặt hệ thống.

**Khi xóa:** Bloom filter thường giữ ID cũ, làm tăng false positive nhưng không tạo sai lầm “chắc chắn không” cho phần tử còn tồn tại. Có thể xây lại filter định kỳ. Cuckoo filter có thể xóa, song phải bảo đảm sự kiện xóa đúng và không xóa nhầm phần tử vẫn đang tồn tại. Đồng thời vô hiệu hóa positive/negative cache liên quan đến ID.

**Khi filter lỗi, bị mất, đang rebuild hoặc tụt hậu:** chuyển sang chế độ không tin cậy; request cache miss đi tiếp DB và được bảo vệ bằng rate limit/single-flight/circuit breaker theo chính sách hệ thống. Giữ khả năng quan sát trạng thái đồng bộ, và đừng đặt cờ “ready” chỉ vì lệnh `BF.EXISTS` đã chạy được.

## 8. Bảo vệ thực tế ngoài cache và filter

Negative caching và membership filter không giải quyết toàn bộ chi phí của request bất thường:

| Lớp bảo vệ | Tác dụng | Giới hạn cần nhớ |
| --- | --- | --- |
| Kiểm tra schema/định dạng ID | Loại request sai cấu trúc trước khi chạm Redis/DB | Một ID hợp lệ về cú pháp vẫn có thể không tồn tại |
| Rate limit theo danh tính, IP, tenant hoặc hành vi | Giới hạn quét ID và lưu lượng độc hại | Phải tránh chặn nhầm người dùng hợp lệ; cân nhắc proxy và NAT |
| Negative cache TTL ngắn | Chặn truy vấn lặp lại cùng ID không tồn tại | Gặp ID ngẫu nhiên liên tục sẽ tốn nhiều khóa và vẫn miss lần đầu |
| Bloom/Cuckoo filter đầy đủ | Loại nhiều ID chưa có trước khi truy vấn DB | False positive tốn DB; thiếu đồng bộ có thể gây từ chối sai |
| Single-flight cho cache miss | Gộp truy vấn đồng thời cùng một ID | Không chặn được dòng request có ID khác nhau |
| Giới hạn kết nối, timeout, backpressure của DB | Giảm nguy cơ quá tải dây chuyền | Có thể làm tăng lỗi có kiểm soát khi quá tải |

Với API đa tenant hoặc tài nguyên nhạy cảm, thiết kế cache key và filter phải gắn đúng tenant. Không đưa ID, email hoặc dữ liệu cá nhân nguyên dạng vào log trừ khi thực sự cần và được phép; thay vào đó ưu tiên thống kê tổng hợp và thông tin nhận diện được làm mờ.

## 9. Tính hiệu quả bằng một tình huống cụ thể

Giả sử một dịch vụ đọc sản phẩm nhận **100.000 request/phút** dành cho ID không tồn tại, phần lớn là ID khác nhau; Redis chưa chứa sentinel cho các ID đó.

| Thiết kế | Lượt truy vấn DB cho nhóm request này, về lý thuyết |
| --- | --- |
| Chỉ cache sản phẩm có thật | Gần 100.000/phút |
| Thêm negative cache, nhưng mỗi ID chỉ xuất hiện một lần | Vẫn gần 100.000/phút ở lượt đầu; còn tạo nhiều khóa TTL ngắn |
| Thêm filter đầy đủ, false positive mục tiêu 1% | Khoảng 1.000/phút nếu xác suất thực tế gần 1%; các trường hợp filter phủ định bỏ qua DB |

Ước lượng trên cố ý đơn giản hóa: chưa tính lỗi, độ phân bố ID, request trùng, tỷ lệ false positive thay đổi theo dung lượng, chi phí chính filter và các cơ chế bảo vệ khác. Tỷ lệ 1% là **mục tiêu thống kê khi thiết kế filter**, không phải cam kết chính xác cho từng phút. Nếu các ID sai lặp lại nhiều lần, negative cache càng có lợi. Nếu phần lớn khóa là ID ngẫu nhiên, membership filter thường đem lại hiệu quả lớn hơn.

### Chỉ số nên theo dõi

Theo dõi riêng `positive_cache_hit`, `negative_cache_hit`, `cache_miss`, `filter_reject`, `filter_maybe`, số lượt query DB, độ trễ P95/P99, tỷ lệ DB không tìm thấy, số khóa sentinel đang tồn tại và mức sử dụng bộ nhớ Redis. Với filter, cần đo số phần tử đã thêm, dung lượng, tỷ lệ false positive quan sát được trên tập request đã được xác minh bởi DB, thời gian trễ đồng bộ và trạng thái `ready`.

Đặt cảnh báo khi **DB not-found tăng đột biến**, bộ lọc vượt sức chứa, tỷ lệ false positive tăng, hoặc không thể đồng bộ thay đổi. Tỷ lệ `404` cao không tự chứng minh có tấn công; cần kết hợp kiểu ID, tốc độ, tenant, nguồn lưu lượng và bối cảnh sản phẩm.

## 10. Các trường hợp phải thử trước khi đưa vào vận hành

| Kịch bản | Kết quả đúng mong đợi |
| --- | --- |
| ID hợp lệ và đang có trong DB | Lần đầu có thể miss, DB trả bản ghi; lần sau positive cache hit |
| ID hợp lệ nhưng không có trong DB | Filter đầy đủ có thể bác bỏ trực tiếp; hoặc DB trả not-found rồi ghi sentinel |
| Một ID vắng mặt bị gọi lặp lại | Sau lượt đầu, negative cache hit; DB không bị truy vấn lại cho tới hết TTL |
| Request dùng nhiều ID ngẫu nhiên | Lưu lượng DB được giới hạn nhờ filter, kiểm tra đầu vào và rate limit; Redis không phình vô hạn vì sentinel |
| Tạo bản ghi mới trùng ID từng không tồn tại | Xóa/đổi phiên bản negative cache; filter thấy ID mới trước khi sử dụng kết quả phủ định để chặn đọc |
| DB timeout hoặc lỗi kết nối | Trả lỗi hoặc fallback phù hợp; không tạo sentinel `NOT_FOUND` |
| Redis/filter không sẵn sàng hoặc filter chưa xây xong | Đi theo đường DB được giới hạn lưu lượng; không trả `404` chỉ vì filter không có ID |
| Hai request đọc/ghi cùng ID chạy đồng thời | Không ghi sentinel đè lên dữ liệu mới; nếu cho phép nhất quán cuối cùng thì thời gian sai lệch phải nằm trong mức chấp nhận |
| Cùng productId thuộc hai tenant khác nhau | Kết quả cache/filter được cách ly; không dùng filter làm kiểm tra phân quyền |

Đặc biệt, test cập nhật dữ liệu **trong khi rebuild filter** và test thao tác tạo mới xảy ra giữa DB miss và ghi sentinel. Đó là hai tình huống dễ bị bỏ sót khi chỉ thử các lệnh Redis trên một luồng.

## 11. Nguyên tắc chọn giải pháp

Nếu ID sai thường **lặp lại**, bắt đầu bằng negative caching với TTL ngắn, invalidation khi ghi dữ liệu và theo dõi số lượng khóa. Nếu ID sai có **độ phân tán rất lớn**, thêm bộ lọc thành viên với quy trình nạp đủ ID và đồng bộ đáng tin cậy; đồng thời kiểm tra đầu vào và giới hạn lưu lượng. Nếu dữ liệu thay đổi thường xuyên, cân nhắc Cuckoo filter hoặc thiết kế đồng bộ có kiểm soát, và chấp nhận bypass filter khi trạng thái không chắc chắn. Nếu yêu cầu nhất quán mạnh ngay sau khi tạo mới, giải quyết cuộc đua giữa DB, filter và cache trước khi cho phép filter quyết định từ chối truy vấn.

Điểm cốt lõi: **negative caching ghi nhớ kết quả không tồn tại đã được xác minh; membership filter sàng lọc ID có khả năng tồn tại trước khi tiêu tốn truy vấn DB**. Dùng cả hai chỉ an toàn khi phân biệt được cache miss với not-found, xử lý lỗi đúng nghĩa và bảo đảm filter không bỏ sót dữ liệu đang được phục vụ.
