# Quản lý cấu hình, tài khoản và phạm vi cho kiểm tra bảo mật

Kiểm tra bảo mật chỉ có giá trị khi đội ngũ biết rõ **đang kiểm tra hệ thống nào, bằng cấu hình nào, dưới danh tính nào và trong giới hạn được cho phép nào**. Một bộ kiểm tra chạy đúng kỹ thuật nhưng nhắm nhầm môi trường, dùng tài khoản thật hoặc vượt khỏi phạm vi được phê duyệt có thể gây gián đoạn dịch vụ, làm lộ dữ liệu hoặc tạo ra kết quả không thể giải thích.

Trong hoạt động tổ chức và vận hành kiểm thử, cấu hình, tài khoản và phạm vi là đầu vào cần được quản lý như một phần của test plan. Chúng phải có chủ sở hữu, phiên bản, thời hạn hiệu lực và bằng chứng phê duyệt. Bài học này tập trung vào việc chuẩn bị và vận hành các kiểm tra bảo mật có thẩm quyền trên hệ thống do tổ chức sở hữu hoặc được cho phép đánh giá.

## 1. Ba thành phần phải được xác định trước khi chạy

| Thành phần | Câu hỏi cần trả lời | Bằng chứng cần lưu |
| --- | --- | --- |
| Cấu hình kiểm tra | Bộ kiểm tra nào chạy, với phiên bản và tham số nào? | File cấu hình đã review, phiên bản công cụ, cấu hình runner và checksum nếu cần |
| Tài khoản kiểm tra | Danh tính nào được dùng, có quyền gì và ai quản lý? | Account ID không nhạy cảm, role, môi trường, chủ sở hữu, thời hạn và trạng thái cấp quyền |
| Phạm vi kiểm tra | Host, API, ứng dụng, repository hoặc môi trường nào được phép kiểm tra? | Danh sách mục tiêu cho phép, mục tiêu loại trừ, cửa sổ thời gian và phê duyệt |

Ba thành phần liên kết với nhau. Một tài khoản chỉ có quyền trên staging không được dùng để suy luận quyền trên production. Một cấu hình DAST có danh sách host hợp lệ vẫn có thể gây tác động nếu concurrency hoặc tốc độ gửi yêu cầu quá cao. Một bộ SAST chạy trên repository đúng nhưng dùng rule set khác với lần trước cũng có thể cho kết quả khác.

Trước khi thực thi, người vận hành cần xác nhận cấu hình, danh tính và phạm vi cùng thuộc một lần kiểm tra đã được định danh. Nếu một trong ba thành phần thay đổi, phải xem xét lại phê duyệt và khả năng so sánh kết quả.

## 2. Xác định phạm vi và quy tắc tham gia

Phạm vi phải cụ thể đến mức runner có thể quyết định mục tiêu nào được phép và mục tiêu nào phải bỏ qua. Tùy loại kiểm tra, phạm vi có thể là:

- Repository, branch, commit hoặc pull request dành cho SAST và kiểm tra dependency.
- Image digest, package hoặc manifest build dành cho kiểm tra container và supply chain.
- Tên miền, ứng dụng, API base URL hoặc môi trường dành cho DAST và kiểm tra API.
- Tài khoản, tenant, workspace hoặc tập dữ liệu giả lập dành cho kiểm tra phân quyền.
- File cấu hình và module hạ tầng trong repository dành cho kiểm tra IaC.

Không dùng mô tả mơ hồ như “kiểm tra toàn bộ hệ thống”. Hãy liệt kê mục tiêu cụ thể, chủ sở hữu kỹ thuật, môi trường, thời gian được phép và loại hành động được phép. Với kiểm tra mạng hoặc ứng dụng, cần ghi rõ cả mục tiêu bị loại trừ, ví dụ dịch vụ bên thứ ba, cổng thanh toán thật, hệ thống định danh dùng chung hoặc vùng chứa dữ liệu khách hàng.

### Allowlist và denylist

Allowlist xác định mục tiêu được phép kiểm tra. Denylist xác định mục tiêu phải loại trừ kể cả khi chúng có liên kết hoặc xuất hiện trong quá trình thu thập. Nếu hai danh sách mâu thuẫn, quy tắc an toàn nên ưu tiên loại trừ và dừng để người sở hữu phạm vi giải quyết xung đột.

Ví dụ cấu hình phạm vi mang tính minh họa:

```yaml
scope:
  engagement_id: SEC-TEST-2026-014
  environment: staging
  approved_by: application-owner
  valid_from: "2026-12-11T09:00:00+07:00"
  valid_until: "2026-12-11T17:00:00+07:00"

  allowed_targets:
    - "https://staging.example.test"
    - "https://api.staging.example.test"

  excluded_targets:
    - "https://payments.example.test"
    - "https://identity.example.test"

  allowed_test_categories:
    - authentication
    - authorization
    - input-validation

  prohibited_actions:
    - destructive-data-change
    - denial-of-service
    - persistence
```

Tên miền `.test`, mã engagement và thời gian trong ví dụ chỉ là dữ liệu giả. Trong cấu hình thực tế, dùng mục tiêu đã được chủ sở hữu hệ thống xác nhận. Nếu công cụ hỗ trợ redirect hoặc tự động khám phá liên kết, phải cấu hình để nó không tự mở rộng sang host ngoài allowlist. Không xem việc một host có thể truy cập được là bằng chứng rằng host đó nằm trong phạm vi.

### Quy tắc tham gia (Rules of Engagement)

Rules of Engagement ghi rõ cách tiến hành kiểm tra và giới hạn tác động. Tối thiểu cần nêu:

- Người phê duyệt, người vận hành, người liên hệ khi có sự cố và chủ sở hữu mục tiêu.
- Ngày giờ bắt đầu/kết thúc, múi giờ và cách gia hạn phạm vi.
- Loại kiểm tra được phép, mức độ tự động hóa và hành động bị cấm.
- Giới hạn tốc độ, concurrency, timeout, kích thước dữ liệu và số lần thử lại.
- Quy trình thông báo, điều kiện dừng và cách xác nhận dịch vụ đã ổn định.
- Quy tắc xử lý dữ liệu, lưu bằng chứng, báo cáo phát hiện và xóa dữ liệu tạm.

Nếu mục tiêu thay đổi, cửa sổ kiểm tra hết hạn hoặc người liên hệ không còn chịu trách nhiệm, cần tạm dừng và xác nhận lại trước khi tiếp tục.

## 3. Tạo tài khoản kiểm tra riêng và theo nguyên tắc ít quyền nhất

Tài khoản kiểm tra cần đại diện cho các vai trò nghiệp vụ cần đánh giá, đồng thời giới hạn hậu quả nếu credential bị lộ hoặc test chạy sai. Không dùng tài khoản cá nhân của nhân viên, tài khoản quản trị dùng chung hoặc credential production trong một lần chạy thông thường.

### Thiết kế danh tính theo vai trò

Tạo danh tính riêng cho từng mục đích và môi trường. Ví dụ một ứng dụng có thể cần:

| Tài khoản kiểm tra | Vai trò giả lập | Mục đích |
| --- | --- | --- |
| `sec-test-viewer` | Viewer | Xác minh quyền đọc và giới hạn truy cập |
| `sec-test-editor` | Editor | Xác minh các thao tác cập nhật được phép |
| `sec-test-admin` | Admin kiểm thử giới hạn | Kiểm tra các chức năng quản trị trong môi trường test |
| `sec-test-no-role` | Không có role nghiệp vụ | Xác minh hành vi từ chối mặc định |

Các tên trên là định danh minh họa. Mỗi tài khoản cần thuộc tenant hoặc dataset giả lập dành riêng cho kiểm thử. Tài khoản admin kiểm thử không nên có quyền quản trị hạ tầng, quản lý tài khoản thật hoặc truy cập dữ liệu ngoài phạm vi ứng dụng cần đánh giá.

### Ma trận quyền và kiểm tra

Trước khi chạy, lập ma trận quyền để biết hành động nào được kỳ vọng thành công hoặc bị từ chối:

| Vai trò | Xem dữ liệu của mình | Sửa dữ liệu của mình | Xem dữ liệu tenant khác | Quản lý người dùng |
| --- | --- | --- | --- | --- |
| Viewer | Cho phép | Từ chối | Từ chối | Từ chối |
| Editor | Cho phép | Cho phép | Từ chối | Từ chối |
| Admin kiểm thử | Cho phép | Cho phép | Theo phạm vi tenant thử nghiệm | Theo phạm vi tenant thử nghiệm |
| Không có role | Từ chối | Từ chối | Từ chối | Từ chối |

Ma trận phải phản ánh chính sách thực tế của sản phẩm. Nếu nghiệp vụ cho phép admin truy cập nhiều tenant, ghi rõ ranh giới quyền đó và dùng tenant giả lập. Một test phân quyền cần kiểm tra cả trường hợp được phép lẫn bị từ chối; chỉ kiểm tra rằng admin truy cập được không chứng minh các vai trò thấp hơn bị giới hạn đúng.

Đối với kiểm tra API, mỗi test nên xác định danh tính, tài nguyên giả lập, hành động và kết quả kỳ vọng. Dùng dữ liệu do test tạo ra, ví dụ hai tenant `tenant-a` và `tenant-b`, để xác minh một user của tenant A không thể đọc hoặc sửa tài nguyên riêng của tenant B. Không dùng ID hoặc dữ liệu khách hàng thật để thực hiện kiểm tra này.

### Vòng đời tài khoản

Quản lý tài khoản theo một vòng đời có thể kiểm toán:

1. Chủ sở hữu ứng dụng yêu cầu tài khoản, role, tenant và thời hạn sử dụng.
2. Người có thẩm quyền phê duyệt quyền tối thiểu cần thiết.
3. Tạo tài khoản trong đúng môi trường và gắn nhãn rõ là tài khoản kiểm thử.
4. Cấp credential qua secret manager hoặc cơ chế bảo mật của CI.
5. Xác minh quyền thực tế trước khi chạy suite.
6. Thu hồi session, token và quyền sau khi kết thúc hoặc khi hết hạn.
7. Lưu bằng chứng cấp/thu hồi quyền nhưng không lưu mật khẩu hoặc token.

Tài khoản dùng lâu dài cần có chủ sở hữu, lịch rà soát và cơ chế xoay vòng credential. Tài khoản tạm nên tự hết hạn hoặc được thu hồi bởi bước cleanup có giám sát. Không để test tự tạo nhiều tài khoản mà không có giới hạn hoặc không có bước dọn dẹp.

## 4. Quản lý secret và xác thực trong CI

Credential của test là secret. Không đặt mật khẩu, API token, private key, cookie hoặc session token trực tiếp trong file Markdown, YAML cấu hình được commit, command line, log hay tên artifact. Lưu secret trong secret manager của CI hoặc hệ thống quản lý bí mật được tổ chức phê duyệt.

Ví dụ cấu hình chỉ tham chiếu tên secret:

```yaml
test_identity:
  username: "${{ secrets.SEC_TEST_VIEWER_USERNAME }}"
  password: "${{ secrets.SEC_TEST_VIEWER_PASSWORD }}"
  tenant: "tenant-a-test"
```

Đây là cú pháp minh họa; cú pháp tham chiếu secret phụ thuộc nền tảng CI. Nếu công cụ không hỗ trợ thay thế biến an toàn, dùng cơ chế secret injection được tài liệu của nền tảng khuyến nghị. Không in giá trị biến ra log để kiểm tra.

Các nguyên tắc cần áp dụng:

- Cấp secret riêng theo repository, environment và pipeline cần sử dụng; tránh dùng chung credential giữa nhiều ứng dụng.
- Giới hạn quyền đọc secret cho đúng job và branch/environment được phép.
- Ưu tiên credential ngắn hạn hoặc token có thời gian sống ngắn; xoay vòng và thu hồi khi có nghi ngờ lộ lọt.
- Không truyền secret trong tham số dòng lệnh nếu hệ điều hành hoặc runner có thể ghi lại command line.
- Che hoặc loại bỏ credential khỏi report, exception, HTTP trace và artifact.
- Dùng xác thực đa yếu tố cho tài khoản tương tác khi phù hợp; với workload tự động, dùng cơ chế workload identity hoặc token ngắn hạn do nền tảng hỗ trợ.
- Kiểm tra quyền truy cập secret trước khi chạy và dừng nếu thiếu hoặc sai môi trường, thay vì fallback sang tài khoản cá nhân.

Khi test cần xác minh luồng MFA, dùng phương thức kiểm thử được chủ sở hữu ứng dụng phê duyệt, chẳng hạn tài khoản sandbox hoặc cơ chế xác minh giả lập. Không tắt MFA trên tài khoản thật chỉ để làm test tự động chạy thuận tiện.

## 5. Cấu hình bộ kiểm tra theo loại test

Mỗi loại kiểm tra cần cấu hình riêng vì đầu vào và mức tác động khác nhau:

| Loại kiểm tra | Đầu vào cần cố định | Giới hạn cần chú ý |
| --- | --- | --- |
| SAST | Repository, commit, rule set, phiên bản analyzer, exclusions đã review | Không bỏ qua thư mục hoặc rule quan trọng chỉ để giảm cảnh báo |
| SCA | Lockfile, manifest, nguồn advisory, phiên bản scanner | Ghi rõ dependency trực tiếp/gián tiếp và thời điểm cập nhật dữ liệu lỗ hổng |
| DAST | Base URL, allowlist, tài khoản test, phạm vi đường dẫn và loại kiểm tra | Giới hạn tốc độ, concurrency, request body và hành động thay đổi dữ liệu |
| API security test | OpenAPI/spec version, endpoint allowlist, role matrix, test dataset | Không gọi endpoint ngoài phạm vi hoặc thao tác trên dữ liệu thật |
| IaC/container scan | Commit, file cấu hình, image digest, policy/rule set | Phân biệt cảnh báo trong cấu hình với tài nguyên thực sự đã triển khai |
| Kiểm tra secret | Repository và commit, rule set, nơi lưu report | Không sao chép secret phát hiện được vào report hoặc ticket |

Ghi phiên bản công cụ và rule set vì chúng ảnh hưởng đến kết quả. Khi nâng phiên bản scanner hoặc thay đổi rule, chạy thử trên một tập đại diện, so sánh số phát hiện mới/mất đi và review thay đổi trước khi cập nhật pipeline chính.

### Ví dụ cấu hình kiểm tra DAST có giới hạn

```yaml
scanner:
  name: approved-web-check
  mode: non-destructive
  base_url: "https://staging.example.test"
  allowed_hosts:
    - "staging.example.test"
  excluded_paths:
    - "/logout"
    - "/admin/production-data"
  limits:
    requests_per_second: 2
    concurrency: 1
    timeout_seconds: 10
    max_retries: 1
  stop_conditions:
    - elevated_error_rate
    - service_health_degraded
    - scope_violation
```

Đây là ví dụ minh họa cấu trúc cấu hình, không phải giá trị phù hợp cho mọi hệ thống. Chủ sở hữu ứng dụng cần chọn giới hạn dựa trên năng lực staging và phê duyệt. Loại trừ đường dẫn trong ví dụ chỉ có ý nghĩa nếu công cụ thực sự hỗ trợ và xác minh quy tắc loại trừ; phải kiểm tra report hoặc log rằng các đường dẫn đó không bị gọi.

Không dùng cấu hình quét sâu, concurrency cao hoặc kiểm tra gây thay đổi dữ liệu như mặc định. Bắt đầu với chế độ ít tác động, quan sát sức khỏe dịch vụ, rồi chỉ mở rộng hành động khi có phê duyệt riêng và kế hoạch khôi phục.

## 6. Kiểm soát an toàn trong lúc thực thi

Ngay trước khi khởi chạy, pipeline hoặc người vận hành nên thực hiện preflight:

- Xác nhận engagement ID, người phê duyệt, cửa sổ thời gian và chủ sở hữu mục tiêu.
- Xác nhận URL/repository/image/commit nằm trong allowlist và không thuộc denylist.
- Kiểm tra tài khoản thuộc đúng môi trường, tenant và role; credential còn hạn và có thể thu hồi.
- Xác nhận secret được lấy từ kho bí mật, không xuất hiện trong log hoặc file cấu hình công khai.
- Kiểm tra phiên bản scanner, rule set, giới hạn tốc độ, concurrency, timeout và retry.
- Kiểm tra dữ liệu kiểm thử là dữ liệu giả lập hoặc đã được phê duyệt.
- Xác nhận kênh liên hệ và cách dừng job ngay khi có tác động ngoài dự kiến.

Trong lúc chạy, theo dõi tỷ lệ lỗi, độ trễ, CPU/RAM, số lượng request và trạng thái dịch vụ. Dừng kiểm tra nếu xuất hiện dấu hiệu suy giảm sức khỏe dịch vụ, truy cập vượt phạm vi, thay đổi dữ liệu ngoài dự kiến hoặc nghi ngờ credential bị lộ. Không tự động retry vô hạn khi endpoint lỗi; retry có thể làm tăng tải và che mất dấu hiệu sự cố.

Với kiểm tra có thể thay đổi dữ liệu, dùng tenant và bản ghi riêng, xác định trạng thái trước/sau, giới hạn số lượng thao tác và có phương án khôi phục. Những hành động có nguy cơ xóa dữ liệu, gây từ chối dịch vụ, thay đổi cấu hình thật hoặc tạo persistence cần được loại khỏi bộ kiểm tra thông thường và chỉ xem xét trong engagement riêng có phê duyệt cụ thể.

## 7. Tích hợp cấu hình vào CI/CD

Pipeline nên tách cấu hình không nhạy cảm khỏi secret. File cấu hình trong repository có thể chứa scope ID, tên môi trường, allowlist và ngưỡng giới hạn. Credential được nạp lúc chạy từ secret manager. Không đưa secret vào artifact hoặc cache.

Một luồng CI có thể tổ chức như sau:

```mermaid
flowchart TD
    A[Pull request hoặc lịch chạy] --> B[Đọc cấu hình đã review]
    B --> C[Preflight scope và thời hạn]
    C --> D[Kiểm tra secret và role]
    D --> E[Chạy bộ kiểm tra trong giới hạn]
    E --> F[Thu thập report và log đã làm sạch]
    F --> G[Thu hồi session và cleanup]
    G --> H[Tổng hợp phát hiện và bằng chứng]
    C -->|Không hợp lệ| X[Dừng job]
    D -->|Không hợp lệ| X
    E -->|Stop condition| X
```

Job cần fail closed: nếu không xác minh được scope, tài khoản hoặc môi trường, không tiếp tục bằng một cấu hình mặc định rộng hơn. Với môi trường nhạy cảm, yêu cầu approval gate trước khi job lấy secret hoặc bắt đầu kiểm tra. Mỗi lần chạy phải ghi cấu hình revision, commit, scanner version, scope ID và test run ID.

Ví dụ metadata cho lần chạy:

```yaml
security_test_run:
  run_id: "sec-run-8421"
  scope_revision: "scope-14"
  config_revision: "security-checks-v7"
  source_commit: "a1b2c3d4e5f6"
  scanner_version: "4.8.2"
  environment: "staging"
  identity_refs:
    - "sec-test-viewer"
    - "sec-test-editor"
  result_bundle: "reports/sec-run-8421/"
```

Metadata này chỉ lưu tên tham chiếu tài khoản và định danh, không lưu credential. Bằng chứng cần cho phép truy lại đúng cấu hình và quyền đã dùng mà không tiết lộ bí mật.

## 8. Thu thập bằng chứng và xử lý phát hiện

Một phát hiện bảo mật cần đủ thông tin để nhóm xác minh và xử lý. Báo cáo nên gồm:

- ID phát hiện, mức độ nghiêm trọng và trạng thái xác minh.
- Thành phần, endpoint hoặc file nằm trong phạm vi đã phê duyệt.
- Scanner/rule version và cấu hình revision.
- Test run ID, commit hoặc artifact digest và môi trường.
- Tài khoản/role tham gia dưới dạng tham chiếu không nhạy cảm.
- Bước tái hiện an toàn, dữ liệu giả lập và kết quả kỳ vọng/thực tế.
- Bằng chứng đã được làm sạch như log rút gọn, request ID, screenshot đã che dữ liệu hoặc report scanner.
- Người phụ trách, thời hạn xử lý và kết quả kiểm tra lại.

Không đưa mật khẩu, token, cookie, private key, dữ liệu cá nhân hoặc toàn bộ bản ghi nhạy cảm vào ticket. Nếu scanner phát hiện secret, chỉ ghi loại secret, vị trí, commit và trạng thái thu hồi; lưu bằng chứng nhạy cảm theo quy trình bảo mật riêng.

Phân biệt phát hiện thực, false positive, accepted risk và chưa xác minh. Không đóng finding chỉ vì scanner không phát hiện lại trong một lần chạy khác nếu cấu hình, rule set hoặc phạm vi đã thay đổi. Khi xác nhận bản sửa, dùng cùng scope và cấu hình tương đương hoặc ghi rõ khác biệt để kết quả có thể so sánh.

## 9. Dọn dẹp và thu hồi sau kiểm tra

Kết thúc suite cần có bước cleanup dù test pass hay fail:

1. Đăng xuất hoặc thu hồi session/token đã tạo.
2. Thu hồi hoặc vô hiệu hóa tài khoản tạm theo thời hạn đã định.
3. Xóa dữ liệu giả lập, file tạm, test tenant hoặc resource được tạo riêng; giữ lại dữ liệu cần thiết cho bằng chứng theo chính sách.
4. Dừng container, service hoặc runner tạm và giải phóng lock/tài nguyên.
5. Xác nhận môi trường trở về trạng thái ổn định và không còn job chạy nền.
6. Lưu kết quả cleanup, lỗi cleanup và người chịu trách nhiệm xử lý phần còn lại.

Cleanup nên được đặt trong cơ chế luôn chạy của pipeline (ví dụ bước `finally` hoặc điều kiện tương đương), nhưng vẫn cần một quy trình đối soát độc lập vì runner có thể bị hủy đột ngột. Với tài khoản và resource có thể tồn tại sau khi job mất kết nối, đặt TTL hoặc lịch thu hồi tự động.

## 10. Tiêu chí hoàn thành

Một lần kiểm tra bảo mật được chuẩn bị và vận hành có kiểm soát khi:

- Có scope cụ thể, allowlist, denylist, cửa sổ hiệu lực và phê duyệt của chủ sở hữu.
- Loại kiểm tra, scanner version, rule set và cấu hình giới hạn được ghi nhận.
- Tài khoản kiểm tra là tài khoản riêng, đúng role/tenant/môi trường và có thời hạn sử dụng.
- Secret được cấp qua cơ chế an toàn, không xuất hiện trong source, log hoặc report.
- Preflight xác nhận phạm vi, danh tính, credential và giới hạn trước khi chạy; khi không xác minh được thì job dừng.
- Có giới hạn tốc độ, concurrency, retry và điều kiện dừng phù hợp với môi trường.
- Report gắn với commit/artifact, config revision, scope ID và test run ID; bằng chứng đã được làm sạch.
- Session, credential tạm và dữ liệu kiểm thử được thu hồi/dọn dẹp, có kết quả xác nhận.

Hãy thử diễn tập một lần kiểm tra trên staging bằng dữ liệu giả lập: xác nhận mục tiêu được phép, đăng nhập bằng từng role, kiểm tra cả quyền được cấp và quyền bị từ chối, thu thập report rồi thu hồi tài khoản. Khi toàn bộ chuỗi có thể lặp lại và truy vết, nhóm mới có cơ sở mở rộng bộ kiểm tra sang các thành phần khác trong phạm vi được phê duyệt.
