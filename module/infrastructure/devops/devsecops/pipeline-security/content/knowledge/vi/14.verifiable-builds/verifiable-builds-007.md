# Chạy kiểm thử mà không cho mã kiểm thử sửa đầu ra đã được xác nhận

Trong module `DEVSECOPS_PIPELINE_SECURITY`, một bản dựng có thể đã được kiểm tra digest, chữ ký và provenance trước khi chuyển sang giai đoạn kiểm thử hoặc phát hành. Tuy nhiên, nếu mã kiểm thử có thể ghi vào chính artifact đã được xác nhận, kết quả xác minh ban đầu không còn đại diện cho nội dung đang được sử dụng. Một test script, plugin, test fixture hoặc tiến trình con có thể vô tình hoặc cố ý sửa binary, package, image, manifest hay file cấu hình sau khi digest đã được tính.

Vì vậy, pipeline cần tách **artifact đầu vào đã xác minh** khỏi **không gian làm việc của test**. Artifact gốc phải được giữ nguyên và chỉ đọc; mã kiểm thử chỉ được ghi vào thư mục tạm, bản sao làm việc hoặc tài nguyên kiểm thử riêng. Kết quả test cần được liên kết với digest của artifact đã kiểm tra, phiên bản test suite và môi trường thực thi. Sau khi kiểm thử, pipeline phải xác nhận artifact gốc vẫn có cùng digest và chỉ promote đúng nội dung đã được xác minh.

## 1. Vấn đề: kiểm thử có thể làm mất hiệu lực xác minh trước đó

Quy trình verifiable build thường tạo artifact, tính digest, tạo provenance và có thể ký artifact. Giai đoạn tiếp theo tải artifact, xác minh chữ ký/provenance rồi chạy test. Nếu test chạy trực tiếp trên thư mục artifact với quyền ghi, các file có thể bị thay đổi sau bước xác minh.

Một số tình huống điển hình:

- Test script cập nhật file cấu hình hoặc binary trong thư mục build để phù hợp môi trường test.
- Integration test chạy migration hoặc công cụ chuẩn bị dữ liệu làm thay đổi file trong package.
- Plugin test tạo file bên cạnh binary và ghi đè file cùng tên do đường dẫn tìm kiếm không rõ ràng.
- Test harness giải nén artifact vào thư mục có quyền ghi rồi vô tình dùng thư mục đó làm nguồn phát hành.
- Mã test bị kiểm soát bởi pull request cố sửa artifact để chèn payload trước khi upload.
- Một tiến trình nền tiếp tục chạy sau khi test kết thúc và sửa file trước khi bước publish sử dụng.
- Test report hoặc script cleanup ghi đè manifest, checksum file hoặc metadata nằm cùng thư mục artifact.

Nếu pipeline chỉ kiểm tra digest trước test, rồi publish thư mục sau test, nó có thể phát hành nội dung khác với nội dung đã xác minh. Chữ ký trên digest cũ vẫn hợp lệ về mặt mật mã, nhưng không chứng minh file đã thay đổi là cùng artifact đó.

Ví dụ chuỗi sai:

```text
Download artifact
    -> Verify signature and digest
    -> Run tests with write access to artifact directory
    -> Upload the same directory as release artifact
```

Trong chuỗi này, bước test nằm giữa xác minh và publish có quyền sửa đối tượng được xác minh. Pipeline không còn bảo đảm rằng artifact cuối cùng giống artifact đã qua kiểm chứng.

## 2. Phân biệt artifact gốc, bản sao kiểm thử và kết quả kiểm thử

Hãy đặt tên và đường dẫn riêng cho ba loại dữ liệu:

1. **Artifact gốc (verified input):** file/package/image nhận từ build đã xác minh; được định danh bằng digest; không cho test ghi.
2. **Không gian làm việc kiểm thử (test workspace):** bản sao hoặc nội dung được giải nén từ artifact gốc; có thể ghi trong phạm vi test; bị xóa sau khi hoàn tất.
3. **Bằng chứng kiểm thử (test evidence):** report, log đã lọc, kết quả, phiên bản test suite và metadata; được lưu riêng và gắn với digest artifact.

| Dữ liệu | Quyền truy cập đề xuất | Vòng đời |
|---|---|---|
| Artifact gốc đã xác minh | Read-only đối với job test; không cho tiến trình test thay đổi | Giữ nguyên đến khi promote hoặc hết hạn lưu trữ |
| Bản sao kiểm thử | Read/write cho test process trong sandbox | Tạo mới cho mỗi lần chạy; xóa sau test |
| Test fixture và dữ liệu mẫu | Read-only nếu có thể; dữ liệu thay đổi đặt trong thư mục riêng | Chỉ tồn tại trong test workspace hoặc dịch vụ test tạm |
| Test report | Ghi vào thư mục output riêng; không cùng thư mục artifact | Upload riêng sau khi kiểm tra định dạng và nguồn |
| Digest/provenance/signature | Chỉ đọc; lưu tách biệt hoặc trong kho bằng chứng | Gắn với artifact cụ thể, không bị test ghi đè |
| Cache | Phân vùng theo artifact, test suite và trust level | Không dùng làm nguồn phát hành nếu chưa xác minh |

Không đặt report, file tạm hoặc log cạnh artifact gốc nếu bước sau dùng thao tác upload thư mục đệ quy. Tách đường dẫn giúp giảm nguy cơ vô tình đưa file kiểm thử vào package phát hành hoặc thay thế file gốc bằng bản đã chỉnh sửa.

## 3. Xác minh artifact trước khi kiểm thử

Trước khi chạy test, pipeline cần xác định chính xác artifact sẽ được kiểm thử và nguồn gốc của nó.

Các kiểm tra thường cần:

- Repository và revision nguồn tạo artifact.
- Workflow/run ID và job tạo artifact.
- Digest của file hoặc image được tải về.
- Chữ ký hoặc attestation nếu quy trình phát hành yêu cầu.
- Provenance xác định builder, source, build parameters và materials.
- Kết quả security gate liên quan đến đúng digest/revision.
- Loại artifact, định dạng và đường dẫn được phép sử dụng.

Không chỉ tin tên file hoặc tên artifact. Tên `release.zip`, `latest` hay `build-123` không xác định duy nhất nội dung. Dùng digest mật mã làm định danh nội dung và xác minh digest bằng nguồn bằng chứng đáng tin cậy. Với container image, dùng digest thay cho tag có thể di chuyển. Với package nhiều file, có thể xác minh archive digest trước khi giải nén và ghi nhận digest của manifest/file tree theo quy trình phù hợp.

Ví dụ kiểm tra một archive trước test:

```bash
set -euo pipefail

ARTIFACT="incoming/release.tar.gz"
EXPECTED_SHA256="<EXPECTED_SHA256_FROM_TRUSTED_BUILD_RECORD>"

printf '%s  %s\n' "$EXPECTED_SHA256" "$ARTIFACT" | sha256sum --check --status
mkdir -p verified-input
install -m 0444 "$ARTIFACT" verified-input/release.tar.gz
chmod 0555 verified-input
chmod 0444 verified-input/release.tar.gz
```

`EXPECTED_SHA256_FROM_TRUSTED_BUILD_RECORD` là placeholder; giá trị kỳ vọng phải lấy từ provenance/attestation hoặc kênh build record được xác thực, không lấy từ cùng thư mục đầu vào chưa tin cậy. Ví dụ dùng GNU `sha256sum` và quyền Unix; trên nền tảng khác, dùng công cụ tương đương và ACL phù hợp. Quyền file chỉ là một lớp bảo vệ; cần bảo đảm user chạy test không có quyền đổi owner, mount lại thư mục hoặc ghi qua đường dẫn khác.

Nếu artifact là container image, xác minh digest của image được pull và cấu hình runtime chạy đúng digest đó. Không pull lại theo tag sau khi test rồi giả định nội dung giống lần đã kiểm tra.

## 4. Giữ artifact gốc ở chế độ chỉ đọc

Artifact gốc nên được đặt ở vị trí mà process test chỉ có quyền đọc. Cách thực hiện phụ thuộc hệ điều hành, runner và nền tảng lưu trữ.

Các lựa chọn thường dùng:

- Mount thư mục artifact vào container bằng chế độ read-only.
- Đặt ACL/permission chỉ đọc cho user chạy test và giữ quyền quản trị ở process điều phối tin cậy.
- Dùng object storage với quyền đọc cho job test, không cấp quyền ghi/xóa.
- Dùng volume read-only hoặc snapshot bất biến.
- Giữ artifact trong kho lưu trữ theo digest và tải bản sao mới cho mỗi test run.
- Tách tài khoản service của test khỏi tài khoản có quyền publish hoặc quản trị artifact store.

Ví dụ container nhận artifact read-only và ghi report ở vùng riêng:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --network=none \
  --mount type=bind,src="$PWD/verified-input",dst=/artifact,readonly \
  --mount type=bind,src="$PWD/test-output",dst=/test-output \
  registry.example.com/test-runner@sha256:<APPROVED_TEST_IMAGE_DIGEST> \
  /opt/tests/run.sh /artifact/release.tar.gz /test-output
```

Digest image trong ví dụ là placeholder và phải được pin theo image đã duyệt. `--network=none` phù hợp với test không cần dịch vụ ngoài; nếu cần database hoặc API test, cấp network riêng chỉ đến các endpoint test. Không mount Docker socket, secret store hoặc thư mục workspace của job khác. Test runner image cũng là thành phần cần được xác minh và cập nhật.

Read-only mount ngăn process ghi qua mount đó, nhưng không ngăn nó tạo một bản sao có thể sửa ở nơi khác. Điều này có thể chấp nhận được nếu bản sao nằm trong test workspace và không thể trở thành artifact phát hành mà không qua kiểm tra riêng. Điểm quan trọng là bước publish phải tham chiếu artifact gốc theo digest, không lấy thư mục test workspace.

## 5. Khi test cần giải nén hoặc thay đổi trạng thái

Nhiều loại test cần ghi dữ liệu. Ứng dụng có thể ghi cache, tạo file database, cập nhật file runtime, sinh log hoặc chạy migration. Không nên vì thế mở quyền ghi trên artifact gốc.

Thay vào đó, tạo workspace mới từ artifact đã xác minh:

1. Xác minh digest của archive hoặc image.
2. Giữ bản gốc ở thư mục read-only.
3. Giải nén/copy sang thư mục test riêng.
4. Chạy test trên bản sao hoặc mount artifact vào runtime read-only.
5. Đặt file tạm, database, cache và report ở vùng ghi riêng.
6. Sau test, xóa workspace và tài nguyên tạm.
7. Tính lại digest artifact gốc và xác nhận không đổi.
8. Publish/promote bản gốc theo digest đã xác minh.

Ví dụ:

```bash
set -euo pipefail

SOURCE="verified-input/release.tar.gz"
TEST_ROOT="test-workspace"
REPORT_ROOT="test-output"
EXPECTED_SHA256="<EXPECTED_SHA256_FROM_TRUSTED_BUILD_RECORD>"

mkdir -p "$TEST_ROOT" "$REPORT_ROOT"
tar -xzf "$SOURCE" -C "$TEST_ROOT"

# Mã ứng dụng và test chạy trên bản sao trong TEST_ROOT.
./ci/run-integration-tests.sh "$TEST_ROOT" "$REPORT_ROOT"

# Artifact gốc vẫn phải khớp digest đã xác minh.
printf '%s  %s\n' "$EXPECTED_SHA256" "$SOURCE" | sha256sum --check --status
```

Script ví dụ giả định archive đã được kiểm tra định dạng và giải nén trong sandbox. Khi xử lý archive không tin cậy, cần phòng path traversal, symlink/hardlink bất thường, file quá lớn và số lượng file quá nhiều. Không giải nén archive trực tiếp vào workspace phát hành hoặc đường dẫn có thể ghi đè file hệ thống. Test script chỉ nhận đường dẫn bản sao và report; không được nhận đường dẫn có quyền ghi đến artifact gốc.

Nếu test yêu cầu chạy ứng dụng từ archive mà không cần thay đổi file, có thể mount nội dung đã giải nén read-only và chuyển mọi trạng thái runtime sang thư mục riêng. Với database migration, tạo database tạm hoặc schema riêng; không dùng database production và không lưu state test vào artifact.

## 6. Tách quyền của test runner khỏi quyền phát hành

Mã kiểm thử thường phức tạp và có thể đến từ repository hoặc dependency. Vì vậy, job test không nên nhận quyền publish, ký hoặc deploy chỉ vì nó cần kiểm tra artifact.

Một phân tách phù hợp:

| Job | Quyền đối với artifact | Credential | Đầu ra |
|---|---|---|---|
| Verify input | Đọc artifact và provenance | Không cần secret ứng dụng | Kết quả xác minh digest/chữ ký |
| Test | Đọc artifact gốc; ghi test workspace/report | Không có publish/deploy credential | Test evidence gắn với digest |
| Gate evaluation | Đọc report và metadata | Quyền đọc policy nếu cần | Quyết định pass/fail |
| Publish | Đọc đúng artifact đã xác minh; ghi registry đích | Token ghi hẹp hoặc OIDC role | Artifact được publish theo digest |
| Deploy | Đọc artifact đã publish theo digest | Role môi trường tương ứng | Deployment record |

Không dùng cùng một token có quyền ghi registry cho job test. Không cấp `id-token: write` cho job test nếu test không cần gọi dịch vụ ngoài bằng workload identity. Nếu test cần một dịch vụ hỗ trợ, dùng identity riêng có quyền chỉ trên tài nguyên test, không phải role phát hành.

Một runner test cũng không nên dùng chung workspace hoặc cache ghi được với runner publish. Nếu test runner bị xâm nhập, attacker không được phép sửa file trong release workspace hoặc thay đổi runner agent. Ưu tiên runner tạm thời cho test mã không tin cậy và hủy sau khi hoàn tất.

## 7. Mã kiểm thử cũng là đầu vào cần kiểm soát

Mã test không mặc nhiên đáng tin hơn mã ứng dụng. Test suite có thể được sửa trong pull request, package test có thể có lifecycle hook, plugin test có thể chạy mã bên ngoài và dữ liệu fixture có thể chứa payload đặc biệt.

Trước khi chạy test trên artifact đã xác minh, xác định:

- Test suite đến từ repository/ref nào và revision nào?
- Ai có quyền thay đổi test script, test runner image và plugin?
- Test có chạy action hoặc dependency bên thứ ba không?
- Test có cần secret, network hoặc quyền ghi filesystem không?
- Test có thể truy cập artifact gốc qua đường dẫn khác hoặc mount khác không?
- Test có thể ghi cache, output, report hoặc file được job sau sử dụng không?
- Test có thể tạo process nền hoặc tiếp tục chạy sau khi job kết thúc không?

Nếu test code đến từ pull request, hãy chạy trong runner/VM cô lập, không cấp secret phát hành và không cho ghi vào artifact gốc. Nếu test suite phải được tin cậy để quyết định phát hành, bảo vệ file test bằng review phù hợp và ghi lại revision test suite trong test evidence.

Một kết quả test `PASS` chỉ có ý nghĩa khi biết chính xác test suite nào đã chạy trên artifact nào trong môi trường nào. Nếu test script có thể bị thay đổi mà không ghi nhận revision, bằng chứng test khó kiểm toán.

## 8. Bảo vệ artifact khi test qua container hoặc VM

Container và VM giúp tạo môi trường test riêng, nhưng cần giữ ranh giới read-only đối với artifact gốc.

**Container:** mount artifact read-only, root filesystem read-only nếu có thể, chạy user không đặc quyền, bỏ capability không cần, giới hạn process/CPU/memory và chỉ mount report directory có quyền ghi. Không cấp container socket hoặc mount host workspace ghi rộng.

**VM:** tải artifact theo digest vào guest, giữ bản gốc trên volume read-only hoặc kiểm soát quyền file; không chia sẻ thư mục host có quyền ghi. Test có thể tạo bản sao trên disk guest tạm. Hủy guest/disk sau job và giữ artifact gốc trong kho bất biến.

**Process sandbox:** nếu test chạy trực tiếp trên host, dùng user riêng, ACL/permission, sandbox policy và thư mục riêng. Không chạy dưới cùng UID với agent hoặc process giữ credential. Cách này có mức cách ly thấp hơn VM và cần đánh giá theo threat model.

Không giả định rằng snapshot hoặc read-only flag của công cụ tự bảo vệ toàn bộ đường dẫn. Kiểm tra symlink, bind mount, hardlink, quyền owner, process có quyền root/admin và đường truy cập đến object storage. Nếu test runner có thể đổi ACL hoặc mount lại volume, cần tách quyền quản trị khỏi process test.

## 9. Kiểm tra digest trước và sau test

Một kiểm tra quan trọng là tính lại digest của artifact gốc sau khi test kết thúc. Digest sau test phải bằng digest đã xác minh trước test. Đây là kiểm tra phát hiện thay đổi; nó không thay thế read-only permission và không chứng minh test không tác động đến bản sao hoặc môi trường khác.

Quy trình tối thiểu:

```text
1. Nhận artifact và provenance từ nguồn tin cậy.
2. Xác minh chữ ký/provenance và digest kỳ vọng.
3. Đặt artifact gốc vào vùng chỉ đọc.
4. Chạy test trên bản sao hoặc mount read-only.
5. Thu test report ở vùng riêng.
6. Tính lại digest artifact gốc.
7. Nếu digest thay đổi: fail pipeline, không publish, giữ bằng chứng để điều tra.
8. Nếu digest không đổi và test gate đạt: promote chính artifact gốc theo digest.
```

Nếu artifact là một thư mục nhiều file, cần xác định cách tạo digest ổn định cho file tree: chuẩn hóa thứ tự đường dẫn, metadata cần thiết, symlink và permission theo một quy tắc đã định nghĩa. Cách đơn giản hơn là đóng gói thành archive bất biến rồi xác minh digest của archive. Với OCI image, dùng digest manifest/layer theo chuẩn registry và giữ tham chiếu digest xuyên suốt các bước.

Không tính digest từ một file checksum nằm cạnh artifact nếu file đó cũng có thể bị thay đổi bởi cùng job. Giá trị kỳ vọng phải đến từ build record/provenance được xác thực hoặc hệ thống lưu trữ tin cậy. Kết quả so sánh cần được ghi vào audit và liên kết với run ID.

## 10. Gắn kết quả test với đúng artifact

Test evidence nên ghi rõ đối tượng được kiểm thử. Nếu chỉ lưu `tests-passed=true`, nhóm không thể chứng minh kết quả đó áp dụng cho artifact đang được phát hành.

Các trường nên có:

- Artifact digest và loại artifact.
- Repository, source commit SHA và build run ID.
- Provenance/attestation reference đã xác minh.
- Test suite repository/ref/commit hoặc phiên bản bất biến.
- Test runner image digest và cấu hình môi trường quan trọng.
- Phiên bản test framework, plugin và dependency test.
- Thời điểm chạy, job ID/run ID và kết quả từng gate.
- Digest của test report hoặc vị trí lưu bằng chứng bất biến.
- Quyết định pass/fail và policy version.

Ví dụ metadata minh họa:

```json
{
  "subject": {
    "name": "payments-api-release.tar.gz",
    "digest": {
      "sha256": "<VERIFIED_ARTIFACT_DIGEST>"
    }
  },
  "source": {
    "repository": "acme/payments-api",
    "commit": "<SOURCE_COMMIT_SHA>",
    "buildRun": "build-4821"
  },
  "test": {
    "suiteRevision": "<TEST_SUITE_COMMIT_SHA>",
    "runnerImage": "registry.example.com/ci-test@sha256:<TEST_IMAGE_DIGEST>",
    "result": "passed",
    "policyVersion": "release-gates-v4"
  }
}
```

Các giá trị trong ví dụ là placeholder. Đây là metadata khái niệm, không phải schema attestation chuẩn. Trong hệ thống thực tế, dùng định dạng và chữ ký attestation được nền tảng hỗ trợ; ký hoặc lưu kết quả bằng danh tính phù hợp. Test evidence cần được bảo vệ khỏi việc job test tự sửa sau khi hoàn tất.

Nếu test chạy trên bản sao đã giải nén, evidence vẫn phải trỏ về digest của archive gốc và ghi cách tạo workspace. Nếu test thực sự biến đổi artifact theo yêu cầu nghiệp vụ, kết quả biến đổi phải được coi là một artifact mới: tạo digest mới, build/provenance mới hoặc attestation liên kết rõ đầu vào và phép biến đổi. Không gọi bản đã sửa là cùng artifact đã xác minh ban đầu.

## 11. Chỉ promote đúng artifact đã được kiểm thử

Sau khi test pass, pipeline cần phát hành chính đối tượng đã được xác minh và kiểm thử. Không build lại, tải lại theo tag hoặc đóng gói lại từ workspace test rồi mặc định nội dung giống nhau.

Quy trình promote an toàn:

1. Giữ artifact gốc trong kho hoặc thư mục bất biến theo digest.
2. Xác nhận digest sau test không thay đổi.
3. Xác nhận test evidence tham chiếu đúng digest và test suite revision.
4. Đánh giá security gate và approval theo policy.
5. Publish/copy artifact theo digest, không dựa vào tag có thể di chuyển.
6. Sau khi publish, xác minh digest tại registry đích.
7. Ghi lại registry URI, digest, provenance, test evidence và deployment reference.

Nếu cần đổi tên hoặc thêm tag, thao tác đó phải trỏ đến cùng digest. Không tạo lại image hoặc archive từ test workspace chỉ để thêm metadata. Nếu quy trình bắt buộc sửa package metadata, tạo một artifact mới và thực hiện lại bước xác minh/test theo policy.

## 12. Ví dụ workflow tách xác minh, test và publish

Ví dụ GitHub Actions dưới đây minh họa ranh giới giữa job xác minh, job test và job publish. Các action SHA là placeholder cần thay bằng commit SHA đầy đủ đã review. Cơ chế lưu trữ artifact, chữ ký/provenance và runner group phải được cấu hình theo nền tảng thực tế.

```yaml
name: verify-test-promote

on:
  workflow_dispatch:

permissions: {}

jobs:
  verify-input:
    runs-on: [self-hosted, trusted-readonly]
    permissions:
      contents: read
      actions: read
    steps:
      - name: Download artifact by run reference
        uses: actions/download-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: release-candidate
          path: incoming/
      - name: Verify provenance and digest
        run: ./ci/verify-artifact.sh incoming/release.tar.gz
      - name: Store verified input
        run: ./ci/store-by-digest-readonly.sh incoming/release.tar.gz

  test-artifact:
    needs: verify-input
    runs-on: [self-hosted, ephemeral-test]
    permissions:
      contents: read
    steps:
      - name: Fetch verified artifact read-only
        run: ./ci/fetch-verified-by-digest.sh --read-only test-input/
      - name: Run isolated tests
        run: ./ci/run-tests-on-copy.sh test-input/release.tar.gz test-output/
      - name: Check original digest unchanged
        run: ./ci/verify-original-digest.sh test-input/release.tar.gz
      - name: Upload test evidence separately
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: test-evidence
          path: test-output/

  publish:
    needs: [verify-input, test-artifact]
    runs-on: [self-hosted, release-publisher]
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - name: Fetch original artifact by verified digest
        run: ./ci/fetch-original-by-digest.sh release-input/
      - name: Verify test evidence and digest
        run: ./ci/verify-test-evidence.sh release-input/ test-evidence/
      - name: Publish original artifact by digest
        run: ./ci/publish-by-digest.sh release-input/
```

Đây là ví dụ kiến trúc, không phải workflow có thể dùng nguyên trạng. Cần bảo đảm `store-by-digest-readonly.sh` lưu artifact trong kho có quyền ghi chỉ thuộc job tin cậy; job test chỉ được đọc object đã lưu; job publish lấy lại cùng object theo digest. Các script `verify-*` phải kiểm tra chữ ký/provenance, digest, run ID, commit SHA và policy, không chỉ kiểm tra file tồn tại. Test evidence phải được xác thực và ràng buộc với digest gốc. Nếu artifact được truyền qua GitHub Actions artifact service, cần xác minh run nguồn và digest vì artifact name tự nó không phải bằng chứng về nguồn gốc.

`permissions` ở ví dụ là quyền token GitHub Actions; quyền object storage hoặc registry bên ngoài cần được giới hạn riêng. Job test không có `packages: write` hay `id-token: write`, còn job publish chỉ nhận quyền đó sau khi các job trước hoàn tất. Environment `release` cần required reviewers và branch/tag restrictions được cấu hình trong nền tảng.

## 13. Xử lý khi artifact thay đổi trong lúc test

Nếu digest sau test khác digest trước test, pipeline phải coi đây là lỗi toàn vẹn. Không tự động cập nhật digest kỳ vọng theo giá trị mới và không tiếp tục publish.

Các bước điều tra:

1. Dừng publish/promote và giữ lại log, run ID, runner ID cùng artifact reference.
2. Xác định artifact gốc có được mount read-only thực sự không.
3. Kiểm tra owner, ACL, symlink, hardlink, mount và quyền quản trị của process test.
4. Xác định process nào đã ghi file; kiểm tra tiến trình con hoặc process nền còn hoạt động.
5. So sánh file tree/digest để xác định phạm vi thay đổi.
6. Kiểm tra test script, plugin, dependency và runner image có thay đổi ngoài dự kiến không.
7. Cách ly runner nếu nghi ngờ bị xâm nhập; thu hồi credential mà job có thể đã truy cập.
8. Lấy lại artifact gốc từ kho tin cậy theo digest đã xác minh; không dùng bản đã thay đổi.
9. Chạy lại test trong môi trường sạch sau khi khắc phục.
10. Ghi nhận nguyên nhân và điều chỉnh policy để ngăn tái diễn.

Nếu thay đổi là hành vi hợp lệ của test, vẫn phải tách nó khỏi artifact gốc. Ví dụ, test cần cập nhật database hoặc sinh cache thì chuyển các thay đổi sang database/schema hoặc thư mục tạm riêng. Nếu sản phẩm cần một bước biến đổi sau build, mô hình hóa bước đó như một build/transform stage có input/output digest, provenance và kiểm thử riêng.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Xác minh digest rồi test trên thư mục có quyền ghi | Test có thể sửa nội dung sau xác minh | Giữ artifact gốc read-only và test trên bản sao |
| Publish lại thư mục test workspace | Có thể phát hành file đã bị test thay đổi | Publish object gốc theo digest đã xác minh |
| Đặt report cùng thư mục artifact | Upload đệ quy có thể trộn report vào package | Tách thư mục artifact và test evidence |
| Dùng chung token publish cho job test | Mã test có thể ghi registry hoặc thay release | Tách quyền và danh tính theo job |
| Tin tag hoặc artifact name | Tag/name có thể trỏ đến nội dung khác | Dùng digest và xác minh nguồn run |
| Không kiểm tra digest sau test | Không phát hiện artifact gốc bị thay đổi | So sánh digest trước/sau và fail khi khác |
| Chạy test code từ PR trên runner phát hành | Test có thể truy cập credential hoặc workspace đặc quyền | Runner test riêng, không secret, sandbox/VM |
| Chỉ mount read-only nhưng test có quyền quản trị host | Process có thể đổi mount/ACL hoặc truy cập đường khác | Tách quyền quản trị, runner/VM riêng và kiểm tra mount thực tế |
| Chỉ ghi `tests-passed=true` | Không biết test đã chạy trên artifact nào | Gắn digest, source revision, test suite và runner vào evidence |
| Rebuild sau khi test pass | Artifact phát hành có thể khác artifact đã test | Promote chính digest đã kiểm thử; nếu rebuild thì test lại |

## 15. Checklist chạy test mà không sửa artifact đã xác minh

- [ ] Artifact được xác minh chữ ký/provenance và digest từ nguồn tin cậy trước test.
- [ ] Artifact gốc được lưu theo digest và đặt read-only đối với test process.
- [ ] Test workspace, fixture, database, cache và report có đường dẫn riêng.
- [ ] Test chạy dưới identity không có quyền publish, sign hoặc deploy.
- [ ] Test code, plugin và dependency được kiểm soát theo mức tin cậy; mã PR chạy trong runner/VM cô lập.
- [ ] Container/VM không mount host socket, credential store hoặc workspace phát hành ghi được.
- [ ] Input artifact được mount read-only; mọi thay đổi runtime đi vào bản sao hoặc tài nguyên tạm.
- [ ] Network và secret được giới hạn theo nhiệm vụ; không cấp OIDC/publish credential cho job test nếu không cần.
- [ ] Digest artifact gốc được tính lại sau test và phải trùng với digest ban đầu.
- [ ] Test evidence ghi artifact digest, source commit, test suite revision, runner image và run ID.
- [ ] Report được lưu riêng và xác minh schema/nguồn trước khi dùng làm security gate.
- [ ] Job publish lấy lại artifact gốc theo digest, không dùng test workspace hoặc tag di động.
- [ ] Digest tại registry đích được xác minh sau publish.
- [ ] Nếu digest thay đổi, pipeline dừng publish và có quy trình điều tra/cách ly runner.

Kiểm thử chỉ xác nhận đúng artifact khi nội dung được kiểm thử không bị thay đổi ngoài ý muốn trong quá trình thực thi. Giữ artifact gốc bất biến, chạy mã test trong môi trường riêng, lưu report tách biệt và liên kết bằng chứng với digest giúp pipeline chứng minh rằng artifact được publish chính là artifact đã xác minh và đã vượt qua security gate. Đây là một phần quan trọng của verifiable build: không chỉ chứng minh artifact được tạo ra từ đâu, mà còn bảo đảm nội dung đó được giữ nguyên qua kiểm thử và phát hành.
