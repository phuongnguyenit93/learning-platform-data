# Kiểm soát quyền của tài khoản kiểm thử theo môi trường

Tài khoản kiểm thử thường cần truy cập API, database, message broker, cloud resource và các hệ thống hỗ trợ để thực thi test. Nếu dùng chung một tài khoản có quyền rộng ở mọi môi trường, một lỗi trong test script có thể làm thay đổi dữ liệu ngoài phạm vi, che giấu lỗi phân quyền hoặc vô tình truy cập hệ thống production. Nếu mỗi môi trường lại được cấu hình quyền theo cách tùy tiện, kết quả kiểm thử cũng khó so sánh và khó truy vết.

Kiểm soát quyền theo môi trường là việc xác định danh tính nào được phép thực hiện hành động nào trên tài nguyên nào trong từng môi trường. Quyền cần phù hợp với mục tiêu của test, được cấp theo nguyên tắc đặc quyền tối thiểu, có thời hạn và có thể kiểm tra lại. Tài khoản dùng cho unit test, integration test, staging và production không nên mặc nhiên có cùng quyền hoặc cùng credential.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, kiểm soát tài khoản giúp test suite chạy đúng phạm vi, bảo vệ dữ liệu và hạ tầng, đồng thời tạo bằng chứng đáng tin cậy cho kiểm thử authorization. Bài học này trình bày cách thiết kế identity theo môi trường, xây dựng ma trận quyền, cấp và thu hồi credential, tích hợp CI/CD, kiểm tra quyền dương/âm và theo dõi drift.

## 1. Mục tiêu của kiểm soát quyền theo môi trường

Mỗi test run cần có danh tính phù hợp với tài nguyên mà nó kiểm tra. Kiểm soát quyền nhằm:

- Giới hạn tác động của test vào đúng project, namespace, tenant, schema hoặc dataset.
- Ngăn test vô tình dùng credential production.
- Xác minh hành vi authorization của sản phẩm theo từng role.
- Tách quyền đọc, ghi, quản trị và vận hành.
- Hạn chế ảnh hưởng khi test script bị lỗi hoặc credential bị lộ.
- Hỗ trợ tái lập bằng cách lưu policy version và identity context.
- Có thể thu hồi quyền nhanh khi test run kết thúc hoặc tài khoản không còn cần thiết.

Một test pass chỉ chứng minh được hành vi trong phạm vi quyền mà nó thực sự dùng. Nếu test chạy bằng admin account, nó có thể bỏ qua lỗi mà người dùng thông thường gặp phải. Vì vậy, quyền đúng là một phần của tính hợp lệ của test, không chỉ là việc chuẩn bị môi trường.

## 2. Phân biệt môi trường và mức độ tin cậy

Các môi trường thường có mục đích và mức độ tin cậy khác nhau:

| Môi trường | Mục đích | Quyền tài khoản kiểm thử |
|---|---|---|
| Local/developer | Phát triển và debug | Giới hạn trong dữ liệu và dịch vụ local |
| CI/unit | Chạy kiểm thử nhanh, cô lập | Chỉ truy cập process, fixture và mock cần thiết |
| Integration/test | Kiểm tra tương tác giữa thành phần | Quyền theo schema, topic, namespace và API test |
| Staging/pre-production | Xác minh gần production | Role mô phỏng production nhưng dùng identity và dữ liệu staging |
| Production | Phục vụ người dùng thật | Không dùng tài khoản test tự động thông thường |

Môi trường có độ tin cậy thấp hơn không được phép có đường truy cập mặc định tới dữ liệu hoặc tài nguyên ở môi trường cao hơn. Ví dụ, credential của CI không nên được chấp nhận bởi production database chỉ vì cùng một tên user hoặc cùng một secret được tái sử dụng.

Staging có cấu hình gần production để kiểm tra hành vi, nhưng identity và credential vẫn cần tách biệt. Không sao chép production secret sang staging để đạt sự tương đồng.

## 3. Phân biệt người dùng, tài khoản test và workload identity

Không phải mọi danh tính trong test đều là một user/password.

- **Human identity:** tài khoản của developer, QA hoặc operator để truy cập công cụ theo quyền cá nhân.
- **Test persona:** danh tính mô phỏng một loại người dùng nghiệp vụ, ví dụ customer, approver hoặc tenant administrator.
- **Service account:** danh tính kỹ thuật cho một ứng dụng hoặc tiến trình.
- **Workload identity:** danh tính được cấp cho workload đang chạy trong CI, container hoặc cloud platform.
- **Database principal:** user/role dùng để kết nối database.
- **External integration identity:** credential hoặc client identity dùng để gọi sandbox của nhà cung cấp.

Mỗi loại có lifecycle và policy riêng. Không dùng một service account duy nhất để thay thế tất cả test persona, vì điều đó làm mất khả năng kiểm tra phân quyền theo role và khiến audit log khó xác định actor thực tế.

## 4. Nguyên tắc đặc quyền tối thiểu

Least privilege yêu cầu một tài khoản chỉ có quyền cần thiết để hoàn thành nhiệm vụ cụ thể. Khi thiết kế quyền, hãy hỏi:

1. Test cần truy cập tài nguyên nào?
2. Cần hành động nào: read, create, update, delete, execute hay administer?
3. Phạm vi dữ liệu nào: một record, schema, tenant, namespace hay project?
4. Quyền cần trong bao lâu?
5. Có thể thay quyền rộng bằng một API hoặc fixture chuyên biệt không?
6. Có thể dùng credential ngắn hạn thay vì secret dài hạn không?

Một tài khoản test chỉ đọc dữ liệu báo cáo không nên có quyền xóa record. Một test migration có thể cần quyền DDL trên schema test, nhưng không cần quyền quản trị toàn database server. Một CI job triển khai test environment không cần quyền quản lý billing hoặc IAM toàn tổ chức.

Không cấp quyền rộng để tránh xử lý lỗi permission trong test setup. Nếu test cần một quyền đặc biệt, mô tả lý do và giới hạn nó theo resource cụ thể.

## 5. Dùng RBAC và ABAC đúng mục đích

RBAC (Role-Based Access Control) gán quyền thông qua role. Ví dụ: reader, editor, approver, administrator. Cách này phù hợp khi các nhóm người dùng có nhiệm vụ tương đối ổn định.

ABAC (Attribute-Based Access Control) quyết định quyền dựa trên thuộc tính của subject, resource, action hoặc context. Ví dụ: user chỉ được đọc record thuộc tenant của mình; CI workload chỉ được truy cập namespace có nhãn test-run tương ứng.

Hai cách có thể kết hợp:

- Role xác định tập hành động cơ bản.
- Attribute giới hạn phạm vi tài nguyên và điều kiện.
- Environment xác định policy set và trust boundary.
- Context như thời gian, workload identity hoặc approval có thể bổ sung điều kiện.

Không tạo quá nhiều role gần giống nhau nếu có thể dùng attribute có kiểm soát. Ngược lại, không dùng một role tổng quát rồi nhồi quá nhiều điều kiện khó hiểu. Quyền cần dễ review, dễ test và dễ audit.

## 6. Xây dựng ma trận quyền theo môi trường

Ma trận quyền giúp nhìn rõ identity nào được phép làm gì. Ví dụ minh họa:

| Identity | Local | CI/Test | Staging | Production |
|---|---|---|---|---|
| developer-personal | Local services | Đọc log và xem kết quả | Read-only khi được cấp | Không mặc định |
| unit-test-process | Fixture trong process | Không cần credential ngoài | Không dùng | Không dùng |
| integration-runner | Local dependencies | Read/write schema và topic test riêng | Không dùng | Không dùng |
| staging-smoke-runner | Không dùng | Không dùng | Gọi API smoke theo role giới hạn | Không dùng |
| release-operator | Không dùng | Không dùng | Quyền triển khai theo approval | Quyền theo quy trình production riêng |

Ma trận cần được cụ thể hóa theo resource và action. Ví dụ, “read/write schema test” cần chỉ rõ schema nào, table nào và liệu có quyền DDL hay không. Không coi một ô “Admin” là mô tả đủ chi tiết.

Đưa ma trận vào source control hoặc policy repository có review. Gắn revision của ma trận với test run để biết quyền nào đã có hiệu lực khi test chạy.

## 7. Tách tài khoản kỹ thuật khỏi test persona

Một integration runner có thể cần credential để khởi động test environment. Nhưng các request nghiệp vụ trong test nên dùng persona riêng.

Ví dụ:

- Runner identity: tạo namespace tạm và lấy endpoint.
- Customer persona: tạo đơn hàng và xem đơn của chính mình.
- Support persona: xem thông tin được policy cho phép.
- Administrator persona: thay đổi cấu hình trong phạm vi tenant.
- Read-only auditor: xem lịch sử nhưng không sửa dữ liệu.

Nếu tất cả request đều dùng runner admin token, test không xác minh được authorization thực tế. Runner chỉ nên có quyền điều phối môi trường; persona mới đại diện actor nghiệp vụ trong scenario.

## 8. Thiết kế test persona có mục tiêu rõ

Mỗi persona cần gắn với một role hoặc permission set mà test muốn xác minh.

Một persona record nên có:

- Persona ID ổn định.
- Role hoặc permission set.
- Tenant/project/organization scope.
- Trạng thái tài khoản.
- Môi trường được phép sử dụng.
- Fixture hoặc data namespace.
- Owner và lifecycle.
- Secret reference hoặc cách lấy token, không lưu secret thô.

Ví dụ persona:

| Persona | Quyền chính | Mục tiêu test |
|---|---|---|
| customer-basic | Đọc và sửa tài nguyên của mình | Xác minh ownership boundary |
| customer-readonly | Chỉ đọc tài nguyên được chia sẻ | Xác minh write bị từ chối |
| tenant-admin | Quản trị trong tenant | Xác minh admin scope |
| auditor | Đọc audit record | Xác minh không có write permission |
| anonymous | Không có authenticated identity | Xác minh public/private endpoint |

Một persona không nên có quyền vượt mức cần thiết chỉ để setup fixture. Nếu cần tạo dữ liệu, runner hoặc fixture service thực hiện bước setup bằng identity riêng rồi test scenario dùng persona có quyền phù hợp.

## 9. Kiểm thử cả quyền được phép và quyền bị từ chối

Authorization test cần có positive case và negative case.

Positive case xác minh actor được phép thực hiện hành động hợp lệ. Negative case xác minh actor không thể thực hiện hành động vượt quyền.

Ví dụ với tenant boundary:

| Actor | Resource | Action | Kết quả mong đợi |
|---|---|---|---|
| Tenant A user | Record của A | Read | Allow |
| Tenant A user | Record của A | Update | Allow nếu role cho phép |
| Tenant A user | Record của B | Read | Deny |
| Tenant A user | Record của B | Delete | Deny |
| Auditor | Audit log | Read | Allow |
| Auditor | Business record | Update | Deny |

Không chỉ kiểm tra status code. Với thao tác bị từ chối, xác minh dữ liệu không bị thay đổi và không có side effect được phát ra. Một API trả 403 nhưng vẫn ghi dữ liệu là lỗi nghiêm trọng.

## 10. Phân biệt authentication với authorization

Authentication xác minh danh tính. Authorization quyết định danh tính đó được làm gì.

Test nên tách các trường hợp:

- Không có token hoặc credential.
- Token sai chữ ký hoặc không hợp lệ.
- Token hết hạn.
- Token có issuer/audience không đúng.
- Danh tính hợp lệ nhưng thiếu role.
- Có role đúng nhưng sai tenant/resource scope.
- Role đã bị thu hồi nhưng token cũ vẫn còn hiệu lực.
- Tài khoản bị disable hoặc locked.

Không gộp mọi trường hợp thành một test “access denied”. Expected response có thể khác theo contract, và audit event cũng cần phản ánh đúng nguyên nhân.

## 11. Kiểm tra quyền ở nhiều lớp

Một ứng dụng thường có nhiều lớp kiểm soát:

- API gateway hoặc ingress.
- Authentication middleware.
- Application authorization policy.
- Service-to-service permission.
- Database role và row-level security.
- Object storage policy.
- Message broker ACL.
- Kubernetes RBAC hoặc cloud IAM.

Test ở API layer không chứng minh database principal có quyền tối thiểu. Ngược lại, database permission test không chứng minh API kiểm tra tenant boundary đúng. Chọn layer theo security boundary cần xác minh.

Nếu nhiều lớp cùng áp dụng policy, cần xác định lớp nào là enforcement point chính và cách phát hiện cấu hình lệch nhau.

## 12. Không tái sử dụng credential giữa các môi trường

Credential của local, CI, test, staging và production cần được tách biệt. Tái sử dụng cùng password hoặc API key làm tăng phạm vi ảnh hưởng nếu một credential bị lộ.

Quy tắc thực hành:

- Secret path hoặc secret identifier riêng theo môi trường.
- Identity riêng cho mỗi workload và nhiệm vụ.
- Không dùng production token trong test.
- Không copy database password production sang staging.
- Không dùng cùng private key để ký token cho nhiều môi trường.
- Không đưa credential vào repository, test fixture hoặc artifact.
- Không ghi Authorization header, cookie hoặc secret vào log.
- Thu hồi credential khi run hoặc environment kết thúc.

Ngay cả khi hai môi trường dùng cùng role name, principal ID và secret material vẫn nên khác nhau. Role name có thể giống về semantics, nhưng identity và trust policy phải được giới hạn theo environment.

## 13. Quản lý secret và credential an toàn

Secret của test có thể gồm password, API key, client secret, private key, database connection string, signing key hoặc token.

Nên quản lý bằng secret manager hoặc cơ chế bảo mật của nền tảng. Test code chỉ tham chiếu secret theo tên hoặc lấy credential qua identity được cấp.

Các nguyên tắc:

- Không commit secret vào source control.
- Không nhúng secret vào Docker image.
- Không truyền secret qua command line nếu có thể xuất hiện trong process list hoặc log.
- Hạn chế quyền đọc secret theo workload.
- Mask secret trong CI output.
- Dùng secret file hoặc in-memory injection theo khả năng nền tảng.
- Xác định rotation và revocation.
- Ghi audit event khi secret được đọc hoặc thay đổi.

Không dùng một file .env chia sẻ cho mọi môi trường nếu file đó chứa credential thật. File cấu hình có thể chứa secret reference hoặc tên biến; secret material phải được cấp từ nguồn phù hợp.

## 14. Ưu tiên credential ngắn hạn

Credential dài hạn tồn tại lâu làm tăng thời gian kẻ khác có thể sử dụng nếu bị lộ. Khi nền tảng hỗ trợ, ưu tiên token hoặc credential ngắn hạn.

Ví dụ:

- CI workload nhận OIDC token để đổi lấy cloud role tạm thời.
- Kubernetes workload dùng service account token có thời hạn.
- Database access token được cấp cho mỗi job.
- Sandbox API token được tạo theo test environment và thu hồi khi teardown.

Giới hạn audience, issuer, subject, repository, branch hoặc environment trong trust policy. Không cấp quyền cho mọi pipeline trong tổ chức nếu chỉ một workflow cần truy cập.

Nếu phải dùng secret dài hạn do hệ thống ngoài không hỗ trợ federation, đặt owner, scope, rotation schedule và quy trình thu hồi rõ ràng.

## 15. Cấp quyền cho CI/CD workload identity

CI job là một workload và cần identity riêng. Không nên dùng personal access token của developer làm credential mặc định cho pipeline.

Một policy workload identity nên ràng buộc:

- CI provider hoặc issuer được tin cậy.
- Repository/project được phép.
- Branch, tag hoặc workflow được phép.
- Environment hoặc deployment approval.
- Audience của token.
- Role và resource scope.
- Thời hạn credential.
- Hành động được phép như tạo test namespace, đọc secret test hoặc upload report.

Ví dụ luồng:

~~~text
CI job starts
    |
    v
CI provider issues short-lived identity token
    |
    v
Identity provider validates issuer, audience and subject
    |
    v
Role is granted for the test environment
    |
    v
Job accesses only its namespace and required test secrets
    |
    v
Job ends and temporary credentials expire
~~~

Không lưu token trong artifact hoặc cache. Không truyền token của job này sang job khác nếu không có nhu cầu và policy rõ ràng. Mỗi job hoặc stage nên nhận đúng quyền cần thiết.

## 16. Quyền database cho tài khoản kiểm thử

Database account cần được giới hạn theo database, schema, table và action.

Ví dụ phân tách:

- Test runner bootstrap: tạo/drop schema tạm trong database test chuyên dụng.
- Application test principal: chỉ có quyền runtime cần thiết trên schema test.
- Read-only verifier: SELECT trên bảng hoặc view cần xác minh.
- Migration test principal: quyền DDL trên schema tạm, không có quyền server-wide.
- Cleanup principal: chỉ xóa resource thuộc namespace/run của mình.

Không dùng database superuser cho toàn bộ integration suite. Nếu test cần kiểm tra quyền của ứng dụng, kết nối bằng cùng role mà ứng dụng thực tế dùng trong môi trường tương ứng.

Khi dùng row-level security, fixture phải tạo các record thuộc nhiều tenant và xác minh actor không đọc được dữ liệu ngoài scope. Kiểm tra cả truy vấn trực tiếp và API nếu cả hai đều nằm trong threat model.

## 17. Quyền với Kubernetes và cloud resource

Integration test có thể cần tạo namespace, pod, service, bucket hoặc queue. Cấp quyền theo resource và namespace:

- RoleBinding trong namespace test thay vì ClusterRoleBinding toàn cluster khi không cần.
- Service account riêng cho mỗi workload.
- Chỉ cấp verbs cần thiết như get, list, create hoặc delete.
- Giới hạn resourceNames nếu phù hợp.
- Tắt tự động mount service account token khi pod không cần API access.
- Dùng cloud role giới hạn project/account/resource.
- Không cấp quyền IAM để quản trị tổ chức nếu test chỉ cần một bucket.

Một cleanup job không nên có quyền xóa mọi namespace. Nó chỉ nên xóa namespace có label hoặc owner/run ID tương ứng, và policy cần ngăn xóa resource ngoài phạm vi.

## 18. Tách quyền setup, execute và cleanup

Ba giai đoạn test có thể cần quyền khác nhau:

| Giai đoạn | Nhiệm vụ | Quyền gợi ý |
|---|---|---|
| Setup | Tạo fixture, schema, namespace | Create trong phạm vi test |
| Execute | Gọi API, đọc/ghi dữ liệu theo scenario | Runtime permission tối thiểu |
| Verify | Đọc kết quả và audit event | Read-only |
| Cleanup | Xóa resource tạm thuộc run | Delete trong namespace/owner scope |

Tách principal nếu rủi ro và nền tảng cho phép. Nếu dùng cùng workload identity, vẫn nên tách role binding hoặc thời điểm cấp quyền. Điều này giảm nguy cơ test runtime vô tình sử dụng quyền bootstrap rộng.

Không để test code tự gọi cleanup bằng quyền admin nếu cleanup có thể chạy trong cùng process với test nghiệp vụ. Cleanup cần kiểm tra ownership và run identifier trước khi xóa.

## 19. Provision tài khoản và fixture theo cách tái lập

Tài khoản test cần được tạo từ cấu hình có version, không phụ thuộc thao tác thủ công khó lặp lại.

Provisioning script nên:

- Có thể chạy nhiều lần mà không tạo duplicate ngoài ý muốn.
- Tạo principal trong đúng environment.
- Gán role và resource scope theo manifest.
- Sinh hoặc liên kết test persona.
- Gắn owner, run ID hoặc expiration metadata.
- Kiểm tra quyền sau khi cấp.
- Không in credential ra output.
- Có thao tác revoke/cleanup tương ứng.

Nếu tài khoản là dữ liệu cố định của suite, dùng ID ổn định và seed script có version. Nếu tài khoản là ephemeral theo run, thêm unique namespace và TTL để tránh đụng nhau khi test chạy song song.

## 20. Kiểm soát lifecycle: tạo, gia hạn, thu hồi

Một tài khoản test cần có vòng đời rõ ràng:

1. Request hoặc policy xác định nhu cầu.
2. Owner và môi trường được xác định.
3. Identity được provision với quyền tối thiểu.
4. Credential được cấp qua secret manager hoặc federation.
5. Test run sử dụng identity và ghi lại principal ID.
6. Access được review theo chu kỳ hoặc trước khi gia hạn.
7. Credential được rotate hoặc revoke khi hết hạn.
8. Resource và persona được cleanup theo policy.
9. Audit evidence được giữ theo retention.

Tài khoản dùng một lần nên có TTL ngắn. Tài khoản dùng lâu dài phải có owner và lịch review. Không để tài khoản test mồ côi tồn tại sau khi suite hoặc môi trường đã bị loại bỏ.

## 21. Quản lý tài khoản test song song

Khi nhiều test run chạy đồng thời, tài khoản và dữ liệu dùng chung có thể gây xung đột.

Rủi ro gồm:

- Hai run cùng đổi password hoặc trạng thái account.
- Một test disable account trong khi test khác đang dùng.
- Cleanup của run này xóa persona của run khác.
- Quota hoặc rate limit bị chia sẻ.
- Audit log không phân biệt được run nào tạo hành động.

Có thể dùng một trong các cách:

- Identity namespace theo run.
- Persona riêng theo shard hoặc test.
- Tài khoản read-only dùng chung nếu không có mutable state và policy cho phép.
- Resource owner tag để cleanup đúng phạm vi.
- Lock hoặc lease có thời hạn cho tài nguyên không thể nhân bản.

Không chia sẻ tài khoản có mutable state giữa các test song song nếu không có cơ chế cô lập. Tên tài khoản và dữ liệu cần cho phép truy ngược tới run ID.

## 22. Kiểm tra quyền theo môi trường bằng automated test

Permission test nên chạy như một phần của regression suite. Các nhóm test:

- Role có thể thực hiện hành động được phép.
- Role bị từ chối hành động không được phép.
- Tenant/resource boundary được áp dụng.
- Credential của môi trường A không dùng được ở môi trường B.
- Token hết hạn hoặc bị thu hồi không còn được chấp nhận.
- Tài khoản disabled không thể đăng nhập.
- Service identity không thể thực hiện thao tác quản trị ngoài scope.
- Database principal không có quyền DDL/DML ngoài nhu cầu.
- CI workload chỉ truy cập namespace và secret được cấp.

Đối với negative case, xác minh cả response và trạng thái sau hành động. Nếu DELETE bị từ chối, record vẫn phải tồn tại. Nếu publish event bị từ chối, broker không được nhận message tương ứng.

## 23. Kiểm tra không có quyền vượt môi trường

Một bài kiểm tra quan trọng là xác minh credential không thể vượt qua boundary.

Ví dụ:

- Token CI/Test không được production issuer chấp nhận.
- Database test user không kết nối được production database.
- Staging service account không đọc được production secret.
- Namespace test không thể list hoặc delete namespace production.
- Test runner không có quyền thay đổi IAM policy cấp tổ chức.
- Bucket test không truy cập được bucket production.

Các test này cần chạy trong môi trường kiểm soát với policy và endpoint xác định. Không gửi thử credential test tới production endpoint nếu thao tác có thể gây side effect hoặc vi phạm quy định. Có thể kiểm tra trust policy, permission simulation hoặc staging boundary bằng cơ chế an toàn được nền tảng hỗ trợ.

## 24. Audit log và khả năng truy vết

Mỗi hành động nhạy cảm cần có audit event để xác định actor, resource, action và kết quả.

Một audit record hữu ích có:

- Timestamp và correlation/request ID.
- Principal ID và identity type.
- Environment và workload/run ID.
- Action và resource.
- Policy/role version nếu nền tảng hỗ trợ.
- Decision allow/deny.
- Reason hoặc matched policy.
- Source IP/workload identity context theo policy.
- Thông tin delegation/assumed role nếu có.

Không ghi access token, password, private key hoặc toàn bộ secret vào audit log. Log cần đủ metadata để điều tra mà không làm lộ credential.

Liên kết audit event với test case và run ID giúp xác định một thao tác bị từ chối là expected negative case hay lỗi cấu hình ngoài dự kiến.

## 25. Phát hiện permission drift

Permission drift xảy ra khi quyền thực tế khác với policy đã review. Ví dụ một tài khoản được cấp thêm role thủ công để “sửa nhanh” một test, nhưng quyền đó không được ghi vào manifest.

Có thể phát hiện drift bằng cách:

- Export effective role assignment định kỳ.
- So sánh policy thực tế với permission manifest.
- Kiểm tra principal không rõ owner.
- Phát hiện secret hoặc credential quá hạn.
- Cảnh báo role mới có quyền rộng.
- So sánh cloud/IAM/RBAC bindings giữa các môi trường.
- Xác minh account inventory và service account đang hoạt động.
- Kiểm tra role đã bị xóa nhưng token hoặc session cũ còn hiệu lực.

Không chỉ so sánh tên role. Cần so sánh permission set thực tế và resource scope. Hai role cùng tên ở hai môi trường có thể có policy khác nhau.

## 26. Xử lý lỗi permission trong test run

Khi test gặp 401, 403 hoặc database permission error, không lập tức cấp quyền rộng hơn. Điều tra theo thứ tự:

1. Xác minh identity thực tế của request.
2. Kiểm tra token issuer, audience, expiry và subject.
3. Xác định environment endpoint và tenant/resource.
4. Đọc policy decision hoặc audit event.
5. Kiểm tra role binding và attribute tại thời điểm chạy.
6. So sánh quyền mong đợi với quyền thực tế.
7. Xác định lỗi nằm ở test setup, policy, credential hay application.
8. Cập nhật test hoặc policy qua review nếu cần.

401 thường liên quan authentication nhưng semantics cụ thể tùy API. 403 thường thể hiện identity không được phép; một số hệ thống cố ý trả 404 để tránh tiết lộ sự tồn tại của resource. Test cần theo contract của sản phẩm, không áp đặt một status code chung cho mọi hệ thống.

Nếu quyền đã đúng nhưng test vẫn bị từ chối, kiểm tra token cache, role propagation delay, clock skew và environment mismatch trước khi sửa policy.

## 27. Quản lý tài khoản cho external sandbox

Một số integration test gọi sandbox của nhà cung cấp thanh toán, email, identity hoặc shipping. Credential sandbox vẫn cần quản lý như secret.

Thực hành:

- Dùng sandbox account riêng cho từng integration/environment.
- Xác định quota, rate limit và dữ liệu có thể bị reset.
- Giới hạn API scope nếu provider hỗ trợ.
- Không dùng production key trong test.
- Theo dõi ngày hết hạn và quy trình rotation.
- Mask token và payload nhạy cảm trong log.
- Lưu provider account identifier và credential version, không lưu secret.
- Có fallback mock/contract test khi sandbox unavailable, nhưng ghi rõ test mode.

Nếu sandbox dùng một account chung, kiểm soát dữ liệu và concurrency để các run không làm thay đổi state của nhau. Không coi sandbox credential là vô hại chỉ vì nó không truy cập production.

## 28. Xử lý khi test cần quyền quản trị

Một số test thật sự phải xác minh thao tác quản trị như tạo user, thay đổi role hoặc revoke access. Hãy cô lập các test này:

- Dùng environment chuyên biệt hoặc tenant tạm.
- Cấp quyền admin ở phạm vi nhỏ nhất có thể.
- Dùng credential ngắn hạn.
- Giới hạn test selection và concurrency.
- Ghi audit event đầy đủ.
- Kiểm tra cleanup và revoke sau run.
- Không dùng quyền quản trị toàn tổ chức nếu thao tác chỉ cần trên tenant test.

Nếu test cần kiểm tra việc user thường không thể tự cấp role admin, test phải thực hiện bằng user thường và xác minh bị từ chối. Chỉ bước setup/verification riêng mới dùng identity có quyền quản lý fixture.

## 29. Những lỗi thường gặp

**Dùng chung credential giữa mọi môi trường:** một lần lộ secret ảnh hưởng nhiều môi trường. Tách identity và secret theo environment.

**Dùng admin token cho mọi test:** test bỏ qua lỗi authorization. Dùng persona theo role và scope.

**Dùng personal token trong CI:** lifecycle gắn với con người và quyền có thể quá rộng. Dùng workload identity.

**Cấp quyền rộng để sửa test fail:** che giấu cấu hình sai hoặc defect phân quyền. Đọc policy decision và audit event trước.

**Chỉ test allow case:** không phát hiện truy cập vượt quyền. Bổ sung negative test.

**Chỉ kiểm tra 403:** bỏ sót side effect đã xảy ra. Kiểm tra trạng thái dữ liệu và event.

**Dùng production data/secret ở staging:** tăng rủi ro lộ dữ liệu. Dùng identity và fixture riêng.

**Tài khoản không có owner hoặc expiry:** principal mồ côi tích lũy quyền. Gắn owner, TTL và lịch review.

**Cleanup có quyền toàn cục:** một lỗi script có thể xóa resource ngoài run. Giới hạn cleanup theo namespace và owner tag.

**Không ghi audit context:** khó phân biệt test denial với lỗi cấu hình. Gắn principal, environment và run ID.

**Chia sẻ mutable test account:** test song song thay đổi state của nhau. Cô lập persona theo run hoặc shard.

**Secret xuất hiện trong log/artifact:** credential có thể bị tái sử dụng. Mask, redact và revoke khi có sự cố.

## 30. Checklist kiểm soát quyền tài khoản kiểm thử

**Thiết kế identity và quyền**

- [ ] Xác định environment và trust boundary.
- [ ] Tách human identity, runner identity và test persona.
- [ ] Có ma trận role, action và resource scope.
- [ ] Áp dụng least privilege và default deny.
- [ ] Tách quyền setup, execute, verify và cleanup khi phù hợp.
- [ ] Xác định owner và lifecycle cho mỗi principal.

**Credential và secret**

- [ ] Credential riêng cho từng môi trường.
- [ ] Không dùng production secret trong test.
- [ ] Secret được lưu trong secret manager.
- [ ] CI dùng workload identity hoặc credential ngắn hạn khi có thể.
- [ ] Token có audience, scope và expiry phù hợp.
- [ ] Secret không xuất hiện trong source, log hoặc artifact.
- [ ] Có quy trình rotation và revocation.

**Test và audit**

- [ ] Có positive và negative authorization test.
- [ ] Kiểm tra tenant/resource boundary.
- [ ] Xác minh denied action không tạo side effect.
- [ ] Kiểm tra credential không vượt môi trường.
- [ ] Audit event gắn principal, environment và run ID.
- [ ] Effective permissions được đối chiếu với policy.
- [ ] Test persona và fixture được cô lập khi chạy song song.

**Lifecycle và vận hành**

- [ ] Provisioning có thể tái lập và idempotent.
- [ ] Tài khoản tạm có TTL.
- [ ] Tài khoản lâu dài có owner và lịch review.
- [ ] Cleanup chỉ xóa resource thuộc run.
- [ ] External sandbox có quota và secret policy.
- [ ] Permission drift và principal mồ côi được phát hiện.

## 31. Nguyên tắc vận hành

Kiểm soát quyền của tài khoản kiểm thử theo môi trường cần duy trì các nguyên tắc sau:

1. **Tách trust boundary:** mỗi môi trường có identity và credential riêng.
2. **Đặc quyền tối thiểu:** cấp đúng action và resource scope mà test cần.
3. **Tách runner và persona:** quyền điều phối test không thay thế role nghiệp vụ.
4. **Kiểm thử cả allow và deny:** xác minh hành vi đúng và hành vi vượt quyền bị chặn.
5. **Dùng credential ngắn hạn:** ưu tiên workload identity và secret manager.
6. **Cô lập dữ liệu và account:** tránh shared mutable state giữa run.
7. **Lifecycle có owner:** provision, review, rotate, expire và revoke rõ ràng.
8. **Audit có ngữ cảnh:** liên kết principal, environment, action và run ID.
9. **Phát hiện drift:** so sánh quyền thực tế với policy đã review.
10. **Bảo vệ production boundary:** test tự động không được mặc nhiên có quyền production.

Một tài khoản kiểm thử được cấu hình đúng phải thể hiện chính xác vai trò mà test muốn mô phỏng và chỉ hoạt động trong môi trường được chỉ định. Khi identity, permission, secret và lifecycle được quản lý có hệ thống, test có thể xác minh authorization đáng tin cậy mà vẫn giới hạn tác động lên dữ liệu và hạ tầng.
