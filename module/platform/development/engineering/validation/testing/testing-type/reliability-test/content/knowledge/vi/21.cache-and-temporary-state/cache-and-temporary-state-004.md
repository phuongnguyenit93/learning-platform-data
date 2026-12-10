# Dữ liệu cũ, TTL và thời điểm có thể dùng kết quả

Cache giúp giảm latency và tải lên dependency, nhưng một kết quả được lưu lại có thể không còn phản ánh trạng thái mới nhất của nguồn dữ liệu. Giá trị trong cache có thể đã cũ ngay khi được ghi vào cache, có thể vượt quá thời hạn freshness, hoặc có thể vẫn dùng được trong một khoảng thời gian nếu hệ thống đang gặp sự cố. Vì vậy, kiểm thử độ tin cậy cần trả lời hai câu hỏi riêng: dữ liệu đã cũ đến mức nào và trong điều kiện nào hệ thống còn được phép sử dụng dữ liệu đó?

TTL (Time To Live) thường giới hạn thời gian một bản sao được giữ hoặc được xem là còn mới. Tuy nhiên, hết TTL không tự động nói lên dữ liệu phải bị xóa ngay, và TTL chưa hết cũng không bảo đảm dữ liệu mới theo nghiệp vụ. Một cache có thể nhận một bản ghi đã cũ từ replica, đặt TTL mới cho bản ghi đó rồi tiếp tục phục vụ dữ liệu cũ lâu hơn dự kiến. Ngược lại, một bản ghi đã hết TTL vẫn có thể được dùng tạm thời nếu hợp đồng cho phép stale-if-error và độ cũ còn trong giới hạn an toàn.

Bài học này trình bày cách phân biệt freshness với thời gian lưu cache, xác định tuổi dữ liệu, chọn TTL theo yêu cầu nghiệp vụ, xử lý stale data khi refresh hoặc dependency lỗi, và kiểm thử các ranh giới thời gian. Nội dung tập trung vào thời điểm kết quả có thể được sử dụng, cách đo tuổi dữ liệu đầu cuối, tính nhất quán giữa cache và nguồn, cùng bằng chứng cần lưu để đánh giá độ tin cậy.

## 1. Dữ liệu cũ và freshness

Dữ liệu cũ (stale data) là dữ liệu không còn phản ánh trạng thái nguồn tại thời điểm sử dụng theo mức freshness mà nghiệp vụ yêu cầu. Freshness không phải thuộc tính tuyệt đối của một bản ghi; nó phụ thuộc vào loại dữ liệu, tác động của quyết định và giới hạn độ trễ được chấp nhận.

Ví dụ:

- Tên hiển thị hoặc ảnh đại diện có thể chấp nhận cũ vài phút hoặc vài giờ.
- Số lượng tồn kho có thể cần cập nhật nhanh hơn khi quyết định bán hàng.
- Trạng thái thanh toán hoặc quyền truy cập có thể không được dùng từ cache cũ nếu nó làm phát sinh hành động sai.
- Dữ liệu phân tích tổng hợp có thể chấp nhận trễ theo lịch cập nhật đã công bố.
- Cấu hình định tuyến hoặc khóa bảo mật cần quy tắc invalidation và thời hạn riêng, vì bản sao cũ có thể ảnh hưởng diện rộng.

Một kết quả chỉ được coi là dùng được khi tuổi dữ liệu và trạng thái nguồn nằm trong chính sách áp dụng cho loại dữ liệu đó. Không thể đặt một TTL duy nhất cho mọi key trong hệ thống rồi xem đó là bằng chứng freshness.

### 1.1. Các mốc thời gian cần phân biệt

| Mốc | Ý nghĩa |
|---|---|
| Source updated at | Thời điểm nguồn dữ liệu ghi nhận thay đổi |
| Source observed at | Thời điểm service đọc hoặc quan sát nguồn |
| Cache written at | Thời điểm giá trị được ghi vào cache |
| Cache expires at | Thời điểm TTL cache kết thúc theo chính sách |
| Response generated at | Thời điểm tạo response trả caller |
| Response consumed at | Thời điểm caller thực sự dùng kết quả |

Tuổi dữ liệu nghiệp vụ thường phải tính từ thời điểm nguồn được cập nhật hoặc quan sát đáng tin cậy, không chỉ từ lúc cache ghi bản sao. Nếu dữ liệu từ replica đã chậm 40 giây rồi mới được cache với TTL 60 giây, bản sao có thể cũ khoảng 100 giây khi TTL kết thúc.

### 1.2. Freshness khác với availability

Một cache có thể trả lời nhanh và luôn sẵn sàng nhưng dữ liệu đã cũ. Một dependency có thể sẵn sàng nhưng trả kết quả có độ trễ replication. Vì vậy, availability của đường đọc và freshness của kết quả cần được đo riêng.

HTTP 200 hoặc cache hit không chứng minh kết quả còn mới. Cần kiểm tra version, source timestamp, age hoặc sequence theo hợp đồng dữ liệu.

## 2. TTL thực sự giới hạn điều gì?

TTL có thể mang một trong vài ý nghĩa:

- Thời gian một entry được giữ trong cache trước khi hết hạn.
- Thời gian tối đa entry được coi là fresh.
- Thời gian một kết quả âm tính được lưu trước khi kiểm tra lại.
- Thời gian một lease hoặc bản sao được phép sử dụng.
- Thời gian một bản sao ở tầng trung gian (browser, CDN, proxy) được tái sử dụng.

Các ý nghĩa này không tương đương. Một cache có thể giữ entry lâu hơn TTL nhưng đánh dấu nó stale; một hệ thống khác có thể xóa entry khi TTL hết. Một CDN có thể phục vụ stale trong lúc revalidation; một API nội bộ có thể từ chối dữ liệu stale cho thao tác nhạy cảm.

### 2.1. TTL bắt đầu từ thời điểm nào?

Phải xác định TTL bắt đầu khi:

- Nguồn cập nhật bản ghi.
- Service đọc bản ghi từ nguồn.
- Cache nhận và ghi bản sao.
- Bản sao được refresh thành công.
- Một tầng trung gian nhận response.

Nếu mỗi lần đọc lại đặt TTL mới mà không giữ source timestamp, dữ liệu cũ có thể được làm mới thời hạn một cách giả tạo. Hãy giữ thời điểm nguồn cập nhật hoặc version của dữ liệu xuyên suốt các tầng.

### 2.2. TTL cố định và TTL theo dữ liệu

TTL cố định dễ vận hành nhưng có thể không phù hợp với mọi loại key. TTL theo dữ liệu có thể phụ thuộc vào loại bản ghi, tần suất thay đổi, thời hạn nghiệp vụ hoặc metadata từ nguồn. Dù chọn cách nào, cần có giới hạn tối đa và chính sách rõ khi metadata TTL bị thiếu hoặc không hợp lệ.

### 2.3. TTL không phải lịch refresh

TTL hết hạn có thể chỉ khiến entry không còn được phục vụ như fresh; việc refresh có thể xảy ra khi có request tiếp theo, qua background refresh hoặc qua một lịch riêng. Nếu không có cơ chế refresh, cache có thể bị cold sau khi hết hạn và tạo burst tải lên nguồn.

## 3. Đo tuổi dữ liệu đúng cách

Một định nghĩa đơn giản về tuổi dữ liệu tại thời điểm sử dụng:

\[
\text{Data age} = T_{\text{use}} - T_{\text{source update}}
\]

Nếu source update timestamp không đáng tin cậy, có thể dùng source observed timestamp hoặc version sequence, nhưng phải nêu rõ giới hạn của phép đo.

Ví dụ:

- Nguồn cập nhật tồn kho lúc 10:00:00.
- Service đọc replica lúc 10:00:35.
- Cache ghi lúc 10:00:36 với TTL 60 giây.
- Caller dùng kết quả lúc 10:01:20.

Tuổi dữ liệu tính từ source update là 80 giây, dù entry mới nằm trong cache 44 giây. Nếu chỉ đo thời gian từ cache write, hệ thống sẽ báo tuổi thấp hơn thực tế.

### 3.1. Source timestamp và clock skew

Nếu source và service dùng đồng hồ khác nhau, timestamp có thể lệch. Đồng hồ nguồn đi trước có thể tạo tuổi dữ liệu âm; đồng hồ chậm có thể làm tuổi bị đánh giá thấp. Cần đồng bộ thời gian, ghi nhận nguồn timestamp và xử lý sai lệch ngoài giới hạn.

Với phép đo độ trễ giữa các hệ thống, dùng clock đồng bộ hoặc sequence/commit version khi phù hợp. Monotonic clock phù hợp để đo khoảng thời gian trong một process; wall clock cần thiết khi so timestamp xuyên hệ thống nhưng chịu ảnh hưởng của clock adjustment.

### 3.2. Dùng version hoặc sequence khi có thể

Version tăng đơn điệu, log sequence hoặc revision ID có thể giúp phát hiện dữ liệu lùi phiên bản ngay cả khi timestamp không chính xác. Một response có version thấp hơn version caller đã thấy trước đó có thể vi phạm monotonic read.

Version không tự cho biết tuổi theo giây nếu không có metadata thời gian, nhưng là bằng chứng tốt về thứ tự và tính mới tương đối.

## 4. Xác định thời điểm kết quả còn được dùng

Chính sách sử dụng kết quả cần xác định ít nhất:

1. Loại dữ liệu và quyết định nghiệp vụ dựa trên dữ liệu.
2. Freshness budget tối đa.
3. Hành vi khi entry fresh.
4. Hành vi khi entry stale nhưng nguồn vẫn khỏe.
5. Hành vi khi refresh thất bại.
6. Hành vi khi nguồn không thể truy cập.
7. Điều kiện bắt buộc phải đọc nguồn hoặc từ chối thao tác.
8. Cách caller biết kết quả fresh, stale hoặc không xác định.

| Trạng thái dữ liệu | Hành vi có thể áp dụng |
|---|---|
| Fresh và nguồn bình thường | Có thể dùng theo hợp đồng |
| Fresh nhưng nguồn đang lỗi | Có thể tiếp tục dùng đến giới hạn freshness đã đặt |
| Stale, refresh thành công | Dùng bản mới sau khi xác minh |
| Stale, refresh đang chạy | Có thể phục vụ stale nếu chính sách cho phép |
| Stale, refresh thất bại | Chỉ phục vụ stale trong stale-if-error budget nếu được phép |
| Quá giới hạn stale | Đọc nguồn bằng đường an toàn hoặc trả trạng thái unavailable |
| Version lùi hoặc dữ liệu không hợp lệ | Không dùng; điều tra consistency và nguồn dữ liệu |

Không có quy tắc chung rằng stale luôn phải bị từ chối hoặc luôn có thể dùng. Quyết định phải dựa trên hậu quả của việc dùng dữ liệu cũ.

## 5. Fresh, stale, expired và invalid là các trạng thái khác nhau

Một mô hình hữu ích phân biệt:

- **Fresh:** tuổi dữ liệu nằm trong freshness budget và entry đáp ứng hợp đồng.
- **Stale:** đã vượt ngưỡng fresh nhưng còn trong khoảng stale được phép dùng cho một số tình huống.
- **Expired:** đã hết thời hạn được giữ hoặc được phục vụ theo chính sách cache.
- **Invalid:** không thể dùng vì sai version, sai schema, bị thu hồi, dữ liệu hỏng hoặc vi phạm invariant.

Expired không nhất thiết đồng nghĩa invalid. Một entry hết TTL có thể còn nằm vật lý trong cache và được dùng tạm nếu stale policy cho phép. Ngược lại, một entry còn TTL nhưng chứa quyền truy cập đã bị thu hồi phải bị invalid ngay khi có tín hiệu thu hồi đáng tin cậy.

Nên biểu diễn freshness và validity thành hai trục riêng:

| | Valid | Invalid |
|---|---|---|
| Fresh | Có thể dùng nếu đúng nghiệp vụ | Không dùng dù mới |
| Stale | Chỉ dùng trong chính sách stale đã định nghĩa | Không dùng |

## 6. TTL, stale-while-revalidate và stale-if-error

Một số chính sách cache cho phép dùng stale trong khi refresh:

### 6.1. Stale-while-revalidate

Khi entry vừa hết freshness TTL, hệ thống có thể trả bản stale trong một khoảng ngắn đồng thời refresh ở nền. Caller không phải chờ refresh, còn cache dần cập nhật bản mới.

Điều kiện cần xác định:

- Khoảng stale tối đa.
- Chỉ một refresh hay nhiều refresh đồng thời.
- Caller có nhận metadata cho biết response stale không.
- Refresh có deadline và retry budget riêng không.
- Nếu refresh thất bại, stale được dùng đến mốc nào.

### 6.2. Stale-if-error

Khi nguồn hoặc dependency lỗi, hệ thống có thể dùng bản stale gần nhất trong một giới hạn để duy trì chức năng. Điều này có ích với dữ liệu ít nhạy cảm, nhưng nguy hiểm với dữ liệu mà quyết định sai gây tác động lớn.

Ví dụ, trang thông tin sản phẩm có thể hiển thị mô tả cũ trong thời gian ngắn; quyết định xác nhận thanh toán hoặc quyền truy cập không nên dựa vào bản stale nếu chính sách yêu cầu trạng thái hiện tại.

### 6.3. Hai khoảng thời gian không nên nhập làm một

Freshness TTL và stale-if-error window nên được cấu hình, đo và báo cáo riêng. Một entry có thể fresh trong 60 giây, được phục vụ stale thêm tối đa 120 giây khi refresh lỗi, rồi phải bị từ chối. Các con số chỉ minh họa; cần xác định theo nghiệp vụ.

## 7. Cache invalidation và thay đổi nguồn

TTL là một cách giới hạn tuổi bản sao, nhưng không phải cách duy nhất để giữ dữ liệu đúng. Khi nguồn thay đổi, hệ thống có thể:

- Invalidate key ngay sau commit.
- Phát event để các cache subscriber xóa hoặc cập nhật bản sao.
- Tăng version/epoch để cache key cũ không còn được tra cứu.
- Dùng write-through để cập nhật cache cùng đường ghi.
- Dùng read-through hoặc cache-aside để nạp lại khi cần.
- Chấp nhận eventual consistency trong một khoảng đã định.

Invalidation có thể bị mất, đến trễ hoặc xử lý sai thứ tự. Vì vậy, kiểm thử cần xác minh cả đường event và cơ chế dự phòng TTL.

### 7.1. Invalidate trước hay sau commit?

Nếu xóa cache trước khi transaction nguồn commit, request đồng thời có thể đọc giá trị cũ từ nguồn rồi ghi ngược vào cache. Nếu invalidate sau commit nhưng event bị mất, cache có thể giữ dữ liệu cũ đến TTL. Cần thiết kế thứ tự, transaction/outbox và version để xử lý race condition.

### 7.2. Versioned key

Một cách tránh dùng lại entry cũ là đưa version hoặc generation vào cache key. Khi nguồn thay đổi, generation mới được công bố; request mới tra key mới. Cách này giảm phụ thuộc vào việc xóa đồng bộ mọi entry, nhưng cần kiểm soát nơi lưu generation và xử lý key cũ hết hạn.

### 7.3. Negative caching

Cache kết quả không tìm thấy cũng có thể tạo dữ liệu cũ. Một bản ghi vừa được tạo có thể vẫn bị trả về là không tồn tại nếu negative cache còn hiệu lực. TTL cho negative result thường cần được cân nhắc riêng và có invalidation khi tạo mới.

## 8. Staleness trong hệ thống nhiều tầng

Một kết quả có thể đi qua nhiều cache:

1. Database replica.
2. Cache trong service.
3. Distributed cache.
4. API gateway hoặc reverse proxy.
5. CDN.
6. Browser hoặc ứng dụng client.

Nếu mỗi tầng có TTL riêng, tổng tuổi dữ liệu không nhất thiết bằng TTL của tầng gần nguồn. Một tầng có thể cache lại response đã cũ và bắt đầu TTL mới. Vì vậy, cần truyền source timestamp/version hoặc age metadata xuyên suốt các tầng.

### 8.1. Cộng dồn tuổi dữ liệu

Nếu service nhận bản sao đã cũ 30 giây, cache nội bộ giữ thêm 60 giây và CDN giữ thêm 90 giây, caller cuối có thể thấy dữ liệu cũ khoảng 180 giây hoặc hơn, tùy cách refresh và Age metadata. Không nên cộng TTL một cách máy móc nếu tầng cache có revalidation; hãy đo end-to-end.

### 8.2. HTTP cache và Age

Với HTTP caching, các header như Cache-Control, Age, Date, ETag và Last-Modified giúp mô tả thời hạn và revalidation. Cần hiểu semantics của từng proxy/CDN và cấu hình shared/private cache. Không tự đặt header max-age ở nhiều tầng mà không kiểm tra cách Age được cập nhật.

### 8.3. Client cache

Ứng dụng mobile hoặc browser có thể giữ bản sao sau khi server đã invalidation. Nếu dữ liệu nhạy cảm với freshness, cần versioning, push invalidation hoặc revalidation ở client. Server không thể giả định xóa cache phía mình sẽ xóa bản sao ở thiết bị người dùng.

## 9. Replication lag và cache có thể làm cũ thêm dữ liệu

Cache thường đọc từ một replica để giảm tải primary. Nếu replica lag, dữ liệu có thể cũ trước khi được cache. Sau đó TTL chỉ đo thời gian kể từ cache write, không đo thời gian kể từ source commit.

Kiểm thử cần:

- Tạo write có transaction ID hoặc version xác định.
- Đo thời gian đến khi replica nhìn thấy version đó.
- Đọc qua cache và ghi lại source version.
- So sánh source commit, replica apply và cache write timestamp.
- Xác minh cache không làm mới TTL cho một version cũ hơn version đã quan sát.

Với yêu cầu read-your-writes, có thể cần đọc từ primary, truyền consistency token hoặc chờ replica đạt sequence tối thiểu. Một cache hit cũ không được phép vượt qua consistency requirement chỉ vì TTL chưa hết.

## 10. Clock, TTL và ranh giới thời gian

TTL dựa trên thời gian có thể gặp sai lệch khi đồng hồ hệ thống thay đổi, node lệch giờ hoặc process restart. Cần xác định implementation dùng wall clock, monotonic clock hay expiration timestamp từ một nguồn chung.

### 10.1. Monotonic time và wall clock

Monotonic clock phù hợp để đo khoảng thời gian trong cùng process vì không lùi khi đồng hồ hệ thống được chỉnh. Wall clock hữu ích cho timestamp xuyên hệ thống nhưng có thể bị lệch hoặc điều chỉnh.

Nếu cache lưu absolute expiration timestamp, các node phải có clock đủ đồng bộ hoặc có quy tắc xử lý skew. Nếu dùng relative TTL tại cache server, cần biết TTL được áp dụng từ lúc nào và server nào chịu trách nhiệm đếm.

### 10.2. Kiểm thử đúng ranh giới

Với TTL 60 giây, cần kiểm tra:

- Trước thời điểm hết TTL.
- Đúng gần thời điểm hết TTL.
- Ngay sau thời điểm hết TTL.
- Sau khi stale window kết thúc.
- Khi clock bị lệch trong giới hạn cho phép.
- Khi node restart hoặc cache failover.

Không dùng sleep dài và kỳ vọng chính xác đến mili giây nếu scheduler và clock không đảm bảo. Dùng controllable clock hoặc test hook khi có thể; kiểm tra khoảng thời gian và trạng thái thực thay vì giả định thread chạy đúng thời điểm.

## 11. Cache stampede khi nhiều entry hết hạn

Nếu nhiều key hết TTL cùng lúc, nhiều request có thể đồng thời gọi nguồn để refresh. Đây là cache stampede. Nguồn vừa phục hồi sau overload có thể bị đánh vào bởi hàng loạt refresh và lại quá tải.

Biện pháp thường dùng:

- Request coalescing/single-flight: một refresh cho mỗi key, các request khác chờ hoặc dùng stale nếu được phép.
- TTL jitter: phân tán thời điểm hết hạn.
- Background refresh có concurrency limit.
- Refresh queue có giới hạn và retry budget.
- Negative caching có thời hạn phù hợp.
- Warm-up theo batch nhỏ thay vì nạp toàn bộ key cùng lúc.

Kiểm thử cần tạo nhiều key cùng hết hạn và quan sát số lần gọi nguồn, concurrency, queue và latency. Xác minh refresh failure không khiến mọi caller cùng tạo một request mới đến nguồn.

## 12. Quy tắc sử dụng stale theo mức độ rủi ro

Một chính sách stale nên phân loại theo hậu quả của dữ liệu cũ:

| Loại dữ liệu | Ví dụ | Quy tắc cần xem xét |
|---|---|---|
| Nội dung ít nhạy cảm | Mô tả, ảnh, nội dung trợ giúp | Có thể cho stale-while-revalidate trong giới hạn |
| Dữ liệu tham khảo | Danh mục, cấu hình hiển thị | Dùng stale ngắn nếu version và phạm vi hợp lệ |
| Dữ liệu vận hành | Tồn kho, trạng thái xử lý | Giới hạn age chặt; kiểm tra trước quyết định ghi |
| Trạng thái giao dịch | Thanh toán, đơn hàng, hoàn tiền | Đọc nguồn nhất quán hoặc tra cứu transaction khi kết quả quan trọng |
| Quyền và bảo mật | Role, quyền truy cập, token revocation | Không dùng stale vượt freshness/revocation budget |
| Dữ liệu tổng hợp | Báo cáo, dashboard | Chấp nhận độ trễ nếu thời điểm cập nhật được công bố |

Không nên coi bảng này là TTL chuẩn. Nhóm sản phẩm và chủ sở hữu dữ liệu phải định nghĩa freshness budget cụ thể, hành vi khi nguồn lỗi và cách thông báo trạng thái stale.

### 12.1. Degraded response

Nếu dùng stale, response có thể mang metadata như dataAge, sourceVersion, stale hoặc asOf. Caller có thể hiển thị thông tin cập nhật lúc nào hoặc tránh thực hiện thao tác không an toàn.

Không để metadata freshness chỉ xuất hiện trong log nội bộ nếu caller cần quyết định có sử dụng kết quả hay không. Cũng không lộ thông tin nội bộ nhạy cảm qua metadata.

## 13. Kịch bản kiểm thử freshness và TTL

Mỗi kịch bản cần có loại dữ liệu, source version, thời điểm cập nhật, TTL, stale budget, hành vi dự kiến và cách đối soát.

| Kịch bản | Cách tạo | Điều cần xác minh |
|---|---|---|
| Fresh hit | Đọc entry còn trong freshness TTL | Cache hit trả đúng version và age |
| TTL boundary | Đọc ngay trước và sau expiry | Trạng thái fresh/stale/expired đúng hợp đồng |
| Stale-while-revalidate | Hết fresh TTL trong khi nguồn khỏe | Caller nhận stale theo policy, refresh chỉ chạy theo giới hạn |
| Stale-if-error | Hết TTL rồi làm nguồn lỗi | Chỉ dùng stale trong stale budget |
| Quá stale | Giữ nguồn lỗi đến khi stale budget hết | Từ chối hoặc degraded response theo hợp đồng |
| Replica lag | Làm replica chậm so với primary | Cache không che giấu version cũ |
| Invalidation race | Ghi nguồn đồng thời với request đọc | Không ghi ngược entry cũ sau invalidation |
| Negative cache | Cache not-found rồi tạo bản ghi | Kết quả không tồn tại được invalidated đúng |
| Cache stampede | Cho nhiều key hết TTL đồng thời | Refresh concurrency và upstream load có giới hạn |
| Clock skew | Cho node lệch giờ trong giới hạn thử | TTL và age không bị tính sai ngoài policy |
| Cache failover | Chuyển sang node/cache mới | Freshness metadata và version được bảo toàn |
| Multi-layer cache | Cache ở service và proxy/CDN | Age end-to-end không vượt freshness budget |

## 14. Cách chạy một bài test stale-data có thể tái lập

Một quy trình tham khảo:

1. Tạo bản ghi có ID riêng và version ban đầu.
2. Ghi source updated timestamp hoặc commit sequence.
3. Đọc qua đường cache và xác nhận version được lưu.
4. Cập nhật nguồn sang version mới.
5. Kích hoạt invalidation hoặc để TTL chạy theo kịch bản.
6. Đọc ở các thời điểm đã định trước.
7. Ghi version, age, cache status và source status mỗi lần đọc.
8. Làm chậm hoặc ngắt dependency nếu kịch bản yêu cầu.
9. Xác minh stale policy, caller behavior và giới hạn thời gian.
10. Khôi phục dependency, refresh và đối soát version.

Nên dùng controllable clock hoặc API test để điều khiển thời gian. Nếu phải chờ thật, dùng deadline có biên an toàn và ghi timestamp thực tế; tránh giả định test thread thức dậy chính xác tại ranh giới TTL.

### 14.1. Kiểm tra không có TTL reset giả

Tạo dữ liệu từ replica đang lag, ghi vào cache và quan sát source timestamp. Sau đó đọc lặp lại từ cache. Xác minh age tiếp tục tăng từ source update timestamp, không được đặt lại về zero mỗi lần cache hit.

### 14.2. Kiểm tra invalidation đến trễ

Commit version mới rồi trì hoãn event invalidation. Trong khoảng đó, kiểm tra cache có phục vụ version cũ không, response có đánh dấu stale không và hành động ghi có bị chặn nếu freshness yêu cầu nghiêm ngặt không.

### 14.3. Kiểm tra stale-if-error

Cho entry vượt fresh TTL, sau đó làm nguồn lỗi. Xác minh hệ thống chỉ phục vụ stale trong khoảng được cho phép, ghi lại age thực và chuyển sang unavailable hoặc nguồn dự phòng khi stale budget hết.

## 15. Tiêu chí đạt

Tiêu chí cần được xác định theo hợp đồng dữ liệu. Một bài test có thể đặt các điều kiện:

- Source timestamp hoặc version được giữ xuyên suốt đường cache.
- Tuổi dữ liệu được tính từ mốc nguồn phù hợp.
- Cache không reset tuổi dữ liệu khi chỉ đọc lại entry.
- Fresh, stale, expired và invalid được phân biệt rõ.
- TTL và stale window được áp dụng đúng ở từng tầng.
- Stale chỉ được phục vụ cho loại dữ liệu và tình huống đã cho phép.
- Dữ liệu hết freshness budget không được dùng cho quyết định nhạy cảm.
- Invalidation và versioning không cho dữ liệu lùi phiên bản vượt policy.
- Refresh có giới hạn concurrency, deadline và retry.
- Cache stampede không làm dependency quá tải.
- Clock skew và missing metadata được xử lý theo quy tắc.
- Caller có đủ metadata để biết thời điểm/version của kết quả khi cần.
- SLI latency/availability và tính đúng dữ liệu đều đạt tiêu chí.
- Bằng chứng cho phép tính age và tái hiện quyết định dùng stale.

Một cache hit nhanh nhưng trả dữ liệu cũ ngoài giới hạn phải được xem là không đạt đối với yêu cầu freshness, dù latency tốt. Ngược lại, stale response trong giới hạn đã phê duyệt có thể là hành vi degraded mode hợp lệ khi nguồn lỗi.

## 16. Ví dụ: tồn kho và quyết định nhận đơn

Giả sử trang sản phẩm hiển thị tồn kho được cache trong 30 giây. Một giao dịch vừa bán hết sản phẩm ở nguồn chính nhưng event invalidation bị trễ.

### 16.1. Tách hiển thị và quyết định ghi

Trang sản phẩm có thể hiển thị số tồn kho gần nhất cùng thời điểm cập nhật, nhưng thao tác đặt hàng cần kiểm tra tồn kho tại nguồn có consistency phù hợp hoặc dùng cơ chế reservation có tính nguyên tử. Không nên xem con số hiển thị từ cache là quyền bảo đảm giữ hàng.

### 16.2. Kịch bản thử

1. Ghi tồn kho version 41 với số lượng 1.
2. Nạp version 41 vào cache.
3. Bán/reserve mặt hàng ở nguồn, tạo version 42 với số lượng 0.
4. Trì hoãn invalidation của version 42.
5. Đọc trang sản phẩm trong freshness/stale window.
6. Thử đặt hàng bằng API ghi.
7. Khôi phục invalidation và đọc lại cache.

### 16.3. Tiêu chí đạt

- Response hiển thị có source version/age theo hợp đồng.
- API đặt hàng không chấp nhận giao dịch thứ hai chỉ dựa trên cache cũ.
- Invalidation đến trễ không tạo oversell.
- Khi stale budget hết, hệ thống không tiếp tục trình bày dữ liệu như fresh.
- Log và transaction evidence liên kết được version 41, version 42 và quyết định đặt hàng.

## 17. Ví dụ: stale cache khi dependency không sẵn sàng

Một dịch vụ hồ sơ người dùng lấy dữ liệu từ dependency đang gián đoạn. Cache còn bản sao được cập nhật 90 giây trước; freshness TTL là 60 giây và stale-if-error window là 120 giây.

Theo chính sách minh họa, dữ liệu có thể được phục vụ như stale trong khoảng tuổi cho phép khi dependency lỗi. Response cần đánh dấu thời điểm cập nhật để caller biết. Khi tuổi vượt giới hạn stale-if-error, service phải chuyển sang hành vi đã định nghĩa, chẳng hạn trả unavailable hoặc yêu cầu caller thử lại sau.

Không áp dụng cùng chính sách cho quyền truy cập hoặc trạng thái giao dịch nếu hậu quả dùng dữ liệu cũ cao hơn. Freshness budget và stale budget phải được phê duyệt theo loại dữ liệu.

## 18. Quan sát và bằng chứng cần lưu

Để chứng minh một kết quả được dùng đúng thời điểm, cần thu thập:

- Key hoặc record ID đã được bảo vệ phù hợp.
- Source version, source updated timestamp hoặc commit sequence.
- Replica observed/applied version nếu có.
- Cache write time, expiry time và cache status.
- Response generated time và age tại thời điểm trả.
- Caller operation ID và thời điểm sử dụng.
- TTL, stale window và policy version đang áp dụng.
- Invalidation event ID, publish/consume time và kết quả xử lý.
- Refresh attempt, latency, error và concurrency.
- Cache hit/miss, stale hit, expired reject và fallback count.
- Clock offset hoặc tình trạng đồng bộ thời gian liên quan.
- SLI latency, error rate và dependency health.

Không ghi payload nhạy cảm hoặc token vào log chỉ để chứng minh freshness. Dùng ID, version và timestamp đủ để đối soát. Đảm bảo timestamp có timezone rõ và phân biệt event time với ingestion time.

### 18.1. Metric hữu ích

- Data age histogram theo data class.
- Stale response count và stale response age.
- Cache hit/miss/expired/invalid count.
- Refresh success/failure và refresh duration.
- Invalidation lag và invalidation failure.
- Replica lag hoặc version gap.
- Stampede/coalesced request count.
- Upstream QPS do cache refresh.
- Tỷ lệ response vượt freshness budget.

Không gắn từng record ID vào metric label nếu tạo cardinality lớn. Dùng nhóm dữ liệu hoặc cache namespace hữu hạn; chi tiết từng record để trong trace/log có kiểm soát.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi TTL là tuổi dữ liệu | Cache entry có thể đã cũ trước khi được ghi | Giữ source timestamp/version |
| Reset TTL mỗi lần cache hit | Dữ liệu cũ được giữ vô hạn | Tách cache retention khỏi source freshness |
| Coi TTL hết là phải xóa ngay trong mọi trường hợp | Bỏ lỡ stale-if-error hợp lệ | Định nghĩa fresh, stale và expired riêng |
| Dùng stale cho mọi loại dữ liệu | Quyết định nhạy cảm dựa trên trạng thái cũ | Phân loại theo rủi ro nghiệp vụ |
| Không truyền Age/version qua nhiều tầng | Caller không biết dữ liệu cũ bao lâu | Theo dõi freshness end-to-end |
| Đọc replica lag rồi cache với TTL mới | Kéo dài dữ liệu cũ ngoài dự kiến | Kiểm tra version và source update time |
| Chỉ dựa vào invalidation event | Event mất hoặc đến trễ làm cache cũ | Kết hợp version, TTL và reconciliation |
| Refresh đồng thời mọi key | Cache stampede làm nguồn quá tải | Single-flight, jitter và concurrency limit |
| Dùng wall clock không xét skew | TTL và age sai giữa node | Đồng bộ clock hoặc dùng sequence/monotonic duration |
| Chỉ đo cache hit ratio | Cache nhanh nhưng dữ liệu có thể stale | Đo data age và stale response |
| Không test negative cache | Bản ghi mới vẫn bị báo không tồn tại | TTL riêng và invalidation khi tạo mới |

## 20. Checklist trước khi kết luận

- [ ] Đã phân loại dữ liệu theo freshness requirement và rủi ro sử dụng stale.
- [ ] Đã xác định source update time, observed time và cache write time.
- [ ] TTL có ngữ nghĩa và điểm bắt đầu rõ ràng.
- [ ] Tuổi dữ liệu được đo từ mốc nguồn phù hợp.
- [ ] Fresh, stale, expired và invalid là các trạng thái riêng.
- [ ] Stale-while-revalidate và stale-if-error có giới hạn riêng.
- [ ] Invalidation, versioning và replication lag được kiểm thử.
- [ ] Cache nhiều tầng không reset tuổi dữ liệu một cách giả tạo.
- [ ] Clock skew, counter/version lùi và missing timestamp được xử lý.
- [ ] Cache stampede được giới hạn bằng coalescing, jitter hoặc concurrency control.
- [ ] Caller nhận metadata freshness khi cần để quyết định sử dụng.
- [ ] Dữ liệu vượt freshness/stale budget không được dùng sai mục đích.
- [ ] SLI latency/availability được đánh giá cùng tính đúng dữ liệu.
- [ ] Có kịch bản TTL boundary, dependency failure, invalidation race và cache failover.
- [ ] Bằng chứng version, timestamp, policy và response được lưu để tái lập.

TTL chỉ là một phần của chính sách freshness. Muốn biết kết quả còn được dùng hay không, hệ thống phải giữ được nguồn gốc và version của dữ liệu, đo tuổi từ mốc phù hợp, phân biệt stale với invalid và áp dụng stale policy theo rủi ro nghiệp vụ. Kiểm thử cần đi qua ranh giới TTL, invalidation, replica lag, cache nhiều tầng và dependency failure. Khi response có thể được đối soát bằng version, timestamp, policy và trạng thái caller, nhóm mới chứng minh được dữ liệu cũ chỉ được dùng trong giới hạn đã chấp nhận.
