# Xác minh bản build, commit và cấu hình cần kiểm thử

Trước khi thực thi kiểm thử, người vận hành phải xác nhận chính xác phần mềm nào đang chạy và phần mềm đó đang sử dụng cấu hình nào. Một nhãn phiên bản như `2.8.0-rc.3` hoặc trạng thái pipeline “Success” chưa đủ để chứng minh môi trường kiểm thử đã nhận đúng mã nguồn và đúng cấu hình dự kiến. Cần nối được ba lớp thông tin: commit nguồn, bản build/artifact được tạo ra và cấu hình hiệu lực tại môi trường thực thi.

Việc xác minh này là một điều kiện đầu vào của vận hành kiểm thử. Nó giúp kết quả có thể tái lập, hỗ trợ phân tích khi test thất bại, tránh kiểm thử nhầm phiên bản và tạo bằng chứng rõ ràng khi cần chạy hồi quy hoặc điều tra defect. Bài viết trình bày cách kiểm tra theo chuỗi từ mã nguồn đến môi trường đang chạy, cách ghi nhận sai lệch và điều kiện để cho phép bắt đầu test run.

## 1. Phân biệt commit, build, artifact và cấu hình

Các khái niệm này liên quan với nhau nhưng đại diện cho những đối tượng khác nhau.

| Thành phần | Ý nghĩa | Bằng chứng nhận diện thường dùng |
|---|---|---|
| Commit | Một trạng thái cụ thể của mã nguồn trong hệ thống quản lý phiên bản. | Repository, commit SHA đầy đủ, nhánh/tag tham chiếu, nội dung thay đổi và trạng thái working tree. |
| Build | Một lần tạo phần mềm từ mã nguồn cùng công cụ, dependency và tham số build. | Build ID, pipeline run, thời điểm, builder, commit đầu vào và thông tin toolchain. |
| Artifact | Gói phần mềm cụ thể được lưu trữ hoặc triển khai, chẳng hạn binary, package hay container image. | Tên và phiên bản artifact, registry/repository, digest/checksum, chữ ký hoặc provenance nếu có. |
| Cấu hình | Các giá trị điều khiển hành vi của phần mềm trong một môi trường hoặc lần chạy. | Revision cấu hình, nguồn cấp cấu hình, phiên bản secret reference, feature flag và snapshot cấu hình hiệu lực đã được làm sạch. |

Commit xác định mã nguồn; build xác định quá trình tạo ra sản phẩm; artifact xác định gói thực tế; cấu hình xác định cách gói đó hoạt động. Hai build từ cùng commit vẫn có thể khác nhau nếu dependency, toolchain, tham số hoặc môi trường build thay đổi. Một artifact đúng cũng có thể cho kết quả khác khi feature flag, endpoint hoặc cấu hình runtime khác nhau.

Vì vậy, cần xác minh mối liên kết giữa các lớp thay vì chỉ dựa vào một chuỗi phiên bản hiển thị trên giao diện.

## 2. Xác minh commit nguồn

Mục tiêu là chứng minh bản build được tạo từ đúng repository và đúng trạng thái mã nguồn đã được phê duyệt cho đợt kiểm thử.

### 2.1. Xác định repository, nhánh và commit

Thu thập các thông tin sau:

- Tên dự án và URL hoặc định danh repository.
- Nhánh, tag hoặc release reference được dùng làm đầu vào.
- Commit SHA đầy đủ; không chỉ ghi vài ký tự đầu nếu có nguy cơ trùng hoặc khó truy xuất.
- Commit cha, thông tin merge hoặc pull request liên quan khi cần truy vết thay đổi.
- Người tạo commit, thời điểm commit và thông điệp commit để hỗ trợ điều tra.
- Danh sách thay đổi hoặc pull request đã được duyệt nằm trong phạm vi phát hành.

Nhánh và tag là các tham chiếu có thể di chuyển theo thời gian. Commit SHA mới là định danh bất biến cho trạng thái mã nguồn. Khi pipeline được kích hoạt từ nhánh release, hãy ghi lại SHA mà pipeline thực sự checkout; không suy ra SHA từ trạng thái hiện tại của nhánh sau khi build.

### 2.2. Kiểm tra trạng thái working tree và nội dung nguồn

Nếu quy trình build cho phép build trực tiếp từ checkout của repository, cần xác nhận working tree sạch hoặc ghi nhận chính xác các thay đổi cục bộ được đưa vào build. Một build từ working tree có file sửa đổi chưa commit khó truy vết nếu metadata chỉ ghi commit HEAD.

Một số lệnh Git hữu ích để thu thập bằng chứng:

```bash
# Commit hiện tại của checkout
git rev-parse HEAD

# File đã sửa, đã stage hoặc chưa được Git theo dõi
git status --short

# Metadata của commit cần xác minh
git show --no-patch --format=fuller <commit-sha>

# Trạng thái submodule nếu repository sử dụng submodule
git submodule status --recursive
```

Các lệnh trên chỉ cung cấp bằng chứng cho checkout đang được kiểm tra. Hãy đối chiếu kết quả với metadata của pipeline và chính sách build. Nếu pipeline sử dụng merge commit, generated source, submodule hoặc Git LFS, cần kiểm tra các thành phần đó đã được lấy đúng phiên bản.

### 2.3. Đối chiếu thay đổi đã được phê duyệt

Xác minh commit có chứa các pull request, ticket hoặc thay đổi dự kiến cho release. Kiểm tra các thay đổi bị loại trừ, hotfix, cherry-pick và merge bổ sung. Khi có thay đổi ngoài kế hoạch, xác định chủ sở hữu và quyết định phê duyệt trước khi tiếp tục.

Không dùng tên nhánh như `release/2.8` để kết luận rằng build chắc chắn chứa đúng thay đổi. Nhánh có thể đã nhận commit mới sau thời điểm pipeline chạy. Cần đối chiếu SHA và danh sách thay đổi thực tế với release baseline.

### 2.4. Kiểm tra dependency và thành phần được khóa phiên bản

Commit chỉ mô tả đầy đủ đầu vào build khi các dependency và thành phần ngoài repository cũng được xác định. Nhận các thông tin phù hợp với công nghệ của dự án:

- Lockfile hoặc dependency manifest và revision của chúng.
- Phiên bản compiler, runtime, SDK, package manager và công cụ build.
- Base image hoặc builder image, tốt nhất nhận diện bằng digest.
- Submodule, package nội bộ, generated code và dependency được tải từ registry.
- Tham số build có thể làm thay đổi nội dung artifact, ví dụ target platform hoặc build profile.

Nếu dependency được tham chiếu bằng version range hoặc tag có thể thay đổi, cùng một commit có thể tạo kết quả khác ở hai thời điểm. Khi đó cần dùng lockfile, digest hoặc metadata của pipeline để xác định dependency thực tế.

## 3. Xác minh build và artifact

Sau khi xác nhận commit đầu vào, hãy kiểm tra sản phẩm do pipeline tạo ra và sản phẩm đã được triển khai vào môi trường kiểm thử.

### 3.1. Đọc metadata của lần build

Với build cần kiểm thử, ghi nhận:

- Build ID hoặc số thứ tự pipeline run.
- Repository và commit SHA đầu vào.
- Nhánh/tag và pull request hoặc release liên quan.
- Workflow/job đã tạo artifact, builder và thời điểm hoàn tất.
- Phiên bản toolchain, dependency lockfile và các tham số build quan trọng.
- Trạng thái pipeline, các bước build/test/package đã chạy và kết quả.
- Tên artifact, phiên bản, vị trí lưu trữ và digest/checksum.

Trạng thái pipeline thành công chỉ xác nhận các bước được định nghĩa trong pipeline đã đạt. Nó không tự chứng minh artifact đã được triển khai lên đúng môi trường hoặc đúng cấu hình. Hãy mở metadata của lần chạy cụ thể và kiểm tra đầu vào, đầu ra thay vì chỉ dựa vào nhãn màu xanh.

### 3.2. Xác minh định danh và tính toàn vẹn của artifact

Artifact cần có định danh ổn định, không mơ hồ. Với package, ghi lại tên, version và tọa độ repository. Với container image, ghi lại registry, repository, tag và digest. Tag như `latest`, `stable` hoặc `2.8.0` có thể được trỏ sang nội dung khác; digest là cách nhận diện nội dung image chính xác hơn.

Nếu pipeline cung cấp checksum, tính checksum từ artifact nhận được và so sánh với giá trị đã công bố. Ví dụ:

```bash
sha256sum application-package.tar
```

Trên Windows PowerShell có thể dùng:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\application-package.tar
```

Giá trị checksum chỉ có ý nghĩa khi biết nó được lấy từ nguồn tin cậy và gắn với đúng artifact. Nếu dự án sử dụng chữ ký số hoặc build attestation, hãy xác minh chữ ký, danh tính builder và mối liên kết giữa attestation, commit và digest theo quy trình của tổ chức.

### 3.3. Xác nhận artifact thực sự được triển khai

Kiểm tra bản build trong registry hoặc kho artifact có đúng là bản được chọn cho đợt kiểm thử hay không. Sau đó xác minh trạng thái triển khai:

- Môi trường, namespace, cluster, máy chủ hoặc nhóm thiết bị đích.
- Deployment/release ID và thời điểm triển khai.
- Image digest hoặc package version thực tế của workload đang chạy.
- Trạng thái rollout, số replica sẵn sàng và các lần restart bất thường.
- Phiên bản schema/database migration đã áp dụng nếu ứng dụng phụ thuộc vào chúng.
- Phiên bản các service liên quan khi kết quả kiểm thử phụ thuộc vào tích hợp.

Với container, giá trị image tag trong manifest có thể không đủ để xác định image đang chạy. Khi nền tảng cung cấp image digest hoặc image ID của container, hãy thu thập giá trị runtime đó và đối chiếu với digest artifact đã phê duyệt. Với ứng dụng triển khai theo package, cần kiểm tra version hoặc checksum của package trên máy đích theo cách phù hợp với nền tảng.

Nếu ứng dụng có endpoint thông tin phiên bản, có thể dùng endpoint đó để kiểm tra commit/build ID mà tiến trình đang báo cáo. Endpoint này là một nguồn đối chiếu bổ sung; vẫn cần so sánh với metadata triển khai và artifact thực tế.

### 3.4. Kiểm tra tương thích của artifact

Xác minh artifact được tạo cho đúng hệ điều hành, kiến trúc CPU, runtime và phiên bản nền tảng của môi trường kiểm thử. Ví dụ, image dành cho `linux/arm64` không thể mặc nhiên xem là tương đương image `linux/amd64`; package biên dịch cho runtime khác phiên bản cũng có thể gây sai lệch.

Kiểm tra thêm các thành phần đi kèm như migration, static assets, schema, plugin hoặc sidecar. Nếu một thành phần được triển khai độc lập, cần ghi lại phiên bản tương ứng để có thể giải thích kết quả tích hợp.

## 4. Xác minh cấu hình của môi trường kiểm thử

Cấu hình quyết định cách ứng dụng hoạt động trong môi trường cụ thể. Cần xác minh cả cấu hình được quản lý trong repository và cấu hình hiệu lực mà tiến trình thực sự nhận được.

### 4.1. Xác định nguồn và revision cấu hình

Thu thập các nguồn cấu hình có liên quan, ví dụ:

- File cấu hình trong repository hoặc thư mục triển khai.
- Repository cấu hình riêng và commit/revision của repository đó.
- Helm values, manifest, ConfigMap, parameter store hoặc hệ thống quản lý cấu hình.
- Biến môi trường do pipeline, nền tảng triển khai hoặc runtime cấp.
- Feature flag được quản lý qua hệ thống điều khiển từ xa.
- Secret reference và phiên bản secret được cấp cho ứng dụng.
- Giá trị mặc định nằm trong artifact hoặc được ứng dụng tự sinh.

Ghi rõ nguồn nào có quyền ưu tiên khi nhiều nguồn cùng khai báo một khóa. Ví dụ, giá trị trong biến môi trường có thể ghi đè giá trị trong file cấu hình; feature flag từ dịch vụ từ xa có thể thay đổi sau khi triển khai. Nếu không hiểu thứ tự ưu tiên, người kiểm thử có thể xem nhầm file cấu hình là cấu hình đang có hiệu lực.

### 4.2. So sánh cấu hình dự kiến và cấu hình hiệu lực

Đối chiếu cấu hình được phê duyệt với cấu hình mà ứng dụng thực sự nhận được. Những nhóm giá trị thường cần kiểm tra gồm:

- Endpoint và định danh dịch vụ phụ thuộc: API, database, message broker, cache, object storage và hệ thống bên thứ ba.
- Thời gian timeout, retry, circuit breaker, connection pool và giới hạn tài nguyên.
- Feature flag, rollout percentage, tenant allowlist và chế độ thử nghiệm.
- Locale, timezone, định dạng ngày giờ, encoding và đơn vị tiền tệ nếu liên quan.
- Chính sách xác thực, quyền, issuer/audience và chế độ TLS.
- Cấu hình logging, tracing, metrics và mức log cần thiết để thu thập bằng chứng.
- Tham số nghiệp vụ như hạn mức, ngưỡng, quy tắc tính phí hoặc thời gian hiệu lực.

Với mỗi giá trị quan trọng, ghi lại giá trị mong đợi, giá trị hiệu lực, nguồn cấp và cách xác minh. Nếu có sự khác biệt, xác định đó là sai lệch ngoài ý muốn hay một override đã được phê duyệt.

### 4.3. Quản lý secret an toàn

Kiểm tra ứng dụng có tham chiếu đúng secret cho môi trường hay không, secret có tồn tại, còn hiệu lực và có quyền truy cập phù hợp hay không. Ghi lại tên tham chiếu, phiên bản hoặc định danh quản lý secret khi chính sách cho phép.

Không đưa password, token, private key, connection string chứa thông tin xác thực hoặc nội dung secret vào log, ảnh chụp, báo cáo test run hay file bằng chứng. Khi cần chứng minh secret đã được nạp, dùng trạng thái kiểm tra an toàn, tên tham chiếu, version hoặc kết quả xác thực đã loại bỏ dữ liệu nhạy cảm. Không ghi giá trị bí mật dưới dạng hash tự tạo nếu cách đó không được quy trình bảo mật cho phép.

### 4.4. Kiểm tra feature flag và cấu hình thay đổi lúc runtime

Feature flag có thể được điều khiển từ hệ thống bên ngoài và thay đổi mà không cần build hoặc deploy lại. Vì vậy, hãy xác nhận trạng thái flag tại thời điểm chạy test, phạm vi người dùng/tenant áp dụng và thời điểm lấy snapshot.

Với cấu hình có thể cập nhật động, cần xác định:

- Ứng dụng đọc cấu hình lúc khởi động hay tự làm mới theo chu kỳ.
- Có cần restart hoặc reload để nhận giá trị mới hay không.
- Tất cả replica đã nhận cùng revision chưa.
- Có khác biệt theo pod, vùng, tenant hoặc nhóm người dùng không.
- Có thể truy xuất lịch sử thay đổi để giải thích một kết quả bất thường không.

Một snapshot cấu hình được chụp trước triển khai không đủ nếu cấu hình runtime đã thay đổi sau đó. Khi kiểm thử phụ thuộc vào flag hoặc giá trị động, lưu dấu thời điểm và revision hiệu lực gần với thời điểm thực thi.

### 4.5. Phát hiện cấu hình lệch giữa các replica và môi trường

Nếu ứng dụng chạy nhiều replica, hãy kiểm tra các replica cùng chạy một artifact và nhận cấu hình tương đương. Sai lệch giữa các replica có thể khiến cùng một ca lúc đạt, lúc thất bại. Nếu có nhiều môi trường như QA, staging và pre-production, không mặc nhiên sao chép kết luận cấu hình từ môi trường này sang môi trường khác.

Các giá trị khác nhau giữa môi trường có thể là chủ ý, ví dụ endpoint sandbox và production. Điều cần xác minh là từng khác biệt đã được khai báo, phê duyệt và phù hợp với mục tiêu kiểm thử.

## 5. Quy trình xác minh trước khi bắt đầu test run

Thực hiện theo thứ tự để phát hiện sai lệch từ nguồn đến runtime.

1. **Chốt baseline:** xác định release, phạm vi thay đổi, commit SHA và revision cấu hình được phê duyệt.
2. **Kiểm tra checkout:** xác minh repository, commit thực tế, trạng thái working tree, submodule và các dependency được khóa phiên bản.
3. **Kiểm tra build:** mở đúng pipeline run, đối chiếu commit đầu vào, builder, toolchain, tham số và kết quả tạo artifact.
4. **Kiểm tra artifact:** xác nhận tọa độ lưu trữ, version, digest/checksum và chữ ký/provenance nếu có.
5. **Kiểm tra triển khai:** xác nhận môi trường đích, deployment ID, image/package đang chạy, rollout và migration liên quan.
6. **Kiểm tra cấu hình:** đối chiếu revision dự kiến với giá trị hiệu lực, feature flag, secret reference và các phụ thuộc.
7. **Kiểm tra đồng nhất:** xác minh các replica và thành phần tích hợp đang dùng đúng phiên bản/cấu hình cần thiết.
8. **Ghi nhận bằng chứng:** lưu metadata, kết quả đối chiếu, thời điểm và người xác minh vào test run hoặc hồ sơ triển khai.
9. **Đưa ra quyết định:** đánh dấu sẵn sàng, sẵn sàng có giới hạn được phê duyệt hoặc bị chặn theo tiêu chí của kế hoạch kiểm thử.

Không cần áp dụng cùng một công cụ cho mọi dự án. Hãy dùng hệ thống CI/CD, registry, nền tảng triển khai và quản lý cấu hình mà dự án đang sử dụng, miễn là thu được bằng chứng đủ để xác định trạng thái thực tế.

## 6. Ví dụ: xác minh build cho đợt kiểm thử tính năng thanh toán

Giả sử nhóm chuẩn bị kiểm thử thay đổi xử lý callback thanh toán trên môi trường QA. Release baseline chỉ rõ commit đã được duyệt, pipeline tạo container image và cấu hình QA bật tính năng callback mới.

**Bước 1 — Xác minh commit.** Người vận hành mở release record, lấy repository và commit SHA đầy đủ. Metadata của pipeline phải ghi cùng SHA. Kiểm tra pull request liên quan đã được duyệt và không có thay đổi cục bộ ngoài baseline. Nếu pipeline build từ merge commit, ghi rõ merge commit và các thay đổi được hợp nhất.

**Bước 2 — Xác minh build và image.** Ghi Build ID, pipeline run, builder image và digest container image được xuất bản. Đối chiếu digest với artifact trong registry. Nếu có attestation, kiểm tra attestation liên kết với đúng commit và digest.

**Bước 3 — Xác minh runtime.** Mở deployment record của QA, kiểm tra workload đang chạy digest đã chọn, rollout hoàn tất và các replica sẵn sàng. Kiểm tra endpoint thông tin phiên bản hoặc metadata runtime để xác nhận build ID/commit mà ứng dụng báo cáo phù hợp.

**Bước 4 — Xác minh cấu hình.** Đối chiếu revision cấu hình QA. Xác nhận callback endpoint trỏ tới sandbox, feature flag được bật cho nhóm người dùng thử nghiệm, timeout và retry theo kế hoạch. Kiểm tra secret reference đúng môi trường và còn hiệu lực mà không đọc hoặc ghi nội dung secret vào bằng chứng.

**Bước 5 — Lưu dấu vết.** Gắn commit SHA, Build ID, image digest, deployment ID, config revision, trạng thái feature flag và thời điểm xác minh vào test run. Khi ca callback thất bại, nhóm có thể kiểm tra cùng một baseline trước khi kết luận đó là defect của sản phẩm.

Nếu một replica vẫn chạy digest cũ hoặc feature flag không đồng nhất, chưa thể xem môi trường đã sẵn sàng cho bộ kiểm thử cần tính nhất quán. Ghi nhận sai lệch, yêu cầu xử lý và xác minh lại sau khi triển khai/cấu hình được đồng bộ.

## 7. Xử lý sai lệch và điều kiện chặn

Mọi sai lệch giữa baseline dự kiến và trạng thái thực tế cần được ghi nhận. Phân loại ảnh hưởng trước khi quyết định tiếp tục.

| Sai lệch | Ảnh hưởng có thể có | Hành động cần thực hiện |
|---|---|---|
| Commit SHA không khớp release baseline | Kiểm thử nhầm thay đổi hoặc thiếu thay đổi cần xác minh. | Dừng test run liên quan; xác định pipeline/deployment đúng và triển khai lại theo quy trình. |
| Working tree có thay đổi không được ghi nhận | Artifact không thể truy vết đầy đủ từ commit. | Xác định nội dung thay đổi, tạo build có provenance hợp lệ hoặc xin quyết định ngoại lệ được phê duyệt. |
| Build ID hoặc artifact digest không khớp | Không chứng minh được phần mềm đang chạy là artifact đã chọn. | Kiểm tra registry, pipeline và deployment; đồng bộ artifact rồi xác minh lại. |
| Một số replica chạy phiên bản khác | Kết quả có thể không ổn định theo request hoặc phiên chạy. | Hoàn tất rollout hoặc cô lập replica lỗi theo quyết định vận hành; kiểm tra lại tính đồng nhất. |
| Config revision hoặc giá trị hiệu lực không đúng | Hành vi ứng dụng không phản ánh điều kiện kiểm thử dự kiến. | Sửa cấu hình qua nguồn quản lý chính thức, ghi revision mới và xác minh runtime. |
| Feature flag không đúng hoặc thay đổi trong lúc chạy | Ca kiểm thử có thể đi qua nhánh chức năng khác nhau. | Chốt trạng thái flag, phạm vi áp dụng và thời điểm; chạy lại các ca bị ảnh hưởng nếu cần. |
| Secret reference sai hoặc không thể truy cập | Tích hợp có thể lỗi xác thực hoặc kết nối. | Kiểm tra quyền và phiên bản secret qua cơ chế an toàn; không đưa secret vào log. |
| Metadata hoặc bằng chứng không đủ | Không thể xác định chính xác điều kiện đã tạo ra kết quả. | Bổ sung bằng chứng trước khi kết luận hoặc ghi rõ giới hạn theo quy trình. |

Nên chặn việc bắt đầu hoặc kết luận phần kiểm thử bị ảnh hưởng khi commit/artifact không xác định được, cấu hình làm thay đổi hành vi mục tiêu chưa được xác nhận, hoặc môi trường không đáp ứng tiêu chí vào. Phần kiểm thử độc lập chỉ được tiếp tục nếu kế hoạch cho phép và phạm vi giới hạn được ghi nhận rõ.

Không tự sửa baseline để khớp với môi trường đang chạy. Mọi thay đổi phải đi qua chủ sở hữu release, cấu hình hoặc người có thẩm quyền; quyết định và revision mới phải được lưu để các thành viên dùng chung một căn cứ.

## 8. Bằng chứng cần lưu và khả năng truy vết

Một hồ sơ xác minh đủ tốt cho phép người khác trả lời được: mã nguồn nào đã được build, pipeline nào tạo artifact, artifact nào đang chạy, cấu hình nào có hiệu lực và trạng thái đó được xác nhận vào lúc nào.

Tối thiểu nên lưu:

- Release ID, repository, commit SHA và liên kết tới pull request hoặc thay đổi được duyệt.
- Build ID, pipeline run, builder/toolchain và kết quả pipeline.
- Artifact name/version, registry location, digest/checksum và kết quả xác minh chữ ký/provenance nếu có.
- Môi trường, deployment/release ID, runtime image/package ID và trạng thái rollout.
- Config repository/revision, snapshot cấu hình đã loại bỏ dữ liệu nhạy cảm, feature flag và secret reference/version.
- Phiên bản schema/migration và các dependency/service liên quan có ảnh hưởng tới kiểm thử.
- Thời điểm xác minh, người xác minh, kết quả, sai lệch và quyết định xử lý.
- Test run ID hoặc liên kết tới các ca kiểm thử sử dụng baseline này.

Nên gắn các định danh này với từng test run, hoặc với một baseline record được test run tham chiếu. Nếu build hay cấu hình thay đổi giữa đợt chạy, tạo baseline mới và chỉ rõ những ca đã chạy theo baseline cũ hoặc mới. Điều này tránh việc báo cáo gộp kết quả từ các điều kiện khác nhau mà không có giải thích.

## 9. Mẫu ghi nhận baseline build và cấu hình

Mẫu dưới đây minh họa các trường có thể lưu trong phiếu sẵn sàng hoặc metadata của test run. Các giá trị trong dấu ngoặc là chỗ cần thay bằng dữ liệu thực tế; không đưa giá trị secret vào mẫu.

```yaml
release:
  id: "<release-id>"
  environment: "<qa/staging/...>"

source:
  repository: "<repository-url-or-id>"
  branch_or_tag: "<branch-or-tag>"
  commit_sha: "<full-commit-sha>"
  working_tree: "<clean-or-approved-changes>"
  pull_requests:
    - "<change-id>"

build:
  build_id: "<pipeline-build-id>"
  pipeline_run: "<pipeline-run-url-or-id>"
  builder_version: "<builder-or-toolchain>"
  dependency_lock_revision: "<lockfile-revision>"
  artifact: "<registry/repository:version>"
  artifact_digest: "<sha256-or-image-digest>"
  provenance: "<attestation-reference-or-not-applicable>"

deployment:
  deployment_id: "<deployment-id>"
  runtime_artifact_digest: "<digest-reported-by-runtime>"
  rollout_status: "<complete/in-progress/failed>"
  schema_revision: "<schema-or-migration-version>"

configuration:
  repository_revision: "<config-revision>"
  effective_snapshot: "<sanitized-snapshot-reference>"
  feature_flags:
    payment_callback: "<enabled/disabled-and-scope>"
  secret_references:
    payment_provider: "<secret-name-and-version-reference>"

verification:
  verified_at: "<timestamp-with-timezone>"
  verified_by: "<owner-or-role>"
  evidence_location: "<evidence-link>"
  deviations: "<none-or-listed-deviations>"
  readiness: "<ready/ready-with-approved-limits/blocked>"
  test_run_id: "<test-run-id>"
```

Mẫu chỉ là bản ghi tổng hợp. Các giá trị cần được lấy từ nguồn có thẩm quyền như hệ thống quản lý mã nguồn, CI/CD, registry, nền tảng triển khai và hệ thống cấu hình. Khi một trường không áp dụng, ghi rõ `not-applicable` cùng lý do thay vì để người đọc tự đoán.

## 10. Checklist xác minh trước kiểm thử

Trước khi đánh dấu môi trường sẵn sàng, xác nhận:

- [ ] Đã chốt release baseline và phạm vi thay đổi cần kiểm thử.
- [ ] Repository, branch/tag và commit SHA đầy đủ khớp với release baseline.
- [ ] Working tree, submodule và generated/dependency inputs đã được kiểm tra hoặc ghi nhận theo quy trình.
- [ ] Build ID và pipeline run xác định được; metadata ghi đúng commit đầu vào.
- [ ] Toolchain, lockfile, builder image và tham số build quan trọng đã được ghi nhận.
- [ ] Artifact có định danh ổn định; digest/checksum khớp với nguồn đã phê duyệt.
- [ ] Artifact thực tế trên môi trường kiểm thử khớp với artifact được chọn.
- [ ] Rollout hoàn tất; các replica và thành phần cần thiết chạy đúng phiên bản.
- [ ] Schema/migration và dependency liên quan tương thích với bản build.
- [ ] Config revision và cấu hình hiệu lực khớp với điều kiện kiểm thử.
- [ ] Endpoint, timeout, retry, feature flag và phạm vi áp dụng đã được xác minh.
- [ ] Secret reference đúng môi trường, còn hiệu lực và được kiểm tra mà không làm lộ giá trị.
- [ ] Các sai lệch đã được xử lý hoặc có quyết định ngoại lệ được phê duyệt.
- [ ] Bằng chứng, thời điểm, người xác minh và liên kết test run đã được lưu.

Nếu một mục quan trọng chưa đạt, đánh dấu blocker cho phạm vi liên quan và thông báo người phụ trách. Chỉ chuyển sang thực thi khi các điều kiện bắt đầu trong kế hoạch kiểm thử được đáp ứng hoặc ngoại lệ đã được phê duyệt và ghi nhận.

## 11. Duy trì tính nhất quán trong suốt đợt kiểm thử

Việc xác minh không chỉ diễn ra một lần trước khi bắt đầu. Trong quá trình chạy, triển khai mới, thay đổi cấu hình, cập nhật feature flag, restart hoặc scale replica đều có thể làm thay đổi điều kiện thực thi.

Khi có thay đổi, hãy ghi thời điểm, revision trước/sau, phạm vi bị ảnh hưởng và test run liên quan. Đánh giá ca nào cần dừng, chạy lại hoặc thực hiện hồi quy. Với flaky test, đối chiếu build, digest, config snapshot, replica và dependency tại từng lần chạy để phân biệt lỗi sản phẩm với biến động môi trường.

Trong CI/CD, nên tự động đính kèm commit SHA, build ID, artifact digest và config revision vào kết quả pipeline/test report nếu nền tảng hỗ trợ. Các kiểm tra tự động có thể chặn pipeline khi commit không khớp, artifact thiếu digest hoặc cấu hình bắt buộc sai. Tuy vậy, người vận hành vẫn cần xem xét các thay đổi runtime và ngoại lệ có phê duyệt trước khi kết luận.

Khi commit, artifact và cấu hình được xác minh, nhóm kiểm thử có một baseline rõ ràng để chuẩn bị dữ liệu, thực thi ca, thu thập bằng chứng và phân tích thất bại. Mỗi kết quả khi đó đều có thể được liên hệ với đúng phần mềm và điều kiện đã tạo ra nó.
