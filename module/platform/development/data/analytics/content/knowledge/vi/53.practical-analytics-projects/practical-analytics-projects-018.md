# Hoàn thiện hồ sơ phân tích có thể tái lập và kế hoạch theo dõi tác động

Một phân tích chỉ thực sự hữu ích khi người khác có thể kiểm tra cách tạo ra kết quả, chạy lại trên dữ liệu được phép sử dụng và tiếp tục theo dõi sau khi quyết định được triển khai. Notebook có biểu đồ đẹp hoặc báo cáo có nhiều chỉ số chưa đủ để bảo đảm điều đó. Nếu thiếu phiên bản dữ liệu, định nghĩa metric, mã nguồn, môi trường chạy, giả định và người chịu trách nhiệm, kết quả rất khó kiểm chứng hoặc cập nhật.

Bài học này hướng dẫn Data Analyst hoàn thiện một **hồ sơ phân tích có thể tái lập (reproducible analysis dossier)** và lập **kế hoạch theo dõi tác động (impact monitoring plan)**. Hồ sơ phải cho biết câu hỏi kinh doanh, dữ liệu và phiên bản dữ liệu, cách xử lý, phương pháp phân tích, kết quả, giới hạn, quyết định được hỗ trợ và cách tái tạo kết quả. Kế hoạch theo dõi phải nêu outcome, guardrail, chất lượng dữ liệu, cách đánh giá tác động, ngưỡng cảnh báo, cadence, owner và hành động khi có tín hiệu bất thường.

Ví dụ xuyên suốt là một thay đổi trong luồng onboarding nhằm tăng tỷ lệ kích hoạt trong 7 ngày đầu. Tất cả số liệu trong ví dụ là **dữ liệu tổng hợp phục vụ học tập**, không đại diện cho kết quả của một sản phẩm thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định nội dung tối thiểu của hồ sơ phân tích có thể tái lập.
2. Tổ chức mã nguồn, SQL, cấu hình, kiểm thử và đầu ra theo cấu trúc dự án.
3. Ghi lại phiên bản code, dữ liệu, schema, môi trường và tham số.
4. Tạo manifest để truy nguyên nguồn dữ liệu và snapshot.
5. Phân biệt dữ liệu thô, dữ liệu trung gian và dữ liệu đã công bố.
6. Thiết kế pipeline có thể chạy lại, có kiểm tra và xử lý lỗi rõ ràng.
7. Kiểm tra chất lượng dữ liệu, metric và tính nhất quán của kết quả.
8. Quản lý random seed và giới hạn của tính tái lập trên các môi trường khác nhau.
9. Tạo báo cáo có thể tái tạo từ code và dữ liệu đã phê duyệt.
10. Tách kết quả phân tích khỏi khuyến nghị và quyết định kinh doanh.
11. Chọn outcome, guardrail và metric vận hành để theo dõi tác động.
12. Thiết kế thử nghiệm hoặc phương pháp quasi-experimental phù hợp.
13. Phân biệt monitoring chất lượng dữ liệu, monitoring hệ thống và monitoring tác động.
14. Xác định baseline, cửa sổ đo, phân khúc, ngưỡng cảnh báo và owner.
15. Xử lý cảnh báo, điều tra nguyên nhân và cập nhật hồ sơ.
16. Bàn giao dự án để người khác có thể tiếp tục vận hành.

## 2. Tình huống dự án

Nhóm Product đã thay đổi luồng onboarding. Mục tiêu là giúp người dùng mới hoàn thành hành động kích hoạt trong 7 ngày sau khi đăng ký. Ban điều hành muốn biết:

- Thay đổi có làm tăng tỷ lệ kích hoạt không?
- Có làm tăng yêu cầu hỗ trợ hoặc lỗi sản phẩm không?
- Kết quả có còn duy trì sau khi triển khai rộng không?
- Nhóm nào hưởng lợi hoặc gặp vấn đề?
- Nếu dashboard hoặc kết quả cần cập nhật vào tháng sau, ai có thể tái tạo?

Nhóm phân tích cần bàn giao hai sản phẩm liên kết:

1. **Hồ sơ phân tích:** ghi đầy đủ nguồn dữ liệu, snapshot, code, metric, phương pháp, kết quả và giới hạn.
2. **Kế hoạch theo dõi:** mô tả cách theo dõi outcome, guardrail và chất lượng dữ liệu sau quyết định, gồm người nhận cảnh báo và hành động tiếp theo.

## 3. Kết quả tổng hợp dùng trong ví dụ

Giả sử một thử nghiệm ngẫu nhiên phân bổ người dùng mới vào hai nhánh:

| Nhánh | Người dùng được phân bổ | Kích hoạt trong D7 | Tỷ lệ kích hoạt |
| --- | ---: | ---: | ---: |
| Control | 4.000 | 1.600 | 40,0% |
| Treatment | 4.000 | 1.760 | 44,0% |

Chênh lệch tỷ lệ kích hoạt:

\[
\Delta_{\text{activation}}=44\%-40\%=+4{,}0\text{ điểm phần trăm}.
\]

Guardrail yêu cầu hỗ trợ trong D7:

| Nhánh | Người dùng | Có yêu cầu hỗ trợ | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Control | 4.000 | 120 | 3,00% |
| Treatment | 4.000 | 122 | 3,05% |

Chênh lệch guardrail là \(+0,05\) điểm phần trăm. Giả sử biên không kém hơn được định trước là **+1,0 điểm phần trăm**. Với xấp xỉ khoảng tin cậy 95% cho chênh lệch hai tỷ lệ, cận trên của chênh lệch guardrail vào khoảng +0,80 điểm phần trăm, thấp hơn biên +1,0 điểm phần trăm trong fixture này. Đây là minh họa cách đọc guardrail; trong dự án thực cần dùng phương pháp phù hợp với thiết kế, bậc tự do, metric và kế hoạch kiểm định đã đăng ký trước.

Không dùng những con số này để khẳng định thay đổi sẽ có tác động tương tự ở mọi thời điểm hoặc mọi phân khúc. Phần theo dõi sau triển khai vẫn cần thiết để kiểm tra tính bền vững, chất lượng dữ liệu và các tác động dài hạn.

## 4. Hồ sơ phân tích có thể tái lập là gì?

Một hồ sơ có thể tái lập giúp người đọc trả lời được:

- **Tại sao:** câu hỏi kinh doanh và quyết định nào cần hỗ trợ?
- **Cái gì:** population, đơn vị phân tích, metric và outcome là gì?
- **Từ đâu:** dữ liệu đến từ nguồn nào, snapshot nào, thời điểm nào?
- **Bằng cách nào:** SQL, code, cấu hình, giả định và phương pháp nào đã được dùng?
- **Kết quả nào:** con số, khoảng bất định, biểu đồ và kiểm tra nào được tạo ra?
- **Giới hạn gì:** dữ liệu thiếu, sai số đo, selection, confounding hoặc giả định nào còn tồn tại?
- **Lặp lại ra sao:** cần phiên bản code, dữ liệu, môi trường và lệnh chạy nào?
- **Tiếp theo:** ai theo dõi, metric nào được cập nhật và khi nào cần đánh giá lại?

Hồ sơ không chỉ là một báo cáo cuối. Nó là tập hợp bằng chứng và chỉ dẫn để một analyst khác có thể tái tạo các kết quả quan trọng mà không phải đoán những bước đã làm.

## 5. Cấu trúc thư mục dự án

Một cấu trúc đơn giản có thể dùng:

~~~text
onboarding-impact/
├── README.md
├── pyproject.toml
├── uv.lock
├── config/
│   ├── analysis.yml
│   └── metric_definitions.yml
├── manifests/
│   └── data_manifest.yml
├── sql/
│   ├── eligible_population.sql
│   └── user_outcomes.sql
├── src/
│   ├── extract.py
│   ├── validate.py
│   ├── metrics.py
│   ├── estimate.py
│   └── report.py
├── tests/
│   ├── test_metrics.py
│   └── test_data_contract.py
├── notebooks/
│   └── exploration.ipynb
├── reports/
│   ├── analysis.md
│   └── figures/
├── artifacts/
│   └── summary.json
└── monitoring/
    ├── metric_spec.yml
    ├── alert_rules.yml
    └── runbook.md
~~~

Ý nghĩa:

- README giải thích mục tiêu, điều kiện chạy, lệnh chạy và đầu ra.
- pyproject.toml khai báo metadata và dependency trực tiếp; uv.lock khóa phiên bản đã giải quyết.
- config/ chứa tham số và định nghĩa metric tách khỏi logic.
- manifests/ lưu nguồn, snapshot, schema, thời điểm và fingerprint dữ liệu.
- sql/ chứa truy vấn có version control.
- src/ chứa logic ổn định, có thể gọi từ CLI hoặc pipeline.
- tests/ kiểm tra metric, schema, dữ liệu và các bất biến quan trọng.
- notebooks/ phục vụ khám phá; logic dùng lại nên được chuyển vào src/.
- reports/ chứa báo cáo và hình đã sinh.
- artifacts/ chứa bảng tổng hợp có thể tái tạo, không chứa dữ liệu nhạy cảm không cần thiết.
- monitoring/ mô tả metric, cảnh báo và runbook sau triển khai.

Không nhất thiết phải có mọi thư mục trong dự án nhỏ. Điều quan trọng là người nhận biết file nào là nguồn chính, file nào sinh tự động và lệnh nào tái tạo được đầu ra.

## 6. README: hướng dẫn một người khác chạy lại

README nên trả lời các câu hỏi thực tế:

1. Dự án trả lời câu hỏi nào và ai là owner?
2. Dữ liệu nào được yêu cầu, người dùng cần quyền gì?
3. Phiên bản Python/R và hệ quản trị dữ liệu nào được hỗ trợ?
4. Cách tạo môi trường và cài dependency?
5. Cấu hình nào phải cung cấp?
6. Lệnh chạy pipeline từ đầu đến cuối?
7. Đầu ra được tạo ở đâu và có ý nghĩa gì?
8. Test nào cần chạy trước khi phát hành?
9. Các giả định và giới hạn quan trọng?
10. Liên hệ ai khi nguồn dữ liệu hoặc metric thay đổi?

Ví dụ lệnh chạy:

~~~bash
uv sync --frozen
python -m src.extract --config config/analysis.yml
python -m src.validate --manifest manifests/data_manifest.yml
python -m src.estimate --config config/analysis.yml
python -m src.report --output reports/analysis.md
pytest -q
~~~

Đây là ví dụ về giao diện lệnh; tên module phải khớp với mã nguồn thực tế của dự án. Nếu chạy từ một notebook, README vẫn cần chỉ rõ thứ tự cell và cách khởi tạo môi trường.

## 7. Phiên bản code và quản lý thay đổi

Sử dụng Git để lưu lịch sử code và review thay đổi. Mỗi kết quả phát hành nên tham chiếu:

- Git commit hash hoặc tag.
- Branch và trạng thái working tree nếu cần kiểm toán.
- Pull request/review liên quan.
- Phiên bản truy vấn SQL.
- Phiên bản cấu hình.
- Phiên bản package/runtime.

Không chỉ ghi “chạy bản mới nhất”. “Mới nhất” thay đổi theo thời gian và không xác định được logic đã tạo ra một con số cũ.

Khi sửa định nghĩa activation, ví dụ chuyển từ “hoàn tất bước A” sang “hoàn tất A và B”, cần tăng phiên bản metric và ghi thời điểm hiệu lực. Không ghi đè định nghĩa cũ trong báo cáo đã phát hành; nếu cần so sánh lịch sử, phải tính lại theo một định nghĩa nhất quán hoặc công bố rõ điểm gãy chuỗi.

## 8. Phiên bản môi trường và dependency

Kết quả có thể thay đổi khi thư viện hoặc runtime thay đổi. Hồ sơ nên lưu:

- Phiên bản Python hoặc R.
- Phiên bản package trực tiếp và dependency đã khóa.
- Hệ điều hành/architecture khi có ảnh hưởng.
- Phiên bản database engine/driver.
- Locale, timezone và encoding.
- Các biến môi trường ảnh hưởng đến hành vi.
- Cách tạo môi trường và cài package.

File lock giúp tái tạo dependency đã giải quyết, nhưng không bảo đảm mọi thứ trên máy đều giống nhau. Driver, database collation, BLAS, hệ thống file, timezone và nguồn dữ liệu cũng có thể ảnh hưởng kết quả.

Không đưa secret, token, password hoặc connection string vào Git, notebook, log hay report. Dùng secret manager hoặc biến môi trường được cấp qua cơ chế an toàn.

## 9. Phiên bản dữ liệu và data manifest

Code giống nhau nhưng dữ liệu thay đổi thì kết quả có thể khác. Mỗi lần chạy cần lưu:

- Tên hệ thống/bảng nguồn và owner.
- Snapshot ID, partition hoặc watermark.
- Thời điểm trích xuất và as_of cutoff.
- SQL hash hoặc phiên bản truy vấn.
- Schema/version và danh sách cột.
- Số dòng, số khóa duy nhất và khoảng thời gian dữ liệu.
- Quy tắc loại trừ, deduplicate và xử lý late-arriving events.
- Checksum/fingerprint nếu được phép.
- Vị trí lưu dữ liệu và phân loại quyền truy cập.

Ví dụ manifest:

~~~yaml
analysis_id: onboarding-impact-2026-07
created_at_utc: "2026-07-15T03:00:00Z"
as_of_date: "2026-07-14"
timezone: "Asia/Ho_Chi_Minh"
git_commit: "a1b2c3d4"
python_version: "3.12.4"
metric_version: "activation-d7-v2"
sources:
  - name: analytics.user_assignment
    snapshot_id: "assignment-20260714"
    schema_version: "3"
    row_count: 8000
    query_file: "sql/eligible_population.sql"
    query_sha256: "REPLACE_WITH_ACTUAL_HASH"
  - name: analytics.user_events
    snapshot_id: "events-20260714"
    schema_version: "5"
    row_count: 152340
    query_file: "sql/user_outcomes.sql"
    query_sha256: "REPLACE_WITH_ACTUAL_HASH"
outputs:
  - "artifacts/summary.json"
  - "reports/analysis.md"
~~~

Các giá trị trên là ví dụ. Không điền hash giả vào manifest sản xuất; hãy tính từ nội dung file hoặc snapshot thật. Manifest cũng không nên chứa thông tin định danh cá nhân hoặc đường dẫn mà người không có quyền có thể truy cập.

## 10. Snapshot, cutoff và dữ liệu đến muộn

Một báo cáo activation D7 cần xác định:

- Ngày đăng ký được dùng làm mốc cohort.
- Cửa sổ outcome bắt đầu/kết thúc.
- Múi giờ để quy đổi ngày.
- Thời gian chờ event đến muộn.
- Ngày chốt dữ liệu (data freeze).

Ví dụ: người dùng đăng ký lúc 23:50 giờ địa phương. Nếu pipeline dùng UTC và cắt ngày theo UTC, cohort có thể chuyển sang ngày khác. Cần định nghĩa một timezone chuẩn cho metric hoặc lưu timestamp UTC và chuyển đổi theo quy tắc nhất quán.

Nếu activation được ghi nhận trong vòng 7×24 giờ sau signup, dùng khoảng thời gian nửa mở:

\[
[t_{\text{signup}},\ t_{\text{signup}}+7\text{ ngày}).
\]

Không dùng dấu bằng ở cả hai đầu vì event đúng tại ranh giới có thể bị tính hai lần ở hai cửa sổ. Nếu dữ liệu có late-arriving events, đặt maturation lag và chạy lại theo snapshot mới có version; không âm thầm sửa kết quả đã phát hành.

## 11. Định nghĩa metric trong file riêng

Metric definition cần có tên, mục đích, grain, tử số, mẫu số, population, cửa sổ, loại event, exclusions, timezone, owner và version.

Ví dụ:

~~~yaml
metric_id: activation_d7
version: 2
description: "Tỷ lệ người dùng mới hoàn thành hành động kích hoạt trong 7 ngày"
unit: "user"
population:
  event: "signup_completed"
  eligibility_window: "2026-07-01/2026-07-31"
numerator:
  event: "activation_completed"
  window: "[signup_at, signup_at + 7 days)"
denominator:
  distinct_key: "user_id"
  rule: "eligible_new_users_with_full_followup"
timezone: "Asia/Ho_Chi_Minh"
exclusions:
  - "internal_test_accounts"
  - "known_bot_accounts"
owner: "Product Analytics"
effective_from: "2026-07-01"
~~~

Nếu người dùng chưa đủ 7 ngày theo dõi tại thời điểm chốt dữ liệu, không mặc định họ chưa kích hoạt. Loại họ khỏi cohort đã trưởng thành hoặc dùng phương pháp xử lý censoring phù hợp. Định nghĩa mẫu số ảnh hưởng trực tiếp đến tỷ lệ.

## 12. Tách notebook khám phá khỏi pipeline phát hành

Notebook rất hữu ích để:

- Kiểm tra phân phối và dữ liệu thiếu.
- Thử biểu đồ, giả thuyết và cách phân nhóm.
- Ghi lại câu hỏi phát sinh.
- Trình bày phân tích cho nhóm chuyên môn.

Nhưng notebook thường chứa state ngầm: cell chạy không theo thứ tự, biến cũ còn trong kernel, file cục bộ, output cũ hoặc dependency không được khai báo. Vì vậy:

1. Dùng notebook để khám phá.
2. Chuyển logic ổn định vào hàm/module có đầu vào và đầu ra rõ.
3. Đặt tham số trong config.
4. Viết test cho các phép tính quan trọng.
5. Giữ notebook như tài liệu minh họa hoặc báo cáo có thể chạy lại.
6. Kiểm tra từ kernel mới, theo thứ tự từ đầu đến cuối.

Không phát hành kết quả dựa trên notebook mà chỉ một người có thể chạy vì phụ thuộc biến hoặc file riêng trên máy họ.

## 13. Pipeline phân tích và thứ tự phụ thuộc

Một pipeline điển hình:

~~~mermaid
flowchart TD
    A["Chốt câu hỏi và metric"] --> B["Trích xuất snapshot"]
    B --> C["Kiểm tra schema và chất lượng"]
    C --> D["Tạo cohort và outcome"]
    D --> E["Tính estimate và khoảng bất định"]
    E --> F["Kiểm tra giả định và độ nhạy"]
    F --> G["Sinh bảng, biểu đồ, báo cáo"]
    G --> H["Lưu manifest và artifact"]
    H --> I["Review và phê duyệt"]
    I --> J["Bàn giao monitoring"]
~~~

Mỗi bước nên có đầu vào được version hóa, đầu ra xác định, quy tắc lỗi, log an toàn, kiểm tra số dòng/khóa/invariant và khả năng chạy lại. Pipeline nên idempotent: chạy lại cùng input/config/version không tạo thêm giao dịch hoặc thay đổi ngoài dự kiến. Với output phát hành, ghi vào thư mục tạm rồi publish nguyên tử sau khi validation pass.

## 14. Kiểm tra dữ liệu trước khi ước lượng

| Nhóm kiểm tra | Ví dụ | Hành động khi lỗi |
| --- | --- | --- |
| Schema | Cột bắt buộc tồn tại, kiểu dữ liệu đúng | Dừng pipeline nếu thiếu cột cốt lõi. |
| Uniqueness | Một assignment/user trong experiment | Điều tra duplicate hoặc quy tắc chọn bản ghi. |
| Referential integrity | Event gắn được user hợp lệ | Kiểm tra orphan event và nguồn đồng bộ. |
| Completeness | Assignment coverage, event freshness | QUALITY HOLD nếu thiếu feed hoặc chưa đủ thời gian. |
| Validity | Timestamp hợp lệ, event nằm trong cửa sổ | Kiểm tra timezone, event producer và late arrival. |
| Reconciliation | Tổng assignment bằng tổng hai nhánh | Dừng nếu chênh lệch không giải thích được. |
| Distribution | SRM, missingness, metric bất thường | Điều tra trước khi diễn giải hiệu quả. |

Không dùng fillna(0) cho mọi cột để làm pipeline chạy qua. NULL có thể có nghĩa là chưa quan sát, chưa đến hạn, không áp dụng hoặc lỗi thu thập; mỗi trường cần quy tắc riêng.

## 15. Test cho metric và logic phân tích

Test nên bao phủ các trường hợp có ý nghĩa:

- Người dùng kích hoạt đúng trong cửa sổ được tính.
- Người dùng kích hoạt sau cửa sổ không được tính.
- Người dùng chưa đủ thời gian theo dõi không bị gán là không kích hoạt.
- Một user có nhiều event activation vẫn chỉ được tính một lần.
- Internal/test account được loại theo đúng quy tắc.
- Event trùng do retry không làm tăng numerator.
- Mẫu số không vượt số user đủ điều kiện.
- Tỷ lệ nằm trong [0, 1].
- Tổng hai nhánh bằng số user đã phân bổ.
- Thay đổi metric version tạo output version mới.

Ví dụ Python:

~~~python
def activation_rate(eligible_user_ids, activated_user_ids):
    eligible = set(eligible_user_ids)
    activated = set(activated_user_ids) & eligible
    if not eligible:
        raise ValueError("Cohort đủ điều kiện rỗng")
    return len(activated) / len(eligible)


def test_activation_rate_counts_unique_eligible_users():
    eligible = ["u1", "u2", "u3"]
    activated = ["u1", "u1", "u3", "outside"]
    assert activation_rate(eligible, activated) == 2 / 3


def test_empty_population_fails_closed():
    try:
        activation_rate([], [])
    except ValueError:
        pass
    else:
        raise AssertionError("Population rỗng phải báo lỗi")
~~~

Đây là ví dụ unit test tối giản. Trong dự án thật, nên dùng framework test, fixture dữ liệu giả, kiểm tra SQL và kiểm thử tích hợp với schema được kiểm soát.

## 16. Random seed và tính tái lập thống kê

Nếu phân tích có bootstrap, permutation test, mô phỏng hoặc thuật toán ngẫu nhiên, lưu seed, số lần lặp, phương pháp lấy mẫu, phiên bản thư viện, cách xử lý song song và cấu hình thuật toán.

Ví dụ:

~~~python
import numpy as np

rng = np.random.default_rng(seed=20260715)

def bootstrap_index_samples(n_rows, n_resamples, rng):
    for _ in range(n_resamples):
        yield rng.integers(0, n_rows, size=n_rows)

bootstrap_samples = bootstrap_index_samples(
    n_rows=1000,
    n_resamples=5000,
    rng=rng,
)
~~~

Generator tạo lần lượt từng vector chỉ số để tránh giữ toàn bộ 5 triệu chỉ số trong bộ nhớ; vòng bootstrap có thể duyệt qua bootstrap_samples và tính statistic cho từng mẫu. Seed giúp tái tạo chuỗi ngẫu nhiên trong cùng điều kiện thư viện/runtime, nhưng không đảm bảo mọi phép tính bit-for-bit giống nhau trên mọi CPU, BLAS, phiên bản thư viện hoặc xử lý đa luồng. Báo cáo nên phân biệt **tái lập quy trình** và **tái tạo chính xác từng bit**.

## 17. Kiểm tra kết quả thống kê và giả định

Trước khi viết kết luận:

1. Kiểm tra metric được tính đúng grain và đúng population.
2. Xác nhận phân bổ treatment/control và kiểm tra sample ratio mismatch (SRM).
3. Xác định estimand: intention-to-treat hay effect trên người thực sự nhận treatment.
4. Chọn phương pháp ước lượng và khoảng tin cậy trước khi xem kết quả.
5. Kiểm tra missingness, censoring, outlier và data leakage.
6. Báo cáo effect size cùng khoảng bất định, không chỉ p-value.
7. Kiểm tra nhiều metric/segment và nguy cơ multiple comparisons.
8. Thực hiện sensitivity analysis đã định trước.
9. Ghi rõ điều gì là kết quả mô tả, điều gì là suy luận nhân quả.

Nếu SRM hoặc data quality fail, không tiếp tục diễn giải p-value như kết quả hợp lệ. Hãy tìm lỗi phân bổ, event logging, lọc population hoặc pipeline trước.

## 18. Ghi lại phương pháp và lựa chọn phân tích

Hồ sơ cần lưu những quyết định có thể làm thay đổi kết quả:

- Vì sao chọn metric này thay vì metric khác?
- Vì sao dùng D7 thay vì D1/D30?
- Quy tắc loại trừ user được xác định trước hay sau khi xem kết quả?
- Có dừng thử nghiệm sớm hoặc xem kết quả nhiều lần không?
- Có thay đổi cách xử lý missing/outlier không?
- Có phân tích subgroup sau khi xem dữ liệu không?
- Có thay đổi estimator, CI hoặc kiểm định giữa chừng không?

Nếu quyết định được đưa ra sau khi xem dữ liệu, ghi rõ là exploratory. Không trình bày phân tích hậu nghiệm như giả thuyết đã đăng ký trước.

## 19. Tạo báo cáo và lưu artifact

Một báo cáo phân tích nên có:

1. Executive summary và quyết định cần hỗ trợ.
2. Câu hỏi, estimand và population.
3. Thiết kế thử nghiệm hoặc phương pháp phân tích.
4. Định nghĩa metric và cửa sổ theo dõi.
5. Nguồn, snapshot, thời điểm và data quality.
6. Kết quả chính: estimate, effect size, CI.
7. Guardrail và phân tích theo nhóm.
8. Kiểm tra giả định, độ nhạy và giới hạn.
9. Khuyến nghị, owner và điều kiện đánh giá lại.
10. Phụ lục: query, commit, environment, manifest và lệnh chạy.

Artifact có thể là Markdown/PDF, bảng tổng hợp, biểu đồ và file JSON chứa kết quả máy đọc được. Không chỉ lưu ảnh chart; cần lưu bảng dữ liệu đã tổng hợp và code tạo chart để có thể kiểm tra.

## 20. Phân biệt ba lớp monitoring

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Data quality monitoring** | Dữ liệu có đến đủ, đúng schema và đúng định nghĩa không? | Event freshness, duplicate, missingness, assignment coverage. |
| **System/operational monitoring** | Tính năng và pipeline có hoạt động ổn định không? | Error rate, latency, crash, job failure. |
| **Impact monitoring** | Kết quả kinh doanh và tác động tới người dùng có đạt mục tiêu, có guardrail nào xấu đi không? | Activation D7, support request, refund, retention. |

Một dashboard activation giảm có thể do trải nghiệm thực sự xấu đi, nhưng cũng có thể do event tracking hỏng. Nếu không tách ba lớp, nhóm có thể phản ứng sai: rollback sản phẩm khi vấn đề là logging, hoặc bỏ qua tác động xấu vì dashboard bị stale.

## 21. Chọn outcome, guardrail và metric vận hành

| Loại metric | Metric | Vai trò |
| --- | --- | --- |
| **Primary outcome** | Activation D7 | Đánh giá mục tiêu chính của thay đổi. |
| **Guardrail** | Support request/user trong D7 | Kiểm tra trải nghiệm hỗ trợ có xấu đi không. |
| **Guardrail** | Crash/error rate trong onboarding | Phát hiện tác động kỹ thuật. |
| **Guardrail** | Refund hoặc cancellation trong cửa sổ phù hợp | Kiểm tra chất lượng chuyển đổi. |
| **Long-term outcome** | Retention D30/D60 | Kiểm tra hiệu quả có duy trì không. |
| **Data quality** | Assignment coverage, event freshness, duplicate | Xác nhận metric có thể tin cậy. |
| **Operational** | Pipeline success, latency, app error | Đảm bảo hệ thống vận hành. |

Không chọn quá nhiều primary outcome sau khi đã xem kết quả. Nên xác định primary metric và guardrail trước khi thử nghiệm hoặc rollout, cùng với hướng tác động và ngưỡng có ý nghĩa kinh doanh.

## 22. Kế hoạch đo tác động trước khi triển khai

Ưu tiên thiết kế đánh giá trước khi mở rộng.

**Thử nghiệm ngẫu nhiên (A/B test):**

- Xác định đơn vị phân bổ: user, account, household hoặc workspace.
- Chọn randomization key ổn định.
- Ghi assignment bất biến và timestamp.
- Chọn tỷ lệ phân bổ và tính sample size/power.
- Định nghĩa intention-to-treat population.
- Đặt cửa sổ outcome, guardrail, stopping rule và multiple-testing plan.
- Giữ assignment xuyên suốt để tránh contamination.

Nếu không thể randomize, cân nhắc phương pháp quasi-experimental:

- Difference-in-differences nếu có nhóm so sánh và xu hướng song song hợp lý.
- Interrupted time series nếu có đủ điểm trước/sau và kiểm soát mùa vụ.
- Matching/weighting nếu có overlap và các confounder quan sát được.

So sánh trước/sau đơn giản chỉ cho biết metric thay đổi theo thời gian. Nó không tự tách được tác động của sản phẩm khỏi mùa vụ, marketing, giá, đối thủ hoặc thay đổi cơ cấu người dùng.

## 23. Tính cỡ mẫu và kiểm soát chất lượng thử nghiệm

Trước thử nghiệm, cần xác định baseline rate, minimum detectable effect (MDE) có ý nghĩa kinh doanh, mức alpha và power, tỷ lệ phân bổ, tỷ lệ user không đủ follow-up/mất dữ liệu, unit of randomization và khả năng phụ thuộc giữa các đơn vị.

Sau khi chạy:

- Kiểm tra SRM so với tỷ lệ phân bổ dự kiến.
- Kiểm tra assignment duplication hoặc user đổi nhánh.
- So sánh coverage và event latency giữa các nhánh.
- Kiểm tra sample maturity.
- Kiểm tra metric có bị ảnh hưởng bởi exposure logging không.

Không tăng thời gian thử nghiệm tùy ý chỉ vì p-value chưa đạt ngưỡng. Nếu có sequential testing, cần thiết kế alpha-spending hoặc phương pháp phù hợp từ trước.

## 24. Đọc kết quả thử nghiệm trong ví dụ

Primary outcome:

\[
\hat p_C=1600/4000=40\%,\qquad
\hat p_T=1760/4000=44\%.
\]

Chênh lệch:

\[
\hat\Delta=0{,}44-0{,}40=0{,}04.
\]

Sai số chuẩn xấp xỉ không gộp cho chênh lệch hai tỷ lệ:

\[
SE(\hat\Delta)=
\sqrt{\frac{\hat p_C(1-\hat p_C)}{n_C}
+\frac{\hat p_T(1-\hat p_T)}{n_T}}
\approx0{,}0110.
\]

Khoảng tin cậy 95% xấp xỉ:

\[
0{,}04\pm1{,}96(0{,}0110)
\approx[0{,}0184;\ 0{,}0616].
\]

Trong fixture, ước lượng activation tăng khoảng **4,0 điểm phần trăm**, CI 95% khoảng **1,84 đến 6,16 điểm phần trăm**. Đây là kết quả giả định của thử nghiệm đã phân bổ ngẫu nhiên và dữ liệu hợp lệ; kết luận chỉ áp dụng cho population và cửa sổ được định nghĩa.

Với guardrail support request, chênh lệch ước lượng là \(3,05\%-3,00\%=0,05\) điểm phần trăm. Cần đọc CI và biên không kém hơn đã định trước; không kết luận “không có tác động” chỉ vì kiểm định không có ý nghĩa thống kê.

Trong fixture, sai số chuẩn xấp xỉ của chênh lệch support là:

\[
SE=\sqrt{\frac{0{,}03(1-0{,}03)}{4000}
+\frac{0{,}0305(1-0{,}0305)}{4000}}
\approx0{,}00383.
\]

Khoảng tin cậy 95% hai phía xấp xỉ là \([-0,70;\ +0,80]\) điểm phần trăm. Cận trên +0,80 thấp hơn biên không kém hơn +1,0 điểm phần trăm đã đặt trước. Trong kiểm định non-inferiority một phía với alpha 2,5%, cận trên một phía tương ứng với cận trên của CI hai phía 95%; cách kết luận này chỉ hợp lệ nếu biên, metric, population, phương pháp và kế hoạch kiểm định đã được định trước.

## 25. Từ kết quả thử nghiệm sang kế hoạch rollout

Một quyết định có thể có ba trạng thái:

- **Proceed:** primary outcome đạt tiêu chí, guardrail đạt, data quality pass.
- **Hold/investigate:** kết quả chưa đủ chính xác, guardrail chưa kết luận được, hoặc dữ liệu chưa đáng tin.
- **Stop/rollback:** có bằng chứng đáng tin về tác động vượt ngưỡng rủi ro hoặc lỗi vận hành nghiêm trọng.

Không chỉ dựa vào p-value. Cần xem effect size, CI, chi phí triển khai, lợi ích kỳ vọng, phân khúc bị ảnh hưởng và khả năng đảo ngược. Nếu mở rộng từng phần, ghi rõ tỷ lệ rollout, thời điểm và nhóm còn lại làm holdout nếu có.

## 26. Theo dõi tác động sau rollout

Kế hoạch theo dõi nên có:

| Thành phần | Nội dung cần ghi |
| --- | --- |
| Metric ID/version | Định nghĩa và phiên bản metric. |
| Baseline | Giai đoạn tham chiếu, population và giá trị. |
| Target/threshold | Mức mục tiêu hoặc biên guardrail. |
| Cadence | Hàng ngày, hàng tuần hoặc theo cohort maturity. |
| Segmentation | Kênh, platform, phiên bản app, vùng hoặc nhóm user phù hợp. |
| Owner | Người chịu trách nhiệm đọc và xử lý cảnh báo. |
| Data source | Bảng, snapshot, freshness SLA và query version. |
| Action | Điều tra, hold rollout, rollback hoặc cập nhật kế hoạch. |
| Review date | Ngày đánh giá lại và hết hạn ngưỡng tạm thời. |

Ví dụ: activation D7 cập nhật hàng tuần sau khi cohort đủ 7 ngày và qua maturation lag 48 giờ. Không tính người chưa đủ cửa sổ theo dõi như thất bại. Guardrail lỗi onboarding theo dõi hàng ngày vì có thể phát hiện sự cố nhanh hơn.

## 27. Thiết kế bảng theo dõi

| Metric | Baseline/đối chứng | Mục tiêu/guardrail minh họa | Cadence | Owner |
| --- | --- | --- | --- | --- |
| Activation D7 | Control 40% trong thử nghiệm | Duy trì uplift có ý nghĩa; theo dõi CI theo cohort | Hàng tuần, cohort mature | Product Analytics |
| Support request D7 | Control 3,00% | Không tăng quá biên +1,0 điểm % so với control/holdout | Hàng tuần | Customer Support + Analytics |
| Onboarding crash/error | Baseline 0,8% giả định | Không vượt 1,0% hoặc ngưỡng SLO đã duyệt | Hàng ngày | Engineering |
| Refund/cancellation D30 | Baseline theo cohort trước rollout | Không tăng quá ngưỡng rủi ro được duyệt | Hàng tuần khi cohort mature | Operations |
| Event freshness | SLA 2 giờ giả định | Không quá 2 giờ | Mỗi pipeline run | Data Engineering |
| Assignment coverage | 100% user đủ điều kiện có assignment | Không dưới 99,5% | Mỗi pipeline run | Experiment Owner |

Các ngưỡng trong bảng chỉ là ví dụ minh họa. Trong dự án thực, owner phải phê duyệt ngưỡng dựa trên baseline, mức rủi ro, chi phí false alarm và yêu cầu vận hành. Không tự động dùng ngưỡng minh họa làm SLA sản xuất.

## 28. Phân biệt cảnh báo thống kê và ngưỡng vận hành

Một metric có thể dao động ngẫu nhiên. Cảnh báo có thể dựa trên:

- Ngưỡng tuyệt đối theo SLO/guardrail.
- So sánh với control hoặc holdout.
- Khoảng dự báo hoặc control chart.
- Thay đổi phân phối/missingness.
- Tín hiệu liên tiếp qua nhiều kỳ để giảm false alarm.

Không phát cảnh báo chỉ vì một ngày có tỷ lệ thấp hơn baseline nếu số lượng quan sát nhỏ và metric chưa trưởng thành. Ngược lại, sự cố nghiêm trọng như crash tăng mạnh hoặc event mất hoàn toàn có thể cần cảnh báo ngay dù chưa đủ mẫu cho kiểm định thống kê.

Thiết kế cảnh báo cần nêu severity, thời gian duy trì, người nhận, bước xác minh và hành động. Với guardrail đã đăng ký trước, không thay ngưỡng sau khi thấy kết quả để làm cảnh báo biến mất.

## 29. Theo dõi phân khúc và tránh Simpson's paradox

Kết quả tổng thể có thể cải thiện trong khi một phân khúc giảm. Ví dụ, tỷ lệ người dùng mobile tăng nhanh có thể làm tỷ lệ chung tăng dù desktop giảm. Vì vậy:

- Chọn trước các phân khúc có lý do sản phẩm/vận hành.
- Báo cả cỡ mẫu và khoảng bất định.
- Kiểm tra thay đổi cơ cấu population.
- Không tạo hàng trăm subgroup sau khi xem dữ liệu rồi chọn vài nhóm có kết quả nổi bật.
- Điều chỉnh multiple comparisons hoặc ghi rõ exploratory.
- Bảo vệ nhóm nhỏ và không công bố dữ liệu có thể nhận diện.

Nếu có interaction giữa treatment và subgroup, kiểm định interaction trực tiếp thay vì kết luận chỉ vì một nhóm có p-value nhỏ còn nhóm khác không.

## 30. Theo dõi tính bền vững và holdout dài hạn

Sau rollout, một số chỉ số cần thời gian mới trưởng thành:

- D7 activation có thể có sớm nhưng không nói đủ về retention.
- D30/D60 retention cần cohort đủ tuổi.
- Refund, chargeback và support escalation có thể xuất hiện muộn.
- Chi phí hỗ trợ hoặc vận hành có thể tích lũy theo thời gian.

Nếu phù hợp, giữ một holdout nhỏ trong thời gian được phê duyệt để so sánh dài hạn. Cần cân nhắc fairness, trải nghiệm, chi phí cơ hội và khả năng contamination. Nếu không có holdout, dùng chuỗi thời gian và nhóm so sánh phù hợp, nhưng nêu giới hạn nhân quả.

## 31. Runbook xử lý cảnh báo

Khi cảnh báo xuất hiện:

1. **Xác nhận tín hiệu:** kiểm tra pipeline freshness, snapshot, schema và dashboard cache.
2. **Kiểm tra population:** sample size, cohort maturity, assignment và phân khúc.
3. **Tái tạo:** chạy lại query/code theo manifest và commit đã phát hành.
4. **Khoanh vùng:** xác định metric, platform, phiên bản app, cohort và thời điểm.
5. **Đánh giá mức độ:** so với guardrail, SLO và ngưỡng rủi ro đã duyệt.
6. **Hành động:** hold rollout, rollback, sửa tracking hoặc mở điều tra tùy loại sự cố.
7. **Ghi nhận:** lưu incident ID, người xử lý, dữ liệu bằng chứng và quyết định.
8. **Đóng cảnh báo:** chỉ đóng khi nguyên nhân, khắc phục và điều kiện phục hồi được xác nhận.

Không sửa trực tiếp dữ liệu nguồn để dashboard trở lại bình thường. Mọi backfill hoặc correction cần có audit trail, snapshot mới và thông báo tác động tới các báo cáo đã phát hành.

## 32. Data drift, metric drift và thay đổi định nghĩa

Theo dõi:

- Phân phối feature đầu vào hoặc biến phân khúc.
- Tỷ lệ event và missingness.
- Phân phối outcome và guardrail.
- Thay đổi schema, taxonomy hoặc event producer.
- Thay đổi định nghĩa metric và version.
- Thay đổi population/eligibility.

Drift không tự động chứng minh sản phẩm xấu đi. Ví dụ, tỷ lệ activation thay đổi có thể do mùa vụ hoặc cohort mix; nhưng event activation mất đột ngột ở một phiên bản app có thể là lỗi tracking. Cần xác định loại drift và dữ liệu nào có thể giải thích.

Khi metric definition thay đổi, phát hành version mới, lưu effective date và quyết định có tính lại lịch sử hay không. Không nối hai chuỗi khác định nghĩa mà không đánh dấu điểm gãy.

## 33. Bảo mật, quyền riêng tư và lưu trữ artifact

Hồ sơ phân tích phải tuân thủ quyền truy cập và vòng đời dữ liệu:

- Chỉ lưu trường cần thiết cho mục đích.
- Dùng dữ liệu tổng hợp hoặc giả lập trong ví dụ và test.
- Không commit raw PII, secret hoặc credential.
- Giới hạn quyền đọc snapshot và artifact.
- Kiểm tra notebook output, log, error trace và metadata trước khi chia sẻ.
- Ghi retention và người chịu trách nhiệm xóa/thu hồi.
- Không đưa dữ liệu khách hàng vào công cụ AI bên ngoài nếu chưa được phê duyệt.

Hash hoặc pseudonymized ID vẫn có thể liên kết ngược trong một số bối cảnh; không tự gọi dữ liệu là anonymous nếu chưa đánh giá rủi ro tái nhận diện.

## 34. Bàn giao dự án và trách nhiệm vận hành

| Artifact | Nội dung | Owner tiếp nhận |
| --- | --- | --- |
| README | Mục tiêu, lệnh chạy, dependency, đầu ra | Analyst/Analytics Lead |
| Data manifest | Snapshot, schema, query hash, cutoff | Data Owner |
| Metric spec | Định nghĩa, version, owner, exclusions | Product Analytics |
| Source code/SQL | Pipeline, query, tests, commit | Analytics Engineer |
| Analysis report | Estimate, CI, giả định, giới hạn | Product/Business Owner |
| Monitoring spec | Outcome, guardrail, threshold, cadence | Product + Analytics |
| Runbook | Alert, escalation, rollback, incident | Engineering/Ops |
| Review record | Người duyệt, quyết định và ngày xem lại | Project Owner |

Người nhận phải biết cách chạy lại, cách xác minh kết quả, nơi xem log và ai quyết định khi có cảnh báo. Một buổi walkthrough ngắn nên chạy từ snapshot đến report và diễn tập một tình huống cảnh báo.

## 35. Ví dụ cấu hình monitoring

~~~yaml
plan_id: onboarding-impact-followup-v1
metric_version: activation-d7-v2
population: eligible_new_users
cadence:
  primary_outcome: weekly_after_cohort_matures
  operational_guardrails: daily
  data_quality: every_pipeline_run
metrics:
  - id: activation_d7
    role: primary_outcome
    direction: higher_is_better
    owner: product_analytics
  - id: support_request_d7
    role: guardrail
    direction: lower_is_better
    non_inferiority_margin_pp: 1.0
  - id: onboarding_error_rate
    role: operational_guardrail
    max_rate: 0.010
  - id: event_freshness_hours
    role: data_quality
    max_value: 2
actions:
  data_quality_failure: hold_interpretation
  guardrail_breach: notify_owner_and_review_rollout
  severe_operational_incident: follow_incident_runbook
review:
  owner: product_owner
  next_review: "2026-08-15"
~~~

Đây là cấu hình minh họa. Trong thực tế, cần bổ sung định nghĩa chính xác, nguồn, query, threshold logic, severity, escalation contact và quy trình phê duyệt. Không dùng YAML ví dụ này như cấu hình sẵn sàng triển khai.

## 36. Kết luận dự án và quyết định được hỗ trợ

Với fixture, thử nghiệm cho thấy activation D7 ở treatment cao hơn control khoảng 4 điểm phần trăm, CI 95% xấp xỉ 1,84–6,16 điểm phần trăm. Guardrail support request tăng 0,05 điểm phần trăm; theo biên không kém hơn minh họa +1,0 điểm phần trăm, cận trên CI xấp xỉ +0,80 điểm phần trăm nằm trong biên. Nếu các kiểm tra data quality, SRM, phân bổ và phân tích đã được duyệt đều đạt, kết quả có thể hỗ trợ quyết định rollout theo giai đoạn.

Quyết định không kết thúc ở rollout. Nhóm phải tiếp tục theo dõi activation D7 theo cohort mature, support request, crash/error, refund/cancellation và retention dài hạn; đồng thời theo dõi event freshness, assignment coverage và pipeline success. Nếu dữ liệu không đáng tin, chuyển sang QUALITY HOLD; nếu guardrail vượt ngưỡng đã phê duyệt, kích hoạt review/rollback theo runbook.

## 37. Bài tập capstone

Sử dụng fixture thử nghiệm tại mục 3: control có 4.000 user, 1.600 activation D7 và 120 support requests; treatment có 4.000 user, 1.760 activation D7 và 122 support requests. Biên không kém hơn của support request được đặt trước là +1,0 điểm phần trăm. Dự án có Git commit, hai snapshot nguồn, metric version và kế hoạch theo dõi sau rollout.

1. Nêu năm câu hỏi mà hồ sơ phân tích có thể tái lập phải trả lời.
2. Đề xuất cấu trúc thư mục tối thiểu cho dự án này.
3. Nêu ít nhất sáu trường cần có trong data manifest.
4. Vì sao phải ghi snapshot ID và as_of cutoff?
5. Viết ba thành phần cần có trong metric definition cho activation D7.
6. Giải thích vì sao notebook có state ngầm có thể làm kết quả không tái lập.
7. Nêu bốn kiểm tra dữ liệu trước khi ước lượng.
8. Viết một unit test để bảo đảm user có nhiều activation event chỉ được tính một lần.
9. Seed giúp tái lập điều gì và không bảo đảm điều gì?
10. Tính chênh lệch activation D7 giữa treatment và control.
11. Tính sai số chuẩn và CI 95% xấp xỉ cho chênh lệch activation.
12. Tính chênh lệch support request và giải thích biên không kém hơn +1 điểm phần trăm.
13. Nêu ba lý do không nên rollout chỉ dựa trên p-value của primary outcome.
14. Phân biệt data quality monitoring, system monitoring và impact monitoring bằng ví dụ.
15. Đề xuất ba guardrail sau rollout và cadence phù hợp.
16. Nêu cách xử lý nếu event freshness vượt SLA nhưng activation dashboard vẫn hiển thị bình thường.
17. Vì sao so sánh trước/sau rollout đơn giản không chứng minh tác động nhân quả?
18. Nêu nội dung tối thiểu của runbook khi guardrail bị vi phạm.
19. Đề xuất cách theo dõi tác động dài hạn nếu có holdout nhỏ.
20. Viết đoạn bàn giao ngắn cho Product Owner, gồm kết quả, giới hạn, metric theo dõi và owner.

### Tự đối chiếu

1. Hồ sơ cần trả lời mục tiêu/estimand; dữ liệu và snapshot; code/môi trường/config; phương pháp/giả định; kết quả/giới hạn và cách chạy lại.
2. Ví dụ: README, config, manifests, SQL, src, tests, notebooks, reports, artifacts và monitoring.
3. Source/table, snapshot ID, schema version, row count, thời điểm extract, as_of cutoff, timezone, Git commit, query hash, metric version và output list.
4. Snapshot và cutoff xác định dữ liệu nào đã tạo kết quả; nếu nguồn thay đổi hoặc event đến muộn, người chạy lại biết vì sao con số khác và có thể tái tạo phiên bản cũ.
5. Ví dụ: population/eligibility, numerator event và cửa sổ D7, denominator distinct user đủ follow-up, timezone, exclusions, owner và version.
6. Cell chạy sai thứ tự, biến từ kernel cũ, file cục bộ hoặc output cũ có thể khiến người khác chạy lại ra kết quả khác. Chuyển logic ổn định vào module và chạy notebook từ kernel mới.
7. Schema, uniqueness, referential integrity, completeness/freshness, validity, reconciliation, SRM hoặc distribution check.
8. Tạo eligible IDs và activation IDs có bản ghi trùng; assert hàm đếm số user duy nhất, giao với eligible population và không đếm user ngoài population.
9. Seed tái tạo chuỗi ngẫu nhiên trong điều kiện runtime/thư viện tương thích; không bảo đảm bit-for-bit trên mọi phần cứng, BLAS, phiên bản và xử lý song song.
10. \(1760/4000-1600/4000=0,44-0,40=\boxed{+4,0}\) điểm phần trăm.
11. \(SE=\sqrt{0,4(0,6)/4000+0,44(0,56)/4000}\approx0,0110\). CI 95%: \(0,04\pm1,96(0,0110)\approx\boxed{[1,84;\ 6,16]}\) điểm phần trăm.
12. \(122/4000-120/4000=0,0005\), tức +0,05 điểm phần trăm. Cần so cận trên CI với biên +1,0 điểm phần trăm; trong fixture, cận trên xấp xỉ +0,80 điểm phần trăm nên nằm trong biên đã định trước.
13. Primary outcome có thể không phản ánh guardrail; dữ liệu có thể lỗi/SRM; effect size có thể nhỏ hoặc CI rộng; chi phí, phân khúc và tác động dài hạn chưa được xem.
14. Data quality: event freshness/duplicate. System: crash rate/latency. Impact: activation D7/support request/retention.
15. Ví dụ support request D7 hàng tuần sau cohort mature; crash/error hàng ngày; refund/cancellation D30 hàng tuần khi cohort trưởng thành. Ngưỡng phải được owner phê duyệt trước.
16. Chuyển dashboard sang trạng thái chưa đủ dữ liệu/QUALITY HOLD, thông báo data owner, kiểm tra pipeline và snapshot, không diễn giải giảm activation như tác động sản phẩm cho tới khi freshness được khôi phục và backfill xác nhận.
17. Mùa vụ, marketing, giá, cơ cấu người dùng, đối thủ và thay đổi đồng thời có thể giải thích chênh lệch; không có counterfactual đáng tin.
18. Xác nhận cảnh báo, kiểm tra dữ liệu/population, tái tạo theo manifest, khoanh vùng, đánh giá severity, hold/rollback/điều tra, ghi incident và điều kiện đóng.
19. Giữ holdout theo thời gian được duyệt, so sánh D30/D60 và guardrail cùng độ trưởng thành; theo dõi contamination, sample size và quyền lợi nhóm holdout. Nếu không thể giữ holdout, chọn phương pháp quan sát và nêu giới hạn.
20. Tóm tắt uplift activation và CI; guardrail support và biên; nêu fixture/giới hạn, tình trạng data quality và phạm vi áp dụng; chỉ rõ owner Product Analytics, Engineering, Support và lịch review.

## Ghi nhớ

**Một phân tích có thể tái lập phải nối được câu hỏi, dữ liệu, code, môi trường, phương pháp và kết quả bằng các phiên bản có thể truy nguyên.** Hãy lưu manifest, metric definition, snapshot, commit, dependency, test và lệnh chạy; giữ notebook khám phá tách khỏi logic phát hành; kiểm tra dữ liệu và giả định trước khi viết kết luận. Sau quyết định, theo dõi riêng chất lượng dữ liệu, vận hành hệ thống và tác động sản phẩm. Mỗi metric cần baseline, định nghĩa, cửa sổ, ngưỡng, cadence, owner và runbook. Trong ví dụ, activation D7 tăng 4 điểm phần trăm với CI 95% xấp xỉ 1,84–6,16 điểm phần trăm; guardrail support cần được đọc theo biên không kém hơn đã định trước. Kết quả thử nghiệm không thay thế theo dõi dài hạn. Khi dữ liệu không đủ tin cậy, giữ trạng thái QUALITY HOLD; khi guardrail vượt ngưỡng, thực hiện review/rollback theo quy trình. Hồ sơ chỉ hoàn tất khi người tiếp nhận có thể chạy lại, kiểm tra và tiếp tục theo dõi mà không phải đoán các quyết định đã làm.
