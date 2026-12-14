# Chặn việc dùng dữ liệu kiểm tra cũ cho một artifact mới

Trong module `DEVSECOPS_PIPELINE_SECURITY`, security gate quyết định artifact có đủ điều kiện để ký, publish hoặc triển khai hay không. Một lỗi dễ bị bỏ qua là pipeline dùng lại kết quả kiểm thử, scan hoặc approval từ lần build trước cho một artifact mới. Tên file, tag, build number hoặc commit có thể giống nhau trong khi nội dung artifact đã thay đổi. Khi đó, gate có thể báo `PASS` dựa trên bằng chứng không mô tả đúng đối tượng sắp phát hành.

Mọi bằng chứng cần được gắn với danh tính bất biến của đối tượng đã kiểm tra, thường là digest mật mã của artifact, cùng với ngữ cảnh kiểm tra như source revision, test suite, scanner/database version, cấu hình môi trường và policy. Nếu artifact đổi digest, pipeline phải đánh giá lại những gate phụ thuộc nội dung đó. Nếu dữ liệu kiểm tra đã cũ, thiếu nguồn gốc hoặc không chứng minh được nó thuộc đúng artifact, gate phải coi kết quả là không hợp lệ và dừng phát hành theo policy.

## 1. Vấn đề: kết quả kiểm tra không tự động đi theo artifact mới

Pipeline thường chia build, test, scan, approval và deploy thành nhiều job hoặc workflow. Để tiết kiệm thời gian, nhóm có thể lưu report trong artifact store, cache hoặc database rồi truy xuất lại ở lần chạy sau. Việc lưu bằng chứng là cần thiết cho audit, nhưng tái sử dụng bằng chứng cần điều kiện rõ ràng.

Một số tình huống tạo ra stale evidence:

- Build mới tạo binary khác nhưng workflow chỉ kiểm tra file `test-result.json` còn tồn tại từ lần chạy trước.
- Container image được rebuild và có digest mới, nhưng deployment job vẫn dùng report scan gắn với tag `latest`.
- Source commit thay đổi nhưng pipeline tải report theo tên branch thay vì theo commit SHA.
- Test suite được sửa để bổ sung hoặc bỏ kiểm tra, nhưng gate dùng kết quả của suite revision cũ.
- Scanner được nâng phiên bản hoặc vulnerability database có advisory mới, nhưng pipeline dùng report từ lần scan trước.
- Cấu hình runtime, feature flag, base image hoặc deployment manifest đổi nhưng approval cũ vẫn được coi là hợp lệ.
- Artifact được đóng gói lại, ký lại hoặc biến đổi sau test, trong khi gate không xác minh digest đầu ra.
- Một workflow khác tải report từ run không liên quan vì tên artifact trùng nhau.
- Cache giữ kết quả test theo key quá rộng, không bao gồm digest hoặc cấu hình kiểm tra.

Ví dụ, image `payments-api:release` được test và scan thành công ở digest `sha256:A`. Sau đó, cùng tag được cập nhật thành digest `sha256:B`. Nếu deploy job chỉ kiểm tra tag hoặc tên report `payments-api-scan.json`, nó có thể dùng kết quả của `A` để cho phép triển khai `B`. Gate lúc này không còn chứng minh artifact mới đã được kiểm tra.

Quy tắc cốt lõi: **bằng chứng kiểm tra phải xác định rõ đối tượng được kiểm tra; tên và nhãn có thể thay đổi không đủ để xác định đối tượng đó.**

## 2. Phân biệt artifact identity với tên, tag và build label

Tên artifact giúp con người tìm kiếm; digest xác định nội dung. Một tên như `release.zip`, tag `v4.2.0`, branch `main` hoặc build number `4821` không phải lúc nào cũng bất biến.

| Định danh | Dùng để làm gì | Giới hạn |
|---|---|---|
| File name | Hiển thị và tải file | Có thể được dùng lại cho nội dung khác |
| Branch/ref | Chỉ vị trí source tại một thời điểm | Branch có thể tiến lên commit mới |
| Tag | Đặt nhãn cho release | Có thể bị di chuyển nếu không có immutable rule |
| Build/run ID | Truy vết lần chạy | Không tự chứng minh artifact nào là đầu ra cuối cùng |
| Commit SHA | Định danh revision source | Cùng commit có thể tạo nhiều artifact khác nhau do toolchain, tham số hoặc thời điểm |
| Artifact digest | Định danh byte hoặc manifest nội dung | Không tự mô tả source, builder hay điều kiện kiểm tra |
| Provenance | Liên kết artifact với source, builder và build invocation | Phải xác minh chữ ký và claims; không tự chứng minh mọi gate đã đạt |

Gate cần dùng digest để ràng buộc test evidence với artifact. Đồng thời cần lưu commit SHA, run ID và provenance để trả lời artifact được tạo từ đâu. Digest và provenance bổ sung cho nhau: digest định danh nội dung, provenance mô tả quá trình tạo nội dung đó.

Với container image, dùng digest của manifest/image thay cho tag di động. Với package hoặc archive, tính digest sau khi hoàn tất đóng gói. Với thư mục nhiều file, dùng archive bất biến hoặc manifest file tree có quy tắc chuẩn hóa rõ ràng; không tạo hash thư mục theo thứ tự file không ổn định.

## 3. Ràng buộc từng loại bằng chứng với đối tượng phù hợp

Không phải mọi kết quả kiểm tra đều phụ thuộc cùng một đầu vào. Một số kiểm tra phụ thuộc source; một số phụ thuộc artifact; một số phụ thuộc môi trường triển khai hoặc dữ liệu lỗ hổng tại thời điểm đánh giá.

| Loại bằng chứng | Đối tượng cần ràng buộc | Ngữ cảnh bổ sung cần lưu |
|---|---|---|
| Unit test | Artifact hoặc source/build output thực sự được test | Test suite revision, runner image, runtime/toolchain, cấu hình test |
| Integration/E2E test | Artifact digest được triển khai vào môi trường test | Test suite revision, environment/config version, service dependency và dữ liệu test |
| SAST | Source commit/tree digest hoặc source snapshot | Scanner/rule version, exclusions, language/build context |
| SCA/dependency scan | Lockfile/SBOM hoặc artifact/image digest | Scanner version, advisory database timestamp, package identity và policy |
| Container/image scan | Image digest | Scanner version, database version, OS/vendor metadata, scan options |
| Secret scan | Source tree/commit hoặc artifact được quét | Scanner/rule version, phạm vi file, baseline và exception |
| IaC scan | Digest/revision của cấu hình triển khai | Scanner/policy version, module/provider version, target environment |
| SBOM | Artifact digest được mô tả | SBOM format/schema, generator version, scope và source revision |
| Provenance | Artifact subject digest | Builder identity, source, workflow revision, invocation và materials |
| Release approval | Artifact digest và môi trường đích | Approver, policy version, thời điểm và release context |
| Deployment verification | Digest đã triển khai và trạng thái runtime | Cluster/account, environment, rollout/config version và thời điểm |

Nếu report chỉ chứa `passed: true` mà không có subject digest hoặc source revision, consumer không thể chứng minh nó áp dụng cho artifact hiện tại. Nếu một công cụ chưa hỗ trợ digest trong report, pipeline cần tạo một record bao quanh report, lưu hash của report và ràng buộc record với đầu vào đã quét bằng cơ chế được bảo vệ.

## 4. Khi nào phải chạy lại gate?

Một thay đổi không nhất thiết làm mọi loại kiểm tra mất hiệu lực. Tuy nhiên, cần phân loại tác động của thay đổi và xác định bằng chứng nào phụ thuộc vào đối tượng bị thay đổi.

| Thay đổi | Bằng chứng thường phải đánh giá lại |
|---|---|
| Source commit thay đổi | Build, unit/integration test, SAST, secret scan, provenance và artifact scan |
| Dependency/lockfile thay đổi | Build, test liên quan, SCA, SBOM, provenance và scan artifact |
| Compiler, build tool hoặc base image thay đổi | Build, test, SBOM, image scan và provenance |
| Build flag hoặc build script thay đổi | Build, test, SAST/SCA theo phạm vi, provenance và artifact scan |
| Artifact digest thay đổi | Tất cả gate yêu cầu kiểm tra chính artifact đó; không dùng test/scan cũ làm bằng chứng cho digest mới |
| Test suite revision thay đổi | Các test gate mà suite đó đại diện; approval dựa trên kết quả test cũ cần đánh giá lại |
| Scanner/rule/database thay đổi | Scan tương ứng nếu policy yêu cầu dữ liệu mới hoặc có advisory/rule mới |
| Runtime config/feature flag thay đổi | Integration/E2E, config/IaC/security gate và approval môi trường liên quan |
| Deployment target/environment thay đổi | Environment-specific approval, policy và kiểm tra tương thích/triển khai |
| Chỉ đổi tag nhưng digest giữ nguyên | Có thể giữ bằng chứng content-specific nếu digest và provenance vẫn khớp; phải kiểm tra lại release context và approval |

Không dùng quy tắc đơn giản “cùng commit thì kết quả còn hiệu lực”. Cùng source commit có thể tạo artifact khác do dependency không pin, build tool khác, timestamp, base image cập nhật hoặc build không tái lập. Ngược lại, nếu digest giống hệt, một số kiểm tra nội dung có thể được tái sử dụng khi ngữ cảnh và freshness vẫn hợp lệ. Quyết định này phải được policy xác định, không suy ra từ tên hoặc commit.

## 5. Xác định freshness cho dữ liệu kiểm tra

Freshness là độ mới của bằng chứng so với thời điểm và điều kiện mà gate yêu cầu. Một report có thể đúng với artifact nhưng không còn đủ mới để ra quyết định hiện tại.

Ví dụ:

- SCA report được tạo trước khi một advisory nghiêm trọng được công bố.
- Scanner dùng vulnerability database đã quá thời hạn policy cho phép.
- Policy severity threshold thay đổi sau lần scan.
- Test evidence được tạo trước khi sửa một test case quan trọng.
- Approval được cấp trước khi artifact hoặc môi trường triển khai thay đổi.
- Certificate, signer identity hoặc trust policy đã bị thu hồi/cập nhật.

Freshness cần được đánh giá theo loại bằng chứng. Không nhất thiết đặt một TTL chung cho mọi report. Unit test gắn với digest có thể không cần chạy lại chỉ vì một ngày đã trôi qua, trong khi SCA có thể cần tái đánh giá khi database cập nhật. Approval production có thể hết hiệu lực khi digest, target environment hoặc release window thay đổi.

Một policy freshness nên xác định:

- Thời điểm tạo bằng chứng và thời điểm gate sử dụng.
- Scanner/test tool và phiên bản rule/configuration.
- Timestamp/version của dữ liệu bên ngoài như vulnerability database.
- TTL hoặc điều kiện invalidation theo loại evidence.
- Sự kiện làm mất hiệu lực: digest/source/config/policy/identity thay đổi.
- Quy trình đánh giá lại khi hệ thống dữ liệu không khả dụng.

Nếu không xác định được thời điểm hoặc phiên bản dữ liệu, evidence nên được coi là `unknown` hoặc `stale` khi policy yêu cầu freshness. Không coi thiếu timestamp là bằng chứng dữ liệu vẫn mới.

## 6. Cache kết quả kiểm tra mà không làm mất liên kết

Cache có thể giảm thời gian scan hoặc test, nhưng cache key phải phản ánh các đầu vào ảnh hưởng đến kết quả. Cache key chỉ dựa trên branch hoặc tên project có nguy cơ trả kết quả cũ.

Một cache key cho test có thể cần bao gồm:

- Artifact digest hoặc source tree digest.
- Test suite revision/digest.
- Runner/test image digest.
- Runtime/toolchain version.
- Test configuration và feature flags.
- Dependency lockfile hoặc SBOM digest.
- Phiên bản test framework và plugin liên quan.

Cache key cho vulnerability scan có thể cần:

- Artifact/image digest hoặc SBOM digest.
- Scanner version và scan options.
- Vulnerability database timestamp/version.
- Policy/rule version.
- Platform/OS metadata nếu ảnh hưởng đến kết quả.

Ví dụ cấu trúc key khái niệm:

```text
test-result:
  artifact=<artifact-digest>:
  suite=<test-suite-revision>:
  runner=<runner-image-digest>:
  config=<test-config-digest>

sca-result:
  subject=<artifact-or-sbom-digest>:
  scanner=<scanner-version>:
  db=<vulnerability-db-version>:
  policy=<policy-version>
```

Đây là cách biểu diễn khái niệm, không phải cú pháp cache của một CI platform. Cần chuẩn hóa key, kiểm tra nguồn ghi cache và lưu metadata đầy đủ. Không cho job PR không tin cậy ghi cache mà job phát hành tin cậy đọc. Cache hit chỉ chứng minh tìm thấy một entry theo key; pipeline vẫn phải xác minh metadata và digest của bằng chứng.

Không cache secret, token, file auth hoặc dữ liệu có thể cho phép job khác chiếm quyền. Phân vùng cache theo repository và trust level; áp dụng TTL và khả năng invalidate khi policy, tool hoặc advisory database thay đổi.

## 7. Quy trình gate theo artifact digest

Một luồng kiểm soát vững chắc xác định artifact trước, tạo evidence trên chính artifact đó, sau đó mới cho phép promote.

```mermaid
flowchart TD
    A[Build từ source revision đã xác định] --> B[Tạo artifact và tính digest]
    B --> C[Lưu artifact theo digest]
    C --> D[Kiểm tra provenance và subject digest]
    D --> E[Chạy test/scan trên đúng digest]
    E --> F[Tạo evidence gắn digest và context]
    F --> G{Evidence đầy đủ, mới và đúng subject?}
    G -->|Không| H[Fail gate / chạy lại kiểm tra]
    G -->|Có| I{Policy và approval đạt?}
    I -->|Không| H
    I -->|Có| J[Promote đúng digest đã kiểm tra]
    J --> K[Xác minh digest ở registry/deployment]
```

Các bước cần giữ nguyên liên kết:

1. Xác định source commit, workflow revision, build run và builder identity.
2. Build artifact, tính digest sau khi hoàn tất mọi biến đổi.
3. Lưu artifact bất biến hoặc theo version/digest; ghi digest vào build record.
4. Xác minh provenance subject khớp digest.
5. Chạy test/scan trên đúng artifact hoặc source snapshot tương ứng với loại gate.
6. Tạo evidence có subject digest, tool/config version, thời điểm và run ID.
7. Kiểm tra freshness, policy version, required gate và approval.
8. Promote đúng digest đã kiểm tra; không build lại hoặc resolve tag khác.
9. Xác minh digest tại registry đích và ghi deployment record.

Nếu một bước biến đổi artifact sau khi test, chẳng hạn repackage, strip binary, thêm file cấu hình hoặc chỉnh image layer, đầu ra phải có digest mới. Các gate phụ thuộc nội dung cần chạy lại trên đầu ra mới. Nếu bước biến đổi chỉ thay nhãn tham chiếu nhưng digest không đổi, evidence content-specific có thể còn hợp lệ; approval và release context vẫn cần được đánh giá.

## 8. Thiết kế schema evidence có thể kiểm toán

Evidence nên là dữ liệu có cấu trúc, có nguồn phát hành xác thực và có thể kiểm tra tự động. Một report không có subject hoặc context sẽ khó tái sử dụng an toàn.

Các trường hữu ích:

| Trường | Mục đích |
|---|---|
| `subject.name` | Tên hiển thị của artifact |
| `subject.digest` | Digest bất biến của artifact hoặc source snapshot |
| `source.repository` | Repository nguồn |
| `source.commit` | Commit SHA được build/scan |
| `build.run_id` | ID của lần build tạo artifact |
| `builder.identity` | Danh tính builder/workflow được xác minh |
| `test.suite_revision` | Revision hoặc digest của test suite |
| `test.runner_image` | Image/digest của môi trường test |
| `scanner.version` | Phiên bản công cụ scan |
| `scanner.database_version` | Phiên bản/timestamp dữ liệu lỗ hổng |
| `policy.version` | Phiên bản policy dùng để đánh giá |
| `result` | `passed`, `failed`, `error`, `not_run` hoặc trạng thái tương đương |
| `created_at` | Thời điểm tạo evidence |
| `report.digest` | Hash của report gốc để phát hiện thay đổi |
| `approval` | Approver, environment, digest và thời điểm nếu áp dụng |

Ví dụ JSON minh họa:

```json
{
  "subject": {
    "name": "payments-api-image",
    "digest": {
      "sha256": "<ARTIFACT_DIGEST>"
    }
  },
  "source": {
    "repository": "acme/payments-api",
    "commit": "<SOURCE_COMMIT_SHA>"
  },
  "build": {
    "run_id": "build-4821",
    "builder": "trusted-release-builder"
  },
  "test": {
    "suite_revision": "<TEST_SUITE_COMMIT_SHA>",
    "runner_image": "registry.example.com/ci-test@sha256:<RUNNER_IMAGE_DIGEST>",
    "result": "passed"
  },
  "scanner": {
    "version": "<SCANNER_VERSION>",
    "database_version": "<DATABASE_TIMESTAMP_OR_VERSION>"
  },
  "policy": {
    "version": "release-gates-v5",
    "result": "passed"
  },
  "created_at": "<RFC3339_TIMESTAMP>"
}
```

Các giá trị trong dấu ngoặc nhọn là placeholder. Đây là schema khái niệm, không phải định dạng attestation chuẩn. Khi triển khai, dùng in-toto/SLSA provenance, DSSE hoặc định dạng được nền tảng hỗ trợ; xác minh chữ ký, issuer và claims. Nếu dùng JSON nội bộ, cần schema version, parser nghiêm ngặt, chữ ký hoặc kho lưu trữ bảo vệ và quy tắc từ chối field thiếu.

Không tin `result: passed` nếu caller có thể tự tạo hoặc sửa report. Xác minh identity tạo evidence, run ID, digest, nguồn dữ liệu và policy. Lưu report ở kho mà job được kiểm tra không thể sửa sau khi gửi.

## 9. Phân biệt kết quả kiểm tra theo source và theo artifact

Một số gate chạy trước khi artifact tồn tại. Ví dụ SAST có thể phân tích source tree; secret scan có thể kiểm tra commit; policy scan có thể kiểm tra workflow YAML. Các kết quả này không nhất thiết cần artifact digest, nhưng cần ràng buộc với source snapshot và cấu hình kiểm tra.

| Gate | Subject phù hợp | Điều kiện tái sử dụng |
|---|---|---|
| SAST | Source commit/tree digest | Cùng source snapshot, scanner/rules/exclusions và build context phù hợp; freshness đáp ứng policy |
| Secret scan | Source commit/tree digest | Cùng tree và baseline; cần xem xét lịch sử hoặc file được thêm ngoài source tree nếu scope thay đổi |
| Workflow config scan | Workflow/config revision | Cùng file cấu hình và rule version; không dùng cho workflow revision mới |
| SCA lockfile | Lockfile digest | Cùng lockfile và database/policy freshness; cần quét artifact nếu package thực tế có thể khác |
| Unit test | Build output hoặc artifact digest theo cách test thực thi | Cùng artifact, test suite, runtime và config; thay đổi một thành phần phải đánh giá lại |
| E2E test | Artifact digest và environment/config identity | Cùng artifact và điều kiện môi trường; environment drift có thể làm evidence cũ |
| Container scan | Image digest | Cùng image bytes, scanner options và database freshness |
| IaC scan | IaC tree/module digest | Cùng cấu hình, module/provider và policy; plan thay đổi cần scan lại |

Không buộc mọi report source-level phải chứa digest artifact chưa được tạo. Thay vào đó, ghi subject đúng với đầu vào mà công cụ đã kiểm tra và liên kết source evidence với build provenance. Khi artifact được tạo, provenance phải chứng minh artifact đến từ source snapshot đó. Consumer có thể kiểm tra cả hai liên kết.

## 10. Kiểm soát test evidence cũ

Test evidence cũ có thể vẫn hợp lệ với một artifact cũ, nhưng không tự động hợp lệ với artifact mới. Để tái sử dụng, cần chứng minh:

- Artifact digest giống hệt đối tượng đã test.
- Test suite revision và test configuration phù hợp với policy hiện tại.
- Runner image/runtime đáp ứng yêu cầu và không có thay đổi làm mất tính đại diện.
- Test data hoặc external service dependency không thay đổi theo cách ảnh hưởng kết quả.
- Evidence được tạo bởi workflow/identity được chấp nhận.
- Evidence không bị sửa và report subject khớp.
- TTL hoặc freshness của loại test vẫn còn hiệu lực.
- Không có thay đổi policy hoặc incident buộc phải chạy lại.

Nếu artifact digest mới, không dùng test pass của digest cũ làm bằng chứng cho nội dung mới. Chạy lại test bắt buộc hoặc tạo một attestation mới sau khi test trên artifact mới. Nếu test không cần chạy lại theo một policy equivalence được định nghĩa, policy phải nêu rõ phép biến đổi nào không ảnh hưởng đến nội dung được test và có bằng chứng kỹ thuật cho điều đó.

Một số trường hợp đặc biệt:

- **Rebuild từ cùng commit:** digest có thể khác do build không tái lập hoặc toolchain/dependency thay đổi; test artifact-level cần chạy lại.
- **Repackage:** archive hoặc image layer thay đổi thì digest thay đổi; test/scan phụ thuộc nội dung cần chạy lại.
- **Retag:** tag thay đổi nhưng digest không đổi; test nội dung có thể giữ hiệu lực, nhưng release approval và tag policy cần kiểm tra lại.
- **Metadata-only change:** nếu metadata được lưu tách khỏi artifact bytes và digest không đổi, có thể không cần chạy lại test nội dung; cần kiểm tra metadata không ảnh hưởng runtime/deploy.
- **Test suite mới:** kết quả suite cũ không chứng minh suite mới đã chạy; gate mới phải có evidence của suite revision hiện tại.

## 11. Kiểm soát scan evidence cũ

Scan report cần được đánh giá theo loại scanner và dữ liệu đầu vào. Một container scan có thể gắn với image digest nhưng vẫn cũ nếu vulnerability database có advisory mới. Một SAST report có thể gắn với commit đúng nhưng không còn đủ nếu rule set được cập nhật để phát hiện một lớp vấn đề mới.

Freshness policy nên quy định:

- Scanner version và rule set tối thiểu.
- Database version/timestamp tối đa được phép cũ.
- Có cần cập nhật advisory ngay trước release hay không.
- Những sự kiện nào yêu cầu scan lại: digest, lockfile, base image, scanner, rules, database hoặc policy thay đổi.
- Cách xử lý khi database không thể tải hoặc scanner lỗi.
- Thời hạn tái quét artifact đã publish/đang triển khai.

Không chỉ lưu `scan_time`; cần lưu phiên bản dữ liệu được sử dụng. Hai lần scan cùng ngày có thể cho kết quả khác nếu database/rules khác nhau. Nếu scanner tự cập nhật database, ghi lại version/timestamp sau khi scan để tái tạo quyết định.

Với artifact đang triển khai, khi có advisory mới, có thể tái đánh giá SBOM hoặc scan lại image digest đã lưu. Kết quả mới cần tạo evidence mới gắn với cùng digest và database mới; không ghi đè report cũ vì lịch sử quyết định cần được giữ.

## 12. Approval cũng phải gắn với artifact và môi trường

Approval là bằng chứng về quyết định của người có thẩm quyền trong một ngữ cảnh cụ thể. Một approval chung cho release name không nên tự động áp dụng cho artifact digest khác.

Approval record nên ghi:

- Artifact digest được duyệt.
- Repository/source commit và release ref.
- Environment đích: staging, production hoặc môi trường khác.
- Danh tính approver và thời điểm.
- Policy version và evidence được xem xét.
- Release window/change ticket nếu có.
- Điều kiện hết hiệu lực: digest, config, target hoặc policy thay đổi.

Nếu digest đổi sau approval, yêu cầu đánh giá/phê duyệt lại. Nếu chỉ thay đổi deployment target từ staging sang production, approval staging không thay thế approval production. Nếu policy yêu cầu hai người phê duyệt, không gộp thành một thao tác tự động do cùng job thực hiện.

Không lưu approval dưới dạng một biến `APPROVED=true` có thể được workflow hoặc caller tự đặt. Dùng environment protection, change-management system hoặc approval service có identity/audit. Pipeline cần xác minh approval record từ nguồn tin cậy trước khi promote.

## 13. Fail closed khi evidence thiếu, sai hoặc không thể xác minh

Gate phải phân biệt trạng thái kiểm tra:

| Trạng thái | Ý nghĩa | Quyết định mặc định cho gate bắt buộc |
|---|---|---|
| `passed` | Kiểm tra hoàn tất và đáp ứng policy | Có thể tiếp tục nếu subject/context khớp |
| `failed` | Có finding hoặc điều kiện không đạt | Dừng, trừ khi có exception được duyệt |
| `error` | Công cụ/hệ thống không hoàn tất do lỗi | Dừng hoặc dùng quy trình exception có kiểm soát |
| `not_run` | Gate chưa chạy hoặc bị skip | Dừng nếu gate bắt buộc |
| `stale` | Evidence quá hạn hoặc dữ liệu nền không còn mới | Chạy lại hoặc xử lý theo policy freshness |
| `mismatch` | Digest/source/context không khớp | Từ chối evidence và dừng phát hành |
| `unknown` | Không đủ dữ liệu để kết luận | Không coi là pass |

Không dùng `continue-on-error`, `|| true` hoặc điều kiện skip để biến lỗi scanner thành pass. Có thể lưu report bằng bước `always()` để phục vụ điều tra, nhưng kết quả gate phải giữ trạng thái thất bại. Nếu policy cho phép ngoại lệ, ngoại lệ cần ghi rõ finding, digest, môi trường, lý do, approver, biện pháp bù trừ và thời hạn.

## 14. Ví dụ workflow ràng buộc test report với digest

Ví dụ GitHub Actions dưới đây minh họa ý tưởng truyền artifact digest và test evidence giữa các job. Các action SHA là placeholder cần thay bằng commit SHA đầy đủ đã được review. Việc tạo digest, lưu artifact bất biến và xác minh evidence phải do script đã được kiểm soát thực hiện.

```yaml
name: artifact-bound-gates

on:
  push:
    branches: [main]

permissions: {}

jobs:
  build:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    outputs:
      artifact_digest: ${{ steps.identity.outputs.digest }}
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Build artifact
        run: ./ci/build.sh --output dist/
      - name: Calculate and record digest
        id: identity
        run: ./ci/record-artifact-digest.sh dist/release.tar.gz
      - name: Upload artifact
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: release-${{ steps.identity.outputs.digest }}
          path: dist/release.tar.gz

  test:
    needs: build
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/download-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: release-${{ needs.build.outputs.artifact_digest }}
          path: input/
      - name: Verify subject and run tests
        run: ./ci/test-and-attest.sh input/release.tar.gz "${{ needs.build.outputs.artifact_digest }}"

  release-gate:
    needs: [build, test]
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Verify evidence subject and freshness
        run: ./ci/verify-gate-evidence.sh "${{ needs.build.outputs.artifact_digest }}"
      - name: Record gate decision
        run: ./ci/record-gate-decision.sh "${{ needs.build.outputs.artifact_digest }}"
```

Đây là ví dụ khái niệm, không phải workflow phát hành hoàn chỉnh. Output `artifact_digest` phải được tạo từ digest thực của file sau build; script phải ghi output theo cơ chế GitHub Actions được hỗ trợ và xác minh giá trị không bị lấy từ input PR. Tên artifact có digest giúp định tuyến dễ hơn nhưng vẫn cần xác minh digest sau download. `test-and-attest.sh` phải tính lại digest, so với giá trị kỳ vọng, test đúng file và tạo evidence có subject digest, suite revision, runner identity và thời điểm.

Job `release-gate` cần lấy test evidence từ nguồn đã xác thực, kiểm tra chữ ký/nguồn, subject digest, run ID và freshness. Trong workflow thực tế, job publish phải `needs` gate này và lấy lại đúng artifact theo digest; không chỉ dựa vào tên artifact hoặc trạng thái xanh của job test. Thay placeholder SHA bằng action đã review và pin.

## 15. Ví dụ logic kiểm tra evidence trước khi promote

Pseudocode sau minh họa một gate từ chối evidence cũ hoặc sai subject:

```text
function evaluate_release(artifact, evidence_set, current_policy):
    actual_digest = hash(artifact.bytes)
    require actual_digest == artifact.expected_digest

    for evidence in evidence_set:
        require verify_evidence_signature(evidence)
        require evidence.subject_digest == actual_digest
        require evidence.source_commit == artifact.source_commit
        require evidence.build_run_id == artifact.build_run_id
        require evidence.created_at is present
        require evidence.tool_and_policy_context is acceptable
        require evidence.status == "passed"
        require evidence.is_fresh(current_policy)

    require all_required_gate_types_are_present(evidence_set)
    require approval_matches(actual_digest, artifact.environment)
    return "PROMOTE_THIS_DIGEST"
```

Đây là pseudocode, không phải API hoặc thư viện có sẵn. `hash`, `verify_evidence_signature`, `is_fresh` và `approval_matches` phải được triển khai bằng công cụ và trust store được quản lý. Nếu gate type không áp dụng cho sản phẩm, policy phải nêu rõ; không coi việc thiếu gate là pass ngầm.

Nếu cùng digest nhưng source commit hoặc provenance khác, cần đánh giá mục đích sử dụng evidence. Unit test content-specific có thể áp dụng cho cùng byte, nhưng source policy, provenance validation và release authorization vẫn phải được xác minh cho build run hiện tại. Không gộp mọi evidence thành một điều kiện “digest giống nhau là đủ”.

## 16. Lưu trữ và truy xuất lịch sử evidence

Evidence cần được lưu lâu đủ để hỗ trợ audit, incident response và tái đánh giá artifact đã triển khai. Không ghi đè report cũ khi chạy scan mới; tạo record mới với timestamp và database/policy version mới.

Nên tổ chức lưu trữ theo:

- Artifact digest và loại artifact.
- Repository, commit SHA, workflow/run ID và builder identity.
- Loại evidence: test, SAST, SCA, image scan, SBOM, provenance, approval.
- Tool/rule/database/policy version.
- Thời điểm tạo, trạng thái và thời điểm hết hiệu lực nếu có.
- Signature/attestation bundle hoặc report digest.
- Environment và deployment record liên quan.

Kho evidence cần có quyền ghi tách biệt, audit truy cập và bảo vệ chống sửa/xóa trái phép. Job test không nên có quyền sửa report đã được gate chấp nhận. Nếu evidence lưu trong object storage, dùng versioning/retention lock khi phù hợp và giới hạn role ghi/xóa.

Artifact name có thể dùng làm index tìm kiếm, nhưng key chính nên chứa digest hoặc ID bất biến. Khi query theo branch/tag, hệ thống cần resolve đến commit/run/digest cụ thể rồi xác minh record. Không trả về report mới nhất theo tên nếu không kiểm tra subject.

## 17. Xử lý khi phát hiện gate dùng evidence cũ

Nếu phát hiện pipeline đã cho phép artifact mới dựa trên evidence của artifact cũ, dừng promote/deploy nếu còn có thể. Sau đó xác định phạm vi ảnh hưởng.

Quy trình ứng phó:

1. Ghi lại artifact digest đang được gate hoặc đã triển khai, run ID và workflow revision.
2. Xác định report/evidence đã được sử dụng và subject digest thực tế của chúng.
3. So sánh digest, source commit, test suite, scanner/database và policy context.
4. Xác định artifact nào đã được publish/deploy dựa trên evidence không hợp lệ.
5. Chặn digest bị ảnh hưởng khỏi promote tiếp; đánh dấu release record để downstream biết.
6. Chạy lại các gate cần thiết trên đúng artifact hoặc rebuild từ source đã xác minh.
7. Tạo evidence mới, xác minh subject và freshness rồi đánh giá lại approval.
8. Nếu artifact đã vào production, đánh giá rollback/redeploy theo rủi ro và quy trình incident.
9. Sửa cache key, artifact lookup, evidence schema hoặc dependency graph gây ra việc tái sử dụng sai.
10. Lưu incident record, owner, root cause và kiểm tra ngăn tái diễn.

Không xóa report cũ để che lỗi. Giữ lịch sử, đánh dấu trạng thái invalid/superseded và ghi rõ lý do. Nếu credential hoặc runner có thể đã bị lạm dụng, thu hồi credential, cách ly runner và rà soát audit log liên quan.

## 18. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Tái sử dụng report theo tên artifact | Report có thể thuộc nội dung khác | Ràng buộc report với digest và xác minh subject |
| Dùng kết quả của commit trước cho branch hiện tại | Source đã thay đổi nhưng gate không chạy lại | Ràng buộc source evidence với commit/tree digest |
| Coi cùng commit là cùng artifact | Toolchain, dependency hoặc build parameter có thể tạo digest khác | Dùng artifact digest và provenance |
| Dùng tag `latest` cho scan/deploy | Tag có thể trỏ sang image mới | Dùng digest xuyên suốt scan, ký và deploy |
| Cache key chỉ gồm branch | Kết quả cũ được trả cho artifact mới | Thêm digest, suite/tool/config và database/policy version |
| Không ghi scanner database version | Không biết dữ liệu lỗ hổng đã cũ chưa | Ghi timestamp/version và áp dụng freshness policy |
| Rebuild/repackage sau test nhưng không test lại | Artifact phát hành khác artifact đã test | Chạy lại gate trên digest mới hoặc chứng minh phép biến đổi theo policy |
| Approval gắn với release name | Approval có thể bị dùng cho digest/environment khác | Gắn approval với digest và environment |
| Gate chỉ kiểm tra `passed=true` | Report giả, cũ hoặc sai subject vẫn được chấp nhận | Xác minh signature, identity, run, subject và context |
| Lỗi scanner được coi là không có finding | Gate pass khi thiếu dữ liệu | Fail closed hoặc exception có approval và thời hạn |
| Ghi đè report cũ | Mất lịch sử và khó audit | Lưu immutable/versioned evidence records |

## 19. Checklist ngăn tái sử dụng dữ liệu kiểm tra cũ

- [ ] Artifact được định danh bằng digest sau bước build/đóng gói cuối cùng.
- [ ] Test/scan evidence có subject digest hoặc source snapshot phù hợp với loại kiểm tra.
- [ ] Evidence ghi source commit, build run ID, workflow revision và builder identity.
- [ ] Test evidence ghi test suite revision, runner image và cấu hình liên quan.
- [ ] Scan evidence ghi scanner/rule version, database timestamp/version và scan options.
- [ ] SBOM/provenance/approval được liên kết với đúng digest và nguồn phát hành xác thực.
- [ ] Cache key phản ánh artifact/source digest và mọi đầu vào ảnh hưởng kết quả.
- [ ] Cache không được chia sẻ ghi/đọc giữa trust level khác nhau và không chứa secret.
- [ ] Policy quy định rõ freshness, TTL và sự kiện làm evidence mất hiệu lực.
- [ ] Digest đổi thì các gate phụ thuộc nội dung phải chạy lại hoặc có equivalence proof được policy chấp nhận.
- [ ] Cùng digest nhưng source/provenance/release context đổi vẫn được đánh giá theo loại evidence.
- [ ] Gate phân biệt `passed`, `failed`, `error`, `not_run`, `stale`, `mismatch` và `unknown`.
- [ ] Thiếu report, thiếu timestamp hoặc không xác minh được signer không mặc định pass.
- [ ] Approval gắn với digest, environment, approver và policy version.
- [ ] Publish/deploy đúng digest đã được kiểm tra, không resolve tag mới sau approval.
- [ ] Evidence được lưu versioned/immutable, có audit và không bị job không tin cậy sửa.
- [ ] Có quy trình đánh dấu evidence invalid, chạy lại gate và đánh giá artifact đã deploy.

Security gate chỉ có thể bảo vệ artifact khi bằng chứng của nó mô tả đúng đối tượng và điều kiện hiện tại. Hãy ràng buộc test, scan, SBOM, provenance và approval với digest hoặc source snapshot phù hợp; ghi tool, policy, database và thời điểm; đặt cache key theo đầy đủ đầu vào; và chạy lại gate khi nội dung hoặc ngữ cảnh quan trọng thay đổi. Khi evidence thiếu, cũ hoặc không khớp, pipeline cần dừng và yêu cầu xác minh lại. Điều đó giúp bảo đảm artifact được ký, publish và deploy chính là artifact đã vượt qua các kiểm tra bắt buộc.
