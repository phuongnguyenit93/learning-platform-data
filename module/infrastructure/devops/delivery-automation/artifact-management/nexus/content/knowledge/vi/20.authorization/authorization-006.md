# Kiểm tra phạm vi content selector theo giao thức sử dụng

## 1. Vì sao phải kiểm tra selector theo từng giao thức?

Content Selector trong Sonatype Nexus Repository giúp giới hạn quyền truy cập vào một phần nội dung trong repository, thường theo path hoặc namespace. Quản trị viên có thể cấp quyền cho team chỉ trên namespace của họ, ví dụ nhóm Payments chỉ publish artifact dưới Maven groupId riêng hoặc chỉ push image vào Docker namespace của team.

Tuy nhiên, selector không hoạt động giống nhau với mọi format. Một số format có thuộc tính chuyên biệt như Maven groupId/artifactId/version; nhiều format chỉ hỗ trợ lọc cơ bản theo format và path; một số giao thức gửi request upload đến repository root nên path selector không thể giới hạn thao tác ghi. Docker còn có API path đặc biệt và khác biệt giữa Docker CLI với Nexus REST API.

Bài học thuộc chương **Phân quyền** trong module vận hành Sonatype Nexus Repository. Mục tiêu là đọc đúng khả năng selector theo format/giao thức, thiết kế privilege phù hợp và kiểm thử bằng chính client sẽ sử dụng.

Sau bài này, bạn có thể:

1. Hiểu chuỗi Content Selector → Repository Content Selector privilege → Role → Group/User.
2. Phân biệt enhanced support với basic path/format support.
3. Viết selector theo path/namespace và thuộc tính format.
4. Xử lý các trường hợp riêng của Docker, PyPI và APT.
5. Kiểm tra quyền read, browse, add, edit và delete.
6. Hiểu tác động của group, privilege khác và quyền kế thừa.
7. Preview selector, kiểm thử positive/negative cases và xử lý lỗi.

> **Nguyên tắc:** Content Selector chỉ là điều kiện chọn nội dung cho một privilege. Nó không phải deny rule và không tự thu hồi quyền đã được cấp từ privilege khác. Hãy kiểm tra toàn bộ role/privilege hiệu lực trước khi kết luận một artifact đã được cô lập.

## 2. Mô hình áp dụng selector

Một selector xác định nội dung khớp biểu thức tìm kiếm. Quản trị viên tạo **Repository Content Selector privilege**, chọn selector, phạm vi repository và action. Privilege được gán vào role; role được gán cho user hoặc group.

~~~mermaid
flowchart TD
  S["Content Selector<br/>Search Expression"] --> P["Repository Content Selector privilege<br/>Repository + Actions"]
  P --> R["Role"]
  R --> G["User group / User"]
  G --> Q["Request tới repository"]
  Q --> M{"Selector khớp và action được cấp?"}
  M -->|Có| A["Cho phép theo privilege"]
  M -->|Không| D["Privilege này không cấp quyền"]
  X["Các privilege khác của user"] --> Q
~~~

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Content Selector | Chọn nội dung theo điều kiện | Path bắt đầu bằng /com/acme/payments/ |
| Repository Content Selector privilege | Gắn selector với repository và action | Read hoặc add/edit cho Maven hosted |
| Role | Gom privilege theo nhiệm vụ | payments-publisher |
| Group/User | Nhận role | Nhóm LDAP hoặc CI service account |
| Repository View privilege | Quyền trên toàn repository/format | Read toàn bộ maven-releases |

Selector chỉ tác động tới privilege được cấu hình với selector. Nếu user có privilege rộng hơn như read toàn repository hoặc wildcard, quyền rộng vẫn có hiệu lực.

## 3. Kiểm tra mức hỗ trợ của format

Tài liệu Sonatype phân Content Selector support thành hai loại:

- **Enhanced support:** ngoài format và path, selector có thể dùng thuộc tính chuyên biệt của format.
- **Basic support:** chỉ lọc theo format và path.

### 3.1. Enhanced support

Các format có enhanced support theo tài liệu hiện hành:

| Format | Thuộc tính ví dụ |
|---|---|
| Terraform | terraform.namespace, terraform.name, terraform.provider |
| Maven | maven.groupId, maven.artifactId, maven.version |
| NuGet | nuget.id, nuget.version |
| Swift | swift.scope, swift.name, swift.version |

Ví dụ Maven theo groupId:

~~~text
format == "maven2" and maven.groupId == "com.acme.payments"
~~~

Giới hạn sâu hơn theo artifactId:

~~~text
format == "maven2"
  and maven.groupId == "com.acme.payments"
  and maven.artifactId == "invoice-service"
~~~

Tên thuộc tính và kiểu so khớp phải theo tài liệu selector trên version đang chạy. Không tự bịa thuộc tính semantic cho format chỉ có basic support.

### 3.2. Basic support

Các format được tài liệu liệt kê ở nhóm basic gồm Cargo, Helm, Docker, npm, Raw, Go, Composer, RubyGems, Conan, Conda, CocoaPods, R/CRAN, Hugging Face, Git LFS, p2, Pub và Yum.

Với các format này, thiết kế selector dựa vào format và path. Ví dụ Raw:

~~~text
format == "raw" and path =^ "/teams/payments/"
~~~

Ví dụ npm:

~~~text
format == "npm" and path =^ "/@acme/payments/"
~~~

Path phải bắt đầu bằng dấu slash. Cấu trúc path thực tế do format/client tạo ra; preview trong Nexus trước khi gán privilege.

### 3.3. Giới hạn upload đặc biệt

| Format | Cách client upload | Tác động |
|---|---|---|
| PyPI | POST tới repository root | Path selector không thể giới hạn upload theo package path |
| APT | POST tới path / | Selector path khác không áp dụng cho upload; chỉ có thể cấp quyền ghi toàn repo hoặc không cấp |
| Docker | Registry API có nhiều path và manifest/blob routes | Cần selector riêng cho login, pull, push; REST API khác CLI |
| Format khác | Theo protocol cụ thể | Kiểm tra request thực tế và tài liệu format |

Đây là giới hạn giao thức, không phải lỗi cú pháp selector. Nếu cần cô lập publisher PyPI hoặc APT theo project, hãy dùng repository riêng cho từng phạm vi hoặc cơ chế publish tách biệt được hỗ trợ; không dựa vào path selector mà protocol không gửi.

## 4. Thuộc tính và cú pháp CSEL

Content Selector dùng biểu thức CSEL. Những thuộc tính cơ bản thường dùng:

| Attribute | Ý nghĩa |
|---|---|
| format | Format của nội dung, ví dụ maven2, npm, raw, docker |
| path | Repository content path, phải có leading slash |

Enhanced formats có thể cung cấp thuộc tính chuyên biệt như Maven, Terraform, NuGet và Swift.

### 4.1. Các toán tử

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| == | Bằng chính xác | format == "raw" |
| != | Khác | path != "/test.jar" |
| =^ | Bắt đầu bằng | path =^ "/com/acme/" |
| and | Tất cả điều kiện đúng | format == "maven2" and path =^ "/com/acme/" |
| or | Một trong các điều kiện đúng | format == "npm" or format == "raw" |
| ( ... ) | Gom nhóm biểu thức | format == "raw" and (path =^ "/a/" or path =^ "/b/") |
| =~ | So khớp Java regular expression | path =~ "^/com/acme/.*" |

Với triển khai HA, tài liệu hiện liệt kê các toán tử hỗ trợ gồm ==, !=, =^, and, or, dấu ngoặc và =~; một số cú pháp escape dashes không được hỗ trợ. Dùng cú pháp đơn giản, có thể kiểm thử và phù hợp version/architecture đang chạy.

### 4.2. Ưu tiên prefix thay regex

Nếu yêu cầu chỉ là “path bắt đầu bằng”, hãy dùng =^:

~~~text
format == "maven2" and path =^ "/com/acme/payments/"
~~~

Không cần regex tương đương:

~~~text
format == "maven2" and path =~ "^/com/acme/payments/.*"
~~~

Sonatype khuyến nghị tránh =~ khi có thể dùng == hoặc =^; regex có thể chậm hơn, đặc biệt khi pattern phức tạp. Tránh nested quantifiers, lookahead/lookbehind nhiều lớp, unbounded repetition và alternation khó kiểm soát. Nếu bắt buộc dùng regex, giữ biểu thức ngắn, anchored và test bằng preview.

### 4.3. Ranh giới path phải rõ

Selector:

~~~text
path =^ "/team-a/"
~~~

khớp path nằm dưới namespace /team-a/. Dùng dấu slash cuối để tránh vô tình khớp namespace gần giống như /team-alpha/ nếu chỉ kiểm tra /team-a. Cần xem path do format tạo ra; không lấy browser URL tùy ý rồi giả định đó chính là selector path.

## 5. Tạo selector và privilege

Tên menu tùy UI:

- **Nexus One UI:** Settings → Content Selectors.
- **Classic UI:** Settings → Repository → Content Selectors.

Quy trình:

1. Mở Content Selectors và chọn Create selector.
2. Đặt tên theo team/format/scope.
3. Viết Search Expression.
4. Chọn Preview Repository phù hợp.
5. Preview và filter artifact cụ thể; kết quả preview chỉ hiển thị tối đa 10 mục.
6. Kiểm tra cả asset được phép và asset ngoài scope.
7. Save selector.
8. Vào Settings → Security → Privileges, chọn Create Privilege.
9. Chọn **Repository Content Selector**.
10. Chọn selector, repository scope và Actions.
11. Save privilege.
12. Gán privilege vào role, sau đó gán role cho user/group.

### 5.1. Chọn action đúng mục tiêu

| Action | Ý nghĩa sử dụng |
|---|---|
| browse | Xem cấu trúc/thông tin trong Browse UI; không đồng nghĩa download |
| read | Truy cập/đọc và download content |
| add | Thêm nội dung mới, thường phục vụ publish |
| edit | Sửa/cập nhật nội dung đã có theo format |
| delete | Xóa nội dung |
| create / update | Có mặt trong các loại privilege/API phù hợp; kiểm tra action hỗ trợ trên loại privilege cụ thể |

Không cấp delete hoặc wildcard chỉ để pipeline upload được file. Với publisher, thường bắt đầu bằng add,edit trên namespace team; chỉ bổ sung action sau khi xác định client thực sự cần.

### 5.2. Ví dụ: Maven publisher cho Payments

Yêu cầu: Team Payments được publish artifact dưới com.acme.payments, không publish namespace khác và cần đọc artifact để kiểm tra release.

Selector:

~~~text
format == "maven2" and maven.groupId == "com.acme.payments"
~~~

Privilege:

~~~text
Type: Repository Content Selector
Selector: maven-payments
Repository: maven-releases
Actions: add,edit,read
~~~

Gán privilege vào role payments-publisher; gán role cho CI service account và developer được phép. Nếu team cần Browse UI, cân nhắc browse và quyền parent directory phù hợp.

Đây là ví dụ cấu hình; preview GAV thực tế và kiểm thử Maven deploy/download trên Nexus instance.

### 5.3. Ví dụ: Raw download cho team

Selector:

~~~text
format == "raw" and path =^ "/teams/payments/"
~~~

Privilege đọc:

~~~text
Type: Repository Content Selector
Selector: raw-payments
Repository: raw-releases
Actions: read
~~~

Nếu cần Browse UI, bổ sung browse khi phù hợp và kiểm tra thư mục cha. Nếu cần publish, tạo privilege ghi riêng với add,edit; không cấp write từ privilege read.

## 6. Docker: xét các path của Registry API

Docker có cấu trúc khác nhiều format. Content Selector khớp repository content path. Với Docker CLI, path thực tế thường gồm /v2/, namespace/image, manifest/tag hoặc blob route. Qua Nexus REST API, matching có thể dựa vào component name. Vì vậy selector Docker cần thiết kế và kiểm thử riêng cho CLI lẫn REST API.

### 6.1. Docker login

Docker login cần truy cập path /v2/. Selector:

~~~text
format == "docker" and path == "/v2/"
~~~

Tạo Repository Content Selector privilege với action read, gán vào role Docker client. Login có thể cần kết hợp privilege khác theo cách triển khai và realm.

### 6.2. Docker pull theo team

Giả sử image namespace là team-a. Selector pull:

~~~text
format == "docker" and path =^ "/v2/team-a/"
~~~

Tạo privilege với action read. Quyền này cho phép pull nội dung trong namespace được chọn. Nếu namespace thực tế khác, thay prefix theo path thật.

Với một số image đơn giản thuộc library, selector có thể cần dạng:

~~~text
format == "docker" and path =^ "/v2/library/hello-world/"
~~~

Kiểm tra bằng Docker pull thực tế. Pull theo digest có thể không khớp pattern path đã chọn và trả unauthorized; test tag và digest nếu pipeline sử dụng cả hai.

### 6.3. Docker push theo team

Push dùng path namespace nhưng cần action ghi. Ví dụ:

~~~text
format == "docker" and path =^ "/v2/team-a/"
~~~

Tạo Repository Content Selector privilege với actions add,edit. Nếu kết hợp cùng selector pull, có thể cấu hình actions read,add,edit; nếu tách vai trò, tạo privilege riêng cho publisher.

Không dùng selector library đơn giản cho push như ví dụ pull; Sonatype lưu ý pattern này không phù hợp Docker push. Kiểm tra cả manifest và blob upload.

### 6.4. Docker search và Search UI

Docker CLI search sử dụng /v1/search. Selector:

~~~text
format == "docker" and path == "/v1/search"
~~~

Action read trên selector này cho phép tìm kiếm qua CLI và có thể mở rộng kết quả trên toàn repository. Sonatype cảnh báo quyền search này có thể tiết lộ nhiều thông tin hơn phạm vi image mà user được pull/push.

Search UI lại cần privilege nx-search-read; để hiện item thuộc namespace giới hạn, cần browse cho selector path tương ứng. Không suy rằng có thể chạy docker search thì user được quyền Search UI, hoặc ngược lại.

### 6.5. Docker checklist

- Có selector /v2/ với read để login.
- Có selector namespace cho pull với read.
- Có selector namespace cho push với add,edit.
- Chỉ cấp CLI search khi chấp nhận phạm vi dữ liệu có thể lộ.
- Search UI có nx-search-read và browse phù hợp.
- Thử Docker CLI theo tag và digest nếu được dùng.
- Thử qua group và hosted endpoint theo workflow.
- Kiểm tra REST API riêng vì component-name matching khác CLI path matching.

## 7. Group repository và quyền truy cập

Group gom nhiều hosted/proxy member dưới một endpoint. Khi user có privilege trên group, request đi qua group endpoint có thể truy cập content của các member chuyển tiếp như thể một repository. Nhưng quyền trên group **không cấp truy cập trực tiếp** tới từng member URL.

Ví dụ:

~~~text
maven-public (group)
  1. maven-releases (hosted)
  2. maven-snapshots (hosted)
  3. maven-central (proxy)
~~~

User có read trên maven-public có thể tải artifact nội bộ qua group URL dù không có read trực tiếp trên maven-releases. Nếu user gọi thẳng URL maven-releases, họ vẫn cần privilege trên member.

Kiểm tra riêng request qua group endpoint và request trực tiếp từng member endpoint. Selector/privilege ở group có thể cấp phạm vi khác với privilege member. Không đưa repository bí mật vào group mà user không đáng tin cậy có quyền read.

## 8. Selector không phải deny rule

Giả sử user có:

~~~text
Privilege A: read trên Maven releases
Privilege B: selector chỉ path /com/acme/payments/
~~~

Privilege B không giới hạn hay thu hồi quyền từ A. User vẫn có thể đọc toàn bộ Maven releases nhờ A. Nexus privileges được cộng lại; một privilege hẹp không phủ định privilege rộng hơn.

### 8.1. Kiểm tra quyền hiệu lực

Với một user/group, kiểm kê role trực tiếp, role từ group/IdP, Repository View privileges, Repository Content Selector privileges, wildcard privileges, application/search/browse privileges, anonymous role và quyền qua group endpoint.

Đừng chỉ mở role mới tạo. Một role khác hoặc wildcard có thể cấp thêm quyền.

### 8.2. Best practice cho read isolation

Sonatype khuyến nghị nếu cần hạn chế read access theo team, cách tốt nhất là chuyển nội dung sang hosted repository riêng tư và giới hạn quyền ở repository đó. Content Selector phù hợp hơn để cấp write access theo namespace của team.

Nếu team Payments không được đọc package Payroll:

- Đặt package nhạy cảm vào hosted repository riêng.
- Chỉ cấp read cho role Payroll.
- Không đưa repository đó vào group chung mà mọi developer có quyền đọc.
- Kiểm tra direct URL lẫn group URL.
- Dùng Content Selector để giới hạn publisher namespace khi phù hợp.

### 8.3. Không thể thu hồi quyền qua selector

- Không tạo selector rỗng để chặn user có quyền rộng.
- Không coi read ở selector A là deny đối với path ngoài A.
- Không gán wildcard rồi cố giới hạn bằng selector.
- Không trông chờ thứ tự role/privilege tạo deny precedence.

Giải pháp là gỡ privilege rộng, tách repository/group hoặc điều chỉnh role membership.

## 9. Browse, Search và parent directory

Có quyền đọc file qua client không đồng nghĩa Browse UI hiển thị cây thư mục như mong muốn. Để tree browsing hoạt động, selector thường cần bao gồm parent directories của artifact.

Ví dụ Maven:

~~~text
format == "maven2" and (
  path == "/"
  or path == "/org/"
  or path == "/org/apache/"
  or path =^ "/org/apache/commons/"
)
~~~

Ví dụ này cho phép UI nhìn thấy directory path cần thiết trong namespace mục tiêu. Kiểm tra xem tên thư mục ngoài scope có bị lộ không; đừng cấp browse quá rộng nếu cấu trúc package nhạy cảm.

Search UI cần privilege nx-search-read; quyền browse cho namespace cũng cần cấu hình. Search CLI/REST API và Search UI là các bề mặt khác nhau, không tự suy quyền từ một bề mặt sang bề mặt còn lại.

## 10. Giới hạn theo format ngoài Docker

### 10.1. PyPI upload

PyPI upload sử dụng POST tới repository root, không chứa package path trong URI. Do đó path-based Content Selector không thể giới hạn upload theo project/package name.

Nếu cần publisher riêng theo project, thiết kế hosted repository riêng theo team/project hoặc cách cô lập khác được hỗ trợ. Không dùng path selector rồi kết luận PyPI publish đã bị giới hạn theo path đó.

### 10.2. APT upload

APT upload có thể dùng POST tới /. Các path selector khác không áp dụng cho upload. Quyền write vì vậy có thể chỉ chia ở mức toàn repository hoặc không cấp.

Nếu nhiều team cần publish package APT riêng, xem xét hosted repository riêng cho từng nhóm.

### 10.3. Basic và enhanced formats

Với format basic như npm, Raw, Cargo, Helm và Docker, selector dựa trên format/path. Với Maven, Terraform, NuGet và Swift, enhanced attributes cho phép phạm vi semantic hơn.

Ví dụ Terraform:

~~~text
format == "terraform"
  and terraform.namespace == "acme"
  and terraform.name == "network"
~~~

Ví dụ NuGet:

~~~text
format == "nuget"
  and nuget.id == "Acme.Payments.Client"
~~~

Chỉ dùng field được tài liệu format hiện hành xác nhận. Kiểm tra preview và publish/resolve bằng client thật.

## 11. Quy trình kiểm thử selector

Mỗi selector cần cả **positive test**, **negative test** và test quyền qua mọi URL.

| Test | Ví dụ | Kết quả mong đợi |
|---|---|---|
| Positive read | User Payments GET /com/acme/payments/... | 200 |
| Negative read | User Payments GET /com/acme/payroll/... | Bị từ chối hoặc không thấy content |
| Positive write | CI Payments publish trong namespace được cấp | Thành công |
| Negative write | CI Payments publish sang namespace Payroll | Bị từ chối |
| Browse | Mở parent path và artifact được cấp | Chỉ hiển thị phạm vi dự kiến |
| Search UI | Tìm artifact theo namespace | Đúng scope và privileges |
| Direct member | Gọi hosted member URL | Theo quyền member riêng |
| Group URL | Gọi cùng artifact qua group | Theo quyền group |
| Other privilege | Thử user có nhiều role | Phạm vi hiệu lực không vượt mong muốn |
| Format edge case | Docker digest, PyPI POST root, APT POST root | Hành vi đúng giới hạn giao thức |

### 11.1. Preview selector

1. Chọn Preview Repository phù hợp.
2. Preview expression.
3. Filter tên package/component cụ thể.
4. Xác nhận artifact được phép xuất hiện.
5. Xác nhận artifact ngoài scope không xuất hiện.
6. Kiểm tra parent directory nếu cần browse.
7. Save sau khi reviewer xác nhận.

Preview chỉ hiển thị tối đa 10 kết quả để giảm ảnh hưởng hiệu năng; dùng Filter kiểm tra case quan trọng, không coi danh sách preview là toàn bộ dữ liệu khớp.

### 11.2. Test bằng client thực tế

- Maven: deploy artifact với groupId đúng và ngoài phạm vi.
- npm: publish package scope được cấp; kiểm tra path thật.
- Docker: login, pull, push, tag và digest; kiểm tra /v2/ và namespace path.
- Raw: PUT/GET trong và ngoài thư mục được cấp.
- Terraform/NuGet/Swift: thử thuộc tính enhanced support.
- PyPI/APT: chứng minh path selector không phân tách được upload root.

Không dùng account admin để test permission. Admin có thể có wildcard privilege nên kết quả không đại diện user thường.

## 12. Hiệu năng và an toàn biểu thức

Selector được đánh giá khi Nexus xử lý nội dung; regex kém hiệu quả có thể làm query chậm hoặc timeout.

- Ưu tiên == cho exact match.
- Ưu tiên =^ cho namespace prefix.
- Dùng and, or và ngoặc để kết hợp rõ.
- Dùng =~ chỉ khi không có cách đơn giản hơn.
- Tránh nested quantifiers và lookahead phức tạp.
- Anchored regex ngắn, ít wildcard.
- Với HA, chỉ dùng operator/pattern tài liệu xác nhận.
- Preview selector trên repository đại diện trước khi lưu và kiểm thử khi data tăng.

Ví dụ tốt:

~~~text
format == "raw" and path =^ "/teams/payments/"
~~~

Ví dụ không cần thiết:

~~~text
format == "raw" and path =~ "^/teams/payments/.*"
~~~

Nếu path prefix đủ dùng, =^ ngắn và hiệu quả hơn regex.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
|---|---|---|
| User thấy artifact ngoài namespace | Privilege rộng hơn hoặc selector khác | Kiểm kê role, wildcard, anonymous |
| Preview không có artifact | Path sai, thiếu leading slash, format sai hoặc field không hỗ trợ | Path thực, format, supported attributes |
| Preview đúng nhưng download bị từ chối | Thiếu read hoặc privilege áp repository khác | Selector privilege, repository scope, role |
| Download được nhưng Browse trống | Thiếu browse hoặc parent-directory selector | Parent directories và UI privilege |
| Search UI không hoạt động | Thiếu nx-search-read hoặc browse | Search privilege và selector |
| Docker login 401/403 | Thiếu selector /v2/ hoặc realm/role | Docker Bearer Token Realm và /v2/ read |
| Docker pull được nhưng push thất bại | Thiếu add,edit hoặc selector push sai | Team path và write actions |
| Docker REST API khác kết quả CLI | REST API match component name; CLI match content path | Selector cho cả hai bề mặt |
| Docker digest pull unauthorized | Digest route không khớp selector path | Test path/digest |
| Docker search tiết lộ quá nhiều | /v1/search read cấp phạm vi rộng | Gỡ privilege search hoặc giới hạn account |
| PyPI upload ngoài scope thành công | POST tới repository root không mang path | Tách hosted repository |
| APT upload không bị selector path chặn | POST tới / | Tách hosted repository |
| User đọc qua group nhưng không vào member URL | Group privilege không cấp direct member access | Cấu hình quyền member riêng |
| Selector không chặn quyền khác | Selector không phải deny rule | Gỡ broad privilege hoặc tách repository |
| Query chậm/timeout | Regex phức tạp | Thay prefix regex bằng =^ |

### 13.1. Quy trình điều tra

1. Ghi danh tính user/service account, endpoint, format, repository và HTTP method.
2. Xác định request path thật từ client hoặc request log.
3. Kiểm tra selector expression có leading slash và đúng format.
4. Kiểm tra format hỗ trợ basic hay enhanced support.
5. Kiểm tra giới hạn protocol như Docker, PyPI và APT.
6. Kiểm tra privilege: selector, repository scope và actions.
7. Kiểm tra toàn bộ role/wildcard/anonymous privileges.
8. Thử direct member và group endpoint riêng.
9. Preview selector và kiểm thử bằng account không có quyền admin.
10. Chỉ đổi privilege sau khi lưu positive/negative test.

## 14. Bài thực hành: giới hạn quyền theo namespace

### Bài A — Maven Payments

1. Tạo selector Maven theo groupId com.acme.payments.
2. Preview artifact Payments và Payroll.
3. Tạo privilege add,edit,read trên Maven hosted releases.
4. Gán privilege vào role payments-publisher.
5. Dùng account lab publish artifact Payments thành công.
6. Thử publish Payroll và xác nhận bị từ chối.
7. Kiểm tra Browse UI và parent directories.

### Bài B — Raw team namespace

1. Tạo selector Raw path prefix /teams/payments/.
2. Tạo read privilege và write privilege riêng.
3. Gán consumer role chỉ có read.
4. Gán publisher role có add,edit.
5. Thử GET/PUT trong và ngoài namespace.
6. Kiểm tra direct URL và group URL nếu Raw được expose qua group.

### Bài C — Docker team scope

1. Tạo selector /v2/ cho Docker login.
2. Tạo selector /v2/team-a/ cho pull.
3. Tạo write privilege add,edit cho push.
4. Cấp role cho consumer và publisher riêng.
5. Test docker login, pull, push, digest và REST API.
6. Thử docker search trong lab và ghi nhận phạm vi dữ liệu có thể lộ.

### Bài D — PyPI/APT limitation

1. Tạo thử path selector cho PyPI và APT.
2. Upload lab qua client tương ứng.
3. Quan sát request POST tới root.
4. Chứng minh path selector không giới hạn được upload theo package path.
5. Thiết kế repository riêng cho hai team và kiểm thử lại.

### Tiêu chí PASS

| Tiêu chí | PASS khi... |
|---|---|
| CSEL | Biểu thức hợp lệ và preview đúng |
| Format support | Biết format basic/enhanced |
| Privilege | Repository và actions chính xác |
| Role | Gán đúng user/group |
| Positive test | Hoạt động trong scope |
| Negative test | Bị từ chối ngoài scope |
| Docker | Login/pull/push/search được test riêng |
| Protocol limits | PyPI/APT không bị hiểu sai path upload |
| Group | Direct member và group URL được test riêng |
| Least privilege | Không còn broad privilege phủ định mục tiêu selector |

## 15. Câu hỏi tự kiểm tra

1. **Content Selector cấp quyền trực tiếp cho user không?** Không; selector gắn vào Repository Content Selector privilege, sau đó qua role.
2. **Path trong selector cần định dạng thế nào?** Bắt đầu bằng dấu slash.
3. **Enhanced khác basic support thế nào?** Enhanced có thuộc tính semantic; basic chỉ format/path.
4. **Maven có thể giới hạn theo field nào?** groupId, artifactId và version.
5. **Toán tử nào phù hợp cho prefix?** =^.
6. **Vì sao hạn chế regex?** Có thể làm chậm query; regex phức tạp gây timeout.
7. **Docker login cần path nào?** /v2/ với quyền read.
8. **Docker push thường cần action nào?** add,edit theo team path.
9. **Docker CLI và REST API có cùng cách match không?** Không; CLI dùng path thực, REST API có thể match component name.
10. **PyPI upload có bị path selector giới hạn không?** Không; POST tới repository root.
11. **APT upload có thể bị selector path chia namespace không?** Không theo cơ chế POST root.
12. **Group privilege cấp direct member access không?** Không; chỉ request qua group hưởng group privilege.
13. **Selector có phủ định privilege rộng không?** Không; Nexus cộng privilege cho phép.
14. **Best practice khi cần cách ly read theo team?** Hosted repository riêng và giới hạn quyền ở repository đó.
15. **Vì sao cần browse parent directories?** Để cây UI hiển thị đường dẫn đến artifact đúng phạm vi.

## Tài liệu tham khảo chính thức

- [Sonatype – Content Selectors](https://help.sonatype.com/en/content-selectors.html): CSEL, enhanced/basic support, operators, preview, best practices và giới hạn PyPI/APT.
- [Sonatype – Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html): selector cho Docker login, search, pull, push và khác biệt REST API/CLI.
- [Sonatype – Privileges](https://help.sonatype.com/en/privileges.html): privilege types, Repository Content Selector, group repository và wildcard.
- [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html): RBAC, selector, privilege và role.
- [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): quyền group và transitive members.

*Ví dụ path, namespace, repository, role và package trong bài là minh họa. Format support, CSEL attributes, UI và behavior có thể thay đổi theo Nexus version/edition. Trước production, xác minh trên instance, preview selector và thử positive lẫn negative cases bằng client thực tế.*
