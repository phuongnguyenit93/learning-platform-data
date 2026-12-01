# Quản lý cờ tính năng cùng người sở hữu, thời hạn và cách tắt khẩn cấp

Cờ tính năng (feature flag) cho phép đội phát triển thay đổi hành vi của ứng dụng bằng cấu hình thay vì phải phát hành một bản mã mới cho mỗi lần bật hoặc tắt chức năng. Cách làm này hỗ trợ rollout theo từng nhóm người dùng, thử nghiệm tính năng, giới hạn phạm vi ảnh hưởng và ngắt nhanh một chức năng khi có sự cố. Tuy nhiên, một cờ không có người sở hữu, không có thời hạn rà soát hoặc không có cách tắt khẩn cấp rõ ràng có thể trở thành nguồn rủi ro vận hành.

Một cờ tính năng có thể ảnh hưởng trực tiếp đến luồng nghiệp vụ, tải hệ thống, dữ liệu và quyền truy cập. Nếu cờ điều khiển một thay đổi chưa ổn định nhưng không ai biết ai có quyền tắt, đội trực có thể mất thời gian tìm người quyết định. Nếu cờ thử nghiệm tồn tại nhiều tháng sau khi thử nghiệm kết thúc, các nhánh mã và tổ hợp cấu hình tiếp tục làm tăng độ phức tạp. Nếu hệ thống quản lý cờ gặp lỗi, ứng dụng có thể nhận giá trị cũ hoặc giá trị mặc định không an toàn.

Trong module DevOps Reliability Operations, quản lý feature flag là một phần của mức sẵn sàng vận hành. Mỗi cờ cần có mục đích, loại, owner, thời hạn, phạm vi tác động, giá trị mặc định, quyền thay đổi, cách tắt khẩn cấp và bằng chứng kiểm thử. Những thông tin này giúp đội vận hành kiểm soát rollout, giảm blast radius và đưa ra quyết định an toàn trong Operational Readiness Review (ORR).

## 1. Feature flag là gì và dùng để làm gì?

Feature flag là một điều kiện cấu hình được ứng dụng đánh giá tại thời điểm chạy để quyết định một nhánh hành vi có được thực thi hay không. Cờ có thể được lưu trong file cấu hình, hệ thống quản lý cấu hình tập trung hoặc nền tảng feature management chuyên dụng. Một số cờ được đọc khi khởi động; một số được cập nhật động mà không cần restart.

Ví dụ, một ứng dụng thương mại điện tử có thể dùng cờ để:

- Bật giao diện checkout mới cho một nhóm nhỏ người dùng.
- Tạm dừng gợi ý sản phẩm khi dịch vụ recommendation quá tải.
- Chuyển một luồng xử lý sang nhà cung cấp mới theo từng phần trăm lưu lượng.
- Tắt chức năng xuất báo cáo nặng khi hệ thống đang chịu áp lực.
- Ngừng một tích hợp đang gây lỗi mà không cần chờ build và deploy bản sửa.

Feature flag tách hai hoạt động thường bị gộp làm một:

- **Deploy** đưa mã nguồn hoặc cấu hình mới vào môi trường.
- **Release** quyết định người dùng hoặc luồng nghiệp vụ nào được sử dụng chức năng mới.

Có thể deploy mã mới khi cờ vẫn tắt, kiểm tra tính tương thích trong production, sau đó bật dần khi có đủ bằng chứng. Điều này giảm rủi ro phát hành nhưng không loại bỏ rủi ro cấu hình sai hoặc nhánh mã lỗi.

### Cờ không thay thế kiểm soát truy cập hay bí mật

Feature flag quyết định hành vi sản phẩm hoặc vận hành theo điều kiện đã định. Nó không phải cơ chế xác thực hoặc phân quyền thay thế. Một cờ ẩn nút quản trị trên giao diện không đủ để bảo vệ API; server vẫn phải kiểm tra authorization ở mỗi thao tác cần bảo vệ.

Cờ cũng không phải nơi lưu API key, password, token hoặc private key. Giá trị cờ và điều kiện targeting có thể xuất hiện trong log, dashboard hoặc được gửi đến SDK phía client. Bí mật cần được quản lý bằng secret manager hoặc cơ chế bảo vệ chuyên dụng, với quyền truy cập, luân chuyển và audit riêng.

## 2. Phân loại cờ để xác định cách quản lý

Không phải cờ nào cũng có cùng mục đích hoặc mức rủi ro. Phân loại giúp xác định ai có quyền thay đổi, thời hạn tồn tại, cách kiểm thử và hành vi khi hệ thống quản lý cờ không sẵn sàng.

| Loại cờ | Mục đích | Ví dụ | Đặc điểm quản lý |
|---|---|---|---|
| Release flag | Kiểm soát việc phát hành chức năng mới | Bật checkout phiên bản mới theo nhóm người dùng | Thường có thời hạn ngắn; cần kế hoạch rollout và xóa cờ sau khi phát hành hoàn tất |
| Experiment flag | Chạy A/B test hoặc thử nghiệm hành vi | So sánh hai cách sắp xếp trang sản phẩm | Cần owner thử nghiệm, giả thuyết, nhóm đối chứng, thời điểm kết thúc và quy tắc phân tích |
| Operational flag | Điều chỉnh hành vi để bảo vệ vận hành | Tắt recommendation hoặc giảm xử lý ảnh khi quá tải | Có thể cần tồn tại lâu hơn; cần runbook, quyền trực và giá trị an toàn |
| Kill switch | Ngắt nhanh chức năng hoặc đường xử lý có rủi ro | Dừng tạo giao dịch mới qua provider đang lỗi | Phải kích hoạt nhanh, có quyền rõ, audit và cách xác nhận trạng thái |
| Permission / entitlement flag | Điều khiển khả năng sử dụng theo quyền hoặc gói dịch vụ | Cho phép tenant dùng tính năng nâng cao | Không thay thế authorization; phải đồng bộ với hệ thống quyền và chính sách hợp đồng |
| Migration flag | Chuyển dần giữa hai cách đọc/ghi hoặc hai nền tảng | Chuyển truy vấn sang database mới | Cần kiểm soát tương thích dữ liệu, dual-read/write, đối soát và kế hoạch kết thúc |
| Configuration flag | Điều chỉnh tham số hoặc hành vi có thể thay đổi | Chọn thuật toán hoặc giới hạn xử lý | Cần schema, validation, giới hạn giá trị và quản lý phiên bản |

Một cờ có thể mang nhiều đặc tính, nhưng nên có một mục đích chính và nhóm owner rõ ràng. Kill switch cần được xem như cơ chế ứng phó vận hành có mức kiểm soát cao, không phải một release flag thông thường chỉ được bật tắt trong giờ làm việc.

### Phân biệt flag và cấu hình thông thường

Feature flag thường chọn giữa các hành vi đã được lập trình sẵn. Cấu hình thông thường cung cấp tham số như endpoint, giới hạn kết nối, kích thước batch hoặc timeout. Ranh giới không tuyệt đối: một số nền tảng quản lý cả hai loại. Dù dùng công cụ nào, cần biết giá trị nào có thể thay đổi động, giá trị nào cần restart, giá trị nào ảnh hưởng bảo mật và giá trị nào có thể làm thay đổi schema hoặc dữ liệu.

Không nên biến mọi tham số thành flag. Quá nhiều cờ làm tăng số tổ hợp hành vi cần kiểm thử và khiến ứng dụng khó hiểu. Chỉ tạo cờ khi khả năng bật/tắt độc lập mang lại lợi ích rõ ràng về rollout, thử nghiệm hoặc vận hành.

## 3. Mỗi cờ cần một owner có trách nhiệm

Owner là người hoặc đội chịu trách nhiệm về mục đích, hành vi, phạm vi ảnh hưởng và vòng đời của cờ. Một tên người tạo cờ trong hệ thống không đủ để xác định ownership lâu dài.

Mỗi cờ nên có:

- **Owner team:** đội chịu trách nhiệm duy trì cờ và mã nguồn liên quan.
- **Accountable owner:** vai trò hoặc cá nhân hiện chịu trách nhiệm theo dõi quyết định và cập nhật thông tin.
- **Operational contact:** đội hoặc nhóm trực cần biết cách xử lý khi cờ gây sự cố.
- **Approver:** người có thẩm quyền phê duyệt thay đổi nhạy cảm hoặc chấp nhận rủi ro.
- **Backup owner:** đội hoặc người thay thế khi owner chính vắng mặt.

### Trách nhiệm của owner

Owner cần:

1. Mô tả mục đích và chức năng được kiểm soát.
2. Xác định loại cờ và mức độ quan trọng đối với dịch vụ.
3. Chỉ rõ giá trị mặc định và hành vi khi không đọc được cấu hình.
4. Xác định nhóm người dùng, tenant, khu vực hoặc luồng bị ảnh hưởng.
5. Đặt thời hạn hết hạn hoặc ngày rà soát tiếp theo.
6. Ghi kế hoạch bật, tắt, rollback và xóa cờ.
7. Duy trì test cho cả nhánh bật và nhánh tắt.
8. Cung cấp runbook và liên hệ khi có sự cố.
9. Rà soát log thay đổi, quyền truy cập và các cờ đã quá hạn.
10. Xóa cờ và mã nhánh không còn cần thiết sau khi hoàn tất.

Nếu một cờ không có owner, đội vận hành khó biết ai hiểu tác động nghiệp vụ hoặc có thể xác nhận việc tắt cờ có an toàn hay không. Cờ không owner cần được xem là khoảng trống readiness và phải được gán trách nhiệm trước khi mở rộng phạm vi sử dụng.

### Ma trận trách nhiệm tham khảo

| Hoạt động | Feature owner | Service owner | Operations / SRE | Security / risk approver |
|---|---|---|---|---|
| Định nghĩa mục đích và hành vi | R | A | C | I |
| Xác định blast radius | R | A | C | C |
| Đặt thời hạn và kế hoạch dọn cờ | R | A | C | I |
| Thay đổi rollout thông thường | R | A | C | I |
| Kích hoạt kill switch theo runbook | C | A | R | I |
| Thay đổi cờ nhạy cảm về quyền hoặc dữ liệu | R | A | C | C / phê duyệt theo chính sách |
| Rà soát cờ quá hạn | R | A | C | I |
| Xóa cờ và mã cũ | R | A | C | I |

R là người thực hiện, A là người chịu trách nhiệm cuối cùng, C là bên được tham vấn và I là bên cần được thông báo. Bảng chỉ là mẫu; quyền phê duyệt thực tế phải tuân theo chính sách quản lý thay đổi, bảo mật và ứng phó sự cố của tổ chức.

## 4. Đặt thời hạn và quản lý vòng đời cờ

Feature flag tạo ra chi phí bảo trì. Khi một cờ tồn tại, ứng dụng có thể phải duy trì nhiều nhánh mã, test, dashboard và tài liệu. Cờ cũ cũng có thể tạo hành vi không còn được dự kiến nếu một giá trị targeting hoặc môi trường thay đổi.

Vì vậy, mỗi cờ cần có ngày hết hạn (expiry date) hoặc ngày rà soát bắt buộc (review date). Với cờ có vòng đời dài như kill switch, cần ghi lý do tiếp tục giữ, người chịu trách nhiệm và chu kỳ kiểm tra.

### Vòng đời chuẩn

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Approved: Có owner và đánh giá rủi ro
    Approved --> Active: Được tạo và kiểm thử
    Active --> RollingOut: Bắt đầu rollout
    RollingOut --> Active: Tiếp tục theo dõi
    RollingOut --> Disabled: Rollback hoặc dừng
    Active --> Disabled: Tắt chức năng
    Disabled --> Cleanup: Xác nhận không còn cần cờ
    Active --> Review: Đến hạn rà soát
    Review --> Active: Gia hạn có lý do
    Review --> Disabled: Kết thúc sử dụng
    Cleanup --> [*]
~~~

Các trạng thái có thể được triển khai bằng workflow hoặc trường metadata. Điều quan trọng là owner biết cờ đang ở giai đoạn nào và hành động tiếp theo là gì.

### Thời hạn theo loại cờ

| Loại cờ | Thời hạn tham khảo | Điều kiện kết thúc |
|---|---|---|
| Release flag | Một vài ngày đến vài tuần sau rollout | Chức năng đã được phát hành ổn định; mã cũ và nhánh cờ được xóa |
| Experiment flag | Theo thời lượng thử nghiệm đã phê duyệt | Đủ dữ liệu, kết thúc phân tích và chọn phương án |
| Migration flag | Theo kế hoạch chuyển đổi và đối soát | Dữ liệu, traffic và rollback path đã chuyển hoàn toàn |
| Operational flag | Có thể dài hạn nhưng cần review định kỳ | Cơ chế thay thế hoặc quy trình vận hành mới đã được chứng minh |
| Kill switch | Có thể dài hạn | Chỉ xóa khi chức năng và quy trình khẩn cấp không còn cần switch |
| Permission flag | Theo vòng đời entitlement hoặc hợp đồng | Được thay thế bởi hệ thống entitlement chuẩn hoặc chính sách thay đổi |

Không có một thời hạn cố định phù hợp cho mọi tổ chức. Ví dụ, release flag có thể được đặt ngày rà soát sau 14 ngày, nhưng đây chỉ là giá trị minh họa. Owner cần chọn thời hạn phù hợp với chu kỳ release, rủi ro và quy trình của dịch vụ.

### Expiry không có nghĩa là tự động xóa hoặc tự động bật

Đến ngày hết hạn cần kích hoạt hành động đã định: nhắc owner, yêu cầu phê duyệt gia hạn, chuyển cờ sang trạng thái cần review hoặc thực hiện cleanup theo quy trình. Không nên mặc định mọi cờ đều có thể tự động chuyển sang false hoặc true khi hết hạn. Một kill switch tự động bị xóa hoặc một cờ bảo vệ dữ liệu tự động bị tắt có thể tạo rủi ro lớn.

Nếu hệ thống hỗ trợ auto-expiry, cần xác định rõ trạng thái sau khi hết hạn, người phê duyệt, khả năng rollback và hành vi khi hệ thống quản lý thời gian hoặc control plane gặp lỗi.

### Quy trình gia hạn

Gia hạn phải có lý do và owner xác nhận:

- Vì sao cờ vẫn cần tồn tại?
- Có thay đổi nào làm tăng blast radius?
- Nhánh bật và nhánh tắt còn được kiểm thử không?
- Runbook và người trực còn đúng không?
- Có thể thay cờ bằng cấu hình đơn giản hơn hoặc xóa mã cũ không?
- Thời hạn mới và ngày review tiếp theo là khi nào?

Gia hạn liên tục mà không có lý do là dấu hiệu cờ đã trở thành cấu hình lâu dài hoặc công nợ kỹ thuật cần được xử lý.

## 5. Thiết kế kill switch để tắt khẩn cấp

**Kill switch** là cờ hoặc cơ chế điều khiển cho phép ngắt nhanh một chức năng, tích hợp hoặc đường xử lý khi có nguy cơ ảnh hưởng đến người dùng, dữ liệu, bảo mật hoặc độ tin cậy. Mục tiêu là giảm tác động trước khi có bản sửa đầy đủ.

Một kill switch có giá trị khi đội vận hành có thể kích hoạt đúng lúc, đúng phạm vi, với quyền hạn rõ ràng và có bằng chứng xác nhận rằng chức năng đã thực sự dừng.

### Xác định chính xác điều gì sẽ bị tắt

Tên cờ cần phản ánh hành động, ví dụ:

- disable-new-checkout-flow
- stop-outbound-payment-calls
- disable-recommendation-requests
- pause-large-report-export

Tên trên chỉ là ví dụ. Một cờ không nên có tên mơ hồ như emergency-mode nếu không mô tả hành vi cụ thể. Tài liệu phải nói rõ:

- Chức năng nào bị ngắt?
- Request mới sẽ bị từ chối, xếp hàng hay chuyển sang fallback?
- Request đang xử lý có được phép hoàn tất không?
- Dữ liệu đã ghi có được giữ nguyên không?
- Có ảnh hưởng đến chức năng khác dùng chung thành phần không?
- Ai được kích hoạt và ai cần được thông báo?

Kill switch cần được đặt tại ranh giới phù hợp. Nếu mục tiêu là dừng gọi payment provider, cờ nên kiểm soát đường gọi đó ở server side. Chỉ ẩn nút thanh toán ở giao diện không ngăn được API hoặc client khác gọi trực tiếp.

### Giá trị mặc định phải an toàn

Cần xác định hành vi khi:

- Ứng dụng khởi động nhưng chưa tải được cấu hình.
- Feature management service không truy cập được.
- SDK nhận dữ liệu cũ hoặc cấu hình sai schema.
- Một instance chưa nhận được cập nhật trong khi instance khác đã nhận.
- Cờ bị thiếu hoặc giá trị không hợp lệ.
- Mạng bị chia cắt giữa control plane và data plane.

Giá trị mặc định phụ thuộc chức năng. Với một tính năng thử nghiệm chưa phát hành, mặc định tắt thường hợp lý. Với kill switch, cần phân biệt trạng thái của cờ với hành động được bảo vệ: trạng thái bình thường có thể là không kích hoạt kill switch, nhưng khi không thể xác định trạng thái điều khiển trong tình huống rủi ro, hệ thống cần chọn hành vi an toàn đã được phân tích trước. Ví dụ, nếu không xác định được có được phép tạo giao dịch mới hay không, từ chối giao dịch mới có thể an toàn hơn; với chức năng đọc công khai, tiếp tục phục vụ có thể là lựa chọn phù hợp.

Không có một quy tắc fail-open hoặc fail-closed chung cho mọi cờ. Owner phải ghi rõ quyết định cho từng chức năng và xác minh trong kiểm thử.

### Kill switch cần hoạt động khi control plane gặp sự cố

Nếu kill switch chỉ có thể thay đổi thông qua một dashboard phụ thuộc vào chính nền tảng đang lỗi, đội có thể không tắt được chức năng lúc cần. Cần xem xét:

- SDK có cache trạng thái cờ gần nhất không và trong bao lâu?
- Có local override hoặc cơ chế vận hành độc lập được bảo vệ không?
- Có thể cập nhật trạng thái qua kênh quản trị dự phòng không?
- Cập nhật có được áp dụng đến mọi instance hay chỉ một phần?
- Có metric hoặc acknowledgement xác nhận từng instance đã nhận trạng thái mới không?
- Khi control plane mất kết nối, ứng dụng dùng last-known-good hay fallback an toàn?
- Quy trình emergency override có audit và giới hạn quyền không?

Last-known-good giúp tránh thay đổi hành vi đột ngột khi hệ thống cấu hình tạm thời mất kết nối. Tuy nhiên, nếu giá trị gần nhất là “cho phép chức năng rủi ro hoạt động”, giữ nó vô thời hạn có thể nguy hiểm. Cần quy định thời hạn tối đa của cấu hình cũ và hành vi sau khi vượt thời hạn theo mức criticality.

### Phạm vi và tốc độ lan truyền

Khi kích hoạt kill switch, cần biết thời gian từ lúc thay đổi đến lúc các instance áp dụng. Với cấu hình polling, độ trễ có thể phụ thuộc chu kỳ polling và cache. Với streaming hoặc push, cần kiểm tra reconnect, dropped event và khả năng đồng bộ lại.

Một thao tác được xác nhận trên dashboard không chứng minh mọi instance đã nhận cấu hình. Cần telemetry cho:

- Thời điểm thay đổi và người thực hiện.
- Phiên bản cấu hình hoặc revision.
- Số instance đã nhận và tổng số instance.
- Thời gian propagation.
- Số request vẫn đi qua chức năng sau khi switch được bật.
- Instance lỗi hoặc chưa đồng bộ.
- Kết quả health check sau khi tắt.

Nếu không thể bảo đảm cập nhật đồng thời, runbook cần hướng dẫn cách xác minh và biện pháp bổ sung như chặn route ở gateway, giới hạn lưu lượng hoặc cô lập provider theo quyền hạn.

## 6. Quyền hạn và quy trình kích hoạt khẩn cấp

Kill switch có thể ảnh hưởng trực tiếp đến doanh thu hoặc chức năng khách hàng. Vì vậy, quyền bật/tắt cần được xác định trước, không để đội trực phải tìm người phê duyệt trong lúc sự cố đang lan rộng.

### Phân quyền

Nên phân biệt:

- Người được xem trạng thái và lịch sử cờ.
- Người được thay đổi cờ thông thường trong môi trường development hoặc staging.
- Người được bật rollout ở production.
- Người được kích hoạt kill switch trong sự cố.
- Người được tắt kill switch và khôi phục chức năng.
- Người phê duyệt thay đổi có tác động lớn đến bảo mật, dữ liệu hoặc cam kết kinh doanh.

Áp dụng least privilege và role-based access. Tài khoản quản trị nên dùng xác thực mạnh, quản lý danh tính tập trung và audit. Không dùng tài khoản dùng chung không thể truy vết. Quyền khẩn cấp cần có quy trình break-glass, ghi nhận lý do và rà soát sau khi sử dụng.

### Quy trình kích hoạt

Một quy trình tham khảo:

1. **Phát hiện và xác nhận tín hiệu.** Xem alert, SLI/SLO, lỗi upstream, dữ liệu hoặc báo cáo người dùng để xác định chức năng có thể gây tác động.
2. **Xác định switch phù hợp.** Đối chiếu runbook, chức năng bị ảnh hưởng, phạm vi và hành vi sau khi tắt.
3. **Kiểm tra quyền.** Người trực hoặc incident commander xác nhận có thẩm quyền theo quy trình.
4. **Kích hoạt.** Thay đổi trạng thái qua kênh được phê duyệt, ghi lý do và incident/change reference.
5. **Xác minh propagation.** Kiểm tra trạng thái ở các instance, gateway và metric để xác nhận đường xử lý đã dừng hoặc chuyển sang fallback.
6. **Đánh giá tác động sau khi tắt.** Theo dõi lỗi, latency, giao dịch pending, queue backlog và trải nghiệm người dùng.
7. **Thông báo và ghi nhận.** Cập nhật incident channel và decision record theo quy trình nội bộ.
8. **Lập kế hoạch khôi phục.** Owner xác định điều kiện bật lại, kiểm thử cần thiết và người phê duyệt.

### Khi nào nên kích hoạt?

Các tín hiệu có thể bao gồm:

- Tỷ lệ lỗi hoặc độ trễ của chức năng vượt ngưỡng.
- Provider hoặc dependency gây lỗi lan sang các luồng quan trọng.
- Có nguy cơ ghi sai, trùng hoặc mất dữ liệu.
- Chức năng tạo tải bất thường, retry storm hoặc cạn connection.
- Phát hiện hành vi bảo mật đáng ngờ hoặc lộ dữ liệu.
- Rollout mới làm SLI/SLO suy giảm đáng kể.
- Có cảnh báo từ đội vận hành hoặc nhà cung cấp cho thấy chức năng không còn an toàn.

Không nên chờ xác định root cause đầy đủ mới giảm tác động nếu runbook đã định nghĩa điều kiện kích hoạt. Ngược lại, không nên tắt một chức năng rộng hơn cần thiết nếu có thể cô lập đúng luồng gây lỗi.

## 7. Rollout có kiểm soát và điều kiện dừng

Feature flag thường được dùng để bật chức năng theo từng bước. Rollout có kiểm soát cần kết hợp targeting, metric và ngưỡng dừng.

Một quy trình có thể gồm:

1. Tắt cờ trong production khi deploy mã mới.
2. Kiểm tra health, log và metric ở trạng thái cờ tắt.
3. Bật cho internal users hoặc nhóm kiểm thử có kiểm soát.
4. Mở một tỷ lệ nhỏ lưu lượng hoặc một tập tenant được chọn.
5. Theo dõi SLI/SLO, lỗi, latency, throughput và business metric.
6. Mở rộng theo các mốc đã phê duyệt nếu điều kiện đạt.
7. Dừng hoặc rollback nếu ngưỡng cảnh báo bị vượt.
8. Khi ổn định, hoàn tất release và lập kế hoạch xóa cờ.

### Targeting và phần trăm rollout

Targeting có thể dựa trên tenant, nhóm người dùng, khu vực, phiên bản ứng dụng hoặc phần trăm traffic. Cần bảo đảm:

- Quy tắc targeting rõ ràng và có thứ tự ưu tiên.
- Nhóm thử nghiệm ổn định qua các request nếu cần so sánh.
- Người dùng không bị chuyển qua lại giữa hai trải nghiệm trong một hành trình.
- Không dùng thuộc tính nhạy cảm hoặc dữ liệu cá nhân ngoài mục đích và chính sách cho phép.
- Có giới hạn blast radius và khả năng loại trừ nhóm quan trọng.
- Có cách kiểm tra chính xác người dùng nào đang nhận biến thể nào.

Với phần trăm rollout, hashing ổn định theo user hoặc tenant thường giúp giữ cohort nhất quán. Random assignment trên mỗi request có thể khiến một người dùng liên tục chuyển giữa hai hành vi và gây khó khăn cho dữ liệu hoặc trải nghiệm.

### Ngưỡng dừng phải được định nghĩa trước

Một rollout plan cần chỉ rõ metric, baseline, cửa sổ đánh giá và ngưỡng dừng. Ví dụ:

| Tín hiệu | Điều kiện dừng minh họa | Hành động |
|---|---|---|
| Error rate | Tăng vượt ngưỡng đã thống nhất so với baseline | Dừng rollout, đánh giá và có thể tắt cờ |
| Latency | p95 hoặc p99 vượt SLO trong cửa sổ đủ dài | Giữ hoặc giảm tỷ lệ rollout |
| Payment correctness | Phát hiện giao dịch trùng hoặc trạng thái không nhất quán | Kích hoạt kill switch theo runbook và điều tra |
| Resource saturation | Connection pool hoặc queue vượt ngưỡng bảo vệ | Giảm tải hoặc tắt chức năng gây tải |
| Security signal | Có dấu hiệu truy cập trái phép hoặc rò rỉ dữ liệu | Ngắt luồng liên quan và kích hoạt incident response |

Các ngưỡng cụ thể phải dựa trên SLO và mức độ quan trọng của dịch vụ. Không dùng các con số minh họa như ngưỡng mặc định cho production.

## 8. Quản lý tương tác giữa nhiều cờ

Khi số lượng cờ tăng, ứng dụng có thể có nhiều tổ hợp hành vi. Nếu có 10 cờ boolean độc lập, về lý thuyết có thể có tới 1.024 tổ hợp. Không phải tổ hợp nào cũng có ý nghĩa hoặc được kiểm thử.

Rủi ro thường gặp:

- Cờ A bật nhưng cờ B tắt làm luồng không còn hợp lệ.
- Một kill switch bị ghi đè bởi release flag khác.
- Cờ migration và release flag tạo ra hai đường ghi dữ liệu khác nhau.
- Targeting rules xung đột giữa tenant, khu vực và phần trăm rollout.
- Một cờ được xóa nhưng mã khác vẫn tham chiếu.
- Giá trị mặc định ở local, staging và production khác nhau mà không có tài liệu.

### Quy tắc tương tác

- Ghi rõ phụ thuộc giữa các cờ và thứ tự ưu tiên.
- Kill switch phải có ưu tiên cao hơn cờ bật chức năng thông thường.
- Không để cờ release vô hiệu hóa kiểm soát bảo mật hoặc kiểm tra dữ liệu bắt buộc.
- Dùng schema validation để ngăn tổ hợp cấu hình không hợp lệ.
- Kiểm thử các tổ hợp quan trọng và trạng thái chuyển tiếp.
- Theo dõi cờ không còn được đọc hoặc không còn có tác dụng.
- Xóa cờ và nhánh mã sau khi mục tiêu ban đầu kết thúc.

Một mô hình có thể đặt kill switch ở lớp điều phối cao nhất, trước khi đánh giá các cờ khác. Khi kill switch hoạt động, mọi đường gọi đến chức năng bị kiểm soát phải dừng hoặc chuyển sang hành vi đã định, bất kể release flag đang bật.

## 9. Kiểm thử cờ và cơ chế tắt khẩn cấp

Kiểm thử cần bao phủ cả trạng thái bật, tắt, thay đổi động, hết hạn, mất kết nối control plane và khôi phục sau sự cố.

| Kịch bản | Điều cần xác minh |
|---|---|
| Flag off | Chức năng cũ vẫn hoạt động đúng và không bị lỗi do nhánh mới |
| Flag on | Chức năng mới hoạt động đúng, telemetry và business outcome chính xác |
| Targeted rollout | Chỉ nhóm được phép nhận biến thể; cohort ổn định theo thiết kế |
| Invalid configuration | Schema validation từ chối giá trị sai và ứng dụng dùng hành vi an toàn |
| Control plane unavailable | Ứng dụng áp dụng last-known-good hoặc safe default theo chính sách |
| Stale configuration | Cờ không giữ trạng thái cũ quá thời hạn cho phép mà không có cảnh báo |
| Kill switch activation | Chức năng ngừng đúng phạm vi và propagation được xác nhận |
| Partial propagation | Phát hiện instance chưa nhận trạng thái; có biện pháp bổ sung |
| Concurrent changes | Thay đổi đồng thời không ghi đè ngoài ý muốn; audit thể hiện revision |
| Expiry / review | Owner được nhắc, gia hạn cần lý do hoặc cleanup được thực hiện đúng quy trình |
| Recovery | Bật lại có kiểm soát, dữ liệu và queue được đối soát, SLI/SLO phục hồi |
| Permission boundary | Người không có quyền không thể thay đổi cờ production |

### Kiểm thử kill switch như một thao tác sự cố

Diễn tập nên đo:

- Thời gian từ lúc phát hiện đến khi người có quyền kích hoạt.
- Thời gian propagation đến instance và gateway.
- Số request còn đi vào chức năng sau khi xác nhận tắt.
- Tác động tới chức năng liên quan.
- Hành vi với request đang xử lý và giao dịch pending.
- Khả năng kích hoạt khi feature management service không truy cập được.
- Cách khôi phục và xác minh sau khi nguyên nhân được xử lý.

Một bài test chỉ thay giá trị trong dashboard rồi quan sát màn hình không đủ. Cần xác nhận ứng dụng thực sự thay đổi hành vi trên mọi vùng và các luồng quan trọng không còn đi qua chức năng bị ngắt.

## 10. Quan sát và audit thay đổi cờ

Mọi thay đổi production cần có thể truy vết. Nhật ký nên ghi:

- Flag key và môi trường.
- Giá trị trước và sau.
- Người hoặc service account thực hiện.
- Thời điểm và revision.
- Lý do thay đổi và liên kết incident/change/ticket.
- Phạm vi targeting hoặc tỷ lệ rollout.
- Người phê duyệt nếu chính sách yêu cầu.
- Kết quả propagation và trạng thái instance.
- Thời điểm bật/tắt kill switch và xác nhận phục hồi.

Không nên ghi giá trị nhạy cảm hoặc thuộc tính người dùng không cần thiết vào audit log. Log cần có quyền truy cập và thời hạn lưu theo chính sách.

### Metrics hữu ích

- Số cờ active, expired, ownerless và pending review.
- Số lần thay đổi production theo flag.
- Thời gian propagation p50/p95/p99.
- Số instance chưa đồng bộ.
- Số lần kill switch được kích hoạt.
- Thời gian từ kích hoạt đến khi chức năng ngừng hoàn toàn.
- Số lỗi hoặc SLO impact liên quan đến rollout.
- Số cờ được cleanup đúng hạn.
- Số cờ không còn được tham chiếu trong mã.

Dashboard cần giúp người trực trả lời nhanh: cờ nào đang bật, đang áp dụng cho ai, ai sở hữu, khi nào hết hạn và làm thế nào để ngắt an toàn.

## 11. Đưa feature flag vào Operational Readiness Review

ORR cần xác nhận rằng các cờ ảnh hưởng đến dịch vụ đã có owner, thời hạn, quyền hạn và phương án xử lý sự cố.

Các câu hỏi cần xem xét:

- Danh sách cờ production có đầy đủ mục đích, loại và owner không?
- Mỗi cờ có expiry date hoặc review date và kế hoạch cleanup không?
- Giá trị mặc định khi thiếu hoặc không đọc được cờ có an toàn không?
- Kill switch có được đặt ở server-side boundary phù hợp không?
- Người trực có quyền và hướng dẫn kích hoạt trong sự cố không?
- Có thể tắt chức năng nếu feature management control plane gặp lỗi không?
- Propagation và trạng thái đồng bộ có metric hoặc acknowledgement không?
- Targeting rules có thể được kiểm tra và audit không?
- Có kiểm thử nhánh bật, nhánh tắt, mất control plane, partial propagation và recovery không?
- Có cảnh báo khi cờ quá hạn, owner rời đội hoặc cấu hình chưa đồng bộ không?
- Runbook có nêu điều kiện kích hoạt, cách tắt, xác minh và bật lại không?

Có thể sử dụng ba kết quả ORR:

| Trạng thái | Điều kiện liên quan đến feature flag |
|---|---|
| **Ready** | Cờ quan trọng có owner, thời hạn, quyền hạn và hành vi khi lỗi rõ ràng; kill switch đã được kiểm thử |
| **Ready with actions** | Còn thiếu sót trong giới hạn chấp nhận, có biện pháp bù, owner, hạn và người phê duyệt |
| **Not ready** | Cờ có thể ảnh hưởng lớn nhưng không có owner, không có quyền tắt, giá trị mặc định không an toàn hoặc chưa chứng minh được kill switch |

Không phải mọi cờ đều là blocker. Một release flag chỉ dùng trong staging có thể có mức rủi ro thấp hơn cờ điều khiển thanh toán production. ORR cần phân loại theo blast radius, dữ liệu và chức năng được kiểm soát.

## 12. Ví dụ: kill switch cho tích hợp thanh toán

Một nền tảng thương mại điện tử triển khai tích hợp payment provider mới bằng release flag. Ban đầu cờ chỉ bật cho nhân viên nội bộ, sau đó mở cho 1% và 10% giao dịch. Trong giai đoạn mở rộng, đội vận hành phát hiện tỷ lệ giao dịch ở trạng thái pending tăng và provider trả timeout nhiều hơn.

Hồ sơ cờ cần nêu:

| Trường | Giá trị minh họa |
|---|---|
| Flag | payment-provider-v2 |
| Type | Release flag |
| Owner team | Payments |
| Accountable owner | Service owner của Payments |
| Purpose | Chuyển một phần giao dịch sang provider mới |
| Default | Off trước khi rollout được phê duyệt |
| Expiry / review | Ngày kết thúc rollout hoặc ngày rà soát đã thống nhất |
| Kill switch | stop-new-payment-provider-v2-calls |
| Emergency operator | On-call Payments / incident commander theo quyền được giao |
| Recovery condition | Provider ổn định, giao dịch pending được đối soát và test đạt |

Khi điều kiện kích hoạt trong runbook được đáp ứng, incident commander hoặc người được ủy quyền bật kill switch. Hệ thống ngừng gửi giao dịch mới qua provider v2 và chuyển sang hành vi dự phòng đã được phê duyệt. Giao dịch đã gửi nhưng chưa rõ kết quả phải được truy vấn hoặc đối soát; không tự động gửi lại qua provider khác nếu chưa xác định trạng thái để tránh trừ tiền hai lần.

Sau khi tắt, đội xác minh mọi instance đã nhận trạng thái, số request mới tới provider v2 giảm về mức dự kiến, queue và giao dịch pending được theo dõi. Owner ghi decision record, nguyên nhân, thời điểm, người kích hoạt và điều kiện bật lại. Chỉ mở lại rollout sau khi lỗi được xử lý, test trong môi trường phù hợp và có phê duyệt theo quy trình.

## 13. Mẫu metadata cho feature flag

Mẫu sau minh họa các trường nên quản lý. Đây không phải schema chuẩn của một nền tảng cụ thể; tổ chức cần điều chỉnh theo công cụ đang dùng.

~~~yaml
feature_flags:
  - key: payment-provider-v2
    description: "Chuyển một phần giao dịch sang provider mới"
    type: release
    environment: production
    owner_team: payments
    accountable_owner: payments-service-owner
    operational_contact: payments-oncall
    approver: change-approver
    default_value: false
    current_value: false
    targeting:
      strategy: percentage
      percentage: 10
      cohort_key: tenant_id
    created_at: "YYYY-MM-DD"
    expires_at: "YYYY-MM-DD"
    review_date: "YYYY-MM-DD"
    cleanup_plan: "Xóa cờ và nhánh cũ sau khi rollout hoàn tất"
    rollback:
      kill_switch: stop-new-payment-provider-v2-calls
      runbook: "link-to-approved-runbook"
      emergency_roles:
        - payments-oncall
        - incident-commander
    failure_behavior:
      control_plane_unavailable: "use-approved-safe-default"
      stale_config_max_age_minutes: 5
    audit:
      require_reason: true
      require_change_reference: true
~~~

Các giá trị trong mẫu chỉ mang tính minh họa. Đặc biệt, tỷ lệ rollout, default value, stale config age, owner, approver và emergency roles phải được xác định theo thiết kế và chính sách thực tế. Không đưa tên tài khoản, token hoặc bí mật vào metadata của cờ.

## 14. Những sai lầm thường gặp

**Tạo cờ nhưng không gán owner.** Khi chức năng gây sự cố, không ai biết ai có thể xác nhận tác động hoặc kế hoạch cleanup. Cần owner team và người chịu trách nhiệm rõ ràng.

**Không đặt expiry hoặc review date.** Cờ thử nghiệm tồn tại vô thời hạn, làm tăng số nhánh và tổ hợp cần kiểm thử. Cần thời hạn và hành động khi đến hạn.

**Coi kill switch là một boolean đơn giản.** Nếu không có quyền hạn, runbook, propagation metrics và safe default, cờ có thể không giúp giảm tác động trong sự cố.

**Chỉ tắt trên giao diện.** API hoặc worker vẫn có thể thực thi chức năng. Kill switch cần nằm ở ranh giới server-side kiểm soát hành vi thực tế.

**Dựa hoàn toàn vào control plane.** Nếu hệ thống quản lý cờ lỗi, người trực có thể không thay đổi được trạng thái. Cần đánh giá local override hoặc kênh khẩn cấp độc lập, được bảo vệ và audit.

**Giữ last-known-good vô thời hạn.** Cấu hình cũ có thể tiếp tục cho phép một chức năng rủi ro. Cần giới hạn tuổi dữ liệu và hành vi khi quá hạn.

**Không kiểm thử trạng thái cờ không hợp lệ.** Cấu hình sai hoặc thiếu có thể làm ứng dụng khởi động lỗi hoặc bật nhầm chức năng. Cần schema validation và safe default.

**Cho phép nhiều cờ ghi đè lẫn nhau.** Release flag có thể vô hiệu hóa kill switch nếu không có quy tắc ưu tiên. Cần kiểm soát thứ tự đánh giá.

**Không cleanup sau rollout.** Cờ đã hoàn thành vẫn tồn tại và làm tăng độ phức tạp. Cần xóa cả cấu hình lẫn nhánh mã đã lỗi thời.

**Không kiểm tra khôi phục.** Bật lại cờ ngay sau khi provider hồi phục có thể tái tạo sự cố. Cần điều kiện phục hồi, đối soát và rollout lại có kiểm soát.

## Kết luận

Quản lý feature flag cần bao gồm mục đích, loại cờ, owner, thời hạn, quyền thay đổi, giá trị mặc định, phạm vi ảnh hưởng và kế hoạch kết thúc. Release flag và experiment flag cần được dọn sau khi mục tiêu hoàn tất; operational flag và kill switch có thể tồn tại lâu hơn nhưng phải được rà soát, kiểm thử và gắn với runbook.

Kill switch chỉ hữu ích khi người có thẩm quyền có thể kích hoạt đúng lúc, trạng thái lan truyền được xác minh và ứng dụng có hành vi an toàn khi control plane gặp lỗi. Khi các cờ được quản lý như một phần của vận hành dịch vụ, đội có thể rollout từng bước, giảm blast radius, xử lý sự cố nhanh và cung cấp bằng chứng rõ ràng cho Operational Readiness Review.

