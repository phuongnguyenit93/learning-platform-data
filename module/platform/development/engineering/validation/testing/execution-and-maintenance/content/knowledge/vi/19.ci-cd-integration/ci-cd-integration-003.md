# Gắn kết quả với commit, artifact và phiên bản được triển khai

Kết quả kiểm thử chỉ có giá trị vận hành khi đội ngũ biết chính xác **mã nguồn nào đã được kiểm tra, artifact nào được tạo ra và phiên bản nào đang chạy trong môi trường**. Một dòng CI màu xanh hoặc một báo cáo test đứng riêng lẻ không đủ để trả lời những câu hỏi đó. Khi có lỗi sau triển khai, nhóm cần lần ngược được từ phiên bản đang chạy về artifact, lần build, commit và bằng chứng kiểm thử tương ứng.

Trong quy trình tổ chức và vận hành kiểm thử, mối liên kết này giúp tái lập kết quả, điều tra defect, đánh giá phạm vi ảnh hưởng và chứng minh một bản sửa đã được kiểm tra trước khi phát hành. Nguyên tắc quan trọng là lưu định danh bất biến và liên kết chúng xuyên suốt vòng đời phát triển.

## 1. Chuỗi truy vết từ mã nguồn đến môi trường chạy

Một chuỗi truy vết cơ bản gồm các mắt xích sau:

```mermaid
flowchart LR
    A[Commit mã nguồn] --> B[CI build run]
    B --> C[Artifact và digest]
    C --> D[Kết quả kiểm thử]
    C --> E[Deployment record]
    D --> E
    E --> F[Phiên bản trong môi trường]
```

Mỗi mắt xích trả lời một câu hỏi riêng:

| Mắt xích | Định danh cần lưu | Câu hỏi được trả lời |
| --- | --- | --- |
| Commit | Repository, commit SHA, nhánh hoặc tag | Mã nguồn chính xác nào được lấy để build? |
| Build run | Pipeline/job ID, lần chạy, thời điểm, builder | Lần build nào đã tạo ra đầu ra này? |
| Artifact | Tên và phiên bản package/image, registry, digest hoặc checksum | File hoặc image chính xác nào được tạo và phân phối? |
| Test execution | Test run ID, suite/version, môi trường, kết quả và report | Artifact hoặc commit đó đã được kiểm tra như thế nào? |
| Deployment | Release/deployment ID, môi trường, artifact digest, cấu hình | Artifact nào thực sự đã được triển khai ở đâu? |

Ví dụ, một commit có thể tạo ra nhiều artifact cho các kiến trúc CPU khác nhau hoặc nhiều package. Ngược lại, cùng một artifact có thể được triển khai lần lượt lên staging rồi production. Vì vậy, chỉ ghi commit SHA hoặc nhãn phiên bản phát hành sẽ không mô tả đầy đủ toàn bộ chuỗi.

## 2. Phân biệt commit, phiên bản và digest

Ba loại định danh thường bị dùng thay thế cho nhau nhưng có ý nghĩa khác nhau:

- **Commit SHA** nhận diện một trạng thái của repository. Nó cho biết nội dung mã nguồn và lịch sử Git tại thời điểm commit. Nó không tự chứng minh binary được build ra có nội dung nào.
- **Version hoặc tag** là nhãn dễ đọc, chẳng hạn `2.4.1` hoặc `release-2026-12`. Tag giúp con người tìm phiên bản nhưng một số hệ thống cho phép tag hoặc nhãn image bị di chuyển sang nội dung khác.
- **Digest hoặc checksum** nhận diện nội dung artifact bằng giá trị băm, ví dụ SHA-256. Khi registry và công cụ triển khai hỗ trợ, digest cho phép tham chiếu đúng image/package đã được kiểm tra.

Một release có thể mang version `2.4.1`, được build từ commit `a1b2c3...` và có image digest `sha256:...`. Ba giá trị này bổ sung cho nhau. Khi triển khai container, nên ghim image theo digest thay vì chỉ dùng tag có thể thay đổi. Với package dạng file, lưu checksum của file đã phát hành và kiểm tra checksum khi tải hoặc cài đặt.

Không nên tự suy ra commit từ tên file artifact hoặc version. Build metadata phải ghi rõ quan hệ giữa commit, build run và artifact được tạo. Nếu build phụ thuộc vào cấu hình, biến đầu vào hoặc toolchain, hãy lưu phiên bản cấu hình và môi trường build cần thiết để giải thích vì sao cùng commit có thể tạo ra đầu ra khác nhau.

## 3. Gắn bằng chứng kiểm thử với đúng đầu vào

Một báo cáo test cần cho biết nó kiểm tra đối tượng nào. Có ít nhất hai tình huống:

1. **Kiểm thử mã nguồn trước khi đóng gói:** unit test hoặc một số integration test chạy trên checkout của commit. Bằng chứng cần ghi repository, commit SHA, phiên bản test suite, cấu hình và môi trường chạy.
2. **Kiểm thử artifact sau khi đóng gói:** test cài đặt package, kiểm tra container, smoke test hoặc kiểm thử tương thích phải ghi digest/checksum của artifact được đưa vào test. Chỉ ghi commit là chưa đủ nếu artifact đã qua bước build, đóng gói hoặc biến đổi.

Nếu pipeline có nhiều tầng test, mỗi lần chạy nên có một bản ghi riêng và chỉ rõ phạm vi. Ví dụ, unit test có thể kiểm tra source commit; integration test có thể kiểm tra image digest; smoke test sau triển khai cần gắn với deployment ID và môi trường cụ thể. Không gộp tất cả thành một trạng thái `passed` nếu một tầng chưa chạy hoặc chưa có bằng chứng.

Thông tin hữu ích cho một test execution gồm:

- Test run ID, pipeline run ID và lần thử (attempt) nếu có retry.
- Repository, commit SHA và phiên bản của test code/suite.
- Artifact name, version và digest nếu test sử dụng artifact đã đóng gói.
- Môi trường chạy: runner image, hệ điều hành, runtime, dependency và cấu hình liên quan.
- Phiên bản dữ liệu kiểm thử hoặc snapshot, seed ngẫu nhiên và các tham số có ảnh hưởng đến kết quả.
- Tổng số test, số pass/fail/skip, trạng thái cuối cùng và thời lượng.
- Đường dẫn report, log, trace, coverage và bằng chứng phụ trợ.

Các report phổ biến như JUnit XML hoặc báo cáo coverage có thể được lưu thành artifact của pipeline. Log và trace giúp điều tra lỗi; metadata của lần chạy giúp xác định chính xác điều kiện đã tạo ra chúng. Cần loại bỏ token, mật khẩu, dữ liệu cá nhân hoặc thông tin nhạy cảm khỏi log trước khi lưu trữ và chia sẻ.

## 4. Tạo manifest cho build và release

Một manifest là bản ghi có cấu trúc mô tả quan hệ giữa source, build, artifact, kiểm thử và deployment. Có thể lưu metadata này trong hệ thống CI, registry, hệ thống quản lý release hoặc một kho bằng chứng có kiểm soát phiên bản.

Ví dụ manifest rút gọn:

```json
{
  "release": {
    "version": "2.4.1",
    "repository": "https://example.invalid/team/service",
    "commit": "a1b2c3d4e5f6",
    "build": {
      "pipeline": "service-ci",
      "run_id": "8421",
      "run_attempt": 1,
      "builder_image": "ci-runner:2026.12"
    },
    "artifact": {
      "name": "registry.example.invalid/team/service",
      "digest": "sha256:0123456789abcdef...",
      "media_type": "container-image"
    },
    "tests": [
      {
        "stage": "unit",
        "tested_commit": "a1b2c3d4e5f6",
        "status": "passed",
        "report": "ci-artifacts/8421/junit.xml"
      },
      {
        "stage": "integration",
        "tested_artifact_digest": "sha256:0123456789abcdef...",
        "status": "passed",
        "report": "ci-artifacts/8421/integration.xml"
      }
    ],
    "deployment": {
      "environment": "staging",
      "deployment_id": "deploy-1937",
      "artifact_digest": "sha256:0123456789abcdef...",
      "config_revision": "staging-config-58",
      "status": "succeeded"
    }
  }
}
```

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Trong hệ thống thực tế, dùng URI hoặc ID có thể phân giải được tới report và bản ghi CI/deployment. Không đặt thông tin bí mật trong manifest. Nếu một trường không áp dụng, có thể bỏ trường đó hoặc ghi rõ `not_applicable`; không điền giá trị giả để làm manifest trông đầy đủ.

Manifest cần được tạo tự động từ dữ liệu của pipeline và hệ thống triển khai để tránh sai khác do nhập tay. Nên kiểm tra các điều kiện nhất quán trước khi cho phép phát hành, chẳng hạn digest trong deployment record phải bằng digest đã được kiểm thử và phê duyệt.

## 5. Quy trình CI/CD giữ nguyên liên kết bằng chứng

Một quy trình có thể tổ chức theo các bước sau:

### Bước 1: Ghi nhận đầu vào của build

Khi pipeline bắt đầu, lấy commit SHA trực tiếp từ checkout, ghi repository, branch/tag, pipeline run ID, attempt và phiên bản runner/toolchain. Nếu build dùng submodule, dependency lockfile, generated source hoặc cấu hình ngoài repository, ghi lại revision hoặc checksum tương ứng.

### Bước 2: Chạy test trên source và lưu report

Chạy các tầng kiểm thử phù hợp với thay đổi. Dù test thất bại, pipeline vẫn nên thu thập report và log đã được làm sạch để có bằng chứng điều tra. Phân biệt rõ `failed`, `skipped`, `cancelled` và `not_run`; một job bị bỏ qua không được tính là pass.

Ví dụ một bước GitHub Actions tải report lên như artifact của workflow kể cả khi bước test trước đó thất bại:

```yaml
- name: Upload test evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: test-evidence-${{ github.sha }}-${{ github.run_id }}
    path: |
      reports/junit.xml
      reports/coverage.xml
      logs/
    retention-days: 30
```

Tên artifact kết hợp commit và run ID để dễ tra cứu. Thời hạn lưu 30 ngày chỉ là ví dụ; cần đặt theo chính sách lưu bằng chứng của tổ chức và thời gian hỗ trợ release. Khi report không được tạo do job dừng quá sớm, hệ thống cần ghi nhận rõ rằng bằng chứng không có.

### Bước 3: Build một lần và định danh artifact

Sau khi các kiểm tra bắt buộc đạt, build và publish artifact. Lưu version, registry/repository, digest hoặc checksum, build run ID và commit nguồn. Với container image, lấy digest do registry/build tool trả về sau khi publish. Với package file, tính checksum trên đúng file sẽ phân phối.

Không build lại riêng cho production nếu mục tiêu là triển khai đúng artifact đã qua staging. Build lại từ cùng commit vẫn có thể tạo ra artifact khác do timestamp, dependency, toolchain hoặc đầu vào build. Thay vào đó, giữ artifact đã tạo và promote chính artifact đó qua các môi trường.

### Bước 4: Kiểm thử artifact và lưu kết quả theo digest

Triển khai artifact lên môi trường kiểm thử hoặc khởi chạy nó trong môi trường test. Gắn test run với digest thực tế được tải về hoặc chạy. Lưu cấu hình môi trường và phiên bản dataset có ảnh hưởng đến kết quả. Nếu test phát hiện lỗi, báo rõ artifact digest nào bị ảnh hưởng để có thể chặn đúng release.

### Bước 5: Phê duyệt và triển khai cùng digest

Sau khi các cổng kiểm tra đạt, tạo deployment record chứa release ID, môi trường, artifact digest, revision cấu hình và trạng thái rollout. Với container, định danh triển khai nên có dạng tham chiếu image theo digest, ví dụ `registry.example.invalid/team/service@sha256:...`. Không thay digest bằng một tag di động khi triển khai.

Sau triển khai, chạy smoke test hoặc health check và gắn kết quả với deployment ID. Như vậy, bằng chứng cho biết không chỉ artifact nào đã được test trước phát hành mà còn phiên bản cụ thể nào đã hoạt động sau khi đưa vào môi trường.

## 6. Tra cứu và điều tra khi có defect

Khi phát hiện lỗi trong production, bắt đầu từ deployment ID hoặc phiên bản đang chạy và lần ngược chuỗi:

1. Lấy artifact digest, release version, môi trường và revision cấu hình từ deployment record.
2. Tìm build run đã tạo digest đó; xác nhận repository, commit, builder và đầu vào build.
3. Mở các test execution gắn với commit và artifact; xem tầng test nào đã chạy, trạng thái, report và môi trường.
4. So sánh cấu hình/dataset của lần test với môi trường gặp lỗi; xác định khác biệt có thể giải thích defect.
5. Xác định các môi trường hoặc release khác đang dùng cùng digest để đánh giá phạm vi ảnh hưởng.

Một số tình huống thường gặp:

| Tình huống | Cách diễn giải và xử lý |
| --- | --- |
| Commit có test pass nhưng artifact đang chạy không có digest liên kết | Chuỗi bằng chứng bị đứt; kiểm tra bước publish và deployment record trước khi kết luận artifact đã được xác minh |
| Staging và production cùng version nhưng khác digest | Hai môi trường đang chạy nội dung khác nhau dù nhãn version giống nhau; điều tra việc build lại hoặc tag bị di chuyển |
| Artifact digest đúng nhưng smoke test sau deploy thất bại | Artifact đã qua test trước phát hành nhưng triển khai thực tế có vấn đề; kiểm tra cấu hình, secret được cấp, dependency và trạng thái môi trường |
| Report thiếu hoặc job bị hủy | Trạng thái kiểm thử chưa đủ bằng chứng; giữ trạng thái chưa xác minh và áp dụng chính sách chặn release phù hợp |
| Lỗi chỉ xảy ra với một dataset hoặc cấu hình | So sánh revision cấu hình, snapshot dữ liệu và tham số test để tái lập điều kiện gây lỗi |

Nếu cần rollback, chọn artifact digest của release trước đã được lưu và xác minh. Deployment record mới cần chỉ ra rollback từ deployment nào về digest nào, để lịch sử vận hành vẫn truy vết được.

## 7. Bảo vệ tính toàn vẹn và thời hạn lưu bằng chứng

Truy vết chỉ hữu ích khi các bản ghi đáng tin cậy và còn tồn tại khi cần điều tra. Áp dụng các nguyên tắc sau:

- **Artifact bất biến:** publish artifact theo version không tái sử dụng và lưu digest/checksum. Hạn chế quyền ghi đè hoặc xóa artifact đã phát hành.
- **Bằng chứng gắn định danh:** report, log, coverage, SBOM và provenance phải tham chiếu commit, build run hoặc artifact digest tương ứng.
- **Nguồn metadata đáng tin:** lấy commit từ hệ thống quản lý mã nguồn, digest từ registry/build tool và deployment ID từ hệ thống triển khai; tránh nhập tay các giá trị này.
- **Kiểm soát truy cập:** giới hạn quyền sửa manifest và xóa report; lưu lịch sử thay đổi đối với bản ghi phát hành quan trọng.
- **Kiểm tra tính toàn vẹn:** dùng checksum và, khi phù hợp, chữ ký hoặc attestation để phát hiện artifact hay metadata bị thay đổi.
- **Lưu trữ theo chính sách:** giữ artifact, report và manifest đủ lâu để hỗ trợ vòng đời release, điều tra sự cố và yêu cầu kiểm toán; kiểm tra liên kết lưu trữ định kỳ.
- **Bảo vệ dữ liệu:** loại bỏ secret và dữ liệu nhạy cảm khỏi report/log; áp dụng quyền truy cập và thời hạn lưu tương ứng với mức độ nhạy cảm.

SBOM và provenance có thể bổ sung thông tin về thành phần phụ thuộc và quy trình tạo artifact. Chúng không thay thế test report: SBOM mô tả thành phần, provenance mô tả nguồn gốc/quy trình build, còn test evidence ghi nhận những kiểm tra đã thực hiện và kết quả của chúng.

## 8. Tiêu chí hoàn thành

Một luồng CI/CD có khả năng truy vết tốt khi:

- Mỗi build xác định được repository, commit, pipeline run, builder và đầu vào có ảnh hưởng.
- Mỗi artifact phát hành có version cùng digest/checksum bất biến và liên kết tới build đã tạo nó.
- Mỗi tầng kiểm thử ghi rõ đang kiểm tra source commit hay artifact digest, kèm report và môi trường liên quan.
- Deployment record chỉ ra môi trường, release/deployment ID, artifact digest và revision cấu hình.
- Artifact được kiểm thử được promote qua các môi trường mà không build lại ngoài quy trình đã định.
- Khi điều tra defect, nhóm có thể đi từ deployment về artifact, build, commit và bằng chứng kiểm thử mà không phải suy đoán.
- Report thiếu, job bị hủy hoặc tầng test chưa chạy được biểu diễn trung thực và xử lý theo chính sách release.

Hãy thử truy vết một release thực tế theo cả hai chiều: từ commit tiến tới deployment, rồi từ deployment quay về report test. Nếu bất kỳ mắt xích nào chỉ dựa vào tên gọi, thông tin nhập tay hoặc một liên kết đã hết hạn, hãy bổ sung metadata và cơ chế lưu bằng chứng ở đúng bước tạo ra dữ liệu đó. Chuỗi liên kết rõ ràng giúp kết quả kiểm thử trở thành bằng chứng có thể sử dụng trong quyết định phát hành và vận hành phần mềm.
