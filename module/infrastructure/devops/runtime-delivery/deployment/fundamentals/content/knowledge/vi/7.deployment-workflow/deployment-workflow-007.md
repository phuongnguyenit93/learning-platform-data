# Xác minh hành vi thực tế sau khi đưa vào phục vụ

Một pipeline báo triển khai thành công chỉ cho biết các thao tác kỹ thuật đã hoàn tất theo điều kiện của pipeline. Điều đó chưa chứng minh người dùng có thể sử dụng ứng dụng bình thường. Tiến trình có thể đang chạy nhưng không kết nối được cơ sở dữ liệu; endpoint có thể trả HTTP 200 nhưng dữ liệu trả về sai; một luồng thanh toán có thể hoạt động ở staging nhưng thất bại khi gọi cổng thanh toán thật. Vì vậy, mỗi lần phát hành cần có bước xác minh hành vi thực tế sau khi đưa phiên bản vào phục vụ.

Trong vòng đời triển khai của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, xác minh sau phát hành nối quá trình deployment với trải nghiệm người dùng và kết quả nghiệp vụ. Nhóm kiểm tra phiên bản thực tế đang chạy, các luồng quan trọng, chỉ số kỹ thuật, dữ liệu và hành vi ở lưu lượng thật. Kết quả xác minh quyết định có thể tiếp tục rollout, giữ nguyên để theo dõi, hay dừng và phục hồi.

## 1. Triển khai thành công chưa đồng nghĩa phát hành thành công

Deployment thường được xem là thành công khi nền tảng chấp nhận cấu hình, tạo workload, tải artifact và khởi động tiến trình. Những tín hiệu này cần thiết, nhưng chúng chỉ phản ánh một phần trạng thái hệ thống.

Hãy phân biệt ba cấp độ:

| Cấp độ | Câu hỏi | Ví dụ tín hiệu |
|---|---|---|
| Deployment | Artifact đã được đưa vào môi trường và workload đã được tạo chưa? | Deployment controller báo hoàn tất, container đã khởi động |
| Service readiness | Instance có đủ điều kiện nhận yêu cầu không? | Readiness probe đạt, endpoint được đưa vào pool |
| Release verification | Người dùng có thực hiện được nghiệp vụ mong đợi và hệ thống có giữ các chỉ số chấp nhận được không? | Đăng nhập và tạo đơn thành công, tỷ lệ lỗi và độ trễ nằm trong ngưỡng |

Một instance vượt qua readiness không đảm bảo toàn bộ nghiệp vụ hoạt động. Readiness thường kiểm tra khả năng phục vụ ở mức kỹ thuật; release verification cần kiểm tra những hành vi mà người dùng hoặc hệ thống phụ thuộc thực sự cần.

Ví dụ, endpoint **/health/ready** có thể trả thành công vì ứng dụng đã kết nối được database. Tuy nhiên, chức năng tạo đơn vẫn có thể lỗi do quyền ghi thiếu, một migration chưa hoàn tất hoặc dịch vụ tính thuế không phản hồi. Nếu chỉ dựa vào health check, lỗi này có thể được phát hiện sau khi nhiều người dùng đã gặp sự cố.

## 2. Xác định điều cần chứng minh trước khi phát hành

Xác minh hiệu quả bắt đầu từ câu hỏi cụ thể. Với mỗi thay đổi, nhóm cần xác định hành vi nào phải tiếp tục đúng, hành vi mới nào phải xuất hiện và chỉ số nào có thể cho thấy rủi ro.

Một kế hoạch xác minh nên ghi rõ:

- **Phạm vi thay đổi:** service, endpoint, job, schema, feature flag hoặc nhóm người dùng chịu tác động.
- **Hành vi mong đợi:** thao tác đầu vào, kết quả đầu ra và các điều kiện cần giữ đúng.
- **Tín hiệu kỹ thuật:** tỷ lệ lỗi, độ trễ, timeout, retry, CPU, bộ nhớ, kết nối và hàng đợi.
- **Tín hiệu nghiệp vụ:** giao dịch thành công, đơn hàng được tạo, tác vụ hoàn tất hoặc tỷ lệ người dùng hoàn thành luồng.
- **Nguồn đo:** synthetic check, metrics, logs, traces, database hoặc báo cáo nghiệp vụ.
- **Ngưỡng quyết định:** điều kiện tiếp tục, tạm dừng, rollback hoặc chuyển sang xử lý sự cố.
- **Thời gian quan sát:** khoảng thời gian đủ để có mẫu lưu lượng và tác vụ đại diện.

Các điều kiện này cần được thống nhất trước khi rollout. Nếu nhóm chỉ bắt đầu tìm ngưỡng sau khi thấy lỗi, quyết định có thể bị ảnh hưởng bởi áp lực thời gian hoặc kỳ vọng chủ quan.

## 3. Xác nhận đúng phiên bản đang phục vụ

Trước khi đánh giá hành vi, cần biết chính xác phiên bản nào đang nhận lưu lượng. Một lần rollout có thể diễn ra trên nhiều instance, vùng hoặc cụm; một phần instance có thể chưa cập nhật hoặc vẫn đang khởi động lại.

Nên xác minh:

1. Artifact version và digest trong release manifest.
2. Phiên bản hoặc digest thực tế trên từng workload hay nhóm workload.
3. Số lượng instance mới và cũ đang hoạt động.
4. Trạng thái readiness và endpoint đang được load balancer hoặc service discovery sử dụng.
5. Cấu hình và feature flag áp dụng cho release.
6. Thời điểm bắt đầu phục vụ lưu lượng của phiên bản mới.

Nếu một release gồm nhiều service, cần kiểm tra tổ hợp phiên bản của các thành phần có tương thích với nhau không. Ví dụ API mới có thể yêu cầu worker mới hiểu một message field; API đã cập nhật nhưng worker vẫn chạy phiên bản cũ có thể làm hàng đợi bị xử lý sai.

Việc đọc lại trạng thái từ môi trường đích giúp phát hiện trường hợp pipeline gửi yêu cầu deploy thành công nhưng phiên bản mong muốn chưa thực sự nhận traffic. Kết quả readback nên được gắn với release ID để phục vụ điều tra về sau.

## 4. Kiểm tra nhanh các luồng quan trọng bằng smoke test

Smoke test là nhóm kiểm tra nhỏ, chạy nhanh để xác nhận những chức năng thiết yếu vẫn hoạt động sau phát hành. Mục tiêu là phát hiện lỗi nghiêm trọng trước khi mở rộng lưu lượng hoặc kết thúc cửa sổ triển khai.

Một smoke test nên bao gồm các đường đi có giá trị cao, chẳng hạn:

- Ứng dụng truy cập được qua domain và TLS dự kiến.
- Người dùng thử nghiệm có thể đăng nhập.
- API đọc được dữ liệu cần thiết.
- Một bản ghi thử nghiệm có thể được tạo và truy xuất lại.
- Một tác vụ nền có thể được đưa vào hàng đợi và xử lý.
- Các dịch vụ phụ trợ quan trọng có thể được gọi.

Smoke test cần dùng dữ liệu thử nghiệm có thể nhận diện và dọn dẹp. Không nên tạo giao dịch tài chính thật, gửi thông báo đến khách hàng thật hoặc kích hoạt tác động không thể đảo ngược chỉ để kiểm tra endpoint. Nếu cần kiểm tra tích hợp bên ngoài, hãy dùng sandbox hoặc cơ chế test được nhà cung cấp hỗ trợ.

Smoke test không cần bao phủ toàn bộ logic ứng dụng. Bộ kiểm tra quá lớn có thể chậm, khó ổn định và trùng lặp với regression test. Chọn một số luồng đại diện cho khả năng phục vụ cốt lõi, rồi dùng các tín hiệu khác để đánh giá sâu hơn.

Ví dụ một tập kiểm tra khái quát:

~~~text
1. GET /health/ready                 -> service ready
2. GET /api/catalog/test-item        -> item exists
3. POST /api/orders (test identity)  -> order accepted
4. GET /api/orders/{test-order-id}   -> order state is expected
5. Background worker                 -> test job completed
~~~

Các endpoint và kết quả trên chỉ minh họa. Bộ kiểm tra thực tế phải phù hợp với API, dữ liệu và cách xác thực của ứng dụng.

## 5. Dùng synthetic monitoring để kiểm tra từ góc nhìn bên ngoài

Synthetic monitoring gửi các yêu cầu được định nghĩa trước từ một hoặc nhiều điểm quan sát. Nó kiểm tra đường đi mà người dùng có thể trải qua, bao gồm DNS, TLS, CDN, gateway, load balancer và ứng dụng.

Synthetic check có thể chạy định kỳ hoặc được kích hoạt ngay sau release. Ví dụ, một kịch bản đăng nhập bằng tài khoản kiểm thử có thể xác nhận trang đăng nhập tải được, xác thực thành công và màn hình chính hiển thị dữ liệu mong đợi.

Có hai kiểu thường gặp:

- **Availability check:** kiểm tra endpoint có phản hồi và trả trạng thái phù hợp không.
- **Synthetic transaction:** mô phỏng một chuỗi thao tác nhiều bước như đăng nhập, tìm sản phẩm, thêm vào giỏ và tạo đơn thử nghiệm.

Kiểm tra từ bên ngoài giúp phát hiện lỗi mà health probe nội bộ không thấy, chẳng hạn chứng thư TLS sai, DNS chưa cập nhật, gateway định tuyến nhầm hoặc tài nguyên frontend không tải được. Nếu chạy synthetic từ nhiều khu vực, nhóm còn có thể phát hiện vấn đề chỉ xảy ra ở một vùng mạng.

Synthetic test có thể tạo tải và dữ liệu. Cần giới hạn tần suất, dùng danh tính riêng, đánh dấu giao dịch kiểm thử và bảo đảm dữ liệu thử không bị tính vào báo cáo nghiệp vụ. Khi dịch vụ có giới hạn rate, synthetic check phải được thiết kế để không làm cạn quota.

## 6. Quan sát lưu lượng thật trong rollout

Kiểm thử chủ động không thể bao phủ mọi loại yêu cầu, dữ liệu và hành vi người dùng. Sau khi smoke test đạt, nhóm cần quan sát lưu lượng thật để phát hiện vấn đề chỉ xuất hiện ở điều kiện production.

Với canary, một tỷ lệ nhỏ lưu lượng được chuyển đến phiên bản mới. Nhóm so sánh canary với phiên bản ổn định theo cùng khoảng thời gian và loại yêu cầu. Nếu chỉ số nằm trong ngưỡng, tỷ lệ traffic có thể tăng theo từng bước; nếu xuất hiện dấu hiệu bất thường, dừng tăng traffic để điều tra hoặc phục hồi.

Khi so sánh, cần tránh những sai lệch phổ biến:

- Nhóm canary và nhóm ổn định nhận loại yêu cầu khác nhau.
- Lưu lượng quá thấp khiến một vài lỗi làm tỷ lệ phần trăm biến động lớn.
- Khoảng quan sát không bao phủ chu kỳ nghiệp vụ quan trọng.
- Chỉ số bị gộp toàn hệ thống nên che giấu lỗi riêng của phiên bản mới.
- Một số người dùng hoặc vùng địa lý không được đưa vào mẫu canary.

Nếu dùng feature flag để giới hạn nhóm người dùng, cần ghi nhận phiên bản ứng dụng và trạng thái flag cùng dữ liệu đo. Một lỗi có thể chỉ xuất hiện khi mã mới và một tổ hợp flag cụ thể cùng hoạt động.

## 7. Đọc các chỉ số kỹ thuật sau phát hành

Metrics cung cấp số liệu theo thời gian để đánh giá sức khỏe và hiệu năng. Sau phát hành, nhóm nên theo dõi các nhóm tín hiệu có liên quan trực tiếp đến thay đổi.

| Nhóm chỉ số | Ví dụ | Dấu hiệu cần chú ý |
|---|---|---|
| Lưu lượng | Request per second, số job, số kết nối | Lưu lượng giảm bất thường hoặc dồn vào một instance |
| Lỗi | HTTP 5xx, exception, job failed, timeout | Tỷ lệ lỗi tăng so với baseline hoặc phiên bản ổn định |
| Độ trễ | p50, p95, p99 | Đuôi độ trễ tăng dù trung bình ít thay đổi |
| Tài nguyên | CPU, memory, disk, network | Tiệm cận giới hạn, tăng liên tục hoặc restart |
| Phụ thuộc | Database latency, pool usage, queue lag | Kết nối cạn, hàng đợi tăng hoặc dịch vụ phụ trợ chậm |

Không nên chỉ xem giá trị trung bình. Một p50 ổn định có thể che giấu p99 tăng mạnh, khiến một nhóm người dùng phải chờ rất lâu. Tương tự, tỷ lệ lỗi toàn hệ thống có thể thấp nhưng một endpoint quan trọng lại thất bại gần như hoàn toàn.

Nên phân đoạn metrics theo service, phiên bản, vùng, endpoint và loại request khi phù hợp. Tránh tạo quá nhiều nhãn có giá trị thay đổi liên tục như user ID hoặc request ID vì có thể làm tăng cardinality và chi phí hệ thống metrics. Những định danh chi tiết nên được xử lý qua logs hoặc traces.

## 8. Đối chiếu với SLI, SLO và baseline

SLI (Service Level Indicator) là chỉ số đo một khía cạnh chất lượng dịch vụ, ví dụ tỷ lệ request thành công hoặc độ trễ. SLO (Service Level Objective) là mục tiêu đặt cho SLI trong một cửa sổ thời gian. Baseline là mức hoạt động tham chiếu trước hoặc trong điều kiện ổn định.

Sau phát hành, nhóm cần xem cả mục tiêu dịch vụ lẫn thay đổi so với baseline. Một service có thể vẫn nằm trong SLO tổng thể nhưng chất lượng đã suy giảm rõ rệt so với phiên bản trước. Ngược lại, một dao động nhỏ có thể không đáng lo nếu nằm trong biến động bình thường và không ảnh hưởng đến người dùng.

Ví dụ, nhóm theo dõi tỷ lệ request thành công và độ trễ p95:

| Chỉ số | Baseline trước release | Sau release | Cách diễn giải |
|---|---:|---:|---|
| Tỷ lệ request thành công | 99,95% | 99,92% | Giảm nhẹ; cần xem mẫu và xu hướng |
| Độ trễ p95 | 180 ms | 310 ms | Tăng đáng kể; cần tìm endpoint hoặc dependency gây chậm |
| Tỷ lệ tạo đơn thành công | 98,8% | 94,1% | Tác động nghiệp vụ rõ; cần dừng rollout và điều tra |

Số liệu chỉ là ví dụ. Ngưỡng chấp nhận cần được xác định theo SLO, mức độ quan trọng của luồng và lịch sử vận hành của từng dịch vụ.

Error budget thể hiện phần suy giảm dịch vụ còn có thể chấp nhận trong kỳ SLO. Một release làm tiêu thụ error budget nhanh có thể cần bị dừng dù hệ thống chưa vượt ngưỡng lỗi tuyệt đối. Đây là cách kết nối quyết định phát hành với độ tin cậy dài hạn.

## 9. Kết hợp logs và traces để tìm nguyên nhân

Metrics thường cho biết điều gì đang thay đổi; logs và traces giúp tìm lý do.

**Logs** ghi lại sự kiện đã xảy ra, ví dụ lỗi xác thực, timeout database, exception hoặc một bước xử lý thất bại. Log cần có timestamp, service, version, severity và correlation ID phù hợp. Không ghi mật khẩu, token, dữ liệu cá nhân hoặc payload nhạy cảm nếu không có cơ chế bảo vệ được phê duyệt.

**Distributed tracing** theo dõi một request qua nhiều service. Trace có thể cho thấy thời gian bị tiêu tốn ở API gateway, service đặt hàng, database hay cổng thanh toán. Sau phát hành, so sánh trace của phiên bản mới và cũ giúp phát hiện một dependency mới hoặc một truy vấn bị chậm.

Để điều tra hiệu quả, cần gắn metadata release vào telemetry:

- Service name và version.
- Artifact digest hoặc release ID khi phù hợp.
- Environment, region và deployment group.
- Trace ID hoặc correlation ID.
- Feature flag liên quan nếu có thể ghi nhận an toàn.

Metadata phải được chuẩn hóa để có thể lọc và so sánh. Không đưa thông tin bí mật hoặc định danh cá nhân không cần thiết vào nhãn metrics hay span.

## 10. Xác minh dữ liệu và tác động nghiệp vụ

Một số lỗi không biểu hiện thành HTTP 5xx hoặc CPU tăng. Ứng dụng có thể trả thành công nhưng ghi dữ liệu sai, bỏ sót sự kiện, tạo bản ghi trùng hoặc làm sai trạng thái đơn hàng. Vì vậy, release verification cần kiểm tra tính đúng đắn của dữ liệu và kết quả nghiệp vụ.

Tùy hệ thống, có thể kiểm tra:

- Số bản ghi được tạo có tương ứng với số yêu cầu hợp lệ không.
- Trạng thái chuyển đổi có tuân theo quy tắc nghiệp vụ không.
- Tổng tiền, thuế, số dư hoặc số lượng có được tính đúng không.
- Message đã được xử lý, retry hoặc dead-letter theo chính sách chưa.
- Các event được phát ra có đúng schema và không bị mất hoặc nhân đôi không.
- Dữ liệu giữa các service hoặc báo cáo có nhất quán trong thời gian cho phép không.

Nên dùng truy vấn chỉ đọc, dữ liệu test được đánh dấu hoặc báo cáo tổng hợp để xác minh. Không chạy thao tác sửa dữ liệu tùy tiện trong bước kiểm tra sau phát hành. Nếu phát hiện sai lệch, cần lưu bằng chứng, xác định phạm vi và dùng quy trình phục hồi hoặc đối soát được kiểm soát.

Các chỉ số nghiệp vụ cần được chọn theo mục tiêu của thay đổi. Với checkout, tỷ lệ tạo đơn và thanh toán thành công quan trọng hơn việc chỉ nhìn endpoint trả HTTP 200. Với hệ thống gửi email, số message được chấp nhận chưa chứng minh email đã được gửi và nhận thành công.

## 11. Đặt ngưỡng và quyết định tiếp tục, giữ lại hay rollback

Trước rollout, nhóm nên định nghĩa điều kiện quyết định dựa trên cả tín hiệu kỹ thuật và nghiệp vụ. Có thể dùng ba trạng thái:

| Trạng thái | Điều kiện điển hình | Hành động |
|---|---|---|
| Pass | Smoke test đạt, chỉ số ổn định, không có sai lệch dữ liệu đáng kể | Tiếp tục tăng traffic hoặc kết thúc rollout |
| Hold | Thiếu mẫu, telemetry chưa đầy đủ hoặc có dao động chưa rõ nguyên nhân | Giữ tỷ lệ hiện tại, thu thập thêm dữ liệu và điều tra |
| Fail | Luồng cốt lõi hỏng, vượt ngưỡng lỗi, suy giảm SLO hoặc sai lệch dữ liệu nghiêm trọng | Dừng rollout, giảm traffic hoặc rollback theo kế hoạch |

Ngưỡng cần có cửa sổ đánh giá và số mẫu tối thiểu. Ví dụ, một lỗi đơn lẻ trong vài request đầu có thể là sự cố dữ liệu thử nghiệm; tỷ lệ lỗi tăng liên tục trên một mẫu đủ lớn lại là tín hiệu đáng tin cậy hơn. Với luồng ít lưu lượng, synthetic transaction hoặc kiểm tra theo lịch có thể bổ sung mẫu.

Không nên đặt mọi chỉ số thành điều kiện rollback tự động. Một cảnh báo CPU cao có thể cần tăng capacity hoặc điều tra; rollback mã không chắc giải quyết được nguyên nhân. Điều kiện tự động phải có quan hệ nhân quả đủ rõ và đã được thử nghiệm. Với tín hiệu mơ hồ, hold và yêu cầu người vận hành đánh giá có thể an toàn hơn.

Khi quyết định rollback, cần cân nhắc cả dữ liệu và tác động bên ngoài. Chuyển traffic về phiên bản trước có thể không khôi phục được message đã gửi, thanh toán đã thực hiện hoặc schema đã thay đổi. Kế hoạch phục hồi phải nêu rõ điều gì có thể rollback tự động, điều gì cần forward fix hoặc đối soát dữ liệu.

## 12. Xác minh trong một khoảng thời gian phù hợp

Không phải mọi lỗi đều xuất hiện ngay sau khi instance khởi động. Một số vấn đề chỉ xuất hiện khi tải tăng, khi batch chạy, khi cache hết hạn, khi người dùng thực hiện thao tác hiếm hoặc khi hệ thống nhận dữ liệu theo chu kỳ.

Thời gian quan sát cần dựa trên đặc điểm dịch vụ:

- API có lưu lượng liên tục có thể cần quan sát trong một cửa sổ đủ lớn để có mẫu đại diện.
- Worker xử lý theo lịch cần theo dõi ít nhất một chu kỳ công việc quan trọng.
- Hệ thống thanh toán cần xác minh các trạng thái callback, retry và đối soát liên quan.
- Hệ thống báo cáo hoặc batch có thể cần chờ tác vụ hoàn tất mới đánh giá được kết quả.
- Ứng dụng có tải theo giờ cần so sánh các khung giờ tương đương để tránh nhầm biến động tải với tác động của release.

Nhóm nên ghi thời điểm bắt đầu và kết thúc cửa sổ quan sát, lượng traffic đã đi qua phiên bản mới và những luồng chưa được kiểm tra. Nếu chưa có đủ dữ liệu, trạng thái phù hợp là tiếp tục theo dõi thay vì tuyên bố release đã được xác minh hoàn toàn.

## 13. Ví dụ xuyên suốt: xác minh phiên bản mới của dịch vụ đặt hàng

Một nhóm triển khai phiên bản mới của order API, bổ sung ghi chú giao hàng và thay đổi cách xác nhận thanh toán. Pipeline đã build artifact, triển khai canary và readiness probe báo đạt. Nhóm tiếp tục xác minh theo từng lớp.

**Bước 1 – Xác nhận phiên bản:** đọc trạng thái runtime, xác nhận các instance canary đang chạy đúng digest trong release manifest và nhận đúng cấu hình production.

**Bước 2 – Smoke test:** dùng tài khoản kiểm thử tạo một đơn hàng có đánh dấu test, đọc lại trạng thái và xác nhận trường ghi chú được lưu đúng. Kiểm tra dữ liệu test được loại khỏi báo cáo nghiệp vụ.

**Bước 3 – Synthetic transaction:** chạy kịch bản từ bên ngoài qua DNS, TLS, gateway và API. Xác nhận luồng đăng nhập, tạo đơn và nhận trạng thái thanh toán mô phỏng hoạt động.

**Bước 4 – Theo dõi canary:** so sánh tỷ lệ lỗi, p95, timeout database và lỗi gọi cổng thanh toán giữa canary và phiên bản ổn định. Phân đoạn theo version để không bị số liệu toàn hệ thống che khuất.

**Bước 5 – Kiểm tra nghiệp vụ:** đối chiếu số đơn hợp lệ được tạo với số giao dịch được chấp nhận, kiểm tra trạng thái thanh toán và theo dõi message trong hàng đợi.

**Bước 6 – Ra quyết định:** nếu các tín hiệu đạt ngưỡng và mẫu đủ đại diện, tăng traffic theo từng bước. Nếu tỷ lệ thanh toán thành công giảm rõ rệt, dừng tăng traffic, truy vết trace và quyết định rollback hoặc forward fix theo khả năng tương thích dữ liệu.

Sau khi chuyển toàn bộ traffic, nhóm tiếp tục theo dõi trong cửa sổ đã định. Release chỉ được xác nhận khi các luồng quan trọng hoạt động đúng, chỉ số ổn định và không có sai lệch dữ liệu chưa được xử lý.

## 14. Ghi nhận kết quả và bàn giao vận hành

Kết quả xác minh cần được lưu cùng bản ghi release để người trực vận hành và nhóm phát triển có thể hiểu trạng thái sau phát hành mà không phải tái dựng từ nhiều nguồn.

Một bản ghi có thể bao gồm:

- Release ID, version, artifact digest và môi trường đích.
- Thời điểm rollout và tỷ lệ traffic đã chuyển.
- Các smoke test và synthetic check đã chạy, kết quả cùng test data ID.
- Chỉ số kỹ thuật và nghiệp vụ so với baseline.
- Cảnh báo, log hoặc trace đại diện cho vấn đề đã phát hiện.
- Quyết định Pass, Hold hoặc Fail, người chịu trách nhiệm và thời điểm quyết định.
- Hành động tiếp theo, thời gian quan sát bổ sung hoặc phương án phục hồi.

Khi release ổn định, nhóm cập nhật trạng thái phát hành và bàn giao cho vận hành theo quy trình. Nếu còn vấn đề, cần nêu rõ phạm vi ảnh hưởng, workaround, người theo dõi và điều kiện đóng sự cố. Không nên đánh dấu hoàn tất chỉ vì pipeline đã kết thúc.

Sau phát hành, nhóm cũng nên rà soát cảnh báo mới, loại bỏ test data, kiểm tra feature flag tạm thời và cập nhật runbook nếu hành vi vận hành thay đổi. Những phát hiện quan trọng có thể trở thành kiểm thử hồi quy hoặc điều kiện tự động cho các lần phát hành sau.

## 15. Checklist xác minh sau phát hành

Trước khi kết thúc một lần phát hành, nhóm có thể rà soát:

- [ ] Phiên bản và digest thực tế đang phục vụ khớp release manifest.
- [ ] Không còn instance cũ ngoài kế hoạch hoặc workload ở trạng thái bất thường.
- [ ] Readiness và endpoint routing phản ánh đúng instance đủ điều kiện phục vụ.
- [ ] Smoke test cho các luồng thiết yếu đã đạt.
- [ ] Synthetic check đã kiểm tra đường truy cập từ bên ngoài.
- [ ] Metrics được phân đoạn theo version và so sánh với baseline/SLO.
- [ ] Logs và traces đủ metadata để điều tra sự cố.
- [ ] Dữ liệu và chỉ số nghiệp vụ không có sai lệch đáng kể.
- [ ] Ngưỡng Pass, Hold và Fail được áp dụng theo mẫu và cửa sổ quan sát phù hợp.
- [ ] Quyết định tiếp tục, dừng hoặc rollback được ghi lại cùng người chịu trách nhiệm.
- [ ] Test data đã được dọn dẹp và các tác vụ theo dõi tiếp theo đã được bàn giao.

Xác minh sau phát hành là bằng chứng cho thấy phiên bản mới thực sự phục vụ đúng mục tiêu. Readiness xác nhận instance có thể nhận traffic; smoke test và synthetic check kiểm tra các đường đi quan trọng; metrics, logs, traces và dữ liệu nghiệp vụ cho biết hệ thống đang hoạt động ra sao dưới điều kiện thực tế. Khi các tín hiệu được đối chiếu với ngưỡng đã định và gắn với đúng release, nhóm có cơ sở rõ ràng để tiếp tục rollout, giữ lại để theo dõi hoặc phục hồi an toàn.
