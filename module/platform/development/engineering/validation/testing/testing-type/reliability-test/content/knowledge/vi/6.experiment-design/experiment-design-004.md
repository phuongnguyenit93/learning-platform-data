# Chọn workload, dữ liệu và điều kiện môi trường đại diện

Kết quả kiểm thử độ tin cậy chỉ có giá trị khi workload, dữ liệu và môi trường thử phản ánh đủ gần cách hệ thống được sử dụng và vận hành. Một bài thử chạy ổn định với lượng request nhỏ, dữ liệu sạch và một dependency giả lập luôn phản hồi nhanh không chứng minh dịch vụ sẽ ổn định trong giờ cao điểm, khi dữ liệu tăng qua nhiều tháng hoặc khi một vùng mạng bị suy giảm. Ngược lại, nếu tải thử quá khác thực tế hoặc môi trường có cấu hình không tương đương, lỗi quan sát được có thể không đại diện cho rủi ro sản xuất.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào mục tiêu SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Mục tiêu là xây dựng cơ sở lựa chọn workload, dữ liệu và điều kiện môi trường; biết cách ghi lại giả định; và đánh giá xem một thử nghiệm có đủ đại diện để đưa ra kết luận về độ tin cậy hay không.

## 1. Tính đại diện trong kiểm thử độ tin cậy

Một thử nghiệm có tính đại diện khi những yếu tố ảnh hưởng đáng kể đến hành vi hệ thống được mô phỏng hoặc kiểm soát ở mức phù hợp với mục tiêu kiểm thử. Không nhất thiết phải sao chép toàn bộ sản xuất. Cần xác định những yếu tố nào tác động đến câu hỏi đang kiểm tra và bảo đảm chúng không bị bỏ qua.

Ba nhóm yếu tố cần xem xét:

- **Workload:** ai hoặc thành phần nào tạo request, loại thao tác nào được thực hiện, tần suất, độ đồng thời, thời điểm tăng giảm tải và thời lượng.
- **Dữ liệu:** kích thước, số lượng, phân bố, độ đa dạng, mức nóng/lạnh, quan hệ giữa bản ghi, tốc độ tăng và trạng thái nhất quán.
- **Điều kiện môi trường:** topology, phiên bản, cấu hình, giới hạn tài nguyên, mạng, dependency, cơ chế dự phòng, dữ liệu quan sát và tiến trình nền.

Tính đại diện luôn gắn với mục tiêu. Nếu đang kiểm tra khả năng chịu tải của API đọc, phân bố key và tỷ lệ cache hit có thể quan trọng hơn luồng ghi. Nếu kiểm tra khôi phục database, dung lượng dữ liệu, số lượng transaction log, độ phức tạp index và tốc độ I/O có thể quyết định thời gian restore. Nếu kiểm tra failover vùng, topology mạng, DNS, replica lag và khả năng cấp phát ở vùng còn lại là các điều kiện then chốt.

Không có một workload hay môi trường duy nhất đại diện cho mọi tình huống. Một bộ thử nghiệm đáng tin cậy thường gồm baseline bình thường, tải cao điểm, tải kéo dài, tải đột biến và các kịch bản lỗi được lựa chọn theo rủi ro.

## 2. Bắt đầu từ câu hỏi và mục tiêu đo

Trước khi chọn dữ liệu hoặc công cụ phát tải, hãy viết rõ câu hỏi mà thử nghiệm cần trả lời. Ví dụ:

- Khi workload bình thường kéo dài 8 giờ, latency p95 và tỷ lệ lỗi có giữ trong SLO không?
- Khi lưu lượng tăng gấp đôi trong 10 phút, hàng đợi có tăng không kiểm soát hoặc làm cạn connection pool không?
- Khi dependency thanh toán chậm, luồng tạo đơn có timeout và retry đúng giới hạn không?
- Khi một zone mất kết nối, các replica còn lại có đủ capacity tiếp nhận workload chuyển sang không?
- Khi restore một bộ dữ liệu có kích thước gần sản xuất, RTO/RPO thực tế có đáp ứng mục tiêu không?

Mỗi câu hỏi nên liên kết với một hoặc nhiều SLI, chẳng hạn:

| Thuộc tính | SLI có thể đo | Ví dụ tiêu chí |
|---|---|---|
| Thành công nghiệp vụ | Tỷ lệ giao dịch hoàn tất đúng | Không tạo đơn trùng, không mất giao dịch đã xác nhận |
| Availability | Tỷ lệ request hợp lệ hoàn tất | Đáp ứng ngưỡng đã định trong cửa sổ đo |
| Latency | p50, p95, p99 hoặc tỷ lệ request dưới ngưỡng | Không vượt ngưỡng theo workload mục tiêu |
| Ổn định tài nguyên | CPU, memory, pool, file descriptor, disk | Không tăng liên tục hoặc chạm giới hạn ngoài dự kiến |
| Xử lý bất đồng bộ | Queue depth, consumer lag, tuổi message | Hàng đợi không tăng vô hạn và được xử lý sau khi tải giảm |
| Phục hồi | RTO thực tế, RPO thực tế | Nằm trong mục tiêu được phê duyệt |

SLI phải có định nghĩa, nguồn dữ liệu, bộ lọc, đơn vị, cửa sổ đo và cách xử lý ngoại lệ. Ví dụ, tỷ lệ thành công cần tính cả timeout và request bị từ chối do quá tải nếu người dùng đã gửi yêu cầu hợp lệ. Nếu loại bỏ những request chậm hoặc lỗi khỏi mẫu số, kết quả sẽ đẹp hơn thực tế.

## 3. Chọn workload đại diện

Workload mô tả cách tải đi vào hệ thống và cách hệ thống được sử dụng. Không nên chỉ chọn một con số request/giây. Cần mô tả cả hỗn hợp thao tác, phân bố thời gian, độ đồng thời, hành vi retry, thời lượng và sự khác biệt giữa người dùng hoặc tenant.

### 3.1. Xác định hỗn hợp thao tác

Liệt kê các luồng nghiệp vụ chính và tỷ trọng tương đối của chúng. Với một nền tảng thương mại điện tử, workload có thể gồm:

- Tra cứu danh mục và tìm kiếm sản phẩm.
- Xem chi tiết sản phẩm và giá.
- Đăng nhập, làm mới token và kiểm tra quyền.
- Thêm sản phẩm vào giỏ và cập nhật giỏ.
- Tạo đơn, giữ tồn kho và thanh toán.
- Theo dõi trạng thái đơn và nhận thông báo.
- Tác vụ nền như đối soát, lập chỉ mục tìm kiếm, gửi email và báo cáo.

Ví dụ một profile giả định có 65% request đọc danh mục/tìm kiếm, 20% xem chi tiết, 10% thao tác giỏ và 5% tạo đơn. Tỷ lệ này chỉ là dữ liệu minh họa; workload thực tế cần dựa trên log, metric, phân tích sản phẩm hoặc dự báo đã được xác nhận.

Tỷ trọng request không luôn tương đương tỷ trọng tải xử lý. Một request tìm kiếm có thể tốn CPU và I/O hơn nhiều request đọc cache. Một giao dịch tạo đơn có thể kích hoạt nhiều lời gọi nội bộ và message bất đồng bộ. Do đó, ngoài tỷ lệ request, cần quan sát chi phí tài nguyên và số thao tác phát sinh trên mỗi luồng nghiệp vụ.

### 3.2. Xác định tốc độ đến và mức đồng thời

Hai workload có cùng throughput trung bình có thể tạo hành vi khác nhau nếu cách request đến khác nhau. Cần phân biệt:

- **Open workload:** request được phát theo lịch hoặc tốc độ đến định trước, không phụ thuộc việc request trước đã hoàn tất hay chưa. Cách này phù hợp khi muốn mô phỏng lưu lượng đến từ người dùng độc lập và quan sát hàng đợi khi hệ thống chậm.
- **Closed workload:** một số lượng client/virtual user cố định gửi request tiếp theo sau khi request trước hoàn tất, có thể kèm thời gian suy nghĩ. Khi hệ thống chậm, tốc độ request phát ra tự giảm. Cách này phù hợp với mô hình một nhóm người dùng có số lượng phiên đồng thời giới hạn.

Nếu dùng closed workload để mô phỏng lưu lượng có tốc độ đến cố định, khi hệ thống chậm thì công cụ có thể tự giảm tải và che khuất tình trạng quá tải. Nếu dùng open workload nhưng không giới hạn tốc độ phát hoặc không theo dõi backlog, bộ tạo tải có thể tự làm môi trường thử mất ổn định. Hãy chọn mô hình dựa trên hành vi thực tế và câu hỏi cần kiểm tra.

Mô tả workload bằng các đại lượng như:

- Request/transaction per second (RPS/TPS) theo từng loại thao tác.
- Số phiên đồng thời và thời gian suy nghĩ giữa các thao tác.
- Phân bố khoảng cách giữa các request, không chỉ giá trị trung bình.
- Kích thước payload, số phần tử trong batch và tỷ lệ cache hit/miss.
- Tỷ lệ retry, timeout, hủy request và request trùng.
- Tỷ lệ tác vụ đồng bộ/bất đồng bộ và thời gian xử lý nền.

### 3.3. Mô phỏng chu kỳ và biến động tải

Lưu lượng thực tế thường thay đổi theo giờ, ngày, chiến dịch hoặc sự kiện. Workload có thể gồm:

| Profile | Mục tiêu | Cách mô phỏng |
|---|---|---|
| Baseline | Xác định hành vi thông thường | Giữ tải ổn định ở mức đại diện |
| Peak | Kiểm tra giờ cao điểm | Tăng đến mức tải cao dự kiến và giữ đủ lâu |
| Spike | Kiểm tra phản ứng với tăng tải đột ngột | Tăng nhanh từ nền lên đỉnh rồi giảm |
| Ramp | Xác định ngưỡng bão hòa | Tăng tải theo từng bước có thời gian quan sát |
| Soak/endurance | Phát hiện suy giảm tích lũy | Giữ tải ổn định hoặc biến thiên theo chu kỳ trong thời gian dài |
| Recovery | Kiểm tra khả năng hồi phục sau quá tải | Giảm tải về mức nền và quan sát queue, latency, tài nguyên |
| Failover load | Kiểm tra năng lực khi mất bản sao/vùng | Duy trì workload mục tiêu trong lúc một miền lỗi bị loại khỏi phục vụ |

Không nên lấy một đỉnh tải ngắn thay cho thử nghiệm chạy dài hạn. Spike test tìm phản ứng với biến động nhanh; soak test tìm rò rỉ tài nguyên, hàng đợi tích lũy hoặc suy giảm chậm. Cả hai trả lời câu hỏi khác nhau.

### 3.4. Đưa hành vi người dùng và tenant vào workload

Người dùng có thể thao tác theo chuỗi, dừng giữa chừng, gửi lại yêu cầu hoặc mở nhiều phiên. Tenant cũng có quy mô và mô hình sử dụng khác nhau. Một workload chỉ có một client lặp một endpoint có thể bỏ qua tranh chấp tài nguyên và tác động chéo.

Hãy cân nhắc:

- Nhóm người dùng hoạt động thường xuyên và không thường xuyên.
- Tenant nhỏ, tenant lớn và tenant có tải đột biến.
- Tỷ lệ người dùng mới, phiên đăng nhập hiện hữu và token cần làm mới.
- Thời gian suy nghĩ, thời gian chờ, hủy thao tác và retry.
- Tác vụ nền chạy cùng lúc với request tương tác.
- Tải phân tán đều hay tập trung vào một số key, sản phẩm hoặc khách hàng.

Nếu mục tiêu là kiểm tra noisy neighbor, cố ý tạo workload không đồng đều cho một tenant trong khi giữ workload nền ở các tenant khác. Quan sát liệu quota, rate limit và bulkhead có bảo vệ luồng còn lại không.

## 4. Chọn dữ liệu đại diện

Dữ liệu ảnh hưởng đến đường đi xử lý, cache, index, lock, dung lượng lưu trữ và thời gian khôi phục. Một bộ dữ liệu quá nhỏ hoặc quá sạch có thể làm kết quả lạc quan hơn thực tế.

### 4.1. Kích thước và số lượng bản ghi

Chọn quy mô dữ liệu phù hợp với câu hỏi thử nghiệm:

- Số lượng bản ghi và tổng dung lượng bảng/collection.
- Kích thước từng bản ghi và phân bố payload nhỏ/lớn.
- Số lượng index, partition, shard và quan hệ giữa các bảng.
- Tỷ lệ dữ liệu đang hoạt động so với dữ liệu lưu trữ lâu dài.
- Dung lượng log, snapshot, backup và transaction log.

Nếu kiểm tra thời gian restore, cần dùng bộ dữ liệu đủ gần quy mô cần bảo vệ. Restore một database vài trăm MB không chứng minh khả năng phục hồi database nhiều TB trong RTO. Nếu không thể dùng đầy đủ dữ liệu sản xuất, có thể tạo dữ liệu tổng hợp có cùng kích thước, cấu trúc, index và đặc điểm I/O quan trọng, rồi ghi rõ sai khác.

### 4.2. Phân bố và độ lệch dữ liệu

Không chỉ quan tâm tổng số bản ghi. Phân bố key, độ lệch (skew), cardinality, tỷ lệ giá trị null, độ dài chuỗi, số quan hệ và mức độ trùng lặp có thể thay đổi đáng kể chi phí truy vấn.

Ví dụ, nếu một số sản phẩm chiếm phần lớn lượt đọc, cache có thể đạt hit rate cao. Nếu dữ liệu thử phân bố đều trong khi sản xuất có vài key nóng, thử nghiệm sẽ không phát hiện hotspot. Với hệ thống nhiều tenant, dữ liệu thử cần phản ánh sự khác biệt quy mô và mức sử dụng giữa tenant.

Các đặc điểm nên mô tả:

- Phân bố tần suất truy cập theo key hoặc tenant.
- Tỷ lệ bản ghi mới/cũ và dữ liệu nóng/lạnh.
- Độ lệch kích thước payload và số phần tử trong một giao dịch.
- Tỷ lệ bản ghi thiếu trường, null, trùng hoặc ở trạng thái ngoại lệ hợp lệ.
- Phân bố quan hệ một-nhiều và số lượng bản ghi liên quan.
- Mức độ phân tán dữ liệu giữa partition, shard hoặc vùng.

### 4.3. Trạng thái và vòng đời dữ liệu

Một số lỗi chỉ xuất hiện ở trạng thái dữ liệu nhất định. Ví dụ, giao dịch đang chờ thanh toán, đơn đã xác nhận nhưng chưa phát message, message đã nhận nhưng chưa commit, hoặc bản ghi đang được cập nhật đồng thời.

Hãy chuẩn bị các trạng thái cần thiết cho kịch bản:

- Bản ghi mới tạo, đang cập nhật, đã hoàn tất và đã lưu trữ.
- Giao dịch đang mở hoặc đang ở giữa một chuỗi thao tác.
- Message chưa xác nhận, đã xác nhận hoặc đang retry.
- Dữ liệu có quan hệ tham chiếu cần duy trì toàn vẹn.
- Dữ liệu có phiên bản hoặc schema cũ cần tương thích.
- Trạng thái replica có độ trễ hoặc dữ liệu đang chờ đồng bộ.

Với thử nghiệm consistency và failover, tạo transaction marker duy nhất và giữ danh sách kỳ vọng ở nguồn độc lập. Sau thử nghiệm, đối chiếu bản ghi đã xác nhận, bản ghi chưa hoàn tất, message và trạng thái giữa các dịch vụ để tìm mất, trùng hoặc sai thứ tự.

### 4.4. Dữ liệu lịch sử và tăng trưởng

Một hệ thống có thể hoạt động tốt với dữ liệu mới nhưng suy giảm khi bảng lớn, index phình hoặc lịch sử log kéo dài. Soak test và kiểm thử bảo trì nên phản ánh tuổi dữ liệu, tỷ lệ xóa/cập nhật, tốc độ tăng, vacuum/compaction, rotation log và công việc lưu trữ.

Với kiểm thử backup/restore, cần tính cả dung lượng dữ liệu, tốc độ sinh transaction log, mức nén, mã hóa, số file và tốc độ truyền. Một backup nhỏ, ít index hoặc không có dữ liệu lịch sử có thể cho thời gian restore thấp hơn nhiều so với trường hợp cần bảo vệ.

### 4.5. Bảo vệ dữ liệu nhạy cảm

Không sao chép dữ liệu cá nhân hoặc bí mật sản xuất vào môi trường thử nếu chưa có căn cứ và biện pháp bảo vệ phù hợp. Có thể dùng dữ liệu tổng hợp hoặc dữ liệu đã ẩn danh/giả danh. Cần bảo đảm biến đổi dữ liệu vẫn giữ các đặc tính cần cho thử nghiệm, chẳng hạn phân bố độ dài, quan hệ khóa ngoại, tỷ lệ giá trị, skew và trạng thái giao dịch.

Việc ẩn danh có thể làm thay đổi tính đại diện nếu tất cả giá trị bị thay bằng chuỗi có cùng độ dài hoặc phân bố trở nên đều. Hãy xác minh đặc tính thống kê và cấu trúc sau biến đổi. Không đưa token, mật khẩu, khóa mã hóa, thông tin thanh toán hoặc bí mật vận hành vào fixture, log hoặc báo cáo.

## 5. Điều kiện môi trường đại diện

Môi trường thử không cần giống hệt sản xuất ở mọi chi tiết, nhưng phải tương đương ở các yếu tố ảnh hưởng trực tiếp đến kết luận. Mọi khác biệt quan trọng cần được ghi lại.

### 5.1. Topology và failure domain

Kiểm tra số lượng instance, cách phân bố qua zone/region, load balancer, database topology, replica, broker, cache, DNS và các dependency. Nếu kiểm thử failover vùng nhưng môi trường thử chỉ có một zone, kết quả không thể chứng minh hành vi khi mất zone.

Ghi rõ:

- Số lượng replica và vai trò của từng bản sao.
- Vị trí và miền lỗi của compute, storage, network và database.
- Cách định tuyến, service discovery và chuyển traffic.
- Quorum, replication mode, replica lag và quyền ghi.
- Các dependency ngoài hệ thống và phương thức mô phỏng chúng.

### 5.2. Phiên bản và cấu hình

Phiên bản ứng dụng, runtime, hệ điều hành, database, broker, driver, thư viện, schema và cấu hình có thể ảnh hưởng đến kết quả. Hãy ghi commit/build, image digest hoặc release identifier, phiên bản dependency và cấu hình liên quan.

Các tham số cần chú ý gồm timeout, retry, pool size, thread count, cache size, queue limit, rate limit, memory limit, autoscaling threshold, replication setting và log level. Một thay đổi nhỏ ở timeout hoặc pool có thể thay đổi đáng kể hành vi khi dependency chậm.

Nếu môi trường thử khác sản xuất, ghi khác biệt và giải thích tác động. Ví dụ, database thử có ít IOPS hơn có thể làm latency cao hơn; một service mock phản hồi tức thời có thể che mất timeout và lỗi mạng; hoặc môi trường thử không có autoscaling nên không thể dùng kết quả để kết luận về hành vi tự mở rộng.

### 5.3. Năng lực và giới hạn tài nguyên

Đối chiếu CPU, RAM, disk IOPS, dung lượng, network bandwidth, connection quota, file descriptor, thread và giới hạn của dịch vụ ngoài. Kiểm tra cả giới hạn của bộ tạo tải; công cụ phát tải có thể bão hòa CPU hoặc network trước hệ thống đang kiểm thử.

Không chỉ so sánh cấu hình danh nghĩa. Quan sát tài nguyên thực tế trong lúc chạy, mức sử dụng nền, giới hạn container/VM, quota của tài khoản và headroom khi một replica bị mất. Nếu thử nghiệm chạy trên hạ tầng dùng chung với workload khác, tải nền không kiểm soát có thể làm kết quả dao động.

### 5.4. Mạng và dependency

Độ trễ, jitter, packet loss, DNS TTL, giới hạn kết nối, proxy, TLS handshake và khoảng cách địa lý đều có thể ảnh hưởng đến độ tin cậy. Nếu dependency được mock, phải xác định những hành vi nào mock có thể mô phỏng: độ trễ, timeout, lỗi 5xx, reset connection, phản hồi sai hoặc giới hạn throughput.

Mock không chứng minh tính sẵn sàng của dịch vụ thật. Với rủi ro quan trọng, cần có thử nghiệm tích hợp hoặc fault injection trên môi trường có dependency tương đồng và có thể quan sát. Ghi rõ tỷ lệ dependency thật/giả lập và các hành vi chưa được kiểm chứng.

### 5.5. Tiến trình nền và hệ thống quan sát

Môi trường sản xuất thường chạy scheduler, backup, compaction, log rotation, batch job, consumer và tác vụ bảo trì cùng lúc với request người dùng. Nếu thử nghiệm bỏ hết các tác vụ này, có thể bỏ qua tranh chấp CPU, I/O, lock và network.

Hệ thống quan sát cũng cần đủ khả năng thu thập metric, log và trace mà không trở thành bottleneck. Kiểm tra sampling, cardinality, retention, đồng bộ thời gian và dung lượng pipeline telemetry. Nếu telemetry bị mất trong lúc sự cố, nhóm có thể không đủ bằng chứng để xác định thời điểm và phạm vi ảnh hưởng.

## 6. Kiểm soát biến và tính hợp lệ của thử nghiệm

Một thử nghiệm có thể không đáng tin nếu workload, dữ liệu và môi trường cùng thay đổi mà không được ghi nhận. Khi đó, nhóm không biết nguyên nhân làm kết quả khác biệt.

### 6.1. Thiết lập baseline

Trước khi gây lỗi hoặc thay đổi tải, chạy một baseline với phiên bản, cấu hình, dữ liệu và môi trường đã cố định. Ghi throughput, latency, error rate, tài nguyên, queue depth, cache hit, replica lag và các SLI nghiệp vụ.

Baseline giúp so sánh tác động của một biến cố. Nếu baseline đã dao động mạnh hoặc không đáp ứng mục tiêu, cần tìm nguyên nhân trước khi diễn giải kết quả fault injection.

### 6.2. Thay đổi có kiểm soát

Khi cần tìm ảnh hưởng của một yếu tố, thay đổi một biến chính trong mỗi lần thử nếu có thể. Ví dụ, giữ nguyên workload và dữ liệu rồi thay đổi độ trễ dependency; hoặc giữ nguyên môi trường và workload rồi thay đổi kích thước dataset. Nếu cần thử tổ hợp biến, dùng ma trận thử có thiết kế và ghi rõ cách kết hợp.

Không thay đổi đồng thời phiên bản ứng dụng, pool size, dữ liệu và tốc độ tải rồi kết luận một thay đổi cụ thể đã cải thiện độ tin cậy. Nếu có nhiều biến không thể giữ cố định, cần ghi chúng là yếu tố gây nhiễu và giới hạn kết luận.

### 6.3. Warm-up, thời lượng và số lần lặp

Một số hệ thống cần warm-up để JIT, cache, connection pool và autoscaling ổn định. Ghi rõ giai đoạn warm-up và không gộp nó vào cửa sổ đo nếu mục tiêu là đo trạng thái ổn định. Ngược lại, nếu khởi động lạnh là tình huống cần kiểm thử, hãy đo riêng cold start.

Thời lượng phải đủ để quan sát hiện tượng cần tìm. Một spike test có thể chỉ cần vài phút; soak test cần dài hơn để phát hiện tăng bộ nhớ, queue tích lũy, log đầy hoặc suy giảm theo chu kỳ. Chạy lặp lại giúp nhận biết dao động ngẫu nhiên, nhưng không thay thế việc kiểm soát môi trường và phân tích nguyên nhân.

Với mỗi lần lặp, giữ hoặc ghi lại seed dữ liệu, profile tải, phiên bản, cấu hình, thời điểm và trạng thái ban đầu. Nếu dùng randomization, lưu seed để tái hiện trường hợp bất thường.

### 6.4. Tránh coordinated omission và giới hạn bộ tạo tải

Trong một số công cụ, request tiếp theo chỉ được gửi sau khi request trước hoàn tất. Khi hệ thống bị chậm, số request được tạo ra giảm theo, khiến phép đo latency bỏ sót khoảng thời gian mà request đáng lẽ phải đến nhưng chưa được gửi. Hiện tượng này thường được gọi là *coordinated omission*.

Với workload có tốc độ đến độc lập, dùng mô hình open workload hoặc cơ chế đo có hiệu chỉnh phù hợp để ghi nhận độ trễ theo thời điểm request dự kiến. Theo dõi cả số request dự kiến, đã phát, đã hoàn tất, bị từ chối và bị bỏ lỡ. Đồng thời kiểm tra bộ tạo tải không phải bottleneck bằng cách theo dõi CPU, memory, network và khả năng phát đúng lịch.

## 7. Xây dựng profile thử nghiệm

Một profile thử nghiệm nên được lưu dưới dạng cấu hình có thể xem xét và tái sử dụng. Ví dụ dưới đây chỉ là cấu trúc minh họa, không gắn với công cụ cụ thể:

```yaml
profile: order-service-peak
purpose: verify-order-flow-reliability
duration: 60m
warmup: 10m
arrival_model: open
target_rate:
  search: 1200 rps
  product_detail: 500 rps
  cart_update: 120 rps
  create_order: 30 rps
data:
  order_records: 5000000
  hot_key_share: 0.15
  tenant_distribution: skewed
environment:
  app_replicas: 6
  zones: 3
  database_topology: primary-plus-replicas
  dependency_mode: integrated
observations:
  - request_success_rate
  - latency_p95_p99
  - queue_oldest_message_age
  - database_replica_lag
  - cpu_memory_pool_usage
```

Các giá trị trên là ví dụ để minh họa cách mô tả, không phải khuyến nghị tải hoặc cấu hình cho hệ thống thực. Một profile đầy đủ nên bổ sung owner, nguồn số liệu dùng để chọn tải, phiên bản, seed, cách chuẩn bị và dọn dữ liệu, ngưỡng dừng, thời gian giữa các lần chạy và liên kết tới dashboard.

### 7.1. Ma trận workload, dữ liệu và môi trường

Không cần thử mọi tổ hợp có thể. Chọn tổ hợp theo rủi ro và mục tiêu. Ví dụ:

| Bài thử | Workload | Dữ liệu | Điều kiện môi trường | Kết quả chính |
|---|---|---|---|---|
| Baseline | Hỗn hợp thao tác thông thường | Dataset đại diện, cache ở trạng thái đã định | Topology chuẩn | SLI, throughput, latency và tài nguyên nền |
| Peak | Lưu lượng cao điểm dự kiến | Hot key và tenant skew | Capacity bình thường | SLO dưới tải cao |
| Soak | Tải ổn định hoặc chu kỳ ngày | Dữ liệu có tuổi và tăng trưởng | Tiến trình nền bật | Rò rỉ tài nguyên, queue và xu hướng latency |
| Spike | Tăng tải đột ngột | Dữ liệu nóng và payload lớn | Autoscaling bật/tắt theo mục tiêu | Thời gian hấp thụ spike và hồi phục |
| Dependency fault | Workload nghiệp vụ có request gọi dependency | Giao dịch có marker và trạng thái đang xử lý | Dependency bị làm chậm hoặc mất kết nối | Timeout, retry, fallback và tác động dữ liệu |
| Failover | Duy trì tải cốt lõi | Giao dịch ghi liên tục | Mất một instance hoặc zone | SLI, failover time, replica lag, tính đúng đắn |
| Restore | Tải xác minh sau phục hồi | Dataset gần quy mô bảo vệ | Môi trường restore tách biệt | RTO, RPO, tính toàn vẹn và luồng nghiệp vụ |

Nếu ma trận quá lớn, ưu tiên các tổ hợp có khả năng làm thay đổi kết luận: tải cao cùng hot key, failover khi có backlog, restore với dữ liệu lớn, hoặc dependency chậm trong lúc pool gần bão hòa. Ghi rõ tổ hợp nào chưa được thử.

## 8. Kiểm tra tính đại diện trước khi chạy

Trước mỗi thử nghiệm, sử dụng danh sách kiểm tra ngắn sau:

### Workload

- Hỗn hợp thao tác có dựa trên log, metric hoặc yêu cầu nghiệp vụ không?
- Tốc độ đến, độ đồng thời, chu kỳ và thời lượng có phù hợp với câu hỏi không?
- Có mô phỏng retry, timeout, hủy request và tải nền khi cần không?
- Bộ tạo tải có phát đúng lịch và đủ năng lực không?

### Dữ liệu

- Kích thước, số lượng, phân bố, skew và tuổi dữ liệu có phù hợp không?
- Có trạng thái giao dịch, dữ liệu quan hệ và trường hợp biên cần thiết không?
- Dataset có thể tái tạo và đối soát được không?
- Dữ liệu nhạy cảm đã được xử lý phù hợp chưa?

### Môi trường

- Topology và failure domain có hỗ trợ tình huống đang kiểm tra không?
- Phiên bản, cấu hình và giới hạn tài nguyên đã được ghi lại chưa?
- Dependency thật/mock và các khác biệt có được mô tả không?
- Tiến trình nền, monitoring, log, trace và đồng bộ thời gian có phù hợp không?

### Tính hợp lệ

- Có baseline và tiêu chí pass/fail trước khi chạy không?
- Có kiểm soát biến, warm-up, thời lượng và số lần lặp không?
- Có ngưỡng dừng và cách khôi phục môi trường không?
- Có thể liên kết kết quả với phiên bản, profile và dataset cụ thể không?

## 9. Ví dụ thực tế: thiết kế thử nghiệm cho dịch vụ đặt hàng

Giả sử dịch vụ đặt hàng có API tìm kiếm, giỏ hàng, tạo đơn và thanh toán. Mục tiêu là kiểm tra khả năng duy trì SLI trong giờ cao điểm, phát hiện suy giảm tài nguyên khi chạy dài hạn và xác minh failover không làm mất giao dịch đã xác nhận.

### 9.1. Chọn workload

Nhóm phân tích dữ liệu quan sát đã được phê duyệt và chọn profile giả định gồm 60% tìm kiếm, 25% xem chi tiết, 10% cập nhật giỏ và 5% tạo đơn. Họ mô phỏng tốc độ đến theo open workload cho luồng tìm kiếm và xem chi tiết, đồng thời mô phỏng phiên người dùng cho chuỗi thêm giỏ rồi tạo đơn. Các job đối soát và consumer message vẫn chạy để phản ánh tải nền.

Nhóm chuẩn bị ba mức: baseline, peak và spike. Với soak test, họ giữ profile biến thiên theo chu kỳ trong nhiều giờ để xem queue, connection pool, bộ nhớ và log có tăng liên tục không. Khi chạy failover, giữ tải giao dịch cốt lõi ở mức đã xác định để kiểm tra năng lực của các replica còn lại.

### 9.2. Chọn dữ liệu

Dataset thử có số lượng sản phẩm, khách hàng, đơn hàng và lịch sử đủ lớn để gần với quy mô mục tiêu. Dữ liệu có một nhóm sản phẩm được truy cập thường xuyên, nhiều tenant với quy mô khác nhau và đơn hàng ở các trạng thái khác nhau. Mỗi giao dịch thử được gắn marker duy nhất; danh sách marker và kết quả mong đợi được lưu ở nguồn đối chiếu riêng.

Nhóm dùng dữ liệu tổng hợp đã tạo quan hệ nhất quán giữa đơn, thanh toán và message. Các giá trị nhạy cảm không được sao chép nguyên trạng. Trước mỗi lần chạy, họ ghi seed, số lượng bản ghi, tỷ lệ hot key, dung lượng database và trạng thái cache.

### 9.3. Chọn môi trường

Môi trường thử có cùng phiên bản ứng dụng, database engine, broker, schema và cấu hình timeout/retry với phiên bản dự kiến đánh giá. Topology có nhiều zone và replica để thực hiện bài failover. Các dependency thanh toán được tích hợp qua sandbox hoặc service test có thể mô phỏng độ trễ và lỗi đã định; báo cáo ghi rõ hành vi nào được mô phỏng và hành vi nào chưa tương đương dịch vụ thật.

Nhóm kiểm tra CPU, RAM, IOPS, network, connection quota và năng lực máy phát tải trước khi bắt đầu. Dashboard theo dõi SLI, latency, pool, queue, replica lag và transaction marker. Đồng hồ các máy được đồng bộ để so sánh mốc sự cố và phục hồi.

### 9.4. Đánh giá kết quả

Nếu baseline đạt nhưng peak làm latency p99 vượt ngưỡng, nhóm kiểm tra xem nguyên nhân là hot key, database I/O, connection pool hay bộ tạo tải. Nếu soak test cho thấy queue tăng đều dù throughput producer và consumer gần bằng nhau, cần kiểm tra retry, message bị kẹt và tốc độ xử lý thực tế. Nếu failover giữ được request success nhưng thiếu transaction marker đã xác nhận, bài thử không đạt về tính đúng đắn dữ liệu dù dịch vụ vẫn phản hồi.

Kết luận phải nêu profile, dataset, môi trường, phiên bản, thời lượng và giới hạn. Ví dụ: “Trong profile peak đã mô tả, môi trường ba zone đáp ứng SLO với dataset có skew và 5 triệu bản ghi. Bài thử chưa xác minh mất toàn region và dùng sandbox cho thanh toán, do đó chưa đưa ra kết luận về các tình huống đó.”

## 10. Những sai lầm thường gặp

- **Chỉ chọn một con số RPS:** bỏ qua hỗn hợp thao tác, độ đồng thời, payload, retry và chi phí xử lý khác nhau.
- **Dùng closed workload cho lưu lượng đến độc lập:** hệ thống chậm làm công cụ tự giảm tốc độ phát, che khuất quá tải.
- **Dùng dữ liệu quá nhỏ hoặc phân bố quá đều:** không bộc lộ hotspot, index lớn, skew, lock contention hoặc thời gian restore.
- **Dùng mock cho mọi dependency:** phản hồi giả lập có thể không phản ánh network, timeout, giới hạn throughput và lỗi của dịch vụ thật.
- **Coi môi trường có cùng số CPU là tương đương:** topology, IOPS, network, quota, runtime và tiến trình nền cũng ảnh hưởng.
- **Không tính tải nền:** backup, compaction, consumer và batch job có thể tranh chấp tài nguyên với request.
- **Không kiểm tra bộ tạo tải:** công cụ phát tải bị bão hòa có thể làm kết quả thấp hoặc sai.
- **Thay nhiều biến cùng lúc:** không thể xác định yếu tố nào gây ra thay đổi.
- **Không lưu seed và trạng thái ban đầu:** khó tái hiện lỗi hoặc so sánh các lần chạy.
- **Không ghi giới hạn đại diện:** kết quả của một zone hoặc một dataset không chứng minh khả năng chịu mọi loại sự cố.

## 11. Tiêu chí hoàn tất và báo cáo

Một bộ thiết kế thử nghiệm có thể xem xét và tái sử dụng cần ghi:

1. Câu hỏi kiểm thử, luồng nghiệp vụ, SLI/SLO và tiêu chí pass/fail.
2. Workload profile: hỗn hợp thao tác, tốc độ đến, độ đồng thời, payload, retry, chu kỳ và thời lượng.
3. Dataset: số lượng, dung lượng, phân bố, skew, trạng thái, tuổi dữ liệu, seed và cách đối soát.
4. Môi trường: topology, failure domain, phiên bản, cấu hình, tài nguyên, dependency và tiến trình nền.
5. Các khác biệt so với sản xuất cùng lý do chấp nhận và tác động đến kết luận.
6. Baseline, warm-up, cách kiểm soát biến, số lần lặp, thời điểm và nguồn telemetry.
7. Ngưỡng dừng, cách dọn dữ liệu, cách phục hồi và owner chịu trách nhiệm.
8. Bằng chứng kết quả, giới hạn chưa thử, sai lệch và hành động tiếp theo.

Trước khi kết luận, xác minh workload được phát đúng lịch, dữ liệu ở trạng thái mong muốn, môi trường không có biến động ngoài kiểm soát và telemetry đủ để giải thích kết quả. Nếu một khác biệt môi trường hoặc dữ liệu có thể làm thay đổi hành vi, cần ghi rõ kết luận chỉ áp dụng trong phạm vi nào.

Chọn đúng workload, dữ liệu và điều kiện môi trường giúp kiểm thử độ tin cậy phản ánh các rủi ro thực tế. Khi mô tả rõ profile tải, cấu trúc và trạng thái dữ liệu, topology, dependency và các yếu tố gây nhiễu, nhóm có thể tái hiện thử nghiệm, so sánh kết quả và đưa ra kết luận có giới hạn rõ ràng về SLI/SLO, failover cũng như khả năng khôi phục.
