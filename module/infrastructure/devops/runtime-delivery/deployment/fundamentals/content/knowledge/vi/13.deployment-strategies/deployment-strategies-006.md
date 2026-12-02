# Điều kiện chuyển lưu lượng và loại bỏ môi trường cũ trong blue-green

Blue-green deployment duy trì hai môi trường có khả năng chạy cùng một ứng dụng: môi trường đang phục vụ người dùng (blue) và môi trường mới được chuẩn bị để thay thế (green). Khi green đã được triển khai và xác minh, hệ thống chuyển traffic sang green. Môi trường blue có thể được giữ lại trong một khoảng thời gian để hỗ trợ rollback, sau đó mới được loại bỏ hoặc chuyển về trạng thái chờ.

Điểm khó nhất của chiến lược này không nằm ở việc tạo môi trường thứ hai, mà ở quyết định **khi nào đủ điều kiện chuyển traffic**, **chuyển traffic theo cách nào**, và **khi nào có thể loại bỏ môi trường cũ an toàn**. Chuyển quá sớm có thể đưa lỗi tới toàn bộ người dùng; xóa blue quá sớm làm mất đường quay lại; giữ blue quá lâu lại làm tăng chi phí và nguy cơ cấu hình cũ tiếp tục tạo tác động.

## 1. Hai môi trường và trạng thái chuyển đổi

Blue là môi trường hiện tại đang phục vụ traffic. Green là môi trường mới được dựng từ artifact, cấu hình và hạ tầng đã chuẩn bị cho lần phát hành. Màu sắc chỉ là tên quy ước; vai trò của hai môi trường có thể đổi sau mỗi lần phát hành.

Một vòng đời blue-green thường gồm các trạng thái:

1. **Blue serving:** blue đang nhận traffic production; green chưa được triển khai hoặc đang ở trạng thái rảnh.
2. **Green provisioning:** tạo hoặc cập nhật green bằng artifact và cấu hình mới.
3. **Green validation:** kiểm tra khởi động, readiness, kết nối dependency, bảo mật và nghiệp vụ trên green.
4. **Ready to switch:** các tiêu chí bắt buộc đạt, kế hoạch chuyển traffic và rollback đã được xác nhận.
5. **Traffic cutover:** chuyển toàn bộ hoặc một phần traffic từ blue sang green.
6. **Green serving / blue standby:** green phục vụ production; blue được giữ lại trong rollback window.
7. **Retirement:** sau khi xác minh ổn định và hết điều kiện cần giữ, blue được drain, thu hồi và dọn dẹp theo kế hoạch.

```mermaid
flowchart TD
    A[Blue dang phuc vu] --> B[Provision green]
    B --> C[Validate green]
    C --> D{Tat ca gate bat buoc dat?}
    D -->|Khong| E[Khac phuc hoac huy green]
    E --> B
    D -->|Co| F[Chuyen traffic sang green]
    F --> G[Theo doi sau cutover]
    G --> H{He thong on dinh va het rollback window?}
    H -->|Khong| I[Rollback ve blue neu can]
    I --> G
    H -->|Co| J[Drain va retire blue]
    J --> K[Green serving]
```

Trong một số hệ thống, green được dựng hoàn toàn song song; trong hệ thống khác, hai môi trường dùng chung một số tài nguyên như database, queue hoặc object storage. Mức độ độc lập của hai môi trường ảnh hưởng trực tiếp đến khả năng rollback và điều kiện loại bỏ blue.

## 2. Điều kiện cần đạt trước khi chuyển traffic

Không nên chuyển traffic chỉ vì green đã chạy hoặc load balancer đánh dấu target healthy. Cần xác định các release gate phù hợp với rủi ro của thay đổi.

Những điều kiện phổ biến gồm:

- **Artifact đúng:** green chạy đúng image digest hoặc artifact version đã được kiểm thử và phê duyệt.
- **Cấu hình đúng:** config revision, secret reference, feature flag, endpoint và vùng triển khai thuộc môi trường production.
- **Sức khỏe runtime:** startup hoàn tất, readiness đạt, không có restart bất thường, tài nguyên nằm trong giới hạn.
- **Kết nối dependency:** green kết nối được tới database, cache, queue, identity provider và dịch vụ cần thiết theo quyền tối thiểu.
- **Tương thích dữ liệu:** phiên bản ứng dụng mới tương thích với schema, message format và dữ liệu hiện có; migration đã hoàn tất hoặc đang ở trạng thái tương thích.
- **Kiểm tra nghiệp vụ:** smoke test và các luồng trọng yếu cho kết quả đúng trên green.
- **Bảo mật:** policy, certificate, identity, network rule và secret đã được xác minh.
- **Năng lực phục vụ:** green có đủ replica và capacity để tiếp nhận tải dự kiến, bao gồm mức tải đỉnh và giai đoạn tăng tải.
- **Quan sát:** dashboard, alert, log và trace đã sẵn sàng; ngưỡng dừng/rollback được xác định trước.
- **Phương án phục hồi:** đường quay lại blue, người có quyền quyết định và giới hạn rollback đã được thống nhất.

Các gate phải được kiểm tra theo thứ tự hợp lý. Ví dụ, không chạy smoke test tạo đơn hàng production trước khi xác nhận test account, dữ liệu và cơ chế cleanup an toàn. Không chuyển traffic nếu green còn thiếu secret hoặc đang sử dụng endpoint sandbox ngoài ý muốn.

## 3. Kiểm tra green trước khi mở traffic production

Green cần được kiểm tra từ các góc nhìn khác nhau. Health check nội bộ chỉ xác nhận một phần trạng thái; cần kiểm tra cả đường mạng, cấu hình và kết quả nghiệp vụ.

Một quy trình validation có thể gồm:

1. Xác nhận artifact digest, build provenance và config revision.
2. Kiểm tra tất cả replica đã khởi động và readiness đạt.
3. Gọi endpoint từ network path tương tự load balancer hoặc ingress production.
4. Kiểm tra TLS, certificate, hostname, DNS nội bộ và kết nối tới dependency.
5. Chạy smoke test với dữ liệu kiểm thử được kiểm soát.
6. Kiểm tra log, error rate, latency, CPU, memory, connection pool và queue lag.
7. Kiểm tra tương thích schema và message consumer/producer.
8. Xác nhận không có traffic production vô tình đi vào green trước cutover.

Nếu có thể, dùng synthetic request hoặc traffic test giới hạn để xác nhận đường xử lý thực tế. Tránh tạo giao dịch, email hoặc thông báo thật trong quá trình validation nếu chưa có kế hoạch và phê duyệt cho tác động đó.

## 4. Chọn cách chuyển traffic

Traffic cutover có thể được thực hiện ở nhiều lớp. Cách phù hợp phụ thuộc vào kiến trúc, khả năng kiểm soát routing, thời gian lan truyền và loại kết nối.

| Cách chuyển | Cơ chế | Ưu điểm | Điểm cần chú ý |
|---|---|---|---|
| Load balancer target switch | Thay nhóm backend hoặc target group blue bằng green | Thời gian chuyển thường ngắn, có thể kiểm soát ở một điểm | Cần hiểu connection draining, target health và session |
| Reverse proxy/ingress routing | Cập nhật upstream hoặc service selector | Có thể thay đổi route tập trung, hỗ trợ rule theo host/path | Cần kiểm tra config reload, propagation và cache |
| DNS switch | Thay record để domain trỏ sang endpoint green | Dễ hiểu và phù hợp một số kiến trúc độc lập | DNS cache và TTL khiến chuyển đổi không đồng thời; rollback cũng có độ trễ |
| Service discovery | Cập nhật danh sách endpoint hoặc service registration | Tích hợp với hệ thống discovery động | Consumer có cache hoặc refresh interval riêng |
| Global traffic manager | Điều chỉnh trọng số hoặc policy giữa vùng/môi trường | Hỗ trợ chuyển dần và định tuyến theo vùng | Cần theo dõi policy, health và propagation toàn cầu |

Nếu load balancer hỗ trợ thay target group nguyên tử, đây thường là điểm cutover dễ kiểm soát hơn so với thay đổi DNS. Tuy nhiên, không có cách nào bảo đảm mọi kết nối đang mở tự động chuyển sang môi trường mới. Cần thiết kế riêng cho connection draining, WebSocket, gRPC stream, sticky session và client retry.

## 5. Chuyển toàn bộ traffic hay chuyển theo tỷ lệ?

Blue-green thường được mô tả là chuyển toàn bộ traffic trong một lần cutover. Tuy nhiên, có thể kết hợp với weighted routing để chuyển theo tỷ lệ nhỏ trước rồi tăng dần.

- **Cutover toàn bộ:** chuyển 100% traffic sang green sau khi mọi gate đạt. Cách này đơn giản về trạng thái routing nhưng phạm vi ảnh hưởng lớn nếu lỗi chưa được phát hiện.
- **Weighted cutover:** bắt đầu với một tỷ lệ nhỏ, ví dụ 5% hoặc 10%, theo dõi metric rồi tăng dần lên 25%, 50% và 100%. Cách này tạo cơ hội phát hiện lỗi dưới tải thật nhưng cần quản lý trạng thái hai môi trường đồng thời.
- **Phân nhóm traffic:** chuyển theo tenant, region, user cohort hoặc loại request. Cách này hữu ích khi các nhóm có thể được định danh và tách biệt rõ.

Weighted cutover có đặc điểm gần với canary release. Nếu chọn cách này, cần định nghĩa trước mỗi bước tăng tỷ lệ, thời gian quan sát tối thiểu, tiêu chí tiếp tục và điều kiện dừng. Không tăng tỷ lệ chỉ vì một vài request đầu tiên thành công.

## 6. Kiểm tra metric và tiêu chí dừng sau cutover

Sau khi traffic bắt đầu đi vào green, cần theo dõi các tín hiệu phản ánh chất lượng thực tế. Nên so sánh green với baseline của blue trước cutover và với SLO của dịch vụ.

Những tín hiệu thường dùng:

- Tỷ lệ request thành công và tỷ lệ lỗi theo status code.
- Latency p50, p95, p99 và timeout.
- Request rate và phân bố traffic giữa blue/green.
- CPU, memory, network, thread/worker pool và connection pool.
- Database query latency, connection errors và lock contention.
- Queue lag, retry, dead-letter và thời gian xử lý job.
- Tỷ lệ giao dịch thành công, đơn hàng được tạo, thanh toán hoặc tác vụ nghiệp vụ quan trọng.
- Log exception, trace lỗi và alert liên quan đến dependency.

Tiêu chí rollback cần được định lượng khi có thể. Ví dụ: error rate tăng vượt ngưỡng đã thống nhất trong một khoảng thời gian, p95 latency vượt SLO, tỷ lệ giao dịch thất bại tăng bất thường hoặc dữ liệu phát sinh vi phạm invariant. Cần xác định rõ khoảng quan sát, cách loại trừ nhiễu và ai được quyền dừng rollout.

Không nên chỉ theo dõi CPU và memory. Green có thể dùng tài nguyên bình thường nhưng trả kết quả nghiệp vụ sai; hoặc health check đạt nhưng tích hợp thanh toán lỗi. Metric kỹ thuật và nghiệp vụ cần được xem cùng nhau.

## 7. Dữ liệu dùng chung và khả năng rollback

Blue-green dễ rollback nhất khi hai môi trường độc lập và có thể chuyển traffic qua lại mà không làm thay đổi dữ liệu dùng chung theo cách không tương thích. Trên thực tế, hai môi trường thường cùng kết nối tới một database hoặc message broker. Đây là rủi ro quan trọng nhất cần đánh giá.

Trước cutover, hãy xác định:

- Blue và green có cùng đọc/ghi vào một schema không?
- Green có migration nào làm blue không thể đọc dữ liệu sau khi ghi không?
- Message do green phát ra có tương thích với consumer cũ không?
- Hai môi trường có thể cùng xử lý một job hoặc message không?
- Có thể xảy ra ghi kép, xử lý trùng hoặc race condition khi cả hai cùng nhận traffic không?
- Nếu quay về blue, dữ liệu do green tạo ra có được blue hiểu đúng không?

Nên ưu tiên migration tương thích ngược theo mô hình expand-and-contract: thêm cấu trúc mới, triển khai code tương thích, chuyển đọc/ghi, xác minh rồi mới xóa cấu trúc cũ sau rollback window. Nếu green tạo dữ liệu mà blue không thể đọc, chuyển traffic về blue có thể làm mất khả năng phục vụ dù bản thân blue vẫn còn nguyên.

Nếu hai môi trường cùng chạy worker, cần tránh cả hai xử lý cùng một message hoặc cùng lịch job. Có thể dùng consumer group, lease, leader election hoặc cơ chế khóa phù hợp. Cần xác định rõ môi trường nào được phép phát sinh side effect trong từng giai đoạn.

## 8. Session, cache và kết nối dài hạn

Traffic switch có thể ảnh hưởng tới trạng thái người dùng và kết nối đã tồn tại:

- **Session:** nếu session chỉ nằm trong RAM của blue, người dùng chuyển sang green có thể bị đăng xuất hoặc mất trạng thái. Dùng session store dùng chung, token stateless hoặc cơ chế chuyển session phù hợp.
- **Sticky session:** cookie hoặc affinity có thể giữ client ở blue ngay cả sau cutover nếu policy chưa được cập nhật. Cần xác định cách hết hạn hoặc chuyển affinity.
- **Cache:** blue và green có thể có cache khác nhau hoặc dùng chung cache. Cache key, format và invalidation phải tương thích; tránh để dữ liệu cũ ghi đè dữ liệu mới.
- **Connection:** keep-alive, HTTP/2, gRPC stream, WebSocket và TCP connection không tự chuyển sang green. Cần drain kết nối ở blue và hỗ trợ client reconnect.
- **DNS:** client hoặc resolver có thể giữ địa chỉ cũ theo TTL và cache riêng; không nên xem DNS update là cutover tức thời.

Với ứng dụng có kết nối dài hạn, cần đặt drain window và thời gian chờ dựa trên tuổi kết nối tối đa hoặc chính sách reconnect. Nếu client không hỗ trợ reconnect, cần tính tới khả năng ngắt kết nối có kiểm soát và thông báo phù hợp.

## 9. Rollback từ green về blue

Rollback trong blue-green thường là chuyển routing về blue. Tuy nhiên, trước khi thực hiện phải xác nhận blue còn chạy, còn đủ capacity và tương thích với trạng thái dữ liệu hiện tại.

Một quy trình rollback có thể gồm:

1. Dừng tăng tỷ lệ traffic vào green hoặc ngừng cutover.
2. Đánh giá tác động và xác định lỗi đang xảy ra ở green, dependency hay lớp routing.
3. Xác minh blue vẫn healthy, có đủ replica và có thể xử lý traffic hiện tại.
4. Xác nhận schema, message và dữ liệu do green tạo ra tương thích với blue.
5. Chuyển traffic về blue theo cơ chế đã chuẩn bị.
6. Drain green để hoàn tất request và message đang chạy, hoặc giữ lại để điều tra nếu cần.
7. Xác minh error rate, latency, traffic và nghiệp vụ sau rollback.
8. Ghi nhận release/incident, artifact, thời điểm và trạng thái thực tế.

Không nên xóa green ngay sau rollback nếu nó chứa log, dữ liệu hoặc trạng thái cần điều tra. Có thể cô lập green khỏi traffic production nhưng giữ môi trường ở trạng thái read-only hoặc forensic theo quy trình vận hành.

## 10. Xác định rollback window

Rollback window là khoảng thời gian blue được giữ ở trạng thái có thể tiếp nhận lại traffic. Thời lượng cần căn cứ vào rủi ro thay đổi, lưu lượng, chu kỳ nghiệp vụ, migration và thời gian cần để phát hiện lỗi.

Các yếu tố để xác định window:

- Thời gian cần để quan sát metric và error rate dưới tải thực tế.
- Chu kỳ job định kỳ, đối soát, batch hoặc báo cáo có thể chỉ xuất hiện sau vài giờ/ngày.
- Mức độ rủi ro của schema/data migration và khả năng tương thích ngược.
- Thời gian phản hồi của dependency hoặc đối tác bên ngoài.
- Khả năng giữ blue sẵn sàng về capacity và chi phí.
- Yêu cầu vận hành, kiểm toán và quy định lưu giữ bằng chứng.

Không có một khoảng thời gian chung cho mọi ứng dụng. Một API ít phụ thuộc có thể cần window ngắn hơn hệ thống thanh toán hoặc xử lý batch. Nếu chưa thể xác minh một chu kỳ nghiệp vụ quan trọng, chưa nên retire blue chỉ vì các metric ban đầu ổn định.

## 11. Điều kiện loại bỏ môi trường blue

Loại bỏ blue (retirement) là một quyết định riêng, không phải bước tự động xảy ra ngay sau khi green nhận 100% traffic. Trước khi dọn dẹp, cần xác nhận:

- **Green ổn định:** các release gate sau cutover đạt trong khoảng quan sát đã định.
- **Rollback window kết thúc:** không còn yêu cầu giữ blue để chuyển traffic ngược theo kế hoạch.
- **Dữ liệu tương thích:** migration và thay đổi dữ liệu đã qua giai đoạn cần rollback; backup/restore hoặc phương án phục hồi đã được xác nhận.
- **Không còn traffic:** log, metric, connection và access record không cho thấy client hoặc hệ thống còn sử dụng blue.
- **Không còn job:** scheduler, worker, consumer hoặc cron không tiếp tục chạy side effect trên blue.
- **Dependency đã chuyển:** DNS, service discovery, callback URL, allowlist và integration không còn trỏ tới blue.
- **Session/kết nối đã drain:** không còn request, stream hoặc session cần giữ trên blue.
- **Bằng chứng được lưu:** release record, log, metric, artifact/config revision và quyết định retirement đã được ghi nhận.
- **Owner phê duyệt:** người chịu trách nhiệm dịch vụ xác nhận môi trường cũ có thể được thu hồi.

Nếu một điều kiện chưa đạt, có thể giữ blue ở trạng thái standby, scale xuống mức tối thiểu hoặc tắt các thành phần có side effect trong khi chờ. Cần ghi rõ trạng thái và thời hạn đánh giá lại để tránh môi trường cũ tồn tại vô thời hạn.

## 12. Trình tự drain và retire môi trường cũ

Khi đã đủ điều kiện loại bỏ, hãy thực hiện theo trình tự có kiểm soát:

1. Đánh dấu blue không nhận traffic mới ở load balancer, ingress hoặc traffic manager.
2. Chờ propagation và connection draining; theo dõi request/stream còn hoạt động.
3. Dừng nhận message và job mới; hoàn tất hoặc chuyển giao công việc đang chạy.
4. Xác minh không còn traffic, consumer, scheduled task hoặc callback phụ thuộc.
5. Chuyển workload blue sang trạng thái dừng hoặc scale về 0 theo quy trình.
6. Thu hồi credential, certificate, network rule và quyền riêng của môi trường cũ khi không còn consumer hợp lệ.
7. Dọn resource compute và storage theo retention policy; giữ backup hoặc bằng chứng cần thiết.
8. Cập nhật inventory, DNS/service discovery, monitoring và tài liệu vận hành.
9. Ghi nhận kết quả retirement và người phê duyệt.

Không xóa database, bucket, volume hoặc backup chỉ vì chúng được tạo cùng blue. Một số tài nguyên có thể được dùng chung hoặc cần giữ theo chính sách retention. Phải xác định ownership và dependency của từng resource trước khi destroy.

## 13. Ví dụ: chuyển dịch vụ đặt hàng từ blue sang green

Giả sử `orders-api` phiên bản `2.4.1` đang chạy trên blue. Nhóm triển khai `2.5.0` trên green với cùng schema tương thích và chuẩn bị chuyển traffic.

| Giai đoạn | Blue | Green | Quyết định |
|---|---|---|---|
| Trước triển khai | 100% traffic | Chưa hoạt động | Blue là môi trường phục vụ |
| Validation | 100% traffic | 0% traffic, chạy smoke test | Chỉ chuyển khi green đạt gate |
| Cutover bước đầu | 90% traffic | 10% traffic | Quan sát lỗi, latency và nghiệp vụ |
| Tăng traffic | 50% traffic | 50% traffic | Tiếp tục nếu metric đạt |
| Hoàn tất cutover | 0% traffic mới, drain kết nối cũ | 100% traffic | Green phục vụ; blue standby |
| Rollback window | Sẵn sàng nhận lại traffic | Đang phục vụ | Giữ đủ capacity và tương thích dữ liệu |
| Retirement | Đã drain, dừng và dọn theo policy | 100% traffic | Chỉ thực hiện sau khi đủ điều kiện |

Trong giai đoạn 10% traffic, nếu error rate của green vượt ngưỡng đã đặt, nhóm dừng tăng tỷ lệ và chuyển traffic về blue sau khi xác nhận dữ liệu vẫn tương thích. Nếu green ổn định qua các luồng nghiệp vụ và chu kỳ batch cần thiết, nhóm kết thúc rollback window, drain blue và thu hồi tài nguyên theo inventory.

Ví dụ này sử dụng weighted routing để minh họa. Nếu hệ thống chỉ hỗ trợ cutover nguyên tử, nhóm có thể chuyển 100% sau validation và giữ blue làm standby; các điều kiện dữ liệu, rollback và retirement vẫn cần được thực hiện.

## 14. Những sai lầm thường gặp

- **Chuyển traffic ngay khi green chạy:** process có thể sống nhưng chưa sẵn sàng, chưa có đủ capacity hoặc chưa kiểm tra nghiệp vụ.
- **Chỉ dựa vào health check:** endpoint trả thành công không chứng minh thanh toán, dữ liệu hoặc tác vụ nền hoạt động đúng.
- **Không xác định tiêu chí rollback:** quyết định dừng bị chậm hoặc phụ thuộc cảm tính khi metric xấu.
- **Giữ blue và green cùng ghi dữ liệu không kiểm soát:** tạo ghi kép, race condition hoặc xử lý message trùng.
- **Giả định DNS chuyển ngay lập tức:** resolver và client có thể tiếp tục dùng endpoint cũ.
- **Không xử lý session và kết nối dài hạn:** người dùng bị ngắt hoặc tiếp tục vào môi trường cũ sau cutover.
- **Xóa blue ngay sau khi green nhận traffic:** mất khả năng rollback khi lỗi chỉ xuất hiện ở job hoặc chu kỳ nghiệp vụ muộn.
- **Giữ blue vô thời hạn:** tốn chi phí và có thể để credential, endpoint hoặc job cũ tiếp tục hoạt động.
- **Xóa mọi resource gắn với blue:** có thể xóa nhầm dữ liệu dùng chung, backup hoặc tài nguyên cần giữ.
- **Không lưu bằng chứng cutover/retirement:** khó xác định traffic đã chuyển khi nào và ai phê duyệt dọn môi trường cũ.

## 15. Checklist chuyển traffic và loại bỏ blue

**Trước cutover**

- [ ] Green chạy đúng artifact digest và config revision đã phê duyệt.
- [ ] Startup/readiness, dependency, TLS và network path đã được xác minh.
- [ ] Smoke test và luồng nghiệp vụ trọng yếu đạt.
- [ ] Capacity green đủ tiếp nhận tải dự kiến.
- [ ] Schema, message và dữ liệu tương thích với blue trong rollback window.
- [ ] Session, cache, connection và sticky routing có phương án xử lý.
- [ ] Dashboard, alert, ngưỡng dừng và người quyết định rollback đã sẵn sàng.
- [ ] Cơ chế cutover và cách quay lại blue đã được kiểm tra.

**Sau cutover**

- [ ] Traffic thực tế đi đúng tỷ lệ và đúng môi trường.
- [ ] Error rate, latency, saturation và chỉ số nghiệp vụ trong ngưỡng.
- [ ] Không có message/job bị chạy trùng hoặc bỏ sót.
- [ ] Các kết nối cũ đã drain theo chính sách.
- [ ] Blue vẫn đủ khả năng phục vụ trong rollback window.
- [ ] Release record và trạng thái thực tế đã được cập nhật.

**Trước retirement**

- [ ] Rollback window đã kết thúc và owner xác nhận không cần giữ blue.
- [ ] Không còn traffic, session, consumer, job hoặc callback trỏ tới blue.
- [ ] Dữ liệu và migration đã được xác minh; backup/retention phù hợp.
- [ ] Đã xác định resource dùng chung và resource riêng của blue.
- [ ] Đã drain, dừng workload và thu hồi credential/network access theo thứ tự.
- [ ] Đã giữ log, metric, audit và bằng chứng cần thiết.
- [ ] Inventory, monitoring và tài liệu vận hành đã cập nhật.
- [ ] Retirement được ghi nhận và phê duyệt bởi owner phù hợp.

Blue-green chỉ mang lại lợi ích khi cả hai môi trường được quản lý như hai trạng thái của cùng một lần phát hành. Hãy chuyển traffic khi green đã đạt các gate kỹ thuật và nghiệp vụ, giữ blue đủ lâu để phục hồi trong điều kiện dữ liệu cho phép, rồi chỉ retire sau khi traffic, session, job và dependency đã rời blue. Trình tự này giúp giảm rủi ro cutover và tránh loại bỏ đường phục hồi trước khi hệ thống được xác minh ổn định.
