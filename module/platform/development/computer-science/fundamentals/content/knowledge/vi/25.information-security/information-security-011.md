# Nguồn gốc phụ thuộc, cập nhật thành phần và bảo vệ chuỗi cung ứng

> **Chương:** An toàn thông tin  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một ứng dụng được lập trình cẩn thận vẫn có thể bị ảnh hưởng khi thư viện mà nó sử dụng bị thay bằng bản phát hành chứa mã độc, khi một package có tên gần giống được cài nhầm, khi máy xây dựng sản phẩm bị chiếm quyền, hoặc khi container image được kéo từ một tag đã bị đổi nội dung. Sự cố không nhất thiết bắt đầu từ một dòng code do nhóm phát triển tự viết: nó có thể đến từ **một mắt xích của chuỗi cung ứng phần mềm**.

Hãy hình dung dịch vụ đặt hàng dùng một thư viện xử lý JSON. Nhóm phát triển khai báo thư viện A, A lại phụ thuộc vào B và C; một bản mới của C được phát hành; công cụ quản lý package chọn một bản phù hợp; hệ thống CI tải package, chạy build và đóng gói image; môi trường production triển khai image đó. Để bảo vệ dịch vụ, ta phải trả lời những câu hỏi khác nhau:

- **Danh tính:** “Package tên C” là do đúng nhà xuất bản hoặc tổ chức được tin cậy phát hành hay không?
- **Nguồn gốc (provenance):** Artifact này được tạo từ nguồn code nào, quy trình build nào và trong bối cảnh nào?
- **Toàn vẹn (integrity):** Bytes đã tải có đúng với bytes mà một bằng chứng đáng tin mô tả hay không?
- **An toàn (security):** Package có lỗ hổng đã biết, hành vi nguy hiểm, quyền quá mức hoặc dấu hiệu bị xâm nhập không?
- **Tương thích (compatibility):** Nâng phiên bản có phá API, dữ liệu, hành vi hoặc performance của hệ thống không?
- **Vận hành (operations):** Nếu update gây sự cố, ta có thể phát hiện, dừng triển khai, rollback và điều tra phiên bản thực sự đã chạy không?

Đây là các **khẳng định độc lập**. Một checksum hợp lệ chứng minh bytes khớp với checksum được dùng; nó **không tự chứng minh** code không chứa backdoor. Một chữ ký hợp lệ gắn artifact với một khóa hoặc danh tính theo cơ chế xác minh; nó **không tự chứng minh** người ký có quyền phát hành package mà tổ chức muốn dùng. Một bản không có CVE đã công bố **không đồng nghĩa** không có lỗ hổng chưa được phát hiện.

~~~mermaid
flowchart LR
    A["Code ứng dụng"] --> B["Khai báo phụ thuộc"]
    B --> C["Resolver + lockfile"]
    C --> D["Package registry / nguồn artifact"]
    D --> E["CI/build"]
    E --> F["Artifact / container image"]
    F --> G["Deployment"]
    G --> H["Dịch vụ vận hành"]
    P["Chính sách, xác minh, theo dõi"] -.-> B
    P -.-> D
    P -.-> E
    P -.-> G
~~~

Sơ đồ mô tả **đường đi của thành phần**; thực tế có nhiều nhánh như build tools, plugin, OS packages, container base images, infrastructure và services được gọi lúc chạy. Điều quan trọng là có **bằng chứng và quyền kiểm soát tại các ranh giới**, thay vì mặc định một lần kiểm tra ở đầu chuỗi bảo đảm mọi bước phía sau.

Trong bài, ví dụ Python, JavaScript/TypeScript, YAML, Dockerfile và terminal được dùng để giải thích quy tắc. Các câu lệnh minh họa **không được thực thi khi biên soạn nội dung**. Người học chỉ nên thử trên dự án và môi trường thử nghiệm được cho phép, không thay đổi dependencies của production khi chưa có quy trình đánh giá.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả **chuỗi cung ứng phần mềm** từ source code, package, resolver, build, artifact tới deployment.
2. Phân biệt **phụ thuộc trực tiếp, bắc cầu, build-time, runtime, development, test, OS và container**.
3. Giải thích sự khác nhau giữa **package name, version, source repository, registry, release artifact, digest, signer identity và provenance**.
4. Vẽ **đồ thị phụ thuộc**, xác định phạm vi ảnh hưởng khi một thư viện hoặc nhà cung cấp có sự cố.
5. Hiểu cách **version constraints, semantic versioning, lockfile, checksum và immutable references** góp phần tái lập một quá trình cài đặt.
6. Phân biệt **hash kiểm tra toàn vẹn** với **chữ ký số, xác thực nhà phát hành và đánh giá độ an toàn của code**.
7. Nhận diện ở mức phòng thủ các rủi ro **typosquatting, dependency confusion, account takeover, compromised maintainer, compromised CI và registry artifact substitution**.
8. Thiết kế chính sách **trusted registry, namespace, quyền publish, pin phiên bản, xác minh artifact**.
9. Giải thích cách sử dụng **SBOM, SCA, vulnerability advisories, CVE, CVSS, VEX, reachability và mức độ phơi lộ thực tế** mà không đánh đồng chúng.
10. Lập một quy trình **cập nhật định kỳ và khẩn cấp** gồm đánh giá, kiểm thử, canary, giám sát và rollback.
11. Hiểu chức năng của **build provenance, attestations, Sigstore, in-toto, SLSA và TUF** ở mức khái niệm; nêu được trust assumptions và giới hạn.
12. Đặt các kiểm soát cho **CI/CD identities, secrets, build isolation, least privilege, workflow permissions và artifact promotion**.
13. Xác định vì sao **container image tags, base image updates và OS packages** cũng là một phần chuỗi cung ứng.
14. Phân tích **chi phí bảo mật, độ trễ cập nhật, rủi ro tương thích, effort kiểm thử và nguy cơ không cập nhật**.
15. Xây dựng **hồ sơ phát hành và truy vết**: source revision → dependencies → build identity → artifact digest → môi trường chạy.
16. Viết ví dụ Python chỉ dùng thư viện chuẩn để **kiểm tra checksum của file cục bộ**, giải thích rõ điều phép kiểm tra này chứng minh và chưa chứng minh.
17. Đề xuất phản ứng khi phát hiện **package bị xâm nhập hoặc phiên bản mới gây regression**, bao gồm cô lập, xác minh ảnh hưởng và khôi phục.
18. Kiểm tra hiểu biết bằng lịch cập nhật, sơ đồ trust boundary, phép tính và tình huống có lời giải.

## 2. Một chương trình gồm nhiều thành phần hơn mã nguồn do ta viết

### 2.1. Phụ thuộc là gì?

**Phụ thuộc (dependency)** là thành phần mà một thành phần khác cần để biên dịch, kiểm thử, xây dựng, đóng gói hoặc vận hành. Tùy kiến trúc, nó có thể là:

- Thư viện cho ngôn ngữ lập trình: Python package, npm package, crate, Java artifact, Go module.
- Compiler, transpiler, bundler, linter, code generator, plugin.
- Hệ điều hành, thư viện native, runtime và TLS/crypto libraries.
- Container base image hoặc image chứa build tools.
- CI/CD action, task, script hoặc reusable workflow.
- Artifact được tải lúc build hoặc chạy.
- Dịch vụ bên ngoài, API/SDK và nhà cung cấp dữ liệu.

Không phải mọi dependency đều là package có mặt trong `requirements.txt` hoặc `package.json`. **Chuỗi cung ứng có nhiều tầng**, từ máy phát triển tới máy production.

### 2.2. Trực tiếp và bắc cầu

Giả sử ứng dụng **App** khai báo dùng A và D, trong đó:

~~~mermaid
flowchart TD
    App["Ứng dụng"] --> A["Thư viện A"]
    App --> D["Thư viện D"]
    A --> B["Thư viện B"]
    A --> C["Thư viện C"]
    D --> C
    B --> E["Thư viện E"]
~~~

**A, D** là phụ thuộc **trực tiếp** của App. **B, C, E** là phụ thuộc **bắc cầu (transitive)**. App có thể không import E trong source code nhưng E vẫn được tải/cài đặt hoặc được gọi thông qua A→B→E.

Vì vậy kiểm tra chỉ những cái tên trong manifest cấp cao có thể bỏ sót phần lớn code thực tế được đưa vào hệ thống. Đồ thị phụ thuộc **không nhất thiết là cây**: C được dùng bởi cả A và D, và resolver có thể cài nhiều phiên bản của cùng một package trong những điều kiện khác nhau.

### 2.3. Đồ thị có hướng và khả năng lan truyền ảnh hưởng

Mô hình mỗi package như một đỉnh trong đồ thị \(G=(V,E)\). Cạnh \(u\to v\) nghĩa “u phụ thuộc v”. Một package ở tầng sâu có thể ảnh hưởng các package **đi ngược theo đường phụ thuộc** tới nó.

Nếu E có lỗ hổng, ta cần tìm:

- Những bản dựng/ứng dụng nào có đường đi phụ thuộc tới E?
- Những phiên bản E nào thực sự được resolver chọn và triển khai?
- Code của E có nằm trong artifact runtime hay chỉ trong build/test?
- Đường thực thi liên quan tới lỗ hổng có thể được chạm tới bởi dữ liệu không tin cậy không?
- Phiên bản dễ bị ảnh hưởng có được dùng trong production vào thời điểm sự cố không?

Chỉ thấy một cạnh trong dependency manifest **không đủ** để kết luận “production đã thực thi mã nguy hiểm”; nhưng cũng không đủ để bỏ qua rủi ro nếu dependency chỉ nằm ở bước build mà có **quyền sửa artifact phát hành**.

### 2.4. Build-time khác runtime

| Nhóm | Ví dụ | Hậu quả có thể có |
| --- | --- | --- |
| Runtime dependency | HTTP client, JSON parser | Xử lý input trong dịch vụ đang chạy |
| Build-time dependency | Compiler plugin, bundler | Có thể tác động vào binary/image được tạo |
| Development dependency | Formatter, CLI dùng trên máy lập trình | Có thể đọc source, credentials theo quyền người dùng |
| Test dependency | Test runner, fixture loader | Có thể thực thi trong CI có quyền truy cập secrets |
| OS/native dependency | TLS library, libc | Ảnh hưởng thực thi và surface của tiến trình |
| Container base image | Runtime và packages tầng OS | Ảnh hưởng môi trường của service |
| CI action/workflow | Build/publish task | Có thể truy cập repository, token, artifact |
| External service | Payment provider, identity provider | Phụ thuộc availability, danh tính và dữ liệu ngoài |

Một phụ thuộc “chỉ dùng trong build” **không chắc ít nguy hiểm hơn** một thư viện runtime: build pipeline có thể có quyền publish image, tạo release, đọc token hoặc sửa mã được đóng gói.

### 2.5. Phụ thuộc tự mang theo những phụ thuộc khác

Một manifest khai báo:

~~~json
{
  "dependencies": {
    "library-a": "^2.4.0",
    "library-d": "3.2.1"
  }
}
~~~

Đây là **ví dụ tên và phiên bản giả định**, không phải thư viện thật cần cài. Ràng buộc `^2.4.0` cho phép một dải phiên bản tương thích theo cơ chế semver thông thường của npm; còn `3.2.1` cố định một version trong manifest. Resolver vẫn phải giải cả các dependency của A/D. Muốn biết **exact bytes** của gói được chọn, cần xem lockfile và bản artifact/digest được tin cậy, không chỉ đọc manifest.

### 2.6. Dịch vụ bên ngoài không nằm trong lockfile

Ứng dụng có thể dùng package SDK phiên bản cố định, nhưng SDK gọi API của một SaaS:

~~~text
App → pinned payment SDK → remote payment API
~~~

**Pin SDK không pin trạng thái server của nhà cung cấp.** Phải quản lý schema/version API, compatibility, SLA, authentication, certificate, incident response và các điều khoản dữ liệu như **external dependency contract**, không coi lockfile là toàn bộ inventory.

### 2.7. Hệ điều hành và build environment cũng là đầu vào

Hai developers dùng cùng source revision nhưng:

- Một người dùng compiler mới hơn.
- Một người chạy trên kiến trúc CPU khác.
- Một người có biến môi trường hoặc timezone khác.
- Một người kéo base image tag đã bị thay đổi.

có thể tạo **hai artifact khác bytes**. Một lockfile cho language packages chưa khóa tất cả các yếu tố như OS, compiler, timestamps, network resources và toolchain. Đây là lý do phải phân biệt **repeatable installation** với **reproducible build**.

### 2.8. Bảng kê phụ thuộc phải có ngữ cảnh

Một inventory đủ dùng nên mô tả:

| Trường | Câu hỏi |
| --- | --- |
| Component name + ecosystem | Đây là loại package gì và dùng namespace nào? |
| Version thực tế | Bản nào đã được chọn, không chỉ range? |
| Artifact digest | Bytes cụ thể nào được tải/đóng gói? |
| Source registry/repository | Artifact đến từ endpoint/hệ nguồn nào? |
| Parent dependencies | Vì sao package này có mặt? |
| Usage scope | Build, test, runtime, image hay tool? |
| Owner | Đội nào chịu trách nhiệm cập nhật? |
| License | Quyền sử dụng/phân phối có đáp ứng chính sách không? |
| Risk/advisory status | Có cảnh báo hoặc nguồn đáng tin cần kiểm tra không? |
| Production deployments | Những môi trường/image nào đang dùng? |

**Inventory là dữ liệu theo thời điểm**, không phải một lần lập danh sách rồi xong. Sau mỗi dependency resolution, image build hoặc deployment, inventory có thể đổi.

## 3. Những đường tấn công và ranh giới tin cậy

### 3.1. Chuỗi cung ứng bao gồm nhiều chủ thể

Một bản phần mềm đi qua:

~~~mermaid
flowchart LR
    D["Người duy trì source"] --> R["Repository"]
    R --> CI["Build / CI"]
    CI --> P["Publisher / registry"]
    P --> C["Consumer build"]
    C --> I["Container / binary"]
    I --> X["Production"]
~~~

Ở mỗi điểm có một **trust boundary**:

- Ai được quyền sửa source?
- Ai được quyền phê duyệt merge/release?
- Ai có credential publish artifact?
- Ai kiểm soát registry và tên package?
- Ai được quyền thay cấu hình resolver?
- Ai có quyền chạy CI job và đọc secrets?
- Ai ký/attest bản dựng?
- Ai được triển khai artifact tới production?

Vấn đề không chỉ là **mã của người khác**; mà còn là **ai có thể thay những bytes mà hệ thống tin là đã được đánh giá**.

### 3.2. Typosquatting

Kẻ tấn công có thể đặt một tên package **rất giống** tên được dùng phổ biến để người dùng hoặc automation cài nhầm. Rủi ro xuất phát từ **nhầm định danh**:

~~~text
Tên package dự định:  library-name
Tên nhìn gần giống:   libraray-name
~~~

Đây chỉ là chuỗi minh họa; không khuyến khích tìm/cài package tương tự để thử tấn công. Phòng thủ gồm **review đúng tên và namespace, allowlist, lockfile, registry policy**, cùng quy trình kiểm tra package mới trước khi đưa vào pipeline có secrets.

### 3.3. Dependency confusion

Một tổ chức có thể dùng package nội bộ `internal-utils`. Nếu build tool được cấu hình tra **cả registry nội bộ và registry công khai** với ưu tiên không đúng, một package cùng tên bên ngoài có thể được resolver chọn trong một số điều kiện.

Đây là lỗi về **ranh giới namespace và resolver policy**, không phải mọi package manager đều có hành vi y hệt. Biện pháp:

- Dùng namespace/scope được kiểm soát.
- Cấu hình đúng registry theo từng scope.
- Hạn chế fallback không chủ đích từ private sang public registry.
- Kiểm tra package source được lock/resolved và chính sách mirror/proxy.
- Phân quyền publish nội bộ, và chặn tên ngoài whitelist.

### 3.4. Chiếm tài khoản nhà phát hành hoặc maintainer

Nếu credential của người publish bị lộ, kẻ xấu có thể phát hành phiên bản mới dưới **đúng tên package và đúng tài khoản bị chiếm**. Khi đó:

- Tên package không đổi.
- Registry là registry thật.
- Phiên bản mới có thể mang semver hợp lệ.
- Hash của artifact được registry cung cấp vẫn có thể khớp **bytes độc hại**.

Do vậy “tải từ đúng registry” là kiểm soát hữu ích nhưng không đủ. Cần **MFA, trusted publishing, quyền publish tối thiểu, release review, provenance và monitoring những thay đổi bất thường**.

### 3.5. Compromised CI/build system

Ngay cả khi source repository sạch, một máy build bị xâm nhập có thể:

- Chèn thay đổi vào artifact sau compile.
- Thay dependency được tải.
- Đọc credential ký/publish.
- Xuất ra image khác với source commit đã review.

Khi CI là một thành phần có quyền tạo artifact và ký phát hành, tính toàn vẹn của pipeline là **một phần chuỗi tin cậy**, không phải chuyện vận hành tách biệt.

### 3.6. Registry hoặc đường phân phối bị can thiệp

Một registry, mirror, CDN hoặc đường tải về có thể bị lỗi hay xâm nhập. Nếu consumer chỉ tin **tên + version** mà không kiểm tra digest/provenance từ nguồn tin cậy, bytes được nhận có thể khác điều dự định.

HTTPS/TLS giúp xác thực endpoint và bảo vệ kết nối trong phạm vi giao thức và hệ thống chứng chỉ; nó **không tự chứng minh** người quản trị registry đã phát hành đúng bản source được review.

### 3.7. Package install/build scripts có quyền thực thi

Nhiều ecosystem cho phép package chạy mã ở thời điểm cài đặt hoặc build, ví dụ lifecycle scripts/hooks theo cấu hình. Một package **chưa được import vào application** vẫn có thể thực thi code ở máy developer/CI nếu workflow cho phép.

Vì thế khi thêm dependency chưa được đánh giá, cần xét:

- Scripts có được bật theo mặc định trong công cụ và phiên bản đang dùng không?
- Environment có secrets/credentials/cloud permissions gì?
- Có thể chạy installation trong **isolated, least-privilege, ephemeral environment** không?
- Có thể hạn chế network/filesystem và nguồn package theo chính sách không?

Không khẳng định một cờ “disable scripts” là biện pháp hoàn chỉnh cho mọi package manager hoặc mọi plugin; vẫn cần thiết kế pipeline an toàn.

### 3.8. Software update là một đường đi có đặc quyền

Update có thể thay **code thực thi** trên hàng nghìn máy. Nếu update channel bị chiếm, kẻ tấn công có thể đưa code vào vị trí mà người dùng thường **chủ động tin và chạy**. Do đó việc bảo vệ **quyền tạo release, signer, transparency log, promotion và khả năng rollback** có thể quan trọng ngang hoặc hơn việc kiểm tra input trực tiếp tại API.

### 3.9. Ma trận rủi ro và kiểm soát ban đầu

| Mối đe dọa | Tài sản bị ảnh hưởng | Kiểm soát có ích |
| --- | --- | --- |
| Nhầm tên package | Resolver, máy build | Namespace/allowlist/review nguồn |
| Dependency confusion | Package nội bộ, CI | Registry mapping, scopes, private-first policies được xác minh |
| Maintainer bị chiếm quyền | Artifact publish | MFA, trusted publishing, release audit, pin và provenance |
| Dependency có lỗ hổng | Runtime/build | SCA, advisory triage, patch/testing, reachability |
| CI bị chiếm | Artifact, secrets | Isolation, least privilege, protected workflow, attestations |
| Registry/CDN bị thay bytes | Downloaded artifact | Digest, signature, trusted metadata, TLS |
| Lockfile bị sửa không review | Dependency graph | Code review, diff kiểm tra, branch protection |
| Tag/image bị thay | Deployment | Pin digest, verify signer/provenance, image promotion |
| Chữ ký bị mất khóa | Release trust | Key rotation/revocation, scoped identity, incident response |
| Lỗi tái tạo build | Build provenance | Hermetic/reproducible build nơi khả thi, độc lập kiểm chứng |

### 3.10. Không có một tín hiệu nào thay toàn bộ đánh giá

Một package có nhiều downloads, nhiều stars, tên quen thuộc hoặc checksum chính xác vẫn có thể chứa lỗi. Một package ít người dùng không đương nhiên nguy hiểm. Cần kết hợp **bằng chứng về nguồn gốc, quyền publish, trạng thái bảo trì, lịch sử cập nhật, reachability, scan và kiểm thử ứng dụng thực**.

## 4. Nguồn gốc (provenance): biết một artifact được tạo như thế nào

### 4.1. “Nguồn gốc” cần trả lời nhiều lớp

Khi hỏi “thư viện này đến từ đâu?”, có thể đang hỏi những câu **khác nhau**:

1. **Tên trong ecosystem:** dependency `A` thuộc package registry và namespace nào?
2. **Publisher:** tài khoản/tổ chức nào upload package lên registry?
3. **Source repository:** code gốc được lưu ở repository và revision nào?
4. **Build definition:** công thức build, workflow, toolchain và tham số nào được dùng?
5. **Build executor:** môi trường/danh tính nào đã chạy build?
6. **Artifact identity:** bytes đầu ra nào có digest cụ thể?
7. **Attestation authority:** ai phát biểu những khẳng định ở trên và người nhận dựa vào cơ sở nào để tin?
8. **Release approval:** quy trình nào cho phép artifact được coi là bản phát hành chính thức?

Một URL trong trường `homepage` của package **không tự chứng minh** source tại URL ấy chính là code đã được đóng gói. Một tên publisher trên registry chưa chứng minh build được chạy trong workflow đã review.

### 4.2. Source revision khác release artifact

Giả sử source commit có ID `S`, pipeline tạo archive `A`, và image `I`:

~~~text
Git repository @ commit S
           |
     Build workflow W
           |
   Archive A (digest HA)
           |
   Container image I (digest HI)
~~~

Để có thể truy vết, cần thông tin gắn **S, W, HA, HI**. Một người có thể tạo `I'` từ source gần giống hoặc chèn file sau build; do đó “source sạch” không tự chứng minh “image chạy trên production sạch”.

### 4.3. Provenance là bằng chứng về quá trình, không là nhãn tự phong

Một **provenance attestation** thường mô tả **subject artifact** và một số thuộc tính như builder identity, source location/revision, workflow/build definition và materials. Mức tin cậy phụ thuộc:

- **Ai tạo assertion?** Builder tự báo, bên thứ ba hay hệ thống CI được kiểm soát?
- **Identity được xác thực thế nào?** Key, certificate, workload identity, OIDC issuer?
- **Bằng chứng có gắn đúng artifact digest không?**
- **Người tiêu dùng có thực hiện verification và áp policy không?**
- **Builder có đủ bảo vệ khỏi việc chủ thể không được ủy quyền sửa provenance không?**

Một tệp JSON tự khai “built by trusted CI” **chưa phải chứng cứ có thể tin** nếu ai cũng có thể sửa nó rồi phân phối cùng artifact.

### 4.4. Subject digest làm neo định danh nội dung

Một digest được tính:

\[
d=H(\mathrm{artifactBytes}).
\]

Nếu `H` là SHA-256 và điều kiện bảo mật của hàm băm còn phù hợp, digest giúp kiểm tra **sự trùng khớp nội dung** với độ tin cậy mật mã theo giả định. Nhưng phải xác định **digest kỳ vọng đến từ một nguồn đã được tin cậy**; nếu attacker có thể sửa cả file lẫn checksum đi kèm trên cùng một trang không xác thực, việc so hai giá trị **không xác nhận danh tính nhà phát hành**.

### 4.5. Chữ ký số giải quyết câu hỏi khác checksum

Mô hình chữ ký:

\[
\sigma=\mathrm{Sign}_{sk}(m),\qquad
\mathrm{Verify}_{pk}(m,\sigma)\in\{\mathrm{true},\mathrm{false}\}.
\]

Với chữ ký đúng, ta có bằng chứng rằng ai đó nắm **private key tương ứng** đã ký message \(m\) theo thuật toán, giả định key và thuật toán không bị xâm nhập. Còn phải xác minh:

- Public key/chứng chỉ này **thuộc danh tính nào** và có được tin cậy không?
- Danh tính có **được phép phát hành package** này không?
- Chữ ký bao phủ **đúng artifact digest và context** cần thiết không?
- Có yêu cầu timestamp, thời hạn, revocation, key rotation hay transparency log?

Chữ ký hợp lệ của **kẻ tấn công với khóa của chính họ** không chứng minh artifact được phát hành bởi đội mà ta tin. Chữ ký của maintainer **bị chiếm private key** có thể vẫn kiểm tra mật mã đúng.

### 4.6. Signing source và signing artifact

**Signed source commit/tag** giúp nhận diện ai xác nhận revision trong repository theo trust policy. **Signed release artifact** giúp gắn danh tính với chính bytes được phát hành.

Hai việc có thể hỗ trợ nhau nhưng không thay thế nhau. Nếu source commit S được ký, CI vẫn có thể bị xâm nhập **trong quá trình build**. Nếu artifact A được ký, chưa chắc source đã trải qua review phù hợp hoặc build có thể tái tạo. Muốn tin toàn tuyến cần **liên kết và kiểm tra từng bước**.

### 4.7. Provenance và chain of custody

~~~mermaid
flowchart TD
    S["Source commit S được review"] --> W["Workflow W được phê duyệt"]
    W --> B["Builder identity đã xác thực"]
    B --> A["Artifact digest H"]
    A --> R["Registry artifact được publish"]
    R --> D["Deployment chỉ chấp nhận digest H"]
    P["Verifier + policy"] --> D
~~~

Sơ đồ là **mục tiêu thiết kế**, không có nghĩa tất cả cạnh được chứng minh chỉ bằng một tệp `provenance.json`. Cần kiểm tra **đối tượng ký, builder trust, input materials, liên kết build–artifact và admission policy** thực tế.

### 4.8. Attestation không tự ngăn code độc hại

Một build có provenance được ký **có thể tái lập hoàn hảo một phiên bản độc hại** nếu repository chính thức chứa mã độc hoặc người phê duyệt bị lừa. Provenance giúp:

- Xác định **ai đã build** và **từ nguồn nào**.
- Phát hiện artifact không khớp đường build hợp lệ.
- Hỗ trợ điều tra, rollback và chặn build từ danh tính ngoài policy.

Nó không tự chứng minh correctness, không thay code review, tests, SCA hoặc malware analysis khi cần.

### 4.9. Có thể tin registry nhưng không tin mọi package

Tổ chức có thể tin registry như **kênh phân phối đáng kiểm tra TLS và metadata**, nhưng chỉ cho phép những package do **publisher/namespace cụ thể**, được **review**, có artifact digest/provenance hợp lệ và đáp ứng chính sách vulnerability. Đây là mô hình **trust theo ranh giới cụ thể**, không phải tin hoặc không tin toàn Internet như hai trạng thái duy nhất.

### 4.10. Verification phải diễn ra ở nơi tiêu dùng

Không đủ để CI **phát sinh** attestation nếu deployment không đọc và kiểm tra nó. Ví dụ:

~~~text
CI phát hành artifact H + provenance P.
Registry giữ H, P.
Deploy job chỉ kéo image:latest, không kiểm tra H/P.
~~~

Khi đó có metadata hữu ích nhưng **enforcement chưa có**. Chính sách tiêu dùng nên kiểm:

1. Digest được yêu cầu có đúng subject?
2. Provenance được ký/xác thực bởi identity phù hợp?
3. Source repo/branch/tag và builder/workflow có nằm trong allowlist?
4. Artifact có đạt chính sách release/scan tương ứng?
5. Nếu verification fail, hệ thống **fail closed, quarantine hay cho bypass có phê duyệt**?

### 4.11. Có thể có nhiều chứng cứ cho cùng một artifact

Một image digest có thể đi kèm:

- Build provenance.
- SBOM.
- Kết quả security scan.
- License report.
- Chữ ký từ nhóm release.
- Deployment approval.

Các bằng chứng này trả lời **các câu hỏi khác nhau**. Không nên gộp tất cả vào một nhãn `signed=true` rồi cho rằng mọi yêu cầu an toàn đều đã đạt.

### 4.12. Tính thời điểm và sự hết hạn của niềm tin

Một bản build đã vượt policy hôm qua có thể xuất hiện **advisory mới hôm nay**. Một khóa ký có thể bị thu hồi; một branch bảo vệ có thể bị nới quyền; một binary có thể vẫn còn trong production dù release đã bị rút.

Do vậy cần **continuous monitoring và tái đánh giá** các artifact đã triển khai, không chỉ kiểm tra một lần lúc build.

## 5. Quản lý phiên bản, resolver và lockfile

### 5.1. Manifest là yêu cầu, lockfile là kết quả chọn

Manifest thường biểu diễn **dải chấp nhận** hoặc các phụ thuộc dự kiến:

~~~json
{
  "dependencies": {
    "example-core": "^1.8.0",
    "example-parser": "~3.4.2"
  }
}
~~~

Đây là tên và version **giả định**, không phải package được khuyến nghị cài. Trong một hệ như npm, `^1.8.0` thường cho phép các bản tương thích dưới major 2, còn `~3.4.2` thường cho phép các bản patch phù hợp dưới minor 3.5, tùy quy tắc semver. Nhưng:

- Quy tắc của **semver ranges khác nhau giữa ecosystem**.
- Package có thể **không thật sự giữ semantic compatibility** dù version tuân cú pháp semver.
- Resolver có thể phải lựa chọn giữa nhiều bản do constraints bắc cầu.
- Không phải mọi package được tải về nằm trực tiếp trong manifest.

**Lockfile** ghi lại lựa chọn thực tế ở một thời điểm, thường kèm version, nguồn và integrity/digest metadata theo định dạng của công cụ.

### 5.2. Vì sao không chỉ pin một dependency trực tiếp?

Giả sử:

~~~text
App yêu cầu A = 1.2.0
A yêu cầu B >= 2.0, < 3.0
~~~

Nếu không khóa toàn đồ thị, hôm nay resolver chọn B=2.1 và tuần sau chọn B=2.9. Mặc dù **A vẫn 1.2.0**, bytes được đưa vào build có thể thay đổi. Với supply chain, điều này tạo:

- Khó tái tạo lỗi.
- Cửa sổ một transitive package thay đổi mà team không review.
- Rủi ro kéo bản mới vừa bị xâm nhập hoặc chưa tương thích.

Lockfile hoặc cơ chế pin toàn bộ dependency graph giúp kiểm soát **bộ phiên bản đã quyết định**.

### 5.3. SemVer là hợp đồng kỳ vọng, không là định lý

Theo cách biểu diễn thường gặp `MAJOR.MINOR.PATCH`:

- MAJOR thay đổi khi có thay đổi không tương thích theo chính sách.
- MINOR khi thêm chức năng tương thích theo chính sách.
- PATCH khi sửa lỗi tương thích theo chính sách.

Nhưng maintainer có thể phát hành một bản patch vô tình thay đổi hành vi. Đặc biệt với các gói **0.x** hoặc ecosystem khác, toán tử ranges có quy tắc riêng. Vì thế “chỉ update patch” thường **ít rủi ro hơn** major update về mặt dự kiến, nhưng **không phải chứng minh rằng test không cần chạy**.

### 5.4. Pin version và pin digest khác nhau

Các dạng:

~~~text
Package name + version:
  example-core@1.8.4

Container image tag:
  registry.example.invalid/service:2026.11

Content-addressed image reference:
  registry.example.invalid/service@sha256:<digest>
~~~

`example.invalid` là domain dành cho ví dụ; `<digest>` là placeholder, không phải giá trị triển khai được.

**Pin version** cố định nhãn phiên bản theo registry/manager contract. **Pin digest** gắn với bytes cụ thể theo hàm hash và cơ chế xác minh, mạnh hơn khi đối tượng/tag có thể bị thay bytes. Nhưng digest không **đảm bảo code an toàn**, và pin digest mà không có quy trình cập nhật có thể giữ lại phiên bản cũ dễ bị khai thác.

### 5.5. Lockfile cần được review như code

Một pull request thêm một dependency trực tiếp có thể thay hàng chục hoặc hàng trăm dòng lockfile. Đừng tự động approve vì “chỉ sửa lockfile”. Xem:

- Package nào mới, package nào bị xóa?
- Có **tên lạ hoặc scope khác**?
- Có registry/source URL đổi không?
- Có bản major/minor/patch khác dự tính không?
- Có package có install hooks/scripts không?
- Có nhiều versions cùng tồn tại không?
- Có khác biệt ở OS/CPU-specific artifacts không?

Một lockfile bị sửa sai có thể làm cài đúng một **đồ thị nguy hiểm**, dù manifest trông bình thường.

### 5.6. `npm ci` và `npm install`: ý nghĩa thực hành

Ở một dự án npm có package-lock phù hợp, một mẫu CI thường dùng:

~~~bash
npm ci
npm test
~~~

`npm ci` hướng tới **cài đặt nhất quán với lockfile hiện có** và thất bại khi manifest/lock không khớp theo quy tắc npm; trái lại `npm install` có thể thay đổi lockfile khi giải dependency. Nhưng tính tái lập còn phụ thuộc **npm/Node version, platform, registry availability, lifecycle scripts, optional dependencies và môi trường**.

**Quan trọng:** chỉ dùng trong dự án/lab đáng tin. `npm ci` có thể chạy lifecycle scripts theo cấu hình, vì vậy nó **không làm việc cài package trở nên vô hại**. CI nên chạy dưới quyền tối thiểu, cách ly và có network/secret policy.

### 5.7. Python: dependency ranges và hash checking

Một khai báo Python ví dụ:

~~~toml
[project]
name = "sample-app"
version = "0.1.0"
dependencies = [
  "example-parser>=2.1,<3"
]
~~~

Chỉ có range chưa xác định **bản nào, từ index nào, với bytes nào** sẽ được tải ở thời điểm triển khai. Có thể sử dụng công cụ quản lý lockfile/requirements có version pin, và khi phù hợp dùng chế độ **hash-checking** của pip:

~~~bash
python -m pip install --require-hashes -r requirements-locked.txt
~~~

Trong chế độ `--require-hashes`, cần chuẩn bị **hash chính xác cho các distributions cần cài và pin thích hợp, bao gồm transitive dependencies theo yêu cầu của công cụ**; lệnh không dùng trực tiếp với ví dụ requirements không có hashes. Một digest được đặt trong file do attacker tự kiểm soát vẫn **không tự xác thực publisher**.

### 5.8. Không nhầm lockfile với reproducible build

Hai lần cài giống package versions không đảm bảo binary có bytes giống nhau nếu:

- Compiler/toolchain khác.
- OS, locale, timezone hoặc CPU architecture khác.
- Build nhúng timestamp, random value, đường dẫn local.
- Build tải resource ngoài lockfile.
- Install scripts phụ thuộc network hoặc môi trường.

**Repeatable dependency resolution** là một phần cần thiết; **reproducible build** còn đòi kiểm soát nhiều input và nguồn bất định khác.

### 5.9. Cập nhật dependency là thay một phần của đồ thị

Thay A 1.2→1.3 có thể:

~~~text
Trước:
  App → A 1.2 → B 2.1 → E 1.0

Sau:
  App → A 1.3 → B 2.9 → E 1.5
~~~

Nhìn chỉ phiên bản A bỏ sót thay đổi B/E. Quy trình update nên tạo **dependency diff** và kiểm thử **giao diện thực tế của App**, nhất là đường xử lý dữ liệu không tin cậy.

### 5.10. Một package có nhiều bản cùng tồn tại

Resolver có thể cài:

~~~text
App
├─ A → JSON lib v1
└─ D → JSON lib v2
~~~

Do các constraints không tương thích, hai phiên bản có thể cùng có mặt trong artifact. Khi một advisory ảnh hưởng JSON lib v1, việc “đã nâng dependency trực tiếp để lấy v2” chưa chứng minh **v1 đã biến mất**. Cần truy vấn **dependency tree, build output/SBOM và artifact thực tế**.

### 5.11. Pin tất cả dependencies mãi mãi cũng có rủi ro

Lockfile giảm biến động không kiểm soát nhưng có thể tạo **độ trễ vá lỗ hổng** nếu bị bỏ mặc. Nên kết hợp:

1. Pin/lock để mỗi bản build biết mình gồm gì.
2. Phát hiện advisory mới.
3. Mở PR update có kiểm soát.
4. Chạy test, scan và review lock diff.
5. Phát hành artifact mới theo provenance policy.
6. Đo thời gian còn dùng phiên bản dễ bị ảnh hưởng ở production.

Mục tiêu là **cập nhật có chủ đích, tái lập được và truy vết được**, không phải “đóng băng vĩnh viễn”.

### 5.12. Cập nhật từ nguồn đã bị xâm nhập không thể sửa chỉ bằng version bump

Nếu publisher/registry bị chiếm, “nâng lên bản mới nhất” có thể **kéo ngay artifact độc hại**. Khi có tín hiệu compromise, cần **tạm dừng auto-update, xác minh nguồn phát hành và khuyến cáo của kênh tin cậy**, cách ly artifact đáng ngờ và xác định một **known-good version/digest** trước khi tiếp tục.

## 6. Registry, namespace và danh tính nhà phát hành

### 6.1. Tên package không phải một danh tính toàn cầu

Một tên ngắn như `utils` có thể tồn tại ở nhiều ecosystem hoặc registry khác nhau. Để nhận diện chính xác hơn cần tối thiểu **ecosystem + namespace/scope + tên + version + nguồn artifact**. Trong một số hệ, còn cần **qualifiers/platform architecture và digest**.

Ví dụ:

~~~text
npm package:        @team/toolkit
Python distribution: toolkit-example
Maven coordinate:   group:artifact:version
Container image:    registry/repository:tag
~~~

Các ví dụ chỉ minh họa cách biểu diễn, không khuyến nghị package cụ thể. Hai package trông giống nhau về tên **không nhất thiết** có cùng publisher, code hoặc cơ chế kiểm tra integrity.

### 6.2. Namespace là một phần của trust boundary

Namespace hoặc scope có thể giúp gắn packages vào một tổ chức/quyền publish. Tuy nhiên phải xác minh:

- Ai **sở hữu namespace** trong registry?
- Ai có quyền thêm/xóa người publish?
- Có MFA, SSO, audit, approval và token rotation không?
- Registry có bảo đảm **không thể chuyển quyền hoặc thay artifact** trong điều kiện nào?
- Quy trình thay người duy trì có thể tạo rủi ro takeover không?

Một chuỗi scope có vẻ giống tên công ty không tự xác nhận nó thuộc công ty ấy; tổ chức phải thực hiện **ownership verification** theo cơ chế registry.

### 6.3. Cấu hình nguồn package phải có mục đích

Một dự án có thể dùng registry công khai cho open-source packages, registry riêng cho nội bộ, artifact proxy/mirror có allowlist và cache CI. Nếu cấu hình resolver cho phép fallback không có chính sách, nó có thể lấy package từ **nguồn không định trước**. Cần lập mapping rõ **package scope → registry**, kiểm tra URL thực tế trong lockfile và cấm sử dụng public source cho những tên nội bộ nhạy cảm theo policy.

### 6.4. Lạm dụng version precedence

Trong một số cấu hình sai, resolver có thể chọn package có version “cao hơn” trên một index khác dù tên trùng. Không có quy tắc chung “mọi package manager luôn ưu tiên version cao nhất trên mọi index”; thuật toán chọn phụ thuộc **ecosystem, cấu hình indices, dependency constraints và lockfile**.

Phòng thủ đúng là **không phụ thuộc vào giả định mơ hồ**: dựng test trên resolver thực tế, xác định thứ tự nguồn, dùng namespace phân tách, restrict registry, kiểm tra provenance và artifact origin sau resolve.

### 6.5. Trusted publisher và token lâu dài

Một mô hình yếu:

~~~text
Developer có token publish dài hạn trên laptop.
CI lưu cùng token trong secrets.
Ai có token có thể đẩy artifact.
~~~

Một mô hình có kiểm soát hơn có thể dùng **short-lived workload identity/trusted publishing**: CI nhận quyền publish gắn với repository/workflow/branch/release đã cho phép, hạn chế token tĩnh. Nhưng cần kiểm tra **issuer, audience, subject, workflow identity và quyền người quản trị**; OIDC không tự an toàn nếu policy chấp nhận mọi workflow.

### 6.6. Kênh phát hành và kênh thử nghiệm

Đừng để staging và production mặc định kéo “latest” từ cùng một tag mutable. Có thể xây:

~~~text
Built artifact digest H
    ↓
Staging verification/tests với H
    ↓
Approval/promotion record
    ↓
Production deployment cùng digest H
~~~

**Promote đúng artifact** thay vì rebuild tùy tiện tại bước production giúp giảm chênh lệch giữa bytes được kiểm thử và bytes chạy. Điều này còn yêu cầu môi trường chạy/tài nguyên phụ thuộc phù hợp.

### 6.7. Mirror có lợi nhưng không tự đủ

Internal mirror/proxy có thể giúp giữ distributions đã duyệt, giảm dependency vào availability của registry ngoài, theo dõi lần tải và hạn chế nguồn ngoài allowlist. Nhưng mirror có thể **sao chép cả bản độc hại** trước khi nó được phát hiện. Mirror compromise/cache poisoning cũng là rủi ro. Cần kiểm tra **metadata, digest, policy và quyền publish vào mirror**.

### 6.8. Package mới có ít lịch sử đáng để xem gì?

Một cuộc review có thể kiểm:

1. Tên/scope và publisher có thật sự khớp dự án?
2. Source repo có liên kết chính thức và hoạt động tương xứng không?
3. Package archive có chứa **những file khác với source công bố** không?
4. Install/build hooks có chạy gì, cần quyền gì?
5. Package yêu cầu những permissions/network calls nào?
6. Có license, release notes, issue history và security contact?
7. Có cách pin artifact, attestations, signatures hoặc kiểm chứng độc lập?
8. Có lựa chọn thay bằng **code ít hơn** hoặc thư viện chuẩn không?

Không biến các dấu hiệu “mới”, “ít stars” thành kết luận malware; chúng là lý do để **tăng mức xác minh** tương xứng với rủi ro.

### 6.9. Khi một namespace đổi chủ

Nếu tổ chức thay maintainers hoặc chuyển repo, cần kiểm tra quá trình chuyển ownership trên registry, quyền publish còn sót của người cũ, các khóa/chứng chỉ, source redirect và thông báo về signer/publisher policy mới.

Một tổ chức có thể chủ động từ chối bản mới khi **identity chain thay đổi bất ngờ**, ngay cả khi version tăng đúng semver.

### 6.10. Không nhầm dấu hiệu cộng đồng với chứng cứ mật mã

Số downloads, stars, badge hay website đẹp có thể giúp **đánh giá mức hoạt động** nhưng có thể giả mạo, lỗi thời hoặc không liên quan artifact. Ngược lại, chữ ký/provenance giúp chứng minh một **mối liên hệ định danh/quy trình** chứ không nói code an toàn. Quyết định cuối nên có **nhiều tín hiệu độc lập và chính sách rõ**.

## 7. Quy trình cập nhật dependency an toàn

### 7.1. Hai rủi ro cần cân đối

**Không cập nhật** làm tăng thời gian tồn tại của các lỗ hổng đã biết, mất hỗ trợ, lệch toolchain và tích tụ “nợ phiên bản”.

**Cập nhật không kiểm soát** có thể đưa vào code độc hại, thay đổi API, regression, lỗi license hoặc artifact từ nguồn sai. Một quy trình tốt không chọn giữa “không bao giờ update” và “auto-merge mọi bản mới”: nó giảm **cả hai loại rủi ro** bằng quản lý vòng đời.

### 7.2. Vòng đời sáu bước

~~~mermaid
flowchart LR
    A["Phát hiện versions/advisories"] --> B["Đánh giá tác động"]
    B --> C["Chọn nguồn + version/digest"]
    C --> D["Review / tests / scan"]
    D --> E["Canary + triển khai"]
    E --> F["Giám sát + inventory"]
    F --> A
~~~

Với bản có dấu hiệu compromise, cần **incident workflow riêng**, không cứ ép vào pipeline cập nhật bình thường.

### 7.3. Phát hiện cần liên tục

Nguồn phát hiện gồm:

- Dependency inventory/lockfile/SBOM.
- Advisory từ ecosystem/maintainer và nguồn thông tin đáng tin.
- CVE/advisory identifiers khi có.
- EOL/maintenance notices.
- Sự kiện publisher/signer/repository thay đổi bất thường.
- Thông báo từ internal incident response/team bảo mật.

Một scan build hôm trước có thể trở nên lỗi thời vì **lỗ hổng mới được công bố** hôm nay. SCA cần được chạy theo lịch và gắn với danh sách **artifact đã triển khai**, không chỉ mã branch chính.

### 7.4. Phân loại update

| Loại update | Khó khăn chính | Cách xử lý |
| --- | --- | --- |
| Routine patch | Regression nhỏ nhưng vẫn có thể xảy ra | PR nhỏ, test tự động, canary |
| Minor feature | API behavior và dependency diff | Review release notes, integration tests |
| Major breaking | Migration code/config/data | Kế hoạch tương thích và triển khai nhiều bước |
| Critical security fix | Thời gian phơi lộ và thay đổi gấp | Triage theo exploitability, emergency pipeline có kiểm soát |
| Publisher compromise | Không thể tin kênh phát hành thường lệ | Quarantine, xác minh known-good digest, điều tra nguồn |
| EOL migration | Không còn bản vá, rủi ro kiến trúc | Kế hoạch thay thế và ownership |
| Toolchain/base image update | Tác động rộng, portability | Build matrix, reproducibility, smoke/load tests |

### 7.5. Review dependency diff

Một pull request tăng `example-core` từ `1.8.0` lên `1.8.1` có thể thay:

~~~text
Direct: example-core 1.8.0 → 1.8.1
Transitive: parser 3.2.0 → 3.2.4
Transitive: helper 0.9.1 → 0.10.0
Registry source: unchanged?
Integrity metadata: changed?
Install hooks: changed?
~~~

Review cần xem **cả đồ thị**, không chỉ một dòng manifest. Một phiên bản mới có thể bị ảnh hưởng bởi các artifact khác nhau cho nhiều CPU/OS, nên cần kiểm tra **platform matrix** tương ứng môi trường chạy.

### 7.6. Kiểm thử theo lớp

Một pipeline có thể gồm:

1. Lint/static type checks.
2. Unit tests cho API contracts.
3. Integration tests với DB, broker, network mocks hoặc môi trường thử.
4. Security tests cho parsing, auth, deserialization và các đường dữ liệu nhạy cảm.
5. Compatibility tests giữa phiên bản client/server/schema.
6. Performance/load tests khi dependency nằm trên critical path.
7. Build reproducibility/integrity/provenance checks khi khả thi.
8. Canary deployment và quan sát production SLO.

Không có test suite nào chứng minh “không có vulnerability”; mục tiêu là **giảm khả năng regression và phát hiện sai khác trước khi lan rộng**.

### 7.7. Cập nhật nhỏ và thường xuyên có thể dễ đánh giá hơn

Nếu dự án chờ hai năm rồi nâng 40 packages cùng lúc, khi xuất hiện lỗi rất khó biết **gói nào gây ra**. Các PR nhỏ, có mô tả thay đổi và kiểm thử liên tục có thể giảm kích thước diff, dễ bisect/rollback, giảm nợ migration và thu hẹp blast radius.

Nhưng nhiều PR không tự lành mạnh nếu automation được cho phép **auto-merge mọi thay đổi** không kiểm tra provenance hoặc security.

### 7.8. Canary, progressive delivery và rollback

Một quy trình ví dụ:

~~~text
Artifact digest H2 đã kiểm tra
   ↓
Deploy vào test/staging
   ↓
Canary 1% request
   ↓ nếu error rate, P99, security signals đạt chuẩn
Canary 10%
   ↓
Triển khai phần còn lại
~~~

Các tỉ lệ 1%/10% là ví dụ, không phải tiêu chuẩn bắt buộc. Quan trọng là **giám sát so với baseline**, định nghĩa điều kiện dừng và khả năng **đưa traffic quay về artifact digest trước** nếu an toàn.

### 7.9. Rollback code không luôn rollback data

Một dependency mới có thể thay schema hoặc cách ghi dữ liệu:

~~~text
Version mới ghi một định dạng data mới.
Version cũ không hiểu định dạng ấy.
~~~

Rollback image có thể khiến phiên bản cũ **không đọc được dữ liệu đã ghi**. Cần migration tương thích ngược, expand/contract hoặc kế hoạch roll-forward/restore có kiểm soát. Không coi “docker rollback” là một bảo đảm atomic cho toàn bộ DB và side effects.

### 7.10. Khẩn cấp không đồng nghĩa bỏ mọi kiểm soát

Khi một lỗ hổng nghiêm trọng có khai thác thực tế, tổ chức có thể cần rút ngắn vòng review hoặc test, nhưng nên giữ những điều **không được bỏ**: xác minh nguồn/artifact; thử luồng nghiệp vụ cốt lõi; phê duyệt có thẩm quyền; canary/monitoring nếu phù hợp; kế hoạch containment/rollback và owner trực.

Một update gấp từ **nguồn không còn đáng tin** có thể gây thiệt hại lớn hơn chờ bản vá đã được xác minh. Đây là bài toán **triage theo bằng chứng**, không phải nguyên tắc “patch bất kỳ bằng mọi giá”.

### 7.11. Thời gian vá là một chỉ số

Có thể đo:

- **Time to detect** từ khi advisory hợp lệ được biết đến.
- **Time to triage** để xác định impact.
- **Time to fix** đến khi artifact mới được build.
- **Time to deploy** đến khi các instances mục tiêu đã cập nhật.
- **Exposure window** từ khi hệ có nguy cơ tới khi giảm thiểu.

Không nhầm “đã merge dependency PR” với “production đã không còn phiên bản vulnerable”. Một deployment ở region khác có thể vẫn chạy image cũ.

### 7.12. Có thể giảm rủi ro trước khi patch hoàn tất

Nếu chưa thể nâng version vì incompatibility, có thể xem xét các **compensating controls** theo tư vấn đã kiểm chứng:

- Tắt/tách feature tạo attack surface.
- Chặn một input path nguy hiểm tại boundary phù hợp.
- Thu hẹp network/filesystem privileges.
- Giới hạn exposure tới internet.
- Dùng một bản backport đã được đánh giá.

Không tuyên bố WAF/rate limit **luôn đủ** cho mọi vulnerability; cần chứng minh mitigation bao phủ **đường khai thác thực tế**, và có hạn chót thay thế bằng bản sửa.

### 7.13. Ownership và kỷ luật vận hành

Mỗi component quan trọng nên có owner chịu trách nhiệm: theo dõi advisories, xác nhận mục đích/phạm vi sử dụng, quyết định mức ưu tiên patch, review compatibility, triển khai/giám sát kết quả và lưu hồ sơ vì sao trì hoãn.

Nếu tất cả phụ thuộc đều “do ai cũng chịu trách nhiệm”, một package lâu năm có thể **không ai thực sự cập nhật**.

## 8. SBOM, SCA và đánh giá lỗ hổng theo ngữ cảnh

### 8.1. SBOM là gì?

**Software Bill of Materials (SBOM)** là bản kê các thành phần phần mềm trong phạm vi một sản phẩm/artifact, thường gồm package identifiers, phiên bản, mối quan hệ phụ thuộc và các metadata theo định dạng cụ thể.

Một SBOM tốt cho phép hỏi nhanh:

- Phiên bản dễ bị ảnh hưởng của thư viện X xuất hiện trong **những sản phẩm nào**?
- Chúng đang chạy ở **môi trường/region/khách hàng nào**?
- Package X xuất hiện trực tiếp hay bắc cầu, trong runtime hay build?
- Từ một artifact digest cụ thể, ta truy về **bản dựng và source nào**?

SBOM không phải “danh sách thư viện an toàn”: nó là **inventory có cấu trúc**, không tự chứng minh thư viện đã được phân tích bảo mật đầy đủ.

### 8.2. Những định dạng thường gặp

Hai họ định dạng được dùng rộng rãi là **SPDX** và **CycloneDX**; cả hai có những phiên bản/khả năng biểu diễn khác nhau. Một SBOM cần có metadata về sản phẩm, tool tạo, timestamp và components/dependency relationships theo schema đã chọn.

Ví dụ JSON dưới đây là **biểu diễn khái niệm**, không khẳng định phù hợp schema của SPDX hoặc CycloneDX:

~~~json
{
  "product": "service-order",
  "artifactDigest": "sha256:<actual-digest>",
  "components": [
    {
      "ecosystem": "npm",
      "name": "example-core",
      "version": "1.8.4",
      "scope": "runtime"
    },
    {
      "ecosystem": "npm",
      "name": "example-parser",
      "version": "3.4.5",
      "scope": "transitive-runtime"
    }
  ]
}
~~~

Ở production, dùng **tool và schema chính thức**, kiểm tra định danh package chuẩn hóa, relationships, platform và completeness. Một tệp JSON “nhìn giống SBOM” có thể khó đối chiếu với advisory nếu thiếu ecosystem/name/version hoặc package identifiers đúng.

### 8.3. SBOM phát sinh ở thời điểm nào?

Có thể phát sinh từ:

- Source/manifest và lockfile.
- Dependency graph do resolver xác nhận.
- Container/image filesystem đã xây.
- Binary composition qua phân tích artifact.
- Build provenance kết hợp metadata từ pipeline.

Mỗi cách thấy **một phần khác nhau**. Source-level SBOM có thể không ghi các OS packages trong image. Image scan có thể bỏ qua dependencies được tải **tại runtime** hoặc code được tải động. Cần định nghĩa **scope và mức hoàn chỉnh**, không gọi mọi bản inventory là “toàn bộ phần mềm”.

### 8.4. SCA là gì?

**Software Composition Analysis (SCA)** là nhóm kỹ thuật/công cụ đối chiếu thành phần, version và metadata với thông tin như:

- Vulnerability advisories.
- License obligations.
- Package risk indicators.
- Dependency relationships.
- Cảnh báo package không được bảo trì.

SCA rất hữu ích để phát hiện rủi ro đã được biết, nhưng **không thể đảm bảo phát hiện zero-day** hoặc mọi trường hợp malicious update chưa có signature/advisory.

### 8.5. CVE, CVSS và advisory không đồng nghĩa

**CVE** là một hệ định danh lỗ hổng công khai, không phải một lời hứa rằng tất cả lỗ hổng đều được đánh số hoặc tất cả reports đều đúng với sản phẩm đang dùng.

**CVSS** mô tả một cách đánh giá mức độ nghiêm trọng theo các yếu tố của mô hình chấm điểm; điểm số không tự định nghĩa **ưu tiên sửa cho mọi doanh nghiệp**. Một advisory còn có **affected versions, fixed versions, CWE, điều kiện khai thác, workaround và thông tin nhà cung cấp**.

Khi có một cảnh báo, cần kiểm tra **đúng ecosystem, package identity, version range và artifact hiện có**. Trùng tên khác ecosystem có thể gây **false match**.

### 8.6. Exploitability và exposure

Hai bản cùng chứa package vulnerable nhưng rủi ro có thể khác:

~~~text
Service A: package xử lý input từ Internet mỗi request.
Service B: cùng package chỉ dùng trong tool offline,
           không được chạy trong production.
~~~

Không thể kết luận B chắc an toàn hoặc A chắc bị khai thác chỉ từ hai dòng; nhưng **reachability, attacker control, quyền process, network exposure và impact** có thể khác lớn.

Một triage tốt hỏi:

1. Vulnerable component có thật trong **deployed artifact** không?
2. Code path/feature có được gọi trong cấu hình thực không?
3. Kẻ tấn công có kiểm soát input cần thiết không?
4. Component chạy với quyền nào?
5. Có mitigation/compensating control nào đã được kiểm chứng?
6. Có exploit công khai hoặc dấu hiệu exploitation in the wild không?

### 8.7. “Không reach được” cũng cần bằng chứng

Một report “not exploitable” có thể sai nếu:

- App thay đổi code sau đợt đánh giá.
- Feature flag được bật trong môi trường khác.
- Một plugin gọi code path mà scanner bỏ sót.
- Phân tích phụ thuộc động/reflective code không đầy đủ.
- Build artifact khác source được scan.

Vì vậy reachability analysis phải có **phạm vi, giả định, test/bằng chứng và thời điểm**; không dùng nhãn “unreachable” để miễn trách nhiệm cập nhật vĩnh viễn.

### 8.8. VEX là gì?

**Vulnerability Exploitability eXchange (VEX)** là cách trao đổi trạng thái ảnh hưởng của một vulnerability đối với **một sản phẩm cụ thể**, có thể kèm lý do như thành phần không có mặt, code không thể khai thác trong cấu hình đã xét hoặc đã có biện pháp sửa/giảm thiểu.

VEX không tự là **một chứng chỉ vô lỗ hổng**. Cần kiểm tra tính hợp lệ của **người đưa ra assertion, scope product/version, vulnerability ID, status, justification và độ mới**. Nếu sản phẩm đổi cấu hình/artifact, đánh giá cũ có thể không còn đúng.

### 8.9. Ưu tiên theo rủi ro thực

Một bảng định hướng:

| Tình huống | Mức ưu tiên cần xét | Vì sao |
| --- | --- | --- |
| Lỗ hổng đang bị khai thác, public-facing code path có thể chạm tới | Rất cao | Khả năng/impact thực tế cao |
| Vulnerable package trong runtime, không rõ reachability | Cần triage nhanh | Chưa đủ chứng cứ an toàn |
| Build tool có nguy cơ đọc release credentials | Cao dù không chạy production | Có thể xâm nhập artifact hoặc secrets |
| Package chỉ ở fixture test không có đặc quyền, không deploy | Có thể thấp hơn theo đánh giá | Phạm vi phơi lộ khác |
| Lỗ hổng đã được giảm thiểu bằng cách tắt feature và xác minh | Có thể có thời hạn trì hoãn patch | Cần theo dõi mitigation còn hiệu lực |
| Không có CVE nhưng publisher bị chiếm | Cần incident xử lý ngay | CVE scan có thể không phát hiện malicious release |

Không lấy bảng này làm SLA cố định cho mọi hệ thống. Tổ chức cần căn cứ **asset criticality, exploit evidence, exposure và business risk**.

### 8.10. Chỉ số và chu kỳ tái quét

Có thể đo **median/percentile time to remediate**, số artifacts chứa vulnerable versions, tỷ lệ components có owner, tuổi oldest unresolved critical advisory và thời gian từ merge patch đến production. Cần quét **lại các images đã triển khai** khi xuất hiện advisory mới, không chỉ quét những PR mới.

### 8.11. Package được vá nhưng sản phẩm vẫn vulnerable

Một dependency update có thể không thay:

- Transitive version do constraints khác giữ lại.
- Native OS library trong container base image.
- Một executable được copy riêng vào image.
- Một legacy service chưa triển khai.
- Cache artifact cũ ở region khác.

Để đóng một ticket, phải đối chiếu **artifact digest đã triển khai và SBOM/scan của artifact ấy** với affected version, rồi kiểm tra hành vi có liên quan theo scope.

### 8.12. SBOM cũng có tính nhạy cảm

SBOM chứa thông tin về technology stack và phiên bản; công bố rộng có thể làm lộ inventory hoặc cấu trúc hệ thống, tùy môi trường. Cần chính sách **quyền truy cập, lưu trữ, tính toàn vẹn và chia sẻ** phù hợp; đồng thời vẫn bảo đảm nhóm bảo mật có thể dùng SBOM để phản ứng khi có advisory.

## 9. Hash, chữ ký và kiểm tra tính toàn vẹn

### 9.1. Ba câu hỏi phân biệt

**Hash:** bytes tải về có bằng bytes được một digest tham chiếu không?

**Chữ ký:** một khóa/danh tính được trust có ký đúng message/digest này không?

**Đánh giá bảo mật:** source và hành vi của artifact có đáp ứng security policy trong mô hình đe dọa không?

Ba câu trả lời “có” có thể xuất hiện cùng nhau, nhưng **không suy tự động** từ câu này sang câu kia.

### 9.2. Hàm băm mật mã

Với một hàm băm:

\[
H:\{0,1\}^{*}\to\{0,1\}^{n},
\]

\(H(x)\) tạo ra \(n\) bit digest cho chuỗi bytes \(x\). Các thuộc tính thường cần gồm:

- **Preimage resistance:** khó tìm đầu vào khớp một digest cho trước.
- **Second-preimage resistance:** khó tìm một đầu vào khác với một đầu vào đã biết nhưng có digest trùng.
- **Collision resistance:** khó tìm bất kỳ hai đầu vào khác nhau cho cùng digest.

SHA-256 là lựa chọn thực tế phổ biến cho checksum artifact trong nhiều hệ hiện nay, nhưng **sự phù hợp cần xét policy và thuật toán ở thời điểm sử dụng**. Không dùng các hàm băm cũ có va chạm khả thi như MD5/SHA-1 để dựa vào collision resistance của artifact signing.

### 9.3. Digest của bytes khác digest của tên file

~~~text
Filename: package.tar.gz
Bytes: b0 b1 b2 ...
Digest: SHA256(bytes)
~~~

Đổi tên file mà giữ bytes không đổi thì SHA-256 của **file contents** không đổi; đổi một byte làm digest thường thay đổi hoàn toàn. Digest không gắn với **ý nghĩa** package nếu không có metadata kèm như package identity, version, signer và context.

### 9.4. Verification phải dùng giá trị kỳ vọng có nguồn tin cậy

Nếu attacker sửa `release.tar.gz` rồi sửa luôn `SHA256SUMS` đặt cạnh trên cùng server đã bị chiếm, một lệnh `sha256sum -c` vẫn có thể báo khớp. Nó chỉ xác minh **file khớp metadata được cung cấp**, không chứng minh metadata hợp pháp.

Kết hợp:

- Kênh metadata được ký bởi trust root phù hợp.
- Chữ ký số artifact/provenance.
- Verified registry/transparency log khi có.
- Policy xác minh publisher/source/workflow.

### 9.5. Chữ ký và chính sách xác thực

Đối với chữ ký \( \sigma \) của digest \(d\), consumer cần kiểm tra:

1. Chữ ký có đúng với \(d\) và thuật toán hợp lệ?
2. Public key/certificate/trust root có hợp lệ trong thời điểm/điều kiện cần?
3. Identity của signer có nằm trong **allowlist cho artifact này**?
4. Có khớp source repo/workflow/release channel theo policy?
5. Có bằng chứng revocation/key compromise hoặc provenance conflict?

**Cryptographically valid** không tương đương **authorized by business policy**.

### 9.6. Một checksum kiểm tra trước và sau download

Mô hình:

~~~text
Trusted manifest: sha256 = H.
Downloaded file: artifact.bin.
Compute SHA-256(file) = H'.
Accept byte integrity only if H' == H.
~~~

Nếu \(H'\ne H\), cần **từ chối artifact và điều tra**, không tiếp tục cài vì “chỉ khác một chút”. Nếu \(H'=H\), chỉ kết luận bytes khớp reference H theo giả định hash; chưa biết H có phải từ **nhà phát hành đáng tin** và code có an toàn không.

### 9.7. Digest pin và việc cập nhật có kế hoạch

Một thay đổi dependency hợp lệ sẽ có **digest mới**. Policy “pin digest” không có nghĩa chặn mọi update, mà yêu cầu **mỗi update có PR/review/metadata mới**:

~~~text
Trusted H1 → review update → verify source/build/tests → approve H2
→ deploy H2 → record H2 on production
~~~

Nếu production vẫn dùng H1 sau khi đã phê duyệt H2, update trên giấy **chưa hoàn thành**.

### 9.8. Hash chain và Merkle tree ở mức trực giác

Một **Merkle tree** dùng hashes của dữ liệu hoặc node con để tạo một root hash. Nó cho phép chứng minh một phần tử thuộc một **tập đã được cam kết bởi root** theo assumptions về hàm băm và proof.

~~~text
         Root = H(L || R)
           /          \
       L=H(a||b)     R=H(c||d)
        /    \        /    \
       a      b      c      d
~~~

Merkle proof giúp kiểm tra **inclusion** khi root được tin cậy, nhưng không tự chứng minh root do **đúng publisher** phát hành hoặc một package không độc hại. Transparency logs tận dụng các cấu trúc mật mã tương tự để tăng khả năng phát hiện thay đổi lịch sử, nhưng vẫn cần **monitoring, identity verification và trust policy**.

### 9.9. Ký có thể diễn ra ở nhiều tầng

Một pipeline có thể ký:

- Source commit.
- Build provenance/attestation.
- Artifact digest.
- SBOM.
- Release manifest.
- Container image.

Nếu các chữ ký không cùng chỉ tới **subject digest/version** hoặc signer identity không được policy chấp nhận, có nhiều chữ ký mà vẫn **không chứng minh được đường phát hành mong muốn**.

### 9.10. Kết luận từ cryptography

Cryptography cung cấp **primitive** để kiểm tra dữ liệu và danh tính. Bảo mật chuỗi cung ứng phải xây **protocol và chính sách dùng đúng primitive**, với chain of trust, quyền publish, cách xử lý khóa bị lộ, nguồn input được kiểm soát và vòng đời cập nhật. Không có thuật toán hash nào tự suy ra “package này tốt”.

## 10. Bảo vệ CI/CD và môi trường xây dựng

### 10.1. Build pipeline là một máy thực thi code có đặc quyền

Một hệ CI có thể:

- Checkout source và tải packages.
- Chạy compiler, script, test runner và code generator.
- Đọc artifact registry credentials.
- Tạo container image và push tới registry.
- Tạo/ký attestations.
- Triển khai lên staging/production.

Nếu build job có quyền lớn và chạy **code từ untrusted pull request**, kẻ tấn công có thể có cơ hội đọc secrets hoặc thay artifact tùy cấu hình. Do đó cần bảo vệ CI/CD như một **production system có quyền kiểm soát đường phát hành**.

### 10.2. Trusted vs untrusted input

Tình huống:

~~~text
Một pull request đến từ contributor bên ngoài.
PR sửa package manifest hoặc build script.
CI chạy script từ PR.
CI có token publish production.
~~~

Đây là **ranh giới không an toàn** nếu code chưa được tin cậy có thể sử dụng token. Cần chia job:

- Job kiểm thử mã không tin cậy trong sandbox **không có production secrets**.
- Job build/publish từ revision đã qua review/merge vào branch được bảo vệ.
- Job deploy có quyền được cấp hẹp theo môi trường, phê duyệt và policy.

Không giả định “PR chỉ thay tài liệu” là an toàn nếu pipeline vẫn thực thi code/hooks từ repository.

### 10.3. Principle of least privilege

Một job chỉ cần đọc repository không nên có token cho phép **write packages, sửa branch, deploy hoặc quản lý secrets**.

Ví dụ về tư duy phân quyền:

| Job | Quyền tối thiểu dự kiến |
| --- | --- |
| Lint/test PR | Đọc source, ghi test result tạm, không có production secrets |
| Build artifact | Đọc source, tải dependencies theo policy, ghi artifact staging |
| Publish package | Chỉ được publish tới đúng package/registry và release scope |
| Sign attestation | Quyền ký ràng buộc với workflow/revision được phép |
| Deploy staging | Triển khai staging từ digest đã xác minh |
| Deploy production | Triển khai digest đã duyệt, với environment approvals |

Quyền ở mức CI token, cloud role, Kubernetes service account, registry token và hệ điều hành đều phải xét. Thu hẹp một token nhưng job vẫn có admin cloud credentials ở biến môi trường **không đạt least privilege**.

### 10.4. Ephemeral builder và cách ly

Một builder dùng lại lâu dài có thể lưu:

- Credentials.
- Cache package độc hại.
- Modified compiler/toolchain.
- Các process chạy nền.
- File từ build trước.

**Ephemeral/isolated build environment** giúp giảm state contamination giữa các jobs. Tuy nhiên isolation còn tùy hypervisor, container runtime, network policy và cách lưu caches. Không được gọi một container là “sandbox hoàn toàn” khi nó được chạy privileged hoặc mount host credentials.

### 10.5. Cache vừa tăng tốc vừa có thể là trust boundary

Cache dependencies/compiler output có thể làm build nhanh hơn, nhưng cache key kém có thể cho code của nhánh không tin cậy ảnh hưởng build của branch phát hành.

Cần:

- Cache keys gắn với lockfile/toolchain/platform khi thích hợp.
- Tách namespace cache giữa untrusted PR và trusted release.
- Không cache credentials trong artifact/cache paths.
- Có cách kiểm tra/refresh/disable cache khi nghi compromise.
- Không dựa vào cache làm nguồn chứng thực artifact nếu chưa có verification.

### 10.6. Build permissions phải tách khỏi deploy permissions

Một pipeline an toàn có thể:

~~~mermaid
flowchart TD
    A["PR build (không có secrets)"] --> B["Review và merge"]
    B --> C["Trusted release build"]
    C --> D["Artifact + digest + provenance"]
    D --> E["Policy verify"]
    E --> F["Approve staging/canary"]
    F --> G["Promote cùng digest tới production"]
~~~

Nếu job PR có thể tự push image gắn tag production, toàn bộ đường kiểm chứng/phê duyệt sau merge **có thể bị bỏ qua**. Cần policy ở cả **registry, deployment environment và CI**.

### 10.7. Pin CI actions và plugins

Một workflow dùng external action theo tag mutable có thể chạy **code khác** khi tag bị đổi hoặc publisher bị chiếm. Các hệ CI hỗ trợ pin bằng **full immutable commit digest/SHA** có thể giúp khóa code version:

~~~yaml
# PSEUDOCODE: <VERIFIED_FULL_COMMIT_SHA> phải được thay bằng SHA đã xác minh.
steps:
  - uses: trusted-org/reviewed-action@<VERIFIED_FULL_COMMIT_SHA>
~~~

Đây **không phải workflow chạy trực tiếp**. Pin SHA giảm nguy cơ tag bị trỏ lại, nhưng SHA **không tự chứng minh** action an toàn và cần quy trình update/đánh giá hành vi của action. Với action version đang bị compromise đã pin, việc pin chỉ khiến bản độc hại **ổn định hơn**; phải nhận diện và thay bản an toàn.

### 10.8. OIDC/workload identity và release credentials

Để tránh lưu token dài hạn trong CI, một mô hình có thể dùng **OIDC identity** do CI cung cấp và exchange thành quyền ngắn hạn. Bên cấp quyền phải ràng buộc:

- Issuer chính xác.
- Audience mong đợi.
- Repository/owner/workflow/ref hoặc những claims thích hợp.
- Environment và approval phù hợp.
- Role/permission scope tối thiểu.

**“Có OIDC” không tự bảo đảm** vì rule `any workflow in org` có thể rộng quá mức. Cần bảo vệ configuration và kiểm tra token issued vào job nào.

### 10.9. Secrets phải có vòng đời

Secrets/keys dùng cho release cần:

1. Hạn chế quyền đọc và nơi xuất hiện.
2. Không ghi vào logs/artifact.
3. Rotations định kỳ hoặc khi có dấu hiệu lộ.
4. Phương án revoke/quarantine.
5. Audit ai đã dùng lúc nào.
6. Ưu tiên short-lived identities thay static keys khi khả thi.

Nếu một release signing key bị lộ, một chữ ký mới “hợp lệ về mật mã” có thể được tạo bởi người không có quyền. Trust policy phải có **incident/revocation response**, không chỉ một bước verify signature.

### 10.10. Build không nên truy cập mạng tùy ý nếu không cần

**Hermetic build** hướng tới kiểm soát rõ các đầu vào của build, hạn chế ảnh hưởng từ network/time/environment không khai báo. Có thể dùng repository mirror/pinned artifacts, sandboxing và network policy.

Nhưng không phải mọi language ecosystem hoặc workflow đều hỗ trợ hermetic build hoàn toàn; cần ghi rõ **điểm nào vẫn fetch network resources** như codegen, package lifecycle scripts, private artifact servers hoặc base images.

### 10.11. Build log và chứng cứ audit

Một build record hữu ích:

~~~text
source commit: <sha>
workflow revision: <sha>
builder identity: <issuer/subject>
toolchain: <version + digest>
dependency lock digest: <sha256>
artifact digest: <sha256>
SBOM digest: <sha256>
test/scan result references: <ids>
release approval: <record>
~~~

Các trường là template. Không ghi **secrets** vào log. Log một mình có thể bị sửa bởi cùng tài khoản bị compromise; muốn dùng làm chứng cứ cần **integrity, access control và retention** tương xứng.

### 10.12. Quyền ngoại lệ phải được kiểm soát

Trong một sự cố khẩn cấp có thể cần “break glass” để sửa và triển khai nhanh. Cần:

- Người có quyền phê duyệt rõ.
- Lý do, phạm vi và thời gian ngoại lệ.
- Bằng chứng tối thiểu không thể bỏ qua như artifact digest.
- Audit/truy vết sau sự cố.
- Tự thu hồi quyền khi kết thúc.

Nếu ngoại lệ được dùng hàng tuần mà không kiểm chứng, nó đã trở thành **đường phát hành thường xuyên không được bảo vệ**.

## 11. SLSA, in-toto, Sigstore và TUF: giải quyết phần nào?

### 11.1. Không có một tiêu chuẩn duy nhất bao toàn bộ

Một số dự án/khuôn khổ nổi bật thường được nhắc trong supply-chain security:

- **SLSA (Supply-chain Levels for Software Artifacts):** khuôn khổ tăng mức bảo đảm về build/source supply chain với yêu cầu cụ thể theo phiên bản.
- **in-toto:** framework cho việc mô tả, thu thập và xác minh những bước trong software supply chain bằng metadata/attestations.
- **Sigstore:** hệ sinh thái phục vụ signing/verification, danh tính gắn với chữ ký và transparency theo mô hình công cụ cụ thể.
- **TUF (The Update Framework):** framework bảo vệ hệ phân phối **software updates** qua metadata được ký, phân vai trò và các biện pháp chống một số tấn công cập nhật như rollback/freeze.

Các công cụ có thể **bổ sung nhau**, không thay thế nhau toàn phần; cần xác minh phiên bản tiêu chuẩn và workflow thực tế trước khi triển khai.

### 11.2. SLSA là mức bảo đảm của đường build, không phải “package vô lỗ hổng”

SLSA giúp đội ngũ đặt câu hỏi về:

- Build process có được định nghĩa và theo dõi không?
- Provenance có được tạo bởi builder đủ đáng tin không?
- Có biện pháp chống sửa artifact/sửa provenance không?
- Ai có thể ảnh hưởng tới workflow và build inputs?

Một artifact đáp ứng một mức SLSA theo tiêu chuẩn/version được xác nhận vẫn **có thể có bug bảo mật trong source**. Không nên dùng compliance badge thay cho **dependency inventory, vulnerability remediation hoặc code review**.

### 11.3. in-toto link metadata

Ý tưởng khái quát:

~~~text
Step "review source" → bằng chứng source digest
Step "build"         → bằng chứng input digest và output digest
Step "test"          → bằng chứng artifact đã test
Step "publish"       → bằng chứng artifact đã publish
~~~

Một policy có thể đòi những bước đã chỉ định, với identity phù hợp và sự nối khớp của artifact bytes giữa các bước. Các link/attestations phải được **xác minh**, không chỉ được tạo. Người kiểm chứng cần hiểu **threat model của các functionaries và trust roots**.

### 11.4. Sigstore và danh tính khóa ngắn hạn

Trong một mô hình dùng Sigstore, người ký có thể sử dụng identity theo một issuer/OIDC flow và certificate ngắn hạn, kết hợp bằng chứng về chữ ký và transparency log theo hệ thống cụ thể. Người tiêu dùng cần xác minh:

- Subject/digest.
- Chữ ký và certificate chain.
- Identity và OIDC issuer có đúng policy không.
- Thời điểm ký/validity và những bằng chứng transparency cần thiết.
- Context như repository/workflow/branch có được cho phép không.

**Verification không dừng ở chữ ký trả true**. Không nên cho phép “bất kỳ ai có một tài khoản hợp lệ” ký artifact production.

### 11.5. Transparency log có thể giúp gì?

Một log minh bạch có thể cho phép bên quan sát phát hiện những sự kiện signing/publication bất thường và giúp kiểm tra một record đã được ghi trong lịch sử theo cơ chế append-only/inclusion proofs.

Tuy nhiên:

- Cần có **monitoring/auditing** để phát hiện bản ghi bất thường.
- Không phải sự kiện được ghi log **tự là hợp lệ hoặc an toàn**.
- Log có thể ghi một artifact đã bị ký bởi identity **bị chiếm**.
- Một inclusion proof cần kiểm tra **root/checkpoint và trust model** tương ứng.

### 11.6. TUF và phân quyền metadata cập nhật

TUF dùng các vai trò metadata được ký và cơ chế làm mới/kiểm tra để giúp consumer xác thực phần mềm được phát hành qua update channel. Trực giác:

~~~mermaid
flowchart TD
    R["Root trust metadata"] --> T["Targets: artifact/version/digest"]
    R --> S["Snapshot: metadata set/version"]
    R --> X["Timestamp: freshness"]
    T --> D["Downloaded artifact digest"]
    S --> T
    X --> S
~~~

Sơ đồ minh họa quan hệ vai trò và metadata, **không thay thế định nghĩa đầy đủ của TUF**. Các vai trò/thresholds/expiration/version counters giúp hạn chế một số kiểu compromise/freeze/rollback, nhưng cấu hình trust root, key management và update clients phải đúng.

### 11.7. Rollback/freeze attacks ở kênh cập nhật

Nếu một update client chỉ kiểm tra rằng “artifact được ký bởi key từng hợp lệ”, nó có thể bị đưa **bản cũ vẫn có chữ ký hợp lệ** chứa lỗ hổng đã vá. Hệ thống update an toàn cần xét **freshness, expiry, monotonic version metadata và authorized release channels**, không chỉ signature.

Một số hệ có mục tiêu cho phép rollback có kiểm soát trong incident; điều này khác việc **chấp nhận rollback âm thầm do attacker**. Phải có policy rõ cho ngoại lệ rollback.

### 11.8. Ghép các lớp

Một kịch bản:

~~~text
Source đã review
     ↓
Builder phát hành provenance/SLSA-style attestation
     ↓
Artifact digest + signing/verification bằng Sigstore hoặc PKI phù hợp
     ↓
Registry/update metadata có TUF hoặc cơ chế phân phối được ký
     ↓
Consumer verify policy + SBOM/SCA + release approval
     ↓
Production deploy immutable digest
~~~

Đây là **tập các lớp có thể dùng**, không phải danh sách phải triển khai hết để một ứng dụng nhỏ được coi là an toàn. Chọn theo **rủi ro, ngân sách, năng lực vận hành và các điều kiện đối tác**.

### 11.9. Tên khuôn khổ không thay việc kiểm chứng thực tế

Một tài liệu nội bộ nói “pipeline compliant with SLSA” cần kèm **version, phạm vi, builder, bằng chứng được cấp, verifier và policy**. Một dashboard ghi “Sigstore verified” phải cho biết **verified identity nào**. Một chương trình ghi “TUF enabled” phải kiểm tra **client có thực sự từ chối metadata lỗi/stale không**.

### 11.10. Khóa ký bị lộ và recovery

Nếu signer/trust root bị nghi lộ:

1. Dừng chấp nhận những phát hành mới từ danh tính bị nghi theo chính sách.
2. Xác định thời gian và phạm vi có thể bị ảnh hưởng.
3. Thu hồi/rotate khóa hoặc identity credentials.
4. Xác minh lại những releases đã phát hành trong thời gian nghi vấn.
5. Phân phối trust metadata/recovery theo cơ chế an toàn, có kế hoạch cho clients offline.

**Chữ ký đã phát hành** có thể cần được đánh giá lại trong incident; không thể chỉ đổi key mới rồi khẳng định mọi artifact cũ đều an toàn.

## 12. Container image, hệ điều hành và môi trường triển khai

### 12.1. Container image là một artifact phức hợp

Một image có thể gồm:

- Application binary/source.
- Language runtime.
- OS packages/native libraries.
- Build-generated assets.
- CA certificates/config.
- Tools được copy từ builder stage.

Một dependency advisory có thể nằm ở **base image hoặc libc/OpenSSL** dù `package.json`/Python requirements không đổi. Cần kiểm tra **language-level + OS-level** trong SBOM/scan.

### 12.2. Tag và digest

Mô hình:

~~~dockerfile
# PSEUDOCODE: <sha256-...> là digest giả định cần lấy từ nguồn đáng tin.
FROM registry.example.invalid/base/runtime@sha256:<sha256-...>

WORKDIR /app
COPY app/ /app/
CMD ["python", "main.py"]
~~~

Đây **không phải Dockerfile chạy trực tiếp** vì digest là placeholder và image không tồn tại. Mục đích: minh họa `FROM` tham chiếu **content digest** thay vì chỉ tag mutable. Khi nâng base image phải đổi digest qua review có kiểm soát; pin digest mà **không bao giờ cập nhật** vẫn có thể tích tụ vulnerabilities.

### 12.3. Multi-stage build

Một build có thể dùng một stage chứa compiler và toolchain, rồi copy sản phẩm sang runtime stage tối giản. Điều này có thể giảm:

- Các compiler/dev utilities trong image production.
- Kích thước và một phần attack surface.
- Một số dependency runtime không cần thiết.

Nhưng build stage vẫn là **một phần supply chain có quyền tạo artifact**. Một compiler hay build tool bị compromise có thể đưa mã độc vào binary rồi copy sang final stage. Không xem “final image không chứa gcc” là bằng chứng builder đã đáng tin.

### 12.4. Distroless/minimal images có đánh đổi

Minimal image có thể giảm packages và quyền tấn công, nhưng cũng:

- Khó debug khi không có shell/tools.
- Cần strategy quan sát/logging khác.
- Vẫn cần updates cho runtime và native libraries.
- Phụ thuộc trust của base publisher và image distribution.

“Ít package” là một tín hiệu tốt cho giảm surface, **không phải phép đo toàn bộ rủi ro**.

### 12.5. Runtime admission control

Một deployment policy có thể yêu cầu:

1. Image được tham chiếu bằng digest.
2. Digest có provenance attestation hợp lệ.
3. Publisher/builder identity nằm trong allowlist.
4. Source revision đến từ branch/repository được bảo vệ.
5. Scan/policy đáp ứng ngưỡng.
6. Deploy được phê duyệt và ghi nhận môi trường đích.

Nếu image không đạt, policy có thể **chặn/quarantine** trước khi chạy. Nhưng admission checks không tự thay **runtime security controls** như network segmentation, process privilege reduction, secret isolation và monitoring hành vi.

### 12.6. Build once, promote many

Thay vì rebuild cùng commit cho staging và production, có thể:

~~~text
Build source revision S
    ↓ artifact digest H
Test H ở staging
    ↓ approve H
Deploy chính H tới production
~~~

Nhờ đó **bytes được kiểm thử** khớp bytes deploy theo digest. Tuy nhiên các yếu tố ngoài image như **environment variables, DB schema, service config, secrets hoặc remote APIs** vẫn có thể làm hành vi khác nhau giữa staging và production.

### 12.7. Image scanning có độ phủ giới hạn

Một scanner có thể bỏ sót:

- Binary/asset không có package metadata chuẩn.
- Code tải động từ network.
- Dependencies nhúng tĩnh.
- Một số runtime JIT/plugin.
- Vulnerabilities chưa có advisory.

Ngược lại, scanner cũng có thể báo false positives do package identification hoặc version backport. Cần **đối chiếu package version, distro security advisories và artifact thực** thay vì chỉ đếm số findings.

### 12.8. Một image nhiều kiến trúc

Một tag/digest image có thể liên quan **manifest/index và các platform-specific images**; cần hiểu digest đang pin **index hay child image** theo OCI/image runtime. Hai node ARM64/x86_64 có thể kéo **different platform images** từ cùng multi-platform index.

Supply-chain verification cần xét **cấp artifact/digest mà policy bảo vệ**, không giả định một tag duy nhất luôn có đúng một filesystem image trên mọi kiến trúc.

### 12.9. Infrastructure-as-code và CI scripts cũng là dependencies

Terraform modules, Helm charts, Kubernetes manifests, Dockerfile build stages và workflow actions có thể thay môi trường/chuyển hướng traffic/đọc secrets. Chúng cần:

- Source/version pin và review.
- Policy checks.
- Quyền triển khai hạn chế.
- Audit sự thay đổi.
- Thử nghiệm backward compatibility.

Đừng chỉ bảo vệ application packages rồi để **chung một CI token admin** tải plugin không kiểm soát ở bước deploy.

### 12.10. Runtime inventory

Một pipeline có thể build image H2 thành công, nhưng production vẫn chạy H1 ở một region do rollout dở dang. Cần inventory thực tế:

~~~text
Region A → service-order@sha256:H2
Region B → service-order@sha256:H2
Region C → service-order@sha256:H1  <-- chưa được cập nhật
~~~

Muốn kết luận vulnerability đã được khắc phục, phải chứng minh **mọi target deployments phù hợp đã dùng artifact không bị ảnh hưởng**, không chỉ một commit trên Git đã merge.

## 13. Tái lập bản dựng và xác minh độc lập

### 13.1. “Có thể build lại” có nhiều mức ý nghĩa

Một dự án có thể nói “reproducible” nhưng thực chất chỉ là:

- **Buildable:** source có thể compile một lần.
- **Repeatable workflow:** CI chạy các bước giống nhau nhiều lần.
- **Deterministic dependency resolution:** cùng lockfile chọn cùng versions/sources theo contract.
- **Reproducible build:** các builder độc lập với input được xác định và môi trường được kiểm soát tạo **cùng output bytes** theo phạm vi kiểm tra.

Các mức này không đồng nhất. Hai bản build đều chạy test thành công nhưng có digest khác có thể do timestamp, toolchain, nondeterminism hoặc bị can thiệp; cần tìm nguyên nhân, không tự coi đó là tấn công.

### 13.2. Bản dựng là một hàm của nhiều đầu vào

Mô hình:

\[
\mathrm{Artifact}=F(
\mathrm{source},
\mathrm{deps},
\mathrm{toolchain},
\mathrm{config},
\mathrm{environment},
\mathrm{entropy}
).
\]

Muốn build reproducible, cần kiểm soát hoặc loại bỏ những nguồn không xác định như:

- Timestamp/filename order.
- Random seeds nếu ảnh hưởng output.
- Locale/timezone.
- Absolute paths.
- Tải data bên ngoài không pin.
- File ownership/permissions.
- Toolchain và cross-compiler version.

**Lockfile chỉ giải quyết một nhóm đầu vào**, không toàn bộ.

### 13.3. Independent rebuild hỗ trợ phát hiện compromise

Giả sử release chính thức có digest H. Hai bên độc lập, từ **source revision và materials đã xác minh**, build lại và thu digest:

~~~text
Official artifact: SHA256 = H
Rebuilder A:      SHA256 = H
Rebuilder B:      SHA256 = H
~~~

Kết quả tương thích giúp tăng niềm tin rằng artifact không chứa thay đổi chỉ xuất hiện trong một builder, với giả định builders thực sự **độc lập và input đã được tin cậy**. Nhưng nếu source chứa mã độc hoặc cả hai builders dùng cùng compiler bị backdoor, reproducing H vẫn **không chứng minh code an toàn**.

### 13.4. Mismatch phải được phân tích

Nếu SHA-256 khác:

1. Xác minh đang so **cùng loại artifact và cùng platform**.
2. Kiểm tra source revision, dependencies và toolchain.
3. Kiểm tra metadata timestamps, file ordering và compression.
4. So binary/package nội dung theo công cụ phù hợp.
5. Xem CI attestation, logs, secrets, cache và steps.
6. Tạm giữ phát hành nếu không thể giải thích sai khác trong phạm vi chính sách.

Mismatch là tín hiệu **không thể xác nhận tái lập**, chưa tự là bằng chứng đã bị khai thác.

### 13.5. Một package archive có thể khác Git repository

Một package được publish có thể gồm file sinh ra từ codegen, minified JavaScript, native binary hoặc assets không tồn tại trực tiếp trong Git tree. Do vậy:

~~~text
Repository@commit S
        ↓ documented build
Package archive digest H
~~~

Không thể chỉ so tên repository hoặc source tag với archive rồi bảo đảm tương đương. Cần **provenance từ source revision đến artifact bytes**, và khi quan trọng có **rebuild/inspection**.

### 13.6. Source map không phải bằng chứng nguồn gốc

Source map có thể giúp debug/báo cáo rằng một bundle được sinh từ file nào, nhưng source maps cũng có thể **bị tạo/sửa cùng bundle**. Một source map không ký, nằm cạnh một bundle bị can thiệp, không tự chứng minh bundle được build từ code đã review.

### 13.7. Reproducible không đồng nghĩa hermetic

Một build tình cờ tạo cùng bytes trong hai lần chạy có thể vẫn **fetch dữ liệu network không được pin**. Ngược lại, một hermetic build có đầu vào được giới hạn rõ có thể còn không deterministic do timestamps hoặc nondeterministic parallel compilation.

**Hermeticity** nhấn vào khả năng kiểm soát/đóng kín input. **Reproducibility** nhấn vào output trùng nhau theo phạm vi. Hai mục tiêu bổ sung nhau.

### 13.8. Code review phải đi cùng artifact review

Một pull request có thể thay source hợp lệ nhưng một step packaging thêm một binary ngoài. Quy trình phát hành đáng tin có:

- Source review và protected merge.
- Dependency resolution/lockfile review.
- Toolchain identity.
- CI provenance và artifact digest.
- Test results gắn với digest.
- Artifact promotion bằng cùng digest.

Không chỉ hỏi “commit đã được approve chưa” mà còn hỏi **“production đang chạy artifact nào, có gắn với commit ấy không?”**

### 13.9. Cấp độ kiểm tra phù hợp rủi ro

Không phải mọi small project đều cần independent rebuild bởi ba tổ chức. Có thể bắt đầu với:

1. Source revision/lockfile cố định.
2. CI environment và toolchain version rõ.
3. Build logs/artifact digest được lưu.
4. SBOM và scan.
5. Provenance signed/attested ở mức phù hợp.
6. Independent rebuild cho artifacts có yêu cầu tin cậy cao.

Thứ tự này mang tính **định hướng**, không phải một tiêu chuẩn bắt buộc. Điều kiện quan trọng là **mỗi lớp kiểm soát giải quyết một rủi ro được xác định**.

## 14. Khi package hoặc kênh phát hành bị nghi xâm nhập

### 14.1. Incident supply chain khác một update lỗi bình thường

**Regression bình thường:** package mới có bug gây lỗi API/performance nhưng nguồn phát hành vẫn đáng tin.

**Compromise có thể xảy ra:** nhà phát hành, pipeline, package registry, signer hoặc build input có dấu hiệu bị điều khiển không hợp lệ. Khi đó vấn đề không chỉ là “hạ version”:

- Artifact nào đã được tải/chạy?
- Credentials hoặc source có thể đã bị truy cập?
- Build output có bị sửa?
- Những releases khác do cùng identity tạo có bị ảnh hưởng?
- Rollback target có thật sự **known-good** và còn đáng tin?

Không nên tự kết luận một package bị tấn công chỉ vì thay đổi bất thường; cần **thu thập bằng chứng và phân loại theo incident process**.

### 14.2. Trình tự phản ứng ban đầu

1. **Tạm dừng auto-merge/auto-deploy** những artifact nghi vấn.
2. Xác định **package identity, source, version và digests** được cảnh báo.
3. Tìm những deployments/CI builds/dev environments đã tải phiên bản ấy.
4. Giữ bằng chứng logs, provenance, SBOM, registry metadata và artifact, theo chính sách bảo mật.
5. Cô lập/quarantine các bản dựng và credentials có thể bị ảnh hưởng.
6. Xác minh thông tin từ kênh maintainer/registry/CERT đáng tin, không theo link lạ trong thông báo giả mạo.
7. Đánh giá attack surface, quyền process và những kết nối/secret có thể đã bị lộ.
8. Chọn **known-good digest** hoặc biện pháp thay thế/disable feature.
9. Rebuild/deploy từ môi trường sạch, theo artifact verification.
10. Theo dõi và reconcile các kết quả nghiệp vụ có thể bị ảnh hưởng.

Trình tự thực tế cần tùy mục tiêu containment và yêu cầu giữ bằng chứng. Đừng xóa sạch logs/artifacts trước khi điều tra nếu cần bảo toàn chứng cứ theo chính sách tổ chức.

### 14.3. Không luôn chỉ cần rollback dependency

Giả sử một package bị compromise và code cài đặt của nó **có khả năng đọc token ở CI**. Rollback package code không **tự thu hồi các tokens đã bị lộ**. Có thể phải:

- Revoke/rotate credentials.
- Kiểm tra registry/cloud audit logs.
- Xác minh artifact đã phát hành trong cửa sổ nghi vấn.
- Tách/khởi tạo lại runners hoặc builders bị ảnh hưởng.
- Quét/kiểm tra downstream systems.
- Thông báo theo nghĩa vụ pháp lý/hợp đồng nếu cần.

Đây là lý do CI least privilege và short-lived credentials giảm **blast radius**, không chỉ giảm xác suất bị xâm nhập ban đầu.

### 14.4. Xác định phạm vi bằng đồ thị phụ thuộc

Nếu vulnerable package X là transitive dependency của A, D và E:

~~~text
Service P → A → X
Service Q → D → X
Service R → E → X
Service S → Z
~~~

Các candidates ảnh hưởng gồm P, Q, R; S có thể không nằm trong đường phụ thuộc X theo graph đã biết. Nhưng vẫn cần xác minh **artifact thực, version và phạm vi chạy**, vì:

- Có thể chỉ build-time.
- Có thể có binary vendored không có metadata.
- Có thể một image cũ đã deploy.
- Có thể một service runtime tải X động.

Đồ thị inventory là **điểm bắt đầu cho impact analysis**, không phải bằng chứng kết luận cuối.

### 14.5. Trusted sources trong một incident có thể bị mâu thuẫn

Một maintainer account bị chiếm có thể đăng “bản này an toàn” ngay trên tài khoản ấy. Vì vậy cần tham khảo **nhiều kênh độc lập có thể xác minh**, ví dụ security advisory từ registry, tổ chức dự án, incident team, upstream source được bảo vệ và metadata đáng tin.

Không có kênh nào tự an toàn tuyệt đối; mục tiêu là **giảm phụ thuộc một điểm tin cậy bị compromise**.

### 14.6. Known-good version và known-good digest

“Hạ xuống bản 1.5” không đủ nếu registry cho phép **thay bytes sau publish**, mirror sai hoặc package cùng version được build lại. Cần gắn quyết định recovery với **artifact bytes/verified digest và nguồn chứng cứ**, rồi kiểm tra checksum/signature trước khi triển khai.

Nếu bản cũ có vulnerability khác, phải đánh giá **rủi ro lựa chọn giữa hai trạng thái**, không mặc định bản cũ vô hại.

### 14.7. Khôi phục chuỗi ký phát hành

Nếu có nghi vấn signing identity bị compromise:

~~~text
Stop accepting compromised publisher
    ↓
Revoke/rotate credentials/trust material
    ↓
Audit historical signatures/releases
    ↓
Build lại từ trusted source + clean builder
    ↓
Attest/sign bằng identity đã khôi phục
    ↓
Verifier policy chấp nhận trust chain mới
~~~

Phải cân nhắc **clients offline** hoặc hệ thống chưa cập nhật trust root: một key rotation vội có thể khiến client không nhận được bản sửa. Cần recovery plan của **kênh update**, không chỉ script tạo khóa mới.

### 14.8. Điều tra sau sự cố

Một báo cáo tốt trả lời:

- Đường ingress nào đã bị lạm dụng?
- Những artifact digests nào bị ảnh hưởng?
- Ai/quy trình nào có thể publish dưới danh tính bị compromise?
- Các hệ đã cài artifact vào thời điểm nào?
- Có bằng chứng actual execution/exfiltration hay chỉ potential exposure?
- Credentials nào đã được revoke/rotated?
- Các bản release đã xác minh lại ra sao?
- Có test/policy nào sẽ ngăn hoặc phát hiện sớm lần sau?

Không dùng một CVE ID hay một số severity score như lời giải thích cho **toàn bộ đường compromise**.

### 14.9. Phòng tránh incident bằng giảm đặc quyền

Không thể loại bỏ mọi bug nhà cung cấp, nhưng có thể giảm tác động:

- Builder không có quyền production deploy.
- Untrusted PR không có secrets.
- Package install hooks chạy trong môi trường cô lập.
- Artifact publish identity chỉ cấp cho workflow được phê duyệt.
- Runtime service không có quyền đọc cloud admin credentials.
- Update triển khai từng bước, có observability.
- Registries/metadata cần integrity/provenance verification.

Điểm chung: **mỗi thành phần chỉ được quyền tối thiểu cần thiết**, nên khi một mắt xích bị compromise, đường lan sang những tài sản khác hẹp hơn.

### 14.10. Tốc độ phản ứng cần đi cùng bằng chứng

Trong một incident, tắt hệ thống ngay có thể giảm exposure nhưng ảnh hưởng khả dụng; chờ xác minh mọi chi tiết có thể để code độc hại tiếp tục chạy. Quyết định containment nên dựa vào **mức nghiêm trọng, hệ thống phơi lộ, dữ liệu nhạy cảm, quyền thực thi và bằng chứng**, với owner phê duyệt. Không có công thức “ngừng tất cả ngay” phù hợp mọi trường hợp.

## 15. Chi phí bảo vệ, độ trễ cập nhật và quản lý rủi ro

### 15.1. Không có biện pháp bảo mật nào không có chi phí

Các cơ chế có thể thêm:

- **Thời gian build:** scan, verify signatures, provenance generation, reproducible checks.
- **Độ trễ cập nhật:** review/approval khi thay artifact digest.
- **Chi phí vận hành:** registry mirror, ký và xoay khóa, maintain SBOM, incident response.
- **Rủi ro lỗi từ policy:** chặn nhầm release hợp lệ, CI không tiếp cận được signer khi sự cố mạng.
- **Chi phí tương thích:** sửa API, migration schema, cập nhật toolchain.
- **Chi phí không cập nhật:** tồn tại lỗ hổng, EOL, mất khả năng build hoặc dùng thư viện lỗi thời.

Mục tiêu là **tối thiểu hóa rủi ro tổng thể trong một ngân sách**, không tối thiểu hóa riêng số phút build hoặc số findings.

### 15.2. Một mô hình rủi ro minh họa

Đặt:

\[
R=P(\mathrm{incident})\times
E(\mathrm{impact}\mid\mathrm{incident}).
\]

Đây là mô hình **expected loss** trừu tượng, không thể dễ dàng đo chính xác trong nhiều hệ thống. Ta có thể dùng nó để suy luận: giảm **xác suất xảy ra** bằng source verification/least privilege; giảm **tác động** bằng canary, blast-radius reduction, credential scoping, backup và rollback.

Nhưng phép nhân không được biến thành một “điểm rủi ro chuẩn” nếu thiếu dữ liệu về xác suất, tương quan, incident scope và chi phí. Không lấy CVSS 9.8 nhân với một con số tùy tiện rồi coi đó là xác suất bị khai thác.

### 15.3. Xác suất và tác động thường không độc lập

Ví dụ package chỉ dùng trong test có thể ít phơi lộ với input production, nhưng nếu test chạy trong CI có **cloud admin secrets**, hậu quả một lần thực thi không tin cậy có thể rất lớn.

Do đó phải xét cả **exposure và privilege**: một dependency ở vị trí sâu trong build chain với đặc quyền cao có thể có blast radius khác một parser chỉ xử lý dữ liệu public trong sandbox.

### 15.4. Cost of delay khi trì hoãn patch

Giả sử một service đã biết có vulnerable library. Từ khi advisory công bố tới khi artifact mới **thực sự chạy trên production**, có:

~~~text
Detect  →  Triage  →  Build/Test  →  Approval  →  Deploy
  1d          2d          3d            1d         1d
~~~

Với mô hình bước nối tiếp không chồng lấp, tổng độ trễ:

\[
T=1+2+3+1+1=8\ \mathrm{ngày}.
\]

Nếu có exploit đang hoạt động trong khi service exposed, **8 ngày** có thể là thời gian rủi ro đáng kể. Nhưng không thể kết luận chỉ dựa vào T: còn cần vulnerable code path có thực sự được dùng và các mitigations.

### 15.5. Thời gian phát hành đã xong khác thời gian triển khai

Một bản vá có thể:

~~~text
Ngày 1: code patch merged.
Ngày 2: CI build artifact H2.
Ngày 3: staging test passed.
Ngày 4: Region A/B deployed H2.
Ngày 7: Region C still H1 → hoàn tất triển khai ngày 7.
~~~

Nếu ticket đóng ngày 2, tổ chức có thể **đánh giá sai exposure thực tế** ở Region C. Cần inventory theo **artifact digests thực chạy**, không theo trạng thái PR.

### 15.6. Chi phí đồ thị phụ thuộc

Giả sử ứng dụng có các mức phụ thuộc, mỗi gói thêm trung bình \(b\) thành phần mới tới độ sâu \(d\) trong mô hình cây không có tái sử dụng:

\[
N\approx1+b+b^2+\ldots+b^d
=\frac{b^{d+1}-1}{b-1}
\quad (b\ne1).
\]

Với \(b=3, d=3\), có tối đa theo mô hình:

\[
N=1+3+9+27=40.
\]

**Đây là mô hình cây**, không phải dự đoán thực: graph thực có nhiều shared dependencies, nhiều phiên bản, optional/platform dependencies, pruning và deduplication. Nhưng nó cho thấy vì sao **một dependency nhỏ** có thể kéo thêm nhiều thành phần phải giám sát.

### 15.7. Giảm số phụ thuộc là một lựa chọn thiết kế

Đôi khi có thể thay một dependency lớn bằng thư viện chuẩn, một helper ngắn được kiểm thử, API platform ổn định hoặc ít features hơn.

Nhưng tự viết cryptography/parser phức tạp thay cho thư viện được duy trì kỹ **có thể tăng rủi ro hơn**. Không dùng “ít dependencies” như mục tiêu tuyệt đối: cần đánh giá **độ phức tạp tự bảo trì, quality và security expertise**.

### 15.8. Đặt tiêu chí chấp nhận component

Một chính sách có thể yêu cầu cho thư viện mới:

1. Business justification và owner.
2. Namespace/source xác thực.
3. License phù hợp.
4. Không có known critical findings vượt ngưỡng trừ ngoại lệ được duyệt.
5. Lockfile/digest và dependency diff.
6. Kiểm tra install/build hooks, privileges và data exposure.
7. Tests phù hợp.
8. Kế hoạch update/EOL.

Với build tool có quyền publish, có thể đòi **mức provenance/CI review mạnh hơn** so với một thư viện hiển thị icon trong sandbox. Policy nên **tương xứng threat model**, không chỉ cùng một checklist vô hạn cho mọi thành phần.

### 15.9. Đo hiệu quả thay vì đếm công cụ

Một tổ chức có ba scanners nhưng không sửa findings có thể kém an toàn hơn tổ chức có một scanner, owner rõ và patch cycle ngắn. Các chỉ số đáng xem:

- Phần trăm deployed artifacts có SBOM đầy đủ theo scope.
- Phần trăm production artifacts được pin digest và verify provenance.
- Số days-to-remediate theo severity/exploitability.
- Tỷ lệ dependency update PR bị rollback do regression.
- Thời gian mất từ publisher compromise alert đến quarantine.
- Số release thực hiện từ **untrusted build context**.
- Số critical components hết hỗ trợ mà chưa có kế hoạch thay thế.

Các số liệu cần được diễn giải cùng **kích thước hệ thống, rủi ro và quality of evidence**, không dùng làm mục tiêu dễ bị thao túng.

### 15.10. Tối ưu an toàn đi cùng khả dụng

Nếu registry bên ngoài downtime, build có thể thất bại dù source không đổi. Artifact mirror/cache có thể giúp availability, nhưng phải **xác thực cache content và policy**. Nếu signing service tạm lỗi, có thể dừng release để giữ integrity, hoặc dùng quy trình break-glass có kiểm soát; lựa chọn phụ thuộc **loại sản phẩm và mức độ nhạy cảm**.

Một pipeline “chạy được mọi lúc bằng cách bỏ verify khi lỗi” có thể đạt availability bề mặt cao nhưng hạ thấp **ranh giới tin cậy** vào đúng thời điểm dễ bị tấn công.

### 15.11. Release velocity và source-of-truth

Để cập nhật nhanh mà vẫn kiểm soát:

- Tự động hóa **tạo PR và scan**, không tự động chấp nhận mọi artifact.
- Giữ **dependency lock + digest** làm source-of-truth cho build cụ thể.
- Yêu cầu **truy vết source/workflow/identity** trước promotion.
- Tự động hóa canary metrics và điều kiện rollback.
- Cho phép ngoại lệ có owner, lý do, expiry và audit.

Tự động hóa đúng giúp giảm **thời gian thao tác lặp lại** mà không bỏ quyền phê duyệt và bằng chứng cần thiết.

### 15.12. Mục tiêu cuối: có thể trả lời “cái gì đang chạy?”

Trong vòng vài phút sau khi có advisory, đội kỹ thuật nên có khả năng trả lời (theo phạm vi):

> “Hiện có những service/artifact nào đang chứa phiên bản bị ảnh hưởng, đến từ nguồn nào, được build bởi workflow nào, chạy ở đâu, mức exposure ra sao và ai chịu trách nhiệm cập nhật?”

Nếu câu trả lời cần dò từng Dockerfile thủ công và không có inventory production, sự cố supply-chain có thể bị kéo dài **dù đội đã biết tên thư viện**.

## 16. Thực hành an toàn: checksum và đồ thị phụ thuộc bằng Python

### 16.1. Nguyên tắc thực hành

Các đoạn mã dưới đây **không tải package, không liên lạc registry hoặc thực thi code từ Internet**. Chúng chỉ dùng Python standard library để quan sát SHA-256 và graph reachability. Khi tự chạy, chỉ làm trên file thử nghiệm có quyền sở hữu; nhiệm vụ biên soạn bài không chạy các chương trình này.

Chúng **không thay thế chữ ký/provenance verification** của release thực và không được dùng để kết luận package an toàn nếu expected digest không đến từ nguồn tin cậy.

### 16.2. SHA-256 của bytes

~~~python
import hashlib

message = b"abc"
digest = hashlib.sha256(message).hexdigest()
assert digest == (
    "ba7816bf8f01cfea414140de5dae2223"
    "b00361a396177a9cb410ff61f20015ad"
)
~~~

Đây là một **test vector SHA-256 của bytes `b"abc"`**. Nó minh họa tính quyết định của hàm băm; nó **không xác nhận publisher** hoặc tính an toàn của package.

### 16.3. Tính hash của file theo luồng

~~~python
from pathlib import Path
import hashlib
import hmac


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify_sha256(path: Path, expected_hex: str) -> bool:
    if len(expected_hex) != 64:
        raise ValueError("Expected SHA-256 phải có 64 hex characters")
    try:
        expected_bytes = bytes.fromhex(expected_hex)
    except ValueError as exc:
        raise ValueError("Expected SHA-256 không hợp lệ") from exc

    actual_bytes = bytes.fromhex(sha256_file(path))
    return hmac.compare_digest(actual_bytes, expected_bytes)


# Ví dụ dùng cho file tự tạo trong môi trường học tập:
# known_digest = "<64 hex chars lấy từ trusted manifest>"
# assert verify_sha256(Path("artifact-local.bin"), known_digest)
~~~

`hmac.compare_digest` so sánh bytes theo API thích hợp thay vì một vòng lặp tự viết; trong ngữ cảnh checksum local công khai, timing không phải mối đe dọa chính. Đọc từng chunk giúp **không nạp toàn bộ file vào RAM**, có độ phức tạp thời gian xấp xỉ \(O(n)\) với n bytes file, bộ nhớ phụ tăng theo chunk size cố định.

**Ranh giới bảo đảm:** nếu `expected_hex` do attacker cùng sửa với file, hàm vẫn có thể trả `True`. Nếu file bị thay **sau khi hash xong trước khi được sử dụng**, phép kiểm tra không bảo vệ thao tác mở lại file đó (TOCTOU). Production nên dùng immutable artifacts/digests và verify-and-consume workflow phù hợp.

### 16.4. Kiểm tra file có thay đổi hay không

~~~python
from pathlib import Path

path = Path("my-local-test.bin")

# Chỉ chạy trên file/thư mục lab không có dữ liệu cần giữ:
path.write_bytes(b"sample")
before = sha256_file(path)
assert verify_sha256(path, before)

path.write_bytes(b"sample-changed")
after = sha256_file(path)
assert before != after
assert not verify_sha256(path, before)
~~~

Đoạn này **ghi đè `my-local-test.bin` nếu file đã có**. Người học cần dùng thư mục lab và xác nhận file không chứa dữ liệu quan trọng trước khi tự chạy. Nó kiểm tra **sự khác biệt bytes cục bộ**, không chứng minh release chính thức an toàn.

### 16.5. Mô hình đồ thị phụ thuộc

Cho adjacency list `depends_on`:

~~~python
depends_on = {
    "App": {"A", "D"},
    "A": {"B", "C"},
    "D": {"C"},
    "B": {"E"},
    "C": set(),
    "E": set(),
}
~~~

Để tìm tất cả dependency reachable từ một package:

~~~python
def transitive_dependencies(graph: dict[str, set[str]],
                            root: str) -> set[str]:
    visited: set[str] = set()
    stack = list(graph.get(root, set()))
    while stack:
        current = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        stack.extend(graph.get(current, set()) - visited)
    return visited


assert transitive_dependencies(depends_on, "App") == {
    "A", "B", "C", "D", "E"
}
assert transitive_dependencies(depends_on, "D") == {"C"}
~~~

Thuật toán dùng stack, đánh dấu visited và duyệt mỗi đỉnh/cạnh theo bậc \(O(|V|+|E|)\) trong mô hình thao tác tập hợp trung bình. Nó **không truy vấn package manager**, không phân biệt version/scope và không xác định code thực sự đã deploy; input graph cần đến từ inventory/SBOM.

### 16.6. Tìm các thành phần phụ thuộc vào thư viện dễ bị ảnh hưởng

Khi thư viện E có advisory, cần tìm **đường ngược**:

~~~python
def dependents_of(graph: dict[str, set[str]], target: str) -> set[str]:
    reverse: dict[str, set[str]] = {}
    for parent, children in graph.items():
        for child in children:
            reverse.setdefault(child, set()).add(parent)

    found: set[str] = set()
    stack = list(reverse.get(target, set()))
    while stack:
        parent = stack.pop()
        if parent in found:
            continue
        found.add(parent)
        stack.extend(reverse.get(parent, set()) - found)
    return found


assert dependents_of(depends_on, "E") == {"B", "A", "App"}
assert dependents_of(depends_on, "C") == {"A", "D", "App"}
~~~

Đây là **điểm bắt đầu impact analysis**, chưa đủ kết luận vulnerability reachable tại runtime. Cần bổ sung **version ranges, artifact location, deployment inventory và điều kiện khai thác**.

### 16.7. Viết một policy gate khái niệm

~~~text
INPUT: artifact digest H, provenance P,
       allowed_builders, allowed_sources,
       scan_result, approval_record

REQUIRE P.signature verified against trusted root.
REQUIRE P.subject digest == H.
REQUIRE P.source in allowed_sources.
REQUIRE P.builder identity in allowed_builders.
REQUIRE scan/exception decision valid for H.
REQUIRE approval record references exactly H.

IF any requirement fails:
    REJECT deployment; record reason for audit.
ELSE:
    allow promotion of immutable artifact H.
~~~

**Đây là pseudocode**, không phải mã xác minh chữ ký hoàn chỉnh. Gate thực phải dùng công cụ đáng tin, đúng attestation schema/canonicalization, certificate chain, timestamps, transparency và trust roots theo phiên bản. Việc viết dòng `P.signature verified` trong pseudocode **không tự thực hiện verification**.

### 16.8. Checksum PASS nhưng bảo mật vẫn FAIL

Giả sử registry bị chiếm và attacker phát hành artifact độc hại A' cùng checksum H(A') trên trang ấy. Consumer tải A' và checksum mới, rồi chạy `verify_sha256(A', H(A'))`:

~~~text
Integrity matching: PASS.
Publisher identity/provenance: NOT VERIFIED.
Security of code: UNKNOWN or compromised.
~~~

Đây không phải mâu thuẫn. Hàm hash làm đúng nhiệm vụ **so bytes với digest đã được đưa vào**, nhưng digest chưa được ràng buộc với một **trust anchor đáng tin**.

### 16.9. Signed artifact nhưng không được ủy quyền

Artifact A được ký hợp lệ bằng khóa cá nhân của người lạ. Verifier kiểm chữ ký trả TRUE, nhưng policy yêu cầu **identity của tổ chức phát hành đã duyệt**. Kết luận:

~~~text
Cryptographic signature: VALID.
Authorized signer for package: FALSE.
Admission decision: REJECT.
~~~

Mục đích là luyện tư duy **authentication khác authorization** — khái niệm nền tảng của an toàn thông tin.

### 16.10. Kết nối với các nền tảng khoa học máy tính

- **Đồ thị:** phụ thuộc trực tiếp/bắc cầu, impact analysis, reachability.
- **Thuật toán:** DFS/BFS trên graph, complexity \(O(V+E)\).
- **Biểu diễn thông tin:** bytes, hashes, JSON/SBOM, archive formats.
- **Logic:** policy dưới dạng predicates và điều kiện kiểm tra.
- **Hệ điều hành:** filesystem, process privileges, sandboxing, environment.
- **Mạng:** TLS, registries, proxies, offline cache, endpoint trust.
- **Cơ sở dữ liệu:** inventory, historical versions, transaction/rollback.
- **Hệ phân tán:** artifact promotion, trust roots, producer-consumer identity.

Chuỗi cung ứng là ví dụ thực tế cho thấy **một sai khác nhỏ ở định danh hoặc ranh giới tin cậy** có thể ảnh hưởng hệ thống rộng hơn nhiều so với một hàm đơn lẻ.

## 17. Các tình huống thiết kế và chẩn đoán

### 17.1. Case A — Một PR đổi chỉ một dependency trực tiếp

**Bối cảnh:** PR đổi `parser@2.3` thành `parser@2.4`; lockfile đổi thêm 14 packages bắc cầu.

**Sai lầm:** “Chỉ một dòng manifest, tự merge không cần review.”

**Cách tiếp cận:** xem dependency diff, package source, version của các transitive components, hooks/build scripts, release notes và vulnerability impact. CI dùng lockfile đã review trong môi trường không có release credentials nếu PR chưa tin cậy; chỉ artifact từ branch/commit được duyệt mới có quyền publish.

**Bài học:** **độ lớn bề mặt thay đổi là toàn đồ thị**, không chỉ số dòng sửa trong manifest.

### 17.2. Case B — Package nội bộ cùng tên package công khai

**Bối cảnh:** đội dùng `internal-helper` ở private registry, nhưng tool được cấu hình tra thêm public index.

**Rủi ro:** nếu resolver chọn sai nguồn dưới một tập điều kiện nào đó, build có thể kéo thành phần không được chấp nhận.

**Cách tiếp cận:** kiểm tra registry mapping/scope, không dùng fallback không chủ đích, verify origin trong lockfile, giới hạn namespace/publish permissions và tạo test có thể xác định resolver chọn **đúng internal artifact**.

**Bài học:** package name **chưa phải nguồn định danh đủ**.

### 17.3. Case C — Package có chữ ký nhưng publisher đã bị chiếm

**Bối cảnh:** publisher account bị lộ token; một bản patch mới có checksum và metadata phát hành trông hợp lệ.

**Sai lầm:** “Đã có hash và account đúng tên, chắc chắn không có vấn đề.”

**Cách tiếp cận:** tạm dừng auto-update, đối chiếu nguồn/attestations, dấu hiệu release ngoài quy trình, keys/publishing history và advisories đáng tin. Xác định known-good digest, ảnh hưởng CI runtime và những token có thể bị truy cập, rồi mới triển khai phương án đã được xác minh.

**Bài học:** **publisher identity bị chiếm** có thể làm chữ ký/checksum được trình bày có vẻ hợp lệ, trong khi code không được ủy quyền.

### 17.4. Case D — CI action theo tag bị thay

**Bối cảnh:** workflow build production sử dụng một action `vendor/build-action@v2` từ bên thứ ba. Tag `v2` là reference có thể thay đổi theo policy source.

**Rủi ro:** workflow hôm nay chạy code khác hôm qua mà source ứng dụng và manifest không đổi.

**Cách tiếp cận:** dùng commit pin đã review nếu nền tảng hỗ trợ, scope permissions, tách PR/build/publish credentials, kiểm tra release workflow identity và cập nhật action bằng PR được kiểm thử. Không dùng một SHA bất kỳ mà chưa xác minh nguồn/ý nghĩa.

**Bài học:** **CI action cũng là executable dependency**.

### 17.5. Case E — Container image tag thay nhưng không đổi Dockerfile

**Bối cảnh:** Dockerfile ghi `FROM registry.example.invalid/base:stable`. Registry cập nhật tag `stable` tới image mới.

**Quan sát:** hai build cùng Git revision tạo images khác nhau.

**Cách tiếp cận:** so digest base image theo từng lần build, pin verified digest, kiểm tra SBOM/OS packages và dùng update PR định kỳ. Cần hiểu nếu tag/index multi-platform thì child image theo platform cũng có thể khác.

**Bài học:** source commit không đủ xác định **toàn bộ build inputs**.

### 17.6. Case F — Security scanner cảnh báo package không reachable

**Bối cảnh:** SCA báo vulnerability trong parser bắc cầu. Developer nói “App không import parser trực tiếp nên không liên quan.”

**Sai lầm:** thiếu direct import **không chứng minh** parser không được gọi qua một dependency khác.

**Cách tiếp cận:** phân tích dependency path, artifact deployed, code path, feature flags, attacker-controlled input và privilege. Nếu xác nhận không bị ảnh hưởng, lưu **VEX-style justification có scope/time**; tiếp tục monitor thay đổi.

**Bài học:** **dependency reachability và exploitability là hai câu hỏi tiếp theo inventory**, không thay bằng suy đoán từ manifest.

### 17.7. Case G — Scan PASS hôm qua, có CVE mới hôm nay

**Bối cảnh:** image H được build và scan PASS tuần trước, hiện xuất hiện advisory mới ảnh hưởng thư viện bên trong H.

**Sai lầm:** “Image đã scan rồi nên vẫn luôn an toàn.”

**Cách tiếp cận:** đối chiếu advisory với SBOM/image H, xác định những deployments dùng H, triage severity/exposure và lập kế hoạch patch/mitigation. **Reassess cả artifact đang chạy** khi nguồn thông tin đổi.

**Bài học:** security assurance có tính **thời điểm**.

### 17.8. Case H — Thư viện mới gây regression sau canary

**Bối cảnh:** dependency mới làm P99 latency tăng và phát sinh lỗi serializing JSON, nhưng source/artifact provenance vẫn hợp lệ.

**Cách tiếp cận:** dừng rollout, so sánh metrics giữa canary và control, quay về known-good digest nếu data/schema tương thích; tạo bug report có reproduction và đợi bản sửa/test.

**Bài học:** update có thể **hợp pháp nhưng không tương thích**. Provenance không thay compatibility testing.

### 17.9. Case I — Rollback image làm ứng dụng không đọc được dữ liệu

**Bối cảnh:** bản mới chuyển data format từ V1 sang V2, rồi một library khác gặp lỗi nên team rollback image về phiên bản cũ.

**Rủi ro:** code cũ không đọc được dữ liệu V2 đã ghi.

**Cách tiếp cận:** thiết kế migrations tương thích ngược, expand/contract, dual-read hoặc staged rollout; kiểm tra khả năng rollback trước deploy. Có thể cần roll-forward hoặc restore dữ liệu theo policy, không chỉ thay image tag.

**Bài học:** **rollback binary không phải rollback transaction/database**.

### 17.10. Case J — Package bị nghi đọc credentials trong build

**Bối cảnh:** CI từng cài một package có install hook bất thường trong job được cấp registry publish token.

**Cách tiếp cận:** xem job execution scope và logs, revoke/rotate token có thể bị ảnh hưởng, kiểm tra releases trong cửa sổ nghi vấn, isolate runner và phát hành lại từ môi trường sạch nếu cần. Không kết luận đã bị exfiltrate nếu chưa có bằng chứng, nhưng không coi “đã xóa package” là đủ để xử lý credential exposure.

**Bài học:** **đặc quyền khi thực thi dependency** quyết định blast radius.

### 17.11. Case K — SBOM source khác image thật

**Bối cảnh:** SBOM được tạo từ `package-lock.json`, nhưng image còn chứa native libraries do base image và một executable copy từ build stage.

**Sai lầm:** coi source-level SBOM là inventory đầy đủ của runtime image.

**Cách tiếp cận:** kết hợp source/build metadata với image-level inventory, ghi scope của SBOM, phát hiện native/runtime components, gắn kết quả với **image digest** đã triển khai.

**Bài học:** **SBOM completeness phụ thuộc điểm quan sát và loại artifact**.

### 17.12. Case L — Mirror nội bộ giữ package từng bị xác nhận độc hại

**Bối cảnh:** một bản package đã bị upstream gỡ hoặc cảnh báo, nhưng internal mirror vẫn cache archive ấy.

**Cách tiếp cận:** tìm digests/version trong cache và deployments; quarantine theo policy; không chỉ xóa cache rồi nghĩ mọi production instances đã mất package. Xây cơ chế ngăn build mới kéo artifact đáng ngờ, và cập nhật known-good artifact đã verify.

**Bài học:** mirror nâng availability nhưng **cần security lifecycle riêng**.

### 17.13. Case M — Signature verification PASS nhưng builder sai

**Bối cảnh:** image có attestation được ký hợp lệ bởi identity của một workflow thử nghiệm không được phép phát hành.

**Quyết định:** **reject** theo deployment policy dù signature valid. Cần signer/build identity đúng source/ref/workflow/environment, không chỉ “có một chữ ký nào đó”.

**Bài học:** **xác thực danh tính và ủy quyền phát hành là hai bước khác nhau**.

### 17.14. Case N — Multi-platform image mới chỉ được kiểm thử trên một CPU

**Bối cảnh:** một tag trỏ tới image index chứa bản amd64 và arm64, nhưng test chỉ chạy trên amd64.

**Rủi ro:** code/native dependency trên arm64 có thể khác, image digest/platform path khác hoặc artifact không được scan.

**Cách tiếp cận:** ghi platform coverage, verify digest/provenance cho các targets cần triển khai, test matrix theo kiến trúc thực và theo dõi nơi nào chạy bản nào.

**Bài học:** **cùng tag chưa chứng minh cùng executable bytes**.

### 17.15. Case O — Registry tạm downtime trong incident cần hotfix

**Bối cảnh:** team muốn build hotfix nhưng public registry timeout.

**Lựa chọn:** dùng internal artifact mirror/cache có integrity được verify, hoặc trì hoãn theo incident severity; không tùy tiện tắt checksum/provenance hoặc đổi sang một mirror không được xác thực chỉ để build PASS.

**Bài học:** tính khả dụng của build system cần được tăng **mà không phá ranh giới tin cậy**.

### 17.16. Case P — Package có license không phù hợp

**Bối cảnh:** một dependency hợp lệ về kỹ thuật và không có advisory nghiêm trọng nhưng license không phù hợp cách phân phối sản phẩm.

**Cách tiếp cận:** đánh giá license obligations cùng legal/compliance policy, cân nhắc replacement hoặc cách sử dụng phù hợp. Supply chain bao gồm **quản lý thành phần và nghĩa vụ phát hành**, không chỉ các CVE.

**Bài học:** “được phép dùng” có **nhiều nghĩa**: nguồn đáng tin, bảo mật, tương thích và license.

### 17.17. Case Q — Hai bản package cùng tên/version nhưng bytes khác

**Bối cảnh:** build tháng trước và build hôm nay cùng nói `example-core 1.8.4` nhưng archive checksum khác.

**Cách tiếp cận:** xác minh platform/file variant có đúng cùng distribution không, nguồn registry/index, metadata, tính bất biến của release trong ecosystem và provenance. Không tự kết luận tấn công cũng không bỏ qua khác biệt; dùng **artifact digest** để phân biệt chính xác hai bản và điều tra.

**Bài học:** nhãn version **không phải một chứng minh toàn vẹn của bytes**.

### 17.18. Case R — Chữ ký cũ vẫn hợp lệ sau khi release bị rút

**Bối cảnh:** một bản release cũ có chữ ký hợp lệ nhưng đã được rút do lỗ hổng nghiêm trọng.

**Cách tiếp cận:** consumer kiểm **freshness/revocation/release policy** ngoài signature. Với update systems, metadata version/expiry và chính sách chống rollback có thể giúp chặn downgrade không được phép.

**Bài học:** **chữ ký hợp lệ không đồng nghĩa còn được phép triển khai hôm nay**.

### 17.19. Bảng quyết định ngắn từ các case

| Dấu hiệu | Đường xử lý khởi đầu |
| --- | --- |
| Dependency version đổi | Review lock diff + tests + scan |
| Publisher/signer thay đổi bất thường | Quarantine, verify trust chain |
| Hash không khớp trusted manifest | Reject artifact, kiểm tra nguồn |
| CVE mới | SBOM/impact/exposure triage |
| Scan PASS nhưng đang chạy image cũ | Đối chiếu deployment inventory |
| CI token có thể đã lộ | Revoke/rotate + audit + rebuild nếu cần |
| Canary regression | Stop rollout, rollback/roll-forward có kiểm soát |
| Provenance từ workflow sai | Reject admission |
| Registry downtime | Verified mirror hoặc chờ theo policy, không tắt integrity |
| Metadata update stale/rollback | Từ chối theo freshness/version policy |

### 17.20. Câu hỏi chung cho mọi case

**Cái gì bị thay? Ai được phép thay? Có bằng chứng gì? Thành phần nào đang dùng nó? Thao tác nào có nguy cơ? Có thể phục hồi bằng artifact nào đã được xác minh?** Nếu trả lời có căn cứ sáu câu ấy, phần lớn sự cố chuỗi cung ứng sẽ dễ phân tích hơn là dựa vào một dashboard “green”.

## 18. Ngộ nhận thường gặp và dấu hiệu một chuỗi cung ứng còn yếu

### 18.1. Những ngộ nhận cần sửa

| Ngộ nhận | Cách hiểu đúng hơn |
| --- | --- |
| “Open-source không an toàn.” | Mức rủi ro phụ thuộc code, maintainers, provenance, quy trình update và exposure; loại license không quyết định toàn bộ. |
| “Closed-source là an toàn vì không ai thấy code.” | Không; binary, build pipeline và kênh update vẫn có thể bị lỗi/xâm nhập. |
| “Package có nhiều stars thì không thể bị compromise.” | Popularity không chứng minh publisher hoặc artifact integrity. |
| “Tải từ registry chính thức nên chắc an toàn.” | Registry xác thực kênh phân phối, không tự đảm bảo maintainer/source không bị chiếm. |
| “Hash khớp thì code sạch.” | Hash chỉ so bytes với digest tham chiếu. |
| “Chữ ký hợp lệ là publisher được phép.” | Cần verify signer identity và authorization policy. |
| “Source tag được ký thì image chắc từ source ấy.” | Build/packaging có thể bị can thiệp; cần artifact provenance. |
| “Có provenance thì code không có bug.” | Provenance nói về nguồn và quá trình theo bằng chứng, không phải functional/security correctness. |
| “SLSA là chứng chỉ không có CVE.” | SLSA tập trung vào supply-chain/build assurances theo spec. |
| “Sigstore verification PASS là mọi signer đều đáng tin.” | Cần check identity, issuer, context, subject và policy. |
| “Transparency log làm package vô hại.” | Log giúp audit/phát hiện, không kiểm tra code tự động. |
| “TUF chỉ là thêm checksum.” | TUF còn quản lý metadata signatures, roles, freshness và update protections theo framework. |
| “Lockfile làm build reproducible tuyệt đối.” | Còn toolchain, OS, timestamps, network, environment và build scripts. |
| “Pin digest nghĩa không bao giờ phải update.” | Pin phải đi cùng update có kiểm soát. |
| “Nâng package trực tiếp là đã vá mọi transitive vulnerability.” | Có thể còn version cũ qua đường khác, trong image hoặc service khác. |
| “Mỗi lần build chỉ có một phiên bản mỗi package.” | Một số resolver/packagers có thể cài nhiều versions. |
| “Dev dependency không quan trọng với bảo mật.” | Build/test tools có thể chạy với CI permissions và đọc secrets. |
| “Không có CVE nghĩa không có risk.” | Có unknown vulnerabilities, malicious updates, license/compliance và supply-chain compromise không có CVE. |
| “CVSS cao chắc phải vá đầu tiên trong mọi hệ.” | Cần xem exposure, exploitation, reachability và business impact. |
| “Scanner báo unreachable thì có thể bỏ qua mãi.” | Cần bằng chứng có scope/time; config và code thay đổi có thể làm kết luận lỗi thời. |
| “SBOM là bản chứng nhận an toàn.” | SBOM là inventory, cần kiểm tra scope/completeness và bảo vệ integrity. |
| “Source-level SBOM đã thấy mọi native package.” | Cần kiểm tra OS/image/binary và runtime scope. |
| “Scan PASS hôm qua nên hình ảnh chạy hôm nay vẫn an toàn.” | Advisory mới và deployment khác làm kết quả đổi. |
| “CI chỉ chạy test nên không thể rò token.” | Test/build hooks có thể thực thi code trong context có secrets. |
| “OIDC token luôn ít đặc quyền.” | Chính sách role/audience/issuer/subject có thể bị cấp quá rộng. |
| “Container là sandbox hoàn toàn.” | Còn phụ thuộc runtime, permissions, mounts và network policy. |
| “Multi-stage build khiến build tools không thể tạo mã độc.” | Build stage vẫn có thể ảnh hưởng final binary. |
| “Một image tag luôn trỏ tới một binary.” | Tag có thể mutable, image index đa kiến trúc có child images khác nhau. |
| “Đã merge hotfix nghĩa production đã vá.” | Cần kiểm tra digests trên mọi deployment targets. |
| “Rollback image luôn đảo mọi tác dụng.” | Dữ liệu/migrations/external side effects có thể không tương thích hoặc không thể đảo. |
| “Xóa package độc hại là đủ xử lý incident.” | Phải xét credentials/runner/artifacts bị ảnh hưởng và quyền truy cập đã diễn ra. |
| “Mirror nội bộ luôn an toàn hơn.” | Mirror có thể giữ bản compromise; cần verify và quarantine. |
| “Tự viết mọi thư viện sẽ giảm rủi ro về 0.” | Có thể tăng lỗi tự xây, thiếu expertise, bảo trì và test. |
| “Release pipeline không cần fail closed.” | Bypass verification khi lỗi có thể hạ toàn bộ trust boundary. |

### 18.2. Tín hiệu cảnh báo của một quy trình update

Một quy trình cần được xem lại khi:

- Dependency manifests có range rộng nhưng không có lockfile/đồ thị kiểm chứng.
- Không biết package tải từ registry nào.
- CI chạy untrusted PR với production secrets.
- Build/publish/deploy dùng chung một token admin dài hạn.
- Workflow actions dùng tags mutable không review.
- Registry mirror không có quyền quản lý/quarantine.
- Release chỉ được định danh bằng tag `latest` mà không lưu digest.
- Không gắn SBOM/provenance với artifact cụ thể.
- Scanner findings chỉ được đóng bằng nhãn “false positive” không có lý do.
- Package quan trọng đã EOL và không có owner.
- Auto-update PR được merge ngay không có test/provenance verification.
- Không có bản đồ những service/image đang chứa một vulnerable version.
- Không có người biết cách rotate release keys hoặc revoke compromised tokens.
- Rollback plan chưa từng kiểm tra data-format compatibility.

Không phải mỗi tín hiệu nghĩa hệ đã bị xâm nhập. Nó cho thấy **bằng chứng hoặc quyền kiểm soát chưa đủ rõ** cho một trust boundary quan trọng.

### 18.3. Những câu hỏi reviewer nên hỏi

1. Phụ thuộc mới có **thực sự cần** không?
2. Ai duy trì và **ai có quyền publish**?
3. Archive tải về được gắn với **artifact digest** nào?
4. CI cài package trong môi trường có **quyền gì**?
5. Package có install hooks/native binaries/network fetch không?
6. Lockfile và transitive graph thay đổi bao nhiêu?
7. Có vulnerability/advisory/license concern nào?
8. Có test theo **đường dữ liệu thực** và canary signal không?
9. Có thể rollback **code và dữ liệu** an toàn không?
10. Sau deployment, có thể xác minh **đúng digest đang chạy** không?

### 18.4. An toàn không nên trở thành phỏng đoán

Mỗi kết luận “an toàn” nên được diễn đạt có phạm vi:

> “Artifact digest H được builder identity B phát hành từ source revision S theo attestation đã xác minh; các tests T đạt, và theo inventory hiện tại không có advisory mức X chưa xử lý trong phạm vi scanner. Điều này **không bảo đảm** không có bug chưa được phát hiện.”

Cách nói ấy dài hơn “secure: green” nhưng **trung thực và có thể kiểm chứng** hơn.

## 19. Bài tập thực hành có hướng dẫn và lời giải

### Bài 1 — Trực tiếp và bắc cầu

**Đề:** App khai báo A và D; A phụ thuộc B, B phụ thuộc E, D phụ thuộc C. Liệt kê direct và transitive dependencies của App.

**Giải:** **A, D** là direct. **B, C, E** là transitive. Đây là phân loại theo graph, chưa xét một package có thể chỉ là optional/build dependency hay bị tree-shaking loại khỏi artifact.

### Bài 2 — Tìm đường ảnh hưởng

**Đề:** Cho:

~~~text
App1 → A → X
App2 → B → C → X
App3 → D
~~~

Nếu X có advisory, ứng dụng nào cần được kiểm tra trước?

**Đáp án:** **App1 và App2** có đường đi phụ thuộc tới X; App3 không có theo graph đã cho. Cần đối chiếu **version X thực tế trong deployed artifact**, scope và exploitability; không tự kết luận App1/App2 chắc chắn đã bị khai thác.

### Bài 3 — Package trực tiếp cố định nhưng transitive thay đổi

**Đề:** App pin A=1.2.0, A cho phép B trong range 2.0–2.x. Hôm nay cài B=2.1, tuần sau cài B=2.8. Vì sao cùng source commit có thể tạo artifact khác?

**Đáp án:** vì resolver chọn **dependency bắc cầu khác** khi không pin graph/lockfile đủ chặt. A cố định không có nghĩa mọi input khác cố định. Cần lockfile/immutable artifact references và kiểm soát toolchain/environment nếu muốn tái lập build.

### Bài 4 — SemVer có phải cam kết an toàn?

**Đề:** Thư viện phát hành 1.4.1 để sửa lỗi, nhưng bản này vô tình đổi hành vi JSON serialization. Có mâu thuẫn với nguyên lý rằng patch luôn tương thích tuyệt đối không?

**Đáp án:** không có “định lý patch luôn tương thích”; semver là **quy ước/hợp đồng kỳ vọng** mà maintainer có thể không tuân đúng hoặc mắc bug. Vẫn cần **test contracts, canary và rollback plan**.

### Bài 5 — Lockfile và hash

**Đề:** Hai builds dùng lockfile ghi cùng versions, nhưng một build tải archive từ mirror chưa xác thực có bytes khác. Có thể nói lockfile đủ bảo vệ integrity không?

**Đáp án:** không. Cần kiểm tra **artifact integrity/digest và nguồn tham chiếu đáng tin** theo package manager/trust policy. Một lockfile không có integrity hoặc do attacker sửa cùng archive không đủ chứng minh bytes hợp pháp.

### Bài 6 — Hash khớp nhưng nguồn sai

**Đề:** Người phát hành giả mạo đưa file M và SHA-256(M) trên website của họ. Người dùng tải cả hai và kiểm checksum PASS. Có đủ chứng minh M từ tổ chức cần tin không?

**Đáp án:** không. Hash chỉ khẳng định **file khớp digest được cung cấp**, không chứng minh nguồn digest. Cần **trusted metadata/signature/provenance và identity verification**.

### Bài 7 — Chữ ký được tạo bởi người lạ

**Đề:** Artifact được ký hợp lệ bằng khóa của người ngoài team release. Chữ ký đúng về mặt toán nhưng signer không nằm trong allowlist. Deploy hay reject?

**Đáp án:** **reject** theo policy. Cryptographic validity khác **authorization**; cần verify identity, issuer/source/workflow và quyền release.

### Bài 8 — Signed source commit không chứng minh binary

**Đề:** Git commit được ký, nhưng binary trong registry được build trên runner mà bất kỳ ai có thể sửa. Có thể khẳng định binary tương ứng chính xác với commit không?

**Đáp án:** không. Cần **chain source→builder→artifact digest** qua provenance và/hoặc independent reproducible build. Signed commit chỉ bảo vệ một phần đường đi.

### Bài 9 — Dependency confusion

**Đề:** Tổ chức dùng package `internal-utils` trên private index. Resolver được cấu hình tra cả public index. Nêu ba kiểm soát.

**Gợi ý:** dùng **namespace/scope phân tách**, ánh xạ registry rõ theo scope, không fallback public đối với package nội bộ; kiểm tra origin trong lockfile và dựng test resolver; giới hạn permissions/allowlist.

### Bài 10 — Typosquatting

**Đề:** Developer thêm package có tên lệch một ký tự so với package đã review. Nên xem đây là tín hiệu gì?

**Đáp án:** tín hiệu **nguy cơ nhầm định danh**. Dừng/kiểm tra đúng name/namespace/publisher, thay bằng package đã được duyệt, review dependency graph/lockfile. Không cần cài thử package đáng ngờ trong CI có secrets để “xem có sao không”.

### Bài 11 — Publisher bị chiếm

**Đề:** Bản package mới phát hành dưới đúng account maintainer đã bị lộ token. Checksum của registry khớp. Nên làm gì đầu tiên?

**Đáp án:** **quarantine/tạm dừng auto-update**, xác định exact versions/digests, kiểm tra advisories/kênh nguồn tin cậy và những môi trường đã cài, chọn known-good artifact. Sau đó xét quyền publish/CI/credentials và khả năng đã bị lộ. Hash không loại bỏ account compromise.

### Bài 12 — CI PR có production secrets

**Đề:** Workflow chạy tests trên PR chưa review, job có token publish registry. Một dependency mới có install script. Ranh giới nào sai?

**Đáp án:** **code chưa tin cậy được thực thi trong job có release credentials**. Tách PR tests không secrets, trusted build/publish ở protected branch, scope tokens/identity tối thiểu và sandbox install/build hooks.

### Bài 13 — Action theo tag mutable

**Đề:** Workflow dùng external action theo tag `v1`. Vì sao cần cân nhắc pin full commit SHA?

**Đáp án:** tag có thể thay đổi code được thực thi mà source app không đổi. Pin **đúng commit đã review** giảm biến động không chủ ý; vẫn phải cập nhật/scan và tin đúng publisher. Commit SHA không tự chứng minh action an toàn.

### Bài 14 — SBOM không đầy đủ

**Đề:** SBOM chỉ tạo từ `package.json`, image còn có OpenSSL/libc từ base. Có thể nói SBOM ấy mô tả mọi executable component không?

**Đáp án:** không. Nó chủ yếu phản ánh **language-level manifest/dependencies**, chưa có OS/native/image scope. Cần kiểm kê image/binary và ghi rõ completeness của SBOM.

### Bài 15 — CVSS và mức ưu tiên

**Đề:** Hai vulnerabilities đều có severity cao: X ở parser public-facing, Y ở package dùng khi unit test nhưng CI có cloud secrets. Có đủ dữ kiện để tự động ưu tiên X và bỏ qua Y không?

**Đáp án:** không. Phải xét **reachability, attacker control, privilege, exploit evidence, blast radius**. Build/test dependency có thể tạo rủi ro lớn nếu được chạy cùng secrets.

### Bài 16 — VEX status phải theo sản phẩm

**Đề:** Team tuyên bố vulnerable function không reachable trong image H1, tạo VEX “not affected”. Sau update cấu hình và image H2, còn dùng nguyên VEX H1 được không?

**Đáp án:** không tự động. VEX claim có **scope, justification, evidence và thời gian**; H2 hoặc cấu hình khác có thể thay reachability. Phải tái đánh giá trước khi dùng làm miễn trừ.

### Bài 17 — Pin digest của container

**Đề:** Dockerfile dùng tag `base:stable`, hôm qua và hôm nay tag trỏ đến hai image khác nhau. Cách nào giúp review update theo bytes?

**Đáp án:** pin **verified image digest**, kiểm tra image/index platform và thay digest bằng PR có provenance/SBOM/scan/tests. Nhưng pin digest cũ mãi mãi **không xử lý những lỗ hổng mới phát hiện**.

### Bài 18 — Hai kiến trúc CPU

**Đề:** Một image index trỏ tới bản amd64 và arm64. Tests chỉ chạy trên amd64. Có chứng minh behavior arm64 tương đương không?

**Đáp án:** không. Cần **platform-specific coverage** cho kiến trúc production, kiểm tra child artifact digests và native dependencies; cùng một index không có nghĩa hai filesystem bytes giống nhau.

### Bài 19 — Source-level scan và deployed artifact

**Đề:** Pipeline build image H2 đã được scan PASS, nhưng Region C còn chạy H1 chứa lỗ hổng. Ticket remediation có nên đóng?

**Đáp án:** chưa, nếu scope ticket bao gồm Region C. Cần **deployment inventory** chứng minh mọi nơi thuộc phạm vi đã cập nhật hoặc áp mitigation được chấp nhận.

### Bài 20 — Update làm đổi định dạng dữ liệu

**Đề:** Library mới ghi data V2, version cũ chỉ đọc V1. Khi canary lỗi, team định rollback image về version cũ. Có thể gặp vấn đề gì?

**Đáp án:** version cũ có thể không đọc được dữ liệu V2. Cần **schema/data backward-compatibility**, expand/contract migration hoặc kế hoạch roll-forward/restore rõ, không chỉ rollback binary.

### Bài 21 — Reproducible build

**Đề:** Hai builders dùng cùng source/lockfile nhưng output digests khác do một build nhúng timestamp. Kết luận chắc bị hack không?

**Đáp án:** không. Mismatch có thể do **nondeterministic build input**. Cần xác minh source, toolchain, environment, timestamps, compression, platform và điều tra sai khác. Nó cho biết chưa chứng minh được reproducibility trong điều kiện kiểm tra.

### Bài 22 — Hermetic khác reproducible

**Đề:** Một build không truy cập network và mọi input được kiểm soát, nhưng output chứa random seed khiến hai lần build khác bytes. Nó hermetic hay reproducible?

**Đáp án:** nó có thể **hermetic** theo phạm vi input đã kiểm soát, nhưng **không reproducible** về bytes nếu random/non-determinism còn ảnh hưởng output. Hai thuộc tính bổ sung nhau.

### Bài 23 — Signature và bản phát hành đã bị rút

**Đề:** Một bản cũ có chữ ký hợp lệ, nhưng nhà phát hành đã rút bản đó vì vulnerability. Chỉ kiểm chữ ký có đủ để cho deploy không?

**Đáp án:** không. Cần **freshness/revocation/release policy** và chính sách rollback theo kênh phát hành, có thể dùng metadata cập nhật được ký và version counters theo framework phù hợp.

### Bài 24 — CI token bị lộ

**Đề:** Build job từng cài package nghi độc hại trong môi trường có token publish. Team gỡ package và rebuild. Việc gì còn phải xem?

**Đáp án:** **revoke/rotate token**, kiểm tra audit logs và những releases có thể đã được publish trong thời gian nghi vấn; xác minh runner/CI pipeline và artifacts, cách ly môi trường khi cần. Gỡ package không làm token đã lộ trở lại bí mật.

### Bài 25 — Mirror cache gặp package bị cảnh báo

**Đề:** Upstream công bố một bản package bị xâm nhập, nhưng internal mirror vẫn giữ archive. Vì sao một build hôm nay vẫn có thể gặp rủi ro?

**Đáp án:** mirror có thể tiếp tục **phục vụ bytes đã cache**. Cần quarantine digest/version, cập nhật allowlist/denylist theo policy, điều tra deployed artifacts và cung cấp known-good alternative đã verify; đừng chỉ nhìn upstream.

### Bài 26 — Tính thời gian exposure theo mô hình nối tiếp

**Đề:** Từ khi phát hiện advisory, triage 2 ngày, phát triển fix 3 ngày, test 2 ngày và deploy 1 ngày; không bước nào chồng lấp. Tính tổng thời gian trước khi production cập nhật.

**Giải:**

\[
T=2+3+2+1=8\ \mathrm{ngày}.
\]

Nếu các bước có thể chạy song song, critical path sẽ khác; số 8 không phải phơi lộ toàn bộ trước thời điểm advisory phát hiện và cũng không chứng minh có exploit xảy ra.

### Bài 27 — Bài toán expected loss

**Đề:** Một mô hình giả định xác suất incident trong một năm là 2%, tổn thất có điều kiện khi xảy ra là 500.000 đơn vị tiền. Expected loss theo mô hình một sự kiện là bao nhiêu?

**Giải:**

\[
E(\mathrm{loss})=0{,}02\times500\,000=10\,000.
\]

Đây là **giả định toán học**, không phải ước tính thực tế về một package. Không suy từ CVSS score ra xác suất incident nếu chưa có cơ sở.

### Bài 28 — Graph impact bằng DFS

**Đề:** Cho `App→A→B→E`, `App→D→C`, và advisory cho E. Thuật toán nào tìm mọi ancestor phụ thuộc E? Complexity theo số đỉnh/cạnh?

**Đáp án:** xây **reverse adjacency graph** rồi DFS/BFS từ E. Với graph được biểu diễn phù hợp, thời gian là \(O(|V|+|E|)\), bộ nhớ \(O(|V|+|E|)\) kể cả reverse adjacency. Ở ví dụ, các ancestors của E là **B, A, App**.

### Bài 29 — Kiểm soát artifact admission

**Đề:** Image có digest H2 và scanner PASS, nhưng provenance cho thấy được build từ một workflow thử nghiệm không được phép phát hành. Theo policy chỉ allow builder B-release, xử lý ra sao?

**Đáp án:** **reject/quarantine**. Scan PASS kiểm vulnerability đã biết theo scope; nó không thay rule về **authorized build identity**. Artifact phải được xây/attest từ đường release được duyệt hoặc có ngoại lệ chính thức với kiểm chứng tương đương.

### Bài 30 — Xử lý trùng tên ở hai registries

**Đề:** Một package `toolkit` xuất hiện trên public và private registry. Developer chỉ kiểm đúng name/version, bỏ qua origin. Nêu thông tin tối thiểu còn thiếu.

**Đáp án:** cần **ecosystem/namespace, registry source, publisher/ownership, artifact digest**, cùng policy mapping package→registry và dependency graph. Hai packages khác nguồn không tự là cùng component dù name/version trùng.

### Bài 31 — Thiết kế quy trình cập nhật khẩn cấp

**Đề:** Một API public dùng vulnerable parser trong đường xử lý request. Có khai thác đã được xác minh và bản vá từ nhà phát hành đáng tin đã có. Hãy đề xuất một luồng update khẩn cấp nhưng giữ supply-chain safeguards.

**Gợi ý lời giải:**

1. Xác nhận advisory/affected versions, source, exploitability và các artifacts đang triển khai.
2. Ưu tiên giảm exposure/disable feature nếu giúp giảm rủi ro trong thời gian patch.
3. Chọn **verified fixed version/digest** theo nguồn và trusted publisher.
4. Tạo PR thay manifest/lockfile, review cả transitive graph.
5. CI ở môi trường cô lập chạy security tests cốt lõi, regression tests và scan.
6. Build artifact gắn provenance/source revision và SBOM.
7. Verify signer, workflow identity, subject digest và release approval trước publish.
8. Canary có SLO/error/correctness signals; dừng nếu thất bại.
9. Promote **cùng digest** đến mọi target environments.
10. Kiểm tra inventory thực tế đã không còn vulnerable artifact trong scope.
11. Giám sát lỗi/khai thác và ghi lại exception/mitigation còn tồn tại.
12. Xử lý rollback/data compatibility nếu cần, không lặp dùng artifact cũ vulnerable mà không đánh giá.

### Bài 32 — Thiết kế chuỗi cung ứng cho một dịch vụ quan trọng

**Đề:** Dịch vụ thanh toán dùng Python packages, base container image, CI actions, private registry và một nhà cung cấp thanh toán ngoài. Hãy thiết kế ranh giới kiểm soát từ source tới production, nêu ít nhất mười quyết định.

**Gợi ý lời giải:**

1. Inventory đầy đủ **direct/transitive/build/runtime/OS/CI dependencies**.
2. Registry scopes cho private packages; chặn dependency confusion.
3. Khóa versions và verified digests; review lockfile diff.
4. Chỉ nhận PR/source qua protected branches và review có trách nhiệm.
5. Untrusted PR CI không có production secrets hoặc quyền publish.
6. CI actions/toolchain được pin và cập nhật có kiểm soát; builder cô lập.
7. Release dùng least privilege, short-lived trusted publishing identities.
8. Tạo build provenance + SBOM gắn **artifact digest H**.
9. SCA/vulnerability triage cả source và container image theo reachability.
10. Policy gate verify signer identity, trusted workflow, source revision, subject digest.
11. Promote cùng image digest từ staging/canary sang production.
12. Payment calls dùng idempotency key và durable state riêng; package lock **không khóa remote provider behavior**.
13. Theo dõi deployments thực sự và thường xuyên tái quét khi có advisory mới.
14. Có incident runbook cho publisher/CI compromise, credential rotation, rebuild và known-good artifacts.
15. Có data schema migration/rollback plan và backup/restore testing.
16. Đo lead time patch, unauthorized release attempts, coverage SBOM/provenance và blast radius.

Không có một cơ chế đơn lẻ nào bảo vệ toàn tuyến. **Nút then chốt là nhận biết sự kiện nào đã được xác minh ở ranh giới nào**, rồi cấp quyền bước sau dựa trên bằng chứng đó.

### 19.1. Câu hỏi tự kiểm tra nhanh

**1. Package có cùng tên/version ở hai registries chắc là một artifact?**  
Không; phải kiểm nguồn/digest và policy.

**2. Lockfile có tự đảm bảo source không độc hại?**  
Không; nó giúp cố định graph/metadata, không đánh giá tính an toàn của code.

**3. Hash khớp checksum từ website bị chiếm có đủ xác thực publisher?**  
Không; expected digest cũng phải có trust anchor.

**4. Source signed commit có tự bảo đảm binary được build đúng?**  
Không; cần provenance và kiểm chứng build/artifact.

**5. Một bản build provenance hợp lệ có thể chứa lỗi bảo mật không?**  
Có; provenance không tự chứng minh source code không có bug.

**6. Không có CVE có nghĩa package không có vulnerability?**  
Không; có unknown bugs và malicious updates chưa có advisory.

**7. Cần triage build dependencies có secrets?**  
Có; chúng có thể có blast radius lớn.

**8. SBOM source có thể thiếu OS packages không?**  
Có; cần phân biệt scope của từng SBOM.

**9. VEX not-affected có mãi mãi đúng sau code/config update?**  
Không; phải tái đánh giá scope, artifact, evidence.

**10. Cùng source revision có thể build ra bytes khác không?**  
Có; compiler, time, environment, network input có thể khác.

**11. Canary PASS là production chắc chắn tương đương không?**  
Không; còn traffic, config, data và platform differences.

**12. Gỡ package nghi độc hại có tự thu hồi token đã lộ không?**  
Không; cần revoke/rotate và điều tra.

**13. Pin image digest lâu dài có phải chính sách patch tốt không?**  
Không; cần update có chủ đích và verify bản mới.

**14. Một chữ ký hợp lệ của signer không được phép có được deploy không?**  
Không theo policy yêu cầu authorized signer.

**15. “Đã merge PR” có chứng minh production hết vulnerable dependency không?**  
Không; phải đối chiếu deployed artifacts.

**16. CI action, compiler và base image có thuộc supply chain không?**  
Có; chúng có thể ảnh hưởng artifact hoặc quyền phát hành.

## 20. Tổng kết: kiểm soát nguồn gốc, cập nhật và quyền phát hành

### 20.1. Mười hai kết luận cốt lõi

**Một — Chuỗi cung ứng rộng hơn danh sách thư viện.** Source, registry, resolver, lockfile, compiler, CI actions, base image, build worker, release credentials và deployment đều có thể tác động tới artifact chạy trong production.

**Hai — Dependency graph có những cạnh ẩn.** Một app dùng trực tiếp A nhưng có thể mang theo B, C, D ở tầng bắc cầu. Muốn đánh giá impact cần biết **graph thực được resolve/build/deploy**, không chỉ những tên trong manifest.

**Ba — Danh tính cần ngữ cảnh.** Package name/version không đủ; phải quan tâm ecosystem, namespace, registry, publisher identity, source revision và artifact digest.

**Bốn — Hash, chữ ký và provenance chứng minh những điều khác nhau.** Hash khớp bytes; chữ ký gắn với một key/identity theo trust chain; provenance mô tả đường build theo bằng chứng. **Không cái nào tự chứng minh code không có lỗ hổng**.

**Năm — Lockfile vừa cần thiết vừa có giới hạn.** Nó làm dependency resolution có thể kiểm soát và tái hiện dễ hơn, nhưng không tự khóa toolchain/environment và không thay tính tái lập của bản dựng hay vulnerability management.

**Sáu — Cập nhật là vòng đời liên tục.** Pin phiên bản để biết mình đang chạy gì, nhưng phải phát hiện advisories, review updates, kiểm thử, canary và xác minh artifacts đã triển khai. Đóng băng mãi một phiên bản dễ biến thành rủi ro.

**Bảy — SBOM/SCA là công cụ inventory và triage.** Chúng giúp phát hiện thành phần có cảnh báo, nhưng phải xét **scope, reachability, exploitability, identity, platform và thông tin mới**. Một scan PASS không phải chứng chỉ an toàn vĩnh viễn.

**Tám — Build/publish là nơi cần phân quyền nghiêm ngặt.** Không cho untrusted PR chạy với production secrets; dùng least privilege, isolated builders, credential rotation và protected workflows.

**Chín — Chữ ký cần được kiểm tra bởi consumer.** Tạo provenance/attestation rồi bỏ qua khi deploy không tạo enforcement. Consumer phải kiểm **subject digest, trusted signer/builder/source và approval policy**.

**Mười — Image/OS/CI tools cũng phải cập nhật.** Một `package-lock.json` sạch không chứng minh image không chứa vulnerable native library, một action CI không đổi tag thực thi cùng code, hay tag `latest` trỏ tới bytes đã kiểm thử.

**Mười một — Khi nghi compromise, không chỉ nâng/hạ phiên bản.** Cần xác định phạm vi phát hành, digests đã cài, quyền đã bị lộ, logs và các bản dựng bị ảnh hưởng; cô lập, rotate keys và khôi phục từ known-good artifacts khi cần.

**Mười hai — Chuỗi tin cậy phải có thể truy vết.** Một release quan trọng nên trả lời: **source revision nào, resolver chọn gì, builder identity nào, artifact digest nào, ai phê duyệt và môi trường nào đang chạy**.

### 20.2. Bảng chọn cơ chế theo vấn đề

| Vấn đề cần giải quyết | Điểm bắt đầu phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Cài nhầm tên package | Namespace, source/publisher review, allowlist | Không chứng minh code không có bug |
| Dependency confusion | Registry scope mapping, trusted source restrictions | Resolver behavior phụ thuộc ecosystem |
| Build thay đổi transitive version | Lockfile, dependency diff | Environment/toolchain vẫn có thể thay |
| File tải bị sửa | Verified digest/checksum | Digest phải đến từ trust source |
| Publisher/authority không xác định | Signature + identity authorization | Key có thể bị compromise |
| Artifact không gắn source/build | Provenance/attestation, reproducibility | Builder trust/source review vẫn cần |
| Cần chống update rollback/freeze | Signed update metadata, freshness/version controls | Phải có client verify và trust root management |
| Vulnerability mới được công bố | SBOM/SCA/triage + monitoring | Không phát hiện mọi unknown vulnerability |
| CI chạy untrusted inputs | Isolation, no secrets, least privilege | Sandbox có thể cấu hình sai |
| Container image mutable tag | Pin digest + promotion policy | Pin phải được cập nhật an toàn |
| Update gây regression | Compatibility tests, canary, rollback plan | Data migration có thể không rollback |
| Package/pipeline compromise | Quarantine, credential rotation, incident runbook | Xóa package không hoàn nguyên exfiltration |
| Nhiều môi trường triển khai khác nhau | Artifact digests + deployment inventory | Cần bao phủ đúng target platforms |
| Registry bị gián đoạn | Verified mirror/cache | Cache có thể chứa bản xấu cũ |

### 20.3. Checklist cho một pull request thêm hoặc nâng dependency

1. **Đúng mục đích:** dependency có cần không, có giải pháp đơn giản hơn không?
2. **Đúng định danh:** ecosystem, tên, scope, registry/source và publisher có đúng không?
3. **Đúng phiên bản:** version range, lockfile và transitive graph được review chưa?
4. **Đúng artifact:** digest/integrity metadata lấy từ nguồn đáng tin và khớp bytes chưa?
5. **Đúng quyền:** package có install scripts/build hooks và CI job có quyền gì?
6. **Đúng license/compliance:** thành phần có phù hợp chính sách không?
7. **Đúng bảo mật:** advisories, reachability, exposure, EOL, publisher risk được đánh giá chưa?
8. **Đúng kiểm thử:** unit/integration/security/compatibility/performance tests đủ scope không?
9. **Đúng build:** toolchain, builder identity, source revision và provenance có kiểm chứng không?
10. **Đúng triển khai:** artifact digest đã kiểm thử sẽ được promote nguyên vẹn chứ?
11. **Có rollback:** schema/data changes và external side effects có kế hoạch phù hợp không?
12. **Có owner:** ai theo dõi package và chịu trách nhiệm cập nhật tiếp?

### 20.4. Checklist cho pipeline build và phát hành

1. Untrusted PR jobs **không nhận production credentials**.
2. Protected source branches và release approvals có quyền rõ ràng.
3. CI actions/toolchain/dependencies được chọn từ sources đã review, pin khi phù hợp.
4. Build environments tách biệt, chạy least privilege và có cleanup.
5. Registry access được scope tối thiểu; ưu tiên short-lived credentials/trusted publishing khi khả thi.
6. Artifact có **digest** và record gắn với source revision/workflow.
7. Provenance/attestation có **signer/builder identity** và subject digest kiểm được.
8. SBOM/scan có **scope, timestamp và artifact identity** rõ.
9. Deployment policy **thực sự xác minh** bằng chứng và reject khi không đạt yêu cầu.
10. Staging/canary và production dùng **đúng artifact digest đã duyệt**.
11. Monitor deployed inventory và re-evaluate khi có advisory mới.
12. Có quy trình **rotate/revoke credentials, quarantine, rebuild, rollback/roll-forward và restore**.

### 20.5. Một phát biểu bảo đảm mẫu

Thay vì nói “sản phẩm được bảo đảm an toàn tuyệt đối”, có thể phát biểu:

> “Bản phát hành hiện tại có artifact digest H, được tạo từ source revision S bằng release workflow W theo provenance đã được xác minh với identity B. Danh sách dependencies và SBOM được ghi nhận theo scope xác định, tests và chính sách scan đã đạt tại thời điểm T; deployment chỉ chấp nhận digest H. Những rủi ro chưa biết hoặc phát sinh sau T vẫn cần được theo dõi và xử lý.”

Đây là một mô tả **có thể kiểm chứng, có phạm vi và thời điểm**. Nó không coi một cái nhãn “green” thành lời hứa mà hệ thống không có khả năng bảo đảm.

### 20.6. Kết luận

**Bảo vệ chuỗi cung ứng phần mềm** bắt đầu từ việc nhận ra chương trình không chỉ gồm những dòng code do đội phát triển viết. Mỗi dependency, công cụ build, registry, tài khoản phát hành, container image và bước triển khai đều có thể thay **những bytes sẽ được thực thi**. Muốn quản lý rủi ro, ta phải biết **thành phần nào đang được dùng, chúng đến từ đâu, ai có quyền thay chúng, bằng chứng nào gắn source với artifact và bản nào thật sự đang chạy**.

Giải pháp không phải đóng băng vĩnh viễn tất cả packages hay tự động nâng lên phiên bản mới nhất. Cần kết hợp **inventory và lockfile để biết đầu vào**, **hash/chữ ký/provenance để xác minh các ranh giới tin cậy**, **SBOM/SCA để phản ứng khi có advisories**, **least-privilege CI/CD để bảo vệ đường phát hành**, và **kiểm thử/canary/monitoring để cập nhật mà không phá hệ thống**. Khi một mắt xích bị nghi xâm nhập, phải xác định artifact digests bị ảnh hưởng, quyền credentials có thể đã lộ và cách khôi phục bằng một chuỗi bằng chứng đáng tin.

Chủ đề này kết nối trực tiếp với nền tảng khoa học máy tính: **đồ thị phụ thuộc và thuật toán duyệt, hàm băm và chữ ký số, logic chính sách, biểu diễn bytes, phiên bản và tính quyết định, tiến trình hệ điều hành, bảo mật kết nối mạng, dữ liệu bền vững và hệ phân tán**. Nắm được nguồn gốc, cập nhật và quyền kiểm soát từng mắt xích giúp xây dựng một hệ thống **không chỉ chạy đúng hôm nay, mà còn có thể chứng minh mình đang chạy gì, cập nhật an toàn và phục hồi khi chuỗi cung ứng gặp sự cố**.
