# Xây dựng dữ liệu kiểm thử và bước dọn tài nguyên an toàn

Internal Developer Platform (IDP) cung cấp template, self-service API và workflow để lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai ứng dụng. Các workflow này cần được kiểm thử với dữ liệu và tài nguyên đại diện cho tình huống thực tế: repository, database, queue, bucket, namespace, secret reference, identity, policy và cấu hình runtime. Nếu dữ liệu kiểm thử không được cô lập hoặc tài nguyên không được dọn đúng cách, test có thể làm lộ dữ liệu, ảnh hưởng môi trường dùng chung, phát sinh chi phí và để lại tài nguyên mồ côi.

Thiết kế kiểm thử cần xem dữ liệu và tài nguyên là những đối tượng có vòng đời. Mỗi lần chạy test phải xác định dữ liệu nào được tạo, ai sở hữu, tài nguyên được phép tồn tại ở đâu, thời hạn sử dụng là bao lâu và điều kiện nào cho phép xóa. Bước cleanup cần an toàn khi chạy lặp, chịu được lỗi một phần và có thể tiếp tục sau khi pipeline bị hủy hoặc runner mất kết nối.

## 1. Phân biệt dữ liệu kiểm thử và tài nguyên kiểm thử

Dữ liệu kiểm thử là nội dung mà test dùng để kiểm tra hành vi, ví dụ bản ghi người dùng giả lập, đơn hàng, cấu hình service hoặc event. Tài nguyên kiểm thử là hạ tầng và dịch vụ cần thiết để chạy test, ví dụ database, namespace, bucket, queue, VM, repository và credential tạm.

Hai nhóm liên quan nhưng có cách dọn khác nhau. Xóa dữ liệu trong database không đồng nghĩa database đã được giải phóng; xóa namespace không chắc đã xóa persistent volume hoặc tài nguyên cloud được provision bên ngoài cluster. Ngược lại, xóa database trong khi test còn cần kiểm tra dữ liệu có thể khiến kết quả test không đáng tin.

| Đối tượng | Ví dụ | Vòng đời cần quản lý |
|---|---|---|
| Test data | User giả lập, đơn hàng, trạng thái workflow | Tạo fixture, sử dụng, xác minh, xóa hoặc reset |
| Test infrastructure | Database, queue, bucket, namespace, VM | Provision, kiểm tra readiness, sử dụng, teardown |
| Identity/credential | Test user, service account, token, certificate | Cấp quyền tối thiểu, giới hạn TTL, thu hồi |
| Artifact tạm | Image, package, log bundle, snapshot | Gắn run ID, retention, xóa theo policy |
| External side effect | Webhook, email sandbox, ticket, DNS record | Dùng sandbox hoặc stub, ghi nhận và dọn theo API của hệ thống đích |

Một kế hoạch test hoàn chỉnh cần quản lý cả dữ liệu lẫn tài nguyên, bao gồm những đối tượng được tạo gián tiếp bởi provider hoặc controller.

## 2. Chọn chiến lược dữ liệu kiểm thử

Không phải test nào cũng cần dữ liệu giống production. Hãy chọn chiến lược dựa trên mục tiêu kiểm thử, mức nhạy cảm dữ liệu, độ ổn định và chi phí tạo dữ liệu.

| Chiến lược | Mô tả | Trường hợp phù hợp | Rủi ro cần kiểm soát |
|---|---|---|---|
| Synthetic data | Dữ liệu được tạo mới, không đại diện cho cá nhân thật | Unit, integration, workflow và load test | Phải đủ đa dạng và có quan hệ dữ liệu hợp lệ |
| Fixture | Bộ dữ liệu nhỏ, xác định trước cho một tình huống | Regression và test nghiệp vụ ổn định | Fixture dùng chung có thể bị test khác sửa |
| Factory-generated data | Sinh dữ liệu theo schema và tham số | Test cần nhiều biến thể hoặc dữ liệu liên kết | Cần seed và quy tắc tái lập kết quả |
| Masked/anonymized data | Dữ liệu thật đã được biến đổi để giảm khả năng nhận diện | Test tương thích hoặc hiệu năng cần phân phối gần thực tế | Có thể còn khả năng tái nhận diện nếu biến đổi yếu |
| Production snapshot | Bản sao dữ liệu production được kiểm soát | Chỉ trong trường hợp đặc biệt có phê duyệt | Rủi ro riêng tư, bảo mật, retention và truy cập rất cao |

Ưu tiên synthetic data và fixture. Chỉ dùng dữ liệu lấy từ production khi có lý do rõ ràng, được phê duyệt và có quy trình biến đổi, kiểm tra, phân quyền và xóa phù hợp. Không nên sao chép production database vào môi trường dev/test chỉ để thuận tiện.

## 3. Xác định yêu cầu dữ liệu theo loại test

Các loại test cần dữ liệu với đặc tính khác nhau:

- **Unit test:** dữ liệu nhỏ, nhanh tạo, thường dùng mock hoặc fixture trong process.
- **Integration test:** dữ liệu phải hợp lệ với schema và hành vi của database, queue, identity hoặc API phụ thuộc.
- **End-to-end test:** dữ liệu phải đi qua toàn bộ hành trình như developer tạo service hoặc triển khai ứng dụng.
- **Performance/load test:** dữ liệu có quy mô và phân phối đủ đại diện, tránh tạo ra mẫu quá nhỏ khiến kết quả sai lệch.
- **Security test:** dữ liệu cần mô phỏng quyền, tenant, secret và trường hợp truy cập trái phép mà không chứa bí mật thật.
- **Disaster recovery test:** cần snapshot và trạng thái nhất quán có thể phục hồi, nhưng phải chạy trong môi trường được kiểm soát.

Một bộ dữ liệu phù hợp cho unit test có thể quá nhỏ để đo hiệu năng. Một bộ dữ liệu load test lớn có thể không phù hợp cho chạy thường xuyên trong pipeline PR. Hãy gắn loại dữ liệu, mục đích, kích thước và retention với từng test suite.

## 4. Thiết kế dữ liệu tổng hợp có tính thực tế

Synthetic data cần phản ánh các quy tắc nghiệp vụ và quan hệ giữa đối tượng. Tạo ngẫu nhiên một tập bản ghi không hợp lệ có thể khiến test thất bại vì dữ liệu, thay vì vì lỗi cần kiểm tra.

Một bộ dữ liệu có chất lượng nên:

- Tuân thủ schema, constraint và quy tắc nghiệp vụ.
- Có quan hệ nhất quán giữa parent/child, owner/resource và reference.
- Bao gồm trường hợp bình thường, biên, rỗng, trùng lặp và dữ liệu không hợp lệ có chủ đích.
- Có phân phối hợp lý về kích thước, trạng thái và tần suất.
- Không chứa email, token, số điện thoại hoặc thông tin có thể bị nhầm là dữ liệu thật đang hoạt động.
- Có thể tái tạo từ factory và seed đã xác định.

Ví dụ, test workflow tạo service cần một project hợp lệ, owner có quyền, template đang active, tên service chưa được dùng và quota đủ. Nếu một trong các điều kiện này không đúng, test không còn kiểm tra đúng hành vi tạo service thành công.

## 5. Dùng fixture và data factory có thể tái lập

Fixture là dữ liệu chuẩn bị trước; factory tạo dữ liệu theo tham số. Factory hữu ích khi test cần nhiều biến thể nhưng vẫn muốn giữ cấu trúc hợp lệ.

Ví dụ mã giả:

```python
def make_service(seed, owner="team-commerce", environment="test"):
    rng = Random(seed)
    suffix = rng.randint(1000, 9999)
    return {
        "service_id": f"svc-test-{suffix}",
        "name": f"orders-test-{suffix}",
        "owner": owner,
        "environment": environment,
        "lifecycle": "active",
    }
```

Ví dụ chỉ minh họa cách dùng seed; implementation thực tế cần bảo đảm ID duy nhất trong phạm vi test và tuân thủ schema của hệ thống. Seed cố định giúp tái hiện lỗi, nhưng các lần chạy song song cần namespace riêng để tránh trùng ID. Không dùng timestamp hoặc random value không được ghi lại nếu cần tái lập chính xác một lần test.

Fixture dùng chung nên được xem là immutable. Nếu test cần thay đổi, tạo bản sao riêng theo test run hoặc transaction. Tránh để test phụ thuộc vào thứ tự chạy hoặc dữ liệu còn sót từ lần chạy trước.

## 6. Quản lý dữ liệu nhạy cảm và quyền riêng tư

Test data có thể vô tình chứa dữ liệu cá nhân, thông tin khách hàng, secret hoặc dữ liệu vận hành. Cần phân loại dữ liệu trước khi đưa vào môi trường kiểm thử.

Các nguyên tắc:

- Dùng synthetic data khi có thể.
- Không đưa password, access token, private key, cookie hoặc API key thật vào fixture.
- Nếu dùng dữ liệu nguồn thật, thực hiện masking/tokenization trước khi dữ liệu rời khỏi vùng được phê duyệt.
- Bảo toàn tính nhất quán của khóa liên kết sau masking để test join và quan hệ vẫn có ý nghĩa.
- Xóa hoặc tổng quát hóa các trường tự do có thể chứa thông tin nhạy cảm.
- Phân quyền truy cập dataset và log theo môi trường, team và mục đích.
- Đặt retention và quy trình xóa cho bản sao, snapshot và export.
- Kiểm tra dữ liệu sau biến đổi để phát hiện thông tin còn nhận diện được.

Masking không tự động đồng nghĩa với anonymization. Nếu dữ liệu vẫn có thể liên kết lại với một cá nhân qua khóa hoặc thuộc tính hiếm, nó vẫn cần được bảo vệ như dữ liệu nhạy cảm. Không đưa dataset đã masking lên một nơi công khai chỉ vì tên file không còn chứa thông tin cá nhân.

## 7. Tạo dữ liệu theo tenant và kiểm tra isolation

IDP thường phục vụ nhiều team, project hoặc tenant. Test cần xác minh dữ liệu của tenant này không thể đọc hoặc sửa bởi tenant khác.

Một bộ test isolation nên bao gồm:

- Tạo hai tenant độc lập với user, service và resource riêng.
- Xác minh tenant A chỉ thấy catalog entry và resource thuộc phạm vi A.
- Thử truy cập resource ID của tenant B bằng danh tính tenant A và xác nhận bị từ chối.
- Kiểm tra API list/search không trả dữ liệu chéo tenant.
- Kiểm tra log, event, artifact và cache không bị chia sẻ sai phạm vi.
- Xác minh cleanup của tenant A không xóa tài nguyên tenant B.

Không chỉ kiểm tra UI ẩn dữ liệu. Authorization cần được thực thi ở backend và mọi API. Dùng ID không đoán được cũng không thay thế kiểm tra quyền trên từng request.

## 8. Cô lập môi trường và namespace của từng lần chạy

Mỗi test run nên có phạm vi riêng để tránh tranh chấp dữ liệu và tránh cleanup nhầm. Có thể cô lập theo namespace, project, database schema, bucket prefix, queue name hoặc account sandbox.

Một định danh test run có thể được tạo từ pipeline run ID và attempt ID:

```text
testRunId = ci-8421-attempt-2
namespace = test-ci-8421-attempt-2
database = idp_test_ci_8421_attempt_2
bucketPrefix = test/ci-8421-attempt-2/
```

Tên cần được chuẩn hóa theo giới hạn của provider và không chứa dữ liệu nhạy cảm. Namespace riêng giúp cleanup xác định phạm vi, nhưng vẫn cần kiểm tra owner tag và account/project trước khi xóa.

Với test cần chia sẻ một dependency, có thể dùng service dùng chung được quản lý riêng. Khi đó test phải có tenant/schema riêng, transaction isolation hoặc fixture reset an toàn; không được xóa toàn bộ database dùng chung sau mỗi test.

## 9. Gắn metadata ownership và TTL cho mọi tài nguyên

Mọi tài nguyên do test tạo cần có metadata để xác định ai tạo, thuộc lần chạy nào và khi nào được dọn. Ví dụ:

```yaml
metadata:
  managedBy: idp-test-runner
  purpose: integration-test
  testRunId: ci-8421-attempt-2
  ownerTeam: team-commerce
  createdBy: workload-ci-orders-api
  environment: sandbox
  expiresAt: "2026-12-01T13:00:00Z"
  cleanupPolicy: delete-after-run
```

Các trường thường cần:

- `managedBy`: controller hoặc hệ thống chịu trách nhiệm quản lý.
- `testRunId`: định danh lần chạy tạo tài nguyên.
- `ownerTeam` hoặc `serviceId`: chủ sở hữu nghiệp vụ.
- `environment`/`project`: phạm vi triển khai.
- `createdAt` và `expiresAt`: thời điểm tạo và hết hạn.
- `cleanupPolicy`: cách xử lý sau khi test kết thúc.
- `dataClassification`: mức nhạy cảm của dữ liệu nếu có.

Metadata giúp tìm tài nguyên mồ côi nhưng không phải bằng chứng duy nhất cho phép xóa. Cleanup vẫn phải kiểm tra resource ID, account, owner và policy để tránh xóa nhầm tài nguyên không thuộc test run.

## 10. Thiết kế TTL và tự động hết hạn

TTL (Time To Live) giới hạn thời gian một tài nguyên kiểm thử được phép tồn tại. TTL giảm chi phí và hạn chế dữ liệu thử nghiệm tồn tại lâu hơn mục đích.

TTL cần phù hợp với loại test:

- Unit/integration resource có thể chỉ tồn tại trong thời gian job.
- Ephemeral environment có thể tồn tại vài giờ để developer kiểm tra kết quả.
- Performance environment có thể cần cửa sổ dài hơn, nhưng phải có owner và lịch kết thúc rõ.
- Snapshot phục vụ kiểm thử recovery có thể cần retention theo lịch diễn tập và policy dữ liệu.

Không nên dùng một TTL chung cho mọi loại resource. Nếu TTL quá ngắn, cleanup có thể xóa tài nguyên khi test vẫn đang chạy; nếu quá dài, tài nguyên bỏ quên gây chi phí. Khi cần gia hạn, yêu cầu phải có owner, lý do và giới hạn tối đa.

TTL controller nên dùng thời gian UTC, xử lý clock skew hợp lý và có grace period cho workflow đang hoạt động. Grace period không được biến thành gia hạn vô hạn; nếu không thể xác định trạng thái, đánh dấu cần điều tra và cảnh báo.

## 11. Thiết kế vòng đời Arrange–Act–Assert–Teardown

Một test có thể được tổ chức thành bốn pha:

1. **Arrange:** tạo fixture, identity và tài nguyên cần thiết; ghi nhận resource ID.
2. **Act:** thực hiện thao tác cần kiểm tra như tạo service, provision database hoặc deploy.
3. **Assert:** xác minh kết quả, trạng thái và các điều kiện bảo mật.
4. **Teardown:** xóa dữ liệu và tài nguyên do test sở hữu, thu hồi credential và xác minh cleanup.

Teardown phải được đăng ký ngay sau khi tạo tài nguyên, không chờ đến cuối test mới ghi nhớ những gì cần xóa. Nếu bước provision tạo database nhưng test crash trước khi ghi resource ID vào log, cleanup có thể không tìm thấy đối tượng. Một resource registry hoặc tag do provisioning workflow tạo sẽ giúp truy vết.

Ví dụ mã giả:

```python
created = ResourceRegistry(test_run_id)
try:
    database = provision_test_database(test_run_id)
    created.register(database.id, database.type)

    service = create_test_service(database.endpoint)
    created.register(service.id, service.type)

    assert service.status == "ready"
finally:
    cleanup_by_registry(created)
```

Khối `finally` hữu ích nhưng không đủ nếu process bị kill, runner mất máy hoặc pipeline bị hủy cứng. Cần thêm cleanup controller độc lập và TTL sweeper để xử lý tài nguyên còn sót.

## 12. Dọn tài nguyên theo dependency graph

Tài nguyên thường phụ thuộc lẫn nhau. Ví dụ workload sử dụng secret, database và network; database có thể nằm trong subnet; bucket có thể được tham chiếu bởi workflow. Xóa theo thứ tự sai có thể làm cleanup thất bại hoặc để lại tài nguyên.

Một nguyên tắc chung là dọn theo thứ tự ngược với quá trình tạo:

```mermaid
flowchart TD
    A[Environment / Network] --> B[Database / Queue / Bucket]
    B --> C[Secret reference / Config]
    C --> D[Workload / Service]
    D --> E[Test execution]
    E -. cleanup reverse .-> F[Stop test and workload]
    F --> G[Remove dependent config and credentials]
    G --> H[Delete database, queue and bucket]
    H --> I[Delete network and environment]
```

Sơ đồ chỉ minh họa một thứ tự. Thực tế cần đọc dependency của provider/controller. Ví dụ, workload phải được dừng trước khi xóa database; volume cần được detach trước khi xóa; DNS record có thể được xóa sau khi endpoint đã ngừng phục vụ.

Cleanup engine nên xây dựng dependency graph hoặc nhận danh sách tài nguyên theo thứ tự đã xác định. Nếu một bước thất bại, ghi trạng thái và tiếp tục dọn các tài nguyên độc lập an toàn thay vì dừng toàn bộ mà không có báo cáo.

## 13. Thiết kế cleanup idempotent và có thể retry

Cleanup có thể chạy nhiều lần do retry, pipeline rerun hoặc sweeper phát hiện lại tài nguyên. Một thao tác cleanup tốt phải idempotent: nếu tài nguyên đã xóa thì lần chạy sau vẫn hoàn tất an toàn.

Các nguyên tắc:

- Xác định tài nguyên bằng ID cụ thể, không chỉ tên gần đúng.
- Kiểm tra resource owner, testRunId, account/project và managedBy trước khi xóa.
- Coi trạng thái “đã xóa” hoặc “không tồn tại” là kết quả thành công nếu đúng resource scope.
- Dùng trạng thái cleanup như `pending`, `deleting`, `deleted`, `failed`.
- Ghi nhận provider operation ID để tiếp tục thao tác bất đồng bộ.
- Retry lỗi tạm thời với exponential backoff và jitter.
- Giới hạn retry và chuyển lỗi kéo dài sang hàng chờ điều tra.
- Không lặp side effect không idempotent như gửi email thật hoặc tạo ticket mới.

Không nên coi mọi HTTP 404 là thành công. Cần xác định đúng provider, account và resource ID; nếu resource không tìm thấy vì đang trỏ nhầm project, đó là lỗi cần điều tra chứ không phải cleanup thành công.

## 14. Đặt guardrail trước thao tác xóa

Cleanup có thể phá hủy dữ liệu và tài nguyên. Vì vậy, thao tác xóa cần guardrail độc lập với code test đã tạo resource.

Trước khi xóa, xác minh:

- Target account/subscription/project là sandbox hoặc môi trường được cho phép.
- Resource ID nằm trong registry của test run hoặc có tag ownership hợp lệ.
- `testRunId`, `ownerTeam`, `managedBy` và `environment` khớp.
- Resource không được đánh dấu protected/retain hoặc gắn với production.
- Không có owner/consumer khác đang sử dụng.
- Resource không phải shared dependency dùng chung bởi test khác.
- Policy cho phép loại thao tác và kích thước phạm vi xóa.

Với thao tác có tác động lớn, cần preview danh sách resource và số lượng đối tượng sẽ bị xóa. Có thể yêu cầu approval hoặc xác nhận độc lập nếu cleanup tác động vào dữ liệu lưu lâu, shared environment hoặc tài nguyên có chi phí cao.

Không dùng lệnh xóa wildcard trên account/project chỉ vì tên tài nguyên có tiền tố `test-`. Prefix có thể trùng với resource thật hoặc bị người dùng giả mạo. Dùng resource ID và metadata đã được xác minh, kèm allowlist account và denylist môi trường bảo vệ.

## 15. Bảo vệ production và tài nguyên dùng chung

Test automation nên mặc định không có quyền xóa production. Cách an toàn nhất là không cấp production credential cho test cleanup. Nếu một test cần xác minh hành vi production read-only, dùng danh tính và quyền đọc riêng.

Các biện pháp:

- Tách cloud account/project cho test và production.
- Dùng workload identity chỉ có quyền trên namespace/project test.
- Chặn production account ID trong cleanup policy của test runner.
- Dùng deny policy ở phía cloud/provider để runner test không thể xóa resource được bảo vệ.
- Gắn tag `protected=true` hoặc lifecycle protection cho resource cần giữ.
- Cấm cleanup job nhận resource ID tùy ý từ input không tin cậy.
- Kiểm tra policy ở server-side ngay trước khi xóa.

Một test chạy trong namespace test vẫn có thể xóa nhầm tài nguyên dùng chung nếu service account có quyền cluster-wide. Phạm vi RBAC và cloud IAM cần giới hạn tương ứng với test run.

## 16. Dọn dữ liệu trong database và object storage

Dọn test data cần hiểu quan hệ và retention của hệ thống. Với database, có thể dùng transaction rollback cho test cô lập trong cùng transaction; với test end-to-end tạo nhiều side effect, cần xóa theo testRunId hoặc tenant namespace.

Các lựa chọn:

- **Transaction rollback:** phù hợp khi mọi thao tác nằm trong cùng database transaction và không có side effect ngoài transaction.
- **Truncate/reset schema:** phù hợp với database riêng cho một test suite; không dùng trên shared database.
- **Delete by ownership key:** xóa record có `testRunId` hoặc tenant ID cụ thể, theo thứ tự foreign key.
- **Ephemeral database:** tạo database riêng cho job rồi xóa toàn bộ sau test.
- **Object prefix cleanup:** xóa object trong prefix đã cấp cho test run sau khi xác minh bucket và owner.

Với object versioning, xóa object có thể chỉ tạo delete marker mà vẫn giữ version cũ. Cần hiểu retention, lifecycle rule và object lock trước khi báo cleanup hoàn tất. Với database có replication hoặc backup, xóa test data ở primary không có nghĩa mọi bản sao lịch sử đã biến mất ngay.

## 17. Thu hồi identity, secret và certificate sau test

Credential kiểm thử có thể tạo ra quyền tồn tại lâu hơn test. Cleanup cần thu hồi hoặc để hết hạn tất cả identity và credential do test tạo.

Checklist:

- Xóa test user hoặc disable account theo chính sách.
- Thu hồi service account/token và workload identity binding.
- Revoke dynamic credential lease.
- Xóa secret reference và secret version nếu policy cho phép.
- Thu hồi certificate test hoặc để certificate ngắn hạn hết hạn theo quy trình.
- Xóa SSH key, PAT hoặc API key tạm.
- Kiểm tra credential không còn được tham chiếu bởi workload hoặc pipeline khác.

Không ghi giá trị secret vào cleanup log. Chỉ ghi reference ID, version, lease ID và kết quả thu hồi. Nếu hệ thống credential không sẵn sàng, đánh dấu cleanup pending, cảnh báo owner và giữ retry; không báo hoàn tất chỉ vì test process đã kết thúc.

## 18. Xử lý resource finalizer và thao tác xóa bất đồng bộ

Một số resource không biến mất ngay khi gửi lệnh delete. Kubernetes finalizer, cloud deletion operation, database snapshot hoặc load balancer có thể cần thời gian để giải phóng dependency.

Cleanup workflow nên:

1. Gửi delete request với resource ID đã xác minh.
2. Lưu operation ID hoặc trạng thái provider trả về.
3. Poll/watch trạng thái với timeout và backoff.
4. Kiểm tra điều kiện hoàn tất thực tế, không chỉ dựa trên HTTP response.
5. Nếu finalizer bị kẹt, xác định controller/dependency gây ra trước khi can thiệp.
6. Không tự ý xóa finalizer hoặc force delete khi chưa đánh giá hậu quả.
7. Ghi resource còn tồn tại và chuyển sang retry/quarantine nếu vượt thời hạn.

Force delete có thể để lại volume, IP, DNS record hoặc resource ngoài cluster. Nếu buộc phải dùng, cần runbook riêng, quyền đặc biệt và kiểm tra orphan sau đó.

## 19. Cleanup khi test thất bại, timeout hoặc bị hủy

Không chỉ cleanup sau khi test thành công. Pipeline có thể fail ở bất kỳ bước nào: provision tạo được database nhưng tạo bucket thất bại; test timeout khi workload còn chạy; runner bị kill sau khi gửi yêu cầu xóa.

Thiết kế cần có:

- Resource registry được cập nhật ngay sau mỗi lần tạo thành công.
- Cleanup hook cho success, failure, timeout và cancel nếu CI provider hỗ trợ.
- Cleanup controller độc lập để xử lý khi runner không còn hoạt động.
- TTL để thu hồi tài nguyên bị bỏ quên.
- Trạng thái partial cleanup và danh sách tài nguyên còn tồn tại.
- Retry có giới hạn và DLQ/quarantine cho lỗi không thể tự phục hồi.
- Alert khi tài nguyên vượt TTL hoặc cleanup bị kẹt.

Không nên đặt toàn bộ trách nhiệm cleanup trong một lệnh cuối pipeline. Một process có thể bị hủy cứng và không chạy `finally`. Registry và sweeper độc lập giúp phục hồi sau những tình huống đó.

## 20. Phát hiện và xử lý tài nguyên mồ côi

Orphan resource là tài nguyên không còn được một workflow, service hoặc owner hợp lệ quản lý. Chúng có thể xuất hiện khi cleanup lỗi, webhook mất, owner bị xóa hoặc tài nguyên được tạo ngoài IDP.

Một sweeper định kỳ có thể:

- Liệt kê tài nguyên có tag `managedBy=idp-test-runner`.
- Kiểm tra `testRunId` còn tồn tại và trạng thái test đã kết thúc chưa.
- So sánh `expiresAt` với thời gian hiện tại.
- Xác minh owner, account/project và protected flag.
- Kiểm tra tài nguyên có đang được consumer khác sử dụng không.
- Đánh dấu candidate để cleanup hoặc quarantine nếu metadata thiếu/mâu thuẫn.
- Xóa theo policy và ghi audit.

Sweeper nên có chế độ dry-run, báo cáo số lượng và lý do dự kiến xóa trước khi bật auto-delete. Với tài nguyên không rõ owner hoặc thiếu metadata, ưu tiên quarantine/cảnh báo và yêu cầu xác minh; không xóa chỉ vì đã cũ.

## 21. Quản lý tài nguyên được giữ lại để debug

Đôi khi developer cần giữ environment sau khi test thất bại để điều tra. Đây là trường hợp hợp lệ nhưng cần quy trình retain có giới hạn.

Yêu cầu retain nên gồm:

- Người yêu cầu và owner team.
- Lý do giữ lại và incident/test run liên quan.
- Danh sách resource được giữ, không giữ toàn bộ account/project.
- Thời hạn mới và thời điểm tự động hết hạn.
- Mức dữ liệu được phép lưu và ai có quyền truy cập.
- Cách gia hạn và giới hạn số lần gia hạn.

Không nên tắt cleanup toàn bộ pipeline chỉ để giữ một resource phục vụ debug. Có thể tạo snapshot hoặc giữ riêng database/namespace cần thiết, đồng thời dọn các resource còn lại. Dữ liệu nhạy cảm vẫn phải được bảo vệ trong thời gian retain.

## 22. Dùng snapshot và clone để tăng tốc kiểm thử

Với test cần dữ liệu lớn hoặc trạng thái phức tạp, snapshot có thể giảm thời gian setup. Tuy nhiên, snapshot cũng mang theo dữ liệu và cấu hình của thời điểm tạo.

Trước khi clone snapshot:

- Xác minh nguồn và phân loại dữ liệu.
- Mask/tokenize dữ liệu nhạy cảm nếu snapshot bắt nguồn từ hệ thống thật.
- Loại bỏ credential, session, webhook secret và endpoint production.
- Thay identity, hostname, network route và callback bằng giá trị sandbox.
- Kiểm tra snapshot không chứa dữ liệu bị retention policy cấm.
- Gắn owner, testRunId và TTL cho clone.
- Dọn clone và snapshot tạm theo vòng đời đã định.

Không nên khởi động bản clone production với credential hoặc network access production còn nguyên. Snapshot database có thể chứa user session hoặc token chưa hết hạn; cần vô hiệu hóa trước khi mở môi trường test.

## 23. Kiểm soát side effect bên ngoài

Test có thể kích hoạt webhook, gửi email, tạo ticket, phát message, gọi payment gateway hoặc đăng ký DNS. Một số side effect không thể đảo ngược hoàn toàn.

Các biện pháp:

- Dùng sandbox endpoint hoặc mock provider.
- Dùng địa chỉ email sink và số điện thoại giả lập.
- Dùng payment test mode, không dùng tài khoản thanh toán thật.
- Đặt idempotency key theo testRunId cho API tạo đối tượng.
- Ghi external resource ID để có thể hủy hoặc đánh dấu test.
- Không gửi notification thật tới khách hàng hoặc kênh production.
- Nếu provider không hỗ trợ xóa, đánh dấu dữ liệu test và dùng retention/cleanup riêng.

Test cần xác minh side effect đã được gửi đúng nhưng không nhất thiết phải thực hiện trên hệ thống production. Contract test hoặc sandbox thường cho kết quả an toàn và tái lập hơn.

## 24. Tránh xung đột khi chạy test song song

Parallel test có thể ghi cùng một fixture, xóa dữ liệu của nhau hoặc vượt quota khi tạo resource đồng thời.

Để tránh xung đột:

- Tạo namespace riêng theo test run, worker hoặc test case.
- Dùng unique key có testRunId.
- Tránh fixture mutable dùng chung giữa test song song.
- Dùng lock khi test thật sự cần chia sẻ resource không thể nhân bản.
- Đặt quota/concurrency limit theo project và loại resource.
- Cleanup chỉ tài nguyên do run hiện tại sở hữu.
- Kiểm tra test khác còn dùng dependency trước khi xóa shared resource.

Lock chỉ nên dùng khi cần thiết và có TTL để tránh deadlock khi runner chết. Với phần lớn integration test, resource riêng theo run đơn giản và an toàn hơn việc chia sẻ rồi đồng bộ truy cập.

## 25. Thiết kế cleanup workflow có trạng thái và audit

Cleanup cần là một workflow có thể quan sát, không chỉ là script chạy cuối job.

Một trạng thái tham khảo:

```text
Registered -> CleanupPending -> Deleting -> Verifying -> Deleted
                                   |             |
                                   +-> Retrying  +-> Quarantined
```

Workflow nên ghi:

- Test run ID, resource ID/type và owner.
- Thời điểm tạo, expiry và thời điểm cleanup bắt đầu/kết thúc.
- Principal thực thi cleanup.
- Guardrail đã kiểm tra và policy version.
- Provider operation ID và trạng thái từng bước.
- Lỗi, số lần retry và lý do quarantine.
- Kết quả xác minh resource đã biến mất hoặc được retain hợp lệ.

Không ghi payload có secret hoặc dữ liệu cá nhân vào audit. Cleanup action cần có correlation ID để liên kết pipeline, registry, provider operation và sweeper.

## 26. Đo hiệu quả quản lý dữ liệu và cleanup

Các chỉ số hữu ích:

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Test data | Thời gian setup, tỷ lệ fixture hợp lệ, số test dùng dữ liệu thật | Chất lượng và chi phí chuẩn bị dữ liệu |
| Isolation | Số lần truy cập chéo tenant, test collision, shared fixture mutation | Mức độ cô lập |
| Cleanup | Cleanup success rate, cleanup duration, retry count | Khả năng dọn tài nguyên |
| Orphan | Số resource quá TTL, orphan age và chi phí tồn dư | Mức độ rò rỉ tài nguyên |
| Security | Credential còn hiệu lực sau test, dữ liệu nhạy cảm phát hiện trong artifact/log | Mức độ an toàn |
| Reliability | Tỷ lệ partial cleanup, DLQ/quarantine count, sweeper recovery | Khả năng phục hồi cleanup |
| Developer experience | Thời gian chờ environment, số lần phải dọn thủ công | Tác động đến trải nghiệm developer |

Không nên chỉ đo số tài nguyên đã xóa. Một cleanup job có thể báo thành công nhưng bỏ sót volume, snapshot, credential hoặc external resource. Cần đo cả orphan discovery, xác minh sau xóa và chi phí tài nguyên tồn tại quá TTL.

## 27. Ví dụ: kiểm thử workflow tạo service từ template

Một integration test kiểm tra hành trình tạo `orders-api` từ template chuẩn trong project sandbox.

1. Test runner tạo `testRunId` duy nhất và đăng ký cleanup plan.
2. Factory tạo test user, project và service name có namespace riêng.
3. IDP xác minh quyền, render template, tạo repository, đăng ký catalog và provision database sandbox.
4. Mỗi resource được ghi vào registry ngay sau khi tạo, kèm owner, environment, testRunId và expiry.
5. Test xác minh repository tồn tại, catalog metadata đúng, database ready và pipeline có thể chạy.
6. Test tạo một bản ghi synthetic trong database và xác minh API đọc lại được.
7. Teardown dừng workload, thu hồi test identity/credential, xóa database và repository theo dependency graph.
8. Cleanup verifier kiểm tra resource inventory không còn tài nguyên thuộc test run, trừ đối tượng được retain hợp lệ.

Nếu bước tạo database thành công nhưng repository provider timeout, cleanup vẫn tìm thấy database qua registry và xóa nó. Nếu runner bị kill, TTL sweeper phát hiện tài nguyên quá hạn, kiểm tra ownership rồi đưa vào cleanup queue. Nếu xóa database thất bại do provider tạm thời lỗi, workflow retry và cảnh báo khi vượt retry budget.

Test chỉ được tính là hoàn tất đầy đủ khi assertion đạt và cleanup đạt tiêu chí đã định. Nếu assertion thành công nhưng cleanup thất bại, kết quả cần thể hiện test pass nhưng cleanup degraded/failed để không che giấu tài nguyên còn tồn tại.

## 28. Mẫu rà soát trước khi đưa test vào pipeline

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Purpose | Test cần kiểm tra hành vi nào và outcome nào? |
| Data strategy | Synthetic, fixture, factory, masked hay snapshot? |
| Data privacy | Có dữ liệu cá nhân, secret hoặc payload nhạy cảm không? |
| Determinism | Seed, ID và trạng thái ban đầu có thể tái lập không? |
| Isolation | Test run, tenant, schema, namespace và cache có được cô lập không? |
| Ownership | Mọi resource có owner, testRunId, managedBy và expiry không? |
| TTL | Thời hạn có phù hợp với test và có grace period rõ không? |
| Permissions | Runner có quyền tối thiểu và không thể xóa production không? |
| Dependency | Thứ tự tạo/xóa resource đã được mô tả chưa? |
| Teardown | Cleanup chạy khi success, failure, timeout và cancel thế nào? |
| Idempotency | Retry cleanup có an toàn và có thể tiếp tục không? |
| Guardrails | Account, resource ID, ownership và protected flag được xác minh ra sao? |
| External effects | Email, webhook, ticket và payment có dùng sandbox không? |
| Orphan handling | Sweeper, quarantine và dry-run được thiết kế thế nào? |
| Audit | Có thể truy vết ai tạo, ai xóa và kết quả ra sao không? |
| Verification | Có kiểm tra resource, credential và dữ liệu đã được dọn không? |
| Metrics | Setup time, cleanup success, orphan age và chi phí được đo thế nào? |

Xây dựng dữ liệu kiểm thử và bước dọn tài nguyên an toàn giúp IDP kiểm tra được các hành trình tự phục vụ mà không làm ảnh hưởng tenant hoặc môi trường khác. Khi dữ liệu có nguồn gốc và vòng đời rõ ràng, tài nguyên có owner và TTL, còn cleanup được bảo vệ bằng policy, idempotency và cơ chế sweeper độc lập, test có thể chạy lặp và song song mà vẫn kiểm soát được chi phí, quyền truy cập và tính toàn vẹn của môi trường.
