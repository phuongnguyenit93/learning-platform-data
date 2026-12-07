# Dọn môi trường kể cả khi quét lỗi, bị hủy hoặc vượt thời gian

Một pipeline DevSecOps có thể tạo **container**, môi trường staging tạm, cơ sở dữ liệu thử nghiệm, người dùng test, file báo cáo, proxy OWASP ZAP, tiến trình build CodeQL, hoặc các secret có thời hạn để kiểm thử ứng dụng. Nếu scanner chạy thành công, nhóm thường nhớ dọn những tài nguyên đó. Nhưng điều gì xảy ra khi **Semgrep lỗi cấu hình**, **CodeQL build thất bại**, **ZAP chạy quá thời gian**, người dùng nhấn **Cancel**, runner bị mất kết nối, hay workflow bị thay thế bởi một commit mới?

Một job thất bại mà không cleanup có thể để lại service mở cổng, tài khoản test còn hiệu lực, queue chưa xả, file chứa dữ liệu nhạy cảm, hoặc tài nguyên cloud tiếp tục tính phí. Một cleanup làm sai còn nguy hiểm hơn: xóa nhầm database dùng chung, phá dữ liệu của job khác, ghi đè lỗi quét ban đầu hoặc khiến dashboard báo **“0 findings”** khi scanner chưa chạy đủ.

Bài **“Dọn môi trường kể cả khi quét lỗi, bị hủy hoặc vượt thời gian”** thuộc chương **Tích hợp CI/CD** của module **DEVSECOPS_SAST_DAST**. Module tập trung phân biệt **SAST** (Semgrep, CodeQL) và **DAST** (ZAP), đọc/xác minh findings, xử lý false positive và đưa kiểm thử vào pipeline. Bài này giải thích cách thiết kế **vòng đời tài nguyên có thể thu hồi được**, kể cả khi đường thực thi bình thường không bao giờ tới bước cuối.

**Thông điệp cốt lõi:** Cleanup an toàn cần **ba lớp**: dọn trong tiến trình khi còn sống, bước kết thúc của pipeline nếu runner/coordinator còn hoạt động, và **bộ thu hồi độc lập theo lease/TTL** cho trường hợp tất cả hook nội bộ không chạy. Không một câu lệnh `finally`, `trap` hay `always()` đơn lẻ có thể bảo đảm cleanup sau mọi kiểu hỏng.

> Toàn bộ ví dụ chỉ áp dụng với **tài nguyên test sở hữu riêng**, đường dẫn đã được xác minh, quyền tối thiểu và môi trường được cấp phép. Không chạy script xóa tài nguyên trên production hoặc tài nguyên dùng chung. Các lệnh minh họa cần điều chỉnh theo hệ thống và kiểm tra trước khi sử dụng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận biết những tài nguyên do SAST/DAST pipeline tạo ra và nguy cơ nếu chúng bị bỏ lại.
2. Phân biệt cleanup khi **success, scanner error, assertion failure, manual cancellation, timeout, runner crash và coordinator failure**.
3. Thiết kế **inventory, owner tag, lease ID, TTL và allowlist** để chỉ thu hồi đúng tài nguyên thuộc lượt quét.
4. Giải thích phạm vi và giới hạn của **Bash `trap`, PowerShell `try/finally`, GitHub Actions `always()`, GitLab `after_script`, Jenkins `post { always }`**.
5. Hiểu tại sao phải có **external reconciler** thay vì tin tuyệt đối vào hook của một runner.
6. Bảo toàn **exit code và bằng chứng lỗi scanner** đồng thời hiển thị rõ cleanup failure.
7. Dọn đúng loại tài nguyên: container, Kubernetes namespace/Job, DB fixture, queue, test account, token, proxy ZAP, thư mục tạm và artifacts.
8. Xây quy trình cleanup **idempotent**, có giới hạn thời gian, chống race condition và ngăn xóa nhầm shared resources.
9. Dùng integration/unit tests **không tạo tải** để kiểm cleanup khi job bị ngắt, không dùng tài nguyên production làm đối tượng thử lỗi.
10. Đưa các phép kiểm vào CI/CD cùng dashboard theo dõi orphaned resources, thời hạn lease và trạng thái scan integrity.

## 1. Vì sao cleanup là yêu cầu bảo mật, không chỉ là việc tiết kiệm?

Nếu một job kiểm thử tạo xong staging rồi chạy ZAP, những tài nguyên được tạo có thể:
- Chứa application image còn lỗi, cổng HTTP tạm mở hoặc mock admin endpoint.
- Có **token**, cookie, test password hoặc key có quyền truy cập hệ thống.
- Kết nối tới database/queue/cache hoặc các integration ngoài dự kiến.
- Lưu HAR, request/response, SARIF, log chứa dữ liệu nhạy cảm.
- Chiếm CPU, memory, connection pool, disk và ngân sách cloud.
- Giữ lại user/session, object storage hoặc export job chưa được dọn.
- Tiếp tục gửi webhook, email hoặc tác vụ retry sau khi pipeline kết thúc.
- Cản trở job tiếp theo, tạo false finding hoặc làm sai baseline.

**Cleanup là một phần của security boundary**: tài nguyên chỉ nên tồn tại trong **phạm vi thời gian, quyền truy cập và chủ sở hữu** đã được chấp thuận.

### 1.1. Ví dụ vòng đời đơn giản

```mermaid
flowchart LR
    A["CI nhận commit"] --> B["Cấp phát staging/fixture"]
    B --> C["SAST / DAST"]
    C --> D["Lưu report đã redaction"]
    D --> E["Dọn resources"]
    E --> F["Xác minh cleanup"]
    F --> G["Đánh dấu kết quả scan và cleanup riêng"]
```

Luồng trên mới là **happy path**. Khi C lỗi hoặc runner bị dừng, E có thể không chạy nếu ta chỉ viết các bước tuần tự.

### 1.2. Ma trận hậu quả

| Tài nguyên bị bỏ lại | Rủi ro bảo mật | Rủi ro vận hành |
| --- | --- | --- |
| Staging có API test | Endpoint tạm vẫn truy cập được | Chi phí, trùng port/route |
| Secret/token dùng cho scanner | Credential tồn tại ngoài thời hạn | Không thu hồi quyền kịp |
| Container/VM của ZAP | Proxy lưu traffic và session | Tốn CPU/RAM, tiếp tục nhận traffic |
| DB schema/fixture | Dữ liệu giả bị lẫn; có thể chứa PII nếu cấu hình sai | Mất dung lượng và sai dữ liệu test |
| Queue/job test | Worker xử lý sau khi job kết thúc | Backlog, email/webhook ngoài ý muốn |
| File SARIF/JSON/HAR | Token, path/source info bị giữ quá lâu | Disk đầy, dùng nhầm report cũ |
| Cloud namespace/stack | Service account/ingress còn quyền | Phát sinh chi phí và quota |
| Build cache/CodeQL database | Code và metadata nằm sai vị trí | Disk/runner starvation |

**“Dữ liệu test” không đồng nghĩa “vô hại”**: một kết nối cấu hình nhầm vẫn có thể chạm service thật.

## 2. Phân loại tài nguyên theo chủ sở hữu và khả năng xóa

Không phải tài nguyên nào trong pipeline cũng được phép xóa.

| Nhóm | Ví dụ | Quy tắc |
| --- | --- | --- |
| **Owned ephemeral** | Container test, namespace có run ID, schema riêng | Có thể xóa sau xác minh owner/scope |
| **Owned but stateful** | DB fixture, test user, queue message | Cleanup qua API/transaction/runbook, kiểm side effects |
| **Shared infrastructure** | Cluster, DB instance, Redis server, CI runner pool | Không xóa; chỉ xóa phần cấp riêng |
| **External dependency** | Payment sandbox, SMTP sandbox, webhook receiver | Cleanup theo hợp đồng riêng, không xóa của bên khác |
| **Evidence/artifact** | Report đã redaction, log scanner | Giữ theo retention policy, không xóa mù |
| **Credentials** | Short-lived token, temporary API key | Revoke/expire theo cơ chế quản trị; không chỉ xóa file |
| **Production asset** | Service thật, data bucket thật | **Không thuộc phạm vi cleanup của scan job** |

### 2.1. Phân biệt scope của tài nguyên

Một namespace Kubernetes test có thể do job sở hữu, nhưng **cluster** không thuộc job. Một schema DB có thể do job tạo, nhưng database server và instance có thể dùng chung. Một prefix S3 tạm có thể được cấp riêng, nhưng **bucket** không được phép xóa.

Phải mô tả chính xác **đơn vị nhỏ nhất có thể thu hồi**.

### 2.2. Rule “không có chứng cứ sở hữu thì không xóa”

Nếu cleanup không xác minh được:
- resource ID;
- target environment;
- run ID/owner;
- loại tài nguyên;
- namespace/prefix;
- lease/expiry;
- tình trạng đang có job khác sử dụng;

thì **dừng xóa**, ghi `CLEANUP_BLOCKED_UNVERIFIED_OWNERSHIP` và chuyển cho người có thẩm quyền. Không đoán resource bằng một glob rộng.

## 3. Các kiểu kết thúc job và khả năng chạy cleanup

| Tình huống | Hook trong tiến trình có thể chạy? | Hook CI có thể chạy? | Có cần reconciler độc lập? |
| --- | --- | --- | --- |
| Scan thành công | Có | Có | Nên có để kiểm tồn dư |
| Scanner trả lỗi khác 0 | Có nếu shell còn chạy | Thường có | Có |
| Assertion/test fail | Có | Thường có | Có |
| Exception có xử lý | Có qua `finally`/`defer` | Thường có | Có |
| Job timeout | Có thể có trước khi bị kill | Phụ thuộc runner và grace period | **Có** |
| Cancel thủ công | Có thể nhận signal; không bảo đảm | Có thể bị hủy luôn | **Có** |
| SIGTERM/graceful stop | Hook có thể chạy | Tùy hệ thống | **Có** |
| SIGKILL/OOM kill | **Không** thể chạy cleanup trong tiến trình bị giết | Có thể không còn runner | **Có** |
| Runner mất điện/crash | Không | Không bảo đảm | **Có** |
| Coordinator/network outage | Không bảo đảm | Không bảo đảm | **Có** |
| Workflow bị thay thế do concurrency | Có thể bị cancel | Không nên giả định cleanup được chạy | **Có** |
| Cấp phát thất bại giữa chừng | Chỉ nếu đã cài hook và ghi inventory trước | Có thể | **Có** |

**Không viết “always runs” theo nghĩa tuyệt đối**. Các cơ chế `always()`, `finally` hay `post` chỉ hoạt động trong những điều kiện nhất định. Khi tiến trình không còn cơ hội thực thi, chỉ có **bộ quản lý tài nguyên khác còn sống** mới có thể thu hồi.

### 3.1. Khi nào cleanup “không thể bảo đảm tức thời”?

Một cloud resource bị bỏ lại có thể cần chờ:
- Control plane khôi phục kết nối.
- Lease hết hạn.
- Reconciler quét lại.
- Provider chấp nhận delete request.
- Finalizer/worker giải phóng tài nguyên.
- Xác minh đã xóa thật thay vì chỉ yêu cầu xóa.

Vì vậy cam kết hợp lý thường là **thu hồi cuối cùng (eventual cleanup) trong giới hạn SLO được xác định**, không phải “mọi thứ biến mất ngay khi Cancel”.

## 4. Ba lớp cleanup bổ sung nhau

```mermaid
flowchart TD
    A["Job tạo tài nguyên test"] --> B["Lớp 1: try/finally / trap / defer"]
    B --> C["Lớp 2: CI job/step post/always khi runner sống"]
    C --> D["Lớp 3: Independent lease reconciler / TTL"]
    D --> E["Xác minh tài nguyên đã hết"]
    E --> F["Ghi cleanup status + alert nếu còn orphan"]
```

### Lớp 1 — Trong cùng tiến trình

Phù hợp với:
- Thư mục tạm.
- Subprocess đã khởi tạo.
- File handle.
- Container test mà script còn quyền quản lý.
- Session/proxy có API stop.

Cơ chế: `try/finally`, `defer`, `trap EXIT`, context manager. **Không bắt được SIGKILL hoặc mất máy.**

### Lớp 2 — Ở tầng pipeline

Phù hợp để:
- Tải report trước khi dọn.
- Revoke temporary credentials.
- Xóa stack/namespace/fixture đã được ghi inventory.
- Ghi cleanup outcome.

Cơ chế: `if: always()`, `after_script`, `post { always { ... } }` hoặc dedicated finalizer job. **Không bảo đảm nếu toàn pipeline bị hủy/runner không còn.**

### Lớp 3 — Bộ thu hồi độc lập

Một service/job ngoài vòng đời pipeline:
- Đọc inventory/lease.
- Tìm các tài nguyên test hết hạn.
- Xác minh owner/label và không có run còn hợp lệ.
- Thu hồi theo loại tài nguyên với quyền tối thiểu.
- Ghi kết quả và retry theo budget.
- Cảnh báo orphan không thể xóa.

**Lớp 3 là chốt an toàn khi lớp 1 và 2 đều thất bại.**

## 5. Invariants (bất biến) cần bảo vệ

Một thiết kế cleanup có thể đặt các bất biến sau:

1. **Không xóa tài nguyên ngoài phạm vi**: mọi thao tác phải có owner và environment allowlist.
2. **Không xóa tài nguyên của run khác**: resource có run ID trùng thì phải có cơ chế phân biệt instance/UID.
3. **Không để credential tồn tại quá TTL**: dùng secret hết hạn ngắn, revoke nếu cần.
4. **Không mất bằng chứng scanner failure**: lỗi quét và lỗi cleanup được ghi **riêng**.
5. **Không dọn trước khi báo cáo tối thiểu được thu**: nhưng không kéo dài retention trái policy.
6. **Không tạo orphan âm thầm**: có lease/TTL và detector.
7. **Cleanup lặp lại không phá**: idempotent với resource đã xóa.
8. **Không xóa dữ liệu dùng chung vì wildcard**: chỉ xóa bằng exact IDs hoặc selectors đã xác minh.
9. **Không cho tài nguyên sống vô hạn chỉ vì CI bị kill**.
10. **Không nói cleanup thành công khi chỉ gửi yêu cầu xóa**: xác minh trạng thái terminal theo provider.
11. **Không chấp nhận job quay lại dùng tài nguyên khi lease đã hết**: phối hợp lease fencing và owner.
12. **Không để scan chạy ngoài authorization window sau cancel**.

Các bất biến này cần **test và metrics**, không chỉ xuất hiện trong tài liệu thiết kế.

## 6. Resource manifest: ghi trước khi và sau khi cấp phát

Muốn cleanup đúng, phải biết **đã tạo gì**. Đừng đợi cuối scan mới lập danh sách.

### 6.1. Ghi ý định trước rồi ghi nhận resource ID thật

Trình tự gợi ý:
1. Tạo **run ID duy nhất** và một lease/intent record ở storage bền vững.
2. Chỉ định môi trường được phép, owner, TTL, loại tài nguyên dự kiến.
3. Cấp phát resource kèm **owner/lease labels** nếu provider hỗ trợ.
4. Ghi **resource ID/UID** trả về vào manifest ngay sau khi cấp phát.
5. Nếu cấp phát lỗi giữa chừng, reconciler có thể tìm bằng owner/lease labels.
6. Chạy scan chỉ sau preflight về resource scope và readiness.
7. Cập nhật trạng thái lifecycle trong manifest.
8. Dọn và xác minh từng resource; đánh dấu còn sót nếu có.

### 6.2. Mẫu manifest nội bộ

```yaml
# Mô hình nội bộ; không phải schema Kubernetes/GitHub Actions chuẩn.
scan_resource_manifest:
  run_id: "ci-1234-attempt-2"
  lease_id: "lease-6b14"
  owner_team: "security-platform"
  environment: "isolated-staging"
  status: "ALLOCATING"
  created_at: "2026-12-07T10:00:00Z"
  expires_at: "2026-12-07T10:30:00Z"
  resources:
    - type: "kubernetes-namespace"
      name: "dast-ci-1234-2"
      namespace_or_region: "test-cluster"
      uid: "record-provider-uid"
      owner_label: "lease-6b14"
      delete_allowed: true
    - type: "database-schema"
      name: "ci_1234_2"
      instance: "isolated-staging-db"
      owner_label: "lease-6b14"
      delete_allowed: true
    - type: "api-token"
      token_alias: "scanner-ci-1234-2"
      revoke_method: "approved-identity-provider-api"
      secret_value_logged: false
  report_retention:
    sanitized_findings: "retain-per-policy"
    raw_proxy_traffic: "delete-per-policy"
  cleanup:
    state: "NOT_STARTED"
    verified_resource_count: 0
    remaining_resource_count: 3
```

**Không ghi token value vào manifest.** Những giá trị ngày/ID là ví dụ, không phải bản ghi một lần chạy thật. Manifest chứa quyền và topology nên cũng cần được bảo vệ theo chính sách.

### 6.3. Đặt ID sao cho không va chạm

Một tên như `staging-test` được nhiều CI run dùng chung sẽ tạo rủi ro xóa nhầm. Nên có:
- Run ID + attempt + một định danh khó trùng.
- UID do provider cấp.
- Owner label/annotation.
- Lease ID gắn với run hiện tại.
- Scope cluster/namespace/account/region.
- TTL có giới hạn.
- Một nguồn metadata bền vững ngoài runner nếu cần thu hồi độc lập.

**Không dựa duy nhất vào tên hiển thị**, vì tên có thể được tái sử dụng sau khi resource cũ bị xóa.

## 7. Preflight: xác minh điều kiện trước khi tạo tài nguyên

| Điều kiện | Câu hỏi | Nếu không đạt |
| --- | --- | --- |
| Target allowlist | Cluster/account/DB là staging được phép? | Không cấp phát |
| Permission | CI identity có đúng quyền tối thiểu? | Không chạy với admin key rộng |
| Manifest storage | Có nơi ghi lease bền vững? | Không tạo tài nguyên khó thu hồi |
| Owner | Ai xử lý orphan/cleanup failure? | Không bắt đầu active DAST |
| TTL | Có hạn sử dụng cụ thể và worker reaper? | Không cấp persistent resource |
| Quota | Số namespace/VM/token tối đa? | Không tăng quota để “cho scan chạy” |
| Data isolation | DB, queue, SMTP, webhook có sandbox? | Chuyển sang mock/unit |
| Secrets | Có short-lived token và revoke? | Không dùng secret lâu hạn |
| Reporting | Có nơi lưu sanitized artifact ngoài target? | Ghi thiếu điều kiện |
| Stop mechanism | Có kill switch và monitoring? | Hoãn test có side effect |
| Cancellation | Có lớp thu hồi sau runner failure? | Không dùng ephemeral cloud stack |
| Retention | Log/HAR/SARIF giữ bao lâu? | Thiết kế lại trước khi scan |

Preflight fail nên đưa pipeline vào **INCOMPLETE/BLOCKED**, không tạo report `0 findings`.

## 8. Cấp phát tài nguyên: ưu tiên ít tài nguyên và thời hạn ngắn

Một số nguyên tắc:
- **Reuse shared base image** nhưng cấp namespace/schema/fixtures riêng.
- Chỉ mở cổng cần thiết; giới hạn egress.
- Tạo service account test quyền tối thiểu.
- Hạn chế số container/CPU/memory và số requests.
- Dùng lease ngắn có thể gia hạn có điều kiện (heartbeat).
- Không dùng resource names không gắn run ID.
- Không cho scanner tự khám phá hoặc xóa resource ngoài scope.
- Không cho phép cấp phát vô hạn khi retry.
- Tạo **idempotency key** cho API provisioning nếu provider hỗ trợ.
- Dừng scan khi không thể cập nhật lease/heartbeat theo policy.

### 8.1. Provisioning cũng có thể thất bại giữa chừng

Ví dụ:
1. Cloud tạo VM, nhưng response về CI bị timeout.
2. CI nghĩ VM chưa tạo, retry một lần nữa.
3. Có hai VM, manifest chỉ ghi VM thứ hai.
4. VM thứ nhất trở thành orphan.

Để tránh:
- Gắn owner/lease tag **ngay trong lệnh tạo**.
- Dùng idempotency token hoặc lookup theo lease trước khi retry.
- Reconciler tìm tất cả resources theo owner/lease và xác minh UID.
- Giới hạn số lần retry và tổng chi phí cấp phát.
- Không tạo tài nguyên ngoài inventory/namespace test.

## 9. Thứ tự cleanup: chặn nguồn phát sinh mới trước khi xóa hạ tầng

Không nên xóa database trước khi dừng worker đang ghi vào đó. Một thứ tự tham khảo:

1. **Ngừng phát request mới** từ scanner/client/test harness.
2. Dừng lịch/job mới và các nguồn retry.
3. Chờ hoặc hủy các tác vụ in-flight theo deadline.
4. Revoke token/permission tạm nếu phù hợp để chặn truy cập mới.
5. Drain/hủy queue test và xử lý side effects theo runbook.
6. Lưu sanitized result/error logs cần giữ theo retention.
7. Xóa fixtures, object prefix và dữ liệu test riêng.
8. Stop/delete containers, pods, namespaces, VMs test.
9. Cleanup file tạm, caches nhạy cảm, proxy sessions.
10. Kiểm không còn resource/credential hoạt động.
11. Đóng lease và ghi cleanup outcome.
12. Alert nếu có orphan, uncertainty hoặc deadline vượt.

**Thứ tự có thể khác theo kiến trúc.** Ví dụ muốn lưu DB logs trước khi teardown thì phải lấy logs ở bước evidence capture; không xóa nguồn dữ liệu rồi mới cố lấy bằng chứng.

### 9.1. Không nhầm stop với delete

- **Stop process:** có thể còn container và volume.
- **Delete container:** có thể còn image, volume, network.
- **Delete namespace:** có thể có finalizers, object chưa biến mất.
- **Revoke token:** token có thể còn hiệu lực một khoảng theo cache/TTL.
- **Delete object prefix:** cần phân biệt versioned objects, soft delete, retention.
- **Destroy stack:** provider có thể còn resource không được state file theo dõi.

Cleanup phải có **verification**, không chỉ gọi một API rồi kết luận.

## 10. Bash `trap`: dọn trong tiến trình Linux khi còn cơ hội

`trap` hữu ích với **process exit** và tín hiệu có thể bắt. Nó **không chạy sau SIGKILL, OOM kill hoặc mất runner**.

### 10.1. Một ví dụ an toàn chỉ dùng thư mục tạm

Ví dụ này **chỉ thao tác trên thư mục tạm tự tạo**, không truy cập mạng, Kubernetes hay database. Đây là Bash minh họa và **không được chạy trong bước soạn bài**.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

workdir=""

cleanup() {
  local scan_rc=$?
  local clean_rc=0
  trap - EXIT
  set +e

  if [[ -n "$workdir" && -d "$workdir" ]]; then
    # Với demo local, đường dẫn do mktemp tự cấp.
    case "$workdir" in
      /tmp/ci-sast-dast.*)
        rm -rf -- "$workdir"
        clean_rc=$?
        ;;
      *)
        printf 'Refuse unsafe cleanup path: %s\n' "$workdir" >&2
        clean_rc=2
        ;;
    esac
  fi

  if (( clean_rc != 0 )); then
    printf 'CLEANUP_FAILED rc=%d\n' "$clean_rc" >&2
    # Scan thành công nhưng cleanup lỗi -> job vẫn phải fail.
    if (( scan_rc == 0 )); then
      scan_rc=70
    fi
  fi

  exit "$scan_rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

workdir="$(mktemp -d /tmp/ci-sast-dast.XXXXXXXX)"
printf 'A test fixture\n' > "$workdir/fixture.txt"

# Chỗ này trong bài học chỉ mô phỏng lệnh kiểm:
test -s "$workdir/fixture.txt"
```

**Giới hạn và điều kiện:**
- Script dành cho **Bash** với môi trường `/tmp` và `mktemp` tương thích. Không dùng trên Windows trực tiếp.
- Phải có thư mục `/tmp` phù hợp; code dùng check tên như guard sơ bộ. Sản phẩm thật cần **xác minh directory ownership, canonical path và race/symlink safety** mạnh hơn; tránh chạy dưới đặc quyền cao.
- `rm -rf` chỉ được dùng ở đây cho **đường dẫn tạo bằng mktemp có tiền tố cố định**, không copy cho shared directories.
- `trap EXIT` không chạy sau SIGKILL; dùng external TTL/reconciler cho resource khác.
- Khi nhận SIGTERM, shell có thể chưa thể dọn nếu job con không trả quyền điều khiển trước grace period; subprocess cần lifecycle riêng.
- Không để lệnh trong cleanup gọi API delete production dựa vào biến môi trường không được xác minh.

### 10.2. Vì sao phải giữ mã lỗi ban đầu?

Một chống mẫu:

```bash
scanner-command
cleanup-command
# Nếu cleanup-command exit 0, CI có thể chỉ thấy success của lệnh cuối.
```

Nếu scanner thất bại nhưng cleanup thành công, một wrapper cẩu thả có thể báo job pass. Phải:
- Ghi `scan_exit_code` trước khi cleanup.
- Ghi `cleanup_exit_code` **riêng**.
- Không bao lỗi scanner bằng `|| true` mà không lưu status.
- Có policy tổng hợp: **scanner failed => analysis incomplete**, cleanup failed => environment incident.
- Trong ví dụ Bash ở trên, cleanup thất bại chỉ thay exit code khi scan ban đầu thành công; nếu cả hai lỗi, giữ lỗi scan và **ghi thêm** cleanup failure.

**Một exit code duy nhất không đủ kể hết câu chuyện.** CI report cần cả hai trạng thái có provenance.

## 11. PowerShell `try/finally` trên runner Windows

PowerShell có thể dùng `try/finally` để cleanup khi script xử lý được lỗi. Nhưng:
- `finally` không được bảo đảm sau kill cưỡng bức/mất process.
- Lỗi native executable không phải lúc nào cũng được biến thành PowerShell exception.
- Phải đọc `$LASTEXITCODE` của scanner và dùng `throw`/`exit` đúng cách.
- `Remove-Item -Recurse` cần **-LiteralPath** và kiểm scope.
- Không thực hiện cleanup “đoán đường dẫn” chỉ vì biến trống.

### 11.1. Ví dụ chỉ xóa một file temp do chính script tạo

```powershell
$ErrorActionPreference = "Stop"
$testFile = Join-Path ([System.IO.Path]::GetTempPath()) (
    "devsecops-demo-" + [guid]::NewGuid().ToString("N") + ".txt"
)
$scanExitCode = 0

try {
    Set-Content -LiteralPath $testFile -Value "local test fixture"
    if (-not (Test-Path -LiteralPath $testFile)) {
        throw "Test file missing"
    }
    # Thay phần này bằng bước scan đã được phê duyệt trong workflow thật.
}
catch {
    $scanExitCode = 1
    Write-Error -ErrorRecord $_ -ErrorAction Continue
}
finally {
    if (Test-Path -LiteralPath $testFile) {
        Remove-Item -LiteralPath $testFile -Force
    }
}

if ($scanExitCode -ne 0) {
    exit $scanExitCode
}
```

Ví dụ xử lý file temp đơn giản; một lỗi cleanup trong `finally` có thể khiến script throw và che thông tin scanner nếu không lưu/ghi hai lỗi riêng. Với cloud resource, dùng **cleanup service** kiểm owner/lease, không đưa API delete rộng vào `finally`.

### 11.2. Thực tế với external commands

Ví dụ lệnh native `semgrep` hoặc `codeql` trả nonzero:
- Lưu `$LASTEXITCODE` ngay sau command.
- Phân biệt exit do findings theo policy với exit do scanner error.
- Ghi artifacts trước khi cleanup khi được phép.
- Truyền scan status vào bước tổng hợp mà không ghi đè bằng status của `Remove-Item`.

Không tự coi PowerShell `$?` sau một lệnh khác là status của scanner.

## 12. `try/finally` ở Python, Java và các test runners

Trong Python:
- `finally` chạy khi control flow rời `try` theo cơ chế bình thường/exception được xử lý.
- Context manager `with` thích hợp cho file, socket hoặc resource wrapper.
- `atexit` không bảo đảm sau `SIGKILL`, crash nghiêm trọng hoặc `os._exit()`.
- Một coroutine bị cancel vẫn có thể có cleanup trong `finally`, nhưng cleanup cần deadline độc lập và cancellation handling.
- Resource provisioning ngoài tiến trình vẫn cần lease.

```python
# Pseudocode đào tạo: resource manager do dự án triển khai.
lease = create_lease_before_provisioning()
resource = None
try:
    resource = create_isolated_test_resource(lease=lease)
    record_resource_in_manifest(lease, resource)
    run_authorized_scan(resource)
finally:
    # Không dựa riêng vào finally; reconciler cũng đọc lease.
    request_safe_cleanup_by_lease(lease)
```

**Các hàm chỉ là tên minh họa**, không phải thư viện Python có sẵn. `finally` vẫn có thể lỗi; phải báo cleanup status và có reconciler nếu process bị giết.

Trong Java/JUnit, `@AfterEach`/`@AfterAll` hoặc `try-with-resources` giúp dọn trong lifecycle test, nhưng:
- Test JVM bị kill/OOM có thể bỏ qua hook.
- Nếu test framework không chạy test do filter/build error, không có cleanup hook để gọi.
- Resource cần được cấp phát có lease ngoài JVM nếu tồn tại ở cloud/DB.

## 13. GitHub Actions: `if: always()` giúp gì, không giúp gì?

Trong GitHub Actions, step/job có điều kiện `always()` có thể được đánh giá chạy ngay cả khi step trước thất bại hoặc workflow ở trạng thái canceled theo semantics của platform. Tuy vậy **không thể bảo đảm một cleanup step thực sự kết thúc** khi:
- Runner đã bị kill hoặc mất mạng.
- Job timeout cưỡng bức.
- Workflow bị xóa/cancel trước khi cleanup được schedule.
- Phép cleanup tự timeout hoặc thiếu credential.
- Provider tài nguyên từ chối xóa.

### 13.1. Skeleton workflow có kiểm soát

```yaml
# Ví dụ cấu trúc tham khảo, chưa phải workflow hoạt động độc lập.
name: Security scan with cleanup
on: workflow_dispatch

permissions:
  contents: read

jobs:
  scan:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Preflight and create durable lease
        run: |
          # scripts/* phải do nhóm triển khai; không có sẵn trong ví dụ.
          ./scripts/verify-approved-test-scope.sh
          ./scripts/create-scan-lease.sh

      - name: Provision isolated resources
        run: ./scripts/provision-owned-test-environment.sh

      - name: Run approved SAST/DAST scan
        timeout-minutes: 10
        run: ./scripts/run-approved-scan.sh

      - name: Capture sanitized evidence
        if: always()
        run: ./scripts/save-sanitized-scan-evidence.sh

      - name: Cleanup owned resources
        if: always()
        timeout-minutes: 3
        run: ./scripts/safe-cleanup-by-lease.sh

      - name: Verify cleanup status
        if: always()
        run: ./scripts/verify-and-report-cleanup.sh
```

**Không copy chạy trực tiếp**: các `scripts/*` là placeholder nghiệp vụ, cần được viết, review và giới hạn quyền. `actions/checkout@v4` là ví dụ phiên bản, khi triển khai cần đối chiếu bản phát hành/chính sách pin action của tổ chức.

### 13.2. Các điểm cần tránh

- Đừng dùng `continue-on-error: true` để biến scanner failure thành success khi không có report integrity gate.
- Đừng coi `always()` là cơ chế thay TTL bên ngoài.
- Đừng đặt `cancel-in-progress: true` rồi giả định job bị cancel có đủ thời gian cleanup.
- Đừng dùng cùng một namespace tên tĩnh cho nhiều workflow runs đồng thời.
- Đừng lưu access token trong artifact uploads.
- Đừng dùng untrusted PR code với quyền delete rộng trên cloud.
- Đừng để script “verify cleanup” đọc file report rỗng rồi tự xác nhận pass.

### 13.3. Vấn đề cancellation và concurrency

Khi một commit mới cancel workflow cũ:
1. Job cũ có thể bị dừng giữa provisioning hoặc giữa scan.
2. Job mới bắt đầu trước khi tài nguyên cũ được dọn.
3. Nếu dùng cùng tên resource, cleanup job cũ có thể xóa resource của job mới.

Cách phòng ngừa:
- Resource per-run + unique UID.
- Lease/owner fencing.
- CI concurrency policy có chủ đích.
- Reconciler độc lập xác minh run state.
- Không delete bằng tên chung như `staging-test`.

## 14. GitLab CI: `after_script`, `when: always` và giới hạn runner

GitLab CI hỗ trợ các cơ chế như `after_script` và job với `when: always`, nhưng hành vi khi **cancel/timeout** phụ thuộc phiên bản GitLab/Runner, cách runner thực thi và timeout budget. Không khẳng định chúng luôn chạy sau mọi sự cố.

### 14.1. Skeleton GitLab minh họa

```yaml
stages:
  - scan
  - cleanup

security_scan:
  stage: scan
  script:
    - ./scripts/verify-approved-test-scope.sh
    - ./scripts/create-scan-lease.sh
    - ./scripts/provision-owned-test-environment.sh
    - ./scripts/run-approved-scan.sh
  after_script:
    - ./scripts/try-save-sanitized-evidence.sh
    - ./scripts/try-safe-cleanup-by-lease.sh

cleanup_reconcile:
  stage: cleanup
  when: always
  script:
    - ./scripts/reconcile-expired-or-failed-run-leases.sh
```

Đây là **bố cục thiết kế**, không phải lệnh có thể chạy nếu chưa có script, permissions, state store và chính sách runner. Một job `when: always` trong cùng pipeline **vẫn có thể không được thực thi** nếu pipeline/runner bị hủy. Reconciler chạy từ scheduler ngoài pipeline là lớp bảo vệ độc lập.

### 14.2. Cần giữ evidence trước/ngoài `after_script`

Một số pipeline upload artifact sau `after_script`. Nhưng:
- Timeout/cancel có thể ảnh hưởng thời gian chạy còn lại.
- Upload report có thể lỗi.
- File JSON/SARIF có thể chưa hoàn chỉnh.
- Một cleanup dọn workspace quá sớm có thể xóa evidence.

Nên có thứ tự **chụp bằng chứng đã redaction → cleanup → verify** và **durable external event log** cho những run có rủi ro cao. Không đặt token trong report chỉ để debug.

## 15. Jenkins: `post { always }` cũng có failure boundary

Trong Jenkins Declarative Pipeline có thể dùng `post { always { ... } }` ở pipeline hoặc stage để chạy logic khi pipeline kết thúc theo cơ chế Jenkins. Nhưng:
- Agent mất hẳn có thể khiến workspace không truy cập được.
- Controller/agent/network failure có thể làm logic không hoàn tất.
- Cleanup shell script tự thất bại.
- Cần xử lý script/credential lifetime.
- Xóa workspace không có nghĩa cloud resources đã được dọn.

### 15.1. Ví dụ Jenkinsfile minh họa

```groovy
pipeline {
    agent any
    options {
        timeout(time: 20, unit: 'MINUTES')
    }
    stages {
        stage('Preflight') {
            steps {
                sh './scripts/verify-approved-test-scope.sh'
                sh './scripts/create-scan-lease.sh'
            }
        }
        stage('Scan') {
            steps {
                sh './scripts/provision-owned-test-environment.sh'
                sh './scripts/run-approved-scan.sh'
            }
        }
    }
    post {
        always {
            // Helper phải xác minh lease ownership và scope trước delete.
            sh './scripts/safe-cleanup-by-lease.sh'
        }
    }
}
```

**Đây là skeleton**, các scripts không có sẵn. Một Jenkins controller hoặc agent bị dừng có thể không thực hiện được `post`; dùng lease/reaper độc lập cho mọi tài nguyên sống ngoài agent.

### 15.2. Cleanup failure có thể làm thay đổi build result

Nên giữ:
- Kết quả scan.
- Kết quả cleanup.
- Nếu build fail vì scanner và cleanup cũng fail, ghi cả hai.
- Nếu scan pass nhưng cleanup fail, job không được báo hoàn tất về môi trường.
- Alert tới platform owner khi orphan còn tồn tại.

Đừng chỉ dựa vào màu “red/green” để xác định nguyên nhân.

## 16. Kubernetes: Job, namespace, TTL và finalizers

Kubernetes có nhiều cơ chế hữu ích, nhưng mỗi cơ chế có phạm vi:
- **`activeDeadlineSeconds`** có thể giới hạn thời gian chạy của Job.
- **`ttlSecondsAfterFinished`** cho phép TTL controller cleanup Job sau khi nó kết thúc theo điều kiện controller.
- **Owner references/Garbage Collection** xử lý phụ thuộc khi owner bị xóa theo semantics phù hợp.
- **Namespace deletion** có thể thu hồi resources trong namespace, nhưng cần bảo đảm namespace **chỉ dành riêng** cho scan.
- **Finalizers** có thể khiến delete request chưa dẫn đến resource thực biến mất.
- PVC/volumes và external resources không nhất thiết được dọn cùng Job.

### 16.1. Một Job có timeout và TTL

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: scanner-demo-ci-1234
  namespace: isolated-ci-tests
  labels:
    app.kubernetes.io/part-of: devsecops-training
    test-run: ci-1234
spec:
  activeDeadlineSeconds: 600
  ttlSecondsAfterFinished: 120
  backoffLimit: 0
  template:
    metadata:
      labels:
        test-run: ci-1234
    spec:
      restartPolicy: Never
      containers:
        - name: scan
          image: example.invalid/approved-scanner@sha256:REPLACE_WITH_REAL_DIGEST
          command: ["/bin/sh", "-c"]
          args:
            - "echo Training skeleton: no actual scan configured"
```

**Ví dụ không deploy trực tiếp**: image digest là placeholder, namespace giả định đã có; command chỉ in text. `ttlSecondsAfterFinished` không dọn tài nguyên bên ngoài Job như DB schema hoặc token. Một Job bị stuck/đang chạy có thể không đạt trạng thái Finished đúng lúc nếu controller/node gặp vấn đề; vẫn cần quan sát.

### 16.2. Dùng namespace riêng tốt hơn xóa tài nguyên trong namespace chung

Nếu mỗi scan được cấp namespace riêng:
- Gắn labels/annotations và lease.
- Hạn chế ServiceAccount/RBAC và ResourceQuota.
- Chặn egress ngoài allowlist.
- Xác minh namespace UID đúng run trước khi delete.
- Không xóa cluster, kube-system, shared namespaces.
- Chờ/quan sát namespace đi tới trạng thái bị xóa.
- Kiểm external LoadBalancer/PVC/secret và tài nguyên cloud phát sinh.

Một namespace tên `test` dùng chung **không được phép** bị cleanup bằng một lệnh xóa namespace.

### 16.3. Khi namespace kẹt `Terminating`

Không tự xóa finalizers hàng loạt để ép namespace biến mất. Cần:
1. Xác định resource/finalizer nào kẹt.
2. Kiểm liệu external cleanup còn cần thực hiện.
3. Theo runbook có thẩm quyền để giải phóng an toàn.
4. Ghi orphan và alert owner.
5. Không áp dụng workaround phá hoại vào production.

## 17. Docker/Compose và tiến trình scanner

Một job SAST/DAST có thể tạo:
- Container ứng dụng.
- Container database.
- Proxy ZAP.
- Docker network.
- Named volumes.
- Images/caches.
- File report trong mounted workspace.
- Processes giữ cổng local.

### 17.1. Những lỗi cleanup phổ biến

- Chỉ chạy `docker stop` mà không xóa volumes/network có scope.
- Chạy `docker system prune -a` trên shared runner, làm ảnh hưởng job khác.
- Dùng fixed Compose project name khiến cleanup của job A phá job B.
- Dùng `docker compose down -v` trên project có volume dùng chung.
- Không lưu logs đã redaction trước teardown.
- Container ZAP còn chạy background sau shell exit.
- Runner giữ socket Docker đặc quyền không cần thiết.

**Không dùng prune toàn host trong scanner job.** Chỉ dọn resources **có owner/label/project ID đã xác minh**.

### 17.2. Mẫu quy tắc Compose

Mỗi run cần:
- Project name duy nhất.
- Labels theo run/lease.
- Volumes riêng, không trỏ dữ liệu production.
- Network riêng.
- Giới hạn memory/CPU/time.
- Cleanup script validate project ID và working directory.
- Kiểm container/volume/network đã hết.
- Fallback reaper theo label.

**Không mặc định `docker compose down` luôn dọn hết cloud credential, DB fixtures hoặc external queue.**

## 18. OWASP ZAP: dọn proxy và phiên DAST đúng cách

DAST khác SAST vì có **state runtime** và request thực. ZAP có thể:
- Giữ HTTP history, cookies, authorization headers.
- Mở local proxy listener hoặc browser profile.
- Thực thi spider, passive scan hoặc active scanner.
- Chứa session/context config.
- Ghi reports, HAR và raw traffic.
- Tạo request tới app/worker trong khi cleanup bắt đầu.

### 18.1. Thứ tự dọn ZAP hợp lý

1. Dừng **phát request mới** trong target scope.
2. Nếu scanner còn sống, yêu cầu dừng scan/spider qua cơ chế được hỗ trợ.
3. Cho các request đang xử lý một **grace period có giới hạn**.
4. Chụp **sanitized report và lỗi**; không copy raw cookie/token.
5. Dừng ZAP process/container/browser session.
6. Revoke account/token test hoặc để TTL hết hạn.
7. Dọn raw history/HAR theo retention policy.
8. Dọn app/DB/queue test sau khi scanner không còn dùng.
9. Kiểm target test không còn công việc/credential dang dở.
10. Ghi cleanup evidence và gap nếu tool bị kill trước khi xuất report.

### 18.2. Khi ZAP timeout, kết quả quét phải được đánh dấu gì?

Nếu active scanning chưa hoàn tất:
- `scan_state = TIMED_OUT`.
- `analysis_integrity = INCOMPLETE`.
- `findings_observed` có thể vẫn có giá trị nhưng **coverage không đủ**.
- `cleanup_state` phải được kiểm riêng.
- Không tạo report `alerts: []` giả nếu không có report hợp lệ.
- Không tự tăng timeout/concurrency và quét lại ngoài phạm vi.

**Timeout không phải điều kiện thành công**. Một HTTP 504 do target không phải “bằng chứng đã kiểm được resource limit”.

## 19. Semgrep và CodeQL: dọn gì sau SAST?

SAST thường không gọi target runtime, nhưng vẫn tạo:
- Checkout/source mirrors.
- Build outputs và generated files.
- CodeQL database, intermediate extraction results.
- Compiler/process con, language server hoặc build daemon.
- Semgrep cache và parser temporary files.
- SARIF/JSON reports và logs.
- CI credentials để tải dependency/private source.
- Docker layers/ephemeral volumes nếu scanner chạy container.

### 19.1. Semgrep

Sau khi quét:
- Xác minh scan completion, paths scanned/skipped và rule config.
- Lưu JSON/SARIF đã kiểm schema theo policy.
- Dọn temp/caches **đúng scope job**, không xóa cache chung mà job khác dùng.
- Không xóa source root thật hoặc repository workspace của project khác.
- Nếu scanner trả lỗi parse/config, vẫn cleanup và ghi **SCANNER_ERROR**.

### 19.2. CodeQL

Đặc biệt chú ý:
- Build/extraction thất bại vẫn có thể để lại database partial.
- Query analysis thất bại vẫn có thể để lại tệp SARIF dở.
- Database có thể chứa thông tin source/project; cần retention hợp lý.
- Compiler daemons/process con có thể sống qua lệnh CLI trong một số cấu hình.
- Output database không được tái dùng sai revision khi CI chạy lại.
- Artifact phải được xác nhận đúng run ID và complete trước khi lưu.

**Cleanup hoàn thành không làm analysis thành công**. Một CodeQL database partial được xóa sạch nhưng không có full scan phải ghi `ANALYSIS_INCOMPLETE`.

## 20. Database fixtures: transaction rollback và giới hạn thực tế

Với DAST, việc “xóa row test” không đơn giản nếu request kích hoạt:
- Nhiều transactions.
- Kafka/RabbitMQ messages.
- Email/webhook.
- Cache updates.
- Materialized views.
- Audit logs.
- Background workers.

### 20.1. Ưu tiên thiết kế dễ dọn

- Database/schema riêng cho run.
- Fixture IDs và tenant aliases gắn run.
- Transactional tests khi mọi side effect nằm trong transaction phù hợp.
- Reset/snapshot cơ sở dữ liệu test có phê duyệt.
- Không dùng dữ liệu khách hàng thật.
- Cleanup bằng API/service có business invariants khi cần.
- Có định danh và inventory cho row/object.
- Có max size/TTL cho dữ liệu test.
- Không drop toàn database instance nếu chỉ sở hữu schema.

### 20.2. Transaction rollback không dọn mọi thứ

Rollback transaction **không đảo ngược**:
- Email đã gửi.
- External webhook.
- Message đã commit ở broker khác.
- Object storage upload.
- Cache update không tham gia transaction.
- Side effects của process không transactional.

Cần fake/sandbox dependencies, outbox semantics và runbook. Không chỉ đặt `@Transactional` rồi coi cleanup đã đủ.

### 20.3. Đường an toàn khi không biết data ownership

Nếu cleanup script chỉ biết `DELETE FROM orders WHERE created_at >= today`, nó có thể xóa dữ liệu của người khác. Không chạy. Chỉ xóa **theo fixture IDs/tenant/run ID được cấp riêng**, dùng transaction và xác minh scope; nếu chưa chứng minh owner, chuyển manual review.

## 21. Queue/worker: công việc có thể tiếp tục sau khi scan dừng

Một request trả `202 Accepted` có thể chỉ enqueue task; worker vẫn tiếp tục sau khi ZAP bị cancel.

### 21.1. Quy tắc cleanup async

- Stop producer trước.
- Ghi danh sách **job IDs** do run tạo.
- Cancel/drain chỉ jobs thuộc run, không purge queue chung.
- Dừng retry theo policy.
- Kiểm các job đã có side effect.
- Xem dead-letter queue nếu có.
- Không coi HTTP client disconnected là cancellation của worker.
- Kiểm worker không gửi email/webhook thật.
- Có số job tối đa, concurrency và deadline.
- Reaper phải biết những job vẫn pending sau scan.

### 21.2. Một queue test tốt

Có thể dùng:
- Fake queue trong unit/integration tests.
- Queue riêng theo test namespace.
- Worker test service account.
- Mail sink thay SMTP thật.
- Payment/webhook sandbox.
- ID/lease tagging cho từng job.

**Đừng dùng một lệnh “purge all queue messages” trên broker dùng chung.**

## 22. Secrets và test accounts: xóa file không đồng nghĩa thu hồi quyền

Một secret có thể được lưu ở:
- Environment variables.
- Temp files.
- ZAP session/context.
- CI log/error.
- Container env/history.
- Build cache.
- Cloud secret provider.
- CI artifact upload.
- Runner memory hoặc process arguments.

### 22.1. Hai lớp kiểm soát

**Trước khi dùng:**
- Cấp token ngắn hạn (short-lived) theo đúng run.
- Scope quyền tối thiểu cho host/role/tenant.
- Giới hạn egress.
- Không truyền token qua tham số dòng lệnh nếu sẽ bị log/ps khi có cách an toàn hơn.
- Không chạy fork/untrusted PR code với credential cleanup rộng.
- Không lưu token trong resource manifest.

**Sau khi dùng:**
- Revoke/disable token bằng API quản trị được phép khi cần.
- Xóa file tạm và secret mount theo lifecycle.
- Kiểm token không còn usable theo **cơ chế quản trị/audit** được phép.
- Xác minh TTL; không phụ thuộc chỉ vào cleanup hook.
- Che token trong report và exception logs.
- Thu hồi test user nếu được tạo riêng, nhưng không đụng account dùng chung.

### 22.2. Nếu job bị kill trước khi revoke?

Chỉ có **TTL ngắn ở nguồn phát hành credential**, lease-linked revocation qua reconciler hoặc chính sách IAM có hạn sử dụng mới giới hạn được rủi ro. Một `finally { revoke() }` trong process đã chết **không chạy**.

## 23. Cloud/IaC: destroy không phải chuyện của tên môi trường

Terraform, Pulumi, CloudFormation hoặc API provider có thể tạo:
- VM/container instances.
- Load balancer, public IP, DNS record.
- Storage, database schema/instance.
- IAM roles, service accounts.
- Security groups/firewall policies.
- Queues, secrets và logging resources.

### 23.1. Bảo đảm phạm vi destroy

- Mỗi run có **state/workspace riêng** khi cần.
- Run ID/lease và tags trên resources.
- Tài khoản/project staging riêng với production.
- IAM cleanup được giới hạn theo resource tags/namespace nếu provider hỗ trợ.
- Không dùng credentials có thể destroy production.
- Không chấp nhận state file bị trùng hoặc không còn hợp lệ.
- Kiểm tài nguyên không có trong state nhưng đã tạo thành công giữa timeout.
- Xác minh tất cả delete operations đạt trạng thái terminal.
- Giữ audit logs về ai/xóa gì.

### 23.2. Cleanup không được tạo rủi ro mới

Một destroy script có quyền rộng và nhận tên resource từ input PR không tin cậy có thể bị lạm dụng để xóa tài nguyên của đội khác. Để phòng ngừa:
- Không cho PR tự truyền raw resource ID vào lệnh xóa.
- Server-side validation owner/lease.
- Use allowlist và dedicated cloud account.
- Quan sát audit trail.
- Không chấp nhận wildcard delete.
- Có dry-run/approval đối với tài nguyên không ephemeral.
- Không dùng CI admin token cho code chưa review.

## 24. Race condition khi job cũ và job mới cùng tồn tại

Một kịch bản nguy hiểm:

```mermaid
sequenceDiagram
    participant A as CI run A
    participant B as CI run B
    participant C as Cloud resources
    A->>C: Create resource name staging-test
    Note over A: A bị cancel
    B->>C: Reuse staging-test
    A->>C: Cleanup by shared name
    Note over B,C: A có thể xóa resource của B
```

### 24.1. Cách phòng vệ

- Không reuse resource name trước khi release lease.
- Dùng **immutable resource UID**.
- So sánh **expected owner + UID + environment** tại lúc cleanup, không chỉ khi lên kế hoạch.
- Dùng conditional delete / compare-and-swap nếu provider hỗ trợ.
- Bảo vệ state transitions qua transactional lease store.
- Chặn cleanup khi lease đã được chuyển owner hoặc run vẫn active.
- Có fencing token/lease generation để job cũ không gửi lệnh sau khi hết quyền.
- Kiểm lại sau delete: resource có thật sự biến mất hay một resource cùng tên mới đã được tạo?

**Một kiểm tra owner trước delete chưa đủ** nếu có time-of-check/time-of-use race; ưu tiên conditional operations và immutable ID.

## 25. Cleanup idempotent: lặp lại không phá dữ liệu

Một reconciler có thể gọi cleanup nhiều lần vì:
- Network timeout làm không biết delete đã thành công chưa.
- Job bị hủy giữa cleanup.
- Retry policy.
- Reaper chạy theo chu kỳ.
- Event duplicated.

**Idempotency** mong muốn:
- Resource chưa tồn tại → `ALREADY_GONE`, không coi là lỗi nghiêm trọng.
- Resource đúng owner, còn tồn tại → request delete.
- Resource thuộc owner khác → `REFUSED_OWNER_MISMATCH`, không xóa.
- Resource delete pending → chờ/kiểm trạng thái, không tạo delete đè lên resource khác.
- Provider lỗi tạm → retry với backoff và budget.
- Provider lỗi quyền → alert, không retry vô hạn.
- Resource đã hết TTL nhưng run còn active hợp lệ → xử lý lease policy/fencing trước khi delete.
- Không tạo thêm side effect khi cleanup lặp.

### 25.1. Retry phải có ngân sách

Không dùng vòng lặp vô hạn:
- Số attempts tối đa.
- Exponential backoff + jitter khi phù hợp.
- Deadline cứng.
- Per-provider rate limit.
- Alert sau khi hết budget.
- Không cấp quyền rộng hơn chỉ để cleanup “thành công”.

**Cleanup vô hạn** cũng có thể tạo gánh nặng lên CI/cloud API và gây availability issue.

## 26. Bộ thu hồi độc lập (reconciler) nên hoạt động như thế nào?

Reconciler là một thành phần sống ngoài job/quy trình quét; có thể là scheduled task trong một service/quy trình quản lý tài nguyên.

```mermaid
flowchart TD
    A["Cron / controller độc lập"] --> B["Đọc leases và inventory"]
    B --> C{"Lease hết hạn / run terminal?"}
    C -- "Chưa" --> Z["Giữ nguyên, theo dõi"]
    C -- "Có" --> D{"Owner/UID/env đúng?"}
    D -- "Không" --> Q["Quarantine + alert"]
    D -- "Có" --> E["Stop producers / revoke ephemeral grants"]
    E --> F["Delete theo loại tài nguyên"]
    F --> G{"Provider xác nhận đã xóa?"}
    G -- "Có" --> H["CLEANED / closed lease"]
    G -- "Chưa" --> I["Retry bounded + orphan alert"]
```

### 26.1. Những điều kiện trước khi reaper xóa

1. Lease tồn tại và có owner đáng tin.
2. Resource được tạo trong **approved test environment**.
3. Resource có UID/label khớp manifest.
4. Run không còn active theo nguồn trạng thái đáng tin **hoặc** lease hết hạn theo policy.
5. Không có lease renewal hợp lệ đang xảy ra.
6. Có thể stop producer hoặc fence run cũ.
7. Delete operation thuộc danh sách loại cho phép.
8. Không phải shared/protected resource.
9. Có audit record và deadline.
10. Có cách khôi phục/escalate nếu rơi vào trạng thái bất định.

### 26.2. Orphan detection không phụ thuộc CI artifact

Nếu toàn runner mất, report/file local không tồn tại. Reaper cần state **bền vững**, ví dụ:
- Lease DB riêng.
- Cloud resource tags.
- Kubernetes labels/annotations.
- IaC state store có versioning và access control.
- Event log quản trị.

Không giữ **nguồn duy nhất của inventory** trong workspace sắp bị xóa.

### 26.3. Quarantine khi không chắc owner

Một resource có dấu `test-run` nhưng không có UID/lease hợp lệ có thể là:
- Tài nguyên legacy.
- Resource bị gắn nhãn nhầm.
- Tài nguyên bị tạo ngoài quy trình.
- Resource của một run còn hoạt động.

Không tự xóa. Ghi `ORPHAN_SUSPECTED`, giới hạn access nếu chính sách cho phép, và alert chủ hệ thống.

## 27. TTL và lease khác nhau thế nào?

- **TTL (time to live):** thời hạn sau đó tài nguyên có thể được thu hồi theo policy.
- **Lease:** quyền sử dụng tạm gắn chủ sở hữu và trạng thái, thường có thể renew có điều kiện.
- **Heartbeat:** tín hiệu job còn hoạt động.
- **Deadline:** thời điểm cuối cùng cho một tác vụ/run.
- **Retention:** thời gian giữ artifacts/evidence sau khi hoàn thành, **khác thời gian tồn tại môi trường**.

### 27.1. Một vòng đời lease minh họa

```text
CREATED
  -> ALLOCATING
  -> READY
  -> SCANNING
  -> FINALIZING
  -> CLEANUP_REQUESTED
  -> CLEANED_VERIFIED

Các nhánh lỗi:
  ALLOCATING -> EXPIRED -> REAPER
  SCANNING -> CANCELED -> REAPER
  SCANNING -> TIMEOUT -> REAPER
  FINALIZING -> CLEANUP_FAILED -> RETRY/ESCALATE
```

Nếu job còn active và cần chạy lâu hơn thời hạn ban đầu, **gia hạn lease có giới hạn** bằng tín hiệu đáng tin. Không “auto-renew vĩnh viễn” khi runner không còn tiến triển.

### 27.2. Chênh lệch đồng hồ và race

Nếu CI runner clock sai:
- Có thể đánh dấu lease hết hạn quá sớm hoặc quá muộn.
- Reconciler nên dùng thời gian của hệ thống quản lý lease đáng tin.
- Giới hạn gia hạn và tránh phụ thuộc vào timestamp do client không tin cậy gửi.
- Có fencing khi chuyển state từ ACTIVE sang EXPIRED.
- Không dọn ngay khi một heartbeat chậm mà chưa có grace phù hợp với policy.

## 28. Báo cáo hai kết quả: scan status và cleanup status

Một pipeline cần phản ánh **hai câu hỏi độc lập**:
1. Bảo mật đã được kiểm đầy đủ chưa?
2. Môi trường đã được thu hồi sạch chưa?

| Scan status | Cleanup status | Kết luận |
| --- | --- | --- |
| **COMPLETED_NO_FINDINGS** | CLEANED_VERIFIED | Không thấy findings trong scope; tài nguyên đã thu hồi |
| **COMPLETED_WITH_FINDINGS** | CLEANED_VERIFIED | Triage findings; cleanup xong |
| **SCANNER_ERROR** | CLEANED_VERIFIED | Phải sửa scanner/rerun; không báo security pass |
| **TIMED_OUT** | CLEANED_VERIFIED | Partial/inconclusive; cleanup xong |
| **CANCELED** | CLEANUP_PENDING_REAPER | Không kết luận scan; resource đang chờ thu hồi |
| **COMPLETED_NO_FINDINGS** | CLEANUP_FAILED | Scan có kết quả nhưng **vận hành/pipeline chưa đạt** |
| **SCANNER_ERROR** | CLEANUP_FAILED | Hai vấn đề độc lập cần xử lý |
| **NOT_RUN** | NO_RESOURCES_CREATED | Job bị skip; không có scan, không có gì phải dọn |
| **PARTIAL_WITH_FINDINGS** | CLEANED_VERIFIED | Findings đã thấy cần triage; phần chưa kiểm vẫn là gap |

### 28.1. Không biến “cleanup pass” thành “security pass”

Một pipeline có thể:
- Semgrep/CodeQL không chạy được, nhưng temp files xóa sạch.
- ZAP bị timeout nhưng namespace dọn thành công.
- Docker containers được xóa nhưng báo cáo SARIF bị hỏng.

Không được chuyển thành `0 vulnerabilities` chỉ vì cleanup thành công.

### 28.2. Không để cleanup failure che scanner findings

Ngược lại:
- ZAP tìm được finding nghiêm trọng.
- Cleanup không xóa được queue.
- Nếu pipeline chỉ hiển thị “cleanup failed”, người review có thể bỏ lỡ finding.

Cần **hai status, hai ticket/owner khi phù hợp**; giữ evidence findings đã thu được và xử lý orphan riêng.

## 29. Scan integrity khi bị hủy hoặc quá thời gian

Một report có thể trống vì:
- Semgrep đọc 0 files.
- CodeQL chưa extract đủ source.
- ZAP chưa hoàn tất discovery/authenticated tests.
- Scanner bị hủy trước khi ghi file.
- Report parser nhận JSON/SARIF partial.
- Job upload nhầm artifact cũ.
- Pipeline bắt lỗi rồi tạo `results: []` giả.

### 29.1. Không “điền report rỗng cho đủ schema”

Chống mẫu:

```python
# CHỐNG MẪU: scanner lỗi lại bị biến thành 0 findings.
def read_findings_unreliable(path):
    try:
        import json
        with open(path) as f:
            return json.load(f).get("results", [])
    except Exception:
        return []
```

Cách đúng:
- Thiếu/invalid report → `INVALID_REPORT`.
- Scanner chưa chạy → `NOT_RUN`.
- Scanner partial → `INCOMPLETE`.
- Findings đã quan sát có thể vẫn cần triage.
- Chỉ `COMPLETED_NO_FINDINGS` khi coverage/integrity đủ.
- Cleanup state được ghi riêng và có reaper tracking.

### 29.2. Bảo toàn report khi quét lỗi

Có thể giữ:
- Scanner stdout/stderr đã redaction.
- Exit status và error classification.
- Tool version, rules/config, source/target revision.
- Scan start/end timestamps.
- Summary files scanned/URLs reached.
- Findings thô nếu parser hợp lệ và policy cho phép.
- Mức hoàn tất/timeout/cancel.
- Artifact hash/run ID.

Không lưu raw secrets, customer PII hoặc không giới hạn HAR chỉ vì cần debug.

## 30. Chống cleanup nhầm trên production/shared infrastructure

Một trong những rủi ro cao nhất không phải “không cleanup”, mà là **cleanup sai chỗ**.

### 30.1. Những chống mẫu không được sử dụng

- `rm -rf /workspace/*` trên shared runner.
- Xóa toàn bộ Docker images/volumes của host dùng chung.
- `kubectl delete ns test` khi namespace `test` thuộc nhiều nhóm.
- SQL `DROP DATABASE` khi chỉ được cấp schema.
- Xóa bucket thay vì prefix do run tạo.
- Queue purge toàn broker.
- Xóa tài khoản test chung của nhiều teams.
- Dọn deployment production do biến `ENV` rỗng/default sai.
- Sử dụng credentials admin không giới hạn cho PR đến từ fork.
- “Force delete” mọi resource kẹt finalizer.
- Retry delete liên tục khi chưa biết owner.

Các ví dụ nêu để **nhận diện và tránh**, không phải lệnh đề nghị chạy.

### 30.2. Guardrails bắt buộc

| Guard | Tác dụng |
| --- | --- |
| Environment allowlist | Không hướng cleanup vào production |
| Resource UID + owner lease | Không xóa của job khác |
| Dedicated cloud project/account | Giảm blast radius nếu script lỗi |
| Least-privilege cleanup identity | Giới hạn loại/xscope tài nguyên được xóa |
| Exact resource list | Không dùng wildcard theo prefix chung |
| Protected resource labels | Không xóa shared DB/namespace |
| Conditional deletion/fencing | Giảm race giữa jobs |
| Audit logs | Truy ra ai/xóa gì/khi nào |
| Dry-run/manual gate cho legacy resources | Tránh mất dữ liệu ngoài dự kiến |
| Independent verify | Không tự xác nhận chỉ vì delete request trả 200 |

**Không tin tên resource do untrusted pull request đưa vào** nếu nó có thể khiến cleanup gọi API xóa hạ tầng.

## 31. CI/CD theo tầng: SAST, DAST và cleanup cùng có nghĩa vụ riêng

Một workflow có thể chia:

```mermaid
flowchart TD
    A["PR/build"] --> B["Semgrep / CodeQL + unit tests"]
    B --> C{"Static scan integrity?"}
    C -- "Fail" --> X["SCANNER_ERROR + persist evidence"]
    C -- "Pass" --> D["Provision isolated staging with lease"]
    D --> E["Run safe ZAP/API checks"]
    E --> F["Capture sanitized results"]
    X --> G["Cleanup owned resources if any"]
    F --> G
    G --> H{"Cleanup verified?"}
    H -- "Yes" --> I["Publish scan state + clean"]
    H -- "No" --> J["Alert + reaper / escalate"]
    D -. "Runner chết" .-> K["Independent TTL reconciler"]
    E -. "Timeout/cancel" .-> K
    K --> J
```

### 31.1. Trên pull request

Ưu tiên:
- SAST Semgrep/CodeQL.
- Unit tests cho logic giới hạn/quyền.
- Fake DB/queue/WebSocket.
- Ephemeral containers local nếu cần.
- No destructive active DAST.
- No privileged cloud credentials cho untrusted code.

### 31.2. Trên staging có phê duyệt

Có thể:
- Dùng lease để cấp test namespace/DB schema.
- Chạy ZAP passive và targeted API tests.
- Giới hạn request/concurrency/timeout.
- Dùng test accounts và data giả.
- Đo side effects.
- Cleanup + verify + reaper.
- Chỉ kết luận trong phạm vi đã chạy.

### 31.3. Trong production

Ưu tiên:
- Review source/config.
- Passive observation/telemetry.
- Synthetic tests nhẹ được phê duyệt.
- Không active scan tạo side effects khi chưa có kế hoạch riêng.
- Cleanup không được chạm tài nguyên production ngoài scope **rất rõ và đã phê duyệt**.
- Không dùng production làm nơi tập dượt kịch bản xóa cloud resources.

## 32. Dùng timeout đúng: timeout scan, cleanup và tổng job

Một sai lầm là đặt tổng job timeout = thời gian quét, không còn ngân sách cho cleanup.

Ví dụ **minh họa**:
- Tổng job: 20 phút.
- Scan deadline: 12 phút.
- Thời gian lưu evidence: tối đa 2 phút.
- Cleanup deadline: tối đa 3 phút.
- Dự phòng: 3 phút.

Đây **không phải cấu hình khuyến nghị chung**, chỉ là cách chia thời gian có tính toán. Nếu runner bị kill ở phút 20, cleanup có thể không hoàn tất; external lease TTL vẫn cần.

### 32.1. Vì sao `timeout` không đủ?

- Client timeout chưa dừng server work.
- Gateway timeout chưa hủy DB query.
- Job timeout chưa revoke token.
- Runner timeout có thể khiến cleanup step không chạy.
- API delete timeout không cho biết resource đã xóa hay chưa.
- Một bước cleanup bị kẹt cũng cần deadline.

Phải có **cancellation propagation, cleanup bounded retries và external TTL**.

### 32.2. Đừng tự tăng timeout vô hạn

Nếu scan liên tục timeout:
1. Kiểm đúng scope và rule set.
2. Xem source/extraction/target health.
3. Tối ưu scan/điều chỉnh tài nguyên hợp lý.
4. Thiết kế chia việc nếu được phép.
5. Ghi partial/incomplete, không biến thành pass.
6. Không giảm guardrails tài nguyên chỉ để job xanh.

## 33. Lab Python offline: mô phỏng quyết định có được thu hồi lease

Đoạn mã sau **không gọi mạng, không tạo hay xóa cloud resources**. Nó chỉ kiểm **quy tắc quyết định** trên dữ liệu giả. Số phút/TTL là ví dụ cho lab, không phải chính sách production.

### 33.1. Mô hình evidence của một resource

```python
# training_cleanup_lease.py
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class ResourceLease:
    lease_id: str
    resource_uid: str
    actual_resource_uid: str
    owner_run: str
    requesting_run: str
    environment: str
    isolated: bool
    protected: bool
    expires_at: int
    now: int
    run_active: bool
    fencing_confirmed: bool


ALLOWED_ENV = "isolated-staging"


def cleanup_decision(lease: ResourceLease) -> str:
    # Chỉ mô phỏng gate, KHÔNG thực hiện delete.
    if not lease.lease_id or not lease.resource_uid:
        return "REFUSE_MISSING_IDENTITY"
    if lease.environment != ALLOWED_ENV:
        return "REFUSE_WRONG_ENVIRONMENT"
    if not lease.isolated or lease.protected:
        return "REFUSE_SHARED_OR_PROTECTED"
    if lease.owner_run != lease.requesting_run:
        return "REFUSE_OWNER_MISMATCH"
    if lease.resource_uid != lease.actual_resource_uid:
        return "REFUSE_UID_MISMATCH"
    if lease.run_active and lease.now < lease.expires_at:
        return "KEEP_ACTIVE_LEASE"
    if lease.now < lease.expires_at:
        return "KEEP_NOT_EXPIRED"

    # Lease hết hạn nhưng runner còn active:
    # cần fence runner cũ trước khi delete.
    if lease.run_active and not lease.fencing_confirmed:
        return "REQUIRE_FENCING"

    return "ELIGIBLE_FOR_SAFE_CLEANUP"


def valid_lease(**changes):
    data = {
        "lease_id": "lease-demo",
        "resource_uid": "uid-001",
        "actual_resource_uid": "uid-001",
        "owner_run": "ci-1234",
        "requesting_run": "ci-1234",
        "environment": ALLOWED_ENV,
        "isolated": True,
        "protected": False,
        "expires_at": 100,
        "now": 101,
        "run_active": False,
        "fencing_confirmed": False,
    }
    data.update(changes)
    return ResourceLease(**data)


class CleanupLeaseTests(unittest.TestCase):
    def test_expired_owned_resource_is_eligible(self):
        self.assertEqual(
            cleanup_decision(valid_lease()),
            "ELIGIBLE_FOR_SAFE_CLEANUP",
        )

    def test_never_delete_production(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(environment="production")
            ),
            "REFUSE_WRONG_ENVIRONMENT",
        )

    def test_never_delete_shared_resource(self):
        self.assertEqual(
            cleanup_decision(valid_lease(isolated=False)),
            "REFUSE_SHARED_OR_PROTECTED",
        )

    def test_protected_resource_is_not_deleted(self):
        self.assertEqual(
            cleanup_decision(valid_lease(protected=True)),
            "REFUSE_SHARED_OR_PROTECTED",
        )

    def test_owner_mismatch_is_blocked(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(requesting_run="ci-9999")
            ),
            "REFUSE_OWNER_MISMATCH",
        )

    def test_uid_changed_after_check_is_blocked(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(actual_resource_uid="uid-002")
            ),
            "REFUSE_UID_MISMATCH",
        )

    def test_active_lease_is_kept(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(now=99, run_active=True)
            ),
            "KEEP_ACTIVE_LEASE",
        )

    def test_not_expired_is_kept(self):
        self.assertEqual(
            cleanup_decision(valid_lease(now=99)),
            "KEEP_NOT_EXPIRED",
        )

    def test_expired_active_needs_fencing(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(run_active=True)
            ),
            "REQUIRE_FENCING",
        )

    def test_expired_active_and_fenced_is_eligible(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(
                    run_active=True,
                    fencing_confirmed=True,
                )
            ),
            "ELIGIBLE_FOR_SAFE_CLEANUP",
        )

    def test_missing_lease_id_is_blocked(self):
        self.assertEqual(
            cleanup_decision(valid_lease(lease_id="")),
            "REFUSE_MISSING_IDENTITY",
        )

    def test_missing_resource_uid_is_blocked(self):
        self.assertEqual(
            cleanup_decision(valid_lease(resource_uid="")),
            "REFUSE_MISSING_IDENTITY",
        )


if __name__ == "__main__":
    unittest.main()
```

Nếu người học lưu `training_cleanup_lease.py` trong lab riêng:

```bash
python -m unittest -v training_cleanup_lease
```

**Chưa chạy Python trong bước biên soạn.** Mô hình chỉ quyết định “có đủ điều kiện để bắt đầu cleanup hay không”. Trong hệ thống thực còn cần:
- Atomic lease state transition và fencing.
- Kiểm owner/UID lại **ngay trước delete**.
- Provider API permission và conditional delete.
- Handle resource already gone.
- Bounded retries, audit và alert.
- Verification đã xóa sau một khoảng eventual consistency.
- Concurrency giữa nhiều reapers.
- Grace periods theo loại tài nguyên.
- Không dùng timestamp do untrusted client tự khai.
- Revocation/cleanup cho secret, DB, queue phù hợp loại.

## 34. Lab mô phỏng kết quả scan và cleanup độc lập

Một bài tập thứ hai kiểm cách tổng hợp outcomes **không mất lỗi**:

```python
# training_cleanup_outcomes.py
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class Outcomes:
    scan_started: bool
    scan_completed: bool
    scan_errors: int
    finding_count: int | None
    cleanup_verified: bool
    cleanup_pending_reaper: bool


def classify_outcomes(o: Outcomes) -> tuple[str, str]:
    if not o.scan_started:
        scan = "NOT_RUN"
    elif not o.scan_completed or o.scan_errors:
        scan = "ANALYSIS_INCOMPLETE"
    elif o.finding_count is None or o.finding_count < 0:
        scan = "INVALID_REPORT"
    elif o.finding_count > 0:
        scan = "COMPLETED_WITH_FINDINGS"
    else:
        scan = "COMPLETED_NO_FINDINGS"

    if o.cleanup_verified:
        cleanup = "CLEANED_VERIFIED"
    elif o.cleanup_pending_reaper:
        cleanup = "PENDING_REAPER"
    else:
        cleanup = "CLEANUP_FAILED_OR_UNKNOWN"

    return scan, cleanup


class CleanupOutcomeTests(unittest.TestCase):
    def test_scan_failed_but_cleanup_ok(self):
        o = Outcomes(True, False, 1, None, True, False)
        self.assertEqual(
            classify_outcomes(o),
            ("ANALYSIS_INCOMPLETE", "CLEANED_VERIFIED"),
        )

    def test_scan_passed_but_cleanup_failed(self):
        o = Outcomes(True, True, 0, 0, False, False)
        self.assertEqual(
            classify_outcomes(o),
            ("COMPLETED_NO_FINDINGS", "CLEANUP_FAILED_OR_UNKNOWN"),
        )

    def test_cancel_keeps_reaper_status(self):
        o = Outcomes(True, False, 0, None, False, True)
        self.assertEqual(
            classify_outcomes(o),
            ("ANALYSIS_INCOMPLETE", "PENDING_REAPER"),
        )

    def test_findings_preserved_with_cleanup_failure(self):
        o = Outcomes(True, True, 0, 2, False, True)
        self.assertEqual(
            classify_outcomes(o),
            ("COMPLETED_WITH_FINDINGS", "PENDING_REAPER"),
        )

    def test_not_run_is_not_clean_scan(self):
        o = Outcomes(False, False, 0, None, True, False)
        self.assertEqual(
            classify_outcomes(o)[0],
            "NOT_RUN",
        )


if __name__ == "__main__":
    unittest.main()
```

Trong Python hỗ trợ union syntax `int | None` (Python 3.10+), ví dụ này chỉ xử lý dữ liệu test. Nó **không chứng minh cloud cleanup thật**, nhưng cho thấy **scanner không chạy ≠ không finding** và **cleanup thành công ≠ security pass**.

## 35. Những tình huống thực tế cần phân tích

### Tình huống A — Semgrep rule config lỗi

`semgrep scan` exit nonzero do YAML rule sai, nhưng cleanup temp files thành công.

**Kết luận:** `SCANNER_ERROR + CLEANED_VERIFIED`. Cần sửa rule và quét lại; không ghi 0 findings.

### Tình huống B — CodeQL Java build lỗi giữa extraction

Database partial được tạo, compiler đã tạo cache và process con.

**Kết luận:** Ghi scan incomplete, dọn database/build temps đúng run, đảm bảo compiler daemons dừng; không xóa shared cache ngoài scope.

### Tình huống C — ZAP active scan vượt thời gian

Job timeout trước khi xuất report đầy đủ, app staging còn chạy.

**Kết luận:** Ghi `TIMED_OUT`, dừng phát request, dọn ZAP/credentials/fixture và dùng reaper để xử lý môi trường còn sót; không tăng tải bừa bãi.

### Tình huống D — Runner bị SIGKILL

Bash `trap EXIT` không chạy, một Kubernetes namespace test còn tồn tại.

**Kết luận:** External reconciler dựa lease TTL và owner UID là lớp bắt buộc; cảnh báo nếu xóa không hoàn tất.

### Tình huống E — Cancel workflow vì commit mới

Job cũ và job mới cùng dùng tên `staging-test`.

**Kết luận:** Có rủi ro job cũ xóa môi trường job mới; đổi sang resource per-run và fencing.

### Tình huống F — Cleanup luôn chạy nhưng token bị leak trong HAR

ZAP context/report upload chứa Authorization header dù container đã xóa.

**Kết luận:** Cleanup runtime chưa đủ; scrub report/credential, revoke token và kiểm artifact retention.

### Tình huống G — DB transaction rollback nhưng email đã gửi

DAST gọi API tạo user với email thật; transaction rollback, SMTP đã gửi.

**Kết luận:** Có side effect ngoài DB. Không dùng test đó nếu chưa sandbox SMTP và cleanup recipient; incident/notification policy có thể cần.

### Tình huống H — Namespace delete pending vì finalizer

CI nhận response từ `kubectl delete` rồi đánh dấu cleanup pass.

**Kết luận:** Chưa có verification; trạng thái `DELETE_PENDING`, reconciler/alert, không tự remove finalizer phá hoại.

### Tình huống I — Cleanup script xóa sai folder

Một biến path rỗng làm `rm -rf` trỏ tới thư mục chung.

**Kết luận:** Fail-closed trên empty path, canonical path và per-run ownership; không chạy wildcard delete.

### Tình huống J — Scanner tìm thấy finding nhưng cleanup lỗi

ZAP phát hiện header cấu hình sai; VM test không bị delete.

**Kết luận:** Triage finding **và** mở cleanup incident, giữ hai statuses.

### Tình huống K — Pipeline tạo `results: []` sau scanner crash

Report adapter bắt exception rồi xuất empty JSON.

**Kết luận:** `INVALID_REPORT/SCANNER_ERROR`, không security pass; sửa adapter và preserve logs.

### Tình huống L — Image cloud tiếp tục tính phí

CI dừng và mất state file local; VM có owner label còn chạy.

**Kết luận:** Durable manifest và tag-based reconciler có thể tìm resource; theo dõi cost/orphan metrics.

### Tình huống M — Queue dùng chung bị purge

Job DAST cleanup xóa mọi message của shared broker.

**Kết luận:** Sự cố do cleanup vượt quyền; chỉ dọn job IDs/queue riêng, giới hạn permissions.

### Tình huống N — Reaper xóa resource run còn active

Heartbeat chậm, TTL hết hạn, nhưng worker vẫn dùng resource.

**Kết luận:** Cần grace, fencing và atomic lease transitions; không xóa chỉ từ wall-clock mơ hồ.

### Tình huống O — Resource name được tái sử dụng

Run B tạo resource cùng tên sau khi run A delete; API check của reaper chỉ đọc name.

**Kết luận:** So UID/generation tại delete time, dùng conditional operation.

### Tình huống P — Test user bị giữ sau DAST

ZAP đã thoát, nhưng user test có role admin còn hiệu lực và mật khẩu không đổi.

**Kết luận:** Cleanup cần deactivate/revoke account hoặc short-lived identity theo run; không chỉ xóa container.

### Tình huống Q — Cleanup step nằm sau một lệnh lỗi

GitHub Actions step trước fail và cleanup không có `if: always()`.

**Kết luận:** Job-level cleanup chưa được cấu hình đúng; thêm always/runner teardown **và** TTL ngoài runner.

### Tình huống R — GitLab pipeline bị hủy toàn bộ

`after_script` không chạy hoàn tất do runner bị kill.

**Kết luận:** Phụ thuộc version/runner là giới hạn đã biết; external scheduler vẫn phải dọn lease hết hạn.

### Tình huống S — Jenkins agent mất workspace

`post { always }` cố chạy script nhưng agent đã chết.

**Kết luận:** Finalizer độc lập có state và credentials riêng; workspace script không thể cứu khi agent không tồn tại.

### Tình huống T — Artifact report bị xóa trước upload

Cleanup workspace chạy trước bước giữ SARIF, khiến CI báo thiếu report.

**Kết luận:** Phải lưu sanitized evidence trước local teardown và xác minh upload; nhưng không giữ token/raw logs quá retention policy.

### Tình huống U — Dọn rồi mà port vẫn mở

Container stop thành công nhưng một process con vẫn lắng nghe trên host.

**Kết luận:** Process group lifecycle, network/listener healthcheck và resource verification cần được bổ sung.

### Tình huống V — Retry provisioning tạo hai VMs

Network timeout sau create dẫn tới retry; chỉ VM thứ hai được ghi manifest.

**Kết luận:** Tạo với lease tag ngay từ đầu; idempotency token và reconciler tìm tài nguyên được tạo giữa timeout.

### Tình huống W — “Clean” nhưng secret tồn tại trong logs

Temp file đã xóa, log CI vẫn in token.

**Kết luận:** Cleanup trạng thái file không thể thu hồi log đã phát; rotate/revoke và redaction policy.

### Tình huống X — Cleanup failure bị che bằng `|| true`

Script lỗi nhưng pipeline luôn xanh.

**Kết luận:** Cần cleanup status gate, alert, retry/quarantine; không nuốt lỗi mà không ghi.

## 36. Kế hoạch kiểm thử cleanup trước khi áp dụng thật

Một chương trình kiểm thử nên bắt đầu ở **unit/integration local**, không bắn tải hoặc kill production runner.

| Test | Mô phỏng | Expected |
| --- | --- | --- |
| U1 | Scan success | Cleanup đúng tài nguyên |
| U2 | Scanner exit nonzero | Giữ scan failure, cleanup chạy |
| U3 | Lỗi trước provisioning | Không xóa resources không được tạo |
| U4 | Provisioning partial | Reaper phát hiện resource qua owner labels |
| U5 | SIGTERM có grace | Cleanup thử chạy, deadline có giới hạn |
| U6 | SIGKILL/OOM mô phỏng | Reaper thu hồi sau TTL |
| U7 | Run A và B concurrent | Không xóa resource B |
| U8 | Resource UID đổi | Refuse delete |
| U9 | Target production | Refuse delete |
| U10 | Shared DB/schema | Không drop instance/bucket |
| U11 | Provider delete returns timeout | Retry safely, verify UID |
| U12 | Resource already gone | Idempotent success |
| U13 | Cleanup script lỗi | Cleanup status failed/alert |
| U14 | Scanner report invalid | `INVALID_REPORT`, không `0 findings` |
| U15 | Token expires | Không dùng được ngoài TTL theo policy |
| U16 | Queue job chưa dừng | Chưa đánh dấu cleaned |
| U17 | Cleanup report download lỗi | Giữ incident/coverage gap |
| U18 | Lease chưa hết/run active | Reaper không delete |
| U19 | Lease hết/run fenced | Reaper có thể cleanup |
| U20 | Cùng tên, UID khác | Không delete resource mới |

### 36.1. Test failure injection an toàn

**Không cần tắt production runner thật.** Có thể:
- Mock API delete trả timeout.
- Dùng fake provider trong unit tests.
- Cấp một container/namespace lab cực nhỏ và giả lập process chết.
- Dùng fake clock để vượt TTL tức thời.
- Chạy `CancellationToken` trong integration test.
- Kiểm reconciler trên dữ liệu mẫu.
- Dùng environment allowlist và tài khoản test.
- Không dùng shared infrastructure làm đối tượng failure injection.

### 36.2. Tiêu chí pass không chỉ là “script kết thúc”

Một test cleanup đạt khi:
1. Chỉ đúng resource thuộc run được xóa.
2. Không còn quyền/token test hoạt động ngoài policy.
3. Side effects được dừng hoặc ghi lại và xử lý.
4. Không làm hại resource của run khác/shared.
5. Delete đã **được xác minh**, không chỉ requested.
6. Scan failure được giữ trong report.
7. Cleanup failure có trạng thái/alert nếu xảy ra.
8. TTL/reaper xử lý được tình huống runner không chạy cleanup.
9. Logs/artifacts không chứa secrets.
10. Chạy cleanup hai lần không gây hại.

## 37. Một mẫu runbook cleanup có thể vận hành

```yaml
# Mẫu mô tả chính sách nội bộ, KHÔNG phải cấu hình chạy trực tiếp.
devsecops_cleanup_runbook:
  scope:
    service: "DEVSECOPS_SAST_DAST"
    allowed_environment: "isolated-staging"
    forbidden_environment: "production"
    resource_ownership:
      required:
        - "run_id"
        - "lease_id"
        - "immutable_resource_uid"
        - "environment"
        - "owner_label"

  scan:
    tools:
      - "Semgrep"
      - "CodeQL"
      - "OWASP ZAP"
    request_budget: "record-approved-values"
    timeout: "record-approved-deadline"
    partial_results: "retain-sanitized-evidence"

  cleanup:
    immediate_hook: "try/finally/trap"
    pipeline_finalizer: "always/post/after_script"
    independent_reaper: "external-scheduler"
    verify_actual_deletion: true
    safe_delete:
      shared_resources: forbidden
      wildcard_delete: forbidden
      production: forbidden
      owner_uid_validation: required
    retry_policy:
      attempts: "bounded"
      backoff: "bounded"
      timeout: "bounded"
    secrets:
      short_lived: required
      revoke_if_created: required
      never_log_values: true

  integrity:
    scan_state: "record-actual-tool-state"
    cleanup_state: "record-actual-provider-state"
    report_run_id: "record-actual-run-id"
    findings: "preserve-even-if-cleanup-fails"
    unknown_is_not_success: true

  alerts:
    orphaned_resource: "notify-platform-owner"
    cleanup_failure: "notify-platform-owner"
    wrong_environment: "block-and-escalate"
    secret_not_revoked: "escalate-credential-risk"
    runner_lost: "reconciler-will-handle-expired-lease"

  evidence_retention:
    raw_har: "restricted-or-delete"
    sanitized_sarif_json: "retain-per-approved-policy"
    credentials: "never-in-artifacts"
    audit_events: "retain-per-approved-policy"
```

Mẫu trên **không tự tạo reaper** và không triển khai cloud API. Phải viết service/harness tương ứng, kiểm permissions, test trên lab và có runbook khôi phục.

## 38. Chỉ số giám sát và SLA cleanup

Một hệ thống đáng tin nên có dashboard riêng cho **lifecycle an toàn**:

| Metric | Câu hỏi | Rủi ro nếu thiếu |
| --- | --- | --- |
| Resources allocated per run | Mỗi job tạo bao nhiêu đối tượng? | Không biết orphan |
| Active leases | Run nào còn hợp lệ? | Reaper xóa nhầm hoặc bỏ sót |
| Expired leases | Bao nhiêu lease quá hạn? | Cloud resources sống vô hạn |
| Orphaned resources | Tài nguyên không có chủ sở hữu hợp lệ? | Exposure và chi phí |
| Cleanup success rate | Bao nhiêu run verified clean? | “Green CI” sai |
| Cleanup latency | Từ run terminal đến resource gone? | Không biết TTL effectiveness |
| Cleanup retry count | Provider lỗi/permissions? | Retry storm |
| Reaper backlog | Các lease còn chờ xử lý? | Thu hồi muộn |
| Credential revocation latency | Token còn hiệu lực lâu không? | Credential exposure |
| DB/queue fixture leftovers | Có side effects còn tồn tại? | Data/availability risk |
| Scanner incomplete rate | Có nhiều scan lỗi/cancel? | Không đủ security coverage |
| Secret leaks in artifacts | Có lộ token/log? | Risk không hết bằng cleanup |
| Wrong-owner delete attempts | Guard có bị chạm? | Nguy cơ xóa nhầm |
| Resource cost by run | Chi phí staging test? | Unbounded resource usage |

### 38.1. Xác định SLO theo nguồn lực thực tế

Ví dụ policy **không chuẩn chung**:
- Không có tài nguyên test Internet-exposed sau lease TTL.
- Cleanup các tài nguyên nhỏ được xác minh trong một khoảng ngắn sau run terminal.
- Orphan lớn/credential chưa revoke được alert ngay.
- Reaper có tỷ lệ xử lý và thời gian phục hồi được giám sát.

Mốc cụ thể phải dựa trên kiến trúc, provider latency và rủi ro. **Không tuyên bố zero orphan nếu chỉ thấy CI reports đẹp**.

## 39. Tổng hợp tình huống vận hành sau sự cố cleanup

Khi phát hiện resource không được dọn:
1. **Xác định loại tài nguyên và owner** bằng inventory/labels/cloud audit.
2. Đánh giá có Internet exposure, credential, dữ liệu nhạy cảm, worker/queue side effect không.
3. Ngăn tác động mới trong quyền được phép (ví dụ revoke token/stop producer).
4. Kiểm resource có thuộc run còn active hay không.
5. Có xác minh UID/scope và quyền xóa không?
6. Thu hồi bằng runbook cụ thể; không xóa rộng.
7. Nếu delete chưa hoàn tất, theo dõi provider/queue/finalizers và alert.
8. Bảo toàn sanitized logs và scanner findings.
9. Phân loại nguyên nhân: trap không chạy, timeout, permission, race, thiếu manifest, config drift.
10. Bổ sung unit/integration test cho failure mode đã xảy ra.
11. Review các leases/tài nguyên cùng pattern.
12. Kiểm lại security controls (secrets, egress, network).
13. Ghi thời điểm phát hiện, thời điểm thu hồi, tác động và owner.
14. Sửa CI/reconciler trước khi cấp lại phép test có side effects tương tự.

**Không xóa dữ liệu nhằm che dấu một sự cố**; retention/audit cần đúng policy và các nghĩa vụ áp dụng.

## 40. Bài tập thiết kế pipeline có cleanup chịu lỗi

Giả sử ứng dụng Spring Boot có các thành phần:
- Source Java, build Maven Wrapper.
- CodeQL tạo database sau build; Semgrep quét Java.
- Staging tạm trên Kubernetes.
- Database schema `ci_<run>` riêng.
- Queue và SMTP sandbox.
- ZAP proxy container chạy passive và targeted API tests.
- CI có khả năng job bị cancel khi PR mới đến.

### 40.1. Thiết kế những điều kiện cần có

| Thành phần | Trước scan | Khi scan fail/cancel | Khi xác minh cleanup |
| --- | --- | --- | --- |
| Source checkout/CodeQL DB | Ghi revision, temp path | Dọn job-specific DB/cache | Không còn temp DB thuộc run |
| Semgrep | Rule path, file scope | Giữ scanner errors | Không còn temp secrets; report status đúng |
| ZAP | Context, test token, request budget | Stop scans, giữ sanitized errors | Proxy không còn listener/process |
| Kubernetes test namespace | Tạo per-run, labels/UID | Finalizer + reaper theo lease | Namespace gone, external resources checked |
| DB schema | Tạo riêng, IDs/owner | Cancel producers, cleanup schema | Không còn schema của run |
| Queue/worker | Fake/sandbox, job IDs | Stop retries/jobs per-run | Không pending tasks thuộc run |
| Email/webhook | Sandbox endpoint | Không gửi thật | Kiểm sink theo run |
| Credentials | Short-lived, alias | Revoke hoặc TTL expire | Token hết hiệu lực theo policy |
| CI evidence | Report redaction plan | Capture partial + error status | Artifact đúng run, không có token |
| Reconciler | Lease store độc lập | Quét leases hết hạn | Audit log và status CLEANED |

### 40.2. Câu hỏi tự kiểm

1. Tại sao `if: always()` không thay external reaper?
2. Khi job bị SIGKILL, hook cleanup nào chắc chắn không chạy bên trong tiến trình đó?
3. Vì sao tên namespace cần run ID **và** resource UID?
4. Nếu scanner lỗi nhưng cleanup pass, analysis status là gì?
5. Nếu Semgrep pass nhưng cleanup xóa nhầm volume shared, có thể gọi pipeline thành công không?
6. Vì sao phải giữ findings ngay cả khi teardown thất bại?
7. Khi delete request trả 200, còn phải xác minh gì?
8. Nếu ZAP mất session và báo 0 alerts, cleanup thành công có làm kết quả scan hợp lệ không?
9. Những gì không được lưu vào manifest/log?
10. Vì sao database rollback không xử lý được email/webhook?
11. Nếu reaper thấy lease hết hạn nhưng run có heartbeat hợp lệ, xử lý thế nào?
12. Có thể kiểm resource owner chỉ từ prefix tên không?
13. Vì sao không nên `docker system prune` trên shared runner?
14. Cần triển khai gì khi cleanup token bị runner kill trước khi revoke?
15. Cleanup retry cần giới hạn nào để không thành sự cố tải?
16. Khi pipeline rollback từ image fix sang image cũ, cleanup liên quan security finding như thế nào?

### 40.3. Đáp án định hướng

1. Runner/coordinator có thể chết; hook nội bộ không còn cơ hội thực thi.
2. `trap`/`finally` trong process bị SIGKILL.
3. Tên có thể reused; UID/lease kiểm chủ sở hữu thực.
4. `SCANNER_ERROR` hoặc `ANALYSIS_INCOMPLETE`, cleanup `CLEANED_VERIFIED`.
5. Không; đó là cleanup incident/data risk.
6. Findings vẫn tồn tại dù resource teardown lỗi.
7. Provider báo resource thật sự biến mất và không còn external side effects.
8. Không, đó là authentication coverage gap.
9. Raw tokens/passwords/cookies/PII.
10. Side effects ngoài cùng transaction đã xảy ra.
11. Kiểm lease/heartbeat/fencing, không xóa vội.
12. Không, prefix không chứng minh ownership.
13. Có thể xóa tài nguyên của jobs khác.
14. Short-lived credentials và external revocation linked lease.
15. Attempts, backoff, deadline, rate limit và alert.
16. Resource cleanup riêng; đồng thời rollback có thể **mở lại lỗ hổng** nên security owner phải triage.

## 41. Checklist trước, trong và sau mỗi lượt scan

### Trước khi cấp phát

- [ ] Target/environment/cluster/account nằm trong allowlist, không nhầm production.
- [ ] Có chủ sở hữu và approval cho scan có side effects.
- [ ] Có lease ID, run ID, UID và resource inventory lưu bền vững.
- [ ] Có TTL và external reconciler **độc lập với CI runner**.
- [ ] IAM cleanup không thể xóa shared/protected resources.
- [ ] Các resources được tạo có labels/annotations ngay từ provisioning.
- [ ] DB, queue, storage, SMTP, webhook thực sự được cô lập.
- [ ] Secrets là short-lived và có revoke/expiry path.
- [ ] Có request/time/concurrency budget, stop conditions và cleanup deadline.
- [ ] Có plan redaction/retention cho log, SARIF, JSON, HAR.
- [ ] Có test/rollback cho provisioning partial và idempotency.

### Trong khi quét

- [ ] Semgrep/CodeQL được theo dõi exit, rules, source/extraction coverage.
- [ ] ZAP scope, principal, role/tenant và stage completion được kiểm.
- [ ] Không tiếp tục active DAST khi session lỗi hoặc mất monitoring.
- [ ] Mỗi resource/job tạo mới được ghi vào manifest với UID thực.
- [ ] Không tạo tài nguyên tên chung cho nhiều CI runs.
- [ ] Không retry provisioning vô hạn sau timeout.
- [ ] Có tín hiệu hủy scan và stop producer khi cần.
- [ ] Dùng tài khoản test, data giả, không chạm service ngoài scope.
- [ ] Kết quả và lỗi scan được ghi tách khỏi cleanup state.
- [ ] Không để report rỗng giả che scanner error.

### Khi kết thúc hoặc hủy

- [ ] Hook tiến trình chạy cleanup nếu còn cơ hội.
- [ ] Pipeline `always/post/after_script` được cấu hình đúng **và hiểu giới hạn**.
- [ ] Chặn request/job mới trước khi teardown resource.
- [ ] Dừng proxy ZAP/browser/worker và đánh giá in-flight tasks.
- [ ] Revoke/expire test tokens, không log giá trị.
- [ ] Dọn đúng fixture/schema/namespace/prefix thuộc run, không xóa shared.
- [ ] Lưu sanitized findings và error logs theo retention.
- [ ] Cleanup có deadline và bounded retries.
- [ ] Provider xác nhận resource gone; không chỉ “delete requested”.
- [ ] Nếu runner chết, external reaper tiếp nhận qua lease/TTL.
- [ ] Cleanup thất bại có ticket/alert và owner.
- [ ] Scan thất bại **vẫn được báo thất bại** dù cleanup thành công.
- [ ] Scan thành công nhưng cleanup fail **không được báo môi trường sạch**.

### Sau khi hoàn tất

- [ ] Kiểm không còn namespace/VM/container/process/port của run.
- [ ] Kiểm DB/schema, queue jobs và outbound side effects còn sót.
- [ ] Không còn secret/token/credential test sống quá policy.
- [ ] Artifact đúng run, đúng revision, không chứa token/PII.
- [ ] Cleanup log có run ID, UID, actions, timestamps và verification.
- [ ] Reaper backlog/expired leases được giám sát.
- [ ] Không dùng `0 findings` từ scan partial làm security pass.
- [ ] Có remediation cho cleanup failure và CI race condition.
- [ ] Có regression tests cho các failure modes đã gặp.
- [ ] Không tự mở rộng quyền cleanup để “sửa nhanh” khi thiếu owner.
- [ ] Kế hoạch full scans và tài nguyên test tiếp theo không phụ thuộc vào orphan cũ.

### Ghi nhớ

- **Cleanup phải chạy khi quét thành công và cả khi thất bại**, nhưng `finally`/`trap`/`always()` **không thể bảo đảm** sau SIGKILL hoặc runner crash.
- **Lease + TTL + reconciler độc lập** là cơ chế thu hồi cuối cùng khi hook trong tiến trình/pipeline không chạy.
- **Owner/UID/environment validation trước delete** quan trọng ngang với việc cleanup có chạy hay không; xóa nhầm tài nguyên dùng chung còn nguy hiểm hơn orphan.
- **SAST Semgrep/CodeQL** cần dọn build/temp/database và giữ scan integrity; **DAST ZAP** cần dừng request/worker, xử lý session và side effects.
- **Scan outcome và cleanup outcome là hai trục độc lập**: scanner lỗi + cleanup pass vẫn là analysis incomplete; scanner pass + cleanup fail vẫn có incident vận hành.
- **Cleanup không chỉ xóa container**: token, queue, database, object storage, logs/artifacts và external integrations có vòng đời riêng.
- **Không dùng cleanup phá hoại để thử tính đúng**. Hãy xác minh bằng unit/fake-provider/integration tests nhỏ trên tài nguyên lab được sở hữu.
- **Một pipeline tốt để lại kết quả có thể kiểm chứng, không để lại tài nguyên ngoài kiểm soát.**
