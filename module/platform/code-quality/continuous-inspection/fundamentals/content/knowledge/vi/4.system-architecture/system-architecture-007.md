# Lưu kết quả, lịch sử và cấu hình để truy nguyên

Một hệ thống đánh giá chất lượng mã liên tục chỉ hữu ích lâu dài khi nhóm có thể trả lời được ba câu hỏi: **lần kiểm tra nào đã chạy trên mã nguồn nào, lần kiểm tra đó dùng cấu hình nào, và kết quả cụ thể ra sao?** Nếu chỉ lưu một dấu xanh hoặc đỏ trên pull request (PR), nhóm sẽ khó giải thích vì sao quality gate thất bại, so sánh chất lượng giữa các commit, điều tra một cảnh báo đã biến mất, hoặc tái hiện kết quả cũ sau khi rule và công cụ thay đổi.

Vì vậy, hệ thống cần lưu có cấu trúc kết quả phân tích, lịch sử chạy và phiên bản cấu hình. Mỗi lần kiểm tra phải liên kết được với commit, PR hoặc pipeline tương ứng; ghi nhận phiên bản scanner, rule, quality profile và quality gate; đồng thời giữ các báo cáo gốc cần thiết để kiểm chứng. Dữ liệu được tổ chức tốt giúp nhóm truy nguyên quyết định chất lượng, theo dõi xu hướng coverage, duplication và complexity, cũng như cải tiến quy trình dựa trên bằng chứng.

## 1. Truy nguyên có nghĩa là gì?

Truy nguyên (traceability) là khả năng lần theo mối liên hệ giữa mã nguồn, cấu hình, lần thực thi, kết quả và quyết định được đưa ra từ kết quả đó. Với một lần phân tích cụ thể, người xem cần xác định được:

- Mã nguồn nào đã được kiểm tra: repository, commit SHA, nhánh, PR và commit đích hoặc baseline dùng để so sánh.
- Khi nào và ở đâu kiểm tra chạy: thời điểm bắt đầu/kết thúc, pipeline hoặc job, môi trường thực thi và trạng thái cuối.
- Công cụ nào đã chạy: tên và phiên bản scanner, plugin, runtime và các thành phần ảnh hưởng đến kết quả.
- Cấu hình nào đã áp dụng: rule đang bật, quality profile, quality gate, tham số, phạm vi file, danh sách loại trừ và phiên bản cấu hình.
- Kết quả nào được tạo ra: issue, severity, vị trí mã, metric, báo cáo coverage, log cần thiết và trạng thái từng bước.
- Vì sao hệ thống cho phép hoặc chặn thay đổi: từng điều kiện quality gate, giá trị đo được, ngưỡng áp dụng và kết luận.

Một trang PR chỉ hiển thị `Quality Gate: Failed` là chưa đủ. Người phát triển cần mở được chi tiết, chẳng hạn điều kiện coverage của mã mới yêu cầu tối thiểu theo chính sách nhưng giá trị đo được thấp hơn ngưỡng, hoặc có issue mới thuộc mức độ phải xử lý. Họ cũng cần biết kết quả đó được tính bằng profile và gate phiên bản nào.

## 2. Kiến trúc lưu trữ tổng quát

Một kiến trúc thường chia trách nhiệm thành các thành phần: nơi điều phối lần kiểm tra, bộ thực thi scanner, bộ tiếp nhận và chuẩn hóa kết quả, kho metadata, kho artifact và dịch vụ truy vấn/báo cáo. Cách triển khai có thể gộp một số thành phần trong dự án nhỏ, nhưng ranh giới dữ liệu nên rõ ràng.

```mermaid
flowchart TD
    A[Commit / Pull Request / Lịch chạy] --> B[CI Orchestrator]
    B --> C[Tạo Inspection Run ID]
    C --> D[Scanner + Config Snapshot]
    D --> E[Báo cáo gốc và log]
    E --> F[Artifact Storage]
    E --> G[Parser / Result Normalizer]
    G --> H[Metadata Store]
    H --> I[Quality Gate Evaluator]
    I --> H
    H --> J[Report API / Dashboard]
    J --> K[PR Status / Lịch sử / Điều tra]
    F --> J
    L[Config Registry / Git] --> D
    L --> H
```

Luồng dữ liệu điển hình:

1. Khi có commit, PR hoặc lịch quét, CI tạo một bản ghi inspection run với mã định danh duy nhất.
2. Bộ điều phối lấy mã nguồn và cấu hình đã được chọn, sau đó khởi chạy scanner trong môi trường đã xác định.
3. Scanner tạo báo cáo gốc, log và các file như coverage report. Hệ thống lưu các artifact này kèm checksum và metadata.
4. Bộ phân tích kết quả đọc báo cáo, chuẩn hóa issue và metric thành cấu trúc có thể truy vấn. Mỗi dữ liệu chuẩn hóa vẫn giữ tham chiếu về artifact nguồn.
5. Bộ đánh giá quality gate áp dụng đúng phiên bản điều kiện của lần chạy, lưu từng phép đánh giá và kết luận cuối.
6. Dịch vụ báo cáo liên kết dữ liệu với commit/PR, hiển thị trạng thái, lịch sử và chi tiết đủ để điều tra.

Điểm quan trọng là tất cả dữ liệu phải quy về cùng một `inspection_run_id`. Nếu issue được lưu ở một nơi, coverage ở nơi khác và gate decision ở một hệ thống thứ ba mà không có khóa liên kết ổn định, việc truy nguyên sẽ nhanh chóng trở nên khó khăn.

## 3. Định danh một lần kiểm tra

Mỗi lần chạy cần có định danh duy nhất, không chỉ dựa vào commit SHA. Một commit có thể được phân tích nhiều lần vì cấu hình thay đổi, scanner được nâng cấp, pipeline chạy lại hoặc một báo cáo bị thiếu ở lần đầu. Nếu dùng commit SHA làm khóa duy nhất, các lần chạy đó có thể ghi đè hoặc trộn lẫn kết quả.

Một bản ghi inspection run thường chứa các nhóm trường sau:

| Nhóm | Trường nên lưu | Mục đích |
|---|---|---|
| Định danh | `inspection_run_id`, project/repository ID | Phân biệt lần chạy và dự án |
| Mã nguồn | commit SHA, branch, PR ID, base commit, baseline reference | Xác định chính xác phần mã được kiểm tra và phạm vi so sánh |
| Pipeline | pipeline ID, job ID, trigger type, attempt number | Liên kết với CI và phân biệt lần chạy lại |
| Thời gian | thời điểm bắt đầu, kết thúc, thời lượng, thời điểm ingest | Theo dõi lịch sử và điều tra sự cố |
| Công cụ | scanner version, plugin versions, runtime, image/toolchain identifier | Giải thích khác biệt do môi trường hoặc công cụ |
| Cấu hình | profile ID/version, gate ID/version, config digest | Xác định chính sách đã áp dụng |
| Phạm vi | module, đường dẫn được phân tích, exclusions, loại phân tích | Hiểu kết quả bao phủ phần nào của codebase |
| Trạng thái | queued, running, passed, failed, partial, canceled | Phân biệt hoàn tất, thất bại và thiếu dữ liệu |

Commit SHA nên được lưu đầy đủ, tránh chỉ lưu dạng rút gọn có thể gây nhầm lẫn. Thời gian nên được lưu theo UTC và hiển thị theo múi giờ người xem. Với PR, lưu cả commit được phân tích và base commit hoặc baseline mà công cụ dùng để xác định mã mới. Nếu baseline thay đổi giữa các lần chạy, việc so sánh metric cần ghi rõ sự khác biệt đó.

Ví dụ metadata tối giản ở dạng JSON:

```json
{
  "inspection_run_id": "run-2026-04-18-8f2c1a",
  "repository": "payments-service",
  "commit_sha": "8f2c1a7d...",
  "branch": "feature/new-payment-method",
  "pull_request": 248,
  "base_commit_sha": "5c91e0b4...",
  "pipeline_id": "ci-73182",
  "attempt": 2,
  "started_at": "2026-04-18T08:12:10Z",
  "finished_at": "2026-04-18T08:14:53Z",
  "scanner_version": "scanner-x.y.z",
  "profile_version": "backend-profile-17",
  "gate_version": "pr-gate-6",
  "status": "completed"
}
```

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Trong hệ thống thật, ID và tên phiên bản cần theo registry của tổ chức; không nên suy ra phiên bản cấu hình chỉ từ tên hiển thị.

## 4. Lưu kết quả phân tích theo cấu trúc

Báo cáo gốc thường được sinh theo định dạng riêng của từng scanner. Để truy vấn xuyên công cụ, hệ thống nên chuyển kết quả quan trọng sang một mô hình dữ liệu chuẩn hóa, đồng thời giữ artifact gốc để đối chiếu khi cần.

### Findings (issue)

Một finding nên có ít nhất:

- Mã định danh của lần chạy và mã rule đã phát hiện.
- Fingerprint ổn định để nhận diện issue qua các lần phân tích, nếu công cụ hỗ trợ.
- Đường dẫn file, dòng/cột hoặc vùng mã liên quan.
- Loại vấn đề, severity, trạng thái và thông điệp giải thích.
- Trạng thái trong vòng đời: mới, đang tồn tại, đã sửa, được chấp nhận hoặc false positive.
- Tham chiếu đến artifact nguồn và phiên bản scanner tạo ra kết quả.

Không nên dùng riêng số dòng làm định danh issue vì dòng mã có thể dịch chuyển sau khi thêm hoặc xóa code. Fingerprint kết hợp rule, file và đặc điểm vị trí/nội dung thường bền hơn, nhưng vẫn cần cơ chế xử lý khi file được đổi tên hoặc logic được tái cấu trúc. Nếu scanner có issue key chính thức, lưu key đó cùng fingerprint chuẩn hóa.

Trạng thái issue trong một lần chạy và trạng thái issue qua nhiều lần chạy là hai khái niệm khác nhau. Bản ghi run nên giữ kết quả quan sát tại thời điểm đó; một lớp tổng hợp lịch sử có thể xác định issue được giới thiệu ở commit nào, xuất hiện liên tiếp bao lâu và được giải quyết ở lần chạy nào. Cách tách này giúp giữ lịch sử mà không phải sửa lại kết quả cũ mỗi khi issue đổi trạng thái.

### Metrics

Với coverage, duplication và complexity, đừng chỉ lưu một con số tổng hợp. Cần lưu loại metric, giá trị, đơn vị, phạm vi, thời điểm, baseline và dữ liệu mẫu số nếu có.

| Metric | Thông tin nên lưu | Vì sao cần |
|---|---|---|
| Coverage | line/branch coverage, số dòng hoặc nhánh được phủ, tổng số dòng/nhánh, phạm vi và exclusions | Phân biệt tỷ lệ thay đổi do test, do phạm vi hoặc do cách tính |
| Duplication | số dòng/khối trùng, tổng dòng có thể phân tích, tỷ lệ và phạm vi | Hiểu tỷ lệ dựa trên tập mã nào và so sánh được giữa các lần chạy |
| Complexity | loại chỉ số, giá trị theo hàm/file/module, ngưỡng cảnh báo và phạm vi | Tránh nhầm cyclomatic complexity với cognitive complexity hoặc số đo khác |

Định nghĩa metric có thể thay đổi theo scanner và phiên bản. Vì vậy, lưu tên metric chính xác, phiên bản công cụ, đơn vị và cách xác định phạm vi. Khi hệ thống nâng cấp scanner làm thay đổi thuật toán tính, cần ghi nhận mốc thay đổi để người xem không diễn giải chênh lệch như thể mã nguồn tự nhiên tốt lên hoặc xấu đi.

### Gate evaluation

Kết quả quality gate cần lưu ở cấp điều kiện, không chỉ kết luận tổng. Với mỗi điều kiện, ghi tên/ID, toán tử, ngưỡng, giá trị đo được, phạm vi áp dụng, trạng thái pass/fail và lý do thiếu dữ liệu nếu có. Ví dụ:

```json
{
  "gate_id": "pr-quality-gate",
  "gate_version": "6",
  "inspection_run_id": "run-2026-04-18-8f2c1a",
  "decision": "failed",
  "conditions": [
    {
      "condition_id": "new-code-coverage",
      "operator": ">=",
      "threshold": 80,
      "measured_value": 76.4,
      "unit": "percent",
      "scope": "new_code",
      "result": "failed"
    },
    {
      "condition_id": "new-critical-issues",
      "operator": "=",
      "threshold": 0,
      "measured_value": 0,
      "unit": "issues",
      "scope": "new_code",
      "result": "passed"
    }
  ]
}
```

Ví dụ này chỉ minh họa cách lưu điều kiện. Ngưỡng thực tế phải lấy từ quality gate đã được phê duyệt của dự án. Khi một điều kiện không thể đánh giá do thiếu báo cáo, cần lưu `not_evaluated` hoặc trạng thái tương đương kèm nguyên nhân; không được tự chuyển thành `passed`.

## 5. Lưu cấu hình đã áp dụng, không chỉ lưu tên cấu hình

Tên `default-profile` không đủ để tái hiện một lần phân tích nếu profile đã được sửa sau đó. Cấu hình phải có phiên bản bất biến hoặc snapshot tại thời điểm chạy.

Một snapshot nên bao gồm:

- Rule ID, trạng thái bật/tắt, severity, tham số và phạm vi áp dụng.
- Quality profile ID, phiên bản và ngôn ngữ/module tương ứng.
- Quality gate ID, phiên bản, danh sách điều kiện, toán tử và ngưỡng.
- Scanner và plugin version có ảnh hưởng đến cách diễn giải rule hoặc metric.
- Các tham số phân tích, file/path exclusions, quy tắc nhận diện mã mới và baseline reference.
- Commit hoặc tag của repository cấu hình, thời điểm snapshot và digest của nội dung cấu hình.

Nên lưu cả tham chiếu đến nguồn cấu hình và bản snapshot đã giải quyết (resolved snapshot). Tham chiếu như Git commit cho biết cấu hình được quản lý ở đâu; snapshot giúp xem chính xác các rule và điều kiện thực sự được áp dụng. Digest/checksum cho phép phát hiện nội dung snapshot bị thay đổi. Chỉ lưu hash mà không lưu hoặc không thể truy cập nội dung cấu hình sẽ không đủ để tái hiện kết quả.

Không đưa token, mật khẩu, private key hoặc giá trị bí mật vào snapshot. Nếu scanner cần thông tin xác thực, chỉ lưu tên tham chiếu đến secret hoặc định danh phiên bản trong hệ thống quản lý bí mật; không lưu giá trị thực. Những biến môi trường có thể ảnh hưởng kết quả nên được phân loại: lưu giá trị không nhạy cảm hoặc trạng thái/phiên bản cần thiết, còn giá trị nhạy cảm phải được loại bỏ hoặc che trước khi ghi log.

Ví dụ manifest cấu hình đã giải quyết:

```yaml
configuration_snapshot:
  profile:
    id: backend-quality
    version: 17
    source_commit: 2a71c4d9
  gate:
    id: pull-request-gate
    version: 6
  scanner:
    name: scanner-x
    version: x.y.z
  analysis:
    language: typescript
    scope:
      - src/**
    exclusions:
      - generated/**
    new_code_baseline: 5c91e0b4
  digest: sha256:example-digest
```

Khi một rule được chỉnh severity hoặc gate thay ngưỡng, hãy tạo phiên bản cấu hình mới và ghi lại ai/luồng nào phê duyệt, thời điểm hiệu lực và lý do thay đổi. Không sửa snapshot gắn với các run đã hoàn tất. Nhờ vậy, người điều tra có thể xem lại chính sách tại thời điểm quyết định được đưa ra.

## 6. Phân biệt dữ liệu cấu trúc và artifact gốc

Không phải mọi dữ liệu đều nên lưu cùng một cách. Metadata, issue và metric cần truy vấn nhanh; báo cáo gốc, log, file coverage và kết quả chi tiết có thể lớn và phù hợp với kho object.

| Loại dữ liệu | Nơi lưu phù hợp | Cách truy cập |
|---|---|---|
| Run metadata, trạng thái, liên kết commit/PR | Cơ sở dữ liệu quan hệ hoặc kho metadata có chỉ mục | Truy vấn theo project, commit, PR, thời gian và run ID |
| Findings và metrics đã chuẩn hóa | Cơ sở dữ liệu có cấu trúc hoặc kho phân tích | Lọc theo rule, severity, file, metric, baseline và thời gian |
| Báo cáo scanner gốc, coverage report, log | Object storage hoặc artifact store | Tham chiếu bằng URI nội bộ, checksum và metadata |
| Cấu hình nguồn | Git hoặc config registry có version | Truy xuất theo commit/tag/version |
| Snapshot cấu hình và gate decision | Metadata store hoặc artifact store có kiểm soát phiên bản | Liên kết trực tiếp với inspection run |

Mỗi artifact nên có manifest gồm loại file, định dạng, kích thước, checksum, thời điểm tạo, nguồn tạo, `inspection_run_id` và vị trí lưu. Khi upload thành công, kiểm tra checksum hoặc ít nhất kiểm tra sự tồn tại và kích thước trước khi đánh dấu artifact đã sẵn sàng. Không ghi URI công khai nếu báo cáo chứa thông tin nội bộ.

Giữ báo cáo gốc giúp nhóm xác minh parser có đọc thiếu trường hay không, chuyển đổi định dạng sau khi nâng cấp scanner, hoặc điều tra một issue bị chuẩn hóa sai. Dữ liệu chuẩn hóa giúp dashboard và truy vấn nhanh. Hai lớp dữ liệu bổ sung cho nhau.

## 7. Lưu lịch sử và so sánh theo thời gian

Lịch sử có giá trị khi mỗi lần chạy được giữ như một ảnh chụp (snapshot) riêng. Từ các snapshot, hệ thống có thể xây dựng xu hướng theo commit, nhánh, PR hoặc module. Tránh cập nhật đè kết quả cũ bằng kết quả mới nhất vì như vậy sẽ mất bằng chứng về trạng thái trước khi sửa.

Các kiểu truy vấn thường cần hỗ trợ:

- Kết quả gần nhất của một commit hoặc PR.
- Toàn bộ lần chạy của một commit, bao gồm lần chạy lại với cấu hình hoặc scanner khác.
- Lịch sử coverage, duplication và complexity trên nhánh chính.
- Issue mới xuất hiện, issue còn tồn tại và issue đã được giải quyết giữa hai commit.
- Thay đổi quality profile/gate và thời điểm thay đổi bắt đầu có hiệu lực.
- Các lần gate thất bại cùng điều kiện cụ thể và artifact hỗ trợ.

Khi so sánh metric, cần bảo đảm phạm vi và cách tính tương thích. Ví dụ, coverage toàn repository không thể so trực tiếp với coverage của mã mới; duplication theo module không thể so trực tiếp với tỷ lệ toàn dự án. Nếu baseline, exclusions, scanner version hoặc định nghĩa metric thay đổi, dashboard nên đánh dấu mốc thay đổi hoặc tách chuỗi dữ liệu để tránh kết luận sai.

Đối với issue, có thể duy trì một bảng trạng thái tổng hợp theo fingerprint và một bảng finding bất biến theo từng run. Bảng tổng hợp trả lời issue hiện đang mở hay đã đóng; dữ liệu từng run cho biết issue được quan sát ở thời điểm nào và bằng chứng ban đầu là gì. Khi fingerprint không còn khớp do file di chuyển hoặc cấu trúc thay đổi, cần có bước đối sánh có kiểm soát thay vì tự động kết luận issue đã được sửa.

## 8. Tính toàn vẹn, retry và trạng thái chưa hoàn tất

CI có thể gửi lại webhook, job có thể retry hoặc tiến trình phân tích có thể dừng giữa chừng. Hệ thống lưu trữ cần chịu được các tình huống đó mà không tạo bản ghi trùng hoặc đánh dấu nhầm thành công.

- Cấp `inspection_run_id` duy nhất cho từng lần thực thi; dùng attempt number hoặc quan hệ parent/child để liên kết các lần retry.
- Thiết kế thao tác ingest có tính idempotent: gửi lại cùng artifact hoặc kết quả không tạo thêm finding trùng cho cùng run. Có thể dùng checksum, artifact ID và khóa duy nhất phù hợp.
- Lưu trạng thái chuyển tiếp như `queued`, `running`, `processing`, `completed`, `failed`, `partial` hoặc `canceled`. Định nghĩa rõ điều kiện chuyển trạng thái.
- Chỉ đánh dấu `completed` khi các bước bắt buộc đã hoàn tất và dữ liệu cần thiết đã được lưu, kiểm tra. Nếu scanner chạy xong nhưng parser lỗi hoặc coverage report thiếu, ghi trạng thái phù hợp và nguyên nhân.
- Không xóa dấu vết một lần chạy lỗi. Log, mã lỗi, bước thất bại và thời điểm dừng là dữ liệu hữu ích khi điều tra.
- Dùng transaction hoặc cơ chế finalize có kiểm soát để trạng thái cuối, metrics, findings và gate decision không bị lệch nhau.

Ví dụ, scanner trả exit code thành công nhưng artifact coverage không được upload. Hệ thống không nên hiển thị quality gate đạt chỉ vì scanner process kết thúc với mã 0. Run cần phản ánh dữ liệu coverage bị thiếu; gate condition liên quan phải ở trạng thái không đánh giá được hoặc thất bại theo chính sách dự án. Người xem cần biết lỗi xảy ra ở bước scanner, parser, upload hay gate evaluator.

## 9. Bảo mật và vòng đời dữ liệu

Kết quả phân tích có thể chứa đường dẫn nội bộ, tên module, đoạn mã trích dẫn, thông tin dependency hoặc log có dữ liệu nhạy cảm. Vì vậy, kho kết quả cần được bảo vệ tương tự các dữ liệu kỹ thuật nội bộ khác.

- Áp dụng quyền truy cập theo project/repository và vai trò. Người xem PR chỉ nên truy cập kết quả mà họ có quyền xem trong repository đó.
- Mã hóa dữ liệu khi truyền và khi lưu theo chính sách hạ tầng; giới hạn quyền đọc/ghi của service account.
- Che token, mật khẩu, URL có thông tin xác thực và biến môi trường nhạy cảm trước khi lưu log hoặc artifact.
- Ghi audit log cho hành động thay đổi cấu hình, chấp nhận ngoại lệ, tải báo cáo nhạy cảm và thay đổi chính sách lưu trữ.
- Đặt retention policy riêng cho metadata, findings, log và artifact lớn. Ví dụ, có thể giữ metric tổng hợp lâu hơn log chi tiết; thời hạn thực tế phải theo yêu cầu vận hành, pháp lý và bảo mật của tổ chức.
- Khi hết hạn, xóa hoặc lưu trữ dữ liệu theo chính sách một cách nhất quán, bao gồm tham chiếu artifact và bản sao liên quan. Nếu cần giữ hồ sơ kiểm toán, áp dụng quy trình legal hold hoặc archive được kiểm soát.

Không giữ artifact vô thời hạn chỉ vì dung lượng lưu trữ còn đủ. Cũng không xóa quá sớm đến mức không thể điều tra một sự cố hoặc chứng minh gate decision trước đây. Cần xác định mục đích, chủ sở hữu, thời hạn và cách khôi phục cho từng loại dữ liệu.

## 10. Một mô hình dữ liệu tham khảo

Mô hình logic đơn giản có thể gồm các thực thể sau:

```mermaid
erDiagram
    PROJECT ||--o{ INSPECTION_RUN : has
    INSPECTION_RUN ||--|| CONFIG_SNAPSHOT : uses
    INSPECTION_RUN ||--o{ FINDING : produces
    INSPECTION_RUN ||--o{ METRIC : measures
    INSPECTION_RUN ||--o{ ARTIFACT : stores
    INSPECTION_RUN ||--|| GATE_DECISION : evaluates
    GATE_DECISION ||--o{ GATE_CONDITION_RESULT : contains
    PROJECT ||--o{ CONFIG_VERSION : owns
```

| Thực thể | Vai trò | Khóa/liên kết quan trọng |
|---|---|---|
| `PROJECT` | Dự án hoặc repository được phân tích | `project_id` |
| `INSPECTION_RUN` | Một lần chạy cụ thể trên một commit và phạm vi | `inspection_run_id`, `project_id`, commit SHA |
| `CONFIG_SNAPSHOT` | Cấu hình thực tế được áp dụng cho run | `inspection_run_id`, profile/gate version, digest |
| `FINDING` | Một issue được quan sát trong run | `finding_id`, `inspection_run_id`, rule ID, fingerprint |
| `METRIC` | Một phép đo trong run | `metric_id`, `inspection_run_id`, metric key, scope |
| `ARTIFACT` | Báo cáo gốc, log hoặc file coverage | `artifact_id`, `inspection_run_id`, URI, checksum |
| `GATE_DECISION` | Kết luận quality gate của run | `inspection_run_id`, gate version, decision |
| `GATE_CONDITION_RESULT` | Kết quả từng điều kiện gate | `condition_id`, decision ID, threshold, measured value |
| `CONFIG_VERSION` | Phiên bản cấu hình được quản lý | `config_version_id`, source revision, effective time |

Đây là mô hình logic, không bắt buộc phải tạo đúng từng bảng hoặc dùng một cơ sở dữ liệu duy nhất. Với hệ thống lớn, findings và metrics có thể được lưu trong kho phân tích; artifact đặt ở object storage; cấu hình quản lý trong Git. Điều cần giữ là quan hệ tham chiếu ổn định và khả năng kiểm chứng nội dung.

## 11. Quy trình truy nguyên một quality gate thất bại

Khi một PR bị chặn, người phát triển hoặc reviewer nên có thể đi theo chuỗi sau:

1. Mở trạng thái CI trên PR và lấy `inspection_run_id` tương ứng với commit hiện tại.
2. Xác nhận commit SHA, base commit, phạm vi file và attempt number để chắc chắn đang xem đúng lần chạy.
3. Mở gate decision và xem điều kiện nào thất bại hoặc không thể đánh giá; đối chiếu giá trị thực tế với ngưỡng.
4. Mở finding liên quan để xem rule ID, severity, file/dòng, fingerprint và thông điệp.
5. Xem profile/gate snapshot, scanner version và baseline đã áp dụng ở thời điểm chạy.
6. Mở artifact gốc nếu cần kiểm chứng báo cáo coverage, log scanner hoặc dữ liệu parser.
7. Sau khi sửa, CI tạo run mới. So sánh run mới với run cũ để biết issue đã được giải quyết, metric thay đổi ra sao và gate có đạt không.

Ví dụ, gate báo coverage mã mới thấp. Người xem xác định đúng commit và baseline, sau đó kiểm tra báo cáo coverage gốc để tìm dòng/nhánh chưa được thực thi. Nếu report thiếu, điều tra bước tạo hoặc upload report. Nếu report đầy đủ, bổ sung kiểm thử cho hành vi còn thiếu. Khi CI chạy lại, run mới lưu kết quả riêng và liên kết đến commit cập nhật; lịch sử vẫn giữ nguyên lần thất bại trước đó.

## 12. Các nguyên tắc triển khai

Để hệ thống có thể truy nguyên mà không trở nên quá phức tạp, nhóm nên triển khai theo các nguyên tắc sau:

- Xác định một ID duy nhất cho mỗi lần chạy và dùng nó xuyên suốt từ CI đến kho kết quả, artifact và báo cáo PR.
- Lưu commit SHA, baseline, tool version, profile/gate version và phạm vi phân tích cùng kết quả.
- Giữ snapshot cấu hình bất biến, có nguồn gốc và digest; không đưa secret vào snapshot.
- Chuẩn hóa findings, metrics và gate condition để có thể truy vấn; giữ báo cáo gốc để kiểm chứng.
- Giữ mỗi lần chạy như một snapshot riêng; xây dựng lịch sử từ các snapshot thay vì ghi đè dữ liệu cũ.
- Phân biệt trạng thái hoàn tất, thất bại, một phần và thiếu dữ liệu; không coi thiếu dữ liệu là đạt.
- Bảo đảm ingest có thể retry an toàn, artifact có checksum và kết quả gắn đúng commit.
- Quản lý quyền truy cập, audit log và thời hạn lưu trữ theo loại dữ liệu.

Khi các mối liên hệ này được lưu đầy đủ, hệ thống có thể giải thích không chỉ chất lượng hiện tại mà cả cách kết quả được tạo ra. Nhóm có thể trả lời một gate đã thất bại vì rule nào, profile nào, scanner phiên bản nào và dữ liệu nào; so sánh xu hướng qua nhiều commit; tái kiểm tra một quyết định cũ; và cải tiến quy tắc chất lượng mà vẫn giữ được bằng chứng lịch sử.
