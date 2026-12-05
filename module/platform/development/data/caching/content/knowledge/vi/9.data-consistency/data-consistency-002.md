# Xác định cửa sổ dữ liệu cũ theo từng nghiệp vụ

> **Module:** DATA_CACHING · **Chương:** Nhất quán dữ liệu
>
> Cache được dùng để giảm độ trễ và tải nguồn, nhưng một bản sao có thể không còn phản ánh thay đổi mới nhất ở nguồn có thẩm quyền. Câu hỏi thiết kế không chỉ là “TTL bao nhiêu giây?” mà là: **Sau khi dữ liệu thay đổi, từng hành động nghiệp vụ được phép quan sát phiên bản cũ trong bao lâu, với hậu quả và cách ứng xử nào?** Bài này hướng dẫn xác định ngân sách dữ liệu cũ (*staleness budget*), chọn đường đọc Caffeine/Redis/Spring Cache phù hợp và chứng minh kết quả qua đo lường.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt **tuổi của bản sao**, **độ trễ lan truyền**, **cửa sổ dữ liệu cũ**, **TTL** và **invalidation**.
2. Phân loại các ca sử dụng theo mức độ chấp nhận dữ liệu cũ: hiển thị thông tin, cá nhân hóa, quyền truy cập, xác nhận giao dịch và báo cáo.
3. Viết hợp đồng độ mới có đối tượng áp dụng, điểm bắt đầu/kết thúc, giới hạn, ngoại lệ khi nguồn lỗi, nguồn có thẩm quyền và cách xác minh.
4. Tính toán ngân sách xuyên qua nguồn, replica, event, Caffeine L1, Redis L2 và các cache bên ngoài mà không nhầm “TTL cấu hình” với bảo đảm đầu cuối.
5. Chọn phương án bypass, TTL, invalidation, versioned key, refresh hoặc stale-while-revalidate theo mức rủi ro.
6. Thiết lập metrics, test concurrency và kiểm thử sự cố để phát hiện dữ liệu cũ vượt ngân sách.

## 2. Dữ liệu “cũ” được định nghĩa theo điều gì?

Giả sử nguồn có thẩm quyền đang giữ sản phẩm revision 8. Redis vẫn giữ revision 7, Caffeine tại một instance còn revision 6. Một cache hit ở Redis hoặc Caffeine **có thể nhanh** nhưng chưa chắc **đủ mới** đối với yêu cầu hiện tại.

Có ít nhất bốn khái niệm khác nhau:

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Tuổi bản sao (snapshot age)** | Thời gian từ lần tải/xác minh bản cache đến thời điểm đọc | Cache được nạp cách đây 80 giây |
| **Độ trễ sao chép (replication lag)** | Khoảng thời gian hoặc khoảng version một replica đi sau nguồn | Replica DB chưa thấy commit mới 3 giây trước |
| **Độ trễ invalidation (invalidation lag)** | Khoảng từ thay đổi nguồn đến khi bản cũ bị vô hiệu ở các đường đọc liên quan | Event mất 2 giây đến Redis, 5 giây tới một L1 |
| **Cửa sổ dữ liệu cũ (staleness window)** | Khoảng sau khi thay đổi đã có hiệu lực ở nguồn mà một đường đọc vẫn có thể trả trạng thái **trước thay đổi đó** | Giá được sửa lúc 10:00:00 nhưng tới 10:00:40 API vẫn có thể trả giá cũ |

**Tuổi snapshot không đồng nhất với độ cũ so với nguồn.** Một giá trị được nạp 20 phút trước vẫn chính xác nếu nguồn không có thay đổi nào. Ngược lại, một giá trị mới nạp vài mili giây trước từ replica đang chậm có thể đã cũ so với primary ngay từ khi được lưu.

Vì vậy, phải phân biệt hai loại hợp đồng:

- **Max snapshot age:** chỉ sử dụng cache khi lần đọc/xác minh nguồn gần nhất chưa quá một ngưỡng, ví dụ 30 giây. Đây là điều kiện có thể kiểm tra bằng metadata của cache, nhưng **không tự bảo đảm** không cũ so với nguồn.
- **Max staleness after change:** sau khi thay đổi có hiệu lực ở nguồn, mọi đường đọc thuộc phạm vi cam kết phải hội tụ sang phiên bản mới trong một khoảng, ví dụ 60 giây. Đây là hợp đồng nghiệp vụ mạnh hơn, cần đo đường truyền thay đổi và kiểm soát bản cũ tái xuất hiện.

Nếu hành động yêu cầu dữ liệu mới nhất tại thời điểm quyết định, việc đặt max staleness bằng 0 là cách biểu đạt yêu cầu, **không phải cam kết có thể đạt bằng cache TTL bằng 0**. Phải dùng giao dịch/điều kiện đồng thời tại nguồn phù hợp.

### Điểm bắt đầu và kết thúc của cửa sổ

Quy ước cho một thay đổi revision `r+1`:

~~~text
t_commit      : thay đổi r+1 commit/được công nhận ở nguồn có thẩm quyền
t_first_fresh : một đường đọc đầu tiên nhìn thấy r+1
t_all_fresh   : mọi đường đọc trong phạm vi cam kết không còn trả r

staleness_window = t_all_fresh - t_commit
~~~

`t_first_fresh` thường **nhỏ hơn** `t_all_fresh`. Một instance nhận invalidation trước không nói lên các instance còn lại đã đồng bộ. Nếu hợp đồng chỉ áp dụng cho một luồng đọc hay một người dùng cụ thể, phải nêu phạm vi thay vì khẳng định “mọi request”.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as DB Primary
    participant E as Event/Outbox
    participant R as Redis L2
    participant L as Caffeine L1
    participant Q as Reader
    W->>D: Update revision 8
    D-->>W: COMMIT tại t0
    E->>R: Invalidate revision 7
    R-->>E: ACK
    Q->>L: GET product
    L-->>Q: Có thể vẫn trả revision 7
    E->>L: Invalidate L1
    Q->>L: GET product
    L->>R: Miss; GET revision mới
    R->>D: Load nếu miss
    D-->>R: Revision 8
    R-->>L: Revision 8
    L-->>Q: Revision 8
~~~

Sơ đồ minh họa một khả năng xảy ra, **không phải** bảo đảm thứ tự event tự nhiên. Nếu listener chậm, thất lạc hoặc reader ghi lại snapshot cũ sau invalidation thì `t_all_fresh` có thể lâu hơn dự kiến. Cần thiết kế khả năng khôi phục, fencing và cách đo.

## 3. Không có một cửa sổ đúng cho mọi nghiệp vụ

Cùng một đối tượng sản phẩm có thể xuất hiện trên trang danh mục và trong bước thanh toán. Hai đường đọc có **hậu quả sai lệch khác nhau**, vì vậy không nên dùng một TTL và một cam kết độ mới chung.

| Nghiệp vụ / hành động | Ví dụ ngân sách để thảo luận | Hậu quả nếu quá cũ | Hướng thiết kế |
| --- | --- | --- | --- |
| Nội dung giới thiệu, bài viết công khai | Có thể cho phép vài phút sau khi xuất bản | Người đọc nhìn thấy nội dung chưa cập nhật | TTL + invalidation khi publish; đo độ trễ toàn tuyến |
| Thẻ sản phẩm, ảnh đại diện | Có thể cho phép 1–5 phút tùy chính sách | Thông tin hiển thị lệch thực tế | Cache projection nhỏ, version và TTL theo ngữ cảnh |
| Giá **tham khảo** trên danh mục | Có thể cho phép vài giây đến vài chục giây nếu được thông báo rõ | Người dùng thấy giá chưa cập nhật | TTL ngắn, event invalidation; không dùng làm giá chốt giao dịch |
| Giá **áp dụng khi thanh toán** | Không chấp nhận dùng giá hiển thị cũ để chốt | Giao dịch sai số tiền | Tính/kiểm chứng theo quy tắc tại nguồn ở thời điểm commit |
| Số lượng tồn kho **hiển thị** | Có thể chấp nhận độ trễ ngắn theo UX | Báo còn hàng dù vừa hết | Cache có giới hạn độ mới; ghi chú “có thể thay đổi” nếu phù hợp |
| Giữ tồn kho / xác nhận đặt hàng | Không dựa vào snapshot cache cũ | Bán vượt tồn, oversell | Điều kiện cập nhật nguyên tử/giao dịch nguồn |
| Quyền truy cập bị thu hồi | Phụ thuộc yêu cầu bảo mật; có trường hợp cần hiệu lực ngay | Người không còn quyền vẫn thấy dữ liệu | Kiểm tra từ nguồn/phiên bản quyền đáng tin; fail closed khi cần |
| Cài đặt giao diện không nhạy cảm | Có thể cho phép vài phút | Hiển thị lựa chọn chưa mới | Cache theo user/tenant, invalidation sau cập nhật |
| Gợi ý sản phẩm | Có thể cho phép hàng phút hoặc giờ, tùy mục đích | Đề xuất kém cập nhật | Snapshot theo version/batch, refresh có kiểm soát |
| Dashboard phân tích không thời gian thực | Gắn với kỳ làm mới, ví dụ mỗi 15 phút | Người dùng hiểu sai độ mới của báo cáo | Hiển thị `asOf`, định nghĩa watermark/kỳ dữ liệu |
| Trạng thái thanh toán / số dư dùng để quyết định | Không dựa vào cache snapshot để ra quyết định | Trừ tiền hai lần, quyết định sai | Nguồn có thẩm quyền, idempotency và transaction |

**Các ngưỡng trong bảng đều là ví dụ giả định, không phải SLA mặc định của ngành.** Từng sản phẩm phải đặt mức cụ thể dựa trên nghiệp vụ, rủi ro, pháp lý nếu có, trải nghiệm người dùng và năng lực hạ tầng. Cùng một ca sử dụng ở hai tổ chức có thể có ngân sách khác nhau.

### Phân loại theo hành động, không chỉ theo bảng dữ liệu

Ví dụ một bảng `product` có các trường `name`, `price` và `stock`. Không nên kết luận “toàn bộ product được cache 5 phút” rồi để cả API danh mục và API chốt đơn hàng dùng chung snapshot. Hãy tách:

1. `ProductCard`: dữ liệu hiển thị có giới hạn độ cũ hợp lý.
2. `ProductPriceQuote`: báo giá có thời hạn và điều kiện riêng, có thể cần ký/version theo hợp đồng.
3. `PlaceOrder`: đường ghi/kiểm tra điều kiện nguồn; cache không là nơi xác nhận tồn kho hoặc số tiền cuối cùng.

Điều này còn ảnh hưởng đến **cache key, value schema, TTL, eviction và invalidation**. Chia ca sử dụng theo ngữ nghĩa đúng thường hữu ích hơn chỉ tăng RAM hoặc giảm TTL một cách đồng loạt.

## 4. Cách lập hợp đồng cửa sổ dữ liệu cũ

Một yêu cầu “cache phải mới” rất khó kiểm thử. Hãy biến nó thành hợp đồng có thể đo:

| Thành phần hợp đồng | Cần ghi rõ |
| --- | --- |
| **Đối tượng và hành động** | Đường API/use case nào, đọc để hiển thị hay để quyết định? |
| **Nguồn có thẩm quyền** | DB primary, hệ thống upstream, snapshot đã chốt hay event stream nào? |
| **Điểm bắt đầu** | Commit thành công, publish được xác nhận, mốc sự kiện nghiệp vụ hoặc kỳ báo cáo? |
| **Phạm vi reader** | Một phiên làm việc, một tenant, mọi instance, một vùng địa lý hay toàn bộ CDN? |
| **Giới hạn dữ liệu cũ** | Trong tối đa bao nhiêu giây/phút sau sự kiện phải không còn quan sát bản trước? |
| **Đường quyết định quan trọng** | Có cho dùng cache hay phải bypass/kiểm tra tại nguồn? |
| **Nguồn lỗi / event chậm** | Được trả stale trong bao lâu, có gắn cờ không, khi nào fail closed? |
| **Đo lường** | Revision gap, commit-to-visible lag, số request stale vượt ngưỡng, p95/p99 |
| **Trách nhiệm vận hành** | Ai sửa invalidation lag, quy trình rollback và cảnh báo ra sao? |

Ví dụ một hợp đồng dễ kiểm tra:

> Sau khi một mô tả sản phẩm được publish thành công tại nguồn, API danh mục của cùng tenant phải không còn trả revision trước publish sau tối đa 60 giây ở các instance phục vụ công khai. Trong 60 giây đầu có thể trả bản cũ; dữ liệu đọc để chốt giao dịch không sử dụng cache danh mục. Nếu kênh invalidation hỏng, hệ thống phải có TTL/fallback phù hợp và cảnh báo trước khi vi phạm cam kết.

Văn bản trên chỉ là ví dụ minh họa. Khi áp dụng thực tế cần làm rõ CDN, read replica và các hệ thống tiêu thụ khác có thuộc phạm vi cam kết không. Một yêu cầu chỉ nhìn từ một node trong staging chưa chứng minh toàn cụm đã hội tụ.

## 5. Từ hậu quả nghiệp vụ đến ngân sách kỹ thuật

Quy trình quyết định:

1. **Xác định hệ quả của dữ liệu cũ:** gây bất tiện, mất lòng tin, thất thoát tiền, lỗi bảo mật hay vi phạm yêu cầu bắt buộc?
2. **Xác định thời điểm thay đổi có hiệu lực:** commit DB, chuyển trạng thái đơn hàng, publish nội dung, cập nhật quyền, hết kỳ báo cáo.
3. **Liệt kê đường đọc:** web, mobile, API, batch, worker, CDN, L1 Caffeine, Redis và các bản replica.
4. **Thống nhất ngân sách và ngoại lệ:** ví dụ 30 giây ở màn hình, 0 giây *tại bước quyết định có kiểm tra đồng thời ở nguồn*, 10 phút cho nội dung gợi ý.
5. **Đặt chính sách ở từng tầng:** TTL, invalidation, revision, refresh, routing nguồn, retry và failover.
6. **Chọn cách chứng minh:** test cạnh tranh, số đo commit-to-visible, sampling so sánh revision, quan sát thất bại event.

Một bảng đánh giá rủi ro giản lược:

| Mức rủi ro | Hậu quả thường gặp | Chính sách ưu tiên |
| --- | --- | --- |
| Thấp | Nội dung trang ít thay đổi, gợi ý không quyết định giao dịch | TTL tương đối dài, refresh nền nếu có lợi |
| Trung bình | Giá tham khảo, trạng thái đơn hàng để theo dõi | TTL ngắn hơn, invalidation và revision; hiển thị thời điểm cập nhật |
| Cao | Truy cập dữ liệu theo quyền, quy trình có ràng buộc thời gian | Invalidation đáng tin, kiểm tra phiên bản, đường nguồn khi yêu cầu |
| Không chấp nhận dữ liệu cũ tại quyết định | Chốt số dư, giữ hàng, thay đổi quyền cần hiệu lực ngay | Điều kiện giao dịch ở nguồn, không quyết định từ cache |

**Chú ý:** “Không chấp nhận stale” không có nghĩa một phép `SELECT` đơn lẻ trước khi ghi sẽ đủ an toàn. Nguồn có thể thay đổi giữa lúc đọc và ghi; cần dùng transaction isolation, conditional update, locking, version/CAS hoặc cơ chế đồng thời phù hợp với yêu cầu.

## 6. TTL là một tham số, không phải bảo đảm độ mới đầu cuối

### 6.1. Vì sao TTL bằng 120 giây chưa chắc đáp ứng SLA 120 giây?

Giả sử lúc 10:00:00 service đọc bản revision 5 từ primary và ghi cache Redis với TTL 120 giây. Lúc 10:00:01, primary commit revision 6. Nếu không có invalidation, cache có thể tiếp tục trả revision 5 gần hết hai phút còn lại. Trong giả định **đọc nguồn trực tiếp, không lag, không refresh từ bản cũ, không có stale fallback và TTL không gia hạn trên hit**, cửa sổ stale xấu nhất có thể tiệm cận TTL.

Nhưng hãy đổi tình huống:

~~~text
t=00:00  Primary đang ở revision 6
t=00:05  Replica vẫn ở revision 5
t=00:05  Loader đọc replica, ghi revision 5 vào Redis TTL 120 giây
t=00:06  API hit Redis và trả revision 5
t=02:05  Redis key mới hết hạn (theo thời điểm nạp)
~~~

Nếu replica lag, cửa sổ stale sau primary commit có thể lớn hơn TTL cấu hình. Nếu lần nạp tiếp theo vẫn đi tới nguồn chậm hoặc stale-while-revalidate cho phép phục vụ bản cũ sau TTL, ngân sách càng khó được giới hạn.

Một cách **ước lượng bảo thủ** khi các thành phần đều có giới hạn trễ đáng tin và *không có race*:

~~~text
bound_stale ≲ bound_source_visibility
            + bound_cache_residence
            + bound_extra_stale_fallback

Ví dụ minh họa:
replica visibility <= 4 giây
cache residence    <= 60 giây kể từ lần nạp
extra stale        = 0 giây
=> ước lượng biên bảo thủ khoảng 64 giây
~~~

Đây **không phải định lý bảo đảm** chỉ dựa trên việc khai báo các TTL. Phải xem có nhiều tầng L1/L2 cùng kéo dài tuổi snapshot, một reader ghi bản cũ sau invalidation, độ trễ của hệ thống event có giới hạn không và tất cả đường đọc có tuân cùng quy tắc hay không.

### 6.2. Expire-after-write, expire-after-access và refresh

| Chính sách | Hành vi | Tác động đến cửa sổ stale |
| --- | --- | --- |
| **Expire-after-write** | Hết hạn sau một khoảng kể từ lần ghi/cập nhật theo định nghĩa provider | Có thể đặt cận trên tuổi bản cache tại một tầng nếu loader đọc đúng nguồn |
| **Expire-after-access** | Thời hạn có thể được gia hạn bởi các lần truy cập | Key nóng có thể sống rất lâu dù nguồn đã đổi; rủi ro với SLA “sau commit tối đa N giây” |
| **Refresh-after-write** | Sau ngưỡng, provider có thể làm mới trên truy cập/luồng nạp | Có thể tiếp tục dùng bản cũ khi làm mới; cần kiểm tra chính sách lỗi và thời hạn stale cứng |
| **TTL có jitter** | TTL các key khác nhau được thay đổi ngẫu nhiên trong khoảng phù hợp | Giảm hết hạn đồng loạt; **không tự làm dữ liệu mới hơn** |
| **Invalidation sau commit** | Xóa/bỏ hiệu lực các bản liên quan khi nguồn cập nhật | Giảm cửa sổ stale nếu event được xử lý đầy đủ, không bị race |
| **Versioned keys** | Phân tách khóa theo revision/epoch hiện hành | Có thể tránh phục vụ bản cũ nếu reader xác định revision hiện hành từ nơi đáng tin |

Kéo dài TTL để tăng hit rate có thể làm dữ liệu cũ lâu hơn. Rút ngắn TTL để giảm stale có thể khiến nguồn chịu nhiều miss, đặc biệt khi một loạt key nóng cùng hết hạn. **TTL, eviction, invalidation và chống cache stampede** phải được thiết kế chung, không tối ưu từng con số riêng lẻ.

### 6.3. Negative caching cũng có cửa sổ stale

Cache kết quả “không tìm thấy” trong 30 giây có thể giảm tải nguồn cho các ID không tồn tại. Nhưng ngay sau khi đối tượng được tạo, một bản not-found còn TTL sẽ **che khuất đối tượng mới**. Vì vậy phải định nghĩa cửa sổ stale của trạng thái không tồn tại và invalidation sau thao tác tạo.

Không đồng nhất `not found` với `forbidden` hoặc nguồn timeout. Kết quả 403 phụ thuộc quyền và ngữ cảnh bảo mật; nguồn 500/timeout không chứng minh đối tượng không tồn tại. Negative cache có TTL ngắn và key đúng scope cũng cần tránh gây lộ sự tồn tại của tài nguyên nhạy cảm.

## 7. Tính ngân sách độ mới xuyên qua nhiều tầng

Một request có thể đi qua:

~~~text
Browser/CDN  ->  API  ->  Caffeine L1  ->  Redis L2  ->  Read replica
                                                     ->  DB primary
                          ^
                     Invalidation event từ outbox/CDC
~~~

Khi primary commit revision mới, những thứ phải xét gồm:

- **Nguồn đọc:** Nếu loader lấy từ replica, bản vừa nạp có thể chưa phản ánh commit.
- **L1 tại từng instance:** L1 có thể tiếp tục hit mà không hỏi L2, ngay cả sau khi Redis invalidation thành công.
- **L2 Redis:** Redis là bản sao; ACK cho `DEL` không đồng nghĩa mọi L1/CDN đã xóa.
- **CDN/browser:** HTTP cache có vòng đời riêng, không chịu sự điều khiển tự động của Spring Cache.
- **Event:** Outbox/CDC/queue có độ trễ, retry, event trùng, đến sai thứ tự hoặc bị kẹt.
- **Race:** Reader đã lấy bản cũ trước commit có thể ghi nó vào cache sau khi writer invalidate.

### Ví dụ ngân sách 30 giây

Sản phẩm yêu cầu mọi API công khai thuộc một vùng không còn trả bản cũ quá 30 giây sau commit. Nhóm đặt các mục tiêu *nội bộ giả định*:

| Thành phần | Ngân sách dự kiến | Điều kiện kiểm chứng |
| --- | --- | --- |
| Transaction commit → outbox worker thấy event | 2 giây | Đo event age và backlog p99, có xử lý sự cố |
| Worker → Redis invalidation | 3 giây | Đo từ commit đến Redis key không còn/đổi revision |
| Worker → mọi Caffeine L1 trong vùng | 5 giây | Kiểm tra từng instance và khả năng bỏ sót event |
| Đọc nguồn sau miss | Phải thấy revision hiện hành theo hợp đồng | Đọc primary hoặc replica có cơ chế kiểm tra mốc commit |
| Dự phòng khi event lỗi | TTL cứng không quá 25 giây tại đường đọc liên quan | Chứng minh TTL không gia hạn mãi và không có race kéo dài bản cũ |

**Đây chưa phải bằng chứng đáp ứng 30 giây.** Nếu cache được làm mới bằng snapshot cũ sau invalidation, key L1/Redis có TTL độc lập hoặc listener gặp lỗi không giới hạn, cửa sổ stale thực tế có thể vượt con số trong bảng. Cần thử nghiệm thời điểm commit sát ngay trước lần ghi cache, lỗi event và các instance không hoạt động tại thời điểm phát.

Không cộng ngây thơ TTL của mọi tầng: nếu L1/L2 cùng hết hạn tuyệt đối và dùng một revision thống nhất, các thời hạn có thể chồng lấn. Nhưng nếu mỗi tầng nạp lại từ **bản sao cũ** và khởi động TTL mới thì các cửa sổ có thể **nối tiếp nhau**. Tính được cận chỉ khi nắm rõ thứ tự và điều kiện gia hạn.

### Điều kiện để tính được một cận đáng tin

Muốn hứa “không quá 30 giây” cho toàn tuyến, ít nhất phải có:

1. Mốc thời gian/phiên bản nguồn đáng tin và thời điểm commit rõ ràng.
2. Mức nhất quán nguồn đọc đã được xác định; lag replica có giới hạn hoặc có đường bypass.
3. Chính sách cache từng tầng có giới hạn tuyệt đối khi cần; không refresh từ bản cũ thành bản “mới” vô hạn.
4. Invalidation và giải pháp khi event thất lạc; chống reader ghi lại revision cũ.
5. Sự đồng nhất key theo tenant, locale, quyền, phiên bản schema và các tham số ảnh hưởng value.
6. Kiểm thử và metrics trên toàn bộ tập reader nằm trong phạm vi SLA.

## 8. Chọn chiến lược theo độ nghiêm ngặt của nghiệp vụ

| Loại hợp đồng | Cách thực hiện gợi ý | Khả năng trả stale | Chi phí/đánh đổi |
| --- | --- | --- | --- |
| **Quyết định giao dịch cần trạng thái hiện hành** | Bypass cache tại bước quyết định; giao dịch/conditional update tại nguồn | Không chấp nhận dùng snapshot cũ làm cơ sở | Tăng tải nguồn và độ trễ; cần kiểm soát concurrency |
| **Read-your-writes cho người vừa cập nhật** | Trả snapshot vừa commit hoặc đọc primary theo session/operation | Không được trả revision trước commit của chính người đó theo hợp đồng | Route/affinity hoặc metadata revision, đôi khi phải bỏ cache |
| **Bounded staleness** | TTL phù hợp + invalidation + revision guard + monitor | Cho phép bản trước commit tối đa một ngưỡng rõ | Phức tạp event, tranh chấp và failure mode |
| **Eventual consistency không có hạn cứng** | Cache-aside TTL, invalidation best effort | Có thể cũ trong giai đoạn hội tụ | Đơn giản hơn nhưng không nên dùng cho yêu cầu hard deadline |
| **Soft/hard freshness với stale-while-revalidate** | Dùng bản đã qua soft threshold trong lúc refresh; cấm vượt hard threshold | Chỉ trong cửa sổ stale được cho phép | Phải kiểm soát refresh lỗi, stampede và tuổi bản sao |
| **Snapshot/đối soát theo kỳ** | Chốt và đặt nhãn version/kỳ dữ liệu, hiển thị `asOf` | Dữ liệu không phải thời gian thực nhưng đúng snapshot được công bố | Cần giải thích rõ watermark, kỳ cập nhật, tình trạng hoàn tất |

**Lưu ý:** “Có thể cũ” là một cam kết có điều kiện, không phải sự cho phép bỏ qua lỗi bảo mật hoặc trộn dữ liệu tenant. Nếu quyền đã bị thu hồi và chính sách yêu cầu áp dụng ngay, không cho dùng một bản quyền còn TTL như chứng cứ người gọi vẫn được phép xem nội dung.

### Soft TTL và hard TTL

Một thiết kế có thể quy định:

~~~text
softFreshUntil = fetchedAt + 20 giây
hardUseUntil   = fetchedAt + 60 giây

0..20s    : Có thể trả cache theo chính sách
20..60s   : Có thể tạm trả cache và trigger refresh nếu nghiệp vụ cho phép
>60s      : Không trả snapshot đó; nạp nguồn hoặc lỗi/fallback đúng hợp đồng
~~~

Hai mốc là ví dụ về **tuổi kể từ lúc đọc/xác minh nguồn**, chưa tự bảo đảm max staleness sau commit. Nếu lần fetch đi vào replica lag, hoặc cache metadata `fetchedAt` được gia hạn mà không có xác minh nguồn đáng tin, hard threshold có thể đánh lừa người vận hành.

Khi nguồn không sẵn sàng ở mốc hard TTL, **không tự ý kéo dài thời gian trả stale** chỉ để giữ API hoạt động. Hãy xác định trước lựa chọn: lỗi có kiểm soát, nguồn đọc thay thế với bảo đảm phù hợp, hoặc dùng stale thêm trong một ngân sách rủi ro riêng đã được duyệt.

## 9. Lưu version và thời điểm quan sát trong cache value

Một cache value có cấu trúc rõ giúp điều tra độ mới:

~~~json
{
  "schemaVersion": 2,
  "tenantId": 42,
  "productId": 982,
  "sourceRevision": 18,
  "sourceUpdatedAt": "2026-12-05T02:00:00Z",
  "sourceObservedAt": "2026-12-05T02:00:02Z",
  "title": "Sổ tay phiên bản mới"
}
~~~

| Field | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `schemaVersion` | Cấu trúc serializer/value | Không phải revision nội dung ở DB |
| `sourceRevision` | Số version nghiệp vụ tăng đơn điệu theo đối tượng | Cần cơ chế tạo revision đáng tin và xử lý xung đột |
| `sourceUpdatedAt` | Mốc cập nhật nguồn đã được xác nhận | Không dùng đơn thuần làm tuổi stale nếu đối tượng chưa đổi nhiều năm |
| `sourceObservedAt` | Lúc loader đọc/xác minh value từ nguồn | Chỉ là thời điểm quan sát; không chứng minh giá trị là phiên bản hiện hành nếu đọc từ replica lag |
| `tenantId` / ID | Phạm vi của value | Cần kiểm tra key/value và quyền; tránh tái dùng chéo tenant |

Khi một service lấy revision hiện hành từ nơi có thẩm quyền, có thể so sánh `cached.sourceRevision` với revision đó. Nếu không đọc revision mới từ đâu, **không thể chỉ nhìn version nằm trong cache mà biết nó đã cũ so với nguồn hay chưa**.

### Đồng hồ và tính toán thời gian

Thời điểm tạo ở nhiều máy có thể lệch vì đồng hồ không đồng bộ. Khi đo end-to-end commit-to-visible, nên dùng mốc commit/sequence đáng tin tại nguồn; nếu dùng thời gian thực trên nhiều node, cần giám sát clock skew. Đối với thời hạn trong cùng process, clock monotonic thường phù hợp để đo elapsed time; đối với dữ liệu lưu chia sẻ Redis, cần một quy ước timestamp và nguồn đồng hồ rõ.

Việc lấy `now - sourceUpdatedAt` không bằng “độ trễ dữ liệu cũ”: nếu sản phẩm chưa sửa trong một năm, bản cache mới đọc có `sourceUpdatedAt` rất cũ nhưng vẫn đúng. Độ cũ thực sự chỉ xuất hiện khi có một phiên bản **mới hơn đã có hiệu lực** mà reader vẫn dùng bản trước.

## 10. Thực hành Caffeine: tách đường đọc hiển thị và đường quyết định

Ví dụ dưới đây cho thấy **hai nghiệp vụ trên cùng một sản phẩm không nên dùng cùng mức bảo đảm**. Thẻ sản phẩm hiển thị có thể đọc qua cache trong giới hạn tuổi snapshot; bước xác nhận đơn hàng phải dùng thao tác nhất quán tại nguồn.

Giả sử source cung cấp revision và thao tác xác nhận có kiểm soát đồng thời. Các record là giá trị bất biến của Java 17+:

~~~java
// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        long sourceRevision,
        String title,
        String displayPrice
) {}
~~~

~~~java
// CachedCard.java
import java.time.Instant;

public record CachedCard(
        ProductCard value,
        Instant sourceObservedAt
) {}
~~~

Đường đọc minh họa:

~~~java
// ProductReadService.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ProductReadService {
    private static final Duration MAX_SNAPSHOT_AGE =
            Duration.ofSeconds(30);

    private final ProductRepository repository;
    private final Clock clock;
    private final Cache<String, CachedCard> displayCache =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(MAX_SNAPSHOT_AGE)
                    .build();

    public ProductReadService(ProductRepository repository, Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    public ProductCard displayCard(long tenantId, long productId) {
        // tenantId phải được xác thực/ủy quyền ở ranh giới gọi service.
        String key = tenantId + ":" + productId;
        CachedCard cached = displayCache.getIfPresent(key);
        Instant now = clock.instant();
        if (cached != null
                && !now.isAfter(cached.sourceObservedAt()
                        .plus(MAX_SNAPSHOT_AGE))) {
            return cached.value();
        }

        // Chỉ minh họa: một DB primary hoặc nguồn có bảo đảm được chọn.
        ProductCard fresh = repository.loadDisplayCardFromPrimary(
                tenantId, productId);
        displayCache.put(key, new CachedCard(fresh, clock.instant()));
        return fresh;
    }

    public ConfirmedOrder confirmPurchase(
            long tenantId, long productId, int quantity) {
        // Thực hiện kiểm tra giá/tồn kho và cập nhật nguyên tử tại nguồn.
        // Không sử dụng displayCache làm cơ sở chốt giao dịch.
        return repository.confirmAtomically(tenantId, productId, quantity);
    }
}
~~~

Giả định `ProductRepository` và `ConfirmedOrder` là các kiểu nghiệp vụ do ứng dụng cung cấp; cần import/dependency phù hợp, kiểm tra quyền và transaction cụ thể. Mã trên giúp thấy **tách mục đích đọc**, chưa phải triển khai production:

- `MAX_SNAPSHOT_AGE` là giới hạn từ **lần quan sát nguồn**, không phải chứng minh bản hiển thị không cũ so với một commit vừa diễn ra.
- `Clock` được đưa vào để kiểm thử. Trong production, cần xác định khi nào `sourceObservedAt` phản ánh quan sát đáng tin; nếu đọc replica lag, snapshot vẫn có thể cũ.
- `getIfPresent` rồi `load` rồi `put` chưa coalescing nhiều request miss cùng key; có thể xảy ra cache stampede. Nếu thêm loader đồng bộ, vẫn cần xử lý race với writer và nhiều instance.
- Một reader đọc revision 7 trước writer commit revision 8 có thể `put` revision 7 sau invalidation. Muốn SLA chặt cần revision fence/epoch, ghi có điều kiện hoặc cơ chế đồng bộ thích hợp.
- Mỗi JVM có Caffeine riêng. Không suy ra invalidation ở instance A đã tác động B/C.
- `confirmAtomically` chỉ là tên mô tả hợp đồng: implementation phải thật sự dùng giao dịch, kiểm tra điều kiện và chống ghi trùng theo nghiệp vụ. Gọi method tên “Atomically” không tự tạo bảo đảm.

### Vì sao không chỉ dùng một method có cờ refresh?

Một method có cờ `force=true` dễ làm người sử dụng nhầm rằng bỏ cache là đủ bảo đảm “đọc mới nhất”. Với nghiệp vụ quan trọng, nên có API/service riêng thể hiện hành động, mức consistency và yêu cầu commit. Còn với đường hiển thị, caching/TTL có thể được thay đổi theo ngân sách chấp nhận stale đã thỏa thuận.

## 11. Spring Cache và Redis: đừng để cấu hình provider quyết định nghiệp vụ

Trong Spring Cache, `@Cacheable` là abstraction để tra và nạp value. TTL thực tế phụ thuộc `CacheManager`; Spring không tự biết thẻ sản phẩm được phép cũ bao lâu hoặc bước thanh toán không được dùng cache.

### 11.1. Cấu hình RedisCacheManager cho một ca đọc được phép stale

~~~java
// CatalogCacheConfig.java - ví dụ Spring Data Redis.
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
@EnableCaching
public class CatalogCacheConfig {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration catalog =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofSeconds(30))
                        .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
                .withInitialCacheConfigurations(
                        Map.of("catalogCards", catalog))
                .build();
    }
}
~~~

Đây là ví dụ cấu hình TTL ở cache name `catalogCards` theo một giả thuyết nghiệp vụ. Trong hệ thống thật, cần **cấu hình serializer an toàn, schema version và key prefix/tenant encoding**, kiểm soát những cache name khác qua default config hoặc chính sách tạo cache riêng. Một cấu hình mặc định không nên bị coi là chính sách cho mọi trường hợp.

### 11.2. Tách method đi qua cache khỏi method đọc nguồn

~~~java
// CatalogDisplayService.java
@Service
public class CatalogDisplayService {
    private final ProductRepository repository;

    public CatalogDisplayService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "catalogCards",
               key = "#p0 + ':' + #p1",
               sync = true)
    public ProductCard display(long tenantId, long productId) {
        return repository.loadDisplayCardFromPrimary(tenantId, productId);
    }
}
~~~

~~~java
// OrderService.java
@Service
public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public ConfirmedOrder placeOrder(
            long tenantId, long productId, int quantity) {
        // Tại đây có kiểm tra quyền, tiền, kho và điều kiện đồng thời.
        return orders.confirmAndCommit(tenantId, productId, quantity);
    }
}
~~~

Mỗi public class nên ở file Java riêng. Các annotation cần import Spring và các kiểu repository/DTO thật. Đây là **mẫu minh họa ranh giới nghiệp vụ**, không phải mã trọn vẹn của một checkout. Bật transaction management, cấu hình datasource và bảo đảm điều kiện cập nhật tại nguồn là trách nhiệm của ứng dụng.

Điểm cần lưu ý:

1. `@Cacheable` không tự gắn TTL nếu provider chưa được cấu hình; không tự làm invalidation khi DB cập nhật.
2. `sync=true` phụ thuộc khả năng của cache implementation; không tự bảo đảm single-flight toàn cụm Redis hoặc khóa phân tán.
3. Spring proxy-based caching yêu cầu lời gọi qua proxy; self-invocation trong cùng bean thường bỏ qua cache advice.
4. Dùng cùng key cho dữ liệu phụ thuộc quyền, locale hoặc tenant khác nhau có thể gây **trả sai phạm vi**, không phải chỉ “stale”. Phải encode đủ ngữ cảnh, kiểm tra ủy quyền trước khi trả kết quả.
5. Một reader cần read-your-writes có thể phải đi đường riêng tới primary hoặc kiểm tra revision; `@Cacheable` không giải quyết vấn đề này.

### 11.3. Redis TTL không phải giới hạn stale được chứng minh

~~~redis
SET catalog:card:v2:tenant:42:id:982 "{...json...}" EX 30
TTL catalog:card:v2:tenant:42:id:982
~~~

`EX 30` quy định vòng đời Redis key kể từ lần ghi, **không** chứng minh reader nhìn thấy revision mới trong tối đa 30 giây sau commit nếu loader đọc replica cũ, có Caffeine L1 sống lâu hơn hoặc dùng stale fallback.

Một lệnh `SET` mới không gắn TTL có thể làm mất expiration đã có, vì vậy cần dùng lệnh ghi kèm TTL hoặc tùy chọn giữ TTL theo chủ đích. Redis `maxmemory-policy` có thể evict một key **trước TTL**; eviction tạo miss nhưng không thay thế invalidation. Chỉ dựa vào Redis `expired_keys`, `evicted_keys` hoặc tỷ lệ hit để kết luận về max staleness là không đủ.

## 12. Cập nhật nguồn, invalidation và race tạo bản cũ

Cache-aside hay dùng trình tự:

~~~text
Writer: DB UPDATE + COMMIT -> Redis DEL key
Reader: cache miss -> DB SELECT -> cache SET key with TTL
~~~

Nhưng hai luồng có thể xen kẽ:

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as DB Primary
    participant W as Writer
    participant C as Redis
    R->>C: GET K
    C-->>R: Miss
    R->>D: SELECT
    D-->>R: Revision 7
    W->>D: UPDATE; COMMIT revision 8
    W->>C: DEL K
    C-->>W: OK
    R->>C: SET K = revision 7, TTL 60s
    Note over C: Cache lại chứa bản cũ sau invalidation
~~~

Ngay cả khi event invalidation đã được gửi **sau commit**, một lần xóa key không loại trừ tình huống reader cũ ghi vào cache muộn. Cách xử lý phải phù hợp hợp đồng:

| Kỹ thuật | Giảm rủi ro gì? | Giới hạn |
| --- | --- | --- |
| TTL cứng ngắn | Giới hạn thời gian dùng bản stale được nạp lại nếu nguồn lần tiếp theo đúng | Không bảo đảm tuyệt đối khi replica lag hoặc cache tiếp tục gia hạn |
| Invalidate sau commit + event/retry | Bỏ bản cũ sau thay đổi và cho hệ thống hội tụ | Event có thể lỗi/chậm; reader ghi muộn có thể tái tạo bản cũ |
| Transactional outbox | Lưu ý định phát event cùng transaction DB | Không tạo commit nguyên tử giữa DB và Redis; vẫn cần idempotency |
| Revision/epoch-based key | Khóa mới tách biệt khóa của revision trước | Reader phải xác định revision hiện hành bằng nguồn đáng tin |
| Conditional cache write/fencing | Ngăn ghi revision thấp hơn mức đã được công bố | Cần atomicity và fence còn tồn tại sau khi xóa key |
| Đọc và kiểm tra tại nguồn khi ra quyết định | Không dựa vào cache snapshot để áp dụng điều kiện nghiệp vụ | Tốn truy vấn/transaction; phải xử lý cạnh tranh đồng thời |

**Cảnh báo về compare-and-set đơn giản:** Nếu writer `DEL` key sau commit, reader đến sau không còn thấy revision 8 ở cache để so sánh. Một kiểm tra “chỉ SET nếu version mới hơn value đang có” chưa chắc chống race này; có thể cần revision fence riêng hoặc một mốc current revision được bảo vệ.

### Đa instance và thay đổi quyền

Khi dùng Caffeine L1 tại A/B/C và Redis L2 dùng chung, Redis `DEL` chỉ tác động L2. Các bản tại L1 vẫn còn nếu không có cơ chế invalidation đến từng node hoặc TTL đủ ngắn theo chính sách. Đối với thu hồi quyền có yêu cầu hiệu lực tức thời, **không coi broadcast event best effort là ranh giới bảo mật duy nhất**; cần cơ chế kiểm tra quyền đáng tin, thu hồi phiên/token hoặc epoch phiên bản quyền được áp dụng đúng tại đường quyết định.

## 13. Đo đúng cửa sổ dữ liệu cũ, không chỉ hit rate

Độ mới là một **kết quả đầu cuối**, vì vậy không thể suy ra từ mỗi TTL hoặc latency của Redis. Để kiểm chứng cam kết “sau commit tối đa 60 giây”, nên kết hợp:

1. **Event ở nguồn:** mỗi thay đổi quan trọng có revision ID/commit marker và thời điểm commit đáng tin, gắn với đối tượng/cụm dữ liệu cần kiểm tra.
2. **Theo dõi invalidation:** ghi nhận lúc event được lưu, phát, nhận và áp dụng ở Redis/L1/CDN.
3. **Quan sát read path:** ở một mẫu request hoặc synthetic probe được kiểm soát, ghi nhận source revision kỳ vọng và revision thực tế trả về.
4. **Đối chiếu hậu kiểm:** tính thời gian từ commit đến lúc các reader thuộc phạm vi yêu cầu không còn trả bản trước.
5. **Cảnh báo theo ngân sách:** cảnh báo event age, replication lag, số lượt stale vượt ngưỡng và tình trạng không thể xác minh độ mới.

### Các metrics nên có

| Metric / nhóm quan sát | Định nghĩa | Tác dụng |
| --- | --- | --- |
| `source_committed_revision` | Revision tại nguồn cho đối tượng/nhóm được phép theo dõi | Căn cứ so sánh bản cache |
| `cache_value_revision` trong tracing có kiểm soát | Revision được một đường đọc trả về | Phát hiện đọc bản trước commit |
| `commit_to_visible_seconds` | Khoảng từ commit đến khi reader thuộc phạm vi thấy bản mới | Đo trực tiếp cửa sổ hội tụ |
| `invalidation_lag_seconds` | Độ trễ từ commit tới xử lý xóa/cập nhật bản cache | Xác định nút thắt event/worker |
| `outbox_oldest_event_age` | Tuổi sự kiện chưa xử lý lâu nhất | Phát hiện invalidation bị kẹt |
| `replica_lag` | Độ trễ tiến độ replica so với nguồn | Phát hiện nạp cache từ nguồn chưa bắt kịp |
| `stale_reads_over_budget` | Số đọc quan sát được trả revision cũ sau deadline | Cảnh báo vi phạm SLO |
| Hit/miss, expired, evicted, cache load errors | Chỉ số hiệu năng và vòng đời | Giải thích vì sao thay đổi chính sách cache ảnh hưởng tải |
| p95/p99 API latency và DB QPS | Chi phí end-to-end/source | Kiểm soát đánh đổi khi rút TTL hoặc bypass |

**Không đưa giá trị từng key, user ID hay token vào nhãn metric có cardinality cao.** Có thể tổng hợp theo cache name, loại nghiệp vụ, phạm vi tenant đã được làm mờ hoặc nhóm độ mới; dùng trace có kiểm soát và sample để đối chiếu revision khi điều tra.

### Hai sai lầm đo lường quan trọng

**Sai lầm 1 — Coi p99 invalidation lag bằng bảo đảm cứng.** Nếu p99 là 10 giây, 1% trường hợp còn lại có thể rất lâu hoặc vô hạn khi event thất lạc. Nếu hợp đồng yêu cầu **mọi** request hội tụ trong 30 giây, phải chứng minh đường failover, mất event và giới hạn trên, không chỉ đưa ra p99 đẹp. Nếu nghiệp vụ chỉ chấp nhận SLO theo tỷ lệ (ví dụ 99,9% sự kiện trong 30 giây), phải viết đúng hợp đồng theo tỷ lệ đó.

**Sai lầm 2 — Lấy `now - cached.sourceUpdatedAt` làm thời gian stale.** Mốc nguồn có thể rất cũ vì bản ghi không thay đổi; không có nghĩa cache sai. Để đo thật sự stale, phải biết nguồn đã có revision mới hơn và reader vẫn thấy revision cũ. Trong môi trường không thể lấy mọi revision từ nguồn ở mỗi request, dùng lấy mẫu, probe và event stream đáng tin thay vì khẳng định tất cả request đã được xác minh.

## 14. Kiểm thử hợp đồng độ mới trong điều kiện lỗi

Chỉ test “chờ hết TTL rồi GET” là chưa đủ. Cửa sổ stale có thể vượt ngưỡng do đồng thời, event lag, nhiều instance hoặc lỗi nguồn. Nên có các bài kiểm thử:

| Kịch bản | Cách thực hiện | Kỳ vọng |
| --- | --- | --- |
| Cache còn revision cũ, nguồn vừa commit | Ghi nguồn, lập tức đọc qua các tầng | Quan sát stale theo đúng ngân sách; bước quyết định không dùng bản cũ |
| Reader đang load trong lúc writer commit | Chặn reader sau SELECT, writer commit + invalidate, sau đó cho reader SET | Không kéo dài cửa sổ vượt hợp đồng hoặc có revision fence |
| Replica chậm đồng bộ | Cố ý làm loader đọc replica chưa bắt kịp | Phát hiện cache value vừa nạp đã stale; route phù hợp nếu cần |
| Mất event invalidation | Ngắt consumer hoặc gây lỗi publish/ack | Cơ chế retry/outbox/TTL đảm bảo hội tụ trong giới hạn đã công bố |
| L1 A được invalidate, L1 B không nhận event | Đọc từ cả hai instance | Không khẳng định toàn cụm mới nếu B còn trả bản cũ quá deadline |
| Redis restart/cache cold | Cache miss hàng loạt | Nạp nguồn có giới hạn, không stampede gây quá tải |
| Hàng nghìn key cùng TTL | Cho hết hạn cùng lúc trong tải cao | Jitter/coalescing hoặc bảo vệ nguồn hoạt động |
| Nguồn timeout sau soft threshold | Dùng chính sách stale-while-revalidate | Chỉ trả stale trong khoảng được phép; sau hard threshold xử lý đúng hợp đồng |
| Negative cache cho ID mới | Nạp not-found rồi tạo đối tượng ở nguồn | Không ẩn đối tượng mới quá ngân sách được phép |
| Thu hồi quyền truy cập | Tạo session, cache quyền cũ, sau đó thu hồi | Không phục vụ dữ liệu trái chính sách quyền mới |
| User đọc sau khi tự cập nhật | Commit xong, đọc ngay ở instance khác | Read-your-writes theo hợp đồng |
| Event revision 9 đến trước revision 8 | Mô phỏng event giao sai thứ tự | Revision 8 không ghi đè phiên bản 9 đã hợp lệ |
| Cache value có schema cũ | Triển khai hai phiên bản cùng lúc | Reader xử lý value không tương thích an toàn; không trả dữ liệu sai nghĩa |

Với kiểm thử concurrency, có thể dùng barrier/latch ở các mốc SELECT, COMMIT, DEL, SET để **chủ động tái tạo thứ tự** tạo stale-write race. Một kiểm thử tuần tự trên laptop rất dễ bỏ sót lỗi. Khi thử nghiệm failure injection, sử dụng môi trường kiểm soát, không tạo lỗi cố ý trên dữ liệu khách hàng thật.

### Cách xác minh một hợp đồng “≤ 60 giây”

Một bài test có thể:

1. Nạp revision 7 vào tất cả tầng, xác nhận API đang trả 7.
2. Commit revision 8 và ghi timestamp/sequence ở nguồn.
3. Trong 60 giây tiếp theo, probe các instance/vùng thuộc phạm vi. Trong khoảng được phép stale, có thể thấy 7; sau deadline, **không probe nào** được trả 7 nếu hợp đồng là tuyệt đối.
4. Thử lại khi consumer event bị chậm, Redis vừa khởi động lại, một instance không nhận invalidation và có reader đang load.
5. Ghi nhận vi phạm; tìm bằng chứng source lag, lost event, invalidation race hoặc route còn cache khác.

Một lần chạy test không chứng minh không tồn tại race trong mọi lịch chạy. Kết hợp deterministic fault tests, so sánh trạng thái phiên bản thực, đo dài hạn và thiết kế giới hạn trên bằng invariant phù hợp.

## 15. Tình huống thực hành: tự xác định ngân sách

### Tình huống A — Nội dung khóa học vừa publish

Một giảng viên sửa mô tả khóa học. Nhóm sản phẩm chấp nhận trang công khai còn bản trước tối đa **2 phút** sau khi publish. Kiến trúc gồm Redis L2 dùng chung, Caffeine L1 ở nhiều instance và một CDN.

**Cách làm:** Định nghĩa commit/publish là mốc bắt đầu. Liệt kê API, L1, L2 và CDN trong phạm vi reader. Thiết lập invalidation có theo dõi sau publish; TTL/hard expiry tại các tầng phù hợp, không để L1 tiếp tục trả lâu hơn cam kết. Kiểm thử mất event, trang được nạp từ replica chậm và reader cũ ghi lại snapshot. Đo commit-to-visible trên các instance, không chỉ Redis TTL.

**Câu hỏi:** Nếu Redis key đã xóa lúc t+5 giây nhưng CDN vẫn có bản cũ đến t+4 phút thì SLA 2 phút có đạt không? **Không**, nếu CDN thuộc phạm vi cam kết.

### Tình huống B — Trang danh mục hiển thị giá và bước thanh toán

Trang danh mục có khoảng stale cho giá tham khảo trong **30 giây**, nhưng tại bước thanh toán không chấp nhận dùng giá cũ để chốt tiền.

**Cách làm:** Tách đường hiển thị có cache `ProductPriceDisplay` khỏi hành động `Checkout`. Có thể dùng TTL + invalidation cho giao diện, ghi rõ giá cuối cùng được xác nhận khi đặt hàng. Bước checkout phải đánh giá giá/ưu đãi và cập nhật đơn trong transaction/điều kiện nguồn phù hợp, có idempotency. Không dùng bản Redis hit 10 giây trước làm bằng chứng giá vẫn đúng.

**Câu hỏi:** Bypass Redis ở đầu checkout rồi dùng dữ liệu đã đọc để ghi đơn 5 giây sau có đủ không? **Chưa chắc**; giá/stock có thể đổi trong khoảng đó, nên cần điều kiện đồng thời ở thời điểm commit.

### Tình huống C — Thu hồi quyền xem dữ liệu

Doanh nghiệp yêu cầu sau khi nhân sự mất quyền, họ không được tiếp tục đọc dữ liệu bảo vệ. Một nhóm đề nghị cache role 10 phút để giảm DB QPS.

**Cách làm:** Đây là vấn đề quyền truy cập, không được tự ý chọn “stale tối đa 10 phút”. Xác định yêu cầu bảo mật cụ thể; với thu hồi cần hiệu lực ngay, dùng nguồn kiểm tra quyền/phiên bản quyền đáng tin, cơ chế revoke session/token và fail closed khi không xác minh được. Có thể cache các dữ liệu ít nhạy cảm, nhưng không sử dụng quyền cũ còn TTL làm căn cứ cấp quyền mới.

### Tình huống D — Dashboard số liệu được chốt mỗi 15 phút

Dashboard hiển thị dữ liệu tổng hợp được sản xuất theo kỳ, không phải giá trị live. Người dùng phàn nàn số liệu khác hệ thống nguồn một vài phút.

**Cách làm:** Phân biệt **trễ của pipeline tổng hợp** với **cache giữ snapshot cũ**. Ghi `snapshotVersion`/`asOf` cho kỳ dữ liệu, hiển thị thời điểm dữ liệu đã được chốt, đo độ trễ xuất bản và cache convergence sau khi snapshot mới sẵn sàng. Không hứa “dữ liệu thời gian thực” chỉ bằng việc giảm TTL.

### Tình huống E — Không tìm thấy nhưng đối tượng vừa được tạo

Một yêu cầu tra cứu ID mới nhận not-found và lưu negative cache 60 giây. Hai giây sau đối tượng được tạo nhưng API còn trả 404.

**Cách làm:** Đây cũng là stale. Xác định ngân sách “không tồn tại” sau create, giảm negative TTL nếu cần và invalidation sau commit tạo đối tượng. Không cache lỗi DB hoặc quyền bị từ chối như not-found dùng chung.

## 16. Checklist xác định cửa sổ dữ liệu cũ

- [ ] Đã ghi rõ **hành động nghiệp vụ** và nguồn có thẩm quyền, không áp một TTL chung cho toàn entity.
- [ ] Đã nêu điểm bắt đầu (commit/publish) và phạm vi reader phải hội tụ.
- [ ] Đã phân biệt tuổi snapshot, replication lag, invalidation lag và staleness window.
- [ ] Có giới hạn stale bằng giây/phút hoặc chính sách **không dùng cache tại bước quyết định**, cùng lý do từ hậu quả nghiệp vụ.
- [ ] Đã mô tả hành vi khi nguồn lỗi, event chậm và cache unavailable; không tự gia hạn stale vượt ngân sách.
- [ ] Đã xét key theo tenant, quyền, locale và schema để tránh nhầm dữ liệu sai phạm vi là “chỉ hơi cũ”.
- [ ] TTL và eviction được cấu hình đúng, nhưng không coi TTL/expired_keys là bằng chứng SLA toàn tuyến.
- [ ] Đã kiểm tra nguồn nạp có replication lag, refresh từ snapshot cũ hoặc cache upstream không.
- [ ] Với L1/L2/CDN, đã xác định đường invalidation và hard expiry của từng tầng.
- [ ] Đã phân tích race reader ghi sau writer invalidate và cách dùng revision/fencing khi cần.
- [ ] Có chiến lược chống stampede, rate limit và bảo vệ nguồn khi giảm TTL hoặc cache cold.
- [ ] Đã kiểm thử negative cache, read-your-writes, thu hồi quyền, event thất lạc và đa instance.
- [ ] Có metrics commit-to-visible, revision gap, invalidation lag, stale violation, p95/p99 và DB QPS.
- [ ] Đã phân biệt SLA tuyệt đối với SLO theo tỷ lệ/phân vị; mọi ngoại lệ được phê duyệt rõ ràng.

**Ghi nhớ:** Một cửa sổ dữ liệu cũ là **cam kết nghiệp vụ từ lúc thay đổi có hiệu lực ở nguồn đến lúc các đường đọc được chỉ định ngừng trả phiên bản trước đó**. TTL chỉ là một công cụ trong cam kết ấy. Thiết kế tốt xác định hậu quả của dữ liệu cũ, phân tách đọc hiển thị và quyết định giao dịch, kiểm soát nguồn/replica/cache nhiều tầng, rồi đo độ mới thật sự thay vì chỉ tối đa hóa hit rate.
