# Hoàn tác bằng thay phiên bản và hoàn tác bằng chuyển lưu lượng

Khi một release gây lỗi, nhóm vận hành cần đưa người dùng trở lại trạng thái phục vụ ổn định trong thời gian ngắn nhất có thể. Có hai cách phục hồi phổ biến: triển khai lại phiên bản ổn định trước đó vào môi trường hiện tại, hoặc chuyển traffic khỏi phiên bản lỗi sang một môi trường hay nhóm instance vẫn đang chạy phiên bản ổn định.

Hai cách đều có thể khôi phục dịch vụ, nhưng tác động và điều kiện thực hiện khác nhau. Thay phiên bản yêu cầu hệ thống triển khai artifact cũ và chờ workload mới sẵn sàng; chuyển traffic có thể nhanh hơn nếu môi trường cũ vẫn còn hoạt động, nhưng phụ thuộc vào routing, trạng thái dữ liệu và khả năng đồng bộ của hai môi trường. Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, lựa chọn rollback phải dựa trên kiến trúc, loại lỗi, khả năng tương thích và bằng chứng xác minh sau khi chuyển đổi.

## 1. Rollback là gì và mục tiêu phục hồi là gì?

Rollback là hành động đưa hệ thống trở lại một phiên bản, cấu hình hoặc đường phục vụ đã được xác định là ổn định sau khi thay đổi mới gây ra lỗi hoặc rủi ro không chấp nhận được.

Mục tiêu đầu tiên là khôi phục dịch vụ cho người dùng. Sau đó, nhóm cần giữ dữ liệu nhất quán, ngăn lỗi tiếp tục lan rộng, bảo toàn bằng chứng điều tra và chuẩn bị sửa nguyên nhân gốc.

Rollback không nhất thiết khôi phục mọi thứ về đúng trạng thái trước release. Trong lúc phiên bản mới hoạt động, hệ thống có thể đã nhận request, ghi dữ liệu, phát message, gửi email hoặc thực hiện thanh toán. Những tác động này không tự biến mất khi đổi image hoặc chuyển traffic. Vì vậy, kế hoạch phục hồi cần tách:

- Khôi phục phiên bản hoặc cấu hình phục vụ.
- Khôi phục routing và khả năng nhận traffic.
- Bảo đảm schema và dữ liệu tương thích.
- Đối soát hoặc bù trừ side effect đã phát sinh.
- Xác minh chỉ số kỹ thuật và nghiệp vụ.

Một lần rollback chỉ được xem là hoàn tất khi dịch vụ đã phục hồi theo tiêu chí đã định, không chỉ khi lệnh triển khai hoặc lệnh chuyển route trả về thành công.

## 2. Hai cách rollback chính

**Rollback bằng thay phiên bản** triển khai lại artifact hoặc cấu hình của release ổn định trước đó vào workload đang phục vụ. Các instance hiện tại được thay dần bằng instance chạy phiên bản cũ. Cách này thường dùng khi chỉ có một môi trường active hoặc khi phiên bản cũ không còn được triển khai sẵn.

**Rollback bằng chuyển traffic** thay đổi routing để request đi về môi trường hoặc nhóm instance đang chạy phiên bản ổn định. Môi trường mới có thể được giữ nguyên để điều tra, trong khi traffic được chuyển khỏi nó. Cách này thường xuất hiện trong Blue-Green deployment hoặc canary rollout.

| Tiêu chí | Thay phiên bản | Chuyển traffic |
|---|---|---|
| Hành động chính | Triển khai lại artifact ổn định | Thay đổi route hoặc traffic weight |
| Điều kiện | Artifact cũ còn sẵn và tương thích với trạng thái hiện tại | Backend ổn định vẫn còn chạy và đủ capacity |
| Thời gian phục hồi | Phụ thuộc thời gian deploy, startup và readiness | Có thể nhanh nếu route cập nhật nhanh và backend sẵn sàng |
| Tài nguyên | Có thể dùng cùng cluster và capacity rollout | Thường cần duy trì hai nhóm hoặc hai môi trường |
| Rủi ro chính | Phiên bản cũ không tương thích schema/config mới | Backend cũ không có dữ liệu mới hoặc route chưa hội tụ |
| Khả năng điều tra | Phiên bản mới có thể bị thay thế trong cùng workload | Có thể giữ backend lỗi để thu thập bằng chứng |

Không có cách nào luôn tốt hơn. Nếu môi trường cũ đã bị tắt hoặc dữ liệu chỉ có ở môi trường mới, chuyển traffic đơn giản có thể không an toàn. Nếu artifact cũ không tương thích với schema hiện tại, thay phiên bản có thể khiến lỗi nặng hơn.

## 3. Xác định release ổn định trước khi rollback

Trước khi thực hiện, cần xác định chính xác phiên bản nào được coi là ổn định. Không nên chỉ dựa vào tên tag như previous hoặc latest vì tag có thể bị di chuyển hoặc trỏ tới nội dung khác sau một lần build.

Thông tin cần đối chiếu:

- Release ID và thời điểm phát hành.
- Source commit SHA.
- Artifact digest hoặc checksum bất biến.
- Cấu hình và manifest đã được áp dụng.
- Database migration version.
- Các thay đổi secret hoặc policy có liên quan.
- Môi trường, cluster, namespace và service đích.
- Bằng chứng cho thấy phiên bản đó đã hoạt động ổn định.

Nên lưu release manifest cho từng lần phát hành để biết chính xác artifact, cấu hình và migration nào đã đi cùng nhau. Nếu chỉ có image digest mà thiếu cấu hình runtime, việc triển khai lại image cũ vẫn có thể không tái tạo được hành vi cũ.

Rollback có chủ ý nên được biểu diễn thành một release intent mới. Ví dụ, đưa artifact digest cũ trở lại production là một quyết định phát hành mới tại thời điểm hiện tại, có người chịu trách nhiệm và có audit trail. Cách này giúp phân biệt rollback được phê duyệt với một pipeline cũ đến muộn.

## 4. Rollback bằng thay phiên bản: quy trình cơ bản

Một quy trình thay phiên bản có thể gồm:

1. Dừng mở rộng rollout và ngăn pipeline mới ghi đè trạng thái phục hồi.
2. Xác định release lỗi, artifact hiện tại và phiên bản ổn định cần khôi phục.
3. Kiểm tra schema, message, cache, session và cấu hình có tương thích với phiên bản cũ không.
4. Chọn artifact cũ theo digest đã xác minh.
5. Cập nhật workload hoặc manifest về artifact ổn định.
6. Thực hiện rolling replacement theo capacity và policy.
7. Chờ instance cũ được khôi phục đạt startup và readiness.
8. Xác minh routing, smoke test và chỉ số nghiệp vụ.
9. Ghi nhận kết quả, thời gian phục hồi và các tác động cần đối soát.

Trong suốt quá trình, cần theo dõi số replica Available, error rate, latency, restart, connection pool và queue lag. Nếu phiên bản cũ không khởi động hoặc không tương thích với trạng thái dữ liệu, dừng thao tác tự động và chuyển sang phương án forward fix hoặc phục hồi dữ liệu theo runbook.

## 5. Ví dụ rollback phiên bản trong Kubernetes

Kubernetes Deployment lưu lịch sử revision của Pod template trong phạm vi cấu hình và giới hạn revision history. Có thể xem lịch sử và đưa Deployment về một revision trước đó bằng các lệnh sau:

~~~bash
kubectl rollout history deployment/order-api -n production
kubectl rollout undo deployment/order-api -n production --to-revision=12
kubectl rollout status deployment/order-api -n production
~~~

Revision 12 chỉ là giá trị minh họa. Trước khi chạy, cần xác định đúng revision, cluster, namespace và Deployment. Không chạy lệnh rollback trên target chưa được xác minh.

Lệnh rollout undo khôi phục Pod template của Deployment. Nó không tự động khôi phục mọi ConfigMap, Secret, Service, Ingress, database schema, message hoặc tài nguyên bên ngoài đã thay đổi trong release. Nếu cấu hình ngoài Pod template đã thay đổi, cần khôi phục chúng theo release manifest hoặc quy trình riêng.

Trong GitOps, thay đổi rollback thường được thể hiện bằng commit mới đưa desired state về digest hoặc cấu hình ổn định. Controller sau đó reconcile cluster theo commit mới. Không nên chỉnh trực tiếp cluster nếu GitOps đang quản lý resource mà không có quy trình cập nhật nguồn chuẩn, vì controller có thể đưa trạng thái về Git.

## 6. Rolling replacement khi triển khai lại phiên bản cũ

Khi thay phiên bản trong cùng workload, nhóm vẫn cần kiểm soát quá trình thay thế:

- Đặt image digest và cấu hình của phiên bản ổn định.
- Bảo đảm có đủ capacity cho surge hoặc batch replacement.
- Giữ số replica sẵn sàng theo mức tối thiểu.
- Chờ readiness trước khi giảm instance còn lại.
- Drain request và connection trên instance bị thay.
- Theo dõi lỗi trong lúc phiên bản cũ và mới cùng tồn tại.

Trong một khoảng thời gian, phiên bản lỗi và phiên bản ổn định có thể cùng chạy. Vì vậy, API, schema và message cần tương thích với cả hai. Nếu phiên bản lỗi đã ghi dữ liệu mà phiên bản cũ không đọc được, rolling rollback có thể tạo lỗi ngay khi instance cũ nhận request.

Không nên coi rollback là thao tác chỉ thay một trường image. Nó vẫn là một deployment có preflight, rollout, readiness, traffic control và post-deployment verification.

## 7. Rollback bằng chuyển traffic: nguyên lý

Chuyển traffic rollback thay đổi nơi nhận request thay vì triển khai lại code ngay lập tức. Nếu hai backend cùng tồn tại, hệ thống có thể chuyển traffic khỏi backend mới và đưa traffic về backend ổn định.

Ví dụ:

- Blue là môi trường đang chạy phiên bản ổn định.
- Green là môi trường mới vừa được triển khai.
- Trước cutover, Blue nhận toàn bộ traffic.
- Sau cutover, Green nhận traffic.
- Nếu Green gặp lỗi, route được chuyển trở lại Blue.

Cách này có thể giảm thời gian phục hồi vì backend Blue đã khởi động và được kiểm tra trước. Tuy nhiên, Blue cần đủ capacity, dữ liệu phải phù hợp và route cần được cập nhật đến các thành phần mạng liên quan.

Traffic rollback có thể được thực hiện ở load balancer, ingress, service mesh, API gateway, DNS hoặc lớp điều phối traffic của nền tảng. Cơ chế và thời gian hội tụ khác nhau; cần kiểm thử đúng lớp đang dùng.

## 8. Blue-Green rollback và yêu cầu duy trì môi trường cũ

Blue-Green deployment duy trì hai môi trường có khả năng phục vụ. Một môi trường active nhận traffic, môi trường còn lại được chuẩn bị cho release mới hoặc giữ làm phương án phục hồi.

Quy trình chuyển đổi điển hình:

1. Blue đang phục vụ production.
2. Deploy Green với artifact mới.
3. Kiểm tra cấu hình, readiness, smoke test và dependency của Green.
4. Chuyển traffic từ Blue sang Green.
5. Theo dõi chỉ số và xác minh nghiệp vụ.
6. Giữ Blue sẵn sàng trong cửa sổ rollback.
7. Nếu Green lỗi, chuyển traffic trở lại Blue.
8. Chỉ giải phóng Blue sau khi release ổn định và hết thời hạn giữ môi trường cũ.

Blue phải tiếp tục được duy trì ở trạng thái có thể phục vụ. Nếu môi trường cũ bị scale về 0, credential hết hạn, certificate hết hạn hoặc database connection không còn hợp lệ, thao tác chuyển traffic có thể không phục hồi được dịch vụ nhanh như kỳ vọng.

Việc giữ hai môi trường làm tăng chi phí compute, network và đôi khi cả database hoặc license. Nhóm cần cân đối chi phí với mục tiêu thời gian phục hồi.

## 9. Rollback canary bằng cách đưa traffic weight về phiên bản ổn định

Canary release gửi một phần traffic đến phiên bản mới trước khi mở rộng. Nếu canary không đạt tiêu chí, nhóm có thể đặt tỷ lệ traffic của phiên bản mới về 0% và đưa toàn bộ traffic về backend ổn định.

Ví dụ một quá trình mở rộng:

| Giai đoạn | Stable | Canary |
|---|---:|---:|
| Bắt đầu | 100% | 0% |
| Kiểm tra nội bộ | 95% | 5% |
| Mở rộng | 75% | 25% |
| Mở rộng tiếp | 50% | 50% |
| Hoàn tất | 0% | 100% |

Nếu canary gây lỗi ở mức 25%, thao tác phục hồi có thể đặt lại stable 100%, canary 0%. Các con số chỉ minh họa; hệ thống thật cần tính theo request, session, tenant hoặc cơ chế phân nhóm cụ thể.

Không nên dùng lệnh “giảm thêm 25%” để rollback nếu thao tác có thể được gửi lại. Hãy đặt rõ trạng thái đích, ví dụ stable 100% và canary 0%, rồi đọc lại cấu hình routing để xác minh.

## 10. Routing hội tụ không phải lúc nào cũng tức thời

Sau khi thay đổi route, không phải mọi request lập tức đi đến backend mới được chọn. Độ trễ có thể đến từ:

- Cấu hình load balancer hoặc gateway cần thời gian phân phối.
- Service mesh proxy nhận cấu hình bất đồng bộ.
- DNS cache và TTL ở resolver hoặc client.
- Connection keep-alive, HTTP/2 stream hoặc WebSocket đang tồn tại.
- Sticky session giữ người dùng ở backend cũ.
- Cache ứng dụng hoặc client lưu endpoint.

Vì vậy, cần đo traffic thực tế theo backend thay vì chỉ kiểm tra cấu hình route. Với kết nối dài, chuyển traffic có thể chỉ ảnh hưởng kết nối mới; kết nối đang mở cần được drain hoặc đóng theo chính sách.

Nếu dùng DNS để chuyển môi trường, TTL thấp không bảo đảm mọi client tuân thủ TTL. Một số resolver và ứng dụng có cache riêng. DNS cutover thường không phải lựa chọn phù hợp nếu yêu cầu rollback trong vài giây.

## 11. Dữ liệu dùng chung và rủi ro khi chuyển traffic

Hai môi trường Blue và Green có thể cùng truy cập một database, hoặc mỗi môi trường có database riêng. Hai mô hình có rủi ro khác nhau.

**Database dùng chung:** chuyển traffic nhanh hơn vì dữ liệu được chia sẻ, nhưng phiên bản cũ và mới phải tương thích cùng schema và dữ liệu. Migration không tương thích có thể làm backend cũ không hoạt động.

**Database riêng:** cần đồng bộ dữ liệu, xác định nguồn ghi chính và kiểm soát replication lag. Chuyển traffic sang database cũ có thể làm mất các giao dịch đã ghi ở database mới nếu dữ liệu chưa được đồng bộ ngược.

Trước khi chuyển traffic, cần biết:

- Backend nào là nguồn ghi dữ liệu chính.
- Database có được chia sẻ không.
- Schema hiện tại có tương thích với phiên bản ổn định không.
- Có dữ liệu mới chỉ tồn tại ở môi trường vừa rời đi không.
- Có read replica hoặc replication channel nào bị lag không.
- Các job, consumer và cron task nào vẫn đang chạy ở backend cũ hoặc mới.

Không nên chạy hai nhóm worker cùng tiêu thụ một queue hoặc thực hiện cùng một job nếu không có cơ chế phân vùng, lease hoặc deduplication. Chuyển traffic HTTP không tự chuyển quyền sở hữu background processing.

## 12. Database migration có thể làm rollback không còn khả thi

Đổi image về phiên bản cũ không khôi phục schema. Nếu release mới đã xóa cột, đổi kiểu dữ liệu hoặc ghi giá trị mà mã cũ không hiểu, rollback application có thể làm lỗi nặng hơn.

Mô hình expand–migrate–contract giúp giữ khả năng phục hồi:

1. Expand schema theo hướng phiên bản cũ vẫn hoạt động.
2. Deploy mã mới có thể đọc dữ liệu cũ và mới.
3. Backfill dữ liệu theo batch.
4. Chuyển traffic hoặc bật tính năng mới.
5. Quan sát trong cửa sổ rollback.
6. Chỉ contract schema cũ sau khi release ổn định và không còn phụ thuộc.

Nếu bước contract đã chạy, cần đánh giá khả năng forward fix hoặc restore dữ liệu. Không tự động chạy downgrade migration nếu nó có thể xóa dữ liệu được tạo sau release.

## 13. Rollback không hoàn tác side effect bên ngoài

Trong lúc phiên bản mới phục vụ, ứng dụng có thể đã:

- Gửi email hoặc SMS.
- Gửi webhook hoặc message đến hệ thống khác.
- Thu tiền hoặc hoàn tiền.
- Tạo đơn hàng, ticket hoặc bản ghi nghiệp vụ.
- Cập nhật dữ liệu ở dịch vụ bên ngoài.
- Kích hoạt job hoặc workflow không thể dừng ngay.

Những hành động này không được đảo ngược khi thay image hoặc chuyển traffic. Cần operation ID, idempotency key và audit log để đối soát.

Nếu cần bù trừ, compensation là một thao tác nghiệp vụ mới. Ví dụ, giao dịch đã thu tiền cần quy trình refund; email đã gửi cần thông báo đính chính; message đã phát có thể cần event bù. Mỗi hành động bù cũng phải có kiểm soát quyền và chống thực hiện trùng.

## 14. Khi nào chọn thay phiên bản và khi nào chọn chuyển traffic?

Lựa chọn phụ thuộc vào trạng thái backend cũ, loại lỗi, yêu cầu thời gian phục hồi và khả năng tương thích.

| Điều kiện | Thay phiên bản | Chuyển traffic |
|---|---|---|
| Chỉ có một môi trường đang chạy | Thường phù hợp | Không có backend cũ sẵn để chuyển về |
| Backend cũ vẫn chạy và đủ capacity | Có thể dùng nhưng tốn thời gian thay thế | Thường phù hợp nếu dữ liệu và route sẵn sàng |
| Phiên bản cũ cần khởi động lại | Phải deploy và chờ readiness | Chuyển route chỉ hữu ích nếu backend cũ còn healthy |
| Cần giữ phiên bản lỗi để điều tra | Có thể giữ artifact và logs nhưng workload sẽ bị thay | Dễ giữ backend lỗi tách biệt để quan sát |
| Dữ liệu giữa hai môi trường không đồng bộ | Cần kiểm tra tương thích schema | Rủi ro cao khi chuyển sang backend có dữ liệu cũ |
| Lỗi nằm ở cấu hình routing | Có thể không cần thay image | Sửa route có thể là biện pháp trực tiếp |
| Lỗi nằm trong artifact mới | Triển khai artifact ổn định là một lựa chọn | Chuyển về backend ổn định nếu backend đó còn sẵn |

Nếu lỗi nằm ở secret hoặc cấu hình dùng chung, cả hai cách có thể tiếp tục lỗi cho đến khi cấu hình được sửa. Nếu dependency bên ngoài gặp sự cố, chuyển traffic hoặc thay version có thể không giải quyết được nguyên nhân.

## 15. Rollback hay roll-forward?

Rollback đưa hệ thống về phiên bản hoặc cấu hình đã biết là ổn định. **Roll-forward** sửa lỗi bằng một thay đổi mới, thường là một bản vá hoặc release tiếp theo.

| Tình huống | Hướng xử lý có thể phù hợp |
|---|---|
| Artifact mới gây crash và bản trước tương thích dữ liệu | Rollback artifact |
| Lỗi nhỏ có bản vá nhanh, rollback có rủi ro schema | Roll-forward |
| Migration đã xóa dữ liệu hoặc thay đổi không thể đảo ngược | Forward fix hoặc phục hồi dữ liệu theo runbook |
| Cấu hình routing sai nhưng artifact vẫn tốt | Sửa cấu hình hoặc chuyển traffic |
| Dependency bên ngoài lỗi ở mọi phiên bản | Fallback, giảm tải hoặc xử lý dependency |
| Bản cũ có lỗ hổng bảo mật nghiêm trọng | Có thể cần roll-forward thay vì quay về bản cũ |

Quyết định cần dựa trên mức độ ảnh hưởng, thời gian sửa, tương thích dữ liệu và rủi ro bảo mật. Rollback không phải lúc nào cũng là lựa chọn an toàn nhất; phiên bản cũ có thể chứa lỗi hoặc lỗ hổng đã được khắc phục trong bản mới.

## 16. Tự động hóa rollback có điều kiện

Pipeline có thể tự động dừng rollout hoặc rollback khi các tiêu chí đã định bị vi phạm. Các điều kiện thường gồm:

- Error rate vượt ngưỡng trong cửa sổ đủ mẫu.
- p95/p99 latency tăng so với baseline.
- Tỷ lệ nghiệp vụ thành công giảm.
- Replica mới không đạt Available trong deadline.
- CrashLoopBackOff, OOMKilled hoặc readiness failure tăng.
- Queue lag hoặc replication lag vượt ngưỡng.
- Smoke test hoặc synthetic check thất bại.

Một quy trình tự động nên:

1. Xác định release ID và target đang được theo dõi.
2. Kiểm tra tín hiệu có đủ dữ liệu và đúng cửa sổ đánh giá.
3. Dừng tăng rollout hoặc khóa release mới.
4. Kiểm tra điều kiện tương thích và phương án rollback đã phê duyệt.
5. Thực hiện thay phiên bản hoặc đặt route về backend ổn định.
6. Chờ trạng thái hội tụ và xác minh.
7. Gửi notification với nguyên nhân, bằng chứng và kết quả.

Không nên tự động rollback chỉ từ một điểm metric đơn lẻ hoặc một lần probe thất bại nếu hệ thống có nhiễu đã biết. Cần ngưỡng, thời gian duy trì, số mẫu tối thiểu và giới hạn retry. Với thay đổi dữ liệu không thể đảo ngược, pipeline nên dừng và yêu cầu runbook hoặc người có thẩm quyền quyết định.

## 17. Idempotency và chống rollback lặp

Rollback có thể bị gửi nhiều lần do timeout, retry hoặc thao tác thủ công. Nếu mỗi lần chạy tạo một release hoặc thay đổi route theo cách cộng dồn, trạng thái có thể trở nên khó dự đoán.

Thiết kế an toàn:

- Gắn rollback với release intent ID và incident ID.
- Dùng artifact digest ổn định của phiên bản cần khôi phục.
- Đặt trạng thái route mong muốn thay vì cộng/trừ traffic weight.
- Đọc trạng thái thực tế trước khi thực hiện lại.
- Nếu rollback đã hoàn tất, tiếp tục hậu kiểm thay vì lặp side effect.
- Serialize thao tác rollback với deploy hoặc migration khác.
- Ghi lại actor, thời điểm, lý do và trạng thái trước/sau.

Ví dụ, nếu stable đã nhận 100% traffic nhưng pipeline timeout trước khi ghi nhận kết quả, lần chạy sau cần đọc routing và xác minh stable thực sự đang nhận traffic. Không cần chuyển route lần nữa nếu hậu điều kiện đã đạt.

## 18. Quy trình rollback thực tế từ phát hiện đến xác minh

Một runbook tổng quát:

**Giai đoạn 1 – Phát hiện và giới hạn ảnh hưởng**

1. Xác nhận alert và tác động người dùng.
2. Dừng rollout hoặc ngăn traffic tiếp tục tăng vào phiên bản lỗi.
3. Ghi nhận release ID, digest, cấu hình và thời điểm bắt đầu.
4. Xác định lỗi nằm ở artifact, config, data, routing hay dependency.

**Giai đoạn 2 – Chọn phương án**

5. Xác định phiên bản ổn định và bằng chứng vận hành.
6. Kiểm tra schema, message, cache, session và side effect.
7. Chọn thay phiên bản, chuyển traffic hoặc roll-forward.
8. Xác định owner, deadline và điều kiện dừng.

**Giai đoạn 3 – Thực hiện**

9. Khóa các pipeline có thể ghi đè trạng thái phục hồi.
10. Thay artifact hoặc cập nhật route theo release intent mới.
11. Chờ workload và routing hội tụ.
12. Drain hoặc cô lập backend lỗi nếu cần giữ để điều tra.

**Giai đoạn 4 – Xác minh và đóng sự cố**

13. Chạy smoke test và synthetic test.
14. Kiểm tra error rate, latency, replica, queue và database.
15. Xác nhận request mới đi đúng backend và không còn traffic ngoài dự kiến.
16. Đối soát dữ liệu và side effect.
17. Ghi audit, timeline, kết quả và follow-up để sửa nguyên nhân gốc.

## 19. Ví dụ: rollback order API bằng hai cách

Order API vừa được phát hành phiên bản 3.1.0. Sau khi traffic tăng lên 50%, tỷ lệ lỗi tạo đơn và p95 latency vượt ngưỡng. Phiên bản ổn định trước đó là 3.0.4, artifact digest đã được lưu trong release manifest.

**Phương án A – Thay phiên bản:** nếu chỉ có một Deployment active, nhóm dừng rollout, kiểm tra schema vẫn tương thích với 3.0.4, cập nhật Pod template về digest cũ và chờ rolling replacement. Khi replica cũ Ready, nhóm chạy smoke test tạo và truy vấn đơn, kiểm tra queue và xác nhận error rate trở về baseline.

**Phương án B – Chuyển traffic:** nếu Blue vẫn chạy 3.0.4 và Green chạy 3.1.0, nhóm đặt traffic Green về 0% và Blue về 100%. Nhóm kiểm tra route thực tế, connection dài, session và backend health. Green được giữ tách biệt để thu thập log và điều tra.

Trong cả hai trường hợp, nhóm kiểm tra đơn hàng đã tạo trong thời gian 3.1.0 nhận traffic. Nếu database dùng chung và schema tương thích, dữ liệu tiếp tục được xử lý. Nếu có message hoặc thanh toán đã phát sinh, nhóm đối soát theo operation ID và thực hiện compensation nếu cần.

Release chỉ được đánh dấu phục hồi khi người dùng có thể tạo và truy vấn đơn, error rate và latency đạt ngưỡng, traffic đã rời backend lỗi, worker xử lý message bình thường và không có dữ liệu quan trọng bị bỏ sót.

## 20. Kiểm thử trước khi cần rollback thật

Không nên chờ sự cố production đầu tiên mới kiểm tra runbook. Có thể diễn tập trong staging hoặc môi trường thử nghiệm tương đương:

- Triển khai phiên bản mới có lỗi có kiểm soát.
- Thực hiện rollback bằng artifact cũ.
- Thực hiện traffic switch từ Green về Blue.
- Kiểm tra routing propagation và connection draining.
- Tạo dữ liệu bằng phiên bản mới rồi xác minh phiên bản cũ đọc được.
- Làm pipeline timeout sau khi hệ thống đích đã nhận lệnh rollback.
- Chạy lại cùng rollback intent để xác minh idempotency.
- Mô phỏng backend cũ không healthy hoặc thiếu capacity.
- Kiểm tra quy trình roll-forward khi rollback bị chặn vì schema.

Diễn tập cần có phạm vi, dữ liệu và điều kiện dừng rõ ràng. Ghi lại thời gian từ phát hiện đến khôi phục, các bước thủ công và thông tin còn thiếu trong runbook.

## 21. Checklist chọn và thực hiện rollback

Trước và trong quá trình phục hồi, nhóm có thể rà soát:

- [ ] Release ổn định được xác định bằng release ID, source revision và artifact digest.
- [ ] Cấu hình runtime và dependency của phiên bản ổn định được lưu đầy đủ.
- [ ] Đã dừng rollout và ngăn pipeline cũ ghi đè quyết định phục hồi.
- [ ] Đã xác định lỗi thuộc artifact, cấu hình, dữ liệu, routing hay dependency.
- [ ] Phiên bản cũ tương thích với schema, message, cache, session và dữ liệu hiện tại.
- [ ] Nếu chuyển traffic, backend ổn định vẫn healthy và đủ capacity.
- [ ] Route, DNS, proxy, sticky session và kết nối dài đã được xem xét.
- [ ] Nếu thay phiên bản, rollout có readiness, capacity và graceful shutdown phù hợp.
- [ ] Migration và side effect không bị giả định là tự rollback.
- [ ] Có idempotency key hoặc release intent để chống rollback trùng.
- [ ] Có điều kiện dừng, owner và deadline rõ ràng.
- [ ] Smoke test, synthetic test và chỉ số nghiệp vụ đạt sau phục hồi.
- [ ] Traffic thực tế đã rời backend lỗi.
- [ ] Dữ liệu, message và tác động bên ngoài đã được đối soát.
- [ ] Audit trail và timeline ghi lại quyết định, thao tác và kết quả.
- [ ] Runbook đã được cập nhật sau diễn tập hoặc incident.

Rollback bằng thay phiên bản phù hợp khi cần triển khai lại artifact ổn định trong workload hiện tại; rollback bằng chuyển traffic phù hợp khi backend ổn định vẫn tồn tại và có thể nhận tải. Cả hai đều cần kiểm tra tương thích dữ liệu, điều phối traffic, chống thao tác lặp và xác minh theo hành vi người dùng. Khi release intent, artifact, cấu hình và kết quả phục hồi được ghi nhận rõ ràng, nhóm có thể chọn đúng cách xử lý và rút ngắn thời gian đưa dịch vụ về trạng thái ổn định.
