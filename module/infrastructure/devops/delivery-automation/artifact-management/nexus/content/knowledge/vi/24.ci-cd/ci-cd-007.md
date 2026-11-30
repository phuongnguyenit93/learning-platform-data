# Dùng phiên bản duy nhất và kiểm soát hai lần chạy xuất bản đồng thời

> **Chương:** CI/CD  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành; bao gồm hosted/proxy/group repository, Maven, npm, Docker registry, retention, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Thiết kế version identity duy nhất cho mỗi lần phát hành và phân biệt release version với build/run ID.
2. Ngăn hai pipeline đồng thời xuất bản cùng một coordinate/version.
3. Chọn phạm vi khóa phù hợp với repository, package identity và version.
4. Hiểu race condition giữa bước kiểm tra artifact tồn tại và bước upload.
5. Thiết kế publish idempotent, xử lý retry và đối soát artifact đã upload một phần.
6. Áp dụng immutable release, staging/promotion và readback verification.
7. Kiểm thử hai runner tranh chấp cùng version và xử lý an toàn khi lock hết hạn hoặc pipeline bị hủy.

## 1. Vì sao mỗi release cần một version identity duy nhất?

Artifact được consumer tham chiếu bằng định danh của hệ sinh thái. Với Maven, định danh thường là groupId, artifactId, version và packaging/classifier; npm dùng package name và version; NuGet dùng package ID/version; Docker thường dùng repository cùng tag hoặc digest.

Nếu hai lần chạy pipeline cùng publish một định danh nhưng tạo ra nội dung khác, consumer có thể nhận nội dung phụ thuộc thứ tự upload, trạng thái cache hoặc repository policy. Điều này làm mất khả năng tái lập build và gây khó khăn khi điều tra.

Cần phân biệt:

| Định danh | Mục đích | Có nên thay đổi khi retry? |
| --- | --- | --- |
| Release version | Định danh công khai mà consumer pin | Không; cùng release phải giữ nguyên |
| Source revision | Commit/tag tạo đầu vào build | Không cho cùng release |
| Build/run ID | Nhận diện một lần thực thi pipeline | Có thể khác giữa các lần chạy |
| Artifact digest | Định danh nội dung bytes thực tế | Chỉ đổi khi nội dung đổi |
| Publication attempt ID | Nhận diện lần upload/retry | Có thể khác; không thay release version |

Ví dụ: `payments-api:2.8.1` là release version; `release-4812` là CI run ID; SHA-256 hoặc OCI digest nhận diện nội dung được tạo. Không tạo `2.8.1` mới cho mỗi retry chỉ để tránh xung đột. Nếu nội dung thay đổi, cần version/build identity mới theo release policy.

## 2. Quy tắc version duy nhất theo hệ sinh thái

Version policy phải định nghĩa trước khi pipeline chạy:

| Format | Identity điển hình | Ghi chú |
| --- | --- | --- |
| Maven | groupId + artifactId + version + extension/classifier | Tách release và snapshot; release version cần immutable policy |
| npm | package name + version | Một package version là định danh phát hành; không tái dùng version cho nội dung khác |
| NuGet | package ID + normalized version | Client có quy tắc chuẩn hóa version; kiểm tra version đã tồn tại trước publish |
| PyPI | project name + version + distribution filename | Một release có thể gồm nhiều wheel/sdist; phải quản lý collision từng file |
| Go | module path + module version | Tuân thủ major path `/v2` trở lên; không thay nội dung cho cùng module version |
| Docker/OCI | repository + tag; digest nhận diện nội dung | Tag có thể mutable; deploy nên pin digest |
| Raw | repository + path theo layout versioned | Tổ chức phải quy định path immutable và collision policy |

Không giả định mọi format có cùng cơ chế từ chối duplicate. Nexus repository recipe, redeploy policy, client protocol và edition/version có thể khác nhau. Version policy nên kiểm tra hành vi thật của từng hosted repository.

### 2.1. Sinh version một lần từ release source

Release version nên xuất phát từ nguồn có tính authoritative, chẳng hạn Git tag được bảo vệ hoặc release manifest đã duyệt. Tất cả stage phải tiêu thụ cùng giá trị đó.

~~~bash
set -eu
RELEASE_VERSION="${CI_COMMIT_TAG:?release tag is required}"
case "$RELEASE_VERSION" in
  v[0-9]*.[0-9]*.[0-9]*) ;;
  *) echo "Invalid release tag: $RELEASE_VERSION" >&2; exit 1 ;;
esac

printf 'Release version: %s\n' "$RELEASE_VERSION"
~~~

Đây là kiểm tra mẫu, chưa phải parser SemVer đầy đủ. Dùng thư viện/tooling version-aware nếu policy cần prerelease/build metadata hoặc quy tắc chuẩn hóa cụ thể. Không tạo version từ đồng hồ của từng runner theo cách có thể làm hai pipeline cùng một release sinh hai tên khác nhau.

## 3. Race condition khi hai pipeline cùng publish

Một lỗi phổ biến là thực hiện trình tự:

1. Pipeline A search Nexus và không thấy version `2.8.1`.
2. Pipeline B search cùng lúc và cũng không thấy version đó.
3. Cả hai cùng build hoặc lấy output khác nhau.
4. Cả hai upload cùng coordinate/version.

Đây là race condition kiểu check-then-act. Search API cho biết trạng thái quan sát được tại thời điểm truy vấn; nó không phải một thao tác khóa hoặc compare-and-set trên coordinate. Hai request kiểm tra riêng biệt không thể bảo đảm chỉ một publisher được phép ghi.

~~~mermaid
sequenceDiagram
    participant A as Pipeline A
    participant N as Nexus
    participant B as Pipeline B
    A->>N: Search version 2.8.1
    B->>N: Search version 2.8.1
    N-->>A: Không tìm thấy
    N-->>B: Không tìm thấy
    A->>N: Upload 2.8.1 (digest A)
    B->>N: Upload 2.8.1 (digest B)
    Note over A,B: Cả hai đã vượt qua pre-check
~~~

Repository có thể từ chối lần ghi thứ hai, cho phép redeploy, hoặc xử lý một phần theo format/policy. Không dựa vào hành vi đó như cơ chế đồng bộ toàn cục. Kết quả phải được kiểm tra theo Nexus version, repository configuration và client.

## 4. Serialize publication ở CI

Cách đơn giản và thường hiệu quả là bảo đảm chỉ một release job được thực thi đồng thời trong phạm vi xung đột. Lock key nên đủ hẹp để các release độc lập vẫn chạy song song.

Mẫu lock key:

~~~text
publish:<nexus-instance>:<repository>:<format>:<package-coordinate>:<release-version>
~~~

Ví dụ:

~~~text
publish:nexus-prod:maven-releases:maven:org.example/payment-api:2.8.1
~~~

Nếu chỉ khóa theo tên project, hai package khác nhau có thể bị serialize không cần thiết. Nếu khóa quá rộng chỉ theo repository, throughput giảm. Nếu khóa quá hẹp không chứa coordinate/version, hai pipeline có thể vẫn tranh cùng một artifact.

### 4.1. GitHub Actions: concurrency group

Ví dụ minh họa:

~~~yaml
jobs:
  publish:
    runs-on: ubuntu-latest
    concurrency:
      group: nexus-publish-${{ vars.NEXUS_REPOSITORY }}-${{ github.repository }}-${{ github.ref_name }}
      cancel-in-progress: false
    steps:
      - uses: actions/checkout@v4
      - name: Publish approved release
        run: ./ci/publish-release.sh
        env:
          NEXUS_PUBLISH_USER: ${{ secrets.NEXUS_PUBLISH_USER }}
          NEXUS_PUBLISH_PASSWORD: ${{ secrets.NEXUS_PUBLISH_PASSWORD }}
~~~

Đây là ví dụ cho GitHub Actions. `concurrency` group giúp quản lý các run có cùng key trong phạm vi GitHub Actions workflow/repository theo semantics nền tảng; không phải distributed lock dùng chung giữa nhiều CI platform hoặc nhiều repository độc lập. Nếu các pipeline khác nhau có thể publish cùng coordinate, cần lock scope chung bên ngoài hoặc hợp nhất về một workflow phát hành authoritative.

### 4.2. GitLab CI: resource_group

~~~yaml
publish_release:
  stage: publish
  resource_group: "nexus-${CI_PROJECT_PATH_SLUG}-${RELEASE_VERSION}"
  script:
    - ./ci/publish-release.sh
~~~

`resource_group` tuần tự hóa các job chia sẻ cùng resource key trong GitLab project. Nếu nhiều project có thể tranh cùng một coordinate trên cùng Nexus instance, key theo project không đủ; cần một cơ chế lock có phạm vi toàn bộ publisher liên quan.

### 4.3. Jenkins: lockable resource

Với Jenkins có Lockable Resources plugin, có thể khóa resource theo package/release key:

~~~groovy
lock(resource: "nexus-maven-org.example-payment-api-2.8.1") {
    sh './ci/publish-release.sh'
}
~~~

Plugin, tên resource và cách tạo resource cần được cấu hình trên Jenkins controller. Lock trong Jenkins chỉ điều phối những job dùng cùng lock service; nó không ngăn một publisher khác ngoài phạm vi đó.

## 5. Distributed lock cho nhiều pipeline độc lập

Nếu nhiều CI platform, project hoặc controller cùng có thể publish một coordinate, dùng lock service có phạm vi chung hoặc một release coordinator authoritative.

Lock record nên có:

- Lock key chuẩn hóa theo repository + format + package coordinate + version.
- Owner/run ID để biết pipeline nào giữ khóa.
- Lease/TTL để khóa không tồn tại vô hạn khi runner chết.
- Heartbeat/renewal cho job chạy lâu.
- Thời điểm acquire/expire và audit log.
- Cơ chế release an toàn khi success, failure hoặc cancellation.
- Fencing token hoặc generation number nếu hệ thống hỗ trợ, để publisher cũ không tiếp tục ghi sau khi lease hết hạn.

### 5.1. Vì sao TTL đơn thuần chưa đủ?

Giả sử pipeline A giữ lock, bị pause lâu hơn TTL; pipeline B lấy lock sau khi lease hết hạn. Nếu A tiếp tục chạy mà không biết khóa đã mất, A và B vẫn có thể publish đồng thời.

Fencing token giải quyết trường hợp này khi resource nhận token và từ chối thao tác của owner có generation cũ. Nexus Search/Upload endpoint thông thường không tự cung cấp fencing protocol tổng quát cho mọi format. Vì vậy, lock service có thể ngăn đa số xung đột ở orchestration layer nhưng không tự biến Nexus thành transactional compare-and-set store.

Giảm rủi ro bằng cách:
1. Chỉ publisher wrapper được phép lấy credential publish.
2. Kiểm tra lease/owner ngay trước thao tác upload.
3. Hạn chế thời gian chạy và heartbeat đúng kỳ.
4. Không để runner cũ tiếp tục sau lease loss; dừng process upload.
5. Sau publish, readback và đối chiếu digest.
6. Dùng Nexus repository policy từ chối redeploy release nếu recipe hỗ trợ.

## 6. Version immutable và redeploy policy

Đối với release stable, cùng coordinate/version/path nên luôn ánh xạ tới cùng nội dung. Nếu cần sửa nội dung, tạo release version mới thay vì thay file tại version cũ.

Trong Nexus, hành vi redeploy phụ thuộc repository format và cấu hình hosted repository. Một số hosted Maven repository có deployment policy như `Disable redeploy`, `Allow redeploy` hoặc `Read-only` (tên và khả năng có thể thay đổi theo version/edition). Chọn policy phù hợp trong UI của instance và thử nghiệm bằng package lab.

Khuyến nghị vận hành:
- Release repository: tắt redeploy nếu phù hợp với quy trình và client.
- Snapshot repository: cho phép cập nhật theo nhu cầu snapshot policy; không dùng snapshot làm release identity bất biến.
- Không cấp quyền delete/edit cho publisher thông thường.
- Nếu phải sửa artifact đã phát hành, phát hành version mới và ghi changelog/incident reference.
- Với npm/NuGet/PyPI/Go/Docker/Raw, xác minh semantics duplicate/version/tag riêng; không suy luận deployment policy Maven áp dụng cho mọi format.

Repository policy là lớp phòng thủ bổ sung. Nó không thay thế khóa ở CI và không đảm bảo các package gồm nhiều asset luôn được ghi như một giao dịch nguyên tử.

## 7. Publish idempotent và xử lý retry

Idempotent nghĩa là khi cùng một release job được chạy lại với cùng release identity và cùng nội dung, hệ thống đạt cùng trạng thái cuối mà không tạo artifact khác hoặc ghi đè nội dung khác.

Publish wrapper nên phân biệt ba tình huống:

| Tình huống | Hành động |
| --- | --- |
| Version chưa tồn tại | Publish artifact và evidence |
| Version đã tồn tại, digest giống hệt | Xem là publish trước đã thành công; verify/readback rồi kết thúc thành công theo policy |
| Version đã tồn tại, digest khác | Fail, quarantine/điều tra; không overwrite |

Không xem mọi HTTP 409/400/5xx là “đã publish rồi”. Cần Search API hoặc download artifact để xác minh đúng component, asset và digest. Lỗi mạng sau khi upload có thể khiến client không biết server đã nhận toàn bộ hay chưa.

### 7.1. Preflight và reconciliation

Quy trình tham khảo:

1. Lấy release version từ source of truth và khóa coordinate/version.
2. Tính digest của artifact đã build.
3. Search hosted repository xem coordinate đã tồn tại chưa.
4. Nếu chưa có, publish.
5. Nếu có, tải asset phù hợp và so digest.
6. Digest giống: ghi nhận run trước đã publish cùng nội dung, kiểm tra evidence và kết thúc idempotent.
7. Digest khác: dừng và phát cảnh báo; không bật redeploy để retry.
8. Giải phóng lock trong `finally`/cleanup path và lưu audit record.

Preflight search vẫn hữu ích để tránh upload thừa nhưng không đóng race window. Bảo đảm chống concurrent publish phải đến từ serialization/lock và repository policy, không phải chỉ từ search.

## 8. Upload nhiều asset và trạng thái publish một phần

Một release format có thể gồm nhiều file. Ví dụ Maven component có POM, JAR, sources JAR và checksum; Python release có wheel cho nhiều platform và sdist; Docker image gồm manifest/config/layers.

Nếu upload bị gián đoạn sau một số file, repository có thể chứa component chưa đủ asset. Retry mù quáng có thể:
- Bị từ chối vì một số asset đã tồn tại.
- Ghi đè file nếu redeploy được bật.
- Tạo release có manifest nhưng thiếu binary hoặc ngược lại.
- Khiến Search API thấy component dù consumer chưa thể dùng đầy đủ.

Để tránh publish một phần trở thành release chính thức:
1. Build toàn bộ asset trước, tính digest và tạo manifest/release file list.
2. Kiểm tra local output đủ file trước upload.
3. Dùng staging repository/workflow nếu edition và format hỗ trợ.
4. Nếu không có staging transaction, publish theo quy trình có lock và trạng thái candidate.
5. Sau upload, kiểm tra component và từng asset bắt buộc.
6. Chỉ promote hoặc công bố release khi tất cả file và evidence đã được xác minh.

Không giả định một lần gọi client upload nhiều asset tạo ra transaction nguyên tử trên Nexus.

## 9. Staging, candidate và promotion

Với quy trình release cần kiểm soát nhiều bước, tách candidate khỏi release consumer:

~~~mermaid
flowchart TD
    A["Build một lần"] --> B["Tạo version + manifest + digest"]
    B --> C["Acquire lock theo coordinate/version"]
    C --> D["Publish vào candidate/staging"]
    D --> E["Verify đủ assets và evidence"]
    E --> F{"Approval/policy pass?"}
    F -->|Không| G["Giữ quarantine hoặc hủy candidate theo policy"]
    F -->|Có| H["Promote sang release hosted"]
    H --> I["Readback và verify digest"]
    I --> J["Phát hành release record"]
~~~

Nexus Repository staging capabilities và plugin hỗ trợ phụ thuộc edition/version và format. Nếu không có promotion nguyên tử, thiết kế state machine riêng và chỉ cập nhật release index/consumer pointer sau khi toàn bộ artifact đã sẵn sàng.

Giữ một release manifest bất biến bao gồm source commit, build ID, repository/path, version và digest. Consumer nên pin version/digest chứ không dựa vào alias `latest` có thể thay đổi.

## 10. Docker/OCI: tag không phải digest

Docker tag như `service:2.8.1` là nhãn có thể được cập nhật tùy registry policy và hành vi push. Digest như `sha256:...` xác định manifest content-addressed.

Với container release:
- Khóa push theo registry/repository/tag nếu pipeline có nhiều publisher.
- Ghi lại digest trả về sau push.
- Verify pull theo digest từ Nexus registry endpoint.
- Deploy bằng digest nếu cần bảo đảm đúng image bytes đã duyệt.
- Không coi tag tồn tại là bằng chứng tag đang trỏ đúng digest mong đợi.

Ví dụ sau publish:

~~~bash
docker push docker.example.com/team/payments-api:2.8.1
docker buildx imagetools inspect docker.example.com/team/payments-api:2.8.1
~~~

Output inspect cần được parse bởi tooling phù hợp để lấy digest; không hard-code một định dạng text ổn định cho mọi Docker CLI version. Ghi digest vào release manifest và verify pull theo digest.

## 11. Quan sát và xử lý pipeline tranh chấp

Log cho mỗi lần publish nên ghi:

- Lock key, owner/run ID, thời điểm acquire/release và lease renewal.
- Repository, format, package coordinate, release version.
- Source commit, toolchain/build ID.
- Danh sách asset, size và digest trước publish.
- HTTP result hoặc client result của từng bước upload.
- Search/readback result và digest sau tải.
- Trạng thái candidate/staging/promoted.
- Lý do lock timeout, retry, conflict hoặc manual override.

Không ghi credential, bearer token, API key hoặc Authorization header.

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Hai pipeline cùng thấy version chưa tồn tại | Check-then-act race | Dùng CI concurrency hoặc distributed lock; không dựa riêng vào search |
| Một publish nhận 400/409 sau khi pipeline khác chạy | Duplicate/version conflict hoặc format behavior | Search component/assets và so digest |
| Cùng version nhưng digest khác | Hai source/build khác nhau cùng claim identity | Fail, quarantine, review tag/approval; không overwrite |
| Retry bị từ chối dù lần trước timeout | Server đã nhận một phần/toàn bộ upload | Readback từng asset, reconciliation trước retry |
| Component xuất hiện nhưng thiếu file | Upload nhiều asset bị gián đoạn | So manifest/file list, tiếp tục theo repair policy hoặc version mới |
| Lock hết hạn khi runner vẫn chạy | Lease/heartbeat lỗi | Dừng publisher cũ, kiểm tra fencing/owner, đối soát Nexus |
| Hai CI controller vẫn publish đồng thời | Lock scope chỉ ở một platform/project | Chuyển sang coordinator/lock service dùng chung |
| Docker tag đổi digest | Tag mutable hoặc publisher khác push | Pin/verify digest; khóa tag publish |
| Release version bị redeploy | Repository policy cho phép hoặc quyền quá rộng | Điều chỉnh policy/role và điều tra audit |

### 11.1. Runbook khi phát hiện cùng version bị tranh chấp

1. Dừng các publisher liên quan hoặc revoke khả năng publish theo incident procedure.
2. Xác định owner/run ID và source commit của từng pipeline.
3. Tìm component và toàn bộ asset theo repository/coordinate/version.
4. Download artifact quan trọng và tính digest; so với từng build output.
5. Xác định policy redeploy và thời điểm upload từng asset.
6. Không overwrite để “làm cho pipeline xanh”.
7. Chọn bản phát hành đúng theo approval/source provenance; nếu nội dung không thể phân biệt đáng tin, tạo version mới sau khi điều tra.
8. Ghi incident/release record và sửa phạm vi lock/version source để không tái diễn.

## 12. Bài thực hành: hai runner cùng publish một Maven release

**Bối cảnh:** Hai runner CI có thể xử lý cùng Git tag `v2.8.1`. Chúng cùng publish `org.example:payment-api:2.8.1` vào `maven-releases` trên Nexus.

### Nhiệm vụ A — tái hiện race condition trong lab
1. Tạo hai pipeline/run ID A và B.
2. Cho cả hai thực hiện Search API trước publish và ghi lại kết quả.
3. Dùng barrier trong test harness để hai runner cùng tiếp tục sau khi cả hai đã preflight.
4. Cho A/B publish hai artifact lab có digest khác nhau vào cùng coordinate/version.
5. Ghi status code, server log, asset list và digest sau cùng.
6. Xác nhận behavior thực tế của hosted repository đang thử; không giả định kết quả của một Nexus version áp dụng cho mọi bản.

### Nhiệm vụ B — bật serialization
1. Tạo lock key theo Nexus instance + repository + Maven GAV.
2. Cấu hình cả hai pipeline dùng cùng lock service/key.
3. Chạy lại đồng thời; chỉ một runner được publish tại một thời điểm.
4. Runner thứ hai sau khi lấy lock phải kiểm tra version đã tồn tại và so digest.
5. Nếu digest trùng, xử lý như idempotent retry; nếu khác, fail và yêu cầu release owner quyết định.

### Nhiệm vụ C — kiểm thử failure recovery
1. Hủy runner trong lúc upload một asset.
2. Để lock lease hết hạn trong lab và quan sát stale runner.
3. Kiểm tra publisher wrapper dừng upload khi mất lease.
4. Khởi động retry và đối soát component/assets hiện có.
5. Thử redeploy policy disabled và ghi cách client báo duplicate.
6. Thực hiện readback từ group bằng read-only identity.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Repository | `maven-releases` và policy redeploy |
| Coordinate | groupId/artifactId/version |
| Version source | Git tag/release manifest |
| Lock mechanism | CI concurrency hoặc distributed lock |
| Lock key | Repository + coordinate + version |
| Owner/run ID | Pipeline A/B và lease details |
| Build identity | Commit SHA, toolchain, build ID |
| Artifact list | POM/JAR/classifier và digest |
| Race test | Search result, upload result, final content |
| Retry test | Same digest/different digest behavior |
| Recovery | Partial upload, lock loss, reconciliation |
| Verification | Group readback, checksum/digest |

### Câu hỏi tự đánh giá
1. Release version khác build ID và publication attempt ID như thế nào?
2. Vì sao version phải được lấy từ một source of truth?
3. Race condition check-then-act xuất hiện giữa hai bước nào?
4. Vì sao Search API không phải distributed lock hay compare-and-set?
5. Lock key nên gồm những thành phần nào?
6. GitHub concurrency hoặc GitLab resource_group có giới hạn scope ra sao?
7. Vì sao TTL lock cần heartbeat và fencing khi runner có thể tiếp tục sau lease expiry?
8. Idempotent retry khác việc bật redeploy như thế nào?
9. Cần làm gì khi cùng version đã tồn tại với digest khác?
10. Vì sao upload nhiều asset không nhất thiết là transaction nguyên tử?
11. Docker tag khác digest ở điểm nào?
12. Làm thế nào kiểm thử hai runner và chứng minh chỉ một publisher được phép công bố release?

## 13. Ghi nhớ

- **Một release identity chỉ nên ánh xạ tới một nội dung.** Release version lấy từ source of truth như tag/manifest đã duyệt; build ID và attempt ID dùng để truy vết lần chạy.
- Search trước publish giúp preflight nhưng không chống race condition vì hai pipeline có thể cùng thấy version chưa tồn tại.
- Serialize theo Nexus instance + repository + format + package coordinate + version; chọn CI concurrency hoặc distributed lock theo phạm vi publisher thực tế.
- CI-level lock chỉ điều phối các job cùng dùng cơ chế đó. Nhiều CI controller/project cần một lock service/coordinator chung.
- TTL không tự ngăn stale publisher tiếp tục chạy; cần heartbeat, dừng khi lease mất và fencing nếu resource hỗ trợ.
- Giữ release stable immutable và tắt redeploy theo khả năng/policy của repository; xác minh behavior riêng cho từng format.
- Retry phải idempotent: version tồn tại với cùng digest thì verify/reconcile; digest khác thì fail và điều tra, không overwrite.
- Upload nhiều asset có thể dở dang. Chỉ promote khi đủ asset/evidence và readback verification đạt.
- Docker tag có thể mutable; lưu và triển khai theo digest khi cần cố định nội dung.

## Tài liệu tham khảo

- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html)
- [Sonatype — Maven Deployment Policy](https://help.sonatype.com/en/maven-repositories.html)
- [Sonatype — Search API](https://help.sonatype.com/en/search-api.html)
- [Sonatype — Staging and Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html)
- [GitHub Actions — Control workflow concurrency](https://docs.github.com/actions/using-jobs/using-concurrency)
- [GitLab CI/CD — Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [Jenkins — Lockable Resources plugin](https://plugins.jenkins.io/lockable-resources/)
- [OCI Image Specification — Descriptors and digests](https://github.com/opencontainers/image-spec/blob/main/descriptor.md)
