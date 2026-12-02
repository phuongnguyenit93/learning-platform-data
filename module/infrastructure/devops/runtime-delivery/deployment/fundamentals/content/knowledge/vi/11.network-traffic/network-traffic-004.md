# Định tuyến theo môi trường, phiên bản và nhóm người dùng

Trong một hệ thống đang được phát hành thường xuyên, nhiều môi trường và phiên bản ứng dụng có thể cùng tồn tại. Development, staging và production cần nhận lưu lượng riêng; phiên bản mới có thể chỉ nên phục vụ một phần request; một nhóm người dùng thử nghiệm có thể được chuyển sang tính năng mới trước khi mở rộng cho tất cả. Nếu định tuyến không phản ánh đúng các ranh giới này, request có thể đi nhầm môi trường, phiên bản chưa ổn định nhận quá nhiều tải hoặc người dùng không được giữ nhất quán trong suốt một phiên làm việc.

**Định tuyến lưu lượng (traffic routing)** là quá trình quyết định request hoặc kết nối sẽ được chuyển đến môi trường, phiên bản hay nhóm backend nào. Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, định tuyến là cầu nối giữa rollout và trải nghiệm người dùng: nó cho phép chuyển lưu lượng có kiểm soát, thử nghiệm phiên bản mới, giới hạn phạm vi ảnh hưởng và quay lại phiên bản ổn định khi các chỉ số không đạt.

## 1. Định tuyến có thể dựa trên những thuộc tính nào?

Một quyết định định tuyến có thể sử dụng nhiều thuộc tính của request và trạng thái hệ thống:

- **Môi trường:** development, test, staging hoặc production; thường được xác định bằng hostname, gateway, network boundary hoặc cấu hình đích.
- **Phiên bản:** phiên bản ứng dụng, release channel hoặc nhóm backend đang phục vụ.
- **Tỷ lệ lưu lượng:** một phần trăm request được gửi đến mỗi backend, chẳng hạn 95% đến phiên bản ổn định và 5% đến canary.
- **Nhóm người dùng:** tenant, cohort thử nghiệm, tài khoản nội bộ, khu vực hoặc nhóm khách hàng đã được xác định.
- **Đặc tính request:** path, method, header đã được xác thực, loại API hoặc thuộc tính nghiệp vụ được phép dùng để định tuyến.
- **Tình trạng backend:** readiness, health, capacity, vùng địa lý và khả năng đáp ứng tại thời điểm nhận request.

Các thuộc tính này có thể được kết hợp. Ví dụ, gateway trước tiên chọn đúng môi trường production, sau đó chỉ chuyển 2% request của một nhóm tenant canary đến phiên bản mới, với điều kiện backend mới đang ready và còn đủ capacity.

Không nên để request tự quyết định môi trường đích bằng một header tùy ý do client gửi. Những thuộc tính ảnh hưởng đến ranh giới bảo mật hoặc dữ liệu cần được xác minh từ danh tính, gateway hoặc cấu hình đáng tin cậy.

## 2. Các lớp định tuyến trong kiến trúc ứng dụng

Traffic có thể được điều khiển ở nhiều lớp, từ DNS đến bộ cân bằng tải và proxy trong từng dịch vụ.

**DNS** ánh xạ tên miền sang địa chỉ IP hoặc đích dịch vụ. DNS có thể tách hostname cho staging và production, hoặc hỗ trợ chuyển vùng. Tuy nhiên, DNS cache và TTL khiến thay đổi không lan truyền tức thời; DNS thường không phải công cụ duy nhất để điều khiển canary theo từng request.

**Load balancer** phân phối kết nối hoặc request đến các backend theo thuật toán và trạng thái sức khỏe. Nó có thể chọn instance theo round robin, least connections, hash hoặc trọng số. Một số load balancer hỗ trợ routing theo host, path, header hoặc cookie.

**Ingress controller/API gateway/reverse proxy** tiếp nhận request ở biên hệ thống và áp dụng rule theo hostname, path, method, header hoặc xác thực. Đây thường là nơi phù hợp để tách môi trường, route theo API version và giới hạn cohort.

**Service mesh hoặc proxy nội bộ** điều khiển giao tiếp east-west giữa các service. Nó có thể áp dụng weighted routing, retry, timeout, circuit breaker và telemetry giữa các phiên bản backend.

**Ứng dụng hoặc feature flag** có thể chọn hành vi theo người dùng hoặc tenant sau khi request đã đến service. Cách này hữu ích khi muốn triển khai code trước nhưng chỉ bật tính năng cho một nhóm nhỏ. Feature flag quyết định tính năng nào được thực thi; routing ở tầng hạ tầng quyết định request được gửi đến backend nào. Hai cơ chế có thể bổ trợ nhưng không thay thế hoàn toàn cho nhau.

```mermaid
flowchart TD
    C[Client] --> D[DNS / hostname]
    D --> E[Edge load balancer]
    E --> G[Gateway / ingress rules]
    G --> M[Service mesh / internal routing]
    M --> A[Stable backend]
    M --> B[Canary backend]
    A --> F[Application feature flags]
    B --> F
```

Mỗi lớp nên có trách nhiệm rõ ràng. Nếu DNS, gateway, service mesh và ứng dụng cùng tự quyết định phiên bản mà không có một nguồn cấu hình thống nhất, việc điều tra request đi đâu và vì sao trở nên khó khăn.

## 3. Tách lưu lượng giữa các môi trường

Môi trường cần được tách ngay từ điểm tiếp nhận request. Một mô hình phổ biến sử dụng hostname riêng:

| Môi trường | Hostname minh họa | Backend đích | Dữ liệu |
|---|---|---|---|
| Development | `dev.example.internal` | Development cluster | Dữ liệu phát triển hoặc tổng hợp |
| Test | `test.example.internal` | Test environment | Bộ dữ liệu kiểm thử |
| Staging | `staging.example.com` | Staging cluster | Dữ liệu giả lập gần production |
| Production | `api.example.com` | Production cluster | Dữ liệu vận hành thật |

Gateway cần ánh xạ hostname đến backend và cấu hình tương ứng. Chứng thư TLS, DNS zone, credential, secret và kết nối mạng cũng phải đúng với môi trường. Một route staging không được trỏ nhầm đến database production chỉ vì hostname đã được phân tách.

Để giảm nguy cơ định tuyến nhầm:

- Xác minh host và environment ID tại gateway hoặc control plane.
- Dùng network boundary và danh tính riêng cho từng môi trường.
- Không cho phép client tự chọn project, cluster hoặc endpoint nội bộ bằng header chưa được xác thực.
- Đặt rule mặc định từ chối khi hostname hoặc route không khớp, thay vì chuyển sang backend production một cách ngầm định.
- Ghi lại route được chọn và môi trường đích trong telemetry mà không làm lộ dữ liệu nhạy cảm.

Tách hostname chỉ là lớp định tuyến. Cách ly tài khoản, mạng, danh tính và dữ liệu vẫn cần được duy trì ở backend để nếu một rule sai, request cũng không dễ vượt qua ranh giới bảo mật.

## 4. Định tuyến theo phiên bản

Khi nhiều phiên bản cùng tồn tại, router cần biết backend nào đại diện cho từng phiên bản và điều kiện nào cho phép gửi request đến đó. Các cách thường gặp gồm:

**Route theo hostname hoặc path:** ví dụ `v1.api.example.com` và `v2.api.example.com`, hoặc `/api/v1` và `/api/v2`. Cách này phù hợp khi cần duy trì nhiều API version lâu dài, nhưng làm tăng số route và yêu cầu quản lý vòng đời version.

**Route theo header hoặc cookie:** gateway đọc một thuộc tính đã được xác thực để chọn backend. Cách này linh hoạt cho thử nghiệm hoặc kiểm soát nội bộ, nhưng cần bảo đảm client không thể tự sửa thuộc tính để truy cập backend không được phép.

**Route theo weighted backend:** request được phân phối theo trọng số giữa các phiên bản. Ví dụ, stable nhận 90% và canary nhận 10%. Đây là cơ chế nền tảng cho canary và một số hình thức blue-green.

**Route theo service discovery:** backend được đăng ký theo service name, label hoặc phiên bản. Bộ điều phối và proxy cập nhật endpoint khi instance thay đổi trạng thái.

**Route theo feature flag:** request đến cùng một service nhưng code bật hoặc tắt tính năng theo cohort. Cách này thường giảm nhu cầu nhân đôi toàn bộ hạ tầng, nhưng không thay thế việc cô lập phiên bản khi hai bản code không tương thích hoặc cần kiểm thử riêng.

Phiên bản trong route cần gắn với artifact identity cụ thể, tốt nhất là release ID hoặc digest đã xác minh. Không nên chỉ dựa vào một tag có thể bị ghi đè.

## 5. Weighted routing và phân phối lưu lượng theo tỷ lệ

Weighted routing gán trọng số cho mỗi backend để điều khiển phần lưu lượng mà backend đó nhận. Ví dụ:

| Backend | Trọng số | Mục đích |
|---|---:|---|
| Stable `3.3.x` | 90% | Tiếp tục phục vụ phần lớn request |
| Canary `3.4.0` | 10% | Đánh giá phiên bản mới trên một phần tải |

Trọng số thường biểu diễn tỷ lệ mục tiêu trong một khoảng request đủ lớn, không bảo đảm từng nhóm nhỏ request sẽ có phân phối chính xác tuyệt đối. Nếu hệ thống định tuyến theo kết nối, một kết nối có thể mang nhiều request và làm phân phối thực tế lệch so với tỷ lệ request. Cần hiểu thuật toán của proxy/load balancer trước khi diễn giải metric.

Khi tăng tỷ lệ canary, nên thay đổi từng bước và quan sát đủ thời gian để thu thập dữ liệu đại diện. Tăng từ 1% lên 100% ngay sau vài request thành công có thể bỏ qua lỗi chỉ xuất hiện ở tải cao, tenant lớn hoặc luồng nghiệp vụ hiếm.

Weighted routing cần tính đến capacity. Nếu canary chỉ có một instance nhỏ nhưng được nhận 20% lưu lượng lớn, backend có thể quá tải dù phiên bản ổn định còn nhiều tài nguyên. Trọng số phải phù hợp với năng lực backend và có giới hạn tải tối đa.

## 6. Định tuyến theo nhóm người dùng, tenant và cohort

Đôi khi mục tiêu không phải chia ngẫu nhiên mọi request mà là giữ một nhóm người dùng nhất quán ở cùng một phiên bản. Ví dụ, nhân viên nội bộ và một nhóm khách hàng opt-in được dùng tính năng mới, còn các khách hàng khác tiếp tục dùng phiên bản ổn định.

Các nhóm có thể được xác định bằng:

- Tenant hoặc organization ID đã được xác thực.
- Cohort thử nghiệm được gán trong hệ thống quản lý thử nghiệm.
- Nhóm tài khoản nội bộ hoặc đối tác tham gia chương trình preview.
- Region hoặc nhóm thiết bị khi có lý do sản phẩm và vận hành rõ ràng.

Một cách phân nhóm phổ biến là hash một định danh ổn định, sau đó ánh xạ kết quả vào bucket. Ví dụ, hash của tenant ID có thể được ánh xạ vào 100 bucket; các bucket 0–4 được route đến canary, phần còn lại đến stable. Cách này giúp cùng một tenant nhận hành vi nhất quán qua nhiều request.

Không nên hash trực tiếp một giá trị do người dùng có thể tùy ý thay đổi để chọn backend. Định danh cần được xác thực và việc gán cohort phải được quản lý ở hệ thống đáng tin cậy. Nếu dùng cookie, cần ký hoặc bảo vệ tính toàn vẹn; nếu dùng header, gateway cần xóa header do client gửi và chèn giá trị đã xác minh.

Đối với multi-tenant, cần bảo đảm route theo tenant không làm lẫn dữ liệu. Cohort chỉ quyết định backend hoặc tính năng; authorization và data access vẫn phải kiểm tra tenant ở backend. Định tuyến không phải cơ chế phân quyền.

## 7. Sticky sessions và tính nhất quán khi định tuyến

Sticky session (session affinity) cố gắng gửi các request liên tiếp của cùng một client hoặc session đến cùng backend. Điều này có thể cần thiết khi ứng dụng giữ session trong bộ nhớ cục bộ hoặc khi một phiên thử nghiệm cần hành vi nhất quán.

Sticky routing có thể dựa trên cookie, source IP hoặc consistent hashing. Tuy nhiên, nó có những đánh đổi:

- Một backend có thể nhận tải không cân bằng nếu một số session hoạt động nhiều hơn.
- Khi backend hỏng, session có thể bị mất nếu trạng thái chỉ nằm trong bộ nhớ instance.
- Cookie hoặc source IP không luôn xác định duy nhất người dùng, nhất là khi nhiều người dùng đi qua NAT hoặc proxy.
- Thay đổi backend pool có thể làm ánh xạ session thay đổi.

Nếu có thể, nên lưu session ở kho dùng chung hoặc dùng token stateless có thời hạn và chữ ký phù hợp để giảm phụ thuộc vào một instance. Khi sticky routing là bắt buộc, cần kiểm thử hành vi khi instance bị loại khỏi pool và xác định cách client tái lập session.

Sticky session cũng không đồng nghĩa với cohort routing. Session affinity giữ kết nối hoặc session ở backend; cohort routing quyết định nhóm người dùng thuộc phiên bản nào. Một tenant có nhiều session vẫn nên được giữ trong cùng cohort nếu đó là yêu cầu thử nghiệm.

## 8. Dùng traffic routing để triển khai canary

Canary deployment đưa phiên bản mới đến một phần lưu lượng nhỏ trước khi mở rộng. Một quy trình có thể gồm:

1. Triển khai phiên bản mới và xác minh instance vượt qua readiness.
2. Thêm backend mới vào pool nhưng đặt trọng số ban đầu rất thấp hoặc chỉ cho cohort nội bộ truy cập.
3. Theo dõi health, tỷ lệ lỗi, latency, saturation và chỉ số nghiệp vụ của stable so với canary.
4. Nếu các chỉ số đạt ngưỡng trong khoảng quan sát, tăng dần trọng số hoặc số cohort.
5. Nếu có ngưỡng vi phạm, dừng mở rộng và chuyển lưu lượng về stable.
6. Khi phiên bản mới đạt tiêu chí và đủ thời gian quan sát, chuyển toàn bộ traffic theo kế hoạch và giữ bản trước trong cửa sổ rollback.

```mermaid
flowchart TD
    A[Deploy canary and pass readiness] --> B[Route internal cohort or 1% traffic]
    B --> C[Compare canary and stable signals]
    C --> D{Metrics within guardrails?}
    D -- Yes --> E[Increase traffic gradually]
    E --> F{Target reached?}
    F -- No --> C
    F -- Yes --> G[Complete rollout]
    D -- No --> H[Stop rollout and route to stable]
```

Guardrail nên gồm cả tín hiệu kỹ thuật và nghiệp vụ. Tỷ lệ HTTP 5xx, latency p95/p99, restart và CPU có thể phát hiện vấn đề hạ tầng; tỷ lệ thanh toán thành công, đơn hàng hoàn tất hoặc message xử lý trễ phản ánh tác động đến chức năng. Chỉ số cần được phân đoạn theo version để không để số liệu stable che khuất lỗi canary.

## 9. Blue-green routing và chuyển đổi phiên bản

Blue-green duy trì hai môi trường hoặc pool backend: một pool đang phục vụ và một pool đã được chuẩn bị cho phiên bản mới. Sau khi green vượt qua kiểm tra, router chuyển lưu lượng từ blue sang green. Có thể chuyển một lần hoặc theo tỷ lệ tăng dần tùy khả năng của nền tảng.

Ưu điểm là hai pool tách biệt và việc chuyển traffic có thể nhanh. Tuy nhiên, cần đủ capacity để chạy song song, dữ liệu và schema phải tương thích với cả hai phiên bản trong thời gian chuyển đổi, và session có thể bị ảnh hưởng khi đổi backend. Nếu green có lỗi sau khi nhận traffic, route có thể quay về blue chỉ khi trạng thái dữ liệu và API vẫn tương thích.

Blue-green routing cần quản lý rõ pool nào là active, pool nào là candidate và điều kiện để đổi vai trò. Không nên chỉ dựa vào nhãn màu hoặc tên alias nếu trạng thái backend không được ghi nhận nhất quán trong control plane.

## 10. Health-aware routing, failover và fallback

Router cần loại backend không đủ điều kiện khỏi pool nhận traffic. Readiness thường được dùng để xác định instance có thể phục vụ request mới; health check và outlier detection có thể phát hiện backend liên tục trả lỗi hoặc có latency bất thường.

Một số cơ chế thường gặp:

- **Readiness-based endpoint selection:** chỉ đưa instance ready vào pool.
- **Outlier detection:** tạm thời loại backend có tỷ lệ lỗi hoặc timeout bất thường.
- **Circuit breaker:** ngăn gửi thêm request đến dependency hoặc backend đang thất bại trong một khoảng thời gian.
- **Retry có giới hạn:** thử lại request phù hợp trên backend khác khi lỗi có thể retry an toàn.
- **Fallback:** chuyển đến phiên bản hoặc vùng khác khi backend chính không đáp ứng.

Retry cần thận trọng với request ghi dữ liệu. Nếu backend đã commit nhưng response bị mất, retry có thể tạo tác dụng phụ trùng. Chỉ retry khi request idempotent, có idempotency key hoặc cơ chế xác định kết quả thao tác.

Fallback cũng cần giữ đúng ranh giới môi trường và dữ liệu. Không được chuyển request production sang staging chỉ vì staging còn khỏe. Nếu không có backend production hợp lệ, từ chối request có kiểm soát thường an toàn hơn route sang một môi trường chứa dữ liệu hoặc quyền khác.

## 11. Thay đổi route và tính nhất quán của cấu hình

Routing rule thường được lưu trong control plane, gateway config hoặc service mesh policy. Khi thay đổi trọng số, cohort hoặc backend pool, cần biết thay đổi đã được phân phối đến những proxy nào và có hiệu lực từ thời điểm nào.

Các vấn đề cần xem xét:

- Cấu hình được validate trước khi publish hay không?
- Thay đổi được áp dụng nguyên tử hay từng phần trên nhiều proxy?
- Có thể rollback revision route trước đó không?
- DNS TTL, connection reuse và cache có làm request tiếp tục đi theo route cũ không?
- Nếu control plane tạm thời không truy cập được, data plane giữ cấu hình gần nhất hay từ chối route mới?
- Ai có quyền thay đổi route production và thao tác có được audit không?

Nên version hóa routing policy và lưu lịch sử thay đổi cùng release ID. Với thay đổi có phạm vi lớn, áp dụng trước ở một gateway hoặc cohort nhỏ, xác minh kết quả rồi mới mở rộng. Rule mặc định cần rõ ràng; nếu không có rule phù hợp, hệ thống nên xử lý theo policy fail-closed hoặc route ổn định đã được xác định, tránh chọn backend ngẫu nhiên.

## 12. Quan sát lưu lượng theo môi trường, phiên bản và cohort

Để đánh giá routing, cần biết request thực tế đã đi đến đâu. Log, metric và trace nên ghi nhận các thuộc tính thích hợp:

- Environment và region đích.
- Release ID hoặc version của backend.
- Route rule hoặc routing policy revision đã áp dụng.
- Cohort hoặc tenant group ở dạng không nhạy cảm và được phép ghi nhận.
- Backend được chọn, trạng thái response và latency.
- Lý do fallback, retry hoặc backend bị loại khỏi pool.

Các metric quan trọng gồm request count theo version, error rate, latency p50/p95/p99, timeout, retry, saturation, số session bị ngắt và chỉ số nghiệp vụ. Nên so sánh stable và canary trong cùng khoảng thời gian, cùng loại request và nhóm người dùng tương đương.

Không nên đưa user ID, email hoặc token vào metric label vì làm tăng cardinality và có thể lộ thông tin cá nhân. Dùng cohort ID hoặc tenant group đã được kiểm soát, và chỉ ghi định danh chi tiết trong hệ thống log có quyền truy cập phù hợp khi thật sự cần.

## 13. Ví dụ: route 5% tenant sang Orders API phiên bản mới

Giả sử `orders-api:3.4.0` được triển khai song song với `3.3.x`. Nhóm muốn thử nghiệm phiên bản mới với 5% tenant production trước khi mở rộng.

Gateway xác thực request, lấy tenant ID từ identity context đáng tin cậy và ánh xạ tenant vào cohort ổn định. Các tenant thuộc bucket thử nghiệm được route đến pool `orders-api-3.4.0`; phần còn lại đến pool `orders-api-3.3.x`. Cả hai pool dùng schema database tương thích trong giai đoạn rollout và được theo dõi bằng metric tách theo version.

Ban đầu, nhóm chỉ bật cohort cho tài khoản nội bộ. Sau khi xác nhận request, quyền và dữ liệu hoạt động đúng, nhóm mở rộng đến 5% tenant. Dashboard so sánh tỷ lệ tạo đơn thành công, lỗi 5xx, latency và số lần retry giữa hai phiên bản. Nếu canary vượt ngưỡng lỗi hoặc tỷ lệ đơn hàng thất bại tăng, gateway đưa cohort thử nghiệm trở lại stable và giữ lại trace để điều tra.

Khi kết quả ổn định trong thời gian quan sát đã định, nhóm tăng cohort theo từng bước. Sau khi hoàn tất, route mặc định chuyển sang `3.4.0`; phiên bản `3.3.x` vẫn được giữ trong cửa sổ rollback. Việc loại bỏ backend cũ chỉ diễn ra sau khi nhóm xác nhận không còn session hoặc tác vụ phụ thuộc và dữ liệu tương thích với kế hoạch phục hồi.

## 14. Các lỗi định tuyến thường gặp

**Route theo header do client tự đặt:** người dùng có thể tự chọn cohort hoặc backend không được phép. Cần xác thực thuộc tính tại gateway và loại bỏ header không đáng tin cậy.

**Chỉ thay DNS để canary:** cache và kết nối giữ lâu khiến tỷ lệ traffic không chính xác hoặc thay đổi chậm. Dùng cơ chế routing ở lớp hỗ trợ điều khiển request nếu cần phân phối chính xác hơn.

**Trọng số không phản ánh capacity:** canary ít tài nguyên nhận tải vượt khả năng. Cần đặt weight theo năng lực và quan sát saturation.

**Không giữ cohort ổn định:** cùng một người dùng liên tục đổi phiên bản giữa các request, gây lỗi session hoặc kết quả thử nghiệm không nhất quán. Dùng định danh ổn định và cơ chế assignment đáng tin cậy.

**Metric không phân biệt version:** lỗi canary bị hòa vào số liệu toàn hệ thống. Phân đoạn theo version, cohort và loại request.

**Fallback vượt ranh giới môi trường:** request production bị route sang staging hoặc vùng dữ liệu không tương thích. Fallback phải bị giới hạn trong tập backend được phép của cùng môi trường và policy dữ liệu.

**Route mới được publish không đồng bộ:** một số proxy dùng rule mới, số khác dùng rule cũ. Version hóa policy, theo dõi propagation và có bước xác nhận trước khi tăng traffic.

## 15. Checklist trước khi thay đổi traffic routing

Trước khi chuyển lưu lượng sang phiên bản hoặc cohort mới, cần xác nhận:

- Hostname, environment ID, region và backend pool trỏ đúng môi trường.
- Backend mới đã vượt readiness và có đủ capacity cho trọng số dự kiến.
- Artifact/version được định danh rõ và gắn với release record.
- Rule theo header, cookie hoặc tenant dùng thuộc tính đã xác thực.
- Cohort assignment ổn định và không thay thế authorization ở backend.
- Stable và canary tương thích với dữ liệu, API và message trong cửa sổ cùng tồn tại.
- Có ngưỡng tăng/giảm traffic và điều kiện dừng dựa trên metric kỹ thuật lẫn nghiệp vụ.
- Retry chỉ áp dụng cho thao tác có thể retry an toàn.
- Fallback không vượt ranh giới môi trường hoặc quyền dữ liệu.
- Routing policy có version, audit trail và cách quay lại revision trước.
- Dashboard phân biệt request theo version, environment và cohort mà không lộ dữ liệu nhạy cảm.
- Đã kiểm tra propagation, DNS/cache và hành vi khi backend bị loại khỏi pool.

Định tuyến theo môi trường, phiên bản và nhóm người dùng cho phép nhóm điều khiển phạm vi của mỗi lần phát hành. Khi route được xác thực, có trọng số phù hợp, cohort ổn định, health-aware và được quan sát theo phiên bản, traffic có thể chuyển dần sang bản mới với khả năng phát hiện lỗi và phục hồi rõ ràng.
