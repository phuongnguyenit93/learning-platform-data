# Đánh giá dependency theo trust

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **trust đối với dependency** là gì, vì sao không thể đồng nhất “phổ biến”, “có chữ ký” hoặc “không có CVE công khai” với “an toàn”.
- Phân loại dependency theo vị trí thực thi, khả năng truy cập dữ liệu, đặc quyền, nguồn gốc và khả năng thay đổi; chỉ ra các **trust boundary** mà chúng tạo ra.
- Thu thập và đánh giá bằng chứng về nguồn cung cấp, tính toàn vẹn artifact, quy trình build, quản lý phiên bản, xử lý lỗ hổng và trách nhiệm vận hành.
- Thiết kế cơ chế chấp nhận, giới hạn, giám sát và thay thế dependency theo nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và giảm bề mặt tấn công.
- Lập hồ sơ rủi ro và kiểm thử trường hợp dependency bị xâm nhập, ngừng hoạt động hoặc thay đổi hành vi mà **không phá security invariant** của hệ thống.

**Bối cảnh module:** Bài thuộc chương *Dependency trust* của mô-đun *Secure Design Principles*. Module tập trung xác định ranh giới tin cậy, giảm bề mặt tấn công, thực thi đặc quyền tối thiểu, mặc định an toàn và xử lý lỗi theo hướng bảo vệ hệ thống. Một thành phần dùng lại có thể tiết kiệm rất nhiều công sức, nhưng mỗi lần đưa nó vào ứng dụng là một quyết định **trao quyền và tiếp nhận rủi ro**. Bài học hướng dẫn ra quyết định dựa trên bằng chứng phù hợp với tác động của thành phần đó.

## 1. Dependency là gì và “trust” thực sự có nghĩa gì?

**Dependency** là bất kỳ thành phần, công cụ hoặc dịch vụ nào mà một chức năng hoặc quá trình cung cấp phần mềm phụ thuộc vào để hoạt động. Nó có thể là:

- Thư viện trực tiếp được khai báo trong manifest, ví dụ thư viện phân tích JSON hoặc tạo tài liệu.
- Dependency **gián tiếp (transitive)** được một thư viện khác kéo vào, thậm chí ở nhiều tầng.
- Runtime, framework, trình biên dịch, hệ điều hành nền, container base image hoặc thư viện native.
- Công cụ build, action trong CI/CD, plugin triển khai, công cụ tạo mã hoặc dịch vụ ký artifact.
- Dịch vụ bên ngoài như xác thực, thanh toán, tìm kiếm, gửi email, bản đồ, phân tích hay AI API.
- Package tải động, plugin do người dùng cài, SDK nhúng vào trình duyệt, script từ CDN.
- Dịch vụ nội bộ do nhóm khác sở hữu, với hợp đồng truy cập và vòng đời thay đổi độc lập.

**Trust không phải một nhãn “đáng tin/không đáng tin” vĩnh viễn.** Trong thiết kế an toàn, trust là **mức bảo đảm có điều kiện** rằng một dependency được dùng đúng mục đích và không làm phá các thuộc tính bảo mật trong một bối cảnh cụ thể. Bảo đảm này đến từ bằng chứng, giới hạn quyền, khả năng kiểm tra và quy trình ứng phó khi giả định sai.

Một thư viện dựng giao diện được dùng trên dữ liệu công khai có thể có rủi ro chấp nhận được, nhưng cùng thư viện đó được cho phép thực thi code trong pipeline ký phát hành lại tạo tác động rất khác. **Trust luôn phải gắn với tài sản, quyền, dữ liệu, nơi thực thi và hậu quả nếu bị lạm dụng.**

### 1.1. Các câu hỏi cốt lõi

Đối với mỗi dependency, cần trả lời:

1. **Nguồn gốc:** ai tạo, duy trì, phát hành và phân phối artifact? Những bằng chứng đó xác minh được đến đâu?
2. **Thực thi:** nó chạy ở đâu, vào thời điểm nào và với quyền gì? Có chạy script khi cài đặt hoặc build không?
3. **Dữ liệu:** nó nhìn thấy hoặc truyền đi dữ liệu gì, trong đó có bí mật, định danh và dữ liệu theo tenant không?
4. **Hành vi:** những thao tác nào dependency có thể gây ra nếu bị lỗi hoặc bị kiểm soát bởi kẻ tấn công?
5. **Thay đổi:** khi nào phiên bản, cấu hình, endpoint, chủ sở hữu hoặc điều khoản xử lý dữ liệu có thể thay đổi?
6. **Phát hiện và ứng phó:** tổ chức biết dependency có vấn đề bằng cách nào và cô lập/thay thế nó được không?

Một đánh giá có giá trị cần có câu trả lời **có nguồn bằng chứng hoặc ghi rõ là chưa xác minh**. Không nên tự suy ra bảo đảm chỉ từ tên thương hiệu, số sao trên repository hoặc một dấu kiểm trong dashboard.

### 1.2. Security vulnerability và mức tin cậy không đồng nhất

Một thư viện có thể có CVE công khai nhưng bản đang dùng không chịu ảnh hưởng bởi đường mã bị lỗi, hoặc đã có biện pháp giảm thiểu đã được xác minh. Ngược lại, một package chưa có CVE vẫn có thể bị cấy mã độc, phát hành bởi người chiếm quyền tài khoản maintainer, chứa cơ chế thu thập dữ liệu trái phép hoặc có quyền chạy code trong pipeline build.

| Nhận định | Điều có thể xác nhận | Điều **chưa** được chứng minh |
| --- | --- | --- |
| “Package chưa có CVE” | Chưa tìm thấy vấn đề được công bố trong dữ liệu quét hiện tại | Không có mã độc, logic nguy hiểm hoặc lỗ hổng chưa phát hiện |
| “Đã pin version” | Tránh tự nhận phiên bản mới ngoài cơ chế cập nhật được quản lý | Artifact đúng nguồn, không chứa hành vi độc hại |
| “Có checksum” | Bytes nhận được khớp với giá trị checksum được xem là chuẩn | Nguồn cung cấp checksum và chính package đáng tin |
| “Artifact có chữ ký hợp lệ” | Artifact khớp chữ ký của một khóa/identity đã xác minh theo chính sách | Người ký không bị chiếm quyền hoặc mã nguồn an toàn |
| “Có SBOM” | Có danh sách thành phần theo phạm vi và chất lượng SBOM | Mọi thành phần đều an toàn hoặc không có dependency bỏ sót |
| “Dịch vụ có chứng chỉ bảo mật” | Có một số kiểm soát/quy trình được đánh giá trong phạm vi cụ thể | Dịch vụ không thể bị lỗi hoặc phù hợp mọi cách sử dụng |

## 2. Nhìn dependency qua ranh giới tin cậy

### 2.1. Sơ đồ luồng dependency

Xét hệ thống SaaS quản lý đơn hàng sử dụng một thư viện xuất CSV, một dịch vụ gửi email, một dependency tạo bản build và một nhà cung cấp lưu trữ:

```mermaid
flowchart LR
    D["Developer"] --> R["Source repository"]
    P["Public package registry"] --> B["CI build"]
    R --> B
    A["CI action / build plugin"] --> B
    B -->|Artifact đã kiểm soát| C["Application runtime"]
    U["Người dùng"] --> G["API Gateway"]
    G --> C
    C --> L["CSV library"]
    C --> S["Email SaaS"]
    C --> O[("Object storage")]
    C --> T["Telemetry collector"]
```

Ít nhất có các ranh giới:

- **Public registry → CI:** nội dung do bên ngoài kiểm soát đi vào môi trường build; install script hoặc build tool có thể đọc credential/secret nếu được cấp quyền.
- **Source/CI → artifact triển khai:** kết quả build phải được liên kết với nguồn, phiên bản và quy trình được phép.
- **Runtime → thư viện:** thư viện chạy trong tiến trình có thể dùng quyền của ứng dụng nếu không bị cô lập.
- **Runtime → SaaS bên ngoài:** dữ liệu và khả năng gọi API vượt khỏi miền kiểm soát trực tiếp.
- **App → telemetry/storage:** dữ liệu từ dependency có thể được ghi vào log hoặc bản lưu riêng; quyền truy cập tiếp tục phải được kiểm soát.

Một thư viện nhỏ về số dòng mã không đồng nghĩa ít rủi ro. Nếu được chạy dưới quyền CI có khóa ký phát hành, nó có thể gây tác động lớn hơn một hệ thống SaaS bị giới hạn ở một API hẹp.

### 2.2. Trust boundary và security invariant

Trước khi đánh giá từng thành phần, xác định những **điều luôn phải đúng**:

- **INV-AUTH:** Mọi thao tác nhạy cảm phải được xác thực và phân quyền tại điểm thực thi, bất kể dependency nào tham gia.
- **INV-TENANT:** Dữ liệu tenant A không được trả, xử lý hoặc chia sẻ cho tenant B ngoài phạm vi được ủy quyền.
- **INV-SECRET:** Token, khóa và credential không được xuất đến dependency hoặc kênh telemetry không được phép.
- **INV-BUILD:** Artifact chạy production phải xuất phát từ luồng build/phát hành được chấp thuận, với nguồn gốc và quyền rõ ràng.
- **INV-FAIL:** Khi dependency liên quan đến quyết định an ninh lỗi hoặc không có kết quả đáng tin, hệ thống không tự động chuyển sang `allow`.
- **INV-AUDIT:** Những hành động có ảnh hưởng cao phải để lại bằng chứng phù hợp, có kiểm soát toàn vẹn và quyền truy cập.

Đánh giá trust phải chỉ ra dependency có thể ảnh hưởng bất biến nào. Nếu một thành phần được thay thế, các bất biến đó **không được thay đổi chỉ vì vendor mới có API khác**.

## 3. Một mô hình đánh giá trust theo nhiều chiều

Đánh giá cần phân biệt **năng lực của bên cung cấp**, **bằng chứng về artifact**, **quyền được trao** và **khả năng kiểm soát rủi ro tại hệ thống sử dụng**.

| Chiều đánh giá | Câu hỏi trọng tâm | Bằng chứng có ích | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| **Nguồn và người duy trì** | Ai có quyền merge, publish, đổi package owner? | Tài liệu maintainer, quy trình review/phát hành, ownership, lịch sử đổi chủ | Lịch sử ổn định không bảo đảm tài khoản không bị chiếm |
| **Nguồn gốc artifact (provenance)** | Bản binary/package này được tạo từ đâu và theo quy trình nào? | Release attestation, liên kết source commit → build → digest, signature | Provenance chỉ có giá trị nếu identity và chuỗi bằng chứng được xác minh |
| **Tính toàn vẹn** | Nội dung tải về có bị thay đổi ngoài dự kiến? | Digest, signature, registry kiểm soát, artifact immutability | Checksum không chứng minh code không độc hại |
| **Quản lý lỗ hổng và thay đổi** | Có chính sách cập nhật, advisories, xử lý sự cố và bản vá không? | Lịch phát hành, chính sách disclosure, lịch sử phản hồi, VEX khi có | Tốc độ release hoặc CVE count không đủ để kết luận |
| **Quyền và bề mặt thực thi** | Thành phần có thể đọc/ghi dữ liệu, kết nối mạng, chạy lệnh hay cấp quyền gì? | Manifest quyền, cấu hình sandbox, IAM, network policy, thử nghiệm | Một sandbox sai cấu hình có thể vô hiệu giới hạn |
| **Dữ liệu và vận hành** | Dữ liệu đi đâu, được giữ bao lâu, ai có thể đọc? | Data flow, hợp đồng API, chính sách xử lý, cấu hình retention, log export | Tài liệu vendor không thay thế kiểm tra cấu hình thực tế |
| **Khả năng phục hồi** | Nếu mất dịch vụ hoặc nghi ngờ xâm nhập, hệ thống làm gì? | Kịch bản timeout, fallback, exit plan, runbook, diễn tập | Backup/fallback có thể tạo đường bỏ qua kiểm soát |
| **Khả năng phát hiện** | Có biết phiên bản, quyền hoặc hành vi thay đổi bất thường? | Inventory, SBOM, dependency diff, audit, metric, alert | Không có cảnh báo không chứng minh không có sự cố |

Không nhất thiết một nhóm duy nhất sở hữu mọi bằng chứng. Nhóm phát triển biết đường code; platform/SRE biết build, runtime và khả năng phục hồi; security biết threat model; data owner biết phạm vi dữ liệu. Quyết định chấp nhận rủi ro cần có chủ sở hữu rõ ràng.

### 3.1. Đánh giá theo vai trò thực tế

Một package cùng tên có thể cần hai kết luận khác nhau:

- **Chạy tại frontend trên trang công khai:** chú ý dữ liệu browser, DOM, cookie, hành vi tải tài nguyên từ Internet và nguồn script.
- **Chạy trong backend xử lý hồ sơ:** chú ý quyền đọc dữ liệu người dùng, filesystem, biến môi trường, mạng ra ngoài và API nội bộ.
- **Chạy trong CI có quyền phát hành:** chú ý bí mật build, nguồn artifact, token registry và quyền ghi repository.
- **Chạy trong môi trường thử nghiệm cô lập:** phạm vi ảnh hưởng có thể thấp hơn nếu không có dữ liệu production hoặc secret thật.

Đừng ghi “đã duyệt package X” mà không ghi **phiên bản hoặc phạm vi phiên bản, nơi thực thi, quyền, dữ liệu và giả định vận hành**.

## 4. Lập inventory và đi từ dependency trực tiếp đến gián tiếp

Không thể đánh giá thứ hệ thống chưa biết mình đang phụ thuộc vào. Inventory nên bao gồm cả thành phần trực tiếp, gián tiếp, runtime, dịch vụ từ xa và các công cụ có thể thay đổi artifact.

### 4.1. Những trường cần quản lý

| Trường | Mục đích |
| --- | --- |
| Tên, loại, phiên bản/digest, nguồn tải | Định danh chính xác thành phần được đánh giá |
| Direct/transitive, đường dẫn phụ thuộc | Biết lý do thành phần hiện diện và ai kéo vào |
| Môi trường và giai đoạn sử dụng | Phân biệt build, test, runtime và production |
| Data classification và quyền | Đánh giá tác động nếu dependency bị kiểm soát |
| Cơ chế cập nhật và owner | Biết ai đổi phiên bản, phê duyệt và xử lý sự cố |
| Bằng chứng provenance/scan/review | Biết mức độ xác minh và giới hạn còn lại |
| Invariant bị ảnh hưởng | Gắn đánh giá với thuộc tính cần bảo vệ |
| Kế hoạch thay thế/vô hiệu hóa | Đánh giá khả năng giảm thiểu khi mất trust |

Ví dụ biểu diễn cây phụ thuộc:

```text
order-service
├── csv-exporter@2.4.1          (direct, runtime)
│   └── text-codec@1.3.0       (transitive, runtime)
├── http-client@5.2.0           (direct, runtime)
│   └── redirect-helper@3.0.2  (transitive, runtime)
└── build-plugin@1.8.0          (direct, build)
    └── template-engine@0.9.1  (transitive, build)
```

Tên và phiên bản trên **chỉ là dữ liệu minh họa**, không đại diện cho package có thật. Lỗi ở `template-engine` chạy trong build có thể đáng ưu tiên hơn lỗi chỉ nằm trong đường code runtime không thể truy cập, nếu build có credential và quyền phát hành rộng.

### 4.2. SBOM và đồ thị dependency hỗ trợ điều gì?

Một **Software Bill of Materials (SBOM)** cung cấp danh sách thành phần trong một phạm vi và thời điểm. Nó giúp:

- Tìm sản phẩm nào chứa thành phần bị cảnh báo.
- Đối chiếu phiên bản thật so với lockfile và artifact triển khai.
- Gắn lỗ hổng được công bố với các đường phụ thuộc liên quan.
- Phân biệt các phiên bản cùng tên, thành phần bị kéo vào gián tiếp và quyền sở hữu quyết định.

Tuy nhiên, SBOM có thể thiếu dependency tải lúc chạy, plugin từ CDN, dịch vụ SaaS hoặc thành phần bị đóng gói lại. Cần nêu rõ **phạm vi và phương pháp tạo SBOM**, đối chiếu với image/runtime khi phù hợp và cập nhật qua pipeline. SBOM không phải chứng thư an toàn.

### 4.3. Biết một lỗ hổng có thực sự liên quan không

Kết quả quét dependency là điểm bắt đầu cho phân tích, không tự động là kết luận. Cần xem:

1. Phiên bản thực tế có nằm trong phạm vi ảnh hưởng theo advisory không?
2. Thành phần đó có được load hoặc đi vào đường mã liên quan không?
3. Điều kiện khai thác có tồn tại trong cách cấu hình đang dùng không?
4. Có lớp giảm thiểu hiệu quả và bằng chứng kiểm thử không?
5. Nếu chưa cập nhật được, rủi ro còn lại do ai nhận và trong bao lâu?

Thông tin **VEX (Vulnerability Exploitability eXchange)** có thể giúp mô tả tính bị ảnh hưởng trong ngữ cảnh sản phẩm, nhưng cần kiểm tra cơ sở của kết luận. Không dùng nhãn “not affected” không có bằng chứng để che cảnh báo.

## 5. Xác minh nguồn cung cấp và tính toàn vẹn artifact

### 5.1. Chuỗi từ source đến production

Một luồng phát hành điển hình:

```mermaid
flowchart LR
    S["Source + review"] --> B["Build đã kiểm soát"]
    R["Registry dependency"] --> B
    B --> A["Artifact + digest + provenance"]
    A --> V["Verify theo policy"]
    V --> D["Deploy"]
    D --> M["Runtime inventory/monitor"]
```

Mỗi mũi tên cần câu trả lời: **ai được phép tạo nội dung, ai được phép sửa, ai có quyền phê duyệt và ai xác minh trước bước tiếp theo?** Nếu một bước tải “latest” từ Internet sau khi kiểm tra artifact ban đầu, tính toàn vẹn lúc deploy có thể khác tính toàn vẹn lúc review.

### 5.2. Pinning, checksum và chữ ký

- **Pin version/digest:** giảm thay đổi ngoài dự kiến; pin theo digest có thể định danh bytes chính xác khi nguồn được quản lý. Tuy nhiên, một bản đã pin vẫn có thể có lỗ hổng hoặc mã độc.
- **Lockfile:** ghi nhận đồ thị phiên bản của những hệ sinh thái hỗ trợ. Cần dùng chế độ cài đặt tôn trọng lockfile trong CI; tránh để bước build tự giải quyết phiên bản mới tùy tiện.
- **Checksum:** phát hiện bytes khác giá trị chuẩn; giá trị chuẩn phải được lấy từ **nguồn tin cậy độc lập hoặc có bảo vệ phù hợp**. Hash và artifact bị thay cùng lúc sẽ không tạo bảo đảm.
- **Chữ ký và provenance:** xác minh artifact được ký/built bởi danh tính được chính sách cho phép, phù hợp source/recipe được mong đợi. Chỉ thấy “signature valid” mà không kiểm tra người ký và nội dung chính sách là chưa đủ.
- **Registry mirror/cache:** giảm lệ thuộc mạng và kiểm soát nguồn tải, nhưng phải có quy tắc cập nhật, bất biến artifact và phân quyền ghi; mirror không tự làm sạch artifact độc hại.

Các phương pháp này hỗ trợ **integrity và origin assurance**. Chúng không tự xác minh logic nghiệp vụ, tính an toàn của mọi dòng code hoặc hành vi tại runtime.

### 5.3. Bảo vệ khỏi nhầm tên và nhầm nguồn package

Rủi ro supply chain thường xuất hiện khi tên package có thể được tìm ở nhiều registry, khi namespace nội bộ trùng tên công khai hoặc khi nhà phát triển cài một tên tương tự package mong muốn.

Thiết kế nên:

- Xác định nguồn ưu tiên và namespace cho package nội bộ; không để tool tùy tiện tải bản cùng tên từ nguồn công khai không được phê duyệt.
- Kiểm soát cấu hình package manager ở CI; tránh thao tác “cài nhanh một package lạ” ngoài quy trình.
- Xem lại những thay đổi dependency name, registry URL, publisher, script cài đặt và lockfile trong code review.
- Giới hạn quyền publish package nội bộ và kiểm tra đăng nhập, phê duyệt đối với release có ảnh hưởng cao.
- Điều tra khi artifact có cùng nhãn phiên bản nhưng digest khác hoặc nguồn phát hành thay đổi bất ngờ.

Không dùng một danh sách cho phép dựa **duy nhất trên tên package**: tên đúng nhưng publisher, digest hoặc nguồn không đúng vẫn có thể nguy hiểm.

## 6. Dependency trong build và CI/CD có mức trust riêng

### 6.1. Install script và build plugin có thể thực thi code

Nhiều hệ sinh thái cho phép package chạy script khi cài, build hoặc tạo mã. Khi CI có quyền đọc biến môi trường, credential cloud và token release, một script bị xâm nhập có thể đọc bí mật hoặc làm biến đổi artifact.

Một mô hình sai là:

```text
CI job:
  - checkout source
  - install dependencies from Internet
  - execute install/build hooks
  - access production deploy credentials
  - publish artifact
```

Nếu mọi bước dùng cùng một identity với quyền cao, boundary giữa **nội dung ngoài tổ chức** và **quyền phát hành** gần như biến mất.

### 6.2. Cách tách quyền theo từng bước

| Giai đoạn | Quyền nên có | Kiểm soát cần xem xét |
| --- | --- | --- |
| Resolve/download | Chỉ đọc registry đã duyệt, không có secret phát hành | Lockfile, nguồn tải, digest, quota, network policy |
| Build/test | Quyền filesystem cần thiết, dữ liệu thử giả lập | Sandbox/container, job token tối thiểu, giới hạn mạng ra ngoài |
| Verify artifact | Đọc artifact và bằng chứng build | Kiểm tra chữ ký/provenance theo danh tính và policy |
| Sign/publish | Quyền ký/phát hành giới hạn, ở bước được bảo vệ | Phê duyệt, identity ngắn hạn, tách người/đường phê duyệt |
| Deploy | Chỉ triển khai artifact đã được chấp nhận | Bảo đảm digest không đổi, kiểm soát môi trường và rollback |

Không nên cấp production secret cho bước tải và chạy dependency không đáng tin chỉ để “tiện build”. Với công cụ CI bên ngoài, pin theo định danh immutable khi nền tảng hỗ trợ, quản lý cập nhật và xem quyền được cấp cho action/job.

### 6.3. Kiểm soát các bản build có tính tái lập

Build reproducibility có thể hỗ trợ phát hiện sự khác biệt bất thường giữa output mong đợi và thực tế, nhưng không phải mọi môi trường đều tạo output hoàn toàn lặp lại. Nếu chọn hướng này, cần quản lý toolchain, thời gian, nguồn tải và yếu tố không xác định. Một build lặp lại byte-identical vẫn có thể tái lập **cùng một mã độc** nếu nguồn ban đầu đã bị xâm nhập.

Tính tái lập là **một bằng chứng về tính nhất quán**, không thay thế provenance, code review và kiểm soát quyền.

## 7. Giới hạn quyền và dữ liệu của dependency tại runtime

### 7.1. Thư viện thường kế thừa quyền của tiến trình

Trong nhiều ứng dụng, thư viện được import có thể đọc những gì tiến trình có quyền đọc: biến môi trường, file, kết nối mạng, cấu hình và đôi khi cả dữ liệu request. Việc package “chỉ xử lý CSV” không ngăn nó gọi outbound HTTP nếu runtime cấp quyền mạng.

Do đó, với thành phần có rủi ro đáng kể, cân nhắc:

- Chuyển xử lý vào service hoặc worker cô lập có quyền riêng nếu việc tách boundary đem lại lợi ích thực.
- Chỉ cấp credential ngắn hạn và scope nhỏ nhất đủ cho một tác vụ; không gửi toàn bộ secret trong môi trường nếu không cần.
- Giới hạn egress đến endpoint được duyệt; kiểm soát DNS, proxy và chính sách mạng phù hợp.
- Chỉ truyền **dữ liệu cần thiết** thay vì toàn bộ request/user object.
- Giới hạn CPU, memory, thời gian xử lý, file kích thước và số lần retry để giảm tác động do dependency lỗi hoặc bị lạm dụng.
- Ghi nhận hành vi bất thường như truy cập đường mạng ngoài hợp đồng, xuất dữ liệu lớn hoặc thay đổi cấu hình bất ngờ.

Isolation không phải thuốc chữa mọi lỗi: một service đã có quyền đọc toàn bộ dữ liệu khách hàng vẫn có thể làm lộ toàn bộ dữ liệu trong phạm vi ấy. Phải giới hạn dữ liệu **trước khi** chuyển cho dependency.

### 7.2. Dependency có cần biết tenant và identity không?

Trong hệ thống nhiều tenant, nên phân biệt:

- **Danh tính thực thi của service:** xác thực qua cơ chế workload đáng tin cậy.
- **Danh tính người dùng/ngữ cảnh tenant:** lấy từ authentication và authorization đã kiểm chứng.
- **Metadata do dependency phát ra:** không tự có quyền chứng minh một actor được phép làm gì.
- **Trace/correlation ID:** dùng quan sát và điều tra, không dùng làm credential.

Một parser nhận chuỗi CSV không cần nhận access token hoặc role admin. Một worker xử lý file phải lấy phạm vi dữ liệu từ job record/ủy quyền đã xác minh, không chỉ từ trường `tenant_id` do producer tùy ý gửi.

### 7.3. Plugin và mã tải động

Plugin do bên ngoài hoặc người dùng cài thường có mức trust thấp hơn core application. Cần thiết kế boundary rõ: API được phép gọi, quyền đọc dữ liệu, giới hạn tài nguyên, thời gian tồn tại, khả năng vô hiệu và phiên bản plugin.

Nếu plugin chạy trong cùng process mà được truyền đối tượng database toàn quyền, một lỗi trong plugin có thể phá toàn bộ kiểm soát. Với plugin untrusted, sandbox hoặc thực thi ngoài process có giới hạn quyền và dữ liệu có thể là hướng phù hợp, nhưng cần kiểm thử escape, resource exhaustion và giao thức giữa hai miền.

## 8. Dependency là dịch vụ bên ngoài: đánh giá cả kỹ thuật và vận hành

Một SaaS API không nằm trong lockfile nhưng vẫn là dependency: thay đổi hợp đồng, timeout, lộ credential hoặc thay chính sách dữ liệu có thể ảnh hưởng sản phẩm.

### 8.1. Đặt hợp đồng tin cậy tại egress

Trước khi tích hợp dịch vụ bên ngoài, xác định:

1. **Mục đích:** chức năng cần dịch vụ đó làm gì?
2. **Dữ liệu:** trường nào gửi đi; có dữ liệu cá nhân, bí mật, nội dung theo tenant hoặc dữ liệu nhạy cảm không?
3. **Danh tính:** ứng dụng xác thực vendor thế nào; vendor xác thực webhook/callback đến ứng dụng thế nào?
4. **Phạm vi:** vendor có thể gửi dữ liệu sang bên thứ ba, giữ log hoặc sử dụng cho mục đích khác không?
5. **Vận hành:** timeout, giới hạn request, retry, lỗi một phần và phương án thay thế như thế nào?
6. **Ứng phó:** nếu credential lộ, vendor gặp sự cố hoặc hợp đồng thay đổi, có thể thu hồi/chuyển hướng mà vẫn giữ invariant không?

Nếu nhà cung cấp không có bằng chứng phù hợp với mức nhạy cảm của dữ liệu, lựa chọn có thể là **giảm dữ liệu gửi, thêm lớp bảo vệ, chuyển xử lý về nội bộ hoặc từ chối tích hợp**. Không phải mọi dependency đều cần mức đánh giá như nhau.

### 8.2. API wrapper là điểm giữ security invariant

Thay vì để mọi module gọi trực tiếp dịch vụ ngoài:

```mermaid
flowchart LR
    A["Business services"] --> W["Controlled adapter"]
    W --> V["External vendor"]
    W --> P["Policy + data minimization"]
    W --> M["Metrics / bounded audit"]
```

Adapter có thể thực thi:

- Domain/endpoint allowlist và TLS/cơ chế xác thực phù hợp.
- Payload chỉ gồm trường cho phép; lọc dữ liệu nhạy cảm ngay trước egress.
- Credential riêng theo môi trường, scope và tenant khi khả thi.
- Timeout, retry có backoff, circuit breaker và idempotency cho thao tác có side effect.
- Chuẩn hóa phản hồi lỗi, tránh truyền nguyên văn token, thông tin nội bộ hoặc exception của vendor ra client.
- Audit sự kiện chia sẻ dữ liệu theo quyền, retention và mục đích.

Ví dụ, khi dịch vụ gửi email bị lỗi, ứng dụng có thể đưa vào retry queue và ghi trạng thái chưa gửi, nhưng **không** tự động gửi toàn bộ danh sách khách hàng sang một provider mới chưa được duyệt.

### 8.3. Webhook và callback là đầu vào không đáng tin mặc định

Với webhook từ vendor, cần kiểm tra nguồn và tính toàn vẹn theo giao thức đã thỏa thuận, chống replay bằng timestamp/nonce/event ID khi phù hợp, giới hạn payload và xác minh tính hợp lệ của trạng thái nghiệp vụ trên server. Một trường `payment_status=paid` trong JSON không tự chứng minh đã thanh toán.

Không dùng trace ID, header `x-vendor-id` hoặc DNS/IP đơn lẻ làm bằng chứng xác thực webhook nếu giao thức yêu cầu cơ chế mạnh hơn.

## 9. Mô hình ra quyết định trust dựa trên rủi ro

Đánh giá không nên là cuộc thi chấm điểm số sao. Một phương pháp thực dụng là kết hợp **điều kiện bắt buộc** với **độ tin cậy của bằng chứng và mức tác động**.

### 9.1. Bước 1: Phân loại tác động khi dependency bị chiếm quyền

| Mức tác động | Dấu hiệu tham khảo | Ví dụ |
| --- | --- | --- |
| **Thấp** | Không xử lý dữ liệu nhạy cảm, không có quyền ghi, có thể cô lập dễ dàng | Bộ định dạng văn bản chạy trong môi trường thử nghiệm không secret |
| **Trung bình** | Có ảnh hưởng chức năng production nhưng dữ liệu/quyền được giới hạn | Thư viện xử lý nội dung công khai trong service ít quyền |
| **Cao** | Đọc dữ liệu người dùng, ghi dữ liệu nghiệp vụ, gọi nhiều service hoặc có ảnh hưởng lớn đến khả dụng | SDK chạy ở backend có credential và quyền truy cập hồ sơ |
| **Rất cao** | Có thể thay đổi policy, cấp quyền, ký phát hành, triển khai production hoặc truy cập đa tenant trên diện rộng | Action CI có token phát hành/quyền deploy, identity provider, hệ thống quản lý khóa |

Đây là phân loại **theo quyền và tác động thực tế**, không theo tên package. Một dependency gián tiếp có thể ở mức cao nhất nếu có quyền chạy trong build với credential phát hành.

### 9.2. Bước 2: Kiểm tra các điều kiện không thể bỏ qua

Một dependency có thể bị chặn ngay dù tổng điểm cảm tính nhìn chung tốt, nếu:

- Nguồn artifact không thể xác định hoặc thay đổi ngoài kiểm soát trong một luồng có quyền cao.
- Bắt buộc cấp secret/phân quyền rộng trái security invariant và không có biện pháp giới hạn.
- Gửi dữ liệu nhạy cảm vượt phạm vi được phép hoặc điều kiện xử lý đã xác định.
- Không có cơ chế xử lý khi mất quyết định phân quyền đáng tin; thiết kế mặc định cho phép.
- Đòi tắt kiểm soát bắt buộc như kiểm tra chữ ký/ủy quyền hoặc ghi audit theo chính sách.
- Không có con đường khắc phục rủi ro lớn được phát hiện trước triển khai.

Các **gating condition** này phải do tổ chức quy định theo mức độ quan trọng của chức năng. Không để một điểm tổng cao bù trừ cho vi phạm bất biến cốt lõi.

### 9.3. Bước 3: Chấm mức trưởng thành bằng chứng có giải thích

Có thể dùng thang minh họa từ 0 đến 2 trên sáu tiêu chí:

| Tiêu chí | 0 — Thiếu/không xác minh | 1 — Có nhưng chưa đủ | 2 — Có bằng chứng kiểm chứng |
| --- | --- | --- | --- |
| Nguồn và owner | Không rõ publisher/maintainer | Có owner nhưng thay đổi không kiểm soát rõ | Nguồn, owner và chính sách thay đổi được xác minh |
| Artifact integrity/provenance | Chỉ lấy tên/version | Pin version nhưng chưa chứng minh nguồn | Digest và provenance/signature được kiểm theo policy |
| Lỗ hổng và cập nhật | Không biết phiên bản hay người theo dõi | Có quét thủ công | Scan theo thay đổi, triage và quy trình vá rõ |
| Quyền/data minimization | Full-access, không giới hạn | Có một số giới hạn | Quyền/dữ liệu tối thiểu được thực thi và thử nghiệm |
| Isolation và lỗi | Khi lỗi bỏ qua kiểm soát hoặc kéo sập hệ thống | Có fallback chưa thử | Fault injection và giới hạn tác động có bằng chứng |
| Monitoring và exit | Không owner hay kế hoạch ứng phó | Có theo dõi nhưng thiếu diễn tập | Có inventory, cảnh báo, revocation và exit plan đã thử |

**Tổng tối đa 12 điểm chỉ mang tính huấn luyện.** Không nên diễn giải “10/12 là an toàn” mà thiếu thông tin tác động hoặc điều kiện bắt buộc. Cách sử dụng đúng là chỉ ra **lỗ hổng bằng chứng** và ưu tiên hành động tương ứng.

Ví dụ hai lựa chọn dùng cùng dữ liệu:

- **Dependency A:** thư viện nhiều người dùng, có release rõ, nhưng buộc cấp toàn bộ biến môi trường chứa production secret cho install script. Với pipeline phát hành, vấn đề về quyền có thể là điều kiện loại bỏ dù nguồn phổ biến.
- **Dependency B:** công cụ ít nổi tiếng hơn, chạy trong container riêng chỉ đọc dữ liệu giả lập, có artifact pin theo digest và khả năng thay thế dễ dàng. Tác động có thể thấp hơn, nhưng vẫn cần quản lý nguồn và cập nhật.

Đánh giá được lưu cùng **phiên bản, nơi dùng, phạm vi dữ liệu/quyền, bằng chứng, ngày review và owner**. Điểm số chỉ giúp thảo luận; quyết định thực sự phải ghi nhận rủi ro còn lại.

## 10. Từ kết quả đánh giá đến quyết định kiến trúc

Một dependency sau đánh giá có thể đi theo các hướng:

| Quyết định | Khi phù hợp | Yêu cầu đi kèm |
| --- | --- | --- |
| **Chấp nhận có kiểm soát** | Bằng chứng đủ cho mức tác động; không phá invariant | Pin/version policy, owner, monitoring, lịch review |
| **Chấp nhận với giảm thiểu** | Có điểm yếu nhưng có thể giới hạn tác động | Sandbox, data minimization, kiểm thử giảm thiểu, thời hạn hoàn tất |
| **Thử nghiệm cô lập** | Thiếu dữ liệu để kết luận; chức năng chưa cần production | Dữ liệu giả lập, không có secret production, tiêu chí đánh giá |
| **Thay thế** | Có lựa chọn khác cùng chức năng với risk thấp hơn và chi phí hợp lý | Kế hoạch migration và kiểm thử invariant |
| **Từ chối hoặc loại bỏ** | Không vượt qua gate bắt buộc, rủi ro không chấp nhận | Ghi lý do, dependency owner và giải pháp thay thế |

**Vendor review không kết thúc khi đã nhập package.** Thay đổi version, quyền, maintainer, registry, mô hình xử lý dữ liệu hoặc cách tích hợp có thể làm thay đổi kết luận.

### 10.1. Mẫu bản ghi quyết định

```yaml
dependency_id: "csv-exporter@2.4.1"
# Ví dụ giả định; không ám chỉ một package thực tế.
usage:
  phase: runtime
  component: order-export-worker
  data_classes: [customer_export]
  execution_scope: isolated_worker
impact: high
trust_boundaries:
  - application_to_parser
  - worker_to_object_storage
invariants:
  - INV-TENANT
  - INV-SECRET
  - INV-FAIL
evidence:
  artifact_digest_verified: true
  provenance_reviewed: true
  transitive_inventory_reviewed: true
  security_tests_passed: true
decision: accept_with_controls
required_controls:
  - no_unrestricted_egress
  - limited_worker_identity
  - output_tenant_isolation
  - bounded_resource_usage
owner: export-platform-team
review_trigger:
  - version_change
  - publisher_change
  - permissions_change
  - significant_advisory
```

Những giá trị `true` chỉ là dữ liệu mẫu. Trong thực tế cần liên kết đến **bằng chứng cụ thể và người xác minh**, đồng thời ghi ngoại lệ, hạn rà soát và quy trình thu hồi quyết định.

## 11. Kiểm thử trust boundary, không chỉ kiểm thử chức năng

### 11.1. Ma trận kiểm thử

| Kịch bản | Cách kiểm tra | Tiêu chí chấp nhận |
| --- | --- | --- |
| Artifact bị đổi ngoài dự kiến | Đổi digest của một package trong pipeline thử nghiệm | Build/deploy từ chối artifact không được duyệt |
| Registry tạm không khả dụng | Chặn tải dependency ở môi trường thử | Không tự chuyển sang nguồn lạ; thất bại rõ ràng hoặc dùng mirror đã chấp thuận |
| Install script đòi secret | Chạy build với environment tối thiểu | Script không đọc được secret phát hành/prod |
| Dependency tự gọi endpoint lạ | Dùng network policy thử outbound trái allowlist | Kết nối bị chặn; có tín hiệu đủ điều tra |
| Package phát hành phiên bản mới | Thay version hoặc digest trong manifest/lockfile | Có dependency diff, review và cơ chế kiểm thử trước deploy |
| SDK trả dữ liệu lỗi/raw exception | Mô phỏng phản hồi có token/PII trong lỗi | Không đưa bí mật vào response/log; chuẩn hóa lỗi |
| Vendor timeout | Tạo timeout/lỗi 5xx khi gọi service ngoài | Không bỏ qua authz, retry có giới hạn, trạng thái nghiệp vụ trung thực |
| Webhook replay | Gửi lại cùng event hoặc thay chữ ký | Không thực thi thao tác trái phép/trùng lặp, bị từ chối khi không xác thực |
| Worker với message giả | Thay `tenant_id`, `role`, `job_id` trong payload | Không vượt quyền; kiểm tra nguồn và job record đáng tin |
| Cache/metadata sai phạm vi | Hai tenant có cùng resource ID | Không trả dữ liệu chéo tenant trong cache và response |
| Revocation | Thu hồi key/vendor token trong kịch bản thử | Hệ thống dừng dùng key cũ, không tạo đường bypass |
| Đường khôi phục | Tắt dependency để chạy fallback | Fallback vẫn đáp ứng mọi invariant, không chia sẻ dữ liệu ngoài phạm vi |

Những kiểm thử này phải chạy tại nơi kiểm soát thực sự được áp dụng. Một unit test mock “verifySignature() trả true” không chứng minh pipeline đã cấu hình đúng trust root hoặc kiểm tra artifact trước deploy.

### 11.2. Test phụ thuộc vào mức độ quan trọng

Không cần áp dụng cùng quy trình cho một thư viện thuần dữ liệu trong test và một plugin được phép phát hành production. Với thành phần ảnh hưởng cao, tăng trọng số kiểm thử tích hợp, kiểm soát quyền ở hạ tầng thật, thử mất kết nối và diễn tập thu hồi.

Khi không thể kiểm chứng đầy đủ hành vi của dependency (ví dụ mã nguồn đóng), cần giảm quyền và dữ liệu được trao, theo dõi hành vi quan sát được, đánh giá hợp đồng và ghi rủi ro còn lại. **Không thể chứng minh an toàn bằng niềm tin** khi thiếu khả năng kiểm tra.

## 12. Theo dõi trust khi dependency thay đổi

### 12.1. Các yếu tố kích hoạt đánh giá lại

Không chỉ xem lại khi có CVE mới. Cần kích hoạt review khi:

- Thay publisher, maintainer hoặc ownership của repository/package.
- Registry, URL, tên artifact, signature identity, build system hoặc provenance thay đổi.
- Thêm dependency gián tiếp, install script mới, binary tải động hoặc quyền mạng.
- Tăng phạm vi dữ liệu/tenant, token scope, quyền database hoặc môi trường thực thi.
- Dịch vụ SaaS đổi API, phạm vi xử lý dữ liệu, subprocessor hoặc chính sách retention.
- Phát hiện hành vi outbound khác kỳ vọng, log chứa thông tin nhạy cảm, thời gian lỗi tăng bất thường.
- Dependency trở nên không còn được bảo trì, không nhận bản vá hoặc quá khó để thay thế.
- Cấu trúc triển khai thay đổi khiến dependency đi từ build/test sang production.

### 12.2. Giám sát và phản ứng

Các tín hiệu hữu ích gồm phiên bản và digest đang chạy, dependency diff, cảnh báo advisory có triage, số lần kết nối outbound bị chặn, thay đổi quyền workload, lỗi xác minh artifact, sự kiện thay đổi publisher và tỷ lệ lỗi của tích hợp.

Với sự cố nghi ngờ supply chain:

1. **Khoanh vùng:** xác định sản phẩm, image, version/digest và môi trường chịu ảnh hưởng.
2. **Đánh giá quyền:** dependency đã thấy những token, dữ liệu và endpoint nào; có thể đã tác động bất biến gì?
3. **Ngăn lan rộng:** tạm dừng cập nhật/triển khai liên quan, cô lập quyền hoặc outbound theo runbook.
4. **Thu hồi:** xoay credential nếu có bằng chứng hoặc mức nghi ngờ phù hợp; thu hồi artifact/phiên bản bị ảnh hưởng.
5. **Phục hồi:** triển khai artifact được xác minh và kiểm thử lại invariant, giữ bằng chứng điều tra.
6. **Rút kinh nghiệm:** cập nhật policy, kiểm thử, inventory và giả định trust trước khi mở lại.

Không luôn có thể “rollback về phiên bản trước” một cách an toàn. Phiên bản trước có thể cũng bị ảnh hưởng hoặc có lỗ hổng khác; cần xác minh provenance, dữ liệu đã thay đổi và trạng thái an ninh trước khi phục hồi.

### 12.3. Thay thế dependency là một năng lực thiết kế

Các quyết định giảm **lock-in** cũng giúp giảm rủi ro trust:

- Dùng adapter với interface rõ để thay vendor mà không thay toàn bộ nghiệp vụ.
- Không lan truyền định dạng dữ liệu hoặc token riêng của vendor vào mọi service.
- Quản lý export/import dữ liệu và kiểm thử migration trước khi phụ thuộc quá sâu.
- Định nghĩa trạng thái degraded mode an toàn khi dịch vụ không sẵn sàng.
- Lưu tài liệu về ai có quyền thu hồi credential, thay endpoint và kiểm chứng bản phát hành.

Không nên trừu tượng hóa mọi thư viện nhỏ thành nhiều tầng phức tạp. Chọn mức tách biệt tương ứng với **tác động và khó khăn khi thu hồi**.

## 13. Bài tập tình huống: chức năng xuất dữ liệu dùng dependency ngoài

Một nền tảng SaaS nhiều tenant muốn bổ sung xuất hóa đơn CSV và gửi tệp cho người dùng. Nhóm phát triển dự kiến:

1. Thêm thư viện CSV từ registry công khai; nó kéo theo hai dependency gián tiếp, trong đó một thành phần có post-install script.
2. Cho CI job cài các package với token có quyền phát hành và triển khai production.
3. Tạo worker nhận message gồm `tenant_id`, `user_id`, `all_invoices`; worker có credential DB đọc tất cả tenant.
4. Gửi tệp CSV qua dịch vụ email mới; SDK của vendor ghi raw request body khi lỗi.
5. Dùng phiên bản `latest` vì “lúc nào cũng được vá lỗi mới nhất”.

### 13.1. Câu hỏi phân tích

1. Những trust boundary nào xuất hiện hoặc thay đổi?
2. Thành phần nào có tác động cao nhất nếu bị chiếm quyền, và vì sao không thể chỉ dựa trên độ phổ biến package?
3. Các giả định nào có thể phá INV-TENANT, INV-SECRET, INV-BUILD và INV-FAIL?
4. Cần thay đổi pipeline, quyền worker, cách truyền message và dữ liệu gửi vendor như thế nào?
5. Bằng chứng và kiểm thử nào phải có trước khi mở tính năng cho production?
6. Nếu phát hiện dependency CSV đã bị cấy mã độc, phải khoanh vùng và khôi phục ra sao?

### 13.2. Hướng giải quyết

**Boundary:** registry → CI, CI → artifact, API → queue, queue → worker, worker → DB, worker → email vendor, worker → telemetry. Mỗi đoạn cần xác định đầu vào đáng tin, quyền cho phép và bằng chứng kiểm soát.

**CI:** tách bước tải/install/build khỏi bước publish; giảm quyền và secret trong job đầu, pin version/digest theo policy, kiểm tra nguồn artifact, xem install script và dependency diff. Không cho package từ bên ngoài có quyền phát hành chỉ vì nó cần được cài đặt.

**Worker:** dùng job record có phạm vi đã phê duyệt từ server và một `job_id` opaque; xác thực nguồn message, giới hạn quyền đọc DB theo tenant/tác vụ. Nếu worker cần quyền rộng để thực hiện nhiều tenant, phải giữ giới hạn tenant và authorization tại query/task layer và kiểm thử độc lập, không tin `tenant_id` tự khai.

**Email vendor:** adapter chỉ gửi trường cần thiết, không tự đưa tất cả dữ liệu khách hàng vào SDK; không log raw payload trên lỗi; xác định retention, quyền và phương án xử lý khi vendor lỗi. File gửi phải có cơ chế truy cập phù hợp, nếu dùng URL tải về cần thời hạn và xác thực tương xứng.

**Versioning:** dùng bản đã được duyệt cùng cơ chế cập nhật định kỳ/khẩn cấp; không để `latest` thay đổi không kiểm soát. Việc vá nhanh vẫn cần kiểm tra artifact và tác động đến invariant.

**Bằng chứng:** dependency inventory gồm transitive, kiểm tra đường build, token scope, test truy cập chéo tenant, test SDK lỗi có dữ liệu nhạy cảm, fault injection vendor/queue, kiểm tra outbound và diễn tập thu hồi credential. Nếu nghi ngờ xâm nhập, xác định artifact/digest nào đã chạy và quyền đã cấp, tạm dừng deploy liên quan, cô lập và khôi phục từ artifact đã xác minh.

## 14. Checklist đánh giá dependency trước khi triển khai

- [ ] Đã xác định dependency trực tiếp, gián tiếp, build-time, runtime và SaaS trong phạm vi tính năng.
- [ ] Với mỗi dependency quan trọng, có owner, version/digest, nguồn, môi trường và cơ chế cập nhật.
- [ ] Đã lập data flow, phân loại dữ liệu, trust boundary và security invariant có thể bị ảnh hưởng.
- [ ] Quyền truy cập file, mạng, secret, DB và khả năng deploy phù hợp với nhiệm vụ tối thiểu.
- [ ] CI không cấp production secret không cần thiết cho bước cài hoặc thực thi dependency ngoài.
- [ ] Có kiểm chứng nguồn artifact, tính toàn vẹn và provenance theo mức rủi ro; không chỉ dựa vào tên/version.
- [ ] Đã xem xét lockfile, install script, dependency confusion, transitive dependency và tải động.
- [ ] Kết quả SCA/advisory được triage theo bản dùng và đường khai thác; có kế hoạch vá/giảm thiểu.
- [ ] Với SaaS, có hợp đồng dữ liệu, quyền API, xử lý webhook và failure behavior rõ.
- [ ] Không dùng header, message metadata hoặc kết quả của dependency làm bằng chứng cấp quyền nếu chưa xác minh.
- [ ] Có kiểm thử tính cô lập tenant, input không đáng tin, bí mật trong log/trace và behavior khi lỗi.
- [ ] Có chính sách retry/timeout/fallback an toàn; dependency lỗi không làm bỏ qua xác thực/phân quyền.
- [ ] Có điều kiện dừng rollout, tín hiệu giám sát, người ứng trực và quy trình thu hồi.
- [ ] Có phương án thay thế hoặc vô hiệu dependency có rủi ro cao mà vẫn giữ invariant.
- [ ] Bằng chứng, ngoại lệ, rủi ro còn lại, thời điểm review và người phê duyệt đã được ghi nhận.

## 15. Kết luận

**Đánh giá dependency theo trust** là quá trình xác định **bằng chứng nào cho phép tin một thành phần ở một phạm vi sử dụng cụ thể**, đồng thời giới hạn thiệt hại khi giả định ấy sai. Một package có chữ ký, một nhà cung cấp nổi tiếng hoặc một phiên bản chưa có CVE không tự động bảo đảm an toàn cho dữ liệu và hệ thống.

Trong *Secure Design Principles*, cách làm thực tế là bắt đầu từ **security invariant và trust boundary**, rồi kiểm soát nguồn gốc artifact, quyền thực thi, dữ liệu được trao, khả năng thay đổi, cách xử lý lỗi và năng lực thu hồi. Khi dependency được quản lý như một quyết định kiến trúc có bằng chứng, hệ thống có thể tận dụng phần mềm và dịch vụ bên ngoài mà vẫn duy trì đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu.

