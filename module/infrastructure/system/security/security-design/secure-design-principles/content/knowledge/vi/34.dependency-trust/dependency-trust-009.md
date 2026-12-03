# Theo dõi vulnerability của dependency

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **lỗ hổng bảo mật của dependency** tạo ra rủi ro ngay cả khi mã nguồn ứng dụng do đội phát triển viết không có lỗi đã biết; phân biệt dependency trực tiếp, gián tiếp, build-time và runtime.
2. Thiết lập kiểm kê thành phần và phiên bản thực tế, kết hợp dependency graph, lockfile, SBOM, container image và hệ thống đã triển khai để biết những sản phẩm nào chịu ảnh hưởng.
3. Theo dõi thông báo lỗ hổng từ nguồn đáng tin, hiểu **CVE, advisory, CVSS, EPSS, KEV**, affected version và giới hạn của công cụ quét tự động.
4. Phân loại ưu tiên xử lý theo **mức độ phơi nhiễm, khả năng khai thác, khả năng đi tới mã dễ tổn thương, tác động và kiểm soát hiện có**, thay vì dựa riêng vào điểm CVSS.
5. Thiết kế quy trình phát hiện → xác minh → khắc phục → kiểm thử → xác nhận sau triển khai; biết xử lý bản vá không có sẵn, ngoại lệ có hạn và sự cố pipeline giám sát.
6. Đưa việc giám sát dependency vào quy trình kiến trúc an toàn: đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, kiểm soát ranh giới tin cậy và giảm bề mặt tấn công.

## 1. Vấn đề: không viết mã lỗi vẫn có thể bị khai thác

Một dịch vụ đăng nhập sử dụng thư viện phân tích token, framework HTTP, thư viện logging và các package phụ thuộc do các thư viện này kéo theo. Đội phát triển kiểm tra kỹ logic phân quyền do mình viết nhưng chưa từng thống kê đầy đủ các phiên bản thư viện có trong container production. Khi một advisory mới công bố lỗ hổng trong package gián tiếp, ứng dụng vẫn có thể bị ảnh hưởng dù không có dòng mã nào được sửa.

**Dependency** là thành phần mã nguồn, thư viện, framework, plugin, runtime, công cụ xây dựng, image nền hoặc dịch vụ được hệ thống sử dụng để chạy hoặc tạo ra sản phẩm. Trong bài học này, “theo dõi vulnerability” nghĩa là **liên tục biết thành phần nào tồn tại, nó có lỗ hổng đã biết nào liên quan, hệ thống của mình có thể bị tác động ra sao và đã xử lý đến đâu**.

Theo dõi không chỉ là chạy lệnh quét một lần trước release. Advisory xuất hiện sau khi phần mềm đã phát hành, dependency có thể thay đổi qua bản rebuild, bản vá có thể được backport không theo số phiên bản dự đoán và một hệ thống có thể tiếp tục chạy image cũ dù repository đã nâng phiên bản.

Trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, đây là vấn đề về **Dependency trust**: mỗi thành phần bên ngoài làm mở rộng tập giả định tin cậy. Để thiết kế an toàn, cần biết phần nào được tin, dữ liệu/quyền nào nó có thể tiếp cận, kiểm soát nào bù đắp được rủi ro và cách ứng phó khi thành phần đó xuất hiện lỗ hổng.

### 1.1. Bốn câu hỏi mà đội kỹ thuật cần trả lời

- **What:** Thành phần cụ thể nào, phiên bản nào, đến từ nguồn nào đang được đưa vào sản phẩm?
- **Where:** Thành phần nằm trong repository, artifact build, container image hay workload thực tế nào; môi trường và chủ sở hữu là ai?
- **So what:** Lỗ hổng có liên quan đến cách hệ thống gọi hoặc cấu hình thành phần không; có đường khai thác khả thi và tác động nào?
- **Now what:** Ai chịu trách nhiệm, làm gì, trước thời điểm nào, kiểm chứng bằng cách nào và khi nào được đóng việc?

Nếu thiếu một câu trả lời, nhiều cảnh báo sẽ trở thành ticket tồn đọng mà không giúp giảm rủi ro thật.

### 1.2. Những loại dependency cần phân biệt

| Loại | Ví dụ | Cách rủi ro thường xuất hiện |
| --- | --- | --- |
| **Trực tiếp (direct)** | Ứng dụng khai báo thư viện HTTP | API dễ tổn thương được gọi trực tiếp |
| **Gián tiếp (transitive)** | Thư viện HTTP kéo theo parser hoặc compression package | Package lỗi nằm sâu trong dependency graph, khó thấy ở manifest |
| **Runtime** | Thư viện được đóng gói vào ứng dụng hoặc container, thư viện hệ điều hành | Có thể bị khai thác trong lúc dịch vụ xử lý request |
| **Build-time / CI** | Compiler plugin, task runner, công cụ code generation | Có thể chạy mã với quyền đọc source hoặc secret của pipeline |
| **Test / development** | Framework kiểm thử, test helper, local CLI | Phơi nhiễm khác production nhưng vẫn đáng quan tâm nếu chạy trong CI có quyền cao |
| **Container / OS** | Base image, package hệ điều hành, runtime trong image | Vẫn tồn tại dù không có trong dependency manifest của ứng dụng |
| **Vendored / copied code** | Mã thư viện được copy vào source hoặc binary đóng gói sẵn | Scanner dựa vào manifest có thể không nhận ra |
| **Service / SDK bên thứ ba** | SDK gửi telemetry, thư viện thanh toán, plugin định danh | Có quyền truy cập dữ liệu và đường đi qua ranh giới tin cậy |

Một thư viện chỉ dùng khi build không phải không có rủi ro: trong CI nó có thể thực thi với quyền upload artifact, ký release hoặc truy cập credential. Ngược lại, không nên tự động kết luận rằng một package có tên trong cache build đã xuất hiện trong artifact production.

## 2. Kiểm kê dependency: biết mình đang chạy gì

### 2.1. Đừng chỉ dựa vào file manifest

File khai báo dependency cho biết **ý định**, còn bản khóa phiên bản, artifact build và thành phần đã triển khai cho biết **điều thực sự được dùng**. Ví dụ, manifest cho phép `library >=2.1 <3.0`, nhưng lockfile ghim `2.4.0`; bản build tuần trước có thể vẫn chứa `2.3.8`, còn container production chạy digest hoàn toàn khác.

Một bản kiểm kê hiệu quả cần đối chiếu:

1. **Repository và lockfile:** dependency trực tiếp/gián tiếp, constraint, repository nguồn, file lock do package manager quản lý.
2. **Build artifact:** package thực sự được đưa vào binary, archive, bundle, image; khác biệt theo target architecture và feature flags.
3. **Image / OS inventory:** các gói phân phối và phiên bản bản vá của distro; image digest, base image đã dùng.
4. **Deployment inventory:** artifact digest nào đang chạy ở production/staging, cluster/region nào, workload owner nào.
5. **Các thành phần phụ trợ:** plugin, sidecar, job theo lịch, công cụ bảo trì và các thành phần không nằm trong pipeline build chính.

Nên sử dụng **định danh bất biến** cho artifact, chẳng hạn container image digest, để tránh kết luận sai từ tag có thể được trỏ lại. Với nhiều bản build của cùng một commit, bản đã triển khai mới quyết định phạm vi ứng phó ngay lúc đó.

### 2.2. SBOM và dependency graph

**Software Bill of Materials (SBOM)** là danh mục các thành phần phần mềm của một artifact hoặc sản phẩm. Một SBOM hữu ích ghi định danh package, phiên bản, nguồn, quan hệ phụ thuộc và liên kết tới artifact tương ứng. Các định dạng được dùng phổ biến gồm **CycloneDX** và **SPDX**; mức độ chi tiết tùy khả năng của công cụ và quy trình.

- **Package URL (purl)** giúp diễn đạt định danh package theo hệ sinh thái, chẳng hạn `pkg:maven/com.example/auth-core@2.4.0` (tên minh họa).
- **CPE** có thể hữu ích khi khớp advisory cho sản phẩm phần mềm/hệ điều hành, nhưng việc ánh xạ CPE ↔ package thực tế đôi khi không chính xác.
- **Hash/digest** của artifact hỗ trợ xác định đúng bản build; bản thân purl hoặc số phiên bản không chứng minh tính toàn vẹn.
- **Dependency graph** cho biết một thành phần bị kéo vào bởi thư viện nào và tác động của việc nâng cấp lên các thành phần khác.

Một SBOM có thể **đầy đủ nhưng sai** nếu được tạo từ manifest và bỏ qua thư viện được đóng gói, hoặc được tạo ở thời điểm khác với artifact phát hành. Vì vậy, cần kiểm soát nguồn tạo SBOM, thời điểm tạo, độ phủ và liên kết SBOM với digest release.

### 2.3. Ví dụ bảng kiểm kê tối thiểu

| Thành phần | Phiên bản/định danh | Quan hệ | Artifact và môi trường | Owner |
| --- | --- | --- | --- | --- |
| `auth-core` | `2.4.0` | Trực tiếp | `identity-api@sha256:...`, production | Identity |
| `token-parser` | `1.8.2` | Gián tiếp qua `auth-core` | Cùng image | Identity |
| `libssl` (bản do distro đóng gói) | Distro package release cụ thể | Hệ điều hành/container | Runtime image, production | Platform |
| `schema-generator` | `5.1.0` | Build-time | CI pipeline phát hành | Developer Platform |

Tên và phiên bản trong bảng đều là dữ liệu **giả định**, không ám chỉ có lỗ hổng thực tế. Trong triển khai thật, liên kết mỗi dòng tới bằng chứng và digest cụ thể; đừng trộn nhiều artifact hoặc nhiều môi trường vào một cờ `affected=true` chung.

### 2.4. Độ phủ kiểm kê là một phép đo cần duy trì

Tỷ lệ “100% repository đã có scanner” không chứng minh 100% dependency production đã được nhìn thấy. Nên theo dõi riêng:

- Tỷ lệ artifact production có SBOM gắn với đúng digest.
- Tỷ lệ package trong artifact có nguồn/phiên bản đủ để đối chiếu advisory.
- Tỷ lệ workload và image đang chạy được nối với owner và release.
- Tỷ lệ dependency không rõ nguồn, bị đóng gói thủ công hoặc không có phiên bản xác định.
- Số artifact/đường build nằm ngoài quy trình chuẩn.

Khi một phần inventory thiếu, ghi rõ **unknown coverage** và ưu tiên bổ sung. Không biến “không quét thấy lỗ hổng” thành “không có lỗ hổng”.

## 3. Lấy thông tin vulnerability từ nguồn phù hợp

Một nguồn duy nhất khó bao phủ hết hệ sinh thái và không phải bản ghi nào cũng cập nhật cùng lúc.

| Nguồn/khái niệm | Giá trị sử dụng | Giới hạn cần hiểu |
| --- | --- | --- |
| **CVE** | Định danh tham chiếu chung cho một lỗ hổng được ghi nhận | Mã CVE không tự chứng minh rằng phiên bản mình dùng bị ảnh hưởng |
| **Security advisory của maintainer/vendor** | Mô tả điều kiện tác động, phiên bản ảnh hưởng, bản sửa và mitigation | Thông tin có thể được chỉnh sửa, bổ sung hoặc rút lại |
| **GHSA / OSV** | Cơ sở advisory hữu ích cho nhiều hệ sinh thái package, có thể chứa affected ranges | Độ bao phủ khác nhau theo hệ sinh thái; cần khớp đúng package/ecosystem |
| **NVD và thông tin CVSS** | Tra cứu, mô tả và đánh giá mức độ kỹ thuật | Dữ liệu có thể chậm/thiếu và không thay thế advisory chính thức |
| **CISA KEV Catalog** | Danh sách lỗ hổng được ghi nhận là đã bị khai thác thực tế theo tiêu chí catalog | Không nằm trong KEV không đồng nghĩa là chưa bị khai thác |
| **EPSS** | Ước lượng xác suất khai thác trong một khoảng thời gian dựa trên mô hình thống kê | Xác suất mô hình không phải kết luận về hệ thống cụ thể |
| **CERT/CSIRT và thông tin nội bộ** | Cảnh báo theo ngành, vùng hoạt động và tình báo phù hợp | Cần xác minh nguồn, thời điểm và phạm vi trước khi hành động |

Các nguồn này có thể thay đổi theo thời gian. Công cụ giám sát nên lưu **thời điểm lấy dữ liệu, nguồn, phiên bản/ID bản ghi và lịch sử thay đổi** để biết vì sao một cảnh báo được tạo hoặc đổi mức độ.

### 3.1. Phân biệt ID, severity và bằng chứng khai thác

- **CVE**: định danh lỗ hổng.
- **CVSS**: đánh giá mức độ nghiêm trọng kỹ thuật theo thước đo và giả định cụ thể; điểm base thường không phản ánh trực tiếp exposure, giá trị tài sản hoặc kiểm soát cục bộ.
- **EPSS**: chỉ số thống kê về khả năng xảy ra khai thác; không mô tả mức thiệt hại nếu khai thác thành công.
- **KEV**: một tín hiệu mạnh rằng lỗ hổng đã có bằng chứng khai thác trong thực tế theo nguồn công bố.
- **Reachability và exploitability tại hệ thống**: cần phân tích mã dễ tổn thương có nằm trong luồng có thể tới hay không, cùng điều kiện cấu hình và môi trường.

Một lỗ hổng CVSS cao trong thư viện hoàn toàn không được đưa vào runtime có thể không phải sự cố production. Ngược lại, lỗi xác thực trên endpoint công khai với CVSS trung bình có thể khẩn cấp trong bối cảnh cụ thể.

### 3.2. Khi có nhiều advisory trùng nhau

Một CVE có thể được tham chiếu bởi nhiều advisory; một advisory có thể mô tả nhiều package hoặc nhiều cách khắc phục. Hệ thống nên lưu:

```text
finding = {
  vulnerability_id: "CVE-EXAMPLE-2026-0001",   # ID minh họa, không phải CVE thực
  advisory_sources: ["vendor-advisory", "OSV"],
  package_identity: "pkg:maven/com.example/token-parser@1.8.2",
  artifact_digest: "sha256:EXAMPLE_DIGEST",
  deployment: "identity-api/prod",
  detected_at: "2026-12-03T03:00:00Z",
  status: "needs_triage"
}
```

Gộp dựa trên **lỗ hổng + thành phần/phiên bản + artifact + phạm vi triển khai** khi cần. Không gộp mọi phát hiện có cùng CVE vào một ticket đã đóng rồi bỏ qua bản build khác vẫn dễ tổn thương.

Các bản ghi có ID khác nhau có thể cùng nói về một lỗi; việc chuẩn hóa cần giữ liên kết nguồn để tránh đánh mất thông tin về affected range và bản sửa.

## 4. Quy trình giám sát liên tục từ phát hiện đến xác nhận

```mermaid
flowchart LR
    A["Manifest / lockfile / SBOM / deployed images"] --> B["Chuẩn hóa component identity"]
    C["Advisory / CVE / vendor / KEV / EPSS"] --> D["Cập nhật nguồn và đối chiếu"]
    B --> D
    D --> E["Finding theo artifact + môi trường"]
    E --> F["Triage: exposure, reachability, impact, controls"]
    F --> G{"Hành động?"}
    G -->|"Vá/nâng cấp"| H["Build + test + deploy"]
    G -->|"Giảm thiểu tạm"| I["Mitigation + hạn xử lý"]
    G -->|"Không ảnh hưởng có bằng chứng"| J["Ghi lý do/VEX"]
    H --> K["Re-scan artifact + xác minh runtime"]
    I --> K
    J --> L["Theo dõi thay đổi advisory"]
    K --> L
    L -. "Advisory hoặc release mới" .-> D
```

Vòng phản hồi rất quan trọng: bản quét hôm qua có thể không phát hiện gì; advisory hôm nay có thể khiến một bản production phát hành từ tháng trước phải xử lý khẩn cấp.

### 4.1. Những thời điểm cần kích hoạt quét

1. **Khi tạo pull request:** thấy rủi ro mới trước khi đưa thay đổi vào nhánh chính.
2. **Khi build artifact:** quét dependency thực tế, thư viện đóng gói, image nền và OS package; xuất SBOM gắn với digest.
3. **Trước phát hành:** chặn những trường hợp vi phạm chính sách đã xác định và có bằng chứng, tránh phát hành artifact không đủ inventory.
4. **Sau triển khai:** đối chiếu artifact đã chạy thực tế với kết quả scan, gồm image cũ hoặc workload ít được thay đổi.
5. **Khi advisory cập nhật:** đánh giá lại **toàn bộ artifact còn triển khai**, không chỉ repository vừa commit.
6. **Theo lịch định kỳ:** nhận biết sự thay đổi nguồn advisory, drift giữa môi trường và thành phần không nằm trong build chuẩn.
7. **Khi có tin về khai thác thực tế:** khởi động truy vấn nhanh để xác định affected asset/owner và áp dụng runbook phù hợp.

Quét quá nhiều lần mà không có quản lý finding khiến người trực quá tải. Mọi alert cần một owner, độ ưu tiên, bằng chứng và hành động dự kiến.

### 4.2. Data model cho một finding có thể xử lý

| Trường | Ý nghĩa |
| --- | --- |
| `finding_id` | ID ổn định để theo dõi cùng một rủi ro qua nhiều lần scan |
| `vulnerability_id` và nguồn | CVE/GHSA/advisory liên quan, thời điểm cập nhật |
| `package_identity` và phiên bản | Hệ sinh thái, package, phiên bản hoặc distro release thực sự |
| `dependency_path` | Package nào kéo dependency gián tiếp vào |
| `artifact_digest`, `environment`, `deployment` | Xác định phần mềm thực sự đang chạy ở đâu |
| `affected_range`, `fixed_version` | Điều kiện ảnh hưởng và phương án sửa từ advisory có nguồn |
| `exposure`, `reachability` | Tác động tới đường gọi thực tế và khả năng tới mã dễ tổn thương |
| `severity_context` | CVSS, EPSS/KEV nếu có, giá trị tài sản, đặc quyền, kiểm soát bù |
| `owner`, `due_at`, `status` | Người xử lý, thời hạn theo chính sách, trạng thái tiến độ |
| `evidence` | Bản quét, advisory, kiểm thử, PR, digest sửa, quyết định ngoại lệ |

Không đưa secrets hoặc dữ liệu nhạy cảm trong log scan, ticket và dashboard. Quyền đọc sơ đồ dependency và danh sách vulnerability cũng cần kiểm soát: chúng có thể tiết lộ thành phần và bề mặt tấn công của hệ thống.

## 5. Đối chiếu phiên bản và điều kiện ảnh hưởng cho đúng

### 5.1. “Có tên package” chưa đủ xác nhận affected

Để kết luận một finding liên quan, cần kiểm tra đồng thời:

- **Đúng hệ sinh thái và package:** tên gần giống giữa Maven, npm, PyPI, distro package có thể là những thành phần khác nhau.
- **Đúng phiên bản:** lockfile và artifact thực tế; cách so sánh version phải theo hệ sinh thái/distro, không suy luận từ chuỗi đơn giản.
- **Đúng khoảng ảnh hưởng (affected range):** một lỗi có thể chỉ xảy ra trong vài nhánh phiên bản.
- **Đúng hình thức đóng gói:** phần mã có thể đã được patch hoặc backport bởi distributor dù số phiên bản gốc trông cũ.
- **Đúng điều kiện cấu hình và tính năng:** lỗ hổng chỉ kích hoạt khi bật parser mode, feature cụ thể, module hay endpoint nào đó.
- **Đúng lớp sử dụng:** build tool, test-only, runtime package và hệ điều hành có đường khai thác và mức tác động khác nhau.

Ví dụ, một scanner báo thư viện bản gốc `2.4.0` nhưng image đang dùng bản distro có suffix sửa lỗi. Không được tự ý đóng finding chỉ vì “distro đã sửa”; cần đối chiếu **security advisory/patch metadata của distro cụ thể** và kiểm tra artifact.

### 5.2. Lỗi trong dependency gián tiếp

```text
identity-api
  └─ auth-core 2.4.0      (dependency trực tiếp)
       └─ token-parser 1.8.2  (dependency gián tiếp)
            └─ byte-decoder 0.9.1
```

Giả định advisory cho biết `token-parser 1.8.2` ảnh hưởng và `1.8.4` đã sửa. Không chỉ sửa danh sách trực tiếp vì `token-parser` không được khai báo ở manifest. Cần:

1. Tìm **dependency path** đưa `token-parser` vào.
2. Kiểm tra `auth-core` phiên bản mới có kéo phiên bản đã sửa không.
3. Nếu dùng override/resolution trực tiếp, xem xét tính tương thích, khóa phiên bản, phạm vi override và rủi ro xung đột.
4. Rebuild artifact, đối chiếu lockfile/SBOM và kiểm thử chức năng xác thực.
5. Xác nhận **production đang chạy digest mới**, không chỉ PR đã merge.

Không dùng các phiên bản minh họa này làm kết luận về lỗ hổng thật; khi vận hành luôn tra advisory đúng package và đúng thời điểm.

### 5.3. False positive, false negative và VEX

**False positive** có thể xảy ra khi công cụ khớp nhầm CPE, đánh đồng distro package với upstream, áp range sai hoặc không nhận biết bản backport. **False negative** xảy ra khi inventory thiếu thư viện, advisory chưa có dữ liệu hoặc công cụ chưa hỗ trợ hệ sinh thái.

**VEX (Vulnerability Exploitability eXchange)** có thể mô tả trạng thái ảnh hưởng của một sản phẩm đối với lỗ hổng, chẳng hạn affected, not affected, fixed hoặc under investigation tùy định dạng. Một tuyên bố “not affected” cần bằng chứng: mã dễ tổn thương không có trong artifact, nhánh mã không thể tới trong điều kiện vận hành đã chứng minh, hoặc đã được vá bằng bản patch khác.

VEX **không phải nhãn miễn trừ vĩnh viễn**. Khi cấu hình, feature flag, thành phần hoặc advisory đổi, đánh giá lại kết luận. Nếu chưa chắc chắn, nên giữ trạng thái điều tra thay vì âm thầm bỏ finding.

## 6. Triage theo rủi ro thực tế

### 6.1. Năm nhóm tiêu chí

1. **Exposure:** endpoint internet-facing, dịch vụ nội bộ, chỉ chạy trong build, có dữ liệu đầu vào không tin cậy không?
2. **Exploit maturity và tín hiệu thực tế:** có mã khai thác công khai, có ghi nhận bị khai thác, xuất hiện trong KEV hay có chỉ báo tấn công liên quan không?
3. **Reachability và cấu hình:** mã dễ tổn thương có trong artifact, được gọi theo luồng hiện tại và có điều kiện kích hoạt không? Bằng chứng reachability đáng tin ở mức nào?
4. **Impact:** đánh cắp dữ liệu, chiếm quyền, sửa dữ liệu, từ chối dịch vụ; đặc quyền của process và giá trị tài sản ảnh hưởng?
5. **Các kiểm soát đang có:** cô lập mạng, sandbox, validation, rate limit, ít đặc quyền, monitoring, secret management và khả năng vá nhanh?

Phân tích reachability có giới hạn: không thấy lời gọi trong trace hoặc static call graph **không chứng minh** nhánh mã không thể chạy. Reflection, dynamic loading, plugin, một đường vào hiếm hoặc dữ liệu do attacker kiểm soát có thể vượt khỏi dữ liệu quan sát.

### 6.2. Ma trận ưu tiên minh họa

| Tình huống | Tín hiệu | Ưu tiên tham khảo | Hướng hành động |
| --- | --- | --- | --- |
| Parser có lỗ hổng RCE, endpoint công khai tiếp nhận dữ liệu không tin cậy, có khai thác thực tế | Exposure cao, tác động nghiêm trọng | **Khẩn cấp** | Kích hoạt ứng phó, giảm phơi nhiễm, nâng cấp/vá và kiểm chứng production |
| Thư viện lỗi xác thực trong API nội bộ có dữ liệu nhạy cảm | Đường gọi có thể đạt, đặc quyền lớn | **Cao** | Xác minh phạm vi, triển khai bản sửa ưu tiên, xem lại ranh giới truy cập |
| Package build-time có lỗ hổng chạy lệnh khi đọc input từ PR ngoài | CI có thể chạy với quyền/secrets | **Cao** dù không nằm trong runtime | Khóa đặc quyền CI, cách ly build và cập nhật |
| Thành phần có CVSS cao nhưng không nằm trong artifact production | Chưa có đường phơi nhiễm production | **Điều tra/xác minh** | Sửa inventory và lưu bằng chứng; đánh giá môi trường khác |
| Thư viện lỗi DoS chỉ nằm trên route test không triển khai | Reachability production chưa thấy | **Theo dõi có bằng chứng** | Xác nhận build/deploy, vẫn vá trong chu kỳ thích hợp |
| Package đã được distro backport patch và có advisory xác thực | Scanner có thể báo sai upstream version | **Không bị ảnh hưởng theo bằng chứng** | Lưu evidence, kiểm tra lại khi nguồn hoặc image thay đổi |

Mức độ trong bảng chỉ để học cách ra quyết định, **không phải SLA hoặc chính sách tổ chức**. Một sự kiện có dấu hiệu xâm nhập cần chuyển thành quy trình incident riêng, dù scanner chưa tạo cảnh báo CVE.

### 6.3. Từ điểm số sang quyết định

Không nên đặt công thức đơn giản kiểu `priority = CVSS * exposure` rồi coi kết quả là sự thật. Có thể xây một **ma trận có giải thích**:

```text
Prioritize(finding):
    if confirmed_exploitation_in_our_environment:
        return INCIDENT_RESPONSE
    if known_exploited_or_credible_active_exploit and
       exposed_and_affected:
        return URGENT_REMEDIATION
    if critical_business_asset and reachable_high_impact_path:
        return HIGH_PRIORITY
    if evidence_proves_not_affected:
        return DOCUMENT_AND_RECHECK
    if inventory_or_impact_uncertain:
        return INVESTIGATE_WITH_DEADLINE
    return SCHEDULED_REMEDIATION
```

Các biến như `credible_active_exploit`, `affected` và `exposed` phải được định nghĩa bằng nguồn và cách kiểm chứng. Khi các bằng chứng mâu thuẫn, ghi rõ điều chưa chắc, người quyết định và hạn xác minh; không hạ mức ưu tiên chỉ để vượt qua cổng CI.

## 7. Khắc phục: thay đổi đúng chỗ, xác minh đúng artifact

### 7.1. Thứ tự lựa chọn xử lý

- **Cập nhật tới phiên bản đã sửa** theo advisory phù hợp và kiểm thử tương thích.
- **Nâng cấp dependency cha** để loại bỏ phiên bản gián tiếp dễ tổn thương.
- **Dùng patch/backport được xác minh** khi distro/vendor cung cấp, kèm bằng chứng đúng artifact.
- **Loại bỏ dependency hoặc tính năng không cần thiết** để giảm bề mặt tấn công.
- **Giảm thiểu tạm thời**: chặn đường vào dễ tổn thương, giới hạn feature hoặc định dạng input, giảm quyền process, segment mạng, WAF/rate limit tùy loại lỗi.
- **Thay thế thư viện/thiết kế** nếu dependency không còn được duy trì hoặc không có con đường vá tin cậy.

Mitigation chỉ giảm rủi ro trong phạm vi kiểm chứng, không tự biến lỗ hổng thành “đã sửa”. Với lỗi thực thi mã qua input phức tạp, WAF không đủ làm bằng chứng loại bỏ nguy cơ; cần xác nhận điều kiện khai thác và kiểm soát theo từng lớp.

### 7.2. Không vá bằng cách phá vỡ tính xác thực của nguồn

Bản vá tải từ một URL không xác minh có thể nguy hiểm hơn lỗ hổng hiện tại. Dùng nguồn phát hành được tin cậy, repository cấu hình đúng, xác minh checksum/chữ ký hoặc provenance khi được hỗ trợ; quản lý registry mirror và token tải package theo đặc quyền tối thiểu.

Không sửa thủ công package bên trong container đang chạy rồi coi như đã khắc phục. Làm vậy phá tính tái lập và khiến artifact không còn khớp với SBOM/khóa phiên bản. Ưu tiên cập nhật nguồn khai báo, lockfile, rebuild, ký/xác minh artifact theo chính sách và triển khai digest mới.

### 7.3. Kiểm thử sau bản vá

Đối với dịch vụ xác thực, nâng thư viện có thể thay đổi semantics token parsing, thời gian hết hạn hoặc xử lý signature. Cần kiểm thử:

1. **Positive:** yêu cầu hợp lệ hoạt động đúng.
2. **Negative:** token sai chữ ký, sai audience/issuer, hết hạn, thuật toán không cho phép và boundary conditions đều bị từ chối theo policy.
3. **Regression:** luồng nghiệp vụ, latency, retry, tương thích với producer/consumer và khôi phục từ lỗi.
4. **Security regression:** đường khai thác mô phỏng hoặc test case theo advisory không còn gây hành vi dễ tổn thương.
5. **Artifact verification:** SBOM và kết quả scan của image mới cho thấy thành phần đã thay đổi hoặc backport chính xác.
6. **Deployment verification:** phiên bản/digest đang chạy thực sự là bản đã kiểm tra; không còn pod hoặc job nền chạy bản cũ trong phạm vi xử lý.

Một PR nâng dependency được merge **không đồng nghĩa production đã an toàn**. Cần theo dõi rollout, canary, việc tự phục hồi instance và những bản chạy cũ ít được cập nhật.

## 8. Tích hợp giám sát vào CI/CD và vận hành

### 8.1. Chính sách cổng kiểm soát nên thực dụng và kiểm chứng được

Một policy có thể yêu cầu:

- PR thêm dependency mới phải có nguồn, license/policy phù hợp và quét theo mức độ rủi ro.
- Build release phải tạo hoặc đính kèm SBOM liên kết với artifact digest.
- Finding khẩn cấp/cao **mới được đưa vào** phải có xử lý hoặc quyết định ngoại lệ được phê duyệt.
- Bản đã phát hành tiếp tục được rà soát khi advisory có thay đổi.
- Scanner lỗi hoặc không có dữ liệu được coi là **không đánh giá được**, không tự động chuyển thành “pass”.

Không nhất thiết chặn mọi PR vì một finding cũ chưa xử lý trong nhánh không bị tác động; nhưng quy định về baseline/ngoại lệ phải công khai, đo lường được và có owner. Những thay đổi tăng exposure của dependency cũ cần được đánh giá lại dù phiên bản package không đổi.

### 8.2. Ví dụ pipeline ở mức logic

```yaml
# Cấu hình minh họa vendor-neutral, không phải cú pháp của một CI cụ thể.
pipeline:
  stages:
    - resolve_locked_dependencies
    - build_artifact
    - generate_sbom_from_artifact
    - scan_dependencies_and_os_packages
    - correlate_with_deployed_inventory
    - risk_policy_check
    - security_regression_test
    - sign_and_publish_artifact
  rules:
    on_scan_unavailable: block_release_or_require_approved_exception
    on_unknown_inventory: investigate_before_release
    on_new_urgent_finding: block_until_remediated_or_authorized
  outputs:
    - artifact_digest
    - sbom_reference
    - signed_scan_result_reference
    - finding_ids_and_owners
```

Cấu hình trên diễn đạt **ý định kiểm soát**. Cách hiện thực cụ thể khác nhau theo CI, hệ sinh thái và mức độ rủi ro; phải xác minh rằng việc tạo SBOM và scan diễn ra trên đúng artifact, pipeline không dùng token có quyền rộng và kết quả không thể bị sửa để tự vượt qua cổng kiểm tra.

### 8.3. Giám sát production sau khi deploy

Cần có một đường đi để trả lời câu hỏi: **“CVE mới công bố vừa rồi có ảnh hưởng tới những image nào đang chạy không?”**. Việc này đòi hỏi gắn dependency inventory với deployment inventory và owner.

Ví dụ truy vấn về mặt khái niệm:

```text
SELECT workload, environment, region, image_digest, owner
FROM deployed_artifacts
WHERE image_digest IN (
    SELECT artifact_digest
    FROM vulnerability_findings
    WHERE vulnerability_id = 'CVE-EXAMPLE-2026-0001'
      AND affected = TRUE
);
```

Tên bảng, ID minh họa và cú pháp chỉ phục vụ giải thích; hệ thống thật có thể dùng graph, API scanner và inventory của nền tảng. Điều quan trọng là kết quả **không chỉ trả tên repository**, mà xác định workload thực sự cần xử lý và ai có trách nhiệm.

## 9. Bảo vệ chính hệ thống quét và nguồn advisory

Công cụ quét là thành phần của chuỗi cung ứng và có thể truy cập mã nguồn, manifest, SBOM, registry, artifact và dữ liệu topology. Vì vậy cần threat model cho cả pipeline quét.

### 9.1. Các ranh giới tin cậy

```mermaid
flowchart LR
    SRC["Repo + lockfile"] --> CI["CI build có quyền giới hạn"]
    CI --> ART["Artifact + SBOM theo digest"]
    ART --> SCAN["Scanner / matching engine"]
    FEED["Advisory feeds"] --> SCAN
    SCAN --> F["Finding store"]
    DEP["Deployed inventory"] --> F
    F --> TRIAGE["Owner / Security triage"]
    TRIAGE --> ACTION["PR, mitigation, rollout"]
    ACTION -. "re-scan + verify" .-> SCAN
```

Rủi ro không chỉ ở package bị quét, mà còn ở cách scanner chạy:

- Nếu scanner chạy script cài package hoặc code từ PR không đáng tin với secret CI, attacker có thể lấy credential.
- Nếu bản quét cần đăng nhập registry, token phải có scope đọc tối thiểu và không được in vào log.
- Nếu feed bị giả mạo hoặc kết quả scan không xác thực, tổ chức có thể vá sai hoặc bỏ qua finding nghiêm trọng.
- Nếu hệ thống finding cho phép bất kỳ contributor nào đánh dấu `not_affected`, cổng kiểm soát có thể bị bypass.
- Nếu kết quả SBOM bị ghép nhầm với artifact, báo cáo “không có lỗi” có thể là báo cáo của bản build khác.

### 9.2. Các lớp phòng vệ

1. **Cách ly workload không tin cậy:** quét/giải nén artifact trong môi trường giới hạn, tránh thực thi mã untrusted không cần thiết.
2. **Nguồn xác thực:** tải advisory qua kênh tin cậy; lưu metadata nguồn và thời điểm, kiểm tra tính nhất quán.
3. **Quyền tối thiểu:** token chỉ đọc, tách secret của build/release, tránh cấp quyền publish hoặc deploy cho job chỉ làm inventory.
4. **Tính toàn vẹn bằng chứng:** liên kết scan result với commit/artifact digest, có audit sửa trạng thái và ngoại lệ.
5. **Quan sát pipeline:** cảnh báo khi feed quá cũ, scan bị lỗi, coverage giảm, SBOM thiếu, finding không có owner hoặc webhook gián đoạn.
6. **Phòng vệ khi thiếu dữ liệu:** biểu diễn trạng thái `UNKNOWN` / `SCAN_FAILED`, không diễn giải là `NO_VULNERABILITIES`.

## 10. Ví dụ end-to-end: advisory mới cho thư viện token

### 10.1. Bối cảnh giả định

Dịch vụ `identity-api` có API công khai, chứa `auth-core 2.4.0` phụ thuộc vào `token-parser 1.8.2`. Một advisory giả định thông báo rằng những bản `token-parser` từ `1.8.0` đến trước `1.8.4` có lỗi xác minh token trong một chế độ cấu hình cụ thể; `1.8.4` đã sửa.

Các số phiên bản và tình huống **chỉ để minh họa**, không phải advisory thực tế.

### 10.2. Dòng thời gian xử lý

| Mốc | Bằng chứng/nhận định | Hành động |
| --- | --- | --- |
| **T0: Advisory xuất hiện** | Nguồn thông báo range ảnh hưởng, điều kiện cấu hình và bản sửa | Đồng bộ feed, tạo finding, không tự đoán mức khẩn cấp |
| **T1: Match inventory** | SBOM của một image production chứa `token-parser 1.8.2` qua `auth-core` | Tìm owner, deployment, vùng, số instance |
| **T2: Triage** | Endpoint công khai; token parser được gọi trong xác thực; cấu hình có thể phù hợp điều kiện lỗi | Nâng ưu tiên, đánh giá dấu hiệu khai thác và biện pháp cô lập |
| **T3: Mitigate** | Có thể giới hạn input/mode hoặc chặn một luồng rủi ro theo advisory | Giảm exposure có kiểm thử, không tắt bước xác thực |
| **T4: Fix** | Parent dependency nâng bản đã sửa hoặc override có kiểm soát | Tạo PR, cập nhật lockfile, review và build |
| **T5: Verify** | Unit/security tests đạt, SBOM image mới chỉ ra version sửa | Canary, kiểm tra kết quả auth và rollback an toàn |
| **T6: Close** | Mọi workload trong phạm vi chạy digest mới, không còn image cũ bị ảnh hưởng | Đính kèm bằng chứng, đóng finding, tiếp tục theo dõi advisory |

**Sai lầm thường gặp:** thấy bản parser mới trong lockfile rồi đóng ticket ở T4. Có thể staging đã cập nhật nhưng production vẫn đang chạy image cũ; hoặc một cron job khác chứa phiên bản cũ nhưng không được inventory.

### 10.3. Khi chưa thể nâng dependency

Nếu bản sửa chưa có hoặc gây incompatibility nghiêm trọng, hãy tạo **mitigation có thời hạn**, gồm:

- Chính xác đường gọi hoặc feature bị ảnh hưởng và lý do tạm thời chưa vá được.
- Thay đổi cấu hình để vô hiệu tính năng nguy hiểm theo advisory, hoặc giới hạn đường vào với kiểm thử cụ thể.
- Kiểm soát bù: ít đặc quyền, giới hạn mạng, rate limit, giám sát dấu hiệu bất thường, không xem một lớp là bảo đảm tuyệt đối.
- Owner, người phê duyệt rủi ro, hạn hết hiệu lực, ngày đánh giá lại và trigger xử lý khẩn cấp.
- Điều kiện để quay lại phương án sửa triệt để, kết quả thử nghiệm và kế hoạch theo dõi.

Không áp dụng `allow all`, tắt kiểm tra chữ ký token hoặc bỏ xác thực chỉ để tiếp tục vận hành khi patch lỗi. Một tình huống availability khó khăn cần được xử lý trong phạm vi những trạng thái **đã được chứng minh an toàn**.

## 11. Trạng thái finding, ngoại lệ và bằng chứng đóng

### 11.1. Vòng đời đề xuất

```mermaid
stateDiagram-v2
    [*] --> Detected
    Detected --> Investigating: Có owner
    Investigating --> Affected: Xác nhận ảnh hưởng
    Investigating --> NotAffected: Bằng chứng không ảnh hưởng
    Investigating --> Mitigated: Đã giảm rủi ro tạm thời
    Affected --> FixInProgress: Lập kế hoạch vá
    Mitigated --> FixInProgress: Tiếp tục sửa
    FixInProgress --> Verification: Có artifact sửa
    Verification --> Resolved: Production xác minh hoàn tất
    Verification --> FixInProgress: Test/rollout thất bại
    NotAffected --> Monitored: Ghi lý do, theo dõi advisory
    Resolved --> Monitored: Theo dõi tái xuất hiện
```

Ngoại lệ chấp nhận rủi ro nên có trạng thái riêng, tránh gộp vào `Resolved`. Một finding đã mitigation vẫn có thể **còn tồn tại vulnerability**; trạng thái và mức rủi ro còn lại phải được hiển thị chính xác.

### 11.2. Hồ sơ ngoại lệ nên có gì?

| Trường | Nội dung |
| --- | --- |
| Finding và artifact | Vulnerability ID, package, phiên bản, digest, deployment |
| Lý do | Vì sao chưa thể xử lý đúng hạn; có bị ảnh hưởng thực tế không |
| Mức rủi ro còn lại | Exposure, impact, exploit signal và các giả định |
| Kiểm soát bù | Cấu hình giới hạn, cô lập, giám sát, thử nghiệm tác động |
| Owner/người phê duyệt | Người chịu trách nhiệm khắc phục và người được quyền chấp nhận rủi ro |
| Hạn hết hiệu lực | Ngày đánh giá lại và điều kiện cần thực hiện trước hạn |
| Trigger mở lại | Advisory đổi, có khai thác thực tế, thay đổi config hoặc deployment |
| Bằng chứng | Link bản quét, test, ticket, ADR hoặc mô hình đe dọa |

“Không có thời gian xử lý” không đủ để biến finding thành không ảnh hưởng. Ngoại lệ không nên kéo dài không giới hạn vì scanner vẫn hiển thị cảnh báo cũ.

### 11.3. Đóng finding khi nào?

Cần nêu rõ **loại kết luận**:

- **Fixed:** artifact đã sử dụng bản sửa/patch phù hợp và production đã triển khai, kiểm thử đạt.
- **Not affected:** có bằng chứng chắc chắn rằng artifact/sử dụng/config không chịu ảnh hưởng; ràng buộc phạm vi và lần đánh giá.
- **Mitigated, pending fix:** kiểm soát bù đã triển khai nhưng còn rủi ro; không đánh dấu là đã sửa.
- **Risk accepted:** ngoại lệ đã được phê duyệt và còn hiệu lực; tự hết hạn hoặc đánh giá lại khi điều kiện đổi.
- **False positive:** scanner khớp sai package/version/distro; lưu bằng chứng và cách tái xác minh.

Lưu trạng thái theo artifact và phạm vi. Một version đã sửa trong môi trường A không tự đóng finding của môi trường B vẫn chạy build khác.

## 12. Đo hiệu quả chương trình theo dõi dependency

| Chỉ số | Tác dụng | Sai lệch cần tránh |
| --- | --- | --- |
| **Inventory/SBOM coverage** | Biết tỉ lệ artifact có thể đối chiếu advisory | Đếm repo thay vì artifact production |
| **Mean time to detect** | Đo thời gian từ khi advisory khả dụng tới khi tìm thấy hệ thống chịu ảnh hưởng | Nguồn advisory khác nhau về thời điểm công bố |
| **Mean time to triage** | Đo tốc độ có owner và quyết định xác minh | Ticket gắn owner nhưng không ai đánh giá |
| **Mean time to remediate** | Đo thời gian từ finding đến khi production hết ảnh hưởng | Đóng ticket lúc merge PR |
| **Overdue findings by risk** | Phát hiện rủi ro tồn đọng theo mức phơi nhiễm | Dùng mỗi CVSS bỏ qua context |
| **Exception age and count** | Theo dõi ngoại lệ có hạn và nguy cơ bị quên | Tự gia hạn hàng loạt |
| **Scanner/feed freshness** | Phát hiện pipeline bị mù hoặc lỗi đồng bộ | Không có finding khi feed ngừng cập nhật |
| **Reopen rate** | Thấy lỗ hổng tái xuất hiện qua rollback/rebuild/nhánh cũ | Gộp mọi artifact vào cùng một finding đã đóng |

Không đặt SLA số ngày tùy tiện cho mọi tổ chức. Đội kỹ thuật nên định nghĩa deadline theo mức rủi ro, đặc thù vận hành và yêu cầu áp dụng, sau đó theo dõi việc **đạt được trạng thái an toàn có bằng chứng**. Với dấu hiệu khai thác đang diễn ra, quy trình ứng phó sự cố có thể cần hành động ngay trước khi hoàn tất triage thông thường.

## 13. Những sai lầm phổ biến và cách sửa

| Dấu hiệu | Tại sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| “Không có CVE nên package an toàn” | Chưa được công bố hoặc chưa được quét không đồng nghĩa không có lỗi | Duy trì threat model, cập nhật, kiểm soát giảm tác động và giám sát runtime |
| Chỉ quét manifest | Bỏ sót transitive, vendored code, OS package và artifact cũ | Quét lockfile, artifact, SBOM và deployment inventory |
| Đếm mọi finding CVSS cao như nhau | Không phản ánh exposure, reachability và tác động thực | Triage theo rủi ro với bằng chứng |
| Sửa trên branch nhưng không deploy | Workload production vẫn chạy binary/image cũ | Đối chiếu digest và re-scan sau triển khai |
| “Có WAF nên đã fixed” | Chặn một đường khai thác không xóa lỗ hổng | Ghi mitigated, kiểm thử phạm vi, lập kế hoạch sửa |
| Tắt scanner khi có quá nhiều cảnh báo | Mất phát hiện advisory mới | Dedup, ưu tiên theo rủi ro, quản lý baseline và ngoại lệ |
| Quét lỗi nhưng pipeline báo xanh | Người vận hành nhầm unknown thành không có lỗ hổng | Phân biệt kết quả quét không khả dụng và sạch |
| Lockfile cập nhật nhưng version trong image không đổi | Có thể cache build, đóng gói khác hoặc deployment cũ | Ràng buộc scan với digest và kiểm tra runtime |
| Nâng thư viện authentication mà không thử deny paths | Có thể mở rộng quyền hoặc phá hành vi xác thực | Kiểm thử security regression và invariant |
| Ngoại lệ không ngày hết hạn | Rủi ro không được xem xét lại | Owner, scope, hạn đánh giá, trigger và evidence |
| Gửi SBOM/finding công khai | Tiết lộ topology và phiên bản dễ bị khai thác | Giới hạn quyền xem, export và thời gian lưu |
| Công cụ quét có quyền publish production | Một lỗi trong scanner có thể làm lộ secret hoặc sửa release | Cách ly, token đọc tối thiểu và bảo vệ provenance |

## 14. Bài tập thực hành: phụ thuộc gián tiếp trong dịch vụ API

**Bối cảnh giả định:** một ứng dụng học trực tuyến có API ghi kết quả bài kiểm tra, worker chấm điểm và job báo cáo hàng tháng. API production đang chạy image `grade-api@sha256:old`; repository đã nâng dependency cha nhưng image chưa được triển khai. Advisory mới cho một package gián tiếp chỉ ra lỗi parsing dữ liệu, có bản sửa. Một scanner khác lại báo thêm lỗi trên OS package có thể đã được distro backport.

**Nhiệm vụ:**

1. Xác định ba nguồn chứng cứ tối thiểu để biết API, worker và job báo cáo nào đang chứa package ảnh hưởng.
2. Xếp ưu tiên xử lý giữa API công khai, worker chỉ nhận message nội bộ và job báo cáo theo tháng; nêu những thông tin còn thiếu để kết luận.
3. Đề xuất các bước xử lý phụ thuộc gián tiếp và xác minh sau rollout.
4. Phân biệt finding thật, backport đã sửa và false positive từ bản quét.
5. Thiết kế cách xử lý khi scanner ngừng đồng bộ advisory đúng lúc có thông báo lỗ hổng mới.

### 14.1. Hướng giải tham khảo

**Bước 1 — Xác định phạm vi:** dùng inventory repository/lockfile và dependency graph, SBOM của mỗi artifact theo digest, cùng bảng deployment chứng minh image nào thực sự chạy. Job hàng tháng có thể không chạy khi quan sát nhưng vẫn dùng artifact cũ; phải kiểm kê cả scheduler và image của job.

**Bước 2 — Phân loại:** API nhận dữ liệu không tin cậy có thể có exposure cao, nhưng cần xác minh đường parser được gọi và điều kiện khai thác. Worker nội bộ vẫn có thể nhận dữ liệu do API đưa vào; ranh giới nội bộ không tự loại rủi ro. Job tháng có thể có quyền rộng hoặc xử lý dữ liệu đặc biệt, không được mặc định ưu tiên thấp chỉ vì tần suất ít.

**Bước 3 — Khắc phục:** tìm dependency path, nâng thư viện cha hoặc dùng resolution có kiểm soát; cập nhật lockfile, build và tạo SBOM mới. Kiểm thử input độc hại mô phỏng, nghiệp vụ chấm điểm, authorization và dữ liệu báo cáo. Triển khai từng cohort, đối chiếu image digest đang chạy và scan lại.

**Bước 4 — Distro backport:** xác định tên package, OS release, package revision và security advisory của distro. Nếu bản phân phối đã tích hợp patch, ghi bằng chứng và trạng thái thích hợp; không đóng chỉ dựa vào thông tin không kiểm chứng của một cuộc thảo luận.

**Bước 5 — Lỗi scanner:** nâng cảnh báo “feed stale/scan failed”, duy trì inventory hiện hành, tra nguồn advisory khác đã được phê duyệt, đưa quy trình triage thủ công có owner và hạn xử lý. Không đánh dấu “không có vulnerability” khi pipeline không có dữ liệu.

### 14.2. Câu hỏi mở rộng

Giả sử một thư viện chứa lỗ hổng thật nhưng code path khó tới từ request bình thường. Đội sản phẩm muốn gắn `not affected` vĩnh viễn để giảm số ticket. Bạn cần yêu cầu bằng chứng gì?

Gợi ý: xác định package và artifact; phân tích code path theo cấu hình, feature flags, reflection, plugin và dữ liệu không tin cậy; minh họa kiểm thử cho các điều kiện liên quan; ghi phạm vi và thời điểm kết luận. Nếu package được nâng cấp, bật tính năng mới hoặc advisory thay đổi, phải **đánh giá lại**.

## 15. Checklist khi vận hành giám sát vulnerability của dependency

- [ ] Có owner và danh sách artifact đang triển khai, gồm runtime, build-time, OS package và dependency gián tiếp.
- [ ] Lockfile và SBOM gắn đúng digest build; phát hiện được thư viện vendored hoặc thành phần thiếu định danh.
- [ ] Advisory được lấy từ nhiều nguồn phù hợp, lưu thời điểm đồng bộ và hỗ trợ cập nhật finding khi nguồn thay đổi.
- [ ] Matching kiểm tra đúng package, hệ sinh thái, affected range, distro patch và điều kiện cấu hình.
- [ ] CVSS, EPSS, KEV được dùng đúng vai trò; ưu tiên xét thêm exposure, reachability, impact và privilege.
- [ ] Có phân biệt `affected`, `not_affected`, `mitigated`, `fixed`, `under_investigation` với bằng chứng cụ thể.
- [ ] CI kiểm tra thay đổi dependency, nhưng production vẫn được rà soát khi advisory công bố sau phát hành.
- [ ] Pipeline quét dùng quyền tối thiểu, được cách ly, bảo vệ provenance và không in secret ra log.
- [ ] Mọi finding có chủ sở hữu, thời hạn theo rủi ro, trạng thái, liên kết advisory và phương án xử lý.
- [ ] Mitigation được kiểm thử, giới hạn phạm vi và theo dõi tới khi có bản sửa; không tự coi là fixed.
- [ ] Nâng cấp đi kèm security regression, kiểm tra behavior và xác nhận image/workload đang chạy.
- [ ] Ngoại lệ có phê duyệt, thời hạn, điều kiện mở lại và rủi ro còn lại được ghi nhận rõ.
- [ ] Scanner lỗi, feed quá cũ hoặc SBOM thiếu được thể hiện là điểm mù cần xử lý.
- [ ] Quy trình sự cố có đường kích hoạt riêng khi có bằng chứng bị khai thác, kể cả chưa hoàn tất quét định kỳ.
- [ ] Đã đo độ phủ, thời gian phát hiện/khắc phục, finding quá hạn và tỷ lệ tái xuất hiện sau deploy.

## Kết luận

**Theo dõi vulnerability của dependency** là quy trình liên tục quản lý sự tin cậy vào những thành phần mà hệ thống sử dụng. Giá trị nằm ở việc kết nối **thành phần và phiên bản thực tế → advisory → điều kiện ảnh hưởng → rủi ro tại môi trường → hành động → bằng chứng khắc phục**. Khi inventory, SBOM, quét liên tục, triage dựa trên ngữ cảnh, kiểm thử bản sửa và giám sát production được thiết kế cùng các ranh giới tin cậy, đội kỹ thuật có thể xử lý lỗ hổng kịp thời mà không đánh đổi an toàn lấy một dashboard “sạch”. Cách tiếp cận này cụ thể hóa đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ trong thiết kế hệ thống.
