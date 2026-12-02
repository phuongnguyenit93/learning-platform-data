# Danh sách kiểm tra trước khi đưa lớp truy cập phi quan hệ vào sử dụng

Một lớp truy cập NoSQL sẵn sàng đưa vào sử dụng khi nhóm có bằng chứng rằng nó giữ đúng bất biến nghiệp vụ, đáp ứng tải đã xác định, xử lý lỗi theo hợp đồng và có đường phục hồi được kiểm chứng. Kết nối thành công đến cơ sở dữ liệu hoặc chạy qua một kịch bản thuận lợi chưa đủ để kết luận.

Bài học này cung cấp checklist cho ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j. Không phải dự án nào cũng dùng cả bốn kho. Mỗi tiêu chí được áp dụng theo vai trò thực tế: nguồn dữ liệu có thẩm quyền, cache, bản chiếu theo truy vấn hoặc graph phục vụ gợi ý.

Tình huống xuyên suốt là một cửa hàng trực tuyến: MongoDB giữ sản phẩm, tồn kho và đơn; Redis cache dữ liệu danh mục; Cassandra có thể giữ bản chiếu lịch sử đơn; Neo4j có thể phục vụ truy vấn quan hệ khách hàng. Một hệ thống chỉ dùng MongoDB vẫn có thể áp dụng checklist, đồng thời ghi rõ các tiêu chí không áp dụng và lý do.

## 1. Cách sử dụng checklist

Mỗi tiêu chí cần bốn thông tin:

| Trường | Nội dung cần ghi |
|---|---|
| Trạng thái | Đạt, chưa đạt hoặc không áp dụng |
| Bằng chứng | Cấu hình đã kiểm tra, kết quả thử nghiệm, kế hoạch truy vấn hoặc biên bản phục hồi |
| Người chịu trách nhiệm | Vai trò hoặc người có thể giải thích và xử lý vấn đề |
| Điều kiện theo dõi | Việc còn thiếu, hạn xử lý hoặc điều kiện cần đánh giá lại |

Không đánh dấu “đạt” chỉ vì đã viết mã hoặc đã có một mục trong tài liệu. Ví dụ, “có retry” chỉ là mô tả triển khai; bằng chứng cần cho thấy retry không ghi lặp, không vượt ngân sách và không khuếch đại lỗi quá tải.

“Không áp dụng” cũng là một quyết định cần giải thích. Có thể ghi “không dùng Cassandra trong phiên bản này”, nhưng không ghi “không áp dụng” cho khả năng phục hồi dữ liệu gốc chỉ vì chưa có thời gian thử.

### Phân biệt điều kiện chặn và cải tiến có thể theo dõi

Những thiếu sót làm sai dữ liệu, vượt quyền truy cập, không xác định được kết quả ghi hoặc không phục hồi được nguồn quan trọng thường là điều kiện chặn. Một tối ưu không ảnh hưởng hợp đồng đã đo có thể được theo dõi sau khi đưa vào sử dụng, với phạm vi và người chịu trách nhiệm rõ ràng.

Không dùng tổng số ô đạt để bù một điều kiện chặn. Có 49 tiêu chí đạt và một tiêu chí chống trừ tồn kho hai lần chưa đạt vẫn chưa chứng minh luồng đặt đơn an toàn.

Checklist là hồ sơ tại một thời điểm. Đổi driver, shard key, consistency level, cấu trúc graph, cách cache hoặc tải dự kiến đều có thể làm một số bằng chứng cũ không còn phù hợp.

## 2. Phạm vi dữ liệu và hợp đồng truy cập đã rõ chưa?

Trước tiên, xác định nơi chịu trách nhiệm cho từng dữ kiện và từng bất biến. Nếu không rõ nguồn có thẩm quyền, những tiêu chí về retry, cache và phục hồi sẽ khó đánh giá.

| Tiêu chí | Bằng chứng cần có | Khi thiếu có thể xảy ra |
|---|---|---|
| Mỗi loại dữ kiện có nguồn có thẩm quyền | Sơ đồ nguồn, cache, bản chiếu và đường đồng bộ | Hai kho cùng được coi là đúng nhưng dữ liệu khác nhau |
| Mỗi endpoint có mẫu truy cập cụ thể | Khóa, bộ lọc, thứ tự, giới hạn kết quả, tần suất và tải đồng thời | Truy vấn toàn bộ rồi lọc trong Java |
| Độ mới của từng kết quả được công bố | Hợp đồng đọc sau ghi, độ trễ bản chiếu, dữ liệu cache được phép cũ | Người dùng vừa tạo đơn nhưng bị báo không có đơn |
| Bất biến ghi được liệt kê | Chống tạo đơn trùng, tồn kho không âm, chuyển trạng thái hợp lệ | Từng lệnh hợp lệ nhưng toàn nghiệp vụ sai |
| Tenant và quyền truy cập đi xuyên toàn bộ adapter | Hợp đồng API, truy vấn và kiểm tra quyền | Rò dữ liệu giữa tenant hoặc người dùng |
| Mỗi truy vấn có giới hạn công việc | Kích thước trang, số cạnh duyệt, số partition, timeout | Một request nhỏ gây lượng công việc không giới hạn |
| Kết quả khi không tìm thấy, timeout và lỗi phụ thuộc đã định nghĩa | Mã lỗi/trạng thái và đường tra kết quả | Timeout bị hiểu nhầm là thao tác đã hủy |

Một ma trận vai trò tham chiếu:

| Nhóm truy cập | Kho trong ví dụ | Cam kết cần đánh giá |
|---|---|---|
| Tạo đơn và giữ hàng | MongoDB nguồn | Chống trùng, nguyên tử nghiệp vụ và độ bền xác nhận ghi |
| Xem thẻ sản phẩm | Redis cache, MongoDB nguồn | Độ cũ chấp nhận, tải khi cache miss, xác minh lại khi checkout |
| Xem lịch sử đơn | Cassandra bản chiếu nếu có | Độ trễ đồng bộ, thứ tự, phân trang và đường đọc đơn vừa tạo |
| Gợi ý khách hàng | Neo4j bản chiếu nếu có | Số bước duyệt, giới hạn tải và kiểm tra quyền tại nguồn |

Không dùng dữ liệu cache để quyết định tồn kho hoặc quyền chỉ vì thao tác đọc nhanh hơn. Nếu một bản chiếu được giao quyền quyết định nghiệp vụ, phải đánh giá lại nó như một nguồn có thẩm quyền, với các bảo đảm tương ứng.

## 3. Driver và vòng đời tài nguyên Java

Chốt driver từ mô hình thực thi và khả năng tương thích thực tế, không chỉ từ việc thư viện xuất hiện trong dependency tree. Lưu phiên bản JDK, driver, máy chủ và topology trong hồ sơ triển khai; đối chiếu tài liệu tương thích khi chọn phiên bản.

| Tiêu chí | Cách kiểm chứng |
|---|---|
| Driver phù hợp máy chủ, JDK và tính năng cần dùng | Ma trận tương thích của dự án; chạy các thao tác thật có transaction, routing hoặc cluster nếu sử dụng |
| Đồng bộ hoặc reactive được chọn có chủ đích | Sơ đồ luồng xử lý; không chặn event loop bằng driver blocking |
| Client/driver được dùng lại theo khuyến nghị | Số instance thực tế và số kết nối khi có tải |
| Session, transaction, connection chuyên biệt được đóng đúng phạm vi | Kiểm tra vòng đời và thử lặp nhiều request để phát hiện rò tài nguyên |
| Không chia sẻ đối tượng không an toàn giữa các request | Kiểm tra phạm vi session/transaction và bài thử đồng thời |
| Serialization được xác định | Mapping ID, ngày giờ, số tiền, phiên bản, null và trường thiếu |
| Prepared/bound query được dùng khi thích hợp | Truy vấn không ghép trực tiếp dữ liệu người dùng thành cú pháp |
| Các giá trị cấu hình hiệu lực có thể quan sát | Snapshot cấu hình đã che secret; không chỉ xem file mẫu |

### Điểm chú ý theo driver

- **MongoDB:** dùng lại client; session và transaction thuộc đúng luồng công việc; kiểm tra read/write concern, read preference và timeout hiệu lực. Callback giao dịch có thể chạy lại theo cơ chế driver, nên không đặt tác dụng ngoài cơ sở dữ liệu vào đó.
- **Redis:** đánh giá Lettuce hoặc Jedis theo mô hình đồng thời và topology. Không mặc định mọi connection đều chia sẻ an toàn cho mọi cách dùng; thao tác blocking, pub/sub, transaction hoặc pipeline có yêu cầu phạm vi riêng.
- **Cassandra:** dùng lại session phù hợp; chuẩn bị statement và bind dữ liệu cho mỗi thao tác; kiểm tra consistency level, paging, retry, speculative execution và cờ idempotent theo nghiệp vụ.
- **Neo4j:** dùng lại driver; tạo session/transaction theo phạm vi công việc và đóng tài nguyên; không chia sẻ session cho các tác vụ đồng thời tùy ý. Nếu cần đọc thấy lần ghi trước qua routing, thiết kế cách truyền ngữ cảnh nhất quán/bookmark phù hợp.

Một số thư viện dùng pool rõ ràng; một số multiplex nhiều request trên kết nối. Không áp một quy tắc “mỗi request mở một kết nối vật lý” cho tất cả các driver.

### Kiểm tra kiểu dữ liệu tại ranh giới

Tiền tệ nên có biểu diễn số học và đơn vị rõ ràng; không dùng số thực nhị phân một cách vô thức cho tổng tiền. Thời gian cần có quy ước múi giờ và độ chính xác. Phiên bản dùng chống ghi đè phải giữ được độ chính xác qua serializer và driver.

Kiểm tra các giá trị biên: ID rỗng, chuỗi Unicode, số lượng âm, số lớn, ngày giờ cùng timestamp và trường không còn tồn tại sau nâng cấp schema. Một mapping sai có thể âm thầm làm hỏng cursor, so sánh phiên bản hoặc khóa chống trùng.

## 4. Timeout, giới hạn đồng thời và retry

Một request có ngân sách chung, gồm chờ tài nguyên, gọi driver, backoff và xử lý kết quả. Cấu hình timeout từng thành phần phải được xét trong ngân sách đó.

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Có deadline tổng cho request hoặc job | Cấu hình hiệu lực và log thời gian còn lại |
| Chờ pool/hàng đợi có giới hạn | Thử tải vượt khả năng; request không treo vô hạn |
| Từng thao tác đích có giới hạn phù hợp | Thử kho chậm và mất phản hồi; phân biệt phía gọi dừng chờ với máy chủ dừng chạy |
| Số công việc đang chạy được giới hạn | Kết quả khi bão hòa, số kết nối và bộ nhớ |
| Retry có số lần tối đa, backoff và jitter phù hợp | Trace các lần thử trong kịch bản lỗi |
| Không retry lỗi nghiệp vụ hoặc lỗi đầu vào cố định | Ca thiếu tồn kho, sai quyền và payload không hợp lệ |
| Retry xuyên các tầng không nhân tải ngoài dự kiến | Đếm lần gửi HTTP, service, driver và consumer |
| Tôn trọng cancellation/interrupt | Ca hủy request; không nuốt interrupt rồi tiếp tục lặp |
| Có chính sách giảm tải khi phụ thuộc hỏng | Tải được giới hạn và phản hồi theo hợp đồng |

Đặt tên riêng cho `operationId` ổn định của ý định nghiệp vụ và `attemptId` của mỗi lần thử. Sau timeout chưa rõ kết quả, gửi lại cùng operation ID; không tạo một ý định mới để né lỗi.

Một giá trị “timeout 2 giây” trong file cấu hình không chứng minh toàn bộ request dừng trong 2 giây. Driver có thể có thời gian chờ kết nối, thực thi, retry hoặc chọn server riêng. Phải đo đường chạy thực tế và đối chiếu tài liệu của phiên bản đang dùng.

Backoff giúp giảm nhịp gửi lại, nhưng không thay giới hạn đồng thời và hàng đợi. Khi nguồn đã quá tải, retry không kiểm soát có thể biến một lỗi cục bộ thành lỗi diện rộng.

## 5. Tính đúng đắn của ghi, giao dịch và chống trùng

Đây là nhóm kiểm tra quan trọng với nguồn nghiệp vụ. Không đánh dấu đạt chỉ vì một lệnh đơn lẻ có tính nguyên tử.

| Tiêu chí | Ca kiểm chứng tối thiểu |
|---|---|
| Khóa chống trùng có phạm vi và thời hạn rõ ràng | Cùng key/cùng payload; cùng key/khác payload; request đến muộn |
| Receipt được phối hợp với tác dụng nghiệp vụ | Dừng sau ghi nhưng trước trả response; gửi lại không tạo tác dụng thứ hai |
| Ràng buộc unique/constraint đã tồn tại trước khi nhận tải | Xác minh metadata và thử request cạnh tranh |
| Cập nhật có điều kiện bảo vệ phiên bản/trạng thái | Hai người sửa cùng phiên bản; chỉ kết quả hợp lệ được chấp nhận |
| Tồn kho hoặc giới hạn số lượng được kiểm tra cùng thao tác ghi | Hai operation khác nhau tranh phần tồn kho cuối |
| Transaction đúng phạm vi và topology hỗ trợ | Lỗi ở giữa nhiều bước; kiểm tra toàn bộ thay đổi được commit/abort đúng hợp đồng |
| Callback có thể retry không gây tác dụng ngoài DB | Chạy lại callback không gửi email/thanh toán hai lần |
| Kết quả ghi chưa rõ có đường giải quyết | Tra operation/receipt theo ngữ nghĩa nhất quán thích hợp |
| Chuyển trạng thái và bù trừ xử lý lặp an toàn | Hủy/hết hạn lặp không hoàn tồn kho hai lần |
| Outbox phối hợp với ghi nguồn nếu có phát sự kiện | Nguồn commit khi relay dừng; sự kiện vẫn có thể phát tiếp |

Một khóa unique chỉ bảo vệ điều kiện duy nhất mà nó biểu diễn. Nếu tồn kho và receipt nằm ở hai bước không nguyên tử, vẫn có khoảng trống lỗi dù operation ID không trùng.

### Điều cần xác nhận riêng cho từng kho

**MongoDB:** ranh giới document và transaction, cấu hình read/write concern, ngữ nghĩa đọc sau ghi, ràng buộc unique khi sharding. Giao dịch ở MongoDB không bao gồm một lời gọi HTTP sang thanh toán.

**Redis:** lệnh nguyên tử, script/function, `MULTI/EXEC` và pipeline có ngữ nghĩa khác nhau. Script thực thi nguyên tử nhưng không tự rollback mọi ghi trước một lỗi runtime. Nếu dùng nhiều khóa trong cluster, kiểm tra quy tắc hash slot. TTL hoặc eviction không được âm thầm xóa bằng chứng chống trùng còn cần thiết.

**Cassandra:** consistency level không phải giao dịch nghiệp vụ tổng quát xuyên mọi partition. LWT cần xử lý kết quả chưa rõ và chi phí tương ứng. Đánh dấu statement idempotent chỉ hướng dẫn driver; nó không biến bộ đếm hoặc thao tác không an toàn thành an toàn.

**Neo4j:** graph transaction và constraint phải phản ánh định danh thật. `MERGE` theo một pattern có thuộc tính thay đổi không tự nhận ra cùng ý định. Callback managed transaction phải chịu được chạy lại.

## 6. Truy vấn, chỉ mục và khả năng mở rộng

Chỉ mục cần xuất phát từ truy vấn thực tế và được kiểm chứng dưới dữ liệu đủ đại diện. Dữ liệu thử phải có phân bố lệch: sản phẩm nóng, khách có rất nhiều đơn, tenant lớn và node graph bậc cao.

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Truy vấn quan trọng có kế hoạch thực thi được xem xét | Kế hoạch trên dữ liệu đủ đại diện, không chỉ collection rỗng |
| Chỉ mục khớp bộ lọc và thứ tự | Lượng dữ liệu duyệt so với số kết quả; không có sort/scan đắt ngoài dự kiến |
| Phân trang có khóa phá hòa và hợp đồng biến động dữ liệu | Ca cùng giá/cùng thời gian; thêm/sửa/xóa giữa các trang |
| Không có N+1 không giới hạn trong Java | Số truy vấn trên một request khi tăng kích thước trang |
| Kích thước batch và kết quả được giới hạn | Memory, thời gian xử lý và kích thước payload |
| Chi phí ghi của chỉ mục được đo | Độ trễ ghi và dung lượng trước/sau thiết kế chỉ mục |
| Khóa phân phối được đánh giá theo tải lệch | Hot partition/shard/key/node, không chỉ dung lượng trung bình |
| Có kế hoạch dung lượng và tăng tải | Dữ liệu, chỉ mục, log, kết nối và tài nguyên dự phòng |

### MongoDB

Với danh mục theo tenant, danh mục chính và tiền tệ, truy vấn thử cần phản ánh đủ điều kiện:

```javascript
db.products.find({
  tenantId: "shop-a",
  primaryCategoryId: "keyboard",
  status: "ACTIVE",
  currency: "VND"
})
.sort({ priceMinor: 1, _id: 1 })
.limit(24)
.explain("executionStats")
```

Xem số khóa/document duyệt, số trả về và các bước xử lý; không chỉ nhìn `executionTimeMillis` của một lần chạy thuận lợi. Kiểm tra trang đầu và trang sâu theo đúng cơ chế cursor, các bộ lọc tùy chọn và trường hợp dữ liệu lệch.

Nếu document có mảng, đánh giá kích thước tăng trưởng và ảnh hưởng của multikey index lên truy vấn. Nếu dùng sharding, xem shard key có giúp định tuyến các truy vấn quan trọng hay làm chúng phân tán rộng. Thêm chỉ mục không tự sửa được một shard key làm tenant lớn dồn tải vào một nơi.

### Redis

- Kích thước key/value, số lượng khóa, TTL và chính sách eviction được dự tính.
- Khóa nóng và batch lớn được thử với tải thực tế.
- Hit ratio đi cùng độ trễ miss và mức tải nguồn; không đánh giá cache chỉ bằng hit ratio.
- Đường request không quét toàn bộ keyspace để tìm dữ liệu theo thuộc tính.
- Tác vụ quản trị duyệt khóa có giới hạn và kế hoạch riêng; thao tác duyệt không được hiểu là ảnh chụp nhất quán nếu cơ chế không bảo đảm.

Nếu eviction xảy ra, ứng dụng phải phân biệt ý nghĩa của việc mất cache với mất trạng thái nghiệp vụ. Nếu chính sách từ chối ghi khi hết bộ nhớ được dùng, kiểm tra đường lỗi ghi đó; đừng chỉ giả định mọi vấn đề Redis sẽ trở thành cache miss vô hại.

### Cassandra

- Partition key xuất phát từ mẫu truy cập và có giới hạn tăng trưởng phù hợp.
- Clustering key hỗ trợ thứ tự/phân trang cần thiết.
- Có số đo kích thước partition, lượng tombstone và phân bố tải.
- Truy vấn không phụ thuộc vào lọc rộng không được dự trù để phục vụ tải thường xuyên.
- TTL, xóa, compaction và repair được xem xét cùng yêu cầu đọc và phục hồi.
- Bảng phục vụ “đơn của khách trong tháng” không bị dùng như một bảng truy vấn tùy ý toàn hệ thống.

Bucket thời gian giúp giới hạn tăng trưởng nhưng làm tăng số partition phải đọc. Đo khách hàng có lịch sử dài và khách hàng có số đơn dồn trong một bucket. Không lấy số đơn trung bình để kết luận partition luôn nhỏ.

### Neo4j

- Điểm bắt đầu truy vấn được định danh bằng property/constraint thích hợp.
- Số bước duyệt, loại cạnh và hướng cạnh được chỉ định theo nghiệp vụ.
- Có dữ liệu thử chứa chu trình và node bậc cao.
- Kế hoạch truy vấn được xem với `EXPLAIN` hoặc công cụ phù hợp; dùng `PROFILE` cho truy vấn đã được kiểm soát trong môi trường thử.
- Có timeout và giới hạn công việc ngoài giới hạn kết quả.

`LIMIT 20` chỉ giới hạn số hàng trả về; một truy vấn vẫn có thể duyệt lượng lớn cạnh trước khi tìm ra 20 hàng. Nếu lấy mẫu hoặc cắt tập trung gian để giảm tải, ghi rõ kết quả trở thành xấp xỉ.

## 7. Cache và bản chiếu dẫn xuất

Cache và bản chiếu thường làm giảm độ trễ đọc, đồng thời thêm các trạng thái dữ liệu cũ, thiếu hoặc lệch nguồn. Những trạng thái này phải có hợp đồng và đường phục hồi.

| Tiêu chí | Bằng chứng hoặc ca thử |
|---|---|
| Biết chính xác trường nào được sao chép | Schema bản chiếu và nguồn của từng dữ kiện |
| Độ cũ chấp nhận được đặt theo nghiệp vụ | Đo từ nguồn commit đến kết quả nhìn thấy, không chỉ consumer lag |
| Cache key có tenant, phiên bản cấu trúc và phạm vi cần thiết | Ca tenant trùng ID; đổi schema; kết quả phụ thuộc quyền |
| Chống nhiều request nạp lại cùng lúc | Hot key hết hạn; nhiều instance cùng cache miss |
| Đường bỏ qua cache có ngân sách | Redis lỗi trong lúc tải cao; nguồn không bị dồn tải vô hạn |
| Vô hiệu hóa/cache-aside có cuộc đua được xử lý theo hợp đồng | Đọc cũ rồi ghi cache sau lần invalidate |
| Consumer xử lý trùng và sai thứ tự | Phát lại phiên bản cũ sau phiên bản mới |
| Xóa không làm dữ liệu cũ sống lại | Tombstone hoặc cơ chế phiên bản sau xóa |
| Checkpoint không vượt phần việc chưa hoàn tất | Batch lỗi từng phần hoặc xử lý song song theo partition |
| Có cách dựng lại và chuyển tuyến | Bootstrap, replay, đối soát, cutover và rollback đã thử |

TTL không bảo đảm mọi request thấy dữ liệu mới ngay khi nguồn đổi. Xóa cache sau cập nhật cũng có thể đua với một lần nạp dữ liệu cũ. Cần đánh giá mức cũ thực tế và xác minh lại những quyết định nhạy cảm tại nguồn.

### Đánh giá độ trễ đủ đầu cuối

```text
nguồn commit
  -> outbox được phát
  -> sự kiện tới consumer
  -> bản chiếu được ghi
  -> truy vấn/cache nhìn thấy trạng thái mới
```

Consumer ở cuối stream hiện tại không chứng minh outbox tại nguồn đã phát hết. Theo dõi riêng từng chặng và tuổi dữ kiện chưa xử lý lâu nhất.

Nếu sự kiện bị đưa vào khu vực cách ly, không chỉ tăng checkpoint rồi báo bản chiếu đầy đủ. Phải ghi nhận phạm vi sai lệch, điều kiện chặn sử dụng nếu có và cách phát lại sau khi sửa lỗi.

Nếu bản chiếu kết hợp sản phẩm, đơn hàng và graph, một số phiên bản duy nhất có thể không mô tả tất cả nguồn. Lưu các phiên bản phụ thuộc hoặc định nghĩa aggregate dẫn xuất có vòng đời riêng; không so sánh bộ đếm độc lập như cùng một thứ tự.

## 8. Bảo mật và kiểm soát dữ liệu

Kiểm tra bảo mật ở lớp truy cập là kiểm tra đường dữ liệu thực tế: cách xác thực, quyền tài khoản dịch vụ, tham số truy vấn và nội dung được sao chép/ghi log.

| Tiêu chí | Cách kiểm chứng |
|---|---|
| Kết nối và xác minh danh tính máy chủ theo cấu hình yêu cầu | Thử certificate/hostname sai; không tắt kiểm tra để vượt lỗi |
| Secret không nằm trong mã và log | Kiểm tra cấu hình, exception và công cụ quan sát đã che secret |
| Tài khoản dịch vụ có quyền phù hợp vai trò | Tài khoản đọc không tạo/xóa dữ liệu; tài khoản ứng dụng không có quyền quản trị không cần thiết |
| Cơ chế xoay credential/certificate được thử | Thay secret trong môi trường thử, kiểm tra reconnect và tác động đến request đang chạy |
| Dữ liệu người dùng được bind và giới hạn | Chuỗi chứa toán tử, ký tự đặc biệt, query quá dài hoặc collection name không hợp lệ |
| Tenant và quyền được thực thi mọi đường đọc/ghi | Truy vấn ID trực tiếp, cache, batch, graph và endpoint tra receipt |
| Bản chiếu chỉ giữ trường cần thiết | Kiểm tra schema, log sự kiện và cache kết quả |
| Thao tác quản trị tách khỏi luồng request | Không cho người dùng chọn tùy ý tên collection/keyspace/database hoặc generation |
| Xóa/lưu giữ dữ liệu có phạm vi rõ | Danh sách nguồn, cache, bản chiếu, event log và backup liên quan |

Với MongoDB, không cho client tùy ý gửi một BSON filter đầy đủ vào repository. Với Cypher hoặc CQL, bind tham số không thay cho việc giới hạn cấu trúc truy vấn mà người gọi được phép lựa chọn. Với Redis, key namespace và tenant scope phải được dựng ở phía ứng dụng theo quy tắc ổn định.

Một bản chiếu quyền hoặc graph gợi ý có thể chậm. Nếu quy tắc riêng tư thay đổi cần hiệu lực ngay cho hành động nhạy cảm, kiểm tra ở nguồn có thẩm quyền. Không trả dữ liệu riêng tư chỉ vì một bản sao cũ còn cho thấy quan hệ.

## 9. Quan sát, health check và xử lý sự cố

### Quan sát đủ để giải thích kết quả

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Trace nối endpoint với thao tác kho | Nhìn được số lần gọi, thời gian chờ và retry của một operation |
| Metric tách thời gian chờ với xử lý | Pool/queue, chọn server/kết nối, thực thi và backoff nếu công cụ hỗ trợ |
| Có chỉ số về đúng đắn và độ trễ dữ liệu | Operation trùng, phiên bản lệch, outbox lag, projection lag, cache miss |
| Alert gắn với ảnh hưởng và hành động | Ngưỡng theo hợp đồng, người tiếp nhận và runbook |
| Log có đủ mã lỗi/pha lỗi nhưng không lộ payload nhạy cảm | Một ca timeout thực có thể được điều tra |
| Cardinality được kiểm soát | Không dùng operation ID hoặc chuỗi query tùy ý làm nhãn metric không giới hạn |
| Dashboard có baseline khi tải bình thường | Có thể phân biệt biến động mới với hành vi thường lệ |

Operation ID phù hợp cho log/trace có kiểm soát, nhưng có thể làm bùng nổ số chuỗi thời gian nếu đưa trực tiếp vào nhãn metric. Dùng nhãn có tập giá trị giới hạn như loại thao tác, kho và nhóm lỗi.

### Health check không tạo thêm một nguồn lỗi

Phân biệt:

- **Liveness:** tiến trình còn có thể hoạt động theo định nghĩa của hệ thống.
- **Readiness:** instance có thể nhận loại lưu lượng được giao ở thời điểm hiện tại.
- **Kiểm tra chức năng nền:** đo sâu hơn về truy vấn, ghi/đọc hoặc độ trễ bản chiếu, có lịch và giới hạn riêng.

Không để một sự cố ngắn ở phụ thuộc tùy chọn khiến tất cả instance bị khởi động lại liên tục. Ngược lại, không báo sẵn sàng nhận lệnh tạo đơn nếu nguồn cần thiết không đáp ứng điều kiện tối thiểu và ứng dụng không có cơ chế tiếp nhận an toàn.

Probe thường xuyên phải nhẹ và có timeout. Không chạy full scan, truy vấn graph đắt hoặc ghi dữ liệu không dọn được trong mọi lần probe. Kiểm tra khởi động cần xác nhận schema/constraint cần thiết trước khi nhận tải, nhưng không biến mỗi probe thành một tác vụ migration.

### Runbook cần trả lời được câu hỏi cụ thể

```text
Đang lỗi ở nguồn, cache, bản chiếu hay mạng?
Có tác vụ ghi nào chưa rõ kết quả không?
Có thể tra lại theo operation ID bằng đường đọc nào?
Endpoint nào được giảm chức năng hoặc giới hạn tải?
Có thể bỏ qua cache mà nguồn vẫn chịu được không?
Bản chiếu chậm ở outbox, stream, consumer hay kho đích?
Khi nào cần dừng chuyển tuyến, rollback hoặc dựng lại?
Ai chịu trách nhiệm và bằng chứng xác nhận phục hồi là gì?
```

Tài liệu nêu “khởi động lại service” mà không nói trạng thái dữ liệu cần kiểm tra là chưa đủ cho lỗi ghi chưa rõ kết quả.

## 10. Sao lưu, phục hồi và tái tạo

Nguồn dữ liệu cần chính sách phục hồi; cache và bản chiếu cần đường dựng lại hoặc chính sách sao lưu tương ứng. Không coi mọi kho ngoài nguồn là có thể xóa bất kỳ lúc nào nếu chưa chứng minh tái tạo được.

| Tiêu chí | Bằng chứng cần có |
|---|---|
| RPO/RTO được chọn theo nghiệp vụ | Mức mất dữ liệu và thời gian gián đoạn được chấp nhận, có phạm vi rõ |
| Backup bao gồm dữ liệu và metadata cần thiết | Nguồn, ràng buộc/chỉ mục, schema và thông tin cần khởi động lại |
| Đã thử restore ở môi trường khác | Thời gian thực tế và đối soát dữ liệu sau restore |
| Credential/quyền cho restore sẵn sàng | Quy trình không phụ thuộc vào secret hoặc người không thể tiếp cận khi sự cố |
| Outbox/checkpoint sau phục hồi có quy tắc | Không bỏ sót thay đổi hoặc tạo tác dụng lặp ngoài hợp đồng |
| Bản chiếu có baseline/replay được bảo vệ | Retention đủ, có mốc bắt đầu và quy tắc phiên bản |
| Có đủ tài nguyên chạy hai thế hệ khi dựng lại | Dung lượng, I/O, kết nối và mức ảnh hưởng tải hiện tại |
| Kết quả phục hồi được kiểm tra bằng nghiệp vụ | Đơn, tồn kho, quan hệ và quyền đúng, không chỉ instance khởi động |

Backup được tạo thành công không chứng minh restore sẽ thành công. Thời gian phục hồi phải bao gồm khôi phục, xây chỉ mục nếu cần, bắt kịp đồng bộ, đối soát và nhận tải lại.

Nếu Redis chỉ là cache, hãy thử khởi động với cache lạnh và nguồn chịu tải nạp lại. Nếu Redis giữ trạng thái duy nhất như operation đang xử lý, nó không còn là cache có thể mất vô hại; cần đánh giá lại độ bền và phục hồi.

Nếu Cassandra hoặc Neo4j là bản chiếu, thử xóa một thế hệ thử nghiệm rồi dựng lại từ nguồn và luồng thay đổi. Giữ phiên bản/tombstone phù hợp để sự kiện cũ không tạo lại dữ liệu đã xóa. Nếu mốc log đã hết retention, quy trình phải phát hiện và bootstrap lại, không lặng lẽ nhảy tới hiện tại.

## 11. Thay đổi schema và triển khai có kiểm soát

| Tiêu chí | Cách kiểm chứng |
|---|---|
| Code cũ/mới tương thích trong giai đoạn chuyển đổi | Đọc/ghi với hai phiên bản ứng dụng theo lịch triển khai dự kiến |
| Tạo chỉ mục/constraint có kế hoạch trước tải | Dung lượng, thời gian build và xử lý dữ liệu cũ vi phạm ràng buộc |
| Backfill có giới hạn và có mốc tiếp tục | Dừng giữa chừng, chạy lại không làm sai dữ liệu |
| Luồng thay đổi không có khoảng trống trong backfill | Snapshot/baseline được phối hợp với sự kiện và phiên bản |
| Chuyển tuyến có điều kiện và quan sát được | Route version, generation đang đọc và cache liên quan |
| Rollback phù hợp schema mới | Không quay code cũ về dữ liệu mà nó không hiểu |
| Dọn dữ liệu cũ theo cửa sổ được xác định | Không còn reader/request/cache trỏ thế hệ cũ |
| Đã thử rollout dưới tải và khi một phụ thuộc lỗi | Không đồng loạt bão hòa pool hoặc mất toàn bộ readiness |

Quy trình thêm trường thường cần giai đoạn code đọc được cả cũ lẫn mới, backfill và xác nhận trước khi bỏ hỗ trợ cũ. Thay shard key, partition model hoặc cấu trúc graph có thể là một migration dữ liệu, không chỉ một thay đổi annotation trong Java.

Nếu giữ thế hệ cũ để rollback, nó phải tiếp tục nhận thay đổi hoặc có cách bắt kịp trước khi nhận tải lại. Một route có thể đổi nhanh không có nghĩa dữ liệu của đích rollback còn đủ mới.

## 12. Bộ kịch bản kiểm chứng trước khi sử dụng

Kiểm thử hợp đồng trong Java có thể bắt lỗi mapping và chính sách retry. Các bảo đảm phụ thuộc transaction, consistency, constraint, cluster hoặc failover phải có bằng chứng trên môi trường tích hợp có tính năng tương ứng; một mock trả thành công không chứng minh ngữ nghĩa máy chủ.

| Mã | Kịch bản | Bằng chứng mong đợi |
|---|---|---|
| W1 | Cùng operation ID, cùng payload gửi lại | Một tác dụng nghiệp vụ và receipt ổn định |
| W2 | Cùng operation ID, payload khác | Xung đột được nhận diện; không tạo tác dụng mới |
| W3 | Hai operation tranh tồn kho cuối | Không âm tồn kho; trạng thái hai bên giải thích được |
| W4 | Commit xong nhưng phản hồi bị che một lần | Retry cùng khóa không ghi lặp; tra được kết quả |
| W5 | Lỗi giữa các bước ghi | Toàn nghiệp vụ tuân thủ ranh giới nguyên tử/bù trừ đã công bố |
| Q1 | Dữ liệu cùng khóa sắp xếp và nhiều trang | Không sai do thiếu khóa phá hòa; biến động giữa trang theo đúng hợp đồng |
| Q2 | Tenant lớn, hot key, partition lớn hoặc node bậc cao | Giới hạn tải và độ trễ được đo; không công việc vô hạn |
| C1 | Redis ngừng hoặc cache lạnh đồng loạt | Nguồn và hàng đợi không bị quá tải ngoài chính sách |
| P1 | Sự kiện trùng, sai thứ tự và xóa rồi nhận bản cũ | Không nhân đôi, không lùi phiên bản, không sống lại dữ liệu |
| P2 | Consumer hoặc backfill dừng giữa chừng | Tiếp tục/phát lại không bỏ sót; checkpoint đúng |
| S1 | Người dùng đọc ID của tenant khác | Không lộ dữ liệu qua nguồn, cache, graph hoặc receipt |
| S2 | Credential/certificate thay đổi | Kết nối mới và hành vi lỗi theo quy trình đã xác định |
| F1 | Kho chậm, mất kết nối hoặc đổi topology | Retry, timeout và trạng thái unknown đúng hợp đồng của cấu hình đang dùng |
| R1 | Restore nguồn hoặc dựng lại bản chiếu | Thời gian, độ đầy đủ và dữ kiện nghiệp vụ được đối soát |
| D1 | Code cũ/mới chạy cùng và rollback | Tương thích schema, route và bản chiếu được chứng minh |

Lỗi phải có lịch chạy tái hiện được khi có thể. Ví dụ, chèn lỗi một lần sau khi giao dịch đã báo commit nhưng trước trả response sẽ kiểm tra được đường unknown mà không phụ thuộc may rủi mạng. Ghi rõ đó là lỗi mô phỏng ở ranh giới dịch vụ; bài thử timeout/failover thật của driver là một kịch bản bổ sung khác.

Với concurrency, dùng barrier hoặc latch để căn chỉnh các request. Đặt thời hạn dọn bài thử và giải phóng hook trong `finally`, tránh để lỗi assertion làm cả môi trường treo. Với thử nghiệm ngẫu nhiên, lưu seed và lịch lỗi quan trọng; seed không nhất thiết cố định mọi lịch luồng.

### Nội dung một biên bản thử nghiệm

```text
Mã kịch bản:
Hợp đồng và bất biến cần bảo vệ:
JDK / driver / máy chủ / topology:
Cấu hình nhất quán, timeout, retry, pool:
Quy mô và phân bố dữ liệu:
Trạng thái ban đầu:
Lịch lỗi và các điểm đồng bộ:
Kết quả phía gọi:
Trạng thái dữ liệu nguồn cuối cùng:
Số lần thử và số tác dụng nghiệp vụ:
Độ trễ, lượng tài nguyên và sai lệch nếu có:
PASS/FAIL và điều kiện giới hạn của kết luận:
```

Không chỉ ghi “các test đều xanh”. Một reviewer cần biết đã thử trên kiểu cụm nào, lượng dữ liệu nào và những nhánh lỗi nào vẫn chưa được kiểm chứng.

## 13. Quyết định sẵn sàng theo đường nghiệp vụ

Một danh sách dài dễ làm mất trọng tâm. Có thể tổ chức phiên đánh giá theo bốn nhóm quyết định, mỗi nhóm đối chiếu với bằng chứng từ các phần trước.

### 13.1. Tính đúng đắn và quyền truy cập

Xác nhận nguồn có thẩm quyền, bất biến, chống trùng, transaction/conditional update và tenant scope. Bất kỳ lỗi đã biết có thể tạo tác dụng lặp, làm sai số lượng hoặc lộ dữ liệu đều phải được giải quyết trong phạm vi đưa vào sử dụng.

### 13.2. Khả năng phục vụ tải

Đối chiếu p50/p95/p99, tỷ lệ lỗi, số truy vấn và tài nguyên với hợp đồng tải. Kiểm tra tải lệch, không chỉ dữ liệu đều. Tính tổng kết nối từ tất cả instance, consumer và tác vụ nền; một pool vừa phải trên mỗi instance vẫn có thể tạo tổng kết nối quá lớn khi tăng replica.

Ngân sách tài nguyên nên tách hoặc kiểm soát giữa luồng cốt lõi và chức năng tùy chọn khi cần. Một truy vấn gợi ý graph chậm không nên giữ hết luồng xử lý khiến tạo đơn cũng hết thời gian, nếu kiến trúc đã tuyên bố hai chức năng có mức quan trọng khác nhau.

### 13.3. Hành vi khi lỗi và khả năng phục hồi

Xác nhận hệ thống biết khi nào trả lỗi nghiệp vụ, khi nào giảm chức năng và khi nào báo kết quả chưa rõ. Phương án fallback phải được đo. Có thể đọc nguồn khi cache hỏng chỉ khi nguồn và giới hạn tải hỗ trợ đường đó.

Chứng minh restore hoặc dựng lại có thể hoàn tất trong mục tiêu đã đặt. Nếu mục tiêu chưa được đo, ghi chưa đạt; không thay bằng kỳ vọng “kho này thường phục hồi nhanh”.

### 13.4. Khả năng vận hành thay đổi

Xác nhận startup/readiness, quan sát, migration, rollout, rollback và runbook. Người nhận trực vận hành phải có đủ quyền và tài liệu để xử lý ca đã biết, không phụ thuộc trí nhớ của người viết adapter.

Các điều kiện này được đánh giá theo endpoint và vai trò kho. Một phụ thuộc tùy chọn có thể ngừng mà hệ thống vẫn đáp ứng hợp đồng giảm chức năng. Một phụ thuộc quan trọng không được gọi là tùy chọn chỉ để bỏ qua bằng chứng còn thiếu.

## 14. Ví dụ đọc kết quả checklist

Giả sử nhóm thực hành thu được các kết quả sau. Đây là ví dụ để diễn giải quyết định, không phải kết quả đã đo của một hệ thống có sẵn.

| Hạng mục | Kết quả giả định | Cách đánh giá |
|---|---|---|
| Tạo đơn sau mất phản hồi | Receipt ổn định, chỉ giữ hàng một lần | Đạt cho kịch bản đã thử, lưu biên bản cấu hình |
| Operation ID khác payload | Chưa có ca thử và chưa thấy kiểm tra fingerprint | Chưa đạt; thiếu bằng chứng cho bất biến chống trùng |
| Redis ngừng | Fallback dồn tải làm pool nguồn bão hòa | Chưa đạt cho hợp đồng tải hiện tại |
| Neo4j ngừng | Gợi ý được bỏ qua, endpoint cốt lõi vẫn đúng ngân sách theo hợp đồng | Đạt cho đường giảm chức năng đã thử |
| Restore nguồn | Có backup nhưng chưa thử khôi phục | Chưa đạt; chưa chứng minh RTO và tính đầy đủ |

Kết luận của ví dụ là chưa sẵn sàng cho phạm vi dự kiến. Không cần bắt chức năng gợi ý phải hoạt động trong mọi lỗi nếu hợp đồng đã cho phép bỏ qua; cần sửa hoặc thu hẹp rõ ràng những phần vẫn vi phạm bất biến, tải và phục hồi.

Sau khi bổ sung kiểm tra payload, giới hạn đường fallback và thử restore, nhóm chạy lại những kịch bản bị ảnh hưởng rồi cập nhật bằng chứng. Không nhất thiết chạy lại mọi phép đo không liên quan nếu cấu hình và phạm vi của chúng không đổi; phải giải thích vì sao bằng chứng cũ còn dùng được.

### Mẫu biên bản quyết định cuối

```text
Phạm vi phiên bản:
Các endpoint và kho thực sự được đưa vào sử dụng:
Nguồn có thẩm quyền:
Bộ phiên bản JDK / driver / máy chủ:
Hợp đồng tải, độ trễ và độ mới dữ liệu:
Bằng chứng đúng đắn và bảo mật:
Bằng chứng tải và lỗi phụ thuộc:
Bằng chứng restore / rebuild:
Điều kiện chặn còn mở:
Các cải tiến được theo dõi, người chịu trách nhiệm và thời hạn:
Kế hoạch rollout / rollback:
Kết luận: SẴN SÀNG hoặc CHƯA SẴN SÀNG cho phạm vi trên
Ngày và người chịu trách nhiệm đánh giá:
```

Một kết luận sẵn sàng không phải cam kết mọi tình huống tương lai đều đã được kiểm tra. Nó xác nhận phạm vi, cấu hình và những giả định có bằng chứng tại thời điểm đưa vào sử dụng.

## 15. Kết quả cần bàn giao trong bài thực hành

Người học hoàn thành bài khi bàn giao được:

1. Checklist đã điền trạng thái, bằng chứng và người chịu trách nhiệm; mọi mục không áp dụng có lý do.
2. Ma trận nguồn/cache/bản chiếu với hợp đồng nhất quán, quyền và đường phục hồi.
3. Hồ sơ cấu hình Java, driver, pool/đồng thời, timeout và retry hiệu lực.
4. Kế hoạch truy vấn cùng kết quả tải trên dữ liệu đại diện, có trường hợp phân bố lệch.
5. Biên bản kiểm chứng ghi lặp, unknown sau timeout, cạnh tranh, lỗi cache/bản chiếu và tenant scope.
6. Bằng chứng restore hoặc dựng lại, đối soát và nhận tải lại; kế hoạch rollout/rollback tương thích dữ liệu.
7. Một quyết định sẵn sàng có phạm vi, cùng các điều kiện chặn hoặc việc theo dõi còn mở.

Các bảng và kịch bản trong bài là hướng dẫn để thu bằng chứng, không đại diện cho kiểm thử đã được thực thi sẵn. Giá trị của checklist nằm ở việc nối mỗi cam kết của lớp truy cập với một phép kiểm chứng và một đường xử lý khi cam kết đó bị đe dọa.
