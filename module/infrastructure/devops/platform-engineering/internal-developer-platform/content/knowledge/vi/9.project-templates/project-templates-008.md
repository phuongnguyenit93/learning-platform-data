# Quản lý nguồn tin cậy và quyền thực thi của template

Project template trong Internal Developer Platform (IDP) thường được xem là bộ khung giúp tạo repository và cấu hình ban đầu cho một dự án. Tuy nhiên, nhiều template còn chứa script khởi tạo, hook sau khi render, tham chiếu dependency, định nghĩa pipeline, cấu hình Infrastructure as Code hoặc bước gọi API để cấp tài nguyên. Vì vậy, template có thể tác động đến hệ thống và thực thi mã trong môi trường có quyền truy cập.

Đội platform engineering cần quản lý hai câu hỏi riêng biệt: **template đến từ đâu và có thể xác minh tính toàn vẹn hay không; lần chạy template được phép làm những gì, trong phạm vi nào và dưới danh tính nào**. Một nguồn đã được phê duyệt không có nghĩa mọi người đều được chạy template ở mọi môi trường. Ngược lại, người dùng có quyền tạo dự án cũng không thể biến một nguồn chưa được xác minh thành nguồn đáng tin cậy.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, project template là một năng lực nền tảng giúp lập trình viên tự tạo dịch vụ theo lộ trình chuẩn. Quản lý nguồn và quyền thực thi chặt chẽ giúp tổ chức cung cấp khả năng self-service mà vẫn kiểm soát được chuỗi cung ứng phần mềm, quyền truy cập và tác động của mã được sinh ra.

## Template là một phần của chuỗi cung ứng phần mềm

Template có thể chỉ chứa các tệp văn bản để sao chép, nhưng cũng có thể chứa thành phần thực thi. Ví dụ, một template dịch vụ web có thể:

- Tạo cấu trúc repository, mã nguồn mẫu và tệp cấu hình.
- Chạy script để thay tên dự án, sinh khóa hoặc cập nhật manifest.
- Tải dependency hoặc công cụ từ nguồn bên ngoài.
- Tạo repository và cấu hình branch protection qua API.
- Sinh workflow CI/CD có quyền đọc package, phát hành artifact hoặc triển khai.
- Gọi API để đăng ký dịch vụ, cấp namespace hoặc tạo tài nguyên cloud.

Do đó, cần xem xét cả hai giai đoạn có thể thực thi mã:

1. **Giai đoạn khởi tạo:** template engine đọc nguồn, thay biến, chạy hook hoặc gọi tích hợp để tạo dự án.
2. **Giai đoạn sau khởi tạo:** các script, workflow, dependency và cấu hình được sinh ra tiếp tục chạy trong máy của developer, CI runner hoặc môi trường triển khai.

Một template có thể được xác minh đúng nguồn nhưng vẫn chứa lỗ hổng hoặc hành vi không phù hợp. Ngược lại, một script đơn giản có vẻ vô hại vẫn có thể nguy hiểm nếu được chạy với quyền quản trị rộng. Kiểm soát phải bao gồm nguồn, nội dung, quyền chạy và đầu ra của template.

## Phân biệt độ tin cậy của nguồn và quyền thực thi

Độ tin cậy của nguồn trả lời câu hỏi: tổ chức có xác minh được ai phát hành template, nội dung có bị thay đổi và phiên bản đã qua quy trình xem xét hay không?

Quyền thực thi trả lời câu hỏi: ai được phép chạy template, template được dùng trong môi trường nào, có thể gọi những hệ thống nào và được cấp những quyền gì?

Hai chiều này độc lập:

| Nguồn template | Quyền thực thi | Cách xử lý |
|---|---|---|
| Đã xác minh và được phê duyệt | Quyền thấp, đúng phạm vi | Có thể cho phép chạy theo policy |
| Đã xác minh và được phê duyệt | Cần quyền cao hoặc tác động production | Yêu cầu phê duyệt bổ sung, danh tính giới hạn và audit |
| Chưa xác minh hoặc không rõ nguồn | Quyền thấp | Cách ly để kiểm tra; không đưa vào luồng self-service chính thức |
| Chưa xác minh hoặc không rõ nguồn | Quyền cao | Từ chối thực thi |

Một template nội bộ đã ký và có provenance tốt vẫn không nên tự động nhận quyền quản trị cloud. Một developer có quyền tạo repository cũng không nên được chạy bất kỳ template nào từ một URL tùy ý. Việc kiểm tra nguồn và việc cấp quyền phải được thực hiện ở phía nền tảng trước khi bắt đầu chạy.

## Xây dựng danh mục nguồn template được tin cậy

IDP nên có một danh mục template được quản lý, nơi mỗi template có chủ sở hữu, trạng thái phê duyệt, phiên bản và thông tin xác minh. Portal có thể cho phép khám phá template từ danh mục này, nhưng API và runner cũng phải kiểm tra cùng nguồn dữ liệu chuẩn.

Một bản ghi template nên mô tả tối thiểu:

| Thông tin | Ý nghĩa |
|---|---|
| Định danh và tên template | Tên ổn định để client tham chiếu |
| Chủ sở hữu | Nhóm chịu trách nhiệm nội dung và hỗ trợ |
| Repository nguồn | Nơi lưu mã nguồn template |
| Phiên bản phát hành | Phiên bản mà người dùng chọn |
| Commit hoặc digest bất biến | Xác định chính xác nội dung được chạy |
| Chữ ký và provenance | Bằng chứng về publisher và quá trình tạo artifact |
| Trạng thái phê duyệt | Draft, review, approved, deprecated hoặc revoked |
| Phạm vi hỗ trợ | Runtime, loại dự án và môi trường được hỗ trợ |
| Capability yêu cầu | Các hành động mà template cần thực hiện |
| Ngày xem xét gần nhất | Giúp phát hiện template đã lỗi thời |

### Chỉ định nguồn được phép

Tổ chức nên định nghĩa allowlist cho repository, registry hoặc namespace được phép cung cấp template. Ví dụ, template nội bộ có thể được phát hành từ repository do platform engineering quản lý. Template bên ngoài có thể được lấy từ upstream chính thức, sao chép vào mirror nội bộ, xem xét và phát hành lại theo quy trình của tổ chức.

Không nên cho phép người dùng nhập bất kỳ địa chỉ Git nào rồi chạy trực tiếp với quyền của nền tảng. Nguồn chưa biết có thể chứa script lấy cắp token, sửa workflow hoặc tạo tài nguyên ngoài ý muốn.

Với nguồn bên ngoài, quy trình thường gồm:

1. Xác định upstream và publisher có trách nhiệm.
2. Lấy một phiên bản cụ thể về khu vực cách ly hoặc mirror nội bộ.
3. Kiểm tra mã nguồn, script, dependency và các workflow được sinh ra.
4. Chạy kiểm thử template với dữ liệu đầu vào đại diện.
5. Xác minh chữ ký hoặc provenance nếu upstream cung cấp.
6. Ghi nhận kết quả review, phiên bản và digest nội dung được phê duyệt.
7. Phát hành vào danh mục template nội bộ.

Mirror nội bộ giúp tổ chức kiểm soát phiên bản và tính sẵn sàng. Nó không tự động chứng minh nội dung an toàn; bước review và xác minh vẫn cần thiết.

### Bảo vệ repository nguồn

Repository chứa template cần có cơ chế bảo vệ tương tự mã nguồn quan trọng:

- Chỉ nhóm sở hữu được quyền ghi.
- Branch phát hành được bảo vệ, yêu cầu review và kiểm tra bắt buộc.
- CODEOWNERS hoặc cơ chế tương đương chỉ định người duyệt các thay đổi nhạy cảm.
- Thay đổi script, hook, dependency và workflow cần được xem xét kỹ.
- Pipeline kiểm tra format, schema, test render, dependency và nội dung sinh ra.
- Tài khoản phát hành tách biệt với tài khoản phát triển thông thường.
- Lịch sử thay đổi và người phê duyệt được lưu lại.

Một template được dùng rộng rãi có thể ảnh hưởng đến nhiều repository mới. Vì vậy, thay đổi trong template cần được xem xét như thay đổi đối với một sản phẩm nền tảng, với chủ sở hữu và quy trình phát hành rõ ràng.

## Xác minh tính toàn vẹn, chữ ký và provenance

Khi chạy template, runner cần biết chính xác nội dung nào đã được phê duyệt. Chỉ ghi tên nhánh hoặc tag là chưa đủ nếu tham chiếu đó có thể được cập nhật hoặc di chuyển.

### Pin phiên bản bất biến

Nên phát hành template theo phiên bản rõ ràng và liên kết phiên bản với commit hoặc content digest cụ thể. Khi một lần chạy được yêu cầu, hệ thống phân giải phiên bản thành nội dung bất biến rồi lưu lại định danh đó.

Ví dụ:

~~~yaml
template:
  name: web-api
  version: 2.4.1
  source:
    repository: https://git.example.internal/platform/templates.git
    path: templates/web-api
    commit: 9c4d2a71f8b3e6d5a0c1b2e4f6a8d0c2e4f6a8d0
    digest: sha256:7f2a...e91c
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn. Trong hệ thống thực tế, commit và digest phải là giá trị được tính từ nội dung thật và được xác minh bởi runner. Không nên tự suy ra digest từ tên phiên bản.

Pin phiên bản giúp một lần chạy hôm nay và lần chạy sau dùng cùng nội dung. Nếu template được cập nhật, tổ chức phát hành phiên bản mới và giữ lại thông tin của phiên bản cũ để có thể truy vết hoặc tái tạo.

### Chữ ký xác nhận publisher

Chữ ký số giúp xác minh artifact được phát hành bởi danh tính hoặc khóa mà tổ chức tin cậy và nội dung chưa bị thay đổi sau khi ký. Hệ thống cần quản lý trust root, danh tính signer, thời hạn và quy trình thu hồi khóa.

Chỉ kiểm tra rằng “có chữ ký” là chưa đủ. Runner cần xác minh signer có nằm trong danh sách được phép phát hành template cho loại dự án đó hay không. Chữ ký từ một khóa không được tổ chức tin cậy không tạo ra trạng thái approved.

### Provenance mô tả quá trình tạo

Provenance ghi lại cách artifact được tạo ra, chẳng hạn repository và commit nguồn, pipeline builder, danh tính workflow, dependency và thời điểm phát hành. Attestation có thể liên kết các thông tin này với digest của artifact.

Các chuẩn như SLSA provenance hoặc cơ chế ký artifact có thể hỗ trợ việc xác minh chuỗi cung ứng. Tổ chức cần chọn mức bằng chứng phù hợp với rủi ro và năng lực vận hành. Dù dùng chuẩn nào, nguyên tắc vẫn là runner phải kiểm tra bằng chứng dựa trên chính sách tin cậy đã cấu hình.

Một lần chạy nên bị từ chối nếu digest không khớp, chữ ký không hợp lệ, signer không được phép hoặc provenance thiếu trường bắt buộc theo policy. Không nên tự động hạ mức kiểm tra khi hệ thống xác minh gặp lỗi.

## Quản lý phiên bản và trạng thái phê duyệt

Template cần có vòng đời rõ ràng để người dùng biết phiên bản nào được khuyến nghị và phiên bản nào đã ngừng hỗ trợ.

| Trạng thái | Ý nghĩa | Hành vi đề xuất |
|---|---|---|
| Draft | Đang phát triển, chưa sẵn sàng cho người dùng chung | Chỉ nhóm sở hữu hoặc môi trường thử nghiệm được truy cập |
| In review | Đang kiểm tra nội dung và bằng chứng | Chưa xuất hiện trong luồng self-service chính thức |
| Approved | Đã đáp ứng yêu cầu nguồn, nội dung và policy | Có thể được cấp quyền chạy theo phạm vi |
| Deprecated | Có phiên bản mới hoặc sắp ngừng hỗ trợ | Cảnh báo và hướng dẫn chuyển đổi |
| Revoked | Phát hiện rủi ro hoặc mất độ tin cậy | Chặn các lần chạy mới và kích hoạt quy trình xử lý |

Không nên sửa nội dung của một phiên bản đã phát hành mà vẫn giữ nguyên digest hoặc version. Thay đổi cần tạo artifact mới. Nếu một phiên bản bị thu hồi, danh mục phải truyền trạng thái đó đến API và runner để ngăn các client dùng cache cũ tiếp tục chạy.

## Thiết kế quyền thực thi theo nguyên tắc tối thiểu

Một mô hình quyền đầy đủ cần phân biệt vai trò của người phát hành, người sử dụng, người phê duyệt và hệ thống thực thi.

| Vai trò | Quyền điển hình | Giới hạn cần áp dụng |
|---|---|---|
| Developer | Khám phá và chạy template được phê duyệt | Chỉ trong nhóm, dự án và môi trường được phép |
| Template maintainer | Sửa mã nguồn và đề xuất phiên bản mới | Không tự phê duyệt bản phát hành của chính mình nếu policy yêu cầu tách nhiệm vụ |
| Template approver | Xem xét và phê duyệt phiên bản | Phê duyệt trong phạm vi được phân công |
| Platform operator | Quản lý danh mục, policy và runner | Thao tác quản trị có audit và phân tách nhiệm vụ |
| Execution service | Chạy template và gọi tích hợp được cấp | Danh tính riêng, quyền ngắn hạn và capability giới hạn |

Cần phân biệt ít nhất ba loại quyền:

- **Quyền sử dụng:** ai được chọn và chạy template đã được duyệt.
- **Quyền phát hành:** ai được thay đổi nguồn, tạo phiên bản và đưa template vào danh mục.
- **Quyền thực hiện hành động:** tiến trình nào được tạo repository, đăng ký catalog hoặc yêu cầu tài nguyên trong một phạm vi cụ thể.

Có quyền sử dụng template không đồng nghĩa với quyền phát hành template. Có quyền phát hành cũng không đồng nghĩa với quyền tự cấp thêm capability cho runner.

### RBAC kết hợp thuộc tính và phạm vi tài nguyên

RBAC có thể xác định vai trò như developer, maintainer, approver hoặc operator. Tuy nhiên, quyết định thực thi thường cần thêm ngữ cảnh:

- Template và phiên bản cụ thể.
- Nhóm sở hữu dịch vụ hoặc repository đích.
- Môi trường development, staging hay production.
- Loại tài nguyên và giới hạn quota.
- Danh tính caller và nguồn khởi tạo yêu cầu.
- Mức rủi ro và yêu cầu phê duyệt.

Policy engine có thể kết hợp role với các thuộc tính đó để quyết định cho phép, từ chối hoặc yêu cầu phê duyệt. Ví dụ, developer có thể tạo repository và preview environment trong nhóm của mình, nhưng không được cấp database production nếu chưa có approval và quyền phù hợp.

Quyết định phải được kiểm tra ở phía server và các API cấp phát đích. Việc portal ẩn một nút hoặc template khai báo một capability không thể thay thế authorization. Client có thể gọi API trực tiếp; do đó, mọi thao tác nhạy cảm đều cần được xác minh ở ranh giới thực thi.

## Tách quyền của người gọi và quyền của tiến trình thực thi

Một lỗi thiết kế phổ biến là chạy mọi template bằng một tài khoản nền tảng có quyền quản trị rộng. Khi đó, template hoặc người dùng có thể gián tiếp sử dụng toàn bộ quyền của tài khoản này. Đây là rủi ro confused deputy: một thành phần có quyền cao thực hiện hành động thay cho caller mà không giới hạn đúng ý định và phạm vi của caller.

Runner cần dùng danh tính máy riêng và quyền giới hạn theo lần chạy. Hệ thống phải xác định rõ:

1. Ai yêu cầu chạy template?
2. Template nào và phiên bản nào được chọn?
3. Những capability nào được policy cho phép?
4. Tài nguyên đích thuộc phạm vi nào?
5. Danh tính nào thực hiện từng thao tác?
6. Quyền đó tồn tại trong bao lâu và được thu hồi khi nào?

Không nên tự động gộp mọi quyền của người gọi và mọi quyền của runner thành một credential rộng. Thay vào đó, hệ thống cấp capability cụ thể cho từng bước, có thể gắn với repository, namespace, cloud project hoặc service ID đã xác định.

Template có thể khai báo capability cần dùng để giúp policy đánh giá. Nhưng khai báo này chỉ là yêu cầu; nó không phải quyền tự cấp. Nền tảng quyết định capability thực tế dựa trên danh tính, template, đích và policy.

## Cách ly môi trường chạy template

Nếu template có script hoặc hook, việc render có thể thực thi mã. Vì vậy, cần chạy trong môi trường cô lập, có thời hạn và giới hạn tài nguyên.

Các biện pháp thường dùng:

- Runner dùng container hoặc máy ảo tạm thời cho mỗi lần chạy.
- Chạy bằng user không đặc quyền, filesystem gốc chỉ đọc và workspace riêng.
- Giới hạn CPU, bộ nhớ, thời gian chạy và dung lượng đầu ra.
- Không mount thư mục host nhạy cảm, Docker socket, kubeconfig hoặc credential quản trị.
- Hạn chế network egress theo allowlist, chặn metadata endpoint và các mạng nội bộ không cần thiết.
- Không chia sẻ filesystem, process hoặc cache chứa bí mật giữa các lần chạy.
- Xóa workspace và thu hồi credential sau khi hoàn tất.
- Ghi nhận phiên bản runner và cấu hình sandbox để có thể điều tra.

Nếu template chỉ cần thay biến và sinh tệp, hãy ưu tiên chế độ render không chạy script tùy ý. Nếu cần hook hoặc plugin, chúng phải được khai báo, review và chạy trong sandbox với capability riêng. Không nên chạy hook bằng tài khoản developer đang đăng nhập hoặc bằng quyền quản trị của control plane.

Sandbox không loại bỏ mọi rủi ro. Cần cập nhật runtime, giới hạn bề mặt hệ thống, giám sát hành vi và có quy trình ứng phó khi phát hiện vượt quyền hoặc khai thác lỗ hổng.

## Bảo vệ secrets và danh tính khi thực thi

Template không nên chứa mật khẩu, token, private key hoặc credential dài hạn. Giá trị bí mật cũng không nên được đưa vào tham số render nếu nó có thể xuất hiện trong repository, file sinh ra, log hoặc output của hook.

Một mô hình an toàn hơn:

- Template chỉ chứa tham chiếu đến secret hoặc yêu cầu danh tính.
- Runner không nhận secret nếu giai đoạn render không cần chúng.
- Tích hợp cấp credential ngắn hạn cho đúng bước cần thao tác.
- Dùng workload identity hoặc federation khi có thể, thay vì lưu token lâu dài.
- Scope credential theo repository, project, namespace hoặc tài nguyên cụ thể.
- Che thông tin nhạy cảm trong log và thông báo lỗi.
- Không ghi secret vào file được sinh ra hoặc artifact của template.
- Thu hồi credential sau khi thao tác hoàn tất và xoay vòng nếu có dấu hiệu lộ lọt.

Ví dụ, bước tạo repository có thể dùng bot identity chỉ được tạo repository trong một organization nhất định. Bước cấp namespace có thể dùng một controller riêng chỉ được thao tác trong cluster và namespace được cho phép. Hai bước không cần dùng chung một credential quản trị.

## Tách khởi tạo dự án khỏi cấp phát và triển khai

Tạo mã nguồn ban đầu, tạo repository, cấp hạ tầng và triển khai ứng dụng có mức rủi ro khác nhau. Nên tách chúng thành các giai đoạn với quyền riêng:

| Giai đoạn | Công việc | Quyền phù hợp |
|---|---|---|
| Resolve template | Lấy và xác minh artifact đã phê duyệt | Đọc registry và kiểm tra chữ ký/provenance |
| Render | Sinh tệp và cấu trúc dự án | Sandbox, không có cloud secret |
| Create repository | Tạo repository và thiết lập metadata | Bot identity giới hạn trong organization và repository đích |
| Register catalog | Ghi owner, system và liên kết | Quyền ghi đúng bản ghi hoặc namespace catalog |
| Provision resources | Yêu cầu database, namespace hoặc dịch vụ cloud | Controller có capability giới hạn theo loại tài nguyên và môi trường |
| Deploy | Build và triển khai workload | Workload identity riêng cho pipeline và môi trường |
| Production release | Đưa thay đổi vào production | Approval và policy bổ sung theo mức rủi ro |

Cách phân chia này hạn chế việc một script sinh mã có thể đồng thời truy cập secrets production và thay đổi hạ tầng. Pipeline được sinh ra cũng phải được kiểm tra, vì nó có thể chạy lại nhiều lần sau khi dự án đã được tạo.

## Kiểm tra đầu vào và đầu ra của template

Các tham số người dùng nhập vào là dữ liệu không đáng tin cậy. Một tên repository, đường dẫn, package hoặc giá trị cấu hình có thể chứa ký tự gây lỗi hoặc làm thay đổi hành vi của script nếu được nối trực tiếp vào câu lệnh.

Nên:

- Xác định kiểu, độ dài, enum và phạm vi hợp lệ cho từng trường.
- Chuẩn hóa tên theo quy tắc đã công bố.
- Chặn path traversal và đường dẫn thoát khỏi workspace.
- Escape dữ liệu theo đúng ngữ cảnh khi sinh YAML, JSON, shell hoặc workflow.
- Tránh ghép chuỗi đầu vào thành lệnh shell; dùng API hoặc tham số lệnh có cấu trúc.
- Kiểm tra URL, dependency source và image registry theo allowlist.
- Không cho phép input ghi đè trường owner, policy hoặc permission do hệ thống quản lý.

Sau khi render, nền tảng nên kiểm tra nội dung được sinh ra trước khi công bố hoặc kích hoạt:

- Workflow CI/CD có quyền gì và có chạy từ pull request không?
- Script có tải mã từ nguồn chưa được phê duyệt không?
- IaC có tạo tài nguyên ngoài phạm vi không?
- Dependency có phiên bản được pin và nguồn có thể xác minh không?
- Có secret, token hoặc private key bị ghi vào tệp không?
- Container image có nguồn và cấu hình phù hợp không?
- Các policy bắt buộc về branch protection, review, scan và telemetry có được áp dụng không?

Có thể kết hợp secret scanning, dependency scanning, static analysis và policy-as-code. Kết quả kiểm tra cần được liên kết với template version và lần chạy tương ứng.

## Kiểm soát workflow được sinh ra

Một template có thể sinh workflow sẽ chạy sau này trong CI/CD. Khi đó, rủi ro không kết thúc ở lần render. Workflow có thể được kích hoạt bởi pull request, push, tag hoặc lịch định kỳ, và có thể nhận credential từ CI runner.

Các kiểm soát nên có:

- Review các thay đổi đối với workflow và pipeline trước khi merge.
- Áp dụng branch protection và required checks cho repository mới.
- Dùng quyền mặc định tối thiểu cho workflow token.
- Tách job kiểm tra mã không tin cậy khỏi job phát hành có secrets.
- Chỉ cấp quyền deploy khi branch, environment và approval đáp ứng policy.
- Dùng artifact bất biến, digest và provenance để liên kết build với triển khai.
- Kiểm tra lại policy ở bước deploy, kể cả khi template đã được phê duyệt.

Template được duyệt không thể đảm bảo mọi thay đổi sau này trong repository đều an toàn. Sau khi dự án được tạo, nhóm sở hữu cần tiếp tục quản lý mã nguồn và workflow theo chính sách tổ chức.

## Ví dụ: luồng chạy template web API có kiểm soát

Giả sử một developer muốn tạo dịch vụ web API từ template đã được phê duyệt. Luồng có thể diễn ra như sau:

1. Developer chọn template và phiên bản trong service catalog.
2. API xác thực danh tính, kiểm tra quyền sử dụng template và phạm vi nhóm.
3. Resolver lấy artifact theo commit và digest bất biến.
4. Verifier kiểm tra chữ ký, signer, provenance và trạng thái phê duyệt.
5. Policy engine đánh giá capability yêu cầu, môi trường và loại tài nguyên.
6. Runner khởi tạo sandbox tạm thời, render dự án và không nhận secret production.
7. Bộ kiểm tra quét đầu ra, workflow, dependency và cấu hình theo policy.
8. Repository được tạo bằng bot identity giới hạn; branch protection và required checks được áp dụng.
9. Catalog đăng ký owner, template version, repository và system liên quan.
10. Khi pipeline cần cấp tài nguyên hoặc triển khai, workload identity riêng được cấp theo môi trường và policy; production có thể cần phê duyệt.
11. Hệ thống ghi audit event cho yêu cầu, artifact, quyết định policy, capability và kết quả.

Sơ đồ khái niệm:

~~~mermaid
flowchart TD
    Dev["Developer"]
    Catalog["Template catalog"]
    API["Self-service API"]
    Auth["Identity và authorization"]
    Resolve["Resolve immutable version"]
    Verify["Verify digest, signature, provenance"]
    Policy["Policy decision"]
    Runner["Ephemeral sandbox runner"]
    Scan["Validate generated output"]
    Repo["Create repository"]
    Register["Register service catalog"]
    Deploy["CI/CD với workload identity"]
    Audit["Audit và telemetry"]

    Dev --> Catalog
    Catalog --> API
    API --> Auth
    Auth --> Resolve
    Resolve --> Verify
    Verify --> Policy
    Policy --> Runner
    Runner --> Scan
    Scan --> Repo
    Repo --> Register
    Register --> Deploy
    API --> Audit
    Verify --> Audit
    Policy --> Audit
    Runner --> Audit
    Deploy --> Audit
~~~

Nếu chữ ký sai, digest không khớp hoặc template bị thu hồi, luồng phải dừng trước khi chạy script. Nếu template yêu cầu capability vượt phạm vi, policy engine từ chối hoặc yêu cầu approval. Nếu output không đạt kiểm tra, repository không được công bố như một dự án sẵn sàng.

## Manifest mô tả nguồn và capability

Một manifest có thể giúp catalog và policy engine hiểu nguồn, phiên bản và nhu cầu thực thi của template. Ví dụ minh họa:

~~~yaml
apiVersion: platform.example/v1
kind: ProjectTemplate
metadata:
  name: web-api
  owner: platform-engineering
  version: 2.4.1
source:
  repository: https://git.example.internal/platform/templates
  path: templates/web-api
  commit: 9c4d2a71f8b3e6d5a0c1b2e4f6a8d0c2e4f6a8d0
  digest: sha256:7f2a...e91c
  signature:
    required: true
    trustedPublisher: platform-template-release
  provenance:
    required: true
execution:
  mode: isolated
  network:
    allow:
      - git.example.internal
      - registry.example.internal
  capabilities:
    requested:
      - repository.create
      - catalog.register
  secrets:
    availableDuringRender: false
targets:
  environments:
    - development
    - staging
  production:
    approvalRequired: true
~~~

Schema, tên trường và capability trong ví dụ chỉ mang tính minh họa. Một hệ thống thực tế cần định nghĩa schema chặt chẽ, quy tắc xác minh signer, digest, provenance, danh sách network được phép và cách ánh xạ capability sang quyền thực tế. Trường requested chỉ mô tả nhu cầu của template; policy engine vẫn phải quyết định có cấp hay không.

## Audit và khả năng truy vết

Khi template có thể tạo repository hoặc yêu cầu tài nguyên, tổ chức cần biết ai đã chạy gì, dựa trên phiên bản nào và quyền nào đã được sử dụng.

Một audit record nên liên kết:

- Caller và nhóm sở hữu.
- Template ID, version, commit và digest.
- Signer, provenance và kết quả xác minh.
- Run ID, thời điểm bắt đầu và kết thúc.
- Capability được yêu cầu và capability được cấp.
- Policy decision, người phê duyệt và lý do ngoại lệ nếu có.
- Repository, service, environment hoặc resource được tạo.
- Kết quả kiểm tra đầu ra và trạng thái lần chạy.
- Danh tính máy đã thực hiện từng thao tác quan trọng.

Không ghi token, secret hoặc nội dung nhạy cảm vào audit log. Log cần có quyền truy cập và thời hạn lưu giữ phù hợp. Liên kết run ID với service catalog và deployment giúp điều tra tác động khi một phiên bản template bị phát hiện có vấn đề.

## Thu hồi template và ứng phó khi nguồn bị xâm phạm

Một template từng được phê duyệt có thể trở nên không đáng tin cậy nếu tài khoản maintainer bị xâm phạm, dependency có lỗ hổng nghiêm trọng hoặc phát hiện script có hành vi độc hại. Tổ chức cần quy trình thu hồi có thể thực hiện nhanh.

Các bước ứng phó thường gồm:

1. Đánh dấu phiên bản bị ảnh hưởng là revoked trong danh mục.
2. Chặn runner và API chấp nhận các lần chạy mới của phiên bản đó.
3. Nếu cần, vô hiệu hóa signer hoặc khóa phát hành liên quan.
4. Xác định những lần chạy, repository và workflow đã được tạo từ phiên bản bị ảnh hưởng.
5. Đánh giá khả năng lộ credential, thay đổi tài nguyên và tác động đến hệ thống.
6. Thu hồi hoặc xoay vòng credential có nguy cơ bị lộ.
7. Kiểm tra workflow và artifact được sinh ra; áp dụng biện pháp khắc phục theo phạm vi tác động.
8. Phát hành phiên bản đã sửa, cung cấp hướng dẫn nâng cấp và lưu hồ sơ sự cố.

Không nên tự động xóa tất cả repository hoặc tài nguyên được tạo bởi một template chỉ vì phiên bản đó bị thu hồi. Cần đánh giá tác động và phối hợp với chủ sở hữu dịch vụ trước khi thực hiện thay đổi có thể làm mất dữ liệu hoặc gián đoạn hệ thống.

## Đo lường hiệu quả kiểm soát

Các kiểm soát bảo mật cần được đánh giá cùng với trải nghiệm self-service. Một quy trình an toàn nhưng luôn yêu cầu hỗ trợ thủ công có thể chưa đáp ứng mục tiêu của IDP; một quy trình nhanh nhưng không xác minh nguồn cũng không phải kết quả tốt.

Một số chỉ số hữu ích:

| Góc nhìn | Chỉ số |
|---|---|
| Nguồn tin cậy | Tỷ lệ lần chạy dùng phiên bản đã xác minh digest, signature và provenance |
| Quản lý phiên bản | Số template hết hỗ trợ, thời gian từ phát hiện lỗ hổng đến thu hồi hoặc phát hành bản sửa |
| Quyền thực thi | Số lần bị từ chối do vượt capability, số lần cần approval và số lần chạy với quyền nâng cao |
| Sandbox | Tỷ lệ lần chạy bị dừng do vượt quota, timeout hoặc vi phạm chính sách |
| Đầu ra | Tỷ lệ repository sinh ra vượt qua kiểm tra workflow, secret, dependency và policy |
| Vận hành | Tỷ lệ lần chạy thành công, thời gian tạo dự án và thời gian xử lý lỗi |
| Truy vết | Tỷ lệ lần chạy có đủ caller, template digest, policy decision và target resource trong audit |

Cần phân tích nguyên nhân của các lần bị từ chối. Nếu nhiều template yêu cầu cùng một capability hợp lệ nhưng policy không hỗ trợ, đội nền tảng có thể thiết kế capability chuẩn. Nếu một template liên tục cần quyền quá rộng, cần xem lại cách thiết kế thay vì chỉ tăng quyền cho nó.

## Những sai lầm thường gặp

- **Tin tưởng tên repository hoặc tag:** tên dễ giả mạo hoặc tham chiếu có thể thay đổi; cần xác minh danh tính, commit và digest.
- **Cho phép nguồn tùy ý:** người dùng có thể vô tình chạy template lấy từ repository chưa được xem xét.
- **Coi chữ ký là bằng chứng an toàn tuyệt đối:** chữ ký xác minh nguồn phát hành và tính toàn vẹn, không thay thế review nội dung và kiểm tra hành vi.
- **Dùng một tài khoản quản trị cho mọi lần chạy:** một template lỗi hoặc độc hại có thể gây tác động trên diện rộng.
- **Đưa secrets vào lúc render:** hook có thể đọc và ghi chúng vào output hoặc log.
- **Chỉ sandbox bước tạo repository:** workflow được sinh ra có thể tiếp tục chạy với quyền cao sau đó.
- **Cho template tự cấp capability:** mã nguồn không được tự quyết định quyền mà runner sẽ nhận.
- **Chỉ kiểm tra portal:** API và runner vẫn có thể bị gọi trực tiếp; policy phải được thực thi ở server.
- **Không có quy trình thu hồi:** phiên bản bị xâm phạm có thể tiếp tục được sử dụng từ cache hoặc client cũ.
- **Đánh đồng template approved với mọi lần chạy được phép:** quyền còn phụ thuộc caller, target, environment và rủi ro.

## Checklist trước khi công bố template

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Ownership | Có nhóm chịu trách nhiệm và kênh hỗ trợ rõ ràng không? |
| Source | Repository và publisher có nằm trong nguồn được phép không? |
| Integrity | Phiên bản được pin bằng commit hoặc digest bất biến không? |
| Provenance | Có bằng chứng về quá trình phát hành và signer đáng tin cậy không? |
| Review | Script, hook, dependency, workflow và IaC đã được xem xét chưa? |
| Capability | Template chỉ yêu cầu quyền cần thiết và có policy ánh xạ rõ không? |
| Sandbox | Render có chạy trong môi trường cô lập và giới hạn tài nguyên không? |
| Secrets | Giai đoạn render không nhận secrets không cần thiết chứ? |
| Output | Tệp sinh ra, pipeline và dependency đã được kiểm tra chưa? |
| Approval | Hành động nhạy cảm và production có cơ chế phê duyệt phù hợp không? |
| Audit | Có thể truy vết caller, template digest, policy decision và tài nguyên đích không? |
| Lifecycle | Có versioning, deprecation, revocation và quy trình ứng phó không? |

## Kết luận

Quản lý nguồn tin cậy và quyền thực thi là nền tảng để project template trở thành năng lực self-service an toàn. Tổ chức cần xác minh nguồn, tính toàn vẹn, chữ ký, provenance và phiên bản; đồng thời quyết định riêng ai được chạy template, chạy ở đâu và tiến trình thực thi được phép làm gì.

Một thiết kế tốt sử dụng danh mục nguồn đã phê duyệt, pin artifact bất biến, review và kiểm tra đầu ra, chạy hook trong sandbox, cấp capability tối thiểu, bảo vệ secrets và tách quyền khởi tạo khỏi quyền cấp phát hoặc triển khai. Khi có audit, versioning và quy trình thu hồi, đội platform engineering có thể duy trì lộ trình tạo dự án đáng tin cậy mà vẫn cho phép lập trình viên tự phục vụ theo nhu cầu.

