# Chiến lược triển khai

## Đưa thay đổi đến một phần lưu lượng bằng chiến lược canary

Canary deployment là chiến lược đưa phiên bản mới đến một phần nhỏ lưu lượng hoặc một nhóm người dùng được chọn trước, quan sát hành vi của phiên bản đó trong điều kiện thực tế, rồi tăng dần phạm vi nếu các chỉ số vẫn đạt yêu cầu. Nếu xuất hiện dấu hiệu suy giảm, nhóm dừng rollout và giới hạn ảnh hưởng bằng cách chuyển traffic về phiên bản ổn định.

Canary giúp phát hiện lỗi chỉ xuất hiện trong production: khác biệt cấu hình, tải thực, dữ liệu thật, hành vi client, tích hợp bên ngoài hoặc đặc điểm của một nhóm người dùng. Thay đổi được thử trên phạm vi nhỏ trước khi trở thành phiên bản phục vụ toàn bộ hệ thống.

Canary không tự làm cho một bản phát hành an toàn. Hiệu quả phụ thuộc vào cách chọn nhóm thử nghiệm, cách điều phối traffic, chất lượng telemetry, thời gian quan sát, tiêu chí promote/abort và khả năng khôi phục. Nếu nhóm canary không đại diện, metric không phân biệt được phiên bản hoặc rollback không tương thích với dữ liệu đã ghi, tỷ lệ traffic nhỏ vẫn có thể tạo ra rủi ro lớn.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, canary là một cách kiểm soát rollout: artifact mới được triển khai song song với phiên bản ổn định, chỉ nhận một phần lưu lượng, sau đó được đánh giá qua các tín hiệu kỹ thuật và nghiệp vụ trước khi tăng traffic.

### 1. Canary deployment hoạt động như thế nào?

Một service đang chạy phiên bản ổn định có thể được gọi là stable. Nhóm triển khai một hoặc vài replica của phiên bản mới, gọi là canary. Hệ thống định tuyến một phần request đến canary, trong khi phần còn lại tiếp tục đến stable.

Ví dụ, service có thể bắt đầu với 95% request đến stable và 5% đến canary. Sau khi kiểm tra startup, readiness, lỗi, độ trễ và chỉ số nghiệp vụ trong khoảng thời gian đủ đại diện, nhóm có thể tăng canary lên 10%, 25%, 50% rồi 100%. Các tỷ lệ chỉ là ví dụ; bước tăng và thời gian chờ phải dựa trên rủi ro, lưu lượng và khả năng quan sát của hệ thống.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Build và kiểm thử artifact"] --> B["Triển khai canary song song với stable"]
    B --> C["Kiểm tra startup và readiness"]
    C --> D{"Canary sẵn sàng?"}
    D -->|Không| X["Dừng rollout và điều tra"]
    D -->|Có| E["Chuyển một phần traffic đến canary"]
    E --> F["Đo lỗi, latency, tài nguyên và nghiệp vụ"]
    F --> G{"Đạt guardrail trong cửa sổ quan sát?"}
    G -->|Có| H["Tăng tỷ lệ traffic"]
    H --> I{"Đã đạt 100%?"}
    I -->|Chưa| F
    I -->|Rồi| J["Xác nhận phiên bản mới"]
    G -->|Không| K["Dừng tăng traffic, chuyển traffic về stable"]
    K --> L["Điều tra và chọn rollback hoặc roll-forward"]
~~~

Trong suốt quá trình, stable và canary có thể cùng phục vụ request. Điều này yêu cầu hai phiên bản tương thích với cùng dữ liệu, API, message schema và các dịch vụ phụ trợ trong khoảng thời gian chúng chạy song song.

### 2. Phân biệt canary với các cách phát hành khác

Canary thường được so sánh với rolling deployment, blue-green deployment, A/B testing và feature flag. Chúng có thể kết hợp với nhau nhưng giải quyết những mục tiêu khác nhau.

| Cách tiếp cận | Cách hoạt động | Mục tiêu chính | Khác biệt cần nhớ |
|---|---|---|---|
| Rolling deployment | Thay dần replica cũ bằng replica mới | Cập nhật instance với gián đoạn thấp | Tỷ lệ instance mới không nhất thiết bằng tỷ lệ traffic mới |
| Blue-green deployment | Chuẩn bị hai môi trường, sau đó chuyển traffic từ blue sang green | Chuyển đổi giữa hai môi trường có điểm quay lại | Thường chuyển theo một lần hoặc vài bước lớn; canary có thể thử tỷ lệ nhỏ hơn |
| Canary deployment | Cho một phần traffic hoặc cohort dùng phiên bản mới rồi tăng dần | Giới hạn phạm vi và đánh giá rủi ro trong production | Quyết định promote dựa trên tín hiệu của nhóm canary |
| A/B testing | Chia người dùng vào các biến thể để so sánh kết quả | Đánh giá tác động sản phẩm hoặc hành vi | Tập trung vào giả thuyết và kết quả thử nghiệm, không chỉ độ ổn định kỹ thuật |
| Feature flag | Bật/tắt tính năng bằng cấu hình hoặc cờ runtime | Kiểm soát tính năng độc lập với triển khai artifact | Có thể dùng để tạo cohort, nhưng không tự thay thế kiểm soát rollout hạ tầng |

Một rollout có thể vừa dùng blue-green để có hai môi trường, vừa dùng weighted routing để thực hiện canary trên môi trường green. Feature flag cũng có thể giới hạn tính năng mới cho một cohort trong khi artifact đã được triển khai đến nhiều replica.

Canary kỹ thuật và A/B testing có thể dùng cùng cơ chế phân nhóm, nhưng không nên gộp tiêu chí quyết định. Canary cần bảo đảm lỗi, latency, saturation và tính đúng đắn của hệ thống không suy giảm. A/B testing cần thiết kế đo lường để đánh giá một giả thuyết sản phẩm; một biến thể có thể tốt về chuyển đổi nhưng vẫn không đạt yêu cầu độ tin cậy.

### 3. Chọn đơn vị canary: request, người dùng, phiên hay tenant

Tỷ lệ traffic chỉ có ý nghĩa khi biết traffic được chia theo đơn vị nào. Có nhiều cách phân nhóm:

- **Theo request:** mỗi request được chọn độc lập hoặc theo trọng số. Phù hợp khi request stateless và hai phiên bản tương thích với nhau.
- **Theo người dùng:** một user được gán vào stable hoặc canary để các lần truy cập nhất quán.
- **Theo session:** các request trong cùng session được giữ ở một nhóm để tránh chuyển qua lại giữa phiên bản.
- **Theo tenant/tổ chức:** một tenant được gán vào một nhóm. Cách này hữu ích với SaaS khi cần thử trên một số khách hàng hoặc tổ chức cụ thể.
- **Theo vùng, cluster hoặc nhóm thiết bị:** dùng để giới hạn phạm vi địa lý hoặc loại client.
- **Theo header/cookie/claim:** gateway hoặc service mesh chọn phiên bản dựa trên thuộc tính đã được xác thực.

| Đơn vị phân nhóm | Lợi ích | Rủi ro hoặc giới hạn |
|---|---|---|
| Request | Phân phối linh hoạt, dễ đạt tỷ lệ request mong muốn | Cùng một user có thể gặp nhiều phiên bản trong một luồng |
| User | Trải nghiệm nhất quán theo người dùng | Một số user tạo nhiều request hơn, làm request share khác user share |
| Session | Giữ luồng tương tác trong cùng phiên bản | Session dài có thể giữ traffic ở canary lâu và tạo phân phối lệch |
| Tenant | Dễ kiểm soát phạm vi khách hàng và hỗ trợ theo dõi | Tenant lớn có thể chiếm phần lớn workload; số tenant có thể ít |
| Region/zone | Giới hạn phạm vi ảnh hưởng theo địa lý | Khác biệt hạ tầng và hành vi theo vùng có thể gây bias |

Đơn vị phân nhóm cần phù hợp với ranh giới dữ liệu và trạng thái. Nếu request đầu tiên tạo một đơn hàng rồi request tiếp theo đọc đơn hàng đó, việc hai request đi qua hai phiên bản không tương thích có thể gây lỗi. Trong trường hợp này, user/session affinity hoặc thiết kế tương thích giữa các phiên bản có thể cần thiết.

Nếu dùng tenant làm đơn vị canary, nên chọn tenant dựa trên đặc điểm có thể so sánh: quy mô, mức sử dụng, tính năng bật, vùng và loại workload. Chỉ chọn tenant nội bộ hoặc tenant rất nhỏ có thể không phản ánh được hành vi production thông thường.

### 4. Điều phối traffic đến canary

Canary cần một cơ chế định tuyến có thể chọn stable hoặc canary. Cơ chế đó có thể nằm ở:

- Load balancer hoặc ingress controller.
- API gateway hoặc edge proxy.
- Service mesh sidecar hoặc gateway.
- Bộ điều phối traffic của nền tảng PaaS.
- Client-side routing trong ứng dụng, nếu client được kiểm soát và có khả năng cập nhật.

Các cơ chế phổ biến:

**Weighted routing.** Đặt trọng số cho backend hoặc route group, ví dụ stable 95 và canary 5. Hệ thống định tuyến dùng trọng số để chọn đích. Cần kiểm tra trọng số áp dụng cho request, connection hay một đơn vị khác.

**Header-based routing.** Request có header được gateway tin cậy sẽ đi đến canary. Cách này hữu ích cho smoke test hoặc người kiểm thử nội bộ. Header phải được xác thực hoặc chỉ được gateway thêm sau khi loại bỏ giá trị do client bên ngoài gửi vào; không để người dùng tự gắn header để vượt chính sách.

**Cookie-based routing.** Cookie gán người dùng vào cohort và giữ lựa chọn ổn định qua nhiều request. Cần bảo vệ cookie, đặt thời hạn và có cơ chế xử lý khi backend canary bị loại.

**Hash-based routing.** Gateway hash user ID, tenant ID hoặc một khóa ổn định để chọn nhóm. Cần bảo đảm khóa không dễ bị người dùng thao túng và có phân bố đủ đều.

**Route theo vùng hoặc cohort.** Một region, tenant hoặc nhóm client được chọn trước sẽ nhận canary. Cách này giúp giới hạn blast radius nhưng có thể không đại diện cho toàn bộ workload.

Một yêu cầu quan trọng là stable và canary phải được gắn metadata phiên bản rõ ràng. Telemetry cần biết request được xử lý bởi release nào để nhóm so sánh đúng. Nếu gateway gửi 5% traffic đến canary nhưng log ứng dụng không thể phân biệt phiên bản, phân tích kết quả sẽ thiếu căn cứ.

### 5. Tỷ lệ replica không bằng tỷ lệ traffic

Triển khai 1 replica canary trên tổng 10 replica không bảo đảm canary nhận đúng 10% request. Phân phối thực tế chịu ảnh hưởng của connection reuse, session affinity, request mix, capacity và thuật toán load balancing.

Ví dụ:

| Cách phân bổ | Số replica | Tỷ lệ replica canary | Traffic canary quan sát được |
|---|---:|---:|---:|
| Một canary, chín stable | 1 + 9 | 10% | Có thể thấp hoặc cao hơn 10% |
| Hai canary, tám stable | 2 + 8 | 20% | Có thể khác 20% |
| Weighted routing | Không nhất thiết tỷ lệ replica tương ứng | Theo capacity đã cấp | Theo trọng số định tuyến, nhưng vẫn cần đo thực tế |

Nếu replica canary có ít CPU hơn stable hoặc đang warm-up, cùng một request share có thể gây bão hòa nhanh hơn. Ngược lại, một canary replica mạnh hơn có thể nhận nhiều traffic mà vẫn ổn định. Vì vậy, nên điều phối traffic bằng cơ chế routing có trọng số nếu nền tảng hỗ trợ và luôn đo tỷ lệ thực tế theo backend/release.

Khi canary chỉ là một replica, cần bảo đảm nó có đủ tài nguyên để xử lý tải thử nghiệm và không trở thành điểm lỗi đơn. Với hệ thống có nhiều zone, nên kiểm tra canary phân bố ở đâu và có chịu được sự cố của zone đó hay không.

### 6. Thiết kế các bước tăng traffic

Tăng traffic theo nhiều giai đoạn giúp phát hiện lỗi trước khi phạm vi ảnh hưởng lớn. Một lịch mẫu có thể là:

| Giai đoạn | Tỷ lệ canary minh họa | Mục tiêu |
|---|---:|---|
| Smoke/internal | Chỉ request kiểm thử hoặc cohort nội bộ | Xác nhận startup, readiness và luồng cơ bản |
| Canary nhỏ | 1–5% | Phát hiện lỗi nghiêm trọng và vấn đề cấu hình |
| Mở rộng sớm | 10–20% | Thu thập thêm dữ liệu và tăng độ đa dạng request |
| Mở rộng trung gian | 25–50% | Xác minh dưới tải đáng kể và nhiều cohort |
| Promotion | 100% | Hoàn tất chuyển đổi sau khi các guardrail đạt |

Đây là lịch minh họa, không phải tỷ lệ bắt buộc. Một service có lưu lượng lớn có thể thu thập đủ mẫu ở 1% trong vài phút; một hệ thống ít request hoặc có tác vụ chạy theo giờ có thể cần thời gian dài hơn. Với thay đổi rủi ro cao, bước nhỏ và cửa sổ quan sát dài có thể phù hợp hơn.

Mỗi giai đoạn cần quy định trước:

1. Tỷ lệ hoặc cohort được chuyển đến canary.
2. Thời gian tối thiểu hoặc điều kiện đủ mẫu để đánh giá.
3. Các chỉ số guardrail và ngưỡng chấp nhận.
4. Người hoặc automation có quyền promote.
5. Điều kiện abort và hành động khi abort.
6. Cách xử lý nếu không đủ traffic hoặc telemetry không đầy đủ.

Không nên tăng traffic chỉ vì đã hết một khoảng thời gian nếu số mẫu quá ít, metric bị thiếu hoặc một luồng nghiệp vụ quan trọng chưa xuất hiện. Trong trường hợp không đủ bằng chứng, giữ nguyên tỷ lệ hoặc dừng rollout để đánh giá thêm.

### 7. Chọn metric và guardrail cho canary

Canary cần được đánh giá bằng các tín hiệu phản ánh cả sức khỏe kỹ thuật lẫn kết quả nghiệp vụ. Chỉ theo dõi CPU hoặc HTTP 200 là chưa đủ.

| Nhóm | Metric gợi ý | Điều cần phát hiện |
|---|---|---|
| Availability | Tỷ lệ request thành công, 5xx, timeout, connection reset | Phiên bản mới không phục vụ được request |
| Latency | p50, p95, p99 theo route và release | Request chậm hơn hoặc tail latency tăng |
| Saturation | CPU, memory, thread/worker pool, connection pool, queue depth | Canary thiếu năng lực hoặc rò rỉ tài nguyên |
| Dependency | Database error, pool wait, broker publish/consume, cache miss, API failure | Phiên bản mới tạo tải hoặc lỗi lên dịch vụ phụ thuộc |
| Correctness | Validation failure, duplicate, dữ liệu sai, mismatch hoặc invariant violation | Ứng dụng trả kết quả sai dù request thành công |
| Business | Tỷ lệ tạo đơn, thanh toán, đăng nhập, hoàn tất tác vụ | Luồng nghiệp vụ cốt lõi suy giảm |
| Security | Authentication/authorization failure, policy violation | Phiên bản mới thay đổi quyền hoặc xử lý danh tính sai |

**Guardrail** là điều kiện giới hạn mà phiên bản phải tuân thủ. Ví dụ, tỷ lệ 5xx không được tăng vượt ngưỡng đã định, p95 không được xấu đi quá mức chấp nhận, connection pool không được chạm giới hạn và tỷ lệ giao dịch thành công phải giữ trong khoảng baseline.

Ngưỡng phải dựa trên SLO, baseline và mức rủi ro. Không nên đặt một con số chung cho mọi dịch vụ. Nếu baseline vốn dao động, cần dùng cửa sổ so sánh và ngưỡng đủ nhạy để phát hiện thay đổi có ý nghĩa mà không phản ứng với nhiễu ngắn hạn.

### 8. So sánh canary với stable một cách công bằng

Một phép so sánh đáng tin cậy cần kiểm soát các khác biệt ngoài phiên bản:

- Cùng khoảng thời gian hoặc cùng điều kiện tải.
- Cùng route, method, loại request và nhóm nghiệp vụ.
- Cùng region/zone hoặc có phân tích riêng theo locality.
- Cùng loại người dùng/tenant hoặc cohort có đặc điểm tương đương.
- Cùng định nghĩa success, error và latency.
- Có nhãn release/version chính xác trên request, metric, log và trace.
- Ghi nhận số replica, capacity, weight và trạng thái autoscaling.

Ví dụ, nếu canary nhận nhiều request tạo đơn có truy vấn database nặng, còn stable nhận nhiều request đọc cache, latency trung bình của canary sẽ cao hơn dù mã mới không có lỗi. Cần so sánh theo route hoặc request class để tách khác biệt workload khỏi tác động phiên bản.

Không nên so sánh trung bình p95 của từng replica để suy ra p95 toàn nhóm. Percentile không thể cộng hoặc lấy trung bình đơn giản. Nên dùng histogram có cùng bucket và tổng hợp observations đúng cách, hoặc truy vấn trực tiếp phân phối ở cấp nhóm.

Với canary theo user/session, cần đo cả tỷ lệ user/session, tỷ lệ request và khối lượng công việc. 5% người dùng có thể tạo 30% request nếu nhóm đó hoạt động nhiều hơn. Đây không nhất thiết là lỗi routing, nhưng cần được hiểu trước khi đánh giá tải và kết quả.

### 9. Đủ mẫu và thời gian quan sát

Một canary nhỏ có thể không phát hiện lỗi hiếm. Nếu lỗi chỉ xảy ra với 1 trong 10.000 request, một giai đoạn chỉ có vài trăm request không đủ để kết luận rủi ro thấp. Tương tự, lỗi chỉ xuất hiện khi người dùng thực hiện một thao tác cuối ngày hoặc một tác vụ định kỳ có thể không xuất hiện trong cửa sổ thử nghiệm ngắn.

Khi xác định cửa sổ quan sát, cần xét:

- Số request hoặc giao dịch tối thiểu cho từng luồng quan trọng.
- Tần suất của các tác vụ định kỳ, batch hoặc scheduler.
- Độ trễ của metric và thời gian dữ liệu đến hệ thống quan sát.
- Thời gian warm-up của cache, connection pool và runtime.
- Thời gian sống của session và độ trễ hoàn tất một giao dịch.
- Mẫu tải theo giờ, ngày trong tuần hoặc chu kỳ kinh doanh.
- Tác động có thể chỉ xuất hiện sau khi dữ liệu tích lũy.

Không nên promote chỉ vì canary đã chạy đủ 10 phút nếu chưa có giao dịch quan trọng nào đi qua. Có thể đặt cả điều kiện thời gian tối thiểu và số mẫu tối thiểu. Với thay đổi có tác động đến batch, cần chờ ít nhất một chu kỳ batch hoặc chạy kiểm tra tương đương trong môi trường được kiểm soát.

Phân tích thống kê có thể giúp phân biệt tín hiệu thật với nhiễu, nhưng không thay thế hiểu biết về hệ thống. Với sự cố nghiêm trọng như lỗi dữ liệu, lộ thông tin hoặc authorization bypass, một trường hợp được xác nhận có thể đủ để abort mà không cần chờ đủ mẫu.

### 10. Tự động hóa quyết định promote và abort

Một hệ thống progressive delivery có thể tự động phân tích metric và điều khiển tỷ lệ traffic. Tuy nhiên, quyết định tự động chỉ đáng tin khi tín hiệu, ngưỡng và hành động đã được kiểm thử.

**Promote** khi:

- Startup và readiness ổn định.
- Không có lỗi nghiêm trọng hoặc vi phạm bảo mật.
- Error rate, latency và saturation nằm trong guardrail.
- Các dependency chính không suy giảm do canary.
- Chỉ số nghiệp vụ quan trọng đạt yêu cầu.
- Đã thu thập đủ mẫu và cửa sổ quan sát.
- Telemetry có đủ dữ liệu để kết luận.

**Abort hoặc pause** khi:

- Tỷ lệ lỗi hoặc latency vượt ngưỡng.
- Có lỗi correctness, mất dữ liệu, duplicate hoặc vi phạm quyền.
- Dependency bị quá tải do phiên bản mới.
- Canary không đạt readiness hoặc liên tục restart.
- Số liệu không đáng tin, thiếu nhãn release hoặc telemetry bị gián đoạn.
- Có sự cố ảnh hưởng đến người dùng hoặc nguy cơ lan rộng.

Không phải mọi tín hiệu đều nên dẫn đến rollback ngay. Ví dụ, một cảnh báo metric không quan trọng có thể chỉ cần pause và điều tra. Nhưng lỗi bảo mật hoặc ghi dữ liệu sai cần dừng traffic mới và kích hoạt quy trình ứng phó tương ứng.

State machine khái niệm:

~~~text
PREPARED
   |
   v
DEPLOYED (canary chưa nhận traffic)
   |
   v
OBSERVING
   |-- guardrail fail / evidence missing --> PAUSED or ABORTED
   |
   | guardrail pass + sample đủ
   v
PROMOTING (tăng traffic)
   |-- guardrail fail --> ABORTED
   |
   | target đạt 100%
   v
PROMOTED (100% traffic)
   |
   v
COMPLETED
~~~

Nếu metric không có dữ liệu, không nên xem đó là không có lỗi. Trạng thái thiếu bằng chứng cần được xem là UNKNOWN hoặc PAUSED, tùy chính sách. Hệ thống tự động không nên promote khi không thể phân biệt stable và canary.

### 11. Dừng rollout và khôi phục phiên bản

Khi canary không đạt, hành động đầu tiên thường là dừng tăng traffic và đưa tỷ lệ về stable. Các bước sau đó phụ thuộc vào loại lỗi:

1. Dừng promotion và khóa thay đổi routing tiếp theo.
2. Giảm traffic canary về 0 hoặc mức an toàn theo kế hoạch.
3. Ngừng tạo thêm replica canary nếu việc đó làm tăng rủi ro.
4. Drain request/connection đang xử lý; không cắt đột ngột nếu có thể tránh.
5. Xác nhận stable còn khỏe và đủ capacity để nhận lại traffic.
6. Kiểm tra dữ liệu, message và side effect đã phát sinh trong thời gian canary.
7. Quyết định rollback artifact, roll-forward bằng bản sửa lỗi hoặc giữ canary ở trạng thái cô lập để điều tra.
8. Ghi lại thời điểm, tỷ lệ traffic, metric, release digest và hành động đã thực hiện.

Chuyển traffic về stable không đồng nghĩa mọi tác động của canary đã được hoàn tác. Phiên bản mới có thể đã ghi dữ liệu, phát message, gửi email, gọi API bên ngoài hoặc tạo giao dịch. Cần kiểm tra các side effect này và xác định có cần bù trừ nghiệp vụ hay không.

Rollback ứng dụng cũng có thể thất bại nếu schema database hoặc message schema đã thay đổi theo cách phiên bản cũ không đọc được. Vì vậy, migration nên theo hướng tương thích ngược trong giai đoạn stable và canary cùng tồn tại. Một số thay đổi cần roll-forward thay vì khôi phục artifact cũ.

### 12. Tương thích dữ liệu và dependency trong canary

Canary thường chạy song song với stable, do đó hai phiên bản cùng đọc/ghi dữ liệu và gọi dịch vụ phụ trợ. Trước khi triển khai cần kiểm tra:

- API và message schema có tương thích giữa hai phiên bản không?
- Stable có đọc được dữ liệu do canary ghi không?
- Canary có đọc được dữ liệu cũ mà stable tạo ra không?
- Migration có phá hủy cột, index hoặc field mà stable còn cần không?
- Hai phiên bản có cùng ý nghĩa của feature flag và cấu hình không?
- Các consumer có thể xử lý message từ cả hai phiên bản không?
- Tác vụ nền hoặc scheduler có bị chạy trùng khi hai phiên bản cùng hoạt động không?

Một chiến lược phổ biến là expand-and-contract:

1. **Expand:** thêm field, cột hoặc schema mới theo cách phiên bản cũ vẫn hoạt động.
2. **Deploy compatible code:** triển khai phiên bản mới có thể đọc dữ liệu cũ và mới.
3. **Migrate/backfill:** chuyển dữ liệu theo từng bước và xác minh.
4. **Promote:** hoàn tất rollout khi cả hai phiên bản đã tương thích.
5. **Contract:** chỉ loại bỏ field hoặc cấu trúc cũ sau khi không còn phiên bản nào sử dụng và cửa sổ rollback đã đóng.

Với message broker, nên dùng schema evolution tương thích và kiểm soát consumer/producer version. Với tác vụ định kỳ, cần bảo đảm chỉ một nhóm được quyền thực hiện side effect hoặc dùng cơ chế leader/lease/idempotency để tránh chạy hai lần.

### 13. Canary cho API đồng bộ và workload bất đồng bộ

Canary không chỉ áp dụng cho HTTP request.

**API đồng bộ:** traffic được chia ở ingress, gateway, load balancer hoặc service mesh. Cần theo dõi request rate, error rate, latency, connection pool và kết quả nghiệp vụ.

**Worker xử lý queue:** có thể chạy một nhóm worker phiên bản mới và kiểm soát tỷ lệ message mà nhóm đó nhận. Cần tránh để stable và canary cùng xử lý một message; dùng consumer group, partition assignment hoặc routing key theo khả năng của broker.

**Batch job:** có thể chạy canary trên một tập dữ liệu hoặc partition giới hạn, so sánh output và kiểm tra idempotency trước khi mở rộng.

**Event producer:** có thể phát message theo schema mới vào một topic thử nghiệm hoặc shadow consumer trước khi đưa vào luồng chính. Cần tránh phát side effect trùng lặp cho người dùng.

**Scheduled job:** cần kiểm soát leader election hoặc lock để stable và canary không cùng chạy một lịch tạo giao dịch.

Với workload bất đồng bộ, tỷ lệ message đưa đến canary có thể không phản ánh tỷ lệ CPU hoặc thời gian xử lý. Một số message lớn hoặc tenant nóng có thể tạo skew tương tự session affinity. Cần đo theo loại message, partition, retry và thời gian hoàn tất.

### 14. Shadow traffic và giới hạn của nó

Shadow traffic (mirroring) là cách sao chép một phần request production đến phiên bản mới để quan sát mà không dùng response của phiên bản mới trả cho người dùng. Phiên bản stable vẫn là nơi trả response chính.

Shadow hữu ích khi muốn kiểm tra tương thích, latency hoặc hành vi xử lý trên request thật trước khi canary thực sự nhận traffic. Tuy nhiên, shadow không giống canary:

- Request mirror có thể chạy logic ghi và tạo side effect nếu không được chặn hoặc cô lập.
- Phiên bản shadow có thể đọc dữ liệu thật nhưng cần quyền truy cập phù hợp.
- Response shadow thường không được client sử dụng, nên không đánh giá đầy đủ trải nghiệm người dùng.
- Tải tăng do xử lý request hai lần; cần giới hạn tỷ lệ mirror và capacity.
- Các request có token, dữ liệu cá nhân hoặc thông tin nhạy cảm cần được bảo vệ khi nhân bản.

Chỉ nên mirror các request an toàn hoặc dùng chế độ mô phỏng để chặn side effect. Shadow là bước bổ sung cho kiểm thử; nó không thay thế canary khi cần đánh giá response thực tế của phiên bản mới.

### 15. Ví dụ: canary cho orders-api

Giả sử service orders-api đang chạy phiên bản 2.4.0 và nhóm muốn triển khai 2.5.0. Phiên bản mới thay đổi cách tính phí vận chuyển và tối ưu truy vấn database.

**Chuẩn bị:** pipeline build artifact 2.5.0, lưu digest, chạy test và scan. Nhóm xác nhận schema database đã được mở rộng theo cách 2.4.0 vẫn đọc được. Gateway có thể định tuyến theo cookie cohort và gắn nhãn release cho telemetry.

**Bước kiểm tra nội bộ:** triển khai một replica 2.5.0, chờ startup/readiness, chạy smoke test và kiểm tra truy vấn chỉ đọc. Traffic production vẫn đến 2.4.0.

**Canary 5%:** gán 5% user cohort vào 2.5.0 trong một cửa sổ đủ số lượng đơn hàng đại diện. Theo dõi 5xx, p95, CPU, database pool wait, tỷ lệ tạo đơn thành công và chênh lệch phí vận chuyển so với quy tắc đã định. Nếu chỉ số ổn định và dữ liệu đủ, nhóm tăng lên 10%.

**Canary 25%:** tăng phạm vi và kiểm tra các nhóm tenant, vùng và loại đơn hàng. Nếu database pool wait tăng nhưng error rate chưa tăng, nhóm có thể pause để kiểm tra tải truy vấn trước khi tăng tiếp.

**Abort giả định:** nếu phát hiện một nhóm đơn hàng bị tính phí sai, nhóm dừng promotion, chuyển traffic về 2.4.0 và cô lập 2.5.0. Nhóm kiểm tra các đơn đã tạo trong giai đoạn canary, xác định có cần điều chỉnh hoặc hoàn tiền, sau đó chọn roll-forward bằng bản sửa lỗi. Việc chuyển traffic về stable không tự sửa các đơn đã ghi.

**Hoàn tất:** sau khi các guardrail đạt qua các giai đoạn, traffic được chuyển 100% sang 2.5.0. Nhóm tiếp tục theo dõi sau promotion, lưu lại release digest, tỷ lệ từng giai đoạn, cửa sổ quan sát, kết quả phân tích và người phê duyệt. Schema cũ chỉ được thu hẹp sau khi cửa sổ rollback kết thúc.

### 16. Những rủi ro khiến canary cho kết luận sai

**Cohort không đại diện.** Chỉ chọn nhân viên nội bộ hoặc một nhóm tenant nhỏ khiến dữ liệu không phản ánh tải và hành vi thực tế.

**Sample quá nhỏ.** Lỗi hiếm hoặc chỉ xuất hiện trong một luồng không được quan sát. Cần xác định đủ mẫu theo từng giao dịch quan trọng.

**Traffic share khác cohort share.** Một nhóm nhỏ người dùng hoạt động nhiều có thể tạo phần lớn request. Đo cả user/session share, request share và workload share.

**Request mix khác nhau.** Stable và canary xử lý các loại request có chi phí khác nhau. So sánh theo route, operation hoặc cohort tương đương.

**Session affinity giữ người dùng ở nhóm cũ.** Một số người dùng có thể không chuyển sang canary hoặc ở lại canary lâu hơn dự kiến. Cần đo cohort assignment và affinity hit.

**Metric không gắn release.** Dữ liệu của stable và canary bị trộn, làm kết quả không thể quy về phiên bản.

**Telemetry đến chậm hoặc mất.** Hệ thống phân tích có thể chưa nhận đủ log/metric khi quyết định promote. Thiếu dữ liệu phải được coi là chưa đủ bằng chứng.

**Tải canary quá thấp.** Một replica nhận traffic nhỏ có thể không bộc lộ vấn đề connection pool, memory leak hoặc saturation chỉ xuất hiện khi tải cao.

**Tác động lan sang dependency dùng chung.** Canary có thể tạo query hoặc message mới làm stable cũng chậm. Khi đó, chỉ so sánh error rate theo phiên bản có thể bỏ sót ảnh hưởng chung.

**Rollback không an toàn.** Phiên bản mới đã thay đổi dữ liệu hoặc side effect khiến stable không thể tiếp tục đúng. Cần thiết kế tương thích trước rollout.

### 17. Bảo vệ hệ thống khi canary thất bại

Một kế hoạch canary nên xác định trước hành động khi có lỗi:

- Dừng tự động tăng tỷ lệ traffic.
- Đặt canary về 0% hoặc mức cô lập đã định.
- Giữ stable đủ capacity để nhận traffic chuyển lại.
- Không xóa canary ngay nếu cần giữ log, trace hoặc trạng thái phục vụ điều tra.
- Drain request đang chạy và xử lý connection/session affinity.
- Kiểm tra queue, message, database write và side effect.
- Thu hồi hoặc vô hiệu hóa feature flag nếu lỗi nằm ở tính năng.
- Thực hiện rollback hoặc roll-forward theo khả năng tương thích dữ liệu.
- Thông báo cho nhóm trực và người chịu trách nhiệm release.
- Lưu bằng chứng, thời điểm và quyết định để phục vụ post-incident review.

Nếu canary ảnh hưởng đến dependency dùng chung, chỉ chuyển traffic về stable có thể chưa đủ. Cần kiểm tra xem query, message hoặc kết nối do canary tạo ra có còn tiếp tục chạy hay không. Với worker, có thể cần pause consumer hoặc dừng producer để ngăn dữ liệu mới đi vào luồng lỗi.

### 18. Bảo mật trong canary routing

Canary thường dùng header, cookie hoặc tenant metadata để quyết định phiên bản. Những giá trị này cần được bảo vệ:

- Gateway nên loại bỏ header định tuyến do client tự gửi trước khi thêm header nội bộ đã xác thực.
- Không dùng raw user ID hoặc dữ liệu nhạy cảm làm khóa định tuyến công khai.
- Cookie affinity cần được ký hoặc mã hóa nếu chứa thông tin định tuyến; đặt Secure, HttpOnly và SameSite phù hợp.
- Chỉ nhóm được ủy quyền mới có thể bật cohort nội bộ hoặc ép request vào canary.
- Log và metric không được ghi token, session cookie hoặc dữ liệu cá nhân không cần thiết.
- Policy routing cần có audit, version và người chịu trách nhiệm.
- Canary phải tuân theo cùng yêu cầu TLS, authentication, authorization và network policy như stable.

Không nên để một header không được xác thực cho phép người dùng truy cập phiên bản thử nghiệm có cấu hình hoặc dữ liệu khác production. Đường kiểm thử nội bộ cần được bảo vệ bằng danh tính và policy rõ ràng.

### 19. Quy trình canary có thể kiểm toán

Để có thể giải thích vì sao một phiên bản được promote hoặc abort, mỗi lần canary nên lưu:

- Service, môi trường và release identifier.
- Artifact digest và source revision.
- Phiên bản stable và canary.
- Cơ chế chọn cohort và tỷ lệ traffic mục tiêu.
- Tỷ lệ traffic thực tế theo thời gian.
- Số user/session, request và workload đã quan sát.
- Metric guardrail, baseline, ngưỡng và cửa sổ đánh giá.
- Trạng thái readiness và dependency.
- Kết quả phân tích tự động hoặc thủ công.
- Người hoặc automation đã quyết định promote, pause hay abort.
- Thời điểm thay đổi routing và hành động khôi phục.

Những dữ liệu này giúp điều tra sự cố và so sánh các lần phát hành. Cần tránh lưu raw session ID, cookie xác thực hoặc payload nhạy cảm chỉ để phục vụ phân tích rollout.

### 20. Những nhầm lẫn thường gặp

**Cho rằng 5% replica đồng nghĩa 5% traffic.** Tỷ lệ instance không bảo đảm tỷ lệ request. Cần dùng routing có trọng số và đo traffic thực tế.

**Cho rằng canary chỉ cần chạy vài phút.** Cửa sổ quan sát phải đủ request, luồng nghiệp vụ và chu kỳ tác vụ đại diện.

**Cho rằng không có lỗi nghĩa là phiên bản an toàn.** Metric có thể thiếu, sample quá nhỏ hoặc cohort không đại diện. Cần kiểm tra cả correctness và đủ bằng chứng.

**Cho rằng canary và A/B testing là một.** Canary đánh giá an toàn vận hành và chất lượng release; A/B testing đánh giá giả thuyết sản phẩm. Có thể dùng chung cơ chế phân nhóm nhưng tiêu chí khác nhau.

**Cho rằng rollback chỉ là chuyển traffic về phiên bản cũ.** Dữ liệu, message và side effect do canary tạo ra có thể còn tồn tại. Cần kế hoạch xử lý sau khi dừng traffic.

**Cho rằng canary không ảnh hưởng stable.** Hai phiên bản có thể dùng chung database, cache, broker và API bên ngoài. Tải hoặc lỗi từ canary có thể tác động toàn service.

**Cho rằng metric tổng hợp đủ để quyết định promote.** Lỗi có thể tập trung ở một route, tenant, region hoặc replica. Cần phân tích theo nhóm có ý nghĩa.

**Cho rằng hệ thống tự động có thể promote khi thiếu dữ liệu.** UNKNOWN không phải PASS. Thiếu telemetry cần pause hoặc dừng theo chính sách.

### 21. Danh sách kiểm tra trước khi chạy canary

Trước khi đưa traffic production đến phiên bản mới, nhóm nên xác nhận:

- [ ] Artifact có digest bất biến, source revision và kết quả kiểm thử rõ ràng.
- [ ] Stable và canary có thể chạy song song với schema, API và message tương thích.
- [ ] Đã chọn đơn vị cohort phù hợp: request, user, session, tenant hoặc vùng.
- [ ] Cơ chế routing có thể điều chỉnh tỷ lệ, quan sát tỷ lệ thực tế và dừng nhanh.
- [ ] Header/cookie/tenant routing được xác thực và không thể bị client tùy ý giả mạo.
- [ ] Canary có đủ capacity và được phân bố phù hợp qua zone/region.
- [ ] Startup, readiness và smoke test đạt trước khi nhận traffic.
- [ ] Có metric tách stable/canary theo release, route và cohort.
- [ ] Guardrail kỹ thuật, nghiệp vụ và bảo mật có ngưỡng cụ thể.
- [ ] Đã xác định sample size và cửa sổ quan sát theo lưu lượng, tác vụ và rủi ro.
- [ ] Có cách so sánh request mix và cohort tương đương.
- [ ] Có điều kiện promote, pause và abort; thiếu dữ liệu không được coi là đạt.
- [ ] Stable đủ capacity để nhận lại traffic khi canary bị dừng.
- [ ] Có kế hoạch drain, xử lý session và side effect.
- [ ] Migration dữ liệu và message tương thích với cả stable và canary.
- [ ] Có người chịu trách nhiệm theo dõi, quyết định và liên lạc khi rollout gặp sự cố.
- [ ] Bằng chứng rollout được lưu mà không chứa secret hoặc dữ liệu cá nhân không cần thiết.

### Kết luận

Canary deployment giới hạn rủi ro bằng cách đưa phiên bản mới đến một phần traffic hoặc cohort, quan sát kết quả rồi tăng dần phạm vi. Để canary có giá trị, nhóm cần chọn đơn vị phân nhóm phù hợp, điều phối traffic có thể kiểm soát, so sánh stable và canary trên dữ liệu tương đương, thu thập đủ mẫu và đặt guardrail rõ ràng. Quy trình cũng phải tính đến dữ liệu, dependency dùng chung, session, workload bất đồng bộ và side effect khi rollback. Khi mỗi quyết định promote hoặc abort có bằng chứng và người chịu trách nhiệm, canary trở thành một cơ chế phát hành có kiểm soát thay vì chỉ là chuyển một tỷ lệ traffic nhỏ sang phiên bản mới.
