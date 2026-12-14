# Phân biệt bảo mật pipeline với quét bảo mật ứng dụng

Trong DevSecOps, **bảo mật pipeline CI/CD** và **quét bảo mật ứng dụng** thường xuất hiện trong cùng một quy trình, nhưng chúng bảo vệ những đối tượng khác nhau. Bảo mật pipeline bảo vệ con đường đưa thay đổi từ kho mã nguồn qua các bước kiểm thử, build và phát hành đến môi trường chạy. Quét bảo mật ứng dụng tìm điểm yếu trong chính phần mềm được phát triển, các thành phần mà phần mềm sử dụng và hành vi của ứng dụng khi chạy.

Trong phần Tổng quan này của module `DEVSECOPS_PIPELINE_SECURITY`, phạm vi học tập là: **bảo vệ toàn bộ pipeline CI/CD từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành**. Trọng tâm là ranh giới tin cậy, đặc quyền tối thiểu, kiểm chứng nguồn gốc bản dựng, security gate và kiểm toán bước triển khai. Vì vậy, khi phân loại một biện pháp bảo mật, cần hỏi biện pháp đó đang bảo vệ chuỗi tạo và phát hành phần mềm hay đang tìm lỗ hổng bên trong phần mềm.

## 1. Bảo mật pipeline CI/CD bảo vệ điều gì?

Pipeline CI/CD là một chuỗi hoạt động tự động. Một thay đổi có thể đi qua kho mã nguồn, tệp định nghĩa workflow, hệ thống điều phối CI, runner, công cụ build, dependency, kho lưu trữ artifact và hệ thống triển khai. Mỗi thành phần có thể đọc dữ liệu, thực thi mã hoặc cấp quyền cho thành phần kế tiếp. Nếu một mắt xích bị chiếm quyền, kẻ tấn công có thể thay đổi kết quả build, lấy cắp thông tin xác thực hoặc đưa artifact không đáng tin cậy vào môi trường production.

Bảo mật pipeline tập trung bảo vệ **tính toàn vẹn, tính xác thực và quyền hạn của chuỗi này**. Nó trả lời các câu hỏi như:

- Ai được phép thay đổi workflow và điều kiện phát hành?
- Mã từ pull request hoặc nguồn không đáng tin cậy được chạy trong môi trường nào?
- Runner có thể truy cập những mạng, kho dữ liệu và thông tin xác thực nào?
- Token và secret được cấp cho job nào, trong bao lâu và với quyền gì?
- Artifact phát hành có gắn với đúng commit, workflow và môi trường build đã được phê duyệt không?
- Ai đã phê duyệt, triển khai phiên bản nào, vào môi trường nào và vào thời điểm nào?

Có thể xem các ranh giới tin cậy chính theo từng chặng:

| Chặng | Rủi ro đối với pipeline | Biện pháp bảo vệ tiêu biểu |
|---|---|---|
| Nguồn mã và sự kiện kích hoạt | Commit hoặc pull request độc hại; người không có quyền sửa mã hay cấu hình phát hành | Bảo vệ nhánh, review bắt buộc, CODEOWNERS cho workflow, xác thực danh tính và nguồn sự kiện |
| Định nghĩa workflow | Job bị thêm hoặc bỏ qua; lệnh chạy bị thay đổi; workflow gọi hành động không đáng tin | Review thay đổi workflow, kiểm tra chính sách cấu hình, dùng reusable workflow đã được kiểm soát, ghim action vào commit bất biến |
| Runner và môi trường thực thi | Mã không tin cậy chiếm runner, đọc workspace hoặc dùng lại thông tin xác thực còn sót | Runner dùng một lần, cô lập theo job, giới hạn mạng, dọn môi trường sau khi chạy, tránh quyền quản trị không cần thiết |
| Dependency và công cụ build | Gói hoặc action bị giả mạo, bị chiếm quyền hay thay đổi ngoài dự kiến | Lockfile, phiên bản được kiểm soát, kiểm tra nguồn và chữ ký, ghim công cụ/action vào phiên bản bất biến |
| Secret và danh tính | Token có quyền ghi rộng bị lộ; secret được cấp cho job không cần dùng | Quyền tối thiểu theo job, secret theo môi trường, credential ngắn hạn qua OIDC, luân chuyển và thu hồi |
| Artifact và nguồn gốc bản dựng | Artifact bị thay thế, build lại bằng đầu vào khác hoặc không truy được nguồn | Digest bất biến, chữ ký và attestation, lưu metadata commit/workflow/builder, xác minh trước khi phát hành |
| Triển khai và vận hành | Triển khai không được phê duyệt, sai môi trường hoặc không có dấu vết kiểm toán | Environment protection, phê duyệt triển khai, phân quyền deploy riêng, nhật ký và khả năng truy vết rollback |

Các biện pháp này bảo vệ **quá trình tạo ra và chuyển giao phần mềm**. Chúng không tự chứng minh rằng mã nguồn không có lỗi logic hay lỗ hổng bảo mật.

## 2. Quét bảo mật ứng dụng kiểm tra điều gì?

Quét bảo mật ứng dụng (Application Security Scanning, thường gọi là AppSec scanning) phân tích mã nguồn, dependency, cấu hình hoặc ứng dụng đang chạy để tìm điểm yếu có thể bị khai thác. Đối tượng chính là **bản thân ứng dụng và các thành phần cấu thành ứng dụng**.

Một số kỹ thuật thường gặp:

- **SAST (Static Application Security Testing):** phân tích mã nguồn hoặc mã đã biên dịch mà không cần chạy ứng dụng. Công cụ có thể tìm luồng dữ liệu dẫn đến SQL injection, xử lý đầu vào không an toàn, lỗi kiểm soát truy cập hoặc cách dùng API nguy hiểm.
- **SCA (Software Composition Analysis):** lập danh sách dependency và đối chiếu phiên bản với dữ liệu lỗ hổng, giấy phép hoặc cảnh báo chuỗi cung ứng. Kết quả thường chỉ ra gói, phiên bản và mức độ ảnh hưởng.
- **DAST (Dynamic Application Security Testing):** gửi yêu cầu đến ứng dụng đang chạy trong môi trường kiểm thử để phát hiện vấn đề có thể quan sát từ bên ngoài, chẳng hạn cấu hình xác thực yếu hoặc endpoint xử lý đầu vào không an toàn.
- **Quét container và cấu hình triển khai:** kiểm tra image, hệ điều hành nền, package, cấu hình container hoặc cấu hình hạ tầng để tìm thành phần lỗi thời và thiết lập không an toàn.
- **Quét secret trong kho mã:** phát hiện khóa API, mật khẩu hoặc token có khả năng đã bị commit vào repository. Đây là hoạt động phát hiện rò rỉ; nó không thay thế việc giới hạn quyền, cấp phát và thu hồi credential của pipeline.

Kết quả quét thường là danh sách finding có vị trí, loại lỗ hổng, mức độ nghiêm trọng, bằng chứng và gợi ý khắc phục. Nhóm phát triển và AppSec dùng kết quả đó để sửa mã, nâng cấp dependency, điều chỉnh cấu hình hoặc xác minh false positive.

Quét ứng dụng có giới hạn. SAST có thể bỏ sót lỗi chỉ xuất hiện khi chạy; DAST chỉ quan sát được các luồng và trạng thái mà bài kiểm thử tiếp cận; SCA không tự xác định mọi cách một dependency có thể bị khai thác trong ứng dụng cụ thể. Vì vậy, kết quả cần được đánh giá theo ngữ cảnh, mức độ phơi lộ, khả năng khai thác và tác động nghiệp vụ.

## 3. So sánh trực tiếp hai phạm vi

| Tiêu chí | Bảo mật pipeline CI/CD | Quét bảo mật ứng dụng |
|---|---|---|
| Đối tượng được bảo vệ | Repository, workflow, runner, credential, công cụ build, artifact và quy trình triển khai | Mã ứng dụng, dependency, image, cấu hình ứng dụng và hành vi khi chạy |
| Câu hỏi cốt lõi | Có thể can thiệp trái phép vào quá trình build hoặc phát hành không? | Phần mềm có điểm yếu nào có thể bị khai thác không? |
| Mối đe dọa tiêu biểu | Workflow bị sửa, runner bị chiếm, token bị lấy, dependency build bị thay thế, artifact bị tráo | Injection, lỗi xác thực/phân quyền, dependency có CVE, cấu hình ứng dụng yếu |
| Kiểm soát tiêu biểu | Quyền tối thiểu, runner cô lập, workflow được review, credential ngắn hạn, provenance, chữ ký, phê duyệt deploy | SAST, SCA, DAST, quét container, kiểm tra cấu hình, kiểm thử bảo mật |
| Bằng chứng đầu ra | Lịch sử workflow, quyền job, log runner, digest artifact, chữ ký/attestation, phê duyệt và nhật ký triển khai | Báo cáo finding, vị trí mã hoặc package bị ảnh hưởng, request/response kiểm thử, mức độ rủi ro |
| Người xử lý chính | Platform/DevOps/DevSecOps và người quản trị hệ thống CI/CD | Developer, AppSec và nhóm sở hữu ứng dụng |

Một cách phân biệt nhanh là nhìn vào **đối tượng có thể bị tấn công**. Nếu vấn đề cho phép kẻ tấn công điều khiển job, lấy token, sửa quy trình hoặc thay artifact trên đường phát hành, đó là vấn đề bảo mật pipeline. Nếu vấn đề nằm trong logic ứng dụng, cách xử lý dữ liệu, dependency runtime hay endpoint đang chạy, đó là vấn đề AppSec. Một sự cố có thể thuộc cả hai phạm vi nếu nó đi qua nhiều ranh giới.

## 4. Vì sao hai hoạt động cần được triển khai cùng nhau?

Quét bảo mật ứng dụng thường được chạy ngay trong pipeline, nhưng vị trí chạy không làm hai khái niệm trở thành một. Pipeline là **nền tảng thực thi và áp dụng chính sách**; công cụ quét là **một phép kiểm tra đối với sản phẩm**.

Hai chiều bảo vệ bổ sung cho nhau:

1. Pipeline an toàn giúp bảo đảm công cụ quét được chạy từ workflow đáng tin cậy, trên đầu vào xác định, với quyền phù hợp; kết quả không dễ bị sửa hoặc bỏ qua.
2. Quét ứng dụng giúp phát hiện lỗ hổng trong mã và dependency trước khi artifact được đưa vào môi trường tiếp theo.
3. Provenance và digest giúp liên kết kết quả kiểm tra với đúng artifact được phát hành. Nếu build lại sau khi quét mà không xác minh tính tương đương, kết quả quét trước đó có thể không còn áp dụng cho artifact mới.
4. Kiểm toán triển khai giúp xác định artifact nào đã được đưa vào môi trường nào, ai hoặc chính sách nào cho phép triển khai và có thể truy ngược về commit cùng bằng chứng kiểm tra hay không.

Ví dụ, một ứng dụng có lỗi SQL injection vẫn có thể được build bởi một pipeline được bảo vệ tốt. Khi đó, pipeline security đang hoạt động nhưng AppSec cần phát hiện và yêu cầu sửa lỗ hổng. Ngược lại, SAST và SCA có thể báo cáo không có finding nghiêm trọng, nhưng nếu runner bị chiếm hoặc token deploy có quyền quá rộng thì kẻ tấn công vẫn có thể thay artifact hoặc triển khai mã khác. Một báo cáo quét sạch không chứng minh pipeline đáng tin cậy; một pipeline được bảo vệ tốt cũng không chứng minh ứng dụng an toàn.

### Phân biệt các trường hợp dễ nhầm

- **SCA cho dependency của ứng dụng** tìm lỗ hổng trong thư viện mà ứng dụng đóng gói hoặc sử dụng lúc chạy. **Bảo vệ dependency của pipeline** còn bao gồm action, plugin, compiler, image build và công cụ có quyền thực thi trong job. Cùng một package có thể thuộc cả hai phạm vi, tùy nó được dùng ở đâu và có quyền gì.
- **Secret scanning** tìm chuỗi credential bị lộ trong mã hoặc lịch sử repository. **Secret security của pipeline** kiểm soát credential thật được cấp vào job, phạm vi quyền, thời hạn, nơi lưu trữ, cách sử dụng và thu hồi.
- **Quét image container** có thể tìm package hệ điều hành dễ bị tấn công trong image ứng dụng. **Bảo mật pipeline** kiểm tra ai tạo image, từ đầu vào nào, bằng runner nào, digest có bị thay đổi và image có được xác minh trước khi deploy không.
- **Kiểm tra cấu hình IaC** tìm thiết lập hạ tầng sai trong Terraform, Kubernetes hoặc manifest triển khai. Pipeline security bổ sung việc bảo vệ workflow chạy công cụ IaC, credential truy cập cloud và bước áp dụng thay đổi.

## 5. Tổ chức security gate ở đúng lớp

Security gate là điều kiện chính sách quyết định một thay đổi hoặc artifact có được đi tiếp hay không. Một quy trình tốt nên có gate cho cả hai phạm vi:

**Gate bảo mật pipeline** cần kiểm tra thay đổi workflow có được review đúng thẩm quyền không, action và công cụ có được ghim vào phiên bản bất biến không, runner có được cô lập không, job có đang nhận quyền hoặc secret vượt nhu cầu không, và artifact có provenance/digest hợp lệ không. Gate triển khai cần xác nhận đúng nhánh hoặc nguồn phát hành, đúng môi trường, đủ phê duyệt và đúng artifact đã kiểm chứng.

**Gate quét ứng dụng** có thể yêu cầu không còn lỗ hổng nghiêm trọng vượt ngưỡng chính sách, dependency có bản vá phù hợp, kiểm thử bảo mật cần thiết đã chạy và finding ngoại lệ có người chịu trách nhiệm. Ngưỡng phải dựa trên rủi ro, khả năng khai thác và bối cảnh của dịch vụ; không nên chỉ dựa vào số lượng cảnh báo.

Với cả hai loại gate, cần bảo vệ chính cơ chế thực thi gate. Workflow không nên cho phép pull request tự ý bỏ bước kiểm tra rồi vẫn được merge. Hãy bảo vệ tệp workflow bằng review bắt buộc hoặc CODEOWNERS, yêu cầu trạng thái kiểm tra từ nguồn đáng tin cậy trong branch protection/ruleset và kiểm soát quyền bỏ qua chính sách. Ngoại lệ phải có lý do, chủ sở hữu, phạm vi và thời hạn hết hiệu lực; ngoại lệ hết hạn cần được đánh giá lại.

## 6. Ví dụ: pipeline có quét ứng dụng và tách quyền phát hành

Ví dụ dưới đây minh họa một workflow theo phong cách GitHub Actions. Các giá trị `<40_HEX_COMMIT_SHA>` là chỗ giữ chỗ: trong workflow thực tế, hãy thay bằng commit SHA đầy đủ của action đã được kiểm tra. Tên script chỉ mang tính minh họa cho quy trình của dự án.

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Application security checks
        run: ./ci/run-appsec-scans.sh

      - name: Tests and build
        run: ./ci/test-and-build.sh

      - name: Save build output
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

  release:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

      - name: Verify provenance and digest
        run: ./ci/verify-provenance.sh dist/

      - name: Deploy exact artifact
        run: ./ci/deploy-by-digest.sh dist/
```

Điểm bảo mật của ví dụ:

- Cả pull request và push lên `main` đều chạy kiểm tra, nhưng job `verify` chỉ có quyền đọc repository. Không đưa credential production vào job chạy mã từ pull request.
- `persist-credentials: false` tránh giữ credential do checkout thiết lập trong cấu hình Git sau bước lấy mã.
- Các action được ghim vào commit SHA bất biến để tránh việc một tag có thể trỏ sang mã khác mà workflow không thay đổi.
- Job `release` chỉ chạy sau khi `verify` thành công và chỉ với push lên `main`. Environment `production` cần được cấu hình quy tắc bảo vệ và phê duyệt phù hợp.
- `id-token: write` chỉ được cấp cho job phát hành để job có thể lấy danh tính OIDC ngắn hạn khi hệ thống đích hỗ trợ. Quyền này không nên cấp rộng cho mọi job.
- Bước xác minh phải kiểm tra provenance và digest của chính artifact sẽ triển khai. Không build lại một bản khác sau khi đã quét rồi mặc nhiên coi kết quả cũ vẫn hợp lệ.
- Để bước xác minh có dữ liệu, builder đáng tin cậy cần tạo attestation gắn với digest artifact, commit và workflow đã thực thi. Phần tạo attestation được lược khỏi đoạn YAML để tập trung vào ranh giới quyền và bước xác minh trước deploy.

Đây là khung minh họa, chưa phải cấu hình có thể sao chép nguyên trạng cho mọi repository. Trong môi trường thực tế, cần cấu hình branch protection/ruleset để bắt buộc các gate, bảo vệ workflow khỏi thay đổi không được review, dùng runner dùng một lần hoặc runner được cô lập tương đương, và xác minh attestation theo chính sách tin cậy của tổ chức. Đặc biệt, không chạy mã pull request không đáng tin cậy trong ngữ cảnh có secret hoặc quyền ghi. Với GitHub Actions, cần thận trọng với `pull_request_target`: không checkout và thực thi mã từ nhánh fork trong workflow có quyền của repository đích.

## 7. Kiểm tra trước khi cho phép phát hành

Có thể dùng các câu hỏi sau trong review pipeline hoặc khi điều tra sự cố:

- **Nguồn và workflow:** Commit đến từ đâu? Ai review thay đổi workflow? Những job kiểm tra bắt buộc có thể bị thay đổi hoặc bỏ qua bởi chính pull request đang được kiểm tra không?
- **Runner:** Job có chạy trong môi trường dùng chung với job khác không? Runner có được hủy sau khi chạy? Mã không đáng tin cậy có thể truy cập dữ liệu hoặc mạng nội bộ nào?
- **Dependency và công cụ:** Dependency, action và image có được ghim phiên bản? Có xác minh nguồn, chữ ký hoặc checksum khi phù hợp không?
- **Secret và quyền:** Mỗi job có đúng quyền tối thiểu cần thiết? Token có thời hạn ngắn? Job kiểm tra pull request có nhận secret hoặc quyền deploy không?
- **Kết quả quét:** SAST/SCA/DAST nào đã chạy trên commit nào? Finding nào chặn phát hành? Ngoại lệ nào còn hiệu lực và ai chịu trách nhiệm?
- **Artifact:** Digest nào được tạo? Có bằng chứng về source revision, workflow và builder không? Artifact được xác minh có phải đúng artifact sẽ triển khai không?
- **Triển khai:** Ai hoặc chính sách nào phê duyệt? Artifact nào được triển khai vào môi trường nào? Log có đủ thông tin để truy vết và rollback không?

Khi một cảnh báo xuất hiện, hãy ghi rõ nó thuộc lớp nào. Ví dụ: “Dependency `lib-example` có CVE trong ứng dụng” là finding AppSec; “Action build đang dùng tag có thể thay đổi” là finding pipeline; “Token deploy bị lộ trong log runner” là sự cố liên quan đến cả quản lý secret của pipeline và quy trình ứng phó credential. Phân loại đúng giúp giao cho đúng nhóm xử lý, chọn bằng chứng cần thu thập và tránh nhầm một báo cáo quét ứng dụng với bảo đảm an toàn cho toàn bộ chuỗi phát hành.

## Kết luận

Quét bảo mật ứng dụng tìm lỗ hổng trong phần mềm; bảo mật pipeline bảo vệ tính tin cậy của quy trình tạo, kiểm tra, đóng gói và triển khai phần mềm. Hai hoạt động cần được nối với nhau bằng security gate có thể kiểm toán, quyền tối thiểu và bằng chứng provenance gắn với đúng artifact. Chỉ khi cả sản phẩm lẫn chuỗi cung ứng của sản phẩm được kiểm soát, tổ chức mới có cơ sở đáng tin cậy để đưa một bản phát hành vào production.
