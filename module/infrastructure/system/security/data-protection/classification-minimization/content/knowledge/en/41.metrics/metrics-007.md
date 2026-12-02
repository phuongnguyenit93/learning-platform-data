# Public exposure count

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa **Public exposure count** (số lượng điểm/tài sản phơi lộ công khai) theo một **đơn vị đếm, phạm vi, thời điểm, điều kiện xác minh và chính sách phân loại dữ liệu** cụ thể; không dùng “public” theo cảm tính.
- Phân biệt **publicly reachable**, **publicly accessible without authorization**, **intended public**, **unauthorized public exposure**, **sensitive exposure**, **suspected exposure** và **confirmed disclosure/exfiltration**.
- Xây **inventory** về API endpoints, object storage, CDN, static sites, public links, backups, logs/telemetry, SaaS shares, datasets, model artifacts và metadata; gắn với **classification, purpose, source lineage, owner và retention**.
- Tính **unique exposed assets**, **exposed paths**, **episodes**, **new/fixed/reopened exposure**, **time-to-contain**, **coverage**, **unknown count** mà không đếm trùng cùng một dữ liệu ở nhiều nơi.
- Xây các công thức có mẫu số rõ, biết khi nào nên dùng **stock tại thời điểm T** và khi nào nên dùng **flow trong kỳ**, tránh cộng các snapshots thành “số sự cố”.
- Liên kết public exposure với **data minimization, field-level classification, masking, access control, retention, deletion, backups, production copies và third-party sharing**, nhưng không tự đồng nhất số tài sản với số người bị ảnh hưởng.
- Thiết kế **detection và verification** an toàn: cloud policy evaluation, authorization-aware test, passive configuration review, synthetic canary, sampling có quyền và giới hạn của DLP/HTTP status/robots.txt.
- Xác định thứ tự ưu tiên và escalation dựa trên **mức độ dữ liệu, khả năng truy cập, thời gian, phạm vi recipients, khả năng sao chép và độ chắc chắn của evidence**, không chạy theo một chỉ số tổng hợp duy nhất.
- Viết **YAML metric contract, JSON Schema, PostgreSQL SQL, Python aggregation/tests và Java/Spring Boot boundary pseudocode** để chuẩn hóa thu thập, chống trùng và theo dõi thay đổi.
- Phân biệt **containment executed** với **verified no-longer-public**, kiểm CDN/versions/replicas/logs/backup/subprocessors và báo cáo **VERIFIED/PENDING/UNKNOWN** đúng giới hạn.
- Thiết kế dashboard, SLO/alerting, quality gates, incident response, bộ test positive/negative, case study và bài tự kiểm tra mà không dùng dữ liệu production thật làm test fixture.

Bài thuộc chương **Metrics** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng dẫn xây dựng chính sách phân loại và tối thiểu hóa dữ liệu qua kiểm kê, nhãn nhạy cảm, mục đích và phạm vi chia sẻ; ứng dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu thử nghiệm trong suốt vòng đời. **Public exposure count** là một chỉ số an toàn dữ liệu quan trọng để phát hiện và đo lường những tài sản hoặc đường truy cập mà dữ liệu có thể ra ngoài phạm vi được duyệt. Nó cần được **định nghĩa chặt, đo có nguồn và diễn giải cùng coverage**, nếu không dashboard có thể hiển thị “0 phơi lộ” trong khi các buckets/links/SaaS/backup chưa từng được kiểm.

> **Nguyên tắc:** Không được suy “dữ liệu đã bị đọc” từ việc cấu hình có thể mở công khai; cũng không được suy “dữ liệu chưa từng lộ” chỉ vì hiện tại URL trả 403. Hãy tách **trạng thái truy cập, tính nhạy cảm của nội dung, bằng chứng thực tế và khoảng thời gian**.

## 1. Public exposure count là gì?

**Public exposure count** được định nghĩa như một phép đếm có kiểm soát số tài sản, đối tượng chia sẻ hoặc đường truy cập thuộc phạm vi quản lý có trạng thái **công khai ngoài điều kiện cho phép** trong một mốc hoặc khoảng thời gian xác định.

Một định nghĩa hoạt động tham khảo:

> Số lượng **assetRef duy nhất** có **ít nhất một đường truy cập từ principal không được ủy quyền**, hoặc đường truy cập public trái chính sách, **được xác nhận đang hiệu lực tại thời điểm chụp T** trong tập tài sản giám sát. Mỗi asset chỉ đếm một lần trong chỉ số chính; các đường phơi lộ được ghi bằng chỉ số phụ.

Định nghĩa này cố ý đưa điều kiện *“trái chính sách”*: một trang brochure được phê duyệt công khai là **intended public**, không phải phát hiện phơi lộ sai, dù vẫn có thể xuất hiện trong một chỉ số kiểm kê “public assets”. Ngoài ra, người vận hành có thể cần một metric khác cho **sensitive assets with confirmed public accessibility**, ngay cả khi có cơ chế publication review không đúng.

### Không có một cách đếm duy nhất cho mọi tổ chức

Có thể duy trì nhiều metrics khác nhau:

- **All publicly reachable assets** — mọi asset có route công khai, kể cả public được chủ định.
- **Unauthorized publicly accessible assets** — asset có một đường public ngoài approval.
- **Confirmed sensitive public assets** — asset có nội dung nhạy cảm và accessibility được kiểm.
- **Potential public exposures** — cấu hình/cảnh báo có thể cho phép công khai, chưa kiểm reachability.
- **Public exposure episodes** — các đợt mở/đóng phát sinh theo thời gian.
- **Public exposure findings** — số findings từ tools, có thể trùng hoặc sai.
- **Affected records/subjects** — ước tính records/subjects bị ảnh hưởng, **không phải** số assets.
- **Confirmed unauthorized access/exfiltration events** — cần evidence riêng về người/actor truy cập.

**Không gộp các đại lượng này vào một “public exposure count” không có hợp đồng định nghĩa.**

## 2. “Public” có những nghĩa khác nhau

| Thuật ngữ | Định nghĩa thực hành | Điều chưa thể kết luận |
| --- | --- | --- |
| **Internet reachable** | Endpoint/port có đường network từ Internet | Không khẳng định nội dung đọc được |
| **Anonymous readable** | Principal không xác thực truy xuất nội dung thành công theo thử nghiệm có quyền | Không biết có attacker từng đọc |
| **Anyone-with-link** | Ai có link/capability có thể mở không cần identity được ủy quyền | Không nhất thiết được index/search |
| **All authenticated users** | Mọi tài khoản đăng nhập có thể xem | Không nhất thiết “anonymous”; vẫn có thể public trái policy |
| **Approved public** | Được data owner cho phép xuất bản với đúng version/field/purpose | Không tự hợp lệ mãi khi nội dung thay |
| **Unapproved public** | Public ngoài approved scope hoặc thiếu quyết định cần thiết | Chưa tự chứng minh có personal data breach |
| **Potentially exposed** | Config cho thấy route/access có thể mở | Cần kiểm conditions và effective permissions |
| **Confirmed accessible** | Có evidence principal không có thẩm quyền có thể đọc trong phạm vi kiểm | Chưa chứng minh widespread disclosure |
| **Confirmed exfiltrated** | Có evidence dữ liệu bị chuyển/tải bởi actor trái quyền | Không được suy chỉ từ ACL mở |

### Ví dụ

Một API `GET /health` trả 200 ngoài Internet có thể là **public endpoint hợp lệ**. Một API `GET /cases/104` cũng trả 200 nhưng không kiểm authz thì là rủi ro khác. Một API trả 403 cho anonymous nhưng cho **bất kỳ tài khoản tenant khác** đọc hồ sơ là **cross-tenant unauthorized exposure** — không nhất thiết thuộc metric *anonymous public exposure*, nhưng phải có metric authorization riêng.

**Tránh mở rộng thuật ngữ “public” tới mọi vi phạm truy cập**, nếu tổ chức đã có metrics riêng cho IDOR, excessive privilege hay external sharing. Nếu hợp đồng metric gom “any unapproved recipient” thì phải ghi rõ để không so sai qua thời gian.

## 3. Đơn vị đếm: asset, path, phiên bản hay sự cố?

Một bản tài liệu có thể có nhiều đường public:

```text
DOC-104 (một asset logic)
  ├── object://bucket-a/key/v3
  ├── CDN URL /documents/doc-104
  ├── public share link at SaaS workspace
  ├── old object version v2
  └── cached preview /thumbnail
```

Nếu metric chính là **unique assets**, bản DOC-104 được tính **1** khi có ít nhất một đường không được phép. Nếu metric là **public access paths**, có thể đếm **5**, nhưng cần xác minh path từng loại. Nếu metric là **confirmed impacted subjects**, chưa thể suy ra con số từ asset vì một PDF có thể chứa nhiều người và nhiều copies là của cùng người.

| Đơn vị | Phù hợp khi | Bẫy |
| --- | --- | --- |
| **Asset** | Đo số đơn vị dữ liệu đang public ngoài policy | Một asset có nhiều paths bị che |
| **Version** | Cần kiểm old versions/immutable objects | Dễ đếm trùng nội dung logic |
| **Path/capability** | Đo điểm public ingress/access cần đóng | URL/CDN alias và rotating links có thể nhân số |
| **Resource** | Bucket, database, web app hoặc SaaS workspace | Một public bucket có rất nhiều objects |
| **Dataset** | File/database collection/export | Dataset lồng nhau/chứa nhiều assets |
| **Exposure episode** | Một giai đoạn asset/path bị mở | Cần logic đóng/mở và gap handling |
| **Incident case** | Quản trị xử lý sự cố | Nhiều assets trong một case |
| **Affected subject** | Đánh giá tác động dữ liệu cá nhân | Cần nguồn và phương pháp riêng, nhạy cảm |
| **Observed request** | Phát hiện truy cập thực tế | Bot/scanner/retry không bằng attacker exfiltration |

Đối với bài này, **mặc định đề xuất metric chính là unique asset exposed outside approved-public scope tại thời điểm T**; kèm phụ số paths, resources, episodes, severity, coverage. Nếu hệ không có asset registry đáng tin, có thể bắt đầu bằng resource/path metric nhưng phải ghi rõ khác biệt và kế hoạch chuẩn hóa.

## 4. Data classification quyết định ý nghĩa exposure

Cùng khả năng truy cập công khai, rủi ro khác nhau:

| Asset | Level/context | Public access | Cách diễn giải |
| --- | --- | --- | --- |
| Brochure đã duyệt | PUBLIC | Có | Expected; kiểm version/approval |
| Tài liệu đào tạo nội bộ | INTERNAL | Có | Unapproved public nếu policy cấm |
| Danh sách email khách hàng | CONFIDENTIAL | Có | Sensitive public exposure |
| Ảnh giấy tờ/OCR | RESTRICTED | Có | Ưu tiên xử lý rất cao |
| Live API token | SECRET/RESTRICTED | Có | Cần revoke/rotate và đánh giá lạm dụng |
| Biểu đồ aggregate đã duyệt | PUBLIC đúng scope | Có | Có thể intended public |
| Aggregate nhóm nhỏ | Có nguy cơ tái nhận diện | Có | Cần review classification |
| Hash email/customerRef | Potentially linkable | Có | Không tự anonymous |
| Log request có IP/cookie | Context-sensitive | Có | Metadata cũng có thể nhạy cảm |
| Synthetic file | TEST | Có ngoài approved test boundary | Vẫn có thể là policy finding |

**Nhãn không phải bằng chứng duy nhất.** Một file đang gắn `PUBLIC` do bug hoặc client tự khai nhưng thực chứa giấy tờ vẫn cần reclassification và incident handling. Ngược lại, một tài sản đã được review xuất bản công khai không nên trở thành incident chỉ vì một detector regex có false positive.

## 5. Metric contract bắt buộc có những trường nào?

Trước khi đo số, cần ghi hợp đồng chỉ số:

1. **Name và version:** ví dụ `public_exposure_count_v1`.
2. **Business question:** “Hiện có bao nhiêu asset ngoài approval mà một chủ thể public có thể đọc?”
3. **Unit:** distinct logical asset, không phải URLs/subjects.
4. **Scope:** production+selected SaaS/object/API/cloud accounts; exclusions có lý do.
5. **Exposure predicate:** authorization/public reachability conditions và approval scope.
6. **Classification criterion:** all levels hay chỉ sensitive classes.
7. **Observation model:** confirmed/potential/suspected/unknown.
8. **Dedup key:** stable assetRef và source lineage; xử lý versions.
9. **Time semantics:** snapshot T, rolling window hoặc detected episodes.
10. **Denominator:** inventoried assets, **không** trộn tất cả unknown/untested.
11. **Sources:** cloud policy, gateway, SaaS shares, asset catalog, DLP, audit.
12. **Evidence confidence:** CONFIG_ONLY, TEST_VERIFIED, REPORTED, etc.
13. **Freshness:** last scan và stale threshold có owner.
14. **SLA/alert:** risk-owned goals, no arbitrary universal threshold.
15. **Dimensions:** level, data category, platform, owner, region, processor, purpose.
16. **Retention/audit:** chỉ metadata cần thiết, không lưu sensitive body.
17. **Non-covered surfaces:** explicit gaps/visibility limitations.
18. **Governance:** approver, reviewer, rule/model version, change history.

### Phạm vi nên được tuyên bố bằng tên hệ

```text
Metric: public_exposure_count_v1
As of: 2026-11-30T09:00:00Z
Unit: distinct logical assets with confirmed unauthorized public read path
Population: inventoried production assets in reviewed cloud and SaaS scopes
Excluded/unknown: third-party internal backups, offline laptop copies
Classification: all non-approved-public assets
Result: example only; not an actual observation
```

Dòng *excluded/unknown* là phần của hợp đồng, không phải ghi chú có thể bỏ khi thuyết trình.

## 6. Formal definition: unique exposed assets tại thời điểm T

Đặt:

- \(A_T\): tập các asset logic trong scope, còn được inventory tại thời điểm \(T\).
- \(P_T(a)\): tập đường public candidate của asset \(a\).
- \(U(a,p,T)\): đường \(p\) cho phép một principal **không có thẩm quyền theo policy** đọc/nhận dữ liệu tại \(T\), với evidence đủ theo chuẩn metric.
- \(R(a,p,T)\): đường này **được phê duyệt công khai** cho đúng content version, purpose và recipient trong thời gian áp dụng.

Metric confirmed unauthorized:

\[
E_T = \sum_{a\in A_T}
\mathbf{1}\!\left[
\exists p\in P_T(a): U(a,p,T)\land \neg R(a,p,T)
\right].
\]

Nếu cần đếm **confirmed sensitive public**:

\[
S_T = \sum_{a\in A_T}
\mathbf{1}\!\left[
\operatorname{Sensitive}(a,T)\land
\exists p: U(a,p,T)\land \neg R(a,p,T)
\right].
\]

**Đây là định nghĩa minh họa.** Nếu policy dùng “anonymous Internet readability” làm predicate thì cần ghi rõ khác với unauthorized authenticated recipients. Nếu chưa kiểm đủ content/classification, không tự dùng `Sensitive=false` để loại asset.

### Giải thích cardinality

Nếu DOC-A có ba paths, DOC-B một path và DOC-C là brochure đã duyệt: `E_T=2` khi DOC-A/B confirmed unauthorized. `S_T` tùy classification của DOC-A/B; không suy bằng số paths.

## 7. Stock, flow và episode metrics không được cộng nhầm

**Stock tại thời điểm T:** số assets đang exposed tại mốc đó.

**Flow trong kỳ [T0, T1]:** số assets/episodes **bắt đầu exposure** trong kỳ; một asset có thể mở lại nhiều lần.

**Episode:** khoảng liên tục khi exposure predicate hiệu lực, với start/end được xác minh hoặc ước lượng.

```text
Asset A:
  day 1  OPEN
  day 2  OPEN
  day 3  CLOSED
  day 5  REOPENED
  day 6  CLOSED

Unique asset over period: 1
Exposure episodes: 2
Daily exposed-asset snapshot sum (day 1+2+5): 3
Incidents: could be 1 or more depending case grouping
Affected subjects: unknown
```

### Công thức cân bằng chỉ mang tính mô hình

Với cùng asset universe/dedup và observation đầy đủ, có thể mong muốn:

\[
E_{T_1} = E_{T_0} + N - C + R - O
\]

trong đó:

- \(N\): tài sản mới chuyển từ không exposed sang exposed, theo định nghĩa loại trừ reopen.
- \(C\): assets được xác nhận đóng và chưa reopen đến \(T_1\).
- \(R\): assets reopened đến trạng thái exposed.
- \(O\): điều chỉnh khác (decommission, reclassification, scope membership) **phải giải thích riêng**.

**Không coi cân bằng này là đúng vô điều kiện** khi dữ liệu scan trễ, asset universe thay đổi hoặc findings bị dedup lại. Báo cáo nên có **scope additions/removals và measurement corrections** thay vì bẻ số cho khớp.

## 8. Observed, suspected, confirmed và unknown phải tách

Một detector tìm thấy bucket policy có `Principal=*` nhưng chưa biết object có readable không. Một dashboard ngầm tính mọi bucket đó là “confirmed sensitive exposure” là sai.

| State | Evidence | Có trong confirmed count? |
| --- | --- | --- |
| `POTENTIAL_CONFIG` | Cấu hình có thể mở public, conditions chưa kiểm | Không |
| `CONFIRMED_ACCESSIBLE` | Unauthorized principal/access path được xác minh trong scope | Có nếu ngoài approval |
| `CONFIRMED_APPROVED_PUBLIC` | Công khai đúng approved content/path | Không trong unauthorized count |
| `SUSPECTED_CONTENT` | Public path confirmed, data sensitivity chưa rõ | Count public asset; sensitive subgroup UNKNOWN |
| `FALSE_POSITIVE` | Có evidence config không hiệu lực/asset không reachable | Không; giữ audit |
| `STALE_FINDING` | Evidence quá cũ, trạng thái hiện tại chưa kiểm | Không tự gán closed |
| `REMEDIATION_REQUESTED` | Đã tạo ticket/command nhưng chưa verified | Vẫn cần kiểm actual |
| `VERIFIED_CLOSED` | Đường public đã được kiểm đóng theo method/time | Không còn ở current stock cho path đã kiểm |
| `UNKNOWN` | Thiếu quyền/visibility/asset provenance | Báo riêng, không tự 0 |

### Tách “độ nhạy dữ liệu” và “đường truy cập”

Mỗi finding cần ít nhất hai trục:

- **Exposure state:** confirmed/possible/closed/unknown.
- **Classification state:** sensitive/approved public/non-sensitive/unknown.

Một public endpoint có known INTERNAL logs là confirmed sensitive disclosure nếu đúng policy và có evidence access; một public endpoint có content unknown là **confirmed public path, sensitivity unknown**. Đừng âm thầm loại khỏi triage.

## 9. Bốn quan hệ: reachable, readable, indexed và accessed

Đây là bốn khả năng khác nhau:

1. **Reachable:** kết nối tới host/route tồn tại.
2. **Readable:** có thể nhận nội dung bằng cách không được cấp thẩm quyền.
3. **Indexed/discoverable:** URL/data có trong search engines/listings/sitemaps/public repositories.
4. **Actually accessed/exfiltrated:** đã có event bằng chứng đọc/tải bởi actor không được phép.

```mermaid
flowchart TD
  ASSET["Source asset/version"] --> PATH["Internet/SaaS/CDN/API path"]
  PATH --> REACH{"Reachable?"}
  REACH -- "No/unknown" --> INVEST["Investigate configuration and visibility"]
  REACH -- "Yes" --> AUTH{"Unauthorized read actually possible?"}
  AUTH -- "No/unknown" --> INVEST
  AUTH -- "Yes" --> APPROVAL{"Approved-public exact scope?"}
  APPROVAL -- "Yes" --> LEGIT["Intended public inventory"]
  APPROVAL -- "No" --> COUNT["Unauthorized exposure asset count"]
  COUNT --> CLASS["Classification, impact, time window"]
  COUNT --> ACCESS["Separate access/exfil evidence assessment"]
```

**Một HTTP 200 không đủ** nếu response chỉ là login page/error, và **một 403 từ một vị trí không đủ** nếu CDN edge/old link/other method vẫn đọc được. Test cần đúng identity/route/method/content semantics và được cấp quyền.

## 10. Inventory: phạm vi tài sản cần đưa vào đo

| Bề mặt | Phơi lộ có thể xảy ra | Metadata cần |
| --- | --- | --- |
| Object storage | Public ACL/policy, signed URL, cross-account share | Bucket/key/version, labels, owner, region |
| Database/export | Public snapshot, exported CSV/Parquet, open query endpoint | Dataset/asset, grant, fields, export path |
| HTTP API | Anonymous read, missing authz, debug endpoint | Route/method, version, tenant/purpose |
| Web/static hosting | Public raw reports, source maps/config | Deployed asset/ref, approved publication |
| CDN/cache | Public cached object, stale invalidation | Distribution/edge/path and origin version |
| SaaS shares | Anyone-with-link docs, dashboards, support attachments | Workspace/share/ref/role/expiry |
| File transfer | Open SFTP/FTP/HTTP download path | Resource, credentials/path permissions |
| Git/repository | Public commit, archive, releases, CI artifacts | Repo/ref, source revision, secret state |
| Logs/APM | Public dashboard, logs with PII/token | Workspace/retention/role, category |
| Broker/CDC | Internet-open topic endpoint, unmanaged exports | Cluster/topic/consumer/retention |
| BI/analytics | Public dashboard with row-level drilldown | Dataset, group-size/linkability |
| AI/RAG | Public prompt/eval dataset/vector index | Files/chunks/embedding/data usage |
| Backup/DR | Public snapshot or restored environment | Snapshot/version, restore grants |
| Third-party portal | Vendor-hosted public ticket/link | Processor relationship, subprocessor |
| Developer/test | Public QA bucket, exposed sample with prod data | Data provenance, environment |
| DNS/service discovery | Forgotten subdomain resolving to app data | Host/owner/route, actual content |

**Inventory chỉ liệt kê có thể thiếu shadow resources.** Cần reconcile cloud/SaaS, repositories, network/API, processor, backup và data catalog; không tự suy 0 khi một nguồn không quan sát được.

## 11. Định danh và chống đếm trùng

Một hệ thống cần tách các khóa:

- `assetRef`: logical asset thống nhất, ví dụ document/report/dataset.
- `sourceAssetRef`: nguồn dữ liệu trước transform/copy.
- `contentRevisionRef`: phiên bản bytes/schema liên quan.
- `pathRef`: đường/capability cụ thể.
- `resourceRef`: bucket, API, CDN, workspace.
- `findingRef`: phát hiện theo scanner.
- `episodeRef`: khoảng thời gian exposed của một path/asset.
- `incidentRef`: case điều phối.
- `subjectScopeRef`: tập chủ thể có thể bị ảnh hưởng theo quyền.
- `processorRelationshipRef`: bên nhận/thứ ba đã được giao xử lý.

### Ví dụ dedup

```text
Scanner S1 -> /files/doc-104       -> assetRef DOC-104
Scanner S2 -> CDN /doc-104?v=3     -> assetRef DOC-104
Scanner S3 -> public preview link  -> assetRef DOC-104
Scanner S4 -> /files/doc-105       -> assetRef DOC-105

Distinct findings: 4
Distinct exposed paths: 4 (assuming verified unique)
Distinct logical exposed assets: 2
Distinct affected subjects: cannot infer
```

### Cần cân bằng dedup và discovery

Nếu hai assets dùng cùng content hash nhưng thuộc hai tenants/purposes khác, **không tự gộp thành một asset** chỉ dựa vào checksum. Ngược lại, một asset có ba URL aliases không nên tính ba trong unique-asset metric. Dùng **asset lineage + tenant/version/owner context**, có review cho ambiguous mappings.

## 12. Mẫu số và độ phủ: phải biết điều gì chưa đo

Một tỷ lệ có thể hữu ích:

\[
\text{ObservedExposureRate}_T =
\frac{\text{confirmed unauthorized exposed assets in inspected scope}}
{\text{distinct inventoried assets actually assessed}}
\]

Tuy nhiên chỉ số này **không đại diện toàn tổ chức** nếu inspector chỉ quét các public buckets hoặc cloud account dễ kiểm.

Một bộ metrics đi kèm:

- `inventoried_assets_total`: tổng assets có trong inventory scope.
- `assessed_assets_total`: đã được đánh giá trong freshness threshold.
- `assessed_assets_coverage`: assessed/inventoried.
- `confirmed_exposed_assets_total`: confirmed trong assessed scope.
- `potential_exposure_assets_total`: config/detection chưa xác minh.
- `unknown_exposure_assets_total`: thiếu quyền/không có evidence.
- `unregistered_resource_findings`: thấy resource ngoài catalog.
- `unmonitored_surfaces`: SaaS/vendor backup/API path không thể quan sát.
- `last_complete_scan_at` và `scan_failure_count`.

### Ví dụ

- Inventory có **1.000** logical assets.
- Assessed và freshness đạt: **800** assets.
- Trong 800: **6** confirmed unauthorized exposed, **12** potential chưa kiểm.
- **200** chưa được đánh giá, không có quyền hoặc quá hạn scan.

Kết luận có thể viết: **confirmed public exposure count = 6 trong 800 assets được kiểm**, assessed coverage **80%**, **12 potential findings**, **200 not assessed**. **Không** viết “chỉ 0,6% dữ liệu tổ chức có rủi ro” như kết luận toàn cục; 6/1000 là tỷ lệ có mẫu số chưa được quan sát hết. Có thể trình bày `6/800=0,75% observed within assessed population` với caveat selection bias.

## 13. Độ mới của evidence và vấn đề thời điểm

Public accessibility thay đổi theo:

- IAM/ACL/bucket policy.
- Deployment/rollout của API.
- DNS/CDN/cache invalidation.
- Share link TTL và recipient change.
- New object versions/replication.
- Support/temp credentials.
- Security incident containments.
- Data owner publication/revocation.
- Backup/restore.
- SaaS feature flags và default sharing config.

Nếu last scan ở T-30 ngày, một finding “closed” có thể đã mở lại hôm nay. Nếu hôm nay scan fail, **không sao chép trạng thái cũ thành fact hiện tại mà không đánh dấu stale**.

### Các mốc cần lưu

- `firstObservedAt`: lần đầu công cụ thấy candidate.
- `effectiveFromEstimate`: ước lượng bắt đầu từ config/event history nếu có.
- `lastConfirmedAccessibleAt`.
- `containmentRequestedAt`.
- `containmentExecutedAt`.
- `lastVerifiedClosedAt`.
- `lastScanAt` và `scanConfidence`.
- `scopeChangedAt` hoặc `assetRetiredAt`.
- `reopenedAt` nếu một path public lại.

Một public link có thể tồn tại trước lần đầu phát hiện. **Detection time không tự là exposure start time**, do đó duration nên có khoảng ước lượng/unknown và không tự tính từ scanner first-seen rồi khẳng định chính xác.

## 14. Unauthorized public vs intended-public publication

Để tránh dashboard đỏ vì website hợp lệ, approved public scope cần có:

1. Asset/version/ref, classification đã review.
2. Purpose và public audience.
3. Publication approver.
4. Destination/domain/CDN bucket/route.
5. Field list/transform output.
6. Effective date/expiry/review triggers.
7. Allowed processors/CDN regions/logging.
8. Retention/withdrawal conditions.
9. Revalidation khi content revision hoặc source classification đổi.
10. Audit approval reference, không dán sensitive body vào policy.

### Test publication approval

```text
Given approved brochure version 5 at /public/brochure
When scanner confirms anonymous readability
Then record INTENDED_PUBLIC
 And exclude from unauthorized-public count

Given brochure version 6 includes an accidental customer list
When source/content classification changes
Then previous approval cannot automatically cover version 6
 And review/restrict until reapproved
```

**Public by design** không đồng nghĩa không cần kiểm content privacy hoặc change management. Một data release đã authorized còn có thể chứa PII ngoài approved purpose do bug.

## 15. Public exposure có thể nằm trong metadata

Khi scan public assets, đừng chỉ nhìn body:

- URL path có full email/phone/account ID.
- Query string chứa access token hoặc document ID có khả năng liên kết.
- HTTP headers: cookies, auth, signed URLs.
- Object key/filename chứa tên/thông tin tài chính.
- EXIF metadata: location/device/time.
- PDF properties/comments/hidden layers.
- CSV column names, sample rows.
- HTML meta tags, source maps, config.
- API response error details và debug messages.
- CDN access logs.
- Git commit history/release attachments.
- Dashboard filters/drilldown metadata.
- ML model card/training sample artifacts.
- Search index snippet hoặc public RAG retrieval.
- Document preview/thumbnail, not just primary file.

**Phơi lộ một opaque ID có thể vẫn gây rủi ro** nếu dùng để fetch nguồn qua thiếu authz hoặc có thể join với dữ liệu khác. Không tự coi “chỉ metadata” là public-safe.

## 16. Links, bearer capabilities và thời hạn truy cập

Một `anyone-with-link` share có thể không được index nhưng là một **bearer capability**: ai có link hợp lệ có thể truy cập. Cần metric policy riêng hoặc đưa vào public exposure count với predicate rõ.

### Phân biệt

| Loại link | Khả năng | Cần đánh giá |
| --- | --- | --- |
| Unrestricted public URL | Không cần token/identity | Actual content + publication approval |
| Anyone-with-link | Link là điều kiện truy cập | Link distribution, guessability, expiry |
| Presigned URL | Access token trong URL có thể expire | Signature scope, TTL, logs, revoke semantics |
| Authenticated share to named users | Identity-controlled | Recipient permissions, not necessarily public |
| Organization-wide share | Nhiều employees đọc | Internal oversharing metric |
| Cross-tenant SaaS share | Nhầm audience | Unauthorized-sharing metric, có thể không anonymous |
| Expired link cached at CDN | Origin link hết hiệu lực, cache còn | Effective accessible path at edge |

**Một signed link được tạo hợp lệ không tự là sự cố** nếu business purpose/TTL/access phù hợp. Nhưng nếu link bị đưa vào public logs/repo hoặc duration/scope vượt policy, có thể cần containment. Không xếp tất cả signed URLs vào public leak count chỉ từ tên “presigned”.

## 17. Đếm tài sản dữ liệu nhạy cảm và số chủ thể

Một tài sản có thể chứa:

- Một ảnh giấy tờ của một người.
- Một CSV gồm 10.000 rows nhưng trùng người.
- Một PDF chứa nhiều thành viên gia đình.
- Một dashboard có aggregated groups, khả năng tái định danh.
- Một API dynamic endpoint phục vụ nhiều subjects.
- Một backup snapshot toàn bộ database.
- Một secret có quyền tới hàng triệu records.

Do đó:

\[
\text{ExposedAssetCount} \neq \text{ExposedRecordCount}
\neq \text{AffectedSubjectCount}.
\]

### Nguyên tắc ước lượng

- **Asset count:** chỉ dùng asset IDs/lineage.
- **Record count:** phải biết record semantics, dedup, partitions/revisions.
- **Subject count:** cần privacy-aware dedup theo authoritative subject scope.
- **Potential blast radius:** mô tả khả năng đọc/permission scope, không tự thành confirmed accessed records.
- **Confirmed access/exfil:** cần logs/evidence thực phù hợp.
- **Unknown:** không thay bằng 0 và không dùng random estimate như sự thật.

Khi cần ước lượng người bị ảnh hưởng, thực hiện trong **approved restricted analytics boundary**, chỉ xuất aggregated count và uncertainty vào incident report. Không tải production rows sang QA để phục vụ metric.

## 18. Kiến trúc đo public exposure theo nhiều nguồn

Một hệ đo thực tế không nên để một scanner đơn lẻ quyết định mọi facts.

```mermaid
flowchart TD
  CATALOG["Data/asset inventory + classifications"] --> RESOLVE["Identity, lineage and dedup resolver"]
  CLOUD["Cloud IAM, object, snapshot configuration"] --> EVID["Evidence normalizer"]
  API["API authz/route and external surface testing"] --> EVID
  SAAS["SaaS share, public links, processor records"] --> EVID
  CODE["Repo, CI artifacts, CDN, telemetry discovery"] --> EVID
  EVID --> RESOLVE
  RESOLVE --> VALID["Policy approval + access-state verification"]
  VALID --> FACT["Versioned exposure facts and episodes"]
  FACT --> METRIC["Unique asset snapshot / paths / trends"]
  FACT --> INCIDENT["Risk-based containment and incident response"]
  METRIC --> DASH["Dashboard with coverage and unknowns"]
  INCIDENT --> VERIFY["Target-specific remediation verification"]
  VERIFY --> FACT
  GOV["Purpose, retention, deletion, ownership policy"] -.-> VALID
  GOV -.-> VERIFY
```

### Vai trò từng nguồn

- **Data catalog:** biết asset/owner/source/nhãn, nhưng thường không thấy mọi external links.
- **Cloud configuration:** biết effective public access conditions ở một mức, chưa chắc nội dung trả ra.
- **Application authz tests:** kiểm anonymous/cross-tenant reads ở đúng route, nhưng không tự bao phủ SaaS copies.
- **SaaS sharing inventory:** biết link recipients, expiry và default settings, có thể thiếu subprocessor cache.
- **Repository scanner:** tìm leaked files/secrets, có thể nhiều false positives.
- **CDN telemetry:** thấy edge/origin behavior, nhưng không thay source authorization.
- **Incident evidence:** xác minh actual access, time, copies và containment.
- **Reconciliation:** gộp theo asset lineage và trạng thái từng path, giữ unknowns.

Không nên đưa full request/response body của mọi vendor vào “central exposure dashboard” để xác minh. Dashboard nên lưu **refs, category, method, dates và evidence location có phân quyền**.

## 19. Object storage: policy public không đơn giản bằng ACL

Với object storage, phải xét những yếu tố có thể kết hợp:

- Bucket/container policy.
- Object ACL và ownership/ACL-disabled semantics nếu có.
- Account/project/org guardrails và public-access prevention.
- Resource-based và identity-based access policy.
- Explicit denies, conditions, network/source restrictions.
- Anonymous principal và public group.
- Presigned/signed URLs, temporary grants.
- Cross-account/organization trust.
- Access points/alternate endpoints.
- Object versions, replicas và lifecycle policies.
- Website hosting, origin/CDN caching.
- Encryption/key requirements và decrypt capability.
- Vendor/service accounts có thể read nhưng không phải anonymous.
- Policy inheritance và differences giữa cloud products.

### Những trạng thái không được nhầm

Một config có `principal="*"` nhưng explicit deny/guardrail chặn mọi reads có thể là **potential config finding**, không tự confirmed public content. Một bucket có public listing disabled nhưng objects vẫn có thể readable khi biết key. Một object encrypted không tự không-accessible nếu public route có giải mã hợp lệ từ provider/origin.

### Khi nào đếm?

Nếu asset DOC-TEST-104 có object version v5 được anonymous test principal truy xuất bằng một đường không được phê duyệt: tính asset **1** trong confirmed unique count. Nếu v4 và v5 cùng mở, giữ **2 target/version findings** nhưng vẫn **1 logical asset** theo hợp đồng metric. Nếu v4 là tài liệu của tenant khác được reuse theo collision, không được gộp asset refs tùy tiện.

### Cần kiểm sau remediation

- New anonymous/read attempts denied ở những đường được kiểm.
- Source/bucket policy và account guardrail effective.
- Old versions/cross-region replicas và CDN caches.
- Public external share links/presigned capabilities.
- Exports/backup/processor copies đã hình thành trước khi chặn.
- Permission drift detection để tránh reopen.

## 20. HTTP API và ứng dụng: route public khác dữ liệu public

Một endpoint có thể không đòi authentication nhưng chỉ trả thông tin vô hại; ngược lại, endpoint có login vẫn lộ dữ liệu cross-tenant.

### Bề mặt cần đo

- OpenAPI routes hoặc GraphQL operations cho data retrieval.
- Query parameters có thể chọn record tùy ý.
- Static file serving, upload/download endpoints.
- Document preview/thumbnail APIs.
- Debug/actuator/status endpoints có config/secrets.
- Public search/list endpoints.
- IDOR/BOLA paths khi đổi objectRef/tenantRef.
- Error handler đưa raw request/SQL stack.
- Rate-limited endpoints: giới hạn tốc độ không thay authorization.
- CDN/proxy cache headers có thể trả data cho principal khác.
- Legacy API versions chưa xóa.
- HTTP methods khác nhau: GET/HEAD/POST và redirects.
- MIME responses/file previews, signed redirects.
- WebSocket/SSE hoặc file exports.
- GraphQL nested fields làm lộ sensitivity cao hơn root.

### Nguyên tắc test

Một scan không được tự thử enumerate người dùng thật. Trong môi trường được duyệt, dùng **synthetic tenant A/B và fake restricted assets** để kiểm authz. Khi phát hiện route public thật, có thể đánh giá cấu hình và records metadata với quyền chuyên trách; không tải toàn bộ hồ sơ để chứng minh.

### Nơi metric dễ sai

- `GET /cases` trả `200 []` không khẳng định truy cập được dữ liệu.
- `GET /case/test` có thể trả mock test asset, không phản ánh production.
- `GET /api` trả Swagger UI không đồng nghĩa API cho đọc data.
- `GET /download` 302 tới SSO có thể chưa exposed.
- Cache ở edge có thể phục vụ response khác với origin.
- Một endpoint động có thể phục vụ vô số assets, không thể tính asset count nếu không map source dataset; dùng metric **endpoint exposures** và blast-radius unknown thay vì bịa số assets.

## 21. SaaS, shared drives và “anyone with link”

Những bề mặt thường bị bỏ quên:

1. Document/workspace sharing links.
2. Public dashboards/BI embedded views.
3. Issue/ticket attachments và public support portals.
4. Object preview/thumbnail sharing.
5. Chat/knowledge-base exports.
6. Form builders và response result links.
7. Collaboration integrations/OAuth shares.
8. Public calendar/meeting notes chứa nội dung nhạy cảm.
9. Developer notebooks và model evaluation exports.
10. Vendor-operated portals có cross-tenant access.
11. Trial/demo tenants tạo từ production.
12. Exports đặt trên hosted file service.
13. “Shared with whole organization” — cần metric separate internal oversharing.
14. Vendor subprocessor storage nếu có information rights theo hợp đồng.

### Cách ghi vào inventory

```text
processorRelationshipRef
  -> SaaS product/account/workspace
  -> shareRef/link type/recipient policy
  -> sourceAssetRef + contentRevisionRef
  -> data category/classification
  -> approved-public decision if any
  -> last observed access config
  -> ability to revoke / retention / backups
```

Một share link có expiry nhưng recipient đã tải file trước đó: sau expiry, **current public access** có thể hết nhưng **historical recipient copy** vẫn cần incident/lifecycle review. Không tự suy data subject notification từ link type alone.

## 22. Public exposure ở cloud backups, snapshots và recovery copies

Các bản sao có thể có policy khác primary:

- Managed database snapshots có cross-account/public sharing.
- Object versioning và noncurrent versions.
- Backup copies thuộc tài khoản DR.
- Images/VM snapshots/templates.
- Recovery/test restore endpoints.
- Exported SQL dumps/Parquet/CSV trong buckets.
- Archives trên storage tier khác.
- CDN/cache của restored service.
- Third-party managed backup repositories.
- CI/CD artifacts từ backup validation.
- Test environment clones từ production.

### Đánh giá hai chiều

1. **Copy publicly accessible?** Có path/permissions public trái policy không?
2. **Restore capable of making data public?** Một snapshot bản thân private nhưng restore workflow tự mở endpoint sai có thể là **separate configuration risk**.

Đối với metric **current confirmed public asset count**, chỉ đếm khi public access predicate thực sự đạt. Nhưng giữ **potential unsafe restore** trong risk backlog, không lặng lẽ bỏ qua vì hiện chưa internet reachable.

### Restore gate

Khi kiểm backup recovery, cần áp current classification/access/deletion/hold ledger trước serving. Một snapshot v1 lưu bản chưa xóa và quyền cũ có thể hồi sinh exposure nếu mở trực tiếp. Test bằng **approved synthetic recovery fixtures** hoặc restricted DR procedure; không clone production sang dev chỉ để scan.

## 23. Logs, observability, repositories và CI artifacts

Public exposure thường xuất hiện ở các đường không có chữ “customer data”:

- Public Git commit chứa config/API key.
- Fork/release/archive giữ secret đã xóa khỏi HEAD.
- CI job public artifact chứa logs/screenshot/test rows.
- APM dashboard có link share “anyone”.
- Raw HTTP traces chứa Authorization, Cookie, email.
- Error tracker public issue có stacktrace/SQL binds.
- Object source maps leak service endpoints hoặc source code; cần phân loại theo nội dung/threat model.
- Hosted debugging files/heap dumps.
- Public backup manifest chứa signed paths.
- Slack/chat export/knowledge base public.
- Open metrics endpoint với labels là subject/customer identifiers.
- CDN access logs expose IP/URL.
- Public issue screenshots có ảnh giấy tờ.
- Developer sandbox chứa production-derived fixtures.

### Secret exposures và dữ liệu

Một live credential trong public repo là một **public asset/secret exposure** cần xử lý khẩn, nhưng **không có nghĩa dữ liệu phía sau credential đã bị tải**. Cần revoke/rotate và đánh giá token use/permissions riêng. Nếu cùng secret xuất ở 8 commit revisions, metrics cần phân biệt **one logical secret**, **multiple paths**, **one or more episodes** và **potential blast radius**.

### Sau khi xóa commit

Xóa hoặc force-push source file không đảm bảo fork, archive, cached pages, artifact hoặc attacker copies đã mất. Current path verification và historical exposure assessment phải là hai tiến trình riêng.

## 24. AI, RAG và analytics exports có thể phơi lộ ngoài ý muốn

Một hệ AI/ML có thể có:

- Public training/evaluation dataset exports.
- Shared notebooks, model registry artifacts.
- Public vector index query endpoint.
- Retrieval API thiếu tenant filter.
- Raw prompts/tool call traces.
- Uploaded documents và temporary preview URLs.
- Embeddings, chunks, stable source IDs.
- Annotations/human reviewer exports.
- Public model demo app có access to production tools.
- Unapproved provider logs/training use.
- Public BI dashboard có row-level drilldown.
- Aggregates với nhóm nhỏ, quasi-identifiers hoặc hidden filters.

### Khó khăn với định danh asset

Một RAG chunk có thể là dẫn xuất của một document; hàng trăm chunks của cùng nguồn không tự thành hàng trăm logical assets. Tuy nhiên nếu chunks xuất ra nhiều nơi và cho phép dựng lại nội dung, nên theo dõi **derived target count** và **source asset count** song song.

### Bài kiểm

- Public endpoint có trả actual private passage hay chỉ synthetic test output?
- RAG tool có kiểm actor/tenant/source permission trước retrieval?
- Public model registry có chứa embedded sample PII không?
- Một vector store có anonymous query? Có filter/sanitization ở serving layer?
- Provider subprocessor giữ prompt/file copies ngoài inventory?
- Có chặn public export khi classification unknown?
- Generated answer tái tạo raw personal data do retrieval lỗi có được ghi incident và lineage?

Đừng gọi tất cả embeddings là đã anonymous, cũng đừng suy mọi model response chứa data thật. **Classification, provenance và actual accessible content** quyết định.

## 25. Phương pháp xác minh an toàn và bằng chứng

### Thứ tự ưu tiên

1. **Read-only configuration analysis** từ API/console/asset inventory có quyền.
2. Policy simulator/effective permission evaluation có kiểm principal/conditions.
3. **Synthetic canary** ở tài sản test có scope và permission rõ.
4. Authorized external-principal check với **minimal request** và không tải nội dung thật.
5. Bounded metadata evidence về response/access, trong restricted workflow.
6. Khi cần forensic xác minh live data, chỉ người được duyệt truy cập tối thiểu, lưu evidence đúng policy.
7. Reconcile logs/config/CDN/signed paths/versions với thông tin từ owner.
8. Ghi phương pháp, identity, network location và limitations.

### Không nên làm

- Blindly crawl Internet để tải toàn bộ dữ liệu của khách hàng.
- Dùng `SELECT *` hoặc public bucket download để “đếm records” trái quyền.
- Gửi file nhạy cảm tới public URL scanners/AI để phân loại.
- Tạo live secret rồi cố ý đưa lên public repository để test.
- Dùng truy vấn destructive để kiểm policy denial.
- Chia raw screenshots/PII trong Slack/issue tracker phổ thông.
- Làm “canary” bằng tên/email/giấy tờ của người thật.
- Coi `HTTP 200` hoặc screenshot trang login là proof of data read.

### Evidence levels gợi ý

| Level | Nguồn | Có thể khẳng định |
| --- | --- | --- |
| CONFIG_INDICATOR | Bucket/share policy | Có khả năng public theo config, cần verify |
| EFFECTIVE_PERMISSION | Evaluated policy conditions | Principal có thể được cấp read trong model |
| SYNTHETIC_ACCESS_VERIFIED | Test-only public read được ở path | Boundary hoạt động theo test scope |
| ASSET_CONTENT_ACCESS_VERIFIED | Authorized bounded check với metadata | Asset này đọc trái quyền trong scope |
| HISTORICAL_ACCESS_LOG | Event cho thấy GET/download từ actor | Quan sát truy cập, cần phân biệt bot/attacker |
| PROCESSOR_ATTESTATION | Vendor xác nhận trạng thái | Hỗ trợ theo scope/contract, không là direct observation |
| UNKNOWN | Không đủ bằng chứng | Không kết luận public hay closed |

Một scanner phát hiện route mở nhưng có proxy geo restrictions có thể cần nhiều network vantage points để đánh giá; không tự mở rộng phạm vi kiểm ngoài quyền được cấp.

## 26. False positives, false negatives và quality của exposure scan

**False positive:** phát hiện “public sensitive asset” nhưng đường không đọc được, hoặc asset đã được duyệt public đúng scope, hoặc detector nhầm nội dung.

**False negative:** một tài sản public trái policy không được tìm thấy do thiếu asset discovery, scanner permission, parser/OCR, CDN alternate path, SaaS share hoặc mới mở giữa hai lần quét.

### Test quality theo chiều

- **Discovery recall:** có tìm được tài sản/đường tồn tại không?
- **Public-path precision:** findings có thực reachable/readable theo predicate?
- **Classification correctness:** asset thật thuộc sensitivity nào?
- **Approval matching:** publication decision còn hiệu lực với exact revision?
- **Dedup accuracy:** aliases/versions/tenants được map đúng?
- **Temporal accuracy:** finding còn current hay stale?
- **Closure verification accuracy:** một remediation có thật đóng mọi đường nằm trong scope?
- **Coverage/freshness:** bao nhiêu nguồn/surfaces đã được đánh giá?

### Đừng gọi raw finding count là hiệu quả bảo mật

Khi scanner v2 phát hiện thêm 30 candidates, count tăng có thể do **visibility tốt hơn**, không phải tổ chức vừa tạo 30 exposures. Biểu đồ cần annotation “scanner scope/version changed”, và tách confirmed vs potential.

### Quality benchmark

Tạo **synthetic approved test assets**, gồm một số public trái policy trong isolated test boundary, một số private, một số intended-public, cùng signed links/old versions/CDN. Test scanner precision/recall bằng **independent fixture oracle**, không dùng chính output scanner làm nhãn chuẩn.

## 27. Ưu tiên rủi ro: count nhỏ vẫn có thể nghiêm trọng

Một count chỉ cho biết số lượng, không cho biết tác động. Một leak live secret hoặc tài liệu identity của một người có thể đòi phản ứng nhanh hơn một nhóm lớn public marketing pages.

### Risk dimensions

| Chiều | Ví dụ |
| --- | --- |
| Classification | RESTRICTED/CONFIDENTIAL/INTERNAL |
| Category | Credentials, identity, health, financial, derived |
| Accessibility | Anonymous world-read, anyone-with-link, recipient scope |
| Duration | Mở nhiều ngày hoặc mới phát hiện |
| Audience | Search-indexed, leaked link, internal-only, unknown |
| Blast radius | Một object hay endpoint dynamic toàn bộ dataset |
| Action | Read/download/list/write/delete |
| Known access | Confirmed unknown actor access hoặc chưa có evidence |
| Mitigation | Revoke/patch/cache invalidation có hiệu lực? |
| Version/copies | CDN, old object versions, replicated storage |
| Jurisdiction | Location/notification duties theo điều kiện áp dụng |
| Confidence | Config-only, verified, conflicting, unknown |
| Recovery | Data có thể thu hồi hay đã copy ngoài? |
| Owner | Người chịu trách nhiệm và quyền xử lý |

Có thể tạo **risk tier** để triage, nhưng công thức phải được duyệt, kiểm calibration và tránh “risk score = legal breach determination”. Không hạ ưu tiên vì count = 1 nếu asset là production API key có quyền rộng.

## 28. Các chỉ số liên quan nhưng không đồng nhất

| Metric | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `public_exposure_count` | Distinct assets | Số asset public trái policy tại T |
| `confirmed_sensitive_public_count` | Distinct sensitive assets | Bên dưới cần classification đủ |
| `potential_public_count` | Assets/findings pending | Ưu tiên verify |
| `exposed_path_count` | Distinct paths | Số đường access cần xử lý |
| `exposed_resource_count` | Buckets/APIs/workspaces | Surface-level exposure |
| `public_exposure_episode_count` | Episodes | Luồng mở/đóng trong kỳ |
| `new_exposure_count` | New episodes/assets | Phát sinh trong kỳ |
| `reopened_exposure_count` | Episodes | Regressions |
| `verified_contained_count` | Assets/paths | Đã kiểm đóng theo scope |
| `exposure_age` | Duration | Thời gian ước lượng/verified |
| `time_to_contain` | Duration | Từ mốc được định nghĩa tới containment verified |
| `assessed_inventory_coverage` | Percent | Phạm vi thực sự đã kiểm |
| `stale_scan_count` | Assets/surfaces | Evidence quá cũ |
| `unknown_exposure_count` | Assets/surfaces | Không đủ observation |
| `confirmed_access_or_exfil` | Events/cases | Evidence riêng, không suy count |
| `estimated_subjects_at_risk` | Subjects/range | Privacy-aware estimation riêng |
| `unauthorized_sharing_count` | Assets/recipients | Có thể bao gồm non-public external access |
| `post_remediation_copy_gaps` | Targets | Backups/logs/vendors chưa đối soát |

### Dashboard nên có “số chưa biết”

Nếu confirmed count giảm từ 10 xuống 3 nhưng `unknown assets` tăng từ 5 lên 100 do scanner mất quyền, **không được kết luận risk giảm**. Cần hiển thị nguồn/freshness/coverage song song với count.

## 29. YAML metric specification mẫu

Đây là **đặc tả minh họa** để review, không phải một cloud scanner, Prometheus rule hay SIEM config tự thực thi.

```yaml
public_exposure_metric:
  metric_id: PUBLIC-EXPOSURE-COUNT-V1
  status: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-security-metrics-owner

  definition:
    primary_name: public_exposure_count
    unit: DISTINCT_LOGICAL_ASSET
    question: unauthorized_public_readability_as_of_snapshot
    time_model: POINT_IN_TIME
    approved_public_excluded: true
    required_access_state: CONFIRMED_ACCESSIBLE
    require_policy_violation: true
    risk_classes:
      - PUBLIC
      - INTERNAL
      - CONFIDENTIAL
      - RESTRICTED
      - UNKNOWN_REVIEW
    sensitive_submetric:
      name: confirmed_sensitive_public_count
      require_authoritative_sensitive_label: true
    uncertain_states_not_counted_as_confirmed:
      - POTENTIAL_CONFIG
      - STALE_FINDING
      - UNKNOWN

  identity:
    primary_dedup_key: asset_ref
    secondary_keys:
      - path_ref
      - content_revision_ref
      - resource_ref
      - tenant_scope_ref
      - processor_relationship_ref
    reconcile_aliases_and_versions: required
    cross_tenant_hash_only_dedup: prohibited

  scope:
    surfaces:
      - reviewed_cloud_object_stores
      - reviewed_http_api_routes
      - reviewed_cdn_and_static_assets
      - reviewed_saas_shares
      - reviewed_repositories_and_ci_artifacts
      - reviewed_backup_restore_resources
    exclusions_and_unknowns_reported: required
    inventory_source_ref: AUTHORITATIVE-DATA-CATALOG
    approved_public_registry_ref: PUBLICATION-APPROVALS

  collection:
    prefer_read_only_configuration: true
    active_tests_use_synthetic_assets: true
    no_unauthorized_bulk_download: true
    no_raw_production_data_in_metrics: true
    evidence_method_and_confidence: required
    scan_freshness_policy_ref: PUBLIC-EXPOSURE-SCAN-CADENCE
    incomplete_scan_state: UNKNOWN

  monitoring:
    count_confirmed_potential_unknown_separately: true
    count_paths_and_assets_separately: true
    record_scope_or_scanner_changes: true
    critical_sensitive_exposure_escalates: true
    alert_threshold_ref: RISK-OWNED-PUBLIC-EXPOSURE-ALERT
    alert_dedup_and_episode_tracking: required

  remediation:
    contain_new_public_reads: required
    affected_data_and_recipient_review: required
    old_versions_cdn_backups_and_processors_review: required
    no_ack_equivalent_to_verified: true
    target_specific_verification: required
    reopen_on_access_regression: required
    preserve_incident_evidence_with_authority: true

  governance:
    approval_ref: null
    policy_version: 1
    next_review_ref: PUBLIC-EXPOSURE-METRIC-REVIEW
```

### Giới hạn của policy

- `required_access_state: CONFIRMED_ACCESSIBLE` phải có **chính sách bằng chứng và kiểm scanner**.
- `primary_dedup_key: asset_ref` đòi hỏi reliable identity mapping.
- `scan_freshness_policy_ref` phải được định nghĩa với platform owners; không có TTL universal.
- `risk_classes` bao gồm PUBLIC để kiểm unauthorized publication; approved-public được loại theo scope. Một PUBLIC label sai vẫn có thể là finding nếu publication không hợp lệ.
- `critical_sensitive_exposure_escalates` cần mapping incident/runbook thật, không chỉ alert.
- `approval_ref: null` cho thấy đặc tả chưa được duyệt.

## 30. JSON Schema cho exposure observation

Không lưu raw nội dung/PII trong observation; dùng **opaque references** và provenance.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "PublicExposureObservationV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "observationRef",
    "assetRef",
    "pathRef",
    "resourceRef",
    "observedAt",
    "exposureState",
    "classificationState",
    "approvalState",
    "evidenceMethod",
    "scannerVersion"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "observationRef": {
      "type": "string", "minLength": 1, "maxLength": 100
    },
    "assetRef": {
      "type": "string", "minLength": 1, "maxLength": 100
    },
    "pathRef": {
      "type": "string", "minLength": 1, "maxLength": 100
    },
    "resourceRef": {
      "type": "string", "minLength": 1, "maxLength": 100
    },
    "contentRevisionRef": {
      "type": "string", "maxLength": 100
    },
    "tenantScopeRef": {
      "type": "string", "maxLength": 100
    },
    "classificationLevel": {
      "type": ["string", "null"],
      "enum": [
        "PUBLIC", "INTERNAL",
        "CONFIDENTIAL", "RESTRICTED", null
      ]
    },
    "classificationState": {
      "enum": ["CLASSIFIED", "UNKNOWN_REVIEW"]
    },
    "exposureState": {
      "enum": [
        "POTENTIAL_CONFIG", "CONFIRMED_ACCESSIBLE",
        "VERIFIED_CLOSED", "STALE_FINDING", "UNKNOWN"
      ]
    },
    "approvalState": {
      "enum": ["APPROVED_PUBLIC", "NOT_APPROVED", "UNKNOWN"]
    },
    "evidenceMethod": {
      "enum": [
        "CONFIG_ANALYSIS", "EFFECTIVE_PERMISSION",
        "AUTHORIZED_SYNTHETIC_TEST",
        "AUTHORIZED_ASSET_CHECK",
        "PROCESSOR_ATTESTATION",
        "UNKNOWN"
      ]
    },
    "scannerVersion": {
      "type": "string", "maxLength": 60
    },
    "policyVersion": {
      "type": "integer", "minimum": 1
    },
    "observedAt": {
      "type": "string", "format": "date-time"
    },
    "evidenceRef": {
      "type": "string", "maxLength": 100
    },
    "ownerRef": {
      "type": "string", "maxLength": 100
    }
  }
}
```

### Vẫn cần business validation

JSON Schema không xác minh:

- `assetRef/pathRef` có tồn tại hoặc thuộc cùng source revision.
- `evidenceMethod` có thực sự chứng minh access predicate.
- `approvalState` có được lấy từ signed/authoritative publication approval.
- Data classification có thể bị attacker tự khai.
- Timezone/format parser và observation freshness.
- Duplicate/replayed/out-of-order scanner events.
- Actor có quyền ghi `VERIFIED_CLOSED`.
- Cross-tenant alias mapping và path canonicalization.
- Missing permissions gây false-negative.
- Unknown vendor/copy target chưa có trong inventory.

**Không cho scanner client tự gửi status “closed” và overwrite decision history**. Trusted backend phải kiểm version, actor và evidence source.

## 31. PostgreSQL: thiết kế asset, path và observation

Ví dụ dưới đây là **schema học tập**, không phải migration production-ready.

```sql
CREATE TABLE exposure_assets (
    asset_ref              TEXT PRIMARY KEY,
    source_asset_ref       TEXT,
    tenant_scope_ref       TEXT,
    owner_ref              TEXT NOT NULL,
    current_revision_ref   TEXT NOT NULL,
    classification_level   TEXT,
    classification_state   TEXT NOT NULL,
    inventory_state        TEXT NOT NULL,
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE exposure_paths (
    path_ref                TEXT PRIMARY KEY,
    asset_ref               TEXT NOT NULL
        REFERENCES exposure_assets(asset_ref),
    resource_ref            TEXT NOT NULL,
    path_type               TEXT NOT NULL,
    region_ref              TEXT,
    processor_relation_ref  TEXT,
    approved_public_ref     TEXT,
    path_state              TEXT NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE exposure_observations (
    observation_ref     TEXT PRIMARY KEY,
    path_ref            TEXT NOT NULL
        REFERENCES exposure_paths(path_ref),
    content_revision_ref TEXT NOT NULL,
    observed_at         TIMESTAMPTZ NOT NULL,
    exposure_state      TEXT NOT NULL,
    approval_state      TEXT NOT NULL,
    evidence_method     TEXT NOT NULL,
    scanner_ref         TEXT NOT NULL,
    scanner_version     TEXT NOT NULL,
    evidence_ref        TEXT,
    observation_source_ref TEXT NOT NULL
);

CREATE INDEX exposure_observation_path_time_idx
    ON exposure_observations(path_ref, observed_at DESC);

CREATE TABLE exposure_verifications (
    verification_ref     TEXT PRIMARY KEY,
    path_ref             TEXT NOT NULL
        REFERENCES exposure_paths(path_ref),
    verification_state   TEXT NOT NULL,
    method_ref           TEXT NOT NULL,
    verified_at          TIMESTAMPTZ NOT NULL,
    performed_by_ref     TEXT NOT NULL,
    evidence_ref         TEXT,
    policy_version       INTEGER NOT NULL
);

CREATE TABLE exposure_metric_snapshots (
    snapshot_ref               TEXT PRIMARY KEY,
    snapshot_at                TIMESTAMPTZ NOT NULL,
    metric_version             INTEGER NOT NULL,
    inventory_count            BIGINT NOT NULL,
    assessed_count             BIGINT NOT NULL,
    confirmed_exposed_count    BIGINT NOT NULL,
    potential_count            BIGINT NOT NULL,
    unknown_count              BIGINT NOT NULL,
    coverage_exclusions_ref    TEXT NOT NULL,
    computed_from_evidence_ref TEXT NOT NULL
);
```

### Mô hình hóa cần thêm trong production

- Effective-dated approvals theo `pathRef + contentRevision + purpose + time`.
- Source-level sensitivity/history/owner/retention/reclassification.
- Strong constraints cho valid states và authorization.
- Idempotency keys và source event sequence để chống late observations.
- Versioned snapshots với source coverage và quality.
- Alias resolution cho URL, object versions và CDN copies.
- Incident/episode targets, rollback/reopened events.
- Foreign keys tới processor inventories, cloud resources và backup manifests.
- Row-level security/tenant boundaries cho metadata nhạy cảm.
- Retention/vault evidence policies, indexes/partitioning và ingestion limits.
- Separate observation claims from authoritative decisions.

Một unique asset có thể có nhiều observations/path; count cần đọc **effective latest state as-of T** dưới policy version xác định, không đếm raw observation rows.

## 32. SQL: đếm unique asset theo latest observation

Để minh họa, giả định bảng `exposure_observations` đã chứa observations được **trusted validator** xác minh, approval state được bind theo đúng content version/time, cùng scope cố định. Query lấy latest observation của mỗi path trước một mốc rồi đếm unique assets.

```sql
WITH latest_per_path AS (
    SELECT DISTINCT ON (o.path_ref)
        o.path_ref,
        o.exposure_state,
        o.approval_state,
        o.observed_at
    FROM exposure_observations o
    WHERE o.observed_at <=
          TIMESTAMPTZ '2026-11-30T09:00:00Z'
    ORDER BY o.path_ref, o.observed_at DESC, o.observation_ref DESC
),
exposed_assets AS (
    SELECT DISTINCT p.asset_ref
    FROM latest_per_path l
    JOIN exposure_paths p ON p.path_ref = l.path_ref
    JOIN exposure_assets a ON a.asset_ref = p.asset_ref
    WHERE a.inventory_state = 'IN_SCOPE'
      AND l.exposure_state = 'CONFIRMED_ACCESSIBLE'
      AND l.approval_state = 'NOT_APPROVED'
)
SELECT COUNT(*) AS public_exposure_count
FROM exposed_assets;
```

### Giới hạn đặc biệt quan trọng

- Query **không áp freshness threshold**: latest observation quá cũ có thể bị tính như hiện tại.
- `observed_at` có thể không phản ánh effective time; phải có event/version authority.
- `ORDER BY observation_ref DESC` chỉ là tie-breaker kỹ thuật, không đảm bảo business sequence nếu IDs ngẫu nhiên.
- `exposure_assets.inventory_state` và `current_revision_ref` có thể đã thay sau snapshot; để làm **historical point-in-time đúng** cần temporal/versioned joins as-of T, không dùng current asset state.
- `approval_state` phải được xác minh đúng asset/content version; không tin scanner tự khai.
- Query chỉ đếm paths được inventory; unknown/unregistered surfaces nằm ngoài.
- Một path bị closed tại origin nhưng vẫn public ở CDN edge cần **path records riêng**.
- Không dùng query này trong hệ production khi assumptions chưa được đáp ứng.

### Cách cải thiện

Trong hệ thật, tạo materialized/derived **effective exposure facts** có authority, freshness, time-valid joins và snapshots immutable để audit; metric production đọc facts đó. Query SQL này chỉ minh họa phép `COUNT DISTINCT assetRef` thay `COUNT observationRef`.

## 33. Python: tính count đúng theo asset và trạng thái

Một hàm pure trên metadata synthetic giúp kiểm business semantics, không gọi cloud API.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class AccessState(str, Enum):
    CONFIRMED_ACCESSIBLE = "CONFIRMED_ACCESSIBLE"
    POTENTIAL_CONFIG = "POTENTIAL_CONFIG"
    VERIFIED_CLOSED = "VERIFIED_CLOSED"
    UNKNOWN = "UNKNOWN"

class ApprovalState(str, Enum):
    APPROVED_PUBLIC = "APPROVED_PUBLIC"
    NOT_APPROVED = "NOT_APPROVED"
    UNKNOWN = "UNKNOWN"

@dataclass(frozen=True)
class ExposureFact:
    asset_ref: str
    path_ref: str
    access: AccessState
    approval: ApprovalState
    observed_at: datetime
    in_scope: bool
    assessed: bool

@dataclass(frozen=True)
class MetricResult:
    confirmed_assets: int
    potential_assets: int
    unknown_assets: int
    known_publicly_approved_assets: int
    assessed_assets: int

def count_exposure(
    facts: list[ExposureFact],
    as_of: datetime
) -> MetricResult:
    if as_of.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")

    # Caller supplies one effective authoritative fact per path
    # with current freshness and version joins already validated.
    relevant = [
        f for f in facts
        if f.in_scope and f.observed_at <= as_of
    ]

    by_asset: dict[str, list[ExposureFact]] = {}
    for fact in relevant:
        by_asset.setdefault(fact.asset_ref, []).append(fact)

    confirmed: set[str] = set()
    potential: set[str] = set()
    unknown: set[str] = set()
    approved: set[str] = set()
    assessed: set[str] = set()

    for asset_ref, paths in by_asset.items():
        if any(f.assessed for f in paths):
            assessed.add(asset_ref)

        if any(
            f.access is AccessState.CONFIRMED_ACCESSIBLE
            and f.approval is ApprovalState.NOT_APPROVED
            for f in paths
        ):
            confirmed.add(asset_ref)

        if any(
            f.access is AccessState.POTENTIAL_CONFIG
            and f.approval is not ApprovalState.APPROVED_PUBLIC
            for f in paths
        ):
            potential.add(asset_ref)

        if any(
            f.access is AccessState.UNKNOWN
            or f.approval is ApprovalState.UNKNOWN
            for f in paths
        ):
            unknown.add(asset_ref)

        if any(
            f.access is AccessState.CONFIRMED_ACCESSIBLE
            and f.approval is ApprovalState.APPROVED_PUBLIC
            for f in paths
        ):
            approved.add(asset_ref)

    return MetricResult(
        confirmed_assets=len(confirmed),
        potential_assets=len(potential),
        unknown_assets=len(unknown),
        known_publicly_approved_assets=len(approved),
        assessed_assets=len(assessed)
    )

now = datetime(2026, 11, 30, 9, tzinfo=timezone.utc)

data = [
    ExposureFact(
        "DOC-A", "CDN-A", AccessState.CONFIRMED_ACCESSIBLE,
        ApprovalState.NOT_APPROVED, now, True, True
    ),
    ExposureFact(
        "DOC-A", "BUCKET-A", AccessState.CONFIRMED_ACCESSIBLE,
        ApprovalState.NOT_APPROVED, now, True, True
    ),
    ExposureFact(
        "DOC-B", "SHARE-B", AccessState.CONFIRMED_ACCESSIBLE,
        ApprovalState.NOT_APPROVED, now, True, True
    ),
    ExposureFact(
        "BROCHURE-C", "SITE-C", AccessState.CONFIRMED_ACCESSIBLE,
        ApprovalState.APPROVED_PUBLIC, now, True, True
    ),
    ExposureFact(
        "DOC-D", "BUCKET-D", AccessState.POTENTIAL_CONFIG,
        ApprovalState.UNKNOWN, now, True, False
    )
]

result = count_exposure(data, now)
assert result.confirmed_assets == 2
assert result.potential_assets == 1
assert result.known_publicly_approved_assets == 1
assert result.unknown_assets == 1
```

### Giới hạn phải nói rõ

- Hàm **cố ý không fetch/verify** facts, không xét content/classification, time freshness, independent confirmation hoặc exact approved version.
- Một asset có thể đồng thời nằm trong `confirmed` và `potential/unknown` nếu nhiều paths khác nhau. Những counts phụ **không nhất thiết cộng lại thành tổng assets**.
- `assessed_assets` chỉ là số assets có ít nhất một assessed path; **không chứng minh mọi paths của asset đã được kiểm**.
- Nếu input chứa nhiều historical observations/path, phải build effective latest per path trước khi gọi.
- `relevant` không áp unknown for missing assets; cần authoritative inventory universe ngoài `facts`.
- Không suy affected subjects hoặc actual exfiltration từ kết quả này.
- Sử dụng một list facts mà client tự cung cấp là không an toàn; trusted collection + authz cần ở upstream.
- Để báo production phải bổ sung **freshness, coverage, lineage, approval history, incident state**.

## 34. Unit tests: chống đếm trùng, approval và uncertainty

Tiếp tục từ Python ở mục 33:

```python
def fact(
    asset: str, path: str,
    access: AccessState,
    approval: ApprovalState
) -> ExposureFact:
    return ExposureFact(
        asset, path, access, approval, now, True, True
    )

def test_two_paths_one_asset() -> None:
    cases = [
        fact("DOC-1", "BUCKET", AccessState.CONFIRMED_ACCESSIBLE,
             ApprovalState.NOT_APPROVED),
        fact("DOC-1", "CDN", AccessState.CONFIRMED_ACCESSIBLE,
             ApprovalState.NOT_APPROVED)
    ]
    assert count_exposure(cases, now).confirmed_assets == 1

def test_approved_public_not_unauthorized() -> None:
    cases = [
        fact("PUBLIC-BROCHURE", "WEBSITE",
             AccessState.CONFIRMED_ACCESSIBLE,
             ApprovalState.APPROVED_PUBLIC)
    ]
    assert count_exposure(cases, now).confirmed_assets == 0

def test_config_only_not_confirmed() -> None:
    cases = [
        fact("DOC-2", "BUCKET", AccessState.POTENTIAL_CONFIG,
             ApprovalState.NOT_APPROVED)
    ]
    result = count_exposure(cases, now)
    assert result.confirmed_assets == 0
    assert result.potential_assets == 1

def test_missing_approval_not_silently_approved() -> None:
    cases = [
        fact("DOC-3", "SHARE", AccessState.CONFIRMED_ACCESSIBLE,
             ApprovalState.UNKNOWN)
    ]
    result = count_exposure(cases, now)
    assert result.confirmed_assets == 0
    assert result.unknown_assets == 1

def test_closed_not_current_exposure() -> None:
    cases = [
        fact("DOC-4", "BUCKET", AccessState.VERIFIED_CLOSED,
             ApprovalState.NOT_APPROVED)
    ]
    assert count_exposure(cases, now).confirmed_assets == 0

def test_unknown_not_zero_risk() -> None:
    cases = [
        fact("DOC-5", "SaaS", AccessState.UNKNOWN,
             ApprovalState.UNKNOWN)
    ]
    result = count_exposure(cases, now)
    assert result.confirmed_assets == 0
    assert result.unknown_assets == 1

for case in (
    test_two_paths_one_asset,
    test_approved_public_not_unauthorized,
    test_config_only_not_confirmed,
    test_missing_approval_not_silently_approved,
    test_closed_not_current_exposure,
    test_unknown_not_zero_risk
):
    case()
```

**Đây chỉ là ví dụ minh họa, không phải một suite đã được chạy/QA trong nhiệm vụ viết bài này.** Unit tests xác nhận logic count của hàm mẫu, chưa chứng minh scanner, cloud policies và data classification thực đã chính xác.

## 35. Monitor và alert: cảnh báo theo mức rủi ro, không theo số thô

Một alerting rule không nên chờ công ty có “10 exposures” mới cảnh báo nếu **1** tài liệu identity hoặc live credential đã public.

### Các trigger tham khảo

- Any confirmed unauthorized public exposure đối với RESTRICTED/SECRET theo policy.
- New confirmed public path cho sensitive dataset.
- Potential public path có scope lớn (snapshot/bucket) cần xác minh ưu tiên.
- Open finding kéo dài quá thời hạn xử lý đã duyệt.
- Reopened path sau khi declared closed.
- Sudden spikes sau deployment/config change.
- Unknown scope tăng do mất scanner permissions.
- Stale scan/coverage drop trong critical cloud account.
- Missing publication approval khi content revision thay.
- Public link tồn tại sau expected expiry.
- Newly public SaaS share/BI dashboard chứa internal dataset.
- Unapproved third-party/AI data egress.
- Vendor confirmation không khớp customer-side observations.
- Closure without per-path verification.
- CDN/old object version vẫn accessible sau primary fix.
- Synthetic canary xuất tại forbidden sink trong isolated test.

### Không dùng alert volume làm risk score

Một scanner mới có thể tạo 200 duplicate findings; cần dedup theo asset/path, grouping theo owner/incident, suppression có expiry và root-cause. Tuy nhiên không suppression toàn bộ một bucket nếu new asset exposure có sensitivity cao hơn.

### Alert payload tối thiểu

```json
{
  "alertType": "UNAUTHORIZED_PUBLIC_EXPOSURE",
  "metricVersion": 1,
  "assetRef": "DOC-TEST-104",
  "pathRef": "CDN-PATH-TEST-104",
  "resourceRef": "RESOURCE-TEST-104",
  "classificationRef": "RESTRICTED",
  "state": "CONFIRMED_ACCESSIBLE",
  "confidence": "SUPPORTED_BY_SCOPED_EVIDENCE",
  "policyRef": "PUBLIC-EXPOSURE-COUNT-V1",
  "ownerRef": "DATA-SECURITY-OWNER",
  "evidenceRef": "EVIDENCE-TEST-104"
}
```

Không đưa raw URL có signed token, customer name, document body, full access logs hoặc credential vào alert phổ thông.

## 36. Thời gian phơi lộ và time-to-contain

Một exposure có thể đã bắt đầu trước lần scan đầu. Do đó cần phân biệt:

- `first_detected_at`: lúc phát hiện lần đầu.
- `earliest_evidence_of_open_at`: bằng chứng sớm nhất path đang mở.
- `last_known_private_at`: lần cuối kiểm path còn private.
- `estimated_exposure_window`: khoảng có thể mở, đôi khi chỉ biết bounds.
- `containment_requested_at`: lúc yêu cầu chặn.
- `containment_executed_at`: lúc hệ nhận lệnh đã chạy.
- `containment_verified_at`: lúc phương pháp đã duyệt xác nhận đường truy cập không còn public.
- `last_checked_at`: độ mới của kết luận closed.
- `reopened_at`: mốc path mở lại sau đã verified closed.

### Chỉ số thời gian mẫu

\[
\text{Detection-to-Verified-Containment}
= t_{\text{verified closed}} - t_{\text{first detected}}.
\]

Đây là metric vận hành để cải thiện phản ứng. Nó **không phải exposure duration lịch sử** nếu thời điểm mở đầu thực không biết.

**Nếu ngày 1 scanner phát hiện public asset nhưng IAM change log cho thấy đã mở từ 10 ngày trước**, duration lịch sử có thể khác rất nhiều detection-to-containment. Khi chỉ có bounds, báo `earliestPossible / latestKnown`, không tạo một con số chính xác giả.

### Aggregate thời gian

- Median, p90/p95 time-to-contain theo severity/platform.
- Số cases quá hạn response policy.
- Tỷ lệ verified closed trong SLA được duyệt.
- Thời gian PENDING/UNKNOWN chờ owner.
- Tỷ lệ reopen và thời gian tái phát.
- Scanner freshness/coverage, vì “phát hiện nhanh” không có nghĩa phổ quát nếu visibility yếu.

Mọi SLA/SLO là yêu cầu quản trị theo risk và operations, **không có deadline universal cho mọi asset**. Trường hợp nghi personal data breach có decision clock theo pháp luật/hợp đồng **khác** metric time-to-contain.

## 37. Remediation workflow và trạng thái đóng quyền

Một finding public exposure không hoàn tất khi developer sửa policy trong Git.

```mermaid
stateDiagram-v2
  [*] --> DETECTED
  DETECTED --> SOURCE_AND_SCOPE_REVIEW
  SOURCE_AND_SCOPE_REVIEW --> FALSE_POSITIVE: Verified not effective/public
  SOURCE_AND_SCOPE_REVIEW --> APPROVED_PUBLIC: Exact authorization valid
  SOURCE_AND_SCOPE_REVIEW --> CONFIRMED_EXPOSURE: Unauthorized public read
  SOURCE_AND_SCOPE_REVIEW --> UNKNOWN: Evidence/permissions incomplete
  CONFIRMED_EXPOSURE --> CONTAINMENT_REQUESTED
  CONTAINMENT_REQUESTED --> CONTAINMENT_EXECUTED
  CONTAINMENT_EXECUTED --> VERIFYING
  VERIFYING --> VERIFIED_CLOSED: All defined public paths checked closed
  VERIFYING --> PENDING_REMEDIATION: Accessible path remains
  PENDING_REMEDIATION --> CONTAINMENT_EXECUTED
  VERIFIED_CLOSED --> REOPENED: New public path or regression
  REOPENED --> CONTAINMENT_REQUESTED
  UNKNOWN --> SOURCE_AND_SCOPE_REVIEW
  FALSE_POSITIVE --> [*]
  APPROVED_PUBLIC --> [*]
  VERIFIED_CLOSED --> [*]
```

### Sự khác nhau giữa “closed” và “finished”

- **Closed path:** một route/permission cụ thể đã chặn đọc từ principal không được phép.
- **Closed asset (current):** mọi path đã biết và thuộc phạm vi metric đều verified closed.
- **Historical impact reconciled:** đã đánh giá truy cập/copies/recipients trong thời gian mở.
- **Incident closed with scope:** notification, remediation, residual risks và evidence được người có thẩm quyền duyệt.
- **All copies removed:** chỉ khẳng định nếu có scope/method/evidence trên từng target; thường không thể suy từ việc sửa ACL.

Một tài sản có thể rời **current public exposure count** khi mọi current public paths đã đóng, nhưng incident và copy cleanup vẫn **OPEN/PENDING**. Dashboard cần hai chỉ số khác nhau, không nhét tất cả vào một `resolved`.

## 38. Xác minh remediation phải kiểm đường thực, không chỉ change ticket

### Với cloud object

1. Xác nhận policy/ACL/account guardrail ở trạng thái thực.
2. Dùng test principal và synthetic test object khi có thể.
3. Kiểm default website endpoints, access points/alternate URLs.
4. Kiểm old object versions và cross-region replication.
5. Kiểm signed links còn hiệu lực đúng expiry/revoke semantics.
6. Kiểm CDN cache và redirects theo vùng.
7. Kiểm data classification/source ledger và asset identity.
8. Ghi method, principal, time, policy version và findings còn UNKNOWN.

### Với HTTP API

- Test no-auth principal và different-tenant test identity.
- Kiểm route/method/query/nested GraphQL fields.
- Bảo đảm response thực không chứa data chứ không chỉ login/health page.
- Kiểm cache key có tenant/authorization context.
- Test old API version và download redirects.
- Check logs không ghi raw dữ liệu trong quá trình test.
- Không dùng real customer IDs để enumerate.

### Với SaaS

- Check share revoked/permission narrowed trong account chính xác.
- Check export/download links và access tokens đã expire hoặc bị thu.
- Check user/role groups, embedded dashboards, public preview.
- Ghi vendor acknowledgment và direct verification nếu có.
- Nếu vendor có backups/caches nội bộ không thể kiểm, giữ residual state.

### Với secret

- Revoke/rotate key và test key cũ không còn hiệu lực.
- Check linked service roles/grants và misuse window.
- Không coi revoke tương đương không bị tải.
- Scan repositories/logs/CI artifacts cũ theo quyền để giảm khả năng phát lại secret.

**Một lệnh thành công chỉ là execution evidence; verification phải gắn với observable target và method.**

## 39. Exposure đã tồn tại có phải incident dữ liệu cá nhân?

Một asset public trái policy có thể tạo **security incident**, nhưng kết luận có hay không **personal data breach** phụ thuộc thực tế, loại dữ liệu, điều kiện luật áp dụng và đánh giá đúng thẩm quyền.

### Tách các bước

1. Xác định dữ liệu có phải personal data/sensitive data không, dựa classification và content.
2. Public access được xác minh đến đâu, từ lúc nào?
3. Unauthorized actors có thể truy cập ra sao, có logs về actual reads/downloads không?
4. Có liên quan credentials, identity documents, financial/health hoặc minors không?
5. Số subject có thể bị ảnh hưởng, confidence/bounds?
6. Có processor/subprocessor và international transfer không?
7. Containment có hiệu lực và historical copies thế nào?
8. Data owner, security và privacy/legal đánh giá nghĩa vụ theo quy định/hợp đồng.
9. Chuẩn bị notifications khi thuộc điều kiện cần, theo clock có nguồn.
10. Không gắn “không có breach” chỉ vì không thấy GET trong logs chưa đầy đủ.

### Một ví dụ phân biệt

**Trường hợp A:** brochure đã review public. Scanner thấy HTTP 200 — **intended public**, không incident.

**Trường hợp B:** restricted identity scan bị public trong 2 giờ, chưa thấy ai download vì access logs thiếu. Đây là **confirmed accessibility**; actual unauthorized access **UNKNOWN**. Security và privacy/legal cần assessment, không chờ phải bắt được attacker mới xử lý.

**Trường hợp C:** file synthetic test vô tình public ở isolated test bucket. Có thể là **policy/configuration finding**, nhưng không tự gọi confirmed personal data breach nếu đúng là dữ liệu giả. Vẫn cần root-cause fix.

## 40. Public exposure count và third-party processors

Khi dữ liệu đã đi tới vendor, tổ chức có thể không quan sát trực tiếp mọi copy.

### Gắn processor inventory với metric

- Legal entity và service/account/region cụ thể.
- Processing activity/purpose và field categories.
- Vendor-hosted assets/links/exports.
- Subprocessor graph và data residency/support access.
- Contract/DPA và security notification contact.
- Logs, caches, backups, AI outputs.
- Vendor incident report/attestations và confidence.
- Scope không thể trực tiếp kiểm bằng customer tool.
- Expiry/deletion return workflow.
- Owner và escalation cho incomplete evidence.

### Hai loại chỉ số

1. **Customer-observed confirmed public count:** những vendor-hosted assets mà tổ chức có evidence đủ theo metric.
2. **Vendor-reported potential/confirmed:** dựa notice/attestation, scope ghi rõ, cần reconciliation.

Không trộn vendor report `10 URLs potentially affected` với confirmed unique assets của cloud scanner nếu identity mapping/definition khác. Có thể báo **10 vendor-reported candidate links**, pending asset dedup và content verification.

### Sau khi vendor báo đã xử lý

Vẫn cần hỏi: path nào đã đóng, từ lúc nào, có old copies/CDN/subprocessors không, ai có thể còn bản tải về, có backup pending expiry không, và report có hạn chế visibility nào. **Public exposure count giảm** không có nghĩa toàn bộ data lifecycle obligations hoàn tất.

## 41. Dữ liệu metric cũng cần được bảo vệ và tối thiểu hóa

Một exposure registry có thể tiết lộ:

- Vị trí buckets/URL/paths chưa an toàn.
- Owner/tenant/customer refs.
- Tên vendor/subprocessor và access model.
- Security findings, exploit preconditions.
- Link/token có khả năng truy cập tài sản.
- Asset classification/purpose/retention.
- Lịch sử sự cố và timeline.
- Samples hoặc checksums có thể linkable.

### Thiết kế an toàn

- Dùng **opaque assetRef/pathRef/resourceRef** thay raw URL có signed tokens.
- Mask/truncate display destinations khi không cần raw.
- Secure evidence vault cho screenshots/forensic reports được duyệt.
- Dashboard aggregate theo category/owner/platform, không phát individual users.
- Access control và audit cho người đọc chi tiết findings.
- Separated view cho executives vs incident responders.
- Retention của metric history/evidence theo purpose.
- Không tự xóa incident evidence trái hold.
- Không log headers/credentials khi scanner thử.
- CI/QA test dùng synthetic canary, không copy customer payload.
- Protect API endpoints của chính metric dashboard khỏi public sharing.

**Một dashboard “public exposure count” có raw vulnerable URLs ở public workspace có thể tự trở thành một exposure mới.**

## 42. Độ tin cậy của dữ liệu đo và metric drift

Nguồn dữ liệu bị lỗi có thể khiến chỉ số sai:

- Scanner mất IAM read permissions.
- SaaS API pagination không lấy đủ.
- Thay asset ID mapping làm assets trùng/gộp sai.
- Scanner nhận response 200 từ WAF challenge thay data.
- Content classification model nâng/hạ nhãn theo version.
- Approved publication registry hết hạn/cập nhật trễ.
- CDN path alias thay đổi.
- Region/account mới chưa nằm trong scope.
- Clock skew/out-of-order observations.
- Backfilled findings dùng event_time khác ingestion_time.
- Asset delete khỏi catalog nhưng public CDN cache còn.
- Vendor status API báo success nhưng hiện thực khác.
- Scan quota/throttling gây partial results.
- Retention data warehouse thiếu historical records.
- Security incident thay quyền scanner.

### Quality controls

| Control | Mục đích |
| --- | --- |
| Completeness by source | Biết account/bucket/workspace nào được quét đủ |
| Freshness and staleness | Không dùng scan cũ như fact mới |
| Reconciliation with inventory | Phát hiện missing/unregistered resources |
| Source/version provenance | Giải thích khi số thay vì thay scanner |
| Stable dedup identities | Không đếm duplicate links |
| Confidence/evidence classification | Tách confirmed/potential |
| Permission self-test | Phát hiện scanner bị tước quyền |
| Synthetic fixture oracle | Kiểm FP/FN ở known paths |
| Approval history binding | Không gộp mọi public vào unauthorized |
| Time-zone/event-order handling | Snapshot lịch sử chính xác |
| Unknown/partial reporting | Không lấp gaps bằng 0 |
| Data quality owner | Có người chịu trách nhiệm fix metric |

### Không tự ép số giảm

Nếu scan thất bại, giữ trạng thái **UNKNOWN/STALE** và cảnh báo coverage. Đừng “use last good count” mà không gắn age và caveat; bảng tổng hợp có thể hiển thị last-known count **cạnh** current-unverified state, không giả làm giá trị hiện tại.

## 43. Backfill, late events và snapshot lịch sử

Một cloud policy event có thể tới sau khi incident đã được khép. Ví dụ:

```text
10:00  IAM change actually opens object (event_time)
10:08  Scanner first detects asset
10:15  Security closes policy
10:18  Scanner verifies closed
11:00  Audit pipeline receives delayed IAM event from 10:00
```

Nếu xử lý theo ingestion time, hệ có thể báo path **reopened at 11:00** dù đó là event mở cũ. Cần:

- Phân biệt `event_time`, `observed_at` và `ingested_at`.
- Tie-break theo authoritative source version/sequence khi có.
- Temporal snapshots và revisions để tái dựng trạng thái đúng.
- Bounded lateness/backfill windows.
- Corrections có provenance, không xóa audit.
- Dedupe event IDs/retries.
- Clock skew bounds và timezone normalization.
- Manual review khi evidence conflict.
- Metric versions được pin để so lịch sử cùng định nghĩa.
- Annotation cho scope expansions và retroactive reclassification.

### Báo cáo thay số do corrections

Nếu count ngày thứ Hai được sửa từ 4→6 vì phát hiện 2 paths cũ, phải ghi **measurement correction**, không gọi đó là “2 exposures mới hôm nay”. Nếu 2 assets vừa mở thật ngày thứ Ba, mới tính **new episodes**. Hai chuyện khác nhau cho xử lý nguyên nhân gốc.

## 44. Dashboard thiết kế tốt: nhìn được số và sự không chắc chắn

Một dashboard tối thiểu nên có:

| Panel | Hiển thị | Caveat |
| --- | --- | --- |
| Current confirmed unauthorized assets | Count as-of snapshot | Nêu unit/scope/time |
| Sensitive confirmed exposures | By classification/category | Unknown labels riêng |
| Potential exposure candidates | Pending validation | Không gộp confirmed |
| Unknown/untested assets | Coverage gap | Không biểu diễn là zero |
| Assessed/inventoried coverage | Percent + numbers | Chỉ đúng inventory scope |
| Age/open-duration buckets | 0–1d/1–7d/… theo policy | Unknown start separate |
| Time-to-verified-contain | Median/p95 by risk tier | Sample size + missing |
| New/fixed/reopened episodes | Trend theo event_time | Scope/rule versions |
| Top exposed surfaces | API/SaaS/object/CDN/CI | Denominator khác nhau |
| Owner/action backlog | PENDING/UNKNOWN/overdue | Hạn chế truy cập |
| Historical copies/reconciliation | Current closed vs ongoing impact | Không gộp closure |
| Scanner health | Success/freshness/permission | Mất quyền → alerts |
| Source/recipient lineage | Restricted detailed view | Không công khai vulnerable URLs |

### Không dùng badge “0 = safe” khi coverage thấp

Một con số `0 confirmed` cùng `40% coverage` và `120 unassessed` phải được diễn giải là **chưa xác nhận exposure trong phạm vi đã kiểm**, không phải “không có public exposure”. Nếu executive chỉ xem count mà bỏ panel coverage, governance cần thay cách trình bày.

### Ví dụ câu báo cáo

> Trong đợt snapshot X, nhóm kiểm chứng **3 assets** đang có đường đọc công khai ngoài phạm vi cho phép; **1 candidate** cần xác minh thêm. Hệ mới đánh giá **8/9 tài sản đã đăng ký** trong phạm vi demo, còn **1 chưa scan** và **1 có đường đọc nhưng thiếu xác nhận approval**. Chưa có cơ sở kết luận số chủ thể thực sự bị truy cập hoặc mọi bản sao đã được xử lý.

Các con số chỉ là tình huống học tập sẽ được tính ở bài tập, không phải dữ liệu tổ chức thật.

## 45. Test matrix cho metric và các đường public

| Test | Điều kiện | Expected |
| --- | --- | --- |
| M-001 | Asset có 2 public URLs | Unique asset count = 1 |
| M-002 | Hai assets cùng content hash nhưng khác tenant | Không tự dedup thành một |
| M-003 | Brochure approved-public đúng revision | Không trong unauthorized count |
| M-004 | Revision mới chứa field restricted | Approval cũ không tự cover |
| M-005 | Bucket policy wildcard nhưng effective deny | Config potential, không confirmed |
| M-006 | Anonymous test principal đọc synthetic object | Confirm path trong test scope |
| M-007 | HTTP 200 trả login/error page | Không tự content accessible |
| M-008 | 403 tại origin, CDN cache vẫn readable | Exposure vẫn còn ở CDN path |
| M-009 | Bucket list disabled, object GET public | Tính public object |
| M-010 | Presigned URL issued đúng scope/TTL | Không auto incident |
| M-011 | Link bị lộ vào public CI logs | Reassess capability exposure |
| M-012 | SaaS anyone-with-link ngoài approval | Confirm/review theo metric predicate |
| M-013 | Org-wide share nhưng không anonymous | Separate internal oversharing metric |
| M-014 | Cross-tenant authenticated read | Authorization incident; phân biệt public metric |
| M-015 | API dynamic endpoint lộ dataset không có asset mapping | Endpoint metric, asset count UNKNOWN |
| M-016 | Public object thuộc test-only synthetic asset | Classification/test scope, not auto PII breach |
| M-017 | Product SKU bị detector coi phone | False positive/context review |
| M-018 | Public source map không chứa secrets | Review content/classification |
| M-019 | Public git commit chứa live token | Secret incident, revoke and check history |
| M-020 | Secret đã xóa ở HEAD, còn archive/fork | Historical target review |
| M-021 | API output masked nhưng có stable subjectRef | Re-identification review |
| M-022 | BI aggregate một người với identifier | Sensitive/public review |
| M-023 | RAG chunk từ restricted source public | Source classification/lineage |
| M-024 | Shadow SaaS share chưa inventory | Discovery gap/escalation |
| M-025 | Subprocessor public link theo vendor notice | Vendor-reported separate, reconcile |
| M-026 | Backup snapshot private nhưng restore config nguy hiểm | Potential unsafe restore risk |
| M-027 | Old object version vẫn public sau delete marker | Exposed target remains |
| M-028 | CDN invalidation requested, chưa effective | Not verified closed |
| M-029 | HTTP cache trả personalized data khác người | Auth/cache key finding |
| M-030 | Data classification UNKNOWN, public path confirmed | Public count, sensitivity UNKNOWN |
| M-031 | Config potential, content RESTRICTED | Potential sensitive, không confirmed access |
| M-032 | Scanner IAM read grant bị thu hồi | UNKNOWN/coverage drop, không 0 |
| M-033 | Scan stale hơn threshold | Stale separate |
| M-034 | Scanner v2 tìm thêm paths cũ | Measurement correction, not new event |
| M-035 | Audit event tới trễ | Reconstruct event-time correctly |
| M-036 | Same asset opened, closed, reopened | 1 asset / 2 episodes |
| M-037 | Một exposure có 10.000 rows | 1 asset, records separate |
| M-038 | 3 URLs của cùng document | Asset 1, paths 3 |
| M-039 | Resource là public bucket chứa 100 objects | Bucket metric != object metric |
| M-040 | Scanner output duplicate events | Idempotent count |
| M-041 | Missing publication approver | Approval UNKNOWN, no silent allow |
| M-042 | Publication expired | Reassess unauthorized status |
| M-043 | Wrong tenant metadata in scanner result | Authz/provenance validation fail |
| M-044 | Client gửi state VERIFIED_CLOSED | Trusted workflow denies unauthorized write |
| M-045 | Remediation lệnh success, path vẫn readable | Current count remains exposed |
| M-046 | Endpoint blocked, leaked copy already downloaded | Current count down, incident continues |
| M-047 | Log/backup copies unknown | PENDING/UNKNOWN in lifecycle |
| M-048 | Secret rotated, token old still works | Verification fail |
| M-049 | Synthetic canary not seen at one sink | PASS within scope only |
| M-050 | Public API automatically crawled real customer IDs | Unsafe test design fail |
| M-051 | Metric dashboard public with vulnerable refs | New exposure finding |
| M-052 | Asset outside inventory but network shows public path | Unregistered finding, not counted as assessed |
| M-053 | Report writes 0% exposure with only 40% coverage | Reporting fail |
| M-054 | Reclassification upgrades data class | Sensitive submetric recalculated with history |
| M-055 | One path verified closed, another still open | Asset remains counted |
| M-056 | Historical observation last seen OPEN, no fresh scan | STALE/UNKNOWN, not definite current |
| M-057 | Approved-public content with customer PII injected | Publication scope/content review fail |
| M-058 | Vendor claim no copies after delete, no verification scope | ACK vs verified distinction |
| M-059 | Multiple cloud accounts share alias resource ID | Scope-aware dedup required |
| M-060 | Incident risk score low due asset count=1 but key is live | Escalation rule test fail |

### Phương pháp kiểm

Không chỉ unit test hàm `COUNT(DISTINCT)`. Cần test **discovery, policy evaluation, classification mapping, dedup, temporal joins, freshness, authorized principal checks, process controls, vendor copies và reporting semantics**. Test về dữ liệu nhạy cảm nên dùng **synthetic fixtures**, không thực hiện unauthorized scans/downloads.

## 46. Synthetic canary và kiểm đường đã đóng

Dùng dữ liệu thử giả có marker riêng, không dùng email/số giấy tờ thật.

```json
{
  "assetRef": "DOC-PUBLIC-TEST-104",
  "tenantRef": "TENANT-TEST-A",
  "sourceEnvironment": "ISOLATED_SYNTHETIC_TEST",
  "classificationRef": "RESTRICTED_TEST",
  "contentMarker": "SYNTHETIC_PUBLIC_EXPOSURE_CANARY_6M3",
  "fakeContact": "public-exposure-test@example.test",
  "fakeSecret": "FAKE_PUBLIC_EXPOSURE_TOKEN_6M3",
  "sourceRevision": 3
}
```

### Assertions

```text
GIVEN synthetic restricted object and no public approval
WHEN test-only bucket path is configured temporarily public
THEN scanner detects public candidate
 AND authorized test checks confirm access within scope
 AND logical asset count increments once

GIVEN the same synthetic object is also reachable at test CDN
WHEN scanner sees both bucket and CDN
THEN unique asset count remains one
 AND public path count reflects both verified paths

GIVEN a synthetic brochure with valid publication approval
WHEN anonymous test principal opens it
THEN it is counted as approved-public, not unauthorized

GIVEN restricted synthetic object is remediated at bucket origin
WHEN CDN still serves a cached version
THEN asset remains in exposed count
 AND remediation status is pending for CDN target

GIVEN all known public paths have been verified denied
WHEN metric snapshot is computed
THEN asset exits current confirmed exposed stock
 AND historical episode/incident/evidence remains

GIVEN scanner loses permission to observe a test account
WHEN scheduled collection runs
THEN coverage decreases and UNKNOWN increases
 AND count is not silently forced to zero

GIVEN link expires but vendor may retain a downloaded copy
WHEN link access is verified denied
THEN current public path may close
 AND historical recipient copy remains for lifecycle review
```

### Quy tắc canary

- Chỉ thử trong account/tenant/test environment được phê duyệt.
- Bật một public path test có phạm vi, TTL và owner; **không tạo public access cho dữ liệu người thật**.
- Cleanup test resources và negative-test proof sau mỗi run.
- Kiểm các sink được xác định: bucket, CDN, link, broker, logs, CI, SaaS khi có quyền.
- Không coi absent string match là bằng chứng mọi derived/encoded copies không có.
- Đo test principal, timestamp, source/region/policy version.
- Việc tạo synthetic public access trong test nên được **giới hạn mạng/scope và phê duyệt theo safety policy**, không giả lập unsafe endpoint trên Internet mở nếu không cần.
- Các vấn đề chưa quan sát được vẫn báo UNKNOWN.

## 47. Tabletop: một sự cố public exposure đi từ detect tới closed

### Kịch bản

Một scan cho thấy object chứa tài liệu identity có public read path ở bucket, CDN và một SaaS share. Security đã sửa bucket policy nhưng chưa biết CDN và vendor cache.

### Diễn tập

1. Incident owner xác minh alert và classification.
2. Data owner xác định source asset/tenant/version/purpose.
3. Team đo count: **1 logical asset, 3 paths** nếu cả ba confirmed unauthorized.
4. Security chặn đường bucket ngay, preserve forensic evidence tối thiểu.
5. CDN owner thực hiện invalidation rồi verify với test principal/metadata.
6. SaaS owner revoke share và yêu cầu processor ACK theo scope.
7. Privacy/legal đánh giá likelihood of unauthorized access, subject impact và notification.
8. Team tìm old versions, object replication và backup.
9. Data lifecycle owner xây copy manifest và remediation states.
10. Metric snapshot tiếp theo phân biệt current exposed asset vs unresolved historical copies.
11. CI thêm synthetic regression test để ngăn public by default.
12. PIR cập nhật guardrails, publish approval và scanner coverage.

### Câu hỏi tabletop

- Ai có quyền emergency change?
- Nếu asset còn một CDN path, metric chính là bao nhiêu?
- Nếu CDN không cho quan sát edge ở một region, có được verified closed không?
- Nếu scanner bị mất permission, dashboard hiển thị gì?
- Có cần thông báo người dùng hay regulator không, ai đánh giá?
- Một báo cáo “all resolved” khi vendor chưa trả ACK là sai ở phạm vi nào?
- Khi public content phiên bản mới có sensitive field, publication approval cũ còn áp không?
- Khi bucket đóng nhưng ảnh đã tải, current exposure khác historical impact thế nào?

**Tabletop kiểm tính sẵn sàng của quy trình, không chứng minh hệ thống production hiện an toàn.**

## 48. Lộ trình triển khai public exposure count

### Pha A — Metric contract và asset inventory

1. Xác định stakeholder, security/data owner, phạm vi module.
2. Định nghĩa public predicate và approved-public exceptions.
3. Chọn primary unit unique logical asset; ghi metrics phụ.
4. Inventory source assets, labels, owners, purpose và lineage.
5. Inventory external surfaces, cloud accounts, SaaS/workspaces, CDN, backups, CI.
6. Định nghĩa evidence confidence, dedup keys và freshness.
7. Xác định excluded/unknown sources và escalation.

### Pha B — Discovery và verification an toàn

8. Thu config read-only và effective policy evaluation khi có quyền.
9. Tạo synthetic test assets và canaries.
10. Mapping storage objects, APIs, links, resources và derived copies.
11. Xác minh selected confirmed cases không tải raw ngoài quyền.
12. Liên kết approved publication registry.
13. Bổ sung versions/regions/tenants/time semantics.
14. Thử scanner false positives/false negatives, unregistered resources.

### Pha C — Aggregation, dashboard và alerts

15. Build latest-authoritative state theo path/time.
16. Dedup assetRef, count paths/episodes riêng.
17. Gắn classification/approval/purpose và confidence.
18. Tính numerator, denominator, coverage, unknown/stale.
19. Dashboard split approved/unauthorized/potential.
20. Risk-based alerts + owner/escalation, không chỉ threshold tổng.
21. Lưu metadata-only evidence, không tạo kho PII mới.

### Pha D — Containment, lifecycle và feedback

22. Triển khai emergency block/revoke/invalidation.
23. Verify per path/region/recipient, không đóng khi chỉ execution success.
24. Review historical downloads, incidents, notifications khi applicable.
25. Reconcile logs, replicas, processors, backups và data deletion/hold.
26. Đo time-to-contain, reopen, unknown gaps, scanner freshness.
27. Thêm IaC/CI/regression tests từ findings.
28. Quản policy versions/reclassification/backfill.
29. Đánh giá metric quality theo risk và business impact.
30. Báo những đường không quan sát được và residual risk.

### Exit criteria

Chỉ có dashboard số đẹp không đủ. Một rollout khả dụng cần **metric definition, reliable asset identity, trusted approval, representative sources, coverage, verified-path evidence, no-raw observability, remediation ownership và lifecycle links**.

## 49. Những lỗi đo lường và quản trị thường gặp

1. **Đếm URLs thay unique assets**, metric phình vì aliases/CDN.
2. **Đếm buckets thay objects**, không cùng đơn vị qua báo cáo.
3. **Đếm snapshots mỗi ngày rồi cộng thành incidents**, sai stock/flow.
4. **Coi public cấu hình = confirmed accessible**, không effective permission check.
5. **Coi reachable HTTP host = dữ liệu public**, nhầm network và content.
6. **Coi HTTP 200 = data leak**, có thể login/error page.
7. **Coi 403 ở origin = mọi path đóng**, bỏ CDN/old URLs.
8. **Coi public assets luôn vi phạm**, tính cả brochure approved.
9. **Coi label PUBLIC tự là publication approval**, client có thể spoof.
10. **Không bind approval với content version**, dữ liệu mới bị public sai.
11. **Một object có nhiều versions đếm trùng logic asset**, thiếu lineage.
12. **Dedupe chỉ bằng hash giữa tenants**, gộp sai resources.
13. **Không có assetRef stable**, count lên xuống do IDs đổi.
14. **Scanner chỉ quét một cloud account nhưng báo toàn công ty**, overclaim.
15. **Scanner hết IAM rights → count 0**, lỗi nghiêm trọng.
16. **Không ghi last scan freshness**, snapshot cũ thành fact mới.
17. **Unknown được gán safe**, metrics giảm giả.
18. **Potential được gộp confirmed**, làm báo cáo thiếu chính xác.
19. **Confirmed accessibility được gọi confirmed exfiltration**, thổi phồng.
20. **Không có access log nên nói không ai đọc**, suy sai.
21. **Một sensitive asset có 100k rows bị gọi 100k assets**, sai unit.
22. **Một live secret public không được ưu tiên vì chỉ 1 item**, bỏ risk.
23. **Link có TTL bị coi luôn an toàn**, bỏ leak/reuse/expiry semantics.
24. **Tất cả presigned URLs đều bị coi sự cố**, false positives.
25. **Public share không indexed được coi private**, sai bearer capability.
26. **Org-wide share bị lẫn anonymous metric**, định nghĩa sai.
27. **IDOR cross-tenant bị bỏ qua vì không anonymous**, thiếu metric riêng.
28. **Không kiểm object keys/EXIF/PDF metadata**, data leak phụ.
29. **Không inventory backup/test restores**, historical copies.
30. **Không inventory SaaS/processor public exports**, blind spots.
31. **DLP no match coi nội dung không sensitive**, parser/image misses.
32. **Hash/email token được coi anonymous**, re-identification risk.
33. **AI embeddings/chunks được coi non-personal mặc định**, thiếu source lineage.
34. **Không kiểm Git history/release artifacts**, secret exposure còn.
35. **Force-push rồi nói key chưa từng lộ**, historical disclosure.
36. **Không verify rotated token thực sự revoked**, attack path còn.
37. **Không kiểm CDN invalidation ở edge**, premature closure.
38. **Thấy remediation ticket resolved thì xóa count**, không path evidence.
39. **Không có distinction current closed vs historical copies**, sai báo cáo.
40. **Vendor ACK received được coi all copies deleted**, thiếu targets.
41. **Coi backup private là không rủi ro restore**, bỏ unsafe restore.
42. **Incident closure chỉ dựa trend count giảm**, không risk assessment.
43. **Hardcode một time-to-contain cho mọi class**, bỏ criticality.
44. **Dùng production PII để tạo canary**, tạo exposure mới.
45. **Tự tải public bucket thật để chứng minh**, tăng phạm vi xử lý.
46. **Đẩy raw vulnerable URLs/tokens vào dashboard public**, thêm leak.
47. **Không so event_time với ingest_time**, late events báo reopen giả.
48. **Scanner version update không annotate trend**, cải thiện visibility bị coi deterioration.
49. **Không báo mẫu số và coverage**, rate gây hiểu lầm.
50. **Một run test xanh được coi tất cả sources đã an toàn**, thiếu coverage.
51. **Không có owner cho UNKNOWN/PENDING**, tồn tại vô hạn.
52. **Không bảo vệ dữ liệu audit/metric**, inventory thành mục tiêu nhạy cảm.
53. **Báo metric là bằng chứng pháp lý đã hay chưa breach**, vượt phạm vi.
54. **Không giữ source revisions/tombstones khi restore**, hồi sinh public old data.
55. **Không có manual review cho ambiguous approval**, tự phán public hợp lệ.
56. **Chỉ nhìn count, bỏ duration và repeated reopen**, không thấy root cause.
57. **Dùng con số thấp để thưởng đội nên giấu findings**, tạo incentive không lành mạnh.
58. **Không phân biệt chương Metrics với incident handling**, đo số mà không có workflow sửa.
59. **Bỏ test release gates cho public-by-default**, exposure tái phát.
60. **Tuyên bố đã QA học thuật chỉ vì file Markdown readback PASS**, nhầm giai đoạn.

## 50. Bài thực hành tổng hợp: tính số phơi lộ của nền tảng giả lập

### 50.1. Kiến trúc và assets

Một nền tảng xác minh danh tính có:

- **A — Data catalog:** authoritative asset refs và classification.
- **B — Production object store:** identity images, PDF, versions.
- **C — CDN:** public delivery và caches.
- **D — Web/API:** status endpoints, old API versions.
- **E — SaaS collaboration:** share links, dashboards.
- **F — CI/Git:** build artifacts, version history.
- **G — Observability:** APM logs, trace exports.
- **H — Analytics/RAG:** derived datasets/chunks.
- **I — Cloud backup:** snapshots/restore.
- **J — Third-party vendor:** OCR/processor data and copies.
- **K — Access/egress guard:** IAM, policy, publication approval.
- **L — Incident/copy ledger:** findings, revisions, evidence, verification.
- **M — Synthetic test catalog:** canaries and fake credentials.

Mọi tài sản/mã trong phần này **đều giả lập**, không chứa dữ liệu người thật.

### 50.2. Snapshot tại 09:00 UTC, ngày 30/11/2026

Giả sử inventory có đúng **9 logical assets** và scanner đã đánh giá đủ để đưa ra trạng thái được mô tả cho **8 assets**, chỉ riêng asset G chưa scan. Dùng định nghĩa unique confirmed unauthorized assets.

| Asset | Classification | Paths/trạng thái | Approval | Tính vào confirmed? |
| --- | --- | --- | --- | --- |
| **DOC-A** | RESTRICTED | Bucket + CDN đều confirmed readable | Không approved | Có — 1 asset, 2 paths |
| **DOC-B** | CONFIDENTIAL | SaaS anyone-with-link confirmed readable | Không approved | Có — 1 asset, 1 path |
| **BROCHURE-C** | PUBLIC | Website confirmed readable | Approved đúng version | Không |
| **DOC-D** | INTERNAL | Config public candidate, chưa effective check | Chưa xác định | Không; potential |
| **DOC-E** | RESTRICTED | Old object version confirmed readable | Không approved | Có — 1 asset, 1 path |
| **DOC-F** | INTERNAL | Private path verified | Không cần public approval | Không |
| **DOC-G** | UNKNOWN | Chưa scanner được account | UNKNOWN | Không; unknown/unassessed |
| **DOC-H** | CONFIDENTIAL | Share readable, publication approval UNKNOWN | UNKNOWN | Chưa vào confirmed unauthorized; review |
| **DOC-I** | INTERNAL | Private path verified | Không cần public approval | Không |

### 50.3. Kết quả tính từng bước

- **Confirmed unauthorized exposed logical assets:** DOC-A, DOC-B, DOC-E = **3**.
- **Confirmed unauthorized exposed paths:** DOC-A có 2, DOC-B 1, DOC-E 1 = **4**.
- **Confirmed sensitive unauthorized exposed assets:** cả ba thuộc CONFIDENTIAL/RESTRICTED = **3**, theo nhãn đã xác minh.
- **Approved public:** BROCHURE-C = **1**.
- **Potential config needing check:** DOC-D = **1**.
- **Assessment/approval uncertainty:** DOC-H = **1**.
- **Unassessed asset:** DOC-G = **1**.
- **Inventory total:** **9**.
- **Assets đã được scan/assess ở mức ít nhất một path:** **8**.
- **Assessed coverage:** \(8/9 \approx 88{,}9\%\).
- **Observed confirmed unauthorized proportion among assessed:** \(3/8=37{,}5\%\) trong bộ demo nhỏ, **không dùng làm ước lượng thực tế chung**.

**Lưu ý:** Count “uncertain” có thể chồng lấp với confirmed nếu asset có nhiều paths trạng thái khác nhau. Trong bộ ví dụ này các dòng được thiết kế không chồng nhau để dễ học; một dashboard production không được cộng confirmed+potential+unknown như thể là partition nếu chưa định nghĩa precedence.

### 50.4. Diễn biến trong ngày

- **09:05:** Security xác nhận DOC-A có hai đường public.
- **09:15:** Owner chặn bucket policy DOC-A.
- **09:25:** CDN vẫn còn cache DOC-A: **asset vẫn có 1 public path**, confirmed unique count vẫn 3.
- **09:40:** CDN path được verified closed: DOC-A rời current count nếu không còn path khác; current confirmed count còn DOC-B và DOC-E = **2** (giả định các assets khác không đổi).
- **10:00:** SaaS owner gửi request revoke DOC-B link nhưng chưa có verification: **count vẫn 2**.
- **10:20:** Verified DOC-B link denied: current count còn DOC-E = **1**.
- **11:00:** DOC-E old object version bị chặn theo đúng path và verified closed: current confirmed count = **0**, **chỉ trong known measured scope**.
- **11:10:** Incident report xác định DOC-A đã có possible downloads trước 09:40 nhưng log chưa đủ: historical accessed/exfil **UNKNOWN**, dù current count = 0.
- **11:20:** DOC-G vẫn chưa scan; DOC-D và DOC-H chưa kết luận. Không được tuyên bố **toàn hệ hết exposure**.

### 50.5. Câu hỏi thực hành

1. Nếu scanner lưu mỗi bucket/CDN path làm một finding, tại 09:00 có bao nhiêu confirmed findings/path và bao nhiêu unique logical assets?
2. Vì sao BROCHURE-C không thuộc unauthorized count?
3. Tại sao DOC-D chưa đếm confirmed?
4. DOC-H confirmed readable nhưng approval unknown: vì sao không tự loại là safe?
5. Tại sao count DOC-A chưa giảm lúc 09:25?
6. Khi bucket và CDN đã đóng, có tự kết luận chưa ai tải DOC-A không?
7. Khi DOC-E old version bị closed, backup snapshot nào cần review riêng?
8. Tính assessed coverage và giới hạn suy diễn tỷ lệ 3/8.
9. Thiết kế `assetRef/pathRef/contentRevisionRef` để dedup.
10. Tạo YAML/JSON observation cho DOC-E và DOC-H, đảm bảo không raw PII.
11. Viết SQL query count distinct assets trong bảng trusted effective facts.
12. Viết Python unit tests cho public approved/unknown/multi-path.
13. Thiết kế alert critical khi restricted DOC-E mở dù count = 1.
14. Xác định possible legal/incident escalation cho DOC-A/B/E.
15. Lập copy manifest cho DOC-A CDN/old versions/vendor/lifecycle.
16. Thiết kế synthetic canary test verify closure mà không đọc production hồ sơ.
17. Bổ sung 10 negative tests chống stale scan, overcount, wrong approval, missing classification.
18. Viết báo cáo current count và residual risks tại 11:20.

### 50.6. Hướng giải tham khảo

| Bài toán | Cách giải |
| --- | --- |
| Đếm tại 09:00 | 3 unique assets, 4 public paths |
| Public brochure | Có approved-public exact version |
| DOC-D | Config-only candidate, thiếu effective check |
| DOC-H | Readable nhưng approval unknown: cần review |
| DOC-A tại 09:25 | CDN vẫn mở; distinct asset còn counted |
| Sau DOC-A closure | Historical access/copies vẫn cần assessment |
| DOC-E old version | Version-aware object+replica/backup tracking |
| Coverage | 8/9; unknown DOC-G không tự safe |
| Dedup | Canonical assetRef + versions/path mapping |
| Sensitive impact | Separate subject/record/access assessment |
| Critical alert | Classification+access confirmed triggers, không chờ 10 assets |
| Copy cleanup | Per-target PENDING/VERIFIED/UNKNOWN |
| Closure | Current public count vs incident reconciled riêng |
| Quality | Scanner permission/freshness/approval/version validation |

### 50.7. Ví dụ báo cáo ở 11:20

```text
Metric: PUBLIC-EXPOSURE-COUNT-V1 (synthetic example)
Snapshot: 2026-11-30T11:20:00Z
Unit: distinct logical assets with confirmed unauthorized public read
Scope: 9 inventoried demo assets, 8 with an observed assessment

Current confirmed unauthorized public assets: 0
Confirmed unauthorized accessible paths currently remaining: 0
  (among known paths with verified NOT_APPROVED status)
DOC-H: confirmed readable share, but publication approval UNKNOWN

Potential/unknown:
  - DOC-D: public configuration candidate, effective access pending
  - DOC-H: readable path but publication approval not established
  - DOC-G: no fresh scan / missing access to one account

Historical incident/copy work still open:
  - DOC-A CDN/object copies and possible earlier downloads
  - DOC-B recipient-download history and SaaS retention
  - DOC-E old-version/replica/backup reconciliation

Conclusion: NO_CONFIRMED_OPEN_PATHS_IN_TESTED_SCOPE_AT_SNAPSHOT.
Not supported: ALL_ORGANIZATION_ASSETS_SAFE.
Not supported: NO_UNAUTHORIZED_HISTORICAL_ACCESS.
Not supported: ALL_HISTORICAL_COPIES_ERASED.
```

Đây là một **báo cáo giả lập**. Trong môi trường thật, metric snapshot cần kèm scope/exclusions, scan versions, approval sources và signed/authorized evidence.

## 51. Câu hỏi tự kiểm tra

1. “Public exposure count” có phải mặc định là số người bị ảnh hưởng không?
2. Một asset có hai đường public nên tính hai trong unique-asset metric không?
3. Một bucket public chứa 100 objects có luôn tương đương count 100 không?
4. HTTP 200 tại endpoint có tự chứng minh restricted data đã bị đọc không?
5. Internet reachable và anonymously readable có thể khác nhau không?
6. Một brochure có approved publication đúng revision nên luôn tính unauthorized exposure không?
7. Config wildcard policy có thể bị explicit deny chặn không?
8. Public access được xác minh có tự chứng minh attacker đã exfiltrate dữ liệu không?
9. Public path của một identity image có thể cần ưu tiên hơn nhiều public brochure không?
10. Presigned URL hợp lệ có luôn là incident không?
11. Anyone-with-link có thể cho người ngoài truy cập dù không indexed không?
12. Public API bị lỗi cross-tenant nhưng cần login có nhất thiết thuộc anonymous public metric không?
13. Scanner thiếu quyền hoặc stale có nên báo zero current exposure như sự thật không?
14. Confirmed và potential findings có cần tách khi báo số không?
15. Cần dedup theo asset identity/lineage thay vì URL checksum đơn thuần không?
16. Có cần mẫu số và assessed coverage khi báo exposure rate không?
17. Số lần daily snapshots cộng lại có bằng số incidents không?
18. First detected time có luôn bằng exposure start time không?
19. Source bucket ACL fixed có tự làm CDN cache private ngay không?
20. Một link đã revoke có chứng minh file chưa từng bị tải không?
21. Live credential public có cần revocation và kiểm actual use không?
22. AI embeddings và RAG chunks có thể liên kết về sensitive source không?
23. Hash email có tự làm export anonymous không?
24. Vendor ACK “closed” có tự chứng minh mọi backups đã xóa không?
25. Một verified current count = 0 có đồng nghĩa không có historical risk không?
26. Có nên dùng synthetic fixtures/canary thay tải raw production để test không?
27. Metric registry/alert có thể tự phơi lộ vulnerable URLs/secrets không?
28. Một scanner v2 nhìn thấy nhiều tài sản cũ hơn có tự nghĩa là số incident mới tăng không?
29. Khi late event tới, nên xét event time và version để không báo reopen giả không?
30. YAML/SQL/Python code ví dụ có tự chứng minh metric đang vận hành an toàn không?

**Đáp án:** Câu 1–4, 6, 8, 10, 12, 13, 17–20, 23–25, 28 và 30 là **không**. Các câu 5, 7, 9, 11, 14–16, 21, 22, 26, 27 và 29 là **có**.

Ở câu 12, “có thể cần metric authorization riêng” mới là giải thích đúng: nếu metric chính được định nghĩa **anonymous public**, lỗi authenticated cross-tenant **không tự thuộc** metric đó, nhưng vẫn là rủi ro phải phát hiện và xử lý. Mỗi câu trả lời nên nêu **unit, predicate, access evidence, approval, classification, source/version, time và scope**.

## Thuật ngữ nhanh

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| **Public exposure count** | Số asset/đường công khai theo định nghĩa metric |
| **Logical asset** | Đơn vị dữ liệu nghiệp vụ ổn định qua aliases/copies |
| **Public path** | Đường truy cập/capability có thể mở tài sản |
| **Anonymous readability** | Khả năng đọc không có danh tính được cấp quyền |
| **Internet reachable** | Route có thể kết nối từ Internet, không đủ chứng minh readable |
| **Approved public** | Công khai đúng version/recipient/purpose có phê duyệt |
| **Unauthorized public** | Đường công khai ngoài chính sách/phạm vi được duyệt |
| **Potential finding** | Tín hiệu có khả năng exposed, chưa verify |
| **Confirmed accessible** | Bằng chứng đọc được trái quyền theo test được phép |
| **Actual access/exfiltration** | Sự kiện đọc/tải có evidence độc lập |
| **Asset count** | Đếm distinct assetRef |
| **Path count** | Đếm distinct public access paths |
| **Exposure episode** | Khoảng một asset/path liên tục ở trạng thái exposed |
| **Stock** | Count tại một thời điểm |
| **Flow** | Số assets/episodes mở/đóng trong kỳ |
| **Coverage** | Tỷ lệ inventory được đánh giá theo tiêu chí freshness |
| **Dedup** | Chuẩn hóa identity tránh đếm alias/versions trùng |
| **First detected** | Lần đầu phát hiện, không nhất thiết là ngày bắt đầu |
| **Time-to-contain** | Thời gian tới khi kiểm đường đã được chặn |
| **Stale observation** | Bằng chứng quá cũ để khẳng định current state |
| **Verified closed** | Đường đã được kiểm chặn với principal/time/method rõ |
| **Residual risk** | Rủi ro historical/unknown còn sau containment |
| **Restore gate** | Kiểm policy/deletion/label hiện hành trước phục vụ bản restore |
| **Synthetic canary** | Dữ liệu giả nhận diện được để kiểm đường truyền |

## Ghi nhớ

**Public exposure count chỉ có ý nghĩa khi đi cùng định nghĩa và độ phủ.** Trước khi đếm, chọn **đơn vị (logical asset hay public path), exposure predicate, approved-public scope, data classification, nguồn evidence và snapshot time**. Phân biệt **reachable, readable, indexed và actually accessed/exfiltrated**; một cấu hình có vẻ public chưa phải chứng cứ đọc được, và việc đọc được không tự chứng minh đã có actor lấy dữ liệu. Đếm **distinct assetRef**, giữ phiên bản và paths riêng; báo **confirmed, potential, stale, unknown** cùng mẫu số và assessed coverage. Public brochure được duyệt không tự là unauthorized exposure; nhưng một object/restricted log/secret, SaaS share, CDN cache, API, RAG dataset hoặc backup có đường public trái scope phải được **risk triage** dù count chỉ 1. Khi remediation, cần **verify từng access path**, không coi lệnh ACL/patch hoặc vendor ACK là all closed. Việc current count giảm về 0 không xóa **historical downloads, processor copies, old versions, backup/restore, notification và deletion obligations**. Dùng **synthetic canary và metadata-only evidence** để test, không tạo production copies hoặc phát tán tài liệu thật. Dashboard hiệu quả phải thể hiện **coverage, freshness, time-to-contain, reopen, owner và PENDING/UNKNOWN**, để chỉ số phục vụ giảm phơi lộ thực chứ không chỉ giảm số trên biểu đồ.
