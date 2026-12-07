# Xử lý scanner treo, giới hạn tài nguyên và báo cáo bị thiếu

## 1. Một pipeline “đỏ” hoặc “xanh” có thể che giấu trạng thái scanner thật

Một nhóm DevSecOps triển khai ba kiểm tra trên monorepo Orders: **Semgrep** phân tích nhanh các rule SAST, **CodeQL** tạo database và truy vấn đường dữ liệu, **OWASP ZAP** kiểm thử API staging. Job chạy trong CI, nhưng thỉnh thoảng:

- Semgrep xử lý một tệp rất lớn, không tiến triển trong nhiều phút rồi bỏ qua file sau một số rule timeout.
- CodeQL dùng hết RAM trên runner, bị hệ điều hành/container kết thúc, không sinh SARIF.
- ZAP đã crawl API, nhưng session hết hạn, active scan tiếp tục nhận `401` và hàng đợi passive scan còn nhiều thông điệp lúc pipeline bị timeout.
- GitHub Actions có job bị hủy, bước upload report không chạy; dashboard vẫn hiển thị báo cáo từ commit cũ.
- Một đội sửa bằng cách thêm `|| true`, bỏ qua error và phát hành vì “0 High alerts”.

**Tối ưu vận hành scanner** không phải “bất kỳ giá nào cũng làm job xanh”, mà là giữ sự thật về **tình trạng chạy**, **độ bao phủ** và **kết quả bảo mật**, trong giới hạn thời gian/tài nguyên được phê duyệt.

Bài thuộc chương **Tối ưu vận hành** của module **DEVSECOPS_SAST_DAST**, có mục tiêu phân biệt SAST/DAST, đọc và xác minh findings, tích hợp **Semgrep, CodeQL, OWASP ZAP** trong CI/CD. Chủ đề cụ thể là **xử lý scanner treo, giới hạn tài nguyên và báo cáo bị thiếu**. Burp Suite DAST có thể xuất hiện như tình huống bổ trợ, nhưng ba công cụ trên là ví dụ vận hành chính.

> **Phạm vi an toàn:** Các lệnh chỉ minh họa trên dự án lab hoặc môi trường được sở hữu/cho phép. Không chạy active scan trực tiếp production; không nới quyền CI, không vô hiệu hóa TLS, egress limit hay WAF để làm scan đi tiếp. Không dùng tài khoản/token thật trong logs hay report công khai. Đối chiếu `--help` với phiên bản tool đã pin trước khi áp dụng.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **slow scan**, **stalled scan**, **deadlock**, **OOM kill**, **network wait**, **queue backlog**, **hard timeout** và **reporting failure**.
2. Thiết kế **ngân sách thời gian nhiều tầng**: timeout scanner, stage, job, backend/queue và export.
3. Điều tra CPU, RSS/memory, disk, I/O, threads, network, target health bằng bằng chứng phù hợp và không tăng quyền quá mức.
4. Chẩn đoán các tùy chọn giới hạn **`--timeout`/`--jobs`/`--max-memory` của Semgrep** đúng theo ngữ nghĩa.
5. Chẩn đoán **CodeQL database creation** khác **query evaluation**; chọn RAM/threads/query timeout và nhận diện database/query chưa hoàn tất.
6. Chẩn đoán **ZAP Automation Framework**: thời lượng plan, active scan, passive scan queue, auth/session, job exit status và scope.
7. Lưu được logs/evidence theo quy trình hủy an toàn, hiểu vì sao hard kill có thể làm mất report.
8. Xác minh output SARIF/JSON/HTML/XML đúng cấu trúc, đúng commit, đúng scanner và coverage; không coi file 0 byte hoặc stale report là pass.
9. Thiết kế CI/CD **fail-closed** với collector/reporting stage riêng, artifact ACL và retry có giới hạn.
10. Lập runbook, KPI vận hành, case study, bài tập thực hành và regression để ngăn tái diễn.

## 2. Scanner chạy xong và security gate đạt là hai câu hỏi khác nhau

Một hệ thống quét đáng tin cần ít nhất bốn trục:

| Trục | Câu hỏi | Bằng chứng |
|---|---|---|
| **Execution health** | Tool khởi tạo, chạy và kết thúc hợp lệ không? | Exit status, timestamps, heartbeat, error logs. |
| **Scope/coverage** | Các file, database, URL, role và trạng thái cần quét có được xử lý không? | Expected inventory và observed evidence. |
| **Artifact/report integrity** | Report có tồn tại, hợp lệ, đúng run và publish được không? | JSON/SARIF schema, file hash/size, run ID, upload receipt. |
| **Security findings** | Có issue cần triage hoặc policy blocker không? | Rules, alerts, severity, exceptions, verification. |

Một `0 findings` có thể xảy ra khi:

- Quy tắc không được load.
- Scanner chỉ quét 10/1.000 file.
- CodeQL database rỗng.
- ZAP request bị `401`.
- Report mới thất bại, dashboard hiện report cũ.
- Công cụ hoạt động đúng và thực sự không phát hiện issue trong phạm vi đã kiểm.

**Không thể phân biệt các trường hợp trên bằng con số “0”.**

### 2.1. Nguyên tắc viết trạng thái

```text
EXECUTION: COMPLETED | FAILED | TIMEOUT | CANCELED | UNKNOWN
COVERAGE: COMPLETE_WITHIN_SCOPE | PARTIAL | NOT_EVALUATED
REPORT: VALID | MISSING | EMPTY | MALFORMED | STALE | NOT_UPLOADED
FINDINGS: VERIFIED_BLOCKER | TRIAGE_REQUIRED | NO_BLOCKER_FOUND | NOT_EVALUATED
DECISION: PASS_WITHIN_SCOPE | BLOCK | REVIEW_REQUIRED
```

Đây là **schema nội bộ minh họa**, không phải enum chính thức của Semgrep, CodeQL hay ZAP.

## 3. Đọc đúng triệu chứng trước khi bấm “retry”

| Triệu chứng | Giả thuyết chính | Bước thu thập đầu tiên |
|---|---|---|
| CPU ~100%, log có progress | Rule/query nặng, vẫn xử lý. | Tách stage, thời gian từng rule/query, CPU quota. |
| CPU gần 0, I/O/network chờ | Registry/DB/API/CE/worker queue/network. | Timeout sockets, DNS/TLS, dependency/server logs. |
| RSS tăng đến giới hạn rồi process biến mất | OOM kill hoặc runtime memory error. | Container termination reason, cgroup counters, kernel logs được cấp quyền. |
| Disk trống gần 0 | Database/cache/log/artifacts cạn dung lượng. | `df -h`, quota, inode, size thư mục run. |
| Nhiều process cùng core, mọi job chậm | Oversubscription/thrashing. | Concurrency, CPU throttling, load, memory pressure. |
| ZAP active scan vẫn chạy nhưng chỉ 401/302 | Session/auth mất, queue vẫn có request. | `/me` authenticated probe, HTTP history, token TTL. |
| Scanner exit 0 nhưng không có report | Output path sai, reporting step skipped, format lỗi. | Log export, file existence/size/schema. |
| HTML/SARIF hiện báo cáo hôm qua | Artifact cache/dashboard stale. | Commit SHA/run ID, file timestamp/hash/category. |
| Job bị cancel vì hard timeout | CI controller kill process. | Job timeout, last heartbeat, skipped cleanup steps. |
| Scan phase thành công, upload 403 | IAM/permission hoặc backend report service. | Upload response, token scope, destination ACL. |

**Không chạy lại toàn bộ scan ngay** nếu chưa biết là resource starvation, backend outage hay code/rules bất thường. Retry có thể lặp lại lỗi và tăng tải.

## 4. Cây chẩn đoán tổng hợp

```mermaid
flowchart TD
    A["Scanner chưa có kết quả đúng hạn"] --> B{"Process còn chạy?"}
    B -- "Không" --> C["Exit code, OOM/kill/timeout/cancel"]
    B -- "Có" --> D{"Có progress + đúng target?"}
    D -- "Không" --> E["Check CPU/RSS/disk/threads/network/queue"]
    D -- "Có" --> F["Compare stage budget, coverage, latency"]
    C --> G{"Có báo cáo mới hợp lệ?"}
    E --> H["Xác định waiting vs busy vs deadlock"]
    F --> I["Giảm work có kiểm soát hoặc thêm resource"]
    H --> I
    I --> G
    G -- "Không" --> J["REPORT_MISSING/INVALID/STALE"]
    G -- "Có" --> K{"Đúng revision + đủ coverage?"}
    K -- "Không" --> L["PARTIAL/NOT_COVERED"]
    K -- "Có" --> M["Triage findings + policy"]
    J --> N["BLOCK/REVIEW, giữ evidence"]
    L --> N
    M --> O["PASS hoặc BLOCK theo findings"]
```

Quan trọng: **“scanner treo” là triệu chứng, không phải nguyên nhân gốc**. Trước khi chỉnh timeout, cần biết đang stuck trong download dependencies, parser, DB finalize, query, crawling, xác thực hay upload.

## 5. Định nghĩa các kiểu chậm để khỏi sửa nhầm

- **Slow but progressing:** số files xử lý, query stages, HTTP requests hoặc queue giảm đều.
- **Starved:** tiến trình muốn chạy nhưng bị CPU quota, RAM pressure, disk I/O hoặc network bandwidth giới hạn.
- **Waiting:** tiến trình đợi một external dependency (registry, DB, API, browser, IdP).
- **Deadlock/livelock:** nhiều goroutine/threads/process không tạo tiến triển; chỉ kết luận sau khi có thread dump/diagnostics tương ứng.
- **Infinite retry:** liên tục lặp cùng request lỗi, đôi khi có log, nhưng không cải thiện trạng thái.
- **Stalled reporting:** scan đã xong, exporter/uploader bị kẹt.
- **Orphaned job:** CI controller đã cancel nhưng child process/container còn chạy.
- **Partial completion:** một phần file/rule/route xong trước khi hết ngân sách.

### 5.1. Định nghĩa progress theo công cụ

| Công cụ | Tín hiệu tốt | Tín hiệu giả |
|---|---|---|
| Semgrep | Đã bắt đầu/xong target/rule batches, số file, thời gian. | Chỉ in heartbeat từ wrapper trong khi parser im lặng. |
| CodeQL | Build/extraction steps hoặc query stages/counters tiến triển. | Database directory lớn dần do cache, nhưng extraction không thấy source. |
| ZAP | Spider discovery, active scanner progress, passive queue giảm, valid authenticated requests. | HTTP 401 tăng nhanh được tính là scan coverage. |
| CI reporter | Upload acknowledged với artifact ID/size đúng. | Lệnh `echo "report ready"` không có file. |

## 6. Run ID và mốc thời gian: nền tảng của mọi cuộc điều tra

Ghi:

```yaml
# Run manifest minh họa, không phải cấu hình scanner chính thức.
scan_run:
  run_id: "DEVSECOPS-OPT-007"
  repository: "example/orders"
  revision: "<full-commit-sha>"
  environment: "isolated-ci-or-authorized-staging"
  scanner: "semgrep|codeql|zap"
  scanner_version: "<pinned>"
  policy_version: "<rule-pack-or-plan-digest>"
  input_scope_hash: "<sha256-of-approved-inventory>"
  started_at_utc: "<timestamp>"
  last_progress_at_utc: "<timestamp>"
  phase: "scanning"
  process_exit_code: "UNKNOWN"
  expected_artifacts: ["<scanner-output>", "<health-summary>"]
  status: "RUNNING"
```

Một `jobId` CI, code commit và artifact name độc nhất giúp ngăn lấy kết quả cũ/khác branch. **Không coi mốc sửa file hoặc ngày upload là bằng chứng duy nhất của source revision**, vì cache/mirror có thể giữ thời gian khác.

## 7. Ngân sách thời gian phải có nhiều tầng

Một lựa chọn có cấu trúc:

```text
CI job maximum (ví dụ 40 phút)
  checkout + setup             3 phút
  dependency restore           4 phút
  scanner preflight            2 phút
  scanner create/scan/query   20 phút
  report validation/upload     4 phút
  safe cleanup/diagnostics     3 phút
  buffer                        4 phút
```

Các thời lượng là **ví dụ bài tập**, không phải khuyến cáo mặc định cho mọi repo. Nhóm phải đo baseline P50/P95 và tính theo quy mô, rule pack, network và runner.

### 7.1. Bốn loại timeout không thay thế nhau

| Loại | Thao tác | Cần nhớ |
|---|---|---|
| Per-operation/rule | Giới hạn một rule, query layer hoặc HTTP request. | Có thể timeout một phần mà job tiếp tục. |
| Scanner phase | Giới hạn extraction/crawl/active scan/report. | Cần xử lý incomplete state. |
| Wrapper/stage | Hủy có quản lý để giữ logs và báo cáo lỗi. | Phải chừa budget cleanup. |
| CI hard job | CI runner/controller chấm dứt mọi thứ. | **Không bảo đảm** cleanup/upload artifact chạy khi bị kill. |

**Tránh đặt timeout của scanner lớn hơn hard job timeout.** Khi job bị controller giết trước khi scanner xuất report, thiếu report là điều dễ đoán.

### 7.2. Timeout chỉ an toàn khi xử lý trạng thái

Nếu một rule Semgrep timeout, một query CodeQL timeout hoặc ZAP active scan hết giới hạn, đó là **coverage/analysis completeness issue** cần được ghi, không phải “tất cả phép kiểm đã PASS”.

## 8. Ước tính chi phí CPU/RAM và concurrency

Không thể chỉ tăng `--jobs` hoặc `--threads` mãi.

Ví dụ một runner có giới hạn 4 vCPU / 8 GiB RAM:

- Semgrep dùng 4 workers, mỗi worker có thể giữ AST/dataflow data.
- CodeQL cần 4 threads và memory map/cache.
- ZAP chạy Java heap + browser trong cùng pod.
- Build Maven/Gradle có daemon/test processes.

Nếu chạy đồng thời cả ba trong một pod **8 GiB**, peak có thể vượt limit, dẫn tới OOM/cgroup kill. Cách tính sơ bộ:

\[
M_{\mathrm{peak}} \approx M_{\mathrm{runtime}} + M_{\mathrm{scanner}} +
M_{\mathrm{build}} + M_{\mathrm{browser}} + M_{\mathrm{cache}} + M_{\mathrm{overhead}}
\]

Không cộng các maxima nếu các pha **không chạy đồng thời**, nhưng cần đo peak thực. Cho **headroom** cho OS, filesystem cache, Java heap/non-heap, sidecars và concurrency.

### 8.1. Không đồng nhất `--ram` với container memory limit

Các CLI flags thường là **soft budget** hoặc budget cho một thành phần, không nhất thiết khóa tổng RSS. `--ram=4096` không đảm bảo container 4 GiB sẽ an toàn nếu còn JDK/compiler/add-on/browser.

## 9. Chuẩn bị môi trường cô lập để thu thập chứng cứ

Trong một **Linux lab runner** được phép, có thể dùng:

```bash
# Lệnh chẩn đoán trạng thái, không thay đổi application.
date -u
uname -a
nproc
free -m
df -h
df -i
ps -eo pid,ppid,stat,etime,%cpu,%mem,rss,args --sort=-rss | head -n 25
```

Lệnh chỉ là ví dụ cho Linux image có các công cụ này; trên Windows PowerShell/macOS cần lệnh tương đương. **Không dump environment variables** vì có thể chứa secrets.

### 9.1. Với container/cgroups

Khi có quyền, xem Kubernetes Pod status `OOMKilled`, container exit reason, limits/requests, CPU throttling, memory working set và cgroup memory events. Không cần cấp cluster-admin chỉ để lấy log; dùng read-only role trên namespace/run đã được phép.

### 9.2. Dữ liệu không nên thu thập tùy tiện

- Heap dump chứa toàn bộ source, credentials/token.
- Core dump, Java thread dump có thể chứa tên class, stack hoặc request data.
- ZAP HTTP History có cookies, auth headers và PII.
- Scanner verbose logs có registry URLs, internal paths, source snippets.

Bật các artifact này **chỉ khi cần**, có ACL/retention, mã hóa và redaction trước khi chia sẻ.

## 10. Bốn tầng resource phải đọc riêng

| Tầng | Có thể chặn scanner | Điều cần quan sát |
|---|---|---|
| **Runner host/VM** | CPU contention, disk full, noisy neighbor. | Host utilization, job concurrency. |
| **Container/cgroup** | Memory hard limit, CPU quota, ephemeral storage. | OOM events, throttling, restarts. |
| **Runtime/VM** | Java heap/GC, OCaml/Go runtime, Node/browser memory. | GC logs/heap only when necessary. |
| **Tool application** | Query cache, rule complexity, extractor, scan policy. | Per-phase timings, skipped files, warnings. |

Một container bị `OOMKilled` không tự chỉ ra query nào gây lỗi; cần xem **thời điểm** và kết hợp phase/timings. Một scanner “ăn 100% CPU” có thể vẫn tiến triển hợp lệ; hãy phân biệt với CPU throttling.

## 11. Disk, inode và artifacts cũng là tài nguyên

CodeQL database, pack cache, temporary BQRS, SARIF, ZAP session file và HTTP History có thể chiếm nhiều dung lượng. Đối với file system đầy:

- `df -h` cho bytes, `df -i` cho inodes.
- Các mount CI có thể có quota khác nhau; đừng suy từ tổng disk host.
- Report exporter có thể thất bại khi ghi file, dù scan trước đó đã chạy.
- Cần biết thư mục output có nằm trong workspace bị `clean` xóa không.
- Container ephemeral storage có thể khác volume mount.
- Log quá lớn khiến job bị limit hoặc artifact upload thất bại.
- Artifact names trùng làm overwrite hoặc kết quả mới không được lưu.
- Multi-language CodeQL database cần dung lượng riêng cho từng language.

**Đừng xóa thư mục của job khác để giải phóng disk**. Chỉ cleanup trong workspace/path được gắn với run này và đã xác minh; không dùng lệnh xóa đệ quy trên biến path chưa kiểm tra.

## 12. Phân tích network waits và dependencies

Tình huống:

- Semgrep chờ tải rules từ registry.
- CodeQL chờ tải packs hoặc Maven/Gradle dependencies.
- ZAP chờ ứng dụng staging trả response hoặc đăng nhập qua IdP.
- CI chờ gửi SARIF tới report API.
- Proxy/TLS/CA không hợp lệ, DNS timeout.

### 12.1. Checklist mạng

1. Tool log cho biết endpoint/phase nào đang đợi?
2. DNS phân giải và TLS chain có đúng?
3. Proxy/NO_PROXY cấu hình cho **đúng môi trường**?
4. Network egress đã được phê duyệt theo domain/port chưa?
5. Registry/service có outage/rate limit?
6. Retry count và backoff có bị vô hạn?
7. Có thể cache/pin rule/query packs để giảm mạng không?
8. HTTP 401/403 là lỗi quyền, không giải quyết bằng retry vô hạn.
9. Sự cố target staging có khiến active scan tạo tải lớn hơn?
10. Có mốc deadline và phương án kết thúc `INCONCLUSIVE` không?

Không tắt TLS verification, đổi sang HTTP hoặc dùng token admin chỉ để scanner chạy nhanh.

## 13. Semgrep: phân biệt scan thời gian dài với rule timeout

Semgrep hỗ trợ các tham số trong CLI Reference:

- `--timeout`: **thời gian tối đa cho một rule trên một file**, tính bằng giây, không phải tổng wall-clock scan.
- `--timeout-threshold`: số rule timeout trên một file trước khi Semgrep bỏ qua file đó; điều này tạo **coverage gap**.
- `--max-memory`: ngân sách bộ nhớ cho một số pha như interfile preprocessing hoặc xử lý rule trên file, tính MiB, **không** bảo đảm RSS của toàn CI nhỏ hơn giá trị đó.
- `--jobs`: mức song song; lớn hơn không luôn nhanh hơn và có thể làm tăng áp lực CPU/RAM.
- `--max-target-bytes`: file lớn hơn ngưỡng bị bỏ, có thể giảm chi phí nhưng cũng **bỏ lỡ source cần scan**.
- `--interfile-timeout`: giới hạn riêng cho interfile analysis; kiểm tra edition và engine đang sử dụng.

Nguồn: [Semgrep CLI reference](https://semgrep.dev/docs/cli-reference).

### 13.1. Ví dụ một job Semgrep kiểm soát resource

```bash
# Ví dụ Linux lab; file .semgrep/rules.yml phải có thật và đã review.
# Tạo thư mục output riêng; không dùng path của run khác.
mkdir -p artifacts

semgrep scan \
  --config .semgrep/rules.yml \
  --jobs 2 \
  --timeout 10 \
  --timeout-threshold 3 \
  --max-memory 3072 \
  --sarif-output artifacts/semgrep.sarif \
  .
```

**Không copy cấu hình như tiêu chuẩn cố định**. `3072` là MiB budget của scanner option, `10` là giây/rule/file, không phải timeout 10 giây cho toàn scan. Cần đo P95, kiểm tra skipped files/rules và version/engine. Dùng `semgrep scan --help` của phiên bản đang cài.

### 13.2. Semgrep `scan` khác `ci`

Theo docs, `semgrep scan` mặc định **không nhất thiết exit nonzero chỉ vì có findings**, trong khi `semgrep ci` làm việc với policies/CI scan context và có exit semantics khác. `--error` trên `semgrep scan` có thể fail theo findings; cần tách **scanner runtime errors** với **finding policy**.

Không đổi `semgrep ci` thành `semgrep scan` để làm job xanh nếu policy cần diff-aware scan, org ruleset, license/engine hoặc uploads; hãy xác minh sự khác nhau của lệnh phù hợp tổ chức.

## 14. Semgrep: những nguyên nhân phổ biến của scan “treo”

| Triệu chứng | Khả năng | Cách cô lập an toàn |
|---|---|---|
| Một file rất lớn xử lý lâu | File size/AST/dataflow complexity. | Xem target list/timings, test đúng file lab. |
| Nhiều rule timeout trên file | Rule pattern/taint phức tạp. | Xác định rule IDs, test corpus, tune rule. |
| RAM tăng đột ngột | Concurrency/interfile memory. | Giảm `--jobs`, quan sát RSS và scan durations. |
| Không tìm được config | Registry/network/permission. | Pin local rule pack đã review. |
| “Scan complete”, ít file | Ignore rules, max target bytes. | So expected file manifest với scanned files. |
| Một subproject scan chậm | Targeting, monorepo structure. | Xác định scope, chia jobs theo service. |
| Output SARIF không xuất hiện | Process kill, output path hoặc serialization lỗi. | Check exit, directory, file size/schema. |
| Findings giảm về 0 sau ignore change | Coverage bị thu hẹp. | Diff policy/ignore files, baseline controls. |

### 14.1. Không chữa thời gian dài bằng ignore quá rộng

Nếu `src/payment/**` đang làm scan chậm, loại nó khỏi `.semgrepignore` có thể giúp CI nhanh nhưng làm **giảm coverage security-critical code**. Cần điều tra root cause và đặt exception có owner, TTL, test thay thế nếu không thể scan trong PR budget.

## 15. Semgrep target inventory và skip reason

Một run có kết quả:

```text
Expected primary source files: 800
Observed by Semgrep scanning stage: 710
Skipped because target too large: 20
Skipped because file/rule timeouts: 15
Excluded by policy/ignore and other reasons: 55
Detected High alerts: 0
```

Tỷ lệ coverage giản lược, **nếu tập file không trùng lặp và việc đếm được chứng minh**, là:

\[
Coverage_{\text{file}} = 710/800 = 88.75\%.
\]

**Không có High alerts** chưa nói gì về 90 file thiếu. Đặc biệt kiểm tra file quan trọng như auth middleware, payment handler, RBAC validators, serializers và API gateways. Nếu 1 file critical bị bỏ, dù file coverage gần 100% cũng có thể không đạt gate.

### 15.1. Tối ưu scan bằng cách nào?

- Giảm file trùng, generated code/vendor code theo **policy đã phê duyệt**.
- Pin rules và chỉ chạy rules hợp lý với language.
- Tách PR fast scan và main/nightly full scan, **công bố phạm vi khác nhau**.
- Tối ưu rule không cần lookahead/taint phức tạp nếu viết đơn giản hơn vẫn chính xác.
- Đo hiệu quả khi đổi số workers, không đo một lần.
- Không tắt warnings/timeouts để báo “full coverage”.

## 16. CodeQL: tách database creation khỏi query execution

CodeQL có các bước:

```mermaid
flowchart LR
    A["Checkout + toolchain"] --> B["Build/extractor"]
    B --> C[("CodeQL database")]
    C --> D["Pack resolution / query compile"]
    D --> E["Query evaluation"]
    E --> F["SARIF interpretation/export"]
    F --> G["Upload/report"]
```

**Một step chậm ở B** không sửa được bằng cách giảm query timeout ở E. **Một database chưa hoàn tất** không sửa được bằng tăng `--threads` cho query. Một CLI finish nhưng SARIF thiếu có thể là lỗi F/G, không phải lỗi B.

### 16.1. Điều cần chẩn đoán theo phase

| Phase | Tín hiệu | Hướng kiểm tra |
|---|---|---|
| Checkout/SDK | Download, build tool version, source path. | Network, auth registry, disk, JDK/toolchain. |
| Build/extract | Compiler invocations, tasks, code files observed. | Cache, remote/container tracing, source root. |
| DB finalize | DB size, import logs. | Disk, I/O, RAM, source extraction errors. |
| Query pack | Pack resolve/download/version. | Pack source/license/network. |
| Query evaluation | Query names, cache, evaluator progress. | Threads/RAM, expensive rules, per-query timeout. |
| SARIF/report | File output, version/schema/category. | Path, permissions, export errors/upload IAM. |

## 17. CodeQL: hiểu đúng `--ram`, `--threads` và `--timeout`

Theo CodeQL CLI manual:

- `database analyze --threads=<num>`: số threads chạy queries; mặc định thường 1, `0` dùng một thread cho mỗi core khả dụng. Oversubscription có thể làm RAM/GC/I/O căng.
- `--ram=<MB>`: ngân sách bộ nhớ **best effort** của query evaluator. Memory maps và những process khác vẫn có thể làm tổng RSS/cgroup vượt giới hạn.
- `database analyze --timeout=<seconds>`: timeout cho **các phần tính toán riêng trong query evaluator**, **không phải wall-clock deadline của toàn bộ scan/job**.
- `--max-disk-cache=<MB>`: ngân sách cache trung gian trên disk; đổi cache ảnh hưởng I/O và dung lượng.
- `--logdir=<dir>` và `--verbosity`: hỗ trợ điều tra theo version, cần bảo vệ logs.

Nguồn: [CodeQL CLI — database analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze).

### 17.1. Ví dụ có giới hạn hợp lý theo lab

```bash
# CodeQL database được tạo/hoàn tất trước đó; output dir phải tồn tại.
mkdir -p artifacts/codeql

codeql database analyze ./codeql-dbs/java \
  codeql/java-queries \
  --format=sarif-latest \
  --output=artifacts/codeql/java.sarif \
  --threads=2 \
  --ram=4096 \
  --timeout=120 \
  --sarif-category=java
```

Lệnh mang tính **minh họa**; pack `codeql/java-queries` phải tồn tại và CLI license/entitlement phải hợp lệ. `120` giây **không** giới hạn toàn job 2 phút. Dùng CI job timeout riêng để kiểm soát tổng thời gian.

## 18. CodeQL: khi database create treo hoặc thiếu dữ liệu

Các nguyên nhân thường gặp:

- Gradle/Maven dependency restore không xong.
- Compiler chạy ngoài CodeQL tracing (remote build/Docker).
- Source root sai, thiếu module, Kotlin bị bỏ trong Java `none`.
- Build cache làm compiler không chạy.
- Disk hết khi tạo/finalize database.
- Generated code chưa xuất hiện hoặc build target không chạy.
- Toolchain/CodeQL version không tương thích.
- Multiple databases chia sẻ một temp folder/path sai.
- CI bị hủy giữa extraction và finalization.

### 18.1. Điều không nên làm

- Không dùng “DB directory có tồn tại” để kết luận trích xuất xong.
- Không gọi database rỗng là “no vulnerabilities”.
- Không tắt hết compiled language extraction chỉ để scan qua.
- Không dùng output của commit trước thay cho database hiện tại.
- Không dùng `--skip-empty` hay error suppression để che thiếu code.

### 18.2. Retest đúng

Tạo DB **mới tại đường dẫn chưa tồn tại**, trên checkout/runner sạch, chạy đúng build dưới tracing và xác minh module/source coverage; sau đó mới chạy query. Database/queries rất có thể chứa source nhạy cảm; lưu như restricted artifacts.

## 19. CodeQL: query chạy lâu vì đâu?

Có thể do:

- Dataflow toàn repo lớn, nhiều method boundaries.
- Một query/custom model có số paths rất lớn.
- Query pack version thay đổi hoặc pack không được pin.
- Database chứa nhiều generated/vendor code không cần thiết.
- Query cache không đủ disk, I/O bottleneck.
- RAM quá thấp làm bộ nhớ bị swap; RSS cao làm container OOM.
- Dùng quá nhiều threads trên cgroup CPU thấp.
- Query evaluator đang compile/download packs chứ chưa chạy queries.
- Một query bị timeout một phần nhưng pipeline vẫn cố diễn giải results.

### 19.1. Debug có kiểm soát

1. Ghi query pack/version, DB metadata/commit.
2. Bật `--verbosity=progress++` trong lab khi cần.
3. Quan sát query nào chiếm wall time/CPU/RAM.
4. So lại với baseline và một pack tối thiểu **không dùng để chứng nhận release**.
5. Tăng RAM/cache chỉ khi có dung lượng thật và policy cho phép.
6. Giảm threads nếu CPU quota/memory pressure.
7. Chia analysis theo language/service nếu không mất coverage quan trọng.
8. Xác minh SARIF được sinh đầy đủ và không có query errors.
9. Chạy regression corpora sau mọi thay đổi rule/config.
10. Không thay query suite nhỏ bằng suite đầy đủ mà vẫn báo “full security scan”.

## 20. CodeQL nhiều languages: báo cáo có thể bị ghi đè

Một repository có Java/Kotlin và JS/TS. Nếu upload hai SARIF cho cùng commit **không dùng category phân biệt**, hệ thống code scanning có thể coi chúng là cùng analysis và **ghi đè/supersede** kết quả khác.

Tài liệu GitHub nhắc dùng `--sarif-category` khi có nhiều CodeQL database trên cùng codebase/revision:

```bash
# Ví dụ chỉ minh họa tùy chọn category; cần pack/DB tương ứng.
codeql database analyze ./db/java codeql/java-queries \
  --format=sarif-latest \
  --output=artifacts/codeql/java.sarif \
  --sarif-category=java

codeql database analyze ./db/js codeql/javascript-queries \
  --format=sarif-latest \
  --output=artifacts/codeql/javascript.sarif \
  --sarif-category=javascript
```

**Không kết luận thiếu báo cáo chỉ vì dashboard không hiện trong một tab.** Phải tách: local output, upload response, platform deduplication/category, commit SHA và quyền xem.

Nguồn: [CodeQL analysis and SARIF category](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/analyze-code).

## 21. ZAP: phân biệt crawl chậm, active scan chậm và passive queue

ZAP là DAST nên phần lớn thời gian có thể nằm **ở ứng dụng và mạng**, không chỉ scanner CPU:

- Traditional/Client Spider khám phá nhiều pages/JS states.
- Browser worker tải asset rất chậm.
- Context regex quá rộng và đi sang đường không cần test.
- Active Scan gửi nhiều request/parameters/rules.
- WAF/rate limiter trả 429 hoặc connection delay.
- Auth session hết hạn, tạo nhiều 401/302/login HTML.
- Passive Scanner queue tăng theo số messages đang đến.
- API import thiếu parameter values nên nhiều 404/retries.
- Reports chứa toàn bộ HTTP messages quá lớn.
- Browser/Java process hết memory hoặc ephemeral disk.

### 21.1. Tín hiệu tiến triển đúng

| Phase | Progress đúng | Red flag |
|---|---|---|
| Import/discovery | Số API operations/templates phù hợp spec. | Thêm 10.000 URL ngoài scope. |
| Auth smoke | `/me` trả đúng user/role; negative case được từ chối. | Mọi API 401 hoặc HTML login 200. |
| Spider | New relevant endpoints được tìm, crawl bound. | Lặp query params vô hạn. |
| Active Scan | Percentage/rules processed, target healthy. | Scan overload tạo 429/5xx liên tục. |
| Passive Scan | Queue về 0 trước report. | Report sinh lúc queue còn lớn. |
| Reporting | JSON/HTML được ghi và xác minh. | File trống hoặc zero alerts do scan chưa xong. |

## 22. ZAP Automation Framework có các đơn vị thời gian khác nhau

Theo tài liệu ZAP:

| Tùy chọn | Đơn vị | Ý nghĩa |
|---|---|---|
| `env.parameters.maxDuration` | **Giây** | Ngân sách của toàn automation plan, mặc định 0 (không giới hạn). |
| `passiveScan-wait.parameters.maxDuration` | **Phút** | Chờ passive queue, mặc định 0 (không giới hạn). |
| `activeScan.parameters.maxScanDurationInMins` | **Phút** | Giới hạn active scan, mặc định 0. |
| `activeScan.parameters.maxRuleDurationInMins` | **Phút** | Giới hạn một active rule, mặc định 0. |
| `activeScan.parameters.delayInMs` | **Mili giây** | Trì hoãn giữa requests, giảm tải mục tiêu. |
| `CI job timeout-minutes` | **Phút** | Deadline của runner/controller, không liên quan trực tiếp ZAP plan. |

**Lỗi vận hành thường gặp:** nghĩ `maxDuration: 600` ở `passiveScan-wait` là 600 giây, thực tế là **600 phút**. Hoặc đặt global plan `maxDuration: 30` với ý định 30 phút nhưng thực tế chỉ 30 giây.

Nguồn: [ZAP Automation Framework Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/), [passiveScan-wait](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/), [activeScan](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/).

## 23. Ví dụ plan ZAP có thời hạn và kiểm soát scope

Dưới đây là **mẫu học tập** cho một endpoint công khai, read-only đã phê duyệt; **không có active scan**:

```yaml
env:
  contexts:
    - name: "authorized-staging"
      urls:
        - "https://staging.example.test"
      includePaths:
        - "https://staging\\.example\\.test/api/health.*"
  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false
    progressToStdout: true
    maxDuration: 1200  # seconds: overall plan 20-minute budget

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true

  - type: requestor
    requests:
      - name: "Health read-only check"
        url: "https://staging.example.test/api/health"
        method: "GET"
        responseCode: 200

  - type: passiveScan-wait
    parameters:
      maxDuration: 5    # minutes, not seconds

  - type: exitStatus
    parameters:
      errorLevel: High
      warnLevel: Medium
```

**Chưa có report job** nên YAML này không tự sinh một báo cáo HTML/JSON. Nó chỉ minh họa deadline, cấu trúc và exit status. Hãy xác minh YAML với `-autocheck` theo ZAP/Automation add-on version và chạy chỉ trên host được phép.

### 23.1. Một điều rất quan trọng

`env.parameters.maxDuration=1200` không bảo đảm scanner luôn hoàn thành report sau 1.200 giây. Khi plan bị dừng/cancel, những jobs tiếp theo có thể không chạy hoặc không tạo file. Đặt **external report/health validator** và đường lưu evidence phù hợp; đừng chỉ dựa vào exit status.

## 24. ZAP active scan: kiểm soát tác động và timeout

Nếu chủ hệ thống đã **phê duyệt active scan trong sandbox**, cấu hình cần giới hạn:

```yaml
# Fragment minh họa, KHÔNG ghép vào plan trên rồi chạy vô điều kiện.
jobs:
  - type: activeScan
    parameters:
      context: "authorized-staging"
      user: "authorized-test-user"
      url: "https://staging.example.test/api/fixtures/"
      maxRuleDurationInMins: 2
      maxScanDurationInMins: 10
      delayInMs: 200
```

- `user` phải được định nghĩa trong Context, có authentication verification, test fixture và cleanup.
- `url` phải thuộc allowlist/Context đã được review.
- Rule/scan duration timeouts có thể làm scan **partial**.
- Giới hạn `delayInMs` làm scan chậm hơn nhưng giảm tác động target; đo rate/429/5xx.
- Active scan có thể gửi payload gây side effect; không dùng trên payment/send-email/delete endpoints khi thiếu phê duyệt.
- Không tự thay đổi WAF/DoS rate limit để có thêm requests.

## 25. ZAP passive queue: vì sao file report xuất hiện nhưng thiếu alerts?

Passive scanning chạy nền trên các messages đã được ZAP quan sát. Một pipeline:

```text
spider -> requestor -> report -> passiveScan-wait
```

có thứ tự sai: report sinh **trước** khi passive queue hoàn tất. Thứ tự thông thường:

```text
import/crawl/requestor -> passiveScan-wait -> evaluate -> report -> exitStatus
```

Nếu có thêm traffic sau passive wait, queue lại có việc; cần chờ lại khi cần trước khi chốt báo cáo. `passiveScan-wait` có thể hết thời hạn trước khi queue về 0, vì vậy gate phải kiểm tra **job result và queue evidence**.

Nguồn: [ZAP passive scanner](https://www.zaproxy.org/docs/desktop/addons/passive-scanner/), [ZAP passiveScan-wait](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/).

## 26. ZAP job exit status không phải report completeness

ZAP Automation Framework khi chạy `-cmd -autorun` thường có exit codes:

- `0`: plan không có error/warning được báo theo cấu hình.
- `1`: có errors.
- `2`: có warnings.

`exitStatus` job có thể cấu hình lại các mã thoát và threshold cảnh báo. **Do đó không map cứng “2 = lỗ hổng Medium”** khi không biết exitStatus config.

Nguồn: [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/), [exitStatus job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/).

### 26.1. Một báo cáo có 0 alerts có thể thiếu coverage

Ví dụ:

```text
Expected authenticated API operation-role cases: 40
Observed valid authenticated responses: 11
Unexpected 401 or login-HTML: 24
Missing/not requested: 5
ZAP High alerts: 0
```

Chỉ có `11/40=27.5%` cases được xác minh theo minh họa. Status phải là `AUTH_NOT_READY + REQUIRED_COVERAGE_MISSING`, không phải DAST PASS.

## 27. Không đánh đồng ZAP browser bị treo với server bị treo

Một Client Spider có thể đứng do:

- Browser process OOM.
- Headless Chrome/WebDriver mismatch.
- CSP/SSO/redirect loop.
- JavaScript app có animation/loading không bao giờ dừng.
- Browser proxy certificate không được tin cậy.
- WebSocket/realtime activity làm idle detection sai.
- Browser tabs/contexts không được cleanup.
- Network không tới IdP/callback hoặc assets.

### 27.1. Điều tra nhẹ trước

- Xem browser/container logs và version.
- Probe API staging với test identity được phép.
- Đọc status/content-type, redirect chain và ZAP History.
- Giảm browser concurrency, đặt navigation timeout, giới hạn crawl scope.
- Sửa login fixture/verification thay vì tăng sleep tùy ý.
- Nếu browser OOM, tách browser worker khỏi ZAP Java process hoặc nâng resource có kiểm soát.

## 28. Tối ưu ZAP phải coi sức khỏe target là một điều kiện

DAST tạo lưu lượng tới ứng dụng thật. Scan chậm có thể do:

1. Scanner tự quá tải.
2. API staging đang xử lý chậm.
3. Gateway/WAF throttling.
4. Network/IdP không ổn định.
5. Active scan gây lỗi hệ thống và queue tăng.

Nếu `429`, `503` và latency API tăng ngay sau khi scan bắt đầu, **không tăng threads để cố nhanh hơn**. Giảm concurrency, stop job nếu vượt mức phê duyệt, liên hệ on-call và bảo vệ target. Khi bị WAF chặn, report `NOT_COVERED/EDGE_BLOCKED`, không gọi “no vulnerability”.

## 29. Thứ tự chẩn đoán “báo cáo bị thiếu”

```mermaid
flowchart TD
    A["Report expected but absent"] --> B{"Scan process completed?"}
    B -- "Không" --> C["TIMEOUT/OOM/CANCEL/CRASH"]
    B -- "Có" --> D{"Report export executed?"}
    D -- "Không" --> E["Skipped job/condition/plan order"]
    D -- "Có" --> F{"File exists and nonempty?"}
    F -- "Không" --> G["Wrong path/disk/permission/export failure"]
    F -- "Có" --> H{"Format/schema and run identity valid?"}
    H -- "Không" --> I["MALFORMED/STALE/WRONG_RUN"]
    H -- "Có" --> J{"Upload acknowledged?"}
    J -- "Không" --> K["UPLOAD_FAILED/IAM/network"]
    J -- "Có" --> L["VALID_REPORT; verify coverage"]
```

**Không tạo một report rỗng để làm pipeline qua gate.** Nếu thiếu report, ghi trạng thái thiếu và giữ logs/manifest của run.

## 30. Phân biệt các loại “không có báo cáo”

| Trạng thái | Ví dụ | Hành động |
|---|---|---|
| `MISSING` | Không có file ở expected path. | Kiểm tra exporter/path/timeout. |
| `ZERO_BYTE` | File được tạo nhưng ghi chưa xong. | Không parse, xem disk/kill. |
| `MALFORMED` | JSON/SARIF bị cắt giữa chừng. | Không upload như valid result. |
| `WRONG_FORMAT` | HTML được đổi tên `.sarif`. | Kiểm tra content schema. |
| `STALE` | File thuộc commit trước. | Kiểm tra run ID, SHA và artifact source. |
| `PARTIAL` | Một số language/jobs chưa xong. | Ghi missing coverage, không tự PASS. |
| `VALID_LOCAL_UPLOAD_FAILED` | File hợp lệ, server trả 403. | Sửa IAM/reporting, không đổi findings. |
| `VALID_UPLOADED_WRONG_CATEGORY` | CodeQL Java superseded JS. | Sửa category/correlation. |
| `VALID_ZERO_FINDINGS` | File đúng schema, đủ scope, `results: []`. | Có thể không có issue trong phạm vi đã kiểm. |

Bản báo cáo JSON/SARIF **hợp lệ với 0 findings** khác hoàn toàn với **file không tồn tại hoặc rỗng**.

## 31. File report phải có trạng thái commit/publish rõ

Cách thiết kế một *trusted reporting wrapper*:

```text
1. Allocate unique run directory.
2. Write scan logs and temp report.
3. Confirm scanner exited and phase completed.
4. Validate temp report schema + required metadata.
5. Compare source revision, tool version and scope.
6. Atomically rename temp report to final (same filesystem).
7. Hash and write immutable run manifest.
8. Upload final report with restricted access.
9. Verify upload receipt/artifact id.
10. Decide release policy only after required checks.
```

### 31.1. Vì sao dùng temp file và atomic rename?

Nếu scanner/runner bị kill giữa lúc ghi `results.sarif`, một consumer có thể thấy file **một nửa**. Ghi tới `results.sarif.partial` rồi rename khi validator PASS giúp tránh diễn giải file chưa hoàn chỉnh. Atomic rename chỉ được đảm bảo theo điều kiện filesystem, không đảm bảo upload/publish và **không** cứu file khi hard kill xảy ra trước bước finalize.

## 32. Xác minh SARIF có đủ cấu trúc tối thiểu

SARIF 2.1.0 thông thường có `version`, `runs`, `tool.driver` và mỗi run có `results`. Nếu `results: []` nhưng run hợp lệ, có thể là **0 finding**; điều này vẫn chưa chứng minh coverage.

Ví dụ:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": { "name": "Semgrep", "version": "pinned-version" }
      },
      "results": []
    }
  ]
}
```

Đây là **schema fragment minh họa**, không phải một báo cáo SARIF đầy đủ; validator production nên dùng SARIF schema và yêu cầu cụ thể của uploader/platform. Không tin chỉ vì `.sarif` chứa chuỗi `results`.

### 32.1. Những thuộc tính ngoài schema cần đối chiếu

- Run ID, commit SHA và repo đúng.
- Tool name/version, rule/query pack digest.
- Languages/modules/paths được kỳ vọng.
- Stage execution/coverage PASS.
- SARIF category tương ứng khi có nhiều runs.
- Không phải artifact cũ được tải từ cache.
- Không có suppressed error từ bước scanner.

## 33. Report HTML có ích cho người nhưng không đủ cho gate máy

HTML/PDF có thể hiển thị đẹp nhưng khó xác minh:

- Template render có bị crash giữa chừng?
- Chỉ có trang header, không có findings table?
- Link đến asset external có bị chặn khi đọc offline?
- Có thể chứa credentials/HTTP evidence cần redact?
- Template version có đổi cách trình bày?
- HTML được tạo sau scan hay trước passive queue hoàn tất?

**Dùng machine-readable SARIF/JSON/XML cùng health manifest** cho policy evaluator; HTML là report hỗ trợ triage. Không viết gate bằng cách grep chữ “No High” trong HTML.

## 34. Khôi phục logs/artifacts khi step thất bại

Có hai rủi ro ngược nhau:

1. **Chỉ upload khi scan PASS:** mất logs đúng lúc cần điều tra.
2. **Luôn upload raw artifacts không kiểm soát:** lộ source, access tokens, ZAP cookies.

Giải pháp: tạo **diagnostic package đã redact**, ghi run ID, tool version, scan phase, exit codes, resource data, report status và last progress; áp ACL, retention ngắn và checksum.

### 34.1. GitHub Actions

`if: always()` có thể giúp một step upload chạy **sau step trước thất bại** trong job, nhưng **không bảo đảm nó chạy khi runner bị hard timeout/cancel, host crash hoặc process bị kill**. Với `actions/upload-artifact@v4`, `if-no-files-found: error` giúp phát hiện thiếu file tại bước upload nếu step được thực thi.

### 34.2. GitLab CI/CD

Theo GitLab Docs, `artifacts:when: always` có thể upload artifacts khi job thất bại, **nhưng không bảo đảm upload khi job timeout**. Các report artifacts có quy tắc upload riêng; kiểm tra mục `artifacts:reports`. Không suy artifact upload success chỉ vì scan job ended.

Nguồn: [GitLab CI YAML](https://docs.gitlab.com/ci/yaml/), [Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/).

## 35. Mẫu GitHub Actions để giữ logs mà không che scan failure

Mẫu dưới đây dùng **Semgrep scan trên code lab** và tách báo cáo máy khỏi status. Các action tags là ví dụ; production nên pin reviewed commit SHA và image/CLI version. Project phải có file rules đã review; không có nghĩa có thể copy-run mọi môi trường.

```yaml
name: Semgrep health and results
on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4

      - name: Set up isolated scanner
        run: |
          # Pin/install Semgrep version in approved environment.
          semgrep --version
          mkdir -p artifacts

      - name: Run Semgrep with bounded scan options
        id: scan
        shell: bash
        run: |
          set +e
          semgrep scan \
            --config .semgrep/rules.yml \
            --jobs 2 --timeout 10 --timeout-threshold 3 \
            --max-memory 3072 \
            --sarif-output artifacts/semgrep.sarif .
          rc=$?
          printf '%s\n' "$rc" > artifacts/semgrep.exit-code
          exit "$rc"

      - name: Upload sanitized diagnostics
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: semgrep-diagnostics-${{ github.run_id }}
          path: |
            artifacts/semgrep.exit-code
            artifacts/semgrep.sarif
          if-no-files-found: error
          retention-days: 3
```

### 35.1. Giới hạn của mẫu

- `set +e` cho phép ghi exit code nhưng `exit "$rc"` **giữ nguyên failure**.
- Nếu scanner bị kill/step timeout, file `semgrep.exit-code` có thể không được tạo.
- `always()` không thể đảm bảo cứu dữ liệu khi job bị hard kill.
- SARIF có thể chứa source snippets; **không upload công khai**; dùng private repo/artifact ACL phù hợp.
- Chưa có schema/correlation/coverage evaluator; production release gate cần stage kiểm tra độc lập.
- Chưa cài Semgrep; cần image/environment có version được pin.
- Chỉ trả nonzero theo Semgrep CLI semantics; cần kiểm tra findings policy và các warnings/skip riêng.
- `upload-artifact` thành công không làm scanner fail thành PASS; ngược lại upload bị lỗi có thể cần gate reporting riêng.

### 35.2. Không dùng mã giả để qua gate

```bash
# PHẢN MẪU: vứt mất trạng thái thất bại.
semgrep scan --config .semgrep/rules.yml . || true
echo "No alerts, passed"
```

Phân biệt “thu thập artifact sau failure” với “chuyển failure thành exit 0”.

## 36. GitLab CI/CD: giữ evidence khi job thất bại

Một fragment học tập:

```yaml
semgrep_sast:
  stage: security
  image: registry.example.test/scanners/semgrep:<approved-digest>
  timeout: 25 minutes
  script:
    - mkdir -p artifacts
    - semgrep scan --config .semgrep/rules.yml --sarif-output artifacts/semgrep.sarif .
  artifacts:
    when: always
    paths:
      - artifacts/
    expire_in: 3 days
  allow_failure: false
```

**Lưu ý:** image URL là placeholder và phải thay; GitLab runner/config có thể có giới hạn timeout khác. `when: always` giúp thu artifacts khi job lỗi trong một số điều kiện, **không cứu được file chưa kịp ghi khi hard timeout**. Để giữ logs cho trường hợp ấy, dùng CI log streaming/monitoring được phép và tách diagnostics theo từng phase.

## 37. Dừng scanner an toàn khi phát hiện treo

Không phải mọi công cụ đều có API cancel như nhau. Một quy trình tổng quát:

1. Xác minh đúng **run ID, PID/container/job** thuộc scanner cần dừng.
2. Kiểm tra có hoạt động network/target side effects đang diễn ra không.
3. Nếu tool hỗ trợ **graceful stop** hoặc Automation Framework stop plan, dùng phương thức chính thức.
4. Chờ một khoảng có giới hạn để flush logs/report và ngừng requests.
5. Ghi `CANCELED/INCOMPLETE`, không ghi PASS.
6. Nếu cần force kill, chấm dứt **đúng process group/container thuộc run** qua CI controller; không kill scanner của job khác.
7. Thu logs/redacted diagnostics còn sẵn.
8. Cleanup test fixtures/credentials/network nếu đã cấp.
9. Kiểm tra target health và queue các background jobs còn tồn.
10. Tạo incident và xác định retry policy.

### 37.1. Điều khác nhau giữa SIGTERM và hard kill

Một ứng dụng có thể xử lý SIGTERM để cleanup, nhưng SIGKILL/OOM kill **không** chạy finally/atexit/trap. Không đảm bảo trap trong shell wrapper lưu được artifact sau hard kill. Cần xây dựng **periodic/streaming evidence** hoặc backend recorder theo policy nếu thực sự cần điều tra các trường hợp này.

## 38. Retry có giới hạn, không retry cho đến khi “xanh”

| Loại lỗi | Có thể retry? | Lý do |
|---|---|---|
| Registry timeout/HTTP 503 tạm | Có, có backoff/jitter và giới hạn. | Lỗi hạ tầng nhất thời. |
| TLS certificate sai | Không tự động vô hạn. | Cần sửa trust chain. |
| IAM 401/403 | Thường không, sửa permission/credential. | Không phải transient mặc định. |
| Semgrep rule timeout lặp | Cần isolate/tune. | Retry y nguyên dễ lặp. |
| CodeQL OOM kill | Chỉ sau thay resource/threads/DB plan. | Chạy lại nguyên cấu hình sẽ OOM. |
| ZAP target 429 | Dừng/giảm tải, tuân rate limit. | Retry ngay gây áp lực lên target. |
| ZAP session expired | Re-login/verify test user rồi retry thiếu case. | Retry bằng token cũ không giải quyết. |
| Report upload 5xx | Có retry bounded trên artifact valid. | Không cần rerun scanner nếu file và commit đúng. |
| Quality policy finding High | Không retry để xóa finding. | Cần triage/remediation/waiver. |
| Server quota exceeded | Xem quota/concurrency, không tạo scan flood. | Bảo vệ dịch vụ chung. |

## 39. Cần budget và fairness khi nhiều teams dùng chung runner

Nếu 20 repository cùng chạy full CodeQL + DAST nightly:

- Memory quá tải làm các job OOM ngẫu nhiên.
- Disk cache chung tăng trưởng không kiểm soát.
- ZAP test target bị quét đồng thời → 429/503.
- Registry/query pack download trùng tạo network bottleneck.
- Những dự án lớn chiếm runner khiến PR nhỏ chờ lâu.
- Retry toàn bộ cùng lúc sau outage tạo **thundering herd**.

Giải pháp: concurrency caps theo đội/target, queue prioritization, scheduled windows, cache được pin/trust boundary, budget per scan, cancel stale PR runs (khi không mất audit), differential scan với full scan theo lịch và dashboards hiển thị `NOT_COVERED` khi một check không chạy.

## 40. KPI vận hành: đo cái gì để tối ưu có trách nhiệm?

| KPI | Công thức/nguồn | Ý nghĩa |
|---|---|---|
| Scan success rate | Completed/attempted với expected health. | Không tính skipped/partial là completed. |
| P50/P95 duration | Tính riêng scanner/phase. | Nhìn đuôi latency, không chỉ trung bình. |
| OOM incidents | OOM killed / scan attempts. | Theo language/tool/runner. |
| Timeout rate | Timeouts / runs, phân loại per-rule/per-query/job. | Không gom mọi timeout cùng loại. |
| Required source coverage | Verified files/modules / expected inventory. | SAST, chú ý critical code. |
| Required API coverage | Verified operation-role cases / expected. | DAST, phải auth hợp lệ. |
| Report availability | Valid fresh reports / required runs. | Phân biệt missing/stale/upload failed. |
| Time to diagnose | Incident opened → root cause verified. | Chất lượng runbook/evidence. |
| Resource cost | vCPU-minutes, GiB-minutes, storage/network. | So với benefit/coverage. |
| Retry amplification | Number of attempts per logical scan. | Phát hiện chạy lại lãng phí. |

### 40.1. Ví dụ tính KPI

Một tuần có 100 required scan runs:

```text
82 complete + valid report + coverage met
8 OOM/timeout
5 report missing or upload failure
5 incomplete coverage despite process completed
```

**Trusted completion rate = 82/100 = 82%.** Đếm 5 runs incomplete coverage là “pass” sẽ làm KPI giả tạo. Cần ghi số riêng cho lỗi hạ tầng, lỗi scope và findings.

## 41. Case study A — Semgrep “treo” vì tệp lớn và rule tốn tài nguyên

### 41.1. Log giả định

```text
Run: SEMGREP-007A
Time: 00:00 rule loading complete
Time: 00:02 scanning 700 targets
Time: 00:10 target generated/schema.generated.ts very large
Time: 00:14 multiple rule timeouts on the same file
Time: 00:15 file skipped after timeout threshold
Result: 0 High alerts, exit 0
```

### 41.2. Điều tra

1. Đối chiếu expected source file inventory với skipped files.
2. Xác nhận `--timeout`/`--timeout-threshold` và engine version.
3. Xác định generated file có security logic hay boilerplate.
4. Test rule trên corpus nhỏ và tìm pattern gây backtracking/taint complexity.
5. Giảm concurrency nếu memory pressure.
6. Chỉ exclude file khi có phê duyệt/coverage thay thế.
7. Chạy known-positive test ở file cùng loại.
8. Report `PARTIAL_COVERAGE` nếu file quan trọng bị bỏ.

**Bài học:** Một process có exit code 0 không chứng minh mọi rule/file được phân tích đầy đủ.

## 42. Case study B — CodeQL tạo được DB, query bị OOM

```text
Run: CODEQL-007B
DB creation: completed; expected Java files seen
Query start: 10:00
Memory grows: 3.2 GiB -> 5.8 GiB
Container memory limit: 6 GiB
10:21: container OOMKilled
SARIF: missing
Dashboard: old results from prior commit
```

### 42.1. Khắc phục

- Xác minh `OOMKilled` từ container status, không chỉ dựa vào exit code.
- So query pack/version, database size và cache disk.
- Giảm `--threads`, đảm bảo `--ram` để lại headroom cho runtime/maps.
- Nếu cần thêm RAM, cân nhắc runner lớn hơn nhưng đo chi phí.
- Tách analysis theo language/service có thể giảm peak, **không bỏ source**.
- Xác minh `--timeout` là per query evaluation component, không thay job timeout.
- Chỉ upload SARIF khi validator xác nhận thuộc run mới.
- Không dùng dashboard cũ làm bằng chứng cho release đang chờ.

## 43. Case study C — ZAP scan đầy đủ giờ nhưng toàn request 401

```text
Run: ZAP-007C
API expected operations: 60
Observed HTTP requests: 800
Expected valid authenticated cases: 60
Verified cases: 12
Unexpected 401/302/HTML login fallbacks: 48
Passive queue: 900 messages
Job hard timeout: reached
HTML report: not created
```

### 43.1. Điều tra

1. Kiểm tra auth verification endpoint/test user.
2. Tìm thời điểm token hết hạn và mất login.
3. Kiểm tra ZAP Context/session management, refresh/re-login.
4. Kiểm tra spider scope và active jobs/rate/target health.
5. Đợi passive queue theo ngân sách **phút**, không nhầm giây.
6. Chia scan thành các phase/fixture có auth hợp lệ.
7. Không coi 800 requests là 800 valid security tests.
8. Đánh dấu `AUTH_NOT_READY + COVERAGE_MISSING + TIMEOUT + REPORT_MISSING`.

## 44. Case study D — GitLab báo “job failed” và artifacts không đến

Một scanner chạy gần hết job timeout. CI controller kết thúc job, container bị dừng trước khi report flush. GitLab `artifacts:when: always` đã được cấu hình nhưng file không được upload.

**Giải thích:** cơ chế này không bảo đảm artifact upload khi job **timeout**. Muốn điều tra lần sau:

- Giảm scanner deadline, chừa thời gian report và cleanup.
- Stream log/run health vào hệ thống được phép trước hard deadline.
- Tạo checkpoint/phase marker an toàn; **không** biến partial report thành final.
- Theo dõi OOM/CPU/disk để phân biệt các nguyên nhân.
- Giới hạn lượng logs và redaction.
- Thiết kế rescue step/job khi còn chạy được, không hứa cứu được dữ liệu sau hard kill.

## 45. Bài thực hành A — phân loại triệu chứng

| ID | Tín hiệu | Hãy xác định tầng lỗi và gate |
|---|---|---|
| A01 | Semgrep timeout 3 rules trên một file critical. | Coverage partial; review/block. |
| A02 | CodeQL DB đầy đủ, SARIF upload 403. | Reporting IAM failure; không xóa findings. |
| A03 | CodeQL `--timeout=120` nhưng query chạy hơn 5 phút. | Per-component timeout, không phải wall-clock. |
| A04 | ZAP passive queue còn 400 nhưng report đã xuất. | Incomplete passive scan. |
| A05 | ZAP 401 với user đã login khi scan bắt đầu. | Auth/session failure, không coi API covered. |
| A06 | GitLab job timeout, artifacts `when: always` không đến. | Hard timeout; không đảm bảo artifact upload. |
| A07 | Semgrep SARIF hợp lệ, 0 results, all required files verified. | Có thể không có findings trong scope. |
| A08 | Report mới 0 byte, dashboard cũ còn 2 alerts. | Missing/malformed current report, stale UI. |
| A09 | Scanner 5xx registry, retry 50 lần không giới hạn. | Network/backoff failure, dừng và phân loại. |
| A10 | ZAP 429 liên tục khi tăng threads. | Target load/rate limit; giảm/dừng scan. |

### 45.1. Gợi ý

Chia bốn trục **execution/coverage/report/findings** cho mỗi ca. Chỉ khi ba trục đầu đạt và finding policy không còn blocker mới cân nhắc PASS.

## 46. Bài thực hành B — tính ngân sách tài nguyên

Giả sử runner 8 GiB RAM và 4 vCPU; nhóm ước lượng:

```text
JVM/ZAP/browser peak:     4.2 GiB
CodeQL query peak:       3.5 GiB
Semgrep peak:            2.0 GiB
Sidecars/OS/cache:       1.0 GiB
```

**Nhiệm vụ:**

1. Tính peak **nếu cả ba cùng chạy**.
2. Cho biết có vượt limit 8 GiB không.
3. Đề xuất tách jobs/runner hoặc sequencing.
4. Giải thích tại sao `--ram=4096` không bảo vệ container 4 GiB hoàn toàn.
5. Nếu tăng `--jobs` Semgrep, cần đo gì?
6. Cần chừa buffer nào cho artifact writing và Java heap/native overhead?
7. Khi OOM, điều gì sẽ xảy ra với SARIF?
8. Cho ví dụ cấu hình thời hạn scanner trước job timeout.
9. Làm sao không làm mất coverage khi giảm resource?
10. Thiết kế KPI đo P95 và OOM rate.

### 46.1. Đáp án định hướng

\[
M_{\mathrm{concurrent}} = 4.2+3.5+2.0+1.0=10.7\ \mathrm{GiB}.
\]

Nếu những peaks cùng xảy ra, vượt giới hạn 8 GiB khoảng **2.7 GiB**, chưa kể transient overhead. Nên tách các jobs hoặc dùng runner phù hợp, tránh chạy đồng thời và xác minh peak thực; không chỉ hạ scope security-critical.

## 47. Bài thực hành C — báo cáo có kết quả 0 thật hay giả?

Có ba artifact:

```text
Report X:
  size: 0 bytes
  job: OOMKilled
  dashboard: "0 alerts" from older commit

Report Y:
  SARIF valid with results []
  scanner: exit 0
  required source inventory: only 40/100 files observed

Report Z:
  SARIF valid with results []
  scanner: exit 0
  critical source coverage: verified 100/100
  known-positive/negative controls: passed
  uploaded: new commit/category verified
```

Hãy phân loại:

- X: `MISSING_OR_INVALID_REPORT + EXECUTION_FAILED + STALE_DASHBOARD`.
- Y: `VALID_REPORT_BUT_PARTIAL_COVERAGE`, không full PASS.
- Z: có thể là `NO_FINDINGS_WITHIN_VERIFIED_SCOPE` nếu policy/ruleset được xác minh; **không** tuyên bố không có bất kỳ lỗ hổng nào.

## 48. Bài thực hành D — viết runbook khôi phục sau timeout

Một nhóm có Semgrep PR fast scan, CodeQL main branch, ZAP staging nightly. Hãy lập:

1. Dải thời gian và timeout cho setup, scan, export, upload.
2. Resource requests/limits và concurrency mỗi scanner.
3. Health probes cho registry, CodeQL pack DB, ZAP target/IdP.
4. Thư mục output độc nhất theo run/commit.
5. Artifact schema/size/hash validation.
6. Đường thu logs khi scanner exit nonzero.
7. Điều kiện không thể cứu artifacts do hard kill.
8. Retry policy theo error class.
9. Coverage gate riêng cho Semgrep/CodeQL/ZAP.
10. Audit và exception có owner/TTL.
11. Checklist cleanup credentials/fixture.
12. Regression test mô phỏng OOM, timeout, stale report, invalid SARIF.

**Đánh giá:** Runbook tốt phải giải thích **khi nào không được PASS**, không chỉ trả lời “tăng RAM, tăng timeout”.

## 49. Checklist vận hành trước khi chấp nhận kết quả

| Nhóm | Câu hỏi nghiệm thu |
|---|---|
| **Authorization** | ZAP target/staging, rules và active scope đã được phép? |
| **Revision** | Tool quét đúng commit/build, không dùng artifact cũ? |
| **Version** | Semgrep/CodeQL/ZAP và packs/add-ons được pin? |
| **Timeout layers** | Per rule/query, phase, wrapper, hard job có đủ budget? |
| **Resource envelope** | VCPU, RSS, JVM/native, disk/cache/browser có headroom? |
| **Concurrency** | Không oversubscribe runner hoặc staging target? |
| **Semgrep targets** | Critical files không bị skip bởi ignore/timeout/size? |
| **Semgrep CLI** | `scan`/`ci` semantics và warnings được kiểm chứng? |
| **CodeQL create** | DB finalization và file/module coverage đạt? |
| **CodeQL queries** | Không query failed/timeout/OOM, SARIF đúng? |
| **ZAP auth** | Identity verification còn hợp lệ trong suốt scan? |
| **ZAP queue** | Passive scanner đã xong trước report? |
| **ZAP active safety** | Request rate, side effects, emergency stop trong scope? |
| **Report existence** | File đúng path, nonzero, không .partial? |
| **Schema** | SARIF/JSON/XML valid và tool identity đúng? |
| **Correlation** | Run ID, SHA, category, version, environment đúng? |
| **Upload** | Có artifact ID/API acknowledgment, không chỉ log echo? |
| **Privacy** | Logs/HTTP history/source snippets đã redact, ACL/retention? |
| **Error class** | Scanner/coverage/report/finding statuses tách biệt? |
| **Retry** | Có bounds và backoff, không scan flood? |
| **Cleanup** | Dừng đúng job, reset fixtures, revoke test tokens? |
| **Quality gate** | Tool failure không chuyển thành 0 finding PASS? |
| **Observability** | Mốc progress, CPU/RSS/disk, phase durations có evidence? |
| **Regression** | Sau tune resources/engine, chạy lại controls/coverage? |
| **Owner** | Người nhận sự cố, deadline, remediation rõ? |

## 50. Nguồn chính thức và lưu ý phiên bản

| Nguồn | Nội dung cần xác minh |
|---|---|
| [Semgrep CLI reference](https://semgrep.dev/docs/cli-reference) | `--timeout` per rule×file, `--timeout-threshold`, `--jobs`, `--max-memory`, `--max-target-bytes`, SARIF. |
| [Semgrep Community Edition](https://semgrep.dev/products/community-edition/) | Khác nhau giữa CE/CI/Pro features và khả năng môi trường. |
| [Semgrep multicore performance](https://semgrep.dev/blog/2025/boosting-security-scan-performance-for-monorepos-with-multicore-parallel-processing/) | Shared-memory workers, oversubscription, benchmark performance. |
| [CodeQL CLI database create](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-create) | Extraction/build commands, RAM/threads và source root. |
| [CodeQL CLI database analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Query threads/RAM/cache/timeout và SARIF output. |
| [CodeQL — analyzing your code](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/analyze-code) | Query packs, multi-language SARIF categories. |
| [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) | Jobs order, CLI `-autorun`, exit values. |
| [ZAP Automation environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/) | `maxDuration` **giây**, failOnError/continueOnFailure. |
| [ZAP passiveScan-wait](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/) | `maxDuration` **phút** và passive queue. |
| [ZAP activeScan job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/) | `maxScanDurationInMins`, `maxRuleDurationInMins`, `delayInMs`. |
| [ZAP exitStatus job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/) | Exit codes và alert thresholds. |
| [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | Job/step `timeout-minutes` và conditions. |
| [GitHub Actions workflow artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts) | Report artifacts so với cache; upload/download. |
| [GitLab CI YAML](https://docs.gitlab.com/ci/yaml/) | Job timeout, artifact policies, `when: always`. |
| [GitLab job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/) | Upload on failure và giới hạn khi timeout. |

Các trang là tài liệu nhà cung cấp, không thay thế `--help`, versions, license/entitlement hoặc PoC trên repo được cho phép. **Không áp dụng một giá trị timeout/memory chung cho mọi language, target và scanner**.

## 51. Tổng kết

**Một scanner bị treo, vượt giới hạn tài nguyên hoặc thiếu report là vấn đề độ tin cậy của tín hiệu bảo mật**, không chỉ là lỗi CI khó chịu. Trước khi retry, phải xác định scanner **đang bận tính toán, đợi network, bị CPU quota, OOM, hết disk, mất xác thực hay đã xong nhưng không upload**. Các timeout của Semgrep, CodeQL và ZAP có **ngữ nghĩa và đơn vị khác nhau**; phải có thêm CI hard deadline, budget export/cleanup và giám sát riêng.

Ba nguyên tắc cần nhớ: **(1)** tách **execution health**, **coverage**, **report integrity** và **findings**; **(2)** giảm chi phí nhưng không bỏ mã bảo mật quan trọng, endpoint/role DAST hay rules cần kiểm; **(3)** file report phải **mới, hợp lệ, thuộc đúng commit, đủ scope và được publish có bằng chứng**, không được lấy exit code 0 hoặc dashboard cũ làm chứng cứ thay thế.

Trong module **DEVSECOPS_SAST_DAST**, phối hợp **Semgrep và CodeQL** cho phân tích mã nguồn với **ZAP** cho kiểm tra runtime trên staging có quyền. Khi scan failed/partial, report missing/malformed/stale, auth expired hoặc artifact upload lỗi, **gắn đúng trạng thái, chặn hoặc review theo policy và giữ evidence an toàn**; không âm thầm chuyển thành “0 High = release approved”. Tối ưu vận hành thành công là **scan nhanh hơn, ổn định hơn và đo được mức tin cậy**, không phải chỉ ít thông báo lỗi hơn.
