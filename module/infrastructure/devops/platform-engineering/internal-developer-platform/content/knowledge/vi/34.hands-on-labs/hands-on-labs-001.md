# Khảo sát một hành trình tạo và đưa dịch vụ mới vào vận hành

## 1. Giới thiệu bài thực hành

Bài thực hành này đưa người học đi qua một hành trình đầu-cuối trên Internal Developer Platform (IDP): bắt đầu từ nhu cầu tạo service, tìm lộ trình được hỗ trợ, khởi tạo project, yêu cầu tài nguyên, triển khai workload và chuẩn bị thông tin để vận hành. Mục tiêu là quan sát cách các capability của nền tảng phối hợp thành một trải nghiệm thống nhất, đồng thời nhận biết trách nhiệm của developer và platform team ở từng bước.

IDP trong bài được xem như một sản phẩm nội bộ gồm service catalog, project template, self-service API, workflow provisioning, policy, CI/CD, runtime platform, observability và tài liệu vận hành. Portal có thể là Backstage hoặc một giao diện tương đương; các bước vẫn có thể thực hiện qua API/CLI nếu môi trường lab được cấu hình như vậy.

Người học sẽ thực hiện một service mẫu tên `order-status-api` cho team Commerce. Service được tạo trong môi trường sandbox/development, có owner, repository, pipeline, một resource dependency và một deployment có thể kiểm tra. Sau đó người học xác minh endpoint, dashboard, runbook và trạng thái trong catalog.

Đây là bài thực hành khảo sát và kiểm chứng quy trình. Người học cần ghi lại bằng chứng, thời gian, điểm chờ và khó khăn gặp phải thay vì chỉ làm theo các bước rồi đánh dấu hoàn thành.

## 2. Mục tiêu học tập

Sau bài thực hành, người học có thể:

- Mô tả các thành phần tham gia vào hành trình tạo service trên IDP.
- Tìm template phù hợp trong service catalog/developer portal.
- Xác định owner, project, runtime, environment và resource profile cần thiết.
- Kiểm tra cấu trúc project và metadata được sinh từ template.
- Gửi self-service request và phân biệt request với operation/resource.
- Theo dõi provisioning workflow, policy decision và trạng thái bất đồng bộ.
- Xác minh pipeline, artifact và deployment development.
- Kiểm tra health, endpoint, logs/metrics và tài liệu vận hành.
- Đánh giá tính đầy đủ của service catalog và ownership metadata.
- Ghi nhận điểm ma sát, rủi ro và đề xuất cải tiến có bằng chứng.

## 3. Kịch bản và vai trò

Team Commerce cần tạo một API nhỏ để tra cứu trạng thái đơn hàng. Trước khi có IDP, developer thường phải tìm template ở nhiều repository, hỏi platform team để tạo repository và database, tự cấu hình pipeline, rồi tìm link dashboard và runbook sau khi deploy.

Trong bài này, người học đóng vai developer của team Commerce. Một người khác có thể đóng vai platform operator hoặc approver để quan sát workflow. Service mẫu có thông tin:

| Thuộc tính | Giá trị trong lab |
|---|---|
| Service name | `order-status-api` |
| Team owner | `team-commerce` |
| Project | `commerce-sandbox` |
| Domain/System | `commerce` / `order-management` |
| Workload type | REST API |
| Environment | `development` |
| Runtime | Runtime được template REST API hỗ trợ |
| Data classification | Dữ liệu thử nghiệm, không chứa thông tin khách hàng thật |
| Dependency | Database sandbox hoặc resource giả lập do lab cung cấp |
| Exposure | Private/internal theo default của lab |

Các tên trên là dữ liệu mẫu. Nếu môi trường lab dùng naming convention khác, hãy ánh xạ tương đương và ghi lại thay đổi. Không dùng project, credential, database hoặc cluster production cho bài thực hành.

## 4. Phạm vi và điều kiện an toàn

Thực hiện trong sandbox hoặc development environment được cấp riêng cho bài học. Trước khi bắt đầu, xác nhận:

- Account đăng nhập là identity cá nhân được cấp cho lab.
- Account chỉ có quyền trong project/namespace thử nghiệm.
- Quota và giới hạn chi phí của lab đã được thiết lập.
- Resource có TTL hoặc có hướng dẫn cleanup sau bài thực hành.
- Repository và dữ liệu sử dụng là dữ liệu giả lập.
- Không nhập password, access token, private key hoặc secret thật vào form, repository hay ghi chú.
- Không bật public ingress hoặc quyền production chỉ để làm demo dễ hơn.
- Không chạy lệnh xóa diện rộng, thay đổi cluster dùng chung hoặc sửa policy toàn tổ chức.

Nếu không có sandbox, chỉ thực hiện phần khảo sát giao diện và dùng môi trường mô phỏng. Không tự tạo resource trên tài khoản cloud cá nhân hoặc môi trường dùng chung khi chưa có hướng dẫn và quota rõ ràng.

## 5. Chuẩn bị trước khi bắt đầu

Người học cần có:

1. Quyền truy cập developer portal hoặc endpoint API/CLI của IDP lab.
2. Membership trong `team-commerce` hoặc team thử nghiệm tương đương.
3. Project `commerce-sandbox` đã được đăng ký.
4. Quyền sử dụng template REST API và tạo service trong development.
5. Quyền đọc trạng thái operation, pipeline và deployment của service do mình tạo.
6. Link tới tài liệu lab, support channel và runbook của môi trường.

Người hướng dẫn cần chuẩn bị template có thể chạy, repository provider tích hợp, provisioner sandbox, pipeline runner và runtime development. Nếu một hệ thống chưa được tích hợp, ghi rõ bước được mô phỏng để người học không nhầm với capability đã vận hành thật.

### 5.1. Bảng ghi nhận ban đầu

Trước khi thao tác, ghi lại:

| Câu hỏi | Ghi nhận |
|---|---|
| Portal/API/CLI nào được dùng? |  |
| Ai là owner của template? |  |
| Project và environment được cấp là gì? |  |
| Resource nào có thể được tạo? |  |
| Policy hoặc approval nào áp dụng? |  |
| Hệ thống nào chạy CI/CD và runtime? |  |
| Hỗ trợ và runbook ở đâu? |  |

## 6. Bản đồ hành trình cần khảo sát

Hành trình có thể được chia thành các chặng:

```mermaid
flowchart TD
    A[Hiểu nhu cầu tạo service] --> B[Tìm catalog và template]
    B --> C[Nhập metadata và cấu hình]
    C --> D[Review policy và gửi request]
    D --> E[Provisioning workflow]
    E --> F[Tạo repository và resource]
    F --> G[Build và publish artifact]
    G --> H[Deploy development]
    H --> I[Kiểm tra health và endpoint]
    I --> J[Catalog, dashboard và runbook]
    J --> K[Chuẩn bị vận hành và hỗ trợ]
```

Ở mỗi chặng, hãy ghi bốn điều: người dùng thực hiện gì, hệ thống nào chịu trách nhiệm, trạng thái/bằng chứng nào xác nhận kết quả và điều gì có thể khiến hành trình bị dừng.

## 7. Bước 1 — Tìm service catalog và template phù hợp

Mở developer portal và tìm service catalog. Nếu môi trường không có portal, dùng trang catalog hoặc API tương đương được cung cấp trong lab.

Thực hiện:

1. Tìm `order-status-api` để xác nhận service chưa tồn tại trong project sandbox.
2. Tìm template theo workload type REST API.
3. Mở trang chi tiết template và đọc description, owner, runtime, lifecycle, version và trạng thái hỗ trợ.
4. Xem tài liệu hướng dẫn, ví dụ output và capability mà template tạo ra.
5. Xác nhận template phù hợp với development workload của lab.

Ghi lại:

- Từ khóa đã dùng và kết quả tìm kiếm.
- Có dễ phân biệt template được hỗ trợ với template thử nghiệm/deprecated không?
- Ai chịu trách nhiệm cập nhật template?
- Có thấy trước các resource, pipeline và policy default không?
- Có thông tin nào cần hỏi platform team trước khi chọn?

**Điều kiện hoàn thành:** tìm được template phù hợp và giải thích được vì sao template đó phù hợp với service mẫu.

## 8. Bước 2 — Kiểm tra điều kiện và metadata trước khi tạo

Trước khi submit, xác nhận thông tin nhận diện service và phạm vi tài nguyên. Không nên dùng tên service như một chuỗi tùy ý nếu catalog có naming convention.

Điền hoặc xác nhận các trường tương đương:

| Trường | Giá trị mẫu | Mục đích |
|---|---|---|
| Name | `order-status-api` | Định danh service |
| Owner | `team-commerce` | Định tuyến hỗ trợ và trách nhiệm |
| Project | `commerce-sandbox` | Phạm vi quyền và quota |
| Domain/System | `commerce` / `order-management` | Phân loại nghiệp vụ |
| Runtime | REST API runtime được hỗ trợ | Chọn build/runtime baseline |
| Environment | `development` | Giới hạn tác động |
| Resource profile | `small-dev` hoặc profile lab tương đương | Giới hạn tài nguyên/chi phí |
| Network exposure | Private/internal | Hạn chế truy cập ngoài ý muốn |
| Data classification | Test data | Chọn policy phù hợp |

Kiểm tra owner và project có tồn tại trong danh mục được quản trị. Nếu form cho nhập tự do, xác nhận giá trị có hợp lệ và có quyền sử dụng. Catalog metadata hỗ trợ tìm kiếm nhưng không thay thế authorization của backend.

**Điều kiện hoàn thành:** mọi trường bắt buộc đã có giá trị hợp lệ; người học giải thích được tác động của owner, project, environment và resource profile.

## 9. Bước 3 — Tạo service từ template

Khởi chạy template và nhập dữ liệu đã chuẩn bị. Trước khi submit, xem trang review hoặc phần summary nếu có.

Kiểm tra:

- Repository name và destination organization đúng.
- Owner và catalog reference đúng.
- Runtime và version được hỗ trợ.
- Pipeline config được tạo theo baseline.
- Secret chỉ được tham chiếu qua cơ chế quản lý secret của lab.
- Không có credential thật được sinh trong source hoặc file cấu hình.
- Network và resource defaults phù hợp với development.

Sau khi submit, ghi lại thời điểm và identifier được trả về. Có thể là scaffolder task ID, request ID hoặc operation ID. Các định danh này có ý nghĩa khác nhau; hãy ghi chính xác nhãn mà portal hiển thị.

Ví dụ cấu trúc repository có thể được sinh:

```text
order-status-api/
  catalog-info.yaml
  README.md
  docs/
    index.md
    operations.md
  src/
  tests/
  Dockerfile
  .ci/
    pipeline.yml
```

Đây là cấu trúc minh họa. Template thực tế có thể dùng layout, ngôn ngữ hoặc pipeline khác.

**Điều kiện hoàn thành:** repository được tạo hoặc pull request khởi tạo được mở; người học có thể mở source và tìm thấy metadata service.

## 10. Bước 4 — Kiểm tra catalog descriptor và project output

Mở repository vừa tạo. Kiểm tra descriptor catalog, README và pipeline config. Ví dụ một descriptor có thể có dạng:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-status-api
  description: API tra cứu trạng thái đơn hàng trong môi trường thử nghiệm
  tags:
    - rest
    - commerce
spec:
  type: service
  lifecycle: experimental
  owner: team-commerce
  system: order-management
```

Đối chiếu các trường với request đã gửi. Nếu descriptor có `owner` sai, tên service trùng hoặc lifecycle không phù hợp, dừng trước khi tiếp tục và sửa theo quy trình được phép.

Kiểm tra thêm:

- README mô tả cách chạy/test local.
- Có hướng dẫn build và deploy.
- Pipeline dùng action/image/dependency được phép.
- Không có token, password hoặc private key trong source.
- Các biến cấu hình nhạy cảm là secret reference, không phải plaintext.
- Có owner chịu trách nhiệm cho template và service.

**Điều kiện hoàn thành:** project output nhất quán với request; metadata có thể được catalog ingest; không phát hiện secret hoặc cấu hình vượt phạm vi lab.

## 11. Bước 5 — Gửi yêu cầu provisioning và hiểu operation

Template có thể gọi IDP self-service API để yêu cầu database, namespace, queue hoặc resource khác. Nếu lab cung cấp portal action, sử dụng action đó. Nếu dùng API/CLI, chỉ gọi endpoint và payload được hướng dẫn trong môi trường lab.

Một request minh họa có thể biểu diễn như sau:

```json
{
  "service": "order-status-api",
  "owner": "team-commerce",
  "project": "commerce-sandbox",
  "environment": "development",
  "resourceProfile": "small-dev",
  "resourceType": "database",
  "dataClassification": "test"
}
```

Payload trên chỉ mô tả ý định. API thật có thể yêu cầu schema, identity context hoặc idempotency key khác. Không tự đoán endpoint hoặc gửi payload này tới hệ thống không được chỉ định.

Sau khi gửi request, xác định:

- Request đã được tiếp nhận chưa?
- Có operation ID hoặc link theo dõi không?
- Trạng thái hiện tại là submitted, waiting approval, provisioning, succeeded hay failed?
- Có policy decision hoặc quota result không?
- Người dùng cần thực hiện hành động tiếp theo nào?

Phân biệt request, operation và resource. Request là ý định gửi lên; operation là tiến trình thực hiện; resource là tài nguyên thực tế được tạo ở provider. Request được tiếp nhận chưa có nghĩa resource đã sẵn sàng.

**Điều kiện hoàn thành:** có operation reference và hiểu được trạng thái hiện tại cũng như bước tiếp theo.

## 12. Bước 6 — Quan sát policy, approval và provisioning workflow

Mở operation timeline hoặc trang trạng thái. Theo dõi các bước đã hoàn thành và bước đang chạy. Workflow có thể bao gồm validate input, policy evaluation, quota check, approval, resource provisioning và catalog update.

Ghi lại:

| Bước | Trạng thái | Bằng chứng |
|---|---|---|
| Validate request |  |  |
| Check identity/owner |  |  |
| Evaluate policy |  |  |
| Check quota |  |  |
| Approval (nếu áp dụng) |  |  |
| Provision resource |  |  |
| Register/update catalog |  |  |

Nếu request bị từ chối, đọc reason code và remediation. Ví dụ thiếu owner hoặc project membership cần được xử lý đúng nguồn. Không tìm cách bypass policy, dùng identity của người khác hoặc chuyển request sang project không thuộc phạm vi.

Nếu workflow đang chờ approval, xác định approver và thông tin cần cung cấp. Nếu provider timeout hoặc operation có trạng thái chưa xác định, không gửi một request tạo mới; hãy tra cứu operation hiện tại hoặc liên hệ operator theo runbook.

**Điều kiện hoàn thành:** operation đạt trạng thái cuối được xác minh hoặc có lý do rõ ràng vì sao bị chặn/chờ. Người học có thể chỉ ra policy và hệ thống nào quyết định từng bước.

## 13. Bước 7 — Xác minh resource thực tế

Khi operation báo hoàn tất, mở resource reference hoặc trang inventory tương ứng. Đối chiếu:

- Logical resource name và provider resource ID.
- Project/account/namespace và region.
- Owner, service và environment mapping.
- Resource profile và cấu hình thực tế.
- Network exposure và security setting.
- Secret reference hoặc workload identity nếu có.
- Tag/label phục vụ cost, audit và ownership.

Không dựa duy nhất vào dòng chữ `succeeded` trên portal nếu lab cung cấp một nguồn xác minh khác. Kiểm tra resource inventory hoặc provider state trong phạm vi quyền được cấp. Nếu resource tồn tại nhưng catalog thiếu mapping, ghi nhận discrepancy và báo operator; không tự tạo resource thứ hai.

**Điều kiện hoàn thành:** resource được xác minh thuộc đúng service/project/environment và mapping có thể truy ngược về operation.

## 14. Bước 8 — Kiểm tra CI/CD và artifact

Mở repository hoặc trang pipeline. Xác định pipeline được khởi chạy tự động hay cần thao tác thủ công.

Quan sát các stage có thể gồm:

1. Checkout source.
2. Dependency install/restore.
3. Lint và static checks.
4. Unit/integration tests.
5. Build artifact/container image.
6. Vulnerability/secret/license checks theo policy.
7. Publish artifact và ghi digest.
8. Tạo deployment hoặc chờ bước promote.

Ghi lại commit, pipeline run ID, artifact version/digest và kết quả test. Nếu pipeline thất bại, tìm stage và reason code. Không bỏ qua scan hoặc sửa policy chỉ để pipeline chuyển sang xanh.

Kiểm tra artifact được publish từ đúng repository/commit và có metadata/provenance theo khả năng của lab. Với lab mô phỏng không có attestation, ghi rõ phần nào chưa được kiểm chứng.

**Điều kiện hoàn thành:** pipeline kết thúc theo yêu cầu, artifact có định danh rõ và các kiểm tra bắt buộc đã đạt.

## 15. Bước 9 — Triển khai lên development

Theo dõi deployment workflow. Xác nhận artifact được triển khai đúng environment và namespace/project. Nếu cần approval, xác định người phê duyệt và bằng chứng cần thiết.

Kiểm tra:

- Deployment dùng đúng artifact digest/version.
- Runtime identity được gán theo service.
- Resource limits/requests phù hợp với profile.
- Secret được mount hoặc truy cập qua secret manager đúng cách.
- Network policy và service exposure đúng với lab.
- Health/readiness check được cấu hình.
- Rollout status kết thúc thành công.

Nếu môi trường cung cấp CLI, chỉ dùng lệnh đọc trạng thái đã được hướng dẫn, ví dụ lệnh xem deployment hoặc pod trong namespace lab. Tránh lệnh apply/delete trực tiếp lên cluster nếu quy trình yêu cầu thay đổi phải đi qua IDP.

**Điều kiện hoàn thành:** workload chạy trong development, deployment status và artifact reference khớp với pipeline.

## 16. Bước 10 — Xác minh endpoint và hành vi service

Mở endpoint nội bộ do portal hoặc deployment system cung cấp. Dùng health endpoint hoặc request thử nghiệm được tài liệu lab chỉ định.

Kiểm tra:

- Endpoint đúng environment và không bị public ngoài ý muốn.
- Health/readiness trả kết quả như tài liệu mô tả.
- Một request thử nghiệm với dữ liệu giả lập cho kết quả dự kiến.
- Không có thông tin nhạy cảm trong response hoặc log.
- Khi request lỗi, status/error message có thể hiểu và xử lý.

Nếu endpoint không truy cập được, kiểm tra DNS/service route, network policy, readiness và runtime logs theo quyền. Không mở firewall hoặc ingress rộng để “thử cho chạy”; ghi lại lỗi và nhờ owner/operator khi cần.

**Điều kiện hoàn thành:** ít nhất một kiểm tra chức năng và một kiểm tra health đạt trong phạm vi development.

## 17. Bước 11 — Tìm dashboard, logs, metrics và runbook

Một service chỉ được đưa vào vận hành khi owner có thể quan sát và xử lý vấn đề. Mở service overview/catalog page và tìm:

- Dashboard của service hoặc workload.
- Logs và traces theo correlation/request ID nếu có.
- Metrics như request rate, error rate và latency.
- Alert hoặc SLO liên quan.
- Runbook cho lỗi thường gặp.
- Kênh liên hệ owner/on-call.
- Hướng dẫn rollback hoặc disable feature.

Không cần tạo alert production trong lab. Hãy xác nhận đường dẫn và hiểu ai sẽ phản ứng khi alert xảy ra. Nếu dashboard hoặc runbook chưa có, ghi đây là gap trước khi service được xem là sẵn sàng production.

### 17.1. Kiểm tra một tình huống lỗi an toàn

Nếu lab có mock endpoint hoặc test scenario, tạo một request lỗi có chủ đích trong development. Tìm log/metric tương ứng và xác định correlation ID. Không gây tải lớn, không tắt dependency dùng chung và không cố tình tạo incident trên hệ thống thật.

**Điều kiện hoàn thành:** người học tìm được dashboard, log/trace hoặc runbook liên quan và biết ai chịu trách nhiệm.

## 18. Bước 12 — Hoàn thiện service catalog và ownership

Quay lại catalog entity của `order-status-api`. Xác minh:

- Entity được ingest thành công.
- Owner trỏ tới team hợp lệ.
- Repository link đúng.
- System/domain và lifecycle phù hợp.
- API/resource dependency có liên kết đúng nếu lab hỗ trợ.
- Documentation link hoạt động.
- Environment/deployment link hiển thị đúng hoặc dẫn tới nguồn có thẩm quyền.
- Thời điểm cập nhật metadata có thể xác định.

Catalog là bản đồ để khám phá và định tuyến trách nhiệm. Nếu một thông tin được đồng bộ chậm, cần ghi nhận source và freshness; không dùng metadata cũ làm bằng chứng duy nhất cho quyết định nhạy cảm.

**Điều kiện hoàn thành:** developer khác có thể tìm service và biết owner, repository, tài liệu cùng các liên kết vận hành cần thiết.

## 19. Bước 13 — Đánh giá mức sẵn sàng vận hành

Trước khi bàn giao, rà soát các nhóm readiness:

| Nhóm | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Ownership | Có team và người chịu trách nhiệm không? | Catalog owner, support channel |
| Build | Có pipeline và artifact có thể truy vết không? | Pipeline run, commit, digest |
| Deployment | Có thể xác định environment và release không? | Deployment record |
| Runtime | Health/readiness và resource limit có phù hợp không? | Runtime status/config |
| Security | Identity, secret, network và policy đúng không? | Policy result, permission reference |
| Observability | Có dashboard, logs, metrics và alert path không? | Link và test evidence |
| Documentation | Có README, architecture và runbook không? | TechDocs/repository links |
| Recovery | Biết cách rollback/redeploy hoặc phục hồi operation không? | Runbook và owner |
| Cost/lifecycle | Có cost label, quota và cleanup/retention không? | Resource metadata |

Nếu một hạng mục không áp dụng cho lab, ghi `N/A` cùng lý do. Nếu thiếu hạng mục quan trọng, phân loại gap và owner xử lý; không đánh dấu production-ready chỉ vì deployment development thành công.

## 20. Bước 14 — Mô phỏng thay đổi nhỏ và kiểm tra vòng phản hồi

Nếu lab hỗ trợ, thực hiện một thay đổi nhỏ, an toàn trong source, chẳng hạn cập nhật description hoặc một response mẫu. Tạo commit/branch theo quy trình được hướng dẫn, chạy pipeline và quan sát deployment development.

Ghi nhận:

- Người học tìm thấy cách thay đổi source ở đâu?
- Pipeline có tự chạy và hiển thị trạng thái không?
- Artifact mới có thể liên kết với commit không?
- Deployment có thể xác định version đang chạy không?
- Catalog và tài liệu có cần cập nhật không?
- Nếu thay đổi gây lỗi, runbook hướng dẫn quay lại phiên bản trước như thế nào?

Không thực hiện thay đổi destructive hoặc thay đổi policy trong lab này. Mục tiêu là quan sát vòng lặp source → build → deploy → verify → document.

## 21. Bảng theo dõi hành trình và thời gian

Ghi lại thời gian tương đối và kết quả từng bước. Nếu bước bị chờ backend, tách thời gian thao tác của người dùng và thời gian hệ thống xử lý.

| Chặng | Bắt đầu/kết thúc | Thời gian | Kết quả | Điểm ma sát |
|---|---|---|---|---|
| Tìm template |  |  |  |  |
| Điền metadata |  |  |  |  |
| Tạo repository |  |  |  |  |
| Provisioning |  |  |  |  |
| Pipeline/build |  |  |  |  |
| Deployment |  |  |  |  |
| Xác minh endpoint |  |  |  |  |
| Tìm dashboard/runbook |  |  |  |  |

Không so sánh thời gian giữa các nhóm nếu môi trường, quota, approval hoặc độ phức tạp khác nhau mà chưa chuẩn hóa điều kiện. Một lần chạy lab không đủ để khẳng định IDP luôn nhanh hơn quy trình cũ; nó cung cấp baseline ban đầu và các điểm cần đo thêm.

## 22. Troubleshooting theo từng chặng

| Triệu chứng | Kiểm tra đầu tiên | Hành động phù hợp |
|---|---|---|
| Không tìm thấy template | Search term, quyền xem, template lifecycle | Kiểm tra catalog/filter và hỏi owner template |
| Submit template bị validation error | Field, naming, owner/project reference | Sửa input theo hướng dẫn; không tạo giá trị giả |
| Repository không được tạo | Scaffolder task, SCM integration và permission | Lưu task ID và liên hệ platform operator |
| Request bị policy deny | Reason code, identity, project và environment | Thực hiện remediation hoặc appeal đúng quy trình |
| Operation chờ lâu | Current step, approval, queue và provider status | Theo dõi operation hiện tại; tránh gửi request tạo mới |
| Provisioning timeout/unknown | Provider request ID và resource inventory | Nhờ operator đối soát trước khi retry |
| Catalog không có service | Descriptor, ingestion status và source location | Kiểm tra catalog processing và owner metadata |
| Pipeline thất bại | Stage, log và commit | Sửa lỗi trong source/CI theo quy trình |
| Deployment không healthy | Artifact, rollout, readiness và runtime events | Kiểm tra deployment/logs; dùng runbook |
| Endpoint không truy cập được | DNS, route, network policy và readiness | Xác minh scope private/internal; không mở rộng quyền tùy tiện |
| Không thấy dashboard/runbook | Service links, plugin availability và documentation | Báo owner bổ sung metadata hoặc integration |

Khi yêu cầu hỗ trợ, cung cấp service name, project, operation/task ID, pipeline run ID, thời điểm và reason code. Không gửi secret, token hoặc dữ liệu khách hàng trong ticket/chat.

## 23. Bằng chứng cần nộp sau bài thực hành

Người học có thể nộp một bản khảo sát ngắn gồm:

1. Sơ đồ hoặc mô tả các hệ thống tham gia vào hành trình.
2. Template được chọn và lý do phù hợp.
3. Service metadata và catalog descriptor đã kiểm tra.
4. Repository link và pipeline run reference.
5. Request/operation ID và timeline provisioning.
6. Resource identity/provider reference trong phạm vi lab.
7. Artifact version/digest nếu được cung cấp.
8. Deployment status và kết quả health check.
9. Endpoint, dashboard, logs và runbook links.
10. Bảng thời gian, điểm ma sát và ít nhất hai đề xuất cải thiện.

Ảnh chụp màn hình chỉ nên chứa dữ liệu lab không nhạy cảm. Có thể thay bằng link nội bộ hoặc ID đã được cho phép. Không đính kèm token, secret, source code riêng tư hoặc dữ liệu thật.

## 24. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Hiểu catalog/template | Chọn đúng template và giải thích được owner/runtime/lifecycle |
| Metadata | Service name, owner, project và environment đúng |
| Request workflow | Phân biệt request, operation và resource; có operation reference |
| Policy | Giải thích được policy decision và không bypass guardrail |
| Provisioning | Resource được xác minh hoặc trạng thái chưa hoàn tất được mô tả chính xác |
| CI/CD | Pipeline và artifact có thể truy vết |
| Deployment | Workload development đạt health check |
| Operations | Tìm được dashboard, runbook và owner/support path |
| Evidence | Có ID/link/timeline đủ để người khác kiểm tra |
| Reflection | Nêu được điểm ma sát và đề xuất gắn với bằng chứng |

Không đánh giá người học chỉ dựa trên việc mọi bước thành công. Nếu hệ thống lab gặp lỗi, người học vẫn có thể đạt mục tiêu khảo sát khi phân loại đúng trạng thái, thu thập bằng chứng và chọn cách xử lý an toàn.

## 25. Dọn dẹp sau lab

Sau khi hoàn tất:

1. Lưu evidence cần nộp, loại bỏ secret hoặc thông tin không được phép chia sẻ.
2. Xóa hoặc decommission resource theo đúng cleanup workflow của lab.
3. Xác nhận resource đã được thu hồi hoặc đặt TTL cleanup.
4. Kiểm tra repository demo có cần giữ lại cho bài học hay không.
5. Thu hồi credential tạm nếu lab cấp riêng.
6. Kiểm tra catalog entity có cần chuyển lifecycle hoặc đánh dấu lab resource đã retired không.
7. Không xóa resource nếu không xác định chắc owner hoặc dependency; hỏi operator khi có nghi ngờ.

Cleanup cần đi qua IDP workflow được chỉ định để catalog, provider state và audit được cập nhật cùng nhau. Xóa trực tiếp ở provider có thể làm catalog mất đồng bộ hoặc tạo orphan resource.

## 26. Câu hỏi phản tư

Sau bài thực hành, trả lời:

- Bước nào tạo giá trị rõ nhất cho developer?
- Thông tin nào phải nhập nhiều lần hoặc đã có thể lấy từ catalog/identity?
- Policy nào được giải thích rõ và policy nào khó hiểu?
- Có trạng thái bất đồng bộ nào khiến người dùng không biết phải chờ hay hành động?
- Resource identity có thể truy vết từ request tới provider không?
- Pipeline và deployment có liên kết được với source commit và artifact không?
- Service catalog có đủ thông tin để người khác tìm owner và runbook không?
- Điểm nào vẫn cần platform operator can thiệp?
- Capability nào chưa sẵn sàng để áp dụng production?
- Nếu chỉ được cải thiện một bước, bạn sẽ chọn bước nào và đo tác động ra sao?

## 27. Bài mở rộng

Nếu đã hoàn thành hành trình cơ bản, có thể thực hiện một trong các bài mở rộng trong sandbox:

**A. Kiểm tra một policy denial:** dùng input test được hướng dẫn để tạo request thiếu metadata bắt buộc. Ghi reason code, remediation và thời gian khôi phục. Không thử bypass policy.

**B. So sánh hai template:** chọn hai template cho workload tương tự, so sánh default, resource, pipeline, tài liệu và mức hỗ trợ. Không kết luận chỉ từ số lượng file được sinh.

**C. Kiểm tra catalog quality:** chọn một service lab khác và đánh giá owner, description, lifecycle, repository, dependency và docs link. Ghi field thiếu và nguồn cần cập nhật.

**D. Theo dõi một lần deployment lỗi mô phỏng:** dùng scenario do người hướng dẫn cung cấp để tìm operation, pipeline run, deployment event, log và runbook. Không tạo lỗi trên workload dùng chung.

**E. Đề xuất cải tiến journey:** dùng dữ liệu thời gian, help request và điểm ma sát để đề xuất thay đổi UI, template hoặc workflow; nêu metric dùng để xác minh sau pilot.

## 28. Kết luận

Bài thực hành khảo sát toàn bộ hành trình từ nhu cầu tạo service tới khi workload development có thể được xác minh và bàn giao thông tin vận hành. Người học bắt đầu ở catalog/template, tạo project với metadata đúng, gửi request, theo dõi operation, xác minh resource, build artifact, deploy và tìm endpoint, dashboard, runbook cùng owner.

Giá trị của IDP không nằm ở một portal hoặc một nút tạo service riêng lẻ. Nó nằm ở việc các capability kết nối thành một quy trình có policy, trạng thái, bằng chứng và trách nhiệm rõ ràng. Khi người học ghi lại thời gian, điểm chờ, lỗi và cách xử lý, họ có thể đánh giá trải nghiệm thực tế và đề xuất cải tiến dựa trên công việc thay vì chỉ dựa trên danh sách tính năng.
