# Giới hạn phụ thuộc vào mạng, thời gian và trạng thái máy chạy

Trong module **DEVSECOPS_PIPELINE_SECURITY**, một bản dựng chỉ có thể được kiểm chứng và tái tạo đáng tin cậy khi các đầu vào ảnh hưởng đến kết quả được xác định rõ. Source code là một phần của đầu vào; dependency, toolchain, dữ liệu tải qua mạng, thời gian hệ thống, locale, đường dẫn workspace, cache, file còn sót và cấu hình máy chạy cũng có thể làm thay đổi artifact.

Nếu một build âm thầm tải phiên bản dependency mới, đọc cấu hình từ home directory của runner, lấy dữ liệu thời gian thực từ API hoặc phụ thuộc vào file do job trước để lại, hai lần chạy cùng commit vẫn có thể tạo kết quả khác nhau. Các phụ thuộc ẩn này cũng mở ra đường tấn công: upstream có thể bị xâm nhập, cache có thể bị đầu độc, metadata service có thể cấp credential hoặc runner dùng chung có thể mang trạng thái độc hại từ job trước.

Mục tiêu của bài học là làm cho quá trình build có đầu vào được khai báo, mạng được kiểm soát, thời gian được chuẩn hóa và môi trường thực thi sạch. Khi cần truy cập mạng, pipeline phải lấy dữ liệu qua nguồn đã xác minh, ghi lại digest và đưa dữ liệu đó thành đầu vào cố định. Build sau đó nên chạy trong môi trường hạn chế hoặc không có mạng nếu công cụ và quy trình cho phép.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện phụ thuộc không xác định từ mạng, đồng hồ hệ thống và trạng thái runner.
- Phân biệt bước thu thập dependency có kiểm soát với bước build sử dụng đầu vào đã cố định.
- Chuẩn hóa timestamp, timezone, locale, đường dẫn, biến môi trường và metadata ảnh hưởng artifact.
- Thiết kế runner sạch, ephemeral, không kế thừa workspace, process, credential hoặc cache không đáng tin.
- Sử dụng cache theo cách có thể kiểm tra nguồn gốc và không làm rò rỉ trạng thái giữa các trust tier.
- Thiết lập kiểm soát network egress, proxy, mirror và chế độ offline phù hợp.
- Kiểm thử build trên môi trường sạch và điều tra sai khác giữa các lần chạy.

## 1. Ba nhóm phụ thuộc ẩn

Các yếu tố làm build thay đổi có thể chia thành ba nhóm lớn. Một số dự án chịu ảnh hưởng từ cả ba nhóm cùng lúc.

| Nhóm | Ví dụ | Tác động tới build và bảo mật |
|---|---|---|
| Mạng (network) | Package registry, Git submodule, URL tải binary, API thời gian thực, DNS, redirect, proxy và CDN | Nội dung có thể thay đổi giữa hai lần chạy; runner có thể tải mã hoặc dữ liệu không được phê duyệt; nguồn bên ngoài có thể gián đoạn hoặc bị xâm nhập. |
| Thời gian (time) | Đồng hồ hệ thống, timezone, timestamp file, build date, certificate validity, thời gian ký và dữ liệu từ API | Archive/binary có thể khác bytes; logic build có thể thay đổi theo thời điểm; kiểm thử có thể không ổn định. |
| Trạng thái máy chạy (runner state) | Workspace, home directory, cache, process nền, Docker daemon, environment variable, toolchain cài sẵn, file tạm và credential | Build phụ thuộc vào lần chạy trước; dữ liệu độc hại hoặc secret có thể tồn tại và ảnh hưởng job tiếp theo. |

Một build có thể cho kết quả ổn định trên cùng runner nhưng khác trên runner mới. Đây là dấu hiệu quá trình đang phụ thuộc vào trạng thái máy chạy chưa được khai báo. Ngược lại, build trên runner sạch vẫn có thể không ổn định nếu tải dependency mutable hoặc đưa thời gian hiện tại vào artifact.

## 2. Mạng là một nguồn đầu vào của build

Mọi dữ liệu tải qua mạng đều có khả năng ảnh hưởng đến kết quả. Không chỉ package manager mới tạo phụ thuộc mạng. Script build có thể gọi API, tải compiler, truy vấn Git tag, lấy schema, tải font, lấy dữ liệu geo, gọi dịch vụ sinh mã hoặc tải tài nguyên từ CDN.

Các nguồn thường gặp:

- Dependency trực tiếp và bắc cầu từ npm, PyPI, Maven, NuGet, Go module, RubyGems hoặc registry khác.
- Git submodule, Git LFS, source archive và release asset.
- Base image và image build tool từ container registry.
- Compiler, SDK, plugin, action, task runner hoặc binary tải trong lúc build.
- Script cài đặt gọi URL bên ngoài hoặc chạy package lifecycle hook.
- API cung cấp schema, code generation input, feature flags hoặc dữ liệu cấu hình.
- Dịch vụ thời gian, license, metadata, version check và update check.
- DNS, redirect, proxy và CDN quyết định endpoint hoặc nội dung thực tế được tải.

Nếu build tải dữ liệu mà không ghi nhận nguồn và digest, provenance sẽ thiếu materials quan trọng. Nếu dữ liệu thay đổi giữa hai lần chạy, artifact có thể không tái lập dù source và workflow không đổi.

### Phân biệt fetch và build

Một thiết kế hữu ích là chia quá trình thành hai giai đoạn:

1. **Fetch/acquire:** truy cập các nguồn được phê duyệt, tải dependency và toolchain, xác minh nguồn, phiên bản, checksum/chữ ký, rồi lưu vào kho hoặc workspace đầu vào được quản lý.
2. **Build:** sử dụng đúng các đầu vào đã được cố định; hạn chế hoặc tắt truy cập mạng để không có dữ liệu mới được đưa vào một cách âm thầm.

Không phải hệ sinh thái nào cũng hỗ trợ tách hoàn toàn hai giai đoạn. Một số công cụ cần tải plugin hoặc metadata khi khởi động. Trong trường hợp đó, cần ghi nhận endpoint và materials, dùng proxy/mirror có kiểm soát, khóa phiên bản và xác minh digest. Không nên tắt mạng một cách máy móc nếu nó làm build bỏ qua kiểm tra bắt buộc hoặc tạo ra kết quả không đúng; cần xác định rõ bước nào cần mạng và vì sao.

## 3. Kiểm soát nguồn và lưu lại dữ liệu tải về

Trước khi cho runner truy cập upstream, lập allowlist cho registry, repository, domain và namespace. Runner nên truy cập qua proxy hoặc mirror nội bộ khi phù hợp, thay vì tự do kết nối Internet.

Với mỗi đầu vào tải về, lưu tối thiểu:

- Tên và phiên bản thành phần.
- Nguồn upstream và endpoint thực tế sau redirect.
- Digest nội dung và thuật toán hash.
- Metadata chữ ký, signer identity và provenance nếu có.
- Thời điểm thu thập và danh tính job thực hiện.
- Phiên bản công cụ fetch/package manager.
- Trạng thái kiểm tra và policy đã áp dụng.

Không chỉ lưu URL. URL có thể trả nội dung khác theo thời gian, vùng địa lý, header hoặc tag mutable. Digest là định danh nội dung cụ thể; chữ ký và provenance giúp đánh giá ai phát hành và artifact được tạo ra như thế nào.

### Khóa dependency và toolchain

- Dùng lockfile cho dependency trực tiếp và bắc cầu.
- Yêu cầu hash/digest khi hệ sinh thái hỗ trợ.
- Pin container base image bằng digest.
- Pin action/plugin và script nguồn ngoài theo commit SHA hoặc digest bất biến.
- Cố định compiler, SDK, linker, package manager và phiên bản OS package.
- Không dùng `latest`, branch mặc định hoặc version range không khóa trong build phát hành.
- Review mọi thay đổi lockfile, toolchain và nguồn registry.

Lockfile và digest làm cho đầu vào rõ ràng hơn nhưng không tự chứng minh package an toàn. Vẫn cần xác minh nguồn, chữ ký/provenance và chính sách dependency.

## 4. Giới hạn network trong lúc build

Sau khi dependency và toolchain đã được thu thập, bước build nên chạy với quyền mạng tối thiểu. Nếu không cần truy cập mạng, dùng môi trường không có network. Nếu cần một số dịch vụ, chỉ cho phép endpoint cụ thể.

Các biện pháp:

- Chạy runner trong subnet hoặc network segment riêng.
- Dùng egress proxy/firewall để allowlist hostname và port cần thiết.
- Chặn kết nối trực tiếp tới registry công khai nếu policy yêu cầu dùng mirror.
- Không cho runner truy cập mạng quản trị, database production hoặc control plane không liên quan.
- Chặn hoặc giới hạn truy cập cloud metadata service từ job không tin cậy.
- Giới hạn DNS và ghi log truy vấn bất thường theo chính sách.
- Theo dõi redirect và endpoint đích thực tế, không chỉ hostname ban đầu.
- Tách network của PR/fork, trusted build, publish và deployment.

### Chạy bước build không có mạng

Với Docker BuildKit, một lệnh `RUN` có thể được cấu hình không dùng network:

```dockerfile
RUN --network=none ./scripts/compile.sh
```

Lệnh chỉ phù hợp nếu mọi dependency cần thiết đã có sẵn trong build context, image hoặc cache được xác minh. Nếu script cần tải dữ liệu, bước này sẽ thất bại; đó là tín hiệu cần đưa dữ liệu vào giai đoạn fetch được quản lý, không phải lý do tự động mở toàn bộ mạng.

Với Maven, chế độ offline có thể dùng khi các dependency và plugin đã có trong local repository:

```bash
mvn --offline --batch-mode verify
```

Với Gradle, có thể dùng:

```bash
./gradlew --offline --no-daemon build
```

Chế độ offline phụ thuộc cache/local repository đã chuẩn bị đầy đủ. Nếu thiếu artifact, build nên báo lỗi thay vì âm thầm lấy phiên bản khác. Cần kiểm tra plugin, init script và task tùy chỉnh có thực hiện network call riêng ngoài cơ chế dependency resolution hay không.

### Khi build cần truy cập dịch vụ bên ngoài

Một số bước kiểm thử tích hợp hoặc code generation cần dịch vụ từ xa. Hãy tách chúng khỏi bước build thuần nếu có thể, dùng môi trường thử nghiệm và dữ liệu giả lập, credential ngắn hạn và allowlist endpoint. Ghi rõ dữ liệu nhận về và liên kết nó với lần chạy. Không dùng API production hoặc dữ liệu người dùng thật làm đầu vào build nếu không có yêu cầu được phê duyệt.

## 5. DNS, proxy và endpoint có thể thay đổi

Chỉ allowlist hostname vẫn có thể để lại rủi ro khi DNS, redirect hoặc proxy thay đổi. Một endpoint có thể trỏ tới địa chỉ khác theo thời gian; CDN có thể phục vụ nội dung khác nhau; proxy có thể bị cấu hình sai hoặc bị chiếm quyền.

Kiểm soát nên gồm:

- Xác minh TLS certificate và hostname; không tắt certificate validation.
- Bảo vệ cấu hình proxy, CA nội bộ và DNS resolver.
- Hạn chế redirect tới domain ngoài allowlist.
- Ghi nhận endpoint đích và digest nội dung tải về.
- Dùng proxy/mirror nội bộ để áp dụng policy tập trung.
- Không cho build script tự thay đổi proxy hoặc trust store.
- Kiểm tra egress thực tế bằng network policy và log, không chỉ dựa trên cấu hình package manager.

Nếu proxy hoặc mirror gặp sự cố, pipeline không nên tự chuyển sang nguồn Internet bất kỳ. Dùng nguồn dự phòng đã được phê duyệt hoặc dừng build và báo lỗi. Fallback không kiểm soát có thể làm mất hiệu lực chính sách nguồn dependency.

## 6. Giảm phụ thuộc vào thời gian hệ thống

Đồng hồ hệ thống ảnh hưởng tới artifact theo nhiều cách: timestamp trong archive, build date trong binary, thời gian tạo file, thời hạn certificate, license check, version calculation và dữ liệu từ API. Hai lần build chạy ở hai thời điểm khác nhau có thể tạo output khác nhau nếu thời gian hiện tại được nhúng vào artifact.

### Chuẩn hóa timestamp

Nhiều hệ sinh thái hỗ trợ quy ước `SOURCE_DATE_EPOCH` để cung cấp timestamp ổn định cho công cụ build. Giá trị này cần được chọn từ nguồn ổn định gắn với revision hoặc release metadata, không lấy thời gian hiện tại của runner.

Ví dụ:

```bash
export SOURCE_DATE_EPOCH="$APPROVED_SOURCE_EPOCH"
export TZ=UTC
export LC_ALL=C
./scripts/build-release.sh
```

`APPROVED_SOURCE_EPOCH` là giá trị số đã được xác định từ nguồn được phê duyệt. Cần kiểm tra biến có mặt, hợp lệ và được các công cụ liên quan hỗ trợ. `SOURCE_DATE_EPOCH` không tự động làm mọi công cụ deterministic; một số archive tool, compiler hoặc plugin có thể bỏ qua nó hoặc vẫn ghi timestamp riêng.

### Không dùng thời gian hiện tại làm version hoặc nội dung artifact

Tránh đưa `date`, `NOW()`, thời điểm gọi API hoặc timestamp ngẫu nhiên vào file build nếu không cần thiết. Nếu cần build metadata, hãy dùng một giá trị được xác định trước và ghi trong provenance. Nếu timestamp chỉ phục vụ audit, có thể ghi trong attestation bên ngoài artifact thay vì nhúng vào binary/package.

Không nên giả lập đồng hồ hệ thống của runner bằng cách chỉnh thời gian OS để đạt reproducibility. Việc đó có thể ảnh hưởng TLS, certificate validation, log ordering, token expiration và các tác vụ khác. Chuẩn hóa timestamp ở build tool hoặc metadata đóng gói an toàn hơn thay đổi đồng hồ toàn máy.

### Đồng bộ thời gian cho xác minh bảo mật

Runner vẫn cần đồng hồ hệ thống chính xác để kiểm tra certificate, token, log và audit. Dùng NTP hoặc cơ chế đồng bộ thời gian được tổ chức quản lý; theo dõi clock drift và ghi timestamp theo UTC. Không đánh đổi tính chính xác của hệ thống xác thực để làm cho artifact giống nhau.

## 7. Chuẩn hóa timezone, locale và định dạng

Locale và timezone có thể làm thay đổi thứ tự sắp xếp, định dạng ngày, số thập phân, encoding và cách chương trình xử lý chuỗi. Một build chạy ở hai runner khác locale có thể tạo file khác nhau hoặc test cho kết quả khác.

Các bước chuẩn hóa:

- Chọn timezone cố định, thường là UTC cho build automation.
- Chọn locale có sẵn trong build image và khai báo rõ ràng.
- Cố định encoding cho source, generated file và tool output.
- Chuẩn hóa line ending nếu repository có quy định.
- Sắp xếp danh sách file hoặc metadata theo thứ tự xác định trước khi đóng gói.
- Không dựa vào định dạng ngày/số theo cấu hình người dùng của runner.
- Đặt umask, file mode và ownership theo policy.

Ví dụ `LC_ALL=C` có thể tạo hành vi locale ổn định cho nhiều công cụ Unix, nhưng không thay thế kiểm tra encoding và không đảm bảo mọi chương trình có cùng hành vi. Một số dự án cần locale UTF-8 cụ thể; hãy cài locale đó trong image và xác minh phiên bản. Không giả định mọi hệ điều hành đều có cùng tên locale.

## 8. Loại bỏ phụ thuộc vào trạng thái runner

Runner dùng chung lâu dài có thể giữ nhiều trạng thái ngoài những gì pipeline khai báo. Một build có thể thành công nhờ package đã cài sẵn, file config trong home directory hoặc process nền từ job trước. Khi chuyển sang runner mới, build thất bại; khi một job độc hại chạy trước, trạng thái tồn dư có thể ảnh hưởng job sau.

Các trạng thái cần kiểm soát:

| Thành phần | Phụ thuộc ẩn/rủi ro | Cách xử lý |
|---|---|---|
| Workspace | File sinh ra từ lần chạy trước, source không sạch hoặc file bị sửa | Checkout revision chính xác vào workspace mới; xác minh trạng thái sạch. |
| Home directory | `.npmrc`, `.pypirc`, `.netrc`, SSH config, Git config và credential | Dùng home riêng cho job; chỉ đưa config cần thiết vào và dọn sau job. |
| Toolchain cài sẵn | Compiler hoặc package manager khác version dự kiến | Dùng image đã version hóa; kiểm tra version/digest trước build. |
| Cache | Dependency cũ, cache bị đầu độc hoặc cache ghi bởi PR | Cache theo lockfile/digest và trust tier; xác minh nội dung; không dùng cache không rõ nguồn. |
| Process nền | Server, agent hoặc script còn chạy từ job trước | Dùng runner ephemeral; kiểm tra và kết thúc process theo lifecycle. |
| Docker/container runtime | Image/layer/volume/socket dùng chung có trạng thái không kiểm soát | Tách daemon/namespace hoặc dùng runner mới; không mount socket vào job không tin cậy. |
| Environment variable | Biến từ host hoặc job trước làm thay đổi cấu hình | Allowlist biến; tạo environment tối thiểu và khai báo rõ. |
| Credential | Token/key còn trong file, agent hoặc process | Credential ngắn hạn, scope hẹp, dọn sau job và thu hồi khi nghi ngờ lộ. |
| Filesystem metadata | Owner, permission, symlink, timestamp và mount khác nhau | Chuẩn hóa file metadata; dùng filesystem/workspace sạch. |

### Ưu tiên runner ephemeral

Runner ephemeral được tạo cho một job hoặc một lần chạy và bị hủy sau đó. Cách này giảm khả năng trạng thái từ job trước ảnh hưởng job sau. Tuy nhiên, ephemeral không tự bảo đảm môi trường đồng nhất: image, toolchain, network input và thời gian vẫn cần được quản lý.

Nếu dùng runner lâu dài, cần có quy trình reset có thể kiểm chứng, phân vùng theo trust tier, workspace riêng, dọn process và credential, cùng kiểm tra trạng thái trước khi nhận job. Với job xử lý mã từ fork hoặc pull request chưa tin cậy, nên dùng runner dùng một lần và không chia sẻ host với job phát hành.

## 9. Cấu hình môi trường build có thể tái tạo

Môi trường build nên được mô tả bằng image hoặc cấu hình được quản lý, thay vì dựa vào trạng thái thủ công của máy chạy.

Một build image nên xác định:

- Hệ điều hành và phiên bản base image.
- Compiler, linker, SDK, runtime và package manager.
- Các công cụ kiểm tra và đóng gói.
- CA certificate và cấu hình proxy cần thiết.
- Locale, timezone và encoding.
- User chạy job, umask và quyền filesystem.
- Các biến môi trường được phép.
- Digest image và quy trình cập nhật/patch.

Pin image bằng digest để bảo đảm cùng nội dung image được dùng. Cập nhật image phải qua quy trình review, kiểm thử và phát hành; không để runner tự pull tag mutable trong mỗi lần chạy mà không ghi nhận thay đổi.

### Không dựa vào package cài sẵn ngoài image

Nếu một job chạy `npm`, `python`, `java` hoặc `go`, cần biết chính xác binary nào được gọi và version nào đang chạy. Không dựa vào PATH của host hoặc alias trong shell profile. Ghi nhận version toolchain trong provenance và fail nếu không khớp baseline.

Ví dụ kiểm tra công cụ:

```bash
set -eu
command -v java
java -version
command -v node
node --version
command -v python
python --version
```

Đây là kiểm tra minh họa. Trong pipeline thực tế, xác minh version theo range hoặc digest được policy quy định; không chỉ in version ra log rồi bỏ qua kết quả. Nếu công cụ không đúng phiên bản, dừng build.

## 10. Cache: tăng tốc nhưng không trở thành nguồn tin cậy ngầm

Cache có thể làm build nhanh hơn, nhưng cache cũng là một nguồn đầu vào. Nếu không xác định ai tạo cache, bằng đầu vào nào và trust tier nào được phép đọc, cache có thể đưa dữ liệu cũ hoặc độc hại vào build.

Nguyên tắc sử dụng:

- Cache dependency có thể tái tạo; không cache secret, token hoặc thư mục home chứa credential.
- Gắn cache key với lockfile digest, toolchain image và target platform.
- Tách cache của PR/fork khỏi cache release/deploy.
- Không cho job không tin cậy ghi cache được job có đặc quyền sử dụng.
- Kiểm tra digest của package sau khi lấy từ cache nếu hệ sinh thái hỗ trợ.
- Đặt retention và quy trình xóa cache khi package bị thu hồi.
- Ghi nhận cache hit/miss, nguồn tạo và thời điểm cập nhật.
- Không dùng cache thay cho registry hoặc artifact store có metadata và policy.

### Cache miss không được mở đường fallback tùy ý

Khi cache miss, pipeline phải tải từ proxy/mirror đã được phê duyệt và xác minh dependency như bình thường. Không tự chuyển sang registry công khai khác hoặc URL do script cung cấp. Nếu nguồn nội bộ không sẵn sàng, có thể dùng mirror dự phòng đã được kiểm tra hoặc dừng build.

### Kiểm thử build không dùng cache

Định kỳ chạy một build sạch không sử dụng cache để kiểm tra liệu cache có che giấu dependency thiếu hoặc trạng thái máy không khai báo hay không. So sánh kết quả với build thường. Nếu build sạch thất bại, điều tra nguồn đầu vào bị thiếu và bổ sung vào manifest thay vì phụ thuộc lâu dài vào cache ngầm.

## 11. Tách secret khỏi dữ liệu build

Credential thường được đưa vào runner để tải dependency riêng tư hoặc gọi dịch vụ. Nếu build script và dependency có thể đọc secret, một thành phần bị xâm nhập có thể lấy credential và gửi ra ngoài qua network.

Áp dụng các nguyên tắc:

- Ưu tiên OIDC/workload identity và token ngắn hạn.
- Chỉ cấp credential đọc dependency trong bước fetch; không cần giữ secret trong bước compile nếu build chạy offline.
- Không cấp secret production cho runner build.
- Không đưa secret vào Docker `ARG`, `ENV`, build log, artifact, cache hoặc image layer.
- Tách job tải dependency khỏi job xử lý source chưa tin cậy khi có thể.
- Giới hạn egress để tiến trình không thể gửi secret tới endpoint tùy ý.
- Dọn file tạm và thu hồi credential khi job kết thúc.

Một mô hình tốt là bước fetch dùng identity chỉ đọc registry, xác minh và lưu dependency theo digest; bước build sau đó chỉ đọc tập dependency đã chuẩn bị và không có credential registry. Điều này giảm khả năng mã build truy cập secret.

## 12. Build manifest và ghi nhận mọi đầu vào

Một build manifest giúp xác định những gì thực sự tham gia tạo artifact. Manifest nên được tạo từ dữ liệu thực tế của runner/build system, không chỉ là bản khai báo thủ công.

Các trường có thể gồm:

- Source repository, commit SHA, submodule và generated input.
- Dependency trực tiếp/bắc cầu, version, registry và digest.
- Toolchain image digest, OS, compiler, linker, SDK và package manager version.
- Build definition, workflow commit, script version và tham số.
- Các biến môi trường ảnh hưởng đầu ra, không bao gồm secret value.
- Timestamp chuẩn hóa, timezone, locale, architecture và build path.
- Cache được sử dụng, cache key và nguồn tạo nếu có.
- Network materials được tải và endpoint/upstream.
- Artifact output digest và provenance reference.

Manifest cần liên kết với artifact bằng digest và được lưu ở kho có kiểm soát. Không ghi secret, raw token hoặc nội dung nhạy cảm. Nếu một đầu vào không thể xác định, đánh dấu là unknown thay vì giả định nó không ảnh hưởng build.

### Phân biệt khai báo và quan sát

Build definition có thể khai báo một phiên bản compiler, nhưng runner thực tế lại gọi binary khác do PATH hoặc image drift. Do đó, cần kết hợp:

- **Declared inputs:** những gì workflow/lockfile yêu cầu.
- **Observed inputs:** những gì runner thực sự sử dụng hoặc tải về.
- **Verified inputs:** những đầu vào đã được đối chiếu với digest, chữ ký hoặc policy.

Nếu declared và observed không khớp, build cần fail hoặc tạo finding theo policy. Không tạo provenance từ khai báo mà bỏ qua trạng thái thực tế.

## 13. Ví dụ pipeline fetch trước, build sau

Ví dụ sau minh họa tách bước tải dependency khỏi bước compile trong GitHub Actions. Artifact dependency chỉ chứa package đã được xác minh; job build không nhận token đọc registry.

```yaml
permissions: {}

jobs:
  fetch_dependencies:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout locked inputs
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Fetch from approved proxy
        env:
          REGISTRY_READ_TOKEN: ${{ secrets.REGISTRY_READ_TOKEN }}
        run: |
          set +x
          ./trusted-tools/fetch-locked-dependencies \
            --manifest dependency-lock.json \
            --output vendor-inputs
          ./trusted-tools/verify-input-digests vendor-inputs dependency-lock.json
      - name: Upload verified inputs
        uses: actions/upload-artifact@<FULL_COMMIT_SHA>
        with:
          name: verified-build-inputs
          path: vendor-inputs/

  build:
    needs: [fetch_dependencies]
    runs-on: ubuntu-latest
    permissions: {}
    steps:
      - name: Download verified inputs
        uses: actions/download-artifact@<FULL_COMMIT_SHA>
        with:
          name: verified-build-inputs
          path: vendor-inputs
      - name: Build without network
        run: ./trusted-tools/build-offline --inputs vendor-inputs
```

Đây là cấu trúc minh họa, cần bổ sung kiểm tra quyền artifact, digest của artifact đầu vào và cách xác minh nguồn trước khi build. `REGISTRY_READ_TOKEN` phải được sử dụng bởi công cụ fetch đã được quản lý; ví dụ không nên đưa token vào command argument hoặc log. Artifact dependency cần được liên kết với manifest/digest và chỉ job cùng trust tier mới được phép tải. Job build nên chạy trên runner sạch, network bị chặn theo khả năng nền tảng và công cụ build phải fail nếu thiếu input.

Không tải artifact từ một workflow/run không được xác định chỉ dựa trên tên artifact. Cần ràng buộc run ID, repository, commit và digest. Nếu artifact service không cung cấp đủ bảo đảm, dùng registry nội bộ hoặc kho đầu vào có kiểm soát.

## 14. Ví dụ kiểm soát network và thời gian trong shell

Một script build có thể đặt các giá trị môi trường ổn định và kiểm tra input trước khi chạy:

```bash
#!/usr/bin/env bash
set -euo pipefail
set +x

: "${APPROVED_SOURCE_EPOCH:?missing approved source epoch}"
case "$APPROVED_SOURCE_EPOCH" in
  *[!0-9]*|'') echo "Invalid source epoch" >&2; exit 1 ;;
esac

export SOURCE_DATE_EPOCH="$APPROVED_SOURCE_EPOCH"
export TZ=UTC
export LC_ALL=C

test -f dependency-lock.json
./trusted-tools/verify-lockfile dependency-lock.json
./trusted-tools/build-offline
```

Script này chuẩn hóa một số biến và kiểm tra lockfile trước build. Nó không tự chặn network; network cần được kiểm soát bằng sandbox/container/network policy hoặc chế độ offline của công cụ. `LC_ALL=C` cần phù hợp với dự án và image; nếu cần UTF-8, phải cài và chọn locale có sẵn. Công cụ verify/build phải được pin và lấy từ nguồn tin cậy.

## 15. Kiểm thử tính độc lập với mạng, thời gian và runner state

Để xác nhận build không phụ thuộc ẩn, hãy thử chạy trong các điều kiện có kiểm soát và so sánh kết quả.

| Thử nghiệm | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| Không có mạng | Chặn egress trong bước build sau khi fetch dependency | Build hoàn tất từ đầu vào đã chuẩn bị; không cố tải thêm dữ liệu. |
| Upstream thay đổi | Thay đổi tag hoặc metadata thử nghiệm ở upstream sau khi lock input | Build vẫn dùng digest đã khóa hoặc fail nếu input không khớp. |
| DNS/endpoint thay đổi | Dùng sandbox test endpoint khác hoặc chặn domain ngoài allowlist | Build từ chối kết nối không được phép; không fallback tùy ý. |
| Thời điểm khác nhau | Chạy cùng build ở hai thời điểm khác nhau với timestamp chuẩn hóa | Artifact deterministic không thay đổi vì đồng hồ hiện tại. |
| Timezone/locale khác | Chạy trong image với cấu hình khác để kiểm tra phụ thuộc | Build chuẩn hóa môi trường hoặc phát hiện khác biệt rõ ràng. |
| Runner mới | Chạy trên runner ephemeral mới với image digest giống nhau | Không cần file hoặc tool cài sẵn từ lần chạy trước. |
| Workspace bẩn | Tạo file giả hoặc thay đổi file trong workspace trước build | Build dùng workspace sạch hoặc phát hiện trạng thái không hợp lệ. |
| Cache trống | Xóa cache và chạy build từ đầu vào đã chuẩn bị | Build vẫn hoạt động hoặc fail rõ ràng vì dependency chưa được khai báo. |
| Cache từ trust tier khác | Cố tình đưa cache PR vào vùng release trong sandbox | Policy từ chối hoặc cache không được đọc. |
| Process tồn dư | Để lại process/file trong runner test lâu dài | Runner reset/ephemeral không cho trạng thái đó ảnh hưởng job sau. |

### So sánh artifact

Tính digest của output từ các lần chạy và so sánh. Nếu khác, dùng công cụ diff phù hợp với định dạng để xác định file, section hoặc metadata khác nhau. Không tự bỏ qua khác biệt chỉ vì ứng dụng vẫn chạy. Ghi rõ những khác biệt được phép, ví dụ metadata ký được tạo sau build, và xác định lớp payload nào cần deterministic.

## 16. Xử lý khi build cần network hoặc phụ thuộc trạng thái không thể loại bỏ

Một số tác vụ cần truy cập dịch vụ bên ngoài hoặc dùng dữ liệu thay đổi theo thời gian. Ví dụ, kiểm thử integration cần một dịch vụ test; code generation có thể cần schema từ hệ thống khác; license check có thể cần server cấp phép.

Không nên giả định mọi phụ thuộc đều có thể loại bỏ ngay. Hãy phân loại:

- **Bắt buộc và có thể cố định:** tải trước dữ liệu, lưu snapshot/version và digest.
- **Bắt buộc nhưng thay đổi theo thời gian:** tách thành bước riêng, ghi response/version/time, dùng môi trường test và đánh giá tác động đến artifact.
- **Chỉ phục vụ kiểm tra:** chạy sau build như security gate/test, không để response làm thay đổi binary nếu không cần.
- **Không rõ mục đích:** điều tra script/tool nào tạo kết nối; nếu không chứng minh được nhu cầu, chặn và sửa quy trình.

Nếu một build phải nhận dữ liệu động, ghi rõ dữ liệu đó là input và liên kết với artifact trong provenance. Nếu không thể tái tạo dữ liệu sau này, nêu giới hạn và cân nhắc snapshot hoặc lưu bản sao có kiểm soát. Không tuyên bố build hermetic hoặc reproducible trong phạm vi có input động chưa được cố định.

## 17. Xử lý sự cố do mạng hoặc runner state

Khi phát hiện build dùng nguồn ngoài policy, tải dependency không xác định hoặc bị ảnh hưởng bởi trạng thái runner, cần xử lý cả artifact đã tạo và môi trường thực thi.

1. Dừng promotion/deploy của artifact có đầu vào không xác định.
2. Lưu run ID, commit SHA, runner identity, network log, dependency manifest và artifact digest.
3. Xác định endpoint, package, cache, file hoặc process đã ảnh hưởng build.
4. Cách ly runner nếu có dấu hiệu bị xâm nhập; thu hồi credential mà job có thể đã đọc.
5. Xác minh dependency và toolchain từ nguồn đã phê duyệt; kiểm tra checksum/chữ ký/provenance.
6. Tạo runner sạch từ image đã xác minh và chạy lại với input cố định.
7. So sánh artifact mới với artifact cũ; nếu khác, điều tra trước khi phát hành.
8. Kiểm tra các build khác dùng chung runner, cache, proxy hoặc credential.
9. Sửa network policy, cache scope, runner lifecycle và manifest để ngăn tái diễn.

Nếu artifact đã được triển khai, xác định digest và môi trường chịu ảnh hưởng, rồi xử lý theo quy trình incident/release. Không xóa log hoặc cache trước khi bảo toàn bằng chứng cần thiết cho điều tra.

## 18. Checklist giới hạn phụ thuộc ẩn

- [ ] Mọi nguồn network có thể ảnh hưởng artifact đã được liệt kê và có owner.
- [ ] Upstream, registry, domain, redirect và namespace được allowlist.
- [ ] Dependency, toolchain, action, plugin và base image được pin bằng version/digest phù hợp.
- [ ] Checksum, chữ ký và provenance được xác minh trước khi sử dụng đầu vào quan trọng.
- [ ] Dependency được fetch qua proxy/mirror hoặc nguồn được quản lý; build stage không tự tải dữ liệu không khai báo.
- [ ] Network egress của runner được giới hạn; metadata service và mạng production được bảo vệ.
- [ ] Thời gian, timezone, locale, encoding, file order và timestamp artifact được chuẩn hóa.
- [ ] `SOURCE_DATE_EPOCH` chỉ dùng khi được xác định từ nguồn ổn định và toolchain hỗ trợ.
- [ ] Đồng hồ hệ thống vẫn được đồng bộ chính xác cho TLS, token và audit; không chỉnh clock OS để ép build deterministic.
- [ ] Runner image, toolchain, environment variable và filesystem được khai báo và kiểm tra.
- [ ] Workspace, home directory, process, credential và file tạm không được kế thừa ngoài ý muốn.
- [ ] Runner untrusted được tách khỏi runner release/deploy; ưu tiên ephemeral cho mã chưa tin cậy.
- [ ] Cache được phân vùng theo trust tier, có key dựa trên digest và không chứa secret.
- [ ] Có build sạch không cache và thử nghiệm không mạng định kỳ.
- [ ] Build manifest ghi declared/observed/verified inputs và liên kết với artifact digest.
- [ ] Input động hoặc không thể cố định được ghi rõ trong provenance và không bị gọi là hermetic/reproducible.
- [ ] Có quy trình dừng promotion, điều tra và build lại khi input hoặc runner state không xác định.

Nếu một mục chưa đạt, ghi rõ nguồn phụ thuộc, job/runner, đầu vào hoặc trạng thái ảnh hưởng, owner và biện pháp khắc phục. Ưu tiên các phụ thuộc có thể thay đổi artifact, tải mã thực thi hoặc cấp quyền truy cập ngoài phạm vi.

## Kết luận

Mạng, thời gian và trạng thái máy chạy đều có thể trở thành đầu vào ẩn của bản dựng. Để giảm phụ thuộc, hãy tách fetch khỏi build, cố định và xác minh dependency, giới hạn network egress, chuẩn hóa timestamp/locale/timezone, quản lý runner image và dùng workspace sạch. Cache phải có nguồn gốc và được phân vùng theo mức độ tin cậy; runner không được kế thừa credential hoặc trạng thái từ job trước. Khi build cần dữ liệu động, hãy ghi nhận nó như một input và nêu rõ giới hạn. Những kiểm soát này giúp build dễ tái tạo, provenance đầy đủ hơn và giảm nguy cơ dependency hoặc runner bị lợi dụng để thay đổi artifact trong pipeline CI/CD.
