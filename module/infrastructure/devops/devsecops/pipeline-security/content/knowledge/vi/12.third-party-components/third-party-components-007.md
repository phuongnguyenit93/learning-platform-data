# Danh sách thành phần được phép dùng và cơ chế ngoại lệ

Pipeline CI/CD thường sử dụng nhiều thành phần do bên thứ ba hoặc nhóm khác cung cấp: action, plugin, reusable workflow, container image, package, thư viện, compiler, scanner, runner image và công cụ triển khai. Mỗi thành phần có thể chạy mã, xử lý source, nhận secret hoặc tạo artifact. Nếu bất kỳ thành phần nào bị thay đổi, chiếm quyền hoặc cập nhật ngoài kiểm soát, nó có thể trở thành đường đưa mã độc vào pipeline.

Danh sách thành phần được phép dùng (allowlist) xác định những thành phần đã được tổ chức đánh giá và chấp thuận cho một phạm vi sử dụng cụ thể. Cơ chế ngoại lệ cho phép xử lý nhu cầu chưa đáp ứng bởi allowlist, nhưng phải có chủ sở hữu, lý do, giới hạn, biện pháp bù trừ và ngày hết hạn. Mục tiêu không phải là đóng băng mọi dependency; mục tiêu là bảo đảm mỗi thành phần có nguồn gốc, phiên bản, quyền và trách nhiệm rõ ràng trước khi được đưa vào đường phát hành.

Allowlist có hiệu lực khi được thực thi tự động trong workflow, repository, registry hoặc nền tảng CI/CD. Một trang tài liệu liệt kê công cụ được khuyến nghị nhưng không có cơ chế chặn thành phần ngoài danh sách chỉ là hướng dẫn, chưa phải kiểm soát.

## 1. Xác định phạm vi thành phần cần quản lý

Trước khi lập danh sách, cần xác định những gì được xem là thành phần của pipeline. Không chỉ package trong ứng dụng mới cần quản lý. Thành phần được tải về và thực thi trong runner hoặc tham gia tạo, ký, lưu trữ hay triển khai artifact đều có thể ảnh hưởng đến chuỗi cung ứng.

| Nhóm thành phần | Ví dụ | Rủi ro chính |
|---|---|---|
| CI actions và plugins | Action marketplace, plugin CI, extension | Thực thi mã trong job, truy cập token và secret |
| Reusable workflows và pipeline templates | Workflow dùng chung, template build/deploy | Mở rộng quyền hoặc thay đổi logic phát hành trên nhiều repository |
| Container images | Build image, scanner image, service image | Image bị thay thế, chứa mã độc hoặc lỗ hổng |
| Package và thư viện | Package manager dependencies, SDK | Dependency confusion, typosquatting, mã độc hoặc lỗ hổng |
| Build tools | Compiler, linker, package builder | Làm sai lệch artifact hoặc rò rỉ source/secret |
| Security tools | SAST, SCA, secret scanner, image scanner | Kết quả sai, thực thi mã hoặc upload dữ liệu |
| Runner images và agents | VM image, runner agent, bootstrap scripts | Kiểm soát host, persistence và truy cập giữa job |
| Deployment integrations | Cloud CLI, Helm chart, Terraform provider | Thay đổi tài nguyên hoặc truy cập production |
| External services | Registry, SaaS build service, signing service | Rò rỉ dữ liệu, phụ thuộc nhà cung cấp và quyền tích hợp |

Phạm vi cần bao gồm cả thành phần trực tiếp và thành phần gián tiếp. Một action có thể tải script hoặc package khác khi chạy; container image có thể cài package từ registry; một reusable workflow có thể gọi nhiều action khác. Allowlist chỉ kiểm soát tên thành phần cấp cao sẽ không phát hiện được thay đổi trong chuỗi phụ thuộc.

Cần xác định các điểm thực thi và điểm nhận dữ liệu nhạy cảm. Thành phần chạy trong job có quyền đọc source hoặc secret cần mức đánh giá cao hơn thành phần chỉ được dùng trong tài liệu hoặc kiểm tra tĩnh.

## 2. Xây dựng hồ sơ cho mỗi thành phần

Mỗi mục trong allowlist cần có hồ sơ đủ để người vận hành xác định chính xác thành phần nào được phép, trong điều kiện nào và ai chịu trách nhiệm.

| Trường | Nội dung cần ghi |
|---|---|
| Component ID | Mã định danh nội bộ duy nhất |
| Tên và loại | Tên package, action, image, workflow hoặc dịch vụ |
| Nhà cung cấp/maintainer | Tổ chức hoặc cá nhân duy trì |
| Nguồn chính thức | Repository, registry hoặc endpoint phát hành được xác minh |
| Phiên bản được phép | Version, release, commit SHA hoặc image digest |
| Phạm vi sử dụng | Repository, nhóm, pipeline, job và môi trường |
| Quyền yêu cầu | Quyền đọc/ghi source, token, secret, network, registry hoặc cloud |
| Dữ liệu xử lý | Source, artifact, metadata, secret hoặc dữ liệu người dùng |
| Bằng chứng nguồn gốc | Chữ ký, provenance, checksum, SBOM hoặc release metadata |
| Kết quả đánh giá | Rủi ro, lỗ hổng, license, hành vi và kiểm thử |
| Chủ sở hữu nội bộ | Nhóm chịu trách nhiệm kỹ thuật và nghiệp vụ |
| Trạng thái | Đang đánh giá, được phép, hạn chế, ngoại lệ, bị cấm hoặc ngừng dùng |
| Ngày xem xét | Lần đánh giá gần nhất và ngày đánh giá tiếp theo |

Không chỉ ghi một URL hoặc tên hiển thị. Tên package có thể bị giả mạo ở registry khác nhau; tag có thể di chuyển; repository có thể chuyển quyền sở hữu. Cần ghi namespace, registry, tổ chức sở hữu và định danh bất biến khi nền tảng hỗ trợ.

Hồ sơ phải cho biết thành phần được phép dùng ở đâu. Một scanner được chấp thuận để chạy trên source public không mặc nhiên được phép xử lý repository chứa mã nhạy cảm hoặc secret production. Một action được chấp thuận cho job kiểm tra không mặc nhiên được phép chạy trong job ký hoặc deploy.

## 3. Tiêu chí đánh giá trước khi đưa vào allowlist

Việc chấp thuận nên dựa trên rủi ro và mục đích sử dụng, không chỉ dựa trên mức độ phổ biến hoặc số lượt tải.

### 3.1 Nguồn gốc và danh tính maintainer

- Xác minh repository hoặc registry là nguồn chính thức của dự án.
- Xác định tổ chức hoặc maintainer có trách nhiệm phát hành.
- Kiểm tra lịch sử thay đổi quyền sở hữu, maintainer và namespace.
- Xác minh kênh phát hành và cách thông báo bản cập nhật.
- Xem xét mức độ hoạt động, quy trình review và xử lý lỗ hổng.
- Kiểm tra khả năng phân biệt bản phát hành chính thức với fork hoặc mirror.

Một dự án phổ biến vẫn có thể bị chiếm tài khoản maintainer hoặc namespace. Mức độ phổ biến không thay thế xác minh nguồn gốc và tính toàn vẹn của từng phiên bản.

### 3.2 Quyền và hành vi khi chạy

Cần xác định thành phần có thể:

- Đọc hoặc sửa source, workflow và cấu hình.
- Truy cập environment variables, token hoặc secret.
- Gọi mạng ra ngoài hoặc tải thêm mã.
- Tạo tiến trình, container hoặc service nền.
- Ghi artifact, package, release hoặc trạng thái repository.
- Truy cập runner host, socket container hoặc metadata endpoint.
- Gọi API cloud hoặc môi trường triển khai.

Đánh giá quyền theo job thực tế. Một action có quyền truy cập toàn bộ environment của job có rủi ro cao hơn một công cụ chỉ nhận một file đầu vào đã được lọc. Nếu thành phần yêu cầu quyền rộng hơn tác vụ, cần tìm lựa chọn khác hoặc tách nó sang job cô lập.

### 3.3 Bảo mật và chất lượng phát hành

- Kiểm tra lịch sử lỗ hổng và cách maintainer xử lý bản vá.
- Xem xét chữ ký phát hành, checksum và provenance.
- Kiểm tra SBOM hoặc danh sách dependency khi có.
- Quét package, image và mã nguồn bằng công cụ phù hợp.
- Đánh giá việc pin dependency bắc cầu và nguồn tải về.
- Kiểm tra release notes và thay đổi quyền hoặc hành vi giữa các phiên bản.
- Xem xét khả năng tái tạo hoặc xác minh artifact.

Không nên yêu cầu mọi thành phần phải có cùng mức chứng minh. Công cụ có quyền ký artifact hoặc truy cập production cần bảo đảm cao hơn một formatter chạy trong job không có secret.

### 3.4 License, dữ liệu và điều khoản dịch vụ

Với package, thư viện và dịch vụ, cần xem xét license, quyền sử dụng thương mại, nghĩa vụ phân phối, dữ liệu được gửi đến nhà cung cấp và thời hạn lưu. Thành phần có thể an toàn về mặt mã nguồn nhưng không phù hợp với chính sách dữ liệu hoặc license của tổ chức.

## 4. Phân loại mức rủi ro và trạng thái chấp thuận

Có thể dùng các mức sau để chuẩn hóa quyết định:

| Mức | Mô tả | Ví dụ |
|---|---|---|
| Thấp | Quyền hạn chế, dữ liệu không nhạy cảm, nguồn ổn định | Formatter hoặc công cụ phân tích tĩnh chỉ đọc |
| Trung bình | Thực thi mã trong job, có quyền đọc source hoặc tải dependency | Action kiểm thử, scanner, package manager plugin |
| Cao | Có thể đọc secret, ghi repository/registry hoặc gọi API cloud | Action publish, integration quản lý release |
| Rất cao | Có thể thay đổi workflow, ký artifact, quản trị runner hoặc deploy production | Runner bootstrap, signing integration, deployment action có quyền rộng |

Trạng thái allowlist có thể gồm:

- **Approved:** được phép dùng trong phạm vi và phiên bản đã ghi.
- **Approved with restrictions:** được phép với giới hạn repository, job, quyền hoặc môi trường.
- **Pending review:** đang đánh giá; chưa được dùng trong pipeline phát hành.
- **Exception:** được phép tạm thời theo hồ sơ ngoại lệ đã phê duyệt.
- **Blocked:** bị cấm do rủi ro, nguồn không xác minh hoặc vi phạm chính sách.
- **Deprecated/Retiring:** đang được thay thế; không dùng cho pipeline mới và có thời hạn loại bỏ.

Trạng thái cần có ngày hiệu lực và ngày xem xét lại. Một mục Approved không có nghĩa mọi phiên bản tương lai đều được phép. Phiên bản mới, maintainer mới hoặc thay đổi permission có thể cần đánh giá lại.

## 5. Pin phiên bản và định danh bất biến

Allowlist cần xác định chính xác nội dung được phép. Chỉ ghi tên và tag phiên bản có thể chưa đủ vì tag có thể được di chuyển hoặc nội dung registry có thể bị thay thế.

Các nguyên tắc:

- Pin GitHub Action hoặc thành phần Git theo commit SHA đầy đủ khi nền tảng hỗ trợ.
- Với container image, ưu tiên digest thay vì chỉ tag.
- Với package, dùng lockfile và checksum/integrity metadata.
- Với binary, xác minh checksum hoặc chữ ký từ nguồn chính thức.
- Với reusable workflow, pin ref/commit và review thay đổi.
- Với runner image, ghi image digest hoặc build identifier đã xác minh.
- Không tự động chấp thuận mọi phiên bản mới chỉ vì tên package đã nằm trong allowlist.

Ví dụ tham chiếu action theo commit:

~~~yaml
steps:
  - name: Run approved scanner
    uses: vendor/security-scan@FULL_REVIEWED_COMMIT_SHA
~~~

Ví dụ image theo digest:

~~~yaml
jobs:
  scan:
    container:
      image: registry.example/security/scanner@sha256:APPROVED_DIGEST
~~~

Các chuỗi placeholder cần được thay bằng định danh thực tế đã xác minh. Không dùng tag di động như latest cho thành phần có thể ảnh hưởng đến build hoặc release nếu không có quy trình kiểm soát nội dung tương ứng.

Pin phiên bản giúp cố định nội dung nhưng không chứng minh nội dung đó an toàn. Cần kết hợp xác minh nguồn gốc, review thay đổi, quét lỗ hổng và kiểm tra hành vi.

## 6. Xác minh nguồn gốc và tính toàn vẹn

Trước khi thực thi thành phần, pipeline nên xác minh nó đến từ nguồn đã chấp thuận và nội dung không bị thay đổi.

Bằng chứng có thể gồm:

- Chữ ký số của maintainer hoặc hệ thống phát hành.
- Checksum được lấy qua kênh độc lập đáng tin cậy.
- Provenance mô tả builder, source, workflow và quy trình tạo artifact.
- SBOM mô tả các dependency được đóng gói.
- Attestation được xác minh bởi policy của tổ chức.
- Registry có kiểm soát quyền publish và khả năng chống ghi đè.
- Audit về người phê duyệt và phiên bản được nhập vào allowlist.

Không tải binary từ một URL rồi dùng checksum lấy từ chính URL đó như bằng chứng độc lập. Nếu kênh phát hành bị xâm nhập, cả binary và checksum có thể bị thay đổi cùng lúc. Ưu tiên chữ ký hoặc metadata được xác minh bằng trust root đã thiết lập.

Với action hoặc workflow, xác minh repository, maintainer và commit. Với image, xác minh registry, digest và provenance. Với package, xác minh namespace, lockfile và integrity hash. Với dịch vụ SaaS, xác minh tenant, endpoint, quyền OAuth và cơ chế audit.

## 7. Thực thi allowlist trong pipeline

Allowlist cần được chuyển thành policy có thể kiểm tra và thực thi. Có thể áp dụng ở nhiều lớp:

| Lớp thực thi | Cơ chế |
|---|---|
| Repository | Policy kiểm tra action, workflow và dependency được tham chiếu |
| CI platform | Organization policy giới hạn action/plugin được phép |
| Package manager | Registry nội bộ, namespace allowlist, lockfile và integrity |
| Container registry | Chỉ pull từ registry được phép; xác minh digest và signature |
| Runner | Image chuẩn, tool inventory, hạn chế cài phần mềm tùy ý |
| Network | Egress allowlist đến registry, mirror và endpoint được phê duyệt |
| Admission/deploy | Chỉ nhận image/artifact có digest, signature và provenance đạt policy |
| Audit | Ghi lại thành phần, phiên bản, nguồn và kết quả policy |

Nên dùng policy-as-code để kiểm tra cấu hình workflow và manifest trước khi merge. Kiểm tra cần phát hiện:

- Action không có trong allowlist.
- Action dùng tag di động hoặc ref không pin.
- Image dùng tag không được phép hoặc registry không tin cậy.
- Package không có trong lockfile hoặc lấy từ registry ngoài.
- Workflow tái sử dụng từ nguồn chưa phê duyệt.
- Thành phần yêu cầu permission rộng hơn mức đã chấp thuận.
- Phiên bản đã bị thu hồi hoặc có lỗ hổng vượt ngưỡng chính sách.

Khi policy chặn, thông báo cần chỉ rõ thành phần, vị trí khai báo, lý do và đường yêu cầu đánh giá. Không nên để developer phải đoán vì sao build thất bại.

## 8. Tách quyền theo loại thành phần và công việc

Một thành phần được chấp thuận cho một mục đích không mặc nhiên được cấp quyền ở mọi giai đoạn.

Ví dụ:

- Action lint chỉ cần đọc source và ghi kết quả check.
- Scanner cần đọc source và có thể gửi metadata đến dịch vụ phân tích đã được phê duyệt.
- Action tạo pull request cần quyền ghi branch hoặc pull request nhưng không cần quyền deploy.
- Action publish cần quyền ghi đúng package hoặc registry.
- Signing service chỉ được gọi bởi workflow release được bảo vệ.
- Deployment action chỉ nhận role cho đúng environment và service.

Hãy tách job theo mức độ tin cậy và cấp permission riêng. Không đặt mọi action trong một job có token write toàn repository và secret production. Nếu một thành phần cần quyền cao, chạy nó sau security gate trong runner riêng, với credential ngắn hạn và audit tăng cường.

Cũng cần đánh giá quyền của dependency bắc cầu. Một action có thể gọi package manager và tải mã khác; container image có thể chạy entrypoint cài plugin. Hồ sơ thành phần nên ghi nguồn phụ thuộc và cách xác minh chuỗi này.

## 9. Quy trình đưa thành phần mới vào allowlist

Một quy trình chấp thuận chuẩn có thể gồm:

1. **Yêu cầu:** nhóm đề xuất nêu mục đích, pipeline, repository và vấn đề cần giải quyết.
2. **Định danh:** ghi tên chính xác, namespace, registry, repository, maintainer và phiên bản.
3. **Phân tích quyền:** xác định source, secret, network, filesystem, process và API mà thành phần có thể truy cập.
4. **Đánh giá nguồn gốc:** kiểm tra release, chữ ký, checksum, provenance và lịch sử maintainer.
5. **Đánh giá bảo mật:** quét lỗ hổng, dependency, hành vi và dữ liệu được xử lý.
6. **Đánh giá license/dữ liệu:** kiểm tra điều khoản, dữ liệu gửi đi và yêu cầu tuân thủ.
7. **Thử nghiệm cô lập:** chạy trong môi trường thử không có secret production, quan sát network và file access.
8. **Quyết định:** chấp thuận, chấp thuận có giới hạn, yêu cầu bổ sung hoặc từ chối.
9. **Ghi allowlist:** phiên bản/digest, phạm vi, owner, quyền, bằng chứng và ngày review.
10. **Thực thi policy:** thêm rule để chỉ phiên bản và phạm vi đã duyệt được dùng.
11. **Giám sát:** theo dõi cập nhật, lỗ hổng, thay đổi maintainer và cảnh báo từ nhà cung cấp.

Thành phần có quyền cao cần review độc lập từ security/platform team. Người yêu cầu không nên tự phê duyệt ngoại lệ cho thành phần mà họ kiểm soát nếu chính sách yêu cầu separation of duties.

## 10. Quản lý cập nhật và thay đổi phiên bản

Một thành phần đã được chấp thuận có thể thay đổi đáng kể qua bản cập nhật. Quy trình update cần đánh giá diff và bằng chứng mới thay vì chỉ tăng version.

Cần xem xét:

- Release notes và thay đổi chức năng.
- Thay đổi permission hoặc API.
- Dependency mới hoặc thay đổi dependency bắc cầu.
- Thay đổi nguồn tải binary hoặc endpoint.
- Chữ ký, checksum và provenance của phiên bản mới.
- Lỗ hổng mới được công bố.
- Thay đổi maintainer, repository ownership hoặc license.
- Tác động đến artifact, runner và quyền job.

Có thể phân loại update:

- Patch bảo mật hoặc sửa lỗi nhỏ: tự động tạo pull request, nhưng vẫn chạy kiểm tra và review theo policy.
- Minor update: kiểm tra thay đổi, chạy regression và xác minh nguồn.
- Major update: đánh giá lại quyền, hành vi, compatibility và phạm vi sử dụng.
- Thay đổi maintainer hoặc nguồn phát hành: xem như thành phần mới cho đến khi xác minh.
- Phiên bản có lỗ hổng nghiêm trọng: chặn hoặc yêu cầu nâng cấp theo thời hạn chính sách.

Không tự động chuyển allowlist sang version mới nhất mà không lưu phiên bản đã được xác minh. Cần có khả năng rollback về phiên bản trước nếu update gây lỗi, nhưng không rollback về phiên bản đã bị xác định là độc hại hoặc có lỗ hổng không thể chấp nhận.

## 11. Cơ chế ngoại lệ: khi nào cần và ai phê duyệt?

Ngoại lệ cần thiết khi dự án có nhu cầu hợp lệ nhưng thành phần chưa nằm trong allowlist hoặc chưa đáp ứng đầy đủ policy. Ví dụ: một scanner mới cần thử nghiệm, một plugin chỉ hỗ trợ hệ thống cũ, hoặc bản vá khẩn cấp cần dùng phiên bản chưa qua quy trình đánh giá thông thường.

Ngoại lệ không được dùng để bỏ qua kiểm soát mà không có căn cứ. Mỗi yêu cầu cần có:

- Thành phần và phiên bản chính xác.
- Pipeline, repository, job và environment sẽ sử dụng.
- Mục đích và lý do không thể dùng thành phần đã được chấp thuận.
- Quyền và dữ liệu thành phần có thể truy cập.
- Rủi ro chưa được xử lý và bằng chứng hiện có.
- Biện pháp bù trừ.
- Chủ sở hữu kỹ thuật và nghiệp vụ.
- Người phê duyệt có thẩm quyền.
- Ngày bắt đầu và ngày hết hạn.
- Điều kiện thu hồi hoặc kết thúc ngoại lệ.

Mức phê duyệt nên tương ứng với quyền. Ngoại lệ chỉ đọc source trong job cô lập có thể do platform/security owner phê duyệt. Ngoại lệ cho thành phần có thể đọc secret, ghi workflow, ký artifact hoặc deploy production cần cấp phê duyệt cao hơn và có thể cần hai bên độc lập.

Không chấp nhận ngoại lệ vô thời hạn. Nếu nhu cầu trở thành lâu dài, thành phần phải trải qua đánh giá chính thức để đưa vào allowlist hoặc được thay bằng lựa chọn phù hợp.

## 12. Biện pháp bù trừ cho ngoại lệ

Biện pháp bù trừ phải giảm đúng đường rủi ro của thành phần. Ví dụ:

| Rủi ro chưa giải quyết | Biện pháp bù trừ |
|---|---|
| Nguồn phát hành chưa có provenance | Xác minh checksum qua kênh độc lập, mirror nội bộ, review nội dung và giới hạn phạm vi |
| Thành phần cần quyền ghi | Chạy trong job riêng, token ngắn hạn, quyền theo repository/package |
| Thành phần chưa được đánh giá đầy đủ | Chỉ dùng trong sandbox không có secret và dữ liệu production |
| Phiên bản không thể pin theo digest | Mirror nội bộ, snapshot nội dung, kiểm tra checksum và giới hạn network |
| Dependency bắc cầu chưa rõ | Tải qua registry proxy, khóa phiên bản, quét dependency và theo dõi thay đổi |
| Nhà cung cấp xử lý dữ liệu nhạy cảm | Giảm dữ liệu gửi, dùng dữ liệu đã khử nhạy cảm, giới hạn tenant và retention |
| Scanner có thể gửi kết quả ra ngoài | Dùng endpoint được phê duyệt, kiểm soát egress và xác định dữ liệu được upload |

Biện pháp bù trừ không được tạo thêm quyền rộng hơn. Ví dụ, nếu action chưa tin cậy cần chạy để thử nghiệm, không cấp secret production chỉ để kiểm tra chức năng. Hãy dùng dữ liệu giả và runner cô lập.

Ghi rõ bằng chứng cho thấy biện pháp bù trừ đã hoạt động. "Đã nhắc developer cẩn thận" hoặc "chỉ dùng tạm" không phải kiểm soát kỹ thuật đủ mạnh.

## 13. Vận hành, hết hạn và thu hồi ngoại lệ

Ngoại lệ phải có vòng đời giống một quyền truy cập:

1. Tạo hồ sơ và định danh duy nhất.
2. Phê duyệt phạm vi, quyền và thời hạn.
3. Áp dụng policy giới hạn thành phần vào đúng repository/job.
4. Theo dõi usage và cảnh báo thay đổi ngoài phạm vi.
5. Rà soát trước ngày hết hạn.
6. Gia hạn chỉ khi có lý do mới và phê duyệt lại.
7. Thu hồi khi hết hạn, thành phần bị xâm nhập, nhu cầu kết thúc hoặc biện pháp bù trừ không còn hiệu lực.
8. Xác minh không còn pipeline tham chiếu ngoại lệ.
9. Cập nhật allowlist, inventory và audit.

Nếu ngoại lệ hết hạn, pipeline nên tự động chặn phiên bản đó hoặc yêu cầu phê duyệt lại. Không nên âm thầm giữ trạng thái ngoại lệ vì một workflow cũ vẫn đang sử dụng.

Khi thu hồi, cần xác định liệu thành phần đã được cache, mirror hoặc đóng gói trong runner image. Chỉ xóa mục khỏi danh sách chưa đủ nếu runner vẫn có thể tải hoặc thực thi phiên bản cũ từ cache. Cần cập nhật policy ở các điểm thực thi và xác minh job mới bị từ chối.

## 14. Chặn thành phần bị cấm hoặc có dấu hiệu xâm nhập

Allowlist cũng cần cơ chế denylist hoặc trạng thái Blocked để phản ứng nhanh với thành phần bị phát hiện độc hại, bị chiếm quyền hoặc có lỗ hổng không thể chấp nhận.

Khi có cảnh báo:

- Xác định chính xác namespace, version, commit hoặc digest bị ảnh hưởng.
- Chặn pull hoặc thực thi ở CI, registry proxy và runner image.
- Tìm repository và workflow đang tham chiếu.
- Xác định artifact đã build hoặc phát hành có chứa thành phần đó.
- Đánh giá có cần rebuild, re-sign hoặc thu hồi release hay không.
- Thu hồi token hoặc credential mà thành phần có thể đã truy cập.
- Giữ bằng chứng, log và provenance để điều tra.
- Thông báo cho owner qua quy trình nội bộ được phê duyệt.
- Thêm kiểm tra ngăn tái sử dụng phiên bản bị chặn.

Không chỉ chặn theo tên package nếu kẻ tấn công có thể phát hành cùng tên ở namespace khác. Dùng định danh đầy đủ gồm registry, namespace, version và digest. Với action, ghi repository và commit SHA; với image, ghi registry và digest.

## 15. Ví dụ: yêu cầu ngoại lệ cho một action mới

Một nhóm muốn dùng action mới để tạo SBOM trong pipeline. Action chưa có trong allowlist và yêu cầu quyền đọc source cùng quyền ghi artifact. Nhóm cần dùng action trước khi quy trình đánh giá đầy đủ hoàn tất.

Quy trình xử lý:

**Thông tin yêu cầu**

- Mục đích: tạo SBOM cho một repository thử nghiệm.
- Phạm vi: một repository và một workflow kiểm tra.
- Phiên bản: commit SHA đầy đủ đã được xác định.
- Quyền: đọc source và ghi artifact vào vùng thử nghiệm.
- Dữ liệu: source của repository thử nghiệm, không có secret production.
- Chủ sở hữu: nhóm platform của dự án.

**Đánh giá và biện pháp bù trừ**

1. Xác minh repository nguồn, maintainer và commit.
2. Kiểm tra action có tải script hoặc dependency ngoài không.
3. Chạy thử trong runner tạm thời không có secret.
4. Giới hạn token ở quyền đọc source và ghi artifact thử nghiệm.
5. Giới hạn network đến registry hoặc endpoint đã phê duyệt.
6. Quét output và xác minh SBOM có thể liên kết với commit.
7. Ghi kết quả và giới hạn vào hồ sơ ngoại lệ.

**Phê duyệt và kết thúc**

- Security/platform owner phê duyệt ngoại lệ trong một khoảng thời gian ngắn.
- Policy chỉ cho phép action tại repository và workflow thử nghiệm.
- Hệ thống cảnh báo khi có tham chiếu ngoài phạm vi.
- Trước ngày hết hạn, nhóm hoàn tất đánh giá chính thức hoặc chuyển sang công cụ đã được chấp thuận.
- Nếu không được chấp thuận, thu hồi ngoại lệ và xóa tham chiếu khỏi workflow.

Ngoại lệ này không cho phép action được dùng trong job ký, publish hoặc deploy production. Nếu nhu cầu thay đổi, cần đánh giá và phê duyệt mới.

## 16. Chỉ số theo dõi chất lượng allowlist và ngoại lệ

Một số chỉ số có thể giúp đánh giá hiệu quả:

- Tỷ lệ thành phần đang dùng có hồ sơ và owner.
- Tỷ lệ action/image/package được pin bằng định danh bất biến.
- Số thành phần ngoài allowlist bị policy chặn.
- Số thành phần Approved nhưng chưa được review đúng hạn.
- Số ngoại lệ đang mở, sắp hết hạn và quá hạn.
- Thời gian trung bình từ yêu cầu đến quyết định.
- Tỷ lệ ngoại lệ có biện pháp bù trừ và bằng chứng kiểm thử.
- Số phiên bản bị chặn vẫn xuất hiện trong cache hoặc runner image.
- Tỷ lệ dependency và image có provenance/chữ ký được xác minh.
- Số repository dùng thành phần có rủi ro cao mà không có kiểm soát bổ sung.
- Thời gian từ cảnh báo supply chain đến khi chặn phiên bản bị ảnh hưởng.

Không tối ưu bằng cách giảm số lượng ngoại lệ bằng mọi giá. Một quy trình tốt cần quyết định nhanh nhưng có căn cứ, từ chối khi cần và giúp nhóm tìm lựa chọn được chấp thuận. Số ngoại lệ ít nhưng tồn tại vô thời hạn là dấu hiệu kiểm soát yếu.

## 17. Những sai lầm thường gặp

- **Chỉ duy trì danh sách tài liệu:** không có policy tự động chặn thành phần ngoài danh sách.
- **Chấp thuận theo tên:** không ghi namespace, registry, version hoặc digest.
- **Tin tag phiên bản:** tag có thể di chuyển và nội dung có thể bị thay thế.
- **Bỏ qua dependency bắc cầu:** thành phần được phép có thể tải mã khác chưa được đánh giá.
- **Đánh giá theo mức phổ biến:** lượt tải không chứng minh nguồn gốc hoặc hành vi an toàn.
- **Chấp thuận cho mọi pipeline:** không giới hạn repository, job, dữ liệu và quyền.
- **Không đánh giá quyền thực thi:** action hoặc plugin có thể đọc secret và gọi network.
- **Ngoại lệ không có ngày hết hạn:** quyền tạm thời trở thành vĩnh viễn.
- **Người yêu cầu tự phê duyệt:** thiếu phân tách trách nhiệm với thành phần có quyền cao.
- **Biện pháp bù trừ chỉ là thủ tục:** không có giới hạn kỹ thuật hoặc bằng chứng.
- **Không kiểm tra cache và mirror:** phiên bản bị chặn vẫn có thể được thực thi.
- **Không đánh giá lại khi maintainer đổi:** nguồn tin cậy thay đổi nhưng trạng thái vẫn Approved.

## 18. Tiêu chí hoàn thành một vòng quản lý thành phần bên thứ ba

Allowlist và cơ chế ngoại lệ có thể xem là vận hành được khi:

1. Phạm vi thành phần bao gồm action, workflow, image, package, tool, runner và integration có ảnh hưởng đến pipeline.
2. Mỗi thành phần có định danh, nguồn, phiên bản, quyền, dữ liệu, owner và bằng chứng.
3. Tiêu chí đánh giá bao gồm maintainer, nguồn gốc, hành vi, lỗ hổng, dependency, license và dữ liệu.
4. Phiên bản được pin hoặc xác minh bằng digest/checksum/chữ ký phù hợp.
5. Policy được thực thi ở các điểm tải, build, runner và deploy cần thiết.
6. Quyền của thành phần được giới hạn theo job và môi trường.
7. Quy trình chấp thuận có người chịu trách nhiệm và bằng chứng.
8. Ngoại lệ có lý do, phạm vi, biện pháp bù trừ, người phê duyệt và ngày hết hạn.
9. Có cơ chế tự động hết hạn, thu hồi và chặn phiên bản.
10. Có khả năng tìm thành phần trong repository, cache, runner image và artifact.
11. Có audit về thêm, sửa, chấp thuận, từ chối và thu hồi.
12. Allowlist được rà soát khi có bản cập nhật, lỗ hổng hoặc thay đổi maintainer.

Nếu không thể thực thi allowlist tại một điểm, cần ghi rõ giới hạn và biện pháp bù trừ. Không coi một danh sách được duy trì thủ công là đủ nếu pipeline vẫn có thể tải và chạy bất kỳ thành phần nào.

## 19. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ quản lý thành phần bên thứ ba và chuỗi cung ứng:

- **NIST SP 800-161 Rev. 1, Cybersecurity Supply Chain Risk Management Practices:** quản lý rủi ro an ninh mạng trong chuỗi cung ứng.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** thực hành phát triển và bảo vệ quy trình phần mềm.
- **SLSA:** mức bảo đảm và provenance cho build.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro và biện pháp bảo vệ pipeline.
- **OWASP Software Component Verification Standard (SCVS):** khung xác minh thành phần phần mềm.
- **OpenSSF Scorecard:** các kiểm tra tự động về thực hành bảo mật của dự án mã nguồn mở.
- **Sigstore documentation:** chữ ký và xác minh artifact phần mềm.
- **CycloneDX và SPDX:** định dạng SBOM để mô tả thành phần và dependency.

Các khung này hỗ trợ đánh giá nhưng không thay thế quyết định theo ngữ cảnh. Tổ chức cần định nghĩa ngưỡng rủi ro, phạm vi chấp thuận, người phê duyệt và cách thực thi phù hợp với nền tảng CI/CD đang dùng. Mục tiêu là chỉ cho phép thành phần có nguồn gốc và phiên bản xác định đi vào pipeline, đồng thời mọi ngoại lệ đều có giới hạn, bằng chứng và thời hạn kết thúc.
