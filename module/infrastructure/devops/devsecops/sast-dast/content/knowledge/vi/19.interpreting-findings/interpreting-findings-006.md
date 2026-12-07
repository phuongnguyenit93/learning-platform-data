# Giữ liên kết giữa phát hiện, commit, phiên bản ứng dụng và môi trường

## 1. Vì sao một cảnh báo đúng vẫn có thể dẫn đến quyết định sai?

**SAST (Static Application Security Testing)** phân tích mã nguồn, mã trung gian hoặc một biểu diễn của chương trình tại **một trạng thái được chọn**. **DAST (Dynamic Application Security Testing)** quan sát ứng dụng **đang chạy tại một URL, thời điểm và cấu hình cụ thể**. Khi đọc cảnh báo, nếu không giữ được mối liên hệ giữa **finding ↔ commit ↔ build artifact ↔ deployment ↔ environment**, nhóm dễ gán nhầm phát hiện cho phiên bản khác, coi lỗi đã sửa là còn tồn tại hoặc tuyên bố một bản phát hành an toàn dù công cụ thực ra đã quét bản cũ.

Ví dụ: Semgrep phát hiện một lời gọi truy vấn SQL ghép chuỗi ở commit `c1` trên pull request. Nhóm sửa ở `c2` và chạy lại Semgrep, nhưng job ZAP vẫn trỏ tới staging đang dùng container dựng từ `c1`. Báo cáo ZAP có cảnh báo cũ không tự nói bản sửa `c2` thất bại; nó chỉ chứng minh ứng dụng **thực sự được quét** còn thể hiện hành vi đó. Ngược lại, ZAP không có cảnh báo ở staging chạy `c1` cũng không chứng minh bản `c2` an toàn.

Trong mô-đun **DEVSECOPS_SAST_DAST**, người học cần biết đọc, xác minh kết quả, xử lý false positive và đưa Semgrep, CodeQL, OWASP ZAP vào CI/CD. Điều kiện để làm được việc đó là **dữ liệu truy vết có thể kiểm tra độc lập**, không chỉ ghi nhãn “scan thành công”.

**Mục tiêu học tập:**

1. Phân biệt danh tính **source commit**, **build artifact**, **deployment**, **environment**, **scan run** và **finding**.
2. Thiết kế một **chuỗi bằng chứng** để biết SAST phân tích code nào và DAST kiểm thử bản ứng dụng nào.
3. Lưu metadata tối thiểu cùng kết quả Semgrep, CodeQL/SARIF và ZAP mà không rò credential hay thông tin nhạy cảm.
4. Duy trì danh tính finding qua rename, đổi dòng, sửa code, tạo baseline và quét lại.
5. Phân loại **new, existing, fixed, reopened, not assessed, blocked** theo bằng chứng và phạm vi.
6. Xây **release gates** không chấp nhận báo cáo từ sai build/môi trường; tạo regression và thủ tục tái hiện.

## 2. Sáu thực thể cần phân biệt trong một chuỗi truy vết

| Thực thể | Định danh ví dụ | Trả lời câu hỏi |
|---|---|---|
| **Source revision** | Git commit SHA đầy đủ `<COMMIT_SHA>` | Mã nguồn, quy tắc build và tài liệu nào được chọn? |
| **Build run** | `ci-run-1042` | Job nào dựng artifact, bằng tham số và dependency nào? |
| **Build artifact** | Image digest `sha256:<IMAGE_DIGEST>` | Tập bytes nào được tạo và phát hành? |
| **Deployment** | `deploy-staging-1042` | Artifact nào thực sự được triển khai, tại thời điểm nào? |
| **Environment/configuration** | `staging-a`, config revision `cfg-51` | Các biến cấu hình, feature flags, secret references và hạ tầng nào có hiệu lực? |
| **Scan run/finding** | `scan-zap-1043` / `F-209` | Công cụ nào kiểm tra đối tượng gì và thấy điều gì? |

Một **commit** là danh tính của revision trong một repository, **không phải danh tính duy nhất của binary**. Cùng commit có thể được build nhiều lần với dependency, base image, build arguments hoặc generated assets khác nhau. Ngược lại, một image có thể chứa nhiều repository hoặc package bên ngoài Git hiện tại.

Một **image tag** như `myapp:latest` hoặc `myapp:staging` là nhãn **có thể bị di chuyển**; dùng digest bất biến khi cần chứng minh byte nào chạy. Một **deployment ID** cũng không đủ nếu deployment rolling update đang có nhiều replica khác image digest.

**Environment** không chỉ là tên `staging`/`production`. Nó có thể thay đổi **runtime config, feature flag, database schema, external integration, reverse proxy, WAF, identity provider và network policy**. Bản build giống nhau nhưng cấu hình khác có thể tạo bề mặt kiểm thử khác nhau.

## 3. Mô hình liên kết từ source tới finding

```mermaid
flowchart LR
    C["Git commit SHA + source tree"] --> B["CI build run + dependencies"]
    B --> I["Artifact digest / SBOM / build record"]
    I --> D["Deployment ID + artifact thực tế"]
    D --> E["Environment + config + flags"]
    C --> S["SAST Semgrep/CodeQL run"]
    E --> Z["DAST ZAP/API scan run"]
    S --> FS["SAST finding + rule + location"]
    Z --> FZ["DAST finding + URL + evidence"]
    FS --> T["Triage record / correlation"]
    FZ --> T
    T --> R["Fix commit + retest run + release decision"]
```

Đường SAST và DAST phải cùng gặp một **điểm đối chiếu**:

- SAST quét **source tree/commit nào**, kể cả generated code và dependency nếu công cụ có liên quan?
- Artifact triển khai thực sự **được tạo từ commit nào**, có manifest/link build nào xác nhận?
- DAST quét **URL, environment, deployment và replica nào** trong khoảng thời gian nào?
- Tại thời điểm DAST, **config revision** và các flag liên quan có ổn định không?

Nếu không trả lời được các câu trên, ta có thể **ghi nhận finding có ích** nhưng không nên tuyên bố nó đã được gắn chính xác với bản build hoặc được dùng làm release gate.

## 4. Danh tính commit: chính xác nhưng không phải tất cả

### 4.1. Dùng commit SHA, không dùng tên nhánh làm định danh bất biến

`main`, `develop`, tên feature branch và tag Git có thể trỏ tới commit khác vào ngày mai. Để tái hiện scan, cần lưu **SHA đầy đủ** của revision được checkout.

```bash
# Lệnh minh họa tại một working tree Git của dự án.
git rev-parse HEAD
git status --porcelain
git log -1 --format='%H %cI %s'
```

Nếu working tree **có thay đổi chưa commit**, `git rev-parse HEAD` không đủ mô tả tất cả bytes mà scanner đọc. CI nên dùng **checkout sạch từ revision đã xác định**, và lưu trạng thái dirty nếu trường hợp thực sự yêu cầu; tốt nhất không cho publish bằng chứng “đã scan commit X” khi source thực tế chứa sửa đổi không ghi nhận.

### 4.2. Pull request commit khác merge commit

| Trường hợp | Dễ nhầm | Cách ghi đúng |
|---|---|---|
| Scan branch head | `HEAD` của nhánh phát triển | Lưu SHA branch head được scan |
| Scan synthetic merge commit của PR | Nền tảng CI dựng một merge tree để test | Lưu SHA merge commit/tree được checkout, cùng PR/head/base tham chiếu |
| Scan sau merge | Branch `main` có commit mới | Gắn với SHA được build thực, không tự lấy PR head trước đó |
| Scan tag release | Tag có thể thay đổi trong môi trường không bảo vệ | Lưu tag **và** commit SHA/digest tương ứng |
| Monorepo | Một commit chứa nhiều services | Lưu service/module path, artifact và version tương ứng |

**Không tự ghép kết quả SAST của branch head với DAST của merge commit nếu chưa xác định build tương đương.** Một thay đổi từ base branch có thể làm cảnh báo khác đi.

### 4.3. Dependency và generated content

Khi có submodule, package lock, dependency resolver, base image, code generation, migration hoặc template ngoài repo, cần lưu **tham chiếu build inputs** phù hợp. Commit SHA vẫn rất quan trọng, nhưng **binary reproducibility** chỉ có khi đầu vào và quy trình build được kiểm soát.

## 5. Artifact digest: chứng minh cái gì đã được build

Đối với container image, digest content-addressed như `sha256:...` cho biết một artifact hoặc manifest cụ thể, trong khi tag chỉ là tên tham chiếu.

```text
source_revision = <COMMIT_SHA>
build_run       = ci-run-1042
image_tag       = registry.example.test/shop:staging-1042
image_digest    = registry.example.test/shop@sha256:<IMAGE_DIGEST>
deploy_id       = deploy-staging-1042
```

**Lưu ý:** digest là bằng chứng về artifact bytes, **không tự chứng minh nguồn gốc**. Muốn khẳng định image digest được tạo từ commit SHA nào phải có **build provenance/attestation, CI record** và kiểm soát rằng pipeline không chấp nhận nguồn khác. Một metadata label trong image cũng là thông tin có thể bị ghi sai; nên đối chiếu với hệ thống build/registry đáng tin.

### 5.1. Vì sao cùng commit có thể tạo hai artifact?

- Base image tag đổi giữa hai lần build.
- Lockfile không được dùng hoặc dependency có bản mới.
- Build argument, environment variables hoặc cấu hình tạo mã khác.
- Tài nguyên static build-time được nạp từ nơi khác.
- Hệ thống build có timestamp/non-deterministic output.

Để liên kết kết quả bảo mật, có thể lưu **source SHA**, **artifact digest**, **build run ID**, **dependency manifest/SBOM reference** và phiên bản compiler/tool. Không tự cho rằng hai image cùng tên tag hoặc cùng commit nhất thiết có cùng nội dung.

## 6. Deployment: DAST quét cái gì đang chạy?

DAST không nhìn trực tiếp Git; nó gửi request tới **dịch vụ runtime**. Trước khi chạy ZAP, pipeline phải xác nhận **deployment đã hoàn thành và ổn định**.

```mermaid
sequenceDiagram
    participant CI as CI/CD
    participant REG as Registry
    participant DEP as Deployment controller
    participant APP as App staging
    participant Z as ZAP / API tests
    CI->>REG: Publish image digest D
    CI->>DEP: Deploy digest D, config revision K
    DEP->>APP: Start/replace replicas
    APP-->>DEP: Ready + identity metadata
    DEP-->>CI: Rollout complete, replica digests verified
    CI->>APP: Preflight version / health + actor
    APP-->>CI: Deployment/version info được xác nhận
    CI->>Z: Scan target URL with deployment ID D/K
    Z-->>CI: Findings + scan manifest + evidence
```

### 6.1. Rolling update và canary

Khi staging đang rolling update, cùng URL có thể phân phối request tới **replica v1 hoặc v2**. Nếu ZAP gửi 10.000 request trong lúc rollout, một finding có thể chỉ xuất hiện trên replica cũ. Không được kết luận “image digest v2 có lỗi” nếu không biết **request nào đã vào phiên bản nào**.

Biện pháp:

1. Chờ rollout hoàn thành, tất cả replica mục tiêu ở digest mong đợi, hoặc tạo route staging cố định cho canary.
2. Ghi **deployment ID, replica set và digest**, khoảng thời gian quét.
3. Khi có nhiều revision có chủ ý, ghi chúng thành **những đối tượng quét khác nhau**; không gộp kết quả vào một bản.
4. Với finding cần xác minh sâu, ghi request correlation ID để tra version ở server log đã hạn chế quyền truy cập.

### 6.2. Header phiên bản không phải nguồn tin duy nhất

Một endpoint hoặc response header như `X-Build-Commit` có thể giúp quan sát nhanh, nhưng nó có thể được proxy cache, triển khai sai hoặc trả từ replica khác. Cần **đối chiếu** với CI manifest, registry và deployment controller. Không ghi secret, token hoặc thông tin hạ tầng quá chi tiết ra endpoint công khai.

## 7. Environment là một tập cấu hình có thể thay đổi

Hai môi trường cùng image digest chưa chắc tương đương về bảo mật.

| Thuộc tính môi trường | Ví dụ khác biệt | Hệ quả với SAST/DAST |
|---|---|---|
| **Feature flags** | Chức năng export chỉ bật ở staging | DAST chỉ thấy route khi flag bật |
| **Auth/identity provider** | OIDC staging khác production | Cookie, redirect, MFA và role mapping khác |
| **Proxy/CDN/WAF** | Quy tắc cache/CORS/header khác | Runtime finding chỉ xuất hiện ở một tuyến |
| **Database schema** | Migration chưa chạy | Endpoint không hoạt động hoặc check quyền khác |
| **API dependency** | Cổng thanh toán mock, dịch vụ bên thứ ba khác | Side effect và luồng lỗi khác |
| **Network policy** | Callback hoặc webhook bị chặn | DAST không chạm được đường đi thực |
| **Secret references** | Key/staging credential khác production | Không cần ghi giá trị; cần ghi **reference/version** theo quyền |
| **Environment variables** | Debug mode/logging bật | Có thể lộ thông tin ở staging nhưng không production |
| **Replica mix** | Blue/green chưa ổn định | Request quét nhiều digest |
| **Tenant configuration** | Permission matrix khác giữa tenant | BOLA/BFLA test phải gắn tenant cụ thể |

**Không đưa giá trị secret vào scan manifest.** Lưu **tên cấu hình, revision/hash, reference** và nơi có quyền xem thay vì toàn bộ biến môi trường. Với feature flags cần ghi **trạng thái liên quan đến route/luồng thử**, đặc biệt khi có phân phối theo user/tenant.

### 7.1. “Staging giống production” phải được chứng minh ở các yếu tố liên quan

Không nên tự tuyên bố hai môi trường tương đương chỉ vì cùng code. Báo cáo nên ghi những khác biệt có ý nghĩa cho finding, ví dụ WAF chỉ bật ở production, CORS allowlist khác, cookie domain khác, DB seed là tổng hợp. Kết quả trên staging là bằng chứng cho **staging theo cấu hình đã ghi**, còn quyết định phát hành cần xác định các khoảng cách với production.

## 8. Scan run là thực thể riêng, không phải chỉ một file kết quả

Một lần quét có ít nhất:

| Trường | SAST | DAST |
|---|---|---|
| `scan_run_id` | `semgrep-pr-1042` | `zap-staging-1044` |
| `tool_name/version` | Semgrep, CodeQL, custom rules | ZAP/version, add-ons, API harness |
| `source_revision` | SHA đã checkout | SHA **được xác nhận** từ build/deployment |
| `artifact_digest` | Có thể link build tương ứng | **Quan trọng** để biết app runtime |
| `target` | Repo/module/language | Origin, context, scope, account role/tenant |
| `ruleset/config_version` | Rules, query packs, database | Scan policy, context, authentication, exclusions |
| `started_at/ended_at` | Khoảng scan | Khoảng scan và tính ổn định deployment |
| `scan_status` | completed/failed/partial | completed/blocked/partial/timed out |
| `coverage` | Paths/queries/files thực sự được quét | URLs/methods/roles/tenants/workflows |
| `report_digest` | Hash của SARIF/JSON | Hash của report/evidence đã làm sạch |

**Không đặt `completed` chỉ vì process exit 0 nếu không có coverage tối thiểu.** ZAP có thể hoàn thành spider nhưng chỉ thấy `/login`, CodeQL có thể tạo database thiếu build thành phần, Semgrep có thể bỏ qua nhiều đường dẫn theo cấu hình. Những kết quả đó phải ghi **phạm vi thực** và lý do.

## 9. Định danh finding qua nhiều lần quét

Một finding cần phân biệt:

- **Finding occurrence:** lần quan sát cụ thể trong scan X, gồm vị trí/file/URL và bằng chứng tại thời điểm đó.
- **Logical finding:** cùng vấn đề kỹ thuật/nguyên nhân gốc có thể xuất hiện ở nhiều scan/build.
- **Issue/triage record:** ticket được nhóm dùng để quyết định owner, severity, sửa lỗi, ngoại lệ, retest.

```text
finding_occurrence_id: occ-semgrep-1042-17
logical_finding_id: F-209
issue_id: SEC-381
scan_run_id: semgrep-pr-1042
source_commit: <COMMIT_SHA>
rule_id: javascript.lang.security.audit.unsafe-innerhtml
location: src/ui/preview.js:58
triage: NEEDS_REVIEW
```

Một tool result ID có thể chỉ **ổn định trong một report**, không phải định danh toàn thời gian. Vị trí `file:line` cũng thay đổi khi chèn dòng hoặc rename file. Không thể chỉ dựa vào số dòng để gộp hay đóng vấn đề.

### 9.1. Fingerprint: ổn định nhưng phải có ngữ nghĩa

Một fingerprint có thể dựa trên **rule ID, cấu trúc/đường mã, vị trí biểu tượng (symbol), source/sink hoặc đường route** và các thành phần ổn định khác. Một số công cụ tạo fingerprint sẵn; không tự giả định fingerprint của hai công cụ là so sánh trực tiếp được.

| Thay đổi giữa hai scan | Vì sao matching khó? | Cách xử lý |
|---|---|---|
| Thêm 20 dòng trước finding | Line number thay đổi | Dùng fingerprint/symbol/context |
| Rename thư mục hoặc file | Path thay đổi | Ghi rename mapping và code context |
| Refactor hàm | Data flow đổi nhưng lỗi có thể còn | Review source/sink và test |
| Đổi rule/query pack | Rule ID/severity/precision khác | Lưu version và mapping |
| Cùng sink có nhiều nguồn | Dễ gộp hai lỗi thành một | Lưu source/sink pair hoặc trace |
| DAST URL có ID động | Mỗi run có resource ID mới | Chuẩn hóa route pattern có kiểm soát và giữ actor |
| DAST multi-tenant | Cùng URL nhưng ranh giới quyền khác | Gắn tenant/role/owner và oracle |

**Mục tiêu là hỗ trợ triage, không tự hợp nhất mọi alert giống nhau.** Nếu có hai đường input khác nhau tới cùng sink, cần xem chúng là một nguyên nhân gốc hay hai lỗi độc lập. Có thể nhiều findings chung một fix, nhưng từng occurrence vẫn phải giữ bằng chứng và phạm vi.

## 10. Từ line/file của SAST đến route/runtime của DAST

SAST thường báo `src/orders/OrderController.java:42` hoặc một dataflow trace; DAST báo `POST /api/orders` kèm response. Muốn đối chiếu:

1. Xác định **route mapping** và method từ source ở commit được quét.
2. Theo controller/middleware/service tới sink nghi ngờ (SQL query, output render, authz decision).
3. Xác nhận build chứa route đó và environment có feature flag tương ứng.
4. Xác nhận DAST đã gọi **đúng method, payload, session, tenant và trạng thái nghiệp vụ**.
5. Kiểm tra phản hồi và side effect bằng fixture tổng hợp, không chỉ dựa vào status.

Ví dụ:

```java
@PostMapping("/api/orders")
ResponseEntity<OrderDto> create(
        @Valid @RequestBody CreateOrderRequest request,
        Authentication actor) {
    return ResponseEntity.status(201).body(
        orderService.create(request, actor));
}
```

Một finding CodeQL/Semgrep liên quan đến `orderService.create` chỉ kết nối được với ZAP nếu ZAP **thực sự đã gọi endpoint hợp lệ, qua auth/validation và tới nhánh được phân tích**. Nếu ZAP chỉ nhận `401` hoặc `422`, kết quả đó có thể là **coverage chưa đủ**, không phải chứng minh finding false positive.

## 11. SARIF: dữ liệu chuẩn hóa cho một phần bằng chứng SAST

**SARIF (Static Analysis Results Interchange Format)** là định dạng JSON để trao đổi kết quả static analysis. Semgrep và CodeQL có thể xuất SARIF tùy cấu hình/phiên bản. Trong một kết quả SARIF, các trường thường quan trọng gồm `runs[].tool.driver.name/version`, `runs[].results[].ruleId`, `message`, `locations`, `partialFingerprints` và thông tin liên quan. Cấu trúc cụ thể phụ thuộc công cụ và phiên bản.

Ví dụ minh họa tối giản:

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "Semgrep",
          "version": "TOOL_VERSION",
          "rules": [
            {"id": "review-sql-builder"}
          ]
        }
      },
      "results": [
        {
          "ruleId": "review-sql-builder",
          "level": "warning",
          "message": {"text": "Review construction of SQL text."},
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {"uri": "src/orders/OrderRepository.java"},
                "region": {"startLine": 42}
              }
            }
          ],
          "partialFingerprints": {
            "exampleStableId": "synthetic-fingerprint-01"
          }
        }
      ]
    }
  ]
}
```

Đây là **cấu trúc giáo dục**, không phải report được công cụ thực tạo. `version` và `$schema` minh họa SARIF 2.1.0; trường fingerprint ở đây là **giả lập**, không có ý định thay thuật toán fingerprint thực.

### 11.1. SARIF không tự mang đầy đủ deployment context

Một file SARIF chỉ có rule, vị trí và message chưa cho biết:

- Mã được lấy từ commit chính xác nào, có source dirty không?
- Binary image digest nào đã deploy?
- DAST trên staging có đi tới cùng nhánh không?
- Config/feature flag có khác giữa staging và production?
- Tài khoản/tenant nào được dùng để xác minh?

Vì vậy nên lưu **scan manifest** hoặc bản ghi ngoài SARIF liên kết bằng `scan_run_id` và hash report. Các trường `properties`/`invocations` của SARIF có thể hỗ trợ metadata, nhưng cần thực hiện nhất quán theo schema và công cụ; không dựa vào khả năng một viewer sẽ hiển thị mọi thuộc tính tùy chỉnh.

### 11.2. Ví dụ lệnh xuất report (tham khảo, không thực thi)

```bash
# Semgrep: cấu hình ruleset do dự án phê duyệt.
semgrep scan --config rules/security.yml \
  --sarif --output semgrep.sarif .

# CodeQL: giả sử database đã được tạo đúng source/build.
codeql database analyze ./codeql-db \
  ./queries/security.qls --format=sarif-latest \
  --output=codeql.sarif
```

Tên option và hỗ trợ pack/query suite phụ thuộc phiên bản CLI. **Đừng để ví dụ thay thế tài liệu công cụ và cấu hình thực tế**; khi triển khai phải pin tool/rules version, ghi source revision và xác minh database thực sự chứa code muốn phân tích.

## 12. ZAP/DAST report và giới hạn truy vết mặc định

ZAP có thể tạo báo cáo JSON/HTML/XML/SARIF qua các cơ chế và add-on phù hợp phiên bản. Một alert thường có URL, method/parameter (nếu có), rule/plugin ID, risk/confidence và phần bằng chứng. **Không nên giả định report tự mang Git SHA hoặc artifact digest** — ZAP kiểm tra endpoint, không biết pipeline nào dựng server.

### 12.1. Đọc một DAST finding đúng ngữ cảnh

```text
scan_run_id          = zap-staging-1044
target_origin        = https://staging.example.test
deployment_id        = deploy-staging-1042
image_digest         = sha256:<IMAGE_DIGEST>
environment_revision = cfg-51
actor                = synthetic-customer-a
tenant               = tenant-blue
method               = GET
route_pattern        = /api/orders/{id}
request_path         = /api/orders/order-a-synthetic
alert_rule_id        = <ZAP_RULE_ID>
risk                 = Medium (tool's provisional label)
evidence_ref         = sanitized-evidence-17
```

**Risk label của scanner là điểm khởi đầu triage, không thay chính sách nghiệp vụ.** Nếu một alert nói có nguy cơ đọc dữ liệu chéo người dùng, cần dùng **hai account/tenant với fixture và oracle** để xác nhận. `200` trên đơn của chủ sở hữu có thể hoàn toàn đúng, trong khi `200` trả đơn người khác là lỗi BOLA.

### 12.2. DAST có thể kiểm thử nhiều phiên bản trong một lần chạy

Nếu canary, blue/green hoặc deployment tự động thay đổi trong lúc scan, gắn **một digest duy nhất cho toàn report** có thể sai. Phải:

- Cố định deployment/route trước scan, hoặc
- Ghi request-level deployment identity và phân tách findings theo phiên bản.

Khi không phân biệt được, đặt **`TARGET_VERSION_UNVERIFIED`** và không dùng kết quả ấy để chặn/thông qua một artifact cụ thể bằng tuyên bố chắc chắn.

## 13. Tạo manifest liên kết kết quả: ví dụ JSON

Một manifest có thể được hệ thống CI tạo cùng report. Ví dụ sau **chỉ là schema nội bộ minh họa**, không phải chuẩn chung của Semgrep/CodeQL/ZAP:

```json
{
  "schemaVersion": "1.0",
  "service": "DEVSECOPS_SAST_DAST",
  "source": {
    "repository": "git.example.test/training/orders-api",
    "commit": "<FULL_GIT_COMMIT_SHA>",
    "treeState": "clean",
    "module": "services/orders-api"
  },
  "build": {
    "runId": "ci-run-1042",
    "artifactType": "oci-image",
    "artifactDigest": "sha256:<IMAGE_DIGEST>",
    "provenanceRef": "attestations/ci-run-1042"
  },
  "deployment": {
    "id": "deploy-staging-1042",
    "environment": "staging-isolated",
    "configRevision": "cfg-51",
    "artifactDigest": "sha256:<IMAGE_DIGEST>",
    "rolloutVerified": true
  },
  "scan": {
    "id": "zap-staging-1044",
    "tool": "OWASP ZAP",
    "toolVersion": "<ZAP_VERSION>",
    "targetOrigin": "https://staging.example.test",
    "startedAt": "2026-11-10T08:00:00Z",
    "endedAt": "2026-11-10T08:15:00Z",
    "scopeRevision": "scope-07",
    "actorFixtureVersion": "fixtures-12",
    "status": "completed",
    "reportPath": "reports/zap.json",
    "reportSha256": "<REPORT_SHA256>"
  }
}
```

Các thời điểm và ID đều **giả định**. Trường `artifactDigest` giúp đối chiếu build–deployment; `reportSha256` giúp phát hiện report bị thay đổi sau khi manifest ghi. **Hash không thay thế chữ ký số, quyền truy cập hoặc attestation** nếu kẻ tấn công có thể sửa cả manifest lẫn report.

### 13.1. Không nhúng dữ liệu bí mật

Manifest **không được** chứa JWT, cookie, password, refresh token, database URL có mật khẩu, private customer data hoặc full request body nhạy cảm. Chỉ lưu tham chiếu tới secret/config version khi cần, và bảo vệ report/evidence bằng quyền truy cập và retention policy.

## 14. Nguyên tắc ghép báo cáo và manifest

Một công cụ đọc báo cáo nội bộ nên kiểm tra trước khi import:

1. **Manifest schema version** hỗ trợ và đúng service/module.
2. **Report hash** khớp bytes report được đọc.
3. **Source commit** trùng commit được checkout hoặc provenance record.
4. **Artifact digest build/deployment** khớp và còn tra cứu được.
5. **Deployment status** đủ ổn định trong thời gian DAST (nếu là DAST).
6. **Tool/ruleset và scope** phù hợp với policy gate.
7. **Start/end timestamps** hợp lý với deployment window.
8. **Scan status và coverage** đạt tiêu chí tối thiểu.

Nếu một điều kiện không xác minh được, **không đoán cho khớp**: chuyển `NEEDS_REVIEW` hoặc `BLOCKED` theo mức độ ảnh hưởng và loại quyết định.

### 14.1. Pseudocode validate manifest

```python
# Pseudocode: build_record và deployed_state là dữ liệu từ các hệ thống
# có quyền tin cậy phù hợp; file_hash được tính từ bytes report thực tế.
def validate_scan_binding(manifest, build_record, deployed_state, file_hash):
    source = manifest["source"]
    build = manifest["build"]
    deployment = manifest["deployment"]
    scan = manifest["scan"]

    if source["commit"] != build_record["sourceCommit"]:
        raise ValueError("BLOCKED: source commit mismatch")
    if source["treeState"] != "clean":
        raise ValueError("BLOCKED: source tree is not reproducible")
    if build["artifactDigest"] != build_record["artifactDigest"]:
        raise ValueError("BLOCKED: build artifact mismatch")
    if deployment["artifactDigest"] != deployed_state["artifactDigest"]:
        raise ValueError("BLOCKED: deployed digest mismatch")
    if not deployment["rolloutVerified"]:
        raise ValueError("BLOCKED: rollout not verified")
    if scan["reportSha256"] != file_hash:
        raise ValueError("BLOCKED: report integrity mismatch")
    if scan["status"] != "completed":
        raise ValueError("BLOCKED: scan not completed")

    return True
```

Đây **không phải script chạy độc lập**: chưa có cách xác thực record, đồng hồ, chữ ký, multiple replicas, scan coverage và truy vấn hệ thống deploy. Mục tiêu là chỉ rõ logic **fail closed khi dữ liệu không khớp**, không phát sinh một “PASS” từ giá trị trường tự khai trong manifest.

## 15. Fingerprint và baseline: phân biệt lỗi mới, cũ và đã sửa

Khi so hai báo cáo, chỉ so số lượng findings là rất dễ sai. Một bản SAST từ commit mới có thể:

- Chuyển finding sang file khác sau refactor.
- Bắt đầu quét thêm package trước đó bị exclude.
- Nâng rule pack nên phát hiện mới dù code không đổi.
- Tự thay severity hoặc confidence.
- Bỏ qua code do build database không đủ.

| Trạng thái phân tích | Điều kiện cần | Không được suy luận từ |
|---|---|---|
| **NEW** | Finding mới xuất hiện trong cùng phạm vi/ruleset hoặc được xác nhận mới theo baseline policy | Chỉ thấy line mới |
| **EXISTING** | Cùng nguyên nhân gốc qua các scan tương đương | Chỉ có cùng rule ID |
| **FIXED** | Đã sửa và retest trên build chứa fix với coverage đủ | Chỉ thấy finding biến mất khỏi report |
| **REOPENED** | Sau một lần xác minh đã sửa, lỗi tái xuất hiện và được xác minh | Chỉ thấy một alert giống tên |
| **NOT_ASSESSED** | File/endpoint/actor không còn trong scope hoặc scan không phủ | “Không thấy alert” |
| **BLOCKED** | Không có môi trường/build/session/scan hoàn chỉnh để kết luận | Pipeline artifact được tạo thành công |
| **ACCEPTED_RISK** | Ngoại lệ có phê duyệt, phạm vi và hạn hết hiệu lực | Tag “ignore” không có review |

**Điều kiện so sánh hợp lý:** source/build cùng lineage, công cụ/ruleset có thể đối chiếu, scope tương tự, cùng policy/actor với DAST. Nếu rule mới được bật, finding có thể là **newly detected** chứ không phải **newly introduced**. Hai khái niệm nên tách trong dashboard.

### 15.1. Baseline cần chứa metadata

```yaml
# Ví dụ mô hình baseline nội bộ, không phải config công cụ cụ thể.
baseline:
  scan_id: sast-main-1030
  source_commit: "<BASELINE_COMMIT>"
  ruleset_revision: security-rules-17
  scope_revision: src-scope-4
  tool_version: "<SEMGREP_VERSION>"
comparison:
  scan_id: sast-pr-1042
  source_commit: "<PR_COMMIT>"
  ruleset_revision: security-rules-17
  scope_revision: src-scope-4
  tool_version: "<SEMGREP_VERSION>"
```

`<SEMGREP_VERSION>` là placeholder minh họa; trong cấu hình dự án cần ghi phiên bản chính xác do CI thu thập tự động. Nếu baseline và current khác ruleset/scope, dashboard phải chú thích phép so sánh **không hoàn toàn tương đương**.

## 16. Không gộp finding chỉ vì hai công cụ cùng gọi tên lỗ hổng

Semgrep/CodeQL và ZAP có thể báo SQL Injection hoặc XSS ở cùng khu vực, nhưng chúng đo **những bằng chứng khác nhau**.

| Thuộc tính | SAST | DAST |
|---|---|---|
| Đối tượng | Source/code representation | Runtime endpoint/HTTP/browser |
| Evidence | Pattern/dataflow/taint, file/line/symbol | Request/response/behavior, URL/parameter |
| Version | Commit/source DB | Image/build/deployment + config |
| Coverage | Paths/files/queries | URLs/methods/roles/states |
| False positive | Rule không hiểu guard/sanitizer/path | Thông báo scanner thiếu nghiệp vụ, phản hồi giả |
| False negative | Thư viện/flow không được model | Route chưa tới, payload/fixture sai, auth thất bại |

### 16.1. Ma trận tương quan kết quả

| SAST | DAST | Kết luận hợp lý |
|---|---|---|
| Có alert | Có hành vi lỗi và cùng build | Bằng chứng mạnh để triage lỗi thực |
| Có alert | Không tái hiện, runtime khác commit | **Không thể** kết luận false positive của SAST |
| Có alert | Không tái hiện, build đúng nhưng route chưa phủ | **Coverage gap**, cần thiết kế lại test |
| Có alert | DAST có request hợp lệ, guard ngăn lỗi | Xem code guard và bối cảnh, có thể false positive |
| Không alert | DAST xác minh lỗi | Lỗi runtime thực; rà soát SAST model/rules/coverage |
| Không alert | Không alert, cả hai chạy đủ phạm vi | Không có phát hiện trong phạm vi test; **không chứng minh tuyệt đối an toàn** |

Không nên dùng logic `SAST alert ID == DAST alert ID`. Cần ghép qua **source–sink/route/parameter, build identity, actor/tenant và evidence**, có review cho những trường hợp mơ hồ.

## 17. Ví dụ theo thời gian: vì sao phải giữ ba mốc commit và build

Một ca giả định:

| Thời điểm | Sự kiện | Bản cần ghi |
|---|---|---|
| T1 | Developer push commit `c1` có SQL query xây chuỗi | SAST `s1` quét `c1`, tạo finding `F-209` |
| T2 | CI build image `digest-d1` từ `c1` | Build run `b1` |
| T3 | Staging deploy `digest-d1` | Deployment `deploy-d1` |
| T4 | ZAP quét staging, xác minh lỗi trên fixture | Scan `z1` gắn `digest-d1` |
| T5 | Developer sửa ở commit `c2` | SAST `s2` quét `c2` |
| T6 | Build image `digest-d2`, nhưng staging vẫn chạy `d1` | DAST chạy lúc này **không chứng minh** `d2` |
| T7 | Staging deploy `digest-d2`, rollout verified | Deployment `deploy-d2` |
| T8 | ZAP `z2` retest cùng tình huống trên `d2` | Xác minh fix hoặc phát hiện còn lỗi |

**Điểm dễ sai:** ở T6, nếu reviewer nhìn thấy “ZAP còn finding” rồi mở lại bug của `c2` mà không kiểm tra deployment, họ đã **gán bằng chứng của d1 cho d2**. Ngược lại, ở T5 nếu SAST không còn finding nhưng ZAP chưa retest `d2`, không nên đóng issue loại cần DAST verification.

```mermaid
timeline
    title Một lỗi qua source, build và deployment
    T1 : SAST s1 trên c1 phát hiện F-209
    T2 : Build d1 từ c1
    T3 : Deploy d1 lên staging
    T4 : DAST z1 xác minh trên d1
    T5 : Fix commit c2 và SAST s2
    T6 : Staging còn d1, chưa retest fix
    T7 : Deploy d2 từ c2
    T8 : DAST z2 retest trên d2
```

**Đóng finding:** chỉ khi chính sách yêu cầu đã được thỏa (code fix + build đúng + DAST retest nếu cần), có evidence rõ và không còn đường khai thác trong phạm vi đã xác minh. Nếu không thể triển khai để retest, trạng thái có thể là **FIXED_IN_SOURCE / AWAITING_DEPLOYMENT_VERIFICATION**, không báo “runtime verified fixed”.

## 18. Vị trí file thay đổi: cách giữ nguyên lịch sử điều tra

Một finding trong `src/auth/LoginController.java:88` ở commit `c1` có thể chuyển sang `src/security/AuthService.java:121` ở `c2`. Nếu chỉ so `file:line`, hệ thống có thể tạo một finding mới và đóng finding cũ mặc dù **nguyên nhân gốc còn nguyên**.

Một phương pháp:

1. Lưu **occurrence tại scan gốc** nguyên vẹn.
2. Đối chiếu fingerprint do scanner cung cấp và code context.
3. Dùng Git diff/rename mapping để xác định symbol được di chuyển.
4. Theo dataflow tới sink/guard còn tồn tại.
5. Cập nhật **logical_finding_id** khi reviewer xác minh cùng vấn đề; không sửa lịch sử occurrence.
6. Khi thật sự là vấn đề khác, tạo finding riêng và ghi quan hệ `related_to` hoặc `same_root_cause`.

### 18.1. DAST URL có ID động

`GET /api/orders/order-a-001` và `GET /api/orders/order-b-321` có cùng route pattern `/api/orders/{id}` nhưng **khác actor và owner**. Không chuẩn hóa bỏ thông tin role/tenant rồi kết luận mọi instance tương đương. Với BOLA/IDOR, **quan hệ actor–resource** là phần cốt lõi của evidence.

### 18.2. SARIF fingerprint không phải tiêu chuẩn duy nhất

Các tool có thể tạo `partialFingerprints` khác nhau; một công cụ sau nâng cấp có thể đổi thuật toán. Hệ thống triage cần ghi **tool/ruleset version** và chấp nhận việc một số matches phải do người có chuyên môn xác minh. Không xóa issue lịch sử do fingerprint không còn khớp.

## 19. Quy tắc triage false positive và suppressions có thời hạn

**False positive** cần gắn với **một giả định kỹ thuật đã được chứng minh sai** ở **một phạm vi nhất định**. Ví dụ Semgrep báo thiếu kiểm tra quyền ngay trong controller, nhưng policy được thực thi ở service/filter trước sink; phải chỉ rõ đường code và test.

**Không nên dùng suppressions rộng vô thời hạn** vì sẽ che lỗi mới sau refactor. Một suppression có thể lưu:

```yaml
# Ví dụ quyết định triage nội bộ, không phải syntax suppressions công cụ.
logical_finding_id: F-209
decision: FALSE_POSITIVE
reason: Guard trong service xác minh owner và tenant trước repository.
reviewed_source_commit: "<REVIEWED_COMMIT>"
affected_scope:
  route: "GET /api/orders/{id}"
  module: "services/orders-api"
reviewer: "appsec-reviewer"
evidence_ref: "reviews/F-209-synthetic-evidence"
expires_on: "2027-01-31"
recheck_triggers:
  - guard_changed
  - ruleset_changed
  - dataflow_model_updated
```

Đối với **accepted risk**, cần owner có thẩm quyền, lý do kinh doanh, kiểm soát bù trừ, thời hạn và link finding/source/build. Một tag `ignore` không có phê duyệt **không biến lỗi thành an toàn**.

### 19.1. Phân biệt retest scope

- Nếu sửa code `c2` nhưng staging chưa deploy, suppression cho runtime finding **không được** tự mở rộng sang `d2`.
- Nếu một rule đổi ID, cần rà soát mapping; không “reset” historical risk.
- Nếu đổi tenant/role hoặc bật feature flag, cần test các biến thể có ảnh hưởng.
- Nếu finding biến mất vì endpoint bị exclude, đó là **NOT_ASSESSED**, không phải FIXED.

## 20. Dữ liệu provenance phải có tính toàn vẹn và phân quyền

Để một bản ghi dùng cho quyết định phát hành đáng tin:

| Kiểm soát | Mục đích |
|---|---|
| **Immutable build artifact/digest** | Biết byte nào được phát hành |
| **CI provenance/attestation** | Liên kết artifact với revision, workflow và builder |
| **Report checksum** | Nhận biết report bị sửa ngoài ý muốn |
| **Storage quyền hạn chế** | Không cho sửa kết quả/giấu finding trái quy trình |
| **Audit trail append-only** | Theo dõi thay đổi severity, owner, suppression và quyết định |
| **Clock/timestamp có timezone** | So scan window với rollout và config changes |
| **Retention policy** | Giữ đủ bằng chứng cho audit nhưng giảm dữ liệu nhạy cảm |
| **Data minimization/redaction** | Không đưa credential/PII vào báo cáo |

**Hash không đồng nghĩa chữ ký hay tính xác thực.** Người có quyền sửa cả report và manifest có thể tính lại hash. Khi yêu cầu assurance cao, dùng hệ thống attestation/chữ ký và quyền kiểm soát build/report theo chính sách. Không cần phát minh format bảo mật mới nếu tổ chức đã có hệ thống provenance đáng tin.

### 20.1. Dữ liệu an toàn để lưu

Nên lưu rule ID, line/symbol, URL route pattern, **marker tổng hợp**, response status, policy decision, artifact digest, config revision và các mã tham chiếu. Không lưu bearer token, cookie, signed download URL còn hiệu lực, body thực chứa dữ liệu người dùng, secrets hoặc thông tin nội bộ không cần thiết.

Với DAST HTTP evidence, thay `Authorization`/`Cookie` bằng placeholder và loại bỏ phần body nhạy cảm. Nếu phải giữ raw evidence để điều tra theo chính sách, đặt trong kho có quyền truy cập hạn chế và TTL rõ ràng; public CI artifact chỉ chứa phần đã làm sạch.

## 21. Thiết kế pipeline CI/CD có ràng buộc phiên bản

Một chuỗi CI/CD nên tạo và đối chiếu manifest ở những thời điểm có bằng chứng:

```mermaid
flowchart TD
    A["Checkout commit sạch + source SHA"] --> B["SAST Semgrep/CodeQL"]
    A --> C["Build + publish immutable image digest"]
    B --> D["Gắn SAST report với source SHA và ruleset"]
    C --> E["Record build provenance"]
    E --> F["Deploy digest lên isolated staging"]
    F --> G{"Rollout và config revision xác minh?"}
    G -- "Không" --> X["BLOCKED: không chạy/không công nhận DAST gate"]
    G -- "Có" --> H["DAST ZAP + API tests với synthetic fixtures"]
    H --> I["Record scan manifest + report digest"]
    D --> J["Correlation SAST/DAST trên commit-digest-deploy"]
    I --> J
    J --> K{"Coverage, identity, security gate đạt?"}
    K -- "Không" --> L["FAIL/NEEDS_REVIEW/BLOCKED, owner + evidence"]
    K -- "Có" --> M["Release decision + immutable audit trail"]
```

### 21.1. Pseudocode pipeline (không phải cấu hình CI chạy trực tiếp)

```yaml
# Workflow contract minh họa, không phải YAML của CI provider cụ thể.
workflow: security-evidence
source:
  checkout: exact_commit
  require_clean_tree: true
stages:
  - name: sast
    tools: [Semgrep, CodeQL]
    emit: [source_sha, ruleset_version, sast_report, sast_report_sha256]
  - name: build
    emit: [build_run_id, source_sha, artifact_digest, provenance_reference]
  - name: deploy_staging
    input: artifact_digest
    require_rollout_verified: true
    emit: [deployment_id, image_digest, config_revision]
  - name: dast
    tools: [OWASP_ZAP, authorization_api_tests]
    target: approved_isolated_staging
    require_exact_deployed_digest: true
    fixtures: synthetic_only
    emit: [dast_report, report_sha256, scan_run_id, coverage]
  - name: correlate
    require_source_and_artifact_binding: true
    require_report_integrity: true
    gate_policy: security-policy-rev-12
```

Chuyển pseudo workflow này sang GitHub Actions, GitLab CI, Jenkins hoặc hệ thống nội bộ phù hợp. **Không coi tên step trong YAML là một lệnh có thể chạy**. Khi triển khai, pin tool/action versions được phê duyệt và chỉ dùng credential thử lấy từ secret manager; không nhúng token vào repo.

### 21.2. Ranh giới giữa pipeline và môi trường thực

CI có thể nhận build digest và tạo deployment manifest, nhưng nếu không xác minh trạng thái runtime thì vẫn có nguy cơ **deploy request thành công, service đang chạy bản cũ**. Vì vậy DAST gate cần **runtime preflight** kết hợp record từ deployment controller/registry, không chỉ đọc biến môi trường do một step trước tạo.

## 22. Security gate: đúng đối tượng trước, đúng mức rủi ro sau

Một release gate nên xét theo thứ tự:

1. **Identity gate:** source SHA, build digest, deployed digest và scan target có liên kết đáng tin không?
2. **Environment gate:** deployment đã ổn định? config/flags, URL và actor/tenant có đúng yêu cầu?
3. **Coverage gate:** SAST đã phân tích những module/rules nào; DAST đã chạm những route/workflow nào?
4. **Evidence gate:** report chưa bị sửa, scan hoàn tất, findings có đủ dữ kiện, false positives được duyệt?
5. **Risk gate:** có lỗi mức chặn được xác minh và chưa sửa/accepted risk hợp lệ không?

| Trạng thái | Khi nào dùng | Ví dụ |
|---|---|---|
| **PASS** | Đúng build, đúng env, đủ test, không có lỗi mức chặn theo policy | SAST/DAST khớp digest, coverage đạt |
| **FAIL** | Lỗi thực hoặc vi phạm bắt buộc được chứng minh | DAST cross-tenant leakage trên digest mục tiêu |
| **NEEDS_REVIEW** | Cảnh báo/đối chiếu còn thiếu ngữ nghĩa hoặc confidence | Hai findings có thể cùng root cause nhưng chưa rõ |
| **BLOCKED** | Không thể xác nhận đối tượng, tiền điều kiện hoặc kết quả scan | Deploy digest không khớp, ZAP scan bản cũ |
| **NOT_ASSESSED** | Phạm vi không được kiểm thử trong lần chạy | API chỉ có admin role nhưng không được xác thực |
| **ACCEPTED_RISK** | Ngoại lệ có phê duyệt và hạn theo policy | Finding cụ thể được theo dõi tới ngày hết hạn |

Các nhãn trên là **taxonomy minh họa của tổ chức**; không phải trạng thái mặc định của mọi công cụ. Một gate không được gán **PASS** chỉ vì “không thấy new alerts” khi chưa biết source/config/scan window.

## 23. Khi nào được đóng một finding?

Một finding có thể trải qua:

```text
DETECTED
  → TRIAGED
    → CONFIRMED
      → FIX_IN_SOURCE (commit c2)
        → BUILT (digest d2)
          → DEPLOYED (staging deployment k2)
            → RETESTED (SAST/DAST theo policy)
              → FIXED_VERIFIED
```

Những trạng thái này không bắt buộc tuyến tính: finding có thể `FALSE_POSITIVE` sau review, `ACCEPTED_RISK` theo phê duyệt, `BLOCKED` khi không retest được hoặc `REOPENED` sau phát hiện lại. **Lưu lịch sử trạng thái** thay vì ghi đè một trường `status` không có dấu vết.

### 23.1. “Sửa ở source” khác “đã sửa trên môi trường”

- **FIX_IN_SOURCE:** commit được review có thay đổi dự kiến; chưa chứng minh bản triển khai sử dụng nó.
- **VERIFIED_SAST_FIXED:** công cụ tĩnh không còn finding tại commit mới với coverage tương đương và review hợp lý.
- **VERIFIED_RUNTIME_FIXED:** DAST/API test trên **artifact chứa fix** và environment phù hợp không còn tái hiện vấn đề theo cùng oracle.
- **RELEASE_APPROVED:** điều kiện quality/security/ops theo chính sách phát hành đã đạt.

Không tự suy một trạng thái kéo theo tất cả trạng thái kia.

## 24. Bài thực hành: tìm lỗi trong chuỗi evidence

Một nhóm có những bản ghi tổng hợp:

```text
R1 Semgrep:
   source_commit = c111
   rule = sql-string-concat
   finding = F-209
   status = alert

R2 Build:
   source_commit = c222
   image_digest = digest-d222
   build_run_id = b222

R3 Deployment staging:
   image_digest = digest-d111
   config_revision = cfg-09
   rollout = complete

R4 ZAP:
   target = https://staging.example.test
   scan_id = z104
   claimed_image_digest = digest-d222
   source_commit_from_ci = c222
   result = 0 matching alerts

R5 Security ticket:
   F-209 marked FIXED
   evidence = R4
```

### 24.1. Nhiệm vụ

1. Chỉ ra ít nhất **hai mâu thuẫn** trong R1–R5.
2. R4 có chứng minh c222/d222 đã được kiểm thử bằng DAST không? Vì sao?
3. Cần hỏi deployment controller/registry và runtime những gì trước khi dùng báo cáo ZAP?
4. Nếu F-209 ở c111 biến mất khỏi Semgrep khi scan c222, kết luận nào đã có và kết luận nào còn thiếu?
5. Đề xuất các trạng thái cho R4 và ticket F-209 cho tới khi retest.
6. Viết quy trình đưa `digest-d222` lên staging cô lập, xác minh rollout và tạo scan manifest đúng.
7. Thiết kế phép thử regression với fixture tổng hợp và oracle rõ.
8. Nêu cách ngăn pipeline tái diễn lỗi liên kết này.

### 24.2. Hướng giải

- **R1** là SAST trên `c111`, trong khi **R2** là build của `c222`; không thể tự khẳng định cảnh báo ở c111 còn/không còn ở c222 nếu thiếu kết quả SAST tương ứng.
- **R3** ghi deployment staging thực chạy `digest-d111`; R4 tự ghi `digest-d222` từ biến CI nhưng **không có runtime verification**. Mâu thuẫn khiến R4 **không chứng minh d222 đã được quét**.
- R5 đánh dấu FIXED chỉ vì R4 không có alert là không đủ: **wrong target**, thêm khả năng ZAP không đủ coverage. Cần chuyển ticket về `AWAITING_RUNTIME_RETEST`/`BLOCKED` theo quy trình.
- Để xác minh sửa: deploy `digest-d222` từ build provenance gắn `c222`, chờ tất cả replica cùng digest, kiểm tra config/feature flags, dùng API fixture đúng quyền, chạy lại SAST/DAST nếu chính sách yêu cầu và lưu report hash.
- Release gate phải **từ chối báo cáo** khi claim digest không khớp deployment controller, khi scan chạy giữa rollout hoặc thiếu bằng chứng target.

## 25. Gherkin cho các điều kiện truy vết quan trọng

```gherkin
Feature: Liên kết findings với đúng commit và deployment

  Scenario: Chỉ chấp nhận DAST scan trên artifact được triển khai
    Given CI đã build image digest d222 từ commit c222
    And staging deployment controller xác nhận image digest d222
    And rollout đã hoàn thành trên các replica mục tiêu
    When pipeline bắt đầu DAST trên staging
    Then scan manifest ghi d222, c222, deployment ID và config revision
    And scan report có checksum trùng manifest

  Scenario: Không đóng finding khi DAST quét sai build
    Given finding F-209 được sửa ở commit c222
    And staging vẫn chạy image digest d111
    When ZAP scan staging không phát hiện lỗi cũ
    Then pipeline đánh dấu runtime verification là BLOCKED
    And ticket F-209 không được đóng dưới trạng thái FIXED_VERIFIED

  Scenario: Không coi finding biến mất vì thiếu coverage là đã sửa
    Given baseline từng kiểm tra route POST /api/orders
    And lần DAST hiện tại chỉ crawl được trang login
    When báo cáo không có alert của route đó
    Then route được ghi NOT_ASSESSED
    And release gate không tự coi finding đã FIXED

  Scenario: Từ chối report thay đổi ngoài manifest
    Given manifest đã ghi hash của báo cáo SARIF
    When import job đọc report có checksum khác
    Then import bị BLOCKED
    And sự kiện được ghi audit để điều tra

  Scenario: Chỉ gộp findings sau khi xác minh cùng nguyên nhân
    Given SAST finding gắn code sink tại commit c222
    And DAST finding gắn endpoint trên image digest d222
    When người triage xác nhận route, source-sink và điều kiện quyền tương ứng
    Then hai occurrence có thể liên kết tới một logical finding
    And bằng chứng riêng của từng scan vẫn được giữ lại
```

Các acceptance criteria cần test harness triển khai theo CI/deployment provider của dự án. Không thể chỉ dùng text `source_commit=c222` trong một file tự khai để xác thực provenance.

## 26. Checklist triển khai và đọc báo cáo

- [ ] Đã lưu **Git SHA đầy đủ**, branch/tag chỉ dùng làm metadata bổ sung.
- [ ] Source checkout sạch, có ghi submodule/generated/dependency inputs theo nhu cầu.
- [ ] Mỗi build có **build_run_id** và **artifact digest bất biến**.
- [ ] Có record provenance liên kết source commit với artifact, không chỉ image label/tag.
- [ ] Deployment ID và digest **được đối chiếu bằng trạng thái runtime/registry/controller**, không tin riêng biến CI.
- [ ] Rollout/canary/blue-green được kiểm soát; nếu nhiều digest, phân tách scan tương ứng.
- [ ] Environment config revision, feature flags và schema version liên quan được ghi.
- [ ] SAST scan ghi tool/rule/query version, files/modules quét, commit và report hash.
- [ ] CodeQL database/source build đúng version, không bỏ qua file quan trọng ngoài ý muốn.
- [ ] Semgrep ruleset và exclusions có version; thay rule không bị hiểu nhầm là thay code.
- [ ] DAST scan ghi origin, thời gian, scope/context, user/role/tenant fixtures và target deployment.
- [ ] ZAP report được liên kết với runtime identity bằng manifest/attestation, không chỉ URL.
- [ ] Findings có **occurrence ID** và **logical ID**; file:line không phải fingerprint duy nhất.
- [ ] DAST URL có ID động được lưu route pattern nhưng **không xóa bối cảnh quyền**.
- [ ] SAST/DAST được đối chiếu dựa trên route, source–sink, build và evidence, không chỉ tên alert.
- [ ] Baseline có source/ruleset/scope version và giải thích “newly detected” khác “newly introduced”.
- [ ] Finding biến mất do scan thiếu coverage được ghi **NOT_ASSESSED/BLOCKED**, không gắn FIXED.
- [ ] False-positive/suppression có phạm vi, người phê duyệt, lý do và hạn rà soát.
- [ ] Đã phân biệt **FIX_IN_SOURCE**, **DEPLOYED** và **VERIFIED_RUNTIME_FIXED**.
- [ ] Report checksum, access control, audit trail và retention được áp theo nhu cầu.
- [ ] Không lưu secrets, cookie, bearer token, raw PII, signed URL còn hiệu lực vào báo cáo.
- [ ] CI kiểm tra source SHA–artifact digest–deployment–scan run **trước risk gate**.
- [ ] Có bài test retest bằng fixture tổng hợp, đúng actor/tenant và oracle trước–sau.
- [ ] Mỗi quyết định PASS/FAIL/NEEDS_REVIEW/BLOCKED có owner và evidence được lưu.

## 27. Tổng kết

**Giữ liên kết giữa phát hiện, commit, phiên bản ứng dụng và môi trường** là điều kiện để kết quả SAST/DAST có thể được **tin cậy, tái hiện và dùng cho quyết định phát hành**. Một finding có thể đúng nhưng bị gắn nhầm bản build; một lỗi có thể biến mất khỏi báo cáo do thiếu coverage chứ không phải vì đã sửa; một DAST scan có thể vẫn trỏ vào deployment cũ trong khi CI đã tạo image mới.

Trong **DEVSECOPS_SAST_DAST**, dùng **Semgrep/CodeQL** để giữ dấu vết source revision, rule/query pack và đường code; dùng **OWASP ZAP cùng API/browser tests** để giữ bằng chứng runtime trên **đúng artifact, deployment và config revision**. Gắn báo cáo vào scan manifest, dùng digest và provenance, phân biệt occurrence với logical finding, so baseline đúng phạm vi, retest bản sửa trên môi trường được xác nhận và thực thi **identity/coverage gates trước security severity gate**. **Chỉ đóng một vấn đề khi có bằng chứng cho đúng bản đã sửa và đúng hành vi đã kiểm chứng — không phải chỉ khi một alert không còn xuất hiện.**
