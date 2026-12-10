# Nhảy đồng hồ, thay đổi múi giờ và điều kiện hết hạn

Thời gian là một dependency quan trọng của hầu hết hệ thống phân tán. Ứng dụng dùng thời gian để đo timeout, tính tuổi dữ liệu, hết hạn token, điều phối lịch, kiểm tra chứng thư, xử lý retry và xác định thứ tự sự kiện. Nếu đồng hồ hệ thống bị nhảy tiến, lùi hoặc lệch giữa các node, hành vi có thể thay đổi dù logic nghiệp vụ không đổi: token hết hạn sớm, khóa bị giải phóng khi chủ sở hữu vẫn đang làm việc, retry chạy dồn dập, dữ liệu bị xem là quá cũ hoặc job được thực thi sai thời điểm.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Mục tiêu là phân biệt thời gian lịch với thời lượng đo, hiểu tác động của clock jump và timezone, xác định điều kiện hết hạn rõ ràng, rồi xây dựng kịch bản kiểm thử thời gian có thể tái hiện mà không làm sai lệch kết quả reliability.

## 1. Hai khái niệm thời gian cần phân biệt

Ứng dụng thường làm việc với hai loại đồng hồ có mục đích khác nhau:

- **Wall clock (đồng hồ lịch):** biểu diễn thời điểm trên dòng thời gian, thường dưới dạng ngày giờ UTC hoặc timestamp. Nó được dùng cho audit, lịch chạy, thời điểm tạo/cập nhật bản ghi, thời hạn tuyệt đối và hiển thị cho người dùng.
- **Monotonic clock (đồng hồ đơn điệu):** cung cấp bộ đếm chỉ tiến về phía trước trong phạm vi một clock domain, không bị điều chỉnh lùi/tiến theo thời gian lịch thông thường. Nó phù hợp để đo duration, timeout và khoảng chờ trong một tiến trình.

Không dùng wall clock để đo thời lượng nếu hệ thống có thể điều chỉnh đồng hồ trong lúc đo. Ví dụ, một request bắt đầu lúc 10:00:00 theo wall clock. Trong khi request chạy, đồng hồ bị chỉnh lùi 5 giây. Nếu lấy thời điểm kết thúc trừ thời điểm bắt đầu, duration có thể bị âm hoặc dài hơn thực tế. Dùng monotonic clock để đo elapsed time sẽ tránh loại sai lệch này.

Ngược lại, monotonic clock không phải thời điểm lịch. Giá trị của nó thường không có ý nghĩa khi lưu vào database để người khác diễn giải thành ngày giờ, và không nên so sánh trực tiếp giữa hai máy khác nhau. Nó chỉ phù hợp để tính khoảng thời gian trong cùng clock domain theo đặc tính của nền tảng.

| Nhu cầu | Loại thời gian phù hợp | Ví dụ |
|---|---|---|
| Đo request latency | Monotonic | Từ lúc bắt đầu gửi đến lúc nhận kết quả |
| Timeout trong một tiến trình | Monotonic | Dừng chờ sau 2 giây elapsed |
| Retry backoff trong một tiến trình | Monotonic | Chờ 500 ms rồi thử lại |
| Lưu thời điểm giao dịch | Wall clock UTC | `2026-12-10T08:30:00Z` |
| Token hết hạn tại một thời điểm | Wall clock/Instant | `expires_at` |
| Lịch chạy lúc 09:00 tại Hà Nội | Local date-time + timezone ID | 09:00 `Asia/Ho_Chi_Minh` |
| Đo thời gian phục hồi failover | Monotonic tại nguồn đo hoặc timeline có đồng bộ | Duration từ fault đến user recovery |

## 2. Wall clock, UTC, offset và timezone

Một timestamp biểu diễn một thời điểm tuyệt đối cần có quy ước rõ ràng. UTC là chuẩn tham chiếu phổ biến để lưu và trao đổi thời điểm. Ví dụ `2026-12-10T08:30:00Z` biểu diễn cùng một thời điểm bất kể người xem ở đâu.

Timezone là bộ quy tắc chuyển đổi giữa thời điểm tuyệt đối và giờ lịch địa phương. Không nên đồng nhất timezone với một offset cố định. `UTC+07:00` là độ lệch tại một thời điểm; `Asia/Ho_Chi_Minh` là mã múi giờ có quy tắc lịch sử và quy tắc được cơ sở dữ liệu timezone duy trì. Một số vùng thay đổi offset theo mùa hoặc theo quyết định pháp lý; offset hiện tại không đủ để mô tả lịch sử hoặc lịch tương lai của vùng đó.

### 2.1. Quy tắc lưu trữ và hiển thị

Với sự kiện đã xảy ra, thường lưu thời điểm tuyệt đối theo UTC hoặc kiểu dữ liệu tương đương có ngữ nghĩa instant. Khi hiển thị, chuyển sang timezone mà người dùng hoặc nghiệp vụ yêu cầu.

Với một lịch định kỳ theo giờ địa phương, chẳng hạn “chạy lúc 09:00 mỗi ngày tại Paris”, cần lưu cả quy tắc lịch và timezone ID. Chỉ lưu một UTC timestamp cho lần chạy kế tiếp sẽ không thể hiện đầy đủ ý nghĩa khi offset thay đổi theo mùa.

Với ngày nghiệp vụ không gắn thời điểm, chẳng hạn ngày sinh, ngày nghỉ hoặc ngày chốt sổ, dùng kiểu date-only. Không tự chuyển ngày đó qua UTC như thể nó là một thời điểm; chuyển đổi có thể làm ngày hiển thị bị lệch.

| Dữ liệu | Cách biểu diễn nên cân nhắc | Lý do |
|---|---|---|
| Sự kiện đã xảy ra | Instant/timestamp UTC | Một thời điểm duy nhất trên timeline |
| Ngày giờ nhập theo múi giờ địa phương | Local date-time + timezone ID hoặc offset được xác nhận | Giữ ý nghĩa thời gian người dùng nhập |
| Lịch định kỳ theo vùng | Quy tắc lịch + timezone ID | Tôn trọng thay đổi offset theo lịch |
| Ngày không có giờ | Date-only | Không tạo ra sai lệch ngày do chuyển timezone |
| Thời lượng/timeout | Duration hoặc monotonic elapsed time | Không phụ thuộc ngày giờ và timezone |

### 2.2. Offset không thay thế timezone ID

Một hệ thống lưu `2027-03-28 09:00 +01:00` có thể biết offset của thời điểm đó, nhưng không biết người dùng muốn giữ “09:00 giờ địa phương” khi quy tắc vùng thay đổi trong tương lai hay muốn giữ nguyên thời điểm tuyệt đối. Với lịch tương lai, cần lưu timezone ID và chính sách xử lý khi luật thay đổi.

Khi nhận thời gian từ client, xác định rõ client gửi UTC, offset hay local time kèm timezone. Một chuỗi như `2026-12-10 09:00` không có timezone có thể bị diễn giải khác nhau ở từng server. Không nên dựa vào timezone mặc định của máy chủ hoặc container.

## 3. Nhảy đồng hồ (clock jump) và clock skew

Clock jump là thay đổi đột ngột giá trị wall clock. Đồng hồ có thể nhảy tiến hoặc lùi do đồng bộ thời gian, chỉnh tay, khôi phục VM/snapshot, lỗi hypervisor hoặc cấu hình sai.

- **Clock step forward:** wall clock nhảy tiến. Một số deadline hoặc token có thể bị xem là đã hết hạn sớm; scheduler có thể bỏ qua các mốc thời gian nằm giữa giá trị cũ và mới.
- **Clock step backward:** wall clock nhảy lùi. Một token đã hết hạn có thể bị xem là còn hiệu lực; job có thể chạy lặp; timestamp mới có thể nhỏ hơn timestamp đã ghi trước đó.
- **Clock slew:** đồng hồ được điều chỉnh dần bằng cách chạy nhanh hoặc chậm hơn một chút để giảm sai lệch mà không tạo bước nhảy lớn. Thời gian đo theo wall clock vẫn có thể bị ảnh hưởng về tốc độ trôi.
- **Clock skew:** độ lệch giữa đồng hồ của các node hoặc giữa đồng hồ hệ thống và nguồn tham chiếu.
- **Clock drift:** sai lệch tăng dần theo thời gian do tốc độ dao động của bộ dao động hoặc điều kiện vận hành.

Clock jump và clock skew là hai vấn đề khác nhau. Một node có thể nhảy đồng hồ trong khi các node khác không đổi; hoặc tất cả node đều tiến đều nhưng vẫn lệch nhau vài giây. Hệ thống phân tán cần xử lý cả hai.

### 3.1. Nguồn gây thay đổi thời gian

Các nguyên nhân phổ biến gồm:

- Dịch vụ đồng bộ thời gian (NTP/PTP hoặc cơ chế của nền tảng) điều chỉnh đồng hồ.
- Quản trị viên thay đổi giờ hoặc timezone trên máy.
- VM/container host bị pause, resume, snapshot hoặc migrate.
- Máy chủ mất kết nối nguồn thời gian trong thời gian dài rồi đồng bộ lại.
- Cấu hình timezone hoặc dữ liệu timezone database không giống nhau giữa môi trường.
- Ứng dụng dùng clock của host, clock ảo hóa hoặc clock giả lập không nhất quán.
- Sự kiện leap second hoặc chính sách leap smear của nhà cung cấp thời gian.

Không phải mọi thay đổi wall clock đều tạo cùng một hiệu ứng trên monotonic clock. Hành vi cụ thể phụ thuộc hệ điều hành, runtime, hypervisor và cách đồng hồ được cấu hình. Khi kiểm thử, cần đo và ghi nhận cả hai thay vì giả định mọi nền tảng phản ứng giống nhau.

## 4. Vì sao clock jump ảnh hưởng đến reliability?

Thời gian thường nằm trong điều kiện điều khiển chứ không chỉ trong dữ liệu hiển thị. Khi điều kiện thời gian sai, một thành phần có thể đưa ra quyết định không đúng dù dữ liệu và thuật toán khác vẫn hợp lệ.

### 4.1. Timeout và deadline

Nếu timeout được tính bằng cách lấy `wall_clock_now - start_time`, clock lùi có thể làm request chờ lâu hơn dự kiến; clock tiến có thể làm timeout ngay lập tức. Điều này có thể khiến client đóng kết nối trong khi server còn xử lý, hoặc tạo retry khi thao tác cũ đã commit.

Timeout nên được biểu diễn như một duration và đo bằng monotonic clock trong phạm vi tiến trình. Với deadline tuyệt đối truyền qua nhiều dịch vụ, cần quy định timezone/UTC, clock skew tolerance và cách chuyển deadline thành thời lượng còn lại ở mỗi hop.

### 4.2. Token, session và credential hết hạn

Token có thể chứa `issued_at` và `expires_at`. Nếu verifier có đồng hồ chạy nhanh hơn issuer, token có thể bị từ chối sớm; nếu chạy chậm, token có thể được chấp nhận sau thời điểm hết hạn theo chính sách. Một khoảng clock skew tolerance có thể được hỗ trợ, nhưng cần giới hạn rõ vì nó kéo dài hoặc rút ngắn cửa sổ hiệu lực.

Session inactivity timeout cũng cần phân biệt thời gian tuyệt đối với thời gian không hoạt động. Nếu mỗi request cập nhật `last_seen_at` bằng wall clock và đồng hồ lùi, phép tính idle duration có thể sai. Với thời lượng inactivity trong một tiến trình hoặc một session gắn với node, monotonic time có thể phù hợp; với session phân tán, cần một mô hình thời gian và quy tắc đồng bộ rõ ràng.

### 4.3. Lease, distributed lock và leader election

Lease thường cấp quyền sở hữu tài nguyên trong một khoảng thời gian. Nếu node A nghĩ lease vẫn còn hiệu lực do clock lùi, trong khi node B đã được cấp lease mới, cả hai có thể cùng thực hiện thao tác. Nếu clock của node B chạy nhanh, nó có thể giành quyền quá sớm.

Không nên chỉ dựa vào wall clock của từng node để bảo đảm độc quyền phân tán. Thiết kế cần cơ chế fencing token, epoch, quorum hoặc nguồn thời gian/lease có semantics được xác định. Hệ thống nhận ghi phải từ chối thao tác mang fencing token cũ, kể cả khi chủ sở hữu cũ vẫn nghĩ lease còn hiệu lực.

### 4.4. Cache TTL và dữ liệu hết hạn

Cache có thể dùng TTL để xác định thời gian một entry còn hợp lệ. Nếu TTL được triển khai bằng thời điểm tuyệt đối từ wall clock, clock jump có thể làm entry hết hạn sớm hoặc tồn tại quá lâu. Nếu cache dùng monotonic duration nội bộ, clock jump wall-clock có thể không ảnh hưởng trực tiếp, nhưng restart hoặc phân phối entry giữa node cần có cách xử lý thời gian còn lại.

Đối với dữ liệu cần hết hạn theo thời điểm nghiệp vụ, chẳng hạn coupon hết hạn lúc nửa đêm theo timezone xác định, cần lưu thời điểm tuyệt đối đã được quy đổi đúng. Đối với cache TTL 5 phút kể từ khi tạo, duration semantics thường phù hợp hơn.

### 4.5. Retry, backoff và circuit breaker

Retry backoff và thời gian mở circuit breaker là duration. Nếu dựa trên wall clock, clock lùi có thể kéo dài trạng thái chờ; clock tiến có thể khiến nhiều retry cùng được kích hoạt ngay, tạo thundering herd. Dùng monotonic time cho bộ đếm elapsed trong tiến trình và thêm jitter khi cần để phân tán retry.

Trong hệ thống phân tán, trạng thái circuit breaker có thể được chia sẻ qua nhiều node. Khi đó, cần xác định cách lưu deadline, xử lý clock skew và tránh để tất cả node cùng thử lại một dependency tại đúng một thời điểm.

### 4.6. Thứ tự sự kiện và audit

Timestamp wall clock hữu ích cho audit và điều tra, nhưng không bảo đảm thứ tự nhân quả giữa các node. Một sự kiện xảy ra sau có thể mang timestamp nhỏ hơn do clock skew. Nếu cần xác định thứ tự transaction hoặc message, dùng sequence, offset, version, causal metadata hoặc timestamp logic phù hợp, không chỉ sắp xếp theo wall clock.

## 5. Điều kiện hết hạn (expiration semantics)

“Hết hạn sau 10 phút” nghe đơn giản nhưng có nhiều cách diễn giải. Để kiểm thử đúng, cần xác định điểm bắt đầu, loại đồng hồ, điều kiện so sánh và hành vi sau thời điểm hết hạn.

Một chính sách hết hạn cần trả lời:

1. Thời hạn bắt đầu từ lúc tạo, lúc commit, lúc phát hành hay lúc người dùng nhận được tài nguyên?
2. Hết hạn theo duration hay tại một thời điểm tuyệt đối?
3. Mốc biên dùng `now >= expires_at` hay chỉ hết hạn khi `now > expires_at`?
4. Hệ thống từ chối truy cập ngay khi hết hạn hay chỉ dọn dữ liệu sau đó?
5. Có grace period hoặc clock skew tolerance không?
6. Nếu thời gian không xác định hoặc nguồn clock lỗi, hệ thống fail-open hay fail-closed?
7. Hết hạn có cần được áp dụng nhất quán giữa cache, database, API và worker không?

### 5.1. Duration TTL và absolute expiration

**Duration TTL** mô tả khoảng thời gian kể từ một sự kiện, ví dụ cache entry sống 300 giây sau khi được tạo. Nếu TTL dùng cho thời lượng trong một node, monotonic clock giúp tránh wall clock jump.

**Absolute expiration** mô tả thời điểm cụ thể, ví dụ chứng thư hoặc coupon hết hạn tại `2027-01-01T00:00:00Z`. Hệ thống phải so sánh với một wall clock có quy ước rõ và xử lý clock skew giữa issuer, verifier và service.

Không thay một loại bằng loại kia mà không xem ý nghĩa nghiệp vụ. “Giữ reservation trong 15 phút kể từ lúc tạo” khác với “reservation hết hạn lúc 17:00 giờ địa phương”.

### 5.2. Hết hạn và cleanup là hai việc khác nhau

Một bản ghi có thể không còn hợp lệ ngay tại thời điểm hết hạn, nhưng được xóa vật lý sau đó bởi background cleanup. Việc cleanup trễ không nhất thiết là lỗi nếu API và truy vấn luôn kiểm tra `expires_at` trước khi sử dụng. Ngược lại, xóa vật lý đúng hạn không bảo đảm quyền truy cập được chặn nếu cache hoặc replica vẫn trả dữ liệu cũ.

Hãy đo riêng:

- **Logical expiration:** thời điểm tài nguyên không còn được phép sử dụng.
- **Enforcement latency:** độ trễ từ thời điểm hết hạn đến lúc mọi đường truy cập từ chối đúng.
- **Physical cleanup latency:** độ trễ đến khi dữ liệu được dọn khỏi storage/cache.

SLO nên tập trung vào điều người dùng và nghiệp vụ cần bảo đảm. Ví dụ, quyền truy cập phải bị từ chối ngay sau deadline theo tolerance được định nghĩa, trong khi cleanup vật lý có thể hoàn tất trong vài phút.

### 5.3. Grace period và clock skew tolerance

Một số giao thức cho phép tolerance nhỏ để xử lý sai lệch đồng hồ. Ví dụ, verifier chấp nhận token có thời điểm bắt đầu hiệu lực sớm hơn hoặc hết hạn muộn hơn một khoảng đã định. Grace period có thể giảm lỗi do skew nhỏ nhưng mở rộng cửa sổ sử dụng credential hoặc tài nguyên.

Hãy ghi rõ tolerance, bên áp dụng và tác động bảo mật/nghiệp vụ. Không cộng nhiều khoảng tolerance ở nhiều tầng mà không tính tổng thời gian hiệu lực thực tế.

## 6. Thay đổi múi giờ và các trường hợp lịch đặc biệt

Timezone ảnh hưởng đến cách diễn giải giờ địa phương, lịch chạy, ngày chốt sổ và thời hạn nghiệp vụ. Một timezone có thể thay đổi offset theo daylight saving time (DST), quyết định hành chính hoặc cập nhật dữ liệu timezone.

### 6.1. Giờ địa phương không tồn tại hoặc xuất hiện hai lần

Khi đồng hồ địa phương chuyển tiến do DST, một khoảng giờ có thể không tồn tại. Ví dụ, lịch đặt lúc 02:30 trong ngày chuyển giờ có thể không có instant tương ứng. Khi đồng hồ chuyển lùi, một khoảng giờ có thể xuất hiện hai lần, tạo ra hai instant khác nhau có cùng chuỗi giờ địa phương.

Với lịch định kỳ, phải xác định chính sách:

- Nếu giờ địa phương không tồn tại, bỏ qua lần chạy, chạy ngay sau khoảng trống hay dịch sang giờ hợp lệ tiếp theo?
- Nếu giờ địa phương xuất hiện hai lần, chạy một lần hay hai lần?
- Nếu timezone database thay đổi quy tắc trong tương lai, lịch đã tạo sẽ theo quy tắc mới hay giữ instant cũ?

Không để runtime tự chọn chính sách ngầm mà không được ghi nhận. Các quyết định này có thể ảnh hưởng thanh toán định kỳ, lịch backup, báo cáo và job nghiệp vụ.

### 6.2. Lịch theo địa phương và thời điểm tuyệt đối

Hai yêu cầu sau khác nhau:

- “Chạy đúng 24 giờ sau lần trước” là duration-based schedule.
- “Chạy lúc 09:00 mỗi ngày theo giờ địa phương” là calendar-based schedule.

Nếu dùng 24 giờ cố định cho yêu cầu thứ hai, giờ hiển thị có thể lệch khi timezone đổi offset. Ngược lại, nếu dùng local 09:00 cho yêu cầu đầu tiên, khoảng cách giữa hai lần chạy có thể không đúng 24 giờ ở ngày chuyển DST.

### 6.3. Leap second và leap smear

UTC có quy tắc xử lý leap second. Một số hệ thống biểu diễn giây nhuận trực tiếp, một số nền tảng dùng leap smear để phân tán điều chỉnh trong một khoảng thời gian. Cách xử lý không đồng nhất có thể tạo sai lệch giữa các nguồn timestamp.

Ứng dụng thông thường nên dựa vào clock API và semantics của nền tảng thay vì tự giả định mọi ngày đều có đúng 86.400 giây UTC theo mọi cách biểu diễn. Nếu hệ thống có yêu cầu chính xác cao về thời gian, cần ghi rõ nguồn clock, leap policy và cách đồng bộ giữa các node.

## 7. Tương tác giữa clock jump và điều kiện hết hạn

Các lỗi khó phát hiện thường xuất hiện khi nhiều cơ chế thời gian kết hợp. Ví dụ, một token được phát hành ở node A, xác minh ở node B, lưu trong cache C và dùng để gọi dịch vụ D. Nếu các node có clock skew, TTL cache và `exp` của token có thể cho kết quả khác nhau.

| Tình huống | Hành vi có thể xảy ra | Điều cần xác minh |
|---|---|---|
| Clock nhảy tiến | Token/session bị hết hạn sớm; cleanup chạy sớm | Sai lệch giữa thời điểm nghiệp vụ và thời điểm hệ thống |
| Clock nhảy lùi | Token còn hiệu lực lâu hơn; TTL kéo dài; job chạy lại | Chính sách expiration và deduplication |
| Node A nhanh hơn node B | A phát token mà B từ chối sớm | Clock skew tolerance và đồng bộ thời gian |
| Node A chậm hơn node B | B chấp nhận token sau deadline theo issuer | Giới hạn chấp nhận và rủi ro gia hạn hiệu lực |
| Timezone khác nhau | Job hoặc ngày hết hạn bị lệch ngày/giờ | UTC, timezone ID và cấu hình runtime |
| DST chuyển tiến | Lịch giờ địa phương không tồn tại | Chính sách bỏ qua hoặc dịch giờ |
| DST chuyển lùi | Job có thể chạy hai lần | Chính sách lần chạy và idempotency |
| VM resume sau pause | Timer hoặc lease có thể hết hạn trong lúc pause | Clock monotonic của nền tảng và kiểm tra lease khi resume |
| Replica lag kết hợp expiration | Replica trả trạng thái trước khi hết hạn hoặc sau khi hết hạn | Consistency, cache invalidation và nguồn thời gian |

Đối với lease và lock, cần kiểm tra cả clock jump lẫn network partition. Node cũ có thể bị pause, lease hết hạn ở nơi điều phối, node mới được cấp quyền, rồi node cũ resume và tiếp tục thao tác. Fencing token hoặc epoch phải ngăn node cũ ghi dữ liệu dù nó chưa nhận được thông báo lease đã hết hạn.

## 8. Cách thiết kế kiểm thử thời gian có thể tái hiện

Thay đổi đồng hồ hệ thống của môi trường dùng chung có thể ảnh hưởng nhiều tiến trình, chứng thư, scheduler, log và dịch vụ khác. Vì vậy, ưu tiên tiêm thời gian ở tầng ứng dụng hoặc môi trường cô lập thông qua clock abstraction. Chỉ kiểm thử system clock jump trong môi trường chuyên dụng với phạm vi, quyền và cơ chế khôi phục được kiểm soát.

### 8.1. Tách clock khỏi logic nghiệp vụ

Thiết kế ứng dụng để logic thời gian nhận một clock interface hoặc time provider. Trong production, provider đọc wall clock/monotonic clock của hệ điều hành; trong test, provider có thể được điều khiển để tiến, lùi hoặc dừng.

Ví dụ giả mã:

```text
interface Clock:
    instant_now()       // thời điểm lịch
    monotonic_now()     // bộ đếm đo thời lượng

function is_expired(expires_at, clock):
    return clock.instant_now() >= expires_at

function wait_until_deadline(duration, clock):
    start = clock.monotonic_now()
    while clock.monotonic_now() - start < duration:
        wait_briefly()
```

Đây là ví dụ khái niệm. API cụ thể tùy ngôn ngữ và runtime. Điều quan trọng là code kiểm thử có thể điều khiển thời gian mà không phải thay đổi đồng hồ của toàn máy.

### 8.2. Kiểm tra ranh giới hết hạn

Với deadline `expires_at`, kiểm thử các mốc:

- Ngay trước thời điểm hết hạn.
- Đúng bằng thời điểm hết hạn.
- Ngay sau thời điểm hết hạn.
- Sau grace period nếu có.
- Khi nguồn clock bị lệch trong tolerance.

Xác minh cả API đọc, API ghi, background worker, cache và đường truy cập nội bộ. Một endpoint có thể từ chối đúng trong khi một worker vẫn xử lý job đã hết hạn.

### 8.3. Kiểm tra clock step forward/backward

Trong clock giả lập:

1. Chạy một request hoặc session có timeout duration.
2. Ghi monotonic start và wall-clock start.
3. Tiến wall clock một khoảng lớn hơn timeout.
4. Xác minh timeout duration không bị kích hoạt sai nếu logic dùng monotonic.
5. Lùi wall clock qua thời điểm bắt đầu.
6. Xác minh duration vẫn được đo đúng và timestamp audit không bị diễn giải sai.
7. Kiểm tra các deadline tuyệt đối có phản ứng theo chính sách đã định.

Với kiểm thử system-level, ghi lại trạng thái trước và sau điều chỉnh, đồng hồ tham chiếu, clock source và mọi tiến trình bị ảnh hưởng.

### 8.4. Kiểm tra timezone và DST

Tạo test case cho:

- Cùng một instant hiển thị ở UTC và timezone địa phương.
- Một local time trong khoảng DST bị bỏ qua.
- Một local time lặp lại khi DST kết thúc.
- Lịch định kỳ theo timezone ID qua ngày chuyển offset.
- Thay đổi timezone mặc định của container/host nhưng không thay đổi instant đã lưu.
- Nâng cấp timezone database và kiểm tra lịch tương lai.

Đảm bảo dữ liệu test ghi timezone ID, offset, local time và instant mong đợi để người khác có thể kiểm tra.

### 8.5. Kiểm tra nhiều node lệch clock

Trong môi trường thử, cấu hình clock provider của các node với offset giả lập khác nhau, ví dụ node A +2 giây và node B -3 giây. Kiểm tra:

- Token phát ở A và xác minh ở B.
- Lease cấp ở A và kiểm tra ở B.
- Cache TTL được tạo ở node này và đọc ở node khác.
- Event timestamp được sắp xếp và đối chiếu giữa các node.
- Failover khi node có clock lệch trở thành leader hoặc standby.

Không chỉ kiểm tra mỗi node riêng lẻ. Nhiều lỗi chỉ xuất hiện khi hai thành phần có cách nhìn khác nhau về cùng một deadline.

## 9. Ma trận kịch bản và bằng chứng

| Kịch bản | Mục tiêu | Bằng chứng cần thu |
|---|---|---|
| Wall clock step forward | Phát hiện expiration sớm hoặc scheduler bỏ lỡ | Clock event, token/TTL state, job execution và API result |
| Wall clock step backward | Phát hiện expiration kéo dài hoặc job lặp | Expiry decision, duplicate job, last-seen và audit timestamp |
| Monotonic duration qua clock jump | Đảm bảo timeout/latency không bị méo | Monotonic start/end, wall-clock start/end, elapsed duration |
| Clock skew giữa issuer/verifier | Kiểm tra token validity | Offset mỗi node, `iat`/`nbf`/`exp`, kết quả verify |
| Lease expiry và node pause/resume | Ngăn chủ sở hữu cũ tiếp tục ghi | Lease state, epoch/fencing token, write acceptance/rejection |
| Cache TTL phân tán | Kiểm tra entry hết hạn đúng theo semantics | Creation time, TTL, node clock, read/eviction result |
| DST gap | Xử lý local time không tồn tại | Timezone ID, local schedule, policy và execution record |
| DST overlap | Tránh bỏ sót hoặc chạy job trùng | Hai instant ứng với local time, run ID và idempotency |
| Timezone database update | Giữ đúng lịch tương lai | Version timezone data, schedule definition và expected instant |
| VM pause/resume | Kiểm tra timer, lease và deadline sau resume | Pause/resume event, monotonic behavior, lease validation |
| Clock source mất kết nối | Xác minh drift, alert và hành vi fallback | Clock offset, sync status, alarm và SLI |

## 10. Ví dụ: token hết hạn và job định kỳ

Giả sử một nền tảng phát hành access token có thời hạn 15 phút. Token được tạo ở node A và xác minh ở node B. Đồng thời, một job dọn dữ liệu hết hạn chạy mỗi phút theo UTC. Nhóm muốn xác minh clock skew không làm token bị từ chối quá sớm hoặc chấp nhận quá muộn, và job không chạy trùng khi clock thay đổi.

### 10.1. Thiết lập baseline

Ghi lại thời gian wall clock và monotonic trên A, B và worker. Xác minh clock sync status, timezone runtime, phiên bản timezone database và cấu hình tolerance. Tạo token với `issued_at`, `not_before` và `expires_at` đã biết; ghi expected behavior ở các mốc trước, đúng và sau expiration.

### 10.2. Tiêm clock skew

Giả lập A nhanh hơn B 4 giây và sau đó đổi chiều. Gửi token qua verifier B, quan sát kết quả và so sánh với tolerance được phê duyệt. Kiểm tra token không được chấp nhận sau cửa sổ cho phép. Ghi lại offset, token ID thử nghiệm, kết quả verify và thời điểm quan sát.

### 10.3. Tiêm clock jump

Tiến wall clock của worker 10 phút trong môi trường cô lập. Kiểm tra job cleanup có xử lý các bản ghi đến hạn theo chính sách không, có bỏ qua lịch hoặc chạy dồn nhiều lần không. Sau đó lùi wall clock và xác minh job không chạy lặp tác dụng phụ. Mỗi job có run ID và idempotency key để đối chiếu.

### 10.4. Kiểm tra kết quả

Nhóm xác minh token hợp lệ trong cửa sổ đã định, hết hạn theo tolerance, job chạy đúng quy tắc, không xóa nhầm dữ liệu còn hiệu lực và không tạo duplicate side effect. Nếu cleanup vật lý chạy trễ nhưng mọi API đều từ chối dữ liệu đã hết hạn, có thể đạt yêu cầu enforcement trong khi metric cleanup latency vẫn cần theo dõi riêng.

## 11. Các chỉ số và tín hiệu cần quan sát

| Nhóm | Metric hoặc event | Ý nghĩa |
|---|---|---|
| Clock health | Offset, drift, sync status, source, step/slew event | Đồng hồ có lệch khỏi nguồn tham chiếu không? |
| Duration | Monotonic elapsed, request latency, timeout count | Đo thời lượng có bị ảnh hưởng bởi wall clock jump không? |
| Expiration | Expired/valid decision, expiry enforcement latency | Quy tắc hết hạn được thực thi đúng lúc không? |
| Token/session | Reject reason, clock skew rejection, session age | Credential có bị từ chối sớm hoặc chấp nhận muộn không? |
| Lease/lock | Lease owner, expiry, epoch, fencing rejection | Có nguy cơ hai node cùng nghĩ mình sở hữu tài nguyên không? |
| Scheduler | Scheduled time, actual start, duplicate/missed run | Job có chạy đúng lịch và đúng số lần không? |
| Cache | TTL remaining, stale hit, eviction time | Entry hết hạn và bị loại khỏi đường đọc đúng không? |
| Timezone | Zone ID, tz database version, offset transition | Các node có diễn giải lịch giống nhau không? |
| Audit | Event timestamp, sequence/version, correlation ID | Có thể tái dựng thứ tự và nguyên nhân sự kiện không? |

Metric cần phân rã theo node, runtime, region và loại client khi phù hợp. Tránh đưa token ID, user ID hoặc request ID thành nhãn metric có cardinality cao; dùng log/trace có kiểm soát để điều tra từng trường hợp.

## 12. Những sai lầm thường gặp

- **Dùng wall clock để đo timeout:** clock jump làm duration âm, quá dài hoặc quá ngắn.
- **Dùng monotonic value làm timestamp lưu trữ:** giá trị không phải thời điểm lịch và thường không so sánh được giữa máy.
- **Chỉ lưu offset mà không lưu timezone ID:** không tái hiện được lịch tương lai khi quy tắc vùng thay đổi.
- **Dựa vào timezone mặc định của máy chủ:** môi trường dev, test và production có thể diễn giải cùng chuỗi thời gian khác nhau.
- **Coi cleanup là expiration:** bản ghi có thể không còn hợp lệ trước khi được xóa vật lý.
- **Không định nghĩa biên hết hạn:** các thành phần có thể dùng `>` và `>=` khác nhau.
- **Cộng tolerance ở nhiều tầng:** thời gian credential thực sự được chấp nhận có thể dài hơn dự kiến.
- **Dựa vào wall clock từng node cho distributed lock:** clock skew có thể tạo hai chủ sở hữu; cần fencing hoặc cơ chế tương đương.
- **Giả định DST luôn thay đổi theo một quy tắc cố định:** quy định địa phương và timezone database có thể thay đổi.
- **Không kiểm tra job lặp khi clock lùi:** lịch có thể chạy trùng hoặc phát lại tác dụng phụ.
- **Chỉ kiểm tra một node:** lỗi thường xuất hiện khi issuer, verifier, cache và worker có clock khác nhau.
- **Thay đổi system clock trên môi trường dùng chung:** có thể ảnh hưởng các dịch vụ không thuộc phạm vi thử nghiệm.

## 13. Quy trình kiểm thử thời gian và expiration

1. **Xác định yêu cầu thời gian:** phân loại instant, local date-time, calendar schedule và duration; nêu SLI/SLO hoặc deadline nghiệp vụ.
2. **Xác định clock source:** ghi wall clock, monotonic clock, timezone ID, sync source và sai số cho phép.
3. **Mô tả expiration semantics:** điểm bắt đầu, thời hạn, điều kiện biên, tolerance, enforcement và cleanup.
4. **Thiết lập clock abstraction:** cho phép test điều khiển thời gian ở tầng ứng dụng và giữ dữ liệu ban đầu có thể tái tạo.
5. **Đo baseline:** ghi offset, drift, latency, token/session, TTL, lease và lịch chạy bình thường.
6. **Chạy kịch bản đơn lẻ:** step forward, step backward, slew, skew giữa node, DST gap/overlap và timezone update.
7. **Chạy kịch bản kết hợp:** token qua nhiều node, lease với pause/resume, cache TTL và scheduler khi clock lệch.
8. **Đối soát:** kiểm tra kết quả trước/đúng/sau deadline, job missed/duplicate, quyền truy cập và tác dụng phụ.
9. **Khôi phục:** đưa clock provider về trạng thái chuẩn, xác minh sync và chạy lại baseline.
10. **Báo cáo:** lưu cấu hình, timezone data, clock event, seed/test timeline, log/metric và sai lệch so với yêu cầu.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Phân loại instant, duration và lịch địa phương] --> B[Định nghĩa expiration semantics]
    B --> C[Chọn clock source và timezone]
    C --> D[Thiết lập baseline]
    D --> E[Tiêm clock jump hoặc skew]
    E --> F[Kiểm tra timeout, token, TTL, lease và scheduler]
    F --> G[Đối soát kết quả và tác dụng phụ]
    G --> H[Khôi phục clock và xác minh lại]
    H --> I[Lưu bằng chứng và kết luận]
```

## 14. Tiêu chí hoàn tất và báo cáo

Một bài kiểm thử thời gian có thể tái hiện cần ghi:

- Thành phần và chức năng sử dụng thời gian: timeout, token, TTL, lease, scheduler hoặc audit.
- Loại clock dùng cho từng phép tính: wall clock, monotonic hoặc calendar/timezone.
- Clock source, offset, drift, timezone ID, phiên bản timezone database và leap policy nếu liên quan.
- Kịch bản clock step/slew/skew, hướng thay đổi, cường độ, thời lượng và phạm vi node.
- Expiration semantics: mốc bắt đầu, deadline, điều kiện biên, tolerance, enforcement và cleanup.
- Baseline, dữ liệu test, token/lease/job marker và kết quả kỳ vọng.
- Timestamp, monotonic duration, log/metric/trace và correlation ID.
- Kết quả trước/đúng/sau thời điểm hết hạn, job bị bỏ lỡ/chạy trùng và dữ liệu sai lệch.
- Thời gian khôi phục đồng hồ, trạng thái sync sau thử nghiệm và mọi giới hạn đo lường.

Kết luận phải phân biệt lỗi do logic expiration với lỗi do clock source, timezone hoặc sai lệch giữa node. Nếu chỉ kiểm tra bằng clock giả lập trong một tiến trình, chưa thể kết luận về hành vi của NTP, hypervisor hoặc toàn bộ hệ điều hành. Nếu chưa thử DST hoặc timezone database update, không mở rộng kết luận sang lịch địa phương trong các vùng có quy tắc thay đổi.

Nhảy đồng hồ, thay đổi múi giờ và điều kiện hết hạn tác động trực tiếp đến timeout, token, cache, lease và lịch chạy. Khi dùng monotonic clock cho duration, wall clock UTC cho instant, timezone ID cho lịch địa phương và định nghĩa expiration rõ ràng, nhóm có thể tạo kịch bản kiểm thử có thể tái hiện, phát hiện lỗi do clock skew/jump và chứng minh hệ thống duy trì hành vi đúng trong các điều kiện thời gian bất thường.
