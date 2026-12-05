# Xác định mức chấp nhận dữ liệu cũ theo nghiệp vụ

Cache giúp giảm độ trễ truy cập và tải lên nguồn dữ liệu, nhưng đổi lại ứng dụng có thể trả về **một phiên bản chưa phản ánh thay đổi mới nhất**. Mức chấp nhận hiện tượng này không thể quyết định chỉ bằng việc “Redis nhanh hơn PostgreSQL” hoặc đặt một TTL chung cho mọi khóa. Nó phụ thuộc vào **ai dùng dữ liệu, dùng để đưa ra quyết định gì và hậu quả nếu quyết định dựa trên phiên bản cũ**.

Trong chương **Phạm vi dữ liệu** của module **DATA_CACHING**, bài này hướng dẫn chuyển nhu cầu nghiệp vụ thành một **hợp đồng độ mới (freshness contract)** cụ thể; từ hợp đồng đó lựa chọn cache key, TTL, eviction, invalidation, chống cache stampede và thiết kế cache cục bộ/phân tán với Caffeine, Redis hoặc Spring Cache. Mục tiêu là giảm latency và tải nguồn trong khi vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**.

## 1. Dữ liệu cũ đến mức nào là vấn đề của nghiệp vụ?

Hãy xét một hệ thống thương mại điện tử đang sử dụng cache cho ba thông tin:

- **Mô tả sản phẩm:** nếu văn bản vừa được chỉnh sửa mà người mua còn thấy bản trước trong một vài phút, hậu quả có thể nhỏ.
- **Giá hiển thị trên trang danh sách:** một mức giá cũ có thể gây khó chịu hoặc hiểu nhầm. Hệ thống có thể chấp nhận độ trễ ngắn để tăng tốc trang, nhưng cần làm rõ mức cam kết với người dùng.
- **Giá và tồn kho dùng để xác nhận đơn:** chấp nhận giao dịch dựa trên dữ liệu cache lỗi thời có thể dẫn đến tính tiền sai hoặc bán vượt tồn kho. Bước xác nhận phải kiểm tra điều kiện tại nơi có thẩm quyền và thực thi các ràng buộc giao dịch cần thiết.

Cả ba dữ liệu có thể đến từ cùng bảng `product`, nhưng **mức độ cũ chấp nhận được khác nhau theo thao tác**. Một TTL đặt cho cả bảng hoặc cả endpoint khó thể hiện được khác biệt đó.

**Nguyên tắc:** phân loại theo *trường dữ liệu × thao tác sử dụng × hệ quả khi sai*, thay vì chỉ phân loại theo tên bảng, khóa cache hoặc công nghệ lưu trữ.

## 2. Phân biệt tuổi dữ liệu, độ cũ thực tế và độ trễ đồng bộ

Các khái niệm sau dễ bị nhầm lẫn:

| Khái niệm | Ý nghĩa | Có chứng minh dữ liệu đúng lúc đọc không? |
| --- | --- | --- |
| **Tuổi mục cache** (*cache entry age*) | Thời gian từ khi mục được đưa vào hoặc được xác nhận lại trong cache | Không. Nguồn có thể đã đổi sau lần xác nhận đó. |
| **Thời điểm bản ghi được cập nhật** (`source_updated_at`) | Lúc một phiên bản dữ liệu được ghi vào nguồn có thẩm quyền | Không. Bản ghi không đổi nhiều tháng vẫn có thể là bản mới nhất. |
| **Độ trễ phản ánh thay đổi** (*visibility/invalidation lag*) | Khoảng thời gian từ khi thay đổi được commit đến khi đường đọc bắt đầu trả phiên bản phù hợp | Đo trực tiếp một khía cạnh của độ mới. |
| **Độ cũ thực tế của kết quả đọc** (*staleness*) | Kết quả đang đọc không phản ánh một thay đổi đã commit ở nguồn; có thể đo thời gian thay đổi ấy đã chưa được phản ánh | Là thứ nghiệp vụ cần giới hạn khi yêu cầu “không cũ quá Δ”. |
| **Độ trễ bản sao** (*replication lag*) | Replica chưa áp dụng các thay đổi từ nguồn chính | Có thể góp vào độ cũ dù cache vừa được nạp lại. |

Ví dụ: sản phẩm không đổi từ tháng trước, hôm nay đọc lại đúng phiên bản đó thì **không hề stale**. Ngược lại, cache được nạp **cách đây 2 giây** nhưng nguồn đã thay đổi 1 giây trước thì kết quả đã stale dù mục cache còn rất mới.

### Dòng thời gian của một bản ghi đổi giá

```text
09:00:00  Cache đọc giá 100.000đ từ kho chính, TTL 30 giây
09:00:01  Kho chính commit giá mới 90.000đ
09:00:10  Người dùng đọc cache: 100.000đ (đã stale khoảng 9 giây)
09:00:29  Người dùng vẫn có thể thấy 100.000đ (stale khoảng 28 giây)
09:00:30  Cache hết hạn; ứng dụng phải lấy phiên bản mới từ nguồn
```

Ở đây **TTL 30 giây không có nghĩa là giá luôn đúng trong 30 giây**. Trong điều kiện lý tưởng không phục vụ cache đã hết hạn, TTL có thể giới hạn thời gian giữ một phiên bản cũ. Nhưng thời gian đọc nguồn, lỗi nguồn, retry, cache nhiều tầng, đọc từ replica chậm hoặc cơ chế `stale-if-error` có thể làm thời gian hiển thị bản cũ kéo dài hơn nữa.

## 3. Bắt đầu từ mức độ tác động, không bắt đầu từ TTL

Trước khi cấu hình cache, hãy thống nhất cùng chủ nghiệp vụ, người phụ trách dữ liệu và đội vận hành **điều gì xảy ra khi người dùng thấy phiên bản cũ**.

| Nhóm tác động | Dấu hiệu | Cách tiếp cận thường phù hợp |
| --- | --- | --- |
| **Thấp** | Thông tin mô tả, ảnh minh họa, thống kê tham khảo; bản cũ không gây sai quyết định quan trọng | Có thể chấp nhận hàng phút và hiển thị thời điểm cập nhật khi cần. |
| **Trung bình** | Giá tham khảo, trạng thái giao hàng để theo dõi, cấu hình giao diện; bản cũ gây hiểu nhầm hoặc tăng hỗ trợ khách hàng | Giới hạn độ trễ theo giây/phút, ưu tiên invalidation theo sự kiện và có phương án làm mới. |
| **Cao** | Giá cuối cùng khi xác nhận thanh toán, giữ chỗ, hạn mức, tồn kho quyết định bán | Đọc/kiểm tra tại đường ghi có thẩm quyền; không dùng giá trị cache có thể stale để đưa ra quyết định ràng buộc. |
| **Bảo mật và quyền truy cập** | Thu hồi quyền, khóa tài khoản, vô hiệu hóa token, lệnh chặn khẩn cấp | Đặt giới hạn rất chặt theo mô hình đe dọa; các thao tác nhạy cảm phải được kiểm tra bằng cơ chế đủ mới và có chính sách từ chối an toàn. |

Các mức trong bảng là **cách đánh giá rủi ro**, không phải chuẩn TTL cố định. Hai doanh nghiệp có thể có cam kết khác nhau với cùng loại dữ liệu: một bảng tỷ giá tham khảo khác với tỷ giá được dùng để chốt giao dịch.

### Ma trận minh họa để thảo luận với nghiệp vụ

Các con số dưới đây chỉ là **giả định cho bài tập thiết kế**, cần kiểm chứng với thực tế sản phẩm, quy định và hệ thống đang vận hành.

| Trường dữ liệu và ngữ cảnh | Mức chấp nhận giả định | Khi vượt giới hạn hoặc nguồn lỗi |
| --- | --- | --- |
| Mô tả sản phẩm trên trang đọc | Phản ánh thay đổi trong tối đa **10 phút** | Làm mới khi có nguồn; có thể hiển thị bản cũ kèm cảnh báo nếu nghiệp vụ cho phép. |
| Giá trên danh sách tìm kiếm | Phản ánh thay đổi trong tối đa **30 giây** | Lấy giá mới hoặc hiển thị “Giá có thể thay đổi”; không lấy giá này làm giá chốt. |
| Giá cuối và số lượng tại bước đặt hàng | **Không chấp nhận quyết định dựa trên bản cache chưa được kiểm chứng** | Kiểm tra và giữ hàng/ghi giá theo cơ chế giao dịch có thẩm quyền; nếu không kiểm tra được thì không xác nhận. |
| Báo cáo tổng hợp doanh số cho quản trị | Dữ liệu chậm tối đa **15 phút** | Hiển thị mốc “Dữ liệu đến…”; chặn sử dụng cho đối soát thời gian thực nếu có yêu cầu khác. |
| Thu hồi quyền truy cập vào thao tác nhạy cảm | Cần có hiệu lực gần như tức thời theo mục tiêu an toàn đã đặt | Dùng kiểm tra quyền đủ mới, phiên bản chính sách hoặc thu hồi token; không cho phép thao tác chỉ dựa vào quyền cache cũ. |
| Trạng thái cờ tính năng giao diện thông thường | Có thể cập nhật trong **1–5 phút** | Tải lại khi cache hết hạn; cờ dừng khẩn cấp phải có chính sách riêng nghiêm ngặt hơn. |

Một bản ghi có thể xuất hiện trong **hai hàng của ma trận**: giá trên trang danh sách là thông tin tham khảo, còn giá trong giao dịch là một quyết định có nghĩa vụ với khách hàng. Đây là lý do phải mô tả **đường đọc và hành động** trước khi chọn cache.

## 4. Chuyển yêu cầu nghiệp vụ thành hợp đồng độ mới có thể kiểm chứng

Thay vì yêu cầu mơ hồ “dữ liệu phải gần thời gian thực”, hãy đặt các câu hỏi có thể trả lời bằng số liệu:

1. **Dữ liệu và ngữ cảnh nào?** Trường nào được cache; người dùng nào đọc; kết quả phục vụ hiển thị hay được dùng để chấp nhận một giao dịch?
2. **Sự kiện nào làm thay đổi sự thật?** Một giao dịch commit, việc phát hành giá mới, phê duyệt trạng thái hay thu hồi quyền?
3. **Giới hạn stale là bao nhiêu?** Sau sự kiện đó, sau tối đa bao nhiêu giây/phút một lượt đọc phải phản ánh phiên bản mới? Có ngoại lệ giờ cao điểm không?
4. **Khi vượt giới hạn, hệ thống phải làm gì?** Đọc trực tiếp từ nguồn, chờ làm mới, trả lỗi, từ chối thao tác hay được phép phục vụ stale có thông báo?
5. **Ai sở hữu cam kết?** Người quyết định rủi ro nghiệp vụ, đội phát triển đường đọc và đội theo dõi chất lượng phải thống nhất trách nhiệm và chỉ số đo.

Ví dụ một hợp đồng cho **giá hiển thị trên danh sách**:

| Thuộc tính | Ví dụ đã làm rõ |
| --- | --- |
| Phạm vi | `product.displayPrice`, chỉ trên trang danh sách, không dùng để chốt đơn |
| Nguồn có thẩm quyền | Dịch vụ quản lý giá sau khi giao dịch thay đổi giá đã commit |
| Sự kiện kích hoạt | `PriceChanged` kèm `productId` và `version` |
| Cam kết độ mới | Đường đọc thông thường không phản ánh chậm quá **30 giây** sau commit trong điều kiện vận hành được định nghĩa |
| Cơ chế | Xóa/cập nhật cache sau commit, TTL dự phòng, kiểm soát phiên bản khi nhận sự kiện |
| Khi quá 30 giây | Làm mới từ nguồn có thẩm quyền; nếu không thể, không trình bày giá cũ như một cam kết chắc chắn |
| Chỉ số kiểm chứng | P95/P99 event-to-visible lag; tỷ lệ đọc trả phiên bản cũ; lỗi refresh và tải nguồn |
| Người sở hữu | Chủ sản phẩm xác nhận ngưỡng, đội backend đảm bảo đường đọc, vận hành theo dõi cảnh báo |

**Cần ghi rõ mẫu thống kê và điều kiện vận hành.** “P99 làm mới trong 30 giây” nghĩa là có thể có 1% trường hợp chậm hơn; nó không tương đương “không bao giờ quá 30 giây”. Nếu nghiệp vụ yêu cầu **giới hạn cứng cho mọi quyết định**, cơ chế kiểm tra phải thực sự cưỡng chế giới hạn đó, kể cả khi mạng lỗi hoặc nguồn dữ liệu không truy cập được.

Đặc biệt, một `updatedAt` trên bản cache **không đủ** để khẳng định cache phản ánh mới nhất: nó chỉ cho biết bản được cache từng được cập nhật khi nào. Cần so sánh với phiên bản từ nguồn, theo dõi sự kiện thay đổi hoặc có cơ chế tái xác nhận có giới hạn thời gian.

## 5. Từ ngân sách độ cũ đến TTL, invalidation và đường đọc

Giả sử chủ sản phẩm chấp nhận **tối đa 30 giây** để thay đổi giá tham khảo xuất hiện trên đường đọc. Đừng đặt ngay `TTL=30s` rồi kết luận đã đáp ứng. Cần tính các đoạn trễ có thể chồng lên nhau:

```mermaid
flowchart LR
    A[Thay đổi commit ở nguồn] --> B[Đưa thay đổi đến cache / chờ TTL]
    B --> C[Cache bị làm mất hiệu lực]
    C --> D[Đọc lại nguồn, xử lý miss]
    D --> E[Trả phiên bản mới cho người dùng]
```

Trong một thiết kế cụ thể, thời gian chậm nhất từ lúc commit tới khi trả bản mới có thể bao gồm:

\[
L_{\text{hiển thị}} \approx L_{\text{phát hiện thay đổi}} + L_{\text{lan truyền}} + L_{\text{đọc lại nguồn}} + L_{\text{phục vụ}}
\]

Đây là **khung lập ngân sách**, không phải đẳng thức luôn đúng; các bước có thể chạy song song và lỗi/retry có thể khiến độ trễ không bị chặn nếu không đặt giới hạn. Ví dụ, nếu thiết kế bảo đảm thời gian chờ tái xác nhận không quá 20 giây, thời gian đọc nguồn tối đa 5 giây và dự phòng 5 giây cho trễ truyền/dao động, ta có ngân sách danh nghĩa 30 giây **với các giả định đã được thực thi**.

### TTL giải quyết gì và không giải quyết gì?

- **TTL/expire-after-write** giới hạn thời gian một mục tồn tại từ lúc ghi vào cache. Nó không tự biết nguồn vừa thay đổi.
- **Invalidation theo sự kiện** có thể làm thay đổi xuất hiện nhanh hơn TTL, nhưng thông báo có thể chậm, mất hoặc tới sai thứ tự. Cần cơ chế gửi sau commit, kiểm tra version và cách phục hồi khi bỏ lỡ sự kiện; TTL có thể là một đường dự phòng.
- **Cache-aside** tải lại khi miss. Nếu nhiều yêu cầu cùng miss, **cache stampede** có thể tăng tải nguồn và thời gian cập nhật. Có thể cân nhắc single-flight, khóa theo key, giới hạn truy vấn, prefetch hoặc jitter TTL, nhưng phải kiểm tra ảnh hưởng đến cam kết độ mới.
- **`stale-while-revalidate`** có thể phục vụ bản cũ trong lúc làm mới nền, giúp giảm độ trễ cho dữ liệu ít rủi ro. Nếu tồn tại một **hard freshness deadline**, sau thời hạn này không được tiếp tục phục vụ bản cũ trừ khi hợp đồng cho phép ngoại lệ rõ ràng.
- **`stale-if-error`** giúp chịu lỗi nguồn nhưng làm thời gian stale có thể vượt TTL. Mọi ngoại lệ kiểu này cần giới hạn tối đa và phải phù hợp với tác động nghiệp vụ.

### Cache nhiều tầng có thể làm dữ liệu cũ hơn dự kiến

Xét đường đọc:

```text
Ứng dụng -> Caffeine L1 (TTL 15s) -> Redis L2 (TTL 20s) -> PostgreSQL
```

Nếu PostgreSQL thay đổi ngay sau khi Redis và Caffeine lưu bản cũ, Caffeine hết hạn ở giây 15 có thể nạp **lại chính bản cũ từ Redis**, tạo thêm một TTL 15 giây tại L1. Redis hết hạn ở giây 20 nhưng một số lượt đọc qua L1 vẫn thấy bản cũ đến gần giây 30. Vì vậy, **không thể lấy `min(TTL_L1, TTL_L2)` làm giới hạn độ cũ toàn hệ thống**.

Giải pháp tùy yêu cầu gồm truyền metadata về lần xác nhận nguồn để giới hạn thời hạn cuối cùng, phát invalidation tới cả hai tầng, không gia hạn thời hạn cứng khi lấy lại bản cũ từ tầng dưới, hoặc kiểm tra lại nguồn khi cần bảo đảm độ mới. Nếu Redis đọc từ **read replica đang chậm**, độ trễ replication cũng phải nằm trong ngân sách.

### Ví dụ chính sách: mềm để tối ưu, cứng để bảo vệ

Với thông tin ít rủi ro, có thể phân biệt:

- **Soft TTL (ví dụ 20s):** từ thời điểm này ưu tiên làm mới, nhưng một bản cũ có thể tiếp tục phục vụ nếu hợp đồng cho phép.
- **Hard deadline (ví dụ 30s từ lần kiểm tra có thẩm quyền gần nhất):** sau mốc này không phục vụ bản cũ; thử đọc nguồn, rồi trả kết quả chưa sẵn sàng nếu nguồn lỗi.
- **Nguồn gốc của đồng hồ:** nếu dùng timestamp qua các nút, cần quan tâm sai lệch đồng hồ; cache cục bộ có thể dùng đồng hồ đơn điệu cho giới hạn tồn tại. Không thay `lastValidatedAt` bằng `sourceUpdatedAt` của bản ghi.

Nếu đã cam kết tối đa 30 giây, một chính sách phục vụ stale vô thời hạn khi nguồn lỗi sẽ **phá vỡ hợp đồng**. Không có cấu hình Redis hoặc Spring Cache đơn lẻ nào tự bảo đảm tính nhất quán của toàn bộ đường đọc.

## 6. Thiết kế theo từng thao tác: đọc tham khảo và quyết định có thẩm quyền

Một phương án thực tế cho dữ liệu giá là tách nhánh đọc hiển thị khỏi nhánh chốt giao dịch:

```mermaid
flowchart TD
    U[Yêu cầu về giá sản phẩm] --> K{Mục đích sử dụng?}
    K -->|Chỉ hiển thị| C[Đọc cache với chính sách độ mới]
    C --> D{Bản cache còn trong giới hạn?}
    D -->|Có| V[Trả giá tham khảo]
    D -->|Không| R[Đọc lại nguồn có thẩm quyền]
    R --> V
    K -->|Chốt đơn / thanh toán| T[Kiểm tra giá và điều kiện tại đường giao dịch]
    T --> X{Kiểm tra thành công?}
    X -->|Có| O[Chốt đơn theo kết quả có thẩm quyền]
    X -->|Không| F[Không xác nhận giao dịch]
```

Pseudocode minh họa **chính sách cache cục bộ** cho giá tham khảo:

```python
MAX_CACHE_AGE_SECONDS = 20  # ngân sách kỹ thuật, cần đối chiếu hợp đồng

def display_price(product_id):
    entry = local_cache.get(product_id)  # value + last_validated_monotonic
    now = monotonic_clock()             # dùng cho cache cục bộ cùng tiến trình

    if entry and now - entry.last_validated_monotonic < MAX_CACHE_AGE_SECONDS:
        return {"price": entry.value, "kind": "reference"}

    latest = authoritative_price_service.read(product_id)
    # Chỉ ghi thời điểm xác nhận khi việc đọc nguồn thực sự thành công.
    local_cache.put(product_id, CacheEntry(latest, monotonic_clock()))
    return {"price": latest, "kind": "reference"}


def confirm_order(order_request):
    # Transaction/đặt giữ tồn kho phải kiểm tra điều kiện có thẩm quyền.
    return order_service.validate_and_commit(order_request)
```

Đây là **mã giải thích nguyên tắc**, không phải triển khai production: chưa có timeout, retry, chống stampede, sai lệch khi đọc nguồn, xử lý ngoại lệ hay logic transaction. Nếu giá hiển thị cần giới hạn 30 giây *tính từ commit*, việc chỉ kiểm tra tuổi mục 20 giây vẫn còn phụ thuộc độ trễ của nguồn được đọc và cách xử lý lỗi. Không dùng `monotonic_clock` để trao đổi timestamp trực tiếp giữa các máy trong Redis.

Trong Java/Spring, có thể dùng **Caffeine** với `expireAfterWrite` cho L1 và **Spring Cache** (`@Cacheable`, `@CacheEvict`) để quản lý cache-aside. **Redis** thường được chọn khi cần cache chia sẻ giữa nhiều instance. Tuy nhiên, các annotation và TTL chỉ là công cụ: chính sách theo *tác vụ* (tham khảo hay chốt đơn), invalidation sau commit, phiên bản và fallback vẫn phải được thiết kế riêng.

## 7. Quy tắc khi lỗi: có nên trả kết quả stale không?

Cần trả lời câu hỏi này **trước khi sự cố thực sự xảy ra**. Một hệ thống không có chính sách rõ sẽ dễ chọn “có dữ liệu thì cứ trả” và vô tình vi phạm các giới hạn nghiệp vụ.

| Tình huống | Phương án khi không làm mới được | Điều kiện để an toàn |
| --- | --- | --- |
| Bài viết, hình ảnh, mô tả tham khảo | Có thể trả stale có giới hạn, hiển thị cảnh báo hoặc mốc dữ liệu | Nội dung không ảnh hưởng quyết định quan trọng, có hard deadline nếu cần |
| Thống kê doanh thu cho dashboard | Có thể trả snapshot cũ kèm mốc cập nhật | Không trình bày snapshot như số liệu thời gian thực; có ngưỡng tối đa được thống nhất |
| Giá cuối khi chốt đơn | Từ chối xác nhận hoặc yêu cầu thử lại | Không ghi nhận giao dịch dựa trên thông tin chưa kiểm tra được |
| Quyền truy cập thao tác nhạy cảm | Từ chối an toàn theo mô hình phân quyền | Không cho phép vì cache quyền còn hiệu lực hình thức nhưng nguồn thu hồi không kiểm chứng được |
| Trạng thái tồn kho trên trang tham khảo | Có thể hiển thị ước lượng có thông báo | Đường đặt hàng vẫn kiểm tra và giữ tồn kho bằng thao tác có thẩm quyền |

Thuật ngữ thường gặp:

- **Fail-open:** tiếp tục cho phép hoạt động hoặc sử dụng dữ liệu có thể cũ khi một khâu kiểm tra lỗi; tăng khả dụng nhưng có thể tăng rủi ro sai hoặc mất an toàn.
- **Fail-closed:** từ chối thao tác cho đến khi có thể xác minh; phù hợp hơn cho quyết định bảo mật hoặc giao dịch yêu cầu tính đúng đắn cao, nhưng giảm khả dụng.
- **Degraded mode:** cung cấp chức năng giới hạn, chẳng hạn xem nội dung cũ có nhãn nhưng tạm khóa thao tác đặt hàng.

Không nên áp một chính sách fail-open/fail-closed duy nhất cho toàn dịch vụ. **Cùng một lỗi Redis**, trang mô tả có thể đọc trực tiếp từ PostgreSQL hoặc hiển thị snapshot, còn API chốt đơn phải đi qua kiểm tra giao dịch với nguồn có thẩm quyền.

## 8. Đảm bảo invalidation phản ánh đúng phạm vi dữ liệu

Để giới hạn độ cũ thực sự, cần xác định **cái gì phải hết hiệu lực khi một thay đổi được commit**.

Ví dụ thay đổi giá `productId=42` có thể ảnh hưởng các khóa:

```text
product:42:detail:v3
product:42:price:v2
category:backpacks:listing:page:1
search:backpacks:sort:price:page:1
```

Xóa `product:42:price:v2` là chưa đủ nếu giá đã được nhúng trong cache danh sách hoặc kết quả tìm kiếm. Cần biết **đồ thị phụ thuộc** giữa bản ghi gốc và cache key dẫn xuất. Từ đó mới chọn cơ chế làm mất hiệu lực từng khóa, gắn version vào key, làm mới vùng dữ liệu hoặc để TTL ngắn cho kết quả tổng hợp.

Một số điểm vận hành quan trọng:

1. **Sau commit:** phát sự kiện invalidation khi thay đổi đã commit; nếu yêu cầu không bỏ sót sự kiện, cân nhắc transactional outbox hoặc cơ chế tương đương.
2. **Sự kiện trùng và sai thứ tự:** dùng version/sequence để tránh một thông báo cũ ghi đè bản mới; consumer phải chịu được xử lý lặp.
3. **Nhiều node và nhiều tầng cache:** xóa Redis không đồng nghĩa xóa Caffeine ở từng instance. Cần chính sách lan truyền hoặc giới hạn thời hạn độc lập, có kiểm chứng.
4. **Lỗi phát thông báo:** nếu không có đường dự phòng, cache có thể stale vô thời hạn. TTL tối đa, đối soát định kỳ hoặc kiểm tra version giúp giới hạn sai lệch.
5. **Đọc từ replica:** sự kiện invalidation có thể tới trước khi read replica bắt kịp. Nạp cache ngay từ replica đang chậm sẽ tái tạo bản cũ; cần chọn nguồn đọc phù hợp hoặc chờ vị trí đồng bộ cần thiết.

**TTL không thay thế việc xác định quan hệ giữa dữ liệu nguồn và các kết quả cache dẫn xuất.** Ngược lại, invalidation cũng không thay thế chính sách fallback khi sự kiện bị chậm hoặc thất lạc.

## 9. Đo xem hệ thống có thực sự đạt mức stale đã thỏa thuận

Một cam kết nghiệp vụ chỉ có ý nghĩa khi có cách kiểm chứng. Đo **hit rate** và latency vẫn cần thiết cho tối ưu cache, nhưng **hit rate cao không chứng minh dữ liệu đủ mới**.

| Cần đo | Ý nghĩa | Cách triển khai khả thi |
| --- | --- | --- |
| **Event-to-visible lag** | Từ khi nguồn commit phiên bản mới đến khi đường đọc thấy phiên bản đó | Gắn `version` và commit timestamp cho sự kiện; đo tới thời điểm đọc xác nhận đã thấy phiên bản mới |
| **Stale-read rate** | Tỷ lệ yêu cầu trả phiên bản cũ hơn nguồn | Lấy mẫu so sánh version cache với nguồn có thẩm quyền; bảo đảm việc lấy mẫu không tự quá tải nguồn |
| **P95/P99 freshness lag** | Phân vị thời gian phản ánh thay đổi | Đo phân phối từ tập sự kiện thực, cảnh báo khi vượt SLO thống nhất |
| **Cache hit/miss, latency, tải nguồn** | Hiệu quả tăng tốc và chi phí lúc miss hoặc failover | Metrics theo cache name, loại endpoint, vùng dữ liệu và instance |
| **Invalidation lag/failure** | Tình trạng thông báo bị trễ, mất hoặc áp dụng lỗi | Theo dõi độ trễ hàng đợi, số sự kiện chưa xử lý và phiên bản cuối đã áp dụng |
| **Stale fallback count & age** | Bao nhiêu lần trả stale khi nguồn lỗi và stale lâu đến đâu | Phân biệt cache hit hợp lệ với stale response, cảnh báo khi vượt hard deadline |

Khi yêu cầu độ mới là một giới hạn cứng, **không thể chỉ dùng số liệu P99 để thay thế cơ chế bảo đảm tại thời điểm đọc**. Metrics giúp phát hiện vi phạm, còn đường xử lý phải có ràng buộc và fallback phù hợp.

### Bốn tình huống nên diễn tập trước khi đưa vào vận hành

1. **Đổi giá ngay sau cache fill:** xác minh thời gian tối đa tới khi mọi đường đọc tham khảo trả giá mới, kể cả khóa tìm kiếm/danh sách liên quan.
2. **Mất sự kiện invalidation:** xác minh TTL, đối soát hoặc cơ chế khác vẫn đưa bản mới vào thời hạn đã thỏa thuận.
3. **Redis hoặc nguồn chính bị lỗi:** kiểm tra đường tham khảo, đường chốt đơn và cách báo trạng thái cho người dùng; xác minh không phục vụ stale quá giới hạn.
4. **Nhiều tầng cache cùng một replica chậm:** chứng minh Caffeine không làm Redis stale sống lại quá lâu, và việc nạp lại không kéo bản cũ từ replica vào cache.

Nếu chưa thể đo độ cũ thực tế mọi lượt đọc, có thể bắt đầu bằng **đo độ trễ từ commit tới khi phiên bản mới hiển thị** trên các khóa mẫu, đồng thời lấy mẫu đối chiếu version ở đường đọc. Ghi rõ mức độ bao phủ phép đo để không biến số liệu mẫu thành lời khẳng định tuyệt đối.

## 10. Bài tập thiết kế nhỏ: lập bảng chính sách cho một dịch vụ

Giả sử dịch vụ có ba endpoint:

```text
GET  /products/{id}        -> xem mô tả, giá tham khảo, tồn kho ước lượng
POST /orders               -> chốt giá và giữ tồn kho
GET  /reports/sales        -> báo cáo doanh số
```

Hãy hoàn thành một chính sách như sau trước khi chọn Redis, Caffeine hoặc Spring Cache:

| Endpoint / trường | Ai có thẩm quyền? | Mức stale cần hỏi nghiệp vụ | Đường đọc và hành vi khi lỗi |
| --- | --- | --- | --- |
| `GET /products/{id}` — mô tả | Product service | Có thể cho phép vài phút? | Cache-aside; stale có nhãn nếu được phép |
| `GET /products/{id}` — giá tham khảo | Pricing service | Chấp nhận bao nhiêu giây sau commit? | Invalidation theo giá, TTL dự phòng, không dùng để chốt đơn |
| `POST /orders` — giá và tồn kho | Giao dịch pricing/inventory có thẩm quyền | Không chấp nhận quyết định dựa trên cache chưa kiểm chứng | Xác thực giá, ràng buộc và giữ tồn kho; lỗi thì từ chối/chờ thử lại |
| `GET /reports/sales` | Hệ thống tổng hợp theo nguồn giao dịch | 5, 15 hay 60 phút? | Snapshot có mốc cập nhật, giới hạn stale fallback |

Sau đó đánh giá ba câu hỏi: **(1)** Khóa cache dẫn xuất nào phải invalidation khi dữ liệu đổi? **(2)** Nếu một node không nhận được thông báo, bao lâu nó thôi trả bản cũ? **(3)** Khi sự cố kéo dài hơn ngân sách, người dùng sẽ thấy kết quả gì? Nếu chưa trả lời được, TTL đang là một giả định kỹ thuật chứ chưa phải cam kết nghiệp vụ.

## 11. Những sai lầm thường gặp

- **Đánh đồng TTL với độ mới:** TTL là chính sách hết hạn mục cache; không tự xác minh version nguồn hoặc mức trễ toàn hệ thống.
- **Lấy `source_updated_at` làm tuổi stale:** một bản ghi không đổi lâu ngày vẫn có thể chính xác; phải biết liệu nguồn đã có phiên bản mới hơn chưa.
- **Áp một TTL cho mọi người dùng và thao tác:** giá để xem và giá để chốt đơn có hậu quả sai lệch khác nhau.
- **Tin rằng invalidation luôn đến đúng thứ tự:** hệ thống phân tán phải xử lý sự kiện bị trễ, trùng, thất lạc và đọc lại từ replica chậm.
- **Cho phép stale vô thời hạn khi nguồn lỗi:** cách này có thể phù hợp với một số nội dung tham khảo nhưng vi phạm hợp đồng của dữ liệu quan trọng.
- **Chỉ tối ưu hit rate:** hit rate cao với dữ liệu cũ có thể là một lỗi nghiệp vụ nghiêm trọng.

Để thiết kế cache đúng, hãy bắt đầu bằng **quyết định nghiệp vụ nào được phép sử dụng phiên bản cũ, cũ tối đa bao lâu, và điều gì phải xảy ra khi không thể đáp ứng giới hạn ấy**. Sau khi có hợp đồng độ mới, các kỹ thuật TTL, invalidation, cache phân tán, chống stampede và đo lường mới có một tiêu chí rõ ràng để lựa chọn và kiểm chứng.
