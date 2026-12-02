# Tham số hóa môi trường, phiên bản và phạm vi thay đổi

Một quy trình triển khai tự động cần biết rõ sẽ triển khai **artifact nào**, đến **môi trường nào** và thay đổi **những tài nguyên nào**. Nếu các giá trị này nằm rải rác trong script hoặc được nhập thủ công ở nhiều bước, pipeline dễ dùng nhầm phiên bản, nhắm sai cluster hoặc cập nhật phạm vi rộng hơn dự kiến. Tham số hóa giúp đưa các quyết định đó thành đầu vào có cấu trúc, có thể kiểm tra, ghi nhận và tái sử dụng.

Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, tham số hóa là nền tảng để tự động hóa thực thi có kiểm soát. Một pipeline tốt nhận đầu vào rõ ràng, xác thực chúng trước khi thay đổi hệ thống, tạo bản xem trước về tác động và lưu lại chính xác những giá trị đã dùng trong lần triển khai.

## 1. Ba nhóm tham số cốt lõi

Một lần triển khai thường cần ba nhóm tham số chính:

**Môi trường và đích triển khai:** xác định development, test, staging hoặc production; account/project/subscription, region, cluster, namespace, resource group và endpoint tương ứng. Các giá trị này quyết định nơi pipeline có quyền thay đổi tài nguyên.

**Phiên bản và artifact:** xác định release ID, image digest, package version, chart version, commit hoặc manifest đã được phê duyệt. Tham số cần trỏ đến artifact cụ thể đã được build và kiểm tra.

**Phạm vi thay đổi:** xác định dịch vụ, component, tenant, region, nhóm node, namespace hoặc tài nguyên sẽ được cập nhật. Phạm vi cần đủ hẹp để giới hạn blast radius và đủ rõ để reviewer hiểu tác động.

Ba nhóm này có quan hệ với nhau. Cùng một artifact có thể được promote qua staging rồi production; cùng một môi trường có thể chỉ cập nhật một service; một lần phát hành có thể giới hạn ở một region hoặc cohort. Pipeline phải kiểm tra tổ hợp tham số, không chỉ xác thực từng giá trị riêng lẻ.

## 2. Tham số hóa môi trường và đích triển khai

Môi trường nên được chọn bằng một giá trị rõ ràng, ví dụ `staging` hoặc `production`. Pipeline ánh xạ giá trị này sang định danh đích được quản lý trong cấu hình đáng tin cậy.

Ví dụ, tên môi trường có thể được ánh xạ như sau:

| Environment | Account/project | Region | Cluster/namespace |
|---|---|---|---|
| `development` | `dev-platform` | `region-a` | `dev-cluster/dev` |
| `staging` | `stage-platform` | `region-a` | `stage-cluster/staging` |
| `production` | `prod-platform` | `region-b` | `prod-cluster/prod` |

Các tên trên chỉ minh họa. Trong pipeline thực tế, account ID, project ID và cluster ID cần được lấy từ cấu hình đã quản trị, không suy ra bằng cách ghép chuỗi tùy ý từ input của người chạy.

Những nguyên tắc quan trọng:

- Chỉ chấp nhận các environment name trong allowlist.
- Ánh xạ môi trường đến account/project/cluster bằng cấu hình được review và version hóa.
- Kiểm tra đích thực tế sau khi xác thực credential, trước khi thực hiện thay đổi.
- Không cho phép một biến tự do ghi đè endpoint hoặc account production mà không qua policy.
- Tách quyền giữa môi trường; credential staging không được có quyền sửa production.
- Ghi environment ID và target ID vào deployment record để truy vết.

Không nên dùng tên hiển thị làm bằng chứng duy nhất rằng pipeline đang ở đúng môi trường. Hai cluster có thể có tên giống nhau; xác minh ID thực tế giúp phát hiện cấu hình sai hoặc context còn sót từ lần chạy trước.

## 3. Tham số hóa phiên bản và artifact

Phiên bản cần chỉ ra nội dung sẽ chạy, không chỉ một nhãn dễ thay đổi. Với container image, nên ưu tiên digest đã xác minh thay vì chỉ dùng tag có thể bị ghi đè. Với package hoặc binary, lưu checksum hoặc định danh bất biến tương ứng.

Pipeline nên nhận hoặc lấy release ID từ một nguồn được phê duyệt, sau đó xác minh:

- Artifact tồn tại trong registry hoặc kho lưu trữ đúng tổ chức.
- Digest/checksum khớp với release record.
- Artifact được tạo từ commit và pipeline run mong đợi.
- Chữ ký, provenance, SBOM và kết quả scan đáp ứng policy.
- Artifact đã qua các bước kiểm thử cần thiết cho môi trường đích.
- Phiên bản tương thích với runtime, kiến trúc và nền tảng đích.

Không nên build lại artifact khi promote từ staging lên production nếu mục tiêu là đưa đúng nội dung đã kiểm thử lên môi trường thật. Pipeline nên chuyển cùng một artifact đã xác minh qua các môi trường, trong khi cấu hình runtime được cung cấp riêng cho từng môi trường.

Ví dụ tham số release có thể là:

```yaml
release:
  id: orders-api-4.2.0
  image: registry.example.com/orders-api
  digest: sha256:0123456789abcdef...
  source_commit: 4f8a2c1
```

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Pipeline cần lấy digest thực từ registry hoặc release metadata, không tự tạo giá trị giả.

## 4. Xác định phạm vi thay đổi

Phạm vi (scope) cho biết pipeline được phép cập nhật những thành phần nào. Phạm vi có thể được xác định theo:

- **Service/component:** `orders-api`, `billing-worker` hoặc một nhóm service.
- **Namespace/resource group:** giới hạn trong một vùng quản trị.
- **Region/zone:** triển khai từng vùng theo thứ tự.
- **Tenant/cohort:** bật thay đổi cho một nhóm khách hàng đã xác thực.
- **Node pool hoặc workload group:** thay thế một tập instance cụ thể.
- **Tập tài nguyên khai báo:** danh sách resource ID hoặc label selector đã được kiểm soát.

Phạm vi nên được thể hiện bằng danh sách hoặc selector có thể kiểm tra. Nếu selector khớp 0 tài nguyên, pipeline cần dừng hoặc yêu cầu xử lý ngoại lệ; nếu khớp nhiều hơn ngưỡng dự kiến, cần cảnh báo hoặc yêu cầu phê duyệt bổ sung.

Ví dụ, một lần triển khai có thể giới hạn ở service `orders-api` trong namespace `staging`, hoặc chỉ ở region đầu tiên trước khi mở rộng. Cần tránh các selector quá rộng như `all` hoặc wildcard không có giới hạn khi thao tác có thể ảnh hưởng nhiều môi trường.

Scope cũng cần bao gồm những phụ thuộc có thể bị thay đổi gián tiếp. Ví dụ, cập nhật chart của một service có thể thay đổi ConfigMap, ServiceAccount, Deployment và NetworkPolicy. Bản preview cần cho biết cả tài nguyên trực tiếp lẫn tài nguyên phụ thuộc bị tác động.

## 5. Dùng schema để xác thực tham số

Tham số pipeline cần có schema hoặc hợp đồng đầu vào rõ ràng. Với mỗi trường, xác định:

- Tên, kiểu dữ liệu và ý nghĩa.
- Bắt buộc hay tùy chọn.
- Giá trị mặc định nếu có.
- Danh sách giá trị hợp lệ hoặc giới hạn min/max.
- Quan hệ với các tham số khác.
- Ai được phép cung cấp hoặc thay đổi.
- Có cần approval riêng khi giá trị chọn production hoặc scope rộng không.

Ví dụ, `environment` có thể là enum gồm `development`, `staging`, `production`; `replica_count` là số nguyên dương trong giới hạn policy; `region` phải thuộc danh sách region được phép cho môi trường đã chọn.

Không nên dùng chuỗi rỗng hoặc giá trị mặc định ngầm để biểu thị production. Nếu thiếu environment, pipeline nên dừng và yêu cầu đầu vào rõ ràng. Default tiện lợi có thể khiến một lần chạy thủ công vô tình nhắm vào môi trường thật.

### Kiểm tra tổ hợp tham số

Một tham số riêng lẻ hợp lệ chưa chắc tổ hợp hợp lệ. Ví dụ:

- Region được chọn không thuộc account production.
- Artifact chỉ được phê duyệt cho staging nhưng pipeline chọn production.
- Scope yêu cầu một namespace không tồn tại trong cluster đích.
- Canary weight lớn hơn mức tối đa cho phép ở giai đoạn đầu.
- Replica count vượt quota của project.
- Thay đổi schema yêu cầu migration nhưng release request không khai báo kế hoạch dữ liệu.

Các quan hệ này cần được kiểm tra trước khi pipeline lấy quyền triển khai hoặc thực hiện thay đổi.

## 6. Thứ tự ưu tiên và nguồn cung cấp tham số

Tham số có thể đến từ trigger, release manifest, pipeline configuration, environment configuration hoặc hệ thống quản lý thay đổi. Cần định nghĩa nguồn nào có thẩm quyền cho từng trường.

Một mô hình dễ kiểm soát là:

1. **Release metadata:** xác định artifact, digest, commit và các kiểm tra đã hoàn tất.
2. **Environment configuration:** ánh xạ môi trường đến target ID, endpoint, namespace và policy.
3. **Deployment request:** chọn môi trường, scope và chiến lược rollout trong phạm vi được phép.
4. **Runtime secrets:** được lấy từ secret manager bằng danh tính workload hoặc pipeline phù hợp.

Không nên để một biến pipeline có độ ưu tiên cao ghi đè mọi nguồn khác. Ví dụ, `TARGET_CLUSTER` do người chạy nhập không nên thay thế cluster ID được quản trị của production nếu không có cơ chế phê duyệt và xác minh.

Nếu nhiều nguồn cùng cung cấp một giá trị, quy tắc precedence phải được ghi rõ và hiển thị trong deployment plan. Giá trị hiệu lực sau khi resolve cần được lưu lại để người review biết pipeline thực sự sẽ dùng gì.

## 7. Secrets và tham số nhạy cảm

Không phải tham số nào cũng có thể ghi vào log hoặc release manifest. Password, token, private key, certificate material và các giá trị bí mật phải được xử lý qua secret manager hoặc cơ chế bảo mật tương đương.

Một số nguyên tắc:

- Manifest chỉ chứa secret reference hoặc key name, không chứa giá trị bí mật.
- Pipeline chỉ đọc secret ở job cần dùng và chỉ cho đúng môi trường.
- Ưu tiên credential ngắn hạn và workload identity thay cho khóa dài hạn.
- Không đưa secret vào command line, artifact, cache hoặc log nếu có nguy cơ bị lộ.
- Redact giá trị nhạy cảm khỏi exception và output chẩn đoán.
- Ghi nhận danh tính đã truy cập secret và mục đích truy cập theo audit policy.

Tham số hóa không được biến secret thành một biến đầu vào thông thường. Giá trị bí mật cần có vòng đời, quyền truy cập và cơ chế xoay vòng riêng.

## 8. Tham số hóa chiến lược rollout

Ngoài môi trường, phiên bản và scope, pipeline có thể nhận tham số điều khiển cách phát hành:

- Loại chiến lược: recreate, rolling, blue-green hoặc canary.
- Số replica tối thiểu và tối đa.
- Batch size, max surge và max unavailable.
- Canary traffic weight hoặc cohort được chọn.
- Khoảng quan sát giữa các bước.
- Readiness timeout và rollout deadline.
- Ngưỡng error rate, latency, saturation hoặc chỉ số nghiệp vụ.
- Điều kiện dừng và hành động khi guardrail thất bại.

Những tham số này cần có default an toàn theo loại dịch vụ và môi trường. Ví dụ, production không nên tự động nhận canary weight 100% nếu người chạy quên cung cấp tỷ lệ. Giá trị vượt giới hạn policy phải bị từ chối trước khi bắt đầu rollout.

Không nên đưa quá nhiều tham số tùy chọn vào một pipeline nếu người dùng không hiểu tác động của chúng. Có thể cung cấp preset đã được kiểm thử như `safe-canary`, `rolling-standard` hoặc `maintenance-recreate`, nhưng mỗi preset vẫn cần hiển thị các giá trị hiệu lực trong plan.

## 9. Preview, diff và dry-run trước khi thực thi

Trước khi thay đổi môi trường, pipeline nên tạo bản xem trước thể hiện:

- Artifact và digest sẽ triển khai.
- Environment, account/project, region, cluster và namespace thực tế.
- Danh sách service và tài nguyên thuộc scope.
- Giá trị cấu hình không nhạy cảm và secret reference sẽ sử dụng.
- Chiến lược rollout và các tham số có hiệu lực.
- Tài nguyên được tạo, cập nhật, xóa hoặc giữ nguyên.
- Các dependency, migration hoặc thay đổi dữ liệu liên quan.
- Cảnh báo policy, quota và các điều kiện cần approval.

Dry-run giúp kiểm tra cú pháp và ước lượng tác động mà chưa áp dụng thay đổi. Diff giữa desired state và live state giúp reviewer thấy chính xác điều gì sẽ đổi. Tuy nhiên, dry-run không thay thế kiểm tra runtime: capacity, quyền hoặc trạng thái dependency có thể thay đổi sau thời điểm preview.

Với thay đổi có rủi ro cao, cần xác nhận plan vẫn còn hiệu lực ngay trước khi apply. Nếu target, artifact hoặc scope đã thay đổi kể từ lúc approval, pipeline nên tạo plan mới và yêu cầu review lại.

## 10. Phê duyệt dựa trên tham số và phạm vi

Không phải mọi lần triển khai đều cần cùng một cấp phê duyệt. Policy có thể yêu cầu approval dựa trên environment, scope, artifact status hoặc loại thay đổi.

Ví dụ:

- Development có thể tự động triển khai khi build và test thành công.
- Staging có thể yêu cầu artifact đã qua security scan và integration test.
- Production yêu cầu release approval, target verification và change window nếu policy quy định.
- Thay đổi ảnh hưởng nhiều region, database schema hoặc nhiều tenant cần approval bổ sung.
- Tham số vượt mức rollout thông thường hoặc thay đổi routing production cần được review riêng.

Approval cần gắn với một plan cụ thể, gồm artifact digest, target ID, scope và routing parameters. Nếu một trong các giá trị này đổi, approval cũ không nên tự động áp dụng cho plan mới.

## 11. Idempotence và khả năng tái chạy pipeline

Pipeline có thể được chạy lại sau timeout, runner restart hoặc lỗi ở một bước giữa chừng. Các thao tác cần được thiết kế để chạy lại không tạo tài nguyên trùng, ghi đè dữ liệu ngoài dự kiến hoặc triển khai nhầm phiên bản.

Một số thực hành hữu ích:

- Dùng release ID và artifact digest ổn định để nhận diện lần triển khai.
- Kiểm tra trạng thái hiện tại trước khi tạo hoặc cập nhật tài nguyên.
- Dùng declarative apply hoặc thao tác upsert có kiểm soát khi phù hợp.
- Ghi deployment state và kết quả từng bước để tiếp tục hoặc phục hồi.
- Không chạy migration hoặc tác vụ một lần mà thiếu migration version/lock.
- Khi retry bước apply, xác minh target và plan vẫn đúng với approval ban đầu.

Idempotence của pipeline không có nghĩa mọi lệnh đều có thể lặp vô hạn. Các thao tác như rotate key, gửi thông báo, tạo snapshot hoặc chạy migration cần khóa chống lặp, định danh thao tác hoặc kiểm tra trạng thái cụ thể.

## 12. Ví dụ: tham số hóa triển khai Orders API

Giả sử pipeline triển khai `orders-api` từ một release đã được kiểm thử. Người vận hành chọn `staging`, release `4.2.0` và scope chỉ gồm service `orders-api` trong namespace `staging`.

Một manifest minh họa có thể như sau:

```yaml
deployment:
  environment: staging
  release_id: orders-api-4.2.0
  artifact:
    image: registry.example.com/orders-api
    digest: sha256:0123456789abcdef...
  scope:
    services:
      - orders-api
    namespace: staging
    region: region-a
  rollout:
    strategy: rolling
    max_surge: 1
    max_unavailable: 0
    readiness_timeout: 180s
```

Pipeline kiểm tra environment nằm trong allowlist, ánh xạ đến đúng project và cluster, xác minh digest của artifact, kiểm tra namespace và scope, sau đó render diff. Secret database được tham chiếu từ secret manager của staging; giá trị bí mật không nằm trong manifest.

Sau khi plan được xác nhận, pipeline apply thay đổi, theo dõi readiness và rollout progress. Deployment record lưu release ID, digest, target ID, scope, tham số hiệu lực, người phê duyệt và kết quả. Nếu cùng pipeline được chạy lại, nó kiểm tra trạng thái hiện tại và tiếp tục hoặc xác nhận release đã ở đúng trạng thái thay vì tạo một lần triển khai khác ngoài ý muốn.

Khi promote lên production, pipeline dùng cùng artifact digest nhưng lấy target, secret reference và policy production riêng. Thay đổi environment không làm thay đổi nội dung artifact.

## 13. Các lỗi thường gặp khi tham số hóa

**Dùng default production khi thiếu environment:** một lần chạy không đầy đủ đầu vào có thể vô tình tác động môi trường thật. Bắt buộc chọn environment rõ ràng.

**Cho phép target tùy ý:** người chạy có thể nhập cluster hoặc account ngoài phạm vi được phép. Dùng mapping và allowlist do tổ chức quản lý.

**Chỉ truyền tag artifact:** tag có thể bị ghi đè, khiến pipeline triển khai nội dung khác với bản đã kiểm thử. Xác minh digest hoặc checksum bất biến.

**Scope quá rộng:** wildcard hoặc selector khớp nhiều tài nguyên hơn dự kiến. Hiển thị số lượng và danh sách tác động trước khi apply.

**Không kiểm tra quan hệ giữa tham số:** artifact không được duyệt cho production hoặc region không thuộc account. Validate tổ hợp trước khi lấy quyền thay đổi.

**Để secret trong manifest hoặc log:** tham số nhạy cảm bị sao chép vào lịch sử pipeline. Chỉ dùng secret reference và redaction.

**Approval không gắn với plan:** target hoặc scope thay đổi sau approval nhưng pipeline vẫn tiếp tục. Approval phải gắn với plan revision hoặc hash.

**Retry không an toàn:** chạy lại pipeline tạo migration hoặc tác dụng phụ trùng. Thiết kế idempotence và lưu trạng thái thực thi.

## 14. Checklist thiết kế đầu vào cho execution pipeline

Trước khi đưa pipeline vào sử dụng, cần xác nhận:

- Environment là trường bắt buộc và chỉ nhận giá trị trong allowlist.
- Environment được ánh xạ đến account/project, region, cluster và namespace đã quản trị.
- Artifact được định danh bằng release ID và digest/checksum đã xác minh.
- Scope nêu rõ service, resource group, tenant hoặc region sẽ thay đổi.
- Selector được kiểm tra số lượng và danh sách tài nguyên khớp.
- Schema xác định kiểu, default, giới hạn và quan hệ giữa tham số.
- Giá trị hiệu lực sau khi resolve được hiển thị trong deployment plan.
- Secrets chỉ được tham chiếu từ secret manager và cấp theo least privilege.
- Rollout parameters có default an toàn và giới hạn policy.
- Dry-run và diff được tạo trước apply.
- Approval gắn với artifact, target, scope và plan revision cụ thể.
- Pipeline có thể retry an toàn và lưu trạng thái từng bước.
- Deployment record lưu đầy đủ đầu vào và kết quả để truy vết.

Tham số hóa môi trường, phiên bản và phạm vi thay đổi biến một lần triển khai thành một hành động có đầu vào rõ ràng và có thể kiểm chứng. Khi pipeline xác thực cả từng tham số lẫn tổ hợp của chúng, hiển thị tác động trước khi apply và lưu lại plan đã được phê duyệt, tự động hóa có thể giảm thao tác thủ công mà vẫn giữ được kiểm soát đối với môi trường và phạm vi ảnh hưởng.
