# Quyết định tiếp tục, tạm dừng, hoàn tác hoặc sửa tiếp

Một lần triển khai không kết thúc ngay khi artifact đã được đưa lên môi trường đích. Trong lúc rollout, đội ngũ phải liên tục đánh giá tín hiệu từ ứng dụng, hạ tầng, dữ liệu và người dùng để quyết định có nên mở rộng phát hành, giữ nguyên trạng thái, quay lại phiên bản trước hay đưa ra bản sửa mới. Quyết định đúng thời điểm giúp giới hạn phạm vi ảnh hưởng; quyết định dựa trên tín hiệu thiếu tin cậy có thể làm sự cố lan rộng hoặc khiến dữ liệu khó phục hồi hơn.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, người học tìm hiểu vòng đời triển khai từ artifact, cấu hình và môi trường đích đến health check, điều phối lưu lượng và xác minh sau phát hành. Bài học này tập trung vào bốn hướng quyết định chính trong quá trình đó:

- **Tiếp tục (continue):** kết quả kiểm tra đạt yêu cầu, có đủ bằng chứng để chuyển sang bước rollout tiếp theo.
- **Tạm dừng (pause):** ngừng mở rộng phạm vi hoặc chờ thêm dữ liệu khi tín hiệu chưa rõ, có bất thường hoặc điều kiện vận hành chưa sẵn sàng.
- **Hoàn tác (rollback):** đưa ứng dụng, cấu hình hoặc lưu lượng về trạng thái trước đó đã biết là an toàn, khi trạng thái dữ liệu vẫn tương thích.
- **Sửa tiếp (roll-forward):** phát hành bản sửa mới để khắc phục vấn đề, đặc biệt khi rollback không an toàn hoặc không giải quyết được nguyên nhân.

Đây là các quyết định vận hành có liên hệ với nhau. Tạm dừng thường là hành động đầu tiên để ngăn phạm vi ảnh hưởng tăng lên trong khi đội ngũ xác minh tình hình. Sau đó, quyết định có thể chuyển thành tiếp tục, rollback hoặc roll-forward dựa trên bằng chứng và khả năng phục hồi.

## 1. Vì sao cần decision gate trong quy trình triển khai?

Rollout là quá trình đưa phiên bản mới vào môi trường đích theo một chiến lược và phạm vi xác định. Với rolling update, các instance được thay thế theo từng nhóm; với canary, một phần traffic được chuyển đến phiên bản mới; với blue-green, traffic được chuyển giữa hai môi trường đã chuẩn bị. Mỗi bước đều có thể làm thay đổi trải nghiệm người dùng và tải lên các dependency.

Nếu pipeline chỉ kiểm tra lệnh triển khai đã trả về thành công, nó có thể bỏ qua những vấn đề như:

- Tiến trình chạy nhưng endpoint nghiệp vụ lỗi.
- Pod hoặc instance sẵn sàng nhưng tỷ lệ lỗi của request tăng.
- Latency tăng dần khi cache lạnh hoặc connection pool cạn.
- Database migration thành công về mặt kỹ thuật nhưng làm phiên bản cũ không đọc được schema mới.
- Một dependency bên ngoài bị throttling sau khi traffic tăng.
- Một nhóm người dùng gặp lỗi trong khi metric tổng thể vẫn bình thường.

Decision gate là điểm kiểm tra có tiêu chí rõ ràng trước khi chuyển sang bước tiếp theo. Gate có thể được tự động hóa trong pipeline hoặc yêu cầu người có thẩm quyền đánh giá. Một gate tốt phải trả lời ba câu hỏi: đang quan sát điều gì, ngưỡng nào được xem là đạt, và ai hoặc thành phần nào có quyền quyết định.

### 1.1. Quyết định dựa trên nhiều lớp tín hiệu

Không nên dùng một tín hiệu đơn lẻ để kết luận rollout thành công hoặc thất bại. Cần kết hợp:

| Lớp tín hiệu | Ví dụ | Câu hỏi |
|---|---|---|
| Trạng thái triển khai | Replica sẵn sàng, rollout progress, image pull | Phiên bản mới đã được khởi chạy đúng chưa? |
| Sức khỏe ứng dụng | Readiness, startup, liveness, smoke test | Ứng dụng có khởi động và thực hiện được luồng cơ bản không? |
| SLI/SLO | Error rate, latency p95/p99, availability | Trải nghiệm người dùng có còn trong ngưỡng chấp nhận? |
| Tài nguyên | CPU, memory, throttling, disk, connection pool | Có dấu hiệu quá tải hoặc cạn tài nguyên không? |
| Dependency | Database latency, queue lag, API quota, timeout | Các hệ thống phụ thuộc có chịu được thay đổi không? |
| Dữ liệu | Migration state, constraint, đối soát, lỗi ghi/đọc | Dữ liệu còn nhất quán và tương thích không? |
| Phản hồi người dùng | Support ticket, business event, synthetic journey | Có lỗi nghiệp vụ mà metric kỹ thuật chưa phản ánh không? |

Mỗi lớp có độ trễ và giới hạn quan sát khác nhau. Readiness có thể phản ánh một Pod đã đủ điều kiện nhận traffic, nhưng không chứng minh mọi luồng nghiệp vụ đều đúng. Metric có thể cho thấy lỗi tăng, nhưng cần log và trace để xác định nguyên nhân. Đối soát dữ liệu có thể cần thời gian lâu hơn health check.

### 1.2. Xác định baseline trước khi rollout

Một ngưỡng chỉ có ý nghĩa khi biết điều kiện bình thường. Baseline nên được lấy từ khoảng thời gian đại diện, có xét đến chu kỳ tải, ngày trong tuần, chiến dịch và biến động theo vùng.

Các giá trị thường dùng:

- Error rate theo endpoint hoặc nhóm nghiệp vụ.
- Latency p50, p95 và p99.
- Throughput và tỷ lệ request thành công.
- CPU, memory, throttling và restart count.
- Database connection, query latency và lock wait.
- Queue lag, consumer throughput và tỷ lệ message retry.
- Tỷ lệ giao dịch nghiệp vụ thành công.

Ngưỡng cần xét cả giá trị tuyệt đối lẫn mức thay đổi so với baseline. Ví dụ, error rate tăng từ 0,1% lên 0,3% có thể vẫn thấp hơn một ngưỡng tuyệt đối nhưng là mức tăng gấp ba lần. Ngược lại, một dịch vụ vốn có biến động nhẹ có thể tạo cảnh báo giả nếu chỉ dùng một ngưỡng tương đối.

Không nên đặt một bộ ngưỡng chung cho mọi service. Endpoint đọc, endpoint ghi và luồng thanh toán có đặc tính khác nhau. Hãy chọn SLI và ngưỡng phù hợp với tác động nghiệp vụ.

## 2. Bốn hướng quyết định và khi nào sử dụng

| Quyết định | Khi nào phù hợp | Hành động tức thời | Điều kiện để chuyển bước |
|---|---|---|---|
| Continue | Các gate đạt, không có tín hiệu bất thường đáng kể | Mở rộng rollout theo kế hoạch | Tiếp tục theo dõi ở bước kế tiếp |
| Pause | Dữ liệu chưa đủ, tín hiệu mâu thuẫn hoặc xuất hiện bất thường | Giữ tỷ lệ traffic, dừng bước rollout mới | Xác minh xong và có quyết định được ghi nhận |
| Rollback | Phiên bản mới gây lỗi và trạng thái trước còn tương thích | Chuyển traffic/ứng dụng về phiên bản ổn định | Xác minh dịch vụ và dữ liệu sau rollback |
| Roll-forward | Cần bản sửa, rollback không an toàn hoặc không giải quyết nguyên nhân | Chuẩn bị và phát hành bản sửa có kiểm soát | Kiểm thử, rollout và xác minh bản sửa |

Các hướng này không phải lúc nào cũng loại trừ nhau. Ví dụ, đội ngũ có thể pause rollout, tắt một feature flag để giảm tác động, rồi quyết định roll-forward. Trong trường hợp khác, rollback một service có thể cần phối hợp với việc giữ nguyên schema database hoặc khôi phục cấu hình.

## 3. Khi nào nên tiếp tục rollout?

Continue có nghĩa là bằng chứng hiện tại đủ tốt để mở rộng phạm vi theo kế hoạch. Nó không có nghĩa rủi ro đã bằng không hoặc không cần theo dõi nữa.

### 3.1. Điều kiện thường cần đạt

- Artifact và config revision đúng với release record đã phê duyệt.
- Các instance mới khởi động và đạt readiness trong thời gian dự kiến.
- Smoke test và các luồng nghiệp vụ quan trọng đạt.
- Error rate và latency nằm trong ngưỡng đã định.
- Tài nguyên không có dấu hiệu cạn hoặc tăng bất thường.
- Dependency không bị quá tải, throttling hoặc queue backlog tăng mất kiểm soát.
- Không có lỗi dữ liệu, migration hoặc tương thích phiên bản chưa được giải thích.
- Cửa sổ quan sát đã đủ dài và có số lượng request đủ để đánh giá.

Với canary, nên tăng traffic theo các bước đã định, ví dụ 5%, 20%, 50% rồi 100%, nếu các gate tại từng bước đều đạt. Tỷ lệ và thời gian quan sát phải phù hợp với lưu lượng, rủi ro và khả năng chịu lỗi của dịch vụ.

### 3.2. Không tiếp tục chỉ vì chưa có cảnh báo

Không có cảnh báo không đồng nghĩa với có bằng chứng thành công. Có thể hệ thống giám sát chưa thu thập đúng metric, dashboard đang xem nhầm service, hoặc traffic chưa đủ để bộc lộ lỗi.

Trước khi tiếp tục, hãy xác minh:

- Metric đang theo dõi đúng release, cluster, region và phiên bản mới.
- Cửa sổ quan sát có đủ request và thời gian.
- Synthetic test đang kiểm tra luồng có ý nghĩa.
- Alert rule hoạt động và không bị mute ngoài dự kiến.
- Log/trace có thể truy xuất nếu một tín hiệu bất thường xuất hiện.

Nếu lưu lượng thấp, có thể cần synthetic traffic hoặc một bài kiểm thử chủ động để bổ sung bằng chứng. Không nên tự động mở rộng chỉ dựa vào việc dashboard chưa hiển thị lỗi.

### 3.3. Continue là một quyết định có thời hạn

Quyết định tiếp tục nên áp dụng cho một bước cụ thể, một tỷ lệ traffic và một cửa sổ quan sát. Ví dụ: “Cho phép tăng canary từ 5% lên 20% trong 15 phút, tiếp tục theo dõi error rate và latency p95.” Nếu điều kiện thay đổi, gate tiếp theo phải đánh giá lại.

## 4. Khi nào nên tạm dừng?

Pause là hành động kiểm soát rủi ro khi đội ngũ chưa đủ cơ sở để tiếp tục. Nó ngăn rollout mở rộng trong lúc thu thập thêm thông tin. Pause không nhất thiết có nghĩa phiên bản mới đã gây lỗi; nó có thể phản ánh sự không chắc chắn hoặc điều kiện môi trường không phù hợp.

### 4.1. Những tình huống nên pause

- Metric tăng bất thường nhưng chưa rõ có liên quan đến release hay không.
- Error rate và latency cho tín hiệu trái ngược.
- Số request quan sát quá ít để kết luận.
- Một dependency có sự cố đồng thời với rollout.
- Health check thất bại không ổn định hoặc kết quả test không lặp lại.
- Một phần replica mới chưa sẵn sàng, nhưng phần còn lại vẫn hoạt động.
- Hệ thống quan sát mất dữ liệu hoặc alert không hoạt động.
- Có thay đổi khẩn cấp khác đang diễn ra trên cùng service hoặc database.
- Người phê duyệt, cửa sổ bảo trì hoặc điều kiện vận hành không còn hiệu lực.

### 4.2. Pause cần có hành động cụ thể

Khi pause, đội ngũ nên:

1. Dừng tăng tỷ lệ traffic hoặc tạo thêm instance mới.
2. Giữ trạng thái hiện tại đủ ổn định để điều tra.
3. Ghi lại release ID, deployment ID, thời điểm và tỷ lệ traffic.
4. Thu thập metric, log, trace, event và trạng thái dependency.
5. Xác định phạm vi người dùng hoặc request bị ảnh hưởng.
6. Đặt người chịu trách nhiệm và thời hạn đánh giá lại.
7. Xác định tiêu chí để tiếp tục, rollback hoặc roll-forward.

Không nên để rollout ở trạng thái pause vô thời hạn. Cần một mốc đánh giá lại và một người chịu trách nhiệm ra quyết định. Nếu sự cố đang ảnh hưởng người dùng, pause rollout có thể chưa đủ; cần biện pháp giảm tác động như chuyển traffic, tắt feature flag hoặc cô lập instance lỗi.

### 4.3. Phân biệt pause với cancel

Pause thường giữ trạng thái triển khai hiện tại để điều tra và có thể tiếp tục sau đó. Cancel hoặc abort kết thúc một lần rollout đang chạy. Tùy nền tảng, cancel có thể để lại một phần instance mới hoặc trạng thái hỗn hợp; do đó, sau khi abort vẫn phải kiểm tra trạng thái thực tế trước khi chạy lại.

Không nên giả định nút “cancel deployment” tự động khôi phục toàn bộ phiên bản trước. Cần hiểu hành vi của công cụ và có bước xác minh sau khi dừng.

## 5. Khi nào nên rollback?

Rollback đưa ứng dụng hoặc cấu hình về một trạng thái trước đó đã biết là hoạt động tốt. Đây thường là lựa chọn phù hợp khi bản phát hành mới gây suy giảm rõ ràng và phiên bản trước vẫn tương thích với dữ liệu, hạ tầng và dependency hiện tại.

### 5.1. Tín hiệu có thể kích hoạt rollback

- Error rate vượt ngưỡng trong cửa sổ xác định.
- Latency p95/p99 tăng đáng kể và ảnh hưởng SLO.
- Luồng nghiệp vụ quan trọng thất bại, ví dụ đăng nhập hoặc thanh toán.
- Crash/restart liên tục hoặc nhiều instance không đạt readiness.
- Một thay đổi cấu hình gây lỗi kết nối hoặc hành vi sai.
- Bản phát hành gây tải bất thường lên database, queue hoặc dependency.
- Có dấu hiệu dữ liệu bị ghi sai hoặc không thể đọc theo hợp đồng hiện tại.
- Security control hoặc policy quan trọng bị vô hiệu hóa ngoài dự kiến.

Không phải mọi cảnh báo đều cần rollback. Trước khi quyết định, cần xác định phạm vi tác động, mức độ nghiêm trọng, khả năng khắc phục nhanh và rủi ro của việc quay lại phiên bản cũ.

### 5.2. Kiểm tra khả năng rollback trước khi thực hiện

Rollback ứng dụng chỉ an toàn khi các thành phần liên quan còn tương thích. Cần kiểm tra:

- Phiên bản cũ có đọc được schema database hiện tại không?
- Message mới trong queue có tương thích với consumer cũ không?
- Cache hoặc session có chứa dữ liệu theo định dạng mới không?
- Cấu hình và secret cũ còn hợp lệ không?
- Hạ tầng hoặc API dependency có bị thay đổi theo cách phiên bản cũ không hỗ trợ không?
- Migration đã chạy có thể đảo ngược an toàn không?
- Có giao dịch hoặc dữ liệu mới được ghi trong khoảng thời gian rollout không?

Nếu chưa rõ câu trả lời, không nên thực hiện rollback một cách mù quáng. Có thể cần pause, cô lập chức năng bị lỗi hoặc chọn roll-forward.

### 5.3. Rollback ứng dụng, cấu hình và dữ liệu là các việc khác nhau

Một lệnh rollback workload thường chỉ thay đổi phiên bản ứng dụng hoặc manifest. Nó không tự động:

- Hoàn tác database migration.
- Khôi phục các bản ghi đã bị cập nhật hoặc xóa.
- Thu hồi message đã phát ra ngoài.
- Đảo ngược giao dịch với hệ thống đối tác.
- Khôi phục secret đã bị xoay vòng.
- Hoàn tác thay đổi hạ tầng hoặc DNS.

Kế hoạch phục hồi cần phân biệt từng lớp. Đôi khi rollback ứng dụng nhưng giữ schema mới là phương án an toàn, nếu schema được thiết kế tương thích ngược. Với migration phá hủy, khôi phục database có thể làm mất các giao dịch mới; khi đó cần cân nhắc roll-forward hoặc phục hồi dữ liệu có đối soát.

### 5.4. Các bước rollback có kiểm soát

1. **Giới hạn ảnh hưởng:** dừng rollout và giữ hoặc giảm traffic đến phiên bản lỗi.
2. **Chọn release ổn định:** xác định artifact digest và config revision trước đó từ release record.
3. **Xác minh tương thích:** kiểm tra schema, message, cache, secret và dependency.
4. **Thực hiện chuyển đổi:** rollback workload, config hoặc traffic theo runbook đã chuẩn bị.
5. **Theo dõi hội tụ:** xác minh instance cũ sẵn sàng và không còn rollout dở dang.
6. **Kiểm tra nghiệp vụ:** chạy smoke test và kiểm tra các luồng quan trọng.
7. **Đối soát dữ liệu:** xác nhận không có ghi sai, mất bản ghi hoặc giao dịch trùng.
8. **Ghi nhận kết quả:** lưu thời điểm, actor, release cũ, nguyên nhân và kết quả phục hồi.

Rollback chỉ được xem là hoàn tất khi dịch vụ và dữ liệu đã được xác minh, không phải khi lệnh đổi image kết thúc thành công.

## 6. Khi nào nên roll-forward?

Roll-forward là đưa ra bản phát hành mới để sửa lỗi và tiếp tục tiến về trạng thái mong muốn. Đây là lựa chọn phù hợp khi:

- Rollback không tương thích với schema hoặc dữ liệu hiện tại.
- Migration đã thay đổi dữ liệu theo cách không thể đảo ngược an toàn.
- Phiên bản cũ có lỗ hổng hoặc lỗi nghiêm trọng khác.
- Cấu hình, protocol hoặc dependency đã thay đổi và phiên bản cũ không còn hoạt động.
- Nguyên nhân có thể được sửa nhỏ và kiểm thử nhanh hơn việc phục hồi toàn bộ trạng thái trước.
- Rollback có thể làm mất giao dịch hoặc làm tăng thời gian gián đoạn.

### 6.1. Roll-forward không có nghĩa sửa trực tiếp trên production

Một bản sửa cần được tạo và xác minh qua quy trình có kiểm soát:

1. Khoanh vùng nguyên nhân hoặc tạo biện pháp giảm thiểu có thể kiểm chứng.
2. Sửa mã nguồn, cấu hình hoặc migration trong thay đổi có version.
3. Chạy các kiểm tra liên quan đến lỗi và regression.
4. Tạo artifact mới, digest mới và provenance mới.
5. Đánh giá tương thích với trạng thái dữ liệu hiện tại.
6. Triển khai phạm vi nhỏ hoặc môi trường phù hợp.
7. Theo dõi metric gate và xác minh nghiệp vụ.
8. Chỉ mở rộng sau khi bằng chứng đạt yêu cầu.

Nếu cần thay đổi khẩn cấp, vẫn phải ghi lại chính xác những gì được thay đổi, ai thực hiện và cách đưa thay đổi đó trở lại quy trình quản lý chuẩn.

### 6.2. Roll-forward với thay đổi dữ liệu

Khi schema đã được mở rộng, bản sửa có thể được thiết kế để hỗ trợ cả schema hiện tại và dữ liệu đã chuyển đổi. Nếu dữ liệu sai, có thể cần một migration bù (compensating migration) hoặc job sửa dữ liệu có kiểm soát.

Một migration bù cần:

- Xác định rõ tập bản ghi cần sửa.
- Có điều kiện chạy và checkpoint.
- Có khả năng chạy lại an toàn hoặc có cách phát hiện phần đã xử lý.
- Ghi số lượng bản ghi trước/sau và kết quả đối soát.
- Có giới hạn batch và cách dừng khi phát hiện bất thường.
- Có backup hoặc phương án khôi phục phù hợp.

Không nên chạy một câu lệnh cập nhật diện rộng trong production chỉ dựa trên giả định. Trước hết cần thử trên bản sao dữ liệu phù hợp, xác định số bản ghi dự kiến và chuẩn bị cách kiểm tra kết quả.

## 7. So sánh rollback và roll-forward

| Tiêu chí | Rollback | Roll-forward |
|---|---|---|
| Mục tiêu | Quay về bản đã biết là ổn định | Sửa lỗi bằng bản phát hành mới |
| Artifact | Dùng lại digest trước | Tạo artifact và digest mới |
| Cấu hình | Khôi phục revision trước nếu cần | Tạo revision sửa lỗi |
| Dữ liệu | Phải tương thích với phiên bản cũ hoặc có kế hoạch phục hồi riêng | Có thể cần migration bù hoặc sửa dữ liệu |
| Thời gian | Có thể nhanh nếu runbook sẵn sàng | Phụ thuộc thời gian sửa, build, test và rollout |
| Rủi ro | Phiên bản cũ không tương thích hoặc mất dữ liệu mới | Bản sửa tiếp tục gây lỗi hoặc chưa được kiểm thử đủ |
| Bằng chứng | Release record cũ, digest/config revision và kiểm tra tương thích | Provenance, test report, digest mới và quyết định phê duyệt |
| Khi phù hợp | Có đường quay lại an toàn, nguyên nhân nằm trong thay đổi mới | Trạng thái hiện tại không thể quay lại an toàn hoặc cần sửa tiếp |

Không có lựa chọn nào luôn tốt hơn. Quyết định cần xét tác động người dùng, tính tương thích, khả năng mất dữ liệu, thời gian phục hồi và độ tin cậy của bản sửa.

## 8. Thiết kế decision gate cho canary rollout

Canary giúp giới hạn số người dùng hoặc request tiếp xúc với phiên bản mới trước khi mở rộng. Tuy nhiên, canary chỉ hữu ích khi mỗi bước có tiêu chí đánh giá và hành động rõ ràng.

### 8.1. Ví dụ các giai đoạn

| Giai đoạn | Phạm vi | Kiểm tra chính | Quyết định nếu đạt |
|---|---|---|---|
| Preflight | Chưa chuyển traffic | Artifact, config, capacity, dependency, migration readiness | Bắt đầu canary |
| Canary 5% | Một phần nhỏ request | Readiness, smoke test, error rate, latency | Tăng lên 20% |
| Canary 20% | Phạm vi rộng hơn | SLI theo endpoint, tài nguyên, DB và queue | Tăng lên 50% |
| Canary 50% | Gần một nửa traffic | SLO, business success, dependency saturation | Tăng lên 100% |
| 100% | Toàn bộ traffic | Theo dõi sau phát hành, dữ liệu và lỗi muộn | Hoàn tất release |

Tỷ lệ traffic và thời gian quan sát trong bảng chỉ là ví dụ. Với dịch vụ ít request, có thể cần cửa sổ dài hơn hoặc synthetic traffic. Với dịch vụ có tác động cao, cần giới hạn canary chặt hơn và thêm phê duyệt thủ công.

### 8.2. Cây quyết định trong rollout

~~~mermaid
flowchart TD
    A["Bắt đầu một bước rollout"] --> B["Thu thập health, SLI, dependency và data signals"]
    B --> C{"Có tín hiệu nghiêm trọng?"}
    C -->|Không| D{"Đủ thời gian và số mẫu?"}
    D -->|Có| E{"Tất cả gate đạt?"}
    E -->|Có| F["Continue: tăng phạm vi theo kế hoạch"]
    E -->|Không| G["Pause: giữ phạm vi hiện tại"]
    D -->|Không| G
    C -->|Có| H["Pause và giới hạn tác động"]
    G --> I["Điều tra và đánh giá tương thích"]
    H --> I
    I --> J{"Rollback an toàn?"}
    J -->|Có| K["Rollback theo runbook"]
    J -->|Không| L["Chuẩn bị roll-forward hoặc giảm thiểu"]
    K --> M["Xác minh dịch vụ và dữ liệu"]
    L --> N["Build, test và triển khai bản sửa"]
    N --> M
    M --> O["Ghi nhận quyết định và kết quả"]
~~~

### 8.3. Ví dụ policy gate dạng khai báo

Ví dụ dưới đây mô tả ý tưởng về tiêu chí rollout, không phải schema của một công cụ cụ thể:

~~~yaml
rollout:
  service: order-api
  observation:
    minimum_duration: 10m
    minimum_requests: 500
  gates:
    error_rate:
      max_percent: 1.0
      compare_with_baseline: true
    latency_p95:
      max_ms: 500
    readiness:
      minimum_ready_percent: 100
    business_success:
      minimum_percent: 99.5
  actions:
    gate_passed: continue
    insufficient_samples: pause
    metric_unavailable: pause
    critical_regression: pause_and_assess_recovery
~~~

Ngưỡng trong ví dụ chỉ để minh họa. Khi triển khai thật, cần xác định cách tính error rate, cách loại bỏ request nội bộ, cửa sổ đo, số mẫu tối thiểu, nguồn baseline và cách xử lý traffic không đồng đều.

## 9. Những tình huống dễ đưa đến quyết định sai

### 9.1. Metric tổng thể che giấu lỗi theo nhóm

Giả sử 95% request đọc thành công nhưng endpoint thanh toán lỗi với một nhóm người dùng. Error rate tổng thể có thể vẫn thấp. Cần chia metric theo endpoint, region, tenant, loại thiết bị hoặc nhóm nghiệp vụ khi có ý nghĩa và bảo vệ quyền riêng tư.

### 9.2. Cửa sổ quan sát quá ngắn

Một số lỗi chỉ xuất hiện khi cache lạnh, batch chạy hoặc traffic tăng theo giờ. Nếu chỉ quan sát vài phút, đội ngũ có thể continue quá sớm. Cần chọn cửa sổ theo chu kỳ tải và cơ chế vận hành.

### 9.3. Cảnh báo nhiễu dẫn đến rollback không cần thiết

Một lỗi mạng ngắn hạn hoặc dependency ngoài bị gián đoạn có thể trùng với rollout. Cần pause, so sánh với baseline và xác định phạm vi trước khi quy nguyên nhân cho bản phát hành. Tuy nhiên, nếu tác động đang nghiêm trọng, ưu tiên giới hạn ảnh hưởng trong lúc điều tra.

### 9.4. Health check xanh nhưng nghiệp vụ sai

Endpoint readiness có thể trả thành công trong khi ứng dụng tính sai giá, ghi nhầm trạng thái hoặc không gửi event. Cần có business metric, smoke test và đối soát dữ liệu cho các luồng quan trọng.

### 9.5. Rollback làm vấn đề dữ liệu nặng hơn

Nếu bản mới đã ghi schema hoặc event mà bản cũ không hiểu, rollback có thể làm lỗi lan rộng. Cần thiết kế tương thích ngược, expand-contract và kiểm thử phục hồi trước khi release.

### 9.6. Tiếp tục rollout vì áp lực tiến độ

Thời hạn phát hành không làm giảm rủi ro kỹ thuật. Nếu gate chưa đủ dữ liệu hoặc hệ thống quan sát không hoạt động, pause là quyết định có căn cứ. Mọi ngoại lệ cần có người chịu trách nhiệm, phạm vi và thời hạn.

## 10. Ghi nhận quyết định và tạo audit trail

Mỗi quyết định quan trọng cần được ghi lại để đội ngũ hiểu điều gì đã xảy ra và vì sao. Bản ghi nên bao gồm:

- Release ID và deployment ID.
- Service, môi trường, region và phiên bản.
- Artifact digest và config revision.
- Giai đoạn rollout và tỷ lệ traffic.
- Metric, log, trace hoặc business signal được dùng làm căn cứ.
- Thời điểm bắt đầu/kết thúc cửa sổ quan sát.
- Quyết định: continue, pause, rollback hoặc roll-forward.
- Người hoặc hệ thống ra quyết định.
- Lý do, phạm vi tác động và ngoại lệ đã duyệt.
- Hành động thực hiện và kết quả xác minh.
- Liên kết đến incident, change request hoặc follow-up task.

Ví dụ một decision record:

~~~json
{
  "release_id": "order-api-3.2.0-prod",
  "deployment_id": "deploy-10482",
  "environment": "production",
  "stage": "canary-20-percent",
  "artifact_digest": "sha256:4a12...bc90",
  "decision": "pause",
  "observed_at": "2026-12-02T09:20:00Z",
  "signals": {
    "error_rate_percent": 2.4,
    "baseline_error_rate_percent": 0.3,
    "latency_p95_ms": 720,
    "business_success_percent": 97.8
  },
  "reason": "Error rate and business success exceeded release thresholds",
  "actor": "release-controller",
  "next_action": "assess_rollback_compatibility"
}
~~~

Các giá trị là ví dụ minh họa. Log quyết định không nên chứa secret, token hoặc dữ liệu cá nhân không cần thiết. Quyền sửa/xóa audit record cần được giới hạn và theo dõi.

## 11. Phân vai và quyền quyết định

Quy trình triển khai cần xác định ai được tự động hóa quyết định nào và khi nào cần con người tham gia.

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| CI/CD pipeline | Chạy preflight, thu thập metric gate, dừng rollout khi điều kiện thất bại |
| Release controller | Điều phối các bước rollout và ghi trạng thái quyết định |
| Service owner | Xác định SLI, ngưỡng, rủi ro nghiệp vụ và tiêu chí phục hồi |
| On-call/SRE | Đánh giá tác động, giới hạn sự cố và điều phối phục hồi |
| Database/data owner | Đánh giá migration, tính nhất quán và phương án phục hồi dữ liệu |
| Security/approver | Đánh giá ngoại lệ, rủi ro bảo mật và phê duyệt theo chính sách |

Không phải quyết định nào cũng cần hội đồng hoặc phê duyệt thủ công. Các điều kiện rõ ràng, có thể đo lường và đã được kiểm chứng có thể tự động hóa. Những trường hợp có nguy cơ mất dữ liệu, tác động tài chính hoặc không thể đảo ngược nên có cơ chế escalation phù hợp.

## 12. Ví dụ thực tế: lỗi tăng sau khi mở canary

Giả sử dịch vụ **order-api** phát hành phiên bản **3.2.0**. Pipeline triển khai 5% traffic và các health check ban đầu đều đạt. Khi tăng lên 20%, error rate tăng từ 0,3% lên 2,4%, latency p95 tăng từ 280 ms lên 720 ms và tỷ lệ hoàn tất đơn hàng giảm.

Đội vận hành thực hiện:

1. Pause rollout ở mức 20%, không tăng thêm traffic.
2. Kiểm tra metric theo endpoint và trace để xác định lỗi tập trung ở bước ghi đơn hàng.
3. Đối chiếu deployment event và phát hiện phiên bản mới thêm một trường trạng thái trong event được gửi đến consumer.
4. Kiểm tra message queue: consumer phiên bản cũ không xử lý được event mới và đưa nhiều message vào retry.
5. Đánh giá rollback: database schema vẫn tương thích với phiên bản cũ, nhưng event mới đã phát ra và còn nằm trong queue.
6. Chọn phương án giảm thiểu: giữ rollout ở trạng thái dừng, triển khai consumer tương thích để xử lý event mới, kiểm tra backlog và đối soát đơn hàng.
7. Sau khi consumer ổn định, quyết định roll-forward cho producer với bản sửa tương thích ngược, chạy contract test và canary lại.
8. Xác minh error rate, latency, queue lag và tỷ lệ hoàn tất đơn hàng trở lại baseline; lưu decision record và incident timeline.

Trong tình huống này, rollback producer ngay lập tức có thể không giải quyết được message đã phát ra. Việc kiểm tra tương thích giữa producer và consumer giúp chọn cách phục hồi an toàn hơn.

## 13. Checklist ra quyết định trong rollout

### Trước khi bắt đầu

- [ ] Đã xác định SLI/SLO và baseline cho service.
- [ ] Ngưỡng continue, pause và điều kiện kích hoạt phục hồi đã được thống nhất.
- [ ] Có số mẫu tối thiểu và cửa sổ quan sát phù hợp.
- [ ] Metric, log, trace và business signal đang thu thập đúng service/version.
- [ ] Có release record với artifact digest và config revision.
- [ ] Đã xác minh rollback/roll-forward có tương thích với schema và dependency.
- [ ] Có người chịu trách nhiệm và kênh escalation.

### Trong rollout

- [ ] Theo dõi trạng thái triển khai và readiness.
- [ ] Theo dõi error rate, latency, throughput và tài nguyên.
- [ ] Theo dõi dependency, queue lag và dữ liệu nghiệp vụ.
- [ ] Chỉ tăng traffic khi gate đạt và đủ mẫu.
- [ ] Pause khi metric không khả dụng, mâu thuẫn hoặc chưa đủ bằng chứng.
- [ ] Ghi lại quyết định và tỷ lệ traffic tại từng bước.

### Khi có bất thường

- [ ] Dừng mở rộng phạm vi ảnh hưởng.
- [ ] Xác định nhóm người dùng, endpoint và dependency bị ảnh hưởng.
- [ ] Lưu log, trace, event và release metadata.
- [ ] Kiểm tra khả năng rollback và tác động đến dữ liệu.
- [ ] Chọn rollback, roll-forward hoặc biện pháp giảm thiểu có căn cứ.
- [ ] Xác minh dịch vụ và dữ liệu sau hành động.
- [ ] Ghi lại nguyên nhân đã xác minh, quyết định và follow-up.

### Sau khi hoàn tất

- [ ] Phiên bản và config thực tế khớp release record.
- [ ] Các SLI trở lại ngưỡng chấp nhận.
- [ ] Luồng nghiệp vụ quan trọng hoạt động đúng.
- [ ] Queue, database và dữ liệu được đối soát.
- [ ] Không còn rollout hoặc migration dở dang.
- [ ] Decision record và incident record có thể truy xuất.
- [ ] Các ngưỡng, test hoặc runbook cần cải thiện đã có owner.

## 14. Đo lường chất lượng quyết định rollout

Có thể đánh giá quy trình bằng một số chỉ số:

- **Decision latency:** thời gian từ khi xuất hiện tín hiệu bất thường đến khi có quyết định pause hoặc phục hồi.
- **Time to restore service:** thời gian từ lúc phát hiện sự cố đến khi dịch vụ trở lại trạng thái chấp nhận được.
- **False rollback rate:** tỷ lệ rollback được kích hoạt do tín hiệu nhiễu hoặc điều kiện chưa đủ.
- **Rollout escape rate:** tỷ lệ lỗi vượt qua các gate và chỉ được phát hiện sau khi mở rộng hoặc hoàn tất phát hành.
- **Rollback/roll-forward success rate:** tỷ lệ hành động phục hồi hoàn tất và đạt xác minh.
- **Evidence completeness:** tỷ lệ quyết định có đủ release ID, digest, metric và lý do.
- **Pause resolution time:** thời gian từ lúc pause đến khi có quyết định tiếp theo.

Không nên tối ưu tốc độ ra quyết định bằng cách giảm thời gian quan sát đến mức thiếu mẫu, hoặc giảm số lần pause bằng cách nới lỏng ngưỡng. Chỉ số cần được xem cùng mức độ nghiêm trọng của sự cố, đặc điểm tải và yêu cầu nghiệp vụ.

## 15. Kết luận

Quyết định tiếp tục, tạm dừng, rollback hay roll-forward phải dựa trên bằng chứng từ trạng thái triển khai, sức khỏe ứng dụng, SLI/SLO, dependency và dữ liệu. Continue chỉ phù hợp khi gate đạt và có đủ mẫu; pause giúp giới hạn phạm vi khi tín hiệu chưa rõ; rollback phù hợp khi trạng thái trước còn tương thích; roll-forward cần thiết khi phải sửa lỗi hoặc quay lại không an toàn.

Mỗi quyết định cần gắn với một giai đoạn rollout, cửa sổ quan sát, người chịu trách nhiệm và tiêu chí xác minh sau hành động. Khi quy trình có decision gate rõ ràng, audit trail đầy đủ và kế hoạch phục hồi đã được kiểm chứng, đội ngũ có thể điều chỉnh rollout theo tình hình thực tế và giảm nguy cơ một thay đổi lỗi ảnh hưởng rộng đến người dùng.
