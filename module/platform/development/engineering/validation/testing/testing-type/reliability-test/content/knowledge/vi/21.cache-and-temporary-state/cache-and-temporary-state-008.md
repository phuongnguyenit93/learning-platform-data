# Phục hồi cache mà không giữ lại dữ liệu sai

Cache giúp giảm độ trễ và tải lên hệ thống dữ liệu chính bằng cách giữ các giá trị thường được truy cập ở một lớp lưu trữ nhanh hơn. Tuy nhiên, cache thường là bản sao có thể hết hạn hoặc bị loại bỏ; nó không phải nguồn dữ liệu có thẩm quyền. Sau sự cố, restart, failover hoặc quá trình nạp lại cache, hệ thống có thể vô tình phục hồi giá trị cũ, dữ liệu chưa hoàn chỉnh, dữ liệu thuộc phiên bản schema khác hoặc dữ liệu của sai người dùng. Vì vậy, mục tiêu phục hồi cache không chỉ là làm cho cache có hit trở lại, mà là bảo đảm mọi giá trị được phục vụ đều còn hợp lệ theo quy tắc của nguồn dữ liệu chính.

Trong kiểm thử độ tin cậy, cần xác minh cache có thể được làm rỗng, dựng lại hoặc chuyển sang node khác mà không làm lộ dữ liệu sai. Bài kiểm thử phải bao gồm tính nhất quán với source of truth, thứ tự cập nhật và vô hiệu hóa, TTL, versioning, cache stampede, dữ liệu âm, quyền truy cập và bằng chứng đối soát. Nếu không xác định được một giá trị cache còn hợp lệ hay không, hệ thống phải có hành vi an toàn đã định nghĩa, chẳng hạn đọc lại nguồn chính hoặc tạm thời không phục vụ giá trị đó.

## 1. Cache là bản sao, source of truth mới là dữ liệu có thẩm quyền

Cache thường lưu kết quả đọc, đối tượng đã tính toán, session, metadata hoặc dữ liệu tổng hợp. Nguồn dữ liệu chính (source of truth) có thể là database, dịch vụ nghiệp vụ hoặc kho dữ liệu bền vững. Khi hai nơi khác nhau, hệ thống cần quy tắc xác định giá trị nào được tin cậy.

Các nguyên tắc nền tảng:

- Cache miss không đồng nghĩa dữ liệu không tồn tại; ứng dụng cần đọc nguồn chính hoặc xử lý theo hợp đồng.
- Cache hit không tự chứng minh dữ liệu còn mới; giá trị có thể đã bị thay đổi hoặc xóa ở nguồn chính.
- Không khôi phục một bản dump cache cũ rồi mặc định mọi entry đều hợp lệ.
- Dữ liệu cache phải gắn với key, phạm vi tenant/người dùng, phiên bản dữ liệu hoặc schema khi cần.
- Giá trị không thể xác minh phải bị loại bỏ hoặc bỏ qua theo chính sách; không được biến dữ liệu không rõ nguồn gốc thành kết quả nghiệp vụ.

Ví dụ, cache một hồ sơ khách hàng có thể còn chứa địa chỉ cũ sau khi database đã cập nhật. Nếu cache được phục hồi từ snapshot trước sự cố, ứng dụng có thể trả địa chỉ cũ dù database hiện đã có giá trị mới. Một cache sản phẩm có thể chứa giá cũ sau khi giá được cập nhật; cache quyền truy cập có thể giữ quyền đã bị thu hồi. Tác động không chỉ là độ mới dữ liệu mà còn có thể ảnh hưởng đến bảo mật và tính đúng đắn của giao dịch.

## 2. Những trạng thái cache có thể sai sau sự cố

Sau restart hoặc failover, cache có thể ở một trong các trạng thái:

| Trạng thái | Nguy cơ | Cách xử lý cần xác định |
| --- | --- | --- |
| Cache rỗng | Cache miss tăng, tải dồn về nguồn chính | Nạp lại có kiểm soát, giới hạn concurrency và bảo vệ nguồn chính |
| Entry cũ | Giá trị đã bị thay đổi hoặc xóa ở nguồn chính | Xác minh version/TTL hoặc đọc lại source of truth |
| Entry ghi dở | Giá trị không đầy đủ do write bị gián đoạn | Không phục vụ; kiểm tra marker hoàn tất hoặc checksum |
| Snapshot cache cũ | Nhiều entry có thể lùi về một mốc dữ liệu trước sự cố | So sánh epoch/version và loại dữ liệu không còn hợp lệ |
| Entry sai schema | Ứng dụng mới không đọc đúng payload cũ | Kiểm tra schema version, migrate an toàn hoặc xóa và nạp lại |
| Entry trộn tenant | Key hoặc namespace thiếu phân tách | Cô lập namespace, xác minh ownership và loại entry sai phạm vi |
| Negative cache cũ | Kết quả “không tồn tại” còn giữ sau khi đối tượng được tạo | Dùng TTL ngắn, version hoặc invalidation theo sự kiện |
| Metadata lệch | Index, tag hoặc pointer trỏ đến entry không còn tồn tại | Dựng lại metadata từ nguồn có thẩm quyền |

Không nên coi trạng thái cache server là khỏe đồng nghĩa mọi entry bên trong đều đúng. Process có thể hoạt động và trả dữ liệu nhưng nội dung đã lỗi thời, không đầy đủ hoặc không thuộc phiên bản ứng dụng hiện tại.

## 3. Chiến lược phục hồi: xóa, nạp lại hay xác minh từng entry

Không có một chiến lược phù hợp cho mọi loại cache. Lựa chọn phụ thuộc khả năng tái tạo dữ liệu, chi phí đọc nguồn chính, yêu cầu độ mới và mức độ ảnh hưởng nếu phục vụ dữ liệu cũ.

### Xóa cache và tái tạo theo nhu cầu

Phù hợp khi cache chỉ là bản sao có thể tái tạo và source of truth có đủ dữ liệu. Sau sự cố, ứng dụng loại bỏ namespace hoặc generation cũ rồi nạp entry khi có request.

Ưu điểm là giảm nguy cơ phục hồi dữ liệu sai từ snapshot cũ. Rủi ro chính là cache miss tăng mạnh và gây tải đột biến lên database hoặc dịch vụ nguồn. Cần giới hạn số lần nạp cùng một key, bảo vệ nguồn chính và theo dõi latency.

### Warm-up có kiểm soát

Phù hợp khi biết trước nhóm key quan trọng hoặc cần giảm cold-start. Warm-up đọc dữ liệu từ nguồn chính, xác minh và ghi vào cache theo batch, giới hạn tốc độ và concurrency. Không nên nạp toàn bộ dữ liệu bằng một đợt lớn nếu điều đó làm nguồn chính quá tải.

### Xác minh từng entry

Phù hợp khi cache chứa dữ liệu đắt để tái tạo hoặc có thể dùng version/sequence để xác minh. Entry chỉ được phục vụ nếu metadata cho thấy nó còn tương thích và chưa bị invalidation. Nếu không xác minh được, bỏ entry và đọc lại nguồn chính.

### Kết hợp theo loại dữ liệu

Một hệ thống có thể xóa cache quyền truy cập để tránh giữ quyền đã thu hồi, warm-up danh mục sản phẩm từ nguồn chính, còn dữ liệu tổng hợp có thể được tính lại theo nhu cầu. Chính sách cần gắn với loại dữ liệu và rủi ro, không áp dụng một hành vi chung cho mọi key.

## 4. Quy tắc ghi để tránh phục hồi dữ liệu sai

Chiến lược cập nhật cache quyết định thứ tự giữa nguồn chính và bản sao. Các mẫu phổ biến có đặc tính khác nhau:

| Mẫu | Trình tự chính | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Cache-aside | Đọc cache; miss thì đọc nguồn chính rồi ghi cache | Dữ liệu có thể đổi giữa lúc đọc nguồn và lúc ghi cache |
| Write-through | Ghi nguồn chính và cache theo một cơ chế phối hợp | Hai nơi có thể không cập nhật cùng lúc nếu một bước thất bại |
| Write-behind | Ghi cache trước, nguồn chính được cập nhật sau | Cache có thể mất dữ liệu chưa flush khi gặp sự cố |
| Read-through | Cache layer tự lấy dữ liệu từ nguồn khi miss | Cần bảo đảm loader trả về dữ liệu mới và xử lý lỗi đúng |
| Invalidate-on-write | Sau khi cập nhật nguồn chính, xóa entry liên quan | Event invalidation có thể trễ, mất hoặc đến sai thứ tự |

Với cache-aside, một quy trình thường dùng là cập nhật nguồn chính thành công rồi mới xóa cache. Nếu xóa cache trước khi commit database, một request có thể đọc giá trị cũ từ nguồn chính và ghi lại vào cache. Nếu database commit xong nhưng lệnh xóa cache thất bại, entry cũ vẫn tồn tại. Cần cơ chế retry invalidation, outbox hoặc version check để xử lý khoảng hở đó.

Với write-through, không giả định database và cache có một transaction phân tán nguyên tử. Nếu database ghi thành công nhưng cache write thất bại, cần xác định request trả kết quả thế nào và cache sẽ được sửa bằng cách nào. Với write-behind, phải có log hoặc hàng đợi bền vững bảo vệ các thay đổi chưa được flush; cache volatile đơn thuần không thể là nơi duy nhất giữ dữ liệu đã được xác nhận.

## 5. Version, generation và fencing entry cũ

Một cách ngăn entry từ thời kỳ trước sự cố được dùng lại là gắn version hoặc generation. Khi bắt đầu phục hồi, hệ thống có thể tăng generation của cache namespace. Request mới chỉ đọc/ghi key thuộc generation hiện hành; entry thuộc generation cũ trở nên không thể truy cập qua namespace mới.

Ví dụ:

    cache namespace: product:v17
    source revision: 8421
    entry key: product:v17:sku-123

Sau khi phát hiện snapshot cũ hoặc thay đổi định dạng, hệ thống chuyển namespace sang product:v18. Các request mới chỉ dùng generation 18. Việc này giúp cô lập dữ liệu cũ mà không cần xóa mọi key ngay lập tức; quá trình dọn dẹp generation cũ có thể diễn ra sau.

Generation phải được quản lý ở nơi có độ tin cậy phù hợp. Nếu mỗi instance tự tăng generation riêng, các instance có thể đọc/ghi vào namespace khác nhau và tạo trạng thái phân mảnh. Nên dùng revision hoặc epoch được phối hợp, hoặc một cơ chế rollout bảo đảm tất cả instance biết generation hiện hành.

Với dữ liệu có version từ nguồn chính, chỉ ghi cache nếu version của kết quả không cũ hơn version hiện có. Có thể dùng compare-and-set hoặc thao tác ghi có điều kiện để một kết quả đọc chậm không ghi đè giá trị mới hơn.

### Ngăn stale refill sau invalidation

Một race condition thường gặp:

1. Request A đọc cache miss rồi bắt đầu đọc giá trị cũ từ database.
2. Request B cập nhật database lên version mới và xóa cache.
3. Request A hoàn tất chậm, ghi kết quả cũ vào cache sau khi invalidation đã chạy.
4. Các request tiếp theo nhận giá trị cũ từ cache.

Có thể ngăn bằng version/fencing token, ghi cache có điều kiện, hoặc kiểm tra revision nguồn trước khi commit entry. Chỉ dựa vào TTL không giải quyết triệt để race này nếu entry cũ vừa được ghi lại với TTL mới.

## 6. TTL, negative caching và dữ liệu đã bị xóa

TTL giới hạn thời gian một entry được giữ, nhưng TTL không tự chứng minh dữ liệu đúng trong suốt khoảng đó. Nếu nghiệp vụ yêu cầu dữ liệu thay đổi có hiệu lực ngay, cần invalidation hoặc version check thay vì chỉ chờ TTL.

Các điểm cần định nghĩa:

- TTL tính từ lúc đọc nguồn, lúc ghi cache hay lúc refresh.
- Giá trị TTL tối đa và tối thiểu theo loại dữ liệu.
- Hành vi khi refresh thất bại: giữ giá trị cũ trong giới hạn hay loại bỏ ngay.
- Jitter để tránh nhiều key cùng hết hạn một lúc.
- Quy tắc stale-while-revalidate nếu cho phép phục vụ dữ liệu cũ trong thời gian refresh.
- Negative cache có TTL riêng và được invalidation khi đối tượng được tạo.

Negative caching lưu kết quả không tìm thấy, chẳng hạn “không có user với ID này”. Nếu đối tượng được tạo sau đó nhưng negative entry vẫn còn, ứng dụng có thể tiếp tục báo không tồn tại. Khi kiểm thử, tạo đối tượng sau khi cache negative được ghi và xác minh entry được xóa hoặc hết hạn trong giới hạn yêu cầu.

Với dữ liệu bị xóa, có thể cần tombstone hoặc version xóa để ngăn một bản đọc cũ ghi lại entry đã bị xóa. Nếu chỉ xóa key trong cache mà một request đang chạy vẫn giữ giá trị cũ, request đó có thể refill cache. Tombstone/version giúp biểu diễn rằng đối tượng đã bị xóa tại một revision cụ thể.

## 7. Cache stampede và tải dồn về source of truth

Khi cache rỗng hoặc nhiều key cùng hết hạn, nhiều request có thể đồng thời đọc cùng dữ liệu từ nguồn chính. Hiện tượng này gọi là cache stampede. Nếu nhiều instance cùng warm-up hoặc refill, tải database có thể tăng đột biến ngay sau khi cache phục hồi.

Các biện pháp kiểm soát:

- Single-flight hoặc request coalescing để chỉ một loader đọc một key tại một thời điểm trong phạm vi phù hợp.
- Giới hạn concurrency và tốc độ warm-up.
- TTL jitter để phân tán thời điểm hết hạn.
- Negative caching có TTL ngắn cho kết quả không tồn tại nếu phù hợp nghiệp vụ.
- Backpressure và timeout cho request chờ dữ liệu.
- Circuit breaker/rate limit bảo vệ source of truth.
- Warm-up theo nhóm ưu tiên và theo dõi tải nguồn chính.

Single-flight cần có phạm vi rõ ràng. Khóa cục bộ trong một process chỉ gộp request của instance đó; nhiều instance vẫn có thể cùng refill. Nếu cần phối hợp phân tán, phải kiểm tra lease, timeout, fencing và cách phục hồi khi chủ sở hữu loader chết. Không để một khóa phân tán bị kẹt khiến mọi request chờ vô hạn.

## 8. Phục hồi cache khi schema hoặc phiên bản ứng dụng thay đổi

Payload cache có thể được tạo bởi phiên bản ứng dụng cũ và đọc bởi phiên bản mới. Nếu schema thay đổi, việc deserialize có thể thất bại hoặc tệ hơn là diễn giải sai trường dữ liệu.

Nên gắn schema version hoặc namespace theo phiên bản. Khi ứng dụng không hỗ trợ version của entry, có thể bỏ entry và nạp lại từ source of truth. Không nên ép parse hoặc tự điền giá trị mặc định nếu điều đó làm thay đổi ý nghĩa nghiệp vụ.

Trong rolling deployment, hai phiên bản ứng dụng có thể chạy đồng thời. Cần xác định:

- Phiên bản mới có đọc được payload do phiên bản cũ tạo không.
- Phiên bản cũ có thể đọc entry được phiên bản mới ghi không.
- Khi nào chuyển namespace hoặc bắt đầu ghi schema mới.
- Có cần giai đoạn dual-read/dual-write hay migration không.
- Khi rollback ứng dụng, cache schema mới có còn tương thích không.

Nếu không thể bảo đảm tương thích, dùng namespace riêng theo generation hoặc xóa/rebuild cache trong cửa sổ chuyển đổi. Việc xóa phải được tính vào tải warm-up và khả năng chịu tải của nguồn chính.

## 9. Phạm vi key, tenant và dữ liệu nhạy cảm

Cache key phải phân biệt đầy đủ phạm vi của dữ liệu. Nếu key không bao gồm tenant, locale, quyền truy cập hoặc các thuộc tính làm thay đổi kết quả, một entry có thể được dùng nhầm cho người khác.

Khi phục hồi hoặc warm-up:

- Xác minh namespace và key format hiện hành.
- Bảo đảm tenant/user scope nằm trong key hoặc được kiểm tra trước khi trả entry.
- Không đưa dữ liệu nhạy cảm vào cache dùng chung nếu không có phân tách và quyền phù hợp.
- Kiểm tra cache serialization/deserialization không bỏ qua field phân quyền.
- Loại entry được tạo bởi cấu hình hoặc policy đã bị thu hồi.
- Không ghi secret hoặc nội dung nhạy cảm vào log chẩn đoán.

Một cache hit sai phạm vi là lỗi tính toàn vẹn và có thể là lỗi kiểm soát truy cập. Test cần dùng ít nhất hai tenant hoặc hai nhóm quyền với cùng định danh đối tượng cục bộ để xác minh dữ liệu không bị trộn.

## 10. Quy trình kiểm thử phục hồi cache

Một kịch bản tổng quát:

1. Chuẩn bị source of truth với tập dữ liệu có thể đối soát, gồm giá trị được tạo, cập nhật và xóa.
2. Nạp cache và ghi lại key, version, TTL, generation, schema và checksum nếu có.
3. Tạo tải đọc/ghi đại diện; ghi baseline hit rate, miss rate, latency và tải nguồn chính.
4. Tạo sự cố cache: restart node, failover, flush namespace, phục hồi snapshot cũ hoặc làm gián đoạn invalidation.
5. Khôi phục cache theo chiến lược được kiểm thử: empty rebuild, warm-up hoặc verify entries.
6. Gửi request đọc qua ứng dụng; đối chiếu giá trị trả về với source of truth và revision mong đợi.
7. Cập nhật/xóa một số đối tượng trong lúc refill để kiểm tra stale refill và tombstone.
8. Tạo nhiều request cùng đọc key miss để đo cache stampede và giới hạn tải nguồn chính.
9. Kiểm tra tenant, quyền, schema version, negative cache và các key hết hạn.
10. Theo dõi cache hit/miss, refill, invalidation, error và SLI cho đến khi hệ thống ổn định.
11. Đối soát dữ liệu cuối cùng và xác nhận không có entry sai còn được phục vụ.

Không nên chỉ kiểm tra cache server đã nhận lệnh flush hoặc warm-up job đã kết thúc. Cần gửi request qua đúng ứng dụng và xác minh dữ liệu trả về ở góc nhìn người dùng.

## 11. Ma trận tình huống cần kiểm tra

| Tình huống | Cách tạo | Kết quả mong đợi |
| --- | --- | --- |
| Cache restart rỗng | Khởi động lại node không giữ entry | Miss được xử lý có kiểm soát; dữ liệu nạp từ nguồn chính |
| Snapshot cũ được phục hồi | Nạp dump cache ở revision trước | Generation/version cũ bị loại hoặc xác minh trước khi phục vụ |
| Entry ghi dở | Ngắt tiến trình khi serialize hoặc ghi payload | Entry không hoàn chỉnh bị từ chối và nạp lại |
| Invalidation bị mất | Cập nhật database nhưng làm mất sự kiện xóa cache | Version/TTL/reconciliation phát hiện và sửa entry cũ |
| Stale refill race | Cho request đọc chậm chạy trước update rồi hoàn tất sau invalidation | Kết quả cũ không ghi đè revision mới |
| Negative cache cũ | Cache “not found”, sau đó tạo đối tượng | Entry negative bị xóa hoặc hết hạn đúng giới hạn |
| Schema đổi | Ghi payload version cũ rồi chạy ứng dụng mới | Payload không tương thích bị migrate an toàn hoặc bỏ |
| Hai tenant cùng ID | Nạp hai giá trị khác nhau trong hai tenant | Không trả chéo dữ liệu giữa tenant |
| Cache stampede | Flush key nóng rồi gửi nhiều request đồng thời | Loader được gộp/giới hạn; nguồn chính không quá tải |
| Cache failover | Chuyển sang node/cluster khác | Namespace, version và invalidation state được bảo toàn hoặc dựng lại |
| Dữ liệu bị xóa | Xóa nguồn chính khi request cũ còn đang đọc | Tombstone/version ngăn entry đã xóa xuất hiện lại |
| Warm-up lỗi giữa chừng | Dừng job khi mới nạp một phần | Chỉ entry đã xác minh được phục vụ; job có thể tiếp tục an toàn |

Mỗi tình huống cần có dữ liệu thử, giới hạn tải, điều kiện dừng và cách khôi phục lại môi trường. Thử nghiệm flush hoặc phục hồi snapshot chỉ thực hiện trong namespace/môi trường được kiểm soát.

## 12. Đo tính đúng đắn và độ ổn định sau phục hồi

Các chỉ số cần theo dõi:

- Cache hit/miss rate và latency theo loại key.
- Số entry được nạp lại, xác minh, loại bỏ và invalidation.
- Số lỗi deserialize, schema mismatch, checksum mismatch và version conflict.
- Thời gian warm-up và tốc độ refill.
- Số loader đồng thời, request coalesced và thời gian chờ cache miss.
- CPU, memory, eviction, connection và replication lag của cache cluster.
- Throughput, latency và error rate của source of truth.
- Số entry stale bị phát hiện và thời gian từ update nguồn đến invalidation hiệu lực.
- Số lần trả negative cache sau khi đối tượng đã tồn tại.
- Lỗi phân tách tenant/quyền và kết quả đối soát.

Độ đúng cần được kiểm tra bằng cách so sánh giá trị cache với source of truth tại cùng revision hoặc bằng quy tắc nhất quán đã định nghĩa. Nếu dữ liệu thay đổi liên tục, snapshot đối chiếu phải có mốc rõ ràng; không so sánh hai lần đọc cách nhau mà không tính đến cập nhật hợp lệ ở giữa.

Có thể định nghĩa thời điểm cache recovered là lúc các key cần thiết được phục vụ đúng theo tiêu chí, miss/refill nằm trong giới hạn, nguồn chính không bị quá tải và không còn entry sai được trả ra. Không dùng hit rate cao làm tiêu chí duy nhất: cache có thể hit 100% nhưng phục vụ toàn dữ liệu cũ.

## 13. Ví dụ: phục hồi cache sản phẩm sau failover

Một dịch vụ thương mại lưu giá và trạng thái tồn kho trong cache. Database chính đã cập nhật giá mới và giảm tồn kho, nhưng cache cluster gặp sự cố. Nhóm vận hành phục hồi snapshot cache từ trước sự cố để nhanh chóng tăng hit rate.

Nếu snapshot cũ được phục vụ ngay, người dùng có thể thấy giá cũ hoặc mua mặt hàng đã hết. Quy trình an toàn hơn:

1. Đánh dấu generation snapshot cũ là không được phục vụ.
2. Xác định revision mới nhất của dữ liệu sản phẩm từ database.
3. Warm-up key sản phẩm ưu tiên từ source of truth, ghi kèm version.
4. Chỉ publish generation mới sau khi batch đã qua kiểm tra cấu trúc và đối soát.
5. Với key chưa warm-up, dùng cache miss và đọc nguồn chính theo giới hạn.
6. Khi database cập nhật giá/tồn kho, invalidation hoặc version check ngăn refill cũ ghi đè.
7. Chạy request mua thử và xác minh giá, tồn kho, đơn hàng và dữ liệu sau giao dịch.

Nếu một key không thể xác minh version, ứng dụng cần bỏ qua cache cho key đó hoặc trả trạng thái phù hợp theo nghiệp vụ. Tăng hit rate không được ưu tiên hơn tính đúng của giá và tồn kho.

## 14. Quan sát và bằng chứng

Một báo cáo phục hồi cache cần lưu:

- Cache cluster/node, namespace, generation và thời điểm sự cố.
- Snapshot hoặc chiến lược phục hồi được sử dụng, cùng revision nguồn.
- Schema version, key format và chính sách TTL.
- Số entry được giữ, loại bỏ, warm-up, xác minh hoặc thất bại.
- Checksum/manifest và kết quả đọc/deserialize nếu có.
- Timeline invalidation, update nguồn, refill và request đọc.
- Các key/đối tượng mẫu cùng revision nguồn và giá trị trả về.
- Hit/miss, latency, loader concurrency, eviction và tải source of truth.
- Kết quả kiểm tra tenant, quyền, negative cache và dữ liệu đã xóa.
- Kết quả đối soát cuối cùng và các giới hạn còn lại.

Metric nên dùng nhãn có tập giá trị giới hạn như cache cluster, namespace loại dữ liệu, kết quả và thao tác. Không đưa key cụ thể, user ID hoặc tenant ID có độ đa dạng cao vào nhãn metric. Log có thể lưu ID tương quan hoặc key đã được che/ẩn danh phù hợp để điều tra.

## 15. Những lỗi thường gặp

- Coi cache restored hoặc cache hit rate cao là bằng chứng dữ liệu đúng.
- Phục hồi snapshot cũ mà không kiểm tra revision của source of truth.
- Xóa cache trước khi commit nguồn chính, rồi request đọc cũ refill lại.
- Để request đọc chậm ghi đè entry mới sau invalidation.
- Dùng TTL như biện pháp duy nhất cho dữ liệu cần cập nhật ngay.
- Không phân biệt negative cache với dữ liệu thực sự không tồn tại.
- Không version hóa payload khi schema thay đổi.
- Warm-up toàn bộ cache cùng lúc làm database quá tải.
- Để nhiều instance nạp cùng key và tạo stampede.
- Dùng key thiếu tenant hoặc quyền truy cập, gây rò rỉ dữ liệu.
- Không xử lý tombstone, khiến dữ liệu đã xóa xuất hiện lại.
- Chỉ kiểm tra cache server, không kiểm tra response qua ứng dụng.

## 16. Checklist xác minh phục hồi cache

- [ ] Source of truth và quy tắc xác định dữ liệu có thẩm quyền đã rõ.
- [ ] Chiến lược phục hồi (flush, warm-up hoặc verify entry) phù hợp từng loại dữ liệu.
- [ ] Snapshot/generation cũ không được phục vụ nếu không còn hợp lệ.
- [ ] Entry được kiểm tra version, schema, phạm vi key và checksum khi cần.
- [ ] Invalidation và update nguồn không tạo stale refill race.
- [ ] TTL, negative cache và tombstone xử lý đúng update/xóa.
- [ ] Warm-up/refill có giới hạn concurrency, backoff và chống cache stampede.
- [ ] Tenant, người dùng và quyền truy cập được phân tách trong key và response.
- [ ] Cache miss/failure không làm source of truth quá tải.
- [ ] Request qua ứng dụng trả dữ liệu khớp source of truth theo tiêu chí.
- [ ] Hit rate, latency, invalidation và tải nguồn chính trở về vùng chấp nhận được.
- [ ] Bằng chứng đủ để xác định generation, revision và thời điểm cache recovered.

Phục hồi cache đáng tin cậy không phải là đưa mọi entry cũ trở lại bộ nhớ. Đó là quá trình chỉ cho phép dữ liệu có nguồn gốc và phiên bản hợp lệ được phục vụ, đồng thời nạp lại có kiểm soát và ngăn các request cũ ghi đè trạng thái mới. Khi kiểm thử cả tính đúng của entry, thứ tự cập nhật/invalidation và tải phát sinh trong quá trình warm-up, nhóm có thể phục hồi hiệu năng mà không đánh đổi tính toàn vẹn dữ liệu.
