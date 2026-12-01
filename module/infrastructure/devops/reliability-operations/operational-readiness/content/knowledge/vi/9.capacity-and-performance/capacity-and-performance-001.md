# Xây dựng mô hình lưu lượng từ nhu cầu sử dụng và dự báo tăng trưởng

Mô hình lưu lượng mô tả cách nhu cầu sử dụng chuyển thành công việc mà dịch vụ phải xử lý theo thời gian. Mô hình tốt cho biết có bao nhiêu người dùng hoặc hệ thống gọi dịch vụ, họ tạo ra loại request nào, vào thời điểm nào, với kích thước và mức đồng thời ra sao. Từ đó, nhóm có thể ước lượng thông lượng, concurrency, tải lên từng dependency, dung lượng dữ liệu và tài nguyên cần thiết.

Trong Operational Readiness, dự báo lưu lượng là đầu vào để đánh giá dịch vụ có đủ năng lực phục vụ nhu cầu dự kiến hay không, giới hạn nào có thể bị chạm trước, và cần chuẩn bị mở rộng hoặc giảm tải như thế nào. Một con số “100.000 người dùng” không đủ để quyết định cấu hình production: 100.000 người dùng hoạt động rải đều trong ngày tạo tải rất khác 100.000 người cùng thao tác trong một khoảng ngắn. Mô hình phải mô tả hình dạng nhu cầu, thành phần request, đỉnh ngắn hạn, tăng trưởng và mức độ bất định.

Với module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, mô hình lưu lượng liên kết nhu cầu người dùng với SLI/SLO, kiểm thử tải, năng lực ứng dụng và phụ thuộc, kế hoạch mở rộng, cảnh báo và quyết định phát hành. Nó cần có nguồn dữ liệu, giả định, người sở hữu, kịch bản và lịch cập nhật để người đánh giá có thể kiểm tra và dùng lại.

## Mô hình lưu lượng trả lời những câu hỏi nào?

Một mô hình có thể được chia thành năm lớp liên kết:

1. **Nhu cầu sử dụng:** số người dùng, khách hàng, thiết bị, tenant, giao dịch hoặc hệ thống tích hợp dự kiến hoạt động.
2. **Hành vi tạo tải:** tần suất sử dụng, số phiên, số thao tác mỗi phiên, phân bố endpoint, kích thước dữ liệu, retry và lịch batch.
3. **Phân bố theo thời gian:** tải theo ngày, giờ, ngày trong tuần, mùa vụ, chiến dịch, sự kiện và các đợt burst.
4. **Công việc kỹ thuật:** request/second, transaction/second, message/second, concurrency, fan-out, CPU, bộ nhớ, I/O, kết nối và dung lượng lưu trữ.
5. **Tăng trưởng và bất định:** thay đổi số người dùng, hành vi, tính năng, dữ liệu, tích hợp và các kịch bản cao/thấp trong khoảng dự báo.

Mô hình cần hỗ trợ các quyết định cụ thể: cấu hình ban đầu, giới hạn an toàn, số replica tối thiểu, autoscaling, quota, lịch batch, dung lượng database, cache, network, chi phí, kiểm thử tải và thời điểm cần bổ sung năng lực. Nếu một con số trong mô hình không thể liên kết với dữ liệu hoặc giả định, người đánh giá không thể biết nó đáng tin đến đâu.

## Phân biệt các đại lượng thường dùng

Không nên dùng các thuật ngữ người dùng, request và concurrency thay thế cho nhau. Mỗi đại lượng đo một khía cạnh khác nhau.

| Đại lượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Registered users | Tổng tài khoản đã đăng ký | 500.000 tài khoản |
| Active users | Người dùng có hoạt động trong một khoảng thời gian xác định | 80.000 người dùng hoạt động mỗi ngày (DAU) |
| Sessions | Số phiên sử dụng; cần định nghĩa cách bắt đầu/kết thúc phiên | 2,5 phiên mỗi DAU mỗi ngày |
| Operations per session | Số thao tác nghiệp vụ trong một phiên | 12 thao tác/phiên |
| Requests | Số request gửi đến một giao diện hoặc dịch vụ | 3,6 triệu request/ngày |
| Throughput / arrival rate | Số đơn vị công việc đến hoặc được xử lý trên một đơn vị thời gian | 80 request/giây trong giờ cao điểm |
| Concurrency | Số công việc đang được xử lý cùng lúc | Trung bình 35 request đang xử lý |
| Payload size | Kích thước request/response hoặc message | Trung vị 8 KB, p95 80 KB |
| Data growth | Lượng dữ liệu mới phát sinh theo thời gian | 120 GB dữ liệu logic/tháng |
| Peak factor | Tỷ lệ giữa tải đỉnh và mức tải tham chiếu | Đỉnh 5 phút gấp 1,8 lần trung bình giờ cao điểm |

Phải định nghĩa cửa sổ đo cho active user, session, peak và throughput. DAU, WAU và MAU không thể hoán đổi trực tiếp; một người dùng có thể tạo nhiều phiên và mỗi phiên có thể tạo nhiều request. Request từ bot, health check, retry, batch hoặc hệ thống nội bộ cũng có thể tạo tải dù không tương ứng với người dùng đang hoạt động.

### Nhu cầu không đồng nghĩa với lưu lượng đến một dịch vụ

Một thao tác trên giao diện có thể tạo một hoặc nhiều request. Một request gateway có thể gọi nhiều dịch vụ nội bộ, truy vấn database, đọc cache và phát message. Vì vậy, cần phân biệt lưu lượng ở biên hệ thống với lưu lượng nội bộ do fan-out.

Ví dụ, một thao tác xem trang có thể gọi API hồ sơ, API danh mục và API khuyến nghị. Nếu một request biên tạo trung bình 2,4 request đến một dependency, dependency đó có thể nhận tải cao hơn 2,4 lần số request biên tương ứng, chưa tính retry và công việc nền. Hãy lập mô hình theo từng lớp thay vì lấy một con số RPS ở gateway làm đại diện cho toàn hệ thống.

## Thu thập dữ liệu nhu cầu và hành vi sử dụng

Mô hình nên kết hợp dữ liệu thực tế, dự báo sản phẩm và giả định kỹ thuật. Mỗi nguồn có độ tin cậy và giới hạn riêng.

### Nguồn dữ liệu định lượng

- **Analytics sản phẩm:** DAU/WAU/MAU, session, funnel, số thao tác, phân đoạn người dùng và tỷ lệ quay lại.
- **API gateway/load balancer:** request count, route, status code, latency, payload, client, tenant và lưu lượng theo thời gian.
- **Application telemetry:** nghiệp vụ hoàn tất, request fan-out, cache hit, retry, queue publish/consume, lỗi và thời gian xử lý.
- **Database và middleware:** query rate, transaction, connection, lock, IOPS, queue depth, message age, cache operation và dung lượng.
- **Hệ thống kinh doanh:** đơn hàng, giao dịch, hóa đơn, lượt đặt chỗ, thiết bị được kích hoạt hoặc số bản ghi phát sinh.
- **Lịch chiến dịch và sự kiện:** đợt marketing, ngày lễ, kỳ chốt sổ, thời điểm trả lương, đăng ký mở bán hoặc lịch tích hợp của đối tác.
- **Hồ sơ khách hàng/đối tác:** số tenant dự kiến, mức sử dụng cam kết, quota, lịch onboarding và lưu lượng tối đa theo hợp đồng.

### Nguồn dữ liệu định tính và kế hoạch

Khi dịch vụ mới chưa có telemetry, cần lấy dự báo từ product owner, nhóm kinh doanh, khách hàng thử nghiệm, nhóm tích hợp và kiến trúc sư. Phỏng vấn cần chuyển thành giả định có thể đo: số người dùng hoạt động, số phiên, số thao tác, tỷ lệ đọc/ghi, giờ cao điểm, quy mô payload và thời gian tăng trưởng.

Không nên ghi “dự kiến có nhiều người dùng” như một đầu vào của capacity planning. Hãy ghi nguồn dự báo, thời điểm cung cấp, người chịu trách nhiệm, phạm vi thị trường/khách hàng, cơ sở ước lượng và mức tin cậy. Nếu dự báo do một chiến dịch marketing đưa ra, cần biết ngân sách, kênh, tỷ lệ chuyển đổi và thời điểm chiến dịch để đánh giá tính hợp lý.

### Chuẩn hóa dữ liệu trước khi dùng

Trước khi tổng hợp, xác định:

- Múi giờ và cách xử lý timestamp; ưu tiên UTC trong dữ liệu đo.
- Đơn vị đếm: request, transaction, message, session hay người dùng duy nhất.
- Cách loại sự kiện trùng, retry, synthetic check, bot và traffic nội bộ.
- Khoảng thời gian thiếu dữ liệu, sampling và giới hạn retention.
- Thay đổi instrumentation, endpoint hoặc định nghĩa event qua các phiên bản.
- Phân đoạn theo tenant, region, client, loại nghiệp vụ và endpoint.

Không loại bỏ traffic bất thường chỉ vì nó làm tăng peak. Một đợt retry storm hoặc bot có thể là tải mà production thực sự phải chịu. Hãy phân loại nguyên nhân và quyết định liệu nó là nhu cầu hợp lệ, lưu lượng độc hại hay lỗi hệ thống cần có cơ chế bảo vệ.

## Chuyển hành vi sử dụng thành lưu lượng

Một cách bắt đầu đơn giản là xây dựng mô hình từ người dùng hoạt động đến request mỗi ngày, sau đó phân bổ theo thời gian và loại thao tác.

Với mô hình dựa trên phiên:

\[
R_{day}=U_{active}\times S_{user/day}\times O_{session}\times R_{operation}
\]

Trong đó:

- `U_active`: số người dùng hoạt động trong ngày.
- `S_user/day`: số phiên trung bình trên mỗi người dùng hoạt động mỗi ngày.
- `O_session`: số thao tác nghiệp vụ trung bình mỗi phiên.
- `R_operation`: số request biên trung bình tạo ra bởi một thao tác.

Nếu mỗi thao tác tạo nhiều loại request, nên tách theo endpoint hoặc service. Công thức trên là mô hình đầu vào, không phải giả định rằng mọi người dùng đều có hành vi giống nhau. Người dùng power user, khách hàng doanh nghiệp, thiết bị tự động và tenant lớn có thể tạo tải khác hẳn người dùng thông thường.

### Ví dụ tính lưu lượng ngày

Giả sử một dịch vụ có 80.000 DAU. Mỗi người dùng tạo trung bình 2,5 phiên/ngày, mỗi phiên có 12 thao tác, và mỗi thao tác tạo trung bình 1,5 request đến API biên:

\[
R_{day}=80.000\times2,5\times12\times1,5=3.600.000
\]

Mô hình ước lượng 3,6 triệu request mỗi ngày. Con số này chưa cho biết RPS đỉnh, vì lưu lượng có thể tập trung vào một số giờ. Nó cũng chưa tính request nội bộ, retry, batch, health check hoặc traffic từ tích hợp máy-máy. Các thành phần đó cần được thêm vào mô hình riêng.

### Tách loại request và tỷ lệ đọc/ghi

Tổng request thường che giấu khác biệt về chi phí. Một request đọc cache có thể rất nhẹ, trong khi một request tạo giao dịch có thể ghi nhiều bảng, phát event và gọi dịch vụ bên ngoài. Hãy phân loại theo endpoint hoặc hành trình:

| Nhóm request | Tỷ trọng giả định | Đặc điểm cần đo |
|---|---:|---|
| Đọc dữ liệu danh mục | 45% | Cache hit, kích thước response, query rate |
| Đọc hồ sơ/trạng thái | 25% | Query latency, số lần gọi database, quyền truy cập |
| Ghi giao dịch | 20% | Transaction rate, lock, consistency, event publish |
| Tìm kiếm/báo cáo | 10% | CPU, I/O, query complexity, payload và thời gian chạy |

Tỷ trọng phải được lấy từ hành vi thực tế hoặc giả định được xác nhận. Với mỗi nhóm, ghi request rate, payload, response size, dependency calls, tỷ lệ lỗi và thời gian xử lý. Nếu một tính năng mới làm thay đổi request mix, cần cập nhật mô hình ngay cả khi DAU không đổi.

### Fan-out, retry và công việc nền

Một request biên có thể tạo nhiều request nội bộ. Tạo bảng hệ số fan-out cho từng dependency, ví dụ:

| Nguồn công việc | Hệ số trên một request biên | Lưu ý |
|---|---:|---|
| Profile service | 1,0 | Gọi một lần cho mỗi request thuộc nhóm cần hồ sơ |
| Catalog service | 0,8 | Chỉ một số hành trình cần dữ liệu danh mục |
| Recommendation service | 0,3 | Có thể tắt hoặc dùng cache khi suy giảm |
| Database query | 2,2 | Trung bình số truy vấn, cần tách read/write và query cost |
| Event publish | 0,25 | Một số thao tác phát event bất đồng bộ |

Hệ số trên là ví dụ minh họa. Nếu request retry, cần tính tỷ lệ retry theo điều kiện lỗi và giới hạn retry. Retry đồng bộ có thể làm tăng đồng thời cả tải client lẫn dependency, nhất là khi timeout quá dài hoặc nhiều lớp cùng retry. Công việc nền cũng cần được cộng vào: consumer, scheduled job, reconciliation, webhook retry, export và báo cáo.

## Xây dựng hình dạng lưu lượng theo thời gian

Tổng request/ngày không thể thay thế phân bố request theo thời gian. Hãy phân tích ít nhất theo ngày trong tuần, giờ trong ngày và những khoảng ngắn hơn phù hợp với hành vi hệ thống.

### Từ lưu lượng ngày đến giờ cao điểm

Nếu 3,6 triệu request/ngày phân bố đều, trung bình lý thuyết là:

\[
R_{avg} = \frac{3.600.000}{86.400}\approx41,7\ RPS
\]

Nhưng thực tế người dùng thường tập trung vào một số khung giờ. Giả sử 8% request ngày xảy ra trong giờ cao điểm nhất:

\[
R_{peak-hour}=\frac{3.600.000\times0,08}{3.600}=80\ RPS
\]

Nếu đỉnh 5 phút có hệ số 1,8 so với trung bình của giờ cao điểm, mức tải ngắn hạn có thể đạt:

\[
R_{peak-5m}=80\times1,8=144\ RPS
\]

Đây là ví dụ để minh họa cách chuyển từ nhu cầu ngày sang peak. Trong mô hình thực tế, tỷ lệ request theo giờ và peak factor cần lấy từ telemetry hoặc kế hoạch sự kiện, không mặc định một tỷ lệ chung cho mọi dịch vụ.

### Các khoảng thời gian cần xem xét

- **Daily average:** hữu ích cho tổng chi phí và dung lượng trung bình, không đủ để chọn năng lực đỉnh.
- **Peak hour:** dùng để đánh giá năng lực giờ cao điểm và autoscaling.
- **Peak 1–5 phút:** phát hiện burst, giới hạn connection, rate limit và hàng đợi.
- **Peak theo giây hoặc mili giây:** cần xem xét với hệ thống nhạy với burst hoặc giới hạn đồng thời rất chặt.
- **Soak / sustained load:** xác định khả năng giữ tải trong nhiều giờ, phát hiện rò rỉ bộ nhớ, queue tích tụ hoặc giới hạn tài nguyên dài hạn.
- **Batch window:** xem xét khi nhiều job hoặc tích hợp chạy đồng thời vào một khung giờ.

Chọn độ phân giải phù hợp với cơ chế bảo vệ. Một hệ thống autoscaling mất vài phút để thêm replica có thể không xử lý kịp burst 10 giây; khi đó cần headroom, queue, rate limiting hoặc capacity tối thiểu đủ cao.

### Mùa vụ, chiến dịch và sự kiện

Lưu lượng có thể thay đổi theo ngày lễ, kỳ thanh toán, ngày đầu/cuối tháng, mùa bán hàng, thời điểm mở đăng ký, chiến dịch truyền thông hoặc chu kỳ của khách hàng doanh nghiệp. Không nên ngoại suy một tuần bình thường cho cả năm nếu sản phẩm có mùa vụ rõ.

Ghi riêng các sự kiện dự kiến, thời gian bắt đầu/kết thúc, kênh tạo nhu cầu, số người dùng hoặc giao dịch kỳ vọng, mức độ tin cậy và kế hoạch giảm rủi ro. Với sự kiện lớn, lập kịch bản tăng tải theo từng giai đoạn: pre-warm cache, tăng replica, xác nhận quota, kiểm tra dependency, đặt ngưỡng dừng và bố trí người trực.

## Ước lượng concurrency và thời gian xử lý

Thông lượng và concurrency có quan hệ với nhau nhưng không phải cùng một đại lượng. Định luật Little mô tả quan hệ ở trạng thái ổn định:

\[
L=\lambda\times W
\]

Trong đó `L` là số công việc trung bình đang ở trong hệ thống, `λ` là tốc độ công việc đến/xử lý trung bình và `W` là thời gian trung bình một công việc ở trong hệ thống. Ví dụ, nếu API xử lý trung bình 120 request/giây và thời gian response trung bình là 0,25 giây, số request đang hoạt động trung bình xấp xỉ 30.

Không thay `W` bằng p95 latency rồi coi kết quả là concurrency trung bình. Percentile rất hữu ích để phân tích đuôi phân bố và thiết kế giới hạn, nhưng công thức Little sử dụng giá trị trung bình trên cùng phạm vi đo và trong điều kiện ổn định. Với hệ thống có hàng đợi, cần phân biệt concurrency đang chạy với số công việc đang chờ.

### Mô hình theo endpoint và dependency

Đối với mỗi nhóm request, ghi:

- Arrival rate trung bình và đỉnh.
- Thời gian xử lý trung bình, p50, p95 và p99.
- Số dependency call và fan-out.
- Tỷ lệ đồng bộ/bất đồng bộ.
- Số connection hoặc worker đang hoạt động.
- Tỷ lệ timeout, retry, lỗi và hủy request.
- Giới hạn concurrency hoặc connection pool.

Một request có latency p95 cao có thể giữ connection hoặc worker lâu hơn, làm concurrency tăng dù RPS không đổi. Khi kiểm thử tải, theo dõi cả latency, throughput, queue depth và saturation. Nếu chỉ quan sát CPU, nhóm có thể bỏ lỡ nghẽn connection pool, lock database, thread pool hoặc giới hạn nhà cung cấp.

## Chuyển mô hình lưu lượng thành nhu cầu tài nguyên

Không thể suy ra số CPU hoặc số replica chỉ từ DAU. Cần kết hợp mô hình lưu lượng với kết quả kiểm thử trên cấu hình đại diện. Mục tiêu là xác định năng lực bền vững của một đơn vị triển khai, điểm bão hòa và cách năng lực thay đổi khi tăng instance.

### Năng lực trên một replica

Giả sử load test cho thấy một replica có thể xử lý ổn định 50 RPS của request mix dự kiến trong khi đáp ứng SLO latency và error rate. Nếu peak dự báo là 144 RPS, số replica tối thiểu theo phép chia lý tưởng là:

\[
N_{raw}=\left\lceil\frac{144}{50}\right\rceil=3
\]

Con số 3 chưa tính headroom, lỗi một replica, phân bố không đều, giới hạn dependency và thời gian autoscaling. Nếu tổ chức đặt mục tiêu không sử dụng quá 65% năng lực đo được ở peak, nhu cầu replica theo hệ số sử dụng là:

\[
N=\left\lceil\frac{144}{50\times0,65}\right\rceil=5
\]

Đây vẫn chỉ là ước lượng ban đầu. Cần kiểm thử với ít nhất một replica bị mất nếu yêu cầu HA, xác minh load balancer phân phối tải, và kiểm tra dependency có đủ năng lực cho năm replica. Không giả định năng lực tăng tuyến tính vô hạn khi thêm instance.

### Xác định bottleneck theo từng lớp

Năng lực toàn hệ thống bị giới hạn bởi thành phần có khả năng xử lý thấp nhất trên đường đi của một hành trình. Các lớp thường cần mô hình riêng:

| Lớp | Đại lượng cần dự báo | Giới hạn thường gặp |
|---|---|---|
| Ingress/API gateway | RPS, connection, TLS handshake, request size | Connection limit, rate limit, CPU mã hóa, số rule |
| Application | RPS theo request mix, concurrency, CPU, memory, thread/worker | CPU saturation, heap, thread pool, lock hoặc GC |
| Cache | Operation/s, hit ratio, key count, memory và eviction | Memory, network, hot key, connection |
| Database | Query/s, transaction/s, connection, IOPS, storage, lock | CPU, I/O, lock contention, connection pool, replica lag |
| Message broker | Publish/consume rate, message size, partition, backlog và age | Throughput, partition, storage, consumer lag |
| External dependency | Request rate, quota, latency, error và concurrency | API quota, rate limit, SLA nhà cung cấp, network |
| Observability | Log/metric/trace volume, cardinality, retention và ingest rate | Ingest quota, storage, chi phí và cardinality |

Mỗi lớp cần biết tải đến từ request biên, fan-out, retry và background work. Ví dụ, tăng replica ứng dụng có thể tăng đồng thời số kết nối database và làm database quá tải trước khi CPU ứng dụng đạt ngưỡng.

### Headroom và dự phòng

Headroom là phần năng lực còn lại so với tải dự kiến hoặc ngưỡng vận hành. Không có một tỷ lệ headroom phù hợp cho mọi dịch vụ. Mức dự phòng phụ thuộc vào:

- Độ biến động và khả năng dự báo của lưu lượng.
- Thời gian cần để scale out hoặc cấp quota mới.
- Mức độ quan trọng của dịch vụ và SLO.
- Khả năng chịu lỗi khi mất node, zone hoặc dependency.
- Tính co giãn của database, broker và dịch vụ bên ngoài.
- Chi phí giữ năng lực nhàn rỗi so với tác động khi thiếu năng lực.

Headroom cần được đánh giá cả ở tải bình thường, peak dự kiến và tình huống suy giảm. Nếu một node hoặc zone mất, các thành phần còn lại có thể phải gánh thêm tải. Capacity plan nên ghi rõ N+1 hoặc failure scenario cần đáp ứng, thay vì chỉ lấy tổng CPU cluster chia cho tải trung bình.

## Dự báo tăng trưởng

Dự báo phải nêu khoảng thời gian, biến đầu vào, phương pháp, giả định và độ bất định. Một dự báo 12 tháng cần phân biệt tăng trưởng người dùng với tăng trưởng tải trên mỗi người dùng. Số người dùng có thể tăng 20%, trong khi một tính năng mới làm số request mỗi phiên tăng 40%; tổng tải khi đó tăng nhanh hơn số người dùng.

### Các phương pháp dự báo phổ biến

| Phương pháp | Khi phù hợp | Điểm cần thận trọng |
|---|---|---|
| Ngoại suy tuyến tính | Tăng trưởng gần ổn định theo lượng tuyệt đối, có dữ liệu lịch sử phù hợp | Không phản ánh tăng trưởng theo tỷ lệ hoặc điểm bão hòa |
| Tăng trưởng kép | Người dùng, dữ liệu hoặc giao dịch tăng theo tỷ lệ phần trăm qua kỳ | Tỷ lệ tăng có thể thay đổi; dễ phóng đại khi kéo dài thời hạn |
| Cohort / funnel | Sản phẩm có onboarding, retention, chuyển đổi và nhóm người dùng theo thời điểm tham gia | Cần dữ liệu cohort đủ lâu và định nghĩa hoạt động nhất quán |
| Theo kế hoạch kinh doanh | Dịch vụ mới, có lịch mở thị trường, khách hàng hoặc chiến dịch | Kế hoạch có thể thay đổi; phải ghi nguồn và mức tin cậy |
| Time series | Có chuỗi dữ liệu đủ dài, mùa vụ và pattern lặp | Cần xử lý ngày lễ, thay đổi sản phẩm, outlier và điểm gãy |
| Driver-based model | Tải phụ thuộc biến nghiệp vụ như đơn hàng, thiết bị, giao dịch hoặc batch | Cần hiểu hệ số chuyển đổi từ driver sang request và tài nguyên |

Không cần chọn mô hình phức tạp nếu dữ liệu chưa đủ. Với dịch vụ mới, kịch bản theo driver và kế hoạch onboarding có thể minh bạch hơn một dự báo thống kê thiếu dữ liệu. Khi dịch vụ có lịch sử đủ dài, có thể so sánh nhiều phương pháp và đo sai số dự báo theo kỳ.

### Tăng trưởng kép

Nếu đại lượng tăng theo tỷ lệ phần trăm cố định mỗi kỳ, công thức dự báo là:

\[
D_t=D_0(1+g)^t
\]

Trong đó `D0` là mức hiện tại, `g` là tốc độ tăng mỗi kỳ và `t` là số kỳ. Ví dụ, 80.000 DAU tăng 5% mỗi tháng trong 6 tháng:

\[
D_6=80.000(1,05)^6\approx107.201\ DAU
\]

Đây là phép tính theo giả định tốc độ tăng cố định. Cần kiểm tra nó với dữ liệu acquisition, retention, churn và kế hoạch sản phẩm; không coi tỷ lệ 5% là dự báo chắc chắn.

### Tăng trưởng theo cohort và hành vi

Với sản phẩm có người dùng mới theo cohort, số người dùng hoạt động tại thời điểm `t` phụ thuộc lượng người dùng mới, tỷ lệ giữ chân và tần suất hoạt động của từng nhóm. Có thể mô hình hóa:

\[
U_{active,t}=\sum_{c=0}^{t} NewUsers_{t-c}\times Retention_c
\]

Sau đó chuyển active users thành sessions, operations và requests theo hành vi của từng cohort. Người dùng mới có thể tạo nhiều thao tác trong tuần đầu, trong khi người dùng lâu năm có hành vi ổn định hơn. Nếu chỉ nhân DAU hiện tại với một hệ số cố định, nhóm có thể bỏ qua thay đổi hành vi theo vòng đời người dùng.

### Kịch bản thấp, cơ sở và cao

Thay vì chỉ đưa ra một con số, nên lập ít nhất ba kịch bản:

- **Thấp:** tăng trưởng chậm, tỷ lệ chuyển đổi hoặc mức sử dụng thấp hơn dự kiến.
- **Cơ sở:** kế hoạch hiện tại và hành vi quan sát được là kịch bản có khả năng cao nhất.
- **Cao:** chiến dịch thành công, khách hàng lớn onboarding sớm, tính năng mới tăng tần suất sử dụng hoặc có burst vượt dự kiến.

Kịch bản cao không nhất thiết là cực đại tuyệt đối. Nó nên phản ánh tình huống đủ hợp lý để thiết kế kiểm thử và kế hoạch ứng phó. Với dịch vụ trọng yếu, cần thêm kịch bản sự cố như mất một zone, một dependency bị giới hạn quota hoặc retry tăng đột biến.

## Ví dụ mô hình lưu lượng và tăng trưởng

Giả sử một API có 80.000 DAU, trung bình 2,5 phiên/người/ngày, 12 thao tác/phiên và 1,5 request biên/thao tác. Tổng nhu cầu ước tính là 3,6 triệu request/ngày. Dữ liệu telemetry cho thấy 8% lưu lượng ngày tập trung trong giờ cao điểm, còn đỉnh 5 phút cao gấp 1,8 lần trung bình giờ cao điểm.

| Đại lượng | Cơ sở | Kết quả minh họa |
|---|---|---:|
| DAU | Dữ liệu hoạt động | 80.000 |
| Sessions/người/ngày | Hành vi trung bình | 2,5 |
| Operations/session | Hành vi trung bình | 12 |
| Requests/operation | Fan-out biên trung bình | 1,5 |
| Request/ngày | 80.000 × 2,5 × 12 × 1,5 | 3.600.000 |
| Average RPS | 3.600.000 / 86.400 | 41,7 |
| Peak-hour RPS | 8% request ngày / 3.600 giây | 80 |
| Peak 5-minute RPS | Peak-hour × 1,8 | 144 |

Nhóm dự báo DAU tăng 5% mỗi tháng. Sau 6 tháng, DAU theo mô hình tăng kép khoảng 107.201. Nếu hành vi không đổi, peak 5 phút có thể tăng theo cùng tỷ lệ với DAU:

\[
144\times\frac{107.201}{80.000}\approx193\ RPS
\]

Tuy nhiên, giả định hành vi không đổi phải được xác minh. Một tính năng mới có thể làm request/operation tăng, một thay đổi cache có thể làm request đến database giảm, và một khách hàng doanh nghiệp mới có thể tạo peak theo batch khác hẳn người dùng cá nhân.

Giả sử load test trên cấu hình đại diện xác nhận một replica xử lý bền vững 50 RPS với request mix và SLO đã chọn. Nếu duy trì mức sử dụng mục tiêu 65%, nhu cầu ban đầu ở peak hiện tại là 5 replica. Với peak dự báo 193 RPS sau 6 tháng, phép ước lượng tương ứng là:

\[
N=\left\lceil\frac{193}{50\times0,65}\right\rceil=6
\]

Số replica này chỉ là ước lượng ở lớp ứng dụng. Trước khi chốt capacity, nhóm phải xác minh database, cache, broker, quota bên ngoài, khả năng phân phối tải và yêu cầu N+1. Nếu 6 replica tạo số kết nối database vượt giới hạn, cần điều chỉnh pool, caching, query hoặc năng lực database thay vì tiếp tục tăng replica.

## Kiểm chứng mô hình bằng load test và dữ liệu production

Mô hình là giả thuyết có thể kiểm tra. Load test nên tái hiện phân bố request, payload, concurrency, thời gian cao điểm, fan-out, retry và background work. Nếu chỉ tạo một endpoint đơn giản với payload nhỏ, kết quả không đại diện cho request mix thực.

### Thiết kế workload kiểm thử

Một kịch bản kiểm thử cần xác định:

- Request mix theo endpoint và hành trình nghiệp vụ.
- Arrival pattern: đều, ramp-up, burst, peak hour hoặc lịch batch.
- Payload và response size theo phân bố, không chỉ một kích thước cố định.
- Số user ảo, session length, think time và concurrency.
- Tỷ lệ cache hit/miss, read/write, retry và lỗi dependency.
- Thời lượng ramp, steady state, peak và soak.
- SLO/SLI và guardrail: latency percentile, error rate, throughput, queue age, saturation.
- Điểm dừng để tránh ảnh hưởng môi trường hoặc hệ thống dùng chung.

### So sánh dự báo với thực tế

Sau kiểm thử hoặc sau mỗi đợt phát hành, so sánh mô hình với telemetry:

- RPS và request mix dự báo so với quan sát.
- Peak factor dự báo so với peak theo giờ và theo phút.
- Fan-out, retry và dependency calls thực tế.
- Concurrency, latency và queue depth ở cùng tải.
- CPU, memory, I/O, connection pool và mức sử dụng quota.
- Data growth, log volume và chi phí observability.

Nếu sai số lớn, tìm nguyên nhân thay vì chỉ tăng hệ số dự phòng. Có thể mô hình thiếu tenant lớn, sai định nghĩa session, bỏ qua retry, traffic bot tăng, request mix đổi hoặc dữ liệu bị sampling. Ghi lại phiên bản mô hình, dữ liệu đầu vào và lý do hiệu chỉnh để các quyết định sau có thể truy vết.

### Không dùng peak đơn lẻ làm mục tiêu kiểm thử duy nhất

Một hệ thống có thể xử lý burst 5 phút nhưng suy giảm sau 4 giờ do memory leak hoặc queue backlog. Ngược lại, hệ thống có thể giữ tải ổn định nhưng thất bại khi burst vượt connection limit. Cần kết hợp load, stress, spike và soak test theo rủi ro.

## Quản lý giả định và độ bất định

Mọi dự báo đều có sai số. Điều quan trọng là công khai phần chưa chắc chắn và quyết định được đưa ra dựa trên mức tin cậy nào.

Mỗi giả định nên có:

| Trường | Nội dung |
|---|---|
| ID | Mã định danh ổn định |
| Mô tả | Đại lượng hoặc hành vi đang giả định |
| Nguồn | Telemetry, analytics, kế hoạch kinh doanh, hợp đồng hoặc ước lượng chuyên gia |
| Khoảng thời gian | Dữ liệu hoặc kỳ dự báo áp dụng |
| Mức tin cậy | Cao, trung bình, thấp hoặc dải định lượng nếu có |
| Cách xác minh | Kiểm thử, đo production, xác nhận với product/partner hoặc phân tích cohort |
| Owner | Người chịu trách nhiệm xác minh |
| Hạn xem xét | Ngày hoặc sự kiện phải cập nhật |
| Tác động nếu sai | Ảnh hưởng đến năng lực, SLO, chi phí hoặc readiness |

Các giả định có thể làm thay đổi quyết định phát hành cần được xác minh trước hoặc có biện pháp giảm thiểu. Ví dụ, quota nhà cung cấp thấp hơn dự báo có thể làm toàn bộ mô hình không khả thi; cần xác nhận quota hoặc giới hạn rollout. Giả định ít ảnh hưởng có thể được chấp nhận tạm thời nếu có owner và thời điểm xem xét.

## Liên kết mô hình lưu lượng với Operational Readiness

Trong ORR, người đánh giá cần hiểu mô hình đã được dùng để đưa ra cấu hình và kết quả kiểm thử. Một bộ hồ sơ có thể gồm:

- Nguồn nhu cầu, lịch sử telemetry và dự báo sản phẩm.
- Định nghĩa DAU/session/operation/request và cách làm sạch dữ liệu.
- Request mix, fan-out, retry, batch và phân bố peak.
- Kịch bản thấp/cơ sở/cao cùng thời hạn dự báo.
- Mô hình năng lực theo từng lớp và các giới hạn dependency.
- Kết quả load/stress/soak test gắn với release candidate và cấu hình.
- Headroom, N+1, autoscaling, quota và kế hoạch mở rộng.
- Dashboard, cảnh báo saturation, queue age và xu hướng capacity.
- Giả định còn mở, owner, thời hạn và điều kiện phát hành.

Các câu hỏi ORR quan trọng:

1. Nhu cầu và request mix có nguồn đáng tin cậy, cửa sổ đo và owner không?
2. Mô hình có phản ánh peak ngắn hạn, mùa vụ, batch và fan-out không?
3. Kịch bản tăng trưởng có bao gồm thay đổi hành vi và khách hàng/tenant lớn không?
4. Load test có dùng workload đại diện và kiểm tra SLO ở peak dự báo không?
5. Năng lực database, broker, cache và dependency có đủ cho tải phát sinh từ ứng dụng không?
6. Headroom có đáp ứng thời gian scale và tình huống mất node/zone không?
7. Autoscaling, quota và giới hạn có được kiểm thử ở tốc độ tăng tải phù hợp không?
8. Có cảnh báo trước khi saturation hoặc queue age ảnh hưởng người dùng không?
9. Có kế hoạch giảm tải, rate limit, queue hoặc graceful degradation khi nhu cầu vượt mô hình không?
10. Khi nào mô hình phải được cập nhật và ai chịu trách nhiệm?

Nếu dịch vụ chưa có lịch sử, có thể chấp nhận mô hình dựa trên giả định và kịch bản, nhưng phải giới hạn phạm vi rollout, tăng giám sát và cập nhật mô hình bằng dữ liệu production. Nếu peak dự báo vượt khả năng kiểm thử hoặc dependency chưa xác nhận quota, đó là khoảng trống readiness cần có quyết định rõ ràng.

## Theo dõi năng lực sau phát hành

Capacity planning không kết thúc khi dịch vụ được triển khai. Sau phát hành, nhóm cần so sánh lưu lượng thật với mô hình, quan sát xu hướng sử dụng và phát hiện sớm điểm bão hòa.

Các tín hiệu hữu ích:

- Request rate, transaction rate và request mix theo endpoint/tenant.
- Peak theo nhiều cửa sổ và tốc độ tăng lưu lượng.
- Concurrent requests, active connections, thread/worker utilization.
- CPU, memory, GC, I/O, disk, network và connection pool saturation.
- Database query rate, lock, replica lag, IOPS và storage growth.
- Queue depth, oldest message age, consumer lag và retry rate.
- Cache hit ratio, eviction, hot key và memory pressure.
- External API quota, rate limit, latency và error rate.
- Dung lượng log/trace/metric, cardinality và chi phí ingest.

Đặt cảnh báo theo xu hướng và thời gian còn lại trước khi chạm giới hạn, không chỉ cảnh báo khi CPU đã đạt 100%. Với mỗi giới hạn, xác định ai nhận cảnh báo, runbook, hành động giảm tải và thời gian cần để bổ sung năng lực. Ví dụ, nếu quota database cần vài ngày để nâng, cảnh báo capacity phải kích hoạt trước khi dự báo chạm ngưỡng trong vài giờ.

## Mẫu mô hình lưu lượng

YAML dưới đây minh họa cấu trúc có thể quản lý phiên bản. Đây không phải schema chuẩn bắt buộc; tổ chức có thể chuyển sang bảng tính, hệ thống capacity planning hoặc công cụ nội bộ.

```yaml
service: example-api
model:
  version: "2026-12"
  owner: "service-owner"
  last_updated: "YYYY-MM-DD"
  forecast_horizon_months: 6
  demand:
    active_users_daily: 80000
    sessions_per_user_per_day: 2.5
    operations_per_session: 12
    edge_requests_per_operation: 1.5
  traffic_shape:
    daily_peak_hour_share: 0.08
    short_peak_factor: 1.8
    short_peak_window: "5m"
  growth:
    method: "compound"
    monthly_rate: 0.05
    scenarios:
      low: 0.02
      base: 0.05
      high: 0.09
  request_mix:
    catalog_read: 0.45
    profile_read: 0.25
    transaction_write: 0.20
    search_report: 0.10
  capacity:
    tested_rps_per_replica: 50
    target_utilization: 0.65
    dependency_limits_verified: false
  assumptions:
    - id: A-01
      description: "Hành vi request mỗi phiên ổn định trong 6 tháng"
      source: "product analytics"
      confidence: medium
      owner: "product-analytics-owner"
      review_date: "YYYY-MM-DD"
  evidence:
    load_test: "link-to-test-report"
    telemetry_dashboard: "link-to-dashboard"
```

Các giá trị và đường dẫn trong ví dụ là dữ liệu thay thế minh họa. Khi sử dụng, cần điền nguồn thật, dải dự báo, định nghĩa metric, cấu hình kiểm thử và người sở hữu. `dependency_limits_verified: false` cho thấy mô hình chưa thể dùng để khẳng định năng lực toàn hệ thống cho đến khi các giới hạn phụ thuộc được xác minh.

## Checklist xây dựng và duy trì mô hình

- [ ] Xác định mục tiêu mô hình, dịch vụ, phạm vi, release và thời hạn dự báo.
- [ ] Thu thập analytics, gateway, application telemetry, database, broker và kế hoạch kinh doanh.
- [ ] Chuẩn hóa đơn vị, timezone, cửa sổ đo, sampling, bot, retry và traffic nội bộ.
- [ ] Phân biệt registered users, active users, sessions, operations, requests và concurrency.
- [ ] Chuyển hành vi thành request/ngày và phân bố theo endpoint/hành trình.
- [ ] Tính peak hour, peak ngắn hạn, mùa vụ, batch và sự kiện đặc biệt.
- [ ] Mô hình hóa fan-out, retry, background job và request mix đến từng dependency.
- [ ] Ước lượng concurrency bằng dữ liệu thời gian xử lý và kiểm tra queue.
- [ ] Xác minh năng lực từng lớp bằng load test đại diện, kèm SLO và guardrail.
- [ ] Lập kịch bản thấp/cơ sở/cao và ghi độ bất định.
- [ ] Đánh giá headroom, N+1, autoscaling, quota, thời gian cấp năng lực và chi phí.
- [ ] Gắn giả định với nguồn, owner, cách xác minh và hạn xem xét.
- [ ] Lưu kết quả kiểm thử, dashboard và phiên bản mô hình để truy vết.
- [ ] Thiết lập cảnh báo saturation và lịch cập nhật mô hình sau phát hành.

## Những sai lầm thường gặp

- **Dùng số tài khoản đăng ký làm đại diện tải:** nhiều tài khoản không hoạt động và người dùng hoạt động có tần suất khác nhau. Dùng DAU/session/operation và phân đoạn hành vi.
- **Chỉ tính trung bình ngày:** bỏ qua peak hour, burst và batch. Phân tích nhiều cửa sổ thời gian.
- **Đồng nhất request biên với request nội bộ:** fan-out, retry và background work có thể nhân tải lên dependency. Mô hình hóa theo từng lớp.
- **Dùng một request mix cho mọi khách hàng:** tenant lớn, client tự động hoặc tính năng mới có thể tạo mẫu tải khác. Phân đoạn theo nguồn và hành trình.
- **Dùng p95 latency trong công thức Little như thời gian trung bình:** dẫn đến ước lượng concurrency sai. Dùng mean cho quan hệ trung bình và phân tích percentile riêng.
- **Suy ra replica tuyến tính từ một bài load test:** dependency hoặc bottleneck có thể bão hòa trước ứng dụng. Kiểm tra từng lớp và N+1.
- **Dự báo tăng trưởng bằng một tỷ lệ duy nhất:** thay đổi retention, sản phẩm, chiến dịch và cohort có thể làm tỷ lệ tăng đổi. Dùng kịch bản và ghi giả định.
- **Bỏ qua quota nhà cung cấp và dung lượng observability:** ứng dụng còn CPU nhưng hệ thống vẫn có thể bị giới hạn bởi quota hoặc chi phí ingest. Mô hình hóa mọi dependency quan trọng.
- **Không cập nhật sau phát hành:** mô hình nhanh chóng lỗi thời khi hành vi và tính năng thay đổi. So sánh forecast với actual theo chu kỳ.
- **Chỉ cảnh báo khi đã quá tải:** thời gian cấp năng lực có thể dài hơn thời gian còn lại trước khi chạm ngưỡng. Dùng xu hướng và lead time để đặt cảnh báo.

Mô hình lưu lượng đáng tin cậy bắt đầu từ nhu cầu và hành vi sử dụng, mô tả đúng phân bố theo thời gian, rồi chuyển thành công việc ở từng lớp của hệ thống. Khi dự báo được kiểm chứng bằng load test và telemetry, đồng thời có kịch bản, headroom, owner và lịch cập nhật, nhóm có cơ sở rõ ràng để quyết định năng lực production và duy trì readiness khi dịch vụ tăng trưởng.
