# Quản lý repository mirror, proxy và kho gói nội bộ

Trong module **DEVSECOPS_PIPELINE_SECURITY**, dependency và công cụ build thường được tải từ nhiều registry, repository và máy chủ phát hành khác nhau. Nếu mỗi runner tự kết nối Internet và tự chọn nguồn tải, tổ chức khó kiểm soát package nào đã được sử dụng, khó phát hiện nguồn bị thay thế và khó tái tạo bản build khi upstream thay đổi hoặc gián đoạn.

Repository mirror, proxy và kho gói nội bộ tạo một điểm quản lý chung cho nguồn dependency. Chúng giúp giới hạn upstream được phép, ghi nhận thành phần đã tải, áp dụng chính sách namespace và phiên bản, lưu cache có kiểm soát, đồng thời hỗ trợ tính sẵn sàng của pipeline. Tuy nhiên, một mirror không tự động làm package an toàn: nếu mirror lấy dữ liệu từ nguồn độc hại, cho phép ghi đè tùy tiện hoặc bỏ qua chữ ký/provenance, nó có thể trở thành nơi phân phối dependency bị xâm nhập cho toàn tổ chức.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt repository proxy, pull-through cache, mirror đồng bộ và kho package nội bộ do tổ chức quản lý.
- Thiết kế luồng dependency chỉ đi qua nguồn upstream được phê duyệt.
- Phân tách namespace nội bộ và bên ngoài để giảm nguy cơ dependency confusion và typosquatting.
- Bảo vệ quyền đọc/ghi, xác thực, TLS, metadata, checksum, chữ ký và provenance của kho gói.
- Kiểm soát cache, replication, retention, quarantine và quy trình xử lý package độc hại.
- Tích hợp proxy/mirror vào pipeline, theo dõi hoạt động và duy trì khả năng tái tạo bản build.

## 1. Phân biệt proxy, mirror và kho gói nội bộ

Các thuật ngữ thường được dùng thay thế nhau, nhưng chức năng và rủi ro vận hành có khác biệt:

| Mô hình | Cách hoạt động | Mục đích chính | Rủi ro cần kiểm soát |
|---|---|---|---|
| Repository proxy | Runner yêu cầu package qua một endpoint; proxy truy vấn upstream theo policy và chuyển kết quả về | Kiểm soát nguồn, xác thực, ghi log và áp dụng policy | Proxy có thể chuyển tiếp nguồn chưa được phê duyệt hoặc trả nội dung cache cũ. |
| Pull-through cache | Proxy lưu bản sao khi package được yêu cầu lần đầu, sau đó phục vụ lại từ cache | Giảm tải upstream, tăng tốc và hỗ trợ khi upstream gián đoạn | Cache poisoning, stale metadata và package bị xóa/thu hồi ở upstream nhưng vẫn còn trong cache. |
| Mirror đồng bộ | Đồng bộ một tập package hoặc repository từ upstream theo lịch hoặc sự kiện | Tạo bản sao có kiểm soát và hỗ trợ khả năng sẵn sàng | Đồng bộ sai phạm vi, trễ cập nhật, mất metadata hoặc chữ ký. |
| Kho package nội bộ | Tổ chức lưu và quản lý package do mình tạo hoặc đã tiếp nhận/phê duyệt | Phân phối package nội bộ, artifact phát hành và dependency được quản lý | Ghi đè package, quyền publish quá rộng và thiếu truy vết nguồn gốc. |
| Kho artifact phát hành | Lưu binary/image/package được tạo bởi pipeline nội bộ, thường kèm digest và bằng chứng build | Chuyển artifact đã kiểm tra qua các môi trường | Artifact bị thay thế, thiếu provenance hoặc promotion không giữ nguyên digest. |

Một tổ chức có thể kết hợp nhiều mô hình. Ví dụ, proxy truy cập upstream công khai, mirror lưu các package được sử dụng thường xuyên, kho nội bộ lưu package do nhóm phát triển tạo ra và registry phát hành lưu artifact đã qua security gate. Cần định nghĩa rõ vai trò của từng endpoint để pipeline không vô tình dùng kho cache như kho phát hành hoặc dùng kho phát hành như một nguồn dependency không kiểm soát.

## 2. Vì sao cần một luồng nguồn dependency tập trung

Khi runner truy cập trực tiếp Internet, mỗi job có thể chọn registry khác nhau, tải cùng package từ nhiều nguồn và bỏ qua chính sách của tổ chức. Điều này gây khó khăn cho kiểm toán và phản ứng sự cố.

Một proxy/mirror được quản lý có thể hỗ trợ:

- **Kiểm soát upstream:** chỉ cho phép registry, domain, repository và namespace đã được phê duyệt.
- **Quan sát:** ghi nhận package, phiên bản, digest, upstream, danh tính yêu cầu và thời điểm tải.
- **Tái lập:** giữ lại package và metadata đã dùng để build, giảm phụ thuộc vào khả năng tồn tại của upstream.
- **Bảo vệ mạng:** runner chỉ cần truy cập endpoint nội bộ thay vì nhiều registry công khai.
- **Kiểm soát quyền:** tách quyền đọc dependency, publish package nội bộ và quản trị repository.
- **Phản ứng sự cố:** cách ly package nghi độc hại, chặn phiên bản hoặc nguồn bị xâm nhập ở một điểm chính sách.
- **Tính sẵn sàng:** phục vụ package đã cache khi upstream chậm hoặc tạm thời không khả dụng.

Các lợi ích này chỉ đạt được nếu runner thực sự bị buộc đi qua proxy. Nếu job vẫn có thể gọi registry công khai trực tiếp, policy ở proxy có thể bị bỏ qua. Cần kết hợp cấu hình package manager, DNS, firewall, egress proxy và kiểm soát mạng.

## 3. Thiết kế luồng upstream được phê duyệt

Trước khi cấu hình proxy, lập danh sách nguồn upstream hợp lệ theo hệ sinh thái và loại thành phần. Không nên cho phép mọi domain HTTPS chỉ vì registry có thể đổi hostname hoặc dùng CDN.

Một hồ sơ upstream cần ghi nhận:

- Nhà cung cấp và hệ sinh thái package.
- Hostname, endpoint, repository path và namespace được phép.
- Cách xác thực và loại credential cần dùng.
- Cơ chế TLS và yêu cầu certificate validation.
- Quy tắc redirect, CDN và domain phụ được chấp nhận.
- Metadata, checksum, chữ ký hoặc provenance có thể lấy từ nguồn.
- Người sở hữu tích hợp, mức độ quan trọng và quy trình xử lý khi upstream bị xâm nhập.
- Điều kiện đồng bộ, cache, retention và cách thu hồi package.

### Allowlist theo nguồn và namespace

Chỉ cho phép những registry và namespace đã được phê duyệt. Ví dụ, package nội bộ thuộc namespace `@company` phải được phân giải từ registry nội bộ; package bên ngoài chỉ được lấy từ proxy công khai đã cấu hình. Không để package manager âm thầm fallback sang registry khác khi package không tìm thấy ở nguồn mong muốn.

Allowlist nên phân biệt:

- Registry/host được phép.
- Namespace hoặc group được phép trên từng registry.
- Package cụ thể bị cấm hoặc cần quarantine.
- Quyền đọc và ghi theo project/team.
- Upstream nào được dùng làm nguồn cho từng loại package.

Một allowlist chỉ chứa hostname có thể chưa đủ. Cùng một registry có thể chứa namespace của tổ chức và namespace công khai; cần kiểm soát thứ tự ưu tiên và cách giải quyết tên package.

### Kiểm soát redirect và kết nối ra ngoài

Proxy nên xác thực redirect theo policy. Không tự động đi theo redirect tới domain bất kỳ, nhất là khi package manager hoặc downloader không kiểm tra host đích. Với môi trường có egress proxy, chỉ cho phép runner kết nối tới proxy và các endpoint quản trị cần thiết; proxy mới là thành phần được phép truy cập upstream.

TLS phải xác minh certificate chain và hostname. Không tắt xác minh TLS để khắc phục lỗi kết nối. Nếu tổ chức dùng TLS inspection hoặc CA nội bộ, cần phân phối CA qua cấu hình được quản lý và bảo vệ private key của CA.

## 4. Phân tách package nội bộ và package bên ngoài

Dependency confusion xảy ra khi một công cụ phân giải package lấy package từ namespace/registry không mong muốn thay vì package nội bộ dự kiến. Kẻ tấn công có thể đăng ký package công khai trùng tên với package riêng hoặc khai thác thứ tự ưu tiên registry.

Các biện pháp giảm thiểu:

- Dành namespace rõ ràng cho package nội bộ, chẳng hạn scope hoặc group riêng.
- Cấu hình package source mapping để namespace nội bộ chỉ được lấy từ registry nội bộ.
- Không dùng cùng tên package giữa private namespace và public registry nếu có thể tránh.
- Đặt registry nội bộ làm nguồn có thẩm quyền cho package nội bộ; không fallback ra Internet khi package không tìm thấy.
- Bảo vệ quyền tạo namespace, package và quyền publish.
- Kiểm tra package metadata, owner và nguồn upstream trước khi đưa vào kho nội bộ.
- Ghi nhận nguồn ban đầu khi mirror package để tránh mất dấu upstream.

Ví dụ nguyên tắc mapping:

| Namespace/package | Nguồn được phép | Fallback |
|---|---|---|
| `@company/*` | Registry nội bộ của tổ chức | Không fallback sang public registry. |
| `org.example:*` | Maven repository nội bộ đã cấu hình | Không dùng repository công khai thay thế khi thiếu artifact nội bộ. |
| Package bên ngoài được duyệt | Proxy npm/PyPI/Maven nội bộ | Chỉ proxy được chỉ định mới truy cập upstream. |
| Package thử nghiệm | Kho sandbox riêng | Không được resolve từ job phát hành production. |

Không coi việc đặt registry nội bộ ở vị trí đầu danh sách là đủ. Một số package manager có quy tắc fallback, scope mapping hoặc nhiều repository khác nhau. Cần kiểm tra hành vi phân giải thực tế bằng test âm tính: cố tình tạo package cùng tên ở nguồn không được phép và xác nhận pipeline không tải nhầm.

## 5. Bảo vệ quyền đọc, ghi và quản trị kho gói

Kho package nội bộ là tài sản quan trọng trong chuỗi cung ứng. Nếu một token có thể ghi đè package đã phát hành hoặc quản trị toàn registry, việc chiếm token có thể làm thay đổi dependency của nhiều dự án.

Tách các vai trò:

| Vai trò | Quyền phù hợp | Quyền không nên có mặc định |
|---|---|---|
| Consumer/reader | Đọc package trong namespace cần thiết | Publish, xóa, thay đổi quyền hoặc cấu hình upstream. |
| Package publisher | Publish vào namespace/project được giao | Ghi package của team khác, xóa version, quản trị registry. |
| Repository curator | Duyệt, quarantine, promote hoặc đồng bộ package theo policy | Sửa audit log hoặc cấp quyền admin không kiểm soát. |
| Registry administrator | Cấu hình hệ thống, upstream, retention và quyền | Sử dụng credential admin trong job build thông thường. |
| Security/audit reviewer | Đọc metadata, log, chữ ký và quyết định policy | Ghi package hoặc thay đổi nội dung artifact. |

Áp dụng các nguyên tắc:

- Xác thực riêng cho từng người và workload; không chia sẻ tài khoản quản trị.
- Dùng token ngắn hạn hoặc workload identity khi registry hỗ trợ.
- Giới hạn token reader chỉ đọc, publisher chỉ ghi namespace cụ thể.
- Tách quyền publish khỏi quyền delete/overwrite.
- Bật immutable version hoặc chính sách ngăn ghi đè package đã phát hành khi nền tảng hỗ trợ.
- Yêu cầu review hoặc promotion có phê duyệt cho package nhạy cảm.
- Ghi audit mọi thao tác publish, delete, overwrite, permission change và upstream change.
- Bảo vệ tài khoản quản trị bằng MFA/SSO và quy trình break-glass có kiểm toán.

## 6. Kiểm soát cache và ngăn cache poisoning

Cache tăng tốc build nhưng có thể giữ nội dung cũ hoặc nội dung bị đầu độc. Nếu cache key quá rộng, job từ pull request có thể ghi cache mà job release tin cậy sử dụng. Nếu cache không gắn với digest, người vận hành khó biết nội dung thực tế được lấy từ đâu.

Các nguyên tắc cache an toàn:

- Chỉ cache dữ liệu dependency có thể tái tạo và đã được xác minh; không cache secret hoặc credential.
- Phân vùng cache theo repository, package manager, lockfile, kiến trúc và mức độ tin cậy.
- Không cho job không tin cậy ghi cache mà job publish/deploy tin cậy đọc như nguồn đầu vào.
- Dùng cache key có digest lockfile hoặc input manifest; không dựa riêng vào tên nhánh.
- Xác minh checksum/digest sau khi lấy từ cache nếu hệ sinh thái hỗ trợ.
- Có retention và cơ chế xóa cache khi phát hiện package bị xâm nhập.
- Ghi nhận nguồn tạo cache, thời điểm, runner identity và policy.
- Tránh dùng cache làm nguồn phát hành hoặc thay thế registry bất biến.

### Cache miss và fallback

Khi cache miss, proxy có thể tải từ upstream. Đây là thời điểm cần áp dụng đầy đủ policy về nguồn, xác thực, chữ ký và checksum. Không tự động bỏ qua xác minh để giữ tốc độ build.

Khi cache hit, vẫn cần bảo đảm cache thuộc đúng namespace và trust tier. Một cache entry có thể đã được tạo bởi job khác hoặc từ thời điểm policy cũ. Với package quan trọng, lưu digest và xác minh lại trước khi sử dụng.

### Xử lý cache bị nghi đầu độc

Khi có dấu hiệu cache poisoning:

1. Ngừng phục vụ hoặc cách ly cache key/namespace liên quan.
2. Xác định các job, repository và artifact đã sử dụng entry đó.
3. Giữ lại metadata và log để điều tra nguồn tạo cache.
4. Xóa hoặc làm mất hiệu lực entry bị ảnh hưởng theo quy trình.
5. Tải lại package từ upstream đã xác minh, kiểm tra digest/chữ ký và build lại khi cần.
6. Thu hẹp quyền ghi cache và tách trust tier nếu phát hiện luồng ghi không phù hợp.

## 7. Bảo toàn checksum, chữ ký và provenance qua mirror

Mirror không được làm mất bằng chứng nguồn gốc. Khi sao chép package từ upstream, cần lưu digest của nội dung, metadata phiên bản, chữ ký, attestation và thông tin upstream. Nếu định dạng hoặc registry không hỗ trợ giữ nguyên mọi metadata, lưu bằng chứng trong kho audit liên kết bằng digest.

Khi tiếp nhận package:

1. Xác định upstream và package/version cụ thể.
2. Tải artifact cùng metadata/chữ ký từ nguồn được phép.
3. Xác minh checksum với giá trị tham chiếu tin cậy.
4. Xác minh chữ ký và danh tính ký nếu nhà phát hành cung cấp.
5. Xác minh provenance/attestation nếu có, bao gồm subject digest, source và builder.
6. Quét lỗ hổng, malware và license theo policy.
7. Đưa package vào trạng thái quarantine hoặc approved.
8. Khi promote vào kho dùng chung, giữ digest và liên kết tới bằng chứng ban đầu.

Không ký lại package bên thứ ba bằng khóa của tổ chức theo cách khiến người dùng hiểu nhầm rằng tổ chức là nhà phát hành gốc. Nếu tổ chức tạo attestation nội bộ về quá trình tiếp nhận hoặc kiểm tra, phải phân biệt rõ loại bằng chứng đó với chữ ký/provenance do upstream phát hành.

### Không thay đổi bytes trong quá trình mirror

Mirror nên lưu đúng nội dung đã xác minh. Nếu hệ thống nén lại, chỉnh metadata hoặc chuyển định dạng, digest sẽ thay đổi; cần ghi nhận mối liên hệ giữa bản gốc và bản chuyển đổi, đồng thời tạo bằng chứng mới phù hợp. Không dùng digest upstream để xác nhận một file đã bị biến đổi.

## 8. Quarantine và promotion package

Không nên đưa mọi package mới tải về vào kho được mọi pipeline sử dụng ngay lập tức. Một mô hình tiếp nhận có trạng thái giúp kiểm soát thành phần mới hoặc bị nghi ngờ.

Các trạng thái tham khảo:

| Trạng thái | Ý nghĩa | Ai có thể sử dụng |
|---|---|---|
| Fetched | Đã tải từ upstream, chưa hoàn tất kiểm tra | Chỉ hệ thống kiểm tra/quarantine. |
| Quarantined | Đang chờ xác minh hoặc có cảnh báo | Nhóm curator/security theo quyền đọc giới hạn. |
| Approved | Đạt policy hoặc có ngoại lệ hợp lệ | Pipeline thuộc phạm vi được phép. |
| Deprecated | Không khuyến nghị dùng phiên bản này | Dự án hiện hữu theo kế hoạch chuyển đổi; không thêm mới. |
| Blocked | Bị cấm do compromise, malware, license hoặc policy | Không pipeline nào được phép tải để build. |
| Revoked | Đã bị thu hồi sau khi từng được phê duyệt | Chỉ phục vụ điều tra/forensics nếu policy cho phép. |

Promotion từ quarantine sang approved cần dựa trên kết quả xác minh và quyết định có owner. Một package có chữ ký hợp lệ vẫn có thể bị quarantine nếu có advisory về compromise hoặc policy không chấp nhận phiên bản đó. Ngược lại, package thiếu chữ ký có thể chỉ được dùng theo exception có thời hạn và kiểm soát bù trừ.

Khi package đã được dùng trong build, việc chuyển trạng thái sang blocked/revoked cần kích hoạt rà soát các artifact phụ thuộc vào package đó. Cần truy vấn SBOM, build manifest hoặc dependency graph để xác định phạm vi ảnh hưởng.

## 9. Cấu hình package manager trỏ về nguồn nội bộ

Runner cần được cấu hình để sử dụng proxy/mirror được phê duyệt. Cấu hình nên được quản lý tập trung, có review và được áp dụng nhất quán trong image runner hoặc pipeline template.

### npm

Ví dụ cấu hình registry nội bộ:

```ini
registry=https://packages.example.internal/repository/npm-proxy/
@company:registry=https://packages.example.internal/repository/npm-internal/
always-auth=true
```

Token nên được cấp qua secret manager hoặc environment của đúng job, không ghi trực tiếp vào `.npmrc` được commit. Với package nội bộ, scope `@company` phải được ánh xạ rõ ràng; không để public registry cung cấp package thay thế khi package nội bộ bị thiếu.

### Python/pip

Có thể cấu hình index nội bộ qua tham số hoặc file cấu hình được quản lý:

```bash
python -m pip install \
  --index-url https://packages.example.internal/repository/pypi/simple \
  --require-hashes \
  -r requirements.txt
```

`--require-hashes` yêu cầu hash cho các package theo định dạng requirements phù hợp. Không nhúng username/password vào URL vì URL có thể xuất hiện trong process list hoặc log. Tránh thêm `--extra-index-url` một cách tùy tiện; nhiều index có thể tạo đường dependency confusion nếu package name trùng nhau.

### Maven

Maven có thể dùng `settings.xml` với mirror cho repository được phép. Credential nên được cấp qua secret store và file settings nằm ngoài source/artifact:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>internal-mirror</id>
      <mirrorOf>*</mirrorOf>
      <url>https://packages.example.internal/repository/maven-group/</url>
    </mirror>
  </mirrors>
</settings>
```

Ví dụ dùng `mirrorOf` để điều hướng repository qua một endpoint nội bộ. Cần kiểm tra quy tắc mirror, repository plugin và repository khai báo trong project để chắc chắn không có đường tải ngoài proxy. Không commit credential vào `settings.xml`.

### Docker/OCI

Runner nên pull image qua registry mirror được quản lý hoặc dùng cấu hình daemon/runtime tương ứng. Với image quan trọng, vẫn tham chiếu digest:

```text
registry.example.internal/proxy/docker/library/alpine@sha256:<DIGEST>
```

Đường dẫn chỉ là ví dụ. Cấu hình mirror phụ thuộc container runtime; hãy xác minh runner không thể pull trực tiếp từ registry ngoài nếu policy yêu cầu đi qua proxy. Mirror phải giữ metadata và hỗ trợ xác minh chữ ký/attestation theo cách phù hợp.

### NuGet và Go

NuGet có thể dùng package source mapping để giới hạn package ID vào feed cụ thể. Go có thể dùng module proxy nội bộ và checksum database được phê duyệt. Trong cả hai trường hợp, cần kiểm tra fallback, namespace và nguồn checksum; không cho phép package manager tự chọn nguồn ngoài khi internal source không tìm thấy package thuộc namespace riêng.

Các ví dụ trên minh họa hướng cấu hình. Cần xác nhận cú pháp và hành vi với phiên bản package manager đang sử dụng, đặc biệt là cách giải quyết nhiều source, credential và redirect.

## 10. Bảo vệ endpoint proxy và registry

Proxy/mirror là điểm tập trung có thể bị tấn công để phân phối package sai hoặc làm gián đoạn pipeline. Bảo vệ nó như một dịch vụ hạ tầng quan trọng.

### Xác thực và phân quyền

- Yêu cầu xác thực cho cả người dùng và workload; không để endpoint publish nội bộ mở cho mọi mạng.
- Dùng danh tính riêng cho consumer, publisher, curator và administrator.
- Giới hạn quyền đọc theo repository/namespace khi nền tảng hỗ trợ.
- Giới hạn quyền ghi theo project/team và tách khỏi quyền xóa hoặc quản trị.
- Dùng token ngắn hạn, mTLS hoặc workload identity nếu phù hợp.
- Xoay vòng credential, thu hồi tài khoản cũ và audit lần truy cập.

### TLS và mạng

- Bắt buộc HTTPS/TLS; xác minh hostname và certificate chain.
- Dùng private network hoặc service endpoint phù hợp; không công khai registry nội bộ nếu không cần.
- Hạn chế ingress từ runner subnet và nhóm quản trị.
- Hạn chế egress từ proxy tới upstream allowlist.
- Bảo vệ DNS, certificate, private key và CA nội bộ.
- Theo dõi certificate sắp hết hạn, lỗi TLS và kết nối tới domain ngoài policy.

### Hệ thống và dữ liệu lưu trữ

- Vá OS, runtime, database và phần mềm repository manager.
- Tách storage package khỏi hệ thống điều khiển; giới hạn quyền truy cập bucket/volume.
- Mã hóa dữ liệu lưu trữ và backup theo chính sách.
- Bảo vệ audit log khỏi sửa/xóa bởi tài khoản publisher thông thường.
- Có backup, kiểm tra khôi phục và kế hoạch khôi phục sau sự cố.
- Theo dõi dung lượng, latency, cache hit/miss, lỗi upstream và hàng đợi đồng bộ.

## 11. Quản lý metadata, cache và retention

Metadata là một phần của tính toàn vẹn chuỗi cung ứng. Nếu mirror chỉ giữ file mà bỏ version, checksum, chữ ký hoặc thông tin upstream, người tiêu thụ có thể không xác minh được nguồn gốc.

Mỗi package nên gắn với:

- Tên chuẩn, namespace, phiên bản và hệ sinh thái.
- Upstream gốc, thời điểm tải và danh tính yêu cầu.
- Digest của bytes được lưu.
- Checksum upstream và kết quả đối chiếu.
- Chữ ký/attestation reference và kết quả xác minh.
- Trạng thái quarantine/approved/blocked/revoked.
- SBOM hoặc thông tin dependency liên quan nếu có.
- Chính sách retention, ngày hết hạn và owner.

### Retention và xóa package

Không nên xóa package chỉ dựa vào cache age nếu nó còn cần để tái tạo bản build hoặc điều tra sự cố. Xây dựng retention theo loại dữ liệu: cache tạm có thể ngắn; package phát hành và bằng chứng build cần lưu theo yêu cầu vận hành/tuân thủ; package bị thu hồi có thể cần giữ bản cách ly để phân tích nhưng không cho pipeline sử dụng.

Khi xóa package, lưu metadata và digest theo chính sách. Với package đã phát hành, cân nhắc tác động tới dự án phụ thuộc và khả năng rollback. Không cho publisher thông thường tự xóa phiên bản đã được dùng trong production.

## 12. Tính sẵn sàng và khả năng tái tạo bản build

Mirror và proxy giúp giảm phụ thuộc vào upstream nhưng cần có thiết kế vận hành phù hợp. Một điểm lỗi đơn có thể làm dừng toàn bộ build; cache không đầy đủ có thể khiến pipeline không chạy được khi upstream gián đoạn.

Các biện pháp:

- Triển khai proxy/mirror theo mô hình có khả năng chịu lỗi và backup.
- Giám sát latency, tỷ lệ lỗi, cache hit, upstream health và dung lượng.
- Lưu các package/toolchain quan trọng theo digest để tái tạo bản build.
- Đồng bộ package theo lịch và xác minh sau đồng bộ; không đồng bộ mọi package không cần thiết.
- Có quy trình khôi phục khi upstream mất, domain bị chặn hoặc registry nội bộ gặp sự cố.
- Giữ manifest đầu vào của build gồm version, digest, nguồn và toolchain.
- Không chuyển sang nguồn Internet tùy ý như một fallback tự động khi proxy lỗi.
- Kiểm thử khôi phục từ backup và chạy build tái lập định kỳ.

Nếu cần chế độ khẩn cấp cho phép truy cập upstream trực tiếp, hãy dùng quy trình break-glass: danh tính có thẩm quyền, phạm vi package/domain cụ thể, thời hạn ngắn, logging đầy đủ và hậu kiểm. Không để runner tự bỏ qua proxy khi kết nối thất bại.

## 13. Giám sát và audit hoạt động repository

Audit log cần đủ để xác định ai đã tải, publish, xóa, promote hoặc thay đổi policy của package.

Các sự kiện cần ghi:

- Danh tính người dùng/workload và nguồn xác thực.
- Package, namespace, version, digest và repository.
- Upstream được truy vấn và kết quả trả về.
- Thời điểm cache miss/hit, đồng bộ và promotion.
- Kết quả checksum, chữ ký, provenance và security scan.
- Publish, overwrite, delete, quarantine, unblock và revoke.
- Thay đổi permission, token, upstream, mirror rule và retention.
- IP/runner identity, request ID và workflow/run ID nếu có.

Gửi log tới hệ thống độc lập, giới hạn quyền sửa/xóa và đồng bộ thời gian. Cảnh báo khi xuất hiện package mới trong namespace nội bộ từ nguồn công khai, publisher mới có quyền ghi, version đã phát hành bị ghi đè, upstream thay đổi ngoài dự kiến hoặc package bị truy cập từ runner không thuộc phạm vi.

### Chỉ số vận hành và bảo mật

- Tỷ lệ build sử dụng nguồn nội bộ so với truy cập upstream trực tiếp.
- Tỷ lệ cache hit và lỗi upstream.
- Số package/version được quarantine, block hoặc revoke.
- Số package nội bộ có nguồn upstream chưa xác định.
- Số lần checksum/chữ ký/provenance không khớp.
- Số tài khoản publisher/admin và quyền ghi rộng.
- Số package bị ghi đè hoặc xóa sau khi phát hành.
- Thời gian từ advisory/compromise notice tới khi package bị chặn.
- Tỷ lệ package phát hành có digest, SBOM và provenance liên kết.

## 14. Xử lý package hoặc upstream bị xâm nhập

Khi upstream thông báo compromise, checksum thay đổi bất thường hoặc package có dấu hiệu độc hại, cần ngăn package tiếp tục được phân phối và xác định các bản build bị ảnh hưởng.

1. **Cách ly:** chuyển package/version sang quarantine hoặc blocked; ngăn cache/proxy trả phiên bản đó cho job mới.
2. **Xác minh:** kiểm tra upstream, digest, chữ ký, provenance, thời điểm phát hành và thông báo của nhà cung cấp.
3. **Xác định phạm vi:** truy vấn log tải package, cache, build manifest, SBOM và artifact registry.
4. **Đánh giá artifact:** xác định binary/image/package nào đã chứa dependency; kiểm tra chữ ký/provenance và lần deploy liên quan.
5. **Thu hồi credential:** nếu publisher, token hoặc registry bị xâm nhập, thu hồi credential và rà soát quyền ghi/admin.
6. **Làm sạch cache:** xóa hoặc vô hiệu hóa entry bị ảnh hưởng, giữ bằng chứng cần thiết cho điều tra.
7. **Build lại:** dùng phiên bản an toàn từ nguồn đã xác minh, tạo digest/provenance mới và chạy security gate.
8. **Triển khai và thông báo:** theo quy trình incident/release, ghi nhận artifact thay thế và target bị ảnh hưởng.
9. **Khắc phục gốc:** sửa upstream allowlist, namespace mapping, permission, mirror sync hoặc kiểm soát xác minh đã thất bại.

Không chỉ xóa package khỏi giao diện registry. Bản sao có thể còn trong cache, mirror phụ, runner workspace, artifact hoặc image. Cần truy vết theo digest và nguồn để xác định nơi cần cách ly.

## 15. Checklist quản lý mirror, proxy và kho gói nội bộ

- [ ] Đã phân biệt proxy, pull-through cache, mirror đồng bộ, kho package nội bộ và kho artifact phát hành.
- [ ] Upstream, domain, repository và namespace được allowlist; redirect và TLS được xác minh.
- [ ] Runner được cấu hình đi qua nguồn nội bộ; egress trực tiếp tới registry ngoài bị giới hạn theo policy.
- [ ] Namespace package nội bộ được ánh xạ riêng và không fallback sang public registry.
- [ ] Quyền reader, publisher, curator và administrator được tách; token có scope hẹp.
- [ ] Package đã phát hành không thể bị ghi đè/xóa bởi publisher thông thường nếu policy yêu cầu bất biến.
- [ ] Cache được phân vùng theo repository/trust tier, không chứa secret và không dùng làm nguồn phát hành.
- [ ] Cache miss áp dụng đầy đủ xác minh; cache hit vẫn kiểm tra namespace, digest và nguồn tạo.
- [ ] Checksum, chữ ký và provenance được giữ lại hoặc liên kết qua digest sau khi mirror.
- [ ] Package mới được quarantine/kiểm tra trước promotion; trạng thái blocked/revoked ngăn phân phối.
- [ ] Metadata lưu upstream, version, digest, signer, attestation, policy và thời điểm xác minh.
- [ ] TLS, authentication, storage, backup, retention và audit log được bảo vệ.
- [ ] Có kiểm thử dependency confusion, fallback, redirect, cache poisoning và quyền publisher.
- [ ] Có quy trình xử lý upstream compromise, thu hồi package và truy vết artifact phụ thuộc.
- [ ] Có kế hoạch tính sẵn sàng, khôi phục và tái tạo bản build mà không bỏ qua proxy/policy.

Nếu một mục chưa đạt, ghi rõ hệ sinh thái, upstream, namespace, quyền, cache hoặc package bị ảnh hưởng, owner và biện pháp khắc phục. Ưu tiên các đường cho phép package công khai thay thế package nội bộ, publisher ghi đè artifact hoặc runner truy cập registry ngoài policy.

## Kết luận

Repository mirror, proxy và kho gói nội bộ giúp tổ chức kiểm soát nguồn dependency, quan sát hoạt động tải, tăng khả năng tái tạo và giảm phụ thuộc vào upstream. Chúng chỉ tạo ra ranh giới bảo mật khi upstream và namespace được allowlist, quyền đọc/ghi được tách, cache không bị dùng chéo giữa các trust tier, và checksum/chữ ký/provenance được bảo toàn qua quá trình mirror. Hãy quarantine package mới, fail closed khi bằng chứng bắt buộc không hợp lệ, lưu audit theo digest và có quy trình xử lý package bị xâm nhập. Khi runner chỉ sử dụng nguồn nội bộ đã được quản lý, pipeline có thể kiểm soát tốt hơn thành phần nào được đưa vào build và artifact nào đủ điều kiện phát hành.
