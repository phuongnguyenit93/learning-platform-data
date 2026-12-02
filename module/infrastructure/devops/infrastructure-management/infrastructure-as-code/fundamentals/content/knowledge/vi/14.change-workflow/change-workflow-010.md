# Lưu bằng chứng thực thi để truy vết và điều tra

Một lần chạy Infrastructure as Code (IaC) có thể tạo, cập nhật, thay thế hoặc xóa nhiều tài nguyên. Khi triển khai thành công, nhóm cần biết chính xác mã nào đã được áp dụng, ai khởi chạy và phê duyệt, công cụ nào được sử dụng, kế hoạch đã thay đổi những gì và hạ tầng phản hồi ra sao. Khi triển khai thất bại hoặc gây sự cố, những thông tin này giúp tái dựng diễn biến, xác định phạm vi ảnh hưởng và tìm nguyên nhân.

**Bằng chứng thực thi (execution evidence)** là tập hợp bản ghi và artifact có thể kiểm chứng về một lần chạy IaC. Nó có thể gồm metadata của pipeline, mã nguồn và phiên bản công cụ, plan, kết quả apply, log đã lọc bí mật, phê duyệt, audit event từ nền tảng và kết quả xác minh sau triển khai.

Lưu bằng chứng tốt không chỉ là giữ một file log. Các bằng chứng cần liên kết với nhau bằng định danh lần chạy, commit, môi trường và thời gian; có nguồn gốc rõ ràng; được bảo vệ khỏi sửa đổi trái phép; và được lưu theo thời hạn phù hợp. Đồng thời, bằng chứng có thể chứa thông tin nhạy cảm, nên việc thu thập phải đi cùng phân loại dữ liệu và kiểm soát truy cập.

## 1. Vì sao cần lưu bằng chứng thực thi?

Bằng chứng thực thi hỗ trợ nhiều hoạt động trong vòng đời hạ tầng:

- **Truy vết thay đổi:** xác định commit, người thực hiện, pipeline, môi trường và tài nguyên bị tác động.
- **Điều tra sự cố:** tái dựng các bước trước, trong và sau khi apply; đối chiếu lỗi từ công cụ với phản hồi API và audit log của nền tảng.
- **Kiểm toán:** chứng minh thay đổi đã qua review, phê duyệt và thực hiện bằng danh tính được cấp quyền.
- **Phân tích tác động:** xem plan dự kiến và kết quả thực tế để biết tài nguyên nào được tạo, cập nhật, thay thế hoặc xóa.
- **Phục hồi và đối soát:** xác định state, phiên bản cấu hình và trạng thái hạ tầng liên quan đến thời điểm sự cố.
- **Cải tiến quy trình:** tìm bước thường thất bại, thời gian chờ, lỗi quyền và những thay đổi cần thêm kiểm soát.

Ví dụ, sau một lần apply, ứng dụng production không thể kết nối database. Chỉ có thông báo “pipeline failed” là chưa đủ để điều tra. Nhóm cần biết pipeline đã dùng commit nào, plan có thay đổi security group hoặc subnet không, job có hoàn tất thao tác nào trước khi lỗi, API trả request ID nào và audit log ghi nhận thay đổi gì.

## 2. Những thành phần cần có trong một bộ bằng chứng

Không phải lần chạy nào cũng cần lưu mọi dữ liệu ở cùng mức chi tiết. Tuy nhiên, một bộ bằng chứng có ích thường có các nhóm sau:

| Nhóm | Thông tin cần lưu | Câu hỏi được trả lời |
|---|---|---|
| Định danh lần chạy | Run ID, pipeline/job ID, thời điểm bắt đầu và kết thúc | Đây là lần chạy nào? |
| Nguồn mã | Repository, commit SHA, branch/tag, pull request | Mã nào đã được chạy? |
| Ngữ cảnh triển khai | Môi trường, root module, workspace, backend/state key đã che thông tin nhạy cảm | Lần chạy nhắm đến đâu? |
| Công cụ và dependency | Phiên bản CLI, provider, module, lockfile hoặc image runner | Môi trường thực thi nào đã tạo kết quả? |
| Plan | Artifact plan, bản tóm tắt thay đổi, checksum | Công cụ dự định làm gì? |
| Review và phê duyệt | Người review, người phê duyệt, thời gian và tham chiếu quyết định | Ai đã chấp thuận? |
| Apply | Actor, thời điểm, kết quả, mã thoát và lỗi | Điều gì đã được thực hiện? |
| Bằng chứng nền tảng | Audit event, request ID, operation ID, tài nguyên và thời điểm | API hoặc dịch vụ đã ghi nhận gì? |
| Xác minh sau triển khai | Health check, policy/test result, metric hoặc smoke test | Kết quả có đạt yêu cầu không? |

Metadata nên được ghi ở dạng có cấu trúc để máy có thể lọc và liên kết. Log văn bản tự do vẫn hữu ích cho chẩn đoán, nhưng khó thay thế một manifest có trường định danh ổn định.

## 3. Liên kết bằng chứng với đúng phiên bản mã và môi trường

Một bản ghi thực thi cần chỉ rõ chính xác đầu vào đã tạo ra kết quả. Các trường quan trọng gồm:

- Commit SHA đầy đủ thay vì chỉ tên nhánh, vì nhánh có thể di chuyển.
- Pull request hoặc yêu cầu thay đổi liên quan.
- Phiên bản module và provider; với Terraform, lưu `.terraform.lock.hcl` cùng mã nguồn.
- Phiên bản Terraform CLI và môi trường runner/container image.
- Tên môi trường, account/subscription/project, region và workspace hoặc root module.
- Backend và state key ở mức định danh cần thiết, không đưa credential hay nội dung state vào manifest.
- Các biến đầu vào không nhạy cảm hoặc tham chiếu đến phiên bản cấu hình đã được quản lý.

Không nên chỉ ghi `branch=main` hoặc `environment=prod`. Để tái dựng một lần chạy, cần biết commit SHA cụ thể và phạm vi hạ tầng cụ thể. Cũng cần ghi nhận các nguồn cấu hình có thể ghi đè nhau, ví dụ tệp biến, biến môi trường hoặc tham số pipeline, nhưng không ghi giá trị bí mật.

## 4. Lưu plan và bằng chứng review

Plan cho biết công cụ dự định thay đổi gì tại thời điểm lập kế hoạch. Với Terraform, có thể lưu plan nhị phân bằng `-out`:

```bash
terraform plan -out=change.tfplan
terraform show -no-color change.tfplan > plan-summary.txt
```

Tệp `change.tfplan` có thể chứa dữ liệu nhạy cảm và thông tin chi tiết về hạ tầng. Bản hiển thị từ `terraform show` cũng có thể làm lộ một số giá trị tùy cấu hình. Vì vậy, cần:

- Lưu plan trong artifact store riêng tư, mã hóa và giới hạn quyền tải xuống.
- Gắn plan với commit SHA, run ID, môi trường và state mà nó được tạo ra.
- Tính checksum để phát hiện file bị thay đổi khi chuyển giữa các job.
- Giới hạn thời gian lưu và xóa artifact khi hết mục đích sử dụng.
- Che hoặc loại bỏ dữ liệu nhạy cảm trong phần tóm tắt hiển thị cho reviewer.
- Không đính kèm plan vào pull request công khai hoặc kênh trao đổi không được bảo vệ.

Nếu pipeline tạo plan ở một job và apply ở job khác, job apply cần lấy đúng artifact đã được review, xác minh checksum và ngữ cảnh trước khi áp dụng. Không được tạo lại plan âm thầm sau phê duyệt rồi coi đó là cùng một thay đổi. Nếu plan không còn hợp lệ vì state hoặc cấu hình đã thay đổi, cần tạo plan mới và review lại.

Bằng chứng review nên ghi nhận người phê duyệt, thời gian, phạm vi đã xem, liên kết pull request hoặc change ticket và quyết định. Một dấu hiệu job đã chạy thành công không tự chứng minh rằng người có thẩm quyền đã phê duyệt.

## 5. Lưu kết quả apply và log công cụ

Kết quả apply nên ghi nhận ít nhất:

- Run ID và job ID tương ứng với plan.
- Commit, môi trường và state scope.
- Actor hoặc workload identity đã thực hiện.
- Thời điểm bắt đầu, kết thúc và thời lượng.
- Trạng thái cuối: thành công, thất bại, hủy hoặc hết thời gian chờ.
- Mã thoát, loại lỗi và thông báo đã được lọc dữ liệu nhạy cảm.
- Số lượng hoặc danh sách resource được tạo, cập nhật, thay thế và xóa nếu công cụ cung cấp.
- Các output cần thiết để xác minh, sau khi đánh giá mức độ nhạy cảm.

Log cần giữ đủ ngữ cảnh để hiểu chuỗi sự kiện, nhưng không nên ghi mọi dữ liệu mà công cụ có thể truy xuất. Tránh bật log debug ở mức cao trong thời gian dài trên môi trường production nếu chưa có biện pháp lọc và bảo vệ phù hợp. Log debug có thể chứa request, response, header, biến môi trường hoặc thông tin xác thực.

Nếu job bị hủy hoặc mất kết nối, cần ghi nhận rằng kết quả có thể chưa rõ ràng. Một pipeline bị timeout không có nghĩa API chưa thực hiện thao tác; nền tảng có thể đã hoàn tất một phần hoặc toàn bộ yêu cầu. Khi đó, audit log và trạng thái tài nguyên thực tế là nguồn bằng chứng bổ sung cần kiểm tra.

## 6. Đối chiếu log pipeline với audit log nền tảng

Log pipeline cho biết công cụ đã chạy lệnh nào và nhận kết quả gì. Audit log của cloud hoặc dịch vụ đích cho biết danh tính nào đã gọi API, thao tác nào được tiếp nhận và tài nguyên nào bị tác động. Hai nguồn bổ sung cho nhau.

Khi có thể, hãy thu thập hoặc lưu tham chiếu đến:

- Actor, role hoặc workload identity.
- API action hoặc operation name.
- Resource ID và loại tài nguyên.
- Request ID, correlation ID hoặc operation ID do nền tảng cấp.
- Thời điểm sự kiện theo UTC.
- Kết quả, mã lỗi và lý do từ chối.
- Account, subscription, project hoặc region.

Không phải mọi provider đều hiển thị request ID trong output Terraform. Khi thiếu liên kết trực tiếp, có thể dùng tổ hợp actor, thời gian, resource ID và operation để đối chiếu. Đồng bộ thời gian của runner và hệ thống log là quan trọng để dựng đúng thứ tự sự kiện.

Audit log cũng cần được chuyển đến nơi lưu tập trung có quyền riêng và khả năng chống sửa đổi. Nếu log chỉ nằm trong cùng tài khoản hoặc runner có thể bị xóa bởi chính danh tính triển khai, giá trị điều tra sẽ giảm khi tài khoản đó bị xâm phạm.

## 7. Lưu kết quả kiểm thử và xác minh sau triển khai

Plan/apply thành công chỉ cho biết công cụ đã hoàn thành các thao tác mà nó quản lý. Nó không chứng minh ứng dụng hoạt động đúng hoặc yêu cầu vận hành đã đạt.

Vì vậy, bộ bằng chứng nên chứa kết quả kiểm tra phù hợp:

- `terraform fmt -check`, `terraform validate` và kiểm tra module.
- Kết quả policy as code hoặc security scanning.
- Kiểm tra kết nối mạng, DNS và quyền truy cập.
- Smoke test hoặc health check của ứng dụng.
- Kết quả kiểm thử tích hợp sau khi tài nguyên sẵn sàng.
- Metric hoặc cảnh báo quan trọng sau phát hành.
- Kết quả xác minh backup, replication hoặc cấu hình phục hồi khi thay đổi liên quan.

Mỗi kết quả nên ghi rõ phiên bản mã, môi trường, thời điểm và trạng thái. Nếu một bước kiểm tra bị bỏ qua, cần ghi nhận điều đó thay vì để người đọc suy ra rằng tất cả kiểm tra đều đã chạy.

## 8. Tính toàn vẹn và nguồn gốc của bằng chứng

Bằng chứng chỉ có giá trị khi người xem có thể tin rằng nó thuộc về lần chạy được nêu và không bị thay đổi ngoài quy trình.

Một số biện pháp:

1. Dùng định danh duy nhất cho run, plan và artifact.
2. Tính checksum như SHA-256 cho plan hoặc artifact cần xác minh tính toàn vẹn.
3. Lưu artifact ở kho riêng có phân quyền, mã hóa và audit log.
4. Hạn chế quyền sửa hoặc xóa sau khi phát hành; dùng retention lock hoặc storage bất biến khi yêu cầu kiểm toán cần thiết.
5. Liên kết artifact với commit SHA, workflow run và quyết định phê duyệt.
6. Ghi lại phiên bản công cụ và dependency để có thể giải thích cách kết quả được tạo.
7. Bảo vệ đồng hồ và đồng bộ thời gian để thứ tự sự kiện có thể đối chiếu.

Checksum chứng minh file hiện tại khớp với checksum đã ghi, nhưng không tự chứng minh ai đã tạo checksum hoặc file ban đầu là đúng. Cần bảo vệ cả manifest và nơi lưu checksum, ví dụ lưu chúng cùng artifact trong hệ thống có kiểm soát truy cập và audit trail.

Với yêu cầu kiểm toán cao, có thể ký manifest hoặc artifact bằng danh tính workload và lưu chữ ký cùng metadata. Chữ ký cần có chuỗi tin cậy, quản lý khóa và quy trình xác minh; chỉ thêm một trường `signature` dạng văn bản không tạo ra tính xác thực.

## 9. Bảo vệ bí mật và dữ liệu nhạy cảm trong bằng chứng

Plan, state, log và output có thể chứa dữ liệu nhạy cảm. Không nên chọn cách lưu giữ mọi thứ vô thời hạn chỉ để phục vụ điều tra.

Trước khi lưu, cần phân loại:

- **Dữ liệu công khai nội bộ:** commit SHA, run ID, phiên bản công cụ, tên môi trường.
- **Dữ liệu vận hành hạn chế:** resource ID, tên mạng, địa chỉ nội bộ, plan summary, request ID.
- **Dữ liệu nhạy cảm:** password, token, private key, secret value, state và plan có chứa bí mật.
- **Dữ liệu cần bảo vệ đặc biệt:** dữ liệu người dùng, thông tin định danh cá nhân hoặc dữ liệu chịu yêu cầu pháp lý riêng nếu xuất hiện trong log.

Áp dụng các biện pháp:

- Che bí mật trước khi ghi log hoặc hiển thị plan.
- Không lưu state đầy đủ trong artifact pipeline nếu chỉ cần tham chiếu backend/version.
- Hạn chế quyền tải plan và log chi tiết.
- Mã hóa artifact khi lưu và khi truyền.
- Đặt thời hạn lưu theo mục đích vận hành và yêu cầu kiểm toán.
- Ghi log truy cập và theo dõi tải xuống bất thường.
- Xóa an toàn hoặc hết hạn artifact theo chính sách khi không còn cần thiết.

Không nên ghi credential vào command line vì có thể xuất hiện trong process list hoặc log của runner. Cũng không nên đưa secret vào manifest, tên artifact hoặc nhãn dễ bị hiển thị. Dùng secret manager và danh tính ngắn hạn để giảm lượng bí mật phải đi qua pipeline.

## 10. Manifest bằng chứng có cấu trúc

Một manifest giúp tập hợp những thông tin quan trọng và tạo liên kết giữa artifact. Ví dụ YAML dưới đây minh họa cấu trúc; các ID, đường dẫn và checksum là giá trị giả lập:

```yaml
evidence_schema: "1.0"
run:
  id: "iac-prod-2026-12-02-0042"
  pipeline: "infrastructure-deploy"
  started_at: "2026-12-02T08:15:00Z"
  finished_at: "2026-12-02T08:18:42Z"
  result: "succeeded"
source:
  repository: "platform/infrastructure"
  commit: "0123456789abcdef0123456789abcdef01234567"
  pull_request: "482"
target:
  environment: "production"
  account: "production-account"
  root_module: "environments/production"
  state_reference: "production/application"
toolchain:
  terraform_version: "1.x"
  runner_image: "iac-runner@sha256:example"
  lockfile_sha256: "example-lockfile-digest"
plan:
  artifact: "restricted://evidence/run-0042/change.tfplan"
  sha256: "example-plan-digest"
approval:
  reviewer: "approved-identity"
  reference: "change-request-482"
apply:
  actor: "production-deploy-role"
  result: "succeeded"
  exit_code: 0
  platform_request_ids:
    - "request-example-01"
verification:
  health_check: "passed"
  policy_check: "passed"
```

Manifest này không chứa credential, password, state content hoặc giá trị biến nhạy cảm. Trong thực tế, trường nào có thể tiết lộ thông tin nội bộ cũng cần được phân loại và giới hạn quyền xem. Không nên ghi phiên bản giả như `1.x` trong hệ thống thật; pipeline cần lưu phiên bản chính xác.

Manifest cần được tạo tự động từ pipeline và dữ liệu thực tế của lần chạy, không nhập tay sau khi sự cố đã xảy ra. Nếu một trường không có dữ liệu, ghi rõ `unknown`, `not_collected` hoặc bỏ trường theo schema; không tự điền giá trị suy đoán.

## 11. Quy trình thu thập bằng chứng trong CI/CD

Một pipeline IaC có thể thu thập bằng chứng theo các giai đoạn:

1. **Bắt đầu run:** tạo run ID và ghi commit, pull request, actor, môi trường dự kiến.
2. **Chuẩn bị toolchain:** ghi phiên bản CLI, provider lockfile, runner image và nguồn cấu hình.
3. **Kiểm tra trước plan:** lưu kết quả format, validate, test và policy scan.
4. **Tạo plan:** lưu plan artifact trong kho hạn chế quyền, tính checksum và tạo bản tóm tắt đã lọc dữ liệu nhạy cảm.
5. **Review:** lưu tham chiếu phê duyệt, reviewer và thời điểm.
6. **Apply:** xác minh plan artifact và checksum, ghi actor, thời gian, kết quả, mã thoát và lỗi.
7. **Thu thập audit event:** liên kết request ID và resource ID từ nền tảng nếu có.
8. **Xác minh:** lưu health check, smoke test, policy và kết quả giám sát liên quan.
9. **Hoàn tất manifest:** liên kết các artifact, checksum, metadata và kết quả.
10. **Lưu và hết hạn:** chuyển bằng chứng đến kho lưu trữ có retention, quyền truy cập và quy trình xóa phù hợp.

```mermaid
flowchart TD
    A[Commit và yêu cầu thay đổi] --> B[Tạo Run ID và metadata]
    B --> C[Kiểm tra mã và toolchain]
    C --> D[Tạo plan và checksum]
    D --> E[Review và phê duyệt]
    E --> F[Apply đúng artifact đã duyệt]
    F --> G[Thu log và audit event]
    G --> H[Health check và xác minh]
    H --> I[Tạo manifest bằng chứng]
    I --> J[Lưu kho có kiểm soát và retention]
```

Nếu một giai đoạn thất bại, pipeline vẫn nên lưu metadata và kết quả của những bước đã chạy. Ví dụ, plan thất bại thì không có apply artifact, nhưng cần giữ log đã lọc, run ID, commit, lỗi validate/provider và thời điểm. Manifest cần thể hiện trạng thái thất bại thay vì tạo một bản ghi có vẻ như đã hoàn tất.

## 12. Dùng bằng chứng để điều tra sự cố

Khi một thay đổi IaC gây ra sự cố, điều tra nên đi theo một chuỗi có thể đối chiếu:

1. Xác định thời điểm sự cố bắt đầu và các dịch vụ bị ảnh hưởng.
2. Tìm các run IaC trong khoảng thời gian đó theo môi trường và resource.
3. Đối chiếu commit, pull request, plan và phê duyệt để xác định thay đổi dự kiến.
4. Xem apply log để biết công cụ đã thực hiện đến bước nào và có lỗi gì.
5. Đối chiếu request ID, actor và resource ID với audit log nền tảng.
6. Kiểm tra state version hoặc snapshot liên quan và trạng thái tài nguyên hiện tại.
7. So sánh plan với audit event để tìm khác biệt giữa dự kiến và thực tế.
8. Xem health check, metric, trace và log ứng dụng để xác định tác động.
9. Ghi nhận nguyên nhân, phạm vi ảnh hưởng, quyết định khắc phục và bằng chứng hỗ trợ kết luận.

Không nên kết luận nguyên nhân chỉ từ một dòng log cuối cùng. Một lần apply có thể tạo một số tài nguyên thành công trước khi lỗi ở bước tiếp theo. Một lần chạy timeout cũng có thể đã gửi yêu cầu đến API nhưng chưa nhận phản hồi cuối cùng. Cần đối chiếu nhiều nguồn và phân biệt điều đã xác nhận với điều chưa rõ.

Trong quá trình điều tra, giữ nguyên bản bằng chứng gốc khi có thể. Tạo bản sao làm việc để phân tích, ghi lại ai truy cập hoặc trích xuất artifact, và tránh chỉnh sửa log gốc. Nếu phát hiện bí mật bị lộ trong bằng chứng, cần xử lý theo quy trình sự cố bí mật và hạn chế truy cập artifact đó.

## 13. Chính sách lưu giữ và quản trị bằng chứng

Thời hạn lưu cần phù hợp với tầm quan trọng của môi trường, yêu cầu kiểm toán, khả năng điều tra và chi phí. Không có một thời hạn duy nhất phù hợp cho mọi artifact.

| Loại bằng chứng | Chính sách lưu gợi ý |
|---|---|
| Manifest run và metadata triển khai | Giữ theo thời hạn truy vết và kiểm toán của tổ chức |
| Plan artifact nhị phân | Thời hạn ngắn, chỉ giữ khi cần review, tái hiện hoặc điều tra |
| Plan summary đã lọc | Có thể giữ lâu hơn nếu không chứa dữ liệu nhạy cảm và có mục đích rõ |
| Apply log và kết quả kiểm thử | Giữ theo yêu cầu vận hành và kiểm toán |
| Audit log nền tảng | Lưu ở hệ thống tập trung, có bảo vệ chống sửa đổi |
| State và backup state | Theo chính sách backend/backup riêng; không dùng retention log thay thế |
| Artifact chứa secret hoặc dữ liệu nhạy cảm | Hạn chế tối đa, mã hóa, giới hạn quyền và thời hạn |

Chính sách nên nêu rõ chủ sở hữu, người có quyền đọc, quyền tải, quyền xóa, nơi lưu, mã hóa, retention và cách xử lý legal hold nếu có. Việc xóa cần được ghi nhận để có thể chứng minh artifact đã hết hạn theo chính sách.

## 14. Những sai lầm thường gặp

- **Chỉ lưu log console:** thiếu commit, môi trường, phê duyệt, plan và liên kết đến audit event.
- **Chỉ lưu trạng thái thành công/thất bại:** không biết tài nguyên nào đã thay đổi hoặc thao tác dừng ở bước nào.
- **Không lưu commit SHA:** tên nhánh không đủ để xác định mã chính xác đã chạy.
- **Dùng lại plan không đúng ngữ cảnh:** plan gắn với state và lần lập kế hoạch cụ thể, không thể tùy tiện dùng cho môi trường khác.
- **Đưa state và plan lên kho công khai:** có thể làm lộ cấu trúc hạ tầng và bí mật.
- **Bật debug rồi lưu vô thời hạn:** log có thể chứa header, request hoặc giá trị nhạy cảm.
- **Không đồng bộ thời gian:** khó xác định thứ tự sự kiện giữa runner, provider và nền tảng.
- **Cho phép sửa hoặc xóa artifact không kiểm soát:** bằng chứng mất tính tin cậy.
- **Không kiểm thử bước xác minh:** apply thành công nhưng dịch vụ có thể vẫn không hoạt động.
- **Nhập manifest thủ công sau sự cố:** dễ thiếu hoặc sai dữ liệu; nên tạo tự động tại thời điểm thực thi.

## 15. Nguyên tắc cần ghi nhớ

- Mỗi lần chạy cần run ID và liên kết với commit, môi trường, state scope và toolchain cụ thể.
- Lưu plan, review, approval, apply result, audit event và kết quả xác minh như những phần liên quan của cùng một lần chạy.
- Dùng checksum hoặc chữ ký phù hợp để kiểm tra tính toàn vẹn và nguồn gốc artifact.
- Đối chiếu log pipeline với audit log của nền tảng để xác nhận thao tác thực tế.
- Ghi thời gian theo chuẩn thống nhất và đồng bộ đồng hồ giữa các hệ thống.
- Không lưu credential, state hoặc giá trị nhạy cảm vào manifest hay log không được bảo vệ.
- Lưu artifact ở kho có mã hóa, phân quyền, audit và retention rõ ràng.
- Giữ bằng chứng của cả lần chạy thất bại; ghi đúng bước đã hoàn tất và bước chưa thực hiện.
- Kiểm tra ứng dụng sau apply vì trạng thái thành công của công cụ không đồng nghĩa dịch vụ đã sẵn sàng.
- Dùng bộ bằng chứng để điều tra, cải tiến kiểm soát và giải thích thay đổi, không chỉ để lưu trữ.

Bằng chứng thực thi biến một lần chạy IaC thành một sự kiện có thể truy vết. Khi mã nguồn, plan, phê duyệt, apply, audit event và kết quả xác minh được liên kết, nhóm có thể trả lời rõ điều gì đã được yêu cầu, ai đã chấp thuận, công cụ đã làm gì và hạ tầng thực tế phản hồi ra sao. Bảo vệ dữ liệu và giữ tính toàn vẹn của bằng chứng giúp những câu trả lời đó đáng tin cậy khi cần điều tra hoặc kiểm toán.
