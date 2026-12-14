# Đánh giá chủ sở hữu, nguồn phát hành và phạm vi quyền cần cấp

Pipeline CI/CD thường sử dụng nhiều thành phần bên thứ ba: action, reusable workflow, package, plugin, image container, compiler, script build và dịch vụ phân tích. Mỗi thành phần có thể đưa mã vào môi trường build, đọc dữ liệu hoặc sử dụng credential mà job được cấp. Vì vậy, việc chọn một thành phần không chỉ là kiểm tra tính năng hay mức độ phổ biến. Cần xác định ai chịu trách nhiệm, mã được phát hành từ đâu, cách xác minh bản phát hành và thành phần thực sự cần quyền nào khi chạy.

Trong phần **Thành phần bên thứ ba** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **đánh giá chủ sở hữu, nguồn phát hành và phạm vi quyền cần cấp**. Phạm vi module là bảo vệ toàn bộ pipeline CI/CD từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành. Do đó, mỗi thành phần được đưa vào pipeline phải có nguồn gốc xác định, người hoặc tổ chức chịu trách nhiệm, phiên bản có thể tái lập, bằng chứng toàn vẹn phù hợp và quyền truy cập giới hạn theo đúng nhiệm vụ.

## 1. Thành phần bên thứ ba nằm ở đâu trong pipeline?

Thành phần bên thứ ba là phần mềm, mã hoặc dịch vụ do một bên khác phát triển hay vận hành nhưng được pipeline sử dụng. Nó có thể chạy trực tiếp trong job hoặc ảnh hưởng gián tiếp đến đầu ra build.

| Loại thành phần | Ví dụ | Khả năng ảnh hưởng |
|---|---|---|
| CI action hoặc plugin | Action checkout, upload artifact, scanner, plugin của CI server | Chạy mã trong job, đọc token và biến môi trường mà job có |
| Reusable workflow hoặc template | Workflow build/test/deploy dùng chung | Định nghĩa job, quyền, trigger và cách chuyển artifact |
| Package dependency | Thư viện npm, PyPI, Maven, NuGet, Go module | Mã được biên dịch, đóng gói hoặc thực thi trong ứng dụng/build |
| Container image | Image nền, image scanner, image build tool | Cung cấp filesystem, binary và runtime cho job |
| Compiler và build tool | SDK, compiler, package manager, build plugin | Biến đổi source thành binary hoặc artifact phát hành |
| Script và binary tải ngoài | Script cài đặt, CLI, release binary | Có thể chạy với quyền của job và truy cập môi trường |
| Dịch vụ bên ngoài | SaaS scanner, signing service, artifact registry | Nhận source/metadata hoặc cấp bằng chứng và credential |

Một thành phần không cần có quyền quản trị để gây rủi ro. Action chạy trong job chỉ có `contents: read` vẫn có thể đọc source và dữ liệu khác có mặt trong process. Nếu job có secret hoặc `id-token: write`, mã chạy trong job có thể tìm cách sử dụng các quyền đó. Package cài đặt có lifecycle script có thể thực thi trong lúc cài. Image build có thể chứa binary hoặc entrypoint không mong đợi.

Cần lập inventory cho cả dependency trực tiếp lẫn thành phần bắc cầu (transitive). Một workflow có thể chỉ khai báo một action, nhưng action đó gọi script, tải binary hoặc cài package khác. Đánh giá chỉ tên thành phần ở lớp đầu tiên sẽ bỏ sót các phụ thuộc có thể thực thi.

## 2. Xác định chủ sở hữu và trách nhiệm

Tên hiển thị, biểu tượng, số lượt tải hoặc số sao không chứng minh danh tính nhà phát hành. Trước khi dùng một thành phần, hãy xác định ai chịu trách nhiệm và kênh nào được dùng để phát hành.

Các câu hỏi cần trả lời:

- **Chủ sở hữu là ai?** Tài khoản cá nhân, nhóm duy trì, công ty, dự án mã nguồn mở hay tổ chức nội bộ?
- **Quyền sở hữu có được xác minh không?** Repository, namespace package và trang tài liệu có liên kết nhất quán không? Có thông báo chuyển giao quyền sở hữu gần đây không?
- **Ai có quyền phát hành?** Có nhiều maintainer được ủy quyền, quy trình review và bảo vệ nhánh/tag không?
- **Dự án còn được duy trì không?** Có bản vá bảo mật, lịch phát hành, changelog, issue tracker và chính sách hỗ trợ rõ ràng không?
- **Có kênh bảo mật không?** Có security policy, quy trình báo cáo lỗ hổng và cách công bố bản vá không?
- **Có rủi ro phụ thuộc một cá nhân không?** Một tài khoản duy nhất có toàn quyền publish hoặc ký release không? Có kế hoạch tiếp quản khi maintainer rời dự án không?
- **Có xung đột tên hoặc nguồn không?** Tên package/action có dễ nhầm với dự án khác hoặc namespace chính thức không?

Đối với package, xác minh namespace và registry chính thức, ví dụ tổ chức sở hữu scope npm hoặc group/artifact Maven. Đối với action, kiểm tra repository nguồn, tổ chức phát hành và tài liệu của action. Đối với image, xác định registry, repository, người duy trì và cách công bố digest. Đối với công cụ tải binary, dùng trang phát hành hoặc registry chính thức và xác minh chữ ký/checksum theo hướng dẫn của nhà phát hành.

Nếu quyền sở hữu vừa được chuyển giao, tài khoản maintainer bị chiếm, hoặc dự án không có kênh phát hành đáng tin, hãy tăng mức review và cân nhắc trì hoãn sử dụng. Tính phổ biến không bù đắp được việc không xác định ai có thể đưa mã mới vào thành phần.

## 3. Xác minh nguồn phát hành và tính toàn vẹn

Nguồn phát hành trả lời câu hỏi: thành phần được lấy từ đâu và làm sao biết dữ liệu nhận được đúng là bản mà chủ sở hữu đã công bố?

Nên phân biệt các loại bằng chứng:

- **Nguồn chính thức:** repository, registry hoặc trang phát hành được chủ sở hữu xác nhận.
- **Phiên bản bất biến:** tag hoặc version được cố định; tốt hơn nữa là tham chiếu commit SHA hoặc digest nội dung.
- **Checksum:** hash của file tải về để phát hiện nội dung khác với giá trị được công bố qua kênh tin cậy.
- **Chữ ký:** bằng chứng rằng nội dung được ký bởi một khóa hoặc danh tính cụ thể. Cần xác minh cả danh tính người ký và chính sách tin cậy.
- **Provenance/attestation:** bằng chứng mô tả source, builder, workflow và quy trình tạo artifact.
- **SBOM:** danh mục thành phần có trong artifact, hỗ trợ đánh giá dependency và điều tra.

Không phải bằng chứng nào cũng trả lời cùng một câu hỏi. Checksum chỉ chứng minh file khớp với checksum đã lấy; nếu cả file và checksum đều đến từ một kênh đã bị chiếm, việc so khớp không chứng minh nhà phát hành hợp lệ. Chữ ký chứng minh nội dung gắn với danh tính ký được tin cậy, nhưng không tự chứng minh mã không có lỗ hổng hoặc không độc hại. Provenance giúp truy vết cách build, nhưng cần xác minh builder và các điều kiện tạo ra attestation.

### Quy trình xác minh tối thiểu

1. Tìm nguồn chính thức từ tài liệu hoặc kênh đã xác minh của chủ sở hữu.
2. Xác nhận namespace, repository và tên package/image chính xác để tránh typosquatting hoặc dependency confusion.
3. Chọn một phiên bản cụ thể; ưu tiên commit SHA hoặc digest bất biến cho thành phần thực thi trong pipeline.
4. Đối chiếu checksum/chữ ký với giá trị được công bố qua kênh đáng tin cậy.
5. Nếu có provenance, xác minh source repository, commit, builder identity, workflow và tham số build theo chính sách tổ chức.
6. Lưu metadata đã xác minh trong inventory hoặc hồ sơ phê duyệt để lần nâng cấp sau có thể so sánh.

```mermaid
flowchart TD
    A["Đề xuất thành phần mới"] --> B["Xác định chủ sở hữu và nguồn chính thức"]
    B --> C{"Nguồn có xác minh được?"}
    C -->|Không| X["Từ chối hoặc cách ly"]
    C -->|Có| D["Chọn phiên bản bất biến"]
    D --> E["Kiểm tra checksum, chữ ký và provenance"]
    E --> F{"Bằng chứng đạt chính sách?"}
    F -->|Không| X
    F -->|Có| G["Đánh giá mã, dependency và quyền"]
    G --> H{"Rủi ro chấp nhận được?"}
    H -->|Không| X
    H -->|Có| I["Phê duyệt, ghi inventory và sử dụng"]
```

## 4. Pin phiên bản để kiểm soát thay đổi

Một tham chiếu có thể thay đổi khiến cùng một workflow file chạy mã khác nhau theo thời gian. Ví dụ, dùng tag `v3` cho action hoặc tag `latest` cho container image có thể khiến nhà phát hành cập nhật nội dung mà pull request của repository tiêu thụ không thay đổi.

Đối với thành phần thực thi trong pipeline:

- GitHub Action: ưu tiên ghim vào commit SHA đầy đủ đã review. Có thể giữ comment chỉ rõ phiên bản dễ đọc, nhưng SHA mới là tham chiếu cố định.
- Container image: dùng digest `sha256:...` thay cho tag có thể thay đổi.
- Package: dùng lockfile và phiên bản đã khóa; bật xác minh integrity/hash nếu hệ sinh thái hỗ trợ.
- Binary release: pin phiên bản và xác minh checksum/chữ ký; không tải binary theo URL trỏ đến bản mới nhất trong job phát hành.
- Reusable workflow: tham chiếu repository và commit SHA cụ thể; review quyền và secrets mà workflow được gọi yêu cầu.
- Build tool/SDK: khóa phiên bản và ghi nhận trong metadata build để có thể tái lập.

Pinning làm cho đầu vào ổn định và review được, nhưng không thay thế cập nhật bảo mật. Một phiên bản đã pin vẫn có thể chứa lỗ hổng hoặc bị phát hiện là độc hại sau này. Cần có quy trình theo dõi advisory, đánh giá bản vá và cập nhật pin có kiểm soát.

## 5. Đánh giá quyền thành phần thực sự cần

Mọi thành phần chạy trong job có thể kế thừa khả năng của job đó. Vì vậy, khi đánh giá action, plugin hoặc script, cần lập bảng quyền theo thao tác thực tế thay vì dựa trên mô tả tiếp thị.

| Nhu cầu của thành phần | Quyền có thể cần | Cách giảm phạm vi |
|---|---|---|
| Checkout source | `contents: read` | Chỉ cấp cho job lấy mã; tắt lưu credential nếu không cần |
| Đọc package/private registry | Quyền đọc đúng namespace | Dùng token chỉ đọc, giới hạn package/project |
| Publish package | `packages: write` hoặc credential registry tương ứng | Tách job publish khỏi job test; cấp token ngay trước lệnh publish |
| Upload SARIF | `security-events: write` và quyền đọc cần thiết | Chỉ cấp cho job upload kết quả |
| Gọi cloud API | OIDC và role giới hạn | Chỉ job deploy có `id-token: write`; trust policy giới hạn repository/ref/environment |
| Ký artifact | Quyền yêu cầu signing identity | Dùng signing service có policy và audit; không trao khóa riêng dài hạn cho mọi job |
| Tải dữ liệu ngoài | Network egress tới endpoint cần thiết | Allowlist endpoint, xác minh checksum/chữ ký và tránh tải mã không pin |

Nếu action yêu cầu `contents: write` chỉ để đọc repository, cần tìm hiểu lý do và xem xét thay thế. Nếu scanner cần upload kết quả nhưng cũng nhận secret production, hãy tách chức năng hoặc job để giảm quyền. Nếu một công cụ có thể chạy trong job không tin cậy, không truyền token hoặc credential mà công cụ không cần.

### Quyền của action không tách khỏi quyền của job

Trong GitHub Actions, composite action hoặc JavaScript action chạy trong ngữ cảnh của job và có thể truy cập `GITHUB_TOKEN`, biến môi trường, filesystem và network mà job cho phép. Việc một action được gọi trong một step riêng không tạo sandbox bảo mật độc lập. Nếu cần tách quyền, tách thành job riêng với `permissions` và secrets phù hợp, đồng thời chỉ truyền artifact đã được xác minh giữa các job.

Với plugin của CI server, kiểm tra quyền service account mà plugin sử dụng, quyền truy cập controller, credential store và agent. Với công cụ build, xem plugin hoặc extension có thể thực thi code trong tiến trình build và có quyền đọc environment hay không.

## 6. Phân tích dependency bắc cầu và chuỗi phát hành

Một package trực tiếp có thể kéo theo nhiều dependency bắc cầu. Action có thể tải binary ở runtime. Image build có thể dựa trên image nền khác. Vì vậy, đánh giá cần nhìn toàn bộ cây phụ thuộc và chuỗi phát hành.

Các kiểm tra hữu ích:

- Tạo SBOM hoặc dependency graph để nhận diện thành phần trực tiếp và bắc cầu.
- Dùng lockfile để cố định phiên bản và kiểm tra integrity.
- Quét advisory/CVE và đánh giá khả năng khai thác trong ngữ cảnh thực tế.
- Theo dõi thay đổi maintainer, quyền publish, namespace và registry.
- Xác minh image nền, build tool và action phụ thuộc.
- Kiểm tra script cài đặt/lifecycle hook có thực thi mã hay tải thêm tài nguyên không.
- Ghi nhận nguồn và digest của các thành phần được đưa vào artifact cuối.

Dependency có thể an toàn ở thời điểm phê duyệt nhưng bị chiếm quyền hoặc phát hành phiên bản độc hại sau đó. Do đó, inventory cần giữ thông tin phiên bản, nguồn, thời điểm phê duyệt, owner và các artifact sử dụng nó để có thể xác định phạm vi ảnh hưởng khi advisory mới xuất hiện.

### Dependency confusion và typosquatting

Dependency confusion xảy ra khi công cụ package chọn nhầm package cùng tên từ registry công khai thay vì registry nội bộ do cấu hình ưu tiên nguồn không rõ ràng. Typosquatting lợi dụng tên package gần giống tên chính thức để người dùng cài nhầm. Giảm rủi ro bằng cách:

- Dùng namespace/scope riêng cho package nội bộ.
- Cấu hình registry theo từng scope hoặc repository thay vì trộn nguồn tùy tiện.
- Khóa nguồn package và phiên bản trong lockfile.
- Chặn hoặc review package mới chưa nằm trong allowlist khi phù hợp.
- Kiểm tra publisher, lịch sử phát hành và metadata trước khi thêm dependency.
- Không dùng tên gần giống một package nổi tiếng mà không xác minh chủ sở hữu.

## 7. Đánh giá sức khỏe và khả năng duy trì của dự án

Nguồn và chữ ký hợp lệ vẫn chưa đủ. Một dự án có thể phát hành đúng từ repository chính thức nhưng thiếu người vá lỗi, không còn hỗ trợ phiên bản đang dùng hoặc có quy trình release yếu.

Đánh giá sức khỏe dự án nên bao gồm:

- Tần suất phát hành và thời gian xử lý lỗ hổng.
- Changelog, release notes và chính sách hỗ trợ phiên bản.
- Security policy và kênh báo cáo lỗ hổng riêng tư.
- Quy tắc bảo vệ nhánh, review bắt buộc và quản lý quyền maintainer nếu có thể quan sát.
- Mức độ minh bạch của dependency, build và quy trình phát hành.
- Số lượng maintainer có khả năng phát hành và kế hoạch tiếp tục duy trì.
- Lịch sử sự cố bảo mật, thay đổi quyền sở hữu và phản hồi của dự án.
- Khả năng chuyển sang fork nội bộ hoặc thành phần thay thế khi dự án ngừng hỗ trợ.

Không dùng số lượng commit hoặc số sao làm chỉ số duy nhất. Dự án ít phát hành có thể ổn định, còn dự án cập nhật thường xuyên vẫn có thể có quy trình phát hành yếu. Đánh giá cần dựa vào mức độ quan trọng của thành phần, khả năng tiếp xúc với quyền nhạy cảm và khả năng tổ chức tự khắc phục khi upstream không phản hồi.

## 8. Phân loại rủi ro và quyết định chấp nhận

Có thể phân loại thành phần theo mức độ ảnh hưởng và mức quyền mà nó nhận:

| Mức | Đặc điểm | Ví dụ | Yêu cầu trước khi dùng |
|---|---|---|---|
| Thấp | Không thực thi mã, không nhận dữ liệu nhạy cảm, không có quyền ghi | Tệp tài liệu hoặc metadata tĩnh từ nguồn đã xác minh | Kiểm tra nguồn và license cơ bản |
| Trung bình | Chạy trong job giới hạn, chỉ đọc source hoặc dependency | Formatter, linter, scanner trong job không có secret | Xác minh publisher, pin phiên bản, xem xét dependency và quyền |
| Cao | Có thể đọc secret, yêu cầu OIDC, ghi package hoặc ảnh hưởng artifact phát hành | Action publish/sign/deploy, plugin build có quyền cao | Review mã sâu, pin bất biến, provenance/chữ ký, quyền tối thiểu, phê duyệt và audit |
| Rất cao | Kiểm soát runner, credential quản trị, signing key hoặc production | Plugin CI controller, provisioning tool, runner management agent | Đánh giá kiến trúc, phân tách nhiệm vụ, kiểm thử, kiểm soát thay đổi và giám sát tăng cường |

Một quyết định chấp nhận cần ghi rõ:

- Thành phần và phiên bản/digest.
- Chủ sở hữu và nguồn phát hành đã xác minh.
- Nhiệm vụ cụ thể trong pipeline.
- Quyền, secret, network và dữ liệu mà thành phần có thể truy cập.
- Bằng chứng checksum/chữ ký/provenance đã kiểm tra.
- Kết quả rà soát lỗ hổng và dependency.
- Người phê duyệt, ngày phê duyệt và ngày cần đánh giá lại.
- Điều kiện thu hồi hoặc thay thế khi owner, source hay release process thay đổi.

Nếu không xác minh được nguồn phát hành hoặc không thể giới hạn quyền cần cấp, không đưa thành phần vào job phát hành. Có thể cách ly để đánh giá thêm hoặc chọn thành phần khác đáp ứng cùng chức năng với rủi ro thấp hơn.

## 9. Ví dụ: pin action và giới hạn quyền theo job

Ví dụ GitHub Actions dưới đây tách job kiểm tra khỏi job publish. Các action dùng placeholder SHA đầy đủ; thay bằng commit SHA đã review trước khi dùng thực tế. Tên script chỉ minh họa cho quy trình của dự án.

```yaml
name: package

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

      - name: Install locked dependencies
        run: ./ci/install-locked-dependencies.sh

      - name: Test and scan
        run: ./ci/test-and-scan.sh

      - name: Build package
        run: ./ci/build-package.sh

      - name: Upload candidate
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

  publish:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

      - name: Verify candidate digest and provenance
        run: ./ci/verify-candidate.sh dist/

      - name: Publish approved package
        run: ./ci/publish-package.sh dist/
```

Điểm cần review:

1. Action checkout, upload và download được ghim vào commit SHA đã kiểm tra. SHA cần được xác minh với repository nguồn và phiên bản dự kiến.
2. Job `verify` chỉ có `contents: read`. Nó chạy dependency install, test, scan và build mà không có quyền ghi package.
3. Job `publish` chỉ chạy sau khi `verify` thành công và trên push vào `main`. Branch protection và review workflow phải được cấu hình riêng; điều kiện `if` không phải ranh giới bảo mật duy nhất.
4. Chỉ job `publish` nhận `packages: write`. Nếu registry dùng credential riêng, credential đó chỉ được truyền cho lệnh publish.
5. Artifact candidate được kiểm tra digest và provenance trước khi publish. Quy trình thực tế cần bảo đảm artifact tải về đúng repository, run và commit đã được phê duyệt.
6. Placeholder SHA và script là minh họa; trước khi áp dụng cần review mã, nguồn phát hành, dependency và quyền thực tế của từng action/script.

Ví dụ cho thấy cách ghép đánh giá thành phần với quyền của job. Một action được pin vẫn có thể có mã độc; quyền tối thiểu làm giảm tác động nếu một thành phần bị xâm nhập. Một job có quyền ghi package vẫn cần environment protection, phê duyệt và audit log.

## 10. Quản lý thay đổi và cập nhật thành phần

Pinning giúp xác định chính xác đầu vào nhưng tạo ra trách nhiệm theo dõi và cập nhật. Không nên tự động nâng tất cả dependency lên bản mới nhất trong job phát hành mà không có review.

Một quy trình cập nhật có kiểm soát:

1. Theo dõi advisory bảo mật, thông báo upstream và thay đổi quyền sở hữu.
2. Xác định thành phần, phiên bản và artifact bị ảnh hưởng bằng inventory/SBOM.
3. Đánh giá bản phát hành mới: publisher, source, changelog, dependency, chữ ký và provenance.
4. Tạo pull request cập nhật pin/lockfile; yêu cầu review cho action, plugin và tool có quyền cao.
5. Chạy test, scanner, license check và xác minh provenance trên đầu vào mới.
6. Phê duyệt rồi cập nhật pin trong repository; lưu lại lý do và bằng chứng.
7. Nếu phát hiện phiên bản độc hại, khóa hoặc thu hồi phiên bản, xóa khỏi allowlist/cache khi cần và rebuild artifact bị ảnh hưởng.

Với thành phần có quyền cao, có thể dùng allowlist phiên bản đã phê duyệt và thời gian chờ trước khi áp dụng release mới. Với lỗ hổng nghiêm trọng, quy trình khẩn cấp cần rút ngắn thời gian review nhưng vẫn giữ xác minh nguồn và bằng chứng.

## 11. Kiểm toán và ứng phó khi thành phần bị xâm nhập

Khi một action, package, plugin hoặc image bị phát hiện có vấn đề, cần xác định nhanh nó đã được sử dụng ở đâu và ảnh hưởng đến artifact nào. Inventory nên ghi:

- Tên, loại, phiên bản, digest/commit SHA và namespace.
- Owner/publisher, repository nguồn và registry phát hành.
- Workflow/job sử dụng thành phần và quyền được cấp.
- Dependency bắc cầu, image nền hoặc binary được tải.
- Thời điểm thêm vào, người phê duyệt và bằng chứng xác minh.
- Artifact, release và môi trường triển khai có liên quan.

Khi có sự cố:

1. Chặn phiên bản hoặc nguồn phát hành bị ảnh hưởng khỏi các workflow mới.
2. Xác định các run đã tải hoặc thực thi thành phần, cùng quyền và secret mà job đó có.
3. Kiểm tra log, artifact digest, provenance, registry và hành động đã thực hiện.
4. Thu hồi token/credential có thể đã bị truy cập; kiểm tra cloud/API audit log.
5. Xóa hoặc cách ly artifact bị ảnh hưởng; rebuild từ nguồn và dependency đã xác minh.
6. Chạy lại security gate, tạo provenance mới và chỉ phát hành sau khi được phê duyệt.
7. Cập nhật allowlist, pin, policy và quy trình review để ngăn tái diễn.

Không mặc nhiên tin artifact chỉ vì build thành công. Nếu thành phần có khả năng thay đổi output đã chạy trong job, artifact tạo ra trong khoảng thời gian ảnh hưởng cần được đánh giá lại bằng digest và provenance.

## 12. Checklist phê duyệt thành phần bên thứ ba

- **Owner:** Có xác định được chủ sở hữu, maintainer và kênh liên hệ bảo mật?
- **Source:** Repository, registry, namespace và nguồn tải có phải kênh chính thức?
- **Release:** Phiên bản có bất biến? Có checksum/chữ ký/provenance và đã xác minh danh tính signer/builder?
- **Maintenance:** Có changelog, bản vá, security policy và khả năng phản hồi?
- **Dependencies:** Đã xem dependency trực tiếp/bắc cầu, script cài đặt và binary tải ngoài?
- **Permissions:** Thành phần thực sự cần đọc, ghi, secret, OIDC, network và filesystem nào?
- **Isolation:** Có chạy trong job riêng với quyền tối thiểu và runner phù hợp?
- **Pinning:** Action đã pin SHA, image đã pin digest, package đã khóa version/hash?
- **Admission:** Có review, allowlist và người phê duyệt cho thành phần có quyền cao?
- **Audit:** Inventory liên kết owner, version, digest, workflow, job và artifact?
- **Updates:** Có quy trình theo dõi advisory, nâng cấp pin và thu hồi phiên bản bị xâm nhập?

Security gate nên từ chối thành phần không xác định được nguồn, publisher hoặc phiên bản; thiếu bằng chứng toàn vẹn theo chính sách; yêu cầu quyền vượt nhu cầu; hoặc có lỗ hổng chưa được chấp nhận. Ngoại lệ cần nêu owner, lý do, phạm vi, biện pháp bù trừ và thời hạn đánh giá lại.

## Kết luận

Đánh giá thành phần bên thứ ba cần nối ba câu hỏi: ai chịu trách nhiệm, bản phát hành đến từ đâu và mã đó cần quyền gì khi chạy trong pipeline. Xác minh owner và nguồn chính thức, pin phiên bản bất biến, kiểm tra chữ ký/provenance, xem dependency bắc cầu và cấp quyền theo job giúp giảm nguy cơ từ thành phần bị chiếm quyền hoặc phát hành sai lệch. Inventory, review cập nhật và audit artifact giúp tổ chức biết thành phần nào đã tham gia tạo ra bản phát hành và có thể phản ứng khi upstream thay đổi hoặc bị xâm nhập.
