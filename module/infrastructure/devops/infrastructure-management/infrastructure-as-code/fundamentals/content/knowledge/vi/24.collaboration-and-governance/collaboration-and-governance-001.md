# Xác định chủ sở hữu mã, trạng thái và tài nguyên

Trong một hệ thống Infrastructure as Code (IaC), mã nguồn có thể được nhiều nhóm cùng sửa, state có thể được dùng bởi nhiều pipeline và tài nguyên cloud có thể phục vụ nhiều ứng dụng. Nếu không xác định rõ ai chịu trách nhiệm cho từng phần, nhóm dễ gặp các vấn đề như hai pipeline cùng thay đổi một state, resource không có người xử lý khi xảy ra sự cố, pull request bị bỏ quên hoặc tài nguyên vẫn tồn tại sau khi dịch vụ đã ngừng hoạt động.

Quản trị IaC cần làm rõ ba loại quyền sở hữu có liên quan nhưng khác nhau: **chủ sở hữu mã và module**, **chủ sở hữu state và quy trình triển khai**, và **chủ sở hữu tài nguyên hoặc dịch vụ**. Bên cạnh đó, cần định nghĩa trạng thái của thay đổi và tài nguyên, nguồn dữ liệu có thẩm quyền cho mỗi trạng thái, cùng quy trình bàn giao khi trách nhiệm thay đổi.

## 1. Vì sao cần xác định ownership?

Ownership cho biết ai chịu trách nhiệm bảo đảm một thành phần được duy trì, thay đổi và vận hành đúng cách. Trong IaC, ownership giúp trả lời:

- Ai review và phê duyệt thay đổi trong repository hoặc module?
- Ai chịu trách nhiệm về state backend, khóa state và phục hồi?
- Ai quyết định tài nguyên nào được tạo, thay thế hoặc xóa?
- Ai nhận cảnh báo khi resource hoặc dịch vụ gặp sự cố?
- Ai cập nhật cấu hình khi có drift hoặc thay đổi yêu cầu?
- Ai xác nhận tài nguyên có thể ngừng hoạt động và được xóa?
- Ai tiếp nhận trách nhiệm khi team, ứng dụng hoặc dự án chuyển giao?

Nếu ownership không rõ, một thay đổi có thể được merge mà không có người hiểu tác động; một resource có thể bị bỏ mặc vì nhóm viết module nghĩ rằng nhóm ứng dụng quản lý nó, trong khi nhóm ứng dụng lại cho rằng đó là trách nhiệm của nền tảng.

Ownership không nhất thiết có nghĩa một người trực tiếp thực hiện mọi thao tác. Một team có thể sở hữu dịch vụ, platform team vận hành module dùng chung, security team xác định guardrails và finance quản lý cost center. Điều quan trọng là trách nhiệm quyết định, thực thi, hỗ trợ và phê duyệt phải được ghi rõ.

## 2. Phân biệt các loại ownership

| Phạm vi | Chủ sở hữu chịu trách nhiệm chính | Ví dụ trách nhiệm |
|---|---|---|
| Repository hoặc mã IaC | Code owner / maintainer | Review, chất lượng, cấu trúc, dependency và phát hành mã |
| Module dùng chung | Module owner | Interface, versioning, tương thích và tài liệu sử dụng |
| Root module hoặc môi trường | Environment owner / deployment owner | Cấu hình môi trường, plan, apply và thay đổi theo môi trường |
| State và backend | State owner / platform operator | Quyền truy cập, locking, backup, versioning và restore |
| Tài nguyên cloud | Resource owner | Cấu hình, bảo mật, vòng đời, chi phí và xử lý sự cố |
| Dịch vụ hoặc workload | Service owner | SLO, vận hành, phụ thuộc, dữ liệu và trải nghiệm người dùng |
| Chính sách | Policy owner / governance owner | Quy tắc, ngoại lệ, kiểm thử và cập nhật policy |

Một tài nguyên có thể có nhiều bên tham gia, nhưng cần xác định một đầu mối chịu trách nhiệm cuối cùng cho từng quyết định. Ví dụ, platform team sở hữu module mạng dùng chung, còn application team sở hữu workload sử dụng subnet do module đó tạo.

Không nên dùng một trường `owner` duy nhất để thể hiện tất cả các vai trò. Owner của mã, owner của state, operator của tài nguyên và đơn vị chịu chi phí có thể khác nhau. Nếu cần, dùng các trường riêng như `code_owner`, `service_owner`, `resource_owner`, `managed_by` và `cost_center`.

## 3. Xác định owner cho repository và thư mục IaC

Repository IaC cần có maintainer rõ ràng. Với repository lớn, ownership có thể được chia theo thư mục hoặc nhóm thành phần:

```text
infrastructure/
  modules/
    network/             # platform team
    database/            # data platform team
    application/         # application platform team
  environments/
    dev/                 # development environment owners
    staging/              # release engineering
    production/           # production operations
  policies/               # security governance
```

Ví dụ trên chỉ minh họa cách chia phạm vi. Tổ chức cần chọn ranh giới phù hợp với cấu trúc repository và cách các team thực sự vận hành.

File `CODEOWNERS` của GitHub hoặc cơ chế tương đương trên nền tảng Git có thể gắn nhóm review cho từng đường dẫn:

```text
# Shared infrastructure modules
/infrastructure/modules/network/       @org/platform-network
/infrastructure/modules/database/      @org/data-platform

# Environment roots
/infrastructure/environments/production/ @org/production-ops

# Security and governance policies
/infrastructure/policies/              @org/security-governance
```

CODEOWNERS giúp tự động yêu cầu review từ nhóm phù hợp, nhưng nó không thay thế branch protection, quyền merge hoặc quy trình phê duyệt triển khai. Cần cấu hình nền tảng Git để review bắt buộc được thực thi và không thể bị bỏ qua bởi người không có quyền.

Owner cần được rà soát khi team đổi tên, repository chuyển tổ chức hoặc module được bàn giao. Một file CODEOWNERS trỏ đến team đã giải thể không còn tạo ra trách nhiệm thực tế.

## 4. Quyền sở hữu module dùng chung

Module dùng chung có ảnh hưởng đến nhiều môi trường hoặc nhiều nhóm. Module owner cần chịu trách nhiệm về:

- Mục đích, phạm vi và các trường hợp module không hỗ trợ.
- Interface gồm input, output, kiểu dữ liệu, validation và default.
- Phiên bản Terraform và provider được hỗ trợ.
- Dependency lock, nguồn module và quy trình phát hành.
- Kiểm thử, security review và tài liệu migration.
- Tương thích ngược và thời điểm loại bỏ interface cũ.
- Kênh hỗ trợ và cách thông báo thay đổi phá vỡ.

Các nhóm sử dụng module chịu trách nhiệm cung cấp input phù hợp, review tác động lên workload của họ và cập nhật phiên bản theo quy trình. Module owner không nên tự ý apply thay đổi vào mọi môi trường tiêu thụ nếu không có quyền và quy trình triển khai được thống nhất.

Nên dùng version hoặc ref bất biến cho module được phát hành. Việc tham chiếu một nhánh di động như `main` có thể khiến cùng cấu hình nhận nội dung khác nhau theo thời điểm. Khi module phát hành phiên bản mới, caller cần chủ động nâng phiên bản và tạo plan mới.

## 5. Ownership của state và backend

State là dữ liệu vận hành quan trọng. Ownership của state cần xác định ai quản lý backend, ai có quyền đọc/ghi, ai được phép phục hồi và ai chịu trách nhiệm khi xảy ra lock hoặc hỏng state.

Những trách nhiệm cần phân công:

- Quản lý bucket/container hoặc dịch vụ backend.
- Cấu hình mã hóa, khóa KMS hoặc cơ chế tương đương.
- Phân quyền đọc, ghi, liệt kê, xóa và khôi phục.
- State locking và xử lý lock bị bỏ lại.
- Versioning, backup, retention và kiểm thử restore.
- Di chuyển state khi đổi backend hoặc tách/ghép phạm vi quản lý.
- Audit log và điều tra truy cập bất thường.

State owner thường là platform hoặc infrastructure operations team. Application team có thể được cấp quyền chạy pipeline trên state của dịch vụ mình, nhưng không nhất thiết được quyền quản trị backend hoặc đọc state của các nhóm khác.

### Một resource chỉ nên có một state owner có thẩm quyền

Nếu hai state độc lập cùng quản lý một resource, cả hai có thể đưa ra plan mâu thuẫn, ghi đè cấu hình hoặc cố xóa tài nguyên mà bên kia vẫn sử dụng. Cần xác định state nào là nguồn quản lý có thẩm quyền cho từng resource.

Khi cần chuyển resource giữa hai state, hãy dùng quy trình migration được hỗ trợ, phối hợp ngừng ghi, backup state, di chuyển địa chỉ resource và xác minh plan sau chuyển giao. Không để cả hai state cùng quản lý một đối tượng trong thời gian dài.

## 6. Ownership của tài nguyên và dịch vụ

Resource owner chịu trách nhiệm về tài nguyên trong toàn bộ vòng đời, từ tạo đến ngừng sử dụng. Các trách nhiệm thường gồm:

- Xác định mục đích và mức độ quan trọng của tài nguyên.
- Duy trì cấu hình, bản vá và yêu cầu bảo mật.
- Theo dõi health, capacity, backup và phục hồi.
- Xử lý drift hoặc thay đổi ngoài quy trình.
- Quản lý chi phí và tối ưu hóa mức sử dụng.
- Cập nhật owner khi dịch vụ chuyển nhóm.
- Phê duyệt việc ngừng sử dụng và xác nhận xóa.

Resource owner không nhất thiết là người có quyền quản trị trực tiếp trên cloud. Quyền thao tác có thể được giới hạn cho pipeline hoặc platform team; owner vẫn chịu trách nhiệm xác định thay đổi cần thiết và xác nhận kết quả.

Với dịch vụ production, nên có service owner chịu trách nhiệm tổng thể về chất lượng và vận hành. Các resource như database, network, compute và logging có thể có operator riêng, nhưng phải có thỏa thuận về escalation và ranh giới trách nhiệm.

## 7. Mô hình RACI cho thay đổi IaC

RACI giúp làm rõ vai trò trong một hoạt động:

- **Responsible (R):** người hoặc nhóm trực tiếp thực hiện.
- **Accountable (A):** người hoặc nhóm chịu trách nhiệm cuối cùng và quyết định.
- **Consulted (C):** bên cần được tham vấn.
- **Informed (I):** bên cần được thông báo.

Ví dụ ma trận cho một thay đổi module mạng production:

| Hoạt động | Module owner | Application owner | Platform operations | Security |
|---|---|---|---|---|
| Thiết kế thay đổi module | A/R | C | C | C |
| Kiểm tra tương thích caller | R | A/R | C | I |
| Review policy bảo mật | C | I | C | A/R |
| Tạo plan production | C | A | R | I |
| Phê duyệt tác động production | C | A | R | C |
| Apply và theo dõi | I | A | R | I |
| Xác nhận dịch vụ sau triển khai | C | A/R | R | I |

Ma trận thực tế cần chỉ định một vai trò Accountable rõ ràng cho từng hoạt động. Không nên có nhiều bên cùng nghĩ bên kia là người ra quyết định cuối cùng.

## 8. Trạng thái của mã và thay đổi

Trạng thái của thay đổi cần cho biết thay đổi đang ở giai đoạn nào và điều kiện nào để chuyển bước. Tên trạng thái tùy quy trình của tổ chức, nhưng có thể mô hình hóa như sau:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp thường gặp |
|---|---|---|
| Draft | Đang được chuẩn bị | Tác giả hoàn tất nội dung và tự kiểm tra |
| In review | Đang chờ review | Pull request được mở, owner được chỉ định |
| Changes requested | Cần sửa theo review | Tác giả cập nhật và yêu cầu review lại |
| Approved | Đạt yêu cầu review | Các reviewer và gate bắt buộc đã chấp thuận |
| Planned | Đã tạo plan cho target cụ thể | Plan gắn với commit, state và môi trường chính xác |
| Applied | Thay đổi đã được áp dụng | Apply thành công và ghi nhận kết quả |
| Verified | Đã xác minh sau triển khai | Health check, smoke test và gate bắt buộc đạt |
| Rejected / Canceled | Thay đổi bị từ chối hoặc hủy | Ghi rõ lý do và kết thúc luồng |

Trạng thái review và trạng thái triển khai là hai chiều khác nhau. Một pull request có thể được approved nhưng chưa applied; một lần apply có thể thành công nhưng verification chưa đạt. Không nên gộp tất cả thành một trường `status` nếu cần theo dõi độc lập.

Trạng thái cần có nguồn dữ liệu có thẩm quyền. Ví dụ, trạng thái review lấy từ nền tảng Git, trạng thái job từ CI/CD, trạng thái tài nguyên từ cloud API hoặc hệ thống quản lý cấu hình. Không nên duy trì một bảng thủ công khác với các nguồn này mà không có cơ chế đồng bộ.

## 9. Trạng thái vòng đời của tài nguyên

Tài nguyên cũng có vòng đời riêng. Có thể dùng một mô hình như:

1. **Requested:** có yêu cầu và owner được xác định.
2. **Provisioning:** pipeline đang tạo tài nguyên.
3. **Active:** tài nguyên được sử dụng và có owner.
4. **Degraded:** tài nguyên vẫn tồn tại nhưng có vấn đề về health hoặc năng lực.
5. **Maintenance:** đang được bảo trì hoặc thay đổi có kế hoạch.
6. **Retiring:** đã có quyết định ngừng sử dụng, đang xử lý phụ thuộc và dữ liệu.
7. **Retired:** đã ngừng phục vụ và hoàn tất các bước lưu giữ cần thiết.
8. **Deleted:** tài nguyên đã được xóa và xác minh không còn tồn tại trong phạm vi cần quản lý.

Không phải nền tảng nào cũng cung cấp các trạng thái này dưới dạng một trường chuẩn. Đây có thể là trạng thái quản trị trong service catalog hoặc CMDB, được cập nhật từ pipeline, inventory và quy trình thay đổi.

Không được suy ra rằng resource đã bị xóa chỉ vì nó không còn xuất hiện trong một plan hoặc một lần đọc API. Cần xác minh trạng thái thực tế, state và nguồn quản lý có thẩm quyền.

## 10. Metadata để truy vết ownership

Tags hoặc labels giúp gắn thông tin ownership và vận hành vào tài nguyên. Một bộ metadata có thể gồm:

| Key | Mục đích | Ví dụ |
|---|---|---|
| `owner` | Team chịu trách nhiệm tài nguyên | `team-commerce` |
| `service` | Dịch vụ sử dụng tài nguyên | `checkout-api` |
| `environment` | Môi trường | `prod` |
| `managed_by` | Công cụ hoặc quy trình quản lý | `terraform` |
| `repository` | Nguồn mã có thẩm quyền | `platform/checkout-infra` |
| `cost_center` | Đơn vị ngân sách | `CC-2040` |
| `lifecycle` | Trạng thái hoặc vòng đời quản trị | `persistent` |

Không phải mọi nền tảng đều hỗ trợ mọi tag và không phải mọi resource đều kế thừa metadata từ resource cha. Cần xác định nhãn bắt buộc theo loại tài nguyên, kiểm tra bằng policy và đối chiếu với inventory.

Metadata trên resource không thay thế service catalog hoặc ownership registry. Tag có thể lỗi thời nếu team đổi tên hoặc trách nhiệm chuyển giao mà resource không được cập nhật. Nên xác định nguồn chuẩn cho owner và đồng bộ nhãn từ nguồn đó.

Không đưa email cá nhân, token, password hoặc dữ liệu nhạy cảm vào tag. Ưu tiên mã team và service identifier ổn định.

## 11. Quyền truy cập cần phản ánh ownership

Ownership phải được hỗ trợ bởi quyền truy cập phù hợp. Một mô hình phổ biến:

- Module owner có quyền review và phát hành module trong repository.
- Application owner có quyền yêu cầu thay đổi và phê duyệt nghiệp vụ trong phạm vi dịch vụ.
- CI plan job có quyền đọc state và truy vấn tài nguyên cần thiết.
- CI apply job có quyền ghi state và thay đổi resource sau phê duyệt.
- State administrator quản lý backend, backup, khóa và restore.
- Security hoặc governance owner quản lý policy và review ngoại lệ.
- Auditor có quyền đọc bằng chứng cần thiết nhưng không cần quyền sửa hạ tầng.

Áp dụng least privilege và tách biệt nhiệm vụ. Người có thể sửa mã không nhất thiết phải có quyền apply production; người có quyền apply không nhất thiết được quyền sửa policy hoặc xóa backup state.

Dùng workload identity hoặc credential ngắn hạn khi có thể. Rà soát membership của nhóm và quyền pipeline định kỳ, đặc biệt khi nhân sự hoặc dịch vụ chuyển owner.

## 12. Quy trình bàn giao ownership

Khi một module, dịch vụ hoặc tài nguyên chuyển từ nhóm này sang nhóm khác, bàn giao cần có bằng chứng và thời điểm hiệu lực. Một quy trình cơ bản:

1. Xác định phạm vi chuyển giao: repository, module, state, resource, account, dashboard, alert và tài liệu.
2. Xác định owner hiện tại và owner tiếp nhận.
3. Kiểm kê tài nguyên và dependency đang tồn tại.
4. Xác minh state backend, quyền truy cập, backup và quy trình restore.
5. Chuyển quyền repository, pipeline, secret, alert route và service catalog.
6. Cập nhật CODEOWNERS, tags, owner registry và runbook.
7. Thống nhất thời điểm chuyển trách nhiệm và cách xử lý thay đổi đang chạy.
8. Kiểm tra quyền mới, tạo plan read-only hoặc kiểm tra inventory.
9. Xác nhận owner mới có thể vận hành, xử lý cảnh báo và triển khai thay đổi.
10. Thu hồi quyền cũ khi bàn giao hoàn tất và lưu biên bản.

Không nên chỉ đổi tag `owner` rồi xem như đã bàn giao. Owner mới cần có quyền, kiến thức, tài liệu và khả năng thực hiện các thao tác cần thiết. Với state, phải bảo đảm không có hai pipeline cùng ghi trong lúc chuyển quyền.

## 13. Quản lý tài nguyên dùng chung

Một số tài nguyên phục vụ nhiều dịch vụ hoặc nhóm, ví dụ VPC, transit gateway, DNS zone, logging platform, artifact registry hoặc Kubernetes cluster. Tài nguyên dùng chung cần một platform owner rõ ràng và quy định cách consumer sử dụng.

Thỏa thuận ownership nên xác định:

- Platform owner chịu trách nhiệm về hạ tầng nền, bảo mật và capacity.
- Consumer owner chịu trách nhiệm về workload và cấu hình thuộc phạm vi của họ.
- Ai phê duyệt thay đổi ảnh hưởng nhiều consumer.
- Cách thông báo maintenance, outage và breaking change.
- Cách phân bổ chi phí và xử lý quota.
- Quy trình yêu cầu tài nguyên mới hoặc thay đổi quyền.

Không để nhiều team cùng sửa trực tiếp một resource dùng chung qua các state độc lập. Nên có một module hoặc state có thẩm quyền quản lý resource; các consumer nhận thông tin qua output, data source hoặc giao diện dịch vụ được công bố.

## 14. Xử lý ownership khi có drift hoặc sự cố

Khi phát hiện drift, pipeline nên tạo một finding hoặc ticket có thông tin resource, môi trường, thời điểm, mức độ ảnh hưởng và owner. Owner chịu trách nhiệm xác định thay đổi có được phê duyệt hay không; operator hoặc platform team hỗ trợ đánh giá và khắc phục.

Trong sự cố production:

1. Xác định service owner và incident commander.
2. Xác định resource owner, state owner và nhóm vận hành nền tảng liên quan.
3. Tạm dừng pipeline có thể ghi vào cùng state nếu cần.
4. Thu thập plan, state version, audit log và bằng chứng thay đổi.
5. Thống nhất người ra quyết định cho mitigation hoặc rollback.
6. Sau khắc phục, cập nhật mã IaC nếu trạng thái mới cần được duy trì.
7. Xác minh service health và đóng incident theo quy trình.

Không nên để nhiều nhóm cùng chạy apply để “thử sửa” trong một incident. Cần một người điều phối thay đổi và một nguồn state có thẩm quyền.

## 15. Ví dụ ownership registry

Một registry đơn giản có thể mô tả module, state và dịch vụ:

```yaml
components:
  network-module:
    repository: platform/infrastructure
    path: modules/network
    code_owner: team-platform-network
    module_version: "2.4.1"
    support_channel: platform-network-ops

  checkout-production:
    repository: platform/checkout-infra
    path: environments/production
    code_owner: team-commerce
    service_owner: team-commerce
    state_owner: team-platform-operations
    state_reference: production/checkout
    resource_owner: team-commerce
    environment: prod
    managed_by: terraform
    runbook: services/checkout/production
```

Đây là ví dụ về cấu trúc registry; nguồn dữ liệu thực tế có thể là service catalog, CMDB hoặc metadata repository được tổ chức quản lý. Không nên tạo một file registry thủ công nếu tổ chức đã có hệ thống có thẩm quyền và cơ chế đồng bộ.

Registry cần có owner của chính dữ liệu registry, quy trình cập nhật và kiểm tra định kỳ. Một bản ghi lỗi thời có thể dẫn cảnh báo đến sai team hoặc khiến quyền truy cập không được thu hồi.

## 16. Những sai lầm thường gặp

- **Owner không rõ:** repository hoặc resource không có team chịu trách nhiệm.
- **Dùng một owner cho mọi phạm vi:** nhầm lẫn giữa code owner, service owner, state owner và cost owner.
- **Chỉ dựa vào CODEOWNERS:** có review team nhưng không có branch protection hoặc quy trình apply tương ứng.
- **Hai state cùng quản lý một resource:** tạo plan xung đột và nguy cơ ghi đè hoặc xóa tài nguyên.
- **Dùng tài khoản cá nhân làm owner:** trách nhiệm mất khi nhân sự thay đổi.
- **Trạng thái không có nguồn chuẩn:** bảng thủ công không khớp Git, CI/CD hoặc cloud inventory.
- **Không bàn giao state và quyền:** team mới không thể triển khai hoặc phục hồi dịch vụ.
- **Tag owner lỗi thời:** báo cáo và cảnh báo gửi sai nhóm.
- **Tài nguyên dùng chung không có platform owner:** thay đổi nhỏ có thể ảnh hưởng nhiều consumer.
- **Nhiều nhóm cùng apply khi có sự cố:** làm tăng nguy cơ race condition và mất kiểm soát.

## 17. Checklist quản trị ownership

Với mỗi repository, module, state hoặc dịch vụ, cần xác nhận:

- Có team owner và đầu mối liên hệ đang hoạt động.
- Phạm vi trách nhiệm và ranh giới với các team khác được ghi rõ.
- CODEOWNERS hoặc cơ chế review tương đương được cấu hình.
- Branch protection và phê duyệt production được thực thi.
- Module có maintainer, version và quy trình hỗ trợ.
- State có owner, backend, quyền, locking, backup và restore procedure.
- Mỗi resource chỉ có một state quản lý có thẩm quyền.
- Service owner và resource owner được ghi nhận trong registry hoặc catalog.
- Trạng thái thay đổi và vòng đời resource có định nghĩa, nguồn dữ liệu chuẩn.
- Tags/labels phản ánh ownership và được kiểm tra định kỳ.
- Tài nguyên dùng chung có platform owner và quy trình thay đổi.
- Bàn giao có checklist, xác nhận quyền và thời điểm hiệu lực.
- Incident và drift có quy trình escalation tới đúng owner.

## 18. Những điểm cần ghi nhớ

- Ownership cần được xác định riêng cho mã, module, state, resource, service và policy.
- Một phạm vi có thể có nhiều bên tham gia nhưng cần đầu mối accountable rõ ràng.
- CODEOWNERS hỗ trợ phân công review; branch protection và quyền triển khai mới thực thi kiểm soát.
- State cần một nguồn quản lý có thẩm quyền; tránh hai state độc lập cùng quản lý một resource.
- Trạng thái review, deployment và resource lifecycle là các chiều khác nhau.
- Tags hỗ trợ truy vết nhưng không thay thế ownership registry hoặc service catalog.
- Least privilege và separation of duties phải phản ánh trách nhiệm đã phân công.
- Bàn giao cần chuyển cả mã, state, quyền, secret, alert, runbook và kiến thức vận hành.
- Shared resource cần platform owner, consumer contract và quy trình thay đổi rõ.
- Khi có drift hoặc sự cố, một đầu mối điều phối phải kiểm soát thay đổi và quyết định khắc phục.

Quản trị IaC hiệu quả đòi hỏi mỗi phần mã, state và tài nguyên đều có người chịu trách nhiệm và trạng thái có thể kiểm chứng. Khi ownership, quyền truy cập, review, metadata và quy trình bàn giao được liên kết, nhóm giảm được thay đổi xung đột, rút ngắn thời gian xử lý sự cố và duy trì vòng đời hạ tầng rõ ràng.
