# Inventory freshness

Danh mục bề mặt tấn công chỉ phản ánh đúng hệ thống trong một khoảng thời gian. Một dịch vụ mới có thể được triển khai trong vài phút, một API có thể được mở thêm qua gateway, một tài khoản cloud có thể tạo host tạm thời, hoặc một nhà cung cấp có thể thay đổi endpoint và quyền tích hợp. Nếu danh mục không được cập nhật, nhóm bảo mật sẽ ưu tiên dựa trên một bức tranh đã cũ: điểm vào mới có thể bị bỏ sót, tài sản đã thu hồi vẫn bị tính là đang hoạt động và các kiểm soát được ghi nhận có thể không còn đúng.

**Inventory freshness** là mức độ cập nhật, đầy đủ và có thể xác minh của thông tin trong danh mục tài sản và bề mặt tấn công tại thời điểm sử dụng. Một bản ghi mới về ngày sửa đổi chưa chắc đã mới về mặt thực tế. Điều quan trọng là dữ liệu có phản ánh trạng thái đang chạy, có nguồn đáng tin cậy, có thời điểm quan sát rõ ràng và đã được xác minh khi cần hay không.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, duy trì inventory freshness giúp tổ chức theo dõi thay đổi của ứng dụng, API, host, cloud, danh tính, mạng và chuỗi cung ứng. Mục tiêu là phát hiện sai lệch sớm, ưu tiên kiểm tra các bản ghi có khả năng đã lỗi thời và bảo đảm quyết định gia cố hoặc kiểm thử có phạm vi dựa trên thông tin đủ mới.

## 1. Freshness có nghĩa gì?

Một bản ghi inventory có thể được đánh giá theo nhiều khía cạnh:

- **Tính mới (freshness):** thông tin được quan sát hoặc xác minh gần đây đến mức phù hợp với tốc độ thay đổi và mức rủi ro của tài sản.
- **Tính đầy đủ (completeness):** các trường và mối quan hệ cần thiết đã có, chẳng hạn owner, môi trường, mức phơi bày, danh tính và phụ thuộc.
- **Tính chính xác (accuracy):** thông tin khớp với trạng thái thực tế và không bị suy đoán từ dữ liệu cũ.
- **Khả năng truy nguyên (traceability):** biết dữ liệu đến từ nguồn nào, được thu thập lúc nào, ai xác minh và có bằng chứng gì.
- **Tính nhất quán (consistency):** các nguồn khác nhau không mâu thuẫn chưa được giải thích, ví dụ CMDB ghi host đã tắt trong khi cloud inventory cho thấy instance vẫn chạy.

Các khía cạnh này liên quan nhưng không thay thế nhau. Một bản ghi có thể được cập nhật hôm nay nhưng vẫn thiếu owner; một bản ghi đầy đủ có thể chứa IP đã thay đổi từ tuần trước; một nguồn runtime mới có thể đáng tin cậy về trạng thái máy nhưng không biết chức năng nghiệp vụ của máy. Vì vậy, không nên dùng riêng trường ngày cập nhật để kết luận rằng inventory đã đáng tin cậy.

### Freshness phụ thuộc vào tốc độ thay đổi

Không có một thời hạn chung phù hợp cho mọi tài sản. Một API Internet-facing có thể thay đổi theo từng lần phát hành; một máy chủ vật lý trong vùng kiểm soát có thể thay đổi chậm hơn; một pod hoặc container có vòng đời ngắn; quyền OAuth hoặc IAM có thể thay đổi ngay khi một ứng dụng được cấp scope mới.

Tần suất xác minh nên dựa trên:

1. Tốc độ tạo, sửa và thu hồi tài sản.
2. Khả năng tiếp cận từ Internet, đối tác hoặc mạng nội bộ.
3. Mức nhạy cảm của dữ liệu và mức đặc quyền.
4. Mức độ kết nối tới hệ thống khác và khả năng tạo đường tấn công.
5. Khả năng tự động thu thập dữ liệu đáng tin cậy.
6. Thời gian tối đa mà tổ chức có thể chấp nhận một thay đổi chưa được phát hiện.

## 2. Vì sao inventory nhanh chóng lỗi thời?

Các thay đổi có thể diễn ra ngoài quy trình kiểm kê thủ công:

| Nguồn thay đổi | Ví dụ | Nguy cơ đối với inventory |
|---|---|---|
| Phát hành ứng dụng | Thêm API route, bật feature flag, đổi hostname | Endpoint mới không có bản ghi hoặc owner |
| Hạ tầng cloud | Tạo VM, load balancer, bucket, serverless function hoặc security group | Tài sản mới không được đưa vào CMDB |
| Container và orchestration | Pod, node, service hoặc ingress được tạo tự động | Danh mục tĩnh không phản ánh workload hiện tại |
| Danh tính | Thêm service account, OAuth app, role hoặc token scope | Quyền mới và đường truy cập không được đánh giá |
| Mạng | Mở port, thêm peering, thay route hoặc VPN | Mức phơi bày thay đổi nhưng nhãn cũ vẫn được giữ |
| Chuỗi cung ứng | Thêm dependency, runner, registry hoặc pipeline | Điểm đưa mã và artifact vào hệ thống bị bỏ sót |
| Bên thứ ba | Nhà cung cấp đổi API, chứng thư, region hoặc bên phụ trợ | Luồng dữ liệu và trách nhiệm không còn khớp |
| Vòng đời tài sản | Tắt host, ngừng API, chấm dứt hợp đồng | Tài sản hoặc quyền tồn dư vẫn được ghi là hoạt động |
| Quy trình khẩn cấp | Mở quyền tạm thời để xử lý sự cố | Ngoại lệ không được thu hồi sau khi công việc kết thúc |

Ngoài thay đổi thực tế, inventory còn lỗi thời do vấn đề dữ liệu: nguồn đồng bộ bị ngắt, agent ngừng gửi, API thu thập thất bại, quyền đọc inventory bị thu hẹp, ánh xạ ID sai hoặc hai nguồn cập nhật không cùng thời điểm.

## 3. Phân biệt thời điểm cập nhật và thời điểm quan sát

Mỗi bản ghi nên phân biệt ít nhất ba mốc:

| Mốc thời gian | Ý nghĩa |
|---|---|
| Last observed | Lần gần nhất nguồn kỹ thuật quan sát thấy tài sản hoặc cấu hình |
| Last verified | Lần gần nhất người hoặc quy trình có thẩm quyền xác minh thông tin quan trọng |
| Last changed | Lần gần nhất phát hiện trạng thái thực tế thay đổi |

Có thể bổ sung thời điểm đồng bộ vào inventory và thời điểm cập nhật hồ sơ. Những mốc này giúp phân biệt một bản ghi vừa được đồng bộ lại với một tài sản thực sự vừa được kiểm tra.

Ví dụ, CMDB được đồng bộ lúc 09:00 nhưng cloud inventory chỉ được thu thập lần cuối ba ngày trước. Dòng dữ liệu trong CMDB có thể mang timestamp hôm nay trong khi trạng thái cloud bên dưới vẫn cũ. Nếu hệ thống chỉ hiển thị ngày đồng bộ, người dùng dễ hiểu nhầm rằng tài sản đã được xác minh hôm nay.

Với dữ liệu thay đổi nhanh, nên lưu lịch sử quan sát thay vì chỉ ghi đè giá trị mới nhất. Lịch sử giúp trả lời cấu hình thay đổi khi nào, nguồn nào phát hiện và thay đổi đó có được phê duyệt hay không.

## 4. Thiết kế chính sách freshness theo loại tài sản

Chính sách cần xác định chu kỳ thu thập, chu kỳ xác minh, ngưỡng cảnh báo và hành động khi dữ liệu quá hạn. Có thể bắt đầu bằng các nhóm sau rồi điều chỉnh theo môi trường:

| Nhóm thông tin | Ví dụ nguồn | Cách duy trì phù hợp |
|---|---|---|
| Cloud resource và network exposure | Cloud inventory, API nền tảng, firewall và load balancer | Thu thập tự động thường xuyên và phát hiện sự kiện tạo/sửa/xóa |
| Endpoint ứng dụng và API | Gateway, schema, runtime telemetry, release pipeline | Cập nhật theo mỗi lần phát hành và đối chiếu runtime theo lịch |
| Host và thiết bị | CMDB, EDR, endpoint management, hypervisor | Đồng bộ trạng thái định kỳ; xác minh owner và vai trò theo lịch hoặc khi có thay đổi |
| Danh tính và quyền | IAM, SSO, OAuth, secrets management | Theo dõi thay đổi quyền gần thời gian thực nếu có; rà soát quyền định kỳ theo mức rủi ro |
| Mạng và kết nối | IPAM, DNS, firewall, VPN, service mesh | Thu thập sau thay đổi cấu hình và đối chiếu thường xuyên |
| Third-party integration | Danh mục nhà cung cấp, cấu hình tenant, hợp đồng và API | Cập nhật khi thay đổi scope, dữ liệu, endpoint, nhà cung cấp hoặc trách nhiệm |
| Dependency và artifact | SBOM, package registry, CI/CD và image registry | Cập nhật theo mỗi build/release và theo dõi thông báo thay đổi/lỗ hổng |

Không nên áp dụng một chu kỳ giống nhau cho mọi trường. Ví dụ, IP động cần được quan sát thường xuyên, còn business owner có thể được xác minh theo quý hoặc khi tổ chức thay đổi. Quyền quản trị và endpoint công khai cần được theo dõi sát hơn trường mô tả ít ảnh hưởng.

Một chính sách khả thi cần trả lời:

- Trường nào phải được tự động thu thập?
- Trường nào cần owner xác nhận?
- Nguồn nào được xem là nguồn chuẩn cho từng thuộc tính?
- Dữ liệu quá bao lâu thì bị đánh dấu stale?
- Ai nhận cảnh báo và ai chịu trách nhiệm xử lý?
- Khi nguồn dữ liệu mất kết nối, inventory hiển thị trạng thái nào?
- Bằng chứng nào cho phép chuyển bản ghi từ stale về verified?

## 5. Cập nhật theo sự kiện thay đổi

Rà soát định kỳ giúp phát hiện những thay đổi bị bỏ sót, nhưng nhiều thay đổi quan trọng nên kích hoạt cập nhật ngay khi xảy ra. Đây là cách giảm khoảng thời gian giữa thay đổi thực tế và lúc inventory phản ánh thay đổi.

### Sự kiện cần theo dõi

- Tạo, xóa hoặc thay đổi host, VM, container node, serverless function và cloud resource.
- Thêm hoặc gỡ API route, method, hostname, listener và webhook.
- Thay đổi DNS, IP, firewall, security group, route, VPN hoặc peering.
- Cấp, sửa, thu hồi role, service account, OAuth scope, token và chứng thư.
- Thay đổi dữ liệu được chia sẻ, vị trí xử lý hoặc nhà cung cấp phụ trợ.
- Thêm dependency, package, container image, runner hoặc quyền pipeline.
- Đổi owner, môi trường, mức phân loại hoặc trạng thái vòng đời.
- Mở quyền tạm thời, thay đổi khẩn cấp hoặc cấu hình ngoài quy trình.

### Luồng cập nhật mẫu

~~~~mermaid
flowchart TD
    A["Sự kiện thay đổi từ cloud, code, IAM, mạng hoặc nhà cung cấp"] --> B["Thu thập sự kiện và định danh tài sản"]
    B --> C["Đối chiếu với inventory hiện tại"]
    C --> D{"Có thay đổi hoặc sai lệch?"}
    D -->|Không| E["Lưu thời điểm kiểm tra và nguồn"]
    D -->|Có| F["Cập nhật bản ghi và lịch sử"]
    F --> G["Đánh giá phơi bày, quyền, dữ liệu và owner"]
    G --> H{"Cần xác minh hoặc xử lý?"}
    H -->|Có| I["Tạo nhiệm vụ cho owner và cảnh báo"]
    H -->|Không| J["Ghi lý do và bằng chứng"]
    I --> K["Xác minh sau khắc phục"]
    J --> L["Inventory phản ánh trạng thái mới"]
    K --> L
    E --> L
~~~~

Sơ đồ mô tả một quy trình tổng quát. Tổ chức có thể tích hợp sự kiện từ cloud audit log, source control, CI/CD, IAM và hệ thống quản lý thay đổi vào một luồng cập nhật tập trung.

## 6. Đối chiếu nhiều nguồn và xử lý sai lệch

Một nguồn đơn lẻ thường chỉ quan sát được một phần hệ thống. Cần xác định nguồn chuẩn cho từng loại thông tin và cách xử lý khi các nguồn mâu thuẫn.

| Thuộc tính | Nguồn có thể ưu tiên | Nguồn đối chiếu |
|---|---|---|
| Trạng thái cloud instance | Cloud control plane/inventory API | CMDB, EDR, network telemetry |
| Endpoint đang phục vụ | API gateway, load balancer, runtime discovery | API specification, mã nguồn, WAF log |
| Owner nghiệp vụ | CMDB hoặc hệ thống quản lý dịch vụ đã được giao trách nhiệm | Nhóm sản phẩm, hồ sơ thay đổi |
| Owner kỹ thuật | Service catalog hoặc CMDB | CODEOWNERS, nhóm vận hành, on-call |
| Quyền danh tính | IAM/identity provider | Cloud audit log, ứng dụng sử dụng token |
| Mức phơi bày mạng | Firewall, routing, load balancer và cloud network config | Quan sát kết nối từ vùng kiểm thử được phép |
| Thành phần phần mềm | Build manifest, SBOM và artifact registry | Repository, image đang chạy |
| Quan hệ nhà cung cấp | Danh mục tích hợp và cấu hình tenant | Hợp đồng, tài liệu dịch vụ và xác nhận nhà cung cấp |

Khi có sai lệch, không tự động chọn giá trị mới nhất nếu nguồn đó không có thẩm quyền cho thuộc tính. Ví dụ, log mạng có thể chứng minh một IP đã phát sinh lưu lượng, nhưng không đủ để xác định owner nghiệp vụ. CMDB có thể biết owner nhưng không đủ để chứng minh host vẫn đang chạy.

Quy trình xử lý sai lệch:

1. Ghi nhận hai hoặc nhiều giá trị mâu thuẫn cùng nguồn và timestamp.
2. Xác định nguồn chuẩn cho thuộc tính đang tranh chấp.
3. Kiểm tra độ trễ đồng bộ, phạm vi thu thập và khả năng nguồn bị thiếu dữ liệu.
4. Giao owner xác minh nếu sai lệch ảnh hưởng quyền, dữ liệu hoặc vận hành.
5. Cập nhật giá trị đã xác minh, giữ lịch sử và lý do quyết định.
6. Sửa luồng tích hợp nếu sai lệch lặp lại do lỗi đồng bộ hoặc ánh xạ.

Không xóa bản ghi chỉ vì một nguồn không còn thấy tài sản. Tài sản có thể tạm ngắt mạng, agent bị lỗi hoặc API thu thập không có quyền đọc. Trạng thái nên thể hiện rõ “không quan sát được”, “đang xác minh”, “đã ngừng” và “đã thu hồi” để tránh biến thiếu dữ liệu thành kết luận sai.

## 7. Phát hiện bản ghi stale và khoảng trống inventory

Một bản ghi nên có trạng thái freshness dễ hiểu. Ví dụ:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Current | Được quan sát hoặc xác minh trong ngưỡng áp dụng | Tiếp tục theo dõi |
| Due for review | Sắp tới hạn xác minh | Đưa vào hàng đợi rà soát |
| Stale | Quá ngưỡng freshness hoặc thiếu lần quan sát cần thiết | Cảnh báo owner và yêu cầu xác minh |
| Conflicting | Các nguồn có thông tin không nhất quán | Điều tra nguồn và cập nhật bằng chứng |
| Unmanaged | Được phát hiện nhưng chưa có owner hoặc bản ghi chuẩn | Tạo bản ghi và giao owner |
| Not observed | Nguồn không còn quan sát được, chưa rõ đã thu hồi hay chưa | Xác minh trạng thái trước khi đóng |
| Retired | Đã xác minh ngừng hoạt động và hoàn tất xử lý quyền/tài nguyên | Lưu lịch sử và kiểm tra tài sản tồn dư |

Các tín hiệu có thể dùng để phát hiện stale:

- Last observed hoặc last verified vượt ngưỡng của nhóm tài sản.
- Nguồn dữ liệu không đồng bộ hoặc agent không gửi dữ liệu trong khoảng thời gian quy định.
- Hostname, IP, owner, endpoint hoặc role thay đổi nhưng bản ghi chưa được cập nhật.
- Tài sản hoạt động trong cloud hoặc runtime nhưng không có trong inventory chuẩn.
- Bản ghi ghi hoạt động nhưng nguồn runtime xác nhận đã bị xóa hoặc tắt.
- Owner không còn thuộc nhóm chịu trách nhiệm hoặc không có kênh liên hệ.
- Endpoint có lưu lượng mới nhưng chưa có mô tả, owner hoặc đánh giá quyền.
- Ngoại lệ tạm thời quá ngày hết hạn.

Một tín hiệu freshness là dấu hiệu cần xác minh, không tự động là phát hiện xâm nhập. Tuy vậy, tài sản công khai hoặc có quyền cao mà mất tín hiệu quan sát trong thời gian dài cần được ưu tiên điều tra.

## 8. Đo lường inventory freshness

Chỉ số nên giúp nhóm biết phạm vi nào đáng tin cậy, nơi nào đang thiếu dữ liệu và thời gian xử lý sai lệch. Một số chỉ số hữu ích:

| Chỉ số | Cách hiểu |
|---|---|
| Tỷ lệ bản ghi current | Số bản ghi còn trong ngưỡng freshness chia cho tổng số bản ghi đang hoạt động trong phạm vi |
| Tỷ lệ có owner đã xác nhận | Bản ghi có business/technical owner hợp lệ trên tổng số tài sản cần owner |
| Tỷ lệ có nguồn và timestamp | Bản ghi có nguồn dữ liệu và thời điểm quan sát rõ ràng |
| Số unmanaged assets | Tài sản đang hoạt động được phát hiện nhưng chưa có bản ghi hoặc owner |
| Số conflicting records | Bản ghi có mâu thuẫn giữa các nguồn chưa được giải quyết |
| Thời gian phát hiện thay đổi | Khoảng thời gian từ thay đổi thực tế đến khi inventory ghi nhận |
| Thời gian xử lý stale | Khoảng thời gian từ lúc bản ghi quá hạn đến khi được xác minh hoặc xử lý |
| Tỷ lệ ngoại lệ quá hạn | Ngoại lệ chưa được đóng sau ngày hết hạn trên tổng ngoại lệ đang mở |
| Tỷ lệ đồng bộ nguồn thành công | Số lần thu thập thành công trên tổng lần chạy dự kiến |

Ví dụ, nếu có 1.000 tài sản đang hoạt động và 920 bản ghi được xác minh trong ngưỡng freshness, tỷ lệ current là 92%. Con số này không có nghĩa 8% còn lại đều nguy hiểm như nhau. Cần phân nhóm theo phơi bày, quyền, dữ liệu và mức quan trọng để xác định nơi xử lý trước.

Tránh đặt mục tiêu chỉ để tăng tỷ lệ. Nếu tự động đánh dấu mọi bản ghi là current khi đồng bộ thành công, chỉ số sẽ đẹp nhưng không phản ánh việc dữ liệu có đúng hay không. Định nghĩa phải chỉ rõ loại xác minh được chấp nhận và phạm vi mẫu số.

## 9. Giao trách nhiệm và xử lý dữ liệu quá hạn

Mỗi bản ghi cần owner chịu trách nhiệm về tính chính xác của thông tin nghiệp vụ và kỹ thuật. Nhóm bảo mật có thể điều phối tiêu chuẩn và theo dõi, nhưng không thể tự xác nhận chức năng hoặc trạng thái của mọi tài sản.

Phân chia trách nhiệm thường gặp:

- **Asset owner:** xác nhận mục đích, mức quan trọng, môi trường và trạng thái sử dụng.
- **Technical owner:** xác nhận endpoint, cấu hình, quyền, phụ thuộc và trạng thái triển khai.
- **Platform/cloud/network team:** cung cấp dữ liệu runtime và xác minh hạ tầng, kết nối.
- **Identity team:** xác minh tài khoản, role, scope, token và vòng đời danh tính.
- **Security team:** định nghĩa tiêu chuẩn freshness, đánh giá mức phơi bày, theo dõi ngoại lệ và phối hợp xử lý.
- **Vendor/partner owner:** xác minh dữ liệu, quyền, endpoint và trách nhiệm ở ranh giới bên thứ ba.

Khi một bản ghi quá hạn, quy trình nên có:

1. Cảnh báo owner cùng trường cần xác minh và nguồn dữ liệu hiện tại.
2. Đặt thời hạn phù hợp với mức rủi ro.
3. Yêu cầu cập nhật giá trị hoặc xác nhận rằng thông tin vẫn đúng.
4. Lưu bằng chứng và người xác minh.
5. Chuyển cấp nếu không có phản hồi hoặc phát hiện rủi ro trọng yếu.
6. Đóng cảnh báo chỉ khi đã có xác minh hoặc hành động khắc phục được kiểm chứng.

Nếu không xác định được owner, giao trách nhiệm tạm thời cho nhóm quản lý nền tảng hoặc dịch vụ tương ứng để tìm chủ sở hữu. Không để bản ghi vô chủ tồn tại vô thời hạn.

## 10. Tích hợp freshness vào quy trình kỹ thuật

Để tránh phụ thuộc vào việc nhắc nhở thủ công, hãy đưa việc cập nhật inventory vào quy trình tạo và thay đổi tài sản.

### Phát triển và phát hành ứng dụng

- Yêu cầu API specification hoặc route manifest được cập nhật cùng thay đổi mã.
- So sánh danh sách endpoint trước và sau release.
- Ghi nhận hostname, version, gateway route và owner khi triển khai.
- Đánh giá endpoint mới hoặc thay đổi quyền trước khi mở production.
- Đánh dấu endpoint cũ deprecated, theo dõi phụ thuộc và xác minh khi gỡ.

### Cloud và hạ tầng

- Thu thập sự kiện tạo, sửa, xóa resource từ control plane.
- Liên kết resource ID với CMDB và owner ngay khi cấp phát.
- Đối chiếu IaC với cấu hình đang chạy để phát hiện drift.
- Cập nhật inventory khi thay đổi network exposure, IAM role hoặc public address.
- Kiểm tra disk, snapshot, IP và danh tính tồn dư khi thu hồi host.

### Danh tính và quyền

- Theo dõi thay đổi role, group, OAuth scope, service account và federation.
- Lưu owner, mục đích và thời hạn cho quyền đặc biệt.
- Rà soát quyền theo lịch và khi ứng dụng hoặc nhà cung cấp thay đổi.
- Cập nhật quan hệ giữa danh tính và tài sản mà danh tính có thể truy cập.

### Chuỗi cung ứng và bên thứ ba

- Cập nhật SBOM và dependency theo từng build hoặc release.
- Theo dõi nguồn artifact, registry, runner và quyền triển khai.
- Ghi nhận khi nhà cung cấp thay đổi API, region, chứng thư hoặc subprocessors.
- Đánh giá lại dữ liệu và quyền khi thêm tích hợp hoặc mở rộng mục đích sử dụng.

## 11. Ví dụ thực tế: phát hiện endpoint mới sau release

Một nhóm phát triển phát hành phiên bản mới của dịch vụ khách hàng. Bản phát hành thêm endpoint cho phép tải báo cáo và một worker mới đọc dữ liệu từ kho lưu trữ. Pipeline triển khai thành công, nhưng inventory chưa được cập nhật vì quy trình release chỉ kiểm tra mã và trạng thái triển khai.

Ngày hôm sau, so sánh API gateway với inventory phát hiện một route mới chưa có bản ghi. Cloud inventory cũng cho thấy worker mới có workload identity. Quy trình freshness thực hiện các bước:

| Phát hiện | Cần xác minh | Kết quả inventory cần có |
|---|---|---|
| Route tải báo cáo xuất hiện ở gateway | Owner, nguồn gọi, method, dữ liệu và quyền truy cập | Bản ghi endpoint có mức phơi bày, kiểm soát và ngày xác minh |
| Worker mới xuất hiện trong cloud | Host/workload, owner, image và môi trường | Bản ghi tài sản và quan hệ với endpoint |
| Workload identity mới được cấp | Scope, resource, thời hạn và lý do | Bản ghi danh tính liên kết với worker |
| Worker đọc object storage | Bucket, prefix, loại dữ liệu và quyền thực tế | Quan hệ luồng dữ liệu và kiểm soát quyền |
| Chưa có owner xác nhận báo cáo | Nhóm chịu trách nhiệm và mục đích nghiệp vụ | Owner được giao và xác minh |

Nhóm phát triển xác nhận route thuộc dịch vụ báo cáo; nhóm nền tảng xác minh worker và quyền; nhóm bảo mật đánh giá mức phơi bày và phạm vi dữ liệu. Inventory được cập nhật với nguồn phát hiện, thời điểm quan sát và bằng chứng. Nếu quyền worker rộng hơn yêu cầu, nhóm thu hẹp quyền và xác minh lại. Sau đó, pipeline được bổ sung bước so sánh endpoint manifest để những lần phát hành sau tạo sự kiện cập nhật tự động.

Ví dụ này cho thấy freshness có giá trị khi nó phát hiện khoảng trống giữa trạng thái triển khai và hồ sơ bảo mật, rồi chuyển khoảng trống đó thành việc xác minh có owner.

## 12. Quản lý ngoại lệ và giới hạn nguồn dữ liệu

Không phải lúc nào cũng có thể thu thập hoặc xác minh mọi thuộc tính tự động. Một thiết bị cũ có thể không hỗ trợ agent; nhà cung cấp có thể chỉ cung cấp báo cáo định kỳ; một hệ thống biệt lập có thể không gửi telemetry liên tục.

Với mỗi ngoại lệ, ghi nhận:

- Tài sản hoặc nhóm bản ghi bị ảnh hưởng.
- Trường dữ liệu hoặc nguồn không thể cập nhật.
- Lý do kỹ thuật hoặc nghiệp vụ.
- Rủi ro do thiếu thông tin và tác động tới quyết định bảo mật.
- Biện pháp bù trừ, chẳng hạn xác minh thủ công, phân đoạn mạng hoặc giám sát tại điểm kết nối.
- Người phê duyệt, owner và ngày hết hạn.
- Điều kiện để đóng ngoại lệ hoặc đánh giá lại.

Nếu nguồn thu thập bị lỗi, hiển thị trạng thái dữ liệu không khả dụng hoặc quá hạn. Không tự động giữ trạng thái current vô thời hạn. Khi nguồn phục hồi, cần thu thập lại, so sánh khoảng thời gian bị thiếu và điều tra các thay đổi có thể đã xảy ra.

## 13. Danh sách tự kiểm tra

Trước khi coi inventory freshness đã được quản lý, hãy kiểm tra:

1. Mỗi nhóm tài sản có ngưỡng freshness phù hợp với tốc độ thay đổi và mức rủi ro chưa?
2. Bản ghi có phân biệt last observed, last verified và last changed không?
3. Nguồn chuẩn cho từng thuộc tính đã được xác định chưa?
4. Sự kiện từ code, cloud, IAM, mạng và nhà cung cấp có kích hoạt cập nhật không?
5. Dữ liệu khai báo có được đối chiếu với trạng thái runtime không?
6. Bản ghi stale, conflicting, unmanaged và not observed có trạng thái riêng không?
7. Owner có nhận cảnh báo, thời hạn và tiêu chí đóng rõ ràng không?
8. Chỉ số freshness có định nghĩa mẫu số và loại xác minh được chấp nhận không?
9. Ngoại lệ có owner, biện pháp bù trừ và ngày hết hạn không?
10. Có bằng chứng cho thấy inventory đã được cập nhật sau thay đổi và sau khắc phục không?

Nếu chưa trả lời được, hãy ghi rõ nhóm tài sản, nguồn còn thiếu, người phụ trách và thời hạn xử lý. Inventory đáng tin cậy phải phản ánh trạng thái hệ thống đủ mới để hỗ trợ quyết định, cho thấy phần nào chưa chắc chắn và giữ lại bằng chứng để có thể kiểm tra lại.
