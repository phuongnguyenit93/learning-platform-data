# Điều chỉnh tiêu chí cho ứng dụng cũ thiếu tài liệu và kiểm thử

Một ứng dụng cũ có thể đang xử lý giao dịch quan trọng mỗi ngày nhưng gần như không có tài liệu kiến trúc, test tự động hoặc quy trình release được chuẩn hóa. Người hiểu hệ thống có thể đã rời nhóm; cách triển khai dựa vào script thủ công; một số batch job chạy ngoài lịch phát hành; schema database thay đổi qua nhiều năm; chỉ có một vài dashboard tổng quát. Khi chuẩn bị đưa ứng dụng vào production mới, chuyển sang nhóm vận hành khác hoặc thực hiện một thay đổi lớn, checklist readiness tiêu chuẩn có thể yêu cầu những bằng chứng mà hệ thống chưa từng tạo ra.

Trong tình huống này, điều chỉnh tiêu chí không có nghĩa là hạ thấp mức an toàn để kịp go-live. Cần chuyển từ yêu cầu hình thức sang các kết quả vận hành phải chứng minh: biết phạm vi và owner, hiểu luồng nghiệp vụ quan trọng, phát hiện được lỗi, giới hạn tác động, bảo vệ dữ liệu, khôi phục được trong giới hạn đã thống nhất và có người đủ quyền xử lý sự cố. Nếu một bằng chứng tiêu chuẩn không thể có ngay, nhóm cần xác định bằng chứng thay thế nào đủ tin cậy, kiểm soát bù nào đang hoạt động và rủi ro nào phải được người có thẩm quyền chấp nhận.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, Operational Readiness Review (ORR) đánh giá khả năng một dịch vụ được đưa vào production và bàn giao an toàn dựa trên ownership, SLI/SLO, capacity, alerting, runbook, incident response và continuity. Với ứng dụng cũ thiếu tài liệu và kiểm thử, ORR cần làm rõ điều gì đã biết, điều gì mới chỉ là giả định, điều gì chưa thể kiểm chứng và bằng chứng tối thiểu nào phải có trước khi triển khai. Mục tiêu là tạo ra một quyết định có căn cứ, có giới hạn và có thể xem xét lại.

## 1. Tình huống và quyết định cần đưa ra

### 1.1. Bối cảnh ứng dụng

Giả sử một hệ thống quản lý đơn hàng nội bộ đã chạy nhiều năm:

- Ứng dụng là một monolith, triển khai trên hai máy ảo.
- Mã nguồn có trong repository nhưng thiếu sơ đồ component và dependency.
- Một số cấu hình production nằm trong file trên máy chủ.
- Database có nhiều bảng lịch sử, một số cột không có owner rõ ràng.
- Test tự động chỉ bao phủ một vài helper; luồng đặt hàng không có end-to-end test.
- Một batch job đồng bộ đơn hàng chạy bằng scheduler của hệ điều hành.
- Dashboard chỉ có CPU, memory và số request; chưa có SLI nghiệp vụ.
- Runbook ghi vài lệnh restart nhưng không mô tả điều kiện, tác động hoặc rollback.
- Người vận hành cũ biết cách xử lý nhưng không có backup owner.

Nhóm cần chuyển dịch vụ sang hạ tầng mới và đưa nhóm Operations vào trực. Go-live plan yêu cầu artifact, cấu hình, dữ liệu, quyền, alert, runbook và recovery evidence.

### 1.2. Vì sao checklist tiêu chuẩn chưa đủ

Checklist có thể yêu cầu architecture diagram, integration test, load test, restore test, access review và incident exercise. Ứng dụng hiện tại thiếu một số đầu vào để thực hiện ngay. Nếu chỉ đánh dấu các mục này là Not Applicable hoặc chấp nhận bằng lời, ORR không có cơ sở kết luận readiness.

Ngược lại, yêu cầu viết lại toàn bộ ứng dụng và xây đầy đủ test suite trước khi thay đổi hạ tầng có thể không khả thi và cũng không tự động giảm rủi ro trong thời gian chuyển tiếp. Cần chia nhỏ phạm vi theo criticality và tạo evidence đủ mạnh cho từng claim.

### 1.3. Các quyết định phải được trả lời

1. Ứng dụng thực sự làm gì và luồng nghiệp vụ nào không được phép hỏng?
2. Thành phần, dữ liệu, scheduler và dependency nào có thể ảnh hưởng go-live?
3. Những hành vi nào đã được xác minh, những hành vi nào mới chỉ được suy đoán?
4. Có thể chứng minh release an toàn bằng smoke, characterization hoặc kiểm thử thủ công có kiểm soát không?
5. Có thể phát hiện lỗi và dừng rollout trước khi tác động lan rộng không?
6. Có thể restore hoặc rollback trong điều kiện thực tế không?
7. Nhóm nhận có quyền, công cụ và runbook để xử lý incident không?
8. Khoảng trống còn lại có nằm trong risk appetite và có đúng authority chấp nhận không?

## 2. Nguyên tắc điều chỉnh tiêu chí

Tiêu chí readiness cần phù hợp với mức rủi ro, nhưng các kết quả an toàn cốt lõi vẫn phải được chứng minh.

### 2.1. Điều chỉnh cách chứng minh, không tùy tiện bỏ mục tiêu kiểm soát

Ví dụ:

| Yêu cầu tiêu chuẩn | Khó khăn của ứng dụng cũ | Bằng chứng thay thế có thể xem xét |
|---|---|---|
| Architecture diagram được duy trì | Không có sơ đồ hiện tại | Tạo dependency map tối thiểu từ cấu hình, network flow, process và xác nhận của owner |
| Automated end-to-end suite | Không có test harness | Characterization test cho journey quan trọng, synthetic transaction và manual witnessed test |
| Load test theo production profile | Không có môi trường tương đương | Đo production baseline, kiểm tra capacity thành phần và chạy test có giới hạn trên môi trường đại diện |
| Runbook được diễn tập | Runbook chỉ có lệnh restart | Reverse walkthrough, thao tác read-only, game day có kiểm soát và ghi lại kết quả |
| Restore test mới nhất | Chưa từng restore đầy đủ | Tạo restore rehearsal có cô lập, xác minh dữ liệu và đo RTO/RPO trước khi chấp nhận rủi ro |
| Access review | Quyền cấp thủ công qua nhóm cũ | Export quyền hiện tại, đối chiếu role, test positive/negative và xác nhận owner |

Bằng chứng thay thế phải hỗ trợ cùng một claim. Ví dụ, screenshot của dashboard không thay thế được restore test nếu claim là dữ liệu có thể khôi phục.

### 2.2. Không hạ thấp các điều kiện bắt buộc

Không được bỏ qua hoặc miễn trừ theo quyết định thông thường đối với:

- Nghĩa vụ pháp lý, hợp đồng hoặc regulatory control bắt buộc.
- Kiểm soát an toàn hoặc bảo vệ dữ liệu có mức tác động nghiêm trọng.
- Xác định người chịu trách nhiệm và authority.
- Bảo vệ secret, credential và quyền production.
- Khả năng ngăn hoặc giới hạn tác động khi phát hiện lỗi.
- Cơ chế khôi phục dữ liệu quan trọng theo yêu cầu đã cam kết.

Nếu chưa thể chứng minh một điều kiện bắt buộc, kết quả là blocker hoặc phải đi theo quy trình ngoại lệ chính thức nếu policy cho phép. Không đổi tên một blocker thành “technical debt” để vượt gate.

### 2.3. Phân biệt thiếu tài liệu với thiếu kiểm soát

Không có tài liệu chưa chắc có nghĩa là không có kiểm soát. Một quyền có thể được quản lý qua IAM dù không có access matrix; một backup có thể chạy tự động dù không có runbook. Tuy nhiên, nếu không thể xác minh nguồn và hiệu lực, tổ chức chưa có đủ evidence để dựa vào kiểm soát đó.

Ngược lại, có tài liệu không chứng minh kiểm soát hoạt động. Một runbook chưa từng thử, một sơ đồ không khớp production hoặc một policy không được enforce chỉ là mô tả.

### 2.4. Tách baseline hiện trạng khỏi mục tiêu tương lai

Ghi rõ:

- **Current state:** điều đang chạy và đã quan sát được.
- **Target state:** trạng thái mong muốn sau cải tiến.
- **Go-live minimum:** điều kiện tối thiểu cần đạt cho lần triển khai hiện tại.
- **Follow-up action:** phần sẽ hoàn thiện sau go-live, nếu được chấp nhận.

Không ghi một tính năng dự kiến hoặc một test đang lên kế hoạch như thể đã tồn tại.

## 3. Bước đầu: khám phá ứng dụng và giảm vùng chưa biết

Trước khi đặt tiêu chí test, cần hiểu hệ thống đang vận hành. Discovery có thể dùng dữ liệu từ repository, deployment, process, network, database, logs, scheduler và người hiểu nghiệp vụ.

### 3.1. Lập inventory thành phần

Ghi:

- Application process, service, worker và phiên bản runtime.
- Host/VM/container, operating system và deployment unit.
- Database, schema, table quan trọng và database account.
- Queue, file share, object storage và batch input/output.
- Scheduler, cron, Windows Task Scheduler hoặc job runner.
- DNS, load balancer, firewall, certificate và network route.
- External API, vendor, identity provider và secrets manager.
- Monitoring, log collector, backup agent và deployment tooling.
- Script thủ công, scheduled task và tài khoản service.

Không giả định mọi dependency đều nằm trong repository. Một job chạy ngoài ứng dụng có thể là thành phần bắt buộc của business flow.

### 3.2. Thu thập bằng chứng từ runtime

Có thể bắt đầu bằng các thao tác chỉ đọc:

- Liệt kê process, service và listening port.
- Xem deployment manifest và service configuration.
- Kiểm tra scheduler/job history.
- Đọc application log và audit log trong khoảng thời gian đại diện.
- Xem database connection, query history và schema metadata theo quyền.
- Kiểm tra DNS, network flow và dependency endpoint.
- Xem alert, incident và change history.

Mọi truy vấn cần theo access policy và tránh thu thập secret hoặc dữ liệu cá nhân không cần thiết. Ghi thời điểm, nguồn và giới hạn quan sát.

### 3.3. Phỏng vấn người vận hành và người dùng nghiệp vụ

Hỏi người vận hành:

- Những thao tác nào được làm mỗi ngày, tuần và tháng?
- Có bước nào chỉ một người biết?
- Khi ứng dụng chậm hoặc không nhận đơn, họ kiểm tra gì đầu tiên?
- Job nào cần chạy lại thủ công?
- Có thao tác nào tuyệt đối không được lặp?
- Khi nào phải gọi DBA, network hoặc vendor?

Hỏi business owner:

- Luồng nào tạo doanh thu hoặc nghĩa vụ quan trọng?
- Đơn hàng có thể ở trạng thái nào?
- Có thể chấp nhận chậm bao lâu?
- Mất hoặc trùng dữ liệu gây hậu quả gì?
- Thời điểm nào trong ngày có tải hoặc batch cao?

Phỏng vấn tạo giả thuyết và bối cảnh. Cần xác minh các phát biểu quan trọng bằng logs, configuration, data sample hoặc exercise.

### 3.4. Lập dependency map tối thiểu

~~~mermaid
flowchart LR
    U[Nhân viên / hệ thống gọi API] --> W[Web / application monolith]
    W --> D[(Order database)]
    W --> Q[Queue hoặc file exchange]
    J[Scheduled sync job] --> D
    J --> V[External partner API]
    W --> I[Identity / secrets]
    W --> O[Logs và monitoring]
    J --> O
~~~

Sơ đồ ban đầu có thể chưa đầy đủ. Gắn nhãn Confirmed, Inferred hoặc Unknown cho từng dependency. Không trình bày dependency suy đoán như sự thật đã xác minh.

### 3.5. Tạo unknown register

| ID | Điều chưa biết | Ảnh hưởng nếu sai | Cách xác minh | Owner |
|---|---|---|---|---|
| U-01 | Batch job có chạy trước khi API mở không | Đơn hàng đồng bộ trễ hoặc trùng | Kiểm tra scheduler và log lịch sử | Operations |
| U-02 | Có consumer khác ghi vào bảng order không | Migration làm hỏng consumer ẩn | DB metadata, query history, phỏng vấn owner | DBA |
| U-03 | Credential nào gọi vendor API | Job không chạy sau cutover | Audit secret reference và identity | Integration Owner |
| U-04 | Có thể restore database trong RTO không | Không khôi phục được dữ liệu | Restore rehearsal | DBA |
| U-05 | Có thể rollback sau schema change không | Application cũ không tương thích | Migration review và rehearsal | Engineering |

Unknown register giúp phân biệt khoảng trống kiến thức với lỗi đã xác nhận. Ưu tiên xác minh unknown có impact cao trước.

## 4. Phân loại rủi ro và chọn phạm vi readiness

Không phải mọi chức năng legacy đều có cùng mức độ quan trọng. Phân loại theo tác động người dùng, dữ liệu, security và khả năng khôi phục.

### 4.1. Chia luồng theo criticality

Ví dụ cho hệ thống đơn hàng:

| Journey | Tác động nếu lỗi | Mức ưu tiên |
|---|---|---|
| Tạo đơn hàng | Không tiếp nhận được giao dịch | Critical |
| Cập nhật trạng thái thanh toán | Trạng thái sai, có thể ghi nhận trùng | Critical |
| Đồng bộ đơn hàng sang đối tác | Chậm xử lý hoặc thất lạc đơn | High |
| Tra cứu lịch sử | Hạn chế khả năng hỗ trợ | Medium |
| Báo cáo nội bộ | Có thể trì hoãn một khoảng thời gian | Low/Medium |

Mức cụ thể phải được Business Owner và Service Owner xác nhận. Không suy ra criticality chỉ từ tần suất sử dụng.

### 4.2. Đánh giá rủi ro theo chiều

Xem xét:

- Availability: người dùng có thực hiện được journey không?
- Data integrity: có mất, trùng, sai hoặc đảo thứ tự dữ liệu không?
- Security/privacy: có lộ dữ liệu hoặc truy cập trái phép không?
- Capacity: có quá tải khi peak hoặc batch chạy đồng thời không?
- Recovery: có restore/rollback được trong RTO/RPO không?
- Detectability: có biết lỗi xảy ra trước khi người dùng báo không?
- Operability: người trực có công cụ, quyền và kiến thức để xử lý không?

### 4.3. Ma trận chọn mức kiểm tra

| Mức rủi ro | Bằng chứng tối thiểu cần cân nhắc | Cách triển khai |
|---|---|---|
| Critical | Characterization/acceptance test cho journey, data integrity, backup/restore, access, alert và rollback evidence | Gate bắt buộc; test có người chứng kiến và lưu kết quả |
| High | Integration/contract test, dependency health, runbook walkthrough, capacity evidence | Targeted test và staged rollout |
| Medium | Smoke test, log/metric review, owner confirmation | Kiểm tra theo phạm vi thay đổi |
| Low | Config/document review và basic health check | Review theo policy |

Đây là khung tham khảo. Dùng risk policy và service tier của tổ chức nếu đã có. Một lỗi có impact nghiêm trọng không được hạ xuống chỉ vì xác suất chưa rõ.

### 4.4. Xác định go-live minimum

Go-live minimum là tập điều kiện phải đạt để triển khai an toàn trong phạm vi cụ thể. Với ứng dụng legacy, nó có thể khác về phương pháp so với ứng dụng mới, nhưng phải chứng minh các kết quả sau:

- Đúng artifact và cấu hình.
- Biết luồng nghiệp vụ critical và dependency.
- Có kiểm tra chức năng tối thiểu cho các journey critical.
- Có dữ liệu và migration an toàn.
- Có quyền truy cập được quản lý và audit.
- Có tín hiệu phát hiện lỗi và người nhận alert.
- Có cách dừng rollout và giới hạn blast radius.
- Có recovery path được kiểm tra phù hợp với criticality.
- Có owner và runbook cho incident.

## 5. Xây dựng bằng chứng chức năng khi không có test suite

Khi không có automated test, nhóm có thể tạo test có phạm vi hẹp dựa trên hành vi đang được xác nhận. Trước tiên cần biết hệ thống đang làm gì, sau đó mới xác định hành vi nào phải được giữ.

### 5.1. Characterization test

Characterization test ghi lại hành vi hiện tại của ứng dụng bằng input và output quan sát được. Nó hữu ích khi chưa có specification đầy đủ.

Ví dụ:

- Input: một đơn hàng hợp lệ với một sản phẩm.
- Hành động: gọi API tạo đơn.
- Quan sát: HTTP status, order ID, trạng thái trong database, event phát ra.
- Expected behavior: một đơn hàng được tạo, trạng thái ban đầu đúng, không có event trùng.

Hành vi hiện tại chưa chắc là hành vi đúng về nghiệp vụ. Business Owner cần xác nhận expected outcome; không đóng băng một bug lịch sử thành acceptance criteria.

### 5.2. Chọn các journey có giá trị cao

Ưu tiên:

1. Tạo giao dịch/đơn hàng.
2. Xác nhận hoặc cập nhật trạng thái.
3. Gửi/nhận dữ liệu từ dependency critical.
4. Hủy hoặc hoàn tác giao dịch nếu có.
5. Tra cứu trạng thái để hỗ trợ incident.
6. Chạy batch/job thiết yếu.

Không cần viết test cho mọi màn hình trước go-live nếu rủi ro thấp và không ảnh hưởng gate. Nhưng các luồng critical cần có bằng chứng cụ thể.

### 5.3. Test thủ công có kiểm soát

Một manual test có thể là evidence nếu có:

- Test case ID và mục tiêu.
- Environment và version.
- Test account/data đã được phê duyệt.
- Preconditions.
- Steps rõ ràng.
- Expected result.
- Actual result.
- Screenshot/log/reference đã làm sạch.
- Người thực hiện và witness/reviewer.
- Defect hoặc limitation.

Không dùng câu “đã test bằng tay và thấy ổn” làm kết quả. Ghi đủ để người khác có thể lặp lại.

### 5.4. Contract test cho dependency

Nếu ứng dụng gọi vendor hoặc hệ thống khác, kiểm tra:

- Endpoint và authentication.
- Request/response schema.
- Error code và timeout.
- Rate limit và retry semantics.
- Idempotency và duplicate handling.
- Version compatibility.
- Hành vi khi dependency unavailable.

Có thể tạo test harness nhỏ chỉ cho các contract quan trọng, không cần xây framework lớn trước khi có evidence.

### 5.5. Smoke test sau deploy

Smoke test xác nhận ứng dụng có thể khởi động và thực hiện một số thao tác cơ bản. Nó nên:

- Dùng test account và dữ liệu không gây side effect thật.
- Kiểm tra health endpoint và dependency cơ bản.
- Xác minh một journey quan trọng theo cách an toàn.
- Có timeout và stop condition.
- Có kết quả được lưu theo release ID.

Smoke test không thay thế regression, load, security hoặc recovery test.

## 6. Xây dựng baseline khi không có SLI/SLO

Không thể đặt SLO đáng tin cậy chỉ bằng cách chọn một con số đẹp. Với ứng dụng cũ, bắt đầu từ user journey và dữ liệu thực tế, sau đó xây baseline có giới hạn.

### 6.1. Chọn SLI nghiệp vụ

Ví dụ:

| Journey | SLI có thể đo | Nguồn |
|---|---|---|
| Tạo đơn | Tỷ lệ tạo đơn hợp lệ thành công | Application log/transaction record |
| Thanh toán | Tỷ lệ giao dịch có trạng thái xác định đúng hạn | Payment record và reconciliation |
| Đồng bộ | Tỷ lệ đơn được gửi/acknowledge đúng hạn | Job log, partner response |
| Tra cứu | Tỷ lệ truy vấn thành công và latency | Access log/APM |

Nếu chưa có metric trực tiếp, có thể bắt đầu bằng log query hoặc synthetic check có kiểm soát. Ghi rõ giới hạn và cách tính.

### 6.2. Thu thập baseline

Chọn khoảng thời gian đại diện có:

- Ngày thường và giờ cao điểm.
- Batch window.
- Cuối tuần hoặc kỳ nghiệp vụ đặc biệt nếu có.
- Lỗi và maintenance đã biết.

Ghi availability, latency, error rate, throughput, queue age, job duration và data reconciliation. Một tuần không đại diện cho mùa cao điểm nếu workload theo mùa.

### 6.3. Tách baseline khỏi SLO

Baseline mô tả điều đang quan sát. SLO là mục tiêu được owner phê duyệt. Nếu baseline cho thấy availability 98.5%, không tự động đặt SLO 98.5% hoặc 99.9%; cần xem user need, service tier, cost và khả năng cải thiện.

Trong giai đoạn đầu, có thể dùng operational threshold và error budget policy tạm thời đã được phê duyệt, kèm ngày review. Không tuyên bố có SLO chính thức khi chưa có owner và định nghĩa đo lường.

### 6.4. Alert theo hành động

Với mỗi alert, ghi:

- Tín hiệu và điều kiện.
- User impact hoặc risk được phát hiện.
- Severity và route.
- Runbook.
- Owner và escalation.
- Expected response.

Alert CPU cao đơn lẻ có thể không phản ánh lỗi người dùng. Kết hợp business SLI với resource metric để tránh bỏ sót và giảm noise.

## 7. Kiểm tra dữ liệu và migration cho hệ thống lâu năm

Legacy database thường có schema phức tạp, dữ liệu lịch sử và consumer không được tài liệu hóa. Đây là nơi cần thận trọng nhất khi thay đổi.

### 7.1. Xác định data ownership

Ghi:

- Database/schema và owner.
- Bảng hoặc aggregate quan trọng.
- Data classification và retention.
- Application/job nào đọc hoặc ghi.
- External consumer và reporting dependency.
- Key, constraint, trigger, stored procedure và scheduled maintenance.
- Backup, replication và restore location.

Nếu chưa biết consumer nào sử dụng một bảng, không xóa hoặc đổi schema dựa trên giả định rằng bảng không còn dùng.

### 7.2. Kiểm tra dữ liệu trước cutover

Chọn kiểm tra:

- Row count theo partition hoặc business date.
- Null/duplicate và uniqueness.
- Referential integrity.
- Tổng số tiền hoặc số lượng theo control total.
- Trạng thái giao dịch không hợp lệ.
- Data freshness và batch completeness.
- Sample đối chiếu giữa hệ thống nguồn/đích.

Định nghĩa tolerance và người xác nhận. Một row count bằng nhau không chứng minh mọi giá trị đều đúng.

### 7.3. Rehearsal migration

Chạy thử trên bản sao dữ liệu phù hợp hoặc dataset đã được làm sạch:

1. Xác nhận source snapshot và schema version.
2. Đo thời gian và tài nguyên trước migration.
3. Chạy script đúng version.
4. Kiểm tra lock, error và partial completion.
5. Đối soát dữ liệu theo business rule.
6. Kiểm tra ứng dụng cũ/mới tương thích trong giai đoạn chuyển.
7. Thử stop/resume hoặc recovery theo semantics.
8. Lưu output, duration, owner và finding.

### 7.4. Backup và restore không thể thay bằng lời cam kết

Với dữ liệu critical, cần evidence restore trên target cô lập và volume đủ đại diện. Xác nhận:

- Backup có đúng database và thời điểm.
- Key/permission có thể giải mã.
- Restore duration nằm trong RTO.
- Data loss nằm trong RPO.
- Application có thể đọc dữ liệu sau restore.
- Reconciliation không phát hiện sai lệch ngoài tolerance.

Nếu chưa thể restore test trước go-live, cần đánh giá đây có phải mandatory gate không. Với dữ liệu critical, thiếu khả năng khôi phục thường là blocker; không nên chấp nhận chỉ dựa trên việc backup job chạy xanh.

## 8. Điều chỉnh tiêu chí observability, runbook và incident response

Một ứng dụng không có tài liệu cần ưu tiên những thông tin giúp người trực phát hiện và khoanh vùng lỗi nhanh.

### 8.1. Observability minimum

Go-live minimum có thể gồm:

- Health/readiness signal có ý nghĩa.
- Log có timestamp, severity, service/version và correlation ID nếu khả thi.
- Metrics cho traffic, errors, latency và saturation.
- Business signal cho journey critical.
- Dashboard cho on-call.
- Alert critical có route và acknowledgement test.
- Retention đủ cho thời gian điều tra.

Nếu chưa có distributed tracing, có thể dùng correlation ID và log có cấu trúc làm bước đầu. Ghi rõ giới hạn traceability.

### 8.2. Runbook tối thiểu

Ít nhất cần runbook cho:

- Service không khởi động hoặc health check fail.
- Elevated error rate hoặc latency.
- Database connection exhaustion.
- Queue/job backlog hoặc job không chạy.
- External dependency timeout.
- Data inconsistency hoặc duplicate transaction.
- Rollback/recovery.
- Liên hệ incident owner và vendor.

Mỗi runbook ghi trigger, scope, precondition, lệnh hoặc thao tác, expected result, stop condition, rollback, escalation và evidence cần lưu.

### 8.3. Thay thế runbook đầy đủ bằng walkthrough có witness

Nếu runbook hiện tại thiếu chi tiết:

1. Người hiểu hệ thống thực hiện walkthrough.
2. Người vận hành mới ghi lại từng bước và câu hỏi.
3. Owner xác nhận lệnh và điều kiện.
4. Thử bước read-only hoặc mô phỏng trên môi trường phù hợp.
5. Ghi lại thời gian, lỗi và dependency cần hỗ trợ.
6. Cập nhật runbook.
7. Người khác thực hiện lại để xác nhận.

Không coi việc xem người cũ thao tác là đủ. Người nhận cần có khả năng tìm và thực hiện các bước chính.

### 8.4. Incident response

Xác định:

- Ai có quyền declare incident và chỉ định Incident Commander.
- Severity và tiêu chí escalation.
- Primary/secondary on-call.
- Incident channel và status update template.
- Service Owner, DBA, network, security và vendor contact.
- Quy trình lưu timeline, decision và evidence.
- Quy trình post-incident review.

Một contact list cần được test bằng thông báo có kiểm soát. Không công bố số điện thoại hoặc thông tin cá nhân rộng hơn phạm vi cần thiết.

## 9. Quyền truy cập và công cụ cho ứng dụng cũ

Ứng dụng legacy có thể dùng tài khoản service lâu năm, password tĩnh hoặc quyền admin cấp thủ công. Cần lập bản đồ quyền trước khi chuyển nhóm hoặc hạ tầng.

### 9.1. Inventory identity

Phân biệt:

- Human operator.
- Application service account.
- Batch/scheduler identity.
- Database user.
- Deployment identity.
- Vendor integration credential.
- Break-glass account.

Ghi owner, mục đích, resource scope, permission, nơi lưu secret, ngày rotate và cách revoke. Không ghi plaintext credential vào tài liệu.

### 9.2. Đánh giá quyền

- Quyền nào cần cho runtime?
- Quyền nào chỉ cần trong deployment hoặc migration?
- Có quyền admin hoặc wildcard không?
- Có tài khoản không rõ owner hoặc không còn sử dụng?
- Có thể chuyển sang named/workload identity không?
- Có audit cho privileged action không?
- Có đường truy cập khẩn cấp nếu SSO chính lỗi không?

Nếu chưa thể loại bỏ một quyền legacy ngay, ghi risk, giới hạn network/resource, giám sát sử dụng và thời hạn thay thế. Không để ngoại lệ không owner.

### 9.3. Kiểm tra công cụ từ góc nhìn người nhận

Operations cần xác minh:

- Truy cập host/console bằng account cá nhân.
- Xem được dashboard và logs.
- Có thể kiểm tra trạng thái service/job.
- Có thể tạo incident/ticket.
- Có thể nhận alert.
- Có thể tìm backup và runbook.
- Biết cách yêu cầu quyền đặc quyền.

Nếu thao tác chỉ hoạt động với tài khoản của người đã nghỉ hoặc người bàn giao, chưa thể coi tool access đã sẵn sàng.

## 10. Release, rollback và giới hạn blast radius

Với ứng dụng cũ ít test, release cần thận trọng hơn và chia nhỏ thay đổi để có thể quan sát và dừng sớm.

### 10.1. Chọn chiến lược triển khai

Tùy kiến trúc, cân nhắc:

- Blue/green nếu có thể chạy song song và chuyển traffic.
- Canary nếu có thể giới hạn người dùng hoặc tỷ lệ traffic.
- Rolling update nếu các version tương thích.
- Maintenance window nếu migration hoặc state không hỗ trợ coexistence.
- Dark launch/feature flag nếu có thể tắt capability mới.

Không chọn canary chỉ vì đây là best practice phổ biến. Nếu ứng dụng giữ session/state cục bộ hoặc version không tương thích schema, cần đánh giá trước.

### 10.2. Định nghĩa stop condition

Ví dụ:

- Business success rate giảm vượt ngưỡng.
- Error rate hoặc latency vượt guardrail.
- Data reconciliation phát hiện duplicate/missing record.
- Queue age tăng liên tục.
- Batch job không hoàn tất trong cửa sổ.
- Dependency timeout hoặc quota bị vượt.
- Không thể xác minh health sau một khoảng thời gian.

Ngưỡng cần lấy từ baseline và risk decision, không tự chọn tùy ý trong ngày triển khai.

### 10.3. Rollback không phải lúc nào cũng là deploy version cũ

Nếu database migration đã thay đổi schema hoặc dữ liệu, rollback application có thể không an toàn. Kế hoạch cần nêu:

- Thay đổi nào reversible.
- Thay đổi nào chỉ roll-forward.
- Có snapshot/backup trước bước khó đảo ngược không.
- Có thể giữ version cũ tương thích không.
- Cần pause job hoặc queue trước khi rollback không.
- Cách reconcile giao dịch phát sinh trong thời gian rollout.
- Ai quyết định rollback và ai thực hiện.

### 10.4. Giới hạn blast radius

Có thể giới hạn:

- Một region hoặc node pool.
- Một nhóm tenant hoặc người dùng nội bộ.
- Một tỷ lệ traffic.
- Một batch nhỏ.
- Một loại giao dịch.
- Một integration flag.

Sau mỗi bước, kiểm tra SLI, data consistency và dependency. Chỉ mở rộng khi điều kiện chấp nhận đạt.

## 11. Bằng chứng thay thế và kiểm soát bù

Khi không thể cung cấp bằng chứng tiêu chuẩn, cần giải thích rõ claim nào được hỗ trợ bởi phương pháp thay thế và phần nào vẫn chưa được chứng minh.

### 11.1. Các ví dụ evidence thay thế

| Khoảng trống | Bằng chứng thay thế có thể dùng | Giới hạn cần ghi |
|---|---|---|
| Không có architecture doc | Dependency discovery, network flow, process inventory và owner walkthrough | Có thể còn dependency ít sử dụng chưa phát hiện |
| Không có automated E2E | Characterization test, manual witnessed test, synthetic journey | Khó bao phủ tổ hợp input và regression rộng |
| Không có performance test | Production baseline, capacity model và bounded load test | Không chứng minh được tải vượt test envelope |
| Không có runbook đã diễn tập | Reverse walkthrough, read-only exercise và tabletop | Chưa chứng minh được mọi thao tác recovery |
| Không có access matrix | IAM export, role review và positive/negative test | Snapshot có thể nhanh chóng stale |
| Không có restore history | Restore rehearsal trên isolated target | Chỉ chứng minh scope, volume và thời điểm đã thử |
| Không có vendor assurance mới | Contract, vendor statement, incident history và integration-specific test | Không tương đương assurance report độc lập |

### 11.2. Compensating controls

Kiểm soát bù có thể gồm:

- Giới hạn traffic hoặc chức năng.
- Tăng giám sát và người trực trong support window.
- Manual approval cho thao tác high-risk.
- Read-only mode khi dependency không ổn định.
- Feature flag để disable một luồng.
- Batch nhỏ và checkpoint.
- Backup/snapshot trước thao tác khó đảo ngược.
- Network restriction hoặc temporary access review.
- Secondary contact và escalation path.

Control bù phải có owner, cách đo, thời hạn và test evidence. “Có người theo dõi sát” không phải control đủ cụ thể nếu không nêu người, thời gian, tín hiệu và hành động.

### 11.3. Khi nào evidence thay thế không đủ

Không dùng evidence thay thế nếu nó không hỗ trợ claim trọng yếu. Ví dụ:

- Log backup không chứng minh restore.
- Người vận hành nói “đã từng rollback” không chứng minh rollback với schema hiện tại.
- Đăng nhập thành công không chứng minh least privilege.
- Dashboard CPU xanh không chứng minh business transaction thành công.
- Vendor SLA không chứng minh integration của mình có fallback.

Khi không có phương pháp đủ tin cậy, ghi rõ chưa chứng minh và xử lý như blocker hoặc residual risk theo authority.

## 12. Ví dụ thực hành: chuẩn bị go-live cho ứng dụng quản lý đơn hàng

### 12.1. Phát hiện ban đầu

Nhóm discovery thấy:

- Monolith có hai instance.
- Database được dùng bởi API và batch job.
- Batch job chạy mỗi 15 phút, có lúc chạy kéo dài 20 phút.
- Không có alert khi job không chạy.
- Một script deploy sao chép file cấu hình lên máy chủ.
- Không có test cho luồng tạo và hủy đơn.
- Backup tự động có log success nhưng chưa có restore evidence gần đây.

### 12.2. Xếp ưu tiên

| Phát hiện | Rủi ro | Ưu tiên xử lý |
|---|---|---|
| Không biết batch có chạy trùng không | Duplicate hoặc mất đồng bộ đơn | Critical |
| Không có restore evidence | Không biết khả năng khôi phục dữ liệu | Critical |
| Config được copy thủ công | Sai endpoint/secret hoặc drift | High |
| Không có alert job failure | Phát hiện chậm | High |
| Không có test giao diện báo cáo | Lỗi báo cáo ít ảnh hưởng giao dịch | Medium |

### 12.3. Tiêu chí go-live được điều chỉnh

| Gate | Tiêu chí cho lần chuyển hiện tại | Evidence |
|---|---|---|
| Artifact | Xác định immutable build/package, source và checksum | Build record, digest/checksum |
| Config | Config production được version hóa, diff được review, không có secret plaintext | Config export và review |
| Order journey | Tạo, cập nhật và hủy đơn đạt acceptance test | Manual witnessed test và DB reconciliation |
| Batch | Không chạy trùng; có detection cho job không chạy/quá thời gian | Job history, lock/checkpoint test và alert test |
| Data recovery | Restore đạt RTO/RPO đã phê duyệt | Restore rehearsal và reconciliation |
| Access | Operations có quyền read/triage; privileged action có approval | Access matrix và positive/negative test |
| Monitoring | Có business SLI tối thiểu và page đến đúng on-call | Dashboard, synthetic và paging evidence |
| Rollback | Có phương án app rollback và data recovery phù hợp | Rehearsal, compatibility review |
| Ownership | Có Service Owner, Operations Lead, DBA và backup contact | Owner/RACI và handover sign-off |

Các tiêu chí trên cụ thể hơn theo hệ thống nhưng vẫn bảo vệ kết quả quan trọng. Nếu restore test không đạt hoặc batch có nguy cơ tạo giao dịch trùng mà chưa có containment, không nên go-live chỉ vì các mục khác đã pass.

### 12.4. Kế hoạch theo giai đoạn

1. **Discovery:** lập inventory, dependency map và unknown register.
2. **Baseline:** đo traffic, job duration, error rate và business success.
3. **Safety controls:** version hóa config, giới hạn quyền và thêm alert critical.
4. **Characterization:** kiểm tra các journey tạo/cập nhật/hủy đơn.
5. **Recovery:** rehearsal restore và xác nhận migration/rollback.
6. **Handover:** reverse walkthrough, access test và runbook.
7. **Canary/cutover:** chuyển phạm vi nhỏ, theo dõi stop condition.
8. **Stabilization:** tăng giám sát, xử lý finding và review readiness.

## 13. Mẫu decision record cho tiêu chí được điều chỉnh

Mỗi ngoại lệ hoặc tiêu chí thay thế cần được ghi rõ để người review hiểu vì sao chấp nhận.

~~~yaml
readiness_exception:
  id: ORR-LEGACY-EX-004
  service: order-management
  claim: "Critical order journeys are safe for the planned migration"
  standard_evidence:
    - "Automated end-to-end regression suite"
  constraint:
    - "Legacy application has no maintained E2E test harness"
  alternative_evidence:
    - "Witnessed characterization tests for create/update/cancel order"
    - "Database reconciliation against expected business outcomes"
    - "Canary synthetic transaction during cutover"
  limitations:
    - "Does not cover every historical data combination"
  compensating_controls:
    - "Limit initial traffic to approved cohort"
    - "Monitor order success and duplicate rate"
    - "Keep previous application version available"
  owner: "service-owner"
  approver: "approved-authority-from-policy"
  expiry: "REPLACE_WITH_APPROVED_DATE"
  reassessment_triggers:
    - "Schema or order workflow changes"
    - "Data reconciliation mismatch"
    - "Canary stop condition breached"
  status: "pending-approval"
~~~

Đây là mẫu cấu trúc, không phải ngoại lệ đã được phê duyệt. Owner và approver phải là người thật theo governance; không sao chép placeholder vào hồ sơ production.

### 13.1. Nội dung decision record

Decision record nên trả lời:

- Tiêu chí tiêu chuẩn nào không thể đáp ứng và vì sao?
- Claim hoặc control nào cần chứng minh?
- Bằng chứng thay thế là gì và giới hạn ra sao?
- Control bù nào giảm impact?
- Residual risk còn lại là gì?
- Ai chịu trách nhiệm theo dõi?
- Ai có authority chấp nhận?
- Thời hạn và trigger đánh giá lại?
- Điều kiện nào khiến go-live phải dừng?

### 13.2. Không biến exception thành trạng thái vĩnh viễn

Ngoại lệ phải có expiry hoặc review date. Nếu ứng dụng vẫn vận hành lâu dài, cần roadmap giảm khoảng trống như xây test tự động cho journey critical, hoàn thiện runbook, thay quyền tĩnh hoặc chuẩn hóa deployment.

## 14. Quyết định GO, CONDITIONAL GO hay NO-GO

Quyết định cần dựa trên gate, evidence và risk authority, không dựa vào số lượng checkbox đã hoàn thành.

### 14.1. GO

Chọn GO khi:

- Mandatory gate đạt.
- Evidence đủ tin cậy và đúng scope.
- Owner, access, monitoring và recovery sẵn sàng.
- Không còn blocker vượt risk appetite.
- Người nhận đã xác nhận khả năng vận hành.

### 14.2. CONDITIONAL GO

Chỉ xem xét khi policy cho phép và:

- Khoảng trống không vi phạm control bắt buộc.
- Phạm vi triển khai được giới hạn cụ thể.
- Có compensating control đã kiểm chứng.
- Risk authority chấp nhận bằng văn bản.
- Có owner, deadline, expiry và reassessment trigger.
- Có điều kiện dừng/rollback rõ.

Conditional GO không phải cách hợp thức hóa một hệ thống chưa có khả năng bảo vệ dữ liệu hoặc không thể ứng phó incident.

### 14.3. NO-GO

NO-GO khi:

- Không biết chính xác artifact hoặc config sẽ triển khai.
- Không có owner hoặc người có quyền xử lý incident.
- Không thể kiểm soát quyền production hoặc secret.
- Có rủi ro data loss nghiêm trọng mà chưa có recovery evidence.
- Không có cách phát hiện hoặc giới hạn tác động của lỗi critical.
- Migration có thể phá dữ liệu và không có phương án recovery.
- Mandatory control hoặc regulatory requirement chưa đạt.
- Risk vượt appetite hoặc chưa có authority chấp nhận.

### 14.4. Bảng quyết định

| Điều kiện | GO | Conditional GO | NO-GO |
|---|---|---|---|
| Artifact/config identity | Đúng và xác minh được | Không áp dụng cho thay đổi identity | Không xác định hoặc sai |
| Critical journey | Có evidence đạt | Có giới hạn và control bù đã duyệt | Không chứng minh hoặc lỗi |
| Data/recovery | Restore và integrity đạt | Chỉ khi policy cho phép và risk có thể chấp nhận | Nguy cơ mất dữ liệu không kiểm soát |
| Access/security | Least privilege và audit đạt | Ngoại lệ hẹp, có expiry và authority | Credential/permission không kiểm soát |
| Monitoring/incident | Detection và on-call hoạt động | Coverage giới hạn có phương án bù | Không thể phát hiện/ứng phó critical failure |
| Ownership | Rõ và receiving team xác nhận | Support window có điều kiện | Không có owner/authority |

## 15. Bài tập thực hành cho nhóm review

### Bài tập 1 — Phân loại unknown

Một ứng dụng legacy có ba script chạy trên máy chủ. Không ai chắc script nào tạo file gửi đối tác.

Yêu cầu:

1. Ghi các unknown cần xác minh.
2. Chọn nguồn evidence chỉ đọc.
3. Xác định business impact nếu script không chạy hoặc chạy hai lần.
4. Chỉ định owner và cách xác nhận.

Tiêu chí đạt: phân biệt được fact, inference và unknown; không tự chạy script trên production để “xem chuyện gì xảy ra”.

### Bài tập 2 — Chọn evidence thay thế

Ứng dụng không có automated E2E test nhưng luồng thanh toán là critical.

Yêu cầu:

1. Viết claim cần chứng minh.
2. Chọn characterization/manual witnessed test.
3. Xác định test data và side effect cần tránh.
4. Chọn reconciliation evidence.
5. Ghi limitation của phương pháp.

Tiêu chí đạt: evidence hỗ trợ đúng claim về giao dịch; không dùng screenshot giao diện làm bằng chứng duy nhất.

### Bài tập 3 — Quyết định về backup

Backup job chạy thành công hàng đêm nhưng chưa có restore test trong một năm. Database tăng gấp đôi dung lượng và KMS key vừa đổi.

Yêu cầu:

1. Xác định assumption nào mất hiệu lực.
2. Xác định restore scope và RTO/RPO.
3. Lập rehearsal plan.
4. Định nghĩa kết quả PASS/FAIL.
5. Đề xuất quyết định nếu restore không đạt.

Tiêu chí đạt: không coi backup success là restore proof; có test giải mã, integrity và application-level validation.

### Bài tập 4 — Đánh giá Conditional GO

Alert business metric chưa hoàn thiện nhưng có synthetic check và on-call manual watch trong một tuần đầu.

Yêu cầu:

1. Xác định claim nào chưa được hỗ trợ.
2. Đánh giá synthetic/manual watch có đủ coverage không.
3. Đặt giới hạn traffic và stop condition.
4. Chỉ định người trực, thời gian và escalation.
5. Ghi authority, expiry và trigger cho exception.

Tiêu chí đạt: điều kiện bù có thể đo, có người thực hiện và không thay thế mandatory gate.

## 16. Những lỗi thường gặp khi điều chỉnh tiêu chí

- **Hạ mọi tiêu chí xuống vì ứng dụng cũ:** làm mất ý nghĩa readiness. Điều chỉnh cách chứng minh theo claim và risk.
- **Đánh dấu Not Applicable để bỏ mục khó:** tạo khoảng trống không được quản lý. Dùng Blocked, Gap hoặc Exception đúng trạng thái.
- **Dùng lời xác nhận làm evidence duy nhất:** không thể tái lập hoặc review. Thu thập record, test và owner confirmation.
- **Coi hành vi hiện tại là hành vi đúng:** có thể đóng băng bug nghiệp vụ. Business Owner xác nhận expected outcome.
- **Test quá rộng nhưng không ưu tiên:** tốn thời gian mà bỏ sót journey critical. Bắt đầu từ impact và dependency.
- **Chỉ test happy path:** bỏ qua duplicate, timeout, retry và partial failure. Thêm negative/failure case cho luồng critical.
- **Không kiểm tra batch ngoài ứng dụng:** có thể bỏ sót dependency thiết yếu. Inventory scheduler, script và service account.
- **Coi backup job là bằng chứng recovery:** chưa biết restore có hoạt động. Thực hiện restore rehearsal.
- **Cấp quyền admin để xử lý thiếu hiểu biết:** tăng blast radius. Xác định task và role tối thiểu.
- **Không có stop condition:** lỗi có thể lan rộng trước khi nhóm phản ứng. Đặt ngưỡng và authority dừng.
- **Chấp nhận rủi ro không expiry:** ngoại lệ trở thành mặc định. Đặt ngày xem xét và trigger.
- **Không có kế hoạch giảm technical debt:** các gap tiếp tục tồn tại sau go-live. Gắn action, owner và milestone.

## 17. Bằng chứng cần có trong ORR

Với ứng dụng cũ thiếu tài liệu và test, ORR cần tập trung vào chất lượng lập luận và evidence thay thế.

| Hạng mục | Bằng chứng | Câu hỏi review |
|---|---|---|
| Service scope | Service overview, business journey, owner | Biết chính xác phạm vi và mức criticality chưa? |
| Discovery | Inventory, runtime observation, unknown register | Dependency và job ẩn đã được tìm kiếm thế nào? |
| Architecture | Dependency map có trạng thái confirmed/inferred/unknown | Bên nhận hiểu failure path và giới hạn chưa? |
| Functional behavior | Characterization/manual/contract/synthetic test | Journey critical có expected result được owner xác nhận không? |
| Data | Schema inventory, migration rehearsal, reconciliation | Có thể chứng minh integrity và compatibility không? |
| Recovery | Restore test, backup evidence, RTO/RPO | Có thể phục hồi dữ liệu trong giới hạn không? |
| Capacity | Baseline, workload profile, quota và test | Biết giới hạn hiện tại và blast radius chưa? |
| Access | Identity inventory, role review, positive/negative test | Quyền production có được kiểm soát và audit không? |
| Observability | Business SLI, dashboard, alert delivery test | Có phát hiện được lỗi ảnh hưởng người dùng không? |
| Runbook | Walkthrough/reverse shadowing và exercise result | Nhóm nhận có thể thực hiện thao tác an toàn không? |
| Rollout safety | Canary plan, stop condition, rollback/recovery | Có thể dừng trước khi lỗi lan rộng không? |
| Exceptions | Decision record, authority, guardrail, expiry | Gap có được chấp nhận đúng thẩm quyền không? |
| Handover | RACI, access/tool verification, sign-off | Nhóm vận hành có thực sự tiếp nhận được không? |
| Improvement plan | Action register, owner, due date, milestone | Nợ kỹ thuật và gap có đường xử lý không? |

### Checklist readiness cho ứng dụng legacy

- [ ] Service scope, business owner và critical journey đã được xác nhận.
- [ ] Inventory bao gồm process, scheduler, script, database và dependency ngoài ứng dụng.
- [ ] Fact, inference và unknown được phân biệt.
- [ ] Dependency map có owner và failure mode.
- [ ] Artifact và production config được xác định/version hóa.
- [ ] Các journey critical có characterization hoặc test evidence phù hợp.
- [ ] Expected business outcome được Business Owner xác nhận.
- [ ] Migration có rehearsal, compatibility và reconciliation.
- [ ] Backup/restore evidence đủ cho mức criticality và RTO/RPO.
- [ ] Human/workload/service identity có owner và quyền được review.
- [ ] Secret và privileged access được kiểm soát.
- [ ] Có business signal, dashboard và alert route được thử.
- [ ] Runbook critical có walkthrough hoặc exercise.
- [ ] Incident owner, on-call và escalation path rõ.
- [ ] Rollout có blast-radius limit, stop condition và recovery path.
- [ ] Evidence thay thế nêu rõ claim và limitation.
- [ ] Exception có authority, rationale, owner, guardrail và expiry.
- [ ] Action giảm technical debt có deadline và người chịu trách nhiệm.
- [ ] Receiving team xác nhận khả năng vận hành.

Nếu một gate quan trọng chưa có evidence, trạng thái phải phản ánh đúng sự thật: chưa kiểm tra, bị chặn, không đạt hoặc được chấp nhận có điều kiện theo policy. ORR không nên biến sự thiếu hiểu biết thành kết luận an toàn.

## 18. Kết luận tình huống

Ứng dụng cũ không cần có cùng mức độ tài liệu và tự động hóa như một hệ thống mới để bắt đầu quá trình readiness, nhưng phải chứng minh được các kết quả vận hành quan trọng. Nhóm có thể dùng discovery, characterization test, manual witnessed test, runtime evidence, restore rehearsal và reverse walkthrough để lấp khoảng trống ban đầu. Mỗi phương pháp cần nêu phạm vi và giới hạn, còn những rủi ro không thể loại bỏ phải có owner, authority, guardrail và thời hạn.

Tiêu chí được điều chỉnh tốt sẽ giúp nhóm biết rõ phần nào đủ điều kiện go-live, phần nào chỉ có thể triển khai với giới hạn, và phần nào phải dừng để khắc phục. Khi evidence gắn với claim, unknown được quản lý, rollout có stop condition và receiving team có thể tự vận hành, ORR có thể đưa ra quyết định có căn cứ mà vẫn tạo được lộ trình cải thiện ứng dụng legacy sau khi tiếp quản.
