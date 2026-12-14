# Lựa chọn nguồn base image và tiêu chí tin cậy

Một container image không được tạo ra từ khoảng trống: phần lớn ứng dụng bắt đầu bằng **base image** chứa hệ điều hành tối giản, runtime ngôn ngữ, thư viện hệ thống, certificate bundle và những cấu hình mặc định. Base image do ai phát hành, lấy ở registry nào, được build từ mã nguồn nào, còn được vá lỗi không và có thể kiểm chứng nguồn gốc không sẽ ảnh hưởng đến **toàn bộ chuỗi cung ứng phần mềm** và bề mặt tấn công của workload.

Trong chương **Thiết kế image** thuộc học phần **DEVSECOPS_CONTAINER_SECURITY**, người học xây dựng tư duy bảo mật container xuyên suốt quá trình build, phân phối và chạy workload: thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài học này tập trung vào câu hỏi đầu tiên trong quy trình đó: **Chọn nguồn base image nào, theo tiêu chí tin cậy nào và xác minh quyết định bằng bằng chứng gì?**

> Nguyên tắc cốt lõi: **độ tin cậy không đến từ tên image, số lượt tải, độ nhỏ của image hay một lần scan cho kết quả đẹp**. Cần đánh giá có hệ thống **nguồn phát hành, khả năng kiểm chứng artifact, vòng đời hỗ trợ, thành phần, bề mặt tấn công, khả năng tương thích và khả năng cập nhật an toàn**.

Các ví dụ sử dụng tên repository/registry giả định. Chúng mang tính minh họa, **không phải khuyến nghị rằng tag hay digest cụ thể đã được kiểm chứng**. Chỉ kéo image, kết nối registry và triển khai trong môi trường thực hành được tổ chức cho phép.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích base image, parent image, image layers, OCI image manifest/index, tag, digest và quan hệ giữa image build với image runtime.
2. Lập threat model cho nguồn base image: registry, publisher, CI builder, dependency, chữ ký, credential và quá trình phát hành.
3. So sánh các loại nguồn: official/verified publisher image, image do vendor quản lý, image nội bộ và image không rõ nguồn; chỉ rõ giới hạn của từng nhãn tin cậy.
4. Đặt bộ **tiêu chí chấp nhận có bằng chứng**: danh tính publisher, provenance/attestation, ký số, SBOM, CVE, hỗ trợ bảo mật, tính tương thích, cấu hình mặc định, license và khả năng truy xuất/rollback.
5. Phân biệt pin tag với pin digest; xác minh chữ ký gắn với danh tính tin cậy; nhận biết vấn đề multi-platform image và ảnh hưởng của mirror/proxy.
6. Thực hiện checklist lựa chọn image, thiết kế luồng CI/CD kiểm chứng trước build/deploy, quản lý bản vá và phản ứng khi base image mất độ tin cậy.

## 1. Base image là gì và nằm ở đâu trong chuỗi cung ứng?

**Base image** là một image dùng ở câu lệnh `FROM` để tạo stage tiếp theo trong Dockerfile hoặc Containerfile. Một image có thể bắt đầu từ distro user-space, một image runtime ngôn ngữ, một tập binary tối thiểu hoặc `scratch` (nền trống đặc biệt). Khi build, các lớp filesystem, config và metadata từ base image tạo nên một phần của image kết quả.

Ví dụ Dockerfile để hiểu quan hệ, **chưa pin digest và không nên đưa nguyên trạng vào release production**:

~~~dockerfile
# Ví dụ khái niệm: base runtime được tham chiếu theo tag.
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
CMD ["python", "/app/app.py"]
~~~

Đoạn này minh họa: các thư viện/runtime từ `python:3.12-slim` và file ứng dụng có mặt trong image cuối. Chạy `USER 10001` giúp giảm một số quyền runtime nhưng **không xác minh được nguồn base**, không bảo đảm image không có CVE và không thay các kiểm soát Pod/host.

### 1.1. Phân biệt khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Điều phải kiểm chứng |
| --- | --- | --- |
| **Base image** | Image dùng làm nền ở một build stage | Ai phát hành, digest, lớp/thành phần, hỗ trợ |
| **Parent image** | Image nguồn của bước dẫn đến một image khác | Quan hệ với image ứng dụng có thể không còn rõ chỉ qua final metadata |
| **Layer** | Một phần filesystem thay đổi trong chuỗi image | File và dữ liệu cũ vẫn có thể tồn tại trong layer dù bị xóa ở layer sau |
| **OCI manifest** | Mô tả config và layer digests của một platform artifact | Digest cụ thể, media types, kích thước, platform |
| **OCI image index / manifest list** | Trỏ tới nhiều image manifest theo kiến trúc/nền tảng | Các platform entries có thể khác lớp, package và kết quả scan |
| **Tag** | Tên tham chiếu dạng `repo:tag` | Có thể trỏ tới digest mới; tag không phải khóa bất biến |
| **Digest** | Định danh nội dung dựa trên hash, ví dụ `sha256:...` | Phải biết digest áp cho index hay manifest nào |
| **SBOM** | Danh sách thành phần/phụ thuộc phần mềm và metadata | Phạm vi, độ đầy đủ, nguồn tạo và mối liên hệ với artifact |
| **Provenance / attestation** | Bằng chứng mô tả nguồn và quy trình build do chủ thể nào khai báo | Danh tính builder, nguồn, tham số và việc ràng buộc với digest |
| **Chữ ký image** | Chứng cứ mật mã liên kết một subject/artifact với signer theo cơ chế ký | Signer có thực sự được tin cậy, chứng chỉ/khóa và policy xác minh |

**Image digest xác nhận nội dung đã tham chiếu**, không tự chứng minh nội dung đó an toàn. **Chữ ký xác nhận mối liên hệ với signer/identity theo cơ chế xác minh**, không tự xác nhận signer có quy trình build tốt. **SBOM cho biết thành phần theo phạm vi quan sát**, không bảo đảm liệt kê mọi lỗi hay mã độc.

### 1.2. Các tầng tin cậy từ source đến runtime

~~~mermaid
flowchart TD
    SRC["Source / upstream projects"]
    BUILD["Builder và pipeline của publisher"]
    IMG["OCI base image + digest"]
    REG["Registry / mirror / proxy cache"]
    APP["CI build image ứng dụng"]
    VERIFY["Policy: provenance, signature, SBOM, scan"]
    DEPLOY["Admission / deployment"]
    POD["Pod/container trên node"]
    SRC --> BUILD
    BUILD --> IMG
    IMG --> REG
    REG --> APP
    APP --> VERIFY
    VERIFY --> DEPLOY
    DEPLOY --> POD
    UP["Các mốc vá lỗi và phát hành mới"] -.-> BUILD
~~~

Mỗi mũi tên là một **điểm cần duy trì tính toàn vẹn và danh tính nguồn**. Nếu tin registry nhưng không xác minh publisher, một namespace/repository giả mạo vẫn có thể lọt vào build. Nếu chỉ xác minh publisher nhưng kéo image theo tag có thể đổi, việc tái lập build sau này có thể dùng nội dung khác.

## 2. Vì sao lựa chọn nguồn base image là quyết định bảo mật?

Base image có thể mang theo:

- **Thư viện hệ thống**, package manager metadata, libc, OpenSSL hoặc bộ thư viện crypto, CA certificates, timezone data.
- **Runtime ngôn ngữ** (JVM, Python, Node.js, .NET, Go runtime nếu dùng) và các dependency liên quan.
- **Binary công cụ** như shell, package manager, debug utilities, download client — cần cho vận hành nhưng cũng có thể tăng bề mặt khi ứng dụng bị chiếm quyền.
- **User/group và permissions mặc định**, entrypoint, environment variables, working directory.
- **Lớp cũ**, package đã bị xóa/che khuất hoặc artifact không mong muốn từ quá trình build trước.
- **Các giả định về kernel/API/CPU architecture** và driver, ảnh hưởng khả năng chạy trên node.

Một base image không được cập nhật có thể mang lỗ hổng đã được công bố. Một image do bên không đáng tin phát hành có thể cố ý chèn chương trình, certificate hoặc hành vi bất thường. Một image quá tối giản có thể khó điều tra sự cố hoặc thiếu CA/timezone khi ứng dụng cần. Rủi ro **không chỉ là “có nhiều CVE hay không”**.

### 2.1. Tài sản, tác nhân và ranh giới

| Tài sản cần bảo vệ | Tác nhân hoặc sự kiện rủi ro | Đường ảnh hưởng |
| --- | --- | --- |
| Source/release pipeline | Tài khoản publisher bị chiếm, build job bị sửa | Base image phát hành không đúng mã nguồn dự kiến |
| Registry/repository | Namespace giả mạo, credential bị lộ, tag bị ghi đè | CI kéo sai artifact |
| Base image layers | Dependency hoặc package chứa lỗi/mã độc | Mã hoặc thư viện nguy hiểm được kế thừa |
| Chữ ký/chứng chỉ | Key bị lộ, policy tin signer quá rộng | Artifact bất hợp lệ có thể qua kiểm chứng |
| SBOM/scan report | SBOM thiếu package, dữ liệu CVE cũ hoặc không đúng digest | Ra quyết định bằng chứng không khớp image |
| CI image ứng dụng | Build kéo `latest`, cache thiếu quản lý, secret rò trong build | Image được tạo không tái lập hoặc chứa secret |
| Runtime/host | Base chạy root, thư viện có lỗ hổng, package thừa | Tăng tác động khi ứng dụng bị xâm nhập |

### 2.2. Một đường tấn công có điều kiện

Giả sử tên image không được kiểm soát được đưa vào Dockerfile. Nếu attacker điều khiển nguồn phát hành image hoặc tag được CI tin dùng, rồi CI kéo image đó và triển khai vào hệ thống có secrets, code trong image hoặc runtime phụ thuộc có thể thực thi với những quyền của workload. Thành công và mức ảnh hưởng phụ thuộc vào **đường build/deploy, mức quyền Pod, network, secrets và chính sách admission**.

Đường phòng ngừa cần phối hợp: **allowlist nguồn, publisher identity, digest pin, chữ ký/provenance policy, scan/SBOM, isolation CI, review Dockerfile và runtime hardening**. Một kiểm soát đơn lẻ chỉ giảm một phần rủi ro.

## 3. Các loại nguồn base image và điểm cần đánh giá

### 3.1. Official image không phải đồng nghĩa với “không có lỗi”

Trên một số registry hoặc nền tảng image, có các nhãn như **official**, **verified publisher** hoặc **supported**. Chúng có thể cho biết một mức quy trình đánh giá danh tính hoặc vận hành của nền tảng. Tuy nhiên **phạm vi mỗi nhãn phụ thuộc nhà cung cấp registry và chương trình xác minh**, có thể thay đổi theo thời gian. Không dùng nhãn làm thay thế cho việc xác minh **đúng publisher, đúng repository, đúng digest, vòng đời bảo trì và bằng chứng build**.

Ví dụ, image từ tổ chức nổi tiếng vẫn có thể chứa CVE chưa được vá, có tag không còn hỗ trợ hoặc có default không phù hợp với ứng dụng. Ngược lại một image nội bộ có quy trình ký, rebuild và giám sát tốt có thể đáp ứng chính sách tổ chức dù không có nhãn “official” ở public registry.

### 3.2. Phân loại nguồn theo mức kiểm soát

| Nguồn | Lợi thế tiềm năng | Rủi ro/điều phải xác minh |
| --- | --- | --- |
| Image chính thức do hệ sinh thái runtime/distro duy trì | Tài liệu, cộng đồng, nguồn cập nhật rõ | Ai là maintainer thực tế, release cadence, hỗ trợ tag, lỗ hổng |
| Image do vendor xác minh và hỗ trợ | SLA hoặc quy trình phát hành, bản vá và tư liệu enterprise có thể rõ | Điều khoản support, nguồn package, signing/provenance, platform |
| Image tối giản/distroless từ publisher đáng tin | Ít công cụ/runtime dependencies, có thể giảm bề mặt | Khả năng debug, CA/timezone, libc, quyền user, SBOM và patch cadence |
| Image xây dựng nội bộ từ upstream đã phê duyệt | Chủ động hardening, kiểm soát version, mirror và lịch rebuild | Tổ chức phải tự quản ký số, cập nhật, CVE triage, OS support |
| Image cộng đồng bên thứ ba | Có thể đáp ứng nhu cầu đặc thù | Publisher không rõ, tag mutable, maintainer bị bỏ rơi, provenance thiếu |
| Image copy/mirror qua registry trung gian | Giảm phụ thuộc public registry, kiểm soát availability | Phải kiểm tra danh tính nguồn, digest, chính sách replication, cập nhật và quyền mirror |

**Không nên xếp loại tự động theo “public xấu, private tốt”.** Registry private chỉ giới hạn ai có thể push/pull theo policy; nếu image nội bộ được build từ upstream không đáng tin hoặc thiếu scan, rủi ro vẫn còn.

### 3.3. Xác minh đúng repository và publisher

Tên gần giống nhau có thể gây **typosquatting** hoặc nhầm namespace. Với image, danh tính được xác định bởi:

1. Registry host chính xác.
2. Repository namespace và tên (ví dụ publisher/team và tên image).
3. Chủ thể có quyền push/tag.
4. Nguồn tài liệu chính thức gắn tới repository.
5. Artifact digest thực tế và chứng cứ provenance/signature.

Chỉ nhìn tên cuối của repository như `nginx`, `node` hoặc `python` là chưa đủ để kết luận nguồn. Khi tài liệu vendor dẫn đến registry/repository, cần ghi **đường đầy đủ**; lưu nguồn chuẩn trong allowlist/CI policy, tránh nhập thủ công mỗi lần build.

### 3.4. Dấu hiệu nguồn thiếu tin cậy

Không phải dấu hiệu nào cũng chứng minh image độc hại, nhưng cần điều tra khi:

- Không xác định được ai sở hữu repository hoặc ai chịu trách nhiệm phản ứng CVE.
- Image dùng tag `latest` hoặc tag mơ hồ trong release production và không lưu digest.
- Không có tài liệu về version, OS base, upstream và chính sách cập nhật.
- Publisher đổi đột ngột, repository bị chuyển chủ sở hữu hoặc build pipeline không rõ.
- Không có SBOM/provenance/signature theo chính sách tổ chức, hoặc bằng chứng không khớp artifact.
- Image chứa shell/toolchain/secrets hoặc chạy root ngoài nhu cầu, không được giải thích.
- Nhiều package lỗi thời nhưng không có kế hoạch vá/giảm thiểu; tag đã EOL.
- Registry mirror không rõ replication, lưu giữ artifact và bảo vệ tài khoản quản trị.

Danh sách này là **tín hiệu để kiểm chứng**, không phải kết luận cuối cùng. Một image ít package có thể không có package manager hoặc thông tin OS đầy đủ, khiến scanner không nhận diện được thành phần; số phát hiện thấp có thể phản ánh **thiếu quan sát**.

## 4. Bộ tiêu chí tin cậy: từ danh tính đến khả năng vận hành

Một tổ chức nên xác định **điều kiện bắt buộc (gates)** và **tiêu chí đánh giá theo rủi ro** trước khi chọn image. Điều kiện bắt buộc có thể gồm nguồn cho phép, digest, bằng chứng signer/provenance, không có lỗ hổng vượt ngưỡng chính sách chưa được xử lý và vòng đời hỗ trợ còn hiệu lực.

| Nhóm tiêu chí | Câu hỏi kiểm chứng | Bằng chứng chấp nhận |
| --- | --- | --- |
| **Danh tính nguồn** | Ai xuất bản? Registry/repository có đúng danh tính đã phê duyệt? | Upstream docs, publisher identity, registry namespace ownership |
| **Tính toàn vẹn** | Artifact cụ thể có thể pin bằng digest và kiểm tra lại không? | Digest của index/manifest, registry pull và nội dung được tham chiếu |
| **Chữ ký** | Signer nào được tin, có chính sách khóa/identity phù hợp không? | Kết quả verify theo trust policy, ràng buộc digest |
| **Provenance** | Builder nào, từ nguồn/commit nào, có thể liên kết với artifact không? | Attestation có subject digest, danh tính builder và source/materials |
| **SBOM** | Image gồm thành phần nào, SBOM khớp artifact và có độ đầy đủ đủ dùng không? | SPDX/CycloneDX artifact, timestamp/tool scope |
| **Vulnerability response** | CVE nghiêm trọng được vá/triage theo chính sách không? | Scan theo digest, VEX/triage, CVE advisories, thời hạn remediation |
| **Hỗ trợ và EOL** | Distro/runtime có còn cập nhật bảo mật không? | Lịch hỗ trợ OS/runtime/tag và release notes |
| **Mức tối giản** | Có các runtime/tool/package nào không cần thiết? | Danh sách package, shell/tooling, cấu hình image |
| **Runtime security** | Default user, entrypoint, permissions và file nhạy cảm ra sao? | Image config, Dockerfile, test non-root/read-only |
| **Tương thích** | CPU architecture, libc, CA, timezone, FIPS/crypto hoặc kernel API có phù hợp? | Test trên platform/node và dependency matrix |
| **License/tuân thủ** | Có ràng buộc bản quyền, xuất xứ, xuất khẩu hoặc dữ liệu không? | License metadata/SBOM và review tổ chức |
| **Khả năng phân phối** | Registry có SLA, rate limits, retention, rollback và mirror không? | Policy registry, lịch replication, artifact retention |
| **Tốc độ sửa lỗi** | Khi CVE được công bố, ai rebuild và cách cập nhật downstream? | Cadence, lịch rebuild, owner, SLO/SLA và quy trình thông báo |

### 4.1. Điều kiện bắt buộc khác tiêu chí ưu tiên

Một base image rất nhỏ có thể đạt điểm tốt về bề mặt tấn công nhưng **không thể chấp nhận** nếu nguồn không xác minh hoặc runtime đã EOL. Ngược lại image lớn hơn một chút có thể được ưu tiên khi vendor cung cấp vá lỗi đều đặn, SBOM và chứng cứ build tốt hơn.

**Ví dụ điều kiện bắt buộc** (tổ chức tự đặt ngưỡng):

- Registry + repository nằm trong danh sách cho phép.
- Publisher và nguồn phát hành đã xác minh, có owner xử lý sự cố.
- Mỗi image production được pin theo digest và kiểm chứng chính sách signer/provenance khi áp dụng.
- OS/runtime còn được hỗ trợ, có cơ chế nhận bản vá.
- Phát hiện lỗ hổng phải được triage theo chính sách trước release; ngoại lệ có người phê duyệt, thời hạn và biện pháp bù.
- Phần mềm chạy được dưới UID không đặc quyền và trong Pod security policy dự kiến, trừ ngoại lệ có kiểm chứng.

Các ngưỡng cụ thể cần phù hợp độ nhạy workload và khả năng của pipeline; đừng đưa ra một cutoff CVE áp dụng như chân lý cho mọi image.

### 4.2. Cách ghi bằng chứng có thể kiểm toán

Mỗi quyết định nên ghi: **ngày đánh giá, người chịu trách nhiệm, repository đầy đủ, tag được dùng để tìm, digest đã chọn, platform, signer/identity policy, nguồn SBOM/provenance, kết quả scan và các ngoại lệ**. Khi image được phát hành lại với digest mới, quyết định cũ không tự động áp cho artifact mới.

## 5. Tag, digest, tính tái lập và câu chuyện “image mới nhất”

### 5.1. Tag là tên trỏ tới artifact, không phải artifact

Một tham chiếu thường dùng dạng:

~~~text
registry.example.test/platform/python-runtime:3.12
~~~

`3.12` là tag. Registry có thể cho phép bên sở hữu repository cập nhật tag sang một digest khác; tag như `3.12`, `stable` hoặc `latest` không tự có tính bất biến. Hai lần build ở hai thời điểm có thể lấy **hai nội dung khác nhau**, kể cả Dockerfile không đổi.

Điều này có hai mặt:

- **Tốt cho vá lỗi:** tag tương đối ổn định về API nhưng được chuyển đến image mới có bản vá.
- **Rủi ro cho tái lập và phê duyệt:** pipeline không biết artifact thực tế nào đã được scan/ký nếu chỉ ghi tag.

Vì vậy, môi trường release nên quản lý **tag để khám phá bản cập nhật** nhưng **dùng digest để xác định artifact đã phê duyệt**.

### 5.2. Digest cố định nội dung được tham chiếu

Tham chiếu theo digest có dạng:

~~~text
registry.example.test/platform/python-runtime@sha256:<64-ky-tu-hexa-da-xac-minh>
~~~

Chuỗi trong dấu ngoặc nhọn là placeholder diễn giải, **không phải digest hợp lệ**. Khi triển khai, thay bằng digest thực nhận từ registry và đã kiểm chứng. Digest là hàm băm nội dung manifest/index theo thuật toán tương ứng; nếu nội dung bị thay đổi, digest hợp lệ của artifact đó thay đổi.

**Điểm quan trọng:** pin digest cho khả năng xác định “artifact nào”, nhưng **không tự trả lời “artifact đó do ai xây dựng và có đáng tin không”**. Cần kết hợp chữ ký, provenance, SBOM và policy publisher.

### 5.3. Tag + digest trong Dockerfile

Dockerfile có thể ghi tham chiếu dạng tag kèm digest:

~~~dockerfile
# MẪU: thay chuỗi <DIGEST_DA_XAC_MINH> bằng SHA-256 thực tế.
# Không chạy trực tiếp ví dụ này vì digest còn là placeholder.
FROM registry.example.test/approved/python-runtime:3.12@sha256:<DIGEST_DA_XAC_MINH>
WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py
USER 10001:10001
CMD ["python", "/app/app.py"]
~~~

Khi digest được cung cấp, digest xác định nội dung image được pull theo semantics của công cụ; tag giúp người đọc hiểu dòng version nhưng không phải quyền chọn một artifact tùy ý khác. Cần xác minh digest **khớp chính artifact và platform** đã được phê duyệt. Trong policy, không nên dựa vào tag để chứng minh artifact đã ký.

### 5.4. Rủi ro khi pin mà không cập nhật

Một digest được pin và không đổi trong hai năm giúp dễ tái lập build nhưng có thể giữ lỗ hổng đã được công bố và vá ở release mới. Do đó:

1. Theo dõi upstream advisories và cập nhật ở tag/branch được hỗ trợ.
2. Tự động tạo đề xuất digest mới khi publisher phát hành bản cập nhật phù hợp.
3. Scan và xác minh lại artifact mới, chạy test ứng dụng.
4. Review thay đổi về OS/runtime/libraries, ký và provenance trước khi promote.
5. Lưu digest cũ để rollback có kiểm soát trong chính sách retention.

**Mục tiêu là pin + cập nhật có kiểm soát**, không phải cố định mãi một image cũ hoặc kéo latest mà không có chứng cứ.

### 5.5. Multi-platform: index digest khác manifest digest

Một tag có thể trỏ đến **OCI image index/manifest list** chứa các manifest cho `linux/amd64`, `linux/arm64` hoặc những platform khác. Khi pull, runtime có thể chọn manifest con theo node platform. Cần phân biệt:

| Đối tượng | Định danh | Tác động |
| --- | --- | --- |
| **Index digest** | Hash của object liệt kê nhiều platform | Có thể ổn định tập platform/con trỏ, không phải filesystem của một platform |
| **Platform manifest digest** | Hash manifest riêng cho platform | Xác định config và các layer được dùng trên platform đó |
| **Layer digest** | Hash lớp filesystem được tham chiếu | Bảo toàn nội dung layer riêng |

Khi build và deploy trên nhiều kiến trúc, không được giả định kết quả CVE scan, thư viện, default user và hiệu năng giống nhau chỉ vì **cùng tag hoặc cùng index digest**. Pipeline nên xác minh platform nào được hỗ trợ, chọn đúng artifact và scan/kiểm chứng theo các platform cần triển khai.

### 5.6. Cache và mirror có thể làm thay đổi điều gì?

Registry mirror có thể giữ object theo digest và phục vụ layer để tránh tải trực tiếp upstream. Nếu mirror giữ nguyên artifact OCI không đổi, digest có thể đối chiếu; nếu hệ thống rebuild/convert/modify image, digest có thể thay đổi và cần chuỗi provenance mới.

Rủi ro vận hành gồm:

- Mirror cache tag cũ trong khi upstream đã được vá.
- Đồng bộ không đủ các platform manifests, signatures hoặc attestations.
- Quyền push quá rộng vào repository mirror.
- CI chỉ tin domain mirror mà không kiểm tra nguồn upstream/publisher.
- Artifact retention quá ngắn khiến rollback theo digest không pull lại được.

Vì thế một mirror **không biến image thành đáng tin** chỉ bằng cách chuyển sang domain nội bộ. Cần cơ chế **verify → approve → replicate → retain → monitor**.

## 6. Chữ ký số và provenance: xác minh “ai phát hành, từ đâu”

### 6.1. Signature có thể bảo đảm gì?

Chữ ký artifact sử dụng mật mã để chứng minh rằng một signer/identity đã ký một subject theo cơ chế cụ thể. Với cơ chế ký image OCI, subject thường gắn với digest. Kết quả verify chỉ có ý nghĩa khi **người kiểm tra tin khóa hoặc danh tính đó theo policy được cấu hình**.

Các khái niệm cần tách:

| Khái niệm | Câu hỏi |
| --- | --- |
| Signature cryptographic validity | Chữ ký có khớp subject/dữ liệu và khóa/certificate không? |
| Trusted identity | Signer có thuộc đúng publisher/team/builder mà tổ chức tin không? |
| Artifact binding | Chữ ký trỏ đúng digest đang được kéo/deploy không? |
| Provenance builder/source | Có chứng cứ artifact được tạo từ nguồn/commit và builder mong muốn không? |
| Security policy | Image có thỏa điều kiện CVE, EOL, quyền chạy và yêu cầu release không? |

**Chữ ký hợp lệ của attacker không tạo độ tin cậy.** Nếu policy tin “mọi signer từ một OIDC issuer lớn” mà không ràng buộc danh tính repository/workflow cụ thể, attacker có thể có chữ ký hợp lệ cho image của họ nhưng vẫn không phải publisher được chấp thuận.

### 6.2. Signer theo khóa và signer keyless

- **Key-based signing:** publisher giữ khóa riêng và phát hành chữ ký; người kiểm tra tin public key hoặc certificate chain theo chính sách. Cần bảo vệ khóa, rotate/revoke và ngăn ký nhầm artifact.
- **Keyless signing:** một số hệ sinh thái dùng danh tính workload/OIDC và certificate ngắn hạn để ràng buộc signer với identity, có thể kết hợp transparency log. Người kiểm tra phải ràng buộc **certificate identity, OIDC issuer và các điều kiện provenance**.
- **Transparency log:** hỗ trợ khả năng phát hiện/kiểm tra một số hoạt động ký đã ghi nhận theo mô hình hệ sinh thái; không tự thay thế policy, provenance hay bảo mật khóa/CI.

Tên công cụ ví dụ gồm cosign/Sigstore và những cơ chế ký OCI khác. **Không mặc định tất cả publisher ký theo cùng hệ thống**, hoặc mọi registry đều hỗ trợ attach/copy referrer/attestation theo cùng cách.

### 6.3. Ví dụ kiểm chứng chữ ký theo identity — cú pháp minh họa

Giả sử tổ chức có chính sách chỉ tin image do workflow phát hành của publisher xác định ký. Lệnh dưới đây là **mẫu**, cần thay image digest, certificate identity và issuer bằng giá trị có bằng chứng. Không thể chạy nguyên trạng:

~~~sh
cosign verify \
  --certificate-identity="https://example.test/approved-repo/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  "registry.example.test/approved/runtime@sha256:<DIGEST_DA_XAC_MINH>"
~~~

Đây không phải cam kết publisher dùng GitHub Actions hoặc signer identity trên. Phải xác minh **đúng issuer và identity thật** từ quy trình phát hành chính thức và đọc kết quả verify theo phiên bản công cụ. Không chỉ kiểm tra “exit code 0” của một lệnh có policy quá rộng. Một số chữ ký cần public key hoặc trust root riêng thay cho tham số keyless.

### 6.4. Provenance và attestation nói gì?

**Build provenance** có thể ghi: artifact subject, nguồn git/repository/commit, builder identity, workflow, materials/dependencies và metadata build theo schema tương ứng (ví dụ SLSA/in-toto). Attestation là một cách đóng gói tuyên bố đã ký về artifact và quá trình build.

Để sử dụng hữu ích, phải kiểm tra:

1. Subject digest của attestation trùng artifact đang dùng.
2. Builder identity và workflow thuộc danh sách được phép.
3. Source repository/commit hoặc material phù hợp với release.
4. Attestation được ký/xác thực đúng trust root và policy.
5. Các thông tin mà attestation **không chứng minh** vẫn được giải quyết bằng kiểm thử, scan và review.

Không mặc định có attestation nghĩa là build **tái lập** hoặc source **không có mã độc**. Một attestation có thể là lời khai đúng của builder về một quy trình vẫn chứa lỗi hoặc dependency không đáng tin.

### 6.5. Signer hoặc pipeline mất độ tin cậy

Nếu phát hiện signing key lộ, pipeline bị chiếm hoặc publisher bị takeover:

- Ngừng promote artifact dựa riêng vào signer/identity đó.
- Xác định digest, phiên bản và các workload đang sử dụng artifact liên quan.
- Thu hồi/rotate khóa, certificate policy và quyền CI theo quy trình.
- Kiểm tra transparency/provenance, scan, source/commit và sự kiện registry.
- Chọn artifact đã xác minh từ nguồn tin cậy khác hoặc rebuild trong builder đã khôi phục.
- Ghi nhận bằng chứng và ngoại lệ có thời hạn; không chỉ đổi tag rồi cho rằng sự cố kết thúc.

## 7. SBOM, lỗ hổng và triage theo khả năng ảnh hưởng thực tế

### 7.1. Vì sao cần SBOM của cả base và final image?

Base image có thể chứa package OS, thư viện và runtime; image ứng dụng còn bổ sung thư viện ngôn ngữ, binary và file khác. **SBOM của base** giúp hiểu phần nền; **SBOM của final image** phản ánh tập thành phần sau khi build theo phạm vi công cụ, bao gồm những gì thực sự được đóng gói.

Một SBOM phù hợp nên có:

- Artifact reference và **digest** được liên kết rõ.
- Danh sách package/dependency với tên, version, ecosystem, supplier và identifier khi có.
- Quan hệ dependency hoặc layer/provenance theo định dạng công cụ hỗ trợ.
- Công cụ/phiên bản sinh SBOM, thời điểm và phạm vi quét.
- Định dạng có thể xử lý tự động, ví dụ SPDX hoặc CycloneDX.

**SBOM không phải lệnh cho phép deploy.** Một package không được scanner nhận diện có thể vắng trong SBOM; một SBOM cũ có thể không khớp digest mới. Phải theo dõi completeness và nguồn tạo.

### 7.2. Số lượng CVE không phải điểm tin cậy duy nhất

So sánh hai image có 50 CVE và 3 CVE bằng con số thô có thể sai nếu:

- Image thứ hai không có package metadata khiến scanner bỏ sót thành phần.
- CVE được báo cho package cài nhưng code path chưa bao giờ được gọi.
- CVE có bản vá backport của distro mà version upstream không thể hiện rõ.
- CVE severity khác nhau theo nguồn, điều kiện exploit và mức tiếp cận.
- Image đầu có maintainer phản hồi/vá nhanh, image sau bị bỏ rơi.

Nên xem **CVE severity, exploitability, mức phơi lộ, fix availability, package ownership, thời hạn xử lý, VEX và bằng chứng khả năng truy cập code path**. VEX (Vulnerability Exploitability eXchange) có thể giúp mô tả tình trạng một CVE đối với product/artifact, nhưng **phải đánh giá độ tin cậy của tuyên bố và bằng chứng**; VEX không tự làm CVE biến mất.

### 7.3. Ưu tiên triage theo ngữ cảnh workload

| Câu hỏi | Ví dụ |
| --- | --- |
| CVE ảnh hưởng package nào và package thực sự có trong artifact không? | Thư viện crypto hoặc công cụ debug có trong base |
| Phiên bản chứa bản vá chưa, kể cả backport của distro? | Advisory vendor xác nhận patch dù upstream version nhìn cũ |
| Đường tấn công có thể đạt tới thành phần không? | App nhận input mạng đi vào thư viện parsing |
| Có exploit đang được khai thác ngoài thực tế hoặc có kỹ thuật khai thác khả thi không? | Dùng nguồn tình báo lỗ hổng theo chính sách |
| Có fix mới hoặc một base image khác đáp ứng chức năng không? | Chọn bản vá còn hỗ trợ |
| Đặc quyền, network, volume, secrets của Pod làm tăng hậu quả không? | Workload có quyền đọc token cloud rộng |
| Đã có owner, deadline và biện pháp bù nếu chưa có fix không? | NetworkPolicy, hạn chế chức năng, monitoring |

### 7.4. Quy trình scan và tạo SBOM — ví dụ minh họa

Các công cụ phổ biến có thể hỗ trợ quan sát, nhưng không phải mọi lab đều cài sẵn. Tên lệnh dưới đây là **mẫu để người học thực hiện trong môi trường được phép**; image ref là placeholder và cần thay đúng digest:

~~~sh
# Quan sát thành phần của artifact theo digest, nếu có syft.
syft "registry.example.test/approved/runtime@sha256:<DIGEST_DA_XAC_MINH>" \
  -o cyclonedx-json

# Quét lỗ hổng, nếu có trivy và nguồn advisory cập nhật.
trivy image "registry.example.test/approved/runtime@sha256:<DIGEST_DA_XAC_MINH>"
~~~

Output SBOM có thể dài và chứa thông tin nội bộ; không đưa bí mật vào log. Scanner có thể truy cập registry hoặc cơ sở dữ liệu advisory trên mạng; phải tuân thủ chính sách egress/credential. Kết quả cần ghi thời điểm cập nhật vulnerability database và scanner version vì **cùng digest có thể có kết quả CVE khác nhau theo thời gian**.

### 7.5. Scan trước và sau build

Pipeline phù hợp có thể:

1. Scan/triage base image **trước khi** dùng.
2. Xác minh origin/signature/provenance.
3. Build ứng dụng từ digest đã duyệt.
4. Sinh SBOM và scan **final image** để thấy dependency được thêm.
5. Ký/attest final image và gắn kết quả kiểm chứng với final digest.
6. Re-scan image đang chạy khi cơ sở dữ liệu CVE thay đổi.

Chỉ scan base không phát hiện mọi lỗi trong dependency ứng dụng; chỉ scan final có thể thiếu bối cảnh nguồn gốc của base nếu provenance/relationship không được ghi lại.

## 8. Chọn họ base image: distro đầy đủ, slim, Alpine, distroless hay scratch?

Đây là một trong những quyết định thiết kế dễ bị đơn giản hóa thành “càng nhỏ càng bảo mật”. **Kích thước chỉ là một chỉ báo**, không phải phép đo tổng quát cho mức độ tin cậy. Một image nhỏ có thể không được duy trì, thiếu telemetry hoặc chạy một binary có lỗ hổng. Một image lớn hơn có thể được vendor hỗ trợ với bản vá và công cụ xác minh phù hợp.

### 8.1. Các nhóm lựa chọn

| Họ base image | Đặc điểm | Lợi thế có thể có | Rủi ro/điểm cần thử nghiệm |
| --- | --- | --- | --- |
| Distro/runtime tương đối đầy đủ | Nhiều package/công cụ hỗ trợ runtime, debug, package management | Dễ tương thích và vận hành | Nhiều thành phần hơn cần quản lý/cập nhật |
| Distro/runtime `slim` | Giữ các thành phần thiết yếu, loại bớt package | Cân bằng vận hành và kích thước | Vẫn có libc/crypto/packages; thiếu một số công cụ debug |
| Alpine-based | Thường nhỏ, dùng musl libc và công cụ tối giản | Kích thước nhỏ trong nhiều use case | Khác biệt musl/glibc, native extensions, DNS/locale, thư viện biên dịch |
| Distroless/minimal runtime | Chỉ đưa vào runtime/dependencies cần, có thể không có shell/package manager | Giảm công cụ không phục vụ runtime | Khó debug tại chỗ, cần rõ CA, user, timezone, chứng cứ package |
| `scratch` | Nền trống đặc biệt, không có userland mặc định | Chỉ chứa những file do build copy vào | Binary phải tự đáp ứng runtime/deps; thường thiếu CA, timezone, passwd, loader |
| Image hardened từ vendor/nội bộ | Được build theo policy tổ chức, cập nhật và ký | Phù hợp quy trình và kiểm soát | Phụ thuộc đội bảo trì, chi phí cập nhật/cung ứng/khả năng kiểm toán |

**Không có lựa chọn thắng mọi tình huống**. Cần biết phần mềm có dùng glibc, native modules, DNS, timezone, CA roots, NSS, locale, GPU/driver, FIPS mode, file capabilities hay không.

### 8.2. Alpine và tương thích libc

Alpine thường dùng `musl libc`; nhiều ứng dụng viết Go static binary có thể tương thích, nhưng một số binary hoặc native extension được build với `glibc` không chạy nguyên trạng. Tương thích còn phụ thuộc ngôn ngữ, cách build, thư viện và kiến trúc. Tự đổi `FROM` từ Debian-based sang Alpine không đảm bảo runtime hoạt động.

Khi so sánh:

- Test ứng dụng và tất cả đường xử lý thực tế, không chỉ thử chạy lệnh `--version`.
- Kiểm tra cài đặt native extension (Python wheels, Node.js addon, Java native libraries...).
- Test TLS/CA, DNS resolution, locale, timezone và xử lý encoding.
- Kiểm tra cơ chế cập nhật package, advisory và số liệu CVE đúng hệ sinh thái.
- Xem vòng đời support của phiên bản Alpine đang chọn.

**Không nên chọn Alpine chỉ vì báo cáo scan ít CVE hơn** khi scanner có thể thiếu metadata hoặc thư viện ứng dụng bị bỏ sót.

### 8.3. Distroless và scratch không có nghĩa “không thể bị khai thác”

Không có shell trong runtime image có thể làm giảm những công cụ tiện lợi cho attacker và làm image nhỏ hơn. Tuy nhiên ứng dụng vẫn gọi syscall, sử dụng network, thư viện và secrets như thiết kế. Nếu process có quyền đọc token và gọi API, việc thiếu shell **không tự chặn rò rỉ dữ liệu**.

Với distroless hoặc scratch cần kiểm tra:

1. Binary có liên kết động không; dynamic loader và shared libraries có được cung cấp không?
2. TLS cần CA certificates nào; thời gian và timezone có ảnh hưởng logic ứng dụng không?
3. Image có user/GID và quyền file hợp lệ không; non-root có chạy được không?
4. Có khả năng quan sát bằng health, metrics, logging ra stdout/stderr và kernel/runtime telemetry không?
5. Khi gặp sự cố, có runbook debug qua staging, sidecar/debug image được cấp quyền hoặc dữ liệu ngoài container không?
6. Publisher duy trì bản vá cho runtime và các thư viện trong image như thế nào?

**Không khuyến khích nhét shell/debug tools vào production image chỉ để dễ điều tra** nếu tổ chức có quy trình quan sát an toàn khác. Ngược lại, nếu thiếu khả năng chẩn đoán và khôi phục khiến sự cố kéo dài, đó là yếu tố vận hành cần cân nhắc.

### 8.4. Mẫu quyết định theo ứng dụng

| Workload | Lựa chọn nên đánh giá | Điều phải xác minh trước |
| --- | --- | --- |
| API Python dùng native wheels | Runtime Python supported Debian/Ubuntu slim hoặc nền tương thích khác | glibc/native extensions, CA, patch cadence, UID |
| Go static HTTP service | Distroless/static hoặc scratch khi phù hợp | Build static thật, DNS/TLS/CA, thời gian, health |
| JVM service | Runtime JRE tối giản/vendored, version còn hỗ trợ | JDK/JRE security fixes, timezone, CA, memory, architecture |
| GPU ML inference | Image từ vendor/driver stack đáng tin, có thể lớn | CUDA/driver ABI, node compatibility, device plugin, CVE, quyền |
| CI builder | Builder image riêng với build tools | Không đưa build tool/secret sang runtime stage; isolate CI |
| Node agent đặc quyền | Image có nguồn kiểm soát và quyền phù hợp chức năng | Kernel API, capabilities, host mounts, LSM/seccomp và owner ngoại lệ |

Tách lựa chọn base image khỏi runtime hardening: chạy non-root, giảm capabilities, seccomp, AppArmor/SELinux, NetworkPolicy và secret scope vẫn cần ngay cả khi base rất tối giản.

## 9. Vòng đời hỗ trợ, cập nhật và trách nhiệm vá lỗi

### 9.1. “Phiên bản mới” chưa chắc còn được hỗ trợ đúng nhu cầu

Một tag có vẻ mới có thể là bản cuối của nhánh đã hết hỗ trợ. Một image vẫn tải được từ registry không có nghĩa vendor còn cung cấp security patches. Ngược lại, distro có thể **backport bản vá** vào package với version nhìn cũ so với upstream. Quyết định cần dựa vào **advisory và lịch hỗ trợ chính thức của distro/vendor**, không chỉ so sánh version string.

Phân biệt:

- **OS EOL:** distro release không còn nhận security updates theo kênh hỗ trợ đã chọn.
- **Runtime EOL:** phiên bản Java/Python/Node/.NET hoặc framework không còn được duy trì bảo mật.
- **Image tag support:** publisher có thể dừng cập nhật một tag trước hoặc sau ngày EOL runtime.
- **Vendor extended support:** hỗ trợ kéo dài có thể tồn tại nhưng chỉ qua một kênh/package nhất định; phải xác minh điều khoản và độ phủ bản vá.
- **CVE fix availability:** có thể chưa có patch dù release còn hỗ trợ; khi đó cần triage và kiểm soát bù.

### 9.2. Ai chịu trách nhiệm cập nhật phần nào?

| Thành phần | Chủ thể cần xác định | Tình huống thường gặp |
| --- | --- | --- |
| Upstream source/package | Maintainer upstream | Phát hiện và sửa lỗi trong thư viện |
| Distro packages | Distro/vendor security team | Backport patch, công bố advisory |
| Base image artifact | Publisher/build team | Rebuild/publish image mang package đã vá |
| Application dependencies | Nhóm ứng dụng | Nâng thư viện ngôn ngữ, sửa code |
| Final image | CI/release owner | Rebuild, scan, test, ký và push |
| Registry/mirror | Platform team | Đồng bộ, giữ digest, quyền push/pull, retention |
| Runtime deployment | SRE/cluster owner | Cập nhật Pod theo digest, rollout và rollback |

**Base image được vá ở upstream không tự vá các Pod đang chạy.** Cần một pipeline tạo final image mới, kiểm chứng, triển khai và xác nhận workload đã sử dụng digest mới. Đây là phần dễ bị bỏ quên khi đo “thời gian khắc phục CVE”.

### 9.3. Chính sách cập nhật cân bằng tính ổn định và tốc độ

Một quy trình hợp lý:

1. Xác định nhánh version được hỗ trợ (ví dụ major/minor theo chính sách tương thích).
2. Theo dõi release và advisories theo nguồn được duyệt, không chỉ polling `latest`.
3. Khi có digest mới, kiểm tra origin/signature/provenance, SBOM và CVE.
4. Xác định thay đổi OS/runtime/libraries, breaking changes, default user hoặc entrypoint.
5. Build final image với digest mới, chạy unit/integration/security/load smoke tests.
6. Đưa canary/staging lên trước, có cảnh báo và kế hoạch rollback.
7. Promote digest đã duyệt sang production; xác nhận runtime imageID/digest.
8. Ghi lại quyết định, thời điểm và những ngoại lệ còn mở.

Với lỗi có mức ảnh hưởng cao, quy trình cần được ưu tiên theo policy tổ chức; nhưng **đừng bỏ qua xác minh artifact** chỉ vì cần vá gấp. Có thể rút ngắn cửa sổ test bằng kiểm soát khẩn cấp phù hợp và bằng chứng rõ ràng.

### 9.4. Tránh “latest là bản vá an toàn nhất”

Tag `latest` có thể chuyển sang major mới với thay đổi không tương thích hoặc không phản ánh cadence bảo mật thật. Tag version cụ thể có thể vẫn mutable. Digest cũ cố định thì chưa tự cập nhật. Cách tốt hơn là **theo dõi nhánh được hỗ trợ + giải quyết tag thành digest đã xác minh + tạo pull request cập nhật digest + kiểm thử và promote**.

## 10. Cấu hình mặc định của base image và ảnh hưởng runtime

Không chỉ package mà **image config** cũng là một phần của quyết định:

| Thuộc tính | Cần kiểm tra | Nguy cơ nếu bỏ sót |
| --- | --- | --- |
| `USER` | UID/GID mặc định, user namespace mapping | App chạy root trong container hoặc không truy cập volume |
| `ENTRYPOINT` / `CMD` | Binary được chạy, shell wrapper, tín hiệu/exit code | Chạy script không rõ nguồn, xử lý shutdown sai |
| `ENV` | Default env không chứa secret, runtime settings | Secret hoặc cấu hình nhạy cảm bị bake trong image |
| `WORKDIR` | Đường làm việc, mode/owner | Ghi vào đường không cho phép hoặc ghi đè dữ liệu |
| `EXPOSE` | Metadata cổng, không phải firewall rule | Hiểu nhầm image “không expose” đồng nghĩa network bị chặn |
| `HEALTHCHECK` | Cơ chế health theo engine/runtime hỗ trợ | Dùng shell/binary thiếu, kết quả không phản ánh service thực |
| Rootfs contents | OS tools, package databases, CA, licenses | Thành phần ngoài nhu cầu, thiếu CA hoặc xuất xứ không rõ |
| File permissions | Binary, config, scripts, certs | Root/non-root mismatch, file writable ngoài ý muốn |
| Architecture | `linux/amd64`, `linux/arm64`, variant | Deploy lỗi hoặc dùng platform artifact khác chưa scan |

### 10.1. Default user không phải lúc nào cũng giống user production

Một base image có thể mặc định `USER root` để hỗ trợ cài package ở build; image final có thể chuyển sang `USER 10001:10001`. Kubernetes có thể đặt `runAsUser` riêng và thay đổi danh tính ở runtime. Cần xác định **quyền đang dùng ở cả build stage và runtime**, không chỉ nhìn trường trong base manifest.

Chạy non-root giảm rủi ro nhưng không thay việc bảo vệ:

- Docker/CRI socket và hostPath.
- Capabilities/privileged mode và user namespace.
- Seccomp, SELinux/AppArmor.
- Kubernetes ServiceAccount/RBAC và secrets.
- NetworkPolicy/egress và API logic.

### 10.2. Cấu hình runtime tách khỏi việc chọn base

Image tốt không tự đảm bảo Pod tốt. Khi triển khai, nên xem `readOnlyRootFilesystem`, `allowPrivilegeEscalation`, capabilities drop, `seccompProfile`, LSM profile, resource limits, network, volume, service account và node policy. Các kiểm soát cần được cấu hình **ở môi trường chạy**, với bằng chứng node/runtime hỗ trợ, ngay cả khi base image đã được chọn kỹ.

## 11. Multi-stage build: chỉ đưa thành phần cần thiết vào runtime image

Một pattern thường hữu ích là **builder stage** chứa compiler/build tools và **runtime stage** chỉ mang binary/application artifacts cần thiết. Nó làm giảm việc mang toolchain/source/build credentials vào production image, nhưng không tự làm nguồn builder đáng tin hoặc xóa tất cả rủi ro.

### 11.1. Ví dụ ứng dụng Go — minh họa bắt buộc thay digest

Dockerfile sau minh họa hai base image từ nguồn cho phép. Các phần `<BUILD_DIGEST>` và `<RUNTIME_DIGEST>` là placeholder, phải được thay bằng SHA-256 hợp lệ đã xác minh trước khi build:

~~~dockerfile
# MẪU KHÔNG CHẠY TRỰC TIẾP: thay digest từ registry đã kiểm chứng.
FROM registry.example.test/approved/go-builder:1.24@sha256:<BUILD_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -o /out/server ./cmd/server

FROM registry.example.test/approved/static-runtime:1@sha256:<RUNTIME_DIGEST>
WORKDIR /app
COPY --from=build --chown=10001:10001 /out/server /app/server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/app/server"]
~~~

**Điều phải xác minh:**

1. Cả builder và runtime base đều có danh tính publisher, digest, signature/provenance/SBOM và lịch hỗ trợ; **builder có thể tác động vào binary cuối dù không xuất hiện trong runtime layer**.
2. Dependency Go được khóa/kiểm soát theo hệ sinh thái, nguồn download được phép và có cơ chế chống sửa đổi; không để build pull tùy ý từ nguồn không kiểm soát.
3. `CGO_ENABLED=0` giúp tránh một số phụ thuộc vào libc trong trường hợp phù hợp, nhưng **không bảo đảm mọi ứng dụng Go hoạt động đúng** với DNS/user lookup/native dependency khi tắt CGO. Phải test.
4. Static runtime cần đủ CA certificates, timezone hoặc file runtime khác theo ứng dụng; binary phải hỗ trợ platform target.
5. `USER 10001` và `--chown` được đặt với mục đích rõ ràng; vẫn cần kiểm tra Kubernetes SecurityContext, quyền volume và syscalls.
6. Không copy toàn bộ source/build cache, compiler, package manager hay private key từ builder sang runtime.

### 11.2. Tại sao vẫn phải tin builder base?

Ngay cả khi runtime image không có gcc, shell hay package manager, một builder độc hại hoặc bị chiếm có thể thay artifact biên dịch. Do vậy builder image là **đầu vào có quyền ảnh hưởng sản phẩm cuối** và phải được xem trong chuỗi provenance. Chỉ verify runtime base là chưa đủ khi CI sử dụng compiler hoặc build tools từ nguồn ngoài.

### 11.3. Không đóng gói secret vào image layer

Tránh `COPY` file `.env`, private key, registry token, SSH key hoặc tài khoản cloud vào image. Việc xóa secret ở bước `RUN` sau đó có thể chỉ **che file ở layer mới**, không xóa nội dung khỏi layer trước. `ARG` và `ENV` cũng không phải cách an toàn để lưu secret build vì giá trị có thể xuất hiện trong history/metadata/log theo bối cảnh.

Biện pháp:

- Thiết kế `.dockerignore` để loại secret và dữ liệu không cần khỏi build context.
- Dùng secret mounts của công cụ build được phép khi thực sự cần secret, không ghi secret vào layer/output.
- Giới hạn quyền của CI token, rotate khi bị phơi lộ.
- Scan image/layers và kiểm tra log trước release, không xuất dữ liệu nhạy cảm ra SBOM hay artifact.

### 11.4. Distroless không làm mất nhu cầu quan sát

Với runtime image không có shell, cần thiết kế khả năng quan sát từ bên ngoài: stdout/stderr, health endpoint, metrics, structured logs, runtime telemetry và debug procedure có quyền. Không nên ép chạy privileged hoặc mount Docker socket vào Pod để có shell khi image tối giản. Có thể tái hiện lỗi trong staging với debug image riêng đã phê duyệt.

## 12. Quy trình ra quyết định: chặn không đạt chuẩn rồi mới chấm điểm

Một phương pháp hữu ích là dùng **hai vòng**. Vòng đầu kiểm tra điều kiện tối thiểu không được vi phạm; vòng sau so sánh các ứng viên còn hợp lệ theo ưu tiên của workload. Không nên cộng điểm “image rất nhỏ” để bù cho điểm “publisher không xác định”.

### 12.1. Vòng 1 — Mandatory gates

| Gate | PASS khi | FAIL / cần chặn hoặc ngoại lệ khi |
| --- | --- | --- |
| **Nguồn** | Registry/repository/publisher trong allowlist và có owner | Không xác định publisher hoặc nguồn không được phép |
| **Artifact identity** | Pin digest cụ thể, platform được liệt kê và đối chiếu | Chỉ có tag mutable, không lưu artifact đã kiểm tra |
| **Trust evidence** | Chữ ký/provenance đáp ứng policy nếu yêu cầu | Signer sai, chứng cứ không đúng digest, không có trust root |
| **Hỗ trợ bảo mật** | OS/runtime/tag còn kênh cập nhật phù hợp | EOL hoặc vendor không nhận trách nhiệm vá lỗi |
| **Vulnerability policy** | CVE vượt ngưỡng đã được sửa/triage với owner, hạn xử lý | Có phát hiện trọng yếu chưa được xử lý theo policy |
| **Tương thích bắt buộc** | Chạy được trên platform và runtime/security policy dự kiến | Không tương thích libc/architecture/LSM/UID và không có phương án |
| **Tuân thủ** | License/nguồn gốc đáp ứng chính sách tổ chức | Vi phạm điều kiện sử dụng hoặc yêu cầu bắt buộc |
| **Khả năng xử lý sự cố** | Có owner, nguồn thông báo và phương án thay thế/rollback | Artifact không giữ được hoặc không có đường cập nhật khi bị lỗi |

Nếu một gate chưa đủ bằng chứng, trạng thái là **CHƯA XÁC MINH**, không tự coi là PASS. Ngoại lệ phải ghi rõ lý do, phạm vi, người duyệt, biện pháp bù và thời hạn; không nên âm thầm thêm image vào allowlist.

### 12.2. Vòng 2 — Ma trận đánh giá ứng viên

Sau khi qua gates, có thể dùng thang định tính **0 đến 3** trên những tiêu chí tương đối:

- **0:** không đáp ứng hoặc không có bằng chứng.
- **1:** đáp ứng yếu, nhiều giới hạn hoặc chi phí vận hành cao.
- **2:** đáp ứng tốt với một số vấn đề có kế hoạch.
- **3:** đáp ứng rất tốt, có bằng chứng và quy trình vận hành phù hợp.

Chẳng hạn, với API xử lý dữ liệu nhạy cảm cần TLS và cập nhật thường xuyên, nhóm có thể ưu tiên **vòng đời vá lỗi và provenance** cao hơn vài chục MB dung lượng:

| Tiêu chí | Trọng số minh họa | Ứng viên A: runtime slim | Ứng viên B: minimal vendor | Ứng viên C: community |
| --- | ---: | ---: | ---: | ---: |
| Danh tính, ký, provenance | 3 | 3 | 3 | 1 |
| Cadence vá lỗi và hỗ trợ | 3 | 3 | 2 | 1 |
| Tương thích ứng dụng | 3 | 3 | 2 | 2 |
| Bề mặt package/runtime | 2 | 2 | 3 | 2 |
| Khả năng quan sát/vận hành | 2 | 3 | 2 | 1 |
| Phân phối, retention và rollback | 1 | 3 | 2 | 1 |
| Tổng điểm có trọng số | — | **40** | **33** | **19** |

Điểm trong bảng là **giả định để minh họa cách đánh giá**, không phản ánh chất lượng thực của một publisher hay sản phẩm cụ thể. Tổng được tính bằng điểm nhân trọng số (A: 9 + 9 + 9 + 4 + 6 + 3 = 40; B: 9 + 6 + 6 + 6 + 4 + 2 = 33; C: 3 + 3 + 6 + 4 + 2 + 1 = 19). Khi dùng thật, hãy **ghi đúng phép tính và bằng chứng từng điểm**, không sao chép các giá trị giả định. Nếu nguồn C fail gate publisher thì **không được chọn bất kể điểm**.

### 12.3. Bài học từ ma trận

Trọng số giúp thể hiện ưu tiên tổ chức; nó **không chuyển cảm nhận thành sự thật khách quan**. Chấm điểm cần có bằng chứng và lý do. Hai nhóm có workload khác nhau có thể chọn base khác nhau:

- API production có dữ liệu cá nhân ưu tiên publisher/patch provenance, đồng thời yêu cầu CA và non-root.
- Worker batch đã được tách mạng có thể ưu tiên runtime nhỏ và hiệu năng startup.
- Agent GPU cần driver ABI/node support, dù image lớn.
- Build stage có thể chấp nhận nhiều toolchain nhưng phải tách khỏi runtime.

Quyết định tốt nhất là **đáp ứng gates, phù hợp workload, cập nhật được và chứng minh được**.

## 13. Bài thực hành A — Kiểm kê ba ứng viên base image

### 13.1. Tình huống

Nhóm triển khai `inventory-api`, ứng dụng Python 3.12 dùng một extension native, TLS tới PostgreSQL và health endpoint HTTP. Môi trường chạy Kubernetes `linux/amd64`, phải non-root, rootfs chỉ đọc trừ `/tmp` và sử dụng runtime seccomp mặc định. Tổ chức chỉ cho phép image từ registry/repository đã phê duyệt.

Ba ứng viên **giả định**:

| Ứng viên | Mô tả | Vấn đề cần làm rõ |
| --- | --- | --- |
| A | Python runtime slim từ publisher có danh tính được xác minh | Digest/platform, hỗ trợ patch, package & CA, native wheels |
| B | Minimal Python runtime từ vendor khác, có chữ ký/provenance | Tương thích extension, thiếu shell, version support và observability |
| C | Community image do một tài khoản cá nhân xuất bản | Owner, nguồn build, EOL, signature/SBOM và trách nhiệm vá lỗi |

**Không được chọn theo hình ảnh/nhãn trên trang registry hoặc số CVE giả định.** Hãy điền vào bảng bằng kết quả thực từ môi trường được phép; nếu không có quyền network/registry, chỉ trình bày **kế hoạch kiểm chứng** và đánh dấu chưa xác minh.

### 13.2. Bước 1: ghi danh tính nguồn

Đối với từng ứng viên, ghi:

- Registry host và repository đầy đủ.
- Tài liệu nguồn dẫn tới đúng registry/repository và publisher.
- Tag version được đánh giá, thời gian phát hành gần nhất và lịch hỗ trợ.
- Ai có quyền push/tag, có quy trình quản lý credential và report sự cố không.
- Nguồn xác minh chữ ký/provenance, trust root và chính sách tương ứng.

Một repository có tên đẹp hoặc xuất hiện nhiều trên Internet **không đủ**. Với nguồn cộng đồng, chưa xác minh publisher là khoảng trống lớn; không tự hạ yêu cầu chỉ để có đủ ba ứng viên.

### 13.3. Bước 2: quan sát manifest và các platform

Nếu có Docker CLI/Buildx được phép dùng registry và image đã duyệt, có thể tham khảo:

~~~sh
# Thay tham chiếu bằng image có thật từ allowlist.
# Truy vấn remote registry: có thể cần network và auth phù hợp.
docker buildx imagetools inspect \
  registry.example.test/approved/python-runtime:3.12
~~~

Lệnh minh họa giúp xác định manifest/index, digest và các platform theo output của công cụ. Nếu không có `buildx imagetools`, nền tảng có thể cung cấp API registry/OCI inspector, `skopeo` hoặc công cụ tương đương đã được phê duyệt.

Hãy ghi riêng **digest của index** (nếu có) và **platform manifest digest**. Sau đó kiểm tra ứng dụng được xây dựng và node được triển khai ở platform nào. Không tự giả định một digest trong output tương đương tất cả lớp filesystem trên mọi platform.

### 13.4. Bước 3: đối chiếu image config khi đã có image local

Đây là thao tác **đọc metadata** của image đã có trong local image store; không pull hoặc chạy container:

~~~sh
# Chỉ có ý nghĩa sau khi image được tải theo quy trình cho phép.
docker image inspect registry.example.test/approved/python-runtime:3.12 \
  --format 'User={{.Config.User}} Workdir={{.Config.WorkingDir}}'

docker image inspect registry.example.test/approved/python-runtime:3.12 \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'

docker image inspect registry.example.test/approved/python-runtime:3.12 \
  --format 'Architecture={{.Architecture}} OS={{.Os}}'
~~~

Các trường chỉ nói về **image config ở local**. Nếu local tag trỏ tới digest cũ hoặc repo bị retag, phải so sánh digest. `docker image inspect` toàn bộ có thể chứa environment values và metadata nhạy cảm; chỉ xuất các trường cần thiết và không chia sẻ dữ liệu ngoài phạm vi.

**Chú ý:** một số công cụ inspection trên Windows/macOS Docker Desktop hoạt động với image store trong Linux VM, không phải mọi kiểm tra host Linux đều áp trực tiếp cho OS desktop.

### 13.5. Bước 4: SBOM, scan và trust verification

Dựa trên **digest đã chọn**, thực hiện với các công cụ đã được tổ chức cho phép:

1. Xác minh chữ ký theo publisher identity và subject digest (nếu policy yêu cầu).
2. Đọc provenance/attestation, xác định builder/source/release phù hợp.
3. Sinh SBOM hoặc lấy SBOM được ký từ publisher; đối chiếu với artifact.
4. Scan CVE; so sánh advisory vendor, fix availability và risk workload.
5. Ghi version của scanner/database và thời điểm.
6. Từ chối ứng viên không đáp ứng mandatory gates trừ ngoại lệ hợp lệ.

Không thực hiện API hay network request đến registry không được phép. Không lưu token registry, private key, credential hoặc nội dung Secret trong bản nộp bài.

### 13.6. Bước 5: thử nghiệm tương thích và hardening

Chỉ dùng **image đã qua gates** trong namespace/VM lab. Kiểm tra:

| Nhóm test | Kết quả cần |
| --- | --- |
| Native extension | Import/khởi chạy chức năng thật, không chỉ `python --version` |
| TLS | Kết nối tới endpoint thử nghiệm với certificate validation đúng |
| DNS/locale/timezone | Hành vi tương thích yêu cầu ứng dụng |
| UID/GID | Process chạy UID không phải root, đọc config/ghi dữ liệu được cấp đúng |
| Rootfs | Chạy với `readOnlyRootFilesystem` và chỉ mount `/tmp`/volume cần thiết |
| Seccomp/LSM | Không yêu cầu Unconfined/privileged ngoài nhu cầu, có bằng chứng policy |
| Resource limits | Hoạt động với CPU/memory/PIDs theo môi trường dự kiến |
| Logging/health | Có log/health/metrics và quy trình debug không cần quyền host |
| Platform | Chạy trên architecture/node target và ABI tương ứng |

Nếu một ứng viên minimal không chạy được do native extension, kết luận phải dựa trên **chi phí sửa và yêu cầu kỹ thuật**. Không tự bẻ chức năng ứng dụng để được image nhỏ nhất, cũng không gỡ TLS validation để “làm cho bản minimal hoạt động”.

### 13.7. Phiếu nộp bài

| Trường | A | B | C |
| --- | --- | --- | --- |
| Registry/repository đầy đủ | ... | ... | ... |
| Publisher đã xác minh | PASS/FAIL/CHƯA | ... | ... |
| Tag tìm kiếm và digest đã chọn | ... | ... | ... |
| Index vs platform manifest | ... | ... | ... |
| Signature/provenance policy | ... | ... | ... |
| SBOM và scan theo digest | ... | ... | ... |
| OS/runtime lifecycle | ... | ... | ... |
| User/entrypoint/CA | ... | ... | ... |
| Compatibility test | ... | ... | ... |
| Quyết định gate | ... | ... | ... |
| Lý do chọn hoặc loại | ... | ... | ... |

**Đầu ra tối thiểu:** một bảng ba ứng viên; ít nhất năm bằng chứng gắn với digest (hoặc ghi không được phép truy cập); một quyết định có điều kiện; hai nguy cơ chuỗi cung ứng; một kế hoạch cập nhật/rollback. Không ghi “đã xác minh” khi mới chỉ biết tag hay tên publisher.

## 14. Bài thực hành B — Thiết kế policy cho build pipeline

### 14.1. Luồng chuẩn

Một policy theo hướng **admission trước build và kiểm chứng sau build** có thể chia thành các bước:

~~~mermaid
flowchart TD
    A["Dockerfile / build proposal"]
    B["Resolve base tag -> digest + platform"]
    C["Verify registry/publisher policy"]
    D["Verify signature + provenance + SBOM"]
    E["Scan / triage CVE + EOL + compatibility"]
    F{"All mandatory gates pass?"}
    G["Block release + create issue"]
    H["Pin approved digest and build"]
    I["Generate final SBOM / scan / attest / sign"]
    J["Deploy through admission policy"]
    K["Monitor running digests + upstream updates"]
    A --> B --> C --> D --> E --> F
    F -->|Không| G
    F -->|Có| H --> I --> J --> K
    K -.-> B
~~~

**Cần phân biệt rõ:** xác minh upstream base không thay việc ký và kiểm tra **final image**. Một final image được ký bởi CI không chứng minh base của nó hợp lệ nếu CI không kiểm chứng nguồn base.

### 14.2. Mẫu policy ở mức khai báo (pseudocode, không phải file chạy)

~~~text
INPUT: proposed_base_reference, target_platform, workload_class

resolved = registry.resolve(proposed_base_reference)
require resolved.registry_and_repository in approved_sources
require resolved.platform is compatible with target_platform
require resolved.digest is present

signature = verify_signature(resolved.digest, trusted_identity_policy)
require signature.valid and signature.signer_allowed

provenance = verify_attestation(resolved.digest, trusted_builder_policy)
require provenance.source_allowed and provenance.subject_matches

sbom = get_or_generate_sbom(resolved.digest)
require sbom.artifact_matches and sbom.coverage_acceptable

vulns = scan(resolved.digest, current_advisories)
require vulnerability_policy_passes(vulns, workload_class)
require operating_system_and_runtime_supported
require license_and_compatibility_checks_pass

approve resolved.digest with evidence_id, timestamp, owner
build_final_image from approved digest
scan_and_sign_final_image
deploy only verified final digest
~~~

Đây là **mô hình tư duy**, không có API `registry.resolve` hay `verify_signature` chung cho tất cả công cụ. Khi triển khai thật phải phân quyền, xác thực registry, tránh race giữa resolve/verify/pull, quản lý trust roots và xử lý artifact platform/attestations theo chuẩn công cụ.

### 14.3. Chống sai khác giữa kiểm tra và sử dụng

Một nguy cơ là pipeline **verify tag tại thời điểm A nhưng pull tag tại thời điểm B**; giữa hai thời điểm, tag có thể chuyển sang digest khác. Để tránh kiểm tra một artifact và build từ artifact khác:

1. Resolve tag sang digest một lần trong bước có audit.
2. Verify signature/SBOM/provenance **trên digest đó**.
3. Đưa chính digest đã verify vào `FROM` hoặc cơ chế build bảo đảm cùng artifact.
4. Kiểm tra build materials/provenance của final image để phát hiện sai khác.
5. Khi deploy, verify final digest và attestation/policy; không chỉ check tên tag.

Ngay cả khi tag immutable ở registry nội bộ, vẫn nên pin artifact và log digest để hỗ trợ điều tra.

### 14.4. Phân quyền CI, registry và publisher

Pipeline nên tách quyền:

- **Resolve/pull** upstream base: chỉ đọc từ nguồn allowlist.
- **Approve/verify**: bộ công cụ policy có trust roots và quy tắc riêng, không tin output do job không tin cậy tự báo.
- **Build**: chạy trong môi trường cô lập thích hợp; không trao signing/release credential cho mã PR chưa được kiểm chứng.
- **Publish**: token có scope push vào repository đúng, expiry ngắn và audit.
- **Sign/attest**: định danh builder và artifact digest; bảo vệ key/OIDC identity.
- **Deploy**: chỉ nhận digest và chứng cứ được policy chấp thuận, kiểm tra admission và runtime.

Đối với registry mirror, xác định ai có quyền import và ai có quyền promote sang repository production. Nếu tất cả developer đều có quyền thay tag `approved/runtime` thì tên “approved” không có giá trị kiểm soát thực chất.

## 15. Những kịch bản đe dọa khi nguồn base image không được kiểm soát

Các kịch bản dưới đây phục vụ **mô hình hóa rủi ro có điều kiện**; chúng không có nghĩa một publisher, công cụ hoặc image cụ thể đã bị xâm phạm.

### 15.1. Kịch bản A — Repository gần giống tên publisher chính thức

**Giả định:** developer chọn image qua kết quả tìm kiếm và bỏ sót phần namespace của repository. Nguồn image có tên gần giống sản phẩm phổ biến nhưng không thuộc publisher được phê duyệt.

- **Điểm vào:** tên image được nhập vào Dockerfile hoặc template CI.
- **Điều kiện:** CI chấp nhận registry/repository ngoài allowlist và không kiểm tra identity/signature/provenance.
- **Hậu quả:** code hoặc package không đáng tin xuất hiện trong build; nếu artifact tiếp tục deploy, ảnh hưởng phụ thuộc quyền workload.
- **Bằng chứng:** git diff Dockerfile, registry/repository URL, publisher identity, digest, build log, signatures và CI policy.
- **Kiểm soát:** allowlist tên đầy đủ, kiểm chứng publisher bằng nguồn chính thức, verify subject digest và signer, review thay đổi base.

**Không đủ:** chỉ đổi tag sang tên trông quen thuộc hoặc scan một image giả mạo rồi thấy ít CVE.

### 15.2. Kịch bản B — Tag di chuyển sau khi đã được scan

**Giả định:** CI quét `python:3.12-slim` đầu ngày và lưu báo cáo theo tag, nhưng đến lúc build tag đã trỏ digest mới.

- **Điểm vào:** khác biệt thời điểm resolve/pull.
- **Điều kiện:** scan và build không bị ràng buộc cùng digest; tag mutable hoặc mirror thiếu đồng bộ.
- **Hậu quả:** final image chứa base chưa được phê duyệt; kết quả scan/provenance không tương ứng.
- **Bằng chứng:** digest tại scan/build, registry events, build attestation, final image materials.
- **Kiểm soát:** resolve một lần, verify/scan/pin đúng digest, so sánh build materials với approval record.

Ở đây không nhất thiết có attacker. Một quy trình thiếu tái lập vẫn có thể khiến bản phát hành không đúng artifact đã kiểm tra.

### 15.3. Kịch bản C — Builder base có vấn đề dù runtime base tối giản

**Giả định:** runtime final dùng distroless đã ký nhưng build stage lấy compiler từ một image không rõ publisher.

- **Điểm vào:** builder image, compiler, package manager hoặc script được chạy trong CI.
- **Điều kiện:** mã build có quyền sửa output binary, tải dependency ngoài chính sách hoặc truy cập secret.
- **Hậu quả:** binary cuối bị thay đổi, credential build có thể lộ; runtime base đáng tin không ngăn điều này.
- **Bằng chứng:** Dockerfile nhiều stage, digests của builder, CI logs, build provenance, dependency lockfiles, artifact attestation.
- **Kiểm soát:** áp cùng tiêu chí nguồn tin cậy cho builder, cô lập CI, không cấp secret ngoài nhu cầu, kiểm chứng final artifact và source.

### 15.4. Kịch bản D — Digest rất cũ nhưng vẫn hợp lệ

**Giả định:** ứng dụng được pin đến một base image có chữ ký hợp lệ từ publisher tin cậy, nhưng image đã nhiều tháng không được nâng và chứa CVE đã có bản vá.

- **Điều kiện:** không có tự động theo dõi upstream/advisories; release process giữ digest cũ.
- **Hậu quả:** workload vẫn kế thừa thành phần dễ tổn thương dù origin/integrity đúng.
- **Bằng chứng:** artifact digest, SBOM, distro advisories, scan theo thời điểm hiện tại, deployment records.
- **Kiểm soát:** theo dõi CVE sau deploy, pull request cập nhật digest, test và rollout; định nghĩa remediation SLA theo risk.

**Bài học:** chữ ký và digest không thay thế vận hành cập nhật.

### 15.5. Kịch bản E — Mirror nội bộ nhập image sai nguồn

**Giả định:** hệ thống mirror được mọi người tin vì có domain nội bộ; operator import image từ một registry public không thuộc allowlist rồi gắn tag `approved/runtime`.

- **Điểm vào:** quyền import/promote vào repository nội bộ.
- **Điều kiện:** không verify origin/signature/provenance trước mirror, nhiều người có quyền push/tag.
- **Hậu quả:** quy trình deploy tin một image sai nguồn, tăng khả năng ảnh hưởng nhiều nhóm ứng dụng.
- **Bằng chứng:** registry audit, source reference, digest trước/sau mirror, import policy, signer/provenance và IAM.
- **Kiểm soát:** tách staging/approved repository, verify trước promote, kiểm soát publisher IAM, lưu source mapping và audit.

### 15.6. Kịch bản F — Base image tối giản thiếu thành phần TLS

**Giả định:** nhóm chuyển từ slim sang scratch để giảm kích thước; ứng dụng mất CA certificates. Người phát triển muốn tắt xác minh certificate để kết nối được.

- **Nguyên nhân kỹ thuật:** runtime image thiếu CA bundle hoặc không tương thích cách ứng dụng tìm certificate.
- **Rủi ro:** tắt kiểm tra TLS làm suy yếu xác thực endpoint, tạo điều kiện cho tấn công trung gian trong mạng không tin cậy.
- **Bằng chứng:** lỗi TLS, CA path, runtime image contents, test endpoint chuẩn, config network.
- **Giải pháp:** cung cấp bộ CA tin cậy qua cơ chế đã kiểm soát hoặc chọn base phù hợp; **không tắt TLS validation** để bù thiếu file.

Lựa chọn base image là quyết định **vừa về bảo mật vừa về khả năng hoạt động đúng**.

## 16. Giám sát image đang chạy và ứng phó khi base mất độ tin cậy

### 16.1. Theo dõi từ nguồn đến deployment

Tối thiểu cần có khả năng trả lời:

- Những **final images** nào được build dựa trên một base digest cụ thể?
- Những workload/Pod/cluster nào đang chạy các final image đó?
- Image đang chạy thực sự dùng digest nào, platform nào?
- Base publisher, signing identity, registry và CI builder của artifact đó là ai?
- Có CVE/advisory hoặc sự cố supply chain mới liên quan thành phần không?
- Có đường thay base, test, promote và rollback trong thời gian yêu cầu không?

Chỉ ghi tag của Deployment không đủ khi tag có thể di chuyển. Inventory nên gắn **deployment identity → final digest → build provenance → base digest(s) → SBOM/components**. Các quan hệ này giúp xác định blast radius nhanh hơn khi có incident.

### 16.2. Tín hiệu cần điều tra

| Tín hiệu | Có thể chỉ ra | Hành động an toàn |
| --- | --- | --- |
| Publisher ownership/repository thay đổi | Nguồn tin cậy bị thay đổi hoặc transfer | Đóng promote mới, xác minh danh tính với owner |
| Tag chuyển digest ngoài change window | Release hoặc nguồn bị thay đổi | So sánh registry events, digest và provenance |
| Signature/attestation verify fail | Artifact khác kỳ vọng hoặc trust policy không khớp | Chặn promote, kiểm tra signer và subject |
| OS/runtime EOL hoặc ngừng publish patch | Không còn cập nhật bảo mật | Lập kế hoạch nâng version/base |
| CVE nghiêm trọng mới ở package base | Workload kế thừa rủi ro | Triage reachability, fix và ưu tiên update |
| Final image materials khác approved digest | Build không dùng base đã phê duyệt | Điều tra cache/resolution/CI config |
| OCI index/platform thay đổi | Có platform khác xuất hiện hoặc biến mất | Verify/scan tất cả platform mục tiêu |
| Mirror missing signatures/SBOM | Quy trình replication bỏ chứng cứ | Sửa replication và tạm dừng approval thiếu bằng chứng |
| Runtime Pod dùng digest không có trong release record | Drift hoặc rollback ngoài quy trình | Xác minh admission/registry/audit và owner |

### 16.3. Runbook khi base image bị nghi xâm phạm

1. **Xác định sự kiện:** publisher thông báo, key lộ, registry compromise, digest đáng ngờ hay CVE exploit đang diễn ra.
2. **Khoanh inventory:** liệt kê base digest, tag, platform, final image digests và tất cả workload đang chạy những artifact liên quan.
3. **Bảo toàn bằng chứng:** registry audit, CI logs, signatures/attestations, SBOM, build manifests, deployment state, runtime telemetry; không xóa tag/digest vội khi cần điều tra.
4. **Ngăn phát hành mới:** tạm chặn image/digest không tin cậy qua policy CI/registry/admission; xử lý rollback/exception có owner.
5. **Đánh giá mức ảnh hưởng:** xem code có khả năng chạy, quyền Pod, mount, secrets, network, user/capabilities và khả năng kẻ tấn công tiếp cận.
6. **Khôi phục nguồn:** chuyển sang base đã kiểm chứng, rebuild final image từ builder tin cậy, tạo SBOM/scan/attestation/signature mới.
7. **Thu hồi credential khi cần:** registry token, signing key, CI secret, workload token có thể đã tiếp cận.
8. **Triển khai có kiểm soát:** canary/rolling update, xác nhận runtime digest và sức khỏe service, loại bỏ workload dùng image nguy hiểm.
9. **Kiểm tra hậu quả:** nếu runtime có dấu hiệu bị ảnh hưởng, xem xét điều tra node/volumes/credentials và tái tạo từ nguồn tin cậy.
10. **Rút kinh nghiệm:** sửa allowlist, policy signer, mirror, retention, CI permissions và các kiểm tra drift.

Không tùy tiện xóa image hoặc sửa registry tags để “làm sạch” trước khi bảo toàn bằng chứng. Cũng không coi việc chọn base mới đủ để xóa hậu quả từ credential đã lộ hoặc host đã bị tác động.

### 16.4. CVE chưa có bản vá

Một image có thể chứa lỗi chưa có fix tại thời điểm xử lý. Quyết định cần xét:

- Workload có thực sự sử dụng thành phần/đường code bị ảnh hưởng không?
- Có phiên bản hoặc base khác được hỗ trợ mà không có lỗi đó không?
- Có thể vô hiệu hóa chức năng, giảm phơi lộ mạng hoặc giới hạn quyền tạm thời không?
- Tác động của thay base có thể làm mất availability hoặc gây lỗi dữ liệu không?
- Ai phê duyệt ngoại lệ, hạn bao lâu và điều gì sẽ kích hoạt đánh giá lại?

Không nên dùng một tuyên bố `not affected` không có bằng chứng để bỏ qua CVE. Cũng không nhất thiết dừng mọi workload vì mọi CVE không liên quan đến ngữ cảnh; điều quan trọng là **triage có lý do, owner, thời hạn và giám sát**.

### 16.5. Rollback vẫn phải tuân theo mức tin cậy

Rollback về một digest cũ có thể khôi phục tính năng nhưng làm quay lại lỗ hổng đã vá. Vì vậy chính sách rollback nên xét cả **functional recovery** và **security posture**; dùng canary, toggle chức năng hoặc artifact đã ký khác khi có thể. Retain artifact cũ để điều tra và khôi phục có kiểm soát, nhưng chặn deploy lại digest đã bị cấm nếu policy yêu cầu.

## 17. Những sai lầm thường gặp khi chọn base image

| Hiểu nhầm | Diễn giải đúng |
| --- | --- |
| “Official image luôn an toàn.” | Official/verified là tín hiệu về nguồn; còn CVE, EOL, tag, quyền mặc định và quá trình build. |
| “Image public nguy hiểm, image private an toàn.” | Registry private vẫn có thể chứa image không được kiểm chứng hoặc được import từ nguồn không tin. |
| “Image nhỏ nhất luôn bảo mật nhất.” | Còn publisher, bản vá, thành phần ẩn, khả năng quan sát, libc/CA và quyền runtime. |
| “Không có CVE trên scanner nghĩa là không có rủi ro.” | Scanner có thể bỏ sót thành phần, thiếu advisory hoặc không phân tích được binary. |
| “Chỉ cần một lần scan theo tag.” | Tag có thể di chuyển và cơ sở dữ liệu CVE thay đổi; cần gắn scan với digest và re-scan. |
| “Digest chứng minh publisher đáng tin.” | Digest chỉ định danh nội dung; cần kiểm tra origin/signature/provenance và policy. |
| “Chữ ký hợp lệ là đủ để deploy.” | Phải tin **đúng signer** và gắn với đúng artifact; còn CVE, support và compatibility. |
| “Có provenance là build hoàn toàn tái lập.” | Provenance mô tả quá trình builder khai báo; mức bảo đảm tùy nguồn và cách verify. |
| “SBOM là danh sách đầy đủ không thể sai.” | SBOM có giới hạn theo công cụ, thời điểm, dữ liệu package và phạm vi thu thập. |
| “Cùng tag nghĩa là cùng binary trên amd64 và arm64.” | Multi-platform có manifests/layers khác nhau; scan và verify theo platform. |
| “Pin digest thì không cần cập nhật.” | Pin tránh thay đổi bất ngờ nhưng có thể giữ CVE cũ; cần quy trình đề xuất digest mới. |
| “Upstream đã vá thì Pod đang chạy tự được vá.” | Cần rebuild final image, promote và rollout mới xác nhận runtime dùng digest mới. |
| “Dùng distroless thì không thể lộ secret.” | Ứng dụng vẫn có thể đọc secret/API và gửi dữ liệu qua syscall/network hợp lệ. |
| “Đổi Debian sang Alpine chỉ thay dung lượng.” | musl/glibc, native extension, DNS, CA, locale và ABI có thể ảnh hưởng hoạt động. |
| “Scratch không có package nên không cần provenance.” | Binary và toolchain có thể bị làm sai ở builder; cần tin toàn bộ chain. |
| “Mirror nội bộ đã xác minh upstream.” | Phải xem bước import, signature, digest, IAM, retention và provenance. |
| “Đã review runtime base thì builder base không quan trọng.” | Builder/compiler/dependencies có thể sửa output binary cuối. |
| “Cài tool debug vào runtime image là cách duy nhất để điều tra.” | Có thể dùng log, metrics, staging/debug image riêng và telemetry được cấp quyền. |
| “Chỉ cần hardening Dockerfile, không cần Kubernetes.” | Runtime identity, capabilities, secrets, hostPath, egress và admission là các lớp riêng. |

## 18. Tự kiểm tra kiến thức và bài tập suy luận

**Câu 1. Vì sao base image là một thành phần của supply chain, không chỉ là “hệ điều hành cho container”?**  
Vì nó là artifact do publisher/builder/registry cung cấp, chứa code và thành phần được kế thừa vào sản phẩm cuối. Việc xác minh nguồn, nội dung, hỗ trợ và quá trình phân phối liên quan trực tiếp đến tính toàn vẹn của phần mềm.

**Câu 2. Một image có nhãn “verified publisher” nhưng chạy root và EOL. Có nên chọn chỉ dựa trên nhãn không?**  
Không. Nhãn nguồn không thay yêu cầu bảo mật runtime và hỗ trợ. Nếu không đáp ứng mandatory gates hoặc không có ngoại lệ được quản lý, cần loại hoặc đổi phiên bản/nguồn.

**Câu 3. Sự khác nhau cơ bản giữa tag và digest?**  
Tag là tên trỏ tới object và có thể thay đổi; digest là định danh nội dung của manifest/index hoặc layer tương ứng. Pin digest giúp xác định artifact nhưng không chứng minh nó không có lỗi.

**Câu 4. Cùng một digest của OCI index có đồng nghĩa file trong `linux/amd64` và `linux/arm64` giống nhau không?**  
Không. Index có thể trỏ tới các platform manifests khác nhau, mỗi platform có config/layers và dependency tương ứng. Phải xem platform thực tế.

**Câu 5. Vì sao không nên build bằng tag sau khi đã verify digest?**  
Vì tag có thể thay đổi giữa verify và pull; build có thể dùng một artifact khác artifact đã được phê duyệt. Nên build từ digest đã verify.

**Câu 6. Một chữ ký cryptographically valid của người không thuộc publisher được duyệt có đủ không?**  
Không. Phải kiểm tra signer identity/trust root, subject digest và điều kiện chính sách. Chữ ký hợp lệ của một chủ thể không đáng tin không đáp ứng nguồn tin cậy.

**Câu 7. Provenance có thể thay thế SBOM không?**  
Không. Provenance mô tả nguồn/quy trình build; SBOM mô tả các thành phần phần mềm theo phạm vi tạo. Cần kết hợp với kiểm tra lỗ hổng và chính sách release.

**Câu 8. Một image có ít CVE hơn image khác, nhưng không có SBOM và maintainer đã bỏ rơi. Nên suy luận thế nào?**  
Không kết luận ít CVE nghĩa an toàn hơn. Có thể thiếu dữ liệu quét; vòng đời hỗ trợ và khả năng sửa lỗi là tiêu chí then chốt.

**Câu 9. Base image pin bằng digest hai năm trước và chữ ký vẫn hợp lệ. Có phải đã đáp ứng quản lý lỗ hổng?**  
Không. Phải cập nhật thông tin CVE/advisory hiện tại, hỗ trợ OS/runtime và kế hoạch nâng artifact. Chữ ký không chứng minh không có CVE.

**Câu 10. Distroless hoặc scratch có thay thế việc chạy non-root, seccomp và NetworkPolicy không?**  
Không. Tối giản user-space khác với giới hạn quyền kernel, mạng và quyền dữ liệu. Cần áp dụng defense-in-depth.

**Câu 11. Vì sao builder image cũng phải xác minh nếu final runtime image đã ký?**  
Builder có thể tác động binary hoặc dependency được copy vào final image. Chữ ký final xác nhận signer ký artifact, không tự chứng minh compiler/base builder không bị sai.

**Câu 12. Một distro backport fix nhưng version string thấp hơn upstream; nên làm gì?**  
Kiểm tra advisory/vendor package changelog và trạng thái fix trong distro trước khi kết luận lỗ hổng còn tồn tại; không dựa vào so sánh version thô.

**Câu 13. Mirror nội bộ có làm mất nhu cầu kiểm tra publisher identity?**  
Không. Mirror chỉ là một điểm phân phối; phải kiểm tra nguồn nhập, digest, signatures/provenance, IAM và việc giữ artifact.

**Câu 14. Vì sao cần re-scan một image đang chạy dù digest không đổi?**  
Vì cơ sở dữ liệu advisory/CVE được cập nhật, và có thể có lỗ hổng mới phát hiện trong thành phần cũ. Re-scan giúp cập nhật mức rủi ro theo thời gian.

**Câu 15. Một image không có CA bundle làm TLS thất bại. Có nên tắt certificate validation?**  
Không. Cần chọn base phù hợp hoặc cấp CA bundle tin cậy theo cơ chế được kiểm soát, rồi thử TLS đầy đủ.

**Câu 16. Những dữ liệu tối thiểu cần giữ để điều tra tác động khi một base digest bị thu hồi?**  
Quan hệ base digest → final images/build provenance → deployments và node/platform; thêm SBOM, signature, scan, image config, owner và lịch sử cập nhật.

**Câu 17. Làm sao so sánh hai ứng viên nếu một bên chưa có bằng chứng về signer/provenance?**  
Đánh dấu CHƯA XÁC MINH; nếu đó là mandatory gate thì chặn cho đến khi có chứng cứ hoặc ngoại lệ đúng quy trình. Không dùng điểm kích thước để bù.

**Câu 18. Image final từ một base đáng tin nhưng chứa secret do Dockerfile `COPY`. Có chấp nhận không?**  
Không. Đây là vấn đề trong quá trình build ứng dụng; phải loại secret khỏi context/layers, thu hồi credential đã phơi lộ, rebuild và kiểm chứng image cuối.

### Bài tập ra quyết định

Giả sử nhóm có ba lựa chọn đã qua kiểm tra nguồn: **A** (slim, cập nhật đều, tương thích tốt), **B** (minimal, ít package hơn nhưng extension cần sửa), **C** (runtime đặc thù vendor, hỗ trợ tốt nhưng image lớn hơn). Hãy lập quyết định cho hai workload:

- **W1:** API Python xử lý dữ liệu khách hàng, có TLS và một native extension.
- **W2:** Worker xử lý batch sử dụng binary Go static và không có đường inbound.

Nêu ít nhất **hai mandatory gates**, **ba tiêu chí ưu tiên** và **một bài kiểm thử runtime** cho mỗi workload. Không được nói A/B/C “chắc chắn an toàn hơn” nếu chưa có digest, signer, SBOM, CVE và kết quả test thật.

**Gợi ý:** W1 nên ưu tiên tương thích extension/TLS, hỗ trợ vá lỗi và khả năng chẩn đoán; W2 có thể đánh giá minimal/scratch/distroless nhưng cần test CA, timezone, DNS và cách quan sát runtime. Cả hai vẫn phải dùng artifact đã verify, pin digest và có lịch cập nhật.

## 19. Checklist chấp nhận nguồn base image

Trước khi đưa một base image vào pipeline production:

- **Nguồn:** ghi đầy đủ registry/repository, publisher identity và tài liệu tham chiếu; có allowlist/owner.
- **Phiên bản:** hiểu tag, upstream version, OS/runtime support/EOL và nhánh nâng cấp.
- **Artifact:** resolve đúng digest, phân biệt OCI index với platform manifest và kiểm tra kiến trúc triển khai.
- **Chữ ký:** verify đúng digest, signer/key/certificate/OIDC identity và trust policy khi yêu cầu.
- **Provenance:** verify subject, builder, source/commit và materials; không xem attestation là bảo đảm tuyệt đối.
- **SBOM:** có SBOM của base và final theo phạm vi phù hợp, gắn digest, lưu công cụ/phiên bản và thời gian.
- **CVE:** scan/triage bằng advisory hiện hành, xét fix, reachability, VEX, mức phơi lộ và ngoại lệ.
- **Vòng đời:** biết ai rebuild, lịch vá lỗi, cách phát hiện release mới, remediation timeline và ngày EOL.
- **Compatibility:** đã test libc/native dependencies, TLS/CA, timezone, DNS, platform, driver và runtime version.
- **Cấu hình:** đã review USER/ENTRYPOINT/CMD/ENV/WORKDIR, file permissions và thành phần không cần.
- **Hardening:** thử chạy non-root, rootfs read-only, capabilities tối thiểu, seccomp/LSM và secrets/egress policy.
- **Builder:** builder image/toolchain cũng có origin/digest/provenance và không mang secret sang runtime layer.
- **Phân phối:** registry/mirror giữ digest, attestations/signatures, có IAM/audit, retention và rollback.
- **CI/CD:** verify theo digest trước build, build chính digest đó, scan/sign final image và verify khi deploy.
- **Monitoring:** inventory base → final → runtime, theo dõi drift/advisories và re-scan artifact đang chạy.
- **Incident response:** có runbook chặn digest, điều tra blast radius, thu hồi credential và rebuild từ nguồn tin cậy.
- **Bằng chứng:** mọi PASS có thời điểm, công cụ, kết quả và người chịu trách nhiệm; những điểm thiếu được đánh dấu CHƯA XÁC MINH.

### Ghi nhớ cốt lõi

**Chọn base image là quyết định về niềm tin có kiểm chứng, không phải một cuộc thi về kích thước hoặc tổng số CVE.** Một image đáng chọn cần có nguồn phát hành và artifact được xác minh, thành phần và lỗ hổng có thể đánh giá, vòng đời hỗ trợ phù hợp, khả năng tương thích với ứng dụng và quy trình cập nhật/khôi phục rõ ràng.

Trong DevSecOps, quy trình tốt nối được **publisher → digest → signature/provenance → SBOM/CVE → builder → final image → registry → Pod đang chạy**. Khi từng mắt xích có bằng chứng, chính sách và owner, nhóm có thể vừa xây image gọn, vừa phản ứng nhanh với lỗ hổng và hạn chế rủi ro supply chain lan sang workload và host.
