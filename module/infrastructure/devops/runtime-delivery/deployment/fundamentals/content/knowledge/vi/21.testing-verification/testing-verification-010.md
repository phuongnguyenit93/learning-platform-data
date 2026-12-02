# Kiểm thử và xác minh

## Giới hạn của môi trường thử nghiệm và của một lần kiểm tra thành công

Một bài kiểm thử thành công chỉ chứng minh rằng một điều kiện cụ thể đã được kiểm tra và đạt trong một lần chạy, với dữ liệu, cấu hình, tải và môi trường tại thời điểm đó. Nó không chứng minh ứng dụng sẽ hoạt động đúng trong mọi môi trường, với mọi người dùng hoặc trong suốt thời gian vận hành.

Môi trường thử nghiệm luôn là mô hình gần đúng của production. Nó có thể khác về kích thước dữ liệu, số lượng replica, quyền truy cập, network path, dependency, traffic, hành vi người dùng hoặc chu kỳ thời gian. Ngay cả staging được dựng từ cùng manifest cũng có thể không tái hiện được một lỗi chỉ xuất hiện khi production chịu tải cao, khi một zone mất kết nối hoặc khi một credential hết hạn.

Vì vậy, cần hiểu phạm vi mà mỗi kết quả kiểm thử thực sự bao phủ. Nhóm phải kết hợp nhiều môi trường, nhiều loại bằng chứng và nhiều lần quan sát theo mức rủi ro. Mục tiêu là xây dựng độ tin cậy từ các kiểm tra bổ sung cho nhau, không dựa vào một dấu PASS đơn lẻ.

### 1. Một lần PASS chứng minh điều gì?

Giả sử một smoke test gọi endpoint `GET /health` và nhận HTTP 200. Kết quả đó chỉ cho biết endpoint đã trả về mã trạng thái mong đợi tại thời điểm kiểm tra. Nó chưa chứng minh:

- Người dùng có thể đăng nhập và hoàn tất giao dịch.
- Database ghi dữ liệu đúng và không bị duplicate.
- Mọi replica đều khỏe.
- Tất cả region đều có routing đúng.
- Request có tải thực tế vẫn nằm trong SLO.
- Phiên bản cũ và mới tương thích khi cùng chạy.
- Ứng dụng sẽ tiếp tục hoạt động sau khi cache hết hạn hoặc token được refresh.
- Các trường hợp lỗi, timeout, retry và failover được xử lý đúng.

Một lần test thành công có phạm vi hẹp: một test case, một tập dữ liệu, một môi trường, một thời điểm và một kết quả quan sát. Muốn mở rộng kết luận, phải có thêm bằng chứng phù hợp.

| Kết quả quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Unit test pass | Logic trong phạm vi test case đạt | Tích hợp production và cấu hình thật hoạt động |
| Integration test pass | Các thành phần trong môi trường test tương tác đúng | Dependency production có cùng hành vi và capacity |
| Staging smoke test pass | Luồng cơ bản hoạt động trong staging | Production có cùng dữ liệu, quyền, network và traffic |
| Một replica Ready | Replica đó đạt readiness tại thời điểm kiểm tra | Tất cả replica hoặc toàn bộ service đều khỏe |
| Một synthetic transaction pass | Giao dịch mô phỏng cụ thể hoàn tất | Mọi loại giao dịch và người dùng đều thành công |
| Canary ổn định trong vài phút | Chưa thấy vấn đề vượt ngưỡng trong cửa sổ đó | Không có lỗi hiếm hoặc lỗi dài hạn |

Khi báo cáo, nên nói rõ “test X đạt trên artifact Y trong môi trường Z với N mẫu trong cửa sổ T” thay vì rút gọn thành “release an toàn”.

### 2. Môi trường thử nghiệm là mô hình, không phải production thu nhỏ hoàn hảo

Mỗi môi trường có mục tiêu và giới hạn khác nhau:

| Môi trường | Mục tiêu chính | Giới hạn thường gặp |
|---|---|---|
| Local/developer | Feedback nhanh, kiểm tra logic và debug | Dependency giả lập, dữ liệu nhỏ, cấu hình cá nhân |
| Unit/component test | Cô lập logic và thành phần | Không tái hiện đầy đủ network, IAM, database engine hoặc runtime production |
| Integration test | Kiểm tra tương tác giữa một số thành phần | Topology, tải và dữ liệu thường nhỏ hơn thực tế |
| Ephemeral environment | Kiểm tra một thay đổi trong môi trường tạm thời | Tuổi thọ ngắn, dữ liệu được seed, dependency có thể dùng chung |
| Staging/pre-production | Kiểm tra gần production và rehearsal rollout | Có thể khác capacity, dữ liệu, quyền, region và traffic |
| Production | Xác minh hành vi thật với cấu hình và workload thật | Kiểm tra có thể ảnh hưởng người dùng, dữ liệu và hệ thống đang chạy |

Không có một môi trường duy nhất phù hợp cho mọi loại kiểm tra. Local test hữu ích để tìm lỗi logic nhanh; staging hữu ích để kiểm tra tích hợp và quy trình rollout; production verification cần xác minh những thuộc tính chỉ tồn tại trong môi trường thật.

### 3. Fidelity và parity: giống nhau ở những khía cạnh nào?

**Environment fidelity** là mức độ môi trường thử nghiệm tái hiện các đặc điểm quan trọng của môi trường đích. **Environment parity** thường nói đến mức độ nhất quán giữa các môi trường về phiên bản, cấu hình và cách triển khai.

Không nhất thiết staging phải giống production ở mọi chi tiết. Dữ liệu thật có thể không được sao chép vì quyền riêng tư; capacity có thể nhỏ hơn để tiết kiệm chi phí. Điều cần làm là xác định những chiều nào phải giống, chiều nào được phép khác và khác biệt đó làm giảm độ tin cậy của kiểm tra ra sao.

Các chiều cần xem xét:

- Runtime, hệ điều hành, kiến trúc CPU và phiên bản thư viện.
- Container image, entrypoint, user, filesystem và security context.
- Orchestrator, controller, admission policy và cách rollout.
- Database engine/version, schema, index, collation và transaction isolation.
- Broker, cache, search engine và phiên bản dịch vụ phụ thuộc.
- DNS, routing, TLS, proxy, firewall và network segmentation.
- IAM, workload identity, service account, secret provider và policy.
- Replica count, CPU/memory quota, autoscaling và giới hạn kết nối.
- Log, metric, trace, alert và health check.
- Dữ liệu, request mix, tenant distribution và hành vi client.

Một staging có cùng image nhưng dùng database giả lập không thể xác minh đầy đủ transaction, lock hoặc query plan của database production. Ngược lại, một staging có cùng database engine nhưng dữ liệu quá nhỏ cũng có thể bỏ sót vấn đề index hoặc query chậm khi bảng lớn.

### 4. Các khác biệt thường làm test environment kém đại diện

**Kích thước và phân bố dữ liệu.** Test database chỉ có vài nghìn bản ghi có thể không bộc lộ query scan, lock contention, index bloat hoặc migration kéo dài trên bảng production lớn. Dữ liệu production còn có phân bố lệch, giá trị null, bản ghi cũ và ngoại lệ nghiệp vụ mà fixture thường bỏ qua.

**Topology và quy mô.** Staging có một replica trong khi production có nhiều zone, nhiều node và nhiều gateway. Lỗi race condition, load balancing, failover hoặc đồng bộ giữa replica có thể chỉ xuất hiện khi hệ thống phân tán.

**Quyền và danh tính.** Developer có quyền rộng trong staging nhưng workload production dùng IAM role giới hạn. Một request thành công trong staging không chứng minh production identity có thể đọc đúng secret hoặc gọi đúng API.

**Network path.** DNS, proxy, NAT, firewall, service mesh, TLS termination và route có thể khác. Một dependency reachable từ runner CI có thể không reachable từ Pod production.

**Tải và hành vi người dùng.** Staging thường có ít request, ít kết nối dài và request mix đơn giản. Production có burst, tenant nóng, payload lớn, client cũ và retry đồng thời.

**Dependency và dữ liệu bên ngoài.** Sandbox của payment provider, email service hoặc identity provider có thể có rate limit, latency và semantics khác môi trường thật.

**Thời gian và trạng thái tích lũy.** Test ngắn không tái hiện token hết hạn, certificate renewal, cron theo ngày, batch cuối tháng, cache eviction hoặc memory leak kéo dài.

### 5. Dữ liệu thử nghiệm: đủ thực tế nhưng phải an toàn

Dữ liệu test ảnh hưởng trực tiếp đến chất lượng kết quả. Fixture đơn giản dễ kiểm soát nhưng có thể bỏ sót đặc điểm production. Dữ liệu sao chép từ production có tính đại diện cao hơn nhưng mang theo rủi ro quyền riêng tư, bảo mật và tuân thủ.

Các cách tạo dữ liệu:

| Cách | Ưu điểm | Giới hạn và kiểm soát |
|---|---|---|
| Synthetic data | Có thể tạo nhiều trường hợp, tái lập và không dùng dữ liệu cá nhân thật | Cần mô phỏng đúng phân bố, quan hệ và trường hợp hiếm |
| Masked production data | Giữ được cấu trúc và phân bố thực tế hơn | Masking phải chống tái nhận diện; vẫn cần kiểm soát truy cập |
| Anonymized/aggregated data | Hữu ích cho phân tích phân bố | Có thể mất quan hệ hoặc chi tiết cần để tái hiện lỗi |
| Fixture thủ công | Nhỏ, dễ đọc và phù hợp test logic | Dễ thiếu trường hợp biên và lệch dữ liệu thực |
| Snapshot chuyên dụng | Có thể tái hiện trạng thái tại thời điểm xảy ra lỗi | Cần kiểm soát retention, quyền truy cập và dữ liệu nhạy cảm |

Không nên đưa dữ liệu cá nhân hoặc credential production vào staging chỉ để tăng độ giống. Hãy dùng synthetic data có phân bố gần thực tế, hoặc dữ liệu đã được xử lý theo chính sách bảo vệ dữ liệu. Việc masking cần xem xét các trường có thể kết hợp để nhận diện lại, không chỉ thay tên và email.

Một bộ dữ liệu có tính đại diện nên bao gồm:

- Giá trị phổ biến và phân bố tần suất thực tế.
- Giá trị biên, null, rỗng, ký tự Unicode và định dạng bất thường.
- Bản ghi lớn, quan hệ sâu và số lượng con nhiều.
- Dữ liệu cũ và dữ liệu mới trong giai đoạn migration.
- Tenant nhỏ và tenant lớn, key phổ biến và hot key.
- Trạng thái nghiệp vụ hiếm nhưng quan trọng.
- Dữ liệu trùng, đến muộn hoặc không theo thứ tự nếu hệ thống có thể nhận.

### 6. Dependency giả lập có thể che giấu lỗi gì?

Mock hoặc stub giúp test nhanh và cô lập logic, nhưng chúng chỉ phản ánh hành vi mà người viết mock đã định nghĩa. Nếu mock trả lời ngay lập tức, không có lỗi mạng, không giới hạn quota và không thay đổi schema, test có thể pass trong khi dependency thật hoạt động khác.

Ví dụ, mock database có thể chấp nhận mọi query nhưng PostgreSQL production từ chối do constraint, collation hoặc transaction isolation. Mock HTTP server có thể trả 200 tức thì nhưng API provider thật có rate limit, timeout, token expiry và response field tùy phiên bản.

Nên dùng đúng mức:

- Mock cho logic nội bộ và các nhánh khó tạo điều kiện.
- Fake hoặc local service cho component test khi cần hành vi có kiểm soát.
- Contract test để xác minh cấu trúc và semantics giữa consumer/provider.
- Integration test với loại dependency thật hoặc phiên bản tương đương cho hành vi quan trọng.
- Staging/pre-production để xác minh cấu hình và topology.
- Production verification giới hạn để xác nhận kết nối và hành vi thực tế.

Không cần loại bỏ mock. Cần ghi rõ phần nào được mock và có lớp kiểm tra khác bù cho các rủi ro mà mock không bao phủ.

### 7. Tải thử nghiệm không chỉ là số request mỗi giây

Hai môi trường có cùng request rate vẫn có thể tạo tải rất khác. Workload còn phụ thuộc:

- Tỷ lệ đọc/ghi và loại operation.
- Kích thước request/response và payload.
- Số truy vấn database trên mỗi request.
- Cache hit/miss và độ nóng của key.
- Số kết nối, thời gian sống connection và HTTP/2 stream.
- Tỷ lệ retry, timeout và request đồng thời.
- Tenant/region distribution và session affinity.
- Batch, scheduled job và tác vụ nền.

Một bài load test chỉ gửi request đọc cache có thể không phát hiện vấn đề ở luồng ghi database. Một bài test đều đặn ở 100 request/giây có thể bỏ sót burst 10 lần trong vài giây. Cần thiết kế workload dựa trên request mix và các mẫu tải quan sát được, đồng thời kiểm tra các tình huống xấu có thể xảy ra.

Khi so sánh hai phiên bản, phải giữ các điều kiện thử nghiệm tương đương: artifact, dữ liệu, cấu hình, tài nguyên, request mix, cache warm-up và cửa sổ đo. Nếu không, khác biệt kết quả có thể do điều kiện test chứ không phải do code.

### 8. Lỗi chỉ xuất hiện theo thời gian

Một lần test ngắn thường không phát hiện:

- Memory leak hoặc file descriptor leak tăng dần.
- Connection pool không giải phóng kết nối sau một nhánh lỗi.
- Token hoặc certificate hết hạn.
- Cache stale hoặc cache invalidation sai sau nhiều lần cập nhật.
- Queue backlog tích tụ khi tốc độ xử lý thấp hơn tốc độ nhận.
- Retry storm sau một sự cố dependency.
- Cron job hoặc batch chạy theo giờ/ngày/tháng.
- Race condition hiếm khi nhiều giao dịch cùng cập nhật một đối tượng.
- Clock skew, timezone, daylight saving hoặc timestamp đến muộn.

Soak test và long-running test giúp phát hiện một số lỗi tích lũy. Tuy nhiên, chúng vẫn có giới hạn về thời gian và workload. Các chu kỳ rất dài có thể cần kiểm thử chuyên biệt, mô phỏng thời gian hoặc quan sát production sau phát hành.

### 9. Một lần PASS không đo được độ tin cậy dài hạn

Giả sử một test độc lập có xác suất thất bại là \(p\). Xác suất một lần chạy không gặp lỗi là \(1-p\). Nếu xác suất lỗi là 1%, một lần pass vẫn có xác suất 99%; điều đó không chứng minh xác suất lỗi bằng 0.

Nếu chạy \(n\) lần độc lập và không quan sát thấy lỗi, xác suất không gặp lỗi trong tất cả lần chạy là:

\[
P(\text{zero failures}) = (1-p)^n
\]

Với giả định các lần chạy độc lập, cùng điều kiện và cùng phân bố, quy tắc gần đúng “3/n” cho biết nếu không thấy lỗi trong \(n\) lần thử thì cận trên 95% của tỷ lệ lỗi xấp xỉ:

\[
p_{\mathrm{upper}} \approx \frac{3}{n}
\]

Ví dụ, 100 lần chạy không lỗi vẫn chỉ cho cận trên gần đúng 3% ở mức tin cậy 95%; nó không chứng minh lỗi không thể xảy ra. Muốn đánh giá tỷ lệ lỗi hiếm cần nhiều mẫu hơn đáng kể.

Các phép tính này chỉ hữu ích khi giả định độc lập và điều kiện thử nghiệm tương đối ổn định. Request production thường có tương quan: một dependency outage có thể làm hỏng hàng nghìn request liên tiếp; các lần test dùng cùng dữ liệu hoặc cùng node cũng không độc lập. Do đó, số lần pass không thay thế việc đa dạng hóa điều kiện và quan sát các chế độ lỗi.

### 10. False confidence do test lặp lại cùng một điều kiện

Chạy cùng một test 1.000 lần trên cùng container, cùng dataset và cùng mock không tương đương với kiểm tra 1.000 tình huống khác nhau. Nếu điều kiện không đại diện, kết quả lặp lại chỉ làm tăng độ tin cậy vào một phạm vi rất hẹp.

Ví dụ:

- Lặp lại health check trên một replica không xác minh các replica khác.
- Chạy test nhiều lần với cache luôn nóng không kiểm tra cache miss.
- Dùng cùng một user không kiểm tra quyền của các role khác.
- Chạy trong một zone không kiểm tra lỗi cross-zone.
- Chỉ dùng payload nhỏ không kiểm tra giới hạn kích thước.
- Chỉ test ban ngày không kiểm tra batch ban đêm hoặc rollover theo ngày.

Tăng số lần chạy cần đi kèm đa dạng hóa điều kiện: dữ liệu, node, zone, tenant, request class, trạng thái cache, phiên bản dependency và thời điểm.

### 11. Flaky test và retry có thể tạo cảm giác pass giả

Flaky test là test đôi khi pass, đôi khi fail dù code và đầu vào tưởng như không đổi. Nguyên nhân có thể là race condition, phụ thuộc thứ tự test, tài nguyên dùng chung, thời gian chờ không ổn định, network hoặc dữ liệu không được reset.

Nếu pipeline tự động retry cho đến khi có một lần pass, kết quả cuối cùng có thể che giấu lỗi thật. Ví dụ, test fail 3 lần rồi pass lần thứ tư vẫn là tín hiệu bất ổn cần điều tra, không nên được ghi nhận giống một test pass ngay lần đầu.

Quy trình phù hợp:

1. Ghi lại từng attempt và nguyên nhân fail.
2. Phân loại lỗi có thể retry và lỗi cần sửa.
3. Không retry vô hạn hoặc dùng retry để biến FAIL thành PASS.
4. Theo dõi tỷ lệ flaky theo test suite và thời gian.
5. Cô lập test phụ thuộc trạng thái dùng chung.
6. Dùng deterministic clock, seed và dữ liệu khi phù hợp.
7. Có owner và thời hạn xử lý test flaky.

Nếu phải quarantine một test flaky để giữ pipeline hoạt động, cần ghi rõ phạm vi rủi ro, giữ cảnh báo và có kế hoạch khôi phục. Không nên âm thầm bỏ test khỏi gate.

### 12. Test oracle và giới hạn của kết quả kiểm tra

Test oracle là cơ chế xác định kết quả quan sát có đúng hay không. Một test có thể chạy thành công về mặt kỹ thuật nhưng oracle yếu nên không phát hiện sai lệch.

Ví dụ, test chỉ kiểm tra API trả HTTP 200 sẽ không phát hiện:

- Tổng tiền trong response bị tính sai.
- Bản ghi được tạo hai lần.
- Event không được phát.
- Dữ liệu thuộc tenant khác bị trả về.
- Response có field bắt buộc bị thiếu.
- Trạng thái giao dịch chuyển sai thứ tự.

Oracle tốt cần xác định điều kiện đúng theo yêu cầu: giá trị kỳ vọng, invariant, side effect, quyền truy cập và trạng thái cuối. Với hệ thống bất đồng bộ, có thể cần chờ trong thời hạn xác định và kiểm tra event hoặc trạng thái cuối thay vì chỉ kiểm tra response ban đầu.

Không phải mọi thuộc tính đều có oracle đơn giản. Khi kết quả có nhiều trạng thái hợp lệ, cần định nghĩa tập điều kiện chấp nhận hoặc property-based test để kiểm tra bất biến trên nhiều đầu vào.

### 13. Coverage không đồng nghĩa với độ tin cậy

Code coverage cho biết phần mã được thực thi trong bộ test, không cho biết test đã kiểm tra đúng hành vi hay chưa. Một test có thể đi qua 100% dòng code nhưng chỉ xác minh status code hoặc không kiểm tra output.

Các loại coverage có thể cung cấp thông tin khác nhau:

- Line coverage: dòng lệnh đã được thực thi.
- Branch coverage: các nhánh điều kiện đã được đi qua.
- Path coverage: các đường thực thi được kiểm tra; thường khó bao phủ đầy đủ.
- Requirement coverage: yêu cầu hoặc tiêu chí chấp nhận đã có test tương ứng.
- Risk coverage: các rủi ro quan trọng đã có biện pháp kiểm tra.

Không nên dùng một tỷ lệ coverage duy nhất làm bằng chứng release an toàn. Hãy kết hợp coverage với chất lượng assertion, dữ liệu, request mix, test failure history và mức độ quan trọng của chức năng.

### 14. Kiểm tra production có kiểm soát để bù khoảng trống

Một số thuộc tính chỉ có thể xác minh trong production: identity thực, secret provider, DNS/routing thật, cấu hình vùng, quota, dependency thật và workload thật. Có thể dùng các kiểm tra giới hạn sau khi deploy:

- Xác minh đúng artifact digest, config version và replica state.
- Chạy readiness/startup check theo hợp đồng.
- Kiểm tra DNS, TLS và kết nối dependency bằng identity của workload.
- Gửi smoke request chỉ đọc hoặc request thử có dữ liệu cô lập.
- Dùng synthetic transaction có account/tenant thử nghiệm và cleanup.
- Chuyển canary traffic theo tỷ lệ nhỏ, quan sát metric và business outcome.
- Theo dõi error rate, latency, saturation và dependency health theo release.

Production check phải được thiết kế để không gây tác động ngoài ý muốn. Không chạy test xóa dữ liệu, thanh toán thật, gửi email/SMS hoặc tạo side effect bên ngoài nếu chưa có cơ chế cô lập và phạm vi được cho phép.

### 15. Shadow traffic và giới hạn của traffic mirroring

Shadow traffic sao chép request production đến phiên bản mới nhưng không dùng response của phiên bản đó để trả cho người dùng. Nó giúp quan sát cách phiên bản mới xử lý request thật mà không thay đổi response chính.

Shadow có thể phát hiện vấn đề về parse, compatibility, latency hoặc request mix. Nhưng nó không chứng minh trải nghiệm người dùng của phiên bản mới vì response không được dùng. Nếu ứng dụng thực hiện ghi dữ liệu hoặc side effect, mirror có thể tạo giao dịch trùng, phát message hoặc gọi API ngoài hai lần.

Trước khi dùng shadow:

- Chặn hoặc mô phỏng các thao tác ghi và side effect.
- Dùng credential có quyền chỉ đọc nếu phù hợp.
- Giới hạn tỷ lệ và tài nguyên của bản mirror.
- Loại bỏ hoặc bảo vệ dữ liệu nhạy cảm khi nhân bản request.
- Gắn nhãn traffic shadow để không trộn vào business metric.
- So sánh response theo các trường có ý nghĩa và loại bỏ dữ liệu biến động như timestamp/ID.

Shadow là một lớp bằng chứng bổ sung. Nó không thay thế canary khi cần kiểm tra response thật và không thay thế test trước triển khai.

### 16. Chọn bộ kiểm tra theo rủi ro

Không phải mọi thay đổi cần cùng độ sâu kiểm thử. Một cách tiếp cận hiệu quả là đánh giá khả năng xảy ra lỗi, mức ảnh hưởng và khả năng phát hiện trước khi deploy.

| Loại thay đổi | Rủi ro cần chú ý | Bằng chứng phù hợp |
|---|---|---|
| Sửa text hoặc tài liệu | Render, link và encoding | Lint/build hoặc kiểm tra hiển thị |
| Thay đổi logic nghiệp vụ | Trường hợp biên và invariant | Unit, component, property-based và E2E |
| Thay đổi API/message | Consumer cũ và mới | Contract/integration test |
| Thay đổi schema/data | Lock, backfill, tương thích và tính toàn vẹn | Migration test, dataset đại diện, reconciliation |
| Thay đổi network/IAM/secret | Quyền thực tế và đường truy cập | Policy test, preflight bằng workload identity, production verification |
| Thay đổi concurrency/cache | Race, stale data, hot key và tải | Load/soak/resilience test, canary telemetry |
| Thay đổi nhiều region | Locality, failover và drift | Multi-zone/region test và kiểm tra từng region sau deploy |

Rủi ro càng cao thì cần nhiều lớp bằng chứng và phạm vi quan sát rộng hơn. Một thay đổi nhỏ không cần chạy toàn bộ performance suite; một thay đổi database hoặc payment không nên chỉ dựa vào unit test.

### 17. Ma trận giới hạn và biện pháp bù

Ma trận sau giúp xác định khoảng trống phổ biến:

| Khoảng trống trong test | Điều có thể bị bỏ sót | Biện pháp bù |
|---|---|---|
| Dataset quá nhỏ | Query chậm, lock, hot key, migration dài | Dataset đại diện, benchmark và production metrics |
| Một replica | Load balancing, race giữa replica, failover | Multi-replica test và canary theo replica/zone |
| Mock dependency | Semantics, quota, latency và lỗi provider thật | Contract/integration test với dependency tương đương |
| Quyền staging rộng | IAM/RBAC production bị thiếu hoặc quá mức | Policy test và verification bằng workload identity thật |
| Một zone | Network partition và zone failure | Multi-zone rehearsal và failure injection |
| Test ngắn | Memory leak, token expiry, batch và queue backlog | Soak test, clock simulation và stability window |
| Một lần smoke pass | Lỗi hiếm hoặc lỗi theo cohort | Nhiều mẫu, nhiều luồng và progressive rollout |
| Retry đến khi pass | Flaky test bị che giấu | Lưu từng attempt, quarantine có hạn và điều tra |
| Chỉ kiểm tra status code | Dữ liệu hoặc side effect sai | Oracle nghiệp vụ, invariant và kiểm tra trạng thái cuối |
| Metric tổng hợp | Lỗi tập trung theo route/tenant/replica | Phân rã telemetry theo release và cohort |

### 18. Đánh giá độ tin cậy của bằng chứng

Khi xem một test report, nên hỏi:

1. Test đã chạy trên artifact digest nào?
2. Môi trường có đại diện cho thuộc tính đang cần xác minh không?
3. Dữ liệu và request mix có phản ánh các trường hợp quan trọng không?
4. Dependency nào được mock hoặc thay thế?
5. Có bao nhiêu mẫu và bao nhiêu lần chạy?
6. Các lần chạy có độc lập hay dùng cùng node/dữ liệu/trạng thái?
7. Có retry hoặc flaky test không?
8. Oracle kiểm tra đúng hành vi hay chỉ kiểm tra tín hiệu bề mặt?
9. Có chiều nào chưa được quan sát như region, tenant, role hoặc phiên bản client?
10. Nếu test không thể bao phủ, production verification nào sẽ bù?

Một báo cáo có thể được xem là bằng chứng tốt khi mô tả rõ phạm vi và giới hạn, không chỉ hiển thị tổng số test pass. Nếu có khoảng trống quan trọng, hãy ghi nhận rủi ro và điều kiện cần xác minh ở giai đoạn sau.

### 19. Ví dụ: staging pass nhưng production gặp lỗi

Giả sử `orders-api 7.2.0` đã vượt qua unit, integration và smoke test trong staging. Sau khi deploy production, một số request tạo đơn bị timeout.

Điều tra cho thấy:

- Staging chỉ có một replica và ít kết nối đồng thời.
- Production có nhiều replica và mỗi instance dùng connection pool riêng.
- Một luồng truy vấn mới giữ transaction lâu hơn khi tenant lớn có nhiều bản ghi.
- Pool database đạt giới hạn, request chờ connection và timeout.
- Smoke test staging dùng tenant nhỏ nên không kích hoạt truy vấn chậm.

Các test trước triển khai không sai; chúng chỉ chưa bao phủ kích thước dữ liệu, concurrency và tenant distribution tương ứng. Một lần smoke pass đã xác minh luồng cơ bản, không xác minh khả năng chịu tải production.

Biện pháp cải thiện:

1. Tạo dataset tổng hợp có phân bố và kích thước gần tenant lớn.
2. Bổ sung load test với số replica và concurrency gần production.
3. Theo dõi connection pool wait, query latency và lock trong staging.
4. Bổ sung canary guardrail theo tenant/route và database saturation.
5. Sau khi sửa, triển khai lại với traffic tăng dần và đủ mẫu.

Ví dụ cho thấy kết quả test phải được diễn giải theo điều kiện đã kiểm tra. Mục tiêu không phải làm staging giống production tuyệt đối, mà là nhận diện khoảng trống và bổ sung bằng chứng phù hợp.

### 20. Ví dụ: một lần pass che giấu lỗi hiếm

Giả sử một test xác minh luồng refresh token chạy thành công một lần ngay sau khi ứng dụng khởi động. Production vẫn gặp lỗi sau vài giờ vì:

- Token thực tế chỉ hết hạn sau một khoảng thời gian dài hơn test.
- Đồng hồ của một node lệch so với identity provider.
- Nhiều replica cùng refresh và một số request gặp race condition.
- Khi provider rate limit, retry đồng loạt tạo tải tăng đột biến.

Một lần pass ban đầu chỉ xác minh token hiện tại còn hợp lệ. Để kiểm tra sâu hơn, cần mô phỏng token gần hết hạn, clock skew, nhiều replica refresh đồng thời, provider timeout và retry. Sau deploy, cần theo dõi refresh failure, authentication error và clock drift trong stability window.

### 21. Quản lý test flaky và khoảng trống có chủ đích

Không thể kiểm tra mọi trạng thái trong mọi lần build. Nhóm cần ghi nhận các giới hạn có chủ đích:

- Test nào chưa chạy trong pipeline nhanh và sẽ chạy ở stage sau?
- Dependency nào được mock và lớp nào xác minh dependency thật?
- Loại dữ liệu hoặc tenant nào chưa được bao phủ?
- Tác vụ dài hạn nào cần theo dõi sau release?
- Test nào đang flaky, có owner và thời hạn khắc phục?
- Rủi ro nào được chấp nhận và ai chịu trách nhiệm?

Một risk register ngắn gắn với release có thể ghi:

| Khoảng trống | Lý do | Biện pháp bù | Owner/điều kiện đóng |
|---|---|---|---|
| Không chạy load test đầy đủ | Hạn chế tài nguyên staging | Canary 5% với saturation guardrail | Service owner xác nhận sau đủ mẫu |
| Chưa thử failover region | Không có môi trường tương đương | Kiểm tra route/replica theo region sau deploy | Platform owner xác nhận |
| Test client cũ chưa hoàn tất | Matrix thiết bị lớn | Contract test và theo dõi lỗi theo client version | Client team hoàn tất trước khi bỏ compatibility |

Không nên biến risk register thành cách hợp thức hóa thiếu kiểm thử kéo dài. Mỗi khoảng trống cần có lý do, biện pháp bù, owner và thời hạn.

### 22. Những nhầm lẫn thường gặp

**Cho rằng staging pass đồng nghĩa production sẽ pass.** Môi trường có thể khác về dữ liệu, quyền, topology, tải và dependency. Cần mô tả parity theo từng chiều.

**Cho rằng một lần smoke test thành công chứng minh release ổn định.** Một lần pass chỉ kiểm tra một luồng tại một thời điểm. Cần đủ mẫu, nhiều cohort và stability window.

**Tăng số lần chạy nhưng không thay đổi điều kiện.** Lặp lại cùng một test trên cùng dữ liệu không mở rộng phạm vi bao phủ.

**Dùng mock cho mọi dependency.** Mock có thể không phản ánh latency, quota, semantics và lỗi của provider thật. Bổ sung contract/integration test.

**Dùng dữ liệu production mà không xử lý quyền riêng tư.** Dữ liệu thật có thể chứa thông tin nhạy cảm. Dùng synthetic hoặc dữ liệu được bảo vệ theo chính sách.

**Coi retry flaky test là test pass.** Mỗi lần fail là tín hiệu cần lưu và phân tích; retry không được xóa lịch sử.

**Dùng coverage làm chỉ số duy nhất.** Code coverage không chứng minh assertion đúng hoặc rủi ro quan trọng đã được kiểm tra.

**Chỉ kiểm tra status code.** API có thể trả 200 nhưng dữ liệu, quyền hoặc side effect sai. Cần oracle và invariant nghiệp vụ.

**Bỏ qua lỗi dài hạn.** Token expiry, certificate renewal, queue backlog và memory leak cần test theo thời gian hoặc quan sát sau release.

**Không ghi nhận phần chưa được kiểm tra.** Khi giới hạn không được nói rõ, người đọc dễ diễn giải test report rộng hơn bằng chứng thực tế.

### 23. Danh sách kiểm tra đánh giá giới hạn test

Trước khi dựa vào kết quả test để promote release, nhóm nên xác nhận:

- [ ] Test report gắn với artifact digest và source revision cụ thể.
- [ ] Đã mô tả môi trường, runtime, topology và dependency được sử dụng.
- [ ] Các khác biệt quan trọng giữa test/staging và production đã được ghi nhận.
- [ ] Dataset phản ánh kích thước, phân bố, tenant và trường hợp biên cần thiết.
- [ ] Dữ liệu thử nghiệm đáp ứng yêu cầu quyền riêng tư và bảo mật.
- [ ] Dependency mock/fake được ghi rõ và có lớp contract/integration bù.
- [ ] Workload test phản ánh request mix, concurrency, payload và burst phù hợp.
- [ ] Các lỗi theo thời gian như expiry, leak, batch và backlog đã được xem xét.
- [ ] Flaky test và từng retry attempt được ghi nhận.
- [ ] Test oracle xác minh kết quả và side effect, không chỉ status code.
- [ ] Coverage được diễn giải cùng assertion, requirement và risk coverage.
- [ ] Số mẫu, cửa sổ quan sát và giả định độc lập được nêu rõ.
- [ ] Không suy ra độ tin cậy production từ một lần PASS đơn lẻ.
- [ ] Khoảng trống kiểm thử có biện pháp bù, owner và thời hạn.
- [ ] Production checks được giới hạn, an toàn và có kiểm soát side effect.
- [ ] Canary/rollout có telemetry theo release, route, replica và cohort.
- [ ] Thiếu dữ liệu được xử lý là UNKNOWN/HOLD.
- [ ] Stability window và kiểm tra dài hạn phù hợp với rủi ro.

### Kết luận

Môi trường thử nghiệm chỉ mô phỏng một phần điều kiện production, còn một lần kiểm tra thành công chỉ chứng minh một phạm vi hẹp tại một thời điểm. Độ tin cậy cần được xây dựng từ nhiều lớp kiểm thử, dữ liệu và workload đại diện, kiểm tra dependency thật ở mức phù hợp, quan sát theo thời gian và xác minh production có kiểm soát. Khi nhóm ghi rõ môi trường, số mẫu, giả định, retry, oracle và khoảng trống chưa được kiểm tra, kết quả PASS sẽ được diễn giải đúng phạm vi và quyết định phát hành có cơ sở hơn.
