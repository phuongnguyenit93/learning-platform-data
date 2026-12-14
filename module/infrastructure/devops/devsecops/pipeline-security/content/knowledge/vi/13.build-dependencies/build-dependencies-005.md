# Nhận diện gói có tên dễ nhầm hoặc nhà xuất bản không phù hợp

Pipeline CI/CD thường tải dependency từ registry công khai, registry nội bộ hoặc proxy package. Một khai báo package trông gần giống tên thư viện quen thuộc có thể là gói giả mạo, gói do publisher không liên quan phát hành hoặc gói công khai được phân giải thay cho package nội bộ. Nếu package được cài trong runner có secret, token hoặc quyền ghi artifact, mã độc trong package có thể thực thi ngay trong quá trình build.

Kẻ tấn công có thể lợi dụng lỗi đánh máy, tên gần giống, namespace tương tự hoặc sự khác nhau giữa registry nội bộ và công khai. Một package có tên hợp lệ cũng chưa chắc đến từ publisher phù hợp: tên tổ chức, repository nguồn, maintainer hoặc tài khoản phát hành có thể không liên quan đến dự án mà đội phát triển định sử dụng. Số lượt tải, mô tả đẹp hoặc version string hợp lý không đủ để chứng minh danh tính publisher.

Bảo vệ pipeline cần xác minh cả **tọa độ package** (ecosystem, namespace, tên, phiên bản và registry) lẫn **danh tính nguồn phát hành**. Cần kiểm soát registry, khóa dependency, review thay đổi, kiểm tra provenance/chữ ký và giới hạn quyền khi cài đặt. Bài học này tập trung vào cách nhận diện package có tên dễ nhầm hoặc publisher không phù hợp trước khi chúng được đưa vào build và artifact phát hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt typosquatting, combosquatting, dependency confusion và giả mạo namespace/publisher.
- Xác định tọa độ đầy đủ của package và registry mà package manager thực sự sử dụng.
- Đánh giá publisher dựa trên quyền sở hữu namespace, repository nguồn, lịch sử phát hành, chữ ký và provenance.
- Cấu hình registry và package source mapping để ngăn phân giải nhầm package nội bộ từ nguồn công khai.
- Review dependency mới và dependency bắc cầu trước khi cho phép chạy trong runner.
- Kết hợp lockfile, integrity hash, signature, provenance và security scan.
- Xử lý khi phát hiện package giả mạo hoặc publisher bị chiếm quyền.

## 1. Các kiểu nhầm lẫn package thường gặp

### Typosquatting: lợi dụng lỗi đánh máy

Kẻ tấn công phát hành package có tên gần giống package phổ biến hoặc package nội bộ. Người dùng hoặc script cài đặt có thể gõ nhầm tên và nhận mã từ publisher khác.

Ví dụ minh họa:

| Package dự định | Tên dễ nhầm | Dấu hiệu cần kiểm tra |
|---|---|---|
| `@acme/build-auth` | `@acm3/build-auth` | Ký tự gần giống trong namespace |
| `request-client` | `requests-client` | Thêm hoặc thiếu ký tự |
| `company-logger` | `company-logger-plus` | Hậu tố gợi ý đây là bản mở rộng chính thức |
| `image-parser` | `image-parsr` | Thiếu ký tự nhưng vẫn giống tên quen thuộc |

Tên gần giống không tự chứng minh có ý đồ xấu. Tuy nhiên, package mới có tên gần giống dependency đang dùng cần được xem xét trước khi chấp nhận.

### Combosquatting: ghép tên thương hiệu với từ phổ biến

Combosquatting dùng tên dự án hoặc thương hiệu kết hợp với từ như `secure`, `official`, `helper`, `plugin` hoặc `cli` để tạo cảm giác có liên quan. Ví dụ một package mang tên gần với công cụ nội bộ có thể tự mô tả là bản tích hợp chính thức dù publisher không thuộc tổ chức sở hữu dự án.

Không dựa vào mô tả, logo hoặc từ `official` trong tên. Xác minh publisher, repository nguồn và tài liệu chính thức từ kênh đã được tổ chức tin cậy.

### Dependency confusion: phân giải nhầm package nội bộ

Một tổ chức có thể dùng package nội bộ với tên không được đăng ký hoặc bảo vệ trên registry công khai. Nếu cấu hình package manager tìm nhiều registry, package công khai cùng tên có thể được chọn thay cho package nội bộ. Một số công cụ giải quyết phiên bản dựa trên tập nguồn có thể chọn bản có version cao hơn, thay vì ưu tiên registry nội bộ như người vận hành kỳ vọng.

Ví dụ:

- Repository nội bộ cần package `acme-build-config`.
- Package manager được cấu hình tìm cả registry công khai và registry nội bộ.
- Một publisher bên ngoài đăng ký package công khai cùng tên với version cao hơn.
- Job build tải package công khai và thực thi mã của publisher đó.

Rủi ro này đặc biệt đáng chú ý khi package có install script, plugin hoặc mã được thực thi trong build. Việc tên package trùng nhau không có nghĩa publisher hoặc nội dung giống nhau.

### Namespace confusion và package scope

Một hệ sinh thái có thể phân biệt package theo namespace, scope, group hoặc registry. Nếu cấu hình chỉ kiểm tra tên package mà bỏ qua namespace, package từ tổ chức khác có thể bị nhầm là package nội bộ.

Cần xác định chính xác tọa độ package:

- Ecosystem/package manager.
- Namespace, scope hoặc group.
- Tên package và phiên bản.
- Registry/source URL.
- Publisher hoặc owner.
- Digest/integrity của nội dung đã tải.

Ví dụ, `@acme/logger` và `logger` là hai tọa độ khác nhau dù tên phần cuối giống nhau. Không tự động thay package có scope bằng package không scope hoặc ngược lại.

### Homoglyph và khác biệt Unicode

Một số ký tự Unicode có hình dạng gần giống chữ Latin. Tên hiển thị có thể trông như package chính thức nhưng thực tế chứa ký tự khác. Tùy hệ sinh thái, registry có thể chuẩn hóa hoặc từ chối một số dạng tên, nhưng không nên dựa vào giao diện hiển thị để phát hiện.

Khi review package lạ:

- Xem tên ở dạng ký tự và mã Unicode nếu có nghi ngờ.
- So sánh namespace bằng định danh chuẩn của registry.
- Tránh copy tên package từ nội dung không đáng tin.
- Dùng allowlist tọa độ package đã được xác minh.

### Publisher hoặc maintainer không phù hợp

Package có thể có tên đúng nhưng publisher không đúng. Tình huống cần xem xét gồm:

- Package chuyển quyền sở hữu mà không có thông báo đáng tin cậy.
- Tài khoản maintainer mới xuất hiện ngay trước một bản phát hành bất thường.
- Repository nguồn không thuộc tổ chức hoặc dự án dự kiến.
- Metadata liên kết đến website hoặc source code không nhất quán.
- Package có lịch sử phát hành dài nhưng phiên bản mới thêm mã hoặc quyền bất thường.
- Tài khoản publisher bị chiếm quyền hoặc token phát hành bị lộ.

Không mặc định rằng package an toàn chỉ vì đã được sử dụng lâu năm. Danh tính publisher và trạng thái quyền sở hữu cần được theo dõi theo thời gian.

## 2. Xác minh tọa độ package và registry

### Không chỉ dựa vào tên ngắn

Khi một dependency được đề xuất, ghi lại tọa độ đầy đủ thay vì chỉ ghi tên:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Ecosystem | npm, PyPI, Maven, NuGet, Go, Cargo hay hệ khác? |
| Namespace/scope | Package thuộc tổ chức hoặc group nào? |
| Package name | Tên chính xác, có phân biệt hoa thường hoặc chuẩn hóa không? |
| Version | Phiên bản chính xác hay range? |
| Registry | Package được tải từ nguồn nào? |
| Publisher | Tài khoản hoặc tổ chức nào phát hành? |
| Source repository | Mã nguồn liên kết có phải repository chính thức không? |
| Integrity | Có checksum, digest hoặc lockfile hash không? |
| Provenance/signature | Có bằng chứng nguồn build và signer không? |

Một dependency khai báo trong manifest có thể được package manager phân giải qua cấu hình người dùng, biến môi trường, file cấu hình trong runner hoặc proxy. Hãy kiểm tra cấu hình thực tế tại môi trường CI, không chỉ đọc manifest trong repository.

### Xác minh nguồn phát hành độc lập

Các bước kiểm tra có thể gồm:

- Mở trang package từ registry chính thức đã được tổ chức phê duyệt.
- Xác minh namespace thuộc đúng tổ chức hoặc publisher.
- Theo liên kết source repository từ trang chính thức và đối chiếu với tài liệu dự án.
- Kiểm tra lịch sử phát hành, maintainer và thay đổi quyền sở hữu.
- So sánh metadata package với release notes và tag của source.
- Xác minh chữ ký, attestation hoặc provenance theo trust root của tổ chức.
- Kiểm tra package có bị cảnh báo, gỡ bỏ hoặc quarantine hay không.

Không dùng liên kết trong README hoặc thông báo do package lạ cung cấp làm nguồn xác minh duy nhất. Tìm nguồn chính thức qua kênh độc lập đã được tổ chức tin cậy.

### Popularity không phải bằng chứng xác thực

Số lượt tải, số sao, điểm đánh giá hoặc vị trí trong kết quả tìm kiếm có thể giúp hiểu mức độ phổ biến, nhưng không chứng minh publisher hợp lệ. Các chỉ số này có thể bị thao túng hoặc phản ánh hành vi cũ trước khi package bị chiếm quyền.

Một package ít lượt tải có thể là dependency nội bộ hợp lệ; một package phổ biến cũng có thể bị xâm nhập. Quyết định cần dựa trên tọa độ, publisher, nguồn, nội dung và bằng chứng phát hành.

## 3. Ngăn phân giải nhầm giữa registry nội bộ và công khai

### Bảo vệ namespace nội bộ

Tổ chức cần quy định namespace và tên package nội bộ, sau đó bảo vệ chúng:

- Dùng scope/group riêng cho package của tổ chức.
- Đăng ký hoặc reserve tên nội bộ trên registry phù hợp khi cần ngăn publisher khác chiếm tên.
- Dùng registry nội bộ hoặc proxy có policy thay vì để mỗi runner truy cập tùy ý nhiều registry.
- Chỉ cho phép publish vào namespace nội bộ bởi identity được ủy quyền.
- Review việc đổi namespace hoặc đổi source package như một thay đổi bảo mật.
- Kiểm tra package ID và nguồn thực tế trong lockfile.

Tên package nội bộ nên có quy ước nhất quán. Không dùng tên ngắn phổ biến hoặc tên dễ va chạm với package công khai nếu hệ sinh thái không có namespace bảo vệ.

### Cấu hình nguồn package rõ ràng

Không dựa vào thứ tự registry trong cấu hình như một ranh giới bảo mật. Một số package manager có thể truy vấn nhiều nguồn rồi chọn phiên bản phù hợp nhất; registry nội bộ không nhất thiết được ưu tiên chỉ vì được khai báo trước.

Ví dụ với npm, có thể ánh xạ scope nội bộ tới registry riêng:

```ini
@acme:registry=https://packages.example.internal/npm/
registry=https://registry.npmjs.org/
```

Cấu hình scope chỉ có ý nghĩa nếu namespace được bảo vệ và quyền publish được kiểm soát. Kiểm tra lockfile để xác nhận package scope nội bộ thực sự được lấy từ registry đã định.

Với pip, tránh dùng `extra-index-url` như cơ chế phân tách an toàn cho package nội bộ nếu nhiều index cùng được tìm kiếm. Pip có thể xét candidate từ nhiều index và chọn phiên bản phù hợp nhất. Ưu tiên một index/proxy được kiểm soát, hoặc dùng cơ chế source mapping và policy tương ứng với hệ sinh thái.

Với NuGet, dùng Package Source Mapping để ràng buộc package ID hoặc pattern với feed được phép. Với Maven, kiểm soát groupId và repository trong settings được quản lý. Với Go, quản lý nguồn module riêng tư và proxy/checksum policy theo quy định tổ chức. Cần xác minh hành vi cụ thể của package manager và phiên bản đang chạy.

### Không cho phép fallback ngoài ý muốn

Một cấu hình fallback có thể khiến package nội bộ không tìm thấy ở registry riêng rồi tự động tải từ nguồn công khai. Với namespace nhạy cảm, lỗi thiếu package nên làm build thất bại để owner xử lý; không tự động tìm package cùng tên ở nguồn khác.

- Khai báo registry/source cụ thể cho namespace.
- Chặn hoặc quarantine package mới chưa được duyệt.
- Không cho runner tự thêm registry từ biến môi trường hoặc cấu hình cá nhân.
- Dùng cấu hình package manager được quản lý và kiểm tra trong CI.
- Theo dõi URL nguồn thực tế trong lockfile và log tải dependency.
- Từ chối build nếu package nội bộ xuất hiện từ registry không được phép.

## 4. Review publisher trước khi thêm dependency

### Quy trình chấp nhận package mới

Trước khi thêm package mới vào build:

1. Xác định nhu cầu kỹ thuật và lý do không dùng thành phần đã được phê duyệt.
2. Xác minh tên, namespace, registry và publisher.
3. Xác minh source repository và mối liên hệ với publisher.
4. Review release, commit, diff và dependency bắc cầu.
5. Kiểm tra install script, plugin hook, binary hoặc mã chạy tự động.
6. Kiểm tra chữ ký, provenance, checksum và SBOM nếu có.
7. Chạy scan và kiểm thử trong sandbox không có secret.
8. Xác định quyền, network và dữ liệu mà package có thể truy cập.
9. Ghi owner, mục đích, phiên bản/pin và kết quả review.
10. Chỉ sau khi được chấp nhận mới cho phép package đi vào luồng build tin cậy.

### Những dấu hiệu cần điều tra sâu

| Dấu hiệu | Vì sao cần xem xét |
|---|---|
| Tên gần giống dependency phổ biến hoặc package nội bộ | Có thể là typosquatting hoặc nhầm namespace |
| Publisher mới, không liên quan đến dự án | Danh tính nguồn không khớp kỳ vọng |
| Repository nguồn không tồn tại hoặc không liên kết chính thức | Khó xác minh mã nguồn và quy trình phát hành |
| Package mới có version cao bất thường | Có thể lợi dụng resolver để thắng package nội bộ |
| Bản phát hành thay đổi lớn nhưng release notes mơ hồ | Nội dung có thể không tương ứng mô tả |
| Install script hoặc post-install hook mới | Mã có thể chạy ngay khi cài dependency |
| Thêm binary tải runtime từ domain lạ | Chuỗi cung ứng có thêm nguồn chưa kiểm soát |
| Maintainer hoặc quyền publish thay đổi đột ngột | Có thể là takeover hoặc thay đổi sở hữu |
| Chữ ký/provenance không khớp publisher | Bằng chứng nguồn phát hành không đáng tin |
| Package không có hoạt động bảo trì hoặc phản hồi sự cố | Khó nhận bản vá và xác minh trạng thái |

Một dấu hiệu đơn lẻ không đủ kết luận package độc hại. Hãy kết hợp bằng chứng và ghi rõ lý do chấp nhận, từ chối hoặc yêu cầu điều tra thêm.

## 5. Khóa dependency và kiểm soát nội dung được cài

### Lockfile phải phản ánh nguồn và nội dung

Sau khi xác minh package, dùng lockfile hoặc cơ chế tương đương để cố định phiên bản và integrity. Kiểm tra lockfile chứa:

- Tọa độ package đầy đủ.
- Phiên bản đã giải quyết.
- Registry/source URL nếu định dạng hỗ trợ.
- Checksum hoặc integrity hash.
- Dependency bắc cầu.
- Thông tin platform hoặc marker có ảnh hưởng đến lựa chọn package.

Commit lockfile vào repository và dùng chế độ cài đặt frozen/locked/immutable trong CI. Không tự tạo lại lockfile trong job phát hành từ manifest range.

### Kiểm tra dependency bắc cầu

Một package có publisher hợp lệ vẫn có thể kéo theo dependency từ publisher khác. Review graph để phát hiện:

- Package mới được thêm gián tiếp.
- Namespace gần giống hoặc source registry lạ.
- Phiên bản bị bỏ bảo trì hoặc có advisory.
- Dependency có install script hoặc binary.
- Thay đổi checksum mà không có lý do rõ ràng.

SCA và SBOM giúp liệt kê dependency và phát hiện lỗ hổng đã biết, nhưng không đảm bảo phát hiện package độc hại hoặc publisher giả mạo. Kết hợp kiểm tra source, provenance, behavior và policy registry.

### Cô lập quá trình cài đặt

Coi package chưa được xác minh là mã có thể thực thi. Trong bước review/canary:

- Dùng runner tạm thời và sandbox.
- Không cấp secret production hoặc quyền cloud.
- Giới hạn network egress đến registry và dịch vụ cần thiết.
- Không mount Docker socket hoặc thư mục host nhạy cảm.
- Giữ cache riêng cho package chưa tin cậy.
- Không dùng artifact được tạo từ sandbox làm artifact phát hành nếu chưa qua build và kiểm chứng chính thức.

## 6. Ví dụ: ngăn package công khai giả mạo package nội bộ

Giả sử tổ chức sử dụng package nội bộ `acme-build-config` trong workflow. Một runner được cấu hình tìm cả registry nội bộ và registry công khai. Một package công khai cùng tên được phát hành với version cao hơn. Nếu resolver chọn candidate từ registry công khai, mã của publisher bên ngoài có thể chạy trong build.

Thiết kế kiểm soát:

1. Chuyển package nội bộ sang namespace được bảo vệ, ví dụ scope `@acme`.
2. Ánh xạ scope này tới registry nội bộ được quản trị.
3. Giới hạn quyền publish namespace cho identity của build platform.
4. Cấu hình package manager trong runner từ file được quản lý, không lấy từ home directory tùy ý.
5. Dùng lockfile ghi rõ package scope, version, source và integrity.
6. Chặn fallback sang registry công khai cho namespace nội bộ.
7. Thêm CI policy kiểm tra package nội bộ không xuất hiện từ nguồn ngoài allowlist.
8. Quét dependency graph và review mọi package mới.
9. Ghi log registry/source thực tế để có thể điều tra.
10. Thử nghiệm trong repository sandbox với package trùng tên giả lập để xác nhận resolver không tải nhầm.

Cấu hình npm minh họa:

```ini
@acme:registry=https://packages.example.internal/npm/
registry=https://registry.npmjs.org/
```

Cấu hình này là một phần của giải pháp. Tổ chức còn phải bảo vệ scope, xác minh lockfile và kiểm tra nguồn package thực tế. Nếu namespace nội bộ không được quản lý hoặc một job có thể ghi đè cấu hình, mapping đơn lẻ không đủ bảo vệ.

## 7. Kiểm soát publisher và provenance

### Xác minh quan hệ giữa package, source và publisher

Một package có thể trỏ đến source repository, nhưng metadata đó do publisher khai báo và có thể sai. Hãy xác minh từ nhiều phía:

- Tài liệu chính thức của dự án có liên kết đến package registry đó không?
- Tổ chức hoặc publisher có kiểm soát namespace tương ứng không?
- Release tag/commit trong source có khớp package version không?
- Attestation có chỉ ra builder, source repository và workflow đáng tin không?
- Chữ ký có gắn với signer identity được policy chấp nhận không?
- Thay đổi maintainer có được thông báo và phê duyệt không?

Nếu package hỗ trợ provenance theo chuẩn được tổ chức chấp nhận, xác minh chữ ký và các claim về source/builder trước khi đưa vào release. Không chỉ kiểm tra rằng “có attestation”; phải kiểm tra signer và source có đúng không.

### Chữ ký không thay thế kiểm tra nội dung

Chữ ký hợp lệ chứng minh artifact được ký bởi khóa hoặc identity tương ứng. Nếu publisher bị xâm nhập, chính publisher hợp lệ có thể ký nội dung độc hại. Vì vậy cần kết hợp:

- Review diff và release notes.
- Scan lỗ hổng và malware.
- SBOM và dependency graph.
- Kiểm tra hành vi trong sandbox.
- So sánh thay đổi quyền, network và install script.
- Theo dõi advisory và trạng thái publisher.

### Thiết lập allowlist có thể kiểm toán

Với package quan trọng, duy trì policy ghi rõ:

- Package ID và namespace.
- Registry được phép.
- Publisher/source repository đã xác minh.
- Phiên bản hoặc range được phép.
- Tham chiếu bất biến và checksum.
- Trạng thái chữ ký/provenance.
- Owner và ngày review.
- Ngoại lệ, lý do và ngày hết hạn.

Allowlist cần được quản lý như code và review độc lập. Không để package mới tự được chấp nhận chỉ vì nó có tên nằm trong một pattern rộng.

## 8. Phát hiện và xử lý package giả mạo

### Tín hiệu phát hiện

Theo dõi:

- Dependency mới xuất hiện trong lockfile mà không có change request.
- Package nội bộ được tải từ registry công khai.
- Publisher, namespace hoặc source repository thay đổi.
- Package có version bất thường hoặc release mới không tương ứng source.
- Install script mới hoặc network call đến domain lạ.
- Hash/integrity thay đổi ngoài pull request đã duyệt.
- Runner tải package không nằm trong allowlist.
- Artifact hoặc SBOM có dependency không được phê duyệt.

Cảnh báo nên chứa package ID, registry, version, lockfile path, workflow run ID và owner. Không đưa secret hoặc token vào alert.

### Quy trình ứng phó

Khi nghi ngờ package giả mạo hoặc publisher bị xâm nhập:

1. Dừng các build/release đang dùng package bị ảnh hưởng.
2. Chặn package ID, version hoặc publisher trong registry proxy và policy.
3. Xác định repository, workflow, runner và khoảng thời gian đã tải package.
4. Kiểm tra log registry để xác định source URL và identity đã truy cập.
5. Đánh giá package có thể đọc secret, token, signing key hoặc credential nào.
6. Thu hồi session và xoay vòng credential có nguy cơ bị lộ.
7. Xác định artifact được build trong thời gian ảnh hưởng và digest đã phát hành.
8. Chọn package thay thế từ publisher đã xác minh hoặc quay lại bản an toàn.
9. Build lại artifact, tạo provenance/SBOM mới và chạy security gate.
10. Kiểm tra môi trường đang chạy và triển khai lại nếu artifact cũ bị ảnh hưởng.
11. Ghi nhận nguyên nhân, phạm vi, quyết định và thay đổi policy.

Không chỉ xóa package khỏi lockfile rồi tiếp tục phát hành. Cần xác định liệu mã đã được thực thi và credential có thể đã bị truy cập hay chưa.

## 9. Kiểm thử policy registry và package resolution

Thử nghiệm trên repository hoặc registry sandbox để chứng minh package manager chọn đúng nguồn:

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Có package công khai trùng tên package nội bộ | Build vẫn lấy package từ registry nội bộ hoặc thất bại đóng |
| Package có tên gần giống dependency được phê duyệt | Policy yêu cầu review hoặc từ chối |
| Package nội bộ không có trong registry được cấu hình | Build thất bại; không fallback sang public registry |
| Publisher hoặc source repository thay đổi | Cần review và xác minh lại |
| Lockfile chứa registry URL ngoài allowlist | CI policy từ chối |
| Integrity hash không khớp | Cài đặt thất bại |
| Dependency bắc cầu thêm package mới | Diff và scan phát hiện trước khi hợp nhất |
| Package có install script mới | Review và sandbox xác minh hành vi |
| Runner thử truy cập registry không được phép | Network/policy chặn và ghi log |
| Package ký bởi signer không được tin cậy | Gate từ chối package |
| Package bị quarantine sau khi đã được dùng | Build mới bị chặn và artifact liên quan được điều tra |

### Kiểm tra cả cấu hình runner

Package resolution có thể bị ảnh hưởng bởi file cấu hình người dùng, biến môi trường, proxy và cache. Test cần chạy trong image runner thực tế hoặc môi trường tương đương, với cấu hình sạch. Không chỉ chạy trên máy developer rồi kết luận CI an toàn.

## 10. Checklist review package và publisher

- [ ] Package có tọa độ đầy đủ: ecosystem, namespace, tên, version và registry.
- [ ] Tên không có dấu hiệu typosquatting, combosquatting, namespace confusion hoặc ký tự Unicode gây nhầm.
- [ ] Publisher và quyền sở hữu namespace đã được xác minh qua nguồn độc lập.
- [ ] Source repository, release, maintainer và lịch sử thay đổi phù hợp với dự án.
- [ ] Chữ ký/provenance được kiểm tra theo signer và source được tin cậy.
- [ ] Registry nội bộ và công khai được phân tách bằng scope/source mapping có kiểm soát.
- [ ] Không có fallback ngoài ý muốn cho package nội bộ.
- [ ] Lockfile ghi phiên bản, source và integrity; CI dùng chế độ frozen/locked.
- [ ] Dependency bắc cầu, install script và binary runtime đã được review.
- [ ] Package mới được cài trong sandbox không có secret production.
- [ ] CI policy chặn package ID, publisher hoặc registry ngoài allowlist.
- [ ] Có log registry/source thực tế, workflow run ID và package owner.
- [ ] Có quy trình quarantine, thu hồi credential, rebuild artifact và xử lý package bị xâm nhập.
- [ ] Allowlist có owner, ngày review và thời hạn cho ngoại lệ.

Nhận diện package có tên dễ nhầm hoặc publisher không phù hợp đòi hỏi kiểm tra cả tên, namespace, registry, danh tính nguồn phát hành và nội dung thực tế. Khi registry được kiểm soát, lockfile ghi đúng nguồn, publisher được xác minh và package mới chỉ chạy trong môi trường ít quyền trước khi được chấp nhận, pipeline giảm nguy cơ cài nhầm dependency và hạn chế tác động nếu một package bên thứ ba bị giả mạo hoặc chiếm quyền.
