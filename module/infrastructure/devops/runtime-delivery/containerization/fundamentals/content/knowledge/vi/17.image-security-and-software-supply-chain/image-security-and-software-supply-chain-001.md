# Lựa chọn nguồn base image và đánh giá mức độ tin cậy của nhà phát hành

Trong chương **An toàn image và nền tảng chuỗi cung ứng phần mềm**, bài học này hướng dẫn cách chọn base image từ nguồn phù hợp và đánh giá nhà phát hành trước khi đưa image vào quy trình build. Base image là nền tảng chứa filesystem, thư viện hệ thống, runtime hoặc công cụ mà ứng dụng kế thừa. Một lựa chọn thiếu kiểm chứng có thể đưa package lỗi thời, mã độc, cấu hình không an toàn hoặc thành phần không rõ nguồn gốc vào mọi image được build từ nó.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Việc lựa chọn base image đáng tin cậy giúp giảm rủi ro từ đầu chuỗi cung ứng, hỗ trợ cập nhật bảo mật và tạo cơ sở để xác minh nguồn gốc của image ứng dụng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích base image đóng vai trò gì trong quá trình build container image.
- Phân biệt image chính thức, image do vendor phát hành, image của distro, image tối giản và image cộng đồng.
- Xác minh registry, namespace, repository và danh tính nhà phát hành.
- Đánh giá lịch sử bảo trì, chính sách cập nhật, vòng đời hỗ trợ và cách xử lý lỗ hổng.
- Phân biệt tag, digest, chữ ký số, SBOM và provenance.
- Kiểm tra manifest, kiến trúc CPU, package và metadata của base image.
- Nhận diện rủi ro typosquatting, image bị bỏ quên và image không có nguồn build rõ ràng.
- Chọn image theo yêu cầu tương thích, kích thước, khả năng chẩn đoán và mức độ giảm bề mặt tấn công.
- Thiết lập quy trình phê duyệt, pin digest, quét lỗ hổng và cập nhật base image.
- Ghi lại quyết định lựa chọn nguồn image để có thể kiểm toán và tái tạo build.

## 1. Base image là một phần của chuỗi cung ứng phần mềm

Base image là image được dùng làm điểm bắt đầu trong Dockerfile thông qua chỉ thị FROM. Nó có thể cung cấp hệ điều hành tối thiểu, thư viện hệ thống, runtime như Java hoặc Node.js, hay một môi trường đã được vendor cấu hình.

Ví dụ:

~~~dockerfile
FROM debian:bookworm-slim

WORKDIR /app
COPY app /app/app
CMD ["/app/app"]
~~~

Trong ví dụ, image Debian là nền tảng mà các layer tiếp theo được xây dựng. Những package và thư viện có trong base image sẽ đi cùng image đầu ra, trừ khi chúng bị thay thế hoặc loại bỏ trong quá trình build.

Một base image có thể ảnh hưởng đến:

- Các package hệ điều hành và phiên bản thư viện.
- libc, CA certificates, timezone data và công cụ hệ thống.
- Runtime và package manager.
- User mặc định, quyền file và cấu hình khởi tạo.
- Kiến trúc CPU và biến thể nền tảng.
- Số lượng lỗ hổng được scanner phát hiện.
- Khả năng nhận bản vá và thời gian hỗ trợ.
- Kích thước image, thời gian pull và bề mặt tấn công.
- Tính tái lập và khả năng truy xuất nguồn gốc build.

Nếu base image không đáng tin, việc ứng dụng có mã nguồn tốt vẫn chưa đủ để bảo đảm image cuối an toàn. Chuỗi cung ứng của image còn bao gồm registry, quy trình build, package upstream, người có quyền phát hành và cơ chế phân phối.

~~~mermaid
flowchart TD
    A["Nhà phát hành base image"] --> B["Registry / repository"]
    B --> C["Base image theo digest"]
    C --> D["Dockerfile và build pipeline"]
    D --> E["Application image"]
    E --> F["Registry nội bộ"]
    F --> G["Runtime triển khai"]
    H["Chữ ký, SBOM, provenance"] -. "Bằng chứng xác minh" .-> C
    H -.-> E
~~~

Chọn base image là quyết định về nguồn gốc, bảo trì và khả năng xác minh, không chỉ là chọn một hệ điều hành có kích thước nhỏ.

## 2. Phân biệt các nguồn base image

Các registry có thể chứa nhiều loại image với mức độ quản trị và trách nhiệm bảo trì khác nhau. Tên hiển thị hoặc vị trí trên registry không tự chứng minh image được phát hành bởi tổ chức mà người dùng nghĩ đến.

| Nhóm nguồn | Đặc điểm | Khi nào cân nhắc | Điều cần xác minh |
|---|---|---|---|
| Official image của registry | Image được chương trình official images tuyển chọn và duy trì cùng cộng đồng hoặc upstream maintainer | Runtime, distro và phần mềm phổ biến | Trang mô tả, maintainer, quy trình cập nhật, nguồn build |
| Image của vendor/nhà cung cấp | Do tổ chức phát triển sản phẩm hoặc nền tảng phát hành | Runtime thương mại, database, middleware, agent | Tên miền chính thức, chính sách hỗ trợ, chữ ký, advisory |
| Image do distro duy trì | Gắn với chu kỳ phát hành và package repository của distro | Ứng dụng cần hệ sinh thái package quen thuộc | Phiên bản distro, vòng đời, nguồn package, cập nhật bảo mật |
| Image tối giản/distroless | Chỉ chứa thành phần cần để chạy ứng dụng | Production cần giảm package và công cụ không cần thiết | Nguồn phát hành, libc, CA bundle, debug workflow |
| Image cộng đồng | Do cá nhân hoặc nhóm độc lập phát hành | Lab, thử nghiệm hoặc trường hợp không có lựa chọn khác | Danh tính maintainer, hoạt động, nội dung build, rủi ro supply chain |
| Image nội bộ | Được tổ chức tự build hoặc mirror | Chuẩn hóa nền tảng và kiểm soát release | Pipeline, quyền publish, provenance, quy trình vá lỗi |

### Official image không đồng nghĩa mọi image đều do registry tự phát triển

Chương trình Docker Official Images có quy trình tuyển chọn và duy trì metadata/build definitions cho nhiều image phổ biến. Việc một image thuộc chương trình này là tín hiệu về quy trình quản trị, nhưng không có nghĩa Docker trực tiếp viết hoặc chịu trách nhiệm cho toàn bộ phần mềm trong image. Nhiều image được duy trì bởi dự án upstream hoặc nhóm maintainer liên quan.

Hãy xem repository mô tả và liên kết tới dự án gốc để biết ai thực sự duy trì phần mềm. Official status là một tín hiệu đáng xem xét, không phải chứng nhận rằng image không có lỗ hổng hoặc phù hợp với mọi policy.

### Verified publisher cũng chỉ là một tín hiệu

Một số registry hiển thị nhãn verified publisher, partner hoặc trạng thái xác minh tổ chức. Tên và quy trình của nhãn phụ thuộc nền tảng, có thể thay đổi theo thời gian. Nhãn hỗ trợ nhận diện tài khoản phát hành nhưng không chứng minh image không có mã độc, không có CVE hoặc được build an toàn.

Khi thấy badge, hãy kiểm tra:

- Badge thuộc chương trình nào và xác minh điều gì.
- Tổ chức trong badge có đúng vendor cần dùng không.
- Repository có liên kết từ website hoặc tài liệu chính thức của vendor không.
- Digest đang kéo có chữ ký hoặc attestation hợp lệ không.
- Image có được cập nhật và hỗ trợ trong thời gian triển khai không.

## 3. Xác minh đúng registry, namespace và repository

Trước khi pull, cần xác định đầy đủ tên image. Một tham chiếu image có thể có dạng:

~~~text
registry.example.com/team/runtime:version
~~~

Các thành phần:

- **Registry:** máy chủ lưu trữ image.
- **Namespace hoặc organization:** tài khoản/nhóm sở hữu repository.
- **Repository:** tên image hoặc sản phẩm.
- **Tag:** nhãn tham chiếu tới một phiên bản hoặc biến thể.

Nếu bỏ registry, Docker thường dùng registry mặc định theo cấu hình client, thường là Docker Hub. Vì vậy, một tên ngắn có thể không trỏ đến nguồn mà người dùng tưởng.

Ví dụ:

~~~bash
docker pull nginx:1.27
docker pull docker.io/library/nginx:1.27
docker pull registry.example.com/platform/nginx:1.27
~~~

Hai tham chiếu đầu chỉ minh họa cách ghi rõ namespace mặc định; tham chiếu thứ ba là một registry riêng. Không thay tên registry trong tài liệu triển khai bằng tên gần giống hoặc hostname không được tổ chức xác nhận.

### Kiểm tra đường dẫn chính thức từ nhà phát hành

Một quy trình xác minh nguồn:

1. Mở website hoặc tài liệu chính thức của dự án/vendor.
2. Tìm hướng dẫn cài đặt container do chính tổ chức công bố.
3. Đối chiếu registry hostname, organization và repository.
4. Kiểm tra liên kết ngược từ trang registry tới website hoặc source repository chính thức.
5. Xác minh tên image, tag và kiến trúc được hỗ trợ.
6. Ghi lại nguồn tham chiếu đã xác nhận trong tài liệu nội bộ.

Không tìm image chỉ bằng tên sản phẩm rồi chọn kết quả đầu tiên. Kẻ tấn công có thể tạo repository tên gần giống, thêm từ official, stable hoặc secure để gây nhầm lẫn.

### Rủi ro typosquatting

Typosquatting là việc đăng ký tên gần giống một tên hợp lệ để người dùng gõ nhầm hoặc chọn nhầm. Ví dụ, một repository có thể thay một ký tự, thêm dấu gạch nối hoặc dùng namespace gần giống tổ chức thật.

Các dấu hiệu cần kiểm tra:

- Namespace có khác một ký tự so với tài khoản chính thức không?
- Repository có được website vendor liên kết tới không?
- Người phát hành có lịch sử và hoạt động phù hợp không?
- Mô tả có dùng logo/tên thương hiệu nhưng không có bằng chứng liên kết không?
- Image có yêu cầu quyền bất thường, entrypoint lạ hoặc tải script từ domain không liên quan không?

Không chạy thử image không rõ nguồn trong môi trường có credential hoặc quyền truy cập dữ liệu thật. Nếu cần phân tích, dùng môi trường cô lập và không cấp secret, socket Docker hoặc volume nhạy cảm.

## 4. Đánh giá danh tính và trách nhiệm của nhà phát hành

Độ tin cậy của nhà phát hành cần được đánh giá theo nhiều chiều. Một tài khoản lâu năm hoặc nhiều lượt tải không đủ để chứng minh quy trình phát hành an toàn.

### Danh tính có thể xác minh

Kiểm tra tổ chức hoặc maintainer có:

- Website chính thức và thông tin liên hệ.
- Source repository được liên kết từ website hoặc tài liệu.
- Chính sách phát hành và kênh thông báo bảo mật.
- Danh tính signing key hoặc OIDC identity dùng ký artifact.
- Lịch sử phát hành phù hợp với dự án.
- Quy trình tiếp nhận báo cáo lỗ hổng.

Với dự án cộng đồng, cần xem maintainer có hoạt động và quy trình quản trị minh bạch không. Một dự án có nhiều contributor nhưng không có quy trình review hoặc release rõ ràng vẫn có rủi ro.

### Trách nhiệm bảo trì

Nhà phát hành đáng tin cần có cách xử lý:

- Cập nhật package khi upstream có bản vá.
- Công bố release note hoặc changelog.
- Thông báo thay đổi breaking.
- Hỗ trợ các kiến trúc và nền tảng được nêu.
- Xử lý CVE theo mức độ ảnh hưởng.
- Đánh dấu image hoặc distro đã hết vòng đời.
- Gỡ hoặc thay thế tag không còn được hỗ trợ theo chính sách rõ ràng.

Một image có lịch sử lâu đời nhưng không cập nhật package trong thời gian dài có thể rủi ro hơn image mới hơn từ maintainer minh bạch.

## 5. Kiểm tra vòng đời và chính sách cập nhật

Base image gắn với vòng đời của distro, runtime hoặc sản phẩm. Cần biết image dựa trên phiên bản nào, upstream hỗ trợ đến khi nào và nhà phát hành có tiếp tục build lại image khi có bản vá hay không.

Các câu hỏi cần trả lời:

- Distro hoặc runtime base đang dùng phiên bản nào?
- Phiên bản đó còn trong thời gian hỗ trợ không?
- Security update được phát hành qua kênh nào?
- Vendor có backport bản vá cho nhánh cũ không?
- Image có lịch phát hành đều đặn không?
- Có thông báo khi tag bị deprecated hoặc chuyển sang phiên bản mới không?
- Thời gian từ upstream advisory tới image đã vá là bao lâu?
- Có quy trình thay thế base image trước ngày EOL không?

Không đánh đồng package version cũ với package chưa vá. Một số distro backport security fix mà không thay đổi version upstream theo cách scanner đơn giản mong đợi. Cần đọc advisory của nhà phát hành và metadata package để đánh giá.

Ngược lại, một tag mới không đảm bảo mọi package đều mới hoặc đã vá. Hãy kiểm tra SBOM, package inventory và advisory tương ứng.

### EOL và rủi ro tiếp tục sử dụng

Khi distro hoặc runtime hết hỗ trợ, các lỗ hổng mới có thể không còn được vá. Nếu image dựa trên nhánh EOL, cần có kế hoạch nâng cấp hoặc chuyển sang nguồn có hỗ trợ.

Không nên giữ base image cũ chỉ vì ứng dụng đang phụ thuộc một thư viện đã lỗi thời mà không ghi nhận rủi ro. Hãy xác định dependency gây cản trở, kiểm thử tương thích và tạo lộ trình nâng cấp có deadline.

## 6. Chọn loại base image theo nhu cầu ứng dụng

Image nhỏ hơn thường có ít package và công cụ hơn, nhưng không tự động an toàn hơn. Cần cân bằng kích thước, khả năng tương thích, khả năng cập nhật, debugging và mức độ hỗ trợ.

| Loại base | Ưu điểm | Giới hạn cần cân nhắc |
|---|---|---|
| Distro đầy đủ | Nhiều package, shell và công cụ debug | Bề mặt tấn công và dung lượng lớn hơn |
| Distro slim/minimal | Ít package hơn, vẫn giữ hệ sinh thái distro | Có thể thiếu công cụ hoặc thư viện ứng dụng kỳ vọng |
| Alpine/musl-based | Kích thước nhỏ, package manager gọn | Tương thích ABI khác glibc; cần kiểm thử native dependency |
| Distroless | Ít thành phần runtime không cần thiết, thường không có shell/package manager | Debug khó hơn; cần quy trình debug riêng |
| Scratch | Không có userland base | Chỉ phù hợp ứng dụng tự chứa đủ runtime/library cần thiết |
| Vendor runtime image | Được thiết kế cho runtime hoặc sản phẩm cụ thể | Phụ thuộc lịch hỗ trợ và cách vendor đóng gói |

### Distro đầy đủ và slim

Distro đầy đủ có thể thuận tiện cho build hoặc debugging. Production runtime thường không cần compiler, package manager, shell và tài liệu. Multi-stage build giúp dùng image đầy đủ ở build stage rồi copy artifact sang runtime image nhỏ hơn.

### Alpine và tương thích libc

Alpine thường sử dụng musl libc, trong khi nhiều binary Linux được build cho glibc. Ứng dụng có native module, binary bên thứ ba hoặc thư viện đóng có thể không chạy trực tiếp trên Alpine.

Không chọn Alpine chỉ vì image nhỏ. Hãy kiểm thử toàn bộ dependency, DNS/TLS, timezone, locale và hành vi runtime trên đúng kiến trúc triển khai.

### Distroless

Distroless image loại bỏ nhiều công cụ hệ điều hành không cần thiết như shell và package manager. Điều này giảm số thành phần có thể bị khai thác và làm image gọn hơn. Tuy nhiên, không có shell khiến thao tác exec để debug không còn phù hợp; cần log, metrics, tracing, ephemeral debug container hoặc image debug riêng được kiểm soát.

### Scratch

Scratch là base rỗng. Nó phù hợp với binary tĩnh hoặc ứng dụng đã đóng gói đầy đủ dependency. Ứng dụng vẫn có thể cần CA certificates, timezone data, DNS resolver configuration hoặc thư viện runtime. Cần kiểm tra binary và file cần thiết thay vì giả định scratch sẽ tự cung cấp chúng.

## 7. Đánh giá nội dung image trước khi chấp thuận

Sau khi xác minh nguồn, cần kiểm tra image thực tế. Metadata và manifest giúp biết image chứa gì và hỗ trợ nền tảng nào.

Pull image từ nguồn đã xác minh:

~~~bash
docker pull registry.example.com/vendor/runtime:8.4
~~~

Xem metadata:

~~~bash
docker image inspect registry.example.com/vendor/runtime:8.4
~~~

Xem các layer và lệnh build có thể quan sát:

~~~bash
docker history --no-trunc registry.example.com/vendor/runtime:8.4
~~~

Xem manifest và platform:

~~~bash
docker manifest inspect registry.example.com/vendor/runtime:8.4
~~~

Các lệnh trên hỗ trợ quan sát cấu hình, layer history và manifest. Chúng không chứng minh nhà phát hành là thật hoặc image không có mã độc.

Khi đọc metadata, chú ý:

- User mặc định và WorkingDir.
- Entrypoint và Cmd.
- Environment variables mặc định.
- Exposed ports.
- Labels và source/revision metadata.
- Architecture và OS.
- Layer size và lệnh cài package.
- File set, package inventory và script khởi tạo.

Một image chạy bằng root không nhất thiết độc hại, nhưng production nên đánh giá có thể chạy bằng user không đặc quyền hay không. Một entrypoint tải script từ Internet mỗi lần container khởi động cần được xem xét kỹ vì nội dung có thể thay đổi sau khi image đã được pull.

## 8. Tag và digest: tính ổn định của tham chiếu image

Tag là tên dễ đọc như 8.4, 8.4-slim hoặc stable. Registry có thể di chuyển tag sang manifest khác khi nhà phát hành cập nhật image. Vì vậy, tag không phải định danh bất biến.

Digest là hash nội dung manifest hoặc artifact trong registry, thường có dạng:

~~~text
registry.example.com/vendor/runtime@sha256:0123456789abcdef...
~~~

Pull bằng digest:

~~~bash
docker pull registry.example.com/vendor/runtime@sha256:<digest>
~~~

Dùng digest trong Dockerfile:

~~~dockerfile
FROM registry.example.com/vendor/runtime@sha256:<approved-digest>
~~~

Lợi ích của digest pinning:

- Build tham chiếu tới đúng nội dung đã phê duyệt.
- Tránh tag bị di chuyển âm thầm giữa hai lần build.
- Dễ đối chiếu SBOM, scan result và chữ ký với artifact cụ thể.
- Có thể tái tạo cùng đầu vào khi registry vẫn cung cấp manifest và layer.

### Digest không chứng minh nhà phát hành đáng tin

Digest chứng minh nội dung được tham chiếu có định danh theo hash. Nó không nói ai tạo image, ai publish hoặc image có an toàn không. Kẻ tấn công vẫn có thể phát hành một image độc hại với digest hợp lệ.

Để xác minh nguồn gốc, cần kết hợp digest với chữ ký và identity/attestation của nhà phát hành. Cũng cần xác minh chữ ký gắn với đúng digest đang sử dụng.

### Multi-platform manifest

Một tag có thể trỏ tới manifest list/index chứa nhiều platform như linux/amd64 và linux/arm64. Digest của index có thể đại diện cho tập manifest nền tảng; mỗi platform có manifest và digest riêng.

Khi triển khai nhiều kiến trúc, cần xác minh index và platform-specific image theo cách registry/tooling cung cấp. Không so sánh hai digest khác cấp rồi kết luận image đã bị thay đổi nếu một bên là index và bên kia là manifest con.

## 9. Xác minh chữ ký số của image

Chữ ký số giúp liên kết một artifact với danh tính hoặc khóa ký. Quy trình xác minh cần kiểm tra cả chữ ký lẫn policy tin cậy.

Một chữ ký có thể chứng minh:

- Nội dung được ký khớp với digest.
- Người ký hoặc workload ký có quyền theo policy.
- Artifact chưa bị thay đổi sau khi ký.
- Có thể đối chiếu identity, certificate hoặc public key với nguồn đã phê duyệt.

Chữ ký không chứng minh code không có lỗi hoặc nhà phát hành không bị xâm nhập. Nếu pipeline hợp lệ bị compromise, nó vẫn có thể ký image độc hại.

### Cosign

Cosign là công cụ trong hệ sinh thái Sigstore để ký và xác minh container image cùng các artifact liên quan. Với keyless signing, verifier cần ràng buộc identity và OIDC issuer được mong đợi, không chỉ chạy lệnh verify và coi mọi kết quả hợp lệ là đáng tin.

Ví dụ xác minh image theo digest với identity policy cụ thể:

~~~bash
cosign verify \
  --certificate-identity "release@example.org" \
  --certificate-oidc-issuer "https://issuer.example.org" \
  registry.example.com/vendor/runtime@sha256:<digest>
~~~

Các giá trị identity và issuer trên chỉ là placeholder. Phải lấy giá trị chính thức từ chính sách ký của nhà phát hành. Nếu vendor ký bằng key pair, cần xác minh bằng public key được phân phối qua kênh tin cậy và quản lý vòng đời khóa.

### Notation

Notation là công cụ ký và xác minh artifact theo hệ sinh thái Notary Project/OCI. Việc xác minh cần trust store và trust policy phù hợp.

~~~bash
notation verify registry.example.com/vendor/runtime@sha256:<digest>
~~~

Lệnh chỉ có ý nghĩa khi môi trường đã cấu hình trust policy đúng cho registry, signer và certificate. Không dùng trust policy quá rộng khiến mọi signer hoặc mọi registry đều được chấp nhận.

### Không bỏ qua danh tính người ký

Khi xác minh signature, cần kiểm tra:

- Signature có gắn với digest đang dùng không?
- Certificate/public key có thuộc tổ chức dự kiến không?
- Keyless identity có đúng repository, workflow và issuer không?
- Thời điểm ký và transparency evidence có hợp lệ theo policy không?
- Trust root và certificate chain có được quản lý an toàn không?
- Policy có giới hạn signer theo repository/environment không?

## 10. SBOM: biết image chứa những thành phần nào

SBOM (Software Bill of Materials) là danh mục thành phần phần mềm trong artifact. SBOM giúp nhận diện package, phiên bản, quan hệ dependency và license để đánh giá ảnh hưởng khi có lỗ hổng.

Một SBOM hữu ích nên:

- Gắn với đúng image digest.
- Có định dạng tiêu chuẩn như SPDX hoặc CycloneDX.
- Nêu package hệ điều hành và dependency ứng dụng khi công cụ hỗ trợ.
- Ghi nhận version, package URL hoặc định danh tương đương.
- Có metadata về công cụ và thời điểm tạo.
- Được lưu cùng artifact hoặc trong hệ thống quản lý provenance.

Có thể dùng công cụ như Syft để tạo SBOM từ image:

~~~bash
syft registry.example.com/vendor/runtime@sha256:<digest> -o cyclonedx-json
~~~

Cú pháp và loại output phụ thuộc phiên bản công cụ. Có thể dùng scanner hoặc registry platform đã được tổ chức phê duyệt để tạo và lưu SBOM.

SBOM không tự đánh giá mức độ nguy hiểm. Nó giúp trả lời “có package nào trong image?”; scanner và advisory giúp trả lời “package đó có lỗ hổng nào?”. SBOM cũng có thể không phát hiện mọi thành phần được nhúng tĩnh hoặc binary không có metadata.

## 11. Provenance và quy trình build

Provenance mô tả nguồn và cách một artifact được tạo ra. Với container image, provenance hữu ích có thể ghi:

- Source repository và commit.
- Builder identity và build platform.
- Build workflow hoặc pipeline.
- Build parameters và materials đầu vào.
- Base image digest.
- Thời điểm build.
- Artifact digest đầu ra.
- Quan hệ giữa source, build và output.

Một attestation provenance được ký và gắn với image giúp verifier kiểm tra image có được build bởi pipeline đã phê duyệt hay không.

~~~mermaid
flowchart LR
    A["Source commit"] --> B["CI builder có danh tính"]
    C["Base image digest"] --> B
    D["Dependency lockfiles"] --> B
    B --> E["Image digest"]
    B --> F["Provenance attestation"]
    B --> G["SBOM"]
    E --> H["Registry"]
    F --> H
    G --> H
    H --> I["Policy verification trước deploy"]
~~~

Khi đánh giá base image, provenance có thể cho biết image được build từ source nào, dùng workflow nào và có dùng base image khác hay không. Nếu chỉ có image binary mà không có thông tin nguồn hoặc build, khả năng điều tra và tái tạo sẽ thấp hơn.

Không nhầm label do image tự khai báo với provenance đã được xác minh bằng chữ ký. Một label có thể ghi source repository tùy ý; attestation cần có chữ ký và policy xác thực.

## 12. Quét lỗ hổng và đánh giá rủi ro

Một base image đáng tin vẫn có thể chứa CVE. Nhà phát hành có quy trình tốt cũng không thể bảo đảm mọi package luôn không có lỗ hổng. Cần quét image ở thời điểm phê duyệt và tiếp tục theo dõi sau khi đưa vào sử dụng.

Có thể dùng scanner như Trivy:

~~~bash
trivy image registry.example.com/vendor/runtime@sha256:<digest>
~~~

Hoặc dùng scanner của registry, nền tảng CI hoặc công cụ quản lý lỗ hổng đã được tổ chức chấp thuận.

Khi đọc kết quả scan, xem xét:

- Package và version bị ảnh hưởng.
- CVE và nguồn advisory.
- Severity và điểm CVSS nếu có.
- Package có nằm trong runtime path hay chỉ là công cụ không dùng không.
- Có bản vá hoặc phiên bản thay thế chưa?
- Vendor có backport fix không?
- Có exploit đã biết hoặc mức độ khai thác thực tế không?
- Image có được triển khai trong môi trường phơi bày Internet không?
- Có biện pháp giảm thiểu tạm thời nào không?

Không chỉ nhìn tổng số CVE. Hai image có cùng số lỗ hổng có thể có rủi ro khác nhau đáng kể. Một lỗ hổng critical trong thư viện được ứng dụng gọi trực tiếp cần ưu tiên cao hơn một finding không reachable hoặc package không được dùng, nhưng mọi ngoại lệ phải có bằng chứng và thời hạn.

### Scanner có giới hạn

Scanner có thể:

- Không nhận diện package tự build hoặc binary không có metadata.
- Báo false positive khi distro backport bản vá.
- Dùng database vulnerability cũ hoặc chưa cập nhật.
- Không đánh giá được cấu hình runtime và hành vi của entrypoint.
- Không phát hiện logic độc hại trong source hoặc binary.

Kết hợp scanner với advisory của vendor, SBOM, chữ ký, provenance, review Dockerfile và kiểm thử runtime.

## 13. Xây dựng tiêu chí đánh giá nhà phát hành

Một bảng đánh giá có thể dùng để chuẩn hóa quyết định. Điểm số là công cụ hỗ trợ thảo luận, không phải phép chứng minh an toàn tuyệt đối.

| Tiêu chí | Bằng chứng cần tìm | Câu hỏi đánh giá |
|---|---|---|
| Danh tính | Website, namespace, liên kết registry, signer identity | Có xác minh đúng tổ chức không? |
| Nguồn build | Source repository, Dockerfile, build workflow | Có biết image được tạo từ đâu không? |
| Chữ ký | Signature và trust policy | Có xác minh được digest và người ký không? |
| SBOM | SPDX/CycloneDX gắn digest | Có biết package và dependency không? |
| Provenance | Attestation có chữ ký | Có truy xuất source, builder và base materials không? |
| Bảo trì | Release notes, commit, lịch cập nhật | Image có được duy trì chủ động không? |
| Bảo mật | Security policy, advisory, CVE response | Có quy trình tiếp nhận và vá lỗ hổng không? |
| Vòng đời | Support matrix, EOL dates | Phiên bản có còn hỗ trợ không? |
| Tương thích | Kiến trúc, libc, runtime, test matrix | Có chạy đúng ứng dụng không? |
| License | License metadata và điều khoản phân phối | Có phù hợp chính sách tổ chức không? |
| Hỗ trợ | SLA, support channel, escalation | Ai chịu trách nhiệm khi có sự cố? |

### Phân loại kết quả đánh giá

Có thể phân loại nguồn thành:

- **Được phê duyệt:** danh tính, digest/signature, bảo trì và policy đáp ứng yêu cầu.
- **Được phê duyệt có điều kiện:** còn thiếu một số bằng chứng nhưng có biện pháp giảm thiểu, owner và thời hạn rõ.
- **Chỉ dùng cho thử nghiệm:** nguồn cộng đồng hoặc chưa đủ bằng chứng, không có dữ liệu/credential thật.
- **Bị từ chối:** không xác minh được publisher, có dấu hiệu giả mạo, hết hỗ trợ hoặc vi phạm policy.

Không dùng một điểm tổng duy nhất để bỏ qua điều kiện bắt buộc như chữ ký sai, publisher không xác minh được hoặc image đã EOL.

## 14. Quy trình chọn và phê duyệt base image

Một quy trình có thể lặp lại:

1. Xác định ứng dụng cần runtime, libc, kiến trúc và thư viện hệ thống nào.
2. Tìm base image từ tài liệu chính thức của dự án/vendor hoặc distro.
3. Xác minh registry, namespace, repository và publisher.
4. Kiểm tra release cadence, security policy và EOL.
5. Chọn biến thể phù hợp: full, slim, distroless hoặc scratch.
6. Pull image và ghi lại digest cùng platform.
7. Xác minh chữ ký và signer identity theo trust policy.
8. Lấy SBOM và provenance nếu có.
9. Quét lỗ hổng và đánh giá các finding theo mức rủi ro.
10. Kiểm tra user mặc định, entrypoint, package, label và history.
11. Chạy compatibility test và integration test của ứng dụng.
12. Ghi quyết định phê duyệt, owner, digest và thời hạn review.
13. Pin digest trong Dockerfile hoặc build configuration.
14. Theo dõi advisory và tạo quy trình cập nhật định kỳ.

~~~mermaid
flowchart TD
    A["Xác định yêu cầu ứng dụng"] --> B["Tìm nguồn chính thức"]
    B --> C["Xác minh publisher và repository"]
    C --> D{"Danh tính hợp lệ?"}
    D -->|Không| X["Từ chối hoặc cách ly"]
    D -->|Có| E["Kiểm tra vòng đời và bảo trì"]
    E --> F["Pull theo tag, ghi nhận digest"]
    F --> G["Verify signature / provenance"]
    G --> H["SBOM và vulnerability scan"]
    H --> I["Kiểm thử tương thích"]
    I --> J{"Đạt policy?"}
    J -->|Không| X
    J -->|Có| K["Phê duyệt và pin digest"]
    K --> L["Theo dõi và cập nhật định kỳ"]
~~~

## 15. Dùng base image đã phê duyệt trong Dockerfile

Ví dụ tham chiếu digest đã được tổ chức phê duyệt:

~~~dockerfile
FROM registry.example.com/platform/jre:21-slim@sha256:<approved-digest>

WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Trong ví dụ:

- Registry và namespace trỏ tới nguồn nội bộ đã phê duyệt.
- Tag giúp người đọc nhận biết dòng phiên bản.
- Digest pin nội dung cụ thể.
- COPY chỉ đưa artifact cần chạy vào image.
- USER chạy ứng dụng bằng UID/GID không đặc quyền.

Digest trong ví dụ là placeholder, cần thay bằng digest thực tế đã xác minh. Khi cập nhật base image, quy trình phải lấy digest mới, xác minh chữ ký/SBOM, quét lại và chạy test trước khi merge.

### Dùng multi-stage build để tách build tools

~~~dockerfile
FROM registry.example.com/platform/maven:3.9-jdk21@sha256:<builder-digest> AS build
WORKDIR /src
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests package

FROM registry.example.com/platform/jre:21-slim@sha256:<runtime-digest>
WORKDIR /app
COPY --from=build --chown=10001:10001 /src/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Builder image có compiler và build tools; runtime image chỉ chứa môi trường cần chạy ứng dụng. Cả hai base image đều phải được đánh giá nguồn và pin digest. Multi-stage không tự bảo đảm artifact build an toàn nếu dependency, plugin hoặc builder bị compromise.

## 16. Cập nhật base image mà vẫn kiểm soát được build

Pin digest giúp build ổn định, nhưng nếu giữ digest cũ mãi thì image có thể bỏ lỡ security update. Cần một quy trình refresh có chủ đích.

Một vòng cập nhật:

1. Theo dõi release và advisory từ publisher.
2. Xác định digest mới trong cùng dòng phiên bản được hỗ trợ.
3. Xác minh lại publisher, signature và provenance.
4. Lấy SBOM và quét CVE.
5. Cập nhật digest trong Dockerfile hoặc lock/metadata.
6. Build image mới trong CI.
7. Chạy unit, integration, compatibility và security tests.
8. So sánh package inventory và thay đổi ngoài dự kiến.
9. Ký image đầu ra và lưu provenance.
10. Triển khai canary, theo dõi metrics/log rồi mở rộng.
11. Giữ khả năng rollback về digest đã phê duyệt trước đó.

Không tự động chuyển từ một major version sang major version khác chỉ vì tag latest thay đổi. Nâng major cần kiểm thử tương thích và đánh giá hỗ trợ ứng dụng.

### Tự động hóa mà vẫn cần policy

Bot cập nhật dependency hoặc base image có thể tạo pull request khi digest mới xuất hiện. Tuy nhiên, pipeline chỉ nên merge tự động khi policy xác minh được nguồn, chữ ký, lỗ hổng và test. Không cho phép bot tự động cập nhật sang bất kỳ repository hoặc signer nào chỉ vì tag cùng tên.

## 17. Registry mirror và base image nội bộ

Tổ chức có thể mirror base image từ upstream sang registry nội bộ để:

- Giảm phụ thuộc vào Internet khi build.
- Kiểm soát nguồn được phép sử dụng.
- Lưu trữ image đã phê duyệt.
- Quản lý retention và audit.
- Tạo điểm quét và ký lại theo policy nội bộ.

Mirror không tự làm image đáng tin hơn. Nếu mirror một image không rõ nguồn, tổ chức chỉ sao chép rủi ro vào registry của mình.

Một quy trình mirror nên:

- Chỉ nhận nguồn upstream trong allowlist.
- Ghi lại registry/repository/digest upstream.
- Xác minh signature và provenance trước khi nhập.
- Quét image và lưu SBOM.
- Giữ quan hệ giữa digest upstream và digest nội bộ nếu quá trình copy/repack làm thay đổi manifest.
- Ký artifact nội bộ sau khi phê duyệt, nếu policy yêu cầu.
- Không ghi đè tag đã được dùng trong production nếu muốn bảo đảm tính bất biến.
- Giới hạn quyền push, delete và sửa tag.
- Theo dõi advisory upstream để refresh mirror.

Nếu mirror chỉ copy nguyên manifest và layer, digest có thể được giữ nguyên. Nếu công cụ chuyển đổi, thêm metadata hoặc tạo lại manifest, digest có thể thay đổi. Cần lưu mapping và bằng chứng tương ứng thay vì giả định digest luôn giống nhau.

## 18. Những dấu hiệu cảnh báo khi đánh giá base image

Nên dừng phê duyệt hoặc yêu cầu điều tra thêm nếu gặp các dấu hiệu:

- Không xác định được tổ chức hoặc maintainer.
- Registry/repository không được website chính thức liên kết.
- Namespace gần giống tên vendor nhưng không trùng.
- Tag latest là tham chiếu duy nhất, không có version hoặc digest.
- Không có release note, changelog hoặc lịch sử cập nhật trong thời gian dài.
- Distro hoặc runtime đã EOL.
- Không có cách nhận security advisory.
- Dockerfile hoặc build script không công khai khi dự án tuyên bố build minh bạch.
- Image chạy script tải từ URL không cố định lúc startup.
- Entrypoint có hành vi không liên quan đến mục đích ứng dụng.
- Image yêu cầu privileged, host network hoặc mount Docker socket mà không có lý do rõ.
- Signature không hợp lệ hoặc signer identity không đúng.
- SBOM/provenance không khớp digest.
- Package inventory có thành phần không giải thích được.
- Kết quả scan có lỗ hổng nghiêm trọng nhưng không có bản vá hay kế hoạch xử lý.
- Image không hỗ trợ kiến trúc cần triển khai hoặc có biến thể khác nhau ngoài dự kiến.

Một dấu hiệu đơn lẻ chưa phải lúc nào cũng chứng minh image độc hại, nhưng phải có người chịu trách nhiệm điều tra và ghi lại quyết định.

## 19. Ví dụ đánh giá hai lựa chọn

Giả sử một API Java cần JRE 21 trên Linux amd64 và arm64. Nhóm đang cân nhắc hai nguồn:

| Tiêu chí | Lựa chọn A: vendor runtime | Lựa chọn B: image cộng đồng |
|---|---|---|
| Registry | Được liên kết từ tài liệu vendor | Tên repository gần giống vendor |
| Publisher | Tổ chức xác minh được | Maintainer cá nhân, ít thông tin |
| Release | Có version và lịch cập nhật | Tag latest, lịch sử không rõ |
| Signature | Có identity và policy xác minh | Không tìm thấy signature |
| SBOM | Có SBOM gắn digest | Không có |
| Support | Có ma trận phiên bản | Không nêu vòng đời |
| Platform | Có amd64 và arm64 | Chỉ thấy amd64 |
| Quyết định ban đầu | Đưa vào quy trình kiểm thử/phê duyệt | Không dùng cho production khi chưa xác minh |

Lựa chọn A có nhiều bằng chứng hơn, nhưng vẫn phải quét lỗ hổng, kiểm tra digest, cấu hình user và compatibility. Lựa chọn B không được chấp thuận chỉ vì tên image giống vendor hoặc kích thước nhỏ.

## 20. Checklist phê duyệt base image

- [ ] Xác định ứng dụng cần runtime, libc, kiến trúc và thư viện nào.
- [ ] Tìm image từ tài liệu hoặc website chính thức của dự án/vendor.
- [ ] Xác minh registry hostname, namespace và repository.
- [ ] Xác minh danh tính publisher và maintainer.
- [ ] Kiểm tra official/verified badge như một tín hiệu, không dùng làm bằng chứng duy nhất.
- [ ] Kiểm tra source repository, Dockerfile và build workflow nếu có.
- [ ] Xác nhận phiên bản distro/runtime còn được hỗ trợ.
- [ ] Kiểm tra security policy, advisory và lịch cập nhật.
- [ ] Chọn full, slim, Alpine, distroless hoặc scratch theo yêu cầu thực tế.
- [ ] Kiểm tra ABI, libc, CA certificates, timezone và native dependency.
- [ ] Pull image và ghi lại digest cùng platform.
- [ ] Xác minh chữ ký và signer identity theo trust policy.
- [ ] Kiểm tra SBOM và provenance gắn với đúng digest.
- [ ] Quét lỗ hổng và ghi nhận ngoại lệ có owner/thời hạn.
- [ ] Kiểm tra user, entrypoint, environment, labels và layer history.
- [ ] Pin digest trong Dockerfile hoặc build configuration.
- [ ] Lưu quyết định phê duyệt và kế hoạch refresh/rotation digest.
- [ ] Theo dõi CVE, EOL và thay đổi từ nhà phát hành.

## Những nhầm lẫn thường gặp

### Image có official trong tên là image chính thức

Tên repository do người phát hành tự chọn. Cần xác minh registry, namespace và liên kết từ website hoặc tài liệu chính thức.

### Verified publisher nghĩa là image không có lỗ hổng

Nhãn xác minh thường nói về danh tính/tư cách publisher theo chương trình của registry. Nó không thay thế scan, signature verification và đánh giá bảo trì.

### Official image do Docker viết và chịu trách nhiệm toàn bộ

Nhiều Official Images được duy trì bởi upstream project hoặc cộng đồng theo quy trình chương trình. Cần xem maintainer và source thực tế.

### Tag version cố định là bất biến

Tag có thể được di chuyển. Digest mới là định danh nội dung phù hợp để pin và đối chiếu artifact.

### Digest chứng minh image do vendor phát hành

Digest nhận diện nội dung. Muốn xác minh publisher cần chữ ký, identity và trust policy.

### Image nhỏ nhất luôn an toàn nhất

Image nhỏ có thể thiếu CA certificates, libc tương thích, timezone hoặc công cụ chẩn đoán. Kích thước chỉ là một yếu tố; phải kiểm thử và đánh giá nguồn.

### Distroless hoặc scratch tự động an toàn

Image tối giản giảm một số thành phần nhưng không loại bỏ lỗ hổng trong ứng dụng, thư viện hoặc kernel. Nguồn và quy trình cập nhật vẫn cần được xác minh.

### Scanner báo không có CVE nghĩa là image an toàn

Scanner có thể bỏ sót thành phần, dùng database cũ hoặc không đánh giá hành vi độc hại. Cần kết hợp nhiều bằng chứng.

### Mirror nội bộ làm image đáng tin

Mirror chỉ thay đổi nơi phân phối. Nếu không xác minh upstream, digest, signature và provenance, rủi ro vẫn còn.

## Tự kiểm tra

1. Base image ảnh hưởng đến những thành phần và thuộc tính nào của image ứng dụng?
2. Official image, vendor image và community image khác nhau ở trách nhiệm bảo trì ra sao?
3. Vì sao phải xác minh registry, namespace và repository từ tài liệu chính thức?
4. Verified publisher badge chứng minh điều gì và không chứng minh điều gì?
5. Typosquatting có thể xảy ra với container image như thế nào?
6. Vì sao cần kiểm tra vòng đời hỗ trợ và security advisory của distro?
7. Khi nào nên chọn slim, Alpine, distroless hoặc scratch?
8. Tag và digest khác nhau như thế nào khi build cần tái lập?
9. Digest có chứng minh danh tính nhà phát hành không? Cần thêm bằng chứng gì?
10. Chữ ký Cosign hoặc Notation cần xác minh những thông tin nào?
11. SBOM và provenance trả lời hai câu hỏi khác nhau nào?
12. Vì sao scanner báo không có CVE chưa đủ để phê duyệt image?
13. Một registry mirror nội bộ cần giữ lại những thông tin nguồn gốc nào?
14. Hãy lập quy trình phê duyệt một base image Java production, từ xác minh publisher đến pin digest và cập nhật bảo mật.

Khi xác minh đúng nguồn, đánh giá trách nhiệm của nhà phát hành và gắn quyết định với digest, chữ ký, SBOM cùng provenance, người học có thể chọn base image có căn cứ và quản lý rủi ro chuỗi cung ứng từ bước đầu tiên của quá trình build.

