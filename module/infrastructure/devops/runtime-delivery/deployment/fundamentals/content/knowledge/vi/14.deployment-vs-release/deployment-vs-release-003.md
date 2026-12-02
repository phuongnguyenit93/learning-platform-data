# Bật theo tỷ lệ, theo tài khoản và theo điều kiện nghiệp vụ

Một phiên bản ứng dụng có thể đã được triển khai lên production nhưng chưa cần hiển thị cho tất cả người dùng. Ví dụ, nhóm kỹ thuật muốn cài đặt phiên bản mới trong giờ thấp điểm, bật chức năng cho nhân viên nội bộ trước, sau đó mở cho một nhóm khách hàng thử nghiệm và cuối cùng mới cung cấp rộng rãi. Cách làm này tách thời điểm đưa mã lên môi trường chạy khỏi thời điểm người dùng được tiếp cận chức năng.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, đây là sự khác biệt giữa **deployment** và **release**. Deployment đưa artifact và cấu hình vào môi trường đích; release quyết định chức năng nào được cung cấp, cho ai và trong điều kiện nào. Feature flag, rule targeting và cơ chế rollout giúp nhóm phát hành theo tỷ lệ, theo tài khoản hoặc theo điều kiện nghiệp vụ, đồng thời quan sát tác động trước khi mở rộng phạm vi.

Việc tách hai thời điểm giúp giảm rủi ro khi phát hành, nhưng cũng tạo thêm trạng thái cần quản lý. Một chức năng có thể đã nằm trong mã production nhưng vẫn tắt; một nhóm tài khoản có thể được bật trong khi nhóm khác chưa được phép; một điều kiện nghiệp vụ có thể thay đổi theo dữ liệu hoặc trạng thái đơn hàng. Các quyết định này cần có owner, quy tắc rõ ràng, audit và cách tắt khẩn cấp.

## 1. Phân biệt deployment và release

**Deployment** là quá trình cài đặt một phiên bản artifact hoặc cấu hình lên môi trường chạy. Nó có thể bao gồm tạo hoặc cập nhật workload, image, package, manifest, biến môi trường, secret reference, network route và các tài nguyên phụ trợ.

**Release** là quyết định đưa một capability hoặc thay đổi đến người dùng, hệ thống hoặc nhóm đối tượng cụ thể. Release xác định chức năng được bật ở đâu, cho ai, theo tỷ lệ nào và từ thời điểm nào.

Ví dụ, nhóm triển khai phiên bản 2.8.0 của checkout-service lên toàn bộ production. Mã hỗ trợ phương thức thanh toán mới đã có trong artifact, nhưng feature flag vẫn tắt. Đây là deployment đã hoàn tất, trong khi chức năng mới chưa được release cho khách hàng. Sau khi bật flag cho nhân viên nội bộ, nhóm bắt đầu release có kiểm soát mà không cần triển khai lại artifact.

| Khía cạnh | Deployment | Release |
|---|---|---|
| Câu hỏi chính | Mã và cấu hình đã được cài ở đâu? | Ai được sử dụng thay đổi mới? |
| Đối tượng | Artifact, workload, hạ tầng và cấu hình runtime | Capability, người dùng, tài khoản hoặc luồng nghiệp vụ |
| Cơ chế | CI/CD, orchestrator, package manager, IaC | Feature flag, targeting rule, rollout policy |
| Kết quả | Phiên bản chạy trong môi trường đích | Chức năng được cung cấp theo phạm vi đã chọn |
| Rủi ro chính | Lỗi cài đặt, khởi động, tương thích và capacity | Lỗi hành vi, tác động nghiệp vụ, phân phối sai đối tượng |
| Cách khôi phục | Rollback artifact hoặc cấu hình triển khai | Tắt flag, thu hẹp targeting hoặc chuyển lại policy |

Deployment và release có liên quan nhưng không nhất thiết xảy ra cùng lúc. Có thể deploy nhiều lần trước một release, hoặc release một capability bằng cách thay đổi flag mà không deploy lại mã.

~~~mermaid
flowchart TD
    A[Build và kiểm tra artifact] --> B[Deploy lên production]
    B --> C[Health check và readiness]
    C --> D[Chức năng mới vẫn tắt]
    D --> E[Enable cho nhóm nội bộ]
    E --> F[Rollout theo tỷ lệ hoặc tài khoản]
    F --> G[Theo dõi guardrails]
    G --> H{Kết quả đạt?}
    H -->|Có| I[Mở rộng phạm vi release]
    H -->|Không| J[Tắt flag hoặc thu hẹp phạm vi]
    I --> K[Release rộng rãi]
~~~

## 2. Vì sao cần tách deployment khỏi release?

### Giảm phạm vi ảnh hưởng

Nếu chức năng mới được bật cho mọi người ngay khi deploy, một lỗi logic có thể tác động đồng thời đến toàn bộ traffic. Khi tách release, nhóm có thể bắt đầu với một nhóm nhỏ, quan sát lỗi và dừng trước khi ảnh hưởng lan rộng.

### Cho phép kiểm tra trong production có kiểm soát

Một số hành vi chỉ có thể được xác minh với dependency, dữ liệu, cấu hình và tải thực tế. Nhóm có thể deploy code trước, sau đó bật cho nhân viên hoặc tài khoản thử nghiệm có kiểm soát để kiểm tra luồng end-to-end.

### Phối hợp release với hoạt động nghiệp vụ

Một chức năng có thể cần được bật khi hợp đồng có hiệu lực, khi tài khoản đủ điều kiện, khi tồn kho đạt ngưỡng hoặc trong một cửa sổ thời gian. Release theo điều kiện giúp thay đổi kỹ thuật phù hợp với chính sách nghiệp vụ.

### Giảm phụ thuộc vào lịch deploy

Nếu mỗi lần bật/tắt chức năng đều cần build và deploy, thao tác release trở nên chậm và dễ phát sinh lỗi triển khai. Feature flag cho phép điều chỉnh phạm vi cung cấp độc lập với vòng đời artifact, miễn là flag được thiết kế và quản lý an toàn.

### Hỗ trợ rollback hành vi nhanh

Khi phát hiện lỗi ở một capability, nhóm có thể tắt flag hoặc chuyển targeting về nhóm an toàn. Điều này thường nhanh hơn rollback toàn bộ artifact, đặc biệt khi release chứa nhiều thay đổi không liên quan.

Tắt flag chỉ khôi phục hành vi khi code cũ vẫn còn tương thích với dữ liệu, schema và trạng thái đã được tạo. Flag không thay thế rollback artifact hoặc kế hoạch phục hồi dữ liệu cho mọi loại lỗi.

## 3. Feature flag và các loại cờ thường gặp

**Feature flag** là một điều kiện điều khiển để ứng dụng chọn hành vi tại runtime. Flag có thể được đọc từ cấu hình, dịch vụ quản lý flag, database hoặc hệ thống policy.

Một số loại flag:

| Loại flag | Mục đích | Ví dụ |
|---|---|---|
| Release flag | Ẩn/bật chức năng mới trong quá trình phát hành | Bật luồng thanh toán mới |
| Experiment flag | Chia nhóm để so sánh biến thể | So sánh hai bố cục checkout |
| Operational flag | Điều chỉnh hành vi vận hành | Tắt xử lý ảnh nặng khi quá tải |
| Permission flag | Kiểm soát quyền hoặc entitlement | Chỉ tài khoản có gói Pro dùng API nâng cao |
| Kill switch | Tắt nhanh một capability có rủi ro | Ngừng gửi thông báo qua provider lỗi |

Không nên dùng một flag cho nhiều mục đích không liên quan. Release flag thường có vòng đời ngắn và cần được xóa sau khi chức năng ổn định; permission flag có thể là một phần lâu dài của mô hình entitlement; kill switch cần đường điều khiển đáng tin cậy và được kiểm thử định kỳ.

### Flag nên có hợp đồng rõ ràng

Mỗi flag nên có:

- Tên duy nhất, mô tả mục đích và capability bị ảnh hưởng.
- Owner kỹ thuật và owner nghiệp vụ nếu cần.
- Giá trị mặc định an toàn.
- Phạm vi môi trường và nhóm đối tượng được phép.
- Kiểu dữ liệu và các biến thể hợp lệ.
- Ngày tạo, ngày review và thời hạn dự kiến.
- Quy tắc fallback khi không đọc được flag service.
- Điều kiện tắt, rollback hoặc xóa flag.
- Liên kết đến release, ticket hoặc quyết định thay đổi.

Tên flag nên mô tả capability hoặc quyết định, ví dụ enable_new_checkout_flow, thay vì tên chiến dịch ngắn hạn không có ngữ nghĩa. Tránh để flag tồn tại mà không ai biết nó đang bảo vệ hành vi nào.

## 4. Rollout theo tỷ lệ

Rollout theo tỷ lệ mở chức năng cho một phần đối tượng thay vì toàn bộ người dùng. Tỷ lệ có thể là phần trăm request, user, account, tenant hoặc thiết bị. Đơn vị phân bổ phải được chọn theo tính chất nghiệp vụ.

Ví dụ, nhóm có thể mở chức năng mới cho 1% tài khoản, sau đó 5%, 10%, 25%, 50% và 100% nếu các chỉ số vẫn đạt ngưỡng.

### Chọn đơn vị phân bổ

- **Theo request:** mỗi request có thể được chọn riêng. Phù hợp với một số kiểm thử stateless, nhưng cùng người dùng có thể thấy hành vi thay đổi giữa các request.
- **Theo user:** một người dùng được gán ổn định vào một nhóm. Phù hợp với trải nghiệm cá nhân và thử nghiệm giao diện.
- **Theo account/tenant:** mọi người dùng trong cùng tài khoản doanh nghiệp nhận cùng hành vi. Phù hợp với sản phẩm B2B và tính năng có cấu hình cấp tổ chức.
- **Theo thiết bị/session:** có thể phù hợp với kiểm thử client, nhưng cần quản lý vòng đời và tính nhất quán.
- **Theo vùng hoặc cluster:** phù hợp với rollout hạ tầng hoặc dịch vụ theo khu vực.

Đối với chức năng ảnh hưởng đến dữ liệu dùng chung của một tổ chức, targeting theo account thường an toàn hơn targeting theo từng user. Nếu một số thành viên cùng tài khoản nhìn thấy hai quy trình khác nhau, họ có thể tạo dữ liệu không tương thích hoặc gặp trải nghiệm khó giải thích.

### Phân bổ ổn định

Nếu chọn ngẫu nhiên độc lập trên mỗi request, một người dùng có thể lúc thấy chức năng mới, lúc lại thấy chức năng cũ. Với rollout theo user/account, nên dùng phân bổ ổn định (sticky assignment).

Một cách phổ biến là hash một định danh ổn định cùng với flag key và salt:

~~~text
bucket = hash(flag_key + stable_subject_id + salt) mod 100
enabled = bucket < rollout_percentage
~~~

Ví dụ, rollout 10% bật chức năng cho các subject có bucket từ 0 đến 9. Cùng một subject và cùng cấu hình sẽ nhận kết quả nhất quán. Khi tăng tỷ lệ từ 10% lên 25%, những subject đã ở trong nhóm 10% tiếp tục được bật, còn một phần subject mới được thêm vào.

Cần chọn định danh phù hợp, không dùng email hoặc dữ liệu cá nhân trực tiếp làm salt công khai. Có thể dùng account ID nội bộ hoặc subject ID đã được bảo vệ. Nếu thay salt giữa các lần rollout, nhóm đã phân bổ có thể thay đổi ngoài dự kiến.

### Tỷ lệ mục tiêu và tỷ lệ thực tế

Rollout 10% không bảo đảm đúng 10% request hoặc doanh thu sẽ đến phiên bản mới. Tỷ lệ thực tế phụ thuộc cách chọn subject, số lượng subject, phân bố tải và hành vi người dùng. Một tài khoản lớn có thể tạo nhiều traffic hơn hàng nghìn tài khoản nhỏ.

Cần quan sát cả:

- Số subject được phân bổ.
- Số subject thực sự sử dụng chức năng.
- Request rate và traffic share.
- Tỷ lệ lỗi theo cohort.
- Chỉ số nghiệp vụ theo nhóm.
- Mức độ chênh lệch giữa nhóm bật và nhóm chưa bật.

## 5. Rollout theo tài khoản, tenant hoặc nhóm khách hàng

Trong hệ thống B2B, tài khoản hoặc tenant thường là đơn vị quản lý dữ liệu, quyền và hợp đồng. Release theo account cho phép nhóm mở chức năng cho một số khách hàng cụ thể, kiểm soát pilot và tránh trộn hành vi giữa thành viên trong cùng tổ chức.

### Các nhóm tài khoản thường dùng

- Nhân viên nội bộ và tài khoản sandbox.
- Design partner hoặc khách hàng đồng phát triển.
- Nhóm khách hàng pilot đã đồng ý thử nghiệm.
- Tài khoản theo gói dịch vụ hoặc entitlement.
- Nhóm theo khu vực, ngành hoặc quy mô.
- Tất cả tài khoản sau khi release được chấp nhận.

Không nên dùng danh sách account ID tùy tiện rải trong mã nguồn. Danh sách targeting nên được quản lý qua hệ thống cấu hình có quyền hạn, audit và thời hạn review.

### Kiểm tra phạm vi tenant

Khi đánh giá flag, ứng dụng cần lấy tenant identity từ ngữ cảnh đã được xác thực. Không tin một tenant ID do client tự gửi nếu nó chưa được kiểm tra quyền. Nếu không, người dùng có thể sửa request để truy cập chức năng dành cho tài khoản khác.

Cần bảo đảm:

- Tenant được xác định từ danh tính đã xác thực hoặc token đáng tin cậy.
- Flag evaluation được thực hiện ở đúng ranh giới tenant.
- Cache kết quả không dùng chung nhầm giữa các tenant.
- Quy tắc entitlement được kiểm tra ở server-side.
- Audit ghi lại thay đổi targeting và actor thực hiện.
- Có cách gỡ tài khoản khỏi cohort ngay khi cần.

### Danh sách allowlist và blocklist

**Allowlist** chỉ rõ tài khoản hoặc nhóm được bật. Đây là cách phù hợp cho pilot nhỏ. **Blocklist** chỉ rõ đối tượng không được bật dù các điều kiện khác thỏa mãn. Blocklist có thể dùng để loại tài khoản đang có sự cố hoặc chưa sẵn sàng.

Thứ tự ưu tiên cần được định nghĩa. Ví dụ, kill switch toàn cục có thể có quyền tắt cao nhất; blocklist bảo mật có thể ghi đè allowlist; sau đó mới áp dụng targeting theo account và tỷ lệ. Không nên để hai rule mâu thuẫn được giải quyết theo thứ tự ngẫu nhiên.

## 6. Release theo điều kiện nghiệp vụ

Một chức năng có thể chỉ được bật khi đối tượng đáp ứng điều kiện nghiệp vụ. Điều kiện có thể dựa trên trạng thái tài khoản, hợp đồng, hạn mức, khu vực, tồn kho, phương thức thanh toán hoặc thời điểm hiệu lực.

Ví dụ:

- Chỉ tài khoản đã ký phụ lục hợp đồng mới dùng API mới.
- Chỉ đơn hàng có tổng giá trị dưới một ngưỡng được chuyển qua luồng tính phí mới.
- Chỉ kho có tồn kho đồng bộ mới bật chức năng giữ hàng.
- Chỉ tài khoản có entitlement phù hợp mới dùng tính năng phân tích.
- Chỉ giao dịch ở khu vực đã hoàn tất yêu cầu pháp lý mới được bật phương thức thanh toán.

### Phân biệt targeting với authorization

Feature flag có thể quyết định chức năng có được hiển thị hoặc cung cấp trong một đợt release. Authorization quyết định principal có quyền thực hiện hành động hay không. Hai cơ chế có liên quan nhưng không thay thế nhau.

Ví dụ, flag bật chức năng xuất báo cáo cho một tenant pilot không có nghĩa mọi thành viên trong tenant đều được phép tải mọi báo cáo. API vẫn phải kiểm tra role, resource ownership và quyền truy cập dữ liệu ở server-side.

Không dùng feature flag như lớp bảo mật duy nhất. Client-side flag chỉ có thể ẩn giao diện; nó không ngăn người dùng gọi trực tiếp API nếu server không kiểm tra quyền.

### Điều kiện nghiệp vụ cần xác định rõ

Một rule tốt cần nêu:

- Trường dữ liệu được dùng để đánh giá.
- Nguồn dữ liệu và độ tin cậy.
- Thời điểm đánh giá: khi login, khi mở trang, khi tạo giao dịch hay khi xử lý từng bước.
- Cách xử lý dữ liệu thiếu hoặc lỗi thời.
- Thứ tự ưu tiên khi nhiều điều kiện cùng áp dụng.
- Thời gian hiệu lực và cách cập nhật.
- Owner nghiệp vụ chịu trách nhiệm nội dung rule.

Nếu điều kiện phụ thuộc vào trạng thái đơn hàng, cần quyết định rule được đánh giá một lần lúc tạo đơn hay liên tục trong suốt vòng đời. Nếu điều kiện thay đổi giữa hai bước, hành vi có thể không nhất quán. Với giao dịch quan trọng, có thể snapshot quyết định release/eligibility vào transaction record để giữ audit và khả năng giải thích.

## 7. Kết hợp tỷ lệ, tài khoản và điều kiện

Một policy targeting có thể kết hợp nhiều chiều. Ví dụ:

1. Kill switch phải đang bật cho capability.
2. Tenant phải thuộc danh sách được phép.
3. Tài khoản phải có entitlement.
4. Tài khoản phải ở khu vực được hỗ trợ.
5. Subject được phân bổ vào bucket theo tỷ lệ.
6. Giao dịch phải đáp ứng điều kiện nghiệp vụ tại thời điểm thực hiện.

Ví dụ logic:

~~~text
if global_kill_switch:
    disabled
else if tenant_id in blocked_tenants:
    disabled
else if tenant_id not in allowed_tenants:
    disabled
else if not has_entitlement(tenant_id, "new_checkout"):
    disabled
else if region not in supported_regions:
    disabled
else if bucket(tenant_id, flag_key) >= rollout_percentage:
    disabled
else if order_type not in eligible_order_types:
    disabled
else:
    enabled
~~~

Đây là pseudocode minh họa. Hệ thống thực tế cần định nghĩa thứ tự ưu tiên, kiểu dữ liệu, cách cache và cách xử lý khi một nguồn điều kiện không sẵn sàng.

### Bảng quyết định

| Kill switch | Tenant được phép | Entitlement | Trong tỷ lệ | Điều kiện nghiệp vụ | Kết quả |
|---|---|---|---|---|---|
| Bật | Bất kỳ | Bất kỳ | Bất kỳ | Bất kỳ | Tắt |
| Tắt | Không | Có | Có | Có | Tắt |
| Tắt | Có | Không | Có | Có | Tắt |
| Tắt | Có | Có | Không | Có | Tắt |
| Tắt | Có | Có | Có | Không | Tắt |
| Tắt | Có | Có | Có | Có | Bật |

Bảng quyết định giúp review các trường hợp biên và tránh rule bị hiểu khác nhau giữa frontend, backend và pipeline.

## 8. Thứ tự ưu tiên và hành vi khi không đọc được flag

Feature flag có thể được phân phối từ config service hoặc hệ thống quản lý flag. Cần quy định điều gì xảy ra khi dịch vụ này mất kết nối, cache cũ hoặc rule không thể đánh giá.

Một thứ tự ưu tiên tham khảo:

1. Kill switch khẩn cấp.
2. Blocklist do bảo mật hoặc vận hành.
3. Điều kiện authorization/entitlement bắt buộc.
4. Allowlist pilot đã được phê duyệt.
5. Targeting theo tài khoản hoặc vùng.
6. Tỷ lệ rollout.
7. Giá trị mặc định của flag.

Thứ tự thực tế cần phù hợp với chính sách sản phẩm. Điều quan trọng là quyết định tắt khẩn cấp và kiểm soát quyền không bị ghi đè bởi một rule rollout rộng hơn.

### Fail closed và fail open

- **Fail closed:** nếu không thể đánh giá flag, chức năng mới bị tắt. Phù hợp với capability có rủi ro cao, thay đổi dữ liệu hoặc điều kiện cần kiểm soát chặt.
- **Fail open:** nếu không thể đánh giá flag, ứng dụng tiếp tục hành vi mặc định hoặc chức năng cũ. Chỉ phù hợp khi hành vi fallback đã được chứng minh an toàn và không mở quyền trái phép.

Không nên dùng một chính sách fallback cho mọi flag. Kill switch, permission flag và release flag có yêu cầu khác nhau. Với permission/entitlement, lỗi flag service không được biến thành quyền truy cập rộng hơn.

### Cache và độ trễ cập nhật

Ứng dụng có thể cache flag để tránh gọi dịch vụ từ xa trên mọi request. Cần xác định TTL, cách nhận cập nhật, thời gian tối đa để kill switch có hiệu lực và hành vi khi cache quá cũ.

Đối với kill switch, thời gian lan truyền là một phần của yêu cầu vận hành. Nếu cần tắt trong vài giây, polling mỗi vài phút là không đủ. Có thể dùng push notification, streaming update hoặc một control plane có cơ chế khẩn cấp, nhưng vẫn cần kiểm tra hành vi khi kết nối gián đoạn.

## 9. Phân biệt rollout với A/B experiment

Rollout và experiment có thể cùng dùng feature flag nhưng mục tiêu khác nhau.

**Rollout** mở rộng phạm vi sử dụng của một phiên bản hoặc capability đã được chọn. Mục tiêu chính là giảm rủi ro, xác minh độ ổn định và triển khai dần đến toàn bộ đối tượng dự kiến.

**A/B experiment** phân chia đối tượng vào các biến thể để đo lường tác động nhân quả hoặc so sánh hiệu quả. Nó cần thiết kế nhóm đối chứng, metric chính, thời gian quan sát, cỡ mẫu và phương pháp phân tích phù hợp.

| Tiêu chí | Rollout | A/B experiment |
|---|---|---|
| Mục tiêu | Phát hành an toàn | So sánh các biến thể |
| Nhóm | Cohort được mở rộng theo giai đoạn | Treatment và control được phân bổ có chủ đích |
| Thời gian | Đến khi release được chấp nhận | Theo thiết kế thử nghiệm |
| Quyết định | Mở rộng, giữ, thu hẹp hoặc rollback | Chọn biến thể dựa trên kết quả và guardrails |
| Metric | Health, error, latency, business guardrail | Metric chính, guardrails và phân tích thống kê |

Không nên gọi mọi rollout 10% là A/B test. Nếu không có nhóm đối chứng và thiết kế đo lường phù hợp, dữ liệu chỉ cho biết phiên bản mới đang phục vụ một nhóm nhỏ, chưa chứng minh nó tốt hơn.

## 10. Guardrails và tiêu chí mở rộng rollout

Mỗi giai đoạn rollout cần có tiêu chí tiếp tục hoặc dừng. Các tiêu chí nên kết hợp tín hiệu kỹ thuật và nghiệp vụ.

### Guardrails kỹ thuật

- Error rate và timeout theo release/cohort.
- p95/p99 latency.
- CPU, memory, throttling và restart.
- Database connection wait và query latency.
- Queue lag, retry và dead-letter queue.
- Cache hit ratio và lỗi dependency.
- Saturation và capacity còn lại.

### Guardrails nghiệp vụ

- Tỷ lệ hoàn tất giao dịch.
- Tỷ lệ thanh toán thành công.
- Tỷ lệ hủy hoặc lỗi đơn hàng.
- Tỷ lệ yêu cầu hỗ trợ hoặc khiếu nại.
- Tỷ lệ dữ liệu trùng, thiếu hoặc sai.
- Tỷ lệ người dùng hoàn thành luồng mới.

### Cửa sổ quan sát

Không nên mở rộng chỉ sau vài request thành công. Cửa sổ quan sát cần đủ dài để bao phủ traffic đại diện, giờ cao điểm hoặc chu kỳ nghiệp vụ quan trọng. Một số job chạy hàng ngày hoặc hàng tuần cần thời gian đánh giá dài hơn một endpoint tương tác.

Ngưỡng cần được định nghĩa trước, ví dụ:

- Tiếp tục nếu error rate không tăng đáng kể so với baseline và SLO vẫn đạt.
- Dừng nếu có dấu hiệu mất dữ liệu, sai quyền hoặc tác dụng phụ không thể đảo ngược.
- Thu hẹp hoặc tắt nếu latency, error hoặc business conversion vượt ngưỡng.
- Không tăng tỷ lệ khi số lượng mẫu quá ít để đánh giá.

Ngưỡng cụ thể phụ thuộc dịch vụ và SLO; không nên sao chép một con số chung cho mọi sản phẩm.

## 11. Quy trình rollout theo từng giai đoạn

Một lộ trình tham khảo:

| Giai đoạn | Đối tượng | Mục tiêu | Điều kiện chuyển bước |
|---|---|---|---|
| 0. Dark deploy | Chưa ai được bật | Xác minh artifact đã deploy và flag mặc định tắt | Health và smoke test đạt |
| 1. Internal | Nhân viên nội bộ | Kiểm tra luồng thật trong phạm vi nhỏ | Không có lỗi nghiêm trọng |
| 2. Pilot accounts | Tài khoản được chọn | Xác minh với khách hàng đồng ý thử | Guardrails đạt trong cửa sổ đủ dài |
| 3. Small percentage | 1–5% subject phù hợp | Đánh giá hành vi dưới traffic thật | Error, latency và nghiệp vụ đạt |
| 4. Progressive expansion | 10%, 25%, 50%... | Mở rộng theo các nấc | Mỗi nấc đạt tiêu chí |
| 5. General availability | 100% đối tượng đủ điều kiện | Phát hành rộng rãi | SLO và vận hành ổn định |
| 6. Cleanup | Sau release | Xóa flag tạm và code cũ | Không còn cần rollback qua flag |

Các mức tỷ lệ chỉ là ví dụ. Một dịch vụ có ít tenant lớn có thể cần pilot theo từng tenant thay vì 1% tài khoản; một API có lưu lượng cao có thể dùng phần trăm traffic nhưng phải giữ assignment ổn định theo user/account nếu trải nghiệm cần nhất quán.

~~~mermaid
flowchart LR
    A[Dark deploy] --> B[Internal]
    B --> C[Pilot accounts]
    C --> D[Small cohort]
    D --> E[Progressive rollout]
    E --> F[General availability]
    F --> G[Remove temporary flag]
    D -->|Guardrail fail| H[Pause / Disable]
    E -->|Guardrail fail| H
    C -->|Critical issue| H
~~~

## 12. Thiết kế kill switch và rollback release

Kill switch là cơ chế tắt nhanh một capability khi phát hiện lỗi hoặc rủi ro. Nó cần được thiết kế như một control vận hành độc lập, có quyền truy cập được giới hạn và đường cập nhật đáng tin cậy.

Một kill switch tốt cần:

- Có giá trị mặc định an toàn.
- Được kiểm tra ở server-side cho các hành động có tác động.
- Có quyền kích hoạt riêng và audit đầy đủ.
- Có thời gian lan truyền được xác định.
- Không phụ thuộc vào chính chức năng đang gặp lỗi.
- Có dashboard cho biết trạng thái flag trên các instance.
- Có hướng dẫn xác minh sau khi tắt.
- Có bài diễn tập để bảo đảm thao tác hoạt động.

### Tắt flag có đủ không?

Tắt flag phù hợp khi code mới vẫn được triển khai nhưng có thể quay về code path cũ. Nếu release đã thay đổi schema theo cách code cũ không đọc được, hoặc đã tạo tác dụng phụ không thể đảo ngược, cần kế hoạch phục hồi dữ liệu hoặc forward fix.

Có thể cần phối hợp:

1. Tắt capability để ngừng tạo thêm tác động.
2. Dừng hoặc giảm traffic vào endpoint liên quan.
3. Kiểm tra message/job đang chạy và xử lý in-flight work.
4. Khôi phục trạng thái dữ liệu nếu có quy trình an toàn.
5. Rollback artifact khi cần.
6. Xác minh hành vi cũ và chỉ số nghiệp vụ.
7. Ghi nhận nguyên nhân và cập nhật flag policy.

## 13. An toàn dữ liệu và tương thích giữa các phiên bản

Trong thời gian rollout, cùng một database có thể được truy cập bởi phiên bản cũ và mới. Feature flag chỉ điều khiển code path; nó không làm schema tự tương thích.

Áp dụng nguyên tắc Expand–Migrate–Contract:

- **Expand:** thêm cấu trúc mới mà code cũ vẫn dùng được.
- **Migrate:** triển khai code có thể đọc/ghi cả cấu trúc cũ và mới, backfill dữ liệu và chuyển dần.
- **Contract:** chỉ xóa cấu trúc cũ sau khi rollout hoàn tất, rollback window kết thúc và không còn consumer cũ.

Nếu bật flag theo tài khoản, dữ liệu mới có thể chỉ được tạo cho một nhóm tenant. Khi tắt flag, cần xác định dữ liệu đã tạo có được giữ lại, chuyển đổi hay ẩn đi. Không nên giả định tắt giao diện đồng nghĩa xóa dữ liệu hoặc đảo ngược giao dịch.

### Event và message

Producer mới có thể phát event mà consumer cũ chưa hiểu. Cần giữ schema tương thích trong thời gian chuyển tiếp, dùng versioned topic nếu cần và theo dõi message tồn đọng. Flag ở producer và consumer cần được phối hợp để tránh một phía bật trong khi phía kia chưa hỗ trợ.

### Idempotency và tác dụng phụ

Khi rollout theo tỷ lệ, cùng một đối tượng có thể retry hoặc chuyển giữa các instance. Các thao tác tạo giao dịch, gửi thông báo và cập nhật dữ liệu cần idempotency. Không dùng flag assignment thay cho kiểm soát transaction hoặc deduplication.

## 14. Bảo mật, quyền riêng tư và audit

Targeting thường sử dụng thông tin user, tenant, region, subscription hoặc trạng thái nghiệp vụ. Các thuộc tính này có thể nhạy cảm hoặc có thể nhận diện người dùng.

Cần:

- Chỉ dùng thuộc tính cần thiết cho quyết định targeting.
- Ưu tiên ID nội bộ hoặc thuộc tính phân loại thay vì PII trực tiếp.
- Giới hạn quyền xem và sửa rule.
- Mã hóa và bảo vệ dữ liệu targeting theo chính sách hệ thống.
- Không ghi token, email, thông tin thanh toán hoặc payload nhạy cảm vào log flag evaluation.
- Audit ai thay đổi tỷ lệ, allowlist, rule và kill switch.
- Có review cho thay đổi targeting diện rộng.
- Định kỳ xóa cohort và dữ liệu không còn cần thiết.

Một thay đổi targeting có thể tác động đến quyền lợi hoặc điều kiện sử dụng của khách hàng. Các rule liên quan giá, thanh toán, entitlement hoặc điều kiện hợp đồng cần có owner nghiệp vụ và quy trình phê duyệt phù hợp.

## 15. Vận hành flag service và hiệu năng đánh giá

Nếu ứng dụng gọi flag service từ xa cho mọi request, flag service có thể trở thành dependency trên đường xử lý chính. Khi dịch vụ flag chậm hoặc lỗi, latency và availability của ứng dụng bị ảnh hưởng.

Các cách thiết kế:

- Nạp snapshot cấu hình khi khởi động.
- Dùng SDK hoặc local evaluator để đánh giá rule trong process.
- Cache flag và targeting data với TTL phù hợp.
- Dùng push/stream để cập nhật thay đổi nhanh.
- Đặt timeout và giới hạn retry.
- Có fallback theo từng loại flag.
- Theo dõi độ trễ đánh giá, cache age và phiên bản rule đang hoạt động.

Flag evaluation nên có tính xác định trong một ngữ cảnh request. Nếu cùng một giao dịch gọi evaluator nhiều lần và nhận các kết quả khác nhau do flag vừa thay đổi, quy trình có thể không nhất quán. Với giao dịch quan trọng, có thể đánh giá một lần ở đầu luồng và gắn decision/version vào transaction context.

## 16. Quản lý vòng đời flag và tránh technical debt

Feature flag tạo thêm nhánh logic. Nếu không dọn dẹp, mã nguồn sẽ tích lũy nhiều điều kiện cũ, làm tăng số đường đi cần kiểm thử và khiến hành vi khó hiểu.

Mỗi flag cần vòng đời:

1. **Proposed:** có mục tiêu, owner và kế hoạch rollout.
2. **Created:** được định nghĩa với default an toàn và rule ban đầu.
3. **Deployed dark:** code đã có trong production nhưng chức năng tắt.
4. **Rolling out:** đang mở cho các cohort theo policy.
5. **Generally available:** chức năng đã phát hành rộng.
6. **Cleanup:** xóa flag tạm, nhánh code cũ và rule không còn cần.
7. **Archived:** lưu audit và lịch sử theo yêu cầu.

Không phải mọi flag đều phải xóa. Permission/entitlement hoặc operational flag có thể là cấu hình dài hạn. Nhưng chúng vẫn cần owner, tài liệu và kiểm tra định kỳ.

### Flag debt

Các dấu hiệu flag debt:

- Flag luôn bật hoặc luôn tắt nhưng vẫn còn trong code.
- Không ai biết owner.
- Có nhiều flag lồng nhau điều khiển cùng một capability.
- Không có test cho trạng thái bật/tắt.
- Rule targeting cũ vẫn giữ account đã ngừng thử nghiệm.
- Một flag được dùng cho cả release, permission và experiment.
- Không biết flag version nào đang hoạt động ở từng instance.

Sau khi release ổn định, nên hợp nhất code path, xóa nhánh cũ và loại flag tạm theo một thay đổi có kiểm thử. Không nên xóa flag chỉ vì tỷ lệ đang là 100%; cần xác minh không còn nhu cầu rollback qua flag và tất cả instance đã nhận cấu hình mới.

## 17. Ví dụ thực tế: phát hành phương thức thanh toán mới

Giả sử checkout-service thêm phương thức thanh toán Pay-by-Bank. Artifact phiên bản 2.8.0 chứa code mới, nhưng tính năng được bảo vệ bởi flag checkout.pay_by_bank.

**Deployment:** pipeline build artifact, chạy test và scan, sau đó triển khai 2.8.0 lên production. Flag mặc định tắt nên người dùng vẫn đi theo phương thức thanh toán hiện tại. Health check và smoke test xác nhận phiên bản mới chạy ổn định.

**Internal release:** bật flag cho tài khoản sandbox của nhân viên. Nhóm kiểm tra luồng tạo intent, xác thực, callback và trạng thái giao dịch. Các thao tác dùng sandbox provider, không phát sinh thanh toán thật.

**Pilot theo account:** bật cho ba tài khoản khách hàng đã đồng ý tham gia. Rule kiểm tra tenant ID, entitlement, khu vực hỗ trợ và loại đơn hàng. Mọi thành viên trong một tenant nhận cùng trạng thái để tránh quy trình thanh toán khác nhau trong cùng tổ chức.

**Rollout theo tỷ lệ:** sau khi pilot đạt, nhóm mở cho 5% tenant đủ điều kiện bằng assignment ổn định. Dashboard so sánh error rate, payment success, latency và tỷ lệ hủy giữa cohort bật và baseline.

**Điều kiện nghiệp vụ:** chỉ cho phép Pay-by-Bank với đơn hàng có loại tiền tệ và khu vực được nhà cung cấp hỗ trợ. Nếu dữ liệu eligibility không đọc được, hệ thống giữ phương thức cũ và không hiển thị lựa chọn mới.

**Mở rộng:** tăng tỷ lệ lên 20%, 50% rồi 100% sau mỗi cửa sổ quan sát. Nếu payment failure tăng vượt ngưỡng, kill switch tắt flag và checkout quay về luồng cũ. Nhóm vẫn giữ artifact mới để điều tra nếu code path cũ hoạt động an toàn.

**Cleanup:** sau khi release ổn định và rollback window kết thúc, nhóm xóa flag tạm hoặc chuyển rule thành entitlement lâu dài nếu sản phẩm cần. Code cũ và dashboard thử nghiệm được dọn theo kế hoạch.

Ví dụ này cho thấy deployment chỉ cài khả năng mới vào production. Release quyết định nhóm nào được sử dụng, và policy nghiệp vụ vẫn kiểm tra điều kiện ở thời điểm giao dịch.

## 18. Những lỗi thường gặp

- **Bật chức năng cho tất cả ngay sau deploy:** không có giai đoạn kiểm chứng phạm vi nhỏ.
- **Phân bổ theo request nhưng mong muốn trải nghiệm ổn định theo user:** một người dùng thấy hành vi thay đổi liên tục.
- **Dùng user ID cho chức năng có trạng thái cấp tenant:** thành viên cùng tổ chức có thể tạo dữ liệu theo hai luồng khác nhau.
- **Tin tenant ID từ client:** có thể cho phép người dùng tự nhắm đến tenant khác.
- **Dùng flag thay authorization:** API vẫn có thể bị gọi trực tiếp dù giao diện đã ẩn.
- **Không định nghĩa precedence:** allowlist, blocklist, tỷ lệ và kill switch mâu thuẫn.
- **Không có fallback khi flag service lỗi:** dependency điều khiển release làm gián đoạn mọi request.
- **Cache flag quá lâu:** kill switch không có hiệu lực kịp thời.
- **Không có guardrails:** tăng rollout dù error rate hoặc business metric đang xấu.
- **Gọi rollout là A/B test:** kết luận về hiệu quả khi chưa có thiết kế đối chứng phù hợp.
- **Không tương thích schema và message:** tắt flag nhưng phiên bản cũ vẫn không xử lý được dữ liệu mới.
- **Không cleanup flag:** mã nguồn tích lũy nhánh logic và trạng thái khó kiểm thử.
- **Không audit targeting:** không truy được ai đã mở chức năng cho nhóm khách hàng nào.

## 19. Checklist deployment và release tách biệt

### Trước deployment

- [ ] Artifact chứa capability mới nhưng flag có default an toàn.
- [ ] Code path cũ vẫn hoạt động trong giai đoạn chuyển tiếp.
- [ ] Schema, event và API tương thích với phiên bản đang chạy.
- [ ] Có health check, smoke test và telemetry theo release.
- [ ] Có kế hoạch rollback artifact nếu flag không đủ để phục hồi.

### Trước khi bật release

- [ ] Flag có tên, mô tả, owner và thời hạn review.
- [ ] Đơn vị targeting được chọn đúng: request, user, account hoặc tenant.
- [ ] Có precedence cho kill switch, blocklist, allowlist và rollout percentage.
- [ ] Tenant identity và entitlement được xác minh server-side.
- [ ] Điều kiện nghiệp vụ có nguồn dữ liệu và thời điểm đánh giá rõ.
- [ ] Có fallback an toàn khi flag service hoặc dữ liệu targeting lỗi.
- [ ] Có guardrails kỹ thuật và nghiệp vụ cùng cửa sổ quan sát.

### Trong rollout

- [ ] Bắt đầu từ internal hoặc pilot cohort phù hợp.
- [ ] Assignment ổn định nếu cần trải nghiệm nhất quán.
- [ ] Theo dõi số subject, traffic share và metric theo cohort.
- [ ] Chỉ tăng tỷ lệ khi gate đạt.
- [ ] Kill switch được kiểm tra và có người chịu trách nhiệm.
- [ ] Có audit cho mỗi thay đổi targeting.

### Sau release

- [ ] Xác nhận chức năng đã đến đúng đối tượng.
- [ ] Theo dõi lỗi, latency và chỉ số nghiệp vụ sau khi mở rộng.
- [ ] Giữ tương thích dữ liệu trong rollback window.
- [ ] Xóa flag tạm và nhánh code cũ khi không còn cần.
- [ ] Lưu quyết định release, phiên bản rule và kết quả quan sát.

## Kết luận

Tách deployment khỏi release cho phép đưa artifact lên production trước, sau đó quyết định thời điểm và phạm vi cung cấp chức năng. Rollout theo tỷ lệ giúp mở rộng dần; targeting theo tài khoản hoặc tenant giữ trải nghiệm nhất quán trong tổ chức; điều kiện nghiệp vụ bảo đảm chức năng chỉ xuất hiện khi đối tượng và giao dịch đủ điều kiện.

Để cơ chế này an toàn, cần chọn đúng đơn vị phân bổ, giữ assignment ổn định khi cần, xác định precedence và fallback, kiểm tra authorization ở server-side, theo dõi guardrails và có kill switch đáng tin cậy. Feature flag cũng cần owner và vòng đời cleanup. Khi deployment, release và dữ liệu được quản lý riêng nhưng phối hợp qua pipeline, nhóm có thể phát hành thay đổi theo từng bước, giảm phạm vi ảnh hưởng và kiểm soát tốt hơn tác động đến người dùng.

