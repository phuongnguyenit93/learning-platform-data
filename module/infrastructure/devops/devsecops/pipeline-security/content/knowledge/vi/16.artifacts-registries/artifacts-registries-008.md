# Giới hạn dữ liệu nhạy cảm trong báo cáo và gói kết quả

Pipeline CI/CD tạo ra nhiều dữ liệu ngoài binary phát hành: log, báo cáo test, kết quả SAST/SCA, tệp SARIF, SBOM, coverage, crash dump, cache và archive phục vụ điều tra. Những dữ liệu này có thể chứa source code, đường dẫn nội bộ, thông tin người dùng, URL có token, biến môi trường, secret vô tình in ra hoặc dữ liệu từ hệ thống production. Nếu gom toàn bộ workspace vào một artifact rồi chia sẻ rộng, pipeline có thể làm lộ thông tin ngay cả khi package chính không chứa secret.

Trong phần **Artifact và registry** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **giới hạn dữ liệu nhạy cảm trong báo cáo và gói kết quả**. Mục tiêu là xác định dữ liệu nào được phép rời khỏi job, loại bỏ hoặc che thông tin nhạy cảm trước khi lưu trữ, giới hạn người và workflow có thể tải artifact, đồng thời giữ đủ bằng chứng để kiểm toán. Báo cáo hữu ích cho bảo mật và vận hành cần được tạo theo nguyên tắc tối thiểu dữ liệu: chỉ chứa thông tin cần thiết cho người nhận và mục đích đã xác định.

## 1. Vì sao báo cáo và gói kết quả có thể làm lộ dữ liệu?

Báo cáo thường được xem là dữ liệu phụ trợ, nhưng nó có thể tiết lộ thông tin tương đương hoặc nhạy cảm hơn package. Ví dụ:

- Log lệnh cài đặt có thể in URL registry kèm username/token hoặc tham số xác thực.
- Test failure có thể ghi nguyên request/response, dữ liệu khách hàng, cookie hoặc access token.
- Crash dump và core dump có thể chứa nội dung bộ nhớ, bao gồm secret đã được nạp vào process.
- SARIF có thể chứa đoạn source code, đường dẫn tuyệt đối, tên repository nội bộ và chi tiết lỗ hổng.
- Coverage report có thể tiết lộ tên file, cấu trúc thư mục và các nhánh logic nhạy cảm.
- SBOM có thể tiết lộ package nội bộ, phiên bản thư viện, tên dịch vụ và thành phần chưa công bố.
- Archive build có thể vô tình chứa `.env`, file cấu hình, SSH key, credential helper, thư mục `.git` hoặc cache.
- Log debug của action/plugin có thể in request header, environment hoặc dữ liệu đầu vào.
- Artifact của pull request từ fork có thể chứa nội dung do contributor bên ngoài kiểm soát, sau đó được chuyển sang workflow đặc quyền.

Rủi ro không chỉ là lộ mật khẩu. Tên host nội bộ, endpoint, account ID, đường dẫn source, tên nhánh bảo mật, dependency chưa công bố và cấu hình mạng cũng có thể giúp người ngoài hiểu kiến trúc hoặc chuẩn bị tấn công.

Cần xem mọi đầu ra của job là dữ liệu có thể chứa thông tin nhạy cảm cho đến khi được phân loại và kiểm tra. Không giả định file nằm trong thư mục `reports/` hoặc có đuôi `.json` là an toàn để chia sẻ.

## 2. Phân loại dữ liệu trước khi tạo artifact

Trước khi upload báo cáo hoặc archive, xác định loại dữ liệu, mục đích sử dụng và đối tượng được phép truy cập.

| Nhóm dữ liệu | Ví dụ | Cách xử lý |
|---|---|---|
| Công khai | Kết quả build đã phát hành, thông tin phiên bản được công bố | Có thể chia sẻ theo chính sách release |
| Nội bộ | Log build thông thường, metadata workflow, tên package nội bộ | Chỉ chia sẻ với repository/team được phép |
| Nhạy cảm | Source code chưa phát hành, SARIF có snippet, SBOM nội bộ, đường dẫn hệ thống | Giới hạn quyền đọc, thời hạn lưu và phạm vi tải |
| Bí mật xác thực | Password, token, private key, cookie, session, credential registry | Không đưa vào báo cáo/artifact; nếu lộ phải thu hồi |
| Dữ liệu cá nhân/production | Email, định danh người dùng, request body, dữ liệu giao dịch | Loại bỏ hoặc khử định danh; chỉ giữ khi có mục đích và quyền rõ ràng |

Phân loại cần được áp dụng theo nội dung thực tế, không chỉ theo tên file. Một báo cáo coverage có thể chứa source path; một file JSON có thể chứa token trong trường URL; một archive có thể chứa file ẩn mà glob upload không hiển thị.

Đối với mỗi loại artifact, ghi rõ:

- Mục đích và người nhận.
- Trường dữ liệu cần thiết.
- Trường dữ liệu phải loại bỏ hoặc che.
- Repository, workflow và role được phép đọc.
- Thời hạn lưu và cách xóa.
- Có cần encryption, approval hoặc audit riêng không.

Nếu chưa xác định được người nhận hoặc mục đích, không upload dữ liệu đó vào kho chia sẻ chung.

## 3. Các đường rò rỉ thường gặp trong CI/CD

### Log và output của lệnh

Secret có thể xuất hiện khi bật shell trace, debug mode, verbose HTTP hoặc in toàn bộ environment. Một lệnh thất bại đôi khi in URL có credential, request header hoặc nội dung file cấu hình.

Không dùng các mẫu như:

- In toàn bộ environment bằng `env`, `printenv` hoặc lệnh tương đương trong job có secret.
- Bật `set -x` quanh lệnh nhận token hoặc password.
- In command line chứa token hoặc URL có userinfo.
- Dump request/response body khi chưa lọc trường nhạy cảm.
- Bật debug trace của action/plugin trong job có quyền production.

Chỉ in metadata cần thiết như version, exit code, run ID và digest. Nếu cần debug, dùng dữ liệu giả hoặc môi trường không có secret; tránh bật trace trong bước nhạy cảm.

### Báo cáo test và scanner

Test framework có thể ghi payload, header hoặc fixture vào XML/HTML. Scanner có thể thêm code snippet, secret match, đường dẫn source hoặc URL nội bộ vào SARIF. Kiểm tra cấu hình output của từng công cụ, bật chế độ redact nếu có và giới hạn trường được xuất.

Không nên upload toàn bộ thư mục scanner output nếu trong đó có raw request, database cache hoặc file tạm. Chọn đúng report cần thiết và tạo bản đã làm sạch cho người nhận.

### Workspace và archive

Các lệnh nén kiểu `zip -r result.zip .` hoặc upload `**/*` có thể đưa cả file ẩn, credential helper, cache và thư mục metadata vào artifact. Dùng danh sách file được phép (allowlist) và loại trừ rõ file nhạy cảm. Kiểm tra nội dung archive trước khi upload.

### Cache và artifact trung gian

Cache có thể tồn tại qua nhiều job hoặc branch. Nếu job không tin cậy ghi dữ liệu vào cache mà job đặc quyền dùng lại, dữ liệu có thể bị thay đổi hoặc chứa mã độc. Không dùng cache chung giữa pull request/fork và job publish/deploy. Không cache secret, file cấu hình có credential hoặc output chứa dữ liệu production.

## 4. Ngăn secret xuất hiện trong log và report

Ưu tiên ngăn dữ liệu nhạy cảm đi vào output ngay từ nguồn:

- Không truyền secret qua command line nếu có thể xuất hiện trong process list hoặc log.
- Dùng secret store và cơ chế injection được nền tảng hỗ trợ; chỉ đưa secret vào đúng step cần dùng.
- Không lưu token vào file trong workspace trừ khi công cụ bắt buộc; nếu cần, dùng file tạm có quyền truy cập tối thiểu và xóa ngay sau khi dùng.
- Tắt shell tracing và verbose logging trong bước nhạy cảm.
- Không dump environment, request header hoặc toàn bộ config.
- Dùng dữ liệu tổng hợp/ẩn danh trong test và báo cáo.
- Cấu hình scanner để không xuất giá trị secret đầy đủ; chỉ lưu loại phát hiện, vị trí đã rút gọn và fingerprint khi cần.
- Giới hạn exception message và stack trace nếu có thể chứa dữ liệu người dùng.

Cơ chế mask của nền tảng CI chỉ là lớp hỗ trợ. GitHub Actions có thể che một số giá trị secret đã đăng ký trong log, nhưng mask không bảo vệ mọi biến thể đã encode, substring, biến đổi hoặc ghi vào artifact. Không dùng masking làm lý do để cố tình in secret. Không có cơ chế tự động nào bảo đảm nhận diện mọi dữ liệu bí mật.

Nếu một secret đã được in ra log hoặc đóng gói vào artifact, hãy xem đó là sự cố lộ credential: thu hồi/luân chuyển secret và đánh giá nơi artifact đã được tải.

## 5. Làm sạch báo cáo trước khi lưu hoặc chia sẻ

Sanitization phải được thiết kế theo định dạng và schema của báo cáo. Xóa trường nhạy cảm tốt hơn thay bằng chuỗi che nếu trường đó không cần thiết. Nếu cần giữ cấu trúc để công cụ downstream đọc được, thay giá trị bằng placeholder không thể đảo ngược.

Các ví dụ:

- URL: loại bỏ username, password, query parameter và fragment có thể chứa token.
- HTTP: bỏ `Authorization`, `Cookie`, `Set-Cookie` và các header nội bộ.
- JSON/XML: loại bỏ trường `token`, `password`, `secret`, `private_key`, `session`, `email` hoặc dữ liệu định danh theo schema.
- SARIF: bỏ snippet source hoặc đường dẫn tuyệt đối nếu người nhận không cần; giữ rule ID, severity, location tương đối và fingerprint.
- JUnit: loại bỏ request/response body và dữ liệu fixture có thông tin cá nhân khỏi failure message.
- SBOM: đánh giá package nội bộ, repository URL, supplier metadata và thông tin chưa công bố; chỉ chia sẻ với nhóm cần thiết.
- Coverage: dùng relative path, bỏ tên workspace/username và không phát hành source context nếu không cần.

Không dùng một biểu thức chính quy đơn giản làm bộ lọc duy nhất cho mọi định dạng. Regex có thể bỏ sót encoding, cấu trúc lồng nhau, key lạ hoặc secret nằm trong text tự do. Ưu tiên exporter/sanitizer hiểu schema; bổ sung secret scanner sau bước làm sạch.

### Ví dụ lọc JSON theo danh sách trường

Đoạn Python sau minh họa cách bỏ các key nhạy cảm trong JSON lồng nhau. Đây là bộ lọc cơ bản; schema thực tế có thể dùng tên trường khác hoặc nhúng secret trong chuỗi tự do, nên cần review và scan bổ sung.

```python
import json
from pathlib import Path

SENSITIVE_KEYS = {
    "password", "token", "access_token", "refresh_token",
    "authorization", "cookie", "private_key", "client_secret"
}

def redact(value):
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if key.lower() in SENSITIVE_KEYS else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value

source = Path("reports/raw.json")
target = Path("reports/sanitized.json")

data = json.loads(source.read_text(encoding="utf-8"))
target.write_text(
    json.dumps(redact(data), ensure_ascii=False, indent=2),
    encoding="utf-8"
)
```

Bộ lọc này không xử lý secret nằm trong tên key khác, chuỗi tự do, URL, base64 hoặc nội dung binary. Không coi việc chạy hàm trên là bằng chứng artifact sạch. Sau sanitization cần scan lại output, kiểm tra thủ công các trường rủi ro và bảo đảm raw report chỉ được lưu trong khu vực hạn chế nếu vẫn cần cho điều tra.

## 6. Đóng gói theo allowlist và kiểm tra archive

Tạo thư mục staging riêng chỉ chứa các file đã được phê duyệt. Đừng nén trực tiếp toàn bộ workspace.

Ví dụ Bash:

```bash
set -euo pipefail

mkdir -p artifact-staging/reports

cp reports/sanitized-junit.xml artifact-staging/reports/
cp reports/sanitized-sarif.json artifact-staging/reports/
cp reports/sbom.cdx.json artifact-staging/reports/
cp dist/service.tar.gz artifact-staging/

find artifact-staging -type f -print
tar -czf result-bundle.tar.gz -C artifact-staging .

tar -tzf result-bundle.tar.gz
```

Ví dụ trên giả định staging directory mới và được kiểm soát trong workspace riêng. Trong pipeline thực tế, không dùng thao tác xóa đệ quy trên đường dẫn do input không tin cậy cung cấp. Trước khi upload, kiểm tra danh sách file, tên đường dẫn, kích thước và loại file. Chặn symlink trỏ ra ngoài staging, file ẩn không mong muốn và archive lồng chứa credential.

Các kiểm tra bổ sung:

- Giới hạn số lượng file và tổng kích thước.
- Chặn file thực thi hoặc binary nếu artifact chỉ cần báo cáo.
- Kiểm tra path traversal như `../` và đường dẫn tuyệt đối.
- Không đóng gói `.git`, `.ssh`, `.aws`, `.npmrc`, `.pypirc`, `.env`, credential helper hoặc thư mục cache.
- Kiểm tra file được sinh ra bởi tool có thể chứa raw data.
- Tính digest của bundle sau khi hoàn tất sanitization và đóng gói.

Allowlist giúp tránh upload nhầm file mới được tạo trong workspace. Denylist vẫn hữu ích như lớp bổ sung, nhưng khó đầy đủ vì tên file và vị trí credential có thể thay đổi.

## 7. Scan artifact sau khi đóng gói

Scan source trước build không đủ để chứng minh gói kết quả sạch. Secret có thể được thêm vào trong lúc test, build, package hoặc tạo báo cáo. Vì vậy, cần kiểm tra artifact cuối sau khi đóng gói.

Một cổng kiểm tra nên bao gồm:

1. Secret scanning trên file và nội dung archive.
2. Kiểm tra file ẩn, path bất thường và loại file không được phép.
3. Quét malware hoặc binary không mong muốn nếu phù hợp.
4. Kiểm tra PII và dữ liệu production theo policy.
5. Kiểm tra kích thước, số lượng file và MIME/type.
6. Xác minh manifest chỉ liệt kê artifact đã được phê duyệt.
7. Tính digest sau cùng và liên kết với provenance.

Scanner cần được chạy bằng công cụ đã pin và được review. Kết quả scan cũng có thể chứa dữ liệu nhạy cảm; giới hạn quyền đọc raw report và chỉ phát hành bản đã làm sạch.

Không bỏ qua phát hiện secret chỉ vì nó nằm trong test fixture hoặc file mẫu. Nếu giá trị là credential thật hoặc có khả năng dùng được, phải xác minh và xử lý như secret. Nếu là false positive, ghi lý do và fingerprint theo quy trình suppression, không đưa giá trị nhạy cảm vào exception comment.

## 8. Giới hạn quyền truy cập và thời hạn lưu artifact

Ngay cả báo cáo đã làm sạch vẫn có thể chứa source, kiến trúc hoặc lỗ hổng chưa công bố. Quyền đọc phải theo mục đích:

- Chỉ cho repository/team hoặc security group cần thiết truy cập.
- Tách raw diagnostic bundle khỏi report đã được phép chia sẻ rộng hơn.
- Không cho pull request/fork tải artifact của workflow đặc quyền nếu artifact chứa thông tin nội bộ.
- Không dùng URL công khai hoặc signed URL có thời hạn quá dài cho dữ liệu nhạy cảm.
- Mã hóa khi truyền và khi lưu theo khả năng của artifact store/registry.
- Dùng retention phù hợp với nhu cầu điều tra và yêu cầu lưu trữ; không giữ raw data vô thời hạn.
- Kiểm tra quyền xóa, tải xuống và quản trị retention.
- Audit ai đã upload, download, xóa hoặc thay đổi metadata.

Trong GitHub Actions, `retention-days` có thể giới hạn thời gian lưu artifact của workflow run trong phạm vi cấu hình repository/organization. Đây không thay thế access control; người có quyền truy cập run vẫn có thể tải artifact trong thời gian nó tồn tại. Đối với artifact chứa dữ liệu nhạy cảm, dùng thời hạn ngắn nhất đáp ứng mục đích và cân nhắc tách sang store có ACL chi tiết hơn.

## 9. Ví dụ workflow: tạo report đã làm sạch rồi mới upload

Ví dụ dưới đây minh họa thứ tự xử lý. Các action dùng placeholder SHA đầy đủ đã review. Script sanitization và scanner phải được kiểm tra theo schema report của dự án.

```yaml
name: test-and-report

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests without production secrets
        run: ./ci/test-with-synthetic-data.sh

      - name: Generate raw reports
        if: always()
        run: ./ci/export-reports.sh

      - name: Sanitize reports
        if: always()
        run: ./ci/sanitize-reports.sh reports/raw reports/sanitized

      - name: Scan sanitized bundle
        if: always()
        run: ./ci/scan-artifact-for-secrets.sh reports/sanitized

      - name: Upload approved reports
        if: always()
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: sanitized-reports
          path: |
            reports/sanitized/junit.xml
            reports/sanitized/results.sarif
            reports/sanitized/sbom.cdx.json
          if-no-files-found: warn
          retention-days: 5
```

Điểm cần review:

1. Job test không nhận secret production và dùng dữ liệu tổng hợp. Nếu test cần credential, cấp credential test có scope nhỏ và chỉ cho step cần thiết.
2. Raw reports và sanitized reports nằm ở thư mục riêng. Không upload raw directory bằng glob.
3. Sanitizer phải xử lý đúng schema và được test bằng fixture có secret giả để chứng minh trường nhạy cảm được loại bỏ.
4. Secret scan chạy trên output cuối trước upload. Nếu scanner phát hiện secret, upload phải bị chặn hoặc chỉ đưa raw evidence vào store hạn chế theo quy trình incident.
5. Upload action được pin SHA; artifact chỉ gồm các file được allowlist và retention ngắn.
6. `if: always()` giúp thu report khi test thất bại, nhưng không được bỏ qua lỗi sanitization hoặc secret scan. Trong workflow thực tế, cần lưu trạng thái gate và chỉ upload bản sanitized khi bước kiểm tra thành công.
7. Với pull request từ fork, kiểm tra quyền đọc artifact và khả năng lộ source/report nội bộ; không cấp secret hoặc runner đặc quyền cho job.

Ví dụ minh họa thứ tự công việc, không phải sanitizer hoàn chỉnh. Gate phải fail closed: nếu sanitizer hoặc scan không chạy/không xác định được kết quả, artifact không được phát hành.

## 10. Xử lý raw report và dữ liệu cần cho điều tra

Đôi khi đội bảo mật cần raw report để điều tra sâu. Điều đó không có nghĩa raw report nên được đặt trong artifact thông thường.

Có thể tách hai luồng:

- **Report đã làm sạch:** dành cho developer/team cần khắc phục; chỉ chứa finding, severity, vị trí tương đối, fingerprint và hướng dẫn xử lý.
- **Evidence thô:** chỉ dành cho nhóm incident/security được ủy quyền; lưu trong khu vực hạn chế, có mã hóa, audit truy cập và retention được xác định.

Nếu cần giữ raw report:

- Lưu ở security evidence store với ACL riêng, không đính kèm vào PR comment hoặc build summary.
- Gắn incident/run ID, owner, mục đích và thời điểm hết hạn.
- Không gửi qua chat, email hoặc issue công khai.
- Hạn chế người có thể tạo link tải; link phải ngắn hạn và có xác thực.
- Xóa theo retention policy sau khi hoàn tất điều tra.
- Ghi lại mọi lần truy cập và export.

Không sao chép raw report sang nhiều nơi chỉ để tiện xem. Mỗi bản sao làm tăng số nơi cần kiểm soát và xóa khi hết hạn.

## 11. Ứng phó khi phát hiện dữ liệu nhạy cảm trong artifact

Nếu secret, token hoặc dữ liệu production xuất hiện trong report/bundle:

1. Dừng phát hành hoặc chia sẻ artifact và thu hồi link tải nếu có.
2. Xác định artifact ID, run ID, digest, store, thời điểm upload và người có quyền truy cập.
3. Thu hồi/luân chuyển credential bị lộ; không chỉ xóa chuỗi khỏi report.
4. Kiểm tra audit log để xác định ai đã tải hoặc truy cập artifact.
5. Xóa hoặc quarantine các bản sao theo chính sách; kiểm tra cache, mirror, retention và bản download đã tạo.
6. Tạo report đã làm sạch mới, scan lại và tạo digest/provenance mới.
7. Xác định nguồn rò rỉ: command output, test fixture, scanner, sanitizer, archive glob hay action.
8. Sửa pipeline, bổ sung test regression cho sanitizer và cập nhật policy.
9. Ghi nhận phạm vi ảnh hưởng, quyết định thông báo và bằng chứng xử lý theo quy trình tổ chức.

Nếu artifact có chứa private key hoặc token, phải coi credential đã bị lộ dù chưa có bằng chứng bị sử dụng. Nếu chỉ xóa artifact mà không thu hồi credential, bản sao đã tải xuống vẫn có thể được dùng.

## 12. Kiểm toán và checklist trước khi upload

Một record kiểm toán nên ghi:

- Repository, workflow revision, run ID và source commit.
- Tên artifact, file list, digest, kích thước và classification.
- Sanitizer/scanner version và kết quả gate.
- Người hoặc policy phê duyệt, store/registry đích và retention.
- ACL/role được phép đọc, download event và deletion event.
- Liên kết đến provenance và incident ID nếu có.

Checklist:

- **Classification:** Mỗi report/bundle đã được phân loại và có người nhận rõ ràng?
- **Logs:** Không bật trace hoặc in environment/credential trong bước nhạy cảm?
- **Reports:** SARIF, JUnit, coverage, SBOM và scanner output đã loại bỏ trường không cần thiết?
- **PII:** Dữ liệu production đã được loại bỏ hoặc khử định danh theo policy?
- **Archive:** Dùng allowlist; đã kiểm tra file ẩn, symlink, path traversal và kích thước?
- **Secret scan:** Đã quét artifact cuối sau khi đóng gói?
- **Sanitizer:** Lỗi sanitizer hoặc scanner có chặn upload không?
- **Access:** Chỉ team/workflow cần thiết có thể đọc artifact?
- **Retention:** Thời hạn lưu phù hợp; raw evidence được tách và bảo vệ?
- **Transfer:** Digest và provenance được ghi nhận, xác minh sau download?
- **Audit:** Có log upload/download/delete và chủ sở hữu xử lý?
- **Incident:** Có thể thu hồi credential, quarantine artifact và xác định consumer bị ảnh hưởng?

Security gate nên chặn upload nếu artifact chứa secret thật, dữ liệu cá nhân ngoài phạm vi, file không nằm trong allowlist, sanitizer không thành công hoặc người nhận có quyền rộng hơn chính sách. Không cho job tự đánh dấu finding là an toàn mà không có review được ghi nhận.

## Kết luận

Báo cáo và gói kết quả là một phần của bề mặt tấn công của pipeline vì chúng có thể chứa credential, source, dữ liệu production và chi tiết nội bộ. Hãy phân loại dữ liệu, ngăn secret đi vào log, làm sạch báo cáo theo schema, đóng gói bằng allowlist, scan artifact cuối, giới hạn quyền đọc và retention. Giữ raw evidence trong khu vực riêng có audit khi thực sự cần điều tra. Khi artifact chỉ chứa dữ liệu cần thiết và được xác minh trước khi chia sẻ, pipeline vừa cung cấp đủ bằng chứng vận hành vừa giảm nguy cơ rò rỉ thông tin.
