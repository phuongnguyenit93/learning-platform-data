# Giới hạn thời gian sống cho kết quả âm

Khi một khóa không có trong cache, ứng dụng thường phải truy vấn nguồn dữ liệu. Nếu nguồn trả lời rằng đối tượng **không tồn tại**, ứng dụng có thể tạm lưu kết luận đó để những yêu cầu tiếp theo khỏi lặp lại cùng một truy vấn. Kỹ thuật này gọi là **negative caching** (cache kết quả âm). Nó hữu ích với các mã sản phẩm không tồn tại, đường dẫn sai hoặc tài nguyên thường bị truy vấn lặp lại; nhưng một kết luận “không tìm thấy” có thể **mất hiệu lực rất nhanh** khi bản ghi mới được tạo.

Bài học thuộc chương **Tra cứu và nạp** của module **DATA_CACHING**. Ta sẽ tìm hiểu cách **giới hạn thời gian sống (TTL)** của kết quả âm, xác định khi nào được cache, cách xử lý tạo dữ liệu mới, kiểm soát quyền truy cập, phân tách khóa theo tenant, chống cache stampede và đo tác động khi dùng Caffeine, Redis hoặc Spring Cache. Mục tiêu xuyên suốt là giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**.

## 1. Kết quả âm là gì và vì sao cần thời hạn ngắn?

Giả sử một API đọc sản phẩm:

```http
GET /tenants/t-7/products/p-404
```

Nếu sản phẩm `p-404` chưa tồn tại trong tenant `t-7`, truy vấn cơ sở dữ liệu trả về **không có bản ghi**. Không có negative caching, hàng trăm lần gọi cho cùng ID có thể tạo hàng trăm lượt truy vấn giống nhau.

Với negative caching, ứng dụng lưu một **dấu hiệu có ý nghĩa rõ ràng**:

```text
Key:     product:v2:t:t-7:id:p-404
Value:   { "kind": "NOT_FOUND" }
TTL:     8 giây
```

Trong 8 giây đó, các yêu cầu tiếp theo có thể trả kết quả không tìm thấy ngay, không cần truy vấn lại nguồn. Nhưng nếu sản phẩm được tạo ở giây thứ 2, cache vẫn có khả năng trả `NOT_FOUND` cho đến khi mục âm bị xóa hoặc hết hạn.

**Điểm mấu chốt:** negative caching không chứng minh tài nguyên sẽ không bao giờ tồn tại. Nó chỉ nói: **“Tại một lần truy vấn có thẩm quyền gần đây, tài nguyên này không được tìm thấy.”** Vì thế, dấu âm cần có **TTL hữu hạn** được chọn theo mức chấp nhận dữ liệu cũ của nghiệp vụ.

### Ba trạng thái phải phân biệt

| Trạng thái truy vấn | Ý nghĩa | Có nên lưu kết quả âm? |
| --- | --- | --- |
| **FOUND** | Truy vấn hợp lệ trả về đối tượng | Không; có thể cache **giá trị dương** với chính sách riêng |
| **NOT_FOUND** | Nguồn có thẩm quyền xác nhận không có đối tượng trong phạm vi được phép tra cứu | **Có thể**, với TTL ngắn và chiến lược invalidation |
| **UNKNOWN / ERROR** | Timeout, lỗi kết nối, lỗi hệ thống, replica chưa đủ mới hoặc nguồn không trả lời chắc chắn | **Không** biến lỗi này thành `NOT_FOUND` |

`null`, `Optional.empty()` hoặc HTTP 404 chỉ là cách biểu diễn ở một tầng của hệ thống. Trước khi cache, phải biết **nguyên nhân thực tế**. Nếu repository trả về `Optional.empty()` do truy vấn bị giới hạn sai tenant, do lọc quyền, hoặc do đọc một replica chưa bắt kịp thay đổi, “không thấy” chưa chắc là “không tồn tại tại nguồn có thẩm quyền”.

## 2. Bài toán độ mới khi bản ghi được tạo

Xét thời điểm một sản phẩm được tạo ngay sau khi ứng dụng lưu kết quả âm:

```text
10:00:00  GET p-404 -> kho chính không có sản phẩm
          Cache ghi NOT_FOUND, TTL = 10 giây
10:00:02  Giao dịch INSERT p-404 commit thành công
10:00:04  GET p-404 -> cache hit NOT_FOUND (sai so với nguồn hiện tại)
10:00:09  GET p-404 -> vẫn có thể trả NOT_FOUND
10:00:10  Negative entry hết hạn
10:00:11  GET p-404 -> đọc nguồn, nhận sản phẩm mới
```

Đây là **false negative do cache bị cũ**: tài nguyên đã tồn tại nhưng người dùng vẫn nhận câu trả lời “không tìm thấy”.

Nếu âm được ghi ở thời điểm `t_cache` với TTL cố định `T_neg`, và nguồn thay đổi ngay sau khi ghi, thời gian che khuất do **chính mục âm này** có thể xấp xỉ `T_neg` trong điều kiện chỉ phục vụ mục còn hạn, nguồn đọc đủ mới và không có tầng cache khác kéo dài kết quả cũ.

Lưu ý: một TTL là **giới hạn thời gian sử dụng một mục**, không nhất thiết là bảo đảm cứng rằng người dùng luôn nhìn thấy bản ghi mới sau đúng khoảng thời gian đó. Những yếu tố có thể kéo dài độ trễ quan sát gồm:

- Nạp lại kết quả âm từ **read replica đang trễ** sau khi TTL hết.
- Cache nhiều tầng, trong đó L1 tạo TTL mới từ kết quả âm còn hiệu lực ở L2.
- Cơ chế phục vụ dữ liệu stale khi nguồn lỗi hoặc khi refresh chạy nền.
- Truy vấn nguồn chậm, retry hoặc dữ liệu đang đồng bộ bất đồng bộ giữa các dịch vụ.
- Một yêu cầu đọc cũ ghi `NOT_FOUND` vào cache **sau** khi bản ghi mới đã commit.

Vì vậy, ngoài TTL cần xác định **đường đọc có thẩm quyền, thời điểm invalidation và hành vi khi lỗi**.

## 3. Chỉ cache một kết quả vắng mặt đáng tin cậy

Không phải mọi câu trả lời “không tìm thấy” hay mọi mã lỗi HTTP đều là negative cache candidate.

| Tình huống | Có thể cache âm? | Lý do |
| --- | --- | --- |
| ID hợp lệ, đã kiểm tra quyền, kho chính xác nhận không có bản ghi | **Có**, nếu chính sách nghiệp vụ cho phép | Vắng mặt được xác nhận trong phạm vi rõ ràng |
| Tên miền/đường dẫn công khai chưa tồn tại | **Có thể** | Cần TTL phù hợp tốc độ tạo/cập nhật tài nguyên |
| ID sai cú pháp | Thường **không cần đọc nguồn**; xác thực đầu vào trước | Trả lỗi validation ngay; không để đầu vào tùy ý làm phình cache |
| HTTP `403 Forbidden` hoặc quyền truy cập bị từ chối | **Không** cache chung như vắng mặt | Kết quả phụ thuộc actor/quyền; có thể tiết lộ hoặc che giấu sai tài nguyên |
| HTTP `429 Too Many Requests` | **Không** biến thành `NOT_FOUND` | Đây là giới hạn lưu lượng, không phải tài nguyên vắng mặt |
| HTTP `500/502/503/504`, timeout, lỗi database | **Không** | Không đủ bằng chứng tài nguyên không tồn tại |
| Trang danh sách có 0 phần tử | **Không đồng nghĩa** đối tượng cần tìm không tồn tại | Danh sách rỗng là kết quả dương của một truy vấn có bộ lọc, có chính sách cache riêng |
| Đọc từ replica bất đồng bộ vừa sau thao tác tạo | **Cần thận trọng** | Replica có thể chưa nhận bản ghi, gây `NOT_FOUND` giả |
| Tài nguyên đã bị xóa có chủ đích | **Có thể**, nhưng cần xem khôi phục/undelete | Nếu tài nguyên có thể xuất hiện lại, vẫn phải giới hạn TTL và invalidation |

Đặc biệt, **không lấy một phản hồi 404 từ API bất kỳ làm bằng chứng mặc định để lưu dấu âm**. Một số API cố tình trả 404 để tránh tiết lộ sự tồn tại của tài nguyên cho người không được phép. Cache `404` này dưới key dùng chung có thể khiến người dùng có quyền cũng bị từ chối, hoặc gây lẫn ngữ cảnh phân quyền.

Quy tắc thiết kế an toàn là: **xác thực và kiểm tra quyền ở nơi bắt buộc trước khi đọc cache; xác định kết quả vắng mặt từ nguồn thích hợp; chỉ ghi negative entry cho trạng thái đã được xác nhận**.

## 4. Chọn TTL âm theo “ngân sách vắng mặt giả”

Không có quy tắc “mọi negative entry phải sống 5 giây” áp dụng cho mọi hệ thống. TTL phải dựa vào **hậu quả khi hệ thống tiếp tục trả không tìm thấy sau khi tài nguyên xuất hiện**, cùng chi phí truy vấn nguồn.

### Các yếu tố quyết định

1. **Tốc độ xuất hiện lại của tài nguyên:** sản phẩm mới được tạo liên tục, tài khoản vừa kích hoạt hoặc mã đặt chỗ mới thường cần TTL ngắn. Một mã định danh vĩnh viễn không bao giờ được cấp lại có thể có rủi ro khác.
2. **Mức chấp nhận nghiệp vụ:** người dùng phải nhìn thấy sản phẩm mới trong 3 giây hay có thể chờ 1 phút? Một thao tác thanh toán hoặc giữ chỗ có yêu cầu chặt hơn trang tham khảo.
3. **Chi phí truy vấn nguồn và lưu lượng lặp:** truy vấn không có kết quả có đắt không; có nhiều yêu cầu trùng nhau không?
4. **Tần suất thông báo thay đổi và độ tin cậy của invalidation:** sau khi tạo, hệ thống có thể xóa dấu âm đúng key nhanh đến đâu; sự kiện có thể thất lạc không?
5. **Tính nhất quán của nguồn đọc:** có đọc từ primary hay replica; có giới hạn độ trễ replication không?
6. **Cache nhiều tầng và đường fallback:** TTL ở các tầng có thể nối tiếp nhau hoặc bị gia hạn ngoài ý muốn.

### Ma trận tham khảo để thảo luận

Các giá trị sau là **ví dụ giả định để luyện thiết kế**, không phải ngưỡng chuẩn:

| Dữ liệu / thao tác | TTL âm khởi đầu để thử nghiệm | Điều cần kiểm chứng |
| --- | --- | --- |
| Tra cứu sản phẩm bằng ID khi sản phẩm mới được tạo thường xuyên | 2–10 giây | Sản phẩm mới có xuất hiện trong thời gian cam kết không? |
| Tra cứu thông tin công khai ít thay đổi | 15–60 giây | Việc xuất bản tài nguyên mới có cần hiển thị tức thời không? |
| Tra cứu mã đơn hàng ngay sau khi tạo đơn | 0–2 giây hoặc **không cache âm** | Tránh che khuất đơn vừa được tạo, đặc biệt nếu API đọc từ replica |
| Tra cứu một khóa cấu hình ít khi được bổ sung | Vài chục giây nếu được phép | Nếu cấu hình mới là lệnh dừng khẩn cấp, phải chọn chính sách riêng |
| Tra cứu quyền hoặc trạng thái thu hồi quyền | Thường **không dùng negative caching chung** để kết luận cấp quyền | Mỗi quyết định bảo mật phải có cơ chế xác minh phù hợp |

Giả sử nghiệp vụ quy định “sau commit, sản phẩm mới phải tra cứu được trong **tối đa 5 giây**”. Không nên chọn ngay `T_neg = 5s` khi còn mất thời gian lan truyền sự kiện, truy cập nguồn và các tầng cache khác. Hãy phân bổ một ngân sách, chẳng hạn **2 giây** cho mục âm, **1 giây** cho làm mới/đọc nguồn, phần còn lại cho dao động và dự phòng. Các con số này chỉ có ý nghĩa nếu từng giới hạn được **thực thi và đo lường**.

Nếu giới hạn là **cứng cho mọi lượt đọc**, một TTL ngắn chỉ là biện pháp hỗ trợ; phải bảo đảm đường đọc không tiếp tục trả âm sai khi không thể xác nhận độ mới, hoặc phải đưa ra chính sách trả lỗi/chờ phù hợp.

### TTL ngắn khác gì TTL dương?

Một sản phẩm đã tồn tại có thể được cache 60 giây vì dữ liệu thay đổi có invalidation đáng tin cậy. Kết luận “không có sản phẩm” có thể chỉ cache 5 giây vì một bản ghi mới được tạo sẽ làm kết luận đó sai. **TTL âm thường ngắn hơn TTL dương**, nhưng lý do là **rủi ro nghiệp vụ**, không phải một công thức bắt buộc.

## 5. TTL phải tính từ lúc xác nhận vắng mặt, không gia hạn mãi theo lượt đọc

Một chi tiết kỹ thuật dễ bỏ sót là **chính sách làm mới TTL**.

- **Expire-after-write:** mục âm hết hạn sau một khoảng xác định kể từ lúc lưu. Cách này phù hợp để tránh kéo dài kết luận cũ vô hạn.
- **Expire-after-access:** mỗi lần đọc lại có thể gia hạn thời điểm hết hạn. Với một khóa âm được truy vấn liên tục, nó có thể tồn tại **mãi mãi** dù tài nguyên mới đã xuất hiện.
- **Refresh-after-write:** có thể làm mới nền, nhưng nếu refresh thất bại và thư viện vẫn giữ bản cũ, phải có **hard deadline** để không phục vụ `NOT_FOUND` vô hạn.
- **Stale-if-error:** với kết quả âm, việc dùng lại khi nguồn lỗi có thể che khuất bản ghi mới. Chỉ cho phép nếu nghiệp vụ chấp nhận và có giới hạn chặt.

Ví dụ nguy hiểm:

```text
Negative cache TTL = 10 giây, đặt lại TTL trên mỗi lần GET
Khách hàng gọi key này mỗi 1 giây
=> Thời điểm hết hạn luôn bị đẩy lùi
=> Dữ liệu có thể được tạo nhưng kết quả NOT_FOUND không tự hết hạn
```

Trong Redis, lệnh `GET` thông thường **không tự làm mới TTL**. Chỉ những thao tác như ghi lại với thời hạn mới hoặc một lớp thư viện chủ động gia hạn mới tạo ra hành vi đó. Trong Caffeine, `expireAfterWrite` và `expireAfterAccess` có ý nghĩa khác nhau; hãy chọn chính sách cố ý và kiểm tra cấu hình thực tế.

Nếu dùng **TTL jitter** để tránh nhiều khóa âm hết hạn đồng thời, nên rút ngắn ngẫu nhiên trong giới hạn tối đa, ví dụ phân bố từ 70% tới 100% TTL danh nghĩa. Đừng cộng jitter dương vượt **hard TTL** đã cam kết.

## 6. Thiết kế khóa và giá trị âm có ngữ nghĩa rõ

Kết quả âm phải được ràng buộc với **cùng phạm vi truy vấn** đã được nguồn xác nhận:

```text
catalog:prod:productLookup:v2:t:tenant-A:id:p-404
catalog:prod:productLookup:v2:t:tenant-B:id:p-404
```

Hai tenant khác nhau có thể cùng dùng `productId`; dấu âm ở tenant A không được che sản phẩm hợp lệ ở tenant B.

Với truy vấn phụ thuộc locale, phân vùng thời gian, bộ lọc hoặc kiểu kết quả, key phải bao gồm các chiều **thực sự làm thay đổi kết quả**. Tránh đưa token, email, số điện thoại hoặc dữ liệu nhạy cảm vào key vì key có thể xuất hiện trong log/trace. Chỉ dùng ID và tham số đã được **kiểm tra, chuẩn hóa**.

Một biểu diễn nên phân biệt trạng thái:

```json
{ "kind": "FOUND", "schemaVersion": 2, "value": { "id": "p-42", "name": "Balo" } }
```

```json
{ "kind": "NOT_FOUND", "schemaVersion": 2 }
```

**Không dùng một chuỗi trống hay `null` không có quy ước** nếu nó cũng có thể là dữ liệu hợp lệ hoặc bị serializer bỏ qua. `NOT_FOUND` là một giá trị **được cache có chủ đích**, còn **cache miss** nghĩa là khóa chưa có/đã hết hạn và ứng dụng phải kiểm tra nguồn.

Nếu ứng dụng dùng cache của nhiều loại tài nguyên, cân nhắc `schemaVersion` trong namespace để tránh một phiên bản ứng dụng đọc nhầm định dạng do phiên bản khác ghi. Khi thay đổi quy ước `NOT_FOUND`, hãy đổi key contract hoặc hỗ trợ chuyển đổi có kiểm soát.

### Tránh phình cache vì truy vấn tùy ý

Kẻ tấn công hoặc client lỗi có thể gửi hàng triệu ID ngẫu nhiên; tất cả đều không tồn tại. Nếu lưu mọi kết quả âm, bộ nhớ có thể bị lấp bởi khóa chỉ được đọc một lần.

Cần kết hợp:

- Kiểm tra cú pháp ID trước truy vấn và trước ghi cache.
- Giới hạn số lượng/weight mục cache và đặt TTL ngắn; quan sát tỷ lệ eviction.
- Giới hạn lưu lượng theo actor/tenant/IP theo yêu cầu bảo vệ dịch vụ.
- Cân nhắc chỉ cache những negative key có truy vấn lặp hoặc được xác định là đáng cache.
- Giữ quota hoặc cách ly tenant nếu một tenant có thể làm cache của các tenant khác bị eviction hàng loạt.

**Negative cache không thay thế rate limiting** và không nên biến mỗi chuỗi ngẫu nhiên thành một mục sống dài trong Redis.

## 7. Luồng cache-aside có phân biệt âm, dương và lỗi nguồn

Một luồng đọc hợp lệ:

```mermaid
flowchart TD
    A[Nhận yêu cầu đọc] --> B{Được phép truy cập phạm vi này?}
    B -->|Không| X[Từ chối theo chính sách quyền]
    B -->|Có| C[Đọc cache theo khóa chuẩn]
    C --> D{Kết quả cache?}
    D -->|FOUND còn hạn| E[Trả giá trị]
    D -->|NOT_FOUND còn hạn| N[Trả không tìm thấy]
    D -->|Cache miss| F[Đọc nguồn có thẩm quyền]
    F --> G{Kết quả nguồn?}
    G -->|Có dữ liệu| H[Cache FOUND với TTL dương]
    H --> E
    G -->|Xác nhận vắng mặt| I[Cache NOT_FOUND với TTL âm]
    I --> N
    G -->|Lỗi hoặc không chắc chắn| J[Fallback hoặc trả lỗi theo chính sách]
```

Pseudocode:

```python
def lookup_product(actor, tenant_id, product_id):
    authorize_read(actor, tenant_id, product_id)
    key = make_product_key(tenant_id, product_id)

    cached = cache.get(key)
    if cached is not None:
        if cached.kind == "FOUND":
            return cached.value
        if cached.kind == "NOT_FOUND":
            raise NotFound()  # chỉ dùng dấu âm còn trong TTL

    try:
        product = primary_repository.find_by_tenant_and_id(tenant_id, product_id)
    except DatabaseError:
        # Lỗi nguồn không chứng minh sản phẩm vắng mặt.
        raise ServiceUnavailable()

    if product is None:
        cache.put(key, CacheEntry.not_found(), ttl_seconds=5)
        raise NotFound()

    cache.put(key, CacheEntry.found(product), ttl_seconds=60)
    return product
```

Đây là **mã minh họa**, giả định `cache.get` tự bỏ mục hết hạn và mọi truy vấn nguồn đã lọc theo tenant. Triển khai production cần timeout, circuit breaker, giới hạn retry, xử lý đồng thời, chiến lược hủy cache khi ghi và cơ chế xác định bản đọc có đủ mới không.

Một cache-aside đơn giản không nhất thiết đảm bảo bản ghi mới được nhìn thấy **ngay sau khi commit**, nhất là khi một request đọc vắng mặt bắt đầu trước thao tác tạo dữ liệu nhưng ghi cache sau đó. Chúng ta sẽ xử lý tình huống này ở phần tiếp theo.

## 8. Invalidation ngay sau khi tạo bản ghi

TTL âm ngắn là **đường dự phòng**. Khi hệ thống biết vừa tạo tài nguyên mới, cách chủ động thường là **xóa hoặc thay thế dấu âm** tương ứng.

```text
Trước:
  productLookup:v2:t:tenant-A:id:p-42 -> NOT_FOUND (TTL còn 4 giây)

Sau khi INSERT p-42 commit:
  DEL productLookup:v2:t:tenant-A:id:p-42

Lượt đọc tiếp:
  Cache miss -> đọc nguồn -> FOUND
```

Cần phát invalidation **sau khi commit thành công**; nếu xóa dấu âm **trước** khi transaction commit, một lượt đọc khác có thể truy vấn nguồn chưa có bản ghi rồi nạp lại `NOT_FOUND`. Nếu dùng sự kiện sau commit, phải có giải pháp khi sự kiện chậm hoặc bị mất (TTL dự phòng, outbox hoặc đối soát tùy yêu cầu).

### Bẫy đồng thời: xóa sau commit vẫn chưa đủ

```mermaid
sequenceDiagram
    participant R as Request đọc
    participant DB as Kho chính
    participant W as Request tạo
    participant C as Cache
    R->>DB: SELECT p-42
    DB-->>R: Không có bản ghi
    W->>DB: INSERT p-42, COMMIT
    W->>C: DEL key p-42
    R->>C: SET key p-42 = NOT_FOUND
    Note over C: Negative entry cũ sống lại sau invalidation
```

Ngay cả khi transaction ghi và event invalidation đều đúng, **một yêu cầu đọc đang chạy** vẫn có thể ghi dấu âm cũ *sau* lần xóa. Với nghiệp vụ chỉ cần phát hiện bản ghi trong vài giây, TTL âm ngắn có thể giới hạn hậu quả. Nhưng nếu cần bảo đảm mạnh hơn, cần một trong các cơ chế thiết kế thực sự phù hợp:

1. **Version/fencing:** chỉ cho phép ghi cache nếu phiên bản/tình trạng nguồn chưa thay đổi so với lúc đọc; một lần invalidation có thể tăng generation và lần ghi cũ bị từ chối.
2. **Bỏ qua cache âm trên đường cần read-after-create:** sau khi tạo, client đọc trực tiếp nguồn có thẩm quyền hoặc gửi yêu cầu có yêu cầu nhất quán cao.
3. **Phối hợp ghi/invalidation nguyên tử theo thiết kế:** ví dụ cache-aside có điều kiện phiên bản, kết hợp transactional outbox với consumer có kiểm soát revision.
4. **Giới hạn TTL và chấp nhận tính nhất quán cuối cùng:** lựa chọn đơn giản nếu cam kết nghiệp vụ cho phép.

Đừng khẳng định “đã `DEL` sau commit thì mọi yêu cầu chắc chắn thấy bản ghi mới”. Mô hình đồng thời và đường đọc quyết định điều này.

### Khi nguồn đọc là replica

Nếu event tạo bản ghi đến trước khi read replica bắt kịp:

```text
T0 Primary commit INSERT p-42
T1 Xóa negative entry p-42
T2 Reader truy vấn read replica chưa có p-42
T3 Reader ghi lại NOT_FOUND vào cache
T4 Replica mới áp dụng INSERT
```

Có thể định tuyến các lần kiểm tra vắng mặt đến **primary** hoặc đợi replica đạt vị trí đồng bộ cần thiết khi yêu cầu nhất quán cao. Nếu không, cần tính cả replication lag vào ngân sách độ mới và TTL âm. Việc cache một “không tìm thấy” từ replica không đồng nghĩa nguồn chính xác nhận bản ghi không tồn tại.

## 9. Triển khai với Caffeine: TTL riêng cho kết quả âm

Caffeine hỗ trợ đặt thời gian sống **theo từng entry** bằng interface `Expiry<K, V>`. Đây là cách phù hợp nếu muốn cache cả đối tượng lẫn dấu âm trong một cache cục bộ nhưng TTL khác nhau.

Ví dụ Java dưới đây trình bày phần cốt lõi; các kiểu `ProductDto`, `Repository` và lớp dịch vụ là thành phần của ứng dụng:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.util.concurrent.TimeUnit;

record ProductLookup(boolean found, ProductDto value) {
    static ProductLookup present(ProductDto product) {
        return new ProductLookup(true, product);
    }
    static ProductLookup missing() {
        return new ProductLookup(false, null);
    }
}

Expiry<String, ProductLookup> expiry = new Expiry<>() {
    long ttl(ProductLookup entry) {
        return TimeUnit.SECONDS.toNanos(entry.found() ? 60 : 5);
    }

    @Override
    public long expireAfterCreate(String key, ProductLookup value, long now) {
        return ttl(value);
    }

    @Override
    public long expireAfterUpdate(String key, ProductLookup value,
                                  long now, long currentDuration) {
        return ttl(value);
    }

    @Override
    public long expireAfterRead(String key, ProductLookup value,
                                long now, long currentDuration) {
        return currentDuration; // không gia hạn TTL âm mỗi lần đọc
    }
};

Cache<String, ProductLookup> localCache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfter(expiry)
    .build();
```

Cách dùng:

```java
// Thực hiện kiểm tra quyền của actor trước khi truy cập cache.
ProductLookup result = localCache.get(canonicalKey, ignored ->
    repository.findByTenantIdAndId(tenantId, productId)
        .map(ProductLookup::present)
        .orElseGet(ProductLookup::missing)
);

if (!result.found()) {
    throw new ProductNotFoundException();
}
return result.value();
```

`localCache.get(key, loader)` giúp hợp nhất quá trình tính cùng một key **trong phạm vi một instance Caffeine**. Nó không giải quyết stampede giữa nhiều instance. Nếu repository phát sinh exception, hãy để lỗi đi theo chính sách lỗi; không bắt exception rồi trả `ProductLookup.missing()`.

Ngoài ra, cache cục bộ trên instance A và B là hai nơi lưu khác nhau. Một lần tạo sản phẩm phải có cơ chế invalidation tới các instance liên quan hoặc chấp nhận dấu âm tồn tại tới TTL tối đa của từng instance.

## 10. Triển khai với Redis: một key, hai TTL

Với Redis, lệnh `SET` có thể đặt thời hạn khi ghi, ví dụ:

```redis
SET catalog:prod:product:v2:t:tenant-A:id:p-42 "{\"kind\":\"NOT_FOUND\"}" EX 5
```

Khi tìm thấy sản phẩm, ứng dụng có thể thay thế **cùng một key** bằng biểu diễn `FOUND` với TTL riêng, ví dụ 60 giây:

```redis
SET catalog:prod:product:v2:t:tenant-A:id:p-42 "{\"kind\":\"FOUND\",\"value\":{\"id\":\"p-42\"}}" EX 60
```

Lệnh `GET` thông thường chỉ đọc, không gia hạn TTL. Dùng cùng một key với trường `kind` rõ ràng giúp tránh tình huống hai key riêng biệt (một dương, một âm) cùng tồn tại và mâu thuẫn. Tuy vậy, **ghi đè vẫn có thể bị đua** với request cũ: một `SET NOT_FOUND` đến muộn có thể thay `FOUND` mới. TTL ngắn hạn chế thời gian lỗi, còn yêu cầu nhất quán cao cần version hoặc điều kiện ghi phù hợp.

Ví dụ Spring sử dụng `RedisTemplate` hoặc `StringRedisTemplate` có thể quyết định TTL trong nhánh nghiệp vụ:

```java
// Đoạn mã minh họa; value là JSON đã serialize/validate theo schema.
if (product != null) {
    redis.opsForValue().set(key, encodeFound(product), Duration.ofSeconds(60));
} else {
    redis.opsForValue().set(key, encodeNotFound(), Duration.ofSeconds(5));
}
```

Khi đối tượng được tạo ở nguồn, thao tác xóa đúng key:

```java
// Chỉ thực hiện sau khi transaction tạo dữ liệu commit thành công.
redis.delete(productKey(tenantId, productId));
```

Để tránh cache âm làm nguồn bị tấn công qua key ngẫu nhiên, cần cấu hình giới hạn bộ nhớ và chính sách eviction của Redis; TTL không bảo đảm một mục tồn tại đủ thời gian vì có thể bị eviction trước hạn. Một cache miss sau eviction phải được xử lý như trường hợp không có mục trong cache, không mặc định là `NOT_FOUND`.

### Redis phân tán và chống stampede

Nếu 200 instance cùng gặp miss cho một ID, mỗi instance có thể truy vấn cơ sở dữ liệu. Các phương án gồm:

- Single-flight/coalescing trong từng instance để hợp nhất yêu cầu trùng.
- Distributed lock với hạn sử dụng, kiểm tra token/fencing khi cần tránh writer cũ; đặt giới hạn chờ và phương án fallback.
- Kiểm soát số lượng truy vấn nguồn đồng thời, retry có backoff và TTL jitter.
- Nếu nội dung phổ biến có thể được dự đoán, prewarm cache sau khi tạo tài nguyên.

Đừng dùng một khóa phân tán như giải pháp “chắc chắn không còn race” khi chưa xét timeout, crash, lock hết hạn và thứ tự ghi. Với negative caching, đôi khi **TTL âm rất ngắn + rate limiting** đơn giản và đủ hơn khóa phân tán phức tạp.

## 11. Spring Cache: lưu ý khi cache `null` và `Optional.empty()`

Spring Cache thường dùng `@Cacheable` theo kiểu cache-aside, nhưng không nên giả định cách cache giá trị âm chỉ từ việc method trả `null` hay `Optional.empty()`.

Ví dụ:

```java
@Cacheable(cacheNames = "products", key = "#p0 + ':' + #p1",
           unless = "#result == null")
public ProductDto getProduct(UUID tenantId, UUID productId) {
    return repository.findByTenantIdAndId(tenantId, productId).orElse(null);
}
```

Với điều kiện `unless = "#result == null"`, lời gọi trả `null` **không lưu giá trị vào cache**, tức là **không triển khai negative caching** theo mong muốn. Nếu bỏ `unless`, khả năng lưu giá trị null lại phụ thuộc cache implementation, `allowNullValues` và cách value wrapper được xử lý. Việc return `Optional.empty()` cũng cần kiểm tra ngữ nghĩa adapter thực tế.

Mặt khác, TTL mặc định của `@Cacheable` thường được cấu hình theo **cache name/cache region**, không tự thay đổi TTL theo từng kết quả dương hay âm. Vì vậy để có `TTL_NEG=5s` và `TTL_POS=60s`, có thể:

1. Dùng **một value type tường minh** (`FOUND` / `NOT_FOUND`) và custom expiry theo entry nếu provider hỗ trợ, như Caffeine.
2. Dùng **RedisTemplate** ghi TTL tùy theo nhánh như ví dụ phía trên.
3. Dùng **hai cache region** (positive/negative) với TTL riêng, nhưng phải xác định thứ tự đọc và bảo đảm cập nhật/xóa hai vùng đồng bộ; tránh để âm và dương mâu thuẫn.
4. Viết `Cache`/`CacheManager` tùy chỉnh hoặc một lớp truy xuất chuyên dụng nếu yêu cầu phức tạp.

Cần đảm bảo phương thức được cache không bỏ qua kiểm tra phân quyền: `@Cacheable` có thể trả ngay kết quả từ cache mà không chạy thân phương thức. Việc kiểm tra quyền theo actor/tenant phải được bảo vệ ở **một ranh giới chắc chắn chạy trên cả hit lẫn miss**. Tránh chỉ đặt kiểm tra quyền ở bên trong method có `@Cacheable`.

## 12. Nhiều tầng cache có thể kéo dài dấu âm

Một cấu hình phổ biến:

```text
Ứng dụng -> Caffeine L1 -> Redis L2 -> PostgreSQL
TTL âm L1: 4 giây
TTL âm L2: 6 giây
```

Nếu L1 hết hạn ở giây thứ 4 và lại đọc được `NOT_FOUND` còn sống ở L2, L1 có thể nạp một mục âm **mới với TTL 4 giây nữa**. L2 hết hạn ở giây thứ 6 nhưng L1 vẫn có thể phục vụ âm đến gần giây thứ 8. Vì thế, **không lấy `min(TTL_L1, TTL_L2)` làm giới hạn thời gian một kết luận âm được phục vụ**.

Một số cách kiểm soát:

- Kèm `validatedAt` hoặc `expiresAt` từ lần xác nhận ở nguồn và **không gia hạn hard deadline** khi đi qua tầng trên.
- Với cache cục bộ, giữ thời gian hết hạn bằng đồng hồ đơn điệu; với timestamp từ nút khác, cần tính toán sai lệch đồng hồ và TTL còn lại.
- Khi invalidation, xóa hoặc đánh dấu không hợp lệ ở **cả L1 và L2** nếu hợp đồng độ mới yêu cầu.
- Không cho phép `stale-while-revalidate` hoặc `stale-if-error` tiếp tục trả âm ngoài thời hạn cứng.
- Nếu cần bảo đảm read-after-create, dùng đường đọc có thẩm quyền thay vì tin một negative entry ở nhiều tầng.

Một `lastUpdatedAt` của bản ghi cũng không tự nói kết luận “không có bản ghi” còn đúng hay không: **dữ liệu không tồn tại không có timestamp bản ghi**. Metadata đáng quan tâm là *lần truy vấn xác nhận vắng mặt* và khả năng thay đổi trạng thái đó.

## 13. Đo hiệu quả và độ sai của negative caching

Một thiết kế tốt cần chứng minh cả **lợi ích giảm truy vấn** và **rủi ro che khuất dữ liệu mới**.

| Chỉ số | Ý nghĩa | Chú ý |
| --- | --- | --- |
| `negative_cache_hit_total` | Số lần phục vụ trực tiếp kết quả âm | Có thể cao vì một client gửi ID sai liên tục; không đủ chứng minh cache có ích cho người dùng |
| `negative_cache_miss_total` | Số lần phải kiểm tra nguồn vì không có dấu âm | Phân biệt miss với cache bị lỗi, eviction hoặc version thay đổi |
| `negative_fill_total` | Số kết luận âm mới được lưu | So với số unique key để phát hiện cardinality bất thường |
| `negative_to_found_lag` | Thời gian từ khi tạo/commit tài nguyên đến khi đường đọc ngừng trả âm | Đo trên các tình huống tài nguyên vừa tạo và có lượt đọc |
| `false_negative_response_total` | Lượt trả không tìm thấy dù nguồn có bản ghi | Cần mẫu đối chiếu với nguồn có thẩm quyền; không thể biết mọi trường hợp chỉ từ cache |
| `cache_eviction_total` và bộ nhớ | Áp lực dung lượng do entry âm/dương | Quan sát theo cache name, không dùng mọi `userId` làm metric label |
| QPS truy vấn nguồn, p95/p99 latency | Hiệu quả và tải khi negative cache hết hạn | Theo dõi khi rollout, cache lạnh, Redis lỗi hoặc nhiều key hết hạn cùng lúc |
| Invalidation lag/failure | Thời gian và tỷ lệ sự kiện tạo dữ liệu không làm mới cache | TTL chỉ là đường dự phòng khi invalidation chậm/mất |

Ví dụ đánh đổi rất đơn giản: một ID không tồn tại bị đọc **100 lần/giây** trong suốt một phút. Không cache âm có thể dẫn tới khoảng **6.000 lần đọc nguồn/phút**. Nếu cache âm TTL 10 giây, chỉ có một bộ nạp đồng bộ và tải đều, lý tưởng có thể giảm còn khoảng **6 lượt đọc nguồn/phút** cho ID đó. Thực tế số lần đọc có thể cao hơn vì concurrency, nhiều instance, eviction và lỗi; đây là **ví dụ ước lượng cơ chế**, không phải cam kết hiệu năng.

Cũng cần đo **hậu quả nghiệp vụ**: nếu một sản phẩm vừa tạo bị che khuất trong 7 giây trong khi yêu cầu chỉ cho phép 3 giây, hit rate cao không thể bù cho việc vi phạm độ mới.

## 14. Ma trận tình huống kiểm chứng

Trước khi bật negative caching ở production, hãy thử ít nhất các trường hợp:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Cùng một ID không tồn tại được đọc nhiều lần | Sau lần miss đầu, các lần đọc trong TTL không truy vấn nguồn liên tục |
| Tạo ID ngay sau khi lưu `NOT_FOUND` | Invalidation hoặc hết TTL cho phép thấy bản ghi trong giới hạn nghiệp vụ |
| Một lần đọc vắng mặt kết thúc sau khi INSERT và DEL | Không che khuất quá giới hạn; nếu cần bảo đảm mạnh, có version/fencing |
| Xóa dấu âm rồi đọc qua replica chưa bắt kịp | Không lưu `NOT_FOUND` sai kéo dài ngoài hợp đồng |
| Lỗi kết nối DB, timeout, 503 | Không ghi `NOT_FOUND`; trả lỗi/fallback đúng |
| Người dùng không có quyền đọc ID tồn tại | Không biến `403` thành negative entry dùng chung |
| Tenant A không có ID, tenant B có cùng ID | Negative key của A không che dữ liệu ở B |
| Khóa âm bị đọc liên tục | TTL không bị gia hạn vô hạn do thao tác GET |
| Caffeine L1 âm và Redis L2 âm | Tổng thời gian phục vụ âm không vượt hard deadline dự kiến |
| Cache âm đầy vì ID ngẫu nhiên | Có giới hạn kích thước, tốc độ và quan sát eviction/tải nguồn |
| Nhiều instance cùng gặp miss | Tải nguồn được kiểm soát; không tạo stampede vượt khả năng đáp ứng |
| Thay đổi schema của sentinel âm | Reader cũ/mới không diễn giải nhầm `NOT_FOUND` và giá trị dương |
| Invalidation event bị mất | TTL dự phòng và đường đọc đảm bảo giới hạn chấp nhận được |
| Redis không sẵn sàng | Ứng dụng có đường đọc nguồn hoặc phản hồi lỗi đúng, không gán mặc định `NOT_FOUND` |

Khi kiểm thử, có thể **cố ý tạo race** bằng cách tạm dừng request sau lúc nguồn trả “không có”, thực hiện INSERT+commit+invalidation, rồi cho request cũ tiếp tục ghi cache. Tình huống này phát hiện lỗi mà các bài test tuần tự thường bỏ sót. Việc ghi log/debug không nên chứa thông tin nhạy cảm trong key hay payload.

## 15. Checklist thiết kế trước khi bật cache kết quả âm

Giả sử bạn cần cache `GET /tenants/{tenantId}/products/{productId}`:

1. **Phạm vi:** kiểm tra quyền và dùng key chứa `tenantId`, `productId` và version phù hợp.
2. **Nguồn vắng mặt:** xác nhận từ kho có thẩm quyền hoặc nguồn có cam kết nhất quán đủ mạnh; tách `NOT_FOUND` khỏi timeout và `FORBIDDEN`.
3. **Ngân sách độ cũ:** hỏi chủ sản phẩm “sau khi tạo, tối đa bao lâu phải nhìn thấy bản ghi?”; chọn TTL âm ngắn hơn ngân sách sau khi trừ các độ trễ khác.
4. **Biểu diễn:** dùng một sentinel `NOT_FOUND` rõ ràng, không lẫn với cache miss hoặc giá trị hợp lệ.
5. **Hết hạn:** ưu tiên expire-after-write, không gia hạn vô hạn theo số lần đọc.
6. **Thay đổi dữ liệu:** xóa/thay thế dấu âm sau commit; cân nhắc race giữa request đọc cũ và invalidation mới.
7. **Nhiều tầng:** tính tổng thời gian phục vụ bản âm và tránh reset hard deadline qua mỗi tầng.
8. **Giới hạn tài nguyên:** kiểm soát số key âm, memory, eviction, request rate và cache stampede.
9. **Quan sát:** đo negative hit/miss, false negative, độ trễ từ create đến visible, tải nguồn và lỗi invalidation.
10. **Khi lỗi:** giữ chính sách fallback rõ; nếu không thể xác minh, không tự kết luận tài nguyên không tồn tại.

### Bài tập ngắn

Một dịch vụ cấp mã voucher mới theo yêu cầu. Người dùng thử đọc `voucher-900` trước khi voucher được phát hành:

```text
T0  API đọc -> NOT_FOUND, negative TTL 30 giây
T1  Sau 3 giây, hệ thống tạo voucher-900 và commit
T2  Sau 4 giây, người dùng đọc lại nhưng vẫn nhận NOT_FOUND
Yêu cầu nghiệp vụ: voucher mới phải tra cứu được trong tối đa 5 giây sau commit.
```

Hãy xác định: **(1)** TTL 30 giây có đáp ứng yêu cầu không; **(2)** xóa key sau commit giúp gì và còn race nào; **(3)** nếu hệ thống đọc từ replica chậm 4 giây, nên chọn đường đọc ra sao; **(4)** cần những metric và trường hợp kiểm thử nào để chứng minh giới hạn 5 giây?

Gợi ý: chỉ giảm TTL xuống 5 giây chưa chắc đủ nếu còn thời gian đồng bộ, truy vấn và nhiều tầng cache. Một phương án khả thi là **không cache âm trên đường cần nhất quán cao**, hoặc dùng TTL ngắn có invalidation sau commit và đường kiểm tra nguồn đủ mới, đồng thời xác minh các race quan trọng.

## Kết luận

Negative caching hữu ích vì nó tránh nhiều truy vấn lặp để xác nhận cùng một sự vắng mặt. Tuy nhiên, **“không tồn tại” có thể trở nên sai ngay khi dữ liệu mới được tạo**. Hãy chỉ cache kết quả âm đã được xác nhận, dùng sentinel rõ ràng, **giới hạn TTL theo nghiệp vụ**, invalidation sau commit, kiểm soát race và replica lag, tránh gia hạn thời hạn qua các tầng, đồng thời đo cả tải nguồn lẫn false negative. Khi đó negative caching mới hỗ trợ giảm độ trễ và tải hệ thống mà không âm thầm che khuất dữ liệu mới.
