# Kiểm soát phiên bản mã cùng định nghĩa chỉ số

Một báo cáo activation tháng 11 hiển thị **42%**. Sau khi nhóm dữ liệu nâng cấp pipeline, cùng cohort đó chỉ còn **33%**. Quản lý hỏi: “Sản phẩm giảm hiệu quả 9 điểm phần trăm hay nhóm phân tích đã đổi cách đo?” Nếu mã nguồn, định nghĩa metric và snapshot dữ liệu không được quản lý phiên bản riêng, rất khó trả lời. Có thể pipeline đã thay đổi hành vi tính toán, event được chọn đã khác, mẫu số đã đổi, hoặc dữ liệu đầu vào đã được backfill. Một con số không có dấu vết nguồn gốc dễ trở thành một kết quả không thể kiểm chứng.

Trong phân tích dữ liệu, **tái lập (reproducibility)** nghĩa là một người khác có thể xác định và chạy lại cùng phép phân tích với đúng mã, định nghĩa chỉ số, dữ liệu, tham số và môi trường để hiểu vì sao kết quả xuất hiện. **Kiểm soát phiên bản** giúp lưu lịch sử thay đổi, biết phiên bản nào đã tạo ra kết quả, so sánh hai định nghĩa và quay lại một trạng thái đã được phát hành.

Bài thuộc chương **Tái lập và tự động hóa**, module **DATA_ANALYTICS**. Nội dung tập trung vào cách quản lý phiên bản mã phân tích và phiên bản định nghĩa chỉ số như hai thành phần liên quan nhưng độc lập. Tất cả tên dịch vụ, số liệu, kết quả và mã ví dụ bên dưới là **giả định học tập**, không phải dữ liệu hay cấu hình của một doanh nghiệp thực tế.

> **Nguyên tắc cốt lõi:** một kết quả phân tích cần gắn được với **commit mã + phiên bản metric + snapshot dữ liệu + tham số chạy + môi trường thực thi**. Thay đổi định nghĩa chỉ số phải tạo phiên bản định nghĩa mới; không âm thầm sửa công thức cũ rồi làm cho báo cáo lịch sử đổi nghĩa.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao kết quả phân tích cần có thể tái lập và kiểm toán.
2. Phân biệt **phiên bản mã nguồn**, **phiên bản metric**, **phiên bản dữ liệu** và **phiên bản môi trường**.
3. Xác định những thành phần tối thiểu của một hợp đồng chỉ số (*metric contract*).
4. Quản lý lịch sử code bằng Git, commit, branch, tag và review.
5. Thiết kế quy tắc version cho metric khi thay numerator, denominator, grain, cửa sổ thời gian hoặc điều kiện eligibility.
6. Lưu snapshot dữ liệu, thời điểm as-of và watermark để kết quả không phụ thuộc dữ liệu “mới nhất” thay đổi liên tục.
7. Khóa phiên bản thư viện, runtime, SQL engine và cấu hình chạy.
8. Tạo manifest cho mỗi lần chạy để truy lại nguồn gốc kết quả.
9. Viết SQL chọn đúng phiên bản định nghĩa và đúng snapshot.
10. Viết Python để tính hai phiên bản metric trên cùng một cohort và kiểm tra chênh lệch.
11. Thiết kế kiểm thử unit, integration, regression và data quality.
12. Dùng fixture/golden dataset để phát hiện thay đổi kết quả ngoài dự kiến.
13. Thiết kế CI để chặn thay đổi metric chưa được phê duyệt.
14. Chạy song song định nghĩa cũ và mới trước khi chuyển dashboard.
15. Lập changelog, deprecation plan và lịch sử phê duyệt.
16. Phân biệt thay đổi cách triển khai với thay đổi ý nghĩa nghiệp vụ.
17. Nhận diện điều kiện khiến kết quả cũ không còn so sánh trực tiếp được.
18. Tự động hóa pipeline theo cách idempotent, có log và có thể chạy lại.
19. Bảo vệ dữ liệu nhạy cảm và bí mật trong artifact, log và manifest.
20. Giải 20 bài tập về versioning, reproducibility, kiểm thử và quản trị metric.

## 2. Vì sao “chạy lại được” quan trọng?

Một phân tích thường được sử dụng nhiều lần: trong dashboard, báo cáo tuần, đánh giá thử nghiệm, phân bổ ngân sách và quyết định sản phẩm. Nếu cùng một câu SQL hôm nay cho ra 42%, tuần sau cho 33% mà không ai biết lý do, tổ chức có thể:

- Đánh giá nhầm hiệu quả sản phẩm.
- So sánh hai kỳ dùng định nghĩa khác nhau.
- Không tái hiện được số đã trình bày trong cuộc họp.
- Không biết lỗi đến từ code, dữ liệu, metric hay môi trường.
- Không thể điều tra một thay đổi bất thường.
- Vô tình sửa báo cáo lịch sử và làm mất dấu vết quyết định trước đó.
- Không thể kiểm tra một thay đổi code có làm sai KPI khác hay không.

Tái lập không chỉ là tiện ích của nhà phân tích. Nó là một phần của **chất lượng dữ liệu, khả năng kiểm toán và trách nhiệm giải trình**.

## 3. Bốn phiên bản phải phân biệt

| Loại phiên bản | Quản lý điều gì? | Ví dụ |
| --- | --- | --- |
| **Code version** | Logic được triển khai trong repository. | Git commit `a81f...`, release `analytics-pipeline 2.4.1`. |
| **Metric version** | Ý nghĩa nghiệp vụ của chỉ số. | `activation_7d` phiên bản `1.0.0` đo `project_created`; `2.0.0` đo `project_published`. |
| **Data version** | Trạng thái dữ liệu đầu vào được dùng. | Warehouse snapshot `warehouse_20261210_0800`. |
| **Environment version** | Runtime, package, engine và cấu hình thực thi. | Python 3.12.x, lockfile hash, PostgreSQL major version. |

Các phiên bản này **không thay thế lẫn nhau**. Commit code mới không nhất thiết đổi ý nghĩa metric; metric mới có thể được tính bằng cùng một code engine. Snapshot mới có thể cập nhật dữ liệu nhưng giữ nguyên định nghĩa. Nâng phiên bản pandas có thể ảnh hưởng kiểu dữ liệu hoặc thứ tự tính toán dù metric contract không đổi.

## 4. Tình huống thực hành: vì sao activation đổi từ 42% thành 33%?

Một dịch vụ S có cohort **200 tài khoản mới đủ điều kiện** đăng ký trong tháng **11/2026**. Snapshot dữ liệu được chốt lúc **10/12/2026 08:00+07**. Tất cả tài khoản trong cohort đã đủ thời gian quan sát 7 ngày. Không có tài khoản nội bộ/test; mỗi tài khoản chỉ được tính một lần trong mẫu số.

Nhóm phát hành hai định nghĩa:

| Thuộc tính | Metric v1 | Metric v2 |
| --- | --- | --- |
| ID | `activation_7d` | `activation_7d` |
| Version | `1.0.0` | `2.0.0` |
| Denominator | Tài khoản mới đủ điều kiện, đã trưởng thành đủ 7 ngày | Giống v1 |
| Numerator event | `project_created` trong 7 ngày sau signup | `project_published` trong 7 ngày sau signup |
| Grain | Một tài khoản | Một tài khoản |
| Kết quả fixture | **84/200 = 42%** | **66/200 = 33%** |

Trong fixture, 66 tài khoản có `project_published` cũng nằm trong 84 tài khoản có `project_created`; 18 tài khoản tạo dự án nhưng chưa xuất bản trong cửa sổ 7 ngày. Chênh lệch **−9 điểm phần trăm** đến từ việc thay đổi định nghĩa numerator, không phải bằng chứng rằng hành vi sản phẩm đã giảm giữa hai snapshot.

**Định nghĩa v2 có thể phù hợp hơn** nếu doanh nghiệp xem việc xuất bản dự án là giá trị thực sự đầu tiên. Tuy nhiên, phải công bố đó là metric mới, có changelog, baseline và cách chuyển dashboard. Không được đổi tên công thức cũ rồi ghi rằng activation lịch sử luôn là 33%.

## 5. Hợp đồng chỉ số: định nghĩa trước khi viết query

Một metric contract nên mô tả tối thiểu:

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| `metric_id` | ID ổn định của chỉ số là gì? |
| `metric_version` | Phiên bản ngữ nghĩa nào đang được dùng? |
| `display_name` | Người xem dashboard nhìn thấy tên nào? |
| `business_purpose` | Chỉ số hỗ trợ quyết định gì? |
| `unit_of_analysis` | User, account, order, session hay event? |
| `grain` | Một hàng trong fact đại diện cho điều gì? |
| `numerator` | Sự kiện/thực thể nào được tính vào tử số? |
| `denominator` | Tập đủ điều kiện nào được tính vào mẫu số? |
| `eligibility` | Điều kiện loại trừ và bao phủ population? |
| `time_window` | Cửa sổ 7 ngày tính từ mốc nào, biên có bao gồm không? |
| `timezone` | Cohort ngày/tháng được xác định theo múi giờ nào? |
| `maturity_rule` | Khi nào outcome được coi là đủ trưởng thành? |
| `deduplication` | Khử trùng lặp ở cấp nào và theo khóa nào? |
| `null_policy` | Missing, unknown, pending và zero khác nhau ra sao? |
| `source_tables` | Nguồn dữ liệu và lineage là gì? |
| `owner` | Ai chịu trách nhiệm về ý nghĩa nghiệp vụ? |
| `effective_from` | Phiên bản bắt đầu có hiệu lực khi nào? |
| `status` | Draft, approved, active hay deprecated? |

Metric contract là **hợp đồng giữa nghiệp vụ, phân tích và kỹ thuật**. Một câu mô tả “activation = số người dùng tạo dự án / tổng người dùng” không đủ vì chưa nói rõ user/account, loại dự án, thời điểm, eligibility, deduplication và độ trưởng thành.

## 6. Định nghĩa v1: activation bằng sự kiện tạo dự án

Trong tình huống giả định:

- **Đơn vị:** tài khoản (`account_id`).
- **Cohort:** signup local date từ `2026-11-01` đến trước `2026-12-01`, timezone `Asia/Ho_Chi_Minh`.
- **Eligibility:** tài khoản mới, không phải internal/test, trạng thái hợp lệ tại thời điểm signup.
- **Mẫu số:** mỗi `account_id` đủ điều kiện đúng một lần, khi đã đủ 7 ngày theo dõi.
- **Tử số v1:** tài khoản có ít nhất một `project_created` hợp lệ trong khoảng từ signup đến trước `signup_at + 7 days`.
- **Maturity:** `signup_at + 7 days <= data_as_of`.
- **As-of:** event có `ingested_at <= data_as_of`.
- **Deduplication:** `COUNT(DISTINCT account_id)`, không đếm số event.

Kết quả:

\[
\mathrm{Activation}_{7d,v1}
=\frac{84}{200}=\boxed{42\%}.
\]

## 7. Định nghĩa v2: activation bằng sự kiện xuất bản dự án

V2 giữ nguyên cohort, denominator, eligibility, cửa sổ 7 ngày, timezone, maturity và snapshot. Chỉ thay sự kiện đạt giá trị:

- **Tử số v2:** tài khoản có ít nhất một `project_published` hợp lệ trong 7 ngày sau signup.
- **Mẫu số:** vẫn là 200 tài khoản đủ điều kiện.
- **Kết quả:** 66 tài khoản.

\[
\mathrm{Activation}_{7d,v2}
=\frac{66}{200}=\boxed{33\%}.
\]

So sánh:

\[
\Delta_{\mathrm{definition}}=33\%-42\%
=\boxed{-9\text{ điểm phần trăm}}.
\]

Đây là **chênh lệch giữa hai định nghĩa trên cùng snapshot**, không phải thay đổi theo thời gian. Nếu muốn biết sản phẩm có thay đổi hay không, phải so sánh cùng metric version giữa các cohort/kỳ, sau khi kiểm tra population, dữ liệu và quy trình triển khai.

## 8. Thay đổi nào cần tạo metric version mới?

| Thay đổi | Ảnh hưởng ý nghĩa | Xử lý đề xuất |
| --- | --- | --- |
| `project_created` → `project_published` | Đổi numerator và ngưỡng giá trị | **Major version** mới, giữ v1 để so sánh. |
| Account → user | Đổi đơn vị phân tích/grain | **Major version** mới. |
| Cửa sổ 7 ngày → 14 ngày | Đổi time window | **Major version** mới. |
| Loại internal accounts khỏi mẫu số | Đổi eligibility | **Major version** mới nếu trước đó được tính. |
| Signup month theo UTC → local timezone | Có thể đổi cohort membership | **Major version** mới nếu ảnh hưởng kết quả. |
| Thêm breakdown channel đã có sẵn, không đổi total | Mở rộng khả năng phân tích | Có thể là minor version theo quy ước tổ chức. |
| Tối ưu SQL nhưng output giống hệt trong tolerance đã chốt | Không đổi ý nghĩa | Code version mới; metric version giữ nguyên. |
| Sửa chính tả mô tả, không đổi công thức | Không đổi ý nghĩa | Patch version hoặc tài liệu release. |

Quy tắc cụ thể phải được tổ chức thống nhất. Điểm quan trọng là **không dùng cùng một metric version cho hai nghĩa khác nhau**.

## 9. Quy ước SemVer cho metric và code

Có thể áp dụng quy ước `MAJOR.MINOR.PATCH`:

- **MAJOR:** thay numerator, denominator, grain, eligibility, time window, timezone hoặc null policy có thể làm kết quả khác nghĩa.
- **MINOR:** thêm thuộc tính/breakdown tương thích, metadata hoặc khả năng phân tích bổ sung mà không đổi giá trị metric hiện có.
- **PATCH:** sửa tài liệu, tên hiển thị hoặc tối ưu implementation đã chứng minh không đổi output theo tiêu chí kiểm thử.

Ví dụ:

| Thành phần | Phiên bản ví dụ | Thay đổi |
| --- | --- | --- |
| Metric `activation_7d` | `1.0.0` | `project_created` trong 7 ngày. |
| Metric `activation_7d` | `2.0.0` | `project_published` trong 7 ngày. |
| Pipeline package | `2.4.0` | Thêm kiểm tra lineage và export manifest. |
| Pipeline package | `2.4.1` | Sửa lỗi log, output metric không đổi. |

Không nhất thiết code version và metric version phải có cùng số. Chúng phục vụ hai câu hỏi khác nhau: **mã nào chạy?** và **chỉ số đang có nghĩa gì?**

## 10. Quản lý mã phân tích bằng Git

Git lưu lịch sử thay đổi của SQL, Python, R, test, cấu hình và tài liệu. Một quy trình tối thiểu:

1. Mỗi thay đổi bắt đầu từ branch có tên gắn với mục tiêu hoặc issue.
2. Commit nhỏ, mô tả rõ thay đổi và lý do.
3. Không đưa dữ liệu nhạy cảm, token, password hay file snapshot riêng tư vào repository.
4. Pull request phải nêu metric bị ảnh hưởng, code version và test đã chạy.
5. Người review kiểm tra logic, grain, denominator, time boundary và tác động downstream.
6. CI chạy lint, unit test, data contract test và regression fixture.
7. Merge sau khi có phê duyệt cần thiết.
8. Tạo release/tag cho phiên bản được dùng trong báo cáo hoặc pipeline production.

Ví dụ các lệnh minh họa:

~~~bash
git switch -c metric/activation-7d-v2
git status --short
git diff -- sql/activation_7d.sql metrics/activation_7d.yml
git add sql/activation_7d.sql metrics/activation_7d.yml tests/
git commit -m "Add activation_7d v2 definition"
git tag -a analytics-pipeline-2.4.0 -m "Release activation metric v2 support"
git rev-parse HEAD
~~~

Lệnh chỉ minh họa cách làm việc trong một repository; **không được chạy trực tiếp trong môi trường production mà chưa theo quy trình review của dự án**. Tag release cần gắn với commit đã được kiểm tra, không tag một working tree còn thay đổi chưa commit.

## 11. Commit và pull request phải giải thích tác động metric

Một pull request cho thay đổi metric cần trả lời:

- **Vì sao thay đổi?** Vấn đề nghiệp vụ, yêu cầu hoặc lỗi đo lường nào cần giải quyết?
- **Metric nào bị ảnh hưởng?** ID và version hiện tại, version mới, dashboard và báo cáo phụ thuộc.
- **Ý nghĩa có đổi không?** Numerator, denominator, grain, eligibility, window, timezone, maturity.
- **Dữ liệu nào dùng để kiểm tra?** Snapshot ID, fixture, khoảng thời gian và query đối soát.
- **Kết quả trước/sau ra sao?** Chênh lệch có thể giải thích được hay còn bất thường?
- **Ai duyệt?** Metric owner, data owner và stakeholder sử dụng KPI.
- **Làm sao rollback?** Commit/tag cũ, metric version cũ và cách khôi phục dashboard.

Không chấp nhận mô tả chung chung như “refactor activation query” khi code thay event từ `project_created` sang `project_published`. Đó là thay đổi ý nghĩa nghiệp vụ, phải được review như một metric change.

## 12. Registry cho metric: lưu định nghĩa như dữ liệu có quản trị

Một metric registry có thể là bảng quản trị hoặc file contract có review. Ví dụ nội dung YAML minh họa:

~~~yaml
metric_id: activation_7d
metric_version: 2.0.0
display_name: Activation trong 7 ngày
owner: product_analytics
status: approved
effective_from: "2026-12-15"
unit_of_analysis: account_id
cohort:
  event: signup
  timezone: Asia/Ho_Chi_Minh
  start_local_date: "2026-11-01"
  end_local_date_exclusive: "2026-12-01"
denominator:
  entity: eligible_new_account
  maturity_hours: 168
  exclude:
    - internal_account
    - test_account
numerator:
  event_name: project_published
  window_hours: 168
  start_inclusive: true
  end_exclusive: true
event_time_field: occurred_at
ingestion_cutoff_field: ingested_at
deduplication_key: account_id
data_as_of: "2026-12-10T08:00:00+07:00"
source_snapshot: warehouse_20261210_0800
change_summary: "Use first published project instead of project created"
supersedes: 1.0.0
~~~

Contract này mô tả phiên bản v2. Registry cần lưu cả v1, trạng thái, người phê duyệt, ngày hiệu lực và lịch sử thay đổi. File YAML ở đây là **nội dung ví dụ bên trong bài học**; nó không phải file metadata của bài học.

Trong ví dụ, `effective_from` là ngày v2 bắt đầu được dùng chính thức trong báo cáo, còn `data_as_of` là thời điểm chốt dữ liệu. Hai mốc không nhất thiết trùng nhau: sau khi v2 được phê duyệt ngày 15/12, nhóm có thể chạy dual run hồi tố trên snapshot ngày 10/12 để định lượng khác biệt. Không được diễn giải việc chạy hồi tố thành v2 đã được sử dụng trong báo cáo trước ngày hiệu lực.

## 13. Snapshot dữ liệu: cùng mã nhưng dữ liệu khác vẫn ra kết quả khác

Một truy vấn đọc bảng production “hiện tại” có thể trả kết quả khác khi:

- Sự kiện đến muộn (*late-arriving events*).
- Tài khoản được đánh dấu test sau đó.
- Identity stitching gộp hai account.
- Đơn/dự án được cập nhật trạng thái.
- Backfill sửa event timestamp.
- Nguồn upstream thay đổi lịch sử.

Để tái lập, cần ghi:

1. **Snapshot ID hoặc table version** của nguồn.
2. **Data as-of timestamp** và timezone.
3. **Ingestion watermark** cho từng nguồn.
4. **Schema version** và phiên bản UDF quan trọng.
5. Chính sách backfill và cách xử lý late events.
6. Cohort window và maturity cutoff.

Nếu kho dữ liệu hỗ trợ time travel hoặc immutable snapshot, dùng ID cụ thể. Nếu không, tạo snapshot có quản lý quyền và retention. Không chỉ ghi `data_date=2026-11`; tháng dữ liệu không cho biết dữ liệu được nhìn thấy tại thời điểm nào.

## 14. Run manifest: “dấu hộ chiếu” của mỗi lần phân tích

Một lần chạy có thể được mô tả bằng manifest:

~~~json
{
  "run_id": "activation-7d-20261210-0800",
  "service": "DATA_ANALYTICS",
  "git_commit": "<immutable-commit-sha>",
  "code_release": "analytics-pipeline-2.4.0",
  "metric_id": "activation_7d",
  "metric_version": "2.0.0",
  "data_snapshot_id": "warehouse_20261210_0800",
  "data_as_of": "2026-12-10T08:00:00+07:00",
  "cohort_start_local": "2026-11-01",
  "cohort_end_local_exclusive": "2026-12-01",
  "timezone": "Asia/Ho_Chi_Minh",
  "python_version": "3.12.x",
  "dependency_lock_sha256": "<lockfile-sha256>",
  "sql_engine": "PostgreSQL <major-version>",
  "parameter_sha256": "<canonical-parameter-sha256>",
  "random_seed": null,
  "output_sha256": "<canonical-output-sha256>"
}
~~~

Các chuỗi trong dấu `<...>` là chỗ điền giá trị thực khi pipeline chạy. Không tạo hash giả để làm báo cáo trông có vẻ tái lập. Nếu phân tích có yếu tố ngẫu nhiên, phải ghi seed và cách sinh số ngẫu nhiên; nếu không dùng random, để `null` hoặc bỏ trường theo schema đã duyệt.

Manifest cho phép trả lời **mã nào, định nghĩa nào, dữ liệu nào và tham số nào** đã tạo ra một kết quả. Không lưu password, access token, dữ liệu định danh hoặc thông tin nhạy cảm trong manifest.

## 15. Môi trường thực thi: khóa dependency và phiên bản engine

Code giống nhau nhưng package hoặc SQL engine khác nhau có thể:

- Thay đổi kiểu dữ liệu mặc định hoặc cách xử lý `NULL`.
- Thay đổi thứ tự, độ chính xác số thực hoặc thuật toán.
- Thay đổi hành vi parser, timezone database hoặc collation.
- Làm hàm thư viện bị deprecated hoặc thay đổi output.
- Làm query planner chọn execution plan khác.

Với Python, lưu runtime và lockfile; với R, lưu phiên bản R và lockfile tương ứng. Với SQL, ghi dialect/engine major version, extension/UDF và session settings quan trọng. Ví dụ trong một dự án Python có thể dùng `pyproject.toml` cùng lockfile được sinh và review bởi công cụ quản lý dependency.

~~~toml
[project]
name = "analytics-pipeline"
version = "2.4.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "numpy==2.1.3",
  "pandas==2.2.3"
]
~~~

Đoạn này minh họa cách **khóa phiên bản trực tiếp**; dự án thực tế cần lock đầy đủ dependency bắc cầu, nguồn package và hash nếu công cụ hỗ trợ. Chỉ khóa hai thư viện trực tiếp chưa đủ để bảo đảm toàn bộ môi trường giống hệt.

## 16. Tham số, timezone và yếu tố ngẫu nhiên

Không để các giá trị quyết định kết quả ẩn trong code:

- Ngày bắt đầu/kết thúc cohort.
- Snapshot/as-of timestamp.
- Timezone.
- Metric ID/version.
- Điều kiện loại trừ.
- Cửa sổ maturity và conversion.
- Ngưỡng lọc outlier.
- Random seed và số lần lặp.
- Phiên bản model/feature flags.

Nên lưu chúng trong file cấu hình có version, tham số chạy đã chuẩn hóa và hash của cấu hình. Không dùng `CURRENT_DATE`, `NOW()` hoặc “latest partition” mà không cố định thời điểm khi mục tiêu là tái lập một lần chạy cũ.

Nếu có random sampling, bootstrap, cross-validation hoặc thuật toán stochastic, ghi seed **và** phiên bản thư viện/thuật toán. Seed giống nhau không đảm bảo kết quả bit-for-bit nếu engine, thứ tự dữ liệu hoặc cách song song hóa thay đổi. Hãy sắp xếp dữ liệu theo khóa ổn định và đặt tolerance số học được xác định trước.

## 17. SQL: chọn đúng phiên bản định nghĩa từ registry

Giả sử có bảng quản trị `metric_definition` gồm `metric_id`, `metric_version`, `numerator_event_name`, `window_hours`; bảng `accounts` một dòng/account/snapshot; bảng `events` lưu `snapshot_id`, `account_id`, `event_name`, `occurred_at`, `ingested_at`. Cả hai nguồn phải giữ được nhiều snapshot hoặc trỏ tới view bất biến tương ứng; truy vấn lọc đúng `snapshot_id` được yêu cầu. Truy vấn PostgreSQL minh họa:

~~~sql
WITH params AS (
    SELECT
        'S'::text AS service_id,
        'activation_7d'::text AS metric_id,
        '2.0.0'::text AS metric_version,
        'warehouse_20261210_0800'::text AS snapshot_id,
        TIMESTAMPTZ '2026-12-10 08:00:00+07' AS data_as_of,
        DATE '2026-11-01' AS cohort_start_local,
        DATE '2026-12-01' AS cohort_end_local_exclusive
),
definition AS (
    SELECT d.*
    FROM metric_definition d
    JOIN params p
      ON d.metric_id = p.metric_id
     AND d.metric_version = p.metric_version
    WHERE d.status = 'approved'
),
eligible_accounts AS (
    SELECT
        a.account_id,
        a.signup_at
    FROM accounts a
    CROSS JOIN params p
    CROSS JOIN definition d
    WHERE a.service_id = p.service_id
      AND a.snapshot_id = p.snapshot_id
      AND a.account_status = 'new'
      AND a.is_internal = FALSE
      AND a.is_test = FALSE
      AND (a.signup_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            >= p.cohort_start_local
      AND (a.signup_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            < p.cohort_end_local_exclusive
      AND a.signup_at
            + d.window_hours * INTERVAL '1 hour' <= p.data_as_of
),
numerator_accounts AS (
    SELECT DISTINCT a.account_id
    FROM eligible_accounts a
    CROSS JOIN definition d
    CROSS JOIN params p
    JOIN events e
      ON e.account_id = a.account_id
     AND e.snapshot_id = p.snapshot_id
    WHERE e.event_name = d.numerator_event_name
      AND e.occurred_at >= a.signup_at
      AND e.occurred_at
            < a.signup_at + d.window_hours * INTERVAL '1 hour'
      AND e.ingested_at <= p.data_as_of
)
SELECT
    p.metric_id,
    p.metric_version,
    p.snapshot_id,
    p.data_as_of,
    COUNT(DISTINCT a.account_id) AS denominator_accounts,
    COUNT(DISTINCT n.account_id) AS numerator_accounts,
    COUNT(DISTINCT n.account_id)::numeric
        / NULLIF(COUNT(DISTINCT a.account_id), 0) AS metric_value
FROM eligible_accounts a
LEFT JOIN numerator_accounts n USING (account_id)
CROSS JOIN params p
GROUP BY
    p.metric_id, p.metric_version, p.snapshot_id, p.data_as_of;
~~~

Với fixture, thay `metric_version='1.0.0'` và `numerator_event_name='project_created'` sẽ ra **84/200 = 42%**; chọn `2.0.0` và `project_published` ra **66/200 = 33%**. Query cố định phiên bản metric, snapshot, as-of và cohort. Trong hệ thống thật cần ràng buộc duy nhất trên `(metric_id, metric_version)`, kiểm tra `metric_definition` có **đúng một bản ghi approved** cho ID/version, snapshot ID được áp dụng thật ở cả nguồn account và event, `account_id` unique trong account snapshot và các cột eligibility có chính sách `NULL` rõ ràng.

## 18. Python: tính hai metric version trên cùng snapshot

Ví dụ dưới đây dùng **pandas và NumPy** để tạo fixture nhỏ có thể tái lập. Mã là minh họa, **chưa được thực thi trong lúc biên soạn bài**. Cùng 200 tài khoản được dùng cho hai định nghĩa; `project_published` là tập con của `project_created`.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
SNAPSHOT_ID = "warehouse_20261210_0800"
DATA_AS_OF = pd.Timestamp("2026-12-10 08:00", tz=TZ)
COHORT_START = pd.Timestamp("2026-11-01 00:00", tz=TZ)
COHORT_END = pd.Timestamp("2026-12-01 00:00", tz=TZ)
WINDOW = pd.Timedelta(days=7)

accounts = pd.DataFrame({
    "account_id": np.arange(1, 201),
    "snapshot_id": SNAPSHOT_ID,
    "signup_at": pd.date_range(
        "2026-11-01 00:00", periods=200, freq="3h", tz=TZ
    ),
    "is_internal": False,
    "is_test": False,
    "account_status": "new",
})

def make_events(account_ids, event_name, offset_days):
    frame = accounts.loc[
        accounts["account_id"].isin(account_ids),
        ["account_id", "signup_at", "snapshot_id"]
    ].copy()
    frame["event_name"] = event_name
    frame["occurred_at"] = (
        frame["signup_at"] + pd.Timedelta(days=offset_days)
    )
    frame["ingested_at"] = (
        frame["occurred_at"] + pd.Timedelta(hours=1)
    )
    return frame.drop(columns="signup_at")

events = pd.concat([
    make_events(range(1, 85), "project_created", 2),
    make_events(range(1, 67), "project_published", 3),
], ignore_index=True)

eligible = accounts.loc[
    accounts["account_status"].eq("new")
    & ~accounts["is_internal"]
    & ~accounts["is_test"]
    & accounts["signup_at"].ge(COHORT_START)
    & accounts["signup_at"].lt(COHORT_END)
    & (accounts["signup_at"] + WINDOW).le(DATA_AS_OF)
    & accounts["snapshot_id"].eq(SNAPSHOT_ID)
].copy()

def calculate_metric(metric_version, event_name):
    matched = events.merge(
        eligible[["account_id", "signup_at"]],
        on="account_id",
        how="inner",
        validate="many_to_one",
    )
    matched = matched.loc[
        matched["event_name"].eq(event_name)
        & matched["snapshot_id"].eq(SNAPSHOT_ID)
        & matched["occurred_at"].ge(matched["signup_at"])
        & matched["occurred_at"].lt(matched["signup_at"] + WINDOW)
        & matched["ingested_at"].le(DATA_AS_OF)
    ]
    denominator = eligible["account_id"].nunique()
    numerator = matched["account_id"].nunique()
    return {
        "metric_id": "activation_7d",
        "metric_version": metric_version,
        "snapshot_id": SNAPSHOT_ID,
        "numerator": numerator,
        "denominator": denominator,
        "value": numerator / denominator,
    }

v1 = calculate_metric("1.0.0", "project_created")
v2 = calculate_metric("2.0.0", "project_published")
created_ids = set(
    events.loc[
        events["event_name"].eq("project_created"), "account_id"
    ]
)
published_ids = set(
    events.loc[
        events["event_name"].eq("project_published"), "account_id"
    ]
)

assert len(eligible) == 200
assert v1["numerator"] == 84 and v1["value"] == 0.42
assert v2["numerator"] == 66 and v2["value"] == 0.33
assert v1["denominator"] == v2["denominator"] == 200
assert published_ids.issubset(created_ids)
assert np.isclose(v2["value"] - v1["value"], -0.09)
~~~

Điểm quan trọng là hai phiên bản được chạy **trên cùng cohort và snapshot**. Nếu dùng cohort hoặc snapshot khác nhau, chênh lệch sẽ trộn lẫn thay đổi định nghĩa với thay đổi dữ liệu.

## 19. Hash đầu ra: kiểm tra kết quả có thay đổi hay không

Một cách hữu ích để phát hiện thay đổi ngoài dự kiến là chuẩn hóa bảng kết quả thành biểu diễn ổn định rồi tính checksum. Ví dụ:

~~~python
import hashlib
import json

result_rows = sorted(
    [v1, v2],
    key=lambda row: (row["metric_id"], row["metric_version"])
)

canonical_rows = [
    {
        "metric_id": row["metric_id"],
        "metric_version": row["metric_version"],
        "snapshot_id": row["snapshot_id"],
        "numerator": int(row["numerator"]),
        "denominator": int(row["denominator"]),
        "value": round(float(row["value"]), 12),
    }
    for row in result_rows
]

canonical_json = json.dumps(
    canonical_rows,
    sort_keys=True,
    separators=(",", ":"),
    ensure_ascii=False,
)
output_sha256 = hashlib.sha256(
    canonical_json.encode("utf-8")
).hexdigest()

assert len(output_sha256) == 64
assert canonical_rows[0]["numerator"] == 84
assert canonical_rows[1]["numerator"] == 66
~~~

Hash chỉ có ý nghĩa khi **quy tắc chuẩn hóa cũng được cố định**: thứ tự dòng, thứ tự cột, kiểu số, độ chính xác, biểu diễn null và encoding. Không dùng hash của chuỗi JSON tùy tiện rồi kỳ vọng nó giống hash của file Parquet. Checksum giúp phát hiện nội dung khác; nó **không tự chứng minh** dữ liệu đúng, nguồn đáng tin hoặc người tạo artifact có thẩm quyền.

## 20. Manifest phải gắn với kết quả được phát hành

Một lần chạy có thể tạo:

- Bảng metric theo cohort và version.
- Báo cáo so sánh v1/v2.
- Log kiểm thử và chất lượng dữ liệu.
- Manifest chứa các phiên bản đầu vào.
- Checksum của output và cấu hình.
- Changelog/phê duyệt cho lần phát hành.

Không chỉ lưu manifest trong log ngắn hạn rồi xóa sau vài ngày. Hãy lưu cùng artifact hoặc một kho metadata có retention và quyền truy cập phù hợp. Mỗi output cần tham chiếu `run_id`; mỗi lần chạy lại cần tạo `run_id` mới hoặc xác định quy tắc idempotency rõ ràng.

Một định danh run có thể được tạo từ tổ hợp:

\[
\mathrm{RunIdentity}=
H(\mathrm{commit},\mathrm{metric\ version},
\mathrm{snapshot},\mathrm{parameters},\mathrm{environment}).
\]

Trong đó \(H\) là hash của cấu trúc đã canonicalize. Nếu một thành phần thay đổi, run identity thay đổi. Không đưa bí mật hoặc dữ liệu cá nhân vào chuỗi được hash; hash dữ liệu định danh thấp entropy vẫn có thể bị dò ngược.

## 21. Tính xác định: cùng đầu vào có nên cho cùng đầu ra?

Một pipeline tốt hướng tới tính **deterministic** trong phạm vi đã cam kết:

- Sắp xếp trước khi thực hiện phép tính nhạy với thứ tự.
- Dùng timezone tường minh.
- Chốt snapshot và tham số.
- Ghi random seed nếu có sampling/model stochastic.
- Cố định phiên bản package, SQL engine và UDF.
- Chốt quy tắc rounding và precision.
- Tránh đọc “latest” hoặc dùng thời gian hiện tại không kiểm soát.
- Không dựa vào thứ tự dòng của bảng nếu không có `ORDER BY`.

Một số thuật toán song song hoặc phép tính số thực có thể cho khác biệt nhỏ do thứ tự cộng. Vì vậy, định nghĩa **tolerance** phù hợp thay vì luôn đòi hash bit-for-bit. Với số đếm nguyên, thường có thể yêu cầu khớp chính xác; với metric floating-point, có thể yêu cầu sai số tuyệt đối/tương đối nằm trong ngưỡng đã quy định.

## 22. Phân tầng kiểm thử cho metric

Không một loại test nào đủ để bảo đảm metric đúng:

| Lớp test | Kiểm tra điều gì? | Ví dụ |
| --- | --- | --- |
| **Unit** | Công thức nhỏ, boundary, null và dedup. | Event đúng ở giờ thứ 167 được tính; event đúng ở giờ 168 bị loại nếu cửa sổ là end-exclusive. |
| **Contract/schema** | Cột, kiểu dữ liệu, khóa và miền giá trị. | `account_id` không null; `event_name` thuộc tập được phép. |
| **Integration** | Query kết hợp đúng các nguồn và snapshot. | Signup, event và ingestion cutoff được join đúng. |
| **Golden/regression** | Kết quả fixture ổn định qua thay đổi code. | v1 = 84/200; v2 = 66/200. |
| **Reconciliation** | Tính nhất quán với tổng nguồn hoặc hệ thống nghiệp vụ. | Số eligible accounts khớp bảng cohort canonical. |
| **Operational** | Pipeline chạy đúng, idempotent, log và retry. | Chạy lại cùng snapshot không tạo duplicate output. |
| **Acceptance** | Kết quả và tên gọi phù hợp với owner nghiệp vụ. | Dashboard hiển thị rõ metric version và effective date. |

Test nên kiểm tra **ý nghĩa** chứ không chỉ kiểm tra code chạy không lỗi.

## 23. Unit test: kiểm tra biên của cửa sổ 7 ngày

Với cửa sổ end-exclusive \([signup\_at,\ signup\_at+7d)\):

| Thời điểm event | Kết quả |
| --- | --- |
| Trước signup | Không tính. |
| Đúng signup timestamp | Tính nếu event hợp lệ và rule cho phép inclusive start. |
| Sau signup 6 ngày 23 giờ 59 phút | Tính. |
| Đúng signup + 7 ngày | Không tính. |
| Sau signup + 7 ngày | Không tính. |
| Event xảy ra trong cửa sổ nhưng được ingest sau `data_as_of` | Không có trong snapshot hiện tại; có thể xuất hiện ở snapshot sau theo policy late-arrival. |

Ví dụ test logic:

~~~python
def is_in_window(signup_at, event_at, window):
    return signup_at <= event_at < signup_at + window

signup = pd.Timestamp("2026-11-01 09:00", tz=TZ)
assert is_in_window(
    signup, signup, pd.Timedelta(days=7)
)
assert is_in_window(
    signup,
    signup + pd.Timedelta(days=6, hours=23),
    pd.Timedelta(days=7),
)
assert not is_in_window(
    signup, signup + pd.Timedelta(days=7),
    pd.Timedelta(days=7),
)
assert not is_in_window(
    signup, signup - pd.Timedelta(seconds=1),
    pd.Timedelta(days=7),
)
~~~

Các boundary test đặc biệt quan trọng vì một dấu `<=` thay cho `<` có thể làm một event đúng ngày thứ 7 bị tính thêm. Đây là thay đổi nhỏ trong code nhưng có thể làm thay đổi metric cho toàn bộ cohort.

## 24. Contract và integration test: xác minh nguồn thực sự đúng

Các điều kiện nên kiểm tra trước khi tổng hợp:

1. `account_id` không null và unique trong bảng account snapshot.
2. `event_id` unique hoặc có quy tắc dedup rõ.
3. `occurred_at` và `ingested_at` có timezone/kiểu dữ liệu nhất quán.
4. `metric_definition` có đúng một bản ghi cho `(metric_id, metric_version)`.
5. Phiên bản metric ở trạng thái approved tại thời điểm chạy.
6. Snapshot nguồn khớp `snapshot_id` trong manifest.
7. Mẫu số chỉ gồm account đủ điều kiện và đã trưởng thành.
8. Numerator là tập con của denominator.
9. Một account có nhiều event vẫn chỉ đóng góp tối đa một lần.
10. Missing event không tự động đồng nghĩa với không activation nếu nguồn chưa hoàn chỉnh.

Nếu nguồn event bị thiếu partition, query có thể trả tỷ lệ thấp nhưng vẫn chạy thành công. Do đó cần **freshness/completeness gate** riêng, ví dụ kiểm tra watermark, số partition dự kiến và đối soát upstream.

## 25. Golden dataset và regression test

Golden dataset là một fixture nhỏ có kết quả mong đợi được tính độc lập và lưu cùng repository test. Với bài này:

| Metric version | Numerator event | Numerator | Denominator | Expected value |
| --- | --- | ---: | ---: | ---: |
| `1.0.0` | `project_created` | **84** | **200** | **42%** |
| `2.0.0` | `project_published` | **66** | **200** | **33%** |

Regression test phải kiểm tra:

- Cohort và denominator không bị thay đổi khi chỉ đổi numerator event.
- Kết quả của từng version khớp expected value.
- v2 numerator là tập con v1 numerator theo giả định fixture.
- Thay đổi code không làm output cũ đổi ngoài dự kiến.
- Mọi chênh lệch có changelog, version và phê duyệt.

Golden test không thay thế kiểm tra dữ liệu production. Một fixture có thể luôn đúng trong khi nguồn thật bị thiếu event, schema đổi hoặc population khác.

## 26. CI: chặn thay đổi không có bằng chứng

Một pipeline CI có thể chạy khi mở pull request:

~~~text
Pull request
    │
    ▼
Format / lint / static checks
    │
    ▼
Schema + metric contract validation
    │
    ▼
Unit + boundary tests
    │
    ▼
Golden fixture / regression tests
    │
    ▼
Integration test trên snapshot kiểm thử
    │
    ▼
So sánh output trước và sau
    │
    ├── Không giải thích được ──► FAIL / yêu cầu review
    │
    └── Đạt + có approver ──────► MERGE / release
                                      │
                                      ▼
                               Tạo run manifest
~~~

CI nên thất bại nếu:

- Metric version bị thay đổi nhưng không có changelog.
- Contract có hai định nghĩa active trùng ID/version.
- Denominator, grain hoặc time window thay đổi mà không tăng major version.
- Golden test lệch ngoài tolerance.
- Snapshot hoặc schema không đúng.
- Không có owner/phê duyệt cần thiết.
- Code phụ thuộc vào secret hoặc file dữ liệu nhạy cảm được commit.

Không nên cho phép một job tự cập nhật expected values để “sửa” golden test sau mỗi lần chạy; expected values phải được review độc lập.

## 27. Dual run: chạy song song trước khi chuyển dashboard

Khi thay metric v1 bằng v2, chạy cả hai trên **cùng cohort và snapshot** trong một khoảng chuyển tiếp:

| Kỳ | v1: created | v2: published | Chênh lệch | Trạng thái |
| --- | ---: | ---: | ---: | --- |
| Cohort 11/2026 | **42%** | **33%** | **−9 pp** | Đã giải thích bằng thay đổi numerator. |

Dual run giúp:

- Xác nhận implementation v2 đúng với contract.
- Định lượng tác động khi chuyển metric.
- Cho dashboard owner kiểm tra nhãn, filter và downstream.
- Giúp stakeholder hiểu chuỗi lịch sử sẽ khác nếu dùng metric mới.
- Phát hiện các khác biệt ngoài phần đã dự kiến.

Không trình bày một đường trend nối v1 của tháng 10 với v2 của tháng 11 mà không chú thích. Đường như vậy trộn hai định nghĩa và có thể tạo ra câu chuyện sai.

## 28. Chuyển đổi, deprecation và bảo toàn lịch sử

Một quy trình chuyển metric nên có:

1. Đề xuất thay đổi và nêu lý do nghiệp vụ.
2. Tạo contract version mới; không ghi đè contract cũ.
3. Kiểm tra code, fixture, snapshot và downstream dependencies.
4. Dual run trên cùng dữ liệu.
5. Công bố chênh lệch, giải thích và ngày hiệu lực.
6. Cập nhật dashboard với nhãn/version rõ ràng.
7. Thông báo người dùng báo cáo và owner.
8. Giữ v1 ở trạng thái deprecated/read-only trong thời hạn quy định.
9. Ngừng phát sinh kết quả v1 sau khi downstream đã chuyển đổi.
10. Lưu artifact, manifest và decision log của lần chuyển.

`Deprecated` nghĩa là không khuyến khích sử dụng cho báo cáo mới; không có nghĩa xóa định nghĩa hoặc không thể tái hiện báo cáo cũ. Việc archive phải tuân thủ retention, quyền dữ liệu và chính sách tổ chức.

## 29. Lineage: biết một con số đến từ đâu

Một kết quả có thể đi qua nhiều lớp:

~~~text
Raw signup events ───────┐
                        ├──► Eligible accounts snapshot
Raw project events ─────┘               │
                                        ▼
Metric contract v2 ───────────────► SQL/Python transform
                                        │
Git commit + lockfile ────────────────┤
                                        ▼
                              Metric result + run manifest
                                        │
                         ┌──────────────┴─────────────┐
                         ▼                            ▼
                   Dashboard v2                Report / decision
~~~

Lineage cần ghi nguồn, transform, metric version, output và consumer. Khi một bảng nguồn đổi schema, có thể truy được những metric/dashboard nào bị ảnh hưởng. Khi báo cáo sai, lineage giúp xác định điểm cần kiểm tra thay vì đọc lại toàn bộ repository.

## 30. Tự động hóa pipeline theo cách idempotent

Pipeline tự động nên:

- Nhận tham số rõ ràng: metric ID/version, snapshot, cohort và as-of.
- Xác minh nguồn và contract trước khi tính.
- Chạy test và kiểm tra chất lượng.
- Tạo output có khóa duy nhất theo run identity.
- Ghi manifest, checksum, log và trạng thái.
- Khi retry, không nhân đôi dữ liệu hoặc tạo nhiều bản phát hành không phân biệt.
- Phát thông báo khi fail hoặc khi có thay đổi kết quả ngoài tolerance.

**Idempotent** nghĩa là chạy lại cùng input không làm thay đổi trạng thái cuối theo cách ngoài dự kiến. Có thể dùng khóa `(metric_id, metric_version, snapshot_id, parameter_hash)` để nhận diện kết quả logic, nhưng phải thiết kế lưu trữ và quyền ghi phù hợp; không đơn giản ghi đè artifact cũ.

## 31. Tái lập báo cáo lịch sử

Khi có câu hỏi “vì sao báo cáo ngày 10/12 hiển thị 33%?”, người phân tích cần:

1. Tìm `run_id` từ báo cáo hoặc dashboard.
2. Đọc manifest để lấy Git commit, metric version, snapshot, as-of, parameters và environment.
3. Kiểm tra commit/tag còn truy cập được.
4. Khôi phục đúng dependency lock và SQL engine tương thích.
5. Truy cập snapshot theo retention và quyền được cấp.
6. Chạy lại pipeline ở môi trường an toàn.
7. So sánh output theo quy tắc precision/hash đã định.
8. Ghi nhận nếu không thể tái lập chính xác và lý do.

Nếu snapshot đã bị xóa theo retention, không thể tuyên bố tái lập hoàn toàn chỉ vì còn Git commit. Có thể còn **tái hiện logic** bằng fixture hoặc dữ liệu tổng hợp, nhưng phải nói rõ không còn đầu vào gốc.

## 32. Khi nào hai kết quả không còn so sánh trực tiếp?

| Điều kiện | Có thể so trực tiếp? | Cần làm gì? |
| --- | --- | --- |
| Cùng metric version, khác cohort | Có, nếu population và maturity được kiểm soát. | Ghi kỳ và kiểm tra mix. |
| Khác metric version, cùng snapshot | Không như một trend time-series. | Chạy dual run, mô tả definition delta. |
| Cùng metric version, khác snapshot/as-of | Có điều kiện. | Định lượng late events/backfill và restatement. |
| Khác grain (account vs user) | Không trực tiếp. | Rebuild baseline theo grain thống nhất. |
| Khác timezone/window | Không trực tiếp. | Tạo metric version mới và tính lại baseline. |
| Code mới nhưng output tương đương | Có, nếu regression chứng minh. | Ghi code release và test. |
| Bug fix làm output lịch sử thay đổi | Không thể âm thầm thay. | Lưu code release, restatement và changelog; xác định metric semantics có đổi không. |
| Dependency/engine đổi | Có điều kiện. | So output, tolerance và môi trường. |

Nếu lỗi implementation được sửa để khớp **cùng một contract**, có thể giữ metric version nhưng phải ghi code release mới và công bố việc restate kết quả. Nếu chính contract thay đổi, cần metric version mới. Không dùng “vẫn là activation” để che khác biệt ngữ nghĩa.

## 33. Dấu hiệu pipeline thiếu khả năng tái lập

- Không biết commit nào tạo ra báo cáo.
- Query tham chiếu bảng `latest` hoặc `current_date` mà không lưu as-of.
- Metric được định nghĩa lại trong từng dashboard.
- Tên metric giống nhau nhưng numerator/denominator khác nhau.
- Package không khóa, runtime không ghi nhận.
- Dữ liệu được backfill nhưng không lưu snapshot.
- Không có golden test hoặc expected result độc lập.
- Retry tạo duplicate output.
- Log không chứa run ID, hoặc log chứa dữ liệu cá nhân không cần thiết.
- Không có owner duyệt thay đổi metric.
- Không thể chạy lại một report cũ dù code vẫn còn.
- Không biết dashboard nào đang sử dụng metric v1.

Khi gặp các dấu hiệu này, ưu tiên **khôi phục lineage, snapshot và contract** trước khi tự động hóa sâu hơn. Tự động hóa một phép đo không rõ nghĩa chỉ khiến sai lệch lan nhanh hơn.

## 34. Bảo mật và quyền riêng tư trong artifact tái lập

Reproducibility không có nghĩa mọi người đều được truy cập raw data. Hãy:

- Lưu code, contract, manifest và checksum trong kho được kiểm soát.
- Dùng snapshot hoặc fixture tổng hợp cho kiểm thử khi có thể.
- Không commit raw data, email, phone, access token, API key hoặc secret.
- Không đưa dữ liệu định danh vào log, exception message hay run manifest.
- Giới hạn quyền truy cập snapshot và artifact theo vai trò.
- Mã hóa dữ liệu khi lưu/truyền theo chính sách tổ chức.
- Đặt retention cho snapshot, log và output.
- Kiểm tra quyền export và quyền tái sử dụng dữ liệu.
- Chỉ chia sẻ kết quả tổng hợp khi đáp ứng ngưỡng bảo vệ nhóm nhỏ.

Hash không tự ẩn danh dữ liệu. Một chuỗi hash của email hoặc ID có thể bị dò nếu miền giá trị nhỏ. Không hash PII rồi xem như đã loại bỏ rủi ro.

## 35. Vai trò và trách nhiệm quản trị phiên bản

| Vai trò | Trách nhiệm |
| --- | --- |
| **Metric owner** | Phê duyệt ý nghĩa, numerator, denominator, grain, window và thay đổi metric. |
| **Data analyst** | Viết contract, phân tích tác động, tạo test, manifest và giải thích chênh lệch. |
| **Analytics engineer** | Quản lý code, SQL models, CI, snapshot và lineage. |
| **Data engineer** | Bảo đảm ingestion, schema, watermark và data quality. |
| **Product/business owner** | Xác nhận metric có còn phù hợp với quyết định nghiệp vụ. |
| **Platform/DevOps** | Quản lý runtime, dependency, secrets, pipeline scheduling và monitoring. |
| **Reviewer/approver** | Kiểm tra thay đổi và xác nhận release theo quy trình. |

Không để người viết query tự ý thay metric definition trong production mà không có owner. Quyền merge code và quyền phê duyệt metric có thể là hai vai trò khác nhau.

## 36. Ba mức độ tái lập

1. **Re-run cùng môi trường:** dùng đúng commit, snapshot, metric version, tham số và runtime để chạy lại.
2. **Reproduce ở môi trường tương thích:** khôi phục manifest/lockfile và tái hiện output trong môi trường mới, cho phép tolerance đã định.
3. **Independent verification:** người khác triển khai phép tính từ contract và fixture độc lập để kiểm tra logic.

Một dự án tốt hướng tới cả ba mức ở các chỉ số quan trọng. Nếu chỉ có notebook cá nhân trên máy một người, mức tái lập thấp vì phụ thuộc trạng thái ẩn, package cài thủ công và file không được quản lý.

## 37. Checklist phát hành một metric version

| Hạng mục | Điều kiện đạt |
| --- | --- |
| **Business definition** | Owner, mục đích và tên hiển thị rõ. |
| **Contract** | Grain, numerator, denominator, eligibility, window, timezone, maturity, null/dedup đầy đủ. |
| **Version** | Metric version và code release tách biệt, changelog có lý do. |
| **Git** | Commit sạch, PR review, tag release trỏ đúng commit. |
| **Data** | Snapshot, as-of, watermark và schema version được ghi. |
| **Environment** | Runtime, dependency lock, SQL engine và UDF version được ghi. |
| **Tests** | Unit, boundary, contract, integration, golden và regression đạt. |
| **Dual run** | Chênh lệch v1/v2 cùng snapshot đã giải thích. |
| **Lineage** | Downstream dashboard/report và owner được xác định. |
| **Security** | Không lộ secret/PII; quyền truy cập và retention phù hợp. |
| **Release** | Metric owner phê duyệt, ngày hiệu lực và deprecation plan rõ. |
| **Run manifest** | Mỗi output có run ID, version, parameters và checksum. |

## 38. Mẫu ghi chú phát hành cho người sử dụng KPI

> **Thay đổi metric:** `activation_7d` phiên bản **2.0.0** có hiệu lực từ **15/12/2026**. V1.0.0 tính tài khoản có `project_created` trong 7 ngày sau signup; v2.0.0 tính tài khoản có `project_published` trong cùng cửa sổ. Denominator, cohort, eligibility, timezone và maturity giữ nguyên. Trên cùng snapshot và cohort minh họa tháng 11/2026, v1 cho **84/200 = 42%**, v2 cho **66/200 = 33%**; chênh **−9 điểm phần trăm** đến từ thay đổi định nghĩa numerator, không phải so sánh hiệu quả theo thời gian. Dashboard mới sẽ hiển thị version và ngày hiệu lực; báo cáo lịch sử giữ version đã dùng tại thời điểm phát hành. Các dashboard còn dùng v1 cần được owner xác nhận lịch chuyển đổi trước khi v1 ngừng tạo số mới.

Ghi chú này giúp người xem hiểu tại sao con số đổi và tránh ghép hai phiên bản thành một đường trend liên tục.

## 39. Những sai lầm thường gặp

1. **Dùng cùng tên metric cho hai định nghĩa khác nhau.**
2. **Sửa numerator hoặc denominator trong query cũ** mà không tạo metric version mới.
3. **Chỉ version code**, không version contract.
4. **Chỉ version metric**, không ghi commit đã thực thi.
5. **Dùng snapshot mới nhất** khi tái lập một báo cáo cũ.
6. **Không ghi as-of và ingestion watermark**, khiến late events làm số thay đổi.
7. **Dùng UTC cho cohort** nhưng local timezone cho báo cáo khác.
8. **Đếm event thay vì entity** khi metric cần một account duy nhất.
9. **Không định nghĩa biên cửa sổ** inclusive/exclusive.
10. **Xem NULL là 0**, hoặc xem event chưa đến là không activation.
11. **Không khóa dependency**, runtime hoặc SQL engine.
12. **Tin rằng seed giống nhau đảm bảo output bit-for-bit** ở mọi môi trường.
13. **Không kiểm tra working tree** trước khi tạo release tag.
14. **Commit dữ liệu nhạy cảm hoặc secret** để làm fixture.
15. **Tự động cập nhật golden values** khi test fail mà không review.
16. **Trộn rate của v1 với rate của v2** trên cùng một biểu đồ trend.
17. **Không chạy dual run**, khiến downstream bất ngờ khi metric đổi.
18. **Xóa v1 ngay sau migration**, làm mất khả năng tái hiện báo cáo cũ.
19. **Coi hash là bằng chứng tính đúng**, dù logic hoặc dữ liệu có thể sai.
20. **Tự động hóa pipeline không idempotent**, retry tạo duplicate.
21. **Không lưu manifest cùng artifact**, nên không biết kết quả đến từ lần chạy nào.
22. **Không ghi người phê duyệt hoặc ngày hiệu lực**, khiến ownership mơ hồ.
23. **Cho rằng query chạy thành công nghĩa là dữ liệu đầy đủ**, bỏ qua watermark/partition.
24. **Để dashboard tự định nghĩa metric riêng**, tạo nhiều phiên bản ngầm.
25. **Không phân biệt bug fix với semantic change**, dẫn đến version sai.
26. **Không thông báo restatement**, khiến số đã trình bày bị thay mà không có giải thích.
27. **Hash dữ liệu PII rồi cho rằng đã ẩn danh**.
28. **Không kiểm tra lineage**, bỏ sót báo cáo downstream đang dùng metric cũ.

## 40. Bài tập vận dụng

**Bài 1–16** dùng fixture dịch vụ S: cohort tháng **11/2026**, timezone `Asia/Ho_Chi_Minh`, snapshot **10/12/2026 08:00+07**, **200 tài khoản mới đủ điều kiện** đã trưởng thành đủ 7 ngày. V1 numerator là **84 account có `project_created`**, v2 numerator là **66 account có `project_published`**, 66 là tập con của 84. Cả hai dùng cùng denominator 200, cùng grain account, eligibility và cửa sổ 7 ngày \([signup,\ signup+7d)\). **Bài 17–20** là tình huống quản trị độc lập; không cộng dữ liệu vào fixture.

1. Tính activation v1 và v2. Nêu chênh lệch theo điểm phần trăm.
2. Vì sao không thể nói sản phẩm giảm hiệu quả 9 pp khi so hai kết quả trên cùng snapshot?
3. Liệt kê bốn trường contract phải giữ nguyên để phép so v1/v2 cô lập được thay đổi numerator.
4. Thay `project_created` thành `project_published` cần thay metric version nào? Vì sao?
5. Nếu chỉ tối ưu SQL nhưng kết quả khớp golden test trong tolerance, có cần tăng metric version không?
6. Phân biệt `code_version`, `metric_version`, `data_snapshot_id` và `environment_version`.
7. Tính cửa sổ end-exclusive cho signup lúc 09:00 ngày 01/11: event ở 08:59 ngày 08/11 có được tính không? Event đúng 09:00 ngày 08/11 thì sao?
8. Nếu event xảy ra trong cửa sổ nhưng được ingest sau snapshot 10/12, có xuất hiện trong kết quả as-of cũ không?
9. Tạo danh sách tối thiểu tám trường cần có trong run manifest.
10. Nêu ba unit test, ba integration/data-contract test cho `activation_7d`.
11. Golden test v2 đổi từ 66/200 thành 70/200 sau khi refactor. Trước khi merge, cần làm gì?
12. Vì sao phải chạy dual run khi chuyển từ v1 sang v2?
13. Nếu dashboard nối v1 tháng 10 với v2 tháng 11 thành một trend, rủi ro là gì?
14. Nêu một cách tạo output checksum ổn định và ba quy tắc canonicalization.
15. Nếu dependency pandas đổi version nhưng output vẫn khớp, cần ghi nhận gì?
16. Nếu metric definition giữ nguyên nhưng bug fix làm output lịch sử thay đổi, cần quản lý phiên bản và restatement ra sao?
17. **Tình huống độc lập:** Một analyst muốn thay denominator account thành user nhưng vẫn giữ tên `activation_7d` và version `2.0.0`. Hãy viết review comment chỉ ra thay đổi và cách xử lý.
18. **Tình huống độc lập:** Snapshot cũ đã bị xóa theo retention, chỉ còn commit và manifest. Có thể tuyên bố tái lập hoàn toàn không? Nên báo gì?
19. **Tình huống độc lập:** Một pipeline retry tạo hai bản output cùng metric/version/snapshot nhưng khác timestamp. Thiết kế khóa idempotency và cách xử lý.
20. Viết memo **5–7 câu** cho quản lý giải thích vì sao cần tách version mã, metric và dữ liệu; nêu kết quả v1/v2, quy trình dual run và điều kiện chuyển dashboard.

### Tự đối chiếu

1. V1 \(84/200=\boxed{42\%}\); v2 \(66/200=\boxed{33\%}\); chênh \(33-42=\boxed{-9\text{ pp}}\).
2. Cả hai kết quả tính trên **cùng cohort, cùng snapshot, cùng denominator**, chỉ khác numerator event. Đây là thay đổi định nghĩa, không phải thay đổi theo thời gian của cùng metric.
3. Ví dụ: grain `account_id`, denominator/eligibility, cohort và timezone, cửa sổ 7 ngày, maturity, as-of/snapshot. Phải giữ các yếu tố này như nhau để cô lập event definition.
4. Tạo `activation_7d` **2.0.0** (major theo quy ước), vì numerator đổi ý nghĩa nghiệp vụ từ tạo dự án sang xuất bản dự án; lưu v1.0.0.
5. Không, nếu contract và output không đổi trong tolerance đã phê duyệt. Tăng **code version** và lưu regression evidence; metric version giữ nguyên.
6. `code_version` xác định mã thực thi; `metric_version` xác định ý nghĩa KPI; `data_snapshot_id` xác định trạng thái đầu vào; `environment_version` xác định runtime/dependencies/engine.
7. Cửa sổ \([01/11\ 09{:}00,\ 08/11\ 09{:}00)\). Event **08:59 ngày 08/11** được tính; event đúng **09:00 ngày 08/11** không được tính vì end-exclusive.
8. Không. Snapshot as-of cũ chỉ gồm event đã ingest không muộn hơn **10/12 08:00+07**. Event đến sau có thể xuất hiện trong snapshot mới và tạo revision theo chính sách late-arrival.
9. Ví dụ: `run_id`, Git commit, code release, metric ID/version, snapshot ID, data as-of, cohort/parameters, timezone, runtime, dependency lock hash, SQL engine, output checksum và random seed nếu có.
10. Unit: event trước signup bị loại; event ở giờ thứ 167 được tính; event đúng giờ 168 bị loại; account có nhiều event chỉ tính một lần. Integration/contract: account key unique, registry có đúng một definition approved, snapshot/watermark hợp lệ, event schema đúng, denominator trưởng thành và numerator là tập con.
11. **Dừng merge và điều tra**: diff numerator/denominator, boundary, duplicate, snapshot, event schema, package/engine; xác định đó là bug hay thay đổi contract. Nếu output đổi ngoài dự kiến, không tự cập nhật expected 66 thành 70; yêu cầu owner review, test mới và version/changelog phù hợp.
12. Dual run giúp chạy v1 và v2 trên cùng dữ liệu để đo chênh lệch, kiểm implementation, cập nhật downstream và giải thích migration. Nó tránh ghép hai nghĩa vào một trend.
13. Người xem có thể hiểu nhầm thay đổi định nghĩa là suy giảm sản phẩm; đường trend không còn so sánh cùng metric. Phải gắn nhãn/version và tách series hoặc tính lại lịch sử theo một định nghĩa nhất quán.
14. Canonicalize bằng cách sort rows/columns, chuẩn hóa kiểu số và null, cố định encoding/precision rồi hash SHA-256. Checksum phát hiện nội dung khác, không chứng minh nội dung đúng.
15. Ghi code/environment release, lockfile hash và kết quả regression so sánh. Nếu output khớp tolerance và contract không đổi, metric version không nhất thiết thay đổi.
16. Tạo code release mới và ghi rõ bug fix; lưu output trước/sau, snapshot, lý do restatement, thông báo downstream và giữ artifact cũ. Nếu contract không đổi, metric version có thể giữ nguyên; nếu ý nghĩa metric thực sự đổi thì tạo major version.
17. Review comment mẫu: “Thay grain từ account sang user làm thay đổi unit of analysis và denominator, nên đây là semantic change. Không thể giữ `2.0.0`; đề xuất tạo metric version major mới, cập nhật contract, kiểm tra identity/eligibility, tính lại baseline, dual run và thông báo dashboard owner.”
18. Không thể tuyên bố tái lập **đầy đủ** vì thiếu snapshot đầu vào gốc. Có thể khôi phục code/contract và tái hiện bằng fixture hoặc dữ liệu thay thế, nhưng phải báo rõ snapshot đã hết retention và kết quả không phải reproduction trên dữ liệu gốc.
19. Dùng idempotency key từ metric ID/version, snapshot ID, canonical parameters hash và code release nếu chính sách cần; retry cùng key phải trả về/reuse artifact đã tạo hoặc ghi trạng thái attempt riêng, không tạo bản kết quả logic trùng. Nếu đầu ra khác, fail và điều tra.
20. Ví dụ: “Một KPI cần gắn với cả mã nguồn, định nghĩa metric và snapshot dữ liệu vì mỗi thành phần có thể thay đổi độc lập. Trong fixture cùng 200 tài khoản, v1 `project_created` cho 42%, còn v2 `project_published` cho 33%, chênh −9 pp do đổi numerator. Đây không phải bằng chứng hiệu quả sản phẩm giảm theo thời gian. Đề xuất lưu hai metric version, chạy dual run trên cùng snapshot, đối soát golden test và ghi manifest gồm commit, environment, parameters và output hash. Dashboard chỉ chuyển sang v2 sau khi metric owner phê duyệt, thông báo effective date và xử lý các báo cáo downstream. Báo cáo lịch sử giữ phiên bản đã dùng, còn thay đổi định nghĩa mới được trình bày thành chuỗi riêng hoặc được tính lại có kiểm soát.”

## 41. Điều kiện nghiệm thu một lần chạy có thể tái lập

Một run được coi là đủ dấu vết khi người khác có thể xác định:

- **What:** metric ID/version và câu hỏi nghiệp vụ.
- **How:** Git commit, code release, SQL/Python transform và môi trường.
- **Which data:** snapshot ID, as-of, watermark, schema và lineage.
- **With what parameters:** cohort, timezone, window, exclusions và seed.
- **What result:** numerator, denominator, output artifact, checksum và test status.
- **Who approved:** metric owner, code reviewer, release approver.
- **When:** thời gian chạy, effective date, thời hạn giữ artifact.
- **What changed:** changelog và so sánh với phiên bản trước.

Nếu thiếu một yếu tố, ghi rõ giới hạn thay vì tuyên bố tái lập hoàn toàn. Ví dụ không có snapshot thì có thể tái hiện **logic**, nhưng không thể bảo đảm tái tạo chính xác **kết quả dữ liệu lịch sử**.

## Ghi nhớ

**Kiểm soát phiên bản mã cùng định nghĩa chỉ số giúp mọi con số có nguồn gốc, ngữ nghĩa và lịch sử thay đổi rõ ràng.** Hãy tách `code_version`, `metric_version`, `data_snapshot_id` và `environment_version`; lưu contract gồm grain, numerator, denominator, eligibility, time window, timezone, maturity và null/dedup rules. Trong fixture cùng 200 tài khoản mới, `activation_7d` v1 dùng `project_created` cho **84/200 = 42%**, còn v2 dùng `project_published` cho **66/200 = 33%**; chênh **−9 pp** là thay đổi định nghĩa, không phải suy giảm theo thời gian. Quản lý code bằng Git, khóa dependency, snapshot dữ liệu, tham số và run manifest; dùng unit/integration/golden tests cùng CI để chặn thay đổi ngoài dự kiến. Khi đổi metric, tạo version phù hợp, dual run, giải thích delta, cập nhật downstream và deprecate có kiểm soát; không ghi đè lịch sử hoặc nối hai version thành một trend. Một lần chạy có thể tái lập cần gắn **commit + metric version + snapshot + parameters + environment + output**, có owner, phê duyệt và retention. Nếu thiếu snapshot gốc, hãy nói rõ giới hạn; không hứa tái lập hoàn toàn chỉ vì code còn tồn tại.


