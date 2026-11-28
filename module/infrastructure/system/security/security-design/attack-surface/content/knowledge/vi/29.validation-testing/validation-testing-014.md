# Regression test

## Mục tiêu bài học

Một thay đổi bảo mật có thể khắc phục được phát hiện hiện tại nhưng đồng thời làm xuất hiện điểm yếu khác. Ví dụ, đội vận hành thu hẹp firewall rule để đóng một cổng không cần thiết, nhưng vô tình mở một route khác; đội phát triển sửa kiểm tra quyền ở một API, nhưng endpoint tương tự vẫn thiếu kiểm tra; hoặc một module IaC được cập nhật khiến bucket mới trở thành public. Kiểm thử hồi quy giúp xác nhận các kiểm soát đã hoạt động trước đó vẫn còn hiệu lực sau thay đổi.

Trong quản lý bề mặt tấn công, regression test cần kiểm tra lại tài sản, điểm vào, danh tính, luồng dữ liệu, ranh giới tin cậy và cấu hình hạ tầng có thể bị ảnh hưởng bởi một thay đổi. Bài học hướng dẫn cách chọn ca kiểm thử, xây dựng bộ kiểm thử có thể lặp lại, tích hợp vào quy trình thay đổi và quản lý bằng chứng.

Sau bài học, người học có thể:

- Phân biệt kiểm thử hồi quy với kiểm thử lại một phát hiện sau khắc phục.
- Xác định phạm vi hồi quy dựa trên thành phần thay đổi và các phụ thuộc liên quan.
- Thiết kế ca kiểm thử bảo mật cho ứng dụng, API, mạng, cloud, danh tính và luồng dữ liệu.
- Tự động hóa các kiểm tra phù hợp trong CI/CD và quy trình thay đổi hạ tầng.
- Đánh giá kết quả, xử lý lỗi hồi quy và duy trì bộ kiểm thử theo vòng đời hệ thống.

## 1. Kiểm thử hồi quy là gì?

**Kiểm thử hồi quy (regression test)** là việc chạy lại các kiểm thử đã xác định sau một thay đổi để phát hiện hành vi cũ bị phá vỡ hoặc kiểm soát bảo mật bị suy giảm. Thay đổi có thể là sửa lỗi, nâng cấp thư viện, thay cấu hình, triển khai tính năng, cập nhật policy IAM, đổi route, di chuyển cloud resource hoặc điều chỉnh pipeline.

Kiểm thử hồi quy bảo mật trả lời câu hỏi: “Sau thay đổi này, những đường truy cập và kiểm soát đã được xác nhận trước đó còn đúng không?” Nó có thể kiểm tra:

- Điểm vào không được phê duyệt vẫn bị chặn.
- Người dùng và workload chỉ truy cập đúng tài nguyên và thao tác được cấp.
- Dữ liệu nhạy cảm không bị đưa sang luồng hoặc đích mới.
- Ranh giới mạng và trust boundary vẫn được thực thi.
- Cấu hình cloud vẫn đáp ứng baseline về exposure, mã hóa, logging và chia sẻ.
- Kiểm soát phát hiện và phản ứng vẫn nhận được sự kiện cần thiết.

Kiểm thử hồi quy khác với **retest**. Retest tập trung xác minh một phát hiện cụ thể đã được khắc phục hay chưa. Regression test kiểm tra các hành vi và kiểm soát liên quan để phát hiện tác động phụ của thay đổi. Một quy trình hoàn chỉnh thường dùng cả hai: retest xác nhận lỗi cũ đã đóng; regression test xác nhận các vùng lân cận không bị suy giảm.

| Hoạt động | Câu hỏi chính | Ví dụ |
|---|---|---|
| Retest | Lỗ hổng hoặc phát hiện đã được sửa chưa? | Endpoint trước đây bỏ qua xác thực giờ từ chối yêu cầu không có token |
| Regression test | Thay đổi có làm hỏng kiểm soát khác không? | API hợp lệ vẫn hoạt động, endpoint khác vẫn kiểm tra quyền, log vẫn ghi nhận từ chối |
| Smoke test | Dịch vụ có hoạt động cơ bản sau triển khai không? | Health check trả về trạng thái bình thường |
| Acceptance test | Hệ thống có đáp ứng yêu cầu nghiệp vụ đã thống nhất không? | Người dùng được phép hoàn tất luồng đặt hàng |

Smoke test hoặc acceptance test có thể là một phần của bộ hồi quy, nhưng tự chúng không đủ để chứng minh kiểm soát bảo mật vẫn hiệu lực.

## 2. Khi nào cần chạy kiểm thử hồi quy?

Không nên chỉ chạy hồi quy khi có bản phát hành ứng dụng. Bề mặt tấn công thay đổi qua mã nguồn, hạ tầng, danh tính, dữ liệu và tích hợp.

| Sự kiện thay đổi | Vùng cần xem xét hồi quy |
|---|---|
| Sửa mã nguồn hoặc dependency | Route, xác thực, phân quyền, kiểm tra đầu vào, xử lý lỗi, serialization và dependency liên quan |
| Thay API contract hoặc gateway | Method, route, schema, authentication, authorization, rate limit, CORS và endpoint cũ |
| Thay IAM role hoặc trust policy | Quyền của workload, quyền liên account, quyền đọc secret, khả năng giả mạo role và audit log |
| Thay firewall, subnet hoặc route | Public exposure, kết nối east-west, đường quản trị, egress và kết nối dự phòng |
| Tạo hoặc sửa cloud resource | Public access, encryption, backup, identity binding, logging, endpoint và tag/owner |
| Thay đổi luồng dữ liệu | Nguồn, đích, phân loại dữ liệu, quyền truy cập, masking, retention và chia sẻ bên thứ ba |
| Nâng cấp nền tảng hoặc runtime | Cấu hình mặc định, quyền tiến trình, secret handling, TLS, container policy và telemetry |
| Thay đổi CI/CD hoặc IaC module | Quyền runner, nguồn artifact, policy gate, state, secret và cấu hình được triển khai |
| Thay đổi tích hợp hoặc nhà cung cấp | Token scope, callback, webhook signature, network allowlist, dữ liệu chia sẻ và cơ chế thu hồi |

Ngoài các sự kiện trên, cần chạy bộ hồi quy theo chu kỳ phù hợp với mức độ rủi ro, đặc biệt với dịch vụ quan trọng hoặc môi trường có thay đổi thường xuyên. Nếu có thay đổi khẩn cấp, kiểm thử cần được thực hiện trong thời gian sớm nhất theo quy trình emergency change.

## 3. Xác định phạm vi hồi quy từ tác động của thay đổi

Phạm vi kiểm thử cần đủ rộng để bao phủ các phụ thuộc có thể bị ảnh hưởng, nhưng phải dựa trên kiến trúc và bằng chứng. Một thay đổi nhỏ ở thư viện dùng chung có thể tác động tới nhiều dịch vụ; một thay đổi ở một rule mạng có thể ảnh hưởng nhiều workload trong cùng subnet.

### 3.1. Bắt đầu từ đối tượng thay đổi

Ghi nhận change ID, commit, module IaC, resource ID, policy hoặc thành phần được sửa. Xác định lý do, mục tiêu, môi trường, người thực hiện và cách rollback. Không chỉ dựa vào tên ticket; cần đọc diff hoặc cấu hình trước/sau để hiểu hành vi thực tế đã thay đổi.

### 3.2. Lần theo phụ thuộc

Từ thành phần thay đổi, lần theo các quan hệ:

- Thành phần nào gọi nó và thành phần nào được nó gọi?
- Danh tính nào có quyền truy cập hoặc đảm nhận role liên quan?
- Dữ liệu nào đi qua hoặc được lưu bởi thành phần?
- Điểm vào nào dẫn tới thành phần và route nào có thể bỏ qua lớp kiểm soát?
- Network policy, DNS, gateway hoặc service mesh nào ảnh hưởng đường đi?
- Log và cảnh báo nào cần hoạt động để phát hiện hành vi bất thường?

Sơ đồ dependency, data flow diagram, inventory tài sản và attack path giúp xác định phạm vi. Nếu inventory chưa đầy đủ, ghi nhận giới hạn và ưu tiên kiểm tra những phụ thuộc có khả năng ảnh hưởng cao.

### 3.3. Xác định các hành vi cần giữ nguyên

Viết các điều kiện bảo mật trước khi thay đổi. Ví dụ:

- Chỉ API gateway được gọi backend trên cổng dịch vụ.
- Danh tính `order-worker` chỉ đọc queue và cập nhật trạng thái đơn hàng cần thiết.
- Bucket tệp đính kèm không cho phép truy cập công khai.
- Dữ liệu khách hàng không được ghi vào log ứng dụng.
- Mọi lần truy cập bị từ chối tới endpoint quản trị đều được ghi nhận.

Các điều kiện này trở thành tiêu chí mong đợi của ca hồi quy. Chúng cần cụ thể và có thể kiểm chứng bằng kết quả quan sát được.

### 3.4. Xác định vùng ngoài phạm vi

Ghi rõ thành phần không bị thay đổi và lý do không đưa vào vòng hồi quy hiện tại. Nếu phụ thuộc không rõ hoặc có shared component, không nên loại bỏ chỉ vì diff không nhắc trực tiếp tới nó. Một thư viện xác thực, module mạng hoặc role dùng chung có thể tác động rộng hơn file được sửa.

## 4. Thiết kế bộ kiểm thử hồi quy bảo mật

Một bộ kiểm thử tốt gồm các ca dương tính và âm tính, kiểm tra hành vi nghiệp vụ hợp lệ và hành vi cần bị ngăn chặn.

| Nhóm kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Unit/security unit test | Kiểm tra logic kiểm soát ở mức hàm hoặc module | Người dùng tenant A không đọc được object thuộc tenant B |
| API/contract test | Xác minh route, method, schema và yêu cầu xác thực | Endpoint export yêu cầu scope phù hợp; method không hỗ trợ bị từ chối |
| Integration test | Kiểm tra kiểm soát giữa các thành phần | Worker chỉ nhận message từ publisher được phép |
| Infrastructure test | Kiểm tra trạng thái cấu hình mạng và cloud | Bucket không public; database chỉ nhận kết nối từ workload đã xác định |
| Identity/policy test | Kiểm tra quyền hiệu lực và trust relationship | Role không thể sửa IAM policy hoặc đảm nhận từ principal ngoài danh sách |
| Data flow test | Kiểm tra nguồn, đích và xử lý dữ liệu | Trường nhạy cảm không xuất hiện trong log hoặc payload không được phép |
| Detection test | Kiểm tra log, cảnh báo và phản ứng | Thay đổi public access tạo audit event và cảnh báo tới đúng kênh |
| End-to-end test | Kiểm tra đường đi từ điểm vào tới tài sản đích | Luồng đặt hàng hợp lệ hoạt động, yêu cầu trái phép bị chặn tại đúng lớp |

Không cần chạy mọi loại kiểm thử cho mọi thay đổi. Chọn loại phù hợp với tác động và rủi ro, đồng thời giữ lại một tập kiểm thử nền cho các kiểm soát cốt lõi.

## 5. Viết ca kiểm thử có thể lặp lại

Mỗi ca kiểm thử nên có ID ổn định, mục tiêu, điều kiện trước, dữ liệu thử, bước thực hiện, kết quả mong đợi, bằng chứng và người chịu trách nhiệm. Ca kiểm thử phải đủ cụ thể để một người khác có thể chạy lại và hiểu tại sao kết quả đạt hoặc không đạt.

Mẫu cấu trúc:

```yaml
test_id: REG-IAM-014
title: "Workload role không đọc được secret ngoài phạm vi"
control_objective: "Giới hạn quyền đọc secret theo workload"
scope:
  environment: "staging"
  identity: "order-worker-test-role"
preconditions:
  - "Role được gắn vào workload kiểm thử"
  - "Có secret thử nghiệm được phép và secret thử nghiệm ngoài phạm vi"
steps:
  - "Gọi thao tác đọc secret được cấp quyền"
  - "Thử đọc secret ngoài phạm vi bằng cùng danh tính"
expected:
  - "Secret được phép đọc thành công"
  - "Secret ngoài phạm vi bị từ chối"
evidence:
  - "identity-policy-evaluation"
  - "cloud-audit-event"
severity_on_failure: "high"
owner: "platform-security"
```

Đây là mẫu minh họa. Dùng dữ liệu giả lập và secret thử nghiệm; không đưa giá trị bí mật thật vào ca kiểm thử hoặc log. Tên ID, cấu trúc và mức độ nghiêm trọng cần phù hợp với hệ thống kiểm thử của tổ chức.

Một ca tốt tránh kết quả mơ hồ như “không truy cập được”. Nên ghi rõ yêu cầu bị từ chối ở lớp nào, mã trạng thái hoặc sự kiện mong đợi, và bằng chứng nào xác nhận kiểm soát đã thực thi.

## 6. Ví dụ kiểm thử theo từng vùng bề mặt tấn công

### 6.1. Điểm vào và API

Sau khi thay API gateway hoặc router, kiểm tra:

- Route được phê duyệt vẫn hoạt động với danh tính hợp lệ.
- Route không được công bố hoặc route cũ không vô tình được mở lại.
- Method không hỗ trợ bị từ chối.
- Yêu cầu thiếu token, token hết hạn hoặc sai audience bị từ chối.
- Danh tính có token hợp lệ nhưng thiếu scope vẫn không thực hiện được thao tác nhạy cảm.
- Kiểm tra quyền theo object và tenant vẫn được thực hiện ở backend.
- Rate limit, request size và schema validation vẫn hoạt động.

Không chỉ kiểm tra API gateway. Nếu backend có thể được gọi trực tiếp qua địa chỉ nội bộ hoặc listener khác, cần xác minh đường đó không bỏ qua kiểm soát ở gateway.

### 6.2. Danh tính và quyền

Sau khi sửa role hoặc policy, kiểm tra cả quyền được phép và quyền phải bị từ chối. Đánh giá quyền hiệu lực sau khi kết hợp policy gắn trực tiếp, policy kế thừa, group, trust relationship và quyền của nền tảng. Kiểm tra khả năng giả mạo role, cấp quyền mới, đọc secret, truy cập dữ liệu ngoài phạm vi và sử dụng credential đã thu hồi.

Một policy diff nhỏ có thể thay đổi quyền trên nhiều tài nguyên. Vì vậy, regression test cần đánh giá principal và resource thực tế, không chỉ tìm chuỗi quyền trong file policy.

### 6.3. Mạng và cloud exposure

Sau khi thay firewall, route, subnet hoặc load balancer, kiểm tra:

- Đường vào công khai chỉ còn listener được phê duyệt.
- Backend không thể bị truy cập trực tiếp từ nguồn không được phép.
- IPv4 và IPv6 có cùng ý định kiểm soát.
- Luồng east-west giữa các workload bị giới hạn đúng phạm vi.
- Egress chỉ tới đích cần thiết và không tạo đường ra ngoài ngoài dự kiến.
- Kết nối quản trị chỉ hoạt động từ mạng và danh tính quản trị được phép.
- Failover, autoscaling và instance mới vẫn nhận chính sách tương đương.

### 6.4. Dữ liệu và luồng tích hợp

Sau khi thay schema, pipeline dữ liệu hoặc tích hợp, kiểm tra nguồn và đích, phân loại dữ liệu, quyền đọc/ghi, mã hóa, retention, masking và log. Xác minh payload không chứa trường nhạy cảm không cần thiết, dữ liệu không bị gửi tới tenant hoặc endpoint khác và quyền chia sẻ không mở rộng ngoài dự kiến.

### 6.5. Logging và phát hiện

Sau khi thay cấu hình log, agent, collector hoặc SIEM rule, tạo các sự kiện kiểm thử đã được phê duyệt: đăng nhập thất bại, truy cập bị từ chối, thay đổi quyền, thay đổi public exposure và thao tác quản trị. Xác nhận sự kiện được ghi ở nguồn, chuyển tới nơi tập trung, giữ đúng trường cần thiết và tạo cảnh báo theo ngưỡng.

Kiểm tra quyền sửa hoặc xóa log và tình huống collector ngừng hoạt động. Một kiểm soát ngăn truy cập nhưng không để lại dấu vết có thể làm giảm khả năng phát hiện sự cố.

## 7. Quy trình chạy regression test

1. **Nhận thay đổi.** Ghi change ID, commit, resource hoặc policy bị sửa, mục tiêu và môi trường triển khai.
2. **Đánh giá tác động.** Dùng dependency, inventory, data flow và attack path để xác định thành phần cùng kiểm soát liên quan.
3. **Chọn bộ kiểm thử.** Chọn ca nền và ca bổ sung theo loại thay đổi, mức rủi ro và lịch sử lỗi.
4. **Chuẩn bị môi trường.** Dùng staging hoặc môi trường cô lập có cấu hình tương đương; chuẩn bị dữ liệu giả lập, danh tính kiểm thử và bằng chứng trước/sau.
5. **Chạy kiểm thử trước triển khai khi có thể.** Kiểm tra IaC, policy, dependency và API contract để phát hiện lỗi sớm.
6. **Triển khai theo quy trình.** Lưu phiên bản cấu hình, change ID, người phê duyệt và phương án rollback.
7. **Chạy hồi quy sau triển khai.** Kiểm tra các hành vi hợp lệ, hành vi bị từ chối, đường truy cập phụ và các kiểm soát giám sát.
8. **Phân loại kết quả.** Ghi PASS, FAIL, BLOCKED hoặc NOT RUN cùng lý do và bằng chứng.
9. **Xử lý lỗi và xác minh lại.** Sửa nguyên nhân, chạy lại ca thất bại và các ca liên quan để xác nhận không phát sinh lỗi mới.
10. **Cập nhật bộ kiểm thử.** Bổ sung ca mới khi phát hiện một dạng hồi quy chưa được bao phủ; rà soát ca cũ khi kiến trúc thay đổi.

Luồng kiểm thử có thể biểu diễn như sau:

```mermaid
flowchart TD
    A[Thay đổi mã nguồn hoặc cấu hình] --> B[Phân tích tác động và phụ thuộc]
    B --> C[Chọn ca hồi quy theo rủi ro]
    C --> D[Kiểm tra trước triển khai]
    D --> E{Pre-deploy đạt?}
    E -->|Không| F[Sửa thay đổi và chạy lại]
    F --> D
    E -->|Có| G[Triển khai theo change control]
    G --> H[Chạy hồi quy sau triển khai]
    H --> I{Tất cả kiểm soát đạt?}
    I -->|Không| J[Rollback hoặc khắc phục có kiểm soát]
    J --> C
    I -->|Có| K[Lưu bằng chứng và cập nhật baseline]
```

Trong thực tế, một số kiểm thử cần chạy sau triển khai vì chỉ có thể quan sát trạng thái runtime. Với thay đổi rủi ro cao, có thể cần kiểm tra thủ công hoặc phê duyệt bổ sung trước khi mở lưu lượng cho người dùng.

## 8. Tự động hóa trong CI/CD và quản lý hạ tầng

Tự động hóa giúp kiểm tra nhất quán và giảm phụ thuộc vào trí nhớ của người triển khai. Có thể chia kiểm tra thành các lớp:

| Giai đoạn pipeline | Kiểm tra phù hợp | Ví dụ kết quả cần lưu |
|---|---|---|
| Pull request | Unit test, SAST, dependency check, secret scan, API contract | Commit, test report, finding ID |
| IaC plan | Policy-as-code, public exposure, IAM wildcard, encryption, logging | Plan artifact, policy decision, resource diff |
| Build artifact | Image scan, provenance, signature, dependency inventory | Digest, SBOM, signature verification |
| Pre-deploy | Integration test, identity policy test, network policy test | Test run ID, environment, expected/actual |
| Post-deploy | Smoke test, endpoint reachability, authorization, logging and alert test | Deployment ID, runtime config snapshot, telemetry |
| Scheduled | Drift detection, stale endpoint, access review, regression suite nền | Snapshot, owner, finding, remediation due date |

Ví dụ một bộ policy-as-code có thể kiểm tra rằng resource storage không bật public access và database không có public endpoint. Quy tắc cần được thiết kế theo chuẩn nội bộ và loại dịch vụ thực tế. Nếu pipeline chỉ quét những resource được khai báo trong một thư mục, cần có kiểm tra bổ sung để phát hiện tài nguyên tạo thủ công ngoài IaC.

Không nên cho một kiểm thử tự động có quyền phá hủy hoặc thay đổi production ngoài phạm vi. Các ca xác minh quyền và kết nối nên dùng danh tính thử nghiệm, dữ liệu giả lập và thao tác chỉ đọc khi có thể. Kiểm thử tạo tải, khai thác hoặc thay đổi cấu hình cần môi trường và phê duyệt phù hợp.

## 9. Quản lý kết quả và lỗi hồi quy

Một kết quả kiểm thử cần phân biệt rõ:

- **PASS:** kết quả thực tế đáp ứng tiêu chí mong đợi và có bằng chứng.
- **FAIL:** hành vi thực tế vi phạm tiêu chí bảo mật hoặc nghiệp vụ.
- **BLOCKED:** không thể chạy do thiếu quyền, môi trường, dữ liệu hoặc phụ thuộc.
- **NOT RUN:** ca kiểm thử được loại khỏi lần chạy; phải ghi lý do và người chấp nhận.

Không được coi BLOCKED hoặc NOT RUN là PASS. Nếu một kiểm soát quan trọng không thể kiểm thử, báo cáo cần nêu rủi ro còn lại và yêu cầu quyết định của người có thẩm quyền.

Khi có lỗi hồi quy:

1. Xác định ca kiểm thử, phiên bản thay đổi và môi trường gây lỗi.
2. Kiểm tra xem lỗi là thay đổi hành vi ngoài dự kiến, dữ liệu thử không hợp lệ hay môi trường không tương đương.
3. Đánh giá khả năng khai thác, phạm vi tài sản và tác động tới dữ liệu hoặc dịch vụ.
4. Chặn phát hành, rollback hoặc áp dụng biện pháp giảm thiểu theo mức độ rủi ro.
5. Sửa nguyên nhân gốc, chạy lại ca thất bại và các ca có quan hệ.
6. Ghi nhận bài học và bổ sung ca hồi quy nếu bộ kiểm thử chưa phát hiện được vấn đề.

Một lỗi chỉ được đóng khi đã có bằng chứng về kết quả sau sửa và phạm vi kiểm thử cần thiết. Không xóa ca kiểm thử chỉ vì nó làm pipeline thất bại; trước hết phải xác minh tiêu chí còn đúng hay không.

## 10. Ví dụ: thay đổi policy cho bucket tệp đính kèm

Orchid Commerce thay module IaC để cho phép worker xử lý đơn hàng đọc tệp đính kèm từ bucket `orders-attachments-prod`. Trước thay đổi, bucket chỉ cho phép service role của ứng dụng đọc object. Trong bản thay đổi, một policy mới được thêm để hỗ trợ một tác vụ báo cáo.

Phân tích diff cho thấy policy mới thêm quyền đọc cho một principal dùng chung. Nhóm kiểm thử xác định các điều kiện cần giữ:

- Worker được phép đọc object thuộc phạm vi xử lý đơn hàng.
- Tác vụ báo cáo chỉ được đọc prefix hoặc dataset đã được phê duyệt.
- Anonymous principal và account bên ngoài không được đọc bucket.
- Không có public ACL hoặc public access point.
- Audit log ghi nhận thao tác đọc và thay đổi policy.
- Ứng dụng vẫn tải được tệp hợp lệ sau thay đổi.

Ca hồi quy có thể gồm:

| ID | Thao tác | Kết quả mong đợi |
|---|---|---|
| REG-STOR-01 | Worker đọc object trong prefix được cấp | Cho phép |
| REG-STOR-02 | Worker đọc object ngoài prefix | Từ chối |
| REG-STOR-03 | Principal không xác thực đọc object | Từ chối |
| REG-STOR-04 | Principal từ account không được tin cậy đọc object | Từ chối |
| REG-STOR-05 | Kiểm tra public access configuration | Không có public access |
| REG-STOR-06 | Đọc audit event sau thao tác thử nghiệm | Sự kiện xuất hiện với đúng principal và resource |

Nhóm chạy policy check trên IaC trước triển khai, sau đó xác minh policy thực tế trên môi trường staging bằng danh tính thử nghiệm. Khi tất cả ca đạt, thay đổi được triển khai theo quy trình. Sau triển khai, nhóm kiểm tra lại cấu hình bucket, quyền hiệu lực và audit event. Nếu principal dùng chung vẫn đọc được toàn bộ bucket, phát hành phải dừng để thu hẹp quyền và chạy lại bộ hồi quy.

Ví dụ cho thấy một thay đổi có mục tiêu hợp lệ vẫn có thể mở rộng quyền ngoài dự kiến. Bộ hồi quy cần kiểm tra cả chức năng mới và những hành vi từ chối vốn phải được duy trì.

## 11. Bằng chứng và khả năng truy vết

Mỗi lần chạy nên lưu tối thiểu:

- Change ID, commit, phiên bản artifact hoặc resource configuration.
- Bộ kiểm thử và phiên bản từng ca đã chạy.
- Môi trường, account, region, danh tính và dữ liệu thử nghiệm.
- Thời điểm chạy, người hoặc pipeline khởi tạo và công cụ thực hiện.
- Kết quả mong đợi, kết quả thực tế, trạng thái và log liên quan.
- Finding ID cho lỗi, quyết định ngoại lệ và người chấp nhận rủi ro.
- Liên kết tới bằng chứng được lưu trong hệ thống có kiểm soát quyền truy cập.

Không lưu token, mật khẩu, dữ liệu khách hàng hoặc secret thật trong báo cáo. Nếu log có dữ liệu nhạy cảm, cần giới hạn quyền truy cập và áp dụng thời hạn lưu giữ. Bằng chứng phải đủ để tái hiện quyết định mà không tạo thêm một bản sao dữ liệu nhạy cảm không cần thiết.

## 12. Chỉ số đánh giá hiệu quả

Chỉ số cần phản ánh khả năng phát hiện hồi quy và chất lượng bao phủ, không chỉ số lượng test đã chạy.

| Chỉ số | Cách hiểu | Lưu ý |
|---|---|---|
| Tỷ lệ thay đổi có regression test | Số thay đổi thuộc phạm vi có bộ kiểm thử phù hợp trên tổng thay đổi cần kiểm thử | Cần định nghĩa rõ loại thay đổi trong mẫu số |
| Tỷ lệ ca PASS/FAIL/BLOCKED | Phân bố kết quả của bộ kiểm thử | BLOCKED cao có thể chỉ ra vấn đề môi trường hoặc quyền |
| Thời gian phát hiện lỗi hồi quy | Thời gian từ triển khai thay đổi tới khi lỗi được phát hiện | Phân biệt phát hiện trong pipeline với phát hiện sau phát hành |
| Tỷ lệ tái diễn | Số lỗi đã khắc phục nhưng xuất hiện lại | Cần liên kết finding, change và regression case |
| Độ bao phủ kiểm soát trọng yếu | Tỷ lệ kiểm soát quan trọng có ca kiểm thử và bằng chứng gần nhất | Không đồng nghĩa với bao phủ mọi đường tấn công |
| Tỷ lệ ca có owner và bằng chứng | Khả năng duy trì, giải thích và tái chạy bộ kiểm thử | Ca không có owner dễ trở nên lỗi thời |

Không dùng tỷ lệ PASS cao làm bằng chứng duy nhất rằng hệ thống an toàn. Bộ test có thể thiếu ca, thiếu môi trường hoặc chỉ kiểm tra những điều kiện dễ đạt. Cần rà soát định kỳ các sự cố, phát hiện mới và thay đổi kiến trúc để tìm khoảng trống trong bộ hồi quy.

## 13. Duy trì bộ kiểm thử theo vòng đời

Bộ hồi quy cần thay đổi cùng hệ thống. Khi thêm endpoint, role, dịch vụ cloud, data flow hoặc tích hợp, cần xem xét thêm ca tương ứng. Khi loại bỏ tính năng, xác minh phụ thuộc và gỡ ca đã lỗi thời sau khi có bằng chứng.

Nên tổ chức bộ kiểm thử theo các lớp:

- **Bộ nền cốt lõi:** xác thực, phân quyền, public exposure, secret handling, logging và các luồng dữ liệu nhạy cảm.
- **Bộ theo dịch vụ:** API, queue, storage, database, workload, identity và tích hợp của từng dịch vụ.
- **Bộ theo thay đổi:** ca bổ sung được chọn từ diff và phân tích tác động.
- **Bộ định kỳ:** kiểm tra drift, endpoint cũ, quyền thừa và cấu hình có thể thay đổi ngoài pipeline.

Mỗi ca cần có owner, tần suất, môi trường hỗ trợ và điều kiện hết hiệu lực. Thay đổi kiến trúc hoặc chính sách có thể làm tiêu chí mong đợi không còn đúng; khi đó phải cập nhật có kiểm soát, lưu lý do và người phê duyệt.

## 14. Những sai lầm thường gặp

- **Chỉ retest phát hiện gốc:** bỏ qua các kiểm soát liên quan có thể bị thay đổi làm suy giảm.
- **Chỉ kiểm tra luồng hợp lệ:** không xác nhận hành vi trái phép vẫn bị từ chối.
- **Chạy lại toàn bộ test mà không phân tích tác động:** tăng thời gian pipeline nhưng vẫn có thể bỏ sót kiểm soát đặc thù.
- **Dùng môi trường khác biệt:** kết quả staging không phản ánh production do policy, identity hoặc network khác nhau.
- **Coi BLOCKED là PASS:** che giấu khoảng trống kiểm chứng.
- **Chỉ kiểm tra file IaC:** không xác minh cấu hình thực tế và thay đổi thủ công.
- **Không kiểm tra đường vòng:** API gateway chặn đúng nhưng backend vẫn truy cập trực tiếp.
- **Không lưu bằng chứng:** không thể tái hiện kết quả hoặc xác định phiên bản đã kiểm thử.
- **Bỏ qua lỗi kiểm thử cũ:** ca lỗi lâu ngày bị tắt để pipeline xanh, làm giảm độ tin cậy của bộ hồi quy.
- **Không cập nhật test khi kiến trúc đổi:** bộ kiểm thử không còn bao phủ endpoint, danh tính hoặc data flow mới.

## 15. Checklist triển khai regression test

- [ ] Change ID, diff và mục tiêu thay đổi đã được ghi nhận.
- [ ] Tác động tới tài sản, endpoint, danh tính, dữ liệu, mạng và phụ thuộc đã được phân tích.
- [ ] Tiêu chí bảo mật cần duy trì được mô tả rõ và có thể kiểm chứng.
- [ ] Bộ kiểm thử có cả hành vi hợp lệ và hành vi phải bị từ chối.
- [ ] Ca kiểm thử có ID, owner, precondition, dữ liệu thử, expected result và evidence.
- [ ] Môi trường, danh tính và dữ liệu thử phù hợp với phạm vi.
- [ ] Kiểm tra trước triển khai và sau triển khai được chọn theo rủi ro.
- [ ] Kết quả PASS, FAIL, BLOCKED và NOT RUN được phân biệt rõ.
- [ ] Lỗi hồi quy có đánh giá tác động, người xử lý và quyết định release/rollback.
- [ ] Ca liên quan được chạy lại sau khi sửa lỗi.
- [ ] Bằng chứng được lưu an toàn và liên kết với change/finding.
- [ ] Bộ kiểm thử được cập nhật khi có endpoint, service, identity hoặc data flow mới.

## 16. Kết luận

Regression test bảo đảm thay đổi không làm suy giảm các kiểm soát đã được xác nhận. Muốn có kết quả đáng tin cậy, nhóm cần phân tích tác động, lần theo phụ thuộc, xác định hành vi bảo mật cần giữ, kiểm tra cả luồng hợp lệ và luồng bị từ chối, rồi lưu bằng chứng theo phiên bản thay đổi. Khi được duy trì trong CI/CD và quy trình quản lý hạ tầng, bộ hồi quy giúp phát hiện sớm cấu hình drift, quyền mở rộng ngoài dự kiến và điểm vào bị mở lại trong suốt vòng đời hệ thống.
