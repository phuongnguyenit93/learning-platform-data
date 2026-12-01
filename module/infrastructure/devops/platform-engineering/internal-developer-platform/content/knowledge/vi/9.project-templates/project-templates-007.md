# Phân biệt nâng phiên bản template với nâng các dự án đã sinh trước đó

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, khuôn mẫu dự án (project template) giúp lập trình viên khởi tạo dịch vụ theo những lộ trình chuẩn của tổ chức. Một template có thể sinh repository, cấu trúc thư mục, mã khởi đầu, pipeline, cấu hình triển khai, kiểm tra bảo mật, tài liệu và metadata để đăng ký vào service catalog. Đội nền tảng liên tục cải tiến những thành phần này khi runtime thay đổi, phát hiện lỗ hổng, bổ sung năng lực hoặc điều chỉnh tiêu chuẩn vận hành.

Khi template được nâng từ phiên bản này lên phiên bản khác, những repository đã được tạo từ template trước đó thường không tự thay đổi. Lý do là quá trình khởi tạo thường sao chép các file vào repository thuộc quyền sở hữu của nhóm phát triển. Sau thời điểm khởi tạo, nhóm có thể sửa mã nguồn, cấu hình và tài liệu theo nhu cầu riêng. Template nguồn và dự án đã sinh ra vì thế có vòng đời khác nhau.

Đội nền tảng cần quản lý hai việc riêng biệt: phát hành phiên bản mới của template để tạo dự án mới, và cung cấp cách nâng cấp những dự án hiện hữu đã được tạo từ các phiên bản cũ. Phân biệt rõ hai việc này giúp tránh kỳ vọng sai, hạn chế ghi đè thay đổi của nhóm và tạo lộ trình cập nhật có thể kiểm soát.

## 1. Template và dự án được sinh ra là hai đối tượng khác nhau

Template là bộ khung có thể tái sử dụng. Nó mô tả đầu vào, các file sẽ tạo, giá trị mặc định, quy tắc cấu hình và các tích hợp cần thiết để khởi tạo một loại dự án. Dự án được sinh ra là repository hoặc tập hợp tài nguyên cụ thể được tạo từ template tại một thời điểm.

Ví dụ, đội nền tảng phát hành template `web-service@2.4.0`. Một nhóm dùng phiên bản này để tạo repository `orders-api`. Template sinh ra cấu trúc mã nguồn, pipeline, Dockerfile, cấu hình deployment và tài liệu. Sau đó nhóm sửa mã nghiệp vụ, thêm thư viện, thay đổi cách kiểm thử và cập nhật cấu hình riêng. Repository `orders-api` hiện là sản phẩm do nhóm sở hữu, có lịch sử thay đổi riêng.

Khi đội nền tảng phát hành `web-service@2.5.0`, template mới có thể bổ sung kiểm tra bảo mật và cập nhật base image. Những thay đổi đó có mặt trong dự án mới được tạo từ 2.5.0. Repository `orders-api` vẫn giữ nội dung đã sinh từ 2.4.0 cho tới khi nhóm thực hiện một quy trình nâng cấp phù hợp.

Có thể phân biệt:

| Đối tượng | Vai trò | Ai thường sở hữu? | Cách thay đổi |
|---|---|---|---|
| Template nguồn | Định nghĩa cách tạo dự án mới | Đội nền tảng hoặc nhóm duy trì template | Phát hành phiên bản template mới |
| Repository đã sinh | Chứa mã nguồn và cấu hình của một dự án cụ thể | Nhóm phát triển/service owner | Commit, pull request và release của dự án |
| Migration | Quy tắc chuyển repository từ cấu trúc cũ sang mới | Đội nền tảng phối hợp với nhóm phát triển | Script, codemod, hướng dẫn hoặc pull request |
| Thành phần dùng chung | Logic có thể được tham chiếu từ nhiều dự án | Đội sở hữu package/action/workflow | Nâng dependency hoặc phiên bản tham chiếu |

Template là nguồn tạo ra dự án tại thời điểm khởi tạo. Repository đã sinh có thể tiếp tục phát triển độc lập. Migration là cơ chế nối hai vòng đời đó khi đội nền tảng muốn chuyển dự án cũ sang tiêu chuẩn mới.

## 2. Điều gì thay đổi khi nâng phiên bản template?

Một phiên bản template mới có thể thay đổi nhiều loại nội dung. Trước khi công bố, đội nền tảng nên phân loại thay đổi để biết dự án mới sẽ được tạo khác đi ở điểm nào và dự án cũ có cần migration hay không.

Các thay đổi thường gặp:

- **Cấu trúc repository:** thêm thư mục, đổi tên file, chuẩn hóa vị trí cấu hình hoặc tách mã nguồn thành module.
- **Mã khởi đầu:** cập nhật entry point, health check, xử lý lỗi, logging hoặc ví dụ API.
- **Dependency:** thay phiên bản framework, thư viện, package manager hoặc công cụ build.
- **Pipeline:** đổi runner, action, bước kiểm thử, build, scan hoặc release.
- **Container và runtime:** cập nhật base image, phiên bản runtime, cách tạo image hoặc cấu hình tài nguyên.
- **Triển khai:** thay manifest, Helm chart, Kustomize overlay, Terraform module hoặc profile môi trường.
- **Bảo mật:** bổ sung quyền tối thiểu, quản lý secret, ký artifact, scan dependency hoặc policy.
- **Quan sát:** chuẩn hóa log, metric, trace, health endpoint và dashboard.
- **Metadata:** bổ sung owner, service ID, phân loại dữ liệu, liên kết tài liệu hoặc thông tin catalog.
- **Tài liệu:** sửa hướng dẫn khởi tạo, vận hành, migration và xử lý lỗi.

Không phải mọi thay đổi đều đòi hỏi cập nhật repository cũ. Ví dụ, sửa lỗi chính tả trong README template chỉ ảnh hưởng dự án mới nếu tài liệu đã được sao chép. Ngược lại, cập nhật một action dùng chung được pipeline tham chiếu có thể ảnh hưởng ngay cả các repository cũ, tùy cách chúng pin phiên bản action.

Do đó, release note cần nói rõ phạm vi ảnh hưởng: chỉ áp dụng cho dự án mới, cần migration trong repository hiện hữu, hay được truyền qua dependency dùng chung.

## 3. Phân biệt nâng template và nâng dự án đã sinh

Hai quy trình có mục tiêu và đối tượng khác nhau.

**Nâng template** là thay đổi bộ khung nguồn. Đội nền tảng cập nhật template, kiểm thử các đầu vào, phát hành phiên bản và công bố cách sử dụng. Việc này tác động tới các lần khởi tạo tiếp theo.

**Nâng dự án đã sinh** là thay đổi một repository cụ thể để đưa nó từ cấu trúc hoặc contract cũ sang cấu trúc mới. Việc này phải xét tới các tùy chỉnh, dependency, quy trình phát hành và ràng buộc của chính dự án.

| Khía cạnh | Nâng phiên bản template | Nâng dự án đã sinh |
|---|---|---|
| Đối tượng thay đổi | Template nguồn | Repository hoặc cấu hình của từng dự án |
| Mục tiêu | Cải thiện đầu vào cho dự án mới | Đưa dự án hiện hữu sang tiêu chuẩn mới |
| Phạm vi | Một phiên bản template và các biến thể | Mỗi repository có trạng thái và tùy chỉnh riêng |
| Kiểm thử | Kiểm thử sinh dự án từ template | Kiểm thử migration trên mã nguồn thực tế |
| Phê duyệt | Đội sở hữu template theo quy trình release | Nhóm sở hữu repository review thay đổi |
| Thời điểm có hiệu lực | Khi tạo dự án mới bằng phiên bản mới | Khi migration được áp dụng và merge |
| Rủi ro chính | Template mới không tương thích với công cụ hoặc đầu vào | Ghi đè tùy chỉnh, làm hỏng build hoặc hành vi ứng dụng |
| Bằng chứng hoàn tất | Template được phát hành và tài liệu cập nhật | Repository đã nâng cấp, kiểm thử đạt và metadata được cập nhật |

Một template có thể được phát hành thành công trong khi nhiều dự án cũ vẫn dùng phiên bản trước. Điều đó không tự động là lỗi. Vấn đề nằm ở việc tổ chức có biết những dự án nào bị ảnh hưởng, có thời hạn hỗ trợ và có cách migration phù hợp hay không.

## 4. Hiểu mô hình tạo dự án để chọn chiến lược cập nhật

Không phải mọi hệ thống template đều hoạt động giống nhau. Cách cập nhật dự án cũ phụ thuộc vào việc nội dung được sao chép, tham chiếu hay quản lý tập trung.

### Mô hình sao chép (snapshot)

Khi tạo dự án, công cụ sao chép các file từ template vào repository mới. Sau đó repository có lịch sử và quyền sở hữu riêng. Đây là mô hình phổ biến với project scaffolding.

- Template nguồn được nâng độc lập.
- Repository cũ không tự nhận thay đổi.
- Muốn cập nhật cần migration, pull request hoặc thao tác thủ công.
- Nhóm phát triển có thể tùy chỉnh file đã sinh mà không làm thay đổi template nguồn.

Trong mô hình này, cần lưu template ID và version tại thời điểm khởi tạo để biết nguồn gốc dự án.

### Mô hình tham chiếu thành phần dùng chung

Một số file hoặc quy trình không được sao chép hoàn toàn. Repository tham chiếu workflow, action, package, module hoặc pipeline template được quản lý tập trung.

Ví dụ, repository gọi một workflow dùng chung theo phiên bản:

~~~yaml
jobs:
  build:
    uses: platform/workflows/.github/workflows/service-build.yml@v3
~~~

Khi nâng tham chiếu từ v2 lên v3, repository có thể nhận hành vi mới mà không cần sao chép toàn bộ workflow. Tuy nhiên, dự án vẫn phải thay đổi tham chiếu hoặc được cập nhật bởi một cơ chế quản lý phù hợp. Nếu tham chiếu tới một nhánh di động thay vì tag hoặc digest bất biến, hành vi có thể thay đổi ngoài thời điểm nhóm dự định nâng cấp.

### Mô hình cấu hình khai báo và đồng bộ

Một số nền tảng lưu cấu hình dự án dưới dạng khai báo và dùng controller để so sánh trạng thái thực tế với trạng thái mong muốn. Khi template hoặc profile thay đổi, controller có thể đề xuất hoặc áp dụng thay đổi tùy chính sách.

Mô hình này phù hợp với những thành phần cần quản lý tập trung, nhưng cần ranh giới sở hữu rõ. Không nên để controller ghi đè mã nguồn nghiệp vụ hoặc cấu hình mà nhóm phát triển được quyền quản lý.

### Mô hình kết hợp

Một dự án thực tế thường kết hợp nhiều mô hình:

- Mã khởi đầu được sao chép từ template.
- Pipeline tham chiếu workflow dùng chung.
- Dependency được quản lý qua package manager.
- Cấu hình hạ tầng được khai báo trong repository GitOps.
- Policy được áp dụng tập trung tại API hoặc admission controller.

Vì vậy, trước khi xây dựng quy trình nâng cấp, đội nền tảng cần lập bản đồ thành phần nào là snapshot, thành phần nào là dependency tham chiếu và thành phần nào được quản lý tập trung.

## 5. Lưu dấu vết nguồn gốc template trong dự án

Muốn nâng cấp an toàn, đội nền tảng phải biết dự án được tạo từ template nào và phiên bản nào. Nếu không có metadata nguồn gốc, việc xác định migration phù hợp sẽ phải dựa vào suy đoán từ tên file hoặc cấu trúc repository.

Có thể lưu metadata trong một file riêng do công cụ bootstrap tạo:

~~~yaml
platform:
  projectTemplate:
    id: web-service
    version: 2.4.0
    generatedAt: "2026-09-10T09:30:00Z"
    templateRevision: "a1b2c3d4"
  migration:
    lastApplied: null
    history: []
~~~

Đây là ví dụ minh họa. Schema thực tế cần quy định trường nào là bắt buộc, nơi lưu file và cách cập nhật khi migration hoàn tất.

Metadata nên phân biệt:

- **Template ID:** loại template đã dùng, chẳng hạn `web-service`.
- **Template version:** phiên bản phát hành, chẳng hạn `2.4.0`.
- **Template revision:** commit hoặc digest xác định chính xác nội dung nguồn.
- **Generated at:** thời điểm tạo repository.
- **Last migration:** migration gần nhất đã áp dụng.
- **Migration history:** các thay đổi đã thực hiện, kết quả và thời điểm.

Không nên suy ra phiên bản chỉ từ branch name hoặc một comment có thể bị sửa. Nếu dự án đã được nâng cấp thủ công, metadata cần phản ánh trạng thái thực tế và lưu lịch sử thay đổi.

Có thể dùng Git history để bổ sung bằng chứng về nguồn gốc, nhưng không nên phụ thuộc hoàn toàn vào lịch sử commit. Repository có thể được import, squash hoặc chuyển hệ thống quản lý mã nguồn. Metadata rõ ràng giúp quy trình vẫn hoạt động trong những trường hợp đó.

## 6. Thiết kế migration giữa các phiên bản template

Migration là quy trình biến đổi dự án hiện hữu để phù hợp với phiên bản template mới. Một migration tốt có đầu vào, điều kiện áp dụng, thay đổi dự kiến, kết quả kiểm tra và cách phục hồi rõ ràng.

Ví dụ, `web-service@2.4.0` sử dụng Dockerfile cũ và pipeline runner v2. Phiên bản `3.0.0` chuyển sang base image mới, bổ sung health endpoint và thay cấu trúc pipeline. Migration cần xác định những thay đổi nào có thể tự động hóa và những thay đổi nào cần quyết định của nhóm.

Một migration có thể gồm:

1. Xác định template và phiên bản hiện tại từ metadata.
2. Kiểm tra repository có ở trạng thái sạch hoặc có thay đổi chưa commit không.
3. Kiểm tra dependency, cấu trúc file và các điều kiện tương thích.
4. Tạo bản diff hoặc pull request từ migration.
5. Thực hiện thay đổi có thể tự động hóa.
6. Đánh dấu các bước cần người dùng bổ sung hoặc xác nhận.
7. Chạy kiểm thử build, test, security và deployment.
8. Cập nhật metadata migration sau khi thay đổi được chấp nhận.

Migration không nên chỉ dựa trên việc so sánh hai thư mục template rồi sao chép file mới. Repository thực tế đã có những thay đổi riêng. Cần hiểu ý nghĩa của thay đổi và tác động tới nội dung do nhóm sở hữu.

### Migration phải có thể lặp lại an toàn

Một script migration có thể được chạy lại do timeout hoặc do người dùng thử lại. Vì vậy, cần thiết kế thao tác idempotent hoặc ghi nhận rõ migration đã áp dụng. Nếu script thêm một block cấu hình, lần chạy thứ hai không nên thêm block trùng.

Có thể lưu migration ID và version:

~~~yaml
migration:
  history:
    - id: web-service-2-to-3
      from: 2.4.0
      to: 3.0.0
      appliedAt: "2026-12-01T10:00:00Z"
      result: completed
~~~

Nếu migration thất bại giữa chừng, công cụ cần báo bước đã hoàn thành và bước chưa hoàn thành. Không nên đánh dấu phiên bản mới chỉ vì một phần file đã được thay đổi.

## 7. Phân loại thay đổi trước khi tự động hóa

Không phải mọi thay đổi trong template đều có thể áp dụng giống nhau. Nên phân loại theo mức độ ảnh hưởng và quyền sở hữu của file.

| Loại thay đổi | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| Tài liệu thuần túy | Sửa hướng dẫn, thêm liên kết | Tạo PR cập nhật tài liệu |
| File cấu hình do template quản lý | Thêm metadata bắt buộc | Migration có kiểm tra và diff |
| Dependency | Nâng framework hoặc package | Cập nhật manifest/lockfile và chạy test |
| Pipeline dùng chung | Chuyển action hoặc runner | Nâng tham chiếu, kiểm thử workflow |
| Cấu hình triển khai | Thêm resource hoặc đổi API | Migration theo môi trường, review kỹ |
| Mã nguồn khởi đầu | Thay entry point hoặc health check | Codemod có điều kiện hoặc hướng dẫn thủ công |
| Policy bảo mật | Bắt buộc quyền hoặc kiểm tra mới | Áp dụng policy tại điểm thực thi, phối hợp migration nếu cần |
| File tùy chỉnh của nhóm | Logic nghiệp vụ hoặc cấu hình riêng | Không tự ghi đè; yêu cầu owner review |

Một cách hữu ích là đánh dấu file hoặc trường theo quyền sở hữu:

- **Managed:** được tạo và quản lý bởi nền tảng; thay đổi có thể được cập nhật theo contract.
- **Generated but editable:** được tạo từ template nhưng nhóm có thể tùy chỉnh; migration cần diff và review.
- **Project-owned:** do nhóm phát triển sở hữu; migration không được ghi đè tự động.
- **Shared reference:** tham chiếu tới thành phần dùng chung, nâng bằng cách đổi version hoặc dependency.

Cách phân loại này có thể được ghi trong metadata hoặc tài liệu của template. Khi công cụ migration biết ranh giới sở hữu, nó có thể quyết định file nào được sửa tự động và file nào chỉ nên đề xuất.

## 8. Chọn phương thức nâng cấp phù hợp

Đội nền tảng có thể cung cấp nhiều phương thức, tùy mức độ tự động hóa và rủi ro.

### Hướng dẫn nâng cấp thủ công

Phù hợp với thay đổi ít gặp, có nhiều quyết định kiến trúc hoặc tác động lớn. Migration guide nêu từng bước, điều kiện, ví dụ trước/sau và cách xác minh.

Ưu điểm là nhóm kiểm soát toàn bộ thay đổi. Nhược điểm là tốn thời gian và dễ bỏ sót bước nếu hướng dẫn dài hoặc không rõ.

### Công cụ migration có chế độ xem trước

CLI có thể đọc metadata, xác định phiên bản và đề xuất thay đổi. Chế độ dry-run tạo diff mà không sửa repository.

Ví dụ:

~~~bash
idp template upgrade \
  --template web-service \
  --target 3.0.0 \
  --dry-run
~~~

Kết quả nên chỉ ra:

- Phiên bản nguồn và phiên bản đích.
- Các file sẽ thêm, sửa hoặc xóa.
- Thay đổi tự động và thay đổi cần người dùng quyết định.
- Các xung đột hoặc điều kiện chưa đạt.
- Các kiểm thử cần chạy sau migration.

Chỉ sau khi người dùng review diff và chọn thực hiện, công cụ mới ghi thay đổi. Không nên có hành vi âm thầm ghi đè file.

### Pull request tự động

Bot có thể phát hiện repository đang dùng phiên bản cũ và mở pull request chứa migration. PR nên bao gồm lý do, diff, migration ID, kiểm tra đã chạy, rủi ro và thời hạn hỗ trợ phiên bản cũ.

Cách này giúp nhóm review trong quy trình Git quen thuộc. Tuy nhiên, bot cần giới hạn phạm vi, tránh mở quá nhiều PR cùng lúc và có cơ chế xử lý conflict hoặc repository không còn hoạt động.

### Cập nhật thành phần dùng chung

Nếu pipeline hoặc thư viện được tham chiếu tập trung, nâng dependency có thể giảm số thay đổi phải sao chép. Ví dụ, thay vì sinh toàn bộ pipeline vào từng repository, template có thể tạo file gọi workflow dùng chung theo một phiên bản được pin.

Cách này giảm công việc migration nhưng tạo dependency vận hành vào thành phần dùng chung. Đội nền tảng cần versioning, compatibility, availability và thời hạn hỗ trợ cho workflow/package đó.

### Tái tạo dự án

Với dự án thử nghiệm chưa có nhiều tùy chỉnh hoặc chưa có dữ liệu quan trọng, tạo repository mới từ template mới rồi chuyển mã nguồn có thể đơn giản hơn migration từng file. Tuy nhiên, đây không phải phương án phù hợp mặc định cho dịch vụ production. Cần tính tới lịch sử Git, quyền, pipeline, secret, endpoint, dữ liệu và phụ thuộc.

## 9. Xử lý khác biệt giữa template và repository thực tế

Theo thời gian, dự án có thể lệch khỏi template vì nhóm sửa cấu hình, thêm dependency hoặc bỏ một phần pipeline. Đây là drift giữa trạng thái nguồn và dự án đã sinh.

Drift không phải lúc nào cũng xấu. Một số thay đổi là nhu cầu nghiệp vụ hợp lệ. Vấn đề là đội nền tảng không biết khác biệt nào có chủ đích và khác biệt nào làm dự án bỏ lỡ bản vá hoặc tiêu chuẩn mới.

Có thể phân loại:

- **Expected customization:** thay đổi được cho phép và có lý do.
- **Outdated generated content:** file được sinh từ template cũ nhưng chưa được nâng cấp.
- **Policy drift:** cấu hình hiện tại không còn đáp ứng chính sách bắt buộc.
- **Dependency drift:** dự án dùng phiên bản thư viện hoặc công cụ khác với dải tương thích.
- **Unknown drift:** khác biệt chưa được giải thích hoặc chưa có owner xác nhận.

Một công cụ phát hiện drift nên so sánh theo file hoặc theo trường có ý nghĩa, không chỉ so sánh toàn bộ nội dung. Ví dụ, file pipeline có thể chứa phần do template quản lý và phần do nhóm thêm. Nếu chỉ so sánh hash file, công cụ có thể báo xung đột dù thay đổi riêng của nhóm là hợp lệ.

### Không đồng nhất drift với lỗi

Một repository có thể khác template nhưng vẫn tuân thủ contract và chính sách. Ngược lại, repository gần giống template vẫn có thể dùng dependency dễ bị tổn thương hoặc quyền quá rộng. Vì vậy, cần đánh giá drift theo tác động và tiêu chuẩn, không ép mọi dự án giống hệt bộ khung nguồn.

Có thể dùng kiểm tra định kỳ để phát hiện:

- Trường metadata bắt buộc bị thiếu.
- Pipeline tham chiếu action đã hết hỗ trợ.
- Base image không còn được phép.
- Policy hoặc quyền không đáp ứng chuẩn.
- File cấu hình được template quản lý đã thay đổi ngoài phạm vi cho phép.
- Repository chưa ghi nhận phiên bản template hoặc migration.

## 10. Bảo vệ tùy chỉnh của nhóm phát triển

Repository được sinh ra sẽ nhanh chóng chứa mã nghiệp vụ và cấu hình riêng. Nhóm phát triển phải có quyền sở hữu những phần đó. Migration cần tránh ghi đè thay đổi của người dùng, kể cả khi thay đổi nguồn template có vẻ hợp lý.

Một số nguyên tắc bảo vệ:

- Không tự động thay thế file project-owned.
- Tạo diff trước khi thay đổi file generated-but-editable.
- Giữ nguyên thay đổi chưa commit và yêu cầu working tree sạch nếu công cụ cần ghi file.
- Phát hiện conflict khi cùng một vùng được template và nhóm cùng sửa.
- Cung cấp backup hoặc branch riêng trước migration.
- Ghi migration ID, version nguồn/đích và kết quả.
- Cho phép nhóm hoãn hoặc yêu cầu hỗ trợ khi có lý do chính đáng.
- Không xóa file hoặc dependency mà chưa nêu tác động và phương án thay thế.

Một công cụ migration nên hoạt động như một thay đổi mã nguồn có thể review. Người dùng cần thấy file nào thay đổi, tại sao thay đổi và điều gì cần kiểm tra. Với thay đổi lớn, nên tạo pull request thay vì commit trực tiếp vào nhánh chính.

## 11. Xử lý thay đổi bảo mật và chính sách bắt buộc

Có những cập nhật không thể chỉ chờ nhóm phát triển nâng template khi thuận tiện. Ví dụ, base image có lỗ hổng nghiêm trọng, action pipeline bị xâm phạm hoặc chính sách quyền production thay đổi.

Cần phân biệt hai loại kiểm soát:

- **Nội dung được sao chép từ template:** ví dụ Dockerfile hoặc workflow file đã được tạo vào repository. Cập nhật template không tự sửa các bản sao cũ; cần migration hoặc cập nhật tham chiếu.
- **Policy được thực thi tập trung:** ví dụ admission policy, API authorization hoặc kiểm soát tại runner. Những quy tắc này có thể áp dụng cho cả dự án cũ mà không cần thay file template, nếu kiến trúc đã thiết kế như vậy.

Với rủi ro bảo mật, đội nền tảng cần đánh giá phạm vi ảnh hưởng, xác định dự án đang dùng thành phần liên quan và chọn biện pháp phù hợp: cập nhật tập trung, migration khẩn cấp, giới hạn quyền, cô lập hoặc ngừng sử dụng. Thời hạn và trách nhiệm cần được thông báo rõ.

Không nên giả định rằng phát hành template mới đã khắc phục mọi dự án cũ. Cần có bằng chứng rằng repository, pipeline hoặc runtime thực tế đã được cập nhật và kiểm tra.

## 12. Xác minh migration trước và sau khi áp dụng

Migration chỉ hoàn tất khi dự án đạt contract và hành vi mong đợi, không phải khi script chạy xong.

Trước khi migration, nên kiểm tra:

- Template ID và phiên bản hiện tại.
- Phiên bản đích và các điều kiện tương thích.
- Working tree, branch và thay đổi chưa commit.
- Runtime, dependency và cấu trúc pipeline.
- Các tùy chỉnh nằm trong vùng file sẽ bị tác động.
- Môi trường và phương án rollback.

Sau migration, nên kiểm tra:

- Schema metadata và phiên bản template đã cập nhật.
- Build và unit/integration tests.
- Static analysis, dependency scan và security checks.
- Pipeline chạy thành công với runner được hỗ trợ.
- Image hoặc artifact được tạo đúng.
- Triển khai thử ở môi trường phù hợp.
- Health check, log, metric và trace vẫn hoạt động.
- Rollback hoặc phục hồi có thể thực hiện nếu migration ảnh hưởng runtime.

Có thể mô hình hóa quy trình:

~~~mermaid
flowchart TD
    A[Phát hành template mới] --> B[Liệt kê dự án dùng phiên bản cũ]
    B --> C[Đọc metadata và kiểm tra tương thích]
    C --> D[Dry-run và tạo diff]
    D --> E{Có xung đột hoặc rủi ro?}
    E -->|Có| F[Owner xem xét hoặc lập kế hoạch thủ công]
    E -->|Không| G[Tạo pull request migration]
    F --> G
    G --> H[Review và chạy kiểm thử]
    H --> I{Kiểm thử đạt?}
    I -->|Không| J[Sửa lỗi hoặc quay lại]
    I -->|Có| K[Merge và cập nhật metadata]
    K --> L[Theo dõi vận hành và đóng migration]
~~~

Đối với service production, cần kiểm thử trong môi trường staging hoặc môi trường đại diện trước khi phát hành. Với thay đổi chỉ tác động tài liệu, có thể dùng kiểm tra liên kết và review nội dung thay cho một quy trình triển khai đầy đủ.

## 13. Ví dụ: nâng template web-service từ 2.4 lên 3.0

Giả sử template `web-service@2.4.0` tạo các file:

~~~text
orders-api/
  src/
  Dockerfile
  pipeline.yml
  deploy/
    deployment.yaml
  catalog-info.yaml
~~~

Phiên bản `3.0.0` thay đổi:

- Chuyển pipeline sang workflow dùng chung.
- Cập nhật base image và runtime.
- Bổ sung health endpoint bắt buộc.
- Thêm metadata owner và phân loại dữ liệu.
- Chuẩn hóa cấu hình triển khai theo môi trường.
- Bổ sung bước kiểm tra dependency và artifact.

Đội nền tảng phát hành template 3.0.0. Dự án mới tạo từ phiên bản này nhận cấu trúc và cấu hình mới ngay từ đầu. Repository `orders-api` được tạo từ 2.4.0 vẫn giữ file cũ cho tới khi nhóm áp dụng migration.

Một quy trình nâng cấp có thể như sau:

1. Catalog xác định `orders-api` đang dùng `web-service@2.4.0` và owner là `team-commerce`.
2. Công cụ migration kiểm tra repository, runtime, pipeline và các thay đổi tùy chỉnh.
3. Dry-run cho biết `pipeline.yml`, `Dockerfile` và `catalog-info.yaml` cần thay đổi; file mã nghiệp vụ không bị tác động.
4. Bot tạo PR nâng workflow, base image và metadata; health endpoint được đánh dấu cần nhóm xác nhận vì ứng dụng chưa có.
5. Nhóm review, bổ sung health endpoint và cập nhật test.
6. CI chạy build, test, scan và kiểm tra pipeline.
7. Nhóm triển khai staging, xác minh health check và khả năng rollback.
8. Sau khi merge và xác nhận, catalog cập nhật phiên bản template cùng lịch sử migration.

Nếu nhóm đã tùy chỉnh pipeline, công cụ phải chỉ ra conflict thay vì ghi đè. Nếu runtime của ứng dụng chưa tương thích với 3.0.0, nhóm có thể cần nâng dependency trước hoặc dùng một phiên bản trung gian được hỗ trợ.

## 14. Quản lý nhiều phiên bản và thời hạn migration

Khi template phát hành phiên bản mới, không phải tất cả dự án đều có thể nâng cấp cùng lúc. Đội nền tảng cần quản lý ma trận phiên bản và thời hạn hỗ trợ.

Metadata của template nên nêu:

- Phiên bản stable được khuyến nghị cho dự án mới.
- Phiên bản còn nhận bản vá và hỗ trợ.
- Phiên bản deprecated và ngày EOS.
- Phiên bản đích được khuyến nghị.
- Điều kiện tương thích và migration guide.
- Những thay đổi bắt buộc do bảo mật hoặc tuân thủ.

Metadata của dự án cần nêu phiên bản đã dùng và trạng thái migration. Nhờ đó, đội nền tảng có thể xác định số repository còn dùng phiên bản cũ, nhóm owner và mức độ quan trọng của chúng.

Không nên giữ vô hạn mọi phiên bản template ở trạng thái hỗ trợ đầy đủ. Việc duy trì nhiều nhánh làm tăng chi phí kiểm thử, vá lỗi và hỗ trợ. Nhưng cũng không nên ngừng hỗ trợ đột ngột mà không có thời gian chuyển đổi. Chính sách cần cân bằng rủi ro, khả năng tương thích và năng lực của đội nền tảng.

## 15. Trách nhiệm giữa đội nền tảng và đội phát triển

Đội nền tảng sở hữu chất lượng template và cơ chế migration. Đội phát triển sở hữu repository, mã nghiệp vụ và quyết định áp dụng thay đổi trong phạm vi trách nhiệm của mình. Hai bên cần phối hợp rõ ràng.

| Hoạt động | Đội nền tảng | Đội phát triển |
|---|---|---|
| Thiết kế template | Định nghĩa contract, mặc định và thành phần dùng chung | Phản hồi nhu cầu và thử nghiệm |
| Phát hành template | Kiểm thử, versioning, release notes và support window | Chọn phiên bản phù hợp cho dự án mới |
| Phát hiện dự án cũ | Duy trì metadata và báo cáo adoption/drift | Giữ owner và metadata chính xác |
| Migration | Cung cấp guide, công cụ, diff và hỗ trợ | Review, bổ sung thay đổi riêng và merge |
| Kiểm thử | Cung cấp kiểm tra chuẩn và môi trường thử nghiệm | Chạy test ứng dụng và xác nhận hành vi |
| Ngoại lệ | Đánh giá chính sách, thời hạn và biện pháp giảm thiểu | Nêu lý do, owner và kế hoạch xử lý |
| Sau nâng cấp | Theo dõi lỗi của template và dependency dùng chung | Theo dõi ứng dụng và báo regression |

Một nhóm phát triển không nên phải tự tìm hiểu toàn bộ thay đổi nội bộ của template. Đội nền tảng cần giải thích tác động bằng ngôn ngữ gắn với repository và quy trình của người dùng. Ngược lại, đội phát triển cần thông báo những tùy chỉnh quan trọng để migration không phá vỡ hành vi riêng.

## 16. Đo hiệu quả của việc nâng cấp dự án đã sinh

Đếm số phiên bản template được phát hành chỉ đo hoạt động của đội nền tảng. Cần theo dõi cả việc các dự án hiện hữu có nâng cấp thành công và giảm rủi ro hay không.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Adoption | Số dự án theo template version | Biết dự án nào đang sử dụng phiên bản nào |
| Migration coverage | Tỷ lệ dự án đủ điều kiện đã nâng cấp | Đo mức hoàn tất chuyển đổi |
| Migration success | Tỷ lệ PR migration được merge và kiểm thử đạt | Đánh giá chất lượng công cụ và hướng dẫn |
| Migration effort | Thời gian từ PR đến merge; số bước thủ công | Đo nỗ lực mà nhóm phải bỏ ra |
| Conflict rate | Tỷ lệ migration gặp conflict hoặc cần xử lý thủ công | Phát hiện template gây xung đột với tùy chỉnh |
| Drift | Số dự án thiếu metadata hoặc dùng thành phần hết hỗ trợ | Nhận diện rủi ro tích lũy |
| Reliability | Tỷ lệ build/deploy thành công trước và sau migration | Phát hiện regression |
| Security | Số dự án còn dùng base image/action/dependency không được hỗ trợ | Đo mức giảm phơi nhiễm rủi ro |
| Support load | Ticket theo template version và migration | Xác định nơi cần cải tiến |

Mỗi chỉ số cần có mẫu số và phạm vi. Ví dụ, migration coverage chỉ nên tính các repository đang hoạt động và đủ điều kiện nâng cấp. Dự án đã retired không nên làm giảm tỷ lệ hoàn thành. Với migration bắt buộc vì lỗ hổng, nên theo dõi cả thời gian từ thông báo tới khi rủi ro được xử lý.

Phản hồi của nhóm phát triển cũng quan trọng. Họ có hiểu diff không? Công cụ có bảo vệ tùy chỉnh không? Có thể hoàn thành migration trong một pull request không? Những câu trả lời này giúp đội nền tảng cải thiện cả template lẫn quy trình nâng cấp.

## 17. Những sai lầm cần tránh

- **Cho rằng template mới tự cập nhật repository cũ:** trong mô hình sao chép, dự án cũ giữ nguyên cho tới khi có migration.
- **Chỉ thay số version trong metadata:** metadata mới không chứng minh file, dependency và pipeline đã được nâng cấp.
- **Sao chép toàn bộ file template mới vào dự án cũ:** có thể ghi đè mã nghiệp vụ và cấu hình riêng.
- **Không lưu template version khi khởi tạo:** khó xác định nguồn gốc và chọn migration phù hợp.
- **So sánh file thô mà không xét quyền sở hữu:** thay đổi hợp lệ của nhóm có thể bị xem là conflict.
- **Migration không có dry-run hoặc diff:** người dùng không thể đánh giá tác động trước khi ghi.
- **Không kiểm thử dự án thực tế:** template mới chạy tốt trên repository mẫu nhưng có thể thất bại với dependency và tùy chỉnh của dự án cũ.
- **Cập nhật tập trung nhưng không có version pin:** thay đổi workflow dùng chung có thể ảnh hưởng ngoài dự kiến.
- **Không phân biệt policy tập trung với file được sao chép:** dễ đánh giá sai phạm vi của bản vá bảo mật.
- **Không quản lý thời hạn hỗ trợ:** repository cũ tiếp tục dùng phiên bản hết hỗ trợ mà không ai theo dõi.
- **Đánh dấu migration hoàn tất trước khi kiểm thử:** trạng thái catalog không phản ánh tình trạng thực tế.

## 18. Tiêu chí của một quy trình nâng cấp template đáng tin cậy

Một quy trình tốt thường có những đặc điểm sau:

- Template có ID, phiên bản, contract và release notes rõ ràng.
- Dự án lưu metadata về template nguồn và lịch sử migration.
- Đội nền tảng phân biệt thành phần được sao chép, tham chiếu và quản lý tập trung.
- Mỗi phiên bản mới nêu rõ tác động tới dự án mới và dự án hiện hữu.
- Migration có điều kiện áp dụng, dry-run, diff và cách xử lý conflict.
- File do nhóm phát triển sở hữu được bảo vệ khỏi ghi đè ngoài ý muốn.
- Thay đổi có thể tự động hóa được kiểm thử và có tính idempotent.
- Pull request migration nêu lý do, tác động, kiểm tra và thời hạn hỗ trợ.
- Chính sách bảo mật bắt buộc được xử lý theo đúng điểm thực thi.
- Catalog theo dõi template version, owner và trạng thái migration.
- Đội nền tảng đo tỷ lệ nâng cấp, conflict, effort, regression và rủi ro còn tồn tại.

Khi phân biệt rõ nâng phiên bản template với nâng các dự án đã sinh, đội nền tảng có thể cải tiến bộ khung mà vẫn tôn trọng quyền sở hữu repository của từng nhóm. Dự án mới nhận tiêu chuẩn mới ngay từ đầu; dự án hiện hữu có lộ trình migration phù hợp với cấu trúc và tùy chỉnh thực tế. Nhờ đó, IDP duy trì được tính nhất quán và an toàn mà không biến việc nâng cấp thành thao tác ghi đè khó kiểm soát.

